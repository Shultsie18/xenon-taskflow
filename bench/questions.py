"""Matched read-only CLI trials on routine programming questions; results contain no session logs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import time

import routing
import routing_usage
import run

MODELS = {"astra-direct": "gpt-6.2-astra", "sol-direct": "gpt-6.2-sol", "luna-direct": "gpt-6-luna"}
# The cases and expected answers are fixed before running either model.
CASES = {
    "slice": ("calibration", "What does len('banana'[1:5:2]) return in Python 3?", "2"),
    "coalesce": ("calibration", "In SQL, what integer does COALESCE(NULL, 0, 7) return?", "0"),
    "truth": ("holdout", "What integer does Python 3 return for sum(map(bool, [0, '0', [], [0], None]))?", "2"),
    "offset": ("holdout", "What integer does bytes.fromhex('202a01')[1] return in Python 3?", "42"),
}


def model_contexts(files):
    observed = set()
    try:
        for path in files:
            if path.is_symlink():
                return set()
            with path.open(encoding="utf-8") as stream:
                for line in stream:
                    event = json.loads(line)
                    if event["type"] == "turn_context":
                        context = event["payload"]
                        if not all(isinstance(context.get(key), str) for key in ("model", "effort")):
                            return set()
                        observed.add((context["model"], context["effort"]))
    except (OSError, ValueError, KeyError, TypeError):
        return set()
    return observed


def measure(codex, route, fixture, repeat, version):
    model = MODELS[route]
    effort = "high" if route == "luna-direct" else "low"
    stage, question, expected = CASES[fixture]
    prompt = question + " Reply with the integer alone."
    with tempfile.TemporaryDirectory(prefix="routine-trial-") as tmp:
        scratch = Path(tmp).resolve()
        workspace, home = scratch / "question", scratch / "client"
        workspace.mkdir()
        home.mkdir()
        run.prepare_isolated_codex_home(home)
        args = [codex, "-c", f'model_reasoning_effort="{effort}"',
                "-c", "features.apps=false", "-c", "features.plugins=false",
                "-c", "shell_environment_policy.inherit=none", "--ask-for-approval", "never",
                *routing.agent_args(False), "exec", "--json", "--model", model,
                "--sandbox", "read-only", "--ignore-user-config", "--ignore-rules",
                "--skip-git-repo-check", "--output-last-message", str(scratch / "answer"), "-"]
        start = time.monotonic()
        try:
            result = subprocess.run(args, input=prompt, cwd=workspace, env=run.codex_environment(workspace, home),
                                    capture_output=True, text=True, timeout=90)
            stdout = result.stdout
            exit_code = result.returncode
        except subprocess.TimeoutExpired as exc:
            stdout = (exc.stdout or b"").decode() if isinstance(exc.stdout, bytes) else exc.stdout or ""
            exit_code = None
        elapsed = round(time.monotonic() - start, 3)
        files = list((home / "sessions").rglob("*.jsonl"))
        root_id, _, spawned = routing.read_events(stdout)
        report = routing_usage.read_usage(home / "sessions", root_id or "", set())
        observed = model_contexts(files)
        cli = run.parse_json_events(stdout)
        usage = report["root_usage"]
        metered = bool(usage and cli["usage"] and all(
            cli["usage"].get(k) == usage[k] for k in ("input_tokens", "cached_input_tokens", "output_tokens")))
        complete = (exit_code == 0 and len(files) == 1 and report["complete"] and metered
                    and observed == {(model, effort)} and not spawned and not cli["malformed_json_lines"]
                    and cli["usage_event_count"] == 1)
        correct = (scratch / "answer").exists() and (scratch / "answer").read_text().strip() == expected
        return dict(route=route, task="routine-question", fixture=fixture, run=str(repeat), stage=stage,
                    host="codex-desktop-cli-" + version, acceptance="exact-integer-v1",
                    prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
                    passed=bool(correct and exit_code == 0 and not spawned), graded=True,
                    usage_complete=complete, sessions=[dict(model=model, effort=effort, role="root", usage=usage)],
                    observed_model_effort=[list(pair) for pair in sorted(observed)],
                    latency_seconds=elapsed, exit_code=exit_code, rubric_score=int(correct),
                    retries=0, repairs=0, human_interventions=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--fixtures", nargs="+", choices=CASES, default=list(CASES))
    parser.add_argument("--routes", nargs="+", choices=MODELS, default=["astra-direct", "sol-direct"])
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("use a fresh output path to preserve all previous trials")
    version = subprocess.check_output([args.codex, "--version"], text=True).strip().split()[-1]
    rows = []
    for index, fixture in enumerate(args.fixtures):
        for route in (args.routes if index % 2 == 0 else reversed(args.routes)):
            row = measure(args.codex, route, fixture, args.repeat, version)
            rows.append(row)
            args.output.write_text(json.dumps(rows, indent=2) + "\n")
            print(f"{route} {fixture}: accepted={row['passed']} complete={row['usage_complete']} latency={row['latency_seconds']}s", flush=True)


if __name__ == "__main__":
    main()
