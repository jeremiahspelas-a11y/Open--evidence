"""Local integration tests: real disposable Git history, simulated GitHub metadata."""
import copy
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"scripts"))
from publication_export import Git, candidate, digest, Denied, REPO, strict_json, ledger, enforce_history

class API:
    def branch(self):
        return copy.deepcopy(self.b)
    def protection(self): return copy.deepcopy(self.prot)
    def permission(self,login): return copy.deepcopy(self.perm)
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
        self.api.prot={"enforce_admins":{"enabled":True},"allow_force_pushes":{"enabled":False},
          "allow_deletions":{"enabled":False},"required_conversation_resolution":{"enabled":True},
          "required_linear_history":{"enabled":False},
          "required_status_checks":{"strict":True,"checks":[{"context":"validate","app_id":123},{"context":"trusted","app_id":123}]},
          "required_pull_request_reviews":{"required_approving_review_count":1,"dismiss_stale_reviews":True,"require_last_push_approval":True}}
        self.api.perm={"permission":"write","user":{"id":55,"login":"reviewer-test","type":"User"}}
        self.api.p={"number":7,"merged":True,"draft":False,"head":{"sha":self.approved},
                    "merge_commit_sha":self.release,"base":{"ref":"main","repo":{"full_name":REPO}},
                    "user":{"id":44}}
        self.api.r=[{"id":77,"state":"APPROVED","commit_id":self.approved,
                    "user":{"id":55,"type":"User","login":"reviewer-test"},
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
    def export(self,ids={55}): return candidate(self.git,self.api,self.release,ids,123)
    def test_approved_candidate(self):
        x=self.export(); self.assertEqual(len(x["records"]),1);self.assertEqual(x["records"][0]["status"],"reviewed")
        self.assertEqual(x["manifest"][0]["review_commit"],self.approved)
        self.assertIn("not-authorized",x["mode"])
        self.assertEqual(json.loads(self.raw(self.recordpath))["status"],"provisional")
    def test_unprotected(self):
        self.api.b["protected"]=False
        with self.assertRaises(Denied): self.export()
    def test_protection_disabled_for_admins(self):
        self.api.prot["enforce_admins"]["enabled"]=False
        with self.assertRaises(Denied): self.export()
    def test_force_push_allowed(self):
        self.api.prot["allow_force_pushes"]["enabled"]=True
        with self.assertRaises(Denied): self.export()
    def test_deletion_allowed(self):
        self.api.prot["allow_deletions"]["enabled"]=True
        with self.assertRaises(Denied): self.export()
    def test_checks_unbound(self):
        self.api.prot["required_status_checks"]["checks"][1]["app_id"]=-1
        with self.assertRaises(Denied): self.export()
    def test_missing_trusted_check(self):
        self.api.prot["required_status_checks"]["checks"].pop()
        with self.assertRaises(Denied): self.export()
    def test_stale_approval_allowed(self):
        self.api.prot["required_pull_request_reviews"]["dismiss_stale_reviews"]=False
        with self.assertRaises(Denied): self.export()
    def test_bypass_present(self):
        self.api.prot["required_pull_request_reviews"]["bypass_pull_request_allowances"]={"users":["someone"]}
        with self.assertRaises(Denied): self.export()
    def test_reviewer_write_revoked(self):
        self.api.perm["permission"]="read"
        with self.assertRaises(Denied): self.export()
    def test_reviewer_account_mismatch(self):
        self.api.perm["user"]["id"]=123
        with self.assertRaises(Denied): self.export()
    def test_protection_unavailable(self):
        self.api.prot={}
        with self.assertRaises(Denied): self.export()
    def test_protection_changes_mid_export(self):
        original=self.api.protection
        calls=[]
        def protection():
            calls.append(1); data=original()
            if len(calls)>1: data["required_pull_request_reviews"]["required_approving_review_count"]=2
            return data
        self.api.protection=protection
        with self.assertRaises(Denied): self.export()
    def test_review_revoked_mid_export(self):
        original=self.api.reviews
        calls=[]
        def reviews(n):
            calls.append(1); data=original(n)
            if len(calls)>1:data[0]["state"]="DISMISSED"
            return data
        self.api.reviews=reviews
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
        self.write("investigations/demo/corrections/COR-0001.json",{"id":"COR-0001","target":"TEST-0001","reason":"Synthetic dispute","source":"https://example.invalid","locator":"p. 2","date":"2026-01-01","status":"provisional"});self.advance()
        with self.assertRaises(Denied): self.export()
    def test_no_event_no_records(self):
        self.release=self.base;self.api.b["commit"]["sha"]=self.base
        self.assertEqual(self.export()["records"],[])
    def test_review_deleted(self):
        (self.root/self.eventpath).unlink();self.advance()
        with self.assertRaises(Denied): self.export()
    def test_review_deleted_and_restored(self):
        (self.root/self.eventpath).unlink();self.advance()
        self.write(self.eventpath,self.event);self.advance()
        with self.assertRaises(Denied): self.export()
    def withdrawal(self, **changes):
        event={"id":"TEST-0001","review_sha256":digest(self.raw(self.eventpath)),"reason":"privacy"}
        event.update(changes)
        self.write("publication/withdrawals/TEST-0001.json",event)
        self.advance()
    def test_withdrawal_omits_record_preserves_audit(self):
        self.withdrawal()
        x=self.export()
        self.assertEqual(x["records"],[])
        self.assertEqual(x["withdrawals"][0]["id"],"TEST-0001")
        self.assertTrue((self.root/self.eventpath).exists())
    def test_withdrawal_hash_mismatch(self):
        self.withdrawal(review_sha256="0"*64)
        with self.assertRaises(Denied): self.export()
    def test_withdrawal_invalid_reason(self):
        self.withdrawal(reason="arbitrary free text")
        with self.assertRaises(Denied): self.export()
    def test_withdrawal_deleted(self):
        self.withdrawal()
        (self.root/"publication/withdrawals/TEST-0001.json").unlink();self.advance()
        with self.assertRaises(Denied): self.export()
    def test_withdrawal_rewritten(self):
        self.withdrawal()
        self.withdrawal(reason="accuracy")
        with self.assertRaises(Denied): self.export()
    def test_deleted_correction_cannot_restore_eligibility(self):
        path="investigations/demo/corrections/COR-0001.json"
        self.write(path,{"id":"COR-0001","target":"TEST-0001","reason":"Synthetic dispute","source":"https://example.invalid","locator":"p. 2","date":"2026-01-01","status":"provisional"});self.advance()
        (self.root/path).unlink();self.advance()
        with self.assertRaises(Denied): self.export()
    def test_unknown_publication_path(self):
        self.write("publication/other.json",{});self.advance()
        with self.assertRaises(Denied): self.export()
    def test_withdrawal_orphan(self):
        self.write("publication/withdrawals/TEST-9999.json",{"id":"TEST-9999","review_sha256":"0"*64,"reason":"privacy"});self.advance()
        with self.assertRaises(Denied): self.export()
    def test_shallow_rejected(self):
        original=self.git.run
        def run(*args):
            if args==("rev-parse","--is-shallow-repository"): return b"true"
            return original(*args)
        self.git.run=run
        with self.assertRaises(Denied): self.export()
    def test_malformed_correction_rejected(self):
        self.write("investigations/demo/corrections/COR-0001.json",{"id":"COR-0001","target":"TEST-0001"});self.advance()
        with self.assertRaises(Denied): self.export()

    def validator(self):
        return subprocess.run([sys.executable,str(Path(__file__).resolve().parents[1]/"scripts/validate.py"),self.base],cwd=self.root,capture_output=True,text=True)
    def test_structural_validator_accepts_ledger(self):
        result=self.validator()
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertIn("no approval granted",result.stdout)
    def test_structural_validator_rejects_history_removal(self):
        (self.root/self.eventpath).unlink();self.advance()
        result=self.validator()
        self.assertNotEqual(result.returncode,0)
        self.assertIn("append-only history",result.stderr)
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
