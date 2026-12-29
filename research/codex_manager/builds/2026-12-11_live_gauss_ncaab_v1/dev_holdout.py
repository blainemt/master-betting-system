"""DEVELOPMENT EVIDENCE ONLY (never promotion evidence). Chronological holdout inside the training window:
params refit on the earliest 85% of training games (by end time), scored on the last 15%. Compares live_gauss to a
naive base rate (dev-train frequency of the same market/line). No Kalshi data is read.
"""
import json, math
from pathlib import Path
import build_fit as bf
import model

HERE = Path(__file__).resolve().parent
LINES = {"ML": [None], "TOTAL": [135, 145, 155], "SPREAD": [-4, 1, 6]}
BINS = [("first_half", 1200, 2400), ("2H_20-5min", 300, 1200), ("last_5min", 0, 300)]


def outcome(final, market, line):
    fh, fa = final
    if market == "ML":
        return 1 if fh > fa else 0
    if market == "TOTAL":
        return 1 if fh + fa > line - 0.5 else 0
    if market == "SPREAD":
        return 1 if fh - fa > line - 0.5 else 0


def side(market):
    return "over" if market == "TOTAL" else "home"


def ll(p, y):
    p = min(0.999, max(0.001, p))
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def main():
    games, dev_train, hold, devfit = bf.main()
    model.R, model.H, model.A, model.RHO = devfit["r"], devfit["home_offset"], devfit["a"], devfit["rho"]
    out = {"label": "DEVELOPMENT EVIDENCE -- chronological holdout inside the training window; NOT promotion evidence",
           "params_used": {k: devfit[k] for k in ("r", "home_offset", "a", "rho")},
           "n_dev_train_games": len(dev_train), "n_holdout_games": len(hold),
           "holdout_end_utc_range": [hold[0]["end"], hold[-1]["end"]],
           "unit": "one row per holdout game-minute snapshot (regulation + OT minutes); outcomes = final score incl. OT",
           "clip_for_logloss": [0.001, 0.999], "cells": {}}
    for m, lines in LINES.items():
        for ln in lines:
            base = sum(outcome(g["final"], m, ln) for g in dev_train) / len(dev_train)
            rows = []
            for g in hold:
                y = outcome(g["final"], m, ln)
                for s in g["snaps"]:
                    p = model.live_p(s, m, ln, side(m))
                    rows.append((s["t"] + (0 if s["seg"] == "reg" else -10_000), p, y))
            def agg(rs):
                n = len(rs)
                if not n:
                    return None
                return {"n": n,
                        "brier_model": round(sum((p - y) ** 2 for _, p, y in rs) / n, 5),
                        "brier_base": round(sum((base - y) ** 2 for _, _, y in rs) / n, 5),
                        "logloss_model": round(sum(ll(p, y) for _, p, y in rs) / n, 5),
                        "logloss_base": round(sum(ll(base, y) for _, _, y in rs) / n, 5),
                        "mean_p": round(sum(p for _, p, _ in rs) / n, 4), "mean_y": round(sum(y for *_, y in rs) / n, 4)}
            cell = {"side": side(m), "line": ln, "naive_base_rate": round(base, 4), "all": agg(rows)}
            for name, lo, hi in BINS:
                cell[name] = agg([r for r in rows if lo < r[0] <= hi])
            out["cells"][f"{m}" + ("" if ln is None else f"_{ln}")] = cell
    (HERE / "results/dev_holdout.json").write_text(json.dumps(out, indent=2) + "\n")
    for k, c in out["cells"].items():
        a = c["all"]
        print(f"{k:12s} n={a['n']:6d} brier {a['brier_model']:.4f} vs base {a['brier_base']:.4f} | logloss {a['logloss_model']:.4f} vs {a['logloss_base']:.4f} | mean_p {a['mean_p']} mean_y {a['mean_y']}")


if __name__ == "__main__":
    main()
