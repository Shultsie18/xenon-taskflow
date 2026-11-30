#!/usr/bin/env python3
"""Prepare and verify an evidence record for a committed Git review."""

import argparse
import json
from pathlib import Path
import subprocess
import sys


def git(*args: str) -> str:
    result = subprocess.run(
        ["git", "--no-optional-locks", "--no-replace-objects", *args],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if result.returncode:
        raise ValueError(result.stderr.strip() or "Git command failed")
    return result.stdout.strip()


def commit(ref: str) -> str:
    return git("rev-parse", "--verify", "--end-of-options", ref + "^{commit}")


def clean_head() -> str:
    head = commit("HEAD")
    index = git("ls-files", "-v", "-z")
    submodule_indexes = git("submodule", "foreach", "--quiet", "--recursive", "git ls-files -v -z")
    # Lowercase tags denote assume-unchanged. S denotes skip-worktree.
    if any(entry[:1].islower() or entry.startswith("S ") for entry in (index + submodule_indexes).split("\0")):
        raise ValueError("review requires a full checkout without assume-unchanged or skip-worktree entries")
    changes = git("status", "--porcelain=v1", "--untracked-files=normal", "--ignore-submodules=none")
    if changes or commit("HEAD") != head:
        raise ValueError("review requires a stable, clean Git checkout")
    return head


def distinct_checks(checks: object) -> list[str]:
    if not isinstance(checks, list) or not checks or any(
        not isinstance(check, str) or not check.strip() for check in checks
    ):
        raise ValueError("provide at least one nonblank acceptance check")
    if len(set(checks)) != len(checks):
        raise ValueError("acceptance checks must be distinct")
    return checks


def unique_fields(pairs: list[tuple[str, object]]) -> dict:
    fields: dict = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"duplicate JSON field {key!r}")
        fields[key] = value
    return fields


def read_record(path: Path) -> dict:
    record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(record, dict) or type(record.get("schema")) is not int or record["schema"] != 1:
        raise ValueError(f"{path}: expected an object with schema 1")
    return record


def verify(scope: dict, receipt: dict) -> bool:
    required = distinct_checks(scope.get("checks"))
    head = clean_head()
    if scope.get("head") != head:
        raise ValueError(f"stale review scope: current HEAD is {head}")
    base = scope.get("base")
    if not isinstance(base, str) or commit(base) != base:
        raise ValueError("review scope must contain a full base commit ID")
    if receipt.get("head") != head or receipt.get("base") != base:
        raise ValueError("receipt covers a different base or head commit")

    results = receipt.get("checks")
    if not isinstance(results, dict):
        raise ValueError("receipt checks must be an object")
    missing, unexpected = set(required) - results.keys(), results.keys() - set(required)
    if missing or unexpected:
        raise ValueError(f"receipt checks differ from scope: missing {sorted(missing)}, unexpected {sorted(unexpected)}")

    blocked = []
    for check in required:
        result = results[check]
        if not isinstance(result, dict) or result.get("status") not in ("pass", "fail", "unverified"):
            raise ValueError(f"invalid status for {check!r}: use pass, fail or unverified")
        evidence = result.get("evidence")
        if not isinstance(evidence, str) or not evidence.strip():
            raise ValueError(f"missing evidence for {check!r}")
        if result["status"] != "pass":
            blocked.append((check, result["status"]))

    if clean_head() != head:
        raise ValueError("HEAD changed during verification")
    for check, status in blocked:
        print(f"HOLD ({status}): {check}")
    if not blocked:
        print(f"PASS: {len(required)} recorded checks for {head}")
    return not blocked


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    prepare = actions.add_parser("prepare", help="print the exact commits and required checks as JSON")
    prepare.add_argument("--base", required=True, help="revision to compare against")
    prepare.add_argument("--check", action="append", required=True, help="required acceptance check (repeatable)")
    gate = actions.add_parser("verify", help="check a reviewer receipt against the scope and current HEAD")
    gate.add_argument("scope", type=Path)
    gate.add_argument("receipt", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "prepare":
            checks = distinct_checks([check.strip() for check in args.check])
            print(json.dumps({"schema": 1, "base": commit(args.base), "head": clean_head(), "checks": checks}, indent=2))
            return 0
        return 0 if verify(read_record(args.scope), read_record(args.receipt)) else 1
    except (OSError, ValueError) as error:
        print(f"Review blocked: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
