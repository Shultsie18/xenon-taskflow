"""Synthetic multicomponent task with fixed public and independent checks."""

FILES = {
    "README.md": '''# Batch rollup

Fix `summarize(events)` in `rollup.py` and its normalization in `normalize.py`.
The function accepts a one-pass iterable of event dictionaries. Each valid
event has a string `team` and a positive integer `count` (excluding booleans).
Trim and case-fold team keys, discard empty ones, and return a dictionary
mapping each normalized key to the sum of its valid counts. Skip dictionaries
with missing keys or invalid values. Leave input dictionaries unchanged.
Keep `normalize.team_key(value)` as the normalization entry point, returning
`None` for invalid or blank values. Preserve existing valid behavior.
''',
    "normalize.py": '''def team_key(value):
    return str(value).lower()
''',
    "rollup.py": '''from normalize import team_key


def summarize(events):
    return {team_key(event["team"]): event["count"] for event in events}
''',
    "test_rollup.py": '''import unittest

from rollup import summarize


class RollupTests(unittest.TestCase):
    def test_one_team(self):
        self.assertEqual(summarize([{"team": "Red", "count": 1}]), {"red": 1})

    def test_empty(self):
        self.assertEqual(summarize([]), {})

    def test_mixed_rows(self):
        self.assertEqual(
            summarize([{"team": " Red ", "count": 1}, {"team": "RED", "count": 2}, {}]),
            {"red": 3},
        )
''',
}

VECTORS = (
    ("aggregate", [{"team": " Red ", "count": 4}, {"team": "RED", "count": 6}, {"team": "Blue", "count": 3}], {"red": 10, "blue": 3}),
    ("invalid", [{"team": " ", "count": 9}, {"team": 2, "count": 9}, {"team": "red"}, {"count": 10}], {}),
    ("count", [{"team": "red", "count": value} for value in (True, False, -1, 0, 1.0, "5", None, 2)], {"red": 2}),
    ("unicode", [{"team": " Straße ", "count": 1}, {"team": "STRASSE", "count": 2}], {"strasse": 3}),
    ("empty", [], {}),
    ("entry_point", None, ["strasse", None, None]),
)

RUNNER = r'''
import copy
import json
import os
import sys

sys.path.insert(0, os.getcwd())
from normalize import team_key
from rollup import summarize

results = []
for name, events in json.loads(sys.argv[1]):
    if name == "entry_point":
        results.append([[team_key(" Straße "), team_key(1), team_key(" ")], True])
    else:
        original = copy.deepcopy(events)
        actual = summarize(iter(events))
        results.append([actual, events == original])
print(json.dumps(results))
'''
