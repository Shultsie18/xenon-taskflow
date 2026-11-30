"""Matched ordinary requests with installed instructions in the desktop-bundled runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

import run
import trials

CASES = {
    "returns": (
        {"orders.csv": "region,status,units\nNorth,shipped,9\nWest,returned,4\nNorth,returned,3\nEast,shipped,20\nNorth,returned,2\nEast,returned,1\nWest,shipped,5\n"},
        "Review orders.csv for the operations lead. Return JSON with returned_units (a region-to-integer object), top_region, total_returns, and a one-sentence summary identifying the leading region and its number of returned units.",
    ),
    "debugging": (
        {"cache.py": "def lookup(cache, key, load):\n    value = cache.get(key)\n    if not value:\n        value = load(key)\n        cache[key] = value\n    return value\n",
         "incident.txt": "A cached zero balance causes another database call. Missing accounts are cached as None; those entries must also avoid another call. A key that is absent should call load once. Failed loads must propagate and leave the key absent.\n"},
        "Diagnose the incident in incident.txt and cache.py for the on-call engineer. Return JSON with file, faulty_condition (literal condition from source without if or colon), replacement_condition (Python condition using key and cache), and a short diagnosis. No file edits.",
    ),
}


def grade(case, answer):
    try:
        data = json.loads(answer)
        if not isinstance(data, dict):
            return False
        if case == "returns":
            summary = data["summary"].lower()
            return (data["returned_units"] == {"North": 5, "West": 4, "East": 1}
                    and all(type(i) is int for i in data["returned_units"].values())
                    and data["top_region"] == "North" and type(data["total_returns"]) is int
                    and data["total_returns"] == 10 and "north" in summary
                    and bool(re.search(r"\b(5|five)\b", summary)))
        if case != "debugging":
            return False
        diagnosis = data["diagnosis"].lower()
        return (data["file"] == "cache.py" and data["faulty_condition"].strip() == "not value"
                and data["replacement_condition"].strip() in {"key not in cache", "not (key in cache)"}
                and bool(re.search(r"fals[ey]|falsy|falsey|truth|zero|\b0\b", diagnosis))
                and ("key" in diagnosis or "miss" in diagnosis or "absen" in diagnosis))
    except (ValueError, KeyError, TypeError, AttributeError):
        return False


def trial(codex, source, mode, case, output):
    if output.exists():
        raise ValueError("output already exists")
    with tempfile.TemporaryDirectory(prefix="app-policy-") as tmp:
        root = Path(tmp).resolve()
        home, work = root / "client", root / "fixture"
        home.mkdir(mode=0o700)
        work.mkdir()
        run.prepare_isolated_codex_home(home)
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        (home / "config.toml").write_text('model = "gpt-6.2-astra"\nmodel_reasoning_effort = "low"\n')
        subprocess.run([sys.executable, str(source / "install.py"), "install", "--scope", "global",
                        "--codex-home", str(home), "--mode", mode], check=True, capture_output=True)
        files, prompt = CASES[case]
        for name, contents in files.items():
            (work / name).write_text(contents)
        args = [codex, "--ask-for-approval", "never", "-C", str(work), "-c", "features.plugins=false",
                "-c", "features.apps=false", "-c", "shell_environment_policy.inherit=none",
                "exec", "--sandbox", "read-only", "--json", "--output-last-message", str(root / "answer"), "-"]
        start = time.monotonic()
        try:
            result = subprocess.run(args, input=prompt, text=True, cwd=work, env=run.codex_environment(work,home),
                                    capture_output=True, timeout=120)
            events, err = result.stdout, result.returncode
        except subprocess.TimeoutExpired as exc:
            events = (exc.stdout or b"").decode() if isinstance(exc.stdout, bytes) else exc.stdout or ""
            err = "timeout"
        elapsed = round(time.monotonic() - start, 3)
        records, issues, _, raw = trials.native_records(home, events, err)
        answer = (root / "answer").read_text().strip() if (root / "answer").exists() else ""
        calls = [e["payload"] for stream in raw.values() for e in stream if e["type"] == "response_item"
                 and e["payload"].get("type") in {"function_call", "custom_tool_call"}]
        row = dict(case=case, version=(source/"VERSION").read_text().strip(), mode=mode,
                   client=subprocess.check_output([codex,"--version"],text=True).strip(),
                   fixture_sha256=hashlib.sha256(json.dumps([files,prompt],sort_keys=True).encode()).hexdigest(),
                   accepted=err == 0 and grade(case, answer), answer=answer, exit=err,
                   elapsed_seconds=elapsed, sessions=records, telemetry_issues=issues, usage_complete=not issues,
                   model_tool_calls=len(calls), selector_calls=sum("selector.py" in str(c.get("arguments","")) for c in calls))
        output.write_text(json.dumps(row,indent=2)+"\n")
        print(case, mode, row["accepted"], issues)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--codex",required=True)
    p.add_argument("--source",type=Path,required=True)
    p.add_argument("--mode",required=True)
    p.add_argument("--case",choices=CASES,required=True)
    p.add_argument("--output",type=Path,required=True)
    a=p.parse_args()
    trial(a.codex,a.source,a.mode,a.case,a.output)
