#!/usr/bin/env python3
"""
report_all_templates.py - the tables of report.py with every held-out test template counted.

    python harness/report_all_templates.py                  # same options as report.py
    AUTHENTICITY_RUNS_DIR=runs_ef AUTHENTICITY_CONFIG_DIR=config_ef python harness/report_all_templates.py

report.py leaves the three held-out templates whose pre-release gold is public
(common.LEAKED_TEST_TEMPLATES) out of its headline test columns and its intervals, and shows
them only in the column "test EX (incl. leaked)". The paper counts all 322 answerable test
questions in every table, with intervals that resample all 23 answerable test templates. This
wrapper empties that set and runs report.py unchanged, so its tables are the paper's.

Writes <runs>/_report_all_templates/ (the same files as report.py). An existing
<runs>/_report/ is moved aside while report.py runs and put back afterwards.
"""

import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import common as C  # noqa: E402
import report as R  # noqa: E402


def main():
    C.LEAKED_TEST_TEMPLATES = frozenset()
    default = C.RUNS / "_report"
    target = C.RUNS / "_report_all_templates"
    parked = C.RUNS / "_report.parked"
    if parked.exists():
        sys.exit(f"{parked} exists (left by an interrupted run): move it back to {default} first")
    had_default = default.exists()
    if had_default:
        default.rename(parked)
    try:
        R.main()
        if target.exists():
            shutil.rmtree(target)
        default.rename(target)
    finally:
        if had_default:
            if default.exists():
                shutil.rmtree(default)
            parked.rename(default)
    print(f"all-templates report: {target / 'report.md'}")


if __name__ == "__main__":
    main()
