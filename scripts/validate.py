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
    raw = subprocess.check_output(["git","ls-tree","-r","-z",ref,"--","investigations"])
    result={}
    for entry in raw.split(b"\0"):
        if not entry: continue
        meta,path=entry.split(b"\t",1)
        p=path.decode("utf-8")
        if "/records/" in p or "/corrections/" in p:
            result[p]=meta
    return result

def read_records(ref):
    records={}
    corrections={}
    for p,meta in snapshot(ref).items():
        parts=p.split("/")
        if len(parts)!=4 or parts[2] not in {"records","corrections"} or not p.endswith(".json"):
            raise ValueError("invalid evidence path: "+p)
        if not meta.startswith(b"100644 blob "):
            raise ValueError("invalid evidence file mode: "+p)
        raw=subprocess.check_output(["git","show",ref+":"+p])
        if len(raw)>1000000: raise ValueError("oversized record")
        event=json.loads(raw)
        target=records if parts[2]=="records" else corrections
        if not isinstance(event,dict) or event.get("id")!=Path(p).stem or event["id"] in target:
            raise ValueError("duplicate or mismatched ID")
        target[event["id"]]=event
    return records,corrections

def main():
    records,corrections=read_records("HEAD")
    for record in records.values(): validate(record)
    from corrections import validate_correction
    for event in corrections.values(): validate_correction(event,records)
    if len(sys.argv)>1:
        append_only(snapshot(sys.argv[1]),snapshot("HEAD"))
    print("Structural validation passed:",len(records),"records,",len(corrections),"corrections")

if __name__=="__main__":
    main()
