"""Offline checks for the Nexus comparison harness and checked-in trial evidence."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import nexus_swarm as nexus


def event(kind, payload, seconds=0):
    return {"type": kind, "payload": payload, "timestamp": f"2026-11-30T14:00:{seconds:02}+00:00"}


def stream(name, started, completed, tokens):
    root = name == "/root"
    model, effort = nexus.EXPECTED_SETTINGS["root" if root else "nexus-builder"]
    source = "cli" if root else {"subagent": {"thread_spawn": {
        "agent_role": "nexus-builder", "agent_path": name,
    }}}
    usage = {
        "input_tokens": tokens, "cached_input_tokens": 0, "output_tokens": 0,
        "reasoning_output_tokens": 0, "total_tokens": tokens,
    }
    return [
        event("session_meta", {"source": source}),
        event("turn_context", {"model": model, "effort": effort}),
        event("event_msg", {"type": "task_started"}, started),
        event("event_msg", {"type": "token_count", "info": {"total_token_usage": usage}}),
        event("token_usage_record", {}),
        event("event_msg", {"type": "task_complete"}, completed),
    ]


class NexusSwarmTests(unittest.TestCase):
    def test_telemetry_keeps_worker_identity_and_intervals_from_each_stream(self):
        rows = nexus.telemetry({
            "team": stream("/root/team_totals", 1, 12, 11),
            "root": stream("/root", 0, 14, 23),
            "windows": stream("/root/item_windows", 4, 11, 17),
        })
        self.assertEqual([row["task_name"] for row in rows], [
            "/root", "/root/item_windows", "/root/team_totals",
        ])
        self.assertEqual([row["usage"]["input_tokens"] for row in rows], [23, 17, 11])
        self.assertEqual(nexus.builders_overlap(rows), 7)

    def test_missing_completion_does_not_count_as_overlap(self):
        rows = nexus.telemetry({
            "team": stream("/root/team_totals", 1, 12, 11)[:-1],
            "windows": stream("/root/item_windows", 4, 11, 17),
        })
        self.assertIsNone(nexus.builders_overlap(rows))

    def test_external_grade_rejects_missing_or_symlinked_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            subprocess.run(["git", "init", "-q", str(work)], check=True)
            original = nexus.seed(work)
            (work / "team_totals").rename(work / "other")
            (work / "team_totals").symlink_to(work / "other", target_is_directory=True)
            with patch.object(nexus.fixtures, "grade", return_value={"independent_oracle": True}) as grade:
                checks = nexus.grade(work, original, None)
            self.assertFalse(checks["team_totals.scope"])
            self.assertFalse(checks["workspace_scope"])
            self.assertEqual(grade.call_count, 1)

    def test_published_usage_and_prices_reconcile(self):
        root = nexus.run.ROOT / "demos"
        control = json.loads((root / "NEXUS-direct.json").read_text())
        swarm = json.loads((root / "NEXUS-swarm.json").read_text())
        for key in ("client", "task_prompt_sha256", "fixture_sha256"):
            self.assertEqual(control[key], swarm[key])
        for row in (control, swarm):
            self.assertTrue(row["accepted"])
            self.assertTrue(row["usage_complete"])
            priced = [session for session in row["sessions"] if session.get("usage")]
            priced.extend(row.get("child_usage_records", []))
            costs = [nexus.optimize.session_cost(session, row["standard_rates"]["models"]) for session in priced]
            self.assertEqual(row["estimated_standard_credits"], round(sum(costs), 6))
        self.assertEqual(swarm["max_parallel_workers"], 2)
        self.assertEqual(nexus.builders_overlap(swarm["sessions"]), swarm["builder_overlap_seconds"])
        self.assertGreater(swarm["estimated_standard_credits"], control["estimated_standard_credits"])


if __name__ == "__main__":
    unittest.main()
