#!/usr/bin/env python3
"""Run one authenticated, isolated fixture trial and emit sanitized observations."""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import time
from collections import Counter
from pathlib import Path

if __package__:
    from . import routing, routing_usage, run, trials_fixtures as fixtures
else:
    import routing
    import routing_usage
    import run
    import trials_fixtures as fixtures

ASTRA, SOL, LUNA = "gpt-6.2-astra", "gpt-6.2-sol", "gpt-6-luna"
ROUTES = {
    "astra-direct": (ASTRA, "low", []), "sol-direct": (SOL, "low", []),
    "luna-direct": (LUNA, "high", []), "astra-medium": (ASTRA, "medium", []),
    "astra-high": (ASTRA, "high", []),
    "astra-one-worker": (ASTRA, "low", ["ultra-builder"]),
    "astra-two-workers": (ASTRA, "low", ["ultra-builder"]*2),
    "astra-sol-review": (ASTRA, "low", ["ultra-reviewer"]),
    "sol-astra-qa": (SOL, "low", ["ultra-qa"]),
    "astra-astra-qa": (ASTRA, "low", ["ultra-qa"]),
}
WORK = {
    "astra-one-worker": "Delegate the implementation of normalize.py ONLY to one ultra-builder using spawn_agent with fork_turns=none. Give it the normalization contract. You own rollup.py and tests. Work concurrently, wait, integrate and verify. Do not create other agents.",
    "astra-two-workers": "Launch two independent ultra-builder agents using spawn_agent with fork_turns=none before waiting. Assign normalize.py and rollup.py respectively, supplying each file's contract. You own tests. Wait, integrate and verify. Do not create other agents.",
    "astra-sol-review": "After implementing, ask exactly one ultra-reviewer using spawn_agent with fork_turns=none for a read-only review against README.md. Wait, fix any concrete findings, verify and finish.",
    "sol-astra-qa": "Ask one ultra-qa using spawn_agent with fork_turns=none for independent, read-only review of ledger.py against README.md and spec.json. Require findings as JSON with the exact IDs. Wait and independently reconcile its findings before returning your own JSON.",
    "astra-astra-qa": "Ask one ultra-qa using spawn_agent with fork_turns=none for independent, read-only review of ledger.py against README.md and spec.json. Require findings as JSON with the exact IDs. Wait and independently reconcile its findings before returning your own JSON.",
}
USAGE = ("input_tokens", "cached_input_tokens", "output_tokens", "reasoning_output_tokens", "total_tokens")
# Delegated prompts and their sign-off contracts are fixture-specific.
DELEGATED_FIXTURES = {
    "astra-one-worker":fixtures.MULTI, "astra-two-workers":fixtures.MULTI,
    "astra-sol-review":"render-v1", "sol-astra-qa":"ledger-v1", "astra-astra-qa":"ledger-v1",
}
WORK["astra-sol-review"] += ' Require the reviewer to run shasum -a 256 render.py and return only JSON with verdict equal to "pass" or "hold" and artifact_sha256 equal to its reviewed digest. Wait for final completion. If you repair a finding, the earlier verdict does not sign off later code.'
for _route in ("sol-astra-qa", "astra-astra-qa"):
    WORK[_route] += " Wait for the child to complete its final answer, even if it sends preliminary findings."
APP_CLI = Path("/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex")


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def child_receipts(raw, root_id):
    """Match v2 parent spawn receipts to child session metadata by unique path."""
    parent = raw.get(root_id, [])
    calls = {e["payload"].get("call_id") for e in parent
             if e["type"] == "response_item" and e["payload"].get("type") == "function_call"
             and e["payload"].get("name") == "spawn_agent"}
    receipts = []
    for event in parent:
        p = event["payload"]
        if event["type"] == "response_item" and p.get("type") == "function_call_output" and p.get("call_id") in calls:
            try:
                result = json.loads(p["output"])
            except (KeyError,TypeError,ValueError):
                continue
            if isinstance(result,dict) and isinstance(result.get("task_name"),str):
                receipts.append(result["task_name"])
    paths = {}
    for key,events in raw.items():
        if key == root_id:
            continue
        meta = next(e["payload"] for e in events if e["type"] == "session_meta")
        source = meta.get("source")
        info = source.get("subagent",{}).get("thread_spawn",{}) if isinstance(source,dict) else {}
        path = info.get("agent_path")
        if not isinstance(path,str) or path in paths or info.get("parent_thread_id") != root_id:
            return False
        paths[path] = key
    return len(calls) == len(receipts) == len(paths) and set(paths) == set(receipts)


def native_records(home, cli, errors):
    """Reconcile each response with cumulative thread totals and the CLI root total."""
    root_id, _, _ = routing.read_events(cli)
    rows = []
    raw = {}
    error_codes = set()
    if errors:
        error_codes.add("cli-error")
    for path in (home/"sessions").glob("**/*.jsonl"):
        if path.is_symlink():
            error_codes.add("unexpected-file")
            continue
        try:
            stream = [json.loads(line) for line in path.read_text().splitlines() if line]
            if not all(isinstance(e,dict) and isinstance(e.get("payload"),dict) and isinstance(e.get("type"),str) for e in stream):
                raise ValueError("invalid record")
        except (OSError,UnicodeError,ValueError):
            error_codes.add("unreadable-session")
            continue
        metas = [e["payload"] for e in stream if e["type"] == "session_meta"]
        if len(metas) != 1:
            error_codes.add("ambiguous-meta")
            continue
        meta = metas[0]
        ident = meta.get("id")
        if not ident or ident in raw:
            error_codes.add("ambiguous-session")
            continue
        raw[ident] = stream
        source = meta.get("source")
        spawn = source.get("subagent",{}).get("thread_spawn",{}) if isinstance(source,dict) else {}
        role = "root" if ident == root_id else spawn.get("agent_role")
        if role not in {"root", *routing_usage.KNOWN_ROLES}:
            role = "unknown"
            error_codes.add("unknown-role")
        if ident != root_id and spawn.get("parent_thread_id") != root_id:
            error_codes.add("unexpected-descendant")
        contexts = {(e["payload"].get("model"),e["payload"].get("effort")) for e in stream if e["type"] == "turn_context"}
        model,effort = next(iter(contexts)) if len(contexts) == 1 else (None,None)
        if model not in {ASTRA,SOL,LUNA} or effort not in {"low","medium","high","xhigh","max","ultra"}:
            error_codes.add("missing-model-context")
            model,effort = None,None
        rec = [e["payload"] for e in stream if e["type"] == "token_usage_record"]
        usage = routing_usage._session_usage(stream)
        seen = set()
        sums = Counter()
        valid = bool(rec)
        for r in rec:
            rid = r.get("response_id")
            u = routing_usage._usage(r.get("usage"))
            if not rid or rid in seen or not u or r.get("thread_id") != ident:
                valid = False
                continue
            seen.add(rid)
            sums.update(u)
        if not valid or dict(sums) != usage or rec[-1].get("thread_token_usage",{}).get("total_tokens") != sums["total_tokens"]:
            error_codes.add("unreconciled-response-usage")
        if routing_usage._task_interval(stream) is None:
            error_codes.add("incomplete-session")
        rows.append({"role":role,"model":model,"effort":effort,"usage":usage,"responses":len(rec)})
    root = next((s for s in rows if s["role"] == "root"),None)
    cli_usage = run.parse_json_events(cli)["usage"]
    if not root or not root["usage"] or not cli_usage or any(root["usage"][k] != cli_usage.get(k) for k in USAGE[:3]):
        error_codes.add("unreconciled-root")
    # v2 records native spawns in root rollout's function outputs, even when
    # exec --json only streams their plain-text collaboration notifications.
    children = set(raw)-{root_id}
    observed = set()
    for event in raw.get(root_id,[]):
        payload = event["payload"]
        kind = payload.get("type")
        if event["type"] == "event_msg" and kind == "collab_agent_spawn_end":
            child = payload.get("new_thread_id") or payload.get("receiver_thread_id")
            if child:
                observed.add(child)
    _, cli_children, _ = routing.read_events(cli)
    observed.update(cli_children)
    if (observed and observed != children) or not child_receipts(raw,root_id):
        error_codes.add("unreconciled-child-inventory")
    intervals = [{"interval":routing_usage._task_interval(raw[c])} for c in children]
    peak = routing_usage._max_parallel(intervals)
    return sorted(rows,key=lambda row: row["role"] != "root"), sorted(error_codes), peak, raw


def reviewer_passed(fixture,role,work,events):
    """Use the completed, read-only reviewer's own verdict, scoped to its contract."""
    expected = {"ultra-qa":"ledger-v1","ultra-reviewer":"render-v1"}
    if fixture != expected.get(role):
        return False
    contexts = [e["payload"] for e in events if e["type"] == "turn_context"]
    if not contexts or any(p.get("sandbox_policy",{}).get("type") != "read-only" for p in contexts):
        return False
    final = [e["payload"].get("last_agent_message") for e in events
             if e["type"]=="event_msg" and e["payload"].get("type")=="task_complete"]
    if len(final)!=1 or not isinstance(final[0],str):
        return False
    try:
        if role=="ultra-qa":
            return fixtures.grade(work,fixture,{},final[0]) == {"findings":True}
        verdict=json.loads(final[0])
        return verdict == {"verdict":"pass", "artifact_sha256":hashlib.sha256((work/"render.py").read_bytes()).hexdigest()}
    except (ValueError,TypeError,KeyError,OSError):
        return False


def session_role(events):
    meta = next(e["payload"] for e in events if e["type"]=="session_meta")
    source = meta.get("source")
    return source.get("subagent",{}).get("thread_spawn",{}).get("agent_role") if isinstance(source,dict) else "root"


def trial(codex, fixture, route, run_id, stage, timeout):
    model, effort, roles = ROUTES[route]
    if roles and DELEGATED_FIXTURES.get(route) != fixture:
        raise ValueError("delegated route does not have a review or ownership contract for this fixture")
    version = subprocess.check_output([codex,"--version"],text=True).strip().split()[-1]
    with tempfile.TemporaryDirectory(prefix="ultra-adaptive-") as scratch:
        root = Path(scratch).resolve()
        home, work = root/"client", root/"fixture"
        home.mkdir(mode=0o700)
        work.mkdir(mode=0o700)
        prompt = fixtures.seed(work,fixture)
        initial = {p.name:p.read_text() for p in sorted(work.iterdir()) if p.is_file()}
        task_prompt_sha256 = digest(prompt)
        if roles:
            (home/"agents").mkdir()
            for role in set(roles):
                source = run.ROOT/"bench"/"historical"/"agents"/(role+".toml")
                profile = source.read_text()
                if role in {"ultra-qa","ultra-reviewer"} and "sandbox_mode" not in profile:
                    profile = 'sandbox_mode = "read-only"\n' + profile
                (home/"agents"/(role+".toml")).write_text(profile)
            prompt += " "+WORK[route]
        run.prepare_isolated_codex_home(home)
        output = root/"last.txt"
        cmd = [codex,"--ask-for-approval","never","--cd",str(work),"-c",f'model_reasoning_effort="{effort}"',
               "-c","shell_environment_policy.inherit=none","-c","features.apps=false","-c","features.plugins=false",
               *routing.agent_args(bool(roles)),"exec","--json","--model",model,"--sandbox",
               "read-only" if fixture=="ledger-v1" else "workspace-write","--ignore-user-config","--ignore-rules",
               "--skip-git-repo-check","--output-last-message",str(output),"-"]
        start = time.monotonic()
        try:
            process = subprocess.run(cmd,input=prompt,text=True,capture_output=True,cwd=work,
                                     env=run.codex_environment(work,home),timeout=timeout)
            cli = process.stdout
            error = run.classify_cli_error(process.stderr+cli,process.returncode) if process.returncode else None
        except OSError:
            cli, error = "", "client could not start"
        except subprocess.TimeoutExpired as exc:
            partial = exc.stdout or b""
            cli = partial.decode("utf-8","replace") if isinstance(partial,bytes) else partial
            error = "timeout"
        elapsed = round(time.monotonic()-start,3)
        sessions, issues, peak, raw = native_records(home,cli,error)
        try:
            answer = output.read_text() if output.is_file() else ""
            checks = fixtures.grade(work,fixture,initial,answer)
            graded = True
        except (OSError,ValueError,TypeError,KeyError,RuntimeError,subprocess.TimeoutExpired,SyntaxError):
            graded,checks = False,{"grader_completed":False}
        actual_roles = [s["role"] for s in sessions if s["role"]!="root"]
        checks["route"] = sorted(actual_roles)==sorted(roles) and bool(sessions) and (
            sessions[0]["model"], sessions[0]["effort"]) == (model,effort)
        expected_workers = {"ultra-builder":(LUNA,"high"), "ultra-qa":(ASTRA,"high"),
                            "ultra-reviewer":(SOL,"medium")}
        checks["route"] = checks["route"] and all((s["model"],s["effort"]) == expected_workers.get(s["role"]) for s in sessions if s["role"] != "root")
        if len(roles)>1:
            checks["parallelism"] = peak == len(roles)
        verdicts = {}
        for role,field in (("ultra-qa","independent_qa"),("ultra-reviewer","independent_review")):
            if role in roles:
                matching = [events for events in raw.values() if session_role(events)==role]
                checks[field] = len(matching)==1 and reviewer_passed(fixture,role,work,matching[0])
                verdicts[field+"_passed"] = checks[field]
        row = dict(host="codex-desktop-cli-"+version, task=fixtures.CASES[fixture], fixture=fixture,
                   fixture_sha256=digest(fixtures.stable_json(initial)), acceptance="external-"+fixture+"-v1",
                   task_prompt_sha256=task_prompt_sha256, prompt_sha256=digest(prompt), route=route, run=run_id, stage=stage, sessions=sessions,
                   max_parallel_workers=peak,graded=graded,passed=not error and all(checks.values()),checks=checks,
                   usage_complete=not issues,telemetry_issues=issues,error=error,latency_seconds=elapsed,
                   retries=0, repairs=0,human_interventions=0,rubric_score=sum(checks.values())/len(checks),
                   **verdicts)
        return row


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--codex",default=str(APP_CLI) if APP_CLI.exists() else shutil.which("codex"))
    p.add_argument("--fixture",choices=fixtures.CASES,required=True)
    p.add_argument("--route",choices=ROUTES,required=True)
    p.add_argument("--run",required=True)
    p.add_argument("--stage",choices=("calibration","holdout"),required=True)
    p.add_argument("--timeout",type=int,default=180)
    p.add_argument("--out",type=Path,required=True,help="new JSON observation path")
    args=p.parse_args()
    if args.out.exists():
        p.error("result already exists")
    row=trial(args.codex,args.fixture,args.route,args.run,args.stage,args.timeout)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    with args.out.open("x") as f:
        json.dump(row,f,indent=2)
        f.write("\n")
    print(json.dumps({k:row[k] for k in ("task","route","passed","usage_complete","error","telemetry_issues","elapsed_seconds")}))


if __name__=="__main__":
    main()
