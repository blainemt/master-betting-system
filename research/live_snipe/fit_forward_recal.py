#!/usr/bin/env python3
"""GB-211: fit the forward-results recalibration of model_p.

Uses ONLY Forward Tracker's graded prospective legs (src 'live'; the Dec 2 seed import is a
selected post-slate import and is excluded), one row per leg at its last pre-tip snapshot,
graded yes/no (scalar voids excluded), exactly as research/forward_tracker/grader.py does.
Reads the forward tracker files read-only and never fetches.

Method:
- global monotone curve: isotonic regression (PAVA) of hit on model_p, leg-weighted;
- sport and sport|market curves: same, shrunk toward the parent curve with weight
  games/(games+K), K=30 (conservative for small N);
- unsupported tail: above the highest model_p where a curve still has >= MIN_TAIL_LEGS legs
  and >= MIN_TAIL_GAMES games at or above it, the curve is held flat at that supported value
  (never follows a tiny all-hit tail up to 1.0);
- the stored curve is then made non-decreasing again.

Runtime (forward_recal.py) applies recal_p = min(model_p, curve), so it can only tighten.
"""
from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
from sklearn.isotonic import IsotonicRegression

ROOT = Path(__file__).resolve().parents[2]
FT = ROOT / "research" / "forward_tracker"
OUT = Path(__file__).resolve().parent / "forward_recal_artifact.json"
PT = timezone(timedelta(hours=-8))
K_GAMES = 30.0
MIN_TAIL_LEGS = 30
MIN_TAIL_GAMES = 10
GRID = np.round(np.arange(0.0, 1.00001, 0.0025), 4)


def graded_prospective_legs():
    sys.path.insert(0, str(FT))
    import grader as G  # noqa: E402
    import ft_common as C  # noqa: E402
    _logs, _pre, legs = G.load_legs("log.jsonl,seed_2026-12-02.jsonl")
    cache = {r["ticker"]: r for r in C.read_jsonl(G.RES)}
    rows, seed, pending, void = [], 0, 0, 0
    for _leg, L in legs.items():
        r = dict(L["last"])
        res = cache.get(r["ticker"])
        if not res:
            pending += 1
            continue
        if G.is_void(res):
            void += 1
            continue
        if str(r.get("src", "")).startswith("import"):
            seed += 1
            continue
        if r.get("model_p") is None:
            continue
        rows.append({"sport": str(r["sport"]).lower(), "market": str(r["market"]).lower(),
                     "model_p": float(r["model_p"]), "y": int(res["result"] == r["side"]),
                     "ask": r.get("ask"), "gkey": f"{r['sport']}:{r['game_id']}", "tip": r.get("tip")})
    return rows, {"seed_excluded": seed, "pending": pending, "void": void}


def fit_curve(rows):
    p = np.array([r["model_p"] for r in rows])
    y = np.array([r["y"] for r in rows], dtype=float)
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.0, y_max=1.0).fit(p, y)
    vals = iso.predict(GRID)
    # Supported tail: highest grid point with enough legs/games at or above it.
    order = np.argsort(p)
    ps = p[order]
    supported_hi = None
    for x in GRID[::-1]:
        idx = np.searchsorted(ps, x - 1e-12, side="left")
        n = len(ps) - idx
        if n >= MIN_TAIL_LEGS:
            games = len({rows[i]["gkey"] for i in order[idx:]})
            if games >= MIN_TAIL_GAMES:
                supported_hi = float(x)
                break
    if supported_hi is not None:
        cap = float(np.interp(supported_hi, GRID, vals))
        vals = np.where(GRID > supported_hi, np.minimum(vals, cap), vals)
    return vals, supported_hi


def shrink(child, parent, games):
    w = games / (games + K_GAMES)
    return w * child + (1.0 - w) * parent


def monotone(vals):
    return IsotonicRegression(y_min=0.0, y_max=1.0).fit_transform(GRID, vals)


def compact(vals):
    return [round(float(v), 5) for v in vals]


def main():
    rows, meta = graded_prospective_legs()
    g_vals, g_hi = fit_curve(rows)
    g_vals = monotone(g_vals)
    art = {
        "version": "forward_recal_v1",
        "task": "GB-211",
        "fitted_at_pt": datetime.now(PT).isoformat(timespec="seconds"),
        "source": "research/forward_tracker log.jsonl + results.jsonl, graded prospective (live) legs only",
        "n_legs": len(rows),
        "n_games": len({r["gkey"] for r in rows}),
        "tip_range": [min(r["tip"] for r in rows), max(r["tip"] for r in rows)],
        **meta,
        "method": {"curve": "isotonic (PAVA), leg-weighted", "shrink": "games/(games+%d) toward parent" % K_GAMES,
                   "tail": "flat above last point with >=%d legs and >=%d games at/above" % (MIN_TAIL_LEGS, MIN_TAIL_GAMES),
                   "apply": "recal_p = min(model_p, curve(model_p, sport, market))"},
        "grid": [float(x) for x in GRID],
        "global": {"y": compact(g_vals), "supported_hi": g_hi, "n": len(rows),
                   "games": len({r["gkey"] for r in rows})},
        "sport": {},
        "sport_market": {},
    }
    by_sport = defaultdict(list)
    by_sm = defaultdict(list)
    for r in rows:
        by_sport[r["sport"]].append(r)
        by_sm["%s|%s" % (r["sport"], r["market"])].append(r)
    for s, rs in sorted(by_sport.items()):
        vals, hi = fit_curve(rs)
        games = len({r["gkey"] for r in rs})
        art["sport"][s] = {"y": compact(monotone(shrink(vals, g_vals, games))), "supported_hi": hi,
                           "n": len(rs), "games": games}
    for sm, rs in sorted(by_sm.items()):
        vals, hi = fit_curve(rs)
        games = len({r["gkey"] for r in rs})
        parent = np.array(art["sport"][sm.split("|")[0]]["y"])
        art["sport_market"][sm] = {"y": compact(monotone(shrink(vals, parent, games))), "supported_hi": hi,
                                   "n": len(rs), "games": games}
    OUT.write_text(json.dumps(art, separators=(",", ":")) + "\n")
    print(json.dumps({k: art[k] for k in ("n_legs", "n_games", "seed_excluded", "tip_range")}))
    for name, grp in (("global", {"all": art["global"]}), ("sport_market", art["sport_market"])):
        for k, c in grp.items():
            ys = c["y"]
            pts = [0.87, 0.90, 0.93, 0.95, 0.97, 0.99]
            print(name, k, "n=%d g=%d hi=%s" % (c["n"], c["games"], c["supported_hi"]),
                  [(x, round(float(np.interp(x, GRID, ys)), 4)) for x in pts])


if __name__ == "__main__":
    main()
