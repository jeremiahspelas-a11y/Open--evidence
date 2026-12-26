"""Process explicitly selected public institutional filings locally; never auto-publish."""
import argparse
import json
import re
from pathlib import Path
from grants import extract, summarize
from workbench import https

def public_manifest(manifest):
    if not isinstance(manifest, dict) or set(manifest)!={"filings"}:
        raise ValueError("manifest must contain only filings")
    rows=manifest["filings"]
    if not isinstance(rows,list) or not 1<=len(rows)<=100:
        raise ValueError("manifest must contain 1 to 100 filings")
    for r in rows:
        if not isinstance(r,dict) or not {"path","source","expected_ein","expected_period_end"}<=set(r) or set(r)-{"path","source","member","expected_ein","expected_period_end","expected_sha256"}:
            raise ValueError("invalid manifest item fields")
        if not isinstance(r["path"],str) or not r["path"].strip():
            raise ValueError("missing local file path")
        https(r["source"])
        if not re.fullmatch(r"[0-9]{9}",r["expected_ein"]):
            raise ValueError("invalid expected EIN")
        if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}",r["expected_period_end"]):
            raise ValueError("invalid expected period")
        if "expected_sha256" in r and not re.fullmatch(r"[a-f0-9]{64}",r["expected_sha256"]):
            raise ValueError("invalid hash")
    return rows

def run(manifest, base=Path(".")):
    items=public_manifest(manifest)
    audit=[]; reports={}; by_period={}
    for i,r in enumerate(items,1):
        event={"input":i,"source":r["source"],"member":r.get("member"),
               "expected_ein":r["expected_ein"],"expected_period_end":r["expected_period_end"]}
        try:
            report=extract(base/Path(r["path"]),r["source"],r.get("member"))
            h=report["sha256"];event["sha256"]=h
            if report["filer_ein"]!=r["expected_ein"] or report["tax_period_end"]!=r["expected_period_end"]:
                raise ValueError("filing identity does not match manifest")
            if r.get("expected_sha256",h)!=h:
                raise ValueError("source hash mismatch")
            if h in reports:
                event["status"]="duplicate"
            else:
                reports[h]=report
                key=(report["filer_ein"],report["tax_period_end"])
                by_period.setdefault(key,[]).append(h)
                event["status"]="extracted"
        except Exception as exc:
            event["status"]="failed"
            event["error_type"]=type(exc).__name__
            # Avoid serializing local paths or sensitive XML text; known validation reasons only.
            safe={"filing identity does not match manifest","source hash mismatch","archive source requires exact IRS XML member"}
            event["reason"]=str(exc) if str(exc) in safe else "Source could not be read or validated"
        audit.append(event)
    conflicts=[{"filer_ein":e,"tax_period_end":p,"sha256s":sorted(hs)}
               for (e,p),hs in sorted(by_period.items()) if len(hs)>1]
    blocked={h for c in conflicts for h in c["sha256s"]}
    for event in audit:
        if event["status"]=="extracted" and event["sha256"] in blocked:
            event["status"]="version_conflict"
    stats={k:sum(e["status"]==k for e in audit) for k in ("extracted","duplicate","failed","version_conflict")}
    return {"status":"provisional","counts":stats,"audit":audit,"conflicts":conflicts,
            "reports":list(reports.values()),
            "limitations":"Exact duplicates suppressed. Different versions for the same filer and period require review; no version automatically selected. No claims or grant totals combined across filings."}

def compare_periods(result):
    """Compare reported amounts for a single filer and same recipient in two successive available periods."""
    blocked={h for c in result["conflicts"] for h in c["sha256s"]}
    groups={}
    for r in result["reports"]:
        if r["sha256"] not in blocked and r["schedule_i_present"]:
            groups.setdefault(r["filer_ein"],[]).append(r)
    output=[]
    for filer,rs in sorted(groups.items()):
        rs.sort(key=lambda r:r["tax_period_end"])
        for before,after in zip(rs,rs[1:]):
            a={x["ein"]:x for x in summarize(before)["recipients"]}
            b={x["ein"]:x for x in summarize(after)["recipients"]}
            entries=[]
            for recipient in sorted(a.keys()&b.keys()):
                item={"recipient_ein":recipient,"before_locators":a[recipient]["locators"],"after_locators":b[recipient]["locators"]}
                for kind in ("cash","noncash"):
                    for label,row in (("before",a[recipient]),("after",b[recipient])):
                        item[label+"_"+kind+"_usd"]=None if row[kind+"_unknown_rows"] else row[kind+"_known_usd"]
                    v1=item["before_"+kind+"_usd"];v2=item["after_"+kind+"_usd"]
                    item[kind+"_change_usd"]=v2-v1 if v1 is not None and v2 is not None else None
                entries.append(item)
            output.append({"filer_ein":filer,"before":{"period":before["tax_period_end"],"source":before["source"],"member":before["archive_member"],"sha256":before["sha256"]},
                "after":{"period":after["tax_period_end"],"source":after["source"],"member":after["archive_member"],"sha256":after["sha256"]},
                "entries":entries,"before_only_recipient_count":len(a.keys()-b.keys()),"after_only_recipient_count":len(b.keys()-a.keys())})
    return {"status":"provisional","comparisons":output,"limitations":"Available periods may be nonconsecutive or unequal in length. Only recipients listed in both periods are compared. Missing listing is not zero. No causal inference or cross-filer aggregation."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest");p.add_argument("--output",required=True,help="new private output directory")
    a=p.parse_args()
    m=Path(a.manifest)
    result=run(json.loads(m.read_text()),m.parent)
    out=Path(a.output);out.mkdir(mode=0o700,parents=False,exist_ok=False)
    comparison=compare_periods(result)
    reports=result.pop("reports")
    for r in reports:
        # Each report can be opened in the existing browser review screen.
        (out/(r["sha256"]+".json")).write_text(json.dumps(r,indent=2))
    (out/"audit.json").write_text(json.dumps(result,indent=2))
    (out/"period-comparisons.json").write_text(json.dumps(comparison,indent=2))
    print(json.dumps({"counts":result["counts"],"comparisons":len(comparison["comparisons"]),"output":str(out)},indent=2))
    return int(result["counts"]["failed"]>0 or result["counts"]["version_conflict"]>0)
if __name__=="__main__":
    raise SystemExit(main())
