"""Print a Markdown summary of the released trials, including unsuccessful attempts."""
import argparse
from collections import defaultdict
import json
from pathlib import Path
from statistics import median

from optimize import trial_cost

EVIDENCE = Path(__file__).resolve().parents[1] / ".agents/skills/ultra-optimized/scripts/evidence"


def summarize(rows, rates):
    groups = defaultdict(list)
    for row in rows:
        groups[(row["task"], row["route"])].append(row)
    for (task, route), attempts in sorted(groups.items()):
        accepted = sum(row.get("graded") is True and row.get("passed") is True for row in attempts)
        costs = [trial_cost(row, rates) for row in attempts]
        known = [cost for cost in costs if cost is not None]
        complete = len(known)
        credit_cell = f"{sum(known)/accepted:.4f}" if accepted and complete == len(attempts) else "—"
        seconds = [r.get("latency_seconds", r.get("elapsed_seconds")) for r in attempts]
        time_cell = f"{median(seconds):.1f}" if all(isinstance(t, (int, float)) for t in seconds) else "—"
        yield task, route, f"{accepted}/{len(attempts)}", f"{complete}/{len(attempts)}", time_cell, credit_cell


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trials", type=Path, default=EVIDENCE/"trials.json")
    parser.add_argument("--rates", type=Path, default=EVIDENCE/"rates.json")
    args = parser.parse_args()
    trials = json.loads(args.trials.read_text())
    rates = json.loads(args.rates.read_text())["models"]
    print("| Task | Route | Accepted | Metered | Median seconds | Credits per accepted task |")
    print("| --- | --- | ---: | ---: | ---: | ---: |")
    for cells in summarize(trials, rates):
        print("| " + " | ".join(cells) + " |")


if __name__ == "__main__":
    main()
