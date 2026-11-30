import unittest

import report


class ReportTests(unittest.TestCase):
    def test_failed_attempt_still_counts_toward_acceptance(self):
        rates = {"model": {"input": 10, "cached_input": 1, "output": 100}}
        row = {"route": "direct", "task": "small-edit", "graded": True, "passed": True,
               "elapsed_seconds": 2, "repairs": 0, "retries": 0, "usage_complete": True, "sessions": [{"model": "model",
               "usage": {"input_tokens": 100000, "cached_input_tokens": 0, "output_tokens": 0}}]}
        for complete, expected in ((True, "2.0000"), (False, "—")):
            failed = dict(row, passed=False, usage_complete=complete)
            with self.subTest(complete=complete):
                result, = report.summarize([row, failed], rates)
                self.assertEqual(result[2], "1/2")
                self.assertEqual(result[-1], expected)
