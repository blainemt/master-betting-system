"""Assemble the CLA-366 report: narrative body plus the generated wide ledger.

Usage: python3 -I build_report.py <scripts_dir> <report_path>
"""
import os
import re
import sys

scripts_dir, report_path = sys.argv[1], sys.argv[2]
body = open(os.path.join(scripts_dir, "report_body.md")).read()


def load_ledger(sub):
    text = open(os.path.join(scripts_dir, sub, "ledger_wide.md")).read()
    # a pipe inside a code span still splits a markdown table cell, so escape the pipes inside variant ids
    text = re.sub(r"`([^`]*)`", lambda m: "`" + m.group(1).replace("|", "\\|") + "`", text)
    return text, sum(1 for line in text.splitlines() if line.startswith("| ")) - 1


main_ledger, n_main = load_ledger("out")
ext_ledger, n_ext = load_ledger("out_ext")
with open(report_path, "w") as f:
    f.write(body.rstrip("\n") + "\n\n" + main_ledger)
    f.write("\n### 15.2 Extension E variants (%d)\n\n" % n_ext + ext_ledger)
print("wrote", report_path, "ledger rows", n_main, "+", n_ext, "bytes", os.path.getsize(report_path))
