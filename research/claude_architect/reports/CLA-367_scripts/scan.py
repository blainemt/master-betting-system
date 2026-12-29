"""Scan the ledger for large t-stats and count them against the number of tests. Prints only."""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, "out", "ledger.csv"))))


def fl(v):
    try:
        x = float(v)
        return x if x == x else None
    except ValueError:
        return None


print("ledger rows", len(rows), "variants", len(set(r["variant"] for r in rows)))
for name, col, ncol in [("locked-group profit", "t_profit_locked", "n_locked"),
                        ("not-locked profit", "t_profit_not", "n_not"),
                        ("locked-minus-not profit", "t_diff_profit", "n_locked")]:
    for defs in ["rule", "D0"]:
        sel = [r for r in rows if (r["variant"].startswith("D0.") == (defs == "D0"))]
        tested = [r for r in sel if fl(r[col]) is not None and fl(r[ncol]) is not None and fl(r[ncol]) >= 30]
        big2 = [r for r in tested if abs(fl(r[col])) >= 2.0]
        big3 = [r for r in tested if abs(fl(r[col])) >= 3.0]
        pos2 = [r for r in big2 if fl(r[col]) > 0]
        pos3 = [r for r in big3 if fl(r[col]) > 0]
        print("%s [%s rows]: tested(n>=30) %d | |t|>=2: %d (positive %d) | |t|>=3: %d (positive %d)" % (
            name, defs, len(tested), len(big2), len(pos2), len(big3), len(pos3)))
        for r in big2:
            est = r["profit_locked"] if col == "t_profit_locked" else (
                r["profit_not"] if col == "t_profit_not" else r["diff_profit"])
            print("    %-46s %-12s n=%s/%s est=%+.4f t=%+.2f" % (
                r["variant"], r["split"], r["n_locked"], r["n_not"], float(est), fl(r[col])))
