import unittest
from scripts.validate import validate, append_only

class Validation(unittest.TestCase):
    def setUp(self):
        self.r=dict(id="TEST-0001",claim="Synthetic test",source="https://example.org",locator="p. 1",limitations="Synthetic",status="provisional")
    def test_valid(self):
        validate(self.r)
    def test_missing(self):
        del self.r["locator"]
        with self.assertRaises(ValueError): validate(self.r)
    def test_promotion(self):
        self.r["status"]="verified"
        with self.assertRaises(ValueError): validate(self.r)
    def test_bad_url(self):
        self.r["source"]="https://"
        with self.assertRaises(ValueError): validate(self.r)
    def test_addition(self):
        append_only({"a":b"x"},{"a":b"x","b":b"y"})
    def test_deletion(self):
        with self.assertRaises(ValueError): append_only({"a":b"x"},{})
    def test_modification(self):
        with self.assertRaises(ValueError): append_only({"a":b"x"},{"a":b"y"})
    def test_bad_id(self):
        self.r["id"]="invalid"
        with self.assertRaises(ValueError): validate(self.r)
