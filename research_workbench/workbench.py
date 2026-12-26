"""Local-first institutional evidence intake. Results are provisional, not verified."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()

def norm(name):
    return " ".join(re.findall(r"[A-Z0-9]+", name.upper()))

def https(url):
    u = urlsplit(url)
    if u.scheme != "https" or not u.hostname or u.username or u.password:
        raise ValueError("provide an HTTPS source URL without credentials")
    return url

def bmf(path, query, source):
    """Read IRS BMF CSV; emit only organizational identifiers and public city/state."""
    source = https(source)
    tokens = set(norm(query).split())
    if not tokens:
        raise ValueError("empty query")
    results = []
    with Path(path).open(encoding="utf-8-sig", errors="replace", newline="") as stream:
        reader = csv.DictReader(stream)
        if not {"EIN","NAME","CITY","STATE"}.issubset(reader.fieldnames or []):
            raise ValueError("not an IRS BMF CSV")
        for row in reader:
            name = row["NAME"] or ""
            ein = (row["EIN"] or "").strip()
            if tokens.issubset(set(norm(name).split())) and re.fullmatch(r"[0-9]{9}",ein):
                results.append({"ein":ein, "name":name, "city":row["CITY"],
                                "state":row["STATE"], "source":source,
                                "locator":"EIN "+ein, "status":"provisional"})
    return {"source":source,"sha256":digest(path),"query":query,
            "count":len(results),"results":results,
            "limitations":"Name matches are not identity matches. BMF is a registration snapshot, not ownership or transaction evidence."}

def pdf_index(path, query, source):
    """Find pages, not personal details. No raw documents or excerpts in output."""
    from pypdf import PdfReader
    source = https(source)
    if not query.strip():
        raise ValueError("empty query")
    reader = PdfReader(path)
    hits, empty = [], []
    for i, page in enumerate(reader.pages,1):
        text = page.extract_text() or ""
        if not text.strip():
            empty.append(i)
        if " ".join(query.casefold().split()) in " ".join(text.casefold().split()):
            hits.append(i)
    return {"source":source,"sha256":digest(path),"pages":len(reader.pages),
            "matched_pages":hits,"pages_without_text":empty,"status":"provisional",
            "limitations":"Page text search only; scan-only pages require OCR. A mention is not evidence of a relationship."}

def identity_check(records):
    """Exact EIN matches only; distinct entities remain distinct despite identical names."""
    by_name = {}
    by_ein = {}
    for item in records:
        key = item["ein"]
        if not re.fullmatch(r"[0-9]{9}", key):
            raise ValueError("invalid EIN")
        by_ein.setdefault(key, set()).add(item["name"])
        by_name.setdefault(norm(item["name"]),set()).add(key)
    return {"distinct_eins":len(by_ein),"same_name_different_ein":[
        {"normalized_name":name,"eins":sorted(keys)}
        for name, keys in sorted(by_name.items()) if len(keys)>1],
        "same_ein_name_variants":[{"ein":key,"names":sorted(names)}
            for key,names in sorted(by_ein.items()) if len(names)>1],
        "limitations":"No probabilistic or name-based merges. EIN identifies a filing entity; it does not establish control."}

def provenance_graph(records):
    """Graph listings only; source co-occurrence must never create organization-to-organization edges."""
    import networkx as nx
    g=nx.Graph()
    for item in records:
        ein=item["ein"]
        if not re.fullmatch(r"[0-9]{9}",ein):
            raise ValueError("invalid EIN")
        source=https(item["source"])
        g.add_node("org:"+ein, kind="organization")
        g.add_node("source:"+source, kind="source")
        g.add_edge("org:"+ein, "source:"+source, relation="listed_in")
    return {"organizations":sum(d["kind"]=="organization" for _,d in g.nodes(data=True)),
            "sources":sum(d["kind"]=="source" for _,d in g.nodes(data=True)),
            "listing_edges":g.number_of_edges(),
            "limitations":"Shared source listing is not a relationship between organizations."}

def main():
    p = argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="cmd",required=True)
    for cmd in ("bmf","pdf"):
        a=sub.add_parser(cmd)
        a.add_argument("path")
        a.add_argument("query")
        a.add_argument("--source",required=True)
    a=sub.add_parser("compare")
    a.add_argument("reports",nargs="+")
    args=p.parse_args()
    if args.cmd=="bmf":
        obj=bmf(args.path,args.query,args.source)
    elif args.cmd=="pdf":
        obj=pdf_index(args.path,args.query,args.source)
    else:
        records=[]
        for path in args.reports:
            records.extend(json.loads(Path(path).read_text())["results"])
        obj=identity_check(records)
        obj['provenance_graph']=provenance_graph(records)
    print(json.dumps(obj,indent=2,ensure_ascii=False))
if __name__=="__main__":
    main()
