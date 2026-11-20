#!/usr/bin/env python3
"""Fail-closed cost-per-accepted-task benchmark evaluator (offline)."""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path

FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens")

def session_cost(session, rates):
    rate = rates.get(session.get("model"))
    usage = session.get("usage")
    if rate is None or not isinstance(usage, dict):
        return None
    if any(type(usage.get(k)) is not int for k in FIELDS):
        return None
    inp, cached, output = (usage[k] for k in FIELDS)
    if min(inp, cached, output) < 0 or cached > inp:
        return None
    return ((inp-cached)*rate["input"]+cached*rate["cached_input"]+output*rate["output"])/1_000_000

def trial_cost(trial, rates):
    if trial.get("usage_complete") is not True or trial.get("graded") is not True:
        return None
    sessions = trial.get("sessions")
    if not isinstance(sessions, list) or not sessions:
        return None
    costs = [session_cost(s, rates) for s in sessions]
    return sum(costs) if all(x is not None for x in costs) else None

def evaluate(trials, rates, min_pairs=3, min_savings=0.10):
    if min_pairs < 2 or not 0 <= min_savings < 1:
        raise ValueError("invalid thresholds")
    grouped = defaultdict(list)
    for trial in trials:
        if not isinstance(trial, dict):
            raise ValueError("trials must be objects")
        if not all(isinstance(trial.get(k), str) and trial[k] for k in ("route", "task", "run")):
            raise ValueError("missing route/task/run")
        grouped[trial["route"]].append(trial)
    baseline = grouped.get("astra-direct", [])
    anchor = {(r["task"], r["run"]): r for r in baseline}
    comparisons = {}
    for name, rows in sorted(grouped.items()):
        if name == "astra-direct":
            continue
        candidate = {(r["task"], r["run"]): r for r in rows}
        keys = sorted(set(anchor) & set(candidate))
        pairs = [(anchor[k], candidate[k]) for k in keys]
        incomplete = (len(anchor) != len(baseline) or len(candidate) != len(rows)
                      or set(anchor) != set(candidate))
        observed = []
        for a, b in pairs:
            ca, cb = trial_cost(a, rates), trial_cost(b, rates)
            if ca is None or cb is None:
                incomplete = True
            else:
                observed.append((a, b, ca, cb))
        n = len(observed)
        baseline_passes = sum(a.get("passed") is True for a, _, _, _ in observed)
        candidate_passes = sum(b.get("passed") is True for _, b, _, _ in observed)
        mean_a = sum(a for _, _, a, _ in observed)/n if n else None
        mean_b = sum(b for _, _, _, b in observed)/n if n else None
        saving = 1-mean_b/mean_a if mean_a and mean_b is not None else None
        quality = baseline_passes == candidate_passes == n
        promoted = n >= min_pairs and not incomplete and quality and saving is not None and saving >= min_savings
        comparisons[name] = {
            "decision": "eligible" if promoted else "hold",
            "paired_complete_trials": n, "required_trials": min_pairs,
            "baseline_passes": baseline_passes, "candidate_passes": candidate_passes,
            "baseline_mean_cost": mean_a, "candidate_mean_cost": mean_b,
            "fractional_savings": saving,
            "reason": ("passed acceptance and cost gates" if promoted else
                       "missing or duplicate usage evidence" if incomplete else
                       "too few paired trials" if n < min_pairs else
                       "acceptance failure" if not quality else "insufficient savings"),
        }
    return {"baseline":"astra-direct", "default":"astra-direct",
            "eligible_routes":sorted(k for k,v in comparisons.items() if v["decision"]=="eligible"),
            "comparisons":comparisons,
            "note":"Candidate eligibility is for matched task classes, not an automatic global model switch."}

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=Path, required=True)
    parser.add_argument("--rates", type=Path, required=True)
    parser.add_argument("--min-pairs", type=int, default=3)
    parser.add_argument("--min-savings", type=float, default=.10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)
    try:
        trials = json.loads(args.trials.read_text())
        rates = json.loads(args.rates.read_text())
        if not isinstance(trials, list) or not isinstance(rates, dict):
            raise ValueError("trials must be a list and rates a model map")
        for r in rates.values():
            if not isinstance(r, dict) or set(r) != {"input","cached_input","output"} or any(
                type(x) not in (int,float) or not math.isfinite(x) or x < 0 for x in r.values()
            ):
                raise ValueError("invalid rates")
        result = evaluate(trials, rates, args.min_pairs, args.min_savings)
    except (OSError, ValueError, TypeError, KeyError) as error:
        parser.error(str(error))
    output = json.dumps(result, indent=2)+"\n"
    if args.output:
        args.output.write_text(output)
    print(output, end="")

if __name__ == "__main__":
    main()
