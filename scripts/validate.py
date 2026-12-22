"""Offline structural validation; never establishes factual truth."""
import json, re, sys, subprocess
from pathlib import Path
from urllib.parse import urlsplit

def validate(record):
    fields = {"id","claim","source","locator","limitations","status"}
    if not isinstance(record, dict) or set(record) != fields:
        raise ValueError("unexpected or missing fields")
    if any(not isinstance(v,str) or not v.strip() for v in record.values()):
        raise ValueError("empty or non-string field")
    if not re.fullmatch(r"[A-Z]+-[0-9]{4,}",record["id"]):
        raise ValueError("invalid ID")
    u = urlsplit(record["source"])
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("invalid source URL")
    if record["status"] != "provisional":
        raise ValueError("human review required; promotion not implemented")

def append_only(before, after):
    for path, content in before.items():
        if path not in after or after[path] != content:
            raise ValueError("historical record changed: "+path)

def snapshot(ref):
    paths = subprocess.check_output(["git","ls-tree","-r","--name-only","-z",ref,"--","investigations"],text=True).split("\0")
    return {p:subprocess.check_output(["git","show",ref+":"+p]) for p in paths if p and ("/records/" in p or "/corrections/" in p)}

def main():
    seen=set()
    for p in Path("investigations").glob("**/records/*.json"):
        if p.is_symlink():
            raise ValueError("symlink not allowed")
        r=json.loads(p.read_text())
        validate(r)
        if r["id"] in seen or p.stem != r["id"]:
            raise ValueError("duplicate or mismatched ID")
        seen.add(r["id"])
    from corrections import validate_correction
    correction_ids=set()
    for p in Path("investigations").glob("**/corrections/*.json"):
        if p.is_symlink():
            raise ValueError("symlink not allowed")
        event=json.loads(p.read_text())
        validate_correction(event,seen)
        if event["id"] in correction_ids or p.stem != event["id"]:
            raise ValueError("duplicate or mismatched correction ID")
        correction_ids.add(event["id"])
    if len(sys.argv)>1:
        append_only(snapshot(sys.argv[1]),snapshot("HEAD"))
    print("Structural validation passed:",len(seen),"records")

if __name__=="__main__":
    main()
