import tempfile,unittest
from pathlib import Path
from batch import run,compare_periods
from test_grants import HEADER, END, ROW

class BatchTests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory();self.base=Path(self.t.name)
    def tearDown(self): self.t.cleanup()
    def add(self,name,header=HEADER,row=ROW,end="2024-06-30",expected="111111111"):
        (self.base/name).write_text(header+'<IRS990ScheduleI>'+row+'</IRS990ScheduleI>'+END)
        return {"path":name,"source":"https://example.org/"+name,"expected_ein":expected,"expected_period_end":end}
    def test_duplicate(self):
        a=self.add("a.xml");b=self.add("b.xml")
        r=run({"filings":[a,b]},self.base)
        self.assertEqual(r["counts"]["extracted"],1);self.assertEqual(r["counts"]["duplicate"],1)
    def test_identity_mismatch(self):
        a=self.add("a.xml",expected="555555555")
        r=run({"filings":[a]},self.base)
        self.assertEqual(r["counts"]["failed"],1);self.assertFalse(r["reports"])
    def test_conflict(self):
        a=self.add("a.xml");b=self.add("b.xml",row=ROW.replace(">100<",">200<"))
        r=run({"filings":[a,b]},self.base)
        self.assertEqual(r["counts"]["version_conflict"],2)
        self.assertEqual(len(r["conflicts"]),1)
        self.assertFalse(compare_periods(r)["comparisons"])
    def test_compare(self):
        a=self.add("a.xml")
        h=HEADER.replace("2023-07-01","2024-07-01").replace("2024-06-30","2025-06-30")
        b=self.add("b.xml",header=h,row=ROW.replace(">100<",">200<"),end="2025-06-30")
        r=compare_periods(run({"filings":[a,b]},self.base))
        self.assertEqual(r["comparisons"][0]["entries"][0]["cash_change_usd"],100)
    def test_unknown_and_missing(self):
        a=self.add("a.xml")
        h=HEADER.replace("2023-07-01","2024-07-01").replace("2024-06-30","2025-06-30")
        row=ROW.replace("<CashGrantAmt>100</CashGrantAmt>","")+ROW.replace("222222222","333333333")
        b=self.add("b.xml",header=h,row=row,end="2025-06-30")
        r=compare_periods(run({"filings":[a,b]},self.base))["comparisons"][0]
        self.assertIsNone(r["entries"][0]["cash_change_usd"])
        self.assertEqual(r["after_only_recipient_count"],1)
    def test_hash_mismatch(self):
        a=self.add("a.xml");a["expected_sha256"]="0"*64
        r=run({"filings":[a]},self.base)
        self.assertEqual(r["audit"][0]["reason"],"source hash mismatch")
if __name__=="__main__":unittest.main()
