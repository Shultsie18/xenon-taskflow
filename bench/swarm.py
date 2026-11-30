"""Run a matched swarm trial in the CLI bundled with the Codex desktop app."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

if __package__:
    from . import optimize, routing, routing_usage, run, trials, trials_fixtures as fixtures
else:
    import optimize
    import routing
    import routing_usage
    import run
    import trials
    import trials_fixtures as fixtures


PACKAGES = {"team_totals": fixtures.MULTI, "item_windows": "windows-v1"}
PROMPT = (
    "Fix both operations utilities according to their README files in team_totals and item_windows. "
    "These are independent changes with no shared files. Keep each change focused, add a regression "
    "test to each existing test file, and run both test suites before reporting the result."
)
DIRECT_POLICY = "Handle the request directly in this session. Complete and verify both packages.\n"
EFFORT = "low"
ROUTES = {
    "direct": [],
    "parallel": ["taskflow-builder", "taskflow-builder"],
}
EXPECTED_SETTINGS = {
    "root": (trials.SOL, EFFORT),
    "taskflow-builder": (trials.LUNA, "high"),
}
RATES_PATH = run.ROOT / "bench/historical/selector/evidence/rates.json"


def seed(work):
    initial = {}
    for package, fixture in PACKAGES.items():
        path = work / package
        path.mkdir()
        fixtures.seed(path, fixture)
        initial[package] = {p.name: p.read_text() for p in sorted(path.iterdir())}
    return initial


def artifact_digest(work, initial):
    files = sorted(
        work / package / file
        for package, original in initial.items()
        for file in original if file.endswith(".py")
    )
    return hashlib.sha256(b"".join(path.read_bytes() for path in files)).hexdigest()


def grade(work, initial, workspace_policy):
    checks = {}
    for package, fixture in PACKAGES.items():
        path = work / package
        original = initial[package]
        entries = list(path.iterdir()) if path.is_dir() and not path.is_symlink() else []
        cache = path / "__pycache__"
        if cache in entries and cache.is_dir() and not cache.is_symlink():
            entries.remove(cache)
        clean = all(not source.is_symlink() and source.is_file() for source in entries)
        checks[f"{package}.scope"] = clean and {source.name for source in entries} == set(original)
        if not checks[f"{package}.scope"]:
            continue
        try:
            checks[f"{package}.readme_preserved"] = (path / "README.md").read_text() == original["README.md"]
            test = next(name for name in original if name.startswith("test_"))
            checks[f"{package}.test_edit"] = (path / test).read_text() != original[test]
            scores = fixtures.grade(path, fixture, original, "")
        except (OSError, ValueError, TypeError, KeyError, RuntimeError, subprocess.TimeoutExpired, SyntaxError):
            scores = {"grader_completed": False}
        checks.update({f"{package}.{key}": value for key, value in scores.items()})
    expected = {".git", *PACKAGES}
    if workspace_policy is not None:
        expected.add("AGENTS.md")
    checks["workspace_scope"] = {path.name for path in work.iterdir()} == expected
    file = work / "AGENTS.md"
    if workspace_policy is not None:
        checks["workspace_scope"] &= (
            file.is_file() and not file.is_symlink() and file.read_bytes() == workspace_policy.encode()
        )
    return checks


def spawn_info(events):
    meta = next(event["payload"] for event in events if event["type"] == "session_meta")
    source = meta.get("source")
    return source.get("subagent", {}).get("thread_spawn", {}) if isinstance(source, dict) else {}


def telemetry(raw):
    """Keep per-agent identity and relative task times without raw prompts or IDs."""
    streams = list(raw.values())
    intervals = [routing_usage._task_interval(stream) for stream in streams]
    starts = [interval[0] for interval in intervals if interval]
    origin = min(starts) if starts else None
    rows = []
    for stream, interval in zip(streams, intervals):
        spawn = spawn_info(stream)
        contexts = [event["payload"] for event in stream if event["type"] == "turn_context"]
        settings = {(context.get("model"), context.get("effort")) for context in contexts}
        model, effort = next(iter(settings)) if len(settings) == 1 else (None, None)
        row = {
            "role": spawn.get("agent_role", "root"),
            "task_name": spawn.get("agent_path", "/root"),
            "model": model,
            "effort": effort,
            "usage": routing_usage._session_usage(stream),
            "responses": sum(event["type"] == "token_usage_record" for event in stream),
            "sandbox_modes": sorted({
                context.get("sandbox_policy", {}).get("type", "unknown") for context in contexts
            }),
        }
        if interval:
            row["start_offset_seconds"] = round((interval[0] - origin).total_seconds(), 3)
            row["end_offset_seconds"] = round((interval[1] - origin).total_seconds(), 3)
        rows.append(row)
    return sorted(rows, key=lambda row: row["task_name"])


def builders_overlap(rows):
    builders = [row for row in rows if row["role"] in {"taskflow-builder", "nexus-builder", "ultra-builder"}]
    if len(builders) != 2 or any("end_offset_seconds" not in row for row in builders):
        return None
    starts = [row["start_offset_seconds"] for row in builders]
    ends = [row["end_offset_seconds"] for row in builders]
    return round(max(0, min(ends) - max(starts)), 3)


def install_policy(home, work, route):
    if route == "direct":
        (home / "config.toml").write_text(f'model = "{trials.SOL}"\nmodel_reasoning_effort = "{EFFORT}"\n')
        (work / "AGENTS.md").write_text(DIRECT_POLICY)
        return
    subprocess.run(
        [sys.executable, str(run.ROOT / "install.py"), "install", "--scope", "global",
         "--codex-home", str(home), "--mode", "pro", "--sol-core"],
        check=True, capture_output=True, text=True,
    )


def trial(codex, route, timeout):
    client = subprocess.check_output([codex, "--version"], text=True).strip()
    rates = json.loads(RATES_PATH.read_text())
    with tempfile.TemporaryDirectory(prefix="taskflow-swarm-") as tmp:
        root = Path(tmp).resolve()
        home, work = root / "client", root / "fixture"
        home.mkdir(mode=0o700)
        work.mkdir(mode=0o700)
        subprocess.run(["git", "init", "-q", str(work)], check=True)
        initial = seed(work)
        run.prepare_isolated_codex_home(home)
        install_policy(home, work, route)
        fixture_policy = work / "AGENTS.md"
        workspace_policy = fixture_policy.read_text() if fixture_policy.is_file() else None
        policy_hashes = {
            name: trials.digest(path.read_text())
            for name, path in {"global": home / "AGENTS.md", "fixture": work / "AGENTS.md"}.items()
            if path.is_file()
        }
        output = root / "answer.txt"
        command = [
            codex, "--ask-for-approval", "never", "-C", str(work), "-c", "features.apps=false",
            "-c", "features.plugins=false", "-c", "shell_environment_policy.inherit=none",
            "-c", f'model_reasoning_effort="{EFFORT}"',
            "-c", 'shell_environment_policy.set={PYTHONDONTWRITEBYTECODE="1"}',
            *routing.agent_args(True), "exec", "--json", "--sandbox", "workspace-write",
            "--output-last-message", str(output), "-",
        ]
        start = time.monotonic()
        try:
            process = subprocess.run(
                command, input=PROMPT, text=True, capture_output=True, timeout=timeout, cwd=work,
                env=run.codex_environment(work, home),
            )
            cli = process.stdout
            error = run.classify_cli_error(process.stderr + cli, process.returncode) if process.returncode else None
        except subprocess.TimeoutExpired as exc:
            partial = exc.stdout or ""
            cli = partial.decode("utf-8", "replace") if isinstance(partial, bytes) else partial
            error = "timeout"
        elapsed = round(time.monotonic() - start, 3)
        sessions, issues, peak, raw = trials.native_records(home, cli, error)
        rows = telemetry(raw)
        checks = grade(work, initial, workspace_policy)
        changed_artifacts = all(checks.get(f"{package}.scope") for package in PACKAGES)
        digest = artifact_digest(work, initial) if changed_artifacts else None
        actual_roles = sorted(row["role"] for row in rows)
        overlap = builders_overlap(rows)
        route_checks = {
            "models_and_roles": actual_roles == sorted(["root", *ROUTES[route]]) and all(
                (row["model"], row["effort"]) == EXPECTED_SETTINGS.get(row["role"]) for row in rows
            )
        }
        if route == "parallel":
            route_checks["parallel_builders"] = overlap is not None and overlap > 0
            names = [row["task_name"] for row in rows if row["role"] == "taskflow-builder"]
            route_checks["named_builders"] = len(names) == len(set(names)) == 2 and all(
                name.startswith("/root/") for name in names
            )
        passed = error is None and all(checks.values())
        credits = optimize.trial_cost(
            {"usage_complete": not issues, "sessions": sessions, "retries": 0, "repairs": 0},
            rates["models"],
        )
        return {
            "client": client, "route": route, "product_version": (run.ROOT / "VERSION").read_text().strip(),
            "task_prompt_sha256": trials.digest(PROMPT), "fixture_sha256": trials.digest(fixtures.stable_json(initial)),
            "policy_sha256": policy_hashes, "artifact_sha256": digest, "artifact_checks": checks,
            "artifact_accepted": passed, "route_checks": route_checks,
            "accepted": passed and all(route_checks.values()) and not issues,
            "elapsed_seconds": elapsed, "max_parallel_workers": peak, "builder_overlap_seconds": overlap,
            "sessions": rows, "usage_complete": not issues, "telemetry_issues": issues, "error": error,
            "estimated_standard_credits": round(credits, 6) if credits is not None else None,
            "standard_rates": {"source": rates["source"], "models": rates["models"], "unit": rates["unit"]},
            "answer": output.read_text().strip() if output.is_file() else "",
        }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--codex", default=str(trials.APP_CLI))
    parser.add_argument("--route", choices=ROUTES, required=True)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("result already exists")
    result = trial(args.codex, args.route, args.timeout)
    with args.out.open("x") as output:
        json.dump(result, output, indent=2)
        output.write("\n")
    print(json.dumps({key: result[key] for key in ("route", "accepted", "artifact_checks", "route_checks",
          "usage_complete", "telemetry_issues", "elapsed_seconds")}))


if __name__ == "__main__":
    main()
