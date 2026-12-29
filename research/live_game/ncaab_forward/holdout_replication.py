#!/usr/bin/env python3
"""Replicate Blindspots QA-0351 holdout calibration checks for live_gauss_ncaab_v1 WITHOUT refitting and WITHOUT writing
into the build folder. Uses the build's saved dev split (results/dev_split.json) and the dev-holdout params recorded in
results/dev_holdout.json (params_used). Also reports the same cells under the frozen params.json, descriptive only.
Development evidence only; no Kalshi data. Paper only."""
import json, sys, glob
from pathlib import Path
B = Path('/workspace/master-betting/research/codex_manager/builds/2026-12-11_live_gauss_ncaab_v1')
sys.path.insert(0, str(B))
import build_fit as bf, model
SUM = Path('/workspace/master-betting/data/cbb/summaries')
split = json.load(open(B / 'results/dev_split.json'))
hold_ids = split['holdout']; train_ids = split['dev_train']
dh = json.load(open(B / 'results/dev_holdout.json'))
dev = dh['params_used']
frozen = json.load(open(B / 'params.json'))
def load(ids):
    out = []
    for i in ids:
        g, why = bf.load_game(str(SUM / f'{i}.json'))
        if g is None: print('skip', i, why); continue
        g['snaps'] = bf.snapshots(g); out.append(g)
    return out
hold = load(hold_ids); train = load(train_ids)
LINES = {"ML": [None], "TOTAL": [135, 145, 155], "SPREAD": [-4, 1, 6]}
BINS = [("first_half", 1200, 2400), ("2H_20-5min", 300, 1200), ("last_5min", 0, 300)]
def outcome(f, m, ln):
    fh, fa = f
    if m == "ML": return 1 if fh > fa else 0
    if m == "TOTAL": return 1 if fh + fa > ln - 0.5 else 0
    return 1 if fh - fa > ln - 0.5 else 0
def run(params):
    model.R, model.H, model.A, model.RHO = params["r"], params["home_offset"], params["a"], params["rho"]
    res = {}
    for m, lines in LINES.items():
        for ln in lines:
            rows = []
            for g in hold:
                y = outcome(g["final"], m, ln)
                for s in g["snaps"]:
                    p = model.live_p(s, m, ln, "over" if m == "TOTAL" else "home")
                    rows.append((s["t"] + (0 if s["seg"] == "reg" else -10_000), p, y))
            cell = {"all": agg(rows)}
            for name, lo, hi in BINS:
                cell[name] = agg([r for r in rows if lo < r[0] <= hi])
            res[m + ("" if ln is None else f"_{ln}")] = cell
    return res
def agg(rs):
    n = len(rs)
    return {"n": n, "mean_p": round(sum(p for _, p, _ in rs) / n, 4), "mean_y": round(sum(y for *_, y in rs) / n, 4), "brier": round(sum((p - y) ** 2 for _, p, y in rs) / n, 5)}
out = {"note": "replication of dev holdout; no refit; build folder untouched", "n_holdout_games": len(hold), "n_dev_train_games": len(train),
       "holdout_home_win_rate": round(sum(g["final"][0] > g["final"][1] for g in hold) / len(hold), 4),
       "dev_train_home_win_rate": round(sum(g["final"][0] > g["final"][1] for g in train) / len(train), 4),
       "holdout_neutral_games": sum(g["neutral"] for g in hold),
       "dev_params": dev, "frozen_params": {k: frozen[k] for k in ("r", "home_offset", "a", "rho")},
       "dev_params_replication": run(dev), "frozen_params_descriptive": run(frozen)}
Path('holdout_replication.json').write_text(json.dumps(out, indent=1) + "\n")
for k in ("n_holdout_games", "holdout_home_win_rate", "dev_train_home_win_rate", "holdout_neutral_games"): print(k, out[k])
for tag in ("dev_params_replication", "frozen_params_descriptive"):
    print("==", tag)
    for c, v in out[tag].items():
        print(c, {b: (x["n"], x["mean_p"], x["mean_y"]) for b, x in v.items()})
