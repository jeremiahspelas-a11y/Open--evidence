"""Local integration tests: real disposable Git history, simulated GitHub metadata."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from publication_export import Git, candidate, digest, Denied, REPO, strict_json

class API:
    def branch(self):
        return copy.deepcopy(self.b)
    def pr(self,n):
        return copy.deepcopy(self.p)
    def reviews(self,n):
        return copy.deepcopy(self.r)

class ExportTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.git=Git(self.root)
        self.g("init","-b","main")
        self.g("config","user.name","Test")
        self.g("config","user.email","test@example.invalid")
        self.recordpath="investigations/demo/records/TEST-0001.json"
        self.eventpath="publication/reviews/TEST-0001.json"
        self.record={"id":"TEST-0001","claim":"Fictional record","source":"https://example.invalid","locator":"p. 1","limitations":"Synthetic fixture","status":"provisional"}
        self.write(self.recordpath,self.record)
        self.commit("source")
        self.base=self.head()
        self.g("checkout","-b","review")
        self.event={"id":"TEST-0001","record_sha256":digest(self.raw(self.recordpath)),
                    "pull_request":7,"reviewer_id":55,"decision":"approve",
                    "rationale":"Synthetic review","privacy_checked":True}
        self.write(self.eventpath,self.event)
        self.commit("review event")
        self.approved=self.head()
        self.g("checkout","main")
        self.g("merge","--no-ff","review","-m","merge review")
        self.release=self.head()
        self.api=API()
        self.api.b={"name":"main","protected":True,"commit":{"sha":self.release}}
        self.api.p={"number":7,"merged":True,"draft":False,"head":{"sha":self.approved},
                    "merge_commit_sha":self.release,"base":{"ref":"main","repo":{"full_name":REPO}},
                    "user":{"id":44}}
        self.api.r=[{"id":77,"state":"APPROVED","commit_id":self.approved,
                    "user":{"id":55,"type":"User"},
                    "body":"Open Evidence publication approval: sha256:"+digest(self.raw(self.eventpath))}]
    def g(self,*args):
        return subprocess.check_output(["git","-C",str(self.root),*args],stderr=subprocess.DEVNULL).decode().strip()
    def head(self): return self.g("rev-parse","HEAD")
    def write(self,path,data):
        p=self.root/path;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(data))
    def raw(self,path): return (self.root/path).read_bytes()
    def commit(self,msg):
        self.g("add",".");self.g("commit","-m",msg)
    def advance(self):
        self.commit("new main")
        self.release=self.head();self.api.b["commit"]["sha"]=self.release
    def export(self,ids={55}): return candidate(self.git,self.api,self.release,ids)
    def test_approved_candidate(self):
        x=self.export(); self.assertEqual(len(x["records"]),1);self.assertEqual(x["records"][0]["status"],"reviewed")
        self.assertEqual(x["manifest"][0]["review_commit"],self.approved)
        self.assertIn("not-authorized",x["mode"])
        self.assertEqual(json.loads(self.raw(self.recordpath))["status"],"provisional")
    def test_unprotected(self):
        self.api.b["protected"]=False
        with self.assertRaises(Denied): self.export()
    def test_wrong_release(self):
        self.api.b["commit"]["sha"]=self.base
        with self.assertRaises(Denied): self.export()
    def test_no_allowlist(self):
        with self.assertRaises(Denied): self.export(set())
    def test_wrong_reviewer(self):
        with self.assertRaises(Denied): self.export({99})
    def test_self_approval(self):
        self.api.p["user"]["id"]=55
        with self.assertRaises(Denied): self.export()
    def test_unmerged(self):
        self.api.p["merged"]=False
        with self.assertRaises(Denied): self.export()
    def test_wrong_repo(self):
        self.api.p["base"]["repo"]["full_name"]="other/repo"
        with self.assertRaises(Denied): self.export()
    def test_forged_review_body(self):
        self.api.r[0]["body"]="Approved!"
        with self.assertRaises(Denied): self.export()
    def test_stale_review(self):
        self.api.r[0]["commit_id"]=self.base
        with self.assertRaises(Denied): self.export()
    def test_dismissed_review(self):
        self.api.r[0]["state"]="DISMISSED"
        with self.assertRaises(Denied): self.export()
    def test_later_change_request(self):
        r=dict(self.api.r[0],state="CHANGES_REQUESTED",id=78)
        self.api.r.append(r)
        with self.assertRaises(Denied): self.export()
    def test_missing_review(self):
        self.api.r=[]
        with self.assertRaises(Denied): self.export()
    def test_record_mutation(self):
        self.record["claim"]="Changed";self.write(self.recordpath,self.record);self.advance()
        with self.assertRaises(Denied): self.export()
    def test_event_mutation(self):
        self.event["rationale"]="Changed";self.write(self.eventpath,self.event);self.advance()
        with self.assertRaises(Denied): self.export()
    def test_correction_blocks(self):
        self.write("investigations/demo/corrections/COR-0001.json",{"id":"COR-0001","target":"TEST-0001"});self.advance()
        with self.assertRaises(Denied): self.export()
    def test_no_event_no_records(self):
        (self.root/self.eventpath).unlink();self.advance()
        self.assertEqual(self.export()["records"],[])
    def test_duplicate_record(self):
        self.write("investigations/other/records/TEST-0001.json",self.record);self.advance()
        with self.assertRaises(Denied): self.export()
    def test_duplicate_json(self):
        with self.assertRaises(Denied): strict_json(b'{"id":1,"id":2}')
    def test_nonmerge_commit(self):
        self.api.p["merge_commit_sha"]=self.base
        with self.assertRaises(Denied): self.export()
    def test_api_main_moves_during_export(self):
        original=self.api.branch
        calls=[]
        def branch():
            calls.append(1); b=original()
            if len(calls)>1:b["commit"]["sha"]=self.base
            return b
        self.api.branch=branch
        with self.assertRaises(Denied): self.export()

if __name__=="__main__":unittest.main()
