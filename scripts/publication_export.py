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
from datetime import date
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
    def protection(self):
        # Classic protection endpoint: requires Administration: read.
        return self.get("/branches/main/protection")
    def permission(self, login):
        need(isinstance(login,str) and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?",login),"invalid reviewer login")
        return self.get(f"/collaborators/{login}/permission")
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

def check_protection(api,check_app_id):
    need(type(check_app_id) is int and check_app_id>0,"trusted required-check app ID missing")
    data=api.protection()
    need(isinstance(data,dict),"classic branch protection unavailable")
    required=data.get("required_status_checks") or {}
    review=data.get("required_pull_request_reviews") or {}
    need(data.get("enforce_admins",{}).get("enabled") is True,"administrator enforcement required")
    for field in ("allow_force_pushes","allow_deletions"):
        need(data.get(field,{}).get("enabled") is False,"unsafe or missing branch setting: "+field)
    need(data.get("required_conversation_resolution",{}).get("enabled") is True,"conversation resolution required")
    need(data.get("required_linear_history",{}).get("enabled") is False,"two-parent merges must be allowed")
    need(required.get("strict") is True,"up-to-date status checks required")
    checks=required.get("checks")
    need(isinstance(checks,list),"required check app binding missing")
    for name in ("validate","trusted"):
        matches=[c for c in checks if isinstance(c,dict) and c.get("context")==name]
        need(len(matches)==1 and type(matches[0].get("app_id")) is int and matches[0]["app_id"]==check_app_id,
             "missing or unbound trusted check: "+name)
    need(type(review.get("required_approving_review_count")) is int and review["required_approving_review_count"]>=1
         and review.get("dismiss_stale_reviews") is True and review.get("require_last_push_approval") is True,
         "independent/stale review protections required")
    bypass=review.get("bypass_pull_request_allowances",{})
    need(isinstance(bypass,dict) and set(bypass)<= {"users","teams","apps"}
         and all(isinstance(v,list) and len(v)==0 for v in bypass.values()),"pull request bypass present or unknown")
    return digest(json.dumps(data,sort_keys=True,separators=(",",":")).encode())

def check_main(api, release, check_app_id):
    branch = api.branch()
    need(branch.get("name")=="main" and branch.get("protected") is True
         and branch.get("commit",{}).get("sha")==release, "main is not protected at exact release")
    return check_protection(api,check_app_id)

def check_reviewer(api,review,rid):
    user=review.get("user",{})
    login=user.get("login")
    need(isinstance(login,str) and re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?",login),"invalid reviewer identity")
    permission=api.permission(login)
    account=permission.get("user",{})
    need(permission.get("permission") in ("write","admin") and account.get("id")==rid
         and account.get("login")==login and account.get("type")=="User","reviewer lacks verified active write permission")

def decisive_review(api,number,rid,head,raw):
    decision=None
    for review in api.reviews(number):
        need(isinstance(review,dict),"invalid review response")
        if review.get("user",{}).get("id")==rid and review.get("state") in ("APPROVED","CHANGES_REQUESTED","DISMISSED"):
            decision=review
    need(decision is not None and decision.get("state")=="APPROVED"
         and decision.get("commit_id")==head and decision.get("user",{}).get("type")=="User"
         and type(decision.get("id")) is int
         and decision.get("body","").strip()=="Open Evidence publication approval: sha256:"+digest(raw),
         "missing, stale, dismissed or mismatched explicit GitHub review")
    check_reviewer(api,decision,rid)
    return decision

def archive_tree(git, ref):
    return {p:oid for p,oid in git.tree(ref,"investigations").items()
            if "/records/" in p or "/corrections/" in p}

def publication_tree(git, ref):
    result = git.tree(ref,"publication")
    for path in result:
        need(re.fullmatch(r"publication/(reviews|withdrawals)/[A-Z]+-[0-9]{4,}\.json",path),
             "invalid publication path")
    return result

def enforce_append_only(before, after):
    need(all(after.get(path)==oid for path,oid in before.items()),
         "append-only history changed or removed")

def enforce_history(git, release):
    # Inspect every first-parent commit, including deletions later restored.
    # A shallow clone cannot prove absence of an earlier removal.
    need(git.run("rev-parse","--is-shallow-repository").strip()==b"false",
         "full clone required")
    refs = git.run("rev-list","--first-parent","--reverse","--max-count=10001",sha(release)).decode().split()
    need(refs and len(refs)<=10000 and refs[-1]==release,"history limit or incomplete history")
    before = {}
    for ref in refs:
        current = archive_tree(git,ref) | publication_tree(git,ref)
        enforce_append_only(before,current)
        before = current

def ledger(git, release):
    records, corrected, corrections = {}, set(), {}
    for path in archive_tree(git,release):
        m = re.fullmatch(r"investigations/[a-zA-Z0-9_-]+/(records|corrections)/([A-Z]+-[0-9]{4,})\.json",path)
        need(m is not None,"invalid archive path")
        kind,eid = m.groups()
        raw = git.read(release,path)
        if kind=="records":
            need(eid not in records,"duplicate source ID")
            source_record(raw,eid)
            records[eid]=path
        else:
            ev = strict_json(raw)
            fields={"id","target","reason","source","locator","date","status"}
            need(isinstance(ev,dict) and set(ev)==fields and all(isinstance(v,str) and v.strip() for v in ev.values()),"invalid correction fields")
            need(re.fullmatch(r"COR-[0-9]{4,}",eid) and ev["id"]==eid and eid not in corrections and ev["status"]=="provisional","invalid correction identity")
            from urllib.parse import urlsplit
            u=urlsplit(ev["source"])
            need(u.scheme=="https" and u.hostname and not u.username and not u.password,"invalid correction URL")
            date.fromisoformat(ev["date"])
            corrections[eid]=ev
            corrected.add(ev["target"])
    need(corrected<=records.keys(),"unknown correction target")
    reviews, withdrawals = {}, {}
    for path in publication_tree(git,release):
        category,eid = re.fullmatch(r"publication/(reviews|withdrawals)/([A-Z]+-[0-9]{4,})\.json",path).groups()
        raw = git.read(release,path)
        event = strict_json(raw)
        need(eid in records and isinstance(event,dict) and event.get("id")==eid,"unknown publication source")
        if category=="reviews":
            fields={"id","record_sha256","pull_request","reviewer_id","decision","rationale","privacy_checked"}
            need(set(event)==fields,"invalid review fields")
            need(event["decision"]=="approve" and event["privacy_checked"] is True
                 and isinstance(event["rationale"],str) and event["rationale"].strip(),"invalid approval/privacy attestation")
            need(type(event["reviewer_id"]) is int and event["reviewer_id"]>0 and type(event["pull_request"]) is int and event["pull_request"]>0,"invalid review identity")
            need(isinstance(event["record_sha256"],str) and DIGEST.fullmatch(event["record_sha256"]) and digest(git.read(release,records[eid]))==event["record_sha256"],"source hash mismatch")
            reviews[eid]=(path,raw,event)
        else:
            need(set(event)=={"id","review_sha256","reason"},"invalid withdrawal fields")
            need(isinstance(event["review_sha256"],str) and DIGEST.fullmatch(event["review_sha256"]),"invalid withdrawal hash")
            need(event["reason"] in ("privacy","accuracy","source-unavailable","review-revoked","other"),"invalid withdrawal reason")
            withdrawals[eid]=(raw,event)
    for eid,(_,event) in withdrawals.items():
        need(eid in reviews and digest(reviews[eid][1])==event["review_sha256"],"orphan or mismatched withdrawal")
    return records,corrected,reviews,withdrawals

def candidate(git, api, release, reviewer_ids, check_app_id):
    sha(release)
    need(reviewer_ids and all(type(x) is int and x>0 for x in reviewer_ids),
         "trusted human reviewer allowlist required")
    protection_digest=check_main(api, release, check_app_id)
    enforce_history(git,release)
    records,corrected,reviews,withdrawals=ledger(git,release)
    output, manifest, recheck = [], [], []
    for eid in sorted(reviews):
        if eid in withdrawals:
            continue
        path,raw,event=reviews[eid]
        need(eid not in corrected,"unresolved correction")
        rid,number=event["reviewer_id"],event["pull_request"]
        need(rid in reviewer_ids,"unauthorized reviewer")
        recordraw=git.read(release,records[eid])
        record=source_record(recordraw,eid)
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
        decision=decisive_review(api,number,rid,head,raw)
        recheck.append((number,rid,head,raw,decision["id"]))
        output.append(dict(record,status="reviewed",review=f"https://github.com/{REPO}/pull/{number}"))
        manifest.append({"id":eid,"source_path":records[eid],"source_sha256":digest(recordraw),
                         "event_sha256":digest(raw),"review_id":decision["id"],"reviewer_id":rid,
                         "review_commit":head,"merge_commit":merge,"pull_request":number})
    for number,rid,head,raw,review_id in recheck:
        need(decisive_review(api,number,rid,head,raw)["id"]==review_id,"approval changed during export")
    need(check_main(api,release,check_app_id)==protection_digest,"branch protection changed during export")
    return {"mode":"candidate-only-not-authorized-for-deployment","release_commit":release,
            "exporter_sha256":digest(Path(__file__).read_bytes()),"protection_sha256":protection_digest,"records":output,"manifest":manifest,
            "withdrawals":[{"id":eid,"event_sha256":digest(raw),"review_sha256":ev["review_sha256"]} for eid,(raw,ev) in sorted(withdrawals.items())]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo",type=Path,required=True)
    p.add_argument("--release",required=True)
    p.add_argument("--reviewer-id",type=int,action="append",required=True)
    p.add_argument("--check-app-id",type=int,required=True,help="independently verified expected app ID for required checks")
    args=p.parse_args()
    try:
        result=candidate(Git(args.repo),GitHub(os.environ.get("GITHUB_TOKEN")),args.release,set(args.reviewer_id),args.check_app_id)
    except (ValueError, OSError, subprocess.CalledProcessError, KeyError, TypeError, AttributeError) as exc:
        print("CANDIDATE EXPORT DENIED: "+type(exc).__name__,file=sys.stderr)
        return 1
    print(json.dumps(result,indent=2,sort_keys=True))
    return 0

if __name__=="__main__":
    sys.exit(main())
