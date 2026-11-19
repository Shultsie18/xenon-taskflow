#!/usr/bin/env python3
"""Run a capped, isolated Codex model and route comparison."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import sysconfig
import tempfile
import time
import hashlib
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

if __package__:
    from . import rollup
else:
    import rollup


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CODEX = shutil.which("codex")
MAX_TRIALS = 3
BASELINE_PROMPT = (
    "Implement the behavior in README.md in tags.py. Add or update tests, run "
    "python3 -m unittest -v, and leave the workspace in a passing state. "
    "Keep the change focused."
)


@dataclass(frozen=True)
class Trial:
    name: str
    model: str
    use_ultra_policy: bool


TRIALS = (
    Trial("astra-direct", "gpt-6.2-astra", False),
    Trial("astra-ultra", "gpt-6.2-astra", True),
    Trial("sol-direct", "gpt-6.2-sol", False),
)
CHILD_LAUNCH_ITEM_TYPES = {
    "agent_spawn",
    "collab_tool_call",
    "spawn_agent",
    "subagent_tool_call",
}


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--dry-run", action="store_true", help="show the plan without model calls")
    mode.add_argument("--live", action="store_true", help="run up to three isolated Codex CLI trials")
    parser.add_argument("--codex", default=DEFAULT_CODEX, help="Codex CLI executable to use")
    parser.add_argument("--policy", type=Path, help="Ultra route instructions copied into its fixture as AGENTS.md")
    parser.add_argument("--baseline-policy", type=Path, help="compare this existing route against --policy on paired Astra runs")
    parser.add_argument("--fixture", choices=("tags", "rollup"), default="tags")
    parser.add_argument("--root-only", action="store_true", help="disable delegation for measurement of root usage")
    parser.add_argument("--limit", type=int, default=MAX_TRIALS, help="run at most 1 to 3 trials")
    parser.add_argument(
        "--start-at",
        choices=[trial.name for trial in TRIALS],
        default=TRIALS[0].name,
        help="begin at this profile when continuing within a three-trial cap",
    )
    parser.add_argument("--timeout", type=int, default=90, help="per-trial timeout in seconds")
    parser.add_argument("--effort", choices=("low", "medium", "high", "xhigh"), default="low")
    parser.add_argument("--keep-artifacts", action="store_true", help="retain temporary workspaces and last messages")
    parser.add_argument("--report", type=Path, help="write the aggregate JSON report to this path")
    args = parser.parse_args(argv)
    if args.limit < 1 or args.limit > MAX_TRIALS:
        parser.error(f"--limit must be between 1 and {MAX_TRIALS}")
    if args.timeout < 1 or args.timeout > 300:
        parser.error("--timeout must be between 1 and 300 seconds")
    if args.baseline_policy and args.start_at == "sol-direct":
        parser.error("--baseline-policy compares Astra routes only")
    return args


def policy_path(explicit: Path | None) -> Path | None:
    if explicit:
        return explicit.expanduser().resolve()
    for candidate in (
        ROOT / "payload" / "AGENTS.md",
        ROOT / ".agents" / "skills" / "ultra-optimized" / "SKILL.md",
    ):
        if candidate.is_file():
            return candidate
    return None


def make_fixture(workspace: Path, use_ultra_policy: bool, policy_text: str | None, fixture: str = "tags") -> None:
    (workspace / "__init__.py").write_text("", encoding="utf-8")
    if fixture == "rollup":
        for name, source in rollup.FILES.items():
            (workspace / name).write_text(source, encoding="utf-8")
    else:
        make_tags_fixture(workspace)
    if use_ultra_policy:
        if policy_text is None:
            raise FileNotFoundError("Route trial needs a policy file")
        (workspace / "AGENTS.md").write_text(policy_text, encoding="utf-8")


def make_tags_fixture(workspace: Path) -> None:
    (workspace / "README.md").write_text(
        """# Tag formatter task

Implement `format_tags(tags)` in `tags.py`. It receives an iterable of strings
or `None` values and returns one comma-space-separated string. Trim surrounding
whitespace from each string, preserve order, and skip `None`, empty strings,
and strings that become empty after trimming. An empty input returns `""`.
""",
        encoding="utf-8",
    )
    (workspace / "tags.py").write_text(
        """def format_tags(tags):
    return ", ".join(tag for tag in tags if tag)
""",
        encoding="utf-8",
    )
    (workspace / "test_tags.py").write_text(
        """import unittest

from tags import format_tags


class FormatTagsTests(unittest.TestCase):
    def test_trims_and_skips_empty_values(self):
        self.assertEqual(format_tags([" alpha ", "", None, " beta ", "   "]), "alpha, beta")

    def test_empty_input(self):
        self.assertEqual(format_tags([]), "")

    def test_keeps_order(self):
        self.assertEqual(format_tags(["second", "first"]), "second, first")


if __name__ == "__main__":
    unittest.main()
""",
        encoding="utf-8",
    )
def numeric_usage(value: Any) -> dict[str, int] | None:
    if not isinstance(value, dict):
        return None
    keys = (
        "input_tokens",
        "cached_input_tokens",
        "output_tokens",
        "reasoning_output_tokens",
        "total_tokens",
    )
    result = {key: value[key] for key in keys if type(value.get(key)) is int and value[key] >= 0}
    return result or None


def parse_json_events(stdout: str) -> dict[str, Any]:
    usage_rows: list[dict[str, int]] = []
    item_counts: dict[str, int] = {}
    seen_items: set[tuple[str, str]] = set()
    malformed_lines = 0
    for line in stdout.splitlines():
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            if line.strip():
                malformed_lines += 1
            continue
        if not isinstance(event, dict):
            continue
        if event.get("type") == "turn.completed":
            usage = numeric_usage(event.get("usage"))
            if usage:
                usage_rows.append(usage)
        event_type = event.get("type")
        item = event.get("item")
        if event_type in ("item.started", "item.completed") and isinstance(item, dict):
            item_type = item.get("type")
            item_id = item.get("id")
            if isinstance(item_type, str) and isinstance(item_id, str):
                key = (item_id, item_type)
                if key not in seen_items:
                    item_counts[item_type] = item_counts.get(item_type, 0) + 1
                    seen_items.add(key)
    aggregate: dict[str, int] = {}
    for row in usage_rows:
        for name, value in row.items():
            aggregate[name] = aggregate.get(name, 0) + value
    return {
        "usage": aggregate or None,
        "usage_event_count": len(usage_rows),
        "observed_item_counts": item_counts,
        "malformed_json_lines": malformed_lines,
    }


def _sbpl_quote(path: Path) -> str:
    return json.dumps(str(path.resolve()))


def macos_sandbox_profile(workspace: Path) -> str:
    read_roots = {
        Path("/System"),
        Path("/usr"),
        Path(sys.executable).resolve().parent,
        Path(sysconfig.get_path("stdlib")).resolve(),
        workspace.resolve(),
    }
    read_rules = " ".join(
        f"(subpath {_sbpl_quote(root)})" for root in sorted(read_roots, key=str)
    )
    return (
        "(version 1)\n"
        "(deny default)\n"
        "(allow process*)\n"
        "(allow sysctl-read)\n"
        '(allow file-read* file-test-existence (literal "/"))\n'
        f"(allow file-read* file-test-existence file-map-executable (subpath {_sbpl_quote(Path(sys.base_prefix))}))\n"
        f"(allow file-test-existence file-read-metadata (path-ancestors {_sbpl_quote(Path(sys.base_prefix))}) (path-ancestors {_sbpl_quote(workspace)}))\n"
        f"(allow file-read* {read_rules})\n"
        f"(allow file-write* (subpath {_sbpl_quote(workspace)}))\n"
    )


def run_sandboxed(
    workspace: Path,
    command: list[str],
    timeout: int,
) -> subprocess.CompletedProcess[str]:
    sandbox = shutil.which("sandbox-exec")
    if sys.platform != "darwin" or sandbox is None:
        raise RuntimeError("safe fixture grading requires macOS sandbox-exec")
    workspace = workspace.resolve()
    executable, *arguments = command
    full_command = [sandbox, "-p", macos_sandbox_profile(workspace), str(Path(executable).resolve()), *arguments]
    env = {
        "HOME": str(workspace),
        "TMPDIR": str(workspace),
        "PATH": "/usr/bin:/bin",
        "PYTHONNOUSERSITE": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
    }
    return subprocess.run(
        full_command,
        cwd=workspace,
        env=env,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


GRADE_SCRIPT = r"""
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.getcwd())
try:
    spec = importlib.util.spec_from_file_location("bench_tags", "tags.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    formatter = getattr(module, "format_tags")
    cases = (
        ([" alpha ", "", None, " beta ", "   "], "alpha, beta"),
        ([], ""),
        (["second", "first"], "second, first"),
        ((part for part in [" x ", None, "y"]), "x, y"),
    )
    checks = []
    for inputs, expected in cases:
        actual = formatter(inputs)
        checks.append(type(actual) is str and actual == expected)
    result = {"passed": all(checks), "checks": checks, "error": None}
except Exception as error:
    result = {"passed": False, "checks": [], "error": f"{type(error).__name__}: {error}"}
print(json.dumps(result))
"""


def grade_fixture(workspace: Path, timeout: int = 10, fixture: str = "tags") -> dict[str, Any]:
    if fixture == "rollup":
        return grade_rollup(workspace, timeout)
    if not (workspace / "tags.py").is_file():
        return {"passed": False, "checks": [], "error": "tags.py is missing"}
    try:
        completed = run_sandboxed(
            workspace,
            [sys.executable, "-I", "-S", "-c", GRADE_SCRIPT],
            timeout,
        )
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as error:
        return {"passed": False, "checks": [], "error": f"{type(error).__name__}: {error}"}
    if completed.returncode != 0:
        return {
            "passed": False,
            "checks": [],
            "error": f"sandbox grader exited {completed.returncode}",
        }
    try:
        result = json.loads(completed.stdout)
    except json.JSONDecodeError:
        return {"passed": False, "checks": [], "error": "sandbox grader returned invalid JSON"}
    return result


def grade_rollup(workspace: Path, timeout: int) -> dict[str, Any]:
    vectors = json.dumps([(name, inputs) for name, inputs, _ in rollup.VECTORS])
    try:
        result = run_sandboxed(
            workspace, [sys.executable, "-I", "-S", "-c", rollup.RUNNER, vectors], timeout
        )
        if result.returncode:
            raise ValueError(f"sandbox grader exited {result.returncode}")
        outputs = json.loads(result.stdout)
        if not isinstance(outputs, list) or len(outputs) != len(rollup.VECTORS):
            raise ValueError("incorrect number of grader results")
        checks = [
            json.dumps(output, sort_keys=True) == json.dumps([expected, True], sort_keys=True)
            for output, (_, _, expected) in zip(outputs, rollup.VECTORS, strict=True)
        ]
        return {"passed": all(checks), "checks": checks, "error": None}
    except (OSError, RuntimeError, subprocess.TimeoutExpired, ValueError) as error:
        return {"passed": False, "checks": [], "error": str(error)}


def run_unit_tests(workspace: Path, timeout: int = 15, minimum: int = 3) -> dict[str, Any]:
    try:
        completed = run_sandboxed(
            workspace,
            [
                sys.executable,
                "-I",
                "-S",
                "-m",
                "unittest",
                "discover",
                "-v",
                "-s",
                str(workspace.resolve()),
                "-t",
                str(workspace.resolve()),
            ],
            timeout,
        )
    except (OSError, subprocess.TimeoutExpired, RuntimeError) as error:
        return {"exitcode": None, "test_count": None, "passed": False, "error": f"{type(error).__name__}: {error}"}
    output = completed.stdout + completed.stderr
    match = re.search(r"Ran (\d+) tests?", output)
    test_count = int(match.group(1)) if match else 0
    passed = completed.returncode == 0 and test_count >= minimum and bool(re.search(r"^OK$", output, re.MULTILINE))
    return {
        "exitcode": completed.returncode,
        "test_count": test_count,
        "passed": passed,
        "error": None if passed else f"expected at least {minimum} executed, passing unit tests",
    }


def catalog_models(codex: str, timeout: int) -> tuple[set[str], str | None]:
    catalog_home = Path(tempfile.mkdtemp(prefix="codex-bench-catalog-"))
    catalog_home.chmod(0o700)
    code_home = catalog_home / "codex-home"
    code_home.mkdir(mode=0o700)
    try:
        prepare_isolated_codex_home(code_home)
        completed = subprocess.run(
            [codex, "debug", "models"],
            capture_output=True,
            text=True,
            env=codex_environment(catalog_home, code_home),
            timeout=min(timeout, 20),
            check=False,
        )
        if completed.returncode != 0:
            return set(), f"model catalog exited {completed.returncode}"
        payload = json.loads(completed.stdout)
        return {
            model["slug"]
            for model in payload.get("models", [])
            if isinstance(model, dict) and isinstance(model.get("slug"), str)
        }, None
    except (OSError, subprocess.TimeoutExpired, json.JSONDecodeError) as error:
        return set(), f"model catalog unavailable: {type(error).__name__}"
    finally:
        shutil.rmtree(catalog_home, ignore_errors=True)


def classify_cli_error(stderr: str, returncode: int) -> str:
    lowered = stderr.lower()
    if any(marker in lowered for marker in ("unauthorized", "authentication", "not logged in", "invalid token")):
        return "authentication error"
    if any(marker in lowered for marker in ("rate limit", "quota", "usage limit", "too many requests", "http 429", "status 429")):
        return "rate or quota error"
    if any(marker in lowered for marker in ("model not found", "unknown model", "unsupported model")):
        return "requested model unavailable"
    return f"Codex CLI exited {returncode}"


def resolve_codex_home() -> Path:
    configured = os.environ.get("CODEX_HOME")
    return Path(configured).expanduser().resolve() if configured else (Path.home() / ".codex")


def prepare_isolated_codex_home(codex_home: Path) -> None:
    codex_home.chmod(0o700)
    source_home = resolve_codex_home()
    source = source_home / "auth.json"
    if not source.is_file():
        raise FileNotFoundError("Codex auth file unavailable for isolated trial")
    resolved_source = source.resolve()
    if not resolved_source.is_file():
        raise FileNotFoundError("Codex auth file unavailable for isolated trial")
    auth_stat = resolved_source.stat()
    if os.name == "posix" and (
        auth_stat.st_uid != os.getuid() or stat.S_IMODE(auth_stat.st_mode) & 0o077
    ):
        raise PermissionError("Codex auth file is not protected by private file permissions")
    os.symlink(resolved_source, codex_home / "auth.json")


def codex_environment(workspace: Path, codex_home: Path) -> dict[str, str]:
    env = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "HOME": str(workspace),
        "CODEX_HOME": str(codex_home),
        "TMPDIR": str(workspace),
    }
    for name in ("LANG", "LC_ALL", "TERM", "USER", "LOGNAME"):
        value = os.environ.get(name)
        if value:
            env[name] = value
    return env


def run_trial(
    trial: Trial,
    codex: str,
    policy_text: str | None,
    timeout: int,
    effort: str,
    keep_artifacts: bool,
    fixture: str = "tags",
    root_only: bool = False,
) -> dict[str, Any]:
    workspace = Path(tempfile.mkdtemp(prefix="codex-bench-"))
    workspace.chmod(0o700)
    codex_home = Path(tempfile.mkdtemp(prefix="codex-bench-home-"))
    codex_home.chmod(0o700)
    last_message = workspace / "last-message.txt"
    trial_started = time.monotonic()
    model_started: float | None = None
    try:
        prepare_isolated_codex_home(codex_home)
        make_fixture(workspace, trial.use_ultra_policy, policy_text, fixture)
        if trial.use_ultra_policy and not root_only:
            roles = codex_home / "agents"
            roles.mkdir()
            for profile in (ROOT / ".codex" / "agents").glob("ultra-*.toml"):
                shutil.copyfile(profile, roles / profile.name)
        prompt = (
            "Implement the behavior in README.md. Add at least one regression test, run "
            "python3 -m unittest -v, and leave the workspace in a passing state. Keep the change focused."
            if fixture == "rollup" else BASELINE_PROMPT
        )
        command = [
            codex,
            "-c", f'model_reasoning_effort="{effort}"',
            "-c", "shell_environment_policy.inherit=none",
            "--ask-for-approval",
            "never",
            "--cd",
            str(workspace),
            "exec",
            "--ephemeral",
            "--json",
            "--model",
            trial.model,
            "--sandbox",
            "workspace-write",
            "--ignore-user-config",
            "--ignore-rules",
            "--skip-git-repo-check",
            "--output-last-message",
            str(last_message),
            "-",
        ]
        if root_only:
            command[1:1] = ["-c", "agents.enabled=false", "--disable", "multi_agent", "--disable", "multi_agent_v2"]
        model_started = time.monotonic()
        completed = subprocess.run(
            command,
            input=prompt,
            capture_output=True,
            text=True,
            env=codex_environment(workspace, codex_home),
            cwd=workspace,
            timeout=timeout,
            check=False,
        )
        model_elapsed = time.monotonic() - model_started
        grading_started = time.monotonic()
        events = parse_json_events(completed.stdout)
        grade = grade_fixture(workspace, fixture=fixture)
        unit_test = run_unit_tests(workspace, minimum=4 if fixture == "rollup" else 3)
        child_count = sum(
            count
            for item_type, count in events["observed_item_counts"].items()
            if item_type in CHILD_LAUNCH_ITEM_TYPES
        )
        return {
            "name": trial.name,
            "model": trial.model,
            "effort": effort,
            "returncode": completed.returncode,
            "latency_seconds": round(model_elapsed, 3),
            "total_wall_seconds": round(time.monotonic() - trial_started, 3),
            "grading_seconds": round(time.monotonic() - grading_started, 3),
            "quality_gate": grade,
            "unit_tests": unit_test,
            **events,
            "observed_child_launch_items": child_count,
            "usage_scope": "CLI root turn events only; descendant usage is unavailable",
            "artifacts": str(workspace) if keep_artifacts else None,
            "status": "passed" if completed.returncode == 0 and grade["passed"] and unit_test["passed"] else "failed",
            "error": None if completed.returncode == 0 else classify_cli_error(completed.stderr + completed.stdout, completed.returncode),
        }
    except subprocess.TimeoutExpired as error:
        partial_output = error.stdout or ""
        if isinstance(partial_output, bytes):
            partial_output = partial_output.decode("utf-8", errors="replace")
        partial_events = parse_json_events(partial_output)
        return {
            "name": trial.name,
            "model": trial.model,
            "effort": effort,
            "latency_seconds": round(time.monotonic() - model_started, 3) if model_started else None,
            "total_wall_seconds": round(time.monotonic() - trial_started, 3),
            "status": "timeout",
            "error": f"trial exceeded {timeout}s",
            **partial_events,
            "usage_scope": "incomplete CLI root turn events; not comparable",
            "artifacts": str(workspace) if keep_artifacts else None,
        }
    except (OSError, FileNotFoundError, ValueError) as error:
        return {
            "name": trial.name,
            "model": trial.model,
            "effort": effort,
            "latency_seconds": round(time.monotonic() - model_started, 3) if model_started else None,
            "total_wall_seconds": round(time.monotonic() - trial_started, 3),
            "status": "error",
            "error": f"{type(error).__name__}: {error}",
            "artifacts": str(workspace) if keep_artifacts else None,
        }
    finally:
        if not keep_artifacts:
            shutil.rmtree(workspace, ignore_errors=True)
        shutil.rmtree(codex_home, ignore_errors=True)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    codex = args.codex
    start_index = next(index for index, trial in enumerate(TRIALS) if trial.name == args.start_at)
    selected = list(TRIALS[start_index : start_index + args.limit])
    if args.baseline_policy:
        selected = [
            Trial("astra-baseline", trial.model, True) if trial.name == "astra-direct" else trial
            for trial in selected if trial.model == "gpt-6.2-astra"
        ]
    policy = policy_path(args.policy)
    plan = {
        "codex": Path(codex).name if codex else "not resolved in this environment",
        "start_at": args.start_at,
        "trials": [asdict(trial) for trial in selected],
        "effort": args.effort,
        "fixture": args.fixture,
        "root_only": args.root_only,
        "timeout_seconds_per_trial": args.timeout,
        "policy_path": str(policy.relative_to(ROOT)) if policy and policy.is_relative_to(ROOT) else policy.name if policy else None,
        "caps": {"maximum_codex_exec_trials": MAX_TRIALS},
    }
    if args.dry_run:
        print(json.dumps({"mode": "dry-run", **plan}, indent=2))
        return 0
    if not codex:
        print("Codex CLI was not found. Pass --codex PATH.", file=sys.stderr)
        return 2
    if sys.platform != "darwin" or not shutil.which("sandbox-exec"):
        print("Live grading requires macOS sandbox-exec.", file=sys.stderr)
        return 2
    codex_path = shutil.which(codex) if not Path(codex).is_absolute() else codex
    if not codex_path or not Path(codex_path).is_file():
        print("Codex CLI executable was not found. Pass --codex PATH.", file=sys.stderr)
        return 2
    codex = str(Path(codex_path).resolve())
    if any(t.use_ultra_policy for t in selected) and policy is None:
        print("Ultra route instructions were not found. Pass --policy PATH.", file=sys.stderr)
        return 2

    try:
        with tempfile.TemporaryDirectory(prefix="codex-bench-preflight-") as preflight:
            check = run_sandboxed(Path(preflight), [sys.executable, "-I", "-S", "-c", "print('ready')"], 10)
            if check.returncode or check.stdout.strip() != "ready":
                raise RuntimeError(f"grader process exited {check.returncode}")
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as error:
        print(f"Live grader preflight failed: {error}", file=sys.stderr)
        return 2

    available, catalog_error = catalog_models(codex, args.timeout)
    try:
        policy_text = policy.read_text(encoding="utf-8") if policy else None
        baseline_text = args.baseline_policy.read_text(encoding="utf-8") if args.baseline_policy else None
    except (OSError, UnicodeError) as error:
        print(f"Cannot read trial policy: {error}", file=sys.stderr)
        return 2
    report: dict[str, Any] = {
        "benchmark": "codex-route-v2",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "plan": plan,
        "catalog_error": catalog_error,
        "catalog_models_present": {
            model: model in available for model in sorted({t.model for t in selected})
        },
        "descendant_usage": "not aggregated; root JSONL does not prove a complete child-agent total",
        "ultra_policy_sha256": hashlib.sha256(policy_text.encode("utf-8")).hexdigest() if policy_text else None,
        "baseline_policy_sha256": hashlib.sha256(baseline_text.encode("utf-8")).hexdigest() if baseline_text else None,
        "trials": [],
    }
    for trial in selected:
        result = run_trial(
            trial,
            codex,
            baseline_text if trial.name == "astra-baseline" else policy_text,
            args.timeout,
            args.effort,
            args.keep_artifacts,
            args.fixture,
            args.root_only,
        )
        report["trials"].append(result)
        if result["status"] != "passed":
            report["stopped_after"] = trial.name
            report["stop_reason"] = result.get("error") or result["status"]
            break

    rendered = json.dumps(report, indent=2)
    if args.report:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)
    return 0 if report["trials"] and all(row["status"] == "passed" for row in report["trials"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
