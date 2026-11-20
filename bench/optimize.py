#!/usr/bin/env python3
"""Repository entry point for the installed Ultra per-class route evaluator."""
from pathlib import Path
import sys

SCRIPTS = Path(__file__).resolve().parents[1] / ".agents" / "skills" / "ultra-optimized" / "scripts"
sys.path.insert(0, str(SCRIPTS))
from selector import evaluate, main as selector_main, select, session_cost, trial_cost


def main(argv=None):
    return selector_main(["evaluate", *(sys.argv[1:] if argv is None else argv)])


if __name__ == "__main__":
    sys.exit(main())
