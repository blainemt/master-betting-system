"""Assemble the CLA-367 report from report_body.md plus tables generated from out/ledger.csv.

Run: python3 build_report.py   (writes ../cla-367_role_locked_player_floors.md)
"""
import csv
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
LEDGER = list(csv.DictReader(open(os.path.join(HERE, "out", "ledger.csv"))))
TARGET = os.path.join(os.path.dirname(HERE), "cla-367_role_locked_player_floors.md")

HEAD = ["variant id", "split", "n locked", "hit", "ask", "profit", "t", "gap", "t gap",
        "n not", "profit not", "t not", "gap not", "diff profit", "t diff"]
COLS = ["variant", "split", "n_locked", "hit_locked", "ask_locked", "profit_locked", "t_profit_locked",
        "gap_locked", "t_gap_locked", "n_not", "profit_not", "t_profit_not", "gap_not",
        "diff_profit", "t_diff_profit"]


def cell(r, c):
    v = r.get(c, "")
    if v == "" or v is None:
        return ""
    if c in ("variant", "split"):
        return v.replace("|", "/")
    x = float(v)
    if math.isnan(x):
        return ""
    if c in ("n_locked", "n_not"):
        return str(int(x))
    if c.startswith("t_"):
        return "%+.2f" % x
    if c in ("hit_locked", "ask_locked"):
        return "%.3f" % x
    return "%+.4f" % x


def table(sel, splits, head=HEAD, cols=COLS):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join(["---"] * len(head)) + "|"]
    n = 0
    for s in sel:
        exact = s.startswith("eq:")
        key = s[3:] if exact else s
        for r in LEDGER:
            if r["split"] not in splits:
                continue
            if (exact and r["variant"] == key) or ((not exact) and r["variant"].startswith(key)):
                out.append("| " + " | ".join(cell(r, c) for c in cols) + " |")
                n += 1
    if n == 0:
        raise SystemExit("empty table for %s" % sel)
    return "\n".join(out)


ALLS = ["train", "test", "holdout", "test+holdout"]
OOS = ["test+holdout"]
TABLES = {
    "baseline": (["eq:D0.yes.pooled", "eq:D0.yes.sport=NFL", "eq:D0.yes.sport=NBA", "eq:D0.yes.sport=NHL",
                  "eq:D0.no.pooled", "eq:D0.no.sport=NFL", "eq:D0.no.sport=NBA", "eq:D0.no.sport=NHL"], ALLS),
    "primary": (["eq:D1.yes.pooled", "eq:D1.yes.sport=NFL", "eq:D1.yes.sport=NBA", "eq:D1.yes.sport=NHL"], ALLS),
    "family": (["D1.yes.NBA|3PM", "D1.yes.NBA|AST", "D1.yes.NBA|PTS", "D1.yes.NBA|REB", "D1.yes.NFL|Passing",
                "D1.yes.NFL|Receiving", "D1.yes.NFL|Rushing"], OOS),
    "bands": (["D1.yes.band=", "D1.yes.NBA|band=", "D1.yes.NFL|band=", "D1.yes.band3=", "D1.yes.NBA|band3=",
               "D1.yes.NFL|band3="], OOS),
    "controls": (["eq:D9.yes.pooled", "eq:D9.yes.sport=NBA", "eq:D9.yes.sport=NFL", "D13.yes", "D1c.yes",
                  "D9c.yes", "D2c.yes", "D7c.yes"], OOS),
    "dose": (["D12.yes"], OOS),
    "sens": (["eq:D2.yes.pooled", "eq:D2.yes.sport=NBA", "eq:D2.yes.sport=NFL",
              "eq:D3.yes.pooled", "eq:D3.yes.sport=NBA", "eq:D3.yes.sport=NFL",
              "eq:D4.yes.pooled", "eq:D4.yes.sport=NBA", "eq:D4.yes.sport=NFL",
              "eq:D5.yes.pooled", "eq:D5.yes.sport=NBA", "eq:D5.yes.sport=NFL",
              "eq:D6.yes.pooled", "eq:D6.yes.sport=NBA", "eq:D6.yes.sport=NFL",
              "eq:D7.yes.pooled", "eq:D7.yes.sport=NBA", "eq:D7.yes.sport=NFL",
              "eq:D8.yes.pooled", "eq:D8.yes.sport=NBA",
              "eq:D10.yes.pooled", "eq:D10.yes.sport=NBA", "eq:D10.yes.sport=NFL",
              "eq:D11.yes.pooled", "eq:D11.yes.sport=NBA", "eq:D11.yes.sport=NFL"], OOS),
    "no_main": (["eq:D1.no.pooled", "eq:D1.no.sport=NFL", "eq:D1.no.sport=NBA", "eq:D1.no.sport=NHL"], ALLS),
    "no_cells": (["D1.no.NBA|3PM", "D1.no.NBA|AST", "D1.no.NBA|PTS", "D1.no.NBA|REB", "D1.no.NFL|Passing",
                  "D1.no.NFL|Receiving", "D1.no.NFL|Rushing", "D1.no.NHL|NHL Points", "D1.no.band=",
                  "D1.no.band3="], OOS),
    "no_controls": (["eq:D9.no.pooled", "eq:D9.no.sport=NBA", "eq:D9.no.sport=NFL", "eq:D9.no.sport=NHL",
                     "D13.no", "D1c.no", "D9c.no", "eq:D2.no.pooled", "eq:D3.no.pooled", "eq:D4.no.pooled",
                     "eq:D5.no.pooled", "eq:D6.no.pooled", "eq:D7.no.pooled", "eq:D8.no.pooled",
                     "eq:D10.no.pooled", "eq:D11.no.pooled", "D12.no.pooled"], OOS),
}


def line_numbers():
    out = {}
    for fn in ("cla367_lib.py", "analyze.py", "test_cla367.py"):
        for i, l in enumerate(open(os.path.join(HERE, fn)), 1):
            m = re.match(r"def (\w+)\(", l)
            if m:
                out["%s:%s" % (fn, m.group(1))] = i
    return out


def main():
    body = open(os.path.join(HERE, "report_body.md")).read()
    for name, (sel, splits) in TABLES.items():
        tag = "{{TABLE:%s}}" % name
        if tag not in body:
            raise SystemExit("missing tag %s" % tag)
        body = body.replace(tag, table(sel, splits))
    ln = line_numbers()

    def sub(m):
        k = m.group(1)
        if k not in ln:
            raise SystemExit("no line for %s" % k)
        return "`CLA-367_scripts/%s:%d`" % (k.split(":")[0], ln[k])
    body = re.sub(r"\{\{LN:([\w.]+:\w+)\}\}", sub, body)
    # full ledger straight from the CSV (pipes inside variant ids are written as slashes)
    full = ["| " + " | ".join(HEAD) + " |", "|" + "|".join(["---"] * len(HEAD)) + "|"]
    for r in LEDGER:
        full.append("| " + " | ".join(cell(r, c) for c in COLS) + " |")
    body = body.replace("{{LEDGER}}", "\n".join(full))
    body = body.replace("{{N_ROWS}}", str(len(LEDGER))).replace(
        "{{N_VARIANTS}}", str(len(set(r["variant"] for r in LEDGER))))
    if "{{" in body:
        raise SystemExit("unreplaced tag: %s" % body[body.index("{{"):body.index("{{") + 40])
    open(TARGET, "w").write(body)
    print("wrote", TARGET, len(body.splitlines()), "lines", len(body), "bytes")


if __name__ == "__main__":
    main()
