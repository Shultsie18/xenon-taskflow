import contextlib
from copy import deepcopy
from hashlib import sha256
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from optimize import SCRIPTS, evaluate, main as benchmark_main, select, trial_cost
from selector import CLASSES, main

HOST = "codex-desktop-cli-1.2.3"
ASTRA, SOL, LUNA = "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6-luna"
RATES = {"host": HOST, "source": "unit-test fixture", "unit": "test units per million",
         "models": {m: {"input": p, "cached_input": p / 10, "output": p * 2}
                    for m, p in ((ASTRA, 10), (SOL, 2), (LUNA, 1))}}


def session(model, role="root", effort="low", inp=100000):
    return {"model": model, "role": role, "effort": effort,
            "usage": {"input_tokens": inp, "cached_input_tokens": 100, "output_tokens": 1000}}


def trial(route, model, i, task="debugging"):
    fixture = "setup" if i < 2 else "unseen"
    return {"task": task, "fixture": fixture, "run": str(i), "host": HOST, "route": route,
            "fixture_sha256": sha256(fixture.encode()).hexdigest(), "acceptance": "external-v1",
            "prompt_sha256": sha256(b"same work").hexdigest(),
            "stage": "calibration" if i < 2 else "holdout", "graded": True, "passed": True,
            "usage_complete": True, "rubric_score": 1, "human_interventions": 0, "repairs": 0,
            "retries": 0, "sessions": [session(model)]}


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.rows = ([trial("astra-direct", ASTRA, i) for i in range(3)]
                     + [trial("sol-direct", SOL, i) for i in range(3)])

    def report(self, rows=None, rates=None):
        return evaluate(self.rows if rows is None else rows, RATES if rates is None else rates, host=HOST)

    def decision(self, rows):
        return self.report(rows)["classes"]["debugging"]["comparisons"]["sol-direct"]

    def test_matched_winner_and_chat_model_lock(self):
        report = self.report()
        self.assertEqual(select(report, "debugging", surface="cli")["selected_route"], "sol-direct")
        self.assertIsNone(select(report, "debugging")["selected_route"])
        current = select(report, "debugging", current_model=ASTRA, current_effort="low")
        self.assertEqual(current["selected_route"], "astra-direct")
        self.assertEqual(current["preferred_fresh_route"], "sol-direct")
        self.assertEqual(select(report, "reasoning", surface="cli")["selected_route"], "astra-direct")
        self.assertAlmostEqual(self.decision(self.rows)["fractional_savings"], .8)

    def test_host_bound_provenance_and_threshold_floors(self):
        for host, rates in ((None, RATES), (HOST, RATES["models"]), ("elsewhere", RATES),
                            (HOST, {**RATES, "unit": ""})):
            report = evaluate(self.rows, rates, host=host)
            self.assertFalse(report["classes"]["debugging"]["eligible_routes"])
        for n, s in ((2, .1), (3, .09), (3, float("nan"))):
            with self.assertRaises(ValueError):
                evaluate(self.rows, RATES, n, s, HOST)
        with self.assertRaises(ValueError):
            self.report(rates={"foo": {"input": float("inf"), "output": 1, "cached_input": 0}})

    def test_unmatched_duplicate_and_too_few(self):
        for rows in (self.rows + [self.rows[-1]], self.rows[1:], self.rows[:-1],
                     [self.rows[0], self.rows[3]]):
            self.assertEqual(self.decision(rows)["decision"], "hold")

    def test_bad_evidence_never_promotes(self):
        overrides = [
            {"usage_complete": False}, {"passed": False}, {"graded": False},
            {"stage": "calibration"}, {"fixture_sha256": "b" * 64}, {"acceptance": "easier-v1"},
            {"rubric_score": .75}, {"human_interventions": 1}, {"retries": None},
            {"checks": {"regressions": False}}, {"error": "timeout"}, {"exit_code": 1},
            {"sessions": [session(ASTRA)]}, {"sessions": [session(SOL, effort="high")]},
            {"sessions": [session(SOL), session(LUNA, "ultra-builder", "high")]},
            {"sessions": [{"model": SOL, "role": "root", "effort": "low", "usage": {}}]},
            {"sessions": [{"model": SOL, "role": "root", "effort": "low", "usage":
                           {"input_tokens": 2, "cached_input_tokens": 3, "output_tokens": 4}}]},
            {"host": ""}, {"telemetry_issues": ["missing descendant"]},
        ]
        for changes in overrides:
            with self.subTest(changes=changes):
                rows = deepcopy(self.rows)
                rows[-1].update(changes)
                self.assertEqual(self.decision(rows)["decision"], "hold")

    def test_copied_holdout_and_inconsistent_savings(self):
        rows = deepcopy(self.rows)
        for row in rows:
            row["fixture_sha256"] = "f" * 64
        self.assertEqual(self.decision(rows)["decision"], "hold")
        rows = deepcopy(self.rows)
        rows[-1]["sessions"] = [session(SOL, inp=620000)]
        result = self.decision(rows)
        self.assertGreater(result["fractional_savings"], .10)
        self.assertEqual(result["decision"], "hold")

    def test_direct_trials_require_same_executed_prompt_with_identical_files(self):
        for variant in ({"prompt_sha256": "b" * 64}, {"prompt_sha256": None},
                        {"prompt_sha256": "b" * 64, "task_prompt_sha256": self.rows[0]["prompt_sha256"]}):
            rows = deepcopy(self.rows)
            for candidate in rows[3:]:
                candidate.update(variant)
            self.assertEqual(self.decision(rows)["decision"], "hold")

    def test_zero_scores_on_all_accepted_rows_cannot_promote(self):
        for row in self.rows:
            row["rubric_score"] = 0
        self.assertEqual(self.decision(self.rows)["decision"], "hold")

    def test_failed_attempt_is_priced_and_missing_usage_is_unknown(self):
        row = self.rows[-1]
        cost = trial_cost(row, RATES["models"])
        row.update(passed=False, graded=False)
        self.assertEqual(trial_cost(row, RATES["models"]), cost)
        observed = self.decision(self.rows)["candidate"]
        self.assertEqual(observed["cost_per_accepted"], observed["total_cost"] / 2)
        row["usage_complete"] = False
        observed = self.decision(self.rows)["candidate"]
        self.assertIsNone(observed["cost_per_accepted"])
        self.assertGreater(observed["known_cost"], 0)

    def test_retry_and_repair_usage(self):
        row = self.rows[-1]
        row["sessions"] += [session(SOL, "retry", inp=1000000), session(SOL, "repair")]
        row.update(repairs=1, retries=1)
        observed = self.decision(self.rows)
        self.assertEqual(observed["reason"], "candidate did not reduce cost in every pair")
        self.assertGreater(observed["candidate"]["total_cost"], 2)
        row["retries"] = 0
        self.assertEqual(self.decision(self.rows)["reason"], "incomplete accounting, grade or route evidence")
        row.update(sessions=[session(SOL)], retries=3, repairs=0)
        self.assertEqual(self.decision(self.rows)["decision"], "hold")

    def test_workers_need_full_cost_and_actual_parallelism(self):
        rows = [trial("astra-direct", ASTRA, i, "multi-file") for i in range(3)]
        for i in range(3):
            r = trial("astra-two-workers", ASTRA, i, "multi-file")
            r["sessions"] = [session(ASTRA, inp=1000),
                             session(LUNA, "ultra-builder", "high"), session(LUNA, "ultra-builder", "high")]
            r["max_parallel_workers"] = 2
            r["task_prompt_sha256"] = r["prompt_sha256"]
            r["prompt_sha256"] = sha256(b"same work + two builder instructions").hexdigest()
            rows.append(r)
        report = self.report(rows)
        self.assertEqual(select(report, "multi-file", packages=2, surface="cli")["selected_route"], "astra-two-workers")
        self.assertEqual(select(report, "multi-file", packages=1, surface="cli")["selected_route"], "astra-direct")
        for override in ({"max_parallel_workers": 1}, {"sessions": rows[-1]["sessions"][:-1]},
                         {"usage_complete": False}, {"task_prompt_sha256": None},
                         {"task_prompt_sha256": "a" * 64}, {"prompt_sha256": None}):
            modified = deepcopy(rows)
            modified[-1].update(override)
            self.assertFalse(self.report(modified)["classes"]["multi-file"]["eligible_routes"])

    def test_release_qa_both_arms_and_unknown_root_holds(self):
        rows = []
        for route, model in (("astra-astra-qa", ASTRA), ("sol-astra-qa", SOL)):
            for i in range(3):
                r = trial(route, model, i, "release-critical")
                r["sessions"].append(session(ASTRA, "ultra-qa", "high"))
                r["task_prompt_sha256"] = r["prompt_sha256"]
                r["independent_qa_passed"] = True
                rows.append(r)
        self.assertEqual(self.report(rows)["classes"]["release-critical"]["selected"], "sol-astra-qa")
        rows[0]["independent_qa_passed"] = False
        report = self.report(rows)
        self.assertEqual(report["classes"]["release-critical"]["selected"], "astra-astra-qa")
        locked = select(report, "release-critical", current_model="other")
        self.assertIsNone(locked["selected_route"])
        self.assertIn("ultra-qa", locked["instruction"])
        self.assertEqual(set(CLASSES), {"routine-question","small-edit","multi-file","debugging","refactor",
                                       "reasoning","release-critical","qa"})

    def test_packaged_questions_require_explicit_scope_and_same_host(self):
        data = SCRIPTS / "evidence"
        rates = json.loads((data / "rates.json").read_text())
        report = evaluate(json.loads((data / "trials.json").read_text()), rates, host=rates["host"])
        sel = dict(task="routine-question", surface="cli")
        self.assertEqual(select(report, **sel)["selected_route"], "astra-direct")
        result = select(report, closed_answer=True, **sel)
        self.assertEqual(result["selected_route"], "luna-direct")
        self.assertEqual(result["comparisons"]["luna-direct"]["paired_complete_trials"], 4)

    def test_launch_selects_observed_binary_and_forwards_stdin_and_exit(self):
        with tempfile.TemporaryDirectory() as tmp:
            paths = [Path(tmp) / n for n in ("t.json", "r.json")]
            for path, obj in zip(paths, (self.rows, RATES)):
                path.write_text(json.dumps(obj))
            base = ["--task-class", "debugging", "--codex", "/test/codex", "--prompt", "test $HOME",
                    "--trials", str(paths[0]), "--rates", str(paths[1])]
            with patch("selector.subprocess.run", side_effect=[
                subprocess.CompletedProcess([], 0, "codex-cli 1.2.3\n"), subprocess.CompletedProcess([], 7)
            ]) as runner, contextlib.redirect_stderr(io.StringIO()):
                code = main(["launch", *base])
            self.assertEqual(code, 7)
            argv = runner.call_args.args[0]
            self.assertEqual(argv, ["/test/codex", "exec", "--model", SOL, "-c", 'model_reasoning_effort="low"', "-"])
            self.assertIn("Route already selected.", runner.call_args.kwargs["input"])
            self.assertTrue(runner.call_args.kwargs["input"].endswith("test $HOME"))
            with patch("selector.subprocess.run", return_value=subprocess.CompletedProcess([], 0, "codex-cli 1.2.4")), \
                    contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
                main(["launch", *base, "--host", HOST])
            with contextlib.redirect_stdout(io.StringIO()) as output:
                benchmark_main(["--trials", str(paths[0]), "--rates", str(paths[1]), "--host", HOST])
            self.assertEqual(json.loads(output.getvalue())["classes"]["debugging"]["selected"], "sol-direct")


if __name__ == "__main__":
    unittest.main()
