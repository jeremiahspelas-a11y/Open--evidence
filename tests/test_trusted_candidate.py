import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from scripts.validate import read_records, validate, snapshot, append_only
from scripts.corrections import validate_correction

class TrustedCandidate(unittest.TestCase):
    def test_candidate_without_checkout(self):
        old=os.getcwd()
        with tempfile.TemporaryDirectory() as tmp:
            try:
                os.chdir(tmp)
                def git(*args):
                    return subprocess.check_output(["git",*args],stderr=subprocess.STDOUT).decode().strip()
                git("init","-q")
                git("config","user.email","test@example.org")
                git("config","user.name","Test")
                git("commit","--allow-empty","-qm","base")
                base=git("rev-parse","HEAD")
                p=Path("investigations/test/records/TEST-0001.json")
                p.parent.mkdir(parents=True)
                p.write_text('{"id":"TEST-0001","claim":"Synthetic","source":"https://example.org","locator":"p1","limitations":"Test only","status":"provisional"}')
                git("add",".")
                git("commit","-qm","candidate")
                candidate=git("rev-parse","HEAD")
                git("checkout","--detach",base)
                self.assertFalse(p.exists())
                records,events=read_records(candidate)
                for record in records.values(): validate(record)
                for event in events.values(): validate_correction(event,records)
                append_only(snapshot(base),snapshot(candidate))
                self.assertEqual(set(records),{"TEST-0001"})
            finally:
                os.chdir(old)
