"""Find public institutional Form 990s by exact EIN in official IRS annual indexes."""
import argparse
import csv
import hashlib
import io
import json
import re
import tempfile
import urllib.request
from pathlib import Path

ROOT="https://apps.irs.gov/pub/epostcard/990/xml"
FIELDS={"EIN","TAX_PERIOD","RETURN_TYPE","OBJECT_ID","XML_BATCH_ID"}
MAX_INDEX_BYTES=200_000_000
def source_url(year):
    if not isinstance(year,int) or not 2020<=year<=2099:
        raise ValueError("unsupported filing-index year")
    return f"{ROOT}/{year}/index_{year}.csv"

def valid_ein(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{9}",value) or value=="000000000":
        raise ValueError("EIN must be nine digits")
    return value

def valid_period(value):
    if not isinstance(value,str) or not re.fullmatch(r"[0-9]{4}(0[1-9]|1[0-2])",value):
        raise ValueError("period must be YYYYMM")
    return value

def query(stream, year, ein, periods=()):
    source=source_url(year); ein=valid_ein(ein)
    periods={valid_period(x) for x in periods}
    reader=csv.DictReader(stream)
    if not FIELDS.issubset(reader.fieldnames or []):
        raise ValueError("unrecognized IRS index schema")
    candidates=[]; seen=set(); omitted=0; scanned=0
    for row in reader:
        scanned+=1
        if row["EIN"]!=ein or row["RETURN_TYPE"]!="990" or (periods and row["TAX_PERIOD"] not in periods):
            continue
        oid=row["OBJECT_ID"] or ""; batch=row["XML_BATCH_ID"] or ""; period=row["TAX_PERIOD"] or ""
        if not re.fullmatch(r"[0-9]{18}",oid) or not re.fullmatch(str(year)+r"_TEOS_XML_[A-Za-z0-9]+",batch):
            omitted+=1;continue
        try:valid_period(period)
        except ValueError:omitted+=1;continue
        batch=batch.upper()
        key=(oid,batch,period)
        if key in seen:continue
        seen.add(key)
        candidates.append({"object_id":oid,"filer_ein":ein,"tax_period":period,
                           "archive":f"{ROOT}/{year}/{batch}.zip",
                           "member":oid+"_public.xml","index_source":source})
    candidates.sort(key=lambda x:(x["tax_period"],x["object_id"]),reverse=True)
    return {"status":"provisional","index_source":source,"index_year":year,"filer_ein":ein,
            "rows_scanned":scanned,"omitted_matching_rows":omitted,"candidates":candidates,
            "limitations":"Index entries are discovery leads only. Archive membership and filer identity must be independently verified. Multiple entries may represent amendments; no automatic selection."}

def live_query(year,ein,periods=()):
    url=source_url(year)
    h=hashlib.sha256();size=0
    with tempfile.SpooledTemporaryFile(max_size=4_000_000,mode="w+b") as spool:
        with urllib.request.urlopen(url,timeout=60) as r:
            if r.status!=200 or r.geturl()!=url:
                raise ValueError("unexpected official index response")
            while chunk:=r.read(1024*1024):
                size+=len(chunk)
                if size>MAX_INDEX_BYTES:raise ValueError("index exceeds byte limit")
                h.update(chunk);spool.write(chunk)
        spool.seek(0)
        stream=io.TextIOWrapper(spool,encoding="utf-8-sig",newline="")
        try:result=query(stream,year,ein,periods)
        finally:stream.detach()
    result["index_sha256"]=h.hexdigest()
    result["index_bytes"]=size
    return result

def select(result, object_id):
    """Never choose an object ID on the user's behalf."""
    if not re.fullmatch(r"[0-9]{18}",object_id):raise ValueError("invalid object ID")
    matches=[x for x in result["candidates"] if x["object_id"]==object_id]
    if len(matches)!=1:raise ValueError("object ID not uniquely listed")
    c=matches[0]
    year=result["index_year"]
    if c["index_source"]!=source_url(year) or c["member"]!=object_id+"_public.xml" or c["filer_ein"]!=result["filer_ein"]:
        raise ValueError("candidate metadata mismatch")
    valid_ein(c["filer_ein"]);valid_period(c["tax_period"])
    if not re.fullmatch(re.escape(ROOT)+"/"+str(year)+"/"+str(year)+r"_TEOS_XML_[A-Za-z0-9]+\.zip",c["archive"]):
        raise ValueError("invalid official archive URL")
    return c

def retrieve(result,object_id,output):
    from fetch_return import fetch
    from grants import extract
    c=select(result,object_id)
    # Fetch into a fresh private directory so a failed validation cannot become a batch input.
    output=Path(output); output.mkdir(mode=0o700,exist_ok=False)
    path=output/c["member"]
    try:
        fetch(c["archive"],c["member"],path)
        report=extract(path,c["archive"],c["member"])
        if report["filer_ein"]!=c["filer_ein"] or report["tax_period_end"][:7].replace("-","")!=c["tax_period"]:
            raise ValueError("retrieved filing identity or month does not match index")
        manifest={"filings":[{"path":path.name,"source":c["archive"],"member":c["member"],
                              "expected_ein":report["filer_ein"],"expected_period_end":report["tax_period_end"],
                              "expected_sha256":report["sha256"]}]}
        (output/"manifest.json").write_text(json.dumps(manifest,indent=2))
        (output/"grant-report.json").write_text(json.dumps(report,indent=2))
        return {"status":"provisional","object_id":object_id,"filer_ein":report["filer_ein"],
                "tax_period_end":report["tax_period_end"],"sha256":report["sha256"],"rows":len(report["rows"])}
    except Exception:
        if path.exists():path.unlink()
        raise

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("find");q.add_argument("year",type=int);q.add_argument("ein");q.add_argument("--period",action="append",default=[]);q.add_argument("--local-index",help="optional locally downloaded official CSV")
    s=sub.add_parser("retrieve");s.add_argument("index_result");s.add_argument("object_id");s.add_argument("output")
    a=p.parse_args()
    if a.command=="find":
        if a.local_index:
            with Path(a.local_index).open(encoding="utf-8-sig",newline="") as f: r=query(f,a.year,a.ein,a.period)
        else:r=live_query(a.year,a.ein,a.period)
    else:r=retrieve(json.loads(Path(a.index_result).read_text()),a.object_id,a.output)
    print(json.dumps(r,indent=2))
if __name__=="__main__":main()
