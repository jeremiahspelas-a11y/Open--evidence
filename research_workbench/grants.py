"""Extract reported organization-to-organization domestic grants from a local 990 XML.
This is not proof of payment, control, or misconduct; review the original filing.
"""
import argparse
import json
import re
from datetime import date
from pathlib import Path
from defusedxml import ElementTree as ET
from workbench import digest, https

LIMIT = 25_000_000
LIMITATIONS = ("Only Schedule I Part II domestic organization rows with valid recipient "
               "EINs are included. Amounts are filer-reported, not bank transfers. "
               "Missing amounts are unknown, not zero. Amendments may supersede returns. "
               "No ownership, control or downstream transfer is inferred.")

def value(node, path):
    if node is None:
        return None
    text = node.findtext(path)
    return text.strip() if text and text.strip() else None

def ein(text):
    text = (text or "").replace("-", "")
    return text if re.fullmatch(r"[0-9]{9}", text) and text != "000000000" else None

def amount(node, tag):
    text = value(node, tag)
    if text is None:
        return None
    if not re.fullmatch(r"[0-9]{1,16}", text):
        raise ValueError("invalid or unsupported dollar amount")
    return int(text)

def period(text):
    if not text:
        raise ValueError("missing tax period end")
    return date.fromisoformat(text).isoformat()

def extract(path, source, member=None):
    source = https(source)
    if source.lower().endswith(".zip") and (not member or not re.fullmatch(r"[0-9]{18}_public\.xml",member)):
        raise ValueError("archive source requires exact IRS XML member")
    path = Path(path)
    if path.stat().st_size > LIMIT:
        raise ValueError("XML size exceeds limit")
    root = ET.parse(path, forbid_dtd=True, forbid_entities=True, forbid_external=True).getroot()
    for n in root.iter():
        n.tag = n.tag.split("}")[-1]
    if root.tag != "Return":
        raise ValueError("not an IRS return")
    header = root.find("ReturnHeader")
    data = root.find("ReturnData")
    sender = ein(value(header, "Filer/EIN"))
    end = period(value(header, "TaxPeriodEndDt"))
    if not sender or data is None or data.find("IRS990") is None:
        raise ValueError("requires Form 990 with filer EIN")
    name = value(header, "Filer/BusinessName/BusinessNameLine1Txt")
    start = value(header, "TaxPeriodBeginDt")
    if start and period(start) > end:
        raise ValueError("tax period start after end")
    schedules = data.findall("IRS990ScheduleI")
    if len(schedules) > 1:
        raise ValueError("multiple Schedule I documents require review")
    rows = []
    omitted = 0
    if schedules:
        for i, row in enumerate(schedules[0].findall("RecipientTable"),1):
            recipient = ein(value(row, "RecipientEIN"))
            org = value(row, "RecipientBusinessName/BusinessNameLine1Txt")
            if not recipient or not org or recipient == sender:
                omitted += 1
                continue
            rows.append({"recipient_ein":recipient,"recipient_name":org,
                  "cash_usd":amount(row,"CashGrantAmt"),
                  "noncash_usd":amount(row,"NonCashAssistanceAmt"),
                  "locator":f"ReturnData/IRS990ScheduleI/RecipientTable[{i}]"})
    return {"source":source,"archive_member":member,"sha256":digest(path),"status":"provisional",
        "filer_ein":sender,"filer_name":name,"tax_period_begin":start,
        "tax_period_end":end,"amended_indicator":value(data.find("IRS990"), "AmendedReturnInd"),
        "schedule_i_present":bool(schedules),"rows":rows,"omitted_rows":omitted,
        "limitations":LIMITATIONS}

def summarize(report):
    """Within one filing only; no cross-file or cross-year accumulation."""
    out={}
    for r in report["rows"]:
        entry=out.setdefault(r["recipient_ein"], {"ein":r["recipient_ein"],"rows":0,
               "cash_known_usd":0,"noncash_known_usd":0,"cash_unknown_rows":0,
               "noncash_unknown_rows":0,"locators":[]})
        entry["rows"] += 1
        entry["locators"].append(r["locator"])
        for kind in ("cash","noncash"):
            v=r[kind+"_usd"]
            if v is None: entry[kind+"_unknown_rows"]+=1
            else: entry[kind+"_known_usd"]+=v
    return {"source":report["source"],"archive_member":report["archive_member"],"sha256":report["sha256"],
            "filer_ein":report["filer_ein"],"tax_period_end":report["tax_period_end"],
            "omitted_rows":report["omitted_rows"],"status":"provisional",
            "recipients":list(out.values()),"limitations":LIMITATIONS}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("path")
    p.add_argument("--source",required=True)
    p.add_argument("--summary",action="store_true")
    p.add_argument("--member",help="exact XML filename inside archive")
    a=p.parse_args()
    r=extract(a.path,a.source,a.member)
    print(json.dumps(summarize(r) if a.summary else r,indent=2))
if __name__=="__main__":
    main()
