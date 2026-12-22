import unittest, tempfile, subprocess, os
from pathlib import Path
from scripts.validate import read_records, snapshot, append_only

class GitIntegrity(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.old=os.getcwd()
        os.chdir(self.tmp.name)
        self.git("init","-q")
        self.git("config","user.email","test@example.org")
        self.git("config","user.name","Test")
        self.git("commit","--allow-empty","-qm","base")
    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()
    def git(self,*args):
        return subprocess.check_output(["git",*args],stderr=subprocess.STDOUT)
    def add(self,path,content):
        p=Path(path)
        p.parent.mkdir(parents=True,exist_ok=True)
        p.write_text(content)
        self.git("add",".")
        self.git("commit","-qm","fixture")
    def test_nested_rejected(self):
        self.add("investigations/test/records/nested/TEST-0001.json","{}")
        with self.assertRaises(ValueError): read_records("HEAD")
    def test_wrong_extension(self):
        self.add("investigations/test/records/hidden.txt","{}")
        with self.assertRaises(ValueError): read_records("HEAD")
    def test_mode_change(self):
        p="investigations/test/records/TEST-0001.json"
        self.add(p,'{"id":"TEST-0001"}')
        before=snapshot("HEAD")
        self.git("update-index","--chmod=+x",p)
        self.git("commit","-qm","mode")
        with self.assertRaises(ValueError): append_only(before,snapshot("HEAD"))
        with self.assertRaises(ValueError): read_records("HEAD")
