#!/usr/bin/env python3
"""GH-029 canonical runner: analyze read-only multi-book panels + Kalshi holdout and write report."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "gh029_work")
sys.path.insert(0, WORK)

import gh029_run
import gh029_report


def main():
    gh029_run.main()
    gh029_report.main()


if __name__ == "__main__":
    main()
