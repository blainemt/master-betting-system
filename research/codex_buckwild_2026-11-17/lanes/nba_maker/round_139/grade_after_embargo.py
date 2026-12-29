#!/usr/bin/env python3
"""Intentional lock: implement and independently commit an audited grader later.

PREREG.md bars outcomes before Dec 11 noon PT and requires a separate committed
scorer and full settlement-rule audit. No network or outcome reads occur here.
"""
raise SystemExit('Disabled: independently commit a settlement-rule-audited grader after the Dec 11 noon PT embargo; do not score fills from quote observations.')
