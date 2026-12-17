#!/usr/bin/env python3
"""Pollen weekly rebalance. Kept so the v0 command still works:

    python3 scripts/rebalance.py stack.json [--json]

It is the same as `python3 -m pollen report stack.json`.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pollen.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main(["report"] + sys.argv[1:]))
