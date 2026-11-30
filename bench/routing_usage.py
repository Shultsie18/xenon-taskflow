"""Read safe, isolated Codex session usage telemetry for route comparisons."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any


USAGE_KEYS = (
    "input_tokens",
    "cached_input_tokens",
    "output_tokens",
    "reasoning_output_tokens",
    "total_tokens",
)
KNOWN_ROLES = {f"{prefix}-{role}" for prefix in ("ultra", "nexus", "taskflow")
               for role in ("scout", "builder", "solver", "reviewer", "qa")}


def _usage(value: Any) -> dict[str, int] | None:
    if not isinstance(value, dict) or any(type(value.get(key)) is not int or value[key] < 0 for key in USAGE_KEYS):
        return None
    if value["cached_input_tokens"] > value["input_tokens"] or value["reasoning_output_tokens"] > value["output_tokens"]:
        return None
    if value["total_tokens"] != value["input_tokens"] + value["output_tokens"]:
        return None
    return {key: value[key] for key in USAGE_KEYS}


def _session_usage(events: list[dict[str, Any]]) -> dict[str, int] | None:
    cumulative: dict[str, int] | None = None
    for event in events:
        if event.get("type") != "event_msg":
            continue
        payload = event.get("payload")
        if not isinstance(payload, dict) or payload.get("type") != "token_count":
            continue
        info = payload.get("info")
        if info is None:
            continue
        if not isinstance(info, dict):
            return None
        total = _usage(info.get("total_token_usage"))
        if total is None:
            return None
        if cumulative is not None and any(total[key] < cumulative[key] for key in USAGE_KEYS):
            return None
        cumulative = total
    return cumulative


def _task_interval(events: list[dict[str, Any]]) -> tuple[datetime, datetime] | None:
    started = None
    for event in events:
        payload = event.get("payload")
        if event.get("type") != "event_msg" or not isinstance(payload, dict):
            continue
        kind = payload.get("type")
        timestamp = event.get("timestamp")
        if kind not in {"task_started", "task_complete"} or not isinstance(timestamp, str):
            continue
        try:
            moment = datetime.fromisoformat(timestamp)
        except ValueError:
            continue
        if moment.tzinfo is None:
            continue
        if kind == "task_started" and started is None:
            started = moment
        elif kind == "task_complete" and started is not None and moment > started:
            return started, moment
    return None


def _max_parallel(records: list[dict[str, Any]]) -> int | None:
    points = []
    for record in records:
        interval = record["interval"]
        if interval is None:
            return None
        start, end = interval
        points.extend(((start, 1), (end, -1)))
    active = peak = 0
    for _, delta in sorted(points):
        active += delta
        peak = max(peak, active)
    return peak


def _read_file(path: Path) -> dict[str, Any] | None:
    events: list[dict[str, Any]] = []
    if path.is_symlink() or not path.is_file():
        return None
    try:
        with path.open("r", encoding="utf-8") as stream:
            for line in stream:
                if not line.strip():
                    continue
                event = json.loads(line)
                if not isinstance(event, dict):
                    return None
                events.append(event)
    except (OSError, UnicodeError, json.JSONDecodeError):
        return None

    metas = [event.get("payload") for event in events if event.get("type") == "session_meta"]
    ids = [meta.get("id") for meta in metas if isinstance(meta, dict) and isinstance(meta.get("id"), str)]
    if len(ids) != 1:
        return None
    parent_ids: list[str] = []
    role_values: list[str] = []
    for meta in metas:
        if not isinstance(meta, dict):
            continue
        source = meta.get("source")
        subagent = source.get("subagent") if isinstance(source, dict) else None
        spawn = subagent.get("thread_spawn") if isinstance(subagent, dict) else None
        if not isinstance(spawn, dict):
            continue
        parent = spawn.get("parent_thread_id")
        if isinstance(parent, str):
            parent_ids.append(parent)
        for key in ("agent_role", "agent_path"):
            value = spawn.get(key)
            if isinstance(value, str):
                role_values.append(value)
                break
    role = role_values[0] if role_values and len(set(role_values)) == 1 else None
    if role is not None and role not in KNOWN_ROLES:
        role = role.replace("\\", "/").rsplit("/", 1)[-1].removesuffix(".toml").removesuffix(".md")
        if role not in KNOWN_ROLES:
            role = None
    parents = set(parent_ids)
    return {
        "id": ids[0],
        "parent_ids": parents,
        "role": role,
        "usage": _session_usage(events),
        "interval": _task_interval(events),
    }


def _sum_usage(usages: list[dict[str, int]]) -> dict[str, int]:
    return {key: sum(usage[key] for usage in usages) for key in USAGE_KEYS}


def read_usage(
    sessions_dir: Path,
    root_id: str,
    expected_children: set[str] | None = None,
) -> dict[str, Any]:
    """Read only the supplied isolated sessions directory.

    Results deliberately omit filesystem paths, session IDs, prompts, and
    unrecognized role names. ``expected_children`` optionally crosschecks the
    set of observed child session IDs supplied by the CLI event stream.
    """
    records: list[dict[str, Any]] = []
    corrupt = False
    try:
        files = sorted(sessions_dir.glob("**/*.jsonl"))
        for path in files:
            record = _read_file(path)
            if record is None:
                corrupt = True
            else:
                records.append(record)
    except OSError:
        files = []
        corrupt = True

    by_id: dict[str, list[dict[str, Any]]] = {}
    for record in records:
        by_id.setdefault(record["id"], []).append(record)
    root_matches = by_id.get(root_id, [])
    root = root_matches[0] if len(root_matches) == 1 else None
    descendants: set[str] = set()
    observed_children: list[dict[str, Any]] = []
    parents = {root_id}
    ambiguous_parent = False
    while parents:
        ambiguous_parent = ambiguous_parent or any(
            record["id"] not in descendants
            and len(record["parent_ids"]) != 1
            and bool(record["parent_ids"] & parents)
            for record in records
        )
        level = [
            record
            for record in records
            if record["id"] not in descendants
            and len(record["parent_ids"]) == 1
            and record["parent_ids"] <= parents
        ]
        if not level:
            break
        observed_children.extend(level)
        descendants.update(record["id"] for record in level)
        parents = {record["id"] for record in level}
    observed_ids = [record["id"] for record in observed_children]
    duplicate_ids = len(observed_ids) != len(set(observed_ids))

    workers = []
    for record in sorted(observed_children, key=lambda row: (row["role"] or "", row["id"])):
        role = record["role"]
        workers.append({
            "role": role if role in KNOWN_ROLES else "worker",
            "usage": record["usage"],
        })

    # This directory belongs to a single trial. An orphan or second root means
    # the observed tree cannot account for everything billed to that trial.
    tree_complete = len(records) == 1 + len(descendants) and not ambiguous_parent
    worker_observation = root is not None and not corrupt and tree_complete
    complete = worker_observation and not duplicate_ids and not ambiguous_parent
    if expected_children is not None and set(observed_ids) != expected_children:
        complete = False
    usages = []
    if root is None or root["usage"] is None:
        complete = False
    else:
        usages.append(root["usage"])
    for worker, record in zip(workers, sorted(observed_children, key=lambda row: (row["role"] or "", row["id"]))):
        if worker["usage"] is None or worker["role"] == "worker":
            complete = False
        else:
            usages.append(worker["usage"])
    total_usage = _sum_usage(usages) if complete else None
    return {
        "workers": workers,
        "completed_workers": sum(record["interval"] is not None for record in observed_children),
        "max_parallel_workers": _max_parallel(observed_children) if worker_observation and not duplicate_ids else None,
        "worker_observation": worker_observation,
        "complete": complete,
        "total_usage": total_usage,
        "root_usage": root["usage"] if root else None,
    }
