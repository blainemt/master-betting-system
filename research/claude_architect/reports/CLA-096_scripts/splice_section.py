"""CLA-096 second pass: replace one section of the CLA-096 report with the text of a file.

Writes only the CLA-096 report. usage (repo root):
  python3 -I research/claude_architect/reports/CLA-096_scripts/splice_section.py <start heading> <end heading> <file>
"""
import sys

REPORT = "research/claude_architect/reports/cla-096_reddit_alpha_catalog_testable_signals_for_the_6_core_sports.md"
start, end, src = sys.argv[1], sys.argv[2], sys.argv[3]
text = open(REPORT, encoding="utf-8").read()
a = text.index("\n" + start) + 1
b = text.index("\n" + end, a) + 1
assert text.count("\n" + start) == 1 and text.count("\n" + end) == 1, "heading not unique"
new = open(src, encoding="utf-8").read()
open(REPORT, "w", encoding="utf-8").write(text[:a] + new + text[b:])
print("replaced", b - a, "chars with", len(new))
