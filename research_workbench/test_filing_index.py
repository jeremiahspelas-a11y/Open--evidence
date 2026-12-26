import unittest,io
from filing_index import query,select,source_url
CSV="EIN,TAX_PERIOD,RETURN_TYPE,OBJECT_ID,XML_BATCH_ID\n"
ROW="123456789,202406,990,202501339349300625,2025_TEOS_XML_05A\n"
class IndexTests(unittest.TestCase):
 def test_exact(self):
  r=query(io.StringIO(CSV+ROW+ROW+ROW.replace("123456789","987654321")),2025,"123456789")
  self.assertEqual(r["rows_scanned"],3);self.assertEqual(len(r["candidates"]),1)
  self.assertTrue(select(r,"202501339349300625")["archive"].endswith("05A.zip"))
 def test_archive_case(self):
  r=query(io.StringIO(CSV+ROW.replace("05A","05a")),2025,"123456789")
  self.assertTrue(r["candidates"][0]["archive"].endswith("05A.zip"))
 def test_period(self):
  r=query(io.StringIO(CSV+ROW),2025,"123456789",["202306"]);self.assertFalse(r["candidates"])
 def test_bad_batch(self):
  r=query(io.StringIO(CSV+ROW.replace("2025_TEOS_XML_05A","https://example.org")),2025,"123456789")
  self.assertEqual(r["omitted_matching_rows"],1);self.assertFalse(r["candidates"])
 def test_ambiguous(self):
  r=query(io.StringIO(CSV+ROW+ROW.replace("05A","05B")),2025,"123456789")
  with self.assertRaises(ValueError):select(r,"202501339349300625")
 def test_tampered_archive(self):
  r=query(io.StringIO(CSV+ROW),2025,"123456789");r["candidates"][0]["archive"]="https://example.org/05A.zip"
  with self.assertRaises(ValueError):select(r,"202501339349300625")
 def test_invalid_period(self):
  with self.assertRaises(ValueError):query(io.StringIO(CSV+ROW),2025,"123456789",["202413"])
if __name__=="__main__":unittest.main()
