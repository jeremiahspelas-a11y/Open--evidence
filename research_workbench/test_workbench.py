import csv
import tempfile
import unittest
from pathlib import Path
from workbench import bmf, identity_check, pdf_index, provenance_graph

class Tests(unittest.TestCase):
    def test_bmf_distinct(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"sample.csv"
            with p.open("w",newline="") as f:
                w=csv.writer(f); w.writerow(["EIN","NAME","CITY","STATE","STREET"])
                w.writerow(["111111111","PROJECT SHARE","A","PA","DO NOT EXPORT"])
                w.writerow(["222222222","PROJECT SHARE","B","NY","DO NOT EXPORT"])
                w.writerow(["333333333","UNRELATED","C","CT","DO NOT EXPORT"])
            r=bmf(p,"Project Share","https://example.org/sample.csv")
            self.assertEqual(r["count"],2)
            self.assertNotIn("STREET",str(r))
            self.assertNotIn("DO NOT EXPORT",str(r))
            c=identity_check(r["results"])
            self.assertEqual(c["distinct_eins"],2)
            self.assertEqual(len(c["same_name_different_ein"]),1)
    def test_graph(self):
        rows=[{"ein":ein,"source":"https://example.org/list"} for ein in ("111111111","222222222")]
        g=provenance_graph(rows)
        self.assertEqual((g["organizations"],g["sources"],g["listing_edges"]),(2,1,2))
    def test_source_rejected(self):
        with self.assertRaises(ValueError): bmf("missing","x","http://example.org")
    def test_ein_rejected(self):
        with self.assertRaises(ValueError): identity_check([{"ein":"invalid","name":"A"}])
    def test_alias(self):
        r=identity_check([{"ein":"123456789","name":"A"},{"ein":"123456789","name":"B"}])
        self.assertEqual(r["distinct_eins"],1)
        self.assertEqual(len(r["same_ein_name_variants"]),1)
    def test_pdf_empty_page(self):
        from pypdf import PdfWriter
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"blank.pdf"
            w=PdfWriter(); w.add_blank_page(width=100,height=100); w.write(path)
            r=pdf_index(path,"sample","https://example.org/example.pdf")
            self.assertEqual(r["pages_without_text"],[1])
            self.assertEqual(r["matched_pages"],[])
            self.assertEqual(len(r["sha256"]),64)
if __name__=="__main__":
    unittest.main()
