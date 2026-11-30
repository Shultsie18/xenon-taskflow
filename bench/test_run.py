import contextlib
import io
import json
import subprocess
import unittest
from pathlib import Path
from unittest import mock

import run


class ParseEventsTests(unittest.TestCase):
    def test_reads_turn_usage_and_counts_observed_tools_once(self):
        output = "\n".join(
            (
                json.dumps(
                    {
                        "type": "turn.completed",
                        "usage": {
                            "input_tokens": 80,
                            "cached_input_tokens": 20,
                            "output_tokens": 12,
                            "total_tokens": 92,
                        },
                    }
                ),
                json.dumps(
                    {
                        "type": "item.started",
                        "item": {"id": "cmd-1", "type": "command_execution"},
                    }
                ),
                json.dumps(
                    {
                        "type": "item.completed",
                        "item": {"id": "cmd-1", "type": "command_execution"},
                    }
                ),
                "progress that is not JSON",
            )
        )
        parsed = run.parse_json_events(output)
        self.assertEqual(parsed["usage"]["input_tokens"], 80)
        self.assertEqual(parsed["usage"]["cached_input_tokens"], 20)
        self.assertEqual(parsed["observed_item_counts"], {"command_execution": 1})
        self.assertEqual(parsed["malformed_json_lines"], 1)

    def test_missing_usage_is_reported_as_missing(self):
        self.assertIsNone(run.parse_json_events('{"type":"turn.completed"}') ["usage"])


class FixtureGradeTests(unittest.TestCase):
    def test_public_gate_requires_executed_regression_tests(self):
        for output, expected in (("Ran 3 tests\nOK\n", False), ("Ran 4 tests\nOK (skipped=1)\n", False), ("Ran 4 tests\nOK\n", True)):
            with self.subTest(output=output):
                response = subprocess.CompletedProcess([], 0, '', output)
                with mock.patch.object(run, "run_sandboxed", return_value=response):
                    self.assertEqual(run.run_unit_tests(Path('/tmp'), minimum=4)["passed"], expected)

    def test_rollup_grader_checks_output_and_input_preservation(self):
        correct = [[expected, True] for _, _, expected in run.rollup.VECTORS]
        with mock.patch.object(run, "run_sandboxed", return_value=subprocess.CompletedProcess([], 0, json.dumps(correct))):
            self.assertTrue(run.grade_fixture(Path("/tmp"), fixture="rollup")["passed"])
        correct[0][1] = False
        with mock.patch.object(run, "run_sandboxed", return_value=subprocess.CompletedProcess([], 0, json.dumps(correct))):
            result = run.grade_fixture(Path("/tmp"), fixture="rollup")
        self.assertFalse(result["passed"])
        self.assertEqual(result["checks"], [False, True, True, True, True, True])

    def test_rollup_grader_does_not_accept_a_self_reported_pass(self):
        response = subprocess.CompletedProcess([], 0, '{"passed":true}')
        with mock.patch.object(run, "run_sandboxed", return_value=response):
            self.assertFalse(run.grade_fixture(Path("/tmp"), fixture="rollup")["passed"])

    def test_grade_fails_closed_when_sandbox_cannot_run(self):
        with (
            mock.patch.object(Path, "is_file", return_value=True),
            mock.patch.object(run, "run_sandboxed", side_effect=RuntimeError("sandbox unavailable")),
        ):
            grade = run.grade_fixture(Path("/tmp"))
        self.assertFalse(grade["passed"])
        self.assertIn("sandbox unavailable", grade["error"])

    def test_sandbox_profile_denies_by_default_and_limits_writes(self):
        profile = run.macos_sandbox_profile(Path("/tmp/fixture"))
        resolved_fixture = Path("/tmp/fixture").resolve()
        self.assertIn("(deny default)", profile)
        self.assertIn(f'(allow file-write* (subpath "{resolved_fixture}"))', profile)
        self.assertIn("file-map-executable", profile)


class CliPlanTests(unittest.TestCase):
    def test_paired_plan_keeps_both_runs_on_the_same_astra_model(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            code = run.main(["--dry-run", "--fixture", "rollup", "--baseline-policy", "old.md", "--root-only"])
        plan = json.loads(output.getvalue())
        self.assertEqual(code, 0)
        self.assertEqual(plan["fixture"], "rollup")
        self.assertTrue(plan["root_only"])
        self.assertEqual([trial["name"] for trial in plan["trials"]], ["astra-baseline", "astra-ultra"])
        for trial in plan["trials"]:
            self.assertEqual(trial["model"], "gpt-6.2-astra")
            self.assertTrue(trial["use_ultra_policy"])

    def test_dry_run_describes_three_trials_without_execution(self):
        output = io.StringIO()
        with mock.patch.object(run, "DEFAULT_CODEX", None), contextlib.redirect_stdout(output):
            status = run.main(["--dry-run"])
        plan = json.loads(output.getvalue())
        self.assertEqual(status, 0)
        self.assertEqual(plan["codex"], "not resolved in this environment")
        self.assertEqual(len(plan["trials"]), 3)
        self.assertEqual(plan["caps"]["maximum_codex_exec_trials"], 3)
        self.assertEqual([trial["model"] for trial in plan["trials"]], [
            "gpt-6.2-astra",
            "gpt-6.2-astra",
            "gpt-6.2-sol",
        ])

    def test_trial_limit_cannot_exceed_three(self):
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            run.parse_args(["--dry-run", "--limit", "4"])


if __name__ == "__main__":
    unittest.main()
