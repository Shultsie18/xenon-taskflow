#!/usr/bin/env python3
"""Select or launch a paid Codex route using matched, independently graded evidence."""
from __future__ import annotations

import argparse
from collections import Counter, defaultdict
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
MANIFEST = json.loads((HERE / "routes.json").read_text())
ROUTES = MANIFEST["routes"]
CLASSES = MANIFEST["classes"]
USAGE_KEYS = ("input_tokens", "cached_input_tokens", "output_tokens")
ALIAS = {"bug-fix": "small-edit"}
QUALITY_COUNTS = ("human_interventions", "retries", "repairs")


def finite_number(value):
    return type(value) in (int, float) and math.isfinite(value)


def rate_table(rates):
    if not isinstance(rates, dict):
        raise ValueError("rates must be a JSON object")
    models = rates.get("models", rates)
    if not isinstance(models, dict):
        raise ValueError("invalid model rates")
    for model, row in models.items():
        if (not isinstance(model, str) or not isinstance(row, dict)
                or set(row) != {"input", "cached_input", "output"}
                or any(not finite_number(value) or value < 0 for value in row.values())):
            raise ValueError("invalid rates for model " + str(model))
    return models


def session_cost(session, rates):
    if not isinstance(session, dict) or not isinstance(session.get("model"), str):
        return None
    rate = rates.get(session["model"])
    usage = session.get("usage")
    if rate is None or not isinstance(usage, dict):
        return None
    if any(type(usage.get(k)) is not int or usage[k] < 0 for k in USAGE_KEYS):
        return None
    inp, cached, output = (usage[k] for k in USAGE_KEYS)
    if cached > inp or inp + output == 0:
        return None
    value = ((inp - cached) * rate["input"] + cached * rate["cached_input"]
             + output * rate["output"]) / 1_000_000
    return value if math.isfinite(value) else None


def trial_cost(trial, rates):
    """Include failed, graded or ungraded attempts when their complete usage is known."""
    sessions = trial.get("sessions")
    if (trial.get("usage_complete") is not True or trial.get("telemetry_issues")
            or not isinstance(sessions, list) or not sessions):
        return None
    for role, key in (("retry", "retries"), ("repair", "repairs")):
        count = sum(isinstance(s, dict) and s.get("role") == role for s in sessions)
        if type(trial.get(key)) is not int or trial[key] != count:
            return None
    costs = [session_cost(s, rates) for s in sessions]
    return sum(costs) if all(cost is not None for cost in costs) else None


def verified_route(trial):
    route = ROUTES[trial["route"]]
    sessions = trial.get("sessions")
    if not isinstance(sessions, list) or not sessions:
        return False
    roles = Counter()
    for session in sessions:
        if not isinstance(session, dict) or not isinstance(session.get("role"), str):
            return False
        role = session["role"]
        roles[role] += 1
        expected = ([route["model"], route["effort"]] if role in {"root", "retry", "repair"}
                    else MANIFEST["roles"].get(role))
        if expected != [session.get("model"), session.get("effort")]:
            return False
    if roles.pop("root", 0) != 1:
        return False
    roles.pop("retry", 0)
    roles.pop("repair", 0)
    expected_roles = {route["worker"]: route["count"]} if route["count"] else {}
    if roles != expected_roles:
        return False
    if route["count"] > 1 and (type(trial.get("max_parallel_workers")) is not int
                                or trial["max_parallel_workers"] < route["count"]):
        return False
    if route["worker"] == "ultra-qa":
        return trial.get("independent_qa_passed") is True
    if route["worker"] == "ultra-reviewer":
        return trial.get("independent_review_passed") is True
    return True


def grade_recorded(row):
    checks = row.get("checks", {})
    return (row.get("graded") is True and type(row.get("passed")) is bool
            and finite_number(row.get("rubric_score")) and 0 <= row["rubric_score"] <= 1
            and isinstance(checks, dict) and all(type(v) is bool for v in checks.values())
            and (not row["passed"] or (row["rubric_score"] == 1 and all(checks.values()) and not row.get("error")
                                       and row.get("exit_code", 0) == 0))
            and all(type(row.get(k)) is int and row[k] >= 0 for k in QUALITY_COUNTS))


def indexed(rows):
    index = {}
    for r in rows:
        if not all(isinstance(r.get(k), str) and r[k].strip()
                   for k in ("fixture", "run", "acceptance", "host")):
            return None
        key = (r["fixture"], r["run"])
        if key in index or r.get("stage") not in {"calibration", "holdout"}:
            return None
        index[key] = r
    return index


def digest(value):
    return value if isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value) else None


def matched_input(row):
    """Return fixture and common-task digests after validating the executed prompt."""
    full = digest(row.get("prompt_sha256"))
    if full is None:
        return None
    fixture = digest(row.get("fixture_sha256"))
    if "fixture_sha256" in row and fixture is None:
        return None
    task = digest(row.get("task_prompt_sha256", full))
    if ROUTES[row["route"]]["worker"]:
        if "task_prompt_sha256" not in row or task is None:
            return None
    elif task != full:
        return None
    return fixture, task


def spend(rows, rates):
    costs = [trial_cost(row, rates) for row in rows]
    accepted = sum(grade_recorded(row) and row["passed"] for row in rows)
    known = [cost for cost in costs if cost is not None]
    total = sum(known) if len(known) == len(rows) and rows else None
    return {"attempts": len(rows), "accepted": accepted, "known_cost": sum(known) if known else None,
            "unpriced_or_incomplete": len(rows) - len(known), "total_cost": total,
            "cost_per_accepted": total / accepted if accepted and total is not None else None}


def compare(base, candidate, rates, min_pairs, min_savings, priced):
    base_cost, cand_cost = spend(base, rates), spend(candidate, rates)
    a, b = indexed(base), indexed(candidate)
    result = {"decision": "hold", "baseline": base_cost, "candidate": cand_cost,
              "paired_complete_trials": 0, "required_trials": min_pairs,
              "fractional_savings": None}
    if a is None or b is None or set(a) != set(b) or not a:
        result["reason"] = "missing, duplicate or unmatched trials"
        return result
    pairs = [(a[key], b[key]) for key in sorted(a)]
    if any(x["acceptance"] != y["acceptance"] or x["stage"] != y["stage"]
           or matched_input(x) is None or matched_input(x) != matched_input(y) for x, y in pairs):
        result["reason"] = "fixed input, grader or trial stage mismatch"
        return result
    for x, y in pairs:
        if not all(grade_recorded(r) and verified_route(r) and trial_cost(r, rates) is not None
                   for r in (x, y)):
            result["reason"] = "incomplete accounting, grade or route evidence"
            return result
        result["paired_complete_trials"] += 1
    calibration = {matched_input(x) for x, _ in pairs if x["stage"] == "calibration"}
    holdout = {matched_input(x) for x, _ in pairs if x["stage"] == "holdout"}
    cost_a = base_cost["cost_per_accepted"]
    cost_b = cand_cost["cost_per_accepted"]
    if cost_a and cost_b is not None:
        result["fractional_savings"] = 1 - cost_b / cost_a
    if not priced:
        reason = "host-specific rate provenance missing"
    elif any(not x["passed"] or not y["passed"] or y["rubric_score"] < x["rubric_score"]
             or x["human_interventions"] or y["human_interventions"] for x, y in pairs):
        reason = "acceptance, quality or human intervention gate failed"
    elif (len(pairs) < min_pairs or sum(x["stage"] == "calibration" for x, _ in pairs) < 2
          or not holdout or not calibration.isdisjoint(holdout)):
        reason = "requires repeated calibration and an independent holdout fixture"
    elif any(trial_cost(y, rates) >= trial_cost(x, rates) for x, y in pairs):
        reason = "candidate did not reduce cost in every pair"
    elif cost_a is None or cost_b is None or (cost_b > cost_a * (1 - min_savings)
            and not math.isclose(cost_b, cost_a * (1 - min_savings), rel_tol=1e-12)):
        reason = "below the required cost advantage"
    else:
        result["decision"] = "eligible"
        reason = "passed matched quality, holdout and savings gates"
    result["reason"] = reason
    return result


def evaluate(trials, rates, min_pairs=3, min_savings=.10, host=None):
    if (type(min_pairs) is not int or min_pairs < MANIFEST["min_pairs"] or not finite_number(min_savings)
            or not MANIFEST["min_savings"] <= min_savings < 1):
        raise ValueError("thresholds may only strengthen the manifest defaults")
    if not isinstance(trials, list):
        raise ValueError("trials must be a JSON array")
    models = rate_table(rates)
    priced = bool(host and rates.get("host") == host and isinstance(rates.get("source"), str)
                  and rates["source"].strip() and isinstance(rates.get("unit"), str)
                  and rates["unit"].strip() and "models" in rates)
    groups = defaultdict(list)
    skipped = 0
    for row in trials:
        if not isinstance(row, dict) or not all(isinstance(row.get(k), str) for k in ("task", "route")):
            raise ValueError("each trial needs string task and route IDs")
        if host and row.get("host") and row["host"] != host:
            skipped += 1
            continue
        groups[ALIAS.get(row["task"], row["task"]), row["route"]].append(row)

    classes = {}
    for task, policy in CLASSES.items():
        baseline = policy["baseline"]
        comparisons = {}
        for name in policy["candidates"]:
            observations = groups[task, name]
            if observations:
                comparisons[name] = compare(groups[task, baseline], observations, models,
                                            min_pairs, min_savings, priced)
        eligible = sorted((name for name, result in comparisons.items() if result["decision"] == "eligible"),
                          key=lambda name: (comparisons[name]["candidate"]["cost_per_accepted"], name))
        classes[task] = {"baseline": baseline, "selected": eligible[0] if eligible else baseline,
                         "eligible_routes": eligible, "comparisons": comparisons}
    observed = {task: {name: spend(rows, models) for (label, name), rows in groups.items()
                       if label == task and rows} for task in sorted({key[0] for key in groups})}
    return {"host": host, "rate_provenance_bound": priced, "other_host_rows": skipped,
            "classes": classes, "observed_costs": observed}


def supports(name, packages):
    route = ROUTES[name]
    return route["worker"] != "ultra-builder" or packages >= route["count"]


def select(report, task, packages=0, surface="chat", current_model=None, current_effort=None,
           closed_answer=False):
    policy = report["classes"][task]
    baseline = policy["baseline"]
    eligible = [name for name in policy["eligible_routes"] if supports(name, packages)]
    if task == "routine-question" and not closed_answer:
        eligible = []
    preferred = eligible[0] if eligible else baseline
    chosen = preferred
    if surface == "chat":
        possible = [r for r in [*eligible, baseline]
                    if (ROUTES[r]["model"], ROUTES[r]["effort"]) == (current_model, current_effort)]
        chosen = possible[0] if possible else None
    route = ROUTES[chosen] if chosen else None
    return {"task_class": task, "surface": surface, "selected_route": chosen,
            "preferred_fresh_route": preferred, "evidence_host": report["host"],
            "selection": "measured" if chosen in eligible else "policy fallback" if chosen else "current root unverified or unmatched",
            "model": route["model"] if route else current_model, "effort": route["effort"] if route else current_effort,
            "instruction": (route or ROUTES[baseline])["instruction"],
            "comparisons": policy["comparisons"]}


def load_inputs(args):
    evidence = args.evidence_dir
    if evidence is None and not (args.trials or args.rates) and (HERE / "evidence").is_dir():
        evidence = HERE / "evidence"
    if evidence and (args.trials or args.rates):
        raise ValueError("use an evidence directory or individual files")
    if bool(args.trials) != bool(args.rates):
        raise ValueError("provide both trials and rates")
    if not evidence and not args.trials:
        return [], {}
    trials = evidence / "trials.json" if evidence else args.trials
    rates = evidence / "rates.json" if evidence else args.rates
    return json.loads(trials.read_text()), json.loads(rates.read_text())


def add_inputs(parser):
    parser.add_argument("--trials", type=Path)
    parser.add_argument("--rates", type=Path)
    parser.add_argument("--evidence-dir", type=Path, default=os.environ.get("ULTRA_ROUTING_EVIDENCE"))
    parser.add_argument("--host", default=os.environ.get("ULTRA_ROUTING_HOST"))
    parser.add_argument("--min-pairs", type=int, default=MANIFEST["min_pairs"])
    parser.add_argument("--min-savings", type=float, default=MANIFEST["min_savings"])


def cli_host(executable):
    version = subprocess.run([executable, "--version"], capture_output=True, text=True, timeout=10)
    match = re.fullmatch(r"codex(?:-cli)?\s+(\d+\.\d+\.\d+(?:[-+.][\w.-]+)?)", version.stdout.strip())
    return "codex-desktop-cli-" + match[1] if version.returncode == 0 and match else None


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    evaluate_cmd = commands.add_parser("evaluate", help="Compare evidence by task class")
    add_inputs(evaluate_cmd)
    evaluate_cmd.add_argument("--output", type=Path)
    select_cmd = commands.add_parser("select", help="Print the next route")
    launch = commands.add_parser("launch", help="Run a fresh Codex CLI task in the current directory")
    for cmd in (select_cmd, launch):
        add_inputs(cmd)
        cmd.add_argument("--task-class", choices=sorted(CLASSES), required=True)
        cmd.add_argument("--independent-packages", type=int, default=0)
        cmd.add_argument("--require-qa", action="store_true", help="Apply the release-critical gate")
        cmd.add_argument("--closed-answer", action="store_true",
                         help="Simple technical question with one directly checkable integer answer")
    select_cmd.add_argument("--surface", choices=("chat", "cli"), default="chat")
    select_cmd.add_argument("--current-model")
    select_cmd.add_argument("--current-effort")
    launch.add_argument("--codex", default="codex")
    prompt_source = launch.add_mutually_exclusive_group(required=True)
    prompt_source.add_argument("--prompt")
    prompt_source.add_argument("--prompt-file", type=Path)
    args = parser.parse_args(argv)
    try:
        trials, rates = load_inputs(args)
        if args.command == "launch":
            actual_host = cli_host(args.codex)
            if args.host and actual_host != args.host:
                raise ValueError("requested evidence host does not match the selected Codex CLI")
            args.host = actual_host
        report = evaluate(trials, rates, args.min_pairs, args.min_savings, args.host)
        if args.command == "evaluate":
            output = json.dumps(report, indent=2) + "\n"
            if args.output:
                args.output.write_text(output)
            print(output, end="")
            return 0
        if args.independent_packages < 0:
            raise ValueError("independent packages must be nonnegative")
        task = "release-critical" if args.require_qa else args.task_class
        selection = select(report, task, args.independent_packages, getattr(args, "surface", "cli"),
                           getattr(args, "current_model", None), getattr(args, "current_effort", None),
                           args.closed_answer)
        if args.command == "select":
            print(json.dumps(selection, indent=2))
            return 0
        prompt = args.prompt if args.prompt_file is None else args.prompt_file.read_text()
        if not prompt.strip():
            raise ValueError("empty task prompt")
        command = [args.codex, "exec", "--model", selection["model"], "-c",
                   'model_reasoning_effort=' + json.dumps(selection["effort"]), "-"]
        print("Launching " + selection["selected_route"], file=sys.stderr)
        request = ("Ultra-Optimized fresh CLI route " + selection["selected_route"] +
                   ". Route already selected.\n" + selection["instruction"] + "\n\nUser task\n" + prompt)
        return subprocess.run(command, input=request, text=True).returncode
    except (OSError, ValueError, OverflowError, subprocess.TimeoutExpired) as error:
        parser.error(str(error))


if __name__ == "__main__":
    sys.exit(main())
