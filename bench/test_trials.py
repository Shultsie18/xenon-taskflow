"""Independent checks on fixed task graders and native worker accounting."""

import json
from pathlib import Path
import tempfile
import unittest

import trials
import trials_fixtures as fixtures


class ReceiptTests(unittest.TestCase):
    def receipts(self, paths, names):
        root = []
        children = {}
        for idx,path in enumerate(paths):
            meta = {"source":{"subagent":{"thread_spawn":{"agent_path":path, "parent_thread_id":"root"}}}}
            children[str(idx)] = [{"type":"session_meta","payload":meta}]
        for idx,name in enumerate(names):
            root.extend([
                {"type":"response_item","payload":{"type":"function_call","name":"spawn_agent","call_id":str(idx)}},
                {"type":"response_item","payload":{"type":"function_call_output","call_id":str(idx),"output":json.dumps({"task_name":name})}},
            ])
        return trials.child_receipts({"root":root,**children},"root")

    def test_exact_native_receipts(self):
        self.assertTrue(self.receipts(["/root/a","/root/b"],["/root/b","/root/a"]))

    def test_duplicate_missing_and_unexpected_paths(self):
        for paths,names in [(["a","a"],["a","a"]),(["a"],[]),([],["a"]),(["a"],["b"]),(["a"],["a","a"])]:
            with self.subTest(paths=paths,names=names):
                self.assertFalse(self.receipts(paths,names))

    def test_missing_or_corrupt_telemetry_stays_unknown(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            (root/"sessions").mkdir()
            (root/"sessions"/"unknown.jsonl").write_text("{")
            rows, errors, _, _ = trials.native_records(root,"",None)
            self.assertEqual(rows,[])
            self.assertIn("unreadable-session",errors)
            self.assertIn("unreconciled-root",errors)


class OracleTests(unittest.TestCase):
    def test_schedule_optimum_and_false_passes(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            fixtures.seed(work,"schedule-v1")
            initial={"jobs.json":(work/"jobs.json").read_text()}
            start={"A":0,"B":0,"C":4,"D":3,"E":6,"F":8,"G":9,"H":12}
            for changes,span,expected in [({},13,True),({},True,False),({"H":11},13,False),({"A":-1},13,False),({"C":3},13,False)]:
                (work/"answer.json").write_text(json.dumps({"makespan":span,"starts":{**start,**changes}}))
                self.assertIs(all(fixtures.grade(work,"schedule-v1",initial,"").values()),expected)

    def test_independent_review_rejects_noise_and_missed_findings(self):
        for ids, expected in [(["B","C","A"],True),(["B","C"],False),(["A","B","C","D"],False),(["A","A","C"],False)]:
            self.assertIs(fixtures.grade(None,"ledger-v1",{},json.dumps({"findings":ids}))["findings"],expected)

    def test_refactor_requires_shared_helper(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            fixtures.seed(work,"render-v1")
            self.assertFalse(fixtures.shared_render_helper(work/"render.py"))


class ReviewerTests(unittest.TestCase):
    @staticmethod
    def events(verdict,mode="read-only"):
        return [{"type":"turn_context","payload":{"sandbox_policy":{"type":mode}}},
                {"type":"event_msg","payload":{"type":"task_complete","last_agent_message":verdict}}]

    def test_rejection_never_becomes_signoff(self):
        events=self.events("HOLD. I reject this result.")
        for fixture in fixtures.CASES:
            for role in ("ultra-qa","ultra-reviewer"):
                self.assertFalse(trials.reviewer_passed(fixture,role,None,events))

    def test_qa_requires_complete_readonly_independent_findings(self):
        answer='{"findings":["A","B","C"]}'
        self.assertTrue(trials.reviewer_passed("ledger-v1","ultra-qa",None,self.events(answer)))
        self.assertFalse(trials.reviewer_passed("ledger-v1","ultra-qa",None,self.events(answer,"workspace-write")))
        self.assertFalse(trials.reviewer_passed("ledger-v1","ultra-qa",None,self.events(answer)[:-1]))

    def test_review_attests_current_source_digest(self):
        with tempfile.TemporaryDirectory() as tmp:
            work=Path(tmp)
            (work/"render.py").write_text("one")
            answer=json.dumps({"verdict":"pass","artifact_sha256":trials.digest("one")})
            self.assertTrue(trials.reviewer_passed("render-v1","ultra-reviewer",work,self.events(answer)))
            (work/"render.py").write_text("two")
            self.assertFalse(trials.reviewer_passed("render-v1","ultra-reviewer",work,self.events(answer)))

    def test_invalid_delegation_contract_rejected_before_client_call(self):
        with self.assertRaisesRegex(ValueError,"contract"):
            trials.trial("no-client","schedule-v1","sol-astra-qa","test","calibration",1)
