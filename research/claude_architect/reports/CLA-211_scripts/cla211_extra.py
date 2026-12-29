#!/usr/bin/env python3
"""CLA-211: return per $1 staked at the product-of-asks price for each replay variant, and the k_game mismatch total."""
import contextlib, io, importlib.util, os, collections

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("placed", os.path.join(HERE, "cla211_placed.py"))
placed = importlib.util.module_from_spec(spec)
with contextlib.redirect_stdout(io.StringIO()):
    spec.loader.exec_module(placed)
for name, rows in placed.replay_rows.items():
    e, se, n, D = placed.cse(rows, lambda r: r["y"] / r["pa"], "slate")
    print("%-42s tickets=%3d return per $1 = %.3f (slate SE %.3f) survive=%.3f" % (name, n, e, se, sum(r["y"] for r in rows) / n))
kg = sum(v for k, v in placed.mism.items() if k[0] == "k_game")
cl = sum(v for k, v in placed.mism.items() if k[0] != "k_game")
print("k_game mismatches", kg, "class mismatches", cl, "ticket-legs", sum(len(a["legs"]) for a in placed.audits.values()))
