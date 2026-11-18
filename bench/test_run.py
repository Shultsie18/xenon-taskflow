import contextlib
import io
import json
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
        with self.assertRaises(SystemExit):
            run.parse_args(["--dry-run", "--limit", "4"])


if __name__ == "__main__":
    unittest.main()
