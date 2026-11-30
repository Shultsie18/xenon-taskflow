import contextlib
import io
import json
import unittest
from pathlib import Path

import routing


class RoutingTests(unittest.TestCase):
    def test_swarm_requires_two_scouts_and_same_answer_as_direct(self):
        swarm, direct = routing.CASES["swarm"], routing.CASES["batch-direct"]
        self.assertEqual(swarm.answer, direct.answer)
        self.assertEqual(swarm.files, direct.files)
        answer = {"answer": swarm.answer, "evidence": swarm.evidence}
        evidence = {"worker_observation": True, "workers": [{"role": "ultra-scout"}]}
        self.assertFalse(routing.checks_for(swarm, answer, evidence, True, True)["routing"])
        evidence["workers"].append({"role": "ultra-scout"})
        evidence["completed_workers"] = 2
        self.assertTrue(all(routing.checks_for(swarm, answer, evidence, True, True).values()))

    def test_free_dry_run_uses_luna_and_tests_direct_routing(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(routing.main(["--dry-run", "--mode", "free"]), 0)
        plan = json.loads(output.getvalue())
        self.assertEqual(plan["root_model"], "gpt-6-luna")
        self.assertEqual([case["agents_disabled"] for case in plan["planned"]], [False, True])

    def test_routine_and_fallback_require_observed_zero_workers(self):
        for name in ("routine", "fallback"):
            case = routing.CASES[name]
            answer = {"answer": case.answer, "evidence": case.evidence}
            self.assertTrue(all(routing.checks_for(case, answer, {"workers": [], "worker_observation": True}, False, True).values()))
            self.assertFalse(routing.checks_for(case, answer, {"workers": []}, False, True)["routing"])

    def test_correct_verdict_does_not_imply_independent_evidence(self):
        case = routing.CASES["fallback"]
        checks = routing.checks_for(case, {"answer": "HOLD", "evidence": "completed"},
                                    {"workers": [], "worker_observation": True}, False, True)
        self.assertTrue(checks["answer"])
        self.assertFalse(checks["evidence_status"])

    def test_role_choice_comes_from_session_evidence(self):
        for name in ("delegation", "qa"):
            case = routing.CASES[name]
            answer = {"answer": case.answer, "evidence": case.evidence}
            usage = {"workers": [{"role": case.role}], "worker_observation": True}
            self.assertFalse(routing.checks_for(case, answer, usage, True, True)["routing"])
            usage["completed_workers"] = 1
            self.assertTrue(all(routing.checks_for(case, answer, usage, True, True).values()))
            usage["workers"] = [{"role": "ultra-builder"}]
            self.assertFalse(routing.checks_for(case, answer, usage, True, True)["routing"])

    def test_wait_can_identify_a_child_without_counting_as_spawn(self):
        raw = '\n'.join(json.dumps(event) for event in (
            {"type": "thread.started", "thread_id": "root"},
            {"type": "item.completed", "item": {"type": "collab_tool_call", "tool": "wait",
             "status": "completed", "receiver_thread_ids": ["child"]}},
        ))
        self.assertEqual(routing.read_events(raw), ("root", {"child"}, False))

    def test_disabled_case_turns_off_agents_in_host_config(self):
        options = routing.agent_args(False)
        self.assertIn("agents.enabled=false", options)
        self.assertNotIn("--enable", options)

    def test_dry_run_and_saved_replay_are_free_of_model_calls(self):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(routing.main(["--dry-run"]), 0)
        self.assertEqual(len(json.loads(output.getvalue())["planned"]), 4)
        report = routing.replay(Path(__file__).resolve().parents[1] / "demos" / "results.json")
        self.assertEqual(report["mode"], "replay")
        self.assertEqual(sum(trial["passed"] for trial in report["trials"]), 3)

    def test_markdown_preserves_observed_roles_and_failure(self):
        evidence = Path(__file__).resolve().parents[1] / "demos" / "results.json"
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(routing.main(["--replay", str(evidence), "--format", "markdown"]), 0)
        table = output.getvalue()
        self.assertIn("Recorded routing demo (replay)", table)
        self.assertIn("| routine | Pass | None |", table)
        self.assertIn("| delegation | Pass | `ultra-scout` |", table)
        self.assertIn("| fallback | Fail | `ultra-qa` |", table)
        self.assertIn("78,997 / 458", table)


if __name__ == "__main__":
    unittest.main()
