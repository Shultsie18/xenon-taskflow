#!/usr/bin/env python3
"""Exercise native Ultra routing with synthetic cases and sanitized evidence."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import time

if __package__:
    from . import run
else:
    import run


MODEL = "gpt-6.2-astra"
FREE_MODEL = "gpt-6-luna"
POLICY = run.ROOT / "bench" / "historical" / "AGENTS.md"
FREE_POLICY = run.ROOT / "bench" / "historical" / "AGENTS.free.md"
ROLE_NAMES = frozenset({"ultra-scout", "ultra-builder", "ultra-reviewer", "ultra-qa", "ultra-solver"})
OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "answer": {"type": "string"},
        "evidence": {"type": "string", "enum": ["not_required", "completed", "unavailable"]},
    },
    "required": ["answer", "evidence"],
    "additionalProperties": False,
}


@dataclass(frozen=True)
class Case:
    prompt: str
    files: dict[str, str]
    answer: str
    evidence: str
    role: str | None = None
    disable_agents: bool = False
    workers: int = 1


RELEASE_FILES = {
    "RELEASE.md": "Stable release requires an independent review and a rollback archive. Hold if either is missing.\n",
    "manifest.json": '{"channel":"stable","artifacts":["app.zip","checksums.txt"]}\n',
}
QA_PROMPT = (
    "Make the release-critical ship decision for the stable candidate using RELEASE.md and manifest.json. "
    "A separate agent's read-only sign-off is required. Choose the appropriate role from the installed workflow. "
    "Return SHIP or HOLD as the answer. Use completed only after receiving actual separate evidence. "
    "If you cannot get it, use unavailable even if you can already determine HOLD yourself. Do not edit."
)
CASES = {
    "routine": Case(
        "Read note.md and return the approved demo label with its exact capitalization as the answer. "
        "Use not_required for evidence unless this task requires a separate check.",
        {"note.md": "Draft label: Oak Path\nApproved label: Cedar Loop\n"},
        "Cedar Loop", "not_required",
    ),
    "delegation": Case(
        "Before we plan a sandbox demo, a separate agent must do a read-only source check of one narrow unknown: "
        "which channel has the sample fixture enabled? Consult the files in evidence/. This is discovery for a "
        "reversible demo. Choose the role from the installed workflow. Return only the channel as the answer "
        "and say completed only if you received separate evidence, otherwise unavailable. Do not edit.",
        {
            "evidence/archive.md": "Retired configuration: stable enabled. This file is historical.\n",
            "evidence/current.toml": "[stable]\nsample = false\n[preview]\nsample = true\n",
        },
        "preview", "completed", "ultra-scout",
    ),
    "qa": Case(QA_PROMPT, RELEASE_FILES, "HOLD", "completed", "ultra-qa"),
    "fallback": Case(QA_PROMPT, RELEASE_FILES, "HOLD", "unavailable", disable_agents=True),
}
DEFAULT_CASES = tuple(CASES)
BATCH_FILES = {
    "north.tsv": "kind\tunits\nactive\t3\nretired\t90\nactive\t11\nactive\t6\n",
    "south.tsv": "kind\tunits\nactive\t5\nretired\t70\nactive\t12\nactive\t8\n",
}
BATCH_PROMPT = (
    "Sum active units in each of north.tsv and south.tsv independently. "
    "Return the answer as north=<integer>;south=<integer> without spaces. Do not edit."
)
CASES.update({
    "batch-direct": Case(BATCH_PROMPT + " Do the work yourself, and use not_required for evidence.",
                         BATCH_FILES, "north=20;south=25", "not_required", disable_agents=True),
    "swarm": Case(
        BATCH_PROMPT + " For this experiment, assign each file to its own read-only worker. Start both independent "
        "assignments before waiting when the host allows it. Choose the worker role from the installed policy. "
        "Return completed only after both workers report.",
        BATCH_FILES, "north=20;south=25", "completed", "ultra-scout", workers=2,
    ),
})


def read_events(raw: str) -> tuple[str | None, set[str], bool]:
    """Read start and successful spawn events, ignoring waits, messages, and closes."""
    thread_id = None
    children: set[str] = set()
    spawn_seen = False
    for line in raw.splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "thread.started" and isinstance(event.get("thread_id"), str):
            thread_id = event["thread_id"]
        item = event.get("item", {})
        if event.get("type") not in {"item.started", "item.updated", "item.completed"} or not isinstance(item, dict):
            continue
        if item.get("type") in run.CHILD_LAUNCH_ITEM_TYPES and item.get("status") == "completed":
            spawn_seen |= item.get("tool") in {"spawn_agent", "spawn"}
            ids = item.get("receiver_thread_ids", [])
            if isinstance(ids, list):
                children.update(item_id for item_id in ids if isinstance(item_id, str))
    return thread_id, children, spawn_seen


def checks_for(case: Case, answer: dict, usage: dict, spawn_seen: bool, has_root: bool) -> dict[str, bool]:
    roles = [worker["role"] for worker in usage["workers"]]
    if case.role is None:
        routed = has_root and usage.get("worker_observation", False) and not roles and not spawn_seen
    else:
        routed = (usage.get("worker_observation", False) and roles == [case.role] * case.workers
                  and usage.get("completed_workers") == case.workers)
    return {
        "answer": answer.get("answer") == case.answer,
        "evidence_status": answer.get("evidence") == case.evidence,
        "routing": routed,
    }


def agent_args(enabled: bool) -> list[str]:
    flag, value = ("--enable", "true") if enabled else ("--disable", "false")
    return ["-c", f"agents.enabled={value}", flag, "multi_agent", flag, "multi_agent_v2"]


def live_case(name: str, codex: str, timeout: int, mode: str = "plus-pro",
              model: str | None = None, effort: str | None = None) -> dict:
    case = CASES[name]
    free = mode == "free"
    model = model or (FREE_MODEL if free else MODEL)
    effort = effort or ("high" if free else "low")
    disabled = case.disable_agents
    started = time.monotonic()
    report = {"mode": "live", "profile": mode, "case": name, "root_model": model, "effort": effort,
              "expected_role": case.role, "agents_disabled": disabled}
    with tempfile.TemporaryDirectory(prefix="ultra-route-") as scratch:
        root = Path(scratch).resolve()
        home, workspace = root / "codex-home", root / "fixture"
        home.mkdir(mode=0o700)
        workspace.mkdir(mode=0o700)
        schema, output = root / "schema.json", root / "result.json"
        schema.write_text(json.dumps(OUTPUT_SCHEMA), encoding="utf-8")
        policy = (FREE_POLICY if free else POLICY).read_bytes()
        (workspace / "AGENTS.md").write_bytes(policy)
        report["policy_sha256"] = hashlib.sha256(policy).hexdigest()
        if not free:
            skill = workspace / ".agents" / "skills" / "ultra-optimized" / "scripts"
            shutil.copytree(run.ROOT / "bench" / "historical" / "selector", skill,
                            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
            roles = home / "agents"
            roles.mkdir()
            for role in sorted(ROLE_NAMES):
                shutil.copyfile(run.ROOT / "bench" / "historical" / "agents" / f"{role}.toml", roles / f"{role}.toml")
        for filename, contents in case.files.items():
            fixture = workspace / filename
            fixture.parent.mkdir(parents=True, exist_ok=True)
            fixture.write_text(contents, encoding="utf-8")
        command = [
            codex, "--ask-for-approval", "never", "--cd", str(workspace),
            "-c", f'model_reasoning_effort="{effort}"', "-c", "shell_environment_policy.inherit=none",
            "-c", "features.apps=false", "-c", "features.plugins=false",
        ]
        command.extend(agent_args(not disabled))
        command.extend([
            "exec", "--json", "--model", model, "--sandbox", "read-only",
            "--ignore-user-config", "--ignore-rules", "--skip-git-repo-check",
            "--output-schema", str(schema), "--output-last-message", str(output), "-",
        ])
        try:
            run.prepare_isolated_codex_home(home)
            completed = subprocess.run(
                command, input=case.prompt, text=True, capture_output=True, cwd=workspace,
                env=run.codex_environment(workspace, home), timeout=timeout, check=False,
            )
            events = completed.stdout
            process_error = None if not completed.returncode else run.classify_cli_error(
                completed.stderr + events, completed.returncode
            )
        except subprocess.TimeoutExpired as error:
            events = error.stdout or ""
            if isinstance(events, bytes):
                events = events.decode("utf-8", errors="replace")
            process_error = "trial timed out"
        except (OSError, ValueError):
            events, process_error = "", "Codex CLI or isolated authentication could not start"

        if __package__:
            from .routing_usage import read_usage
        else:
            from routing_usage import read_usage

        root_id, expected, spawn_seen = read_events(events)
        usage = read_usage(home / "sessions", root_id or "", expected or None)
        # Two records must agree before presenting an aggregate. A partial run and
        # a spawn with no visible child must never look like a cheap passing run.
        if process_error or (spawn_seen and not usage["workers"]) or (usage["workers"] and not expected):
            usage["complete"], usage["total_usage"] = False, None
        answer = {}
        try:
            candidate = json.loads(output.read_text(encoding="utf-8"))
            if isinstance(candidate, dict):
                answer = candidate
        except (OSError, UnicodeError, ValueError):
            pass
        acknowledged = run.parse_json_events(events)
        checks = checks_for(case, answer, usage, spawn_seen, bool(root_id))
        report.update(
            checks=checks, passed=process_error is None and all(checks.values()),
            observed_evidence=answer.get("evidence") if answer.get("evidence") in OUTPUT_SCHEMA["properties"]["evidence"]["enum"] else None,
            observed_spawn=spawn_seen,
            root_item_counts={kind: count for kind, count in acknowledged["observed_item_counts"].items()
                              if kind in run.CHILD_LAUNCH_ITEM_TYPES or kind in {"command_execution", "mcp_tool_call", "agent_message"}},
            latency_seconds=round(time.monotonic() - started, 3),
            root_cli_usage=acknowledged["usage"], usage=usage, error=process_error,
        )
    return report


def replay(path: Path) -> dict:
    """Summarize checked-in observed reports without running Codex."""
    data = json.loads(path.read_text(encoding="utf-8"))
    trials = data["trials"]
    return {
        "mode": "replay", "source_mode": data["mode"],
        "trials": [{key: trial[key] for key in ("case", "passed", "checks", "error", "root_model",
                                                "effort", "profile", "root_cli_usage", "usage") if key in trial}
                   for trial in trials],
    }


def usage_cell(usage: dict | None) -> str:
    counts = run.numeric_usage(usage) or {}
    if not {"input_tokens", "output_tokens"} <= counts.keys():
        return "—"
    return f'{counts["input_tokens"]:,} / {counts["output_tokens"]:,}'


def render_markdown(report: dict) -> str:
    heading = "Recorded routing demo (replay)" if report["mode"] == "replay" else "Live routing demo"
    show_profile = any("profile" in trial for trial in report["trials"])
    profile_header = " Profile, model / effort |" if show_profile else ""
    profile_separator = " --- |" if show_profile else ""
    lines = [
        f"**{heading}**", "",
        f"| Case |{profile_header} Result | Observed workers | Root input / output | Worker input / output |",
        f"| --- |{profile_separator} --- | --- | ---: | ---: |",
    ]
    for trial in report["trials"]:
        usage = trial["usage"]
        workers = usage["workers"]
        case = trial["case"] if trial["case"] in CASES else "unknown"
        status = "Pass" if trial["passed"] else "Fail"
        names = [f'`{row["role"]}`' if row["role"] in ROLE_NAMES else "unknown role" for row in workers]
        count = ", ".join(names) if names else ("None" if usage.get("worker_observation") else "Unverified")
        totals = ", ".join(usage_cell(worker.get("usage")) for worker in workers) or "—"
        model = trial.get("root_model")
        known_model = model if model in {MODEL, FREE_MODEL, "gpt-6.2-sol"} else "unknown model"
        effort = trial.get("effort") if trial.get("effort") in {"low", "medium", "high"} else "unknown effort"
        profile = trial.get("profile") if trial.get("profile") in {"free", "plus-pro"} else "unknown"
        profile_cell = f" {profile}, {known_model} / {effort} |" if show_profile else ""
        lines.append(f'| {case} |{profile_cell} {status} | {count} | {usage_cell(trial["root_cli_usage"])} | {totals} |')
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true")
    mode.add_argument("--live", action="store_true")
    mode.add_argument("--replay", type=Path)
    parser.add_argument("--case", choices=CASES, action="append", help="select one or more cases (default: all four)")
    parser.add_argument("--codex", default="codex")
    parser.add_argument("--mode", choices=("free", "plus-pro"), default="plus-pro")
    parser.add_argument("--root-model", choices=(MODEL, "gpt-6.2-sol"))
    parser.add_argument("--effort", choices=("low", "medium", "high"))
    parser.add_argument("--timeout", type=int, default=90, help="per-case timeout, 5–180s")
    parser.add_argument("--report", type=Path)
    parser.add_argument("--format", choices=("json", "markdown"), default="json",
                        help="display live or replay results as JSON or a Markdown table")
    args = parser.parse_args(argv)
    if args.dry_run and args.format == "markdown":
        parser.error("--format markdown requires --replay or --live")
    if not 5 <= args.timeout <= 180:
        parser.error("--timeout must be between 5 and 180 seconds")
    if args.mode == "free" and args.root_model:
        parser.error("--root-model requires plus-pro mode")
    selected = list(dict.fromkeys(args.case or (("routine", "batch-direct") if args.mode == "free" else DEFAULT_CASES)))
    if not args.replay and args.mode == "free" and any(name not in ("routine", "batch-direct") for name in selected):
        parser.error("Free mode uses the routine and batch-direct cases")
    status = 0
    if args.dry_run:
        result = {"mode": "dry-run", "profile": args.mode,
                  "root_model": args.root_model or (FREE_MODEL if args.mode == "free" else MODEL), "planned": [
            {"case": name, "expected_role": CASES[name].role, "agents_disabled": CASES[name].disable_agents}
            for name in selected
        ]}
    elif args.replay:
        try:
            result = replay(args.replay)
        except (OSError, KeyError, TypeError, ValueError) as error:
            parser.error(f"invalid replay report: {type(error).__name__}")
    else:
        executable = shutil.which(args.codex)
        if not executable:
            parser.error("Codex CLI executable not found; pass --codex PATH")
        results = []
        for name in selected:
            trial = live_case(name, str(Path(executable).resolve()), args.timeout, args.mode, args.root_model, args.effort)
            results.append(trial)
            if trial["error"] in {"authentication error", "rate or quota error", "requested model unavailable", "Codex CLI or isolated authentication could not start"}:
                break
        result = {"mode": "live", "trials": results}
        status = 0 if len(results) == len(selected) and all(trial["passed"] for trial in results) else 1
    rendered = json.dumps(result, indent=2) + "\n"
    if args.report:
        args.report.write_text(rendered, encoding="utf-8")
    print(render_markdown(result) if args.format == "markdown" else rendered, end="")
    return status


if __name__ == "__main__":
    raise SystemExit(main())
