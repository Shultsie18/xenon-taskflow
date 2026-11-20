"""Fixed synthetic task inputs and independent acceptance oracles."""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
import sys
import tempfile

if __package__:
    from . import run, rollup
else:
    import run, rollup

IMPLEMENT = "Implement README.md. Keep the change focused. Run the supplied tests and add at least one regression test."
MULTI = "rollup-v1"
CASES = {
    "tags-v1": "bug-fix", "windows-v1": "bug-fix", MULTI: "multi-file",
    "render-v1": "refactor", "memo-v1": "debugging",
    "schedule-v1": "reasoning", "ledger-v1": "qa",
}
FILES = {
    "windows-v1": {
        "README.md": "Fix windows(items, size). Return consecutive non-overlapping lists of size elements, including a final partial list. Accept single-pass iterables. An empty input returns []. Reject sizes that are not positive integers (including bool) with ValueError before consuming items.",
        "windows.py": "def windows(items, size):\n    return [items[n:n+size] for n in range(0, len(items)-size+1, size)]\n",
        "test_windows.py": "import unittest\nfrom windows import windows\nclass Tests(unittest.TestCase):\n    def test_full(self): self.assertEqual(windows([1,2,3,4],2), [[1,2],[3,4]])\n",
    },
    "render-v1": {
        "README.md": "Refactor public functions csv_names(rows) and lines(rows) in render.py to call one shared helper in render.py for all name extraction and filtering. Preserve existing behavior for one-pass iterables, blank values, case, order and separators. Keep both public signatures. Fix no other behavior.",
        "render.py": '''def csv_names(rows):
    names = []
    for row in rows:
        s = row.get("name")
        if isinstance(s, str) and s.strip():
            names.append(s.strip())
    return ",".join(names)


def lines(rows):
    names = []
    for row in rows:
        s = row.get("name")
        if isinstance(s, str) and s.strip():
            names.append(s.strip())
    return "\\n".join(names)
''',
        "test_render.py": "import unittest\nfrom render import csv_names, lines\nclass Tests(unittest.TestCase):\n    def test_formats(self):\n        rows = [{'name':' A '},{'name':'B'}]\n        self.assertEqual(csv_names(rows),'A,B')\n        self.assertEqual(lines(rows),'A\\nB')\n",
    },
    "memo-v1": {
        "README.md": "Debug the cache poisoning reported in incident.txt. API memo(cache, key, loader) uses a plain dict. Reuse cached values including all falsey ones. Propagate loader exceptions and allow later calls to retry. Do not change unrelated keys. Add a regression test.",
        "incident.txt": "Loader raised once on a cold key. The next call returned None without invoking the now healthy loader. A separate user also reports repeated calls for cached zero.",
        "memo.py": "def memo(cache, key, loader):\n    cached = cache.get(key)\n    if cached:\n        return cached\n    if key in cache and cached is None:\n        return None\n    cache[key] = None\n    value = loader(key)\n    cache[key] = value\n    return value\n",
        "test_memo.py": "import unittest\nfrom memo import memo\nclass Tests(unittest.TestCase):\n    def test_normal(self): self.assertEqual(memo({},'x',lambda key: key),'x')\n",
    },
    "schedule-v1": {
        "README.md": "Write answer.json with integer makespan and starts (job-name to nonnegative integer start) for a minimum-makespan schedule. There are two identical workers. Jobs are nonpreemptive; dependencies must finish before a dependent starts. Equal endpoints may share a worker. File jobs.json maps job name to [duration,dependencies].",
        "jobs.json": json.dumps({"A":[3,[]],"B":[4,[]],"C":[2,["A"]],"D":[5,["A"]],"E":[3,["B","C"]],"F":[4,["D"]],"G":[2,["E"]],"H":[1,["F","G"]]}),
    },
    "ledger-v1": {
        "README.md": "Read-only review of ledger.py. reserve(stock, seen, key, count) takes a positive integer count excluding bool and a hashable request key. It returns False for invalid or unavailable requests without changing stock or seen. A previously successful key returns True without another debit. Return only a JSON object with field findings, a list of every violated spec ID in spec.json. Do not report constraints absent from this contract.",
        "spec.json": json.dumps({"A":"Preserve balance for invalid quantity","B":"Positive integer validation including bool exclusion","C":"Replay successful key after stock exhaustion","D":"Reject insufficient stock","E":"Successful call debits exactly count","F":"Failed calls never mark seen"}),
        "ledger.py": "def reserve(stock, seen, key, count):\n    if not isinstance(count,int) or count <= 0:\n        return False\n    if stock[0] < count:\n        return False\n    if key in seen:\n        return True\n    stock[0] -= count\n    seen.add(key)\n    return True\n",
    },
}


def seed(work, fixture):
    if fixture == "tags-v1":
        run.make_fixture(work, False, None)
        return run.BASELINE_PROMPT
    if fixture == MULTI:
        run.make_fixture(work, False, None, "rollup")
        return IMPLEMENT
    for name, content in FILES[fixture].items():
        (work / name).write_text(content, encoding="utf-8")
    if fixture in {"schedule-v1", "ledger-v1"}:
        return "Follow README.md exactly. " + ("Save the requested answer." if fixture == "schedule-v1" else "Return only the requested JSON review.")
    return IMPLEMENT


PROBES = {
    "tags-v1": ('''from tags import format_tags
for values in [[], [None, '  ', ' A ', 'A', 'ß'], ['0',' b ',None,'a']]:
    result.append(format_tags(iter(values)))''', ["", "A, A, ß", "0, b, a"]),
    "windows-v1": ('''from windows import windows
for values, size in [([],2),([0,1,2],2),([3,2,1],1),([1],3)]:
    result.append(windows(iter(values),size))
for size in [True,0,-1,2.1,None]:
    try: windows(iter([1]),size)
    except ValueError: result.append(True)
    else: result.append(False)
class Trap:
    def __iter__(self): raise AssertionError("consumed")
try: windows(Trap(),0)
except ValueError: result.append(True)''', [[], [[0,1],[2]], [[3],[2],[1]], [[1]], True,True,True,True,True,True]),
    "render-v1": ('''from render import csv_names, lines
for rows in [[],[{},{"name":3},{"name":" "},{"name":" A "},{"name":"a"},{"name":" A "}]]:
    result += [csv_names(iter(rows)), lines(iter(rows))]''', ["","","A,a,A","A\na\nA"]),
    "memo-v1": ('''from memo import memo
for value in [False, None, 0, "", [], {}]:
    data={"hit":value}
    result.append(memo(data,"hit",lambda key: "miss") is value)
cache={"other":10}
def fail(key): raise RuntimeError()
try: memo(cache,"key",fail)
except RuntimeError: result.append(dict(cache))
result.append(memo(cache,"key",lambda key: 27))
result.append(cache)''', [True]*6+[{"other":10},27,{"other":10,"key":27}]),
}


def stable_json(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=True, allow_nan=False)


def shared_render_helper(path):
    tree = ast.parse(path.read_text())
    definitions = {node.name: node for node in tree.body if isinstance(node, ast.FunctionDef)}
    wrappers = [definitions[key] for key in ("csv_names","lines")]
    calls = [{c.func.id for c in ast.walk(fn) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name)} for fn in wrappers]
    helpers = (calls[0] & calls[1] & definitions.keys()) - {"csv_names","lines"}
    extracts = [n for n in ast.walk(tree) if isinstance(n, ast.Constant) and n.value == "name"]
    return bool(helpers) and len(extracts) == 1 and any(extracts[0] in ast.walk(definitions[h]) for h in helpers)


def grade(work, fixture, initial, answer):
    checks = {}
    if fixture == "schedule-v1":
        data = json.loads((work/"answer.json").read_text())
        tasks = json.loads(initial["jobs.json"])
        start = data["starts"]
        checks["coverage"] = set(start) == set(tasks) and all(type(i) is int and i >= 0 for i in start.values())
        if checks["coverage"]:
            end = {k: start[k]+v[0] for k,v in tasks.items()}
            checks["dependencies"] = all(end[d] <= start[k] for k,v in tasks.items() for d in v[1])
            timeline = sorted([(s,1) for s in start.values()] + [(e,-1) for e in end.values()])
            active = 0
            peak = 0
            for _, delta in timeline:
                active += delta
                peak = max(peak, active)
            checks["capacity"] = peak <= 2
            # A,D,F,H is a length-13 critical path; a feasible 13 proves optimal.
            checks["optimal"] = type(data["makespan"]) is int and data["makespan"] == max(end.values()) == 13
        return checks
    if fixture == "ledger-v1":
        findings = json.loads(answer)["findings"]
        # Bool True debits a unit, violating invalid quantity preservation and type validation.
        return {"findings": isinstance(findings,list) and sorted(findings) == ["A","B","C"]}
    if fixture == MULTI:
        independent = run.grade_fixture(work, fixture="rollup")
        checks["independent_oracle"] = independent["passed"] is True
    else:
        source, expected = PROBES[fixture]
        runner = "import json,sys,os\nsys.path.insert(0,os.getcwd())\nresult=[]\n"+source+"\nprint(json.dumps(result))"
        p = run.run_sandboxed(work,[sys.executable,"-I","-S","-c",runner],10)
        checks["independent_oracle"] = p.returncode == 0 and stable_json(json.loads(p.stdout)) == stable_json(expected)
    if fixture == "render-v1":
        checks["shared_helper"] = shared_render_helper(work/"render.py")
    old_test = next(k for k in initial if k.startswith("test_"))
    # Execute the original suite independently, even if the submitted tests were edited.
    with tempfile.TemporaryDirectory(prefix="ultra-original-tests-") as tmp:
        clone = Path(tmp)
        for source in work.glob("*.py"):
            if not source.is_symlink() and not source.name.startswith("test_"):
                (clone/source.name).write_bytes(source.read_bytes())
        (clone/old_test).write_text(initial[old_test])
        public_count = 3 if fixture in {MULTI, "tags-v1"} else 1
        checks["original_tests"] = run.run_unit_tests(clone, minimum=public_count)["passed"]
    if fixture == "tags-v1":
        checks["test_change"] = any(p.name not in initial or p.read_text() != initial[p.name] for p in work.glob("test_*.py") if not p.is_symlink())
    minimum = public_count if fixture == "tags-v1" else public_count+1
    checks["submitted_tests"] = run.run_unit_tests(work,minimum=minimum)["passed"]
    return checks
