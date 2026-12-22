"""Candidate-only publication exporter. Never deploys or writes portal data.
Run only from independently reviewed trusted code with trusted Git objects.
"""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, build_opener, HTTPRedirectHandler

REPO = "jeremiahspelas-a11y/Open--evidence"
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
ID = re.compile(r"[A-Z]+-[0-9]{4,}")
MAX_BYTES = 1_000_000

class Denied(ValueError):
    pass

def need(condition, reason):
    if not condition:
        raise Denied(reason)

def sha(value):
    need(isinstance(value, str) and SHA.fullmatch(value), "invalid commit")
    return value

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def strict_json(raw):
    def pairs(items):
        result = {}
        for k, v in items:
            need(k not in result, "duplicate JSON key")
            result[k] = v
        return result
    return json.loads(raw, object_pairs_hook=pairs,
                      parse_constant=lambda _: (_ for _ in ()).throw(Denied("invalid JSON constant")))

class Git:
    def __init__(self, root):
        self.root = root
    def run(self, *args):
        env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
        env["GIT_NO_REPLACE_OBJECTS"] = "1"
        return subprocess.check_output(["git", "-C", str(self.root), *args], env=env)
    def tree(self, ref, prefix):
        result = {}
        for item in self.run("ls-tree", "-r", "-z", sha(ref), "--", prefix).split(b"\0"):
            if not item:
                continue
            meta, rawpath = item.split(b"\t", 1)
            mode, kind, oid = meta.decode("ascii").split()
            path = rawpath.decode("utf-8")
            need(path not in result and mode == "100644" and kind == "blob", "unsafe tree entry")
            result[path] = oid
        return result
    def read(self, ref, path):
        oid = self.tree(ref, path).get(path)
        need(oid is not None, "missing exact file at commit")
        need(int(self.run("cat-file", "-s", oid)) <= MAX_BYTES, "oversized source")
        return self.run("cat-file", "blob", oid)
    def ancestor(self, older, newer):
        try:
            self.run("merge-base", "--is-ancestor", sha(older), sha(newer))
            return True
        except subprocess.CalledProcessError:
            return False
    def parents(self, ref):
        return self.run("show", "-s", "--format=%P", sha(ref)).decode().split()

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        raise Denied("API redirect refused")

class GitHub:
    def __init__(self, token=None):
        self.token = token
        self.opener = build_opener(NoRedirect())
    def get(self, endpoint):
        # Endpoint is constructed exclusively from fixed paths and validated integers.
        need(endpoint.startswith("/") and not endpoint.startswith("//"), "invalid API path")
        headers = {"Accept":"application/vnd.github+json",
                   "X-GitHub-Api-Version":"2022-11-28", "User-Agent":"Open-Evidence-export-candidate"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        with self.opener.open(Request("https://api.github.com/repos/"+REPO+endpoint, headers=headers), timeout=20) as response:
            raw = response.read(8_000_001)
            need(len(raw) <= 8_000_000, "API response too large")
        return strict_json(raw)
    def branch(self):
        return self.get("/branches/main")
    def pr(self, number):
        return self.get(f"/pulls/{number}")
    def reviews(self, number):
        result = []
        for page in range(1, 101):
            batch = self.get(f"/pulls/{number}/reviews?per_page=100&page={page}")
            need(isinstance(batch, list) and len(batch) <= 100, "invalid reviews response")
            result.extend(batch)
            if len(batch) < 100:
                return result
        raise Denied("reviews pagination limit")

def source_record(raw, eid):
    record = strict_json(raw)
    fields = {"id","claim","source","locator","limitations","status"}
    need(isinstance(record, dict) and set(record)==fields, "bad source fields")
    need(all(isinstance(v,str) and v.strip() for v in record.values()), "empty source field")
    need(record["id"]==eid and record["status"]=="provisional", "source identity or status mismatch")
    from urllib.parse import urlsplit
    u = urlsplit(record["source"])
    need(u.scheme=="https" and u.hostname and not u.username and not u.password,
         "unsafe source URL")
    return record

def check_main(api, release):
    branch = api.branch()
    need(branch.get("name")=="main" and branch.get("protected") is True
         and branch.get("commit",{}).get("sha")==release, "main is not protected at exact release")
    # A protected=true flag is only a preliminary check. Full settings and
    # independent deployment approval remain mandatory outside this candidate tool.

def candidate(git, api, release, reviewer_ids):
    sha(release)
    need(reviewer_ids and all(type(x) is int and x>0 for x in reviewer_ids),
         "trusted human reviewer allowlist required")
    check_main(api, release)
    archive = git.tree(release,"investigations")
    records, corrected = {}, set()
    for path in archive:
        if "/records/" in path or "/corrections/" in path:
            m = re.fullmatch(r"investigations/[a-zA-Z0-9_-]+/(records|corrections)/([A-Z]+-[0-9]{4,})\.json",path)
            need(m is not None, "invalid archive path")
            kind,eid = m.groups()
            if kind=="records":
                need(eid not in records,"duplicate source ID")
                records[eid]=path
            else:
                event = strict_json(git.read(release,path))
                need(isinstance(event,dict) and event.get("id")==eid and isinstance(event.get("target"),str),"invalid correction")
                corrected.add(event["target"])
    reviews = git.tree(release,"publication/reviews")
    output, manifest = [], []
    for path in sorted(reviews):
        match = re.fullmatch(r"publication/reviews/([A-Z]+-[0-9]{4,})\.json",path)
        need(match is not None,"invalid review path")
        eid = match.group(1)
        raw = git.read(release,path)
        event = strict_json(raw)
        fields = {"id","record_sha256","pull_request","reviewer_id","decision","rationale","privacy_checked"}
        need(isinstance(event,dict) and set(event)==fields,"invalid review fields")
        need(event["id"]==eid and eid in records and eid not in corrected,"unknown or corrected source")
        need(event["decision"]=="approve" and event["privacy_checked"] is True
             and isinstance(event["rationale"],str) and event["rationale"].strip(),"no explicit approval/privacy attestation")
        rid, number = event["reviewer_id"],event["pull_request"]
        need(type(rid) is int and rid in reviewer_ids and type(number) is int and number>0,"unauthorized reviewer or PR")
        recordraw = git.read(release,records[eid])
        need(isinstance(event["record_sha256"],str) and DIGEST.fullmatch(event["record_sha256"])
             and digest(recordraw)==event["record_sha256"],"source hash mismatch")
        record = source_record(recordraw,eid)
        pr = api.pr(number)
        head, merge = sha(pr.get("head",{}).get("sha")), sha(pr.get("merge_commit_sha"))
        author = pr.get("user",{}).get("id")
        need(pr.get("number")==number and pr.get("merged") is True and pr.get("draft") is False
             and pr.get("base",{}).get("ref")=="main"
             and pr.get("base",{}).get("repo",{}).get("full_name")==REPO
             and type(author) is int and rid!=author,"PR not independently merged to main")
        parents = git.parents(merge)
        need(len(parents)==2 and parents[1]==head and git.ancestor(merge,release),
             "only exact two-parent merge commits on release history supported")
        for ref in (head,merge):
            need(git.read(ref,path)==raw and git.read(ref,records[eid])==recordraw,
                 "approved content differs from merged or current bytes")
        decision = None
        for review in api.reviews(number):
            need(isinstance(review,dict),"invalid review response")
            if review.get("user",{}).get("id")==rid and review.get("state") in ("APPROVED","CHANGES_REQUESTED","DISMISSED"):
                decision=review
        need(decision is not None and decision.get("state")=="APPROVED"
             and decision.get("commit_id")==head and decision.get("user",{}).get("type")=="User"
             and type(decision.get("id")) is int
             and decision.get("body","").strip()=="Open Evidence publication approval: sha256:"+digest(raw),
             "missing, stale, dismissed or mismatched explicit GitHub review")
        output.append(dict(record,status="reviewed",review=f"https://github.com/{REPO}/pull/{number}"))
        manifest.append({"id":eid,"source_path":records[eid],"source_sha256":digest(recordraw),
                         "event_sha256":digest(raw),"review_id":decision["id"],"reviewer_id":rid,
                         "review_commit":head,"merge_commit":merge,"pull_request":number})
    check_main(api,release)
    return {"mode":"candidate-only-not-authorized-for-deployment","release_commit":release,
            "exporter_sha256":digest(Path(__file__).read_bytes()),"records":output,"manifest":manifest}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--release",required=True)
    p.add_argument("--reviewer-id",type=int,action="append",required=True)
    args=p.parse_args()
    try:
        result=candidate(Git(args.repo),GitHub(os.environ.get("GITHUB_TOKEN")),args.release,set(args.reviewer_id))
    except (ValueError, OSError, subprocess.CalledProcessError, KeyError, TypeError, AttributeError) as exc:
        print("CANDIDATE EXPORT DENIED: "+type(exc).__name__,file=sys.stderr)
        return 1
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0

if __name__=="__main__":
    sys.exit(main())
