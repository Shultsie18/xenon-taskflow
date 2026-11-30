import hashlib
import json
import unittest
from pathlib import Path

from app_native import CASES, grade


class AppPolicyTests(unittest.TestCase):
    def test_recorded_pairs_match_and_can_be_regraded_offline(self):
        rows = json.loads((Path(__file__).resolve().parents[1] / "demos/app-native-trials.json").read_text())
        self.assertEqual(len(rows), len(CASES) * 2)
        for case, (files, prompt) in CASES.items():
            digest = hashlib.sha256(json.dumps([files, prompt], sort_keys=True).encode()).hexdigest()
            pair = [row for row in rows if row["case"] == case]
            self.assertEqual({r["version"] for r in pair}, {"1.4.0", "2.0.0"})
            self.assertEqual({r["fixture_sha256"] for r in pair}, {digest})
            for row in pair:
                self.assertEqual(row["accepted"], row["exit"] == 0 and grade(case, row["answer"]))
                if row["usage_complete"]:
                    self.assertFalse(row["telemetry_issues"])
                    self.assertTrue(row["sessions"])
                    for session in row["sessions"]:
                        usage = session["usage"]
                        self.assertLessEqual(usage["cached_input_tokens"], usage["input_tokens"])
                        self.assertEqual(usage["total_tokens"], usage["input_tokens"] + usage["output_tokens"])

    def test_correct_summary_cannot_hide_wrong_totals_or_missing_diagnosis(self):
        returning = {"returned_units": {"North": 5, "West": 4, "East": 1}, "top_region": "North",
                     "total_returns": 9, "summary": "North led with five units."}
        self.assertFalse(grade("returns", json.dumps(returning)))
        self.assertFalse(grade("debugging", json.dumps({
            "file": "cache.py", "faulty_condition": "not value", "replacement_condition": "value is None",
            "diagnosis": "A falsey cached value is treated as absent."})))
