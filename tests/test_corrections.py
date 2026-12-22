import unittest
from scripts.corrections import validate_correction

class Corrections(unittest.TestCase):
    def setUp(self):
        self.event=dict(id="COR-0001",target="TEST-0001",reason="Synthetic correction",source="https://example.org",locator="p. 1",date="2026-12-22",status="provisional")
        self.records={"TEST-0001"}
    def test_valid(self):
        validate_correction(self.event,self.records)
    def test_invalid_fields(self):
        for key,value in [("target","UNKNOWN"),("id","bad"),("date","2026-02-30"),("source","http://example.org"),("status","verified"),("reason"," ")]:
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    validate_correction(dict(self.event,**{key:value}),self.records)
