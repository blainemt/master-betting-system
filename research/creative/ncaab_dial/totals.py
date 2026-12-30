#!/usr/bin/env python3
"""NCAAB totals diagnosis. Walk-forward by season. Holdout excluded. Research only."""
import json
from pathlib import Path
import numpy as np, pandas as pd
from sklearn.linear_model import Ridge
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

OUT = Path("/workspace/master-betting/research/creative/ncaab_dial")
G = pd.read_parquet(OUT / "history_features.parquet")
G = G[G.total.notna() & G.total_pts.notna()].copy()
# drop absurd totals
G = G[(G.total >= 100) & (G.total <= 200)]

FEATS = {
    "pace": ["pace_sum", "pace_gap"],
    "efficiency": ["off_prior_home", "off_prior_away", "def_prior_home", "def_prior_away"],
    "rest": ["rest_home", "rest_away", "rest_min"],
    "travel": ["away_travel", "home_travel", "neutral"],
    "conference": ["conf_game"],
    "tempo_mismatch": ["pace_gap"],
}
ALL = sorted({c for v in FEATS.values() for c in v})
for c in ALL:
    G[c] = pd.to_numeric(G[c], errors="coerce")

def wilson(h, n, z=1.96):
    if n == 0:
        return np.nan, np.nan, np.nan
    p = h / n
    den = 1 + z*z/n
    c = (p + z*z/(2*n)) / den
    half = z*np.sqrt(p*(1-p)/n + z*z/(4*n*n)) / den
    return p, c-half, c+half

# walk-forward predicted total using close + features
seasons = sorted(G.season.unique())
preds = []
for s in seasons:
    tr = G[G.season < s]
    te = G[G.season == s].copy()
    if len(tr) < 400 or te.empty:
        continue
    base_cols = ["total"]
    models = {"close": base_cols}
    for name, cols in FEATS.items():
        models[name] = base_cols + cols
    models["all_features"] = base_cols + ALL
    for name, cols in models.items():
        pipe = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=10))
        pipe.fit(tr[cols], tr.total_pts)
        te[f"pred_{name}"] = pipe.predict(te[cols])
    # residual distribution from training, for pricing
    te["train_resid"] = None
    preds.append(te)
P = pd.concat(preds, ignore_index=True)

# main-line side: lean under if prediction < close
def side_acc(pred, actual, line):
    lean_over = pred > line
    # push excluded
    ok = actual != line
    hit = np.where(lean_over, actual > line, actual < line)
    return hit[ok], lean_over[ok]

rows = []
for name in ["close"] + list(FEATS) + ["all_features"]:
    col = f"pred_{name}"
    if col not in P:
        continue
    d = P[P[col].notna()]
    # close itself has no lean; skip if prediction equals line almost always
    hit, lean_over = side_acc(d[col].to_numpy(), d.total_pts.to_numpy(), d.total.to_numpy())
    p, lo, hi = wilson(hit.sum(), len(hit))
    # MAE
    mae = float(np.mean(np.abs(d[col] - d.total_pts)))
    rows.append(dict(model=name, n=int(len(hit)), side_acc=round(float(p),4), lo=round(float(lo),4), hi=round(float(hi),4),
                     mae=round(mae,3), over_share=round(float(lean_over.mean()),3)))
print("MAIN SIDE")
print(pd.DataFrame(rows).to_string(index=False))

# Alt pricing: empirical residual of actual - close from prior seasons.
# For a candidate alt line L, P(over) = P(actual > L) = P(resid > L - close)
# Build residual banks
banks = {}
for s in seasons:
    prev = G[G.season < s]
    banks[s] = (prev.total_pts - prev.total).dropna().to_numpy()

def p_over(resid, line, close):
    if len(resid) < 200:
        return np.nan
    return float(np.mean(resid > (line - close)))

# Generate alt ladder: close +/- offsets
offsets = np.arange(-20.5, 21.0, 1.0)
legs = []
for r in P.itertuples():
    resid = banks.get(r.season)
    if resid is None or len(resid) < 200:
        continue
    pred = getattr(r, "pred_all_features")
    lean_over = pred > r.total
    for off in offsets:
        line = r.total + off
        po = p_over(resid, line, r.total)
        if not np.isfinite(po):
            continue
        # market-implied uses close residual only (same bank) — this IS the market distribution around the close.
        # model-adjusted: shift residual by (pred - close)
        shift = pred - r.total
        pm = float(np.mean((resid + shift) > (line - r.total)))
        over_win = r.total_pts > line
        legs.append(dict(season=int(r.season), game_id=int(r.game_id), line=line, close=r.total,
                         offset=off, p_mkt_over=po, p_model_over=pm, over_win=bool(over_win),
                         lean_over=bool(lean_over), pred=pred))
L = pd.DataFrame(legs)
L.to_parquet(OUT / "totals_alts.parquet", index=False)

def gate_report(df, pcol, side):
    # side yes = over, no = under
    if side == "over":
        sub = df[df[pcol] >= 0.85]
        hit = sub.over_win
        price = sub[pcol]
    else:
        sub = df[(1 - df[pcol]) >= 0.85]
        hit = ~sub.over_win
        price = 1 - sub[pcol]
    p, lo, hi = wilson(int(hit.sum()), len(sub))
    return dict(n=int(len(sub)), hit=None if p!=p else round(float(p),4),
                mean_p=round(float(price.mean()),4) if len(sub) else None,
                lo=round(float(lo),4), hi=round(float(hi),4),
                gap=None if p!=p else round(float(p - price.mean()),4))

print("\nGATE market-implied")
for side in ("over", "under"):
    print(side, gate_report(L, "p_mkt_over", side))
print("GATE model-adjusted")
for side in ("over", "under"):
    print(side, gate_report(L, "p_model_over", side))

# side-first: lean from model on main line, then take alt in that direction only if that alt's probability >= 0.85
# lean under -> NO on higher total (under alt above close)
# lean over -> YES on lower total (over alt below close)
sf = []
for lean, mask in [("under", ~L.lean_over & (L.line > L.close)), ("over", L.lean_over & (L.line < L.close))]:
    sub = L[mask].copy()
    if lean == "under":
        sub = sub[(1 - sub.p_model_over) >= 0.85]
        hit = ~sub.over_win
        pr = 1 - sub.p_model_over
    else:
        sub = sub[sub.p_model_over >= 0.85]
        hit = sub.over_win
        pr = sub.p_model_over
    p, lo, hi = wilson(int(hit.sum()), len(sub))
    sf.append(dict(lean=lean, n=int(len(sub)), hit=round(float(p),4) if len(sub) else None,
                   mean_p=round(float(pr.mean()),4) if len(sub) else None,
                   lo=round(float(lo),4), hi=round(float(hi),4)))
print("SIDE FIRST", sf)

# opposed: lean under but YES low, or lean over but NO high
opp = []
for name, mask, under_side in [
    ("under_lean_YES_low", (~L.lean_over) & (L.line < L.close), False),
    ("over_lean_NO_high", L.lean_over & (L.line > L.close), True),
]:
    sub = L[mask]
    if under_side:
        sub = sub[(1 - sub.p_model_over) >= 0.85]
        hit = ~sub.over_win
    else:
        sub = sub[sub.p_model_over >= 0.85]
        hit = sub.over_win
    p, lo, hi = wilson(int(hit.sum()), len(sub))
    opp.append(dict(slice=name, n=int(len(sub)), hit=round(float(p),4) if len(sub) else None,
                    lo=round(float(lo),4), hi=round(float(hi),4)))
print("OPPOSED", opp)

# by season gate, market implied either side
by = []
for s, d in L.groupby("season"):
    over = d[d.p_mkt_over >= 0.85]
    under = d[(1-d.p_mkt_over) >= 0.85]
    hits = pd.concat([over.over_win.astype(int), (~under.over_win).astype(int)])
    p, lo, hi = wilson(int(hits.sum()), len(hits))
    by.append(dict(season=int(s), n=int(len(hits)), hit=round(float(p),4), lo=round(float(lo),4), hi=round(float(hi),4)))
print("BY SEASON market gate")
print(pd.DataFrame(by).to_string(index=False))

# feature residual correlation with total error, descriptive
err = G.total_pts - G.total
corr = {}
for c in ALL:
    m = G[c].notna() & err.notna()
    if m.sum() > 100:
        corr[c] = round(float(np.corrcoef(G.loc[m, c], err[m])[0,1]), 4)
print("CORR feature vs total error", corr)

json.dump(dict(main=rows, side_first=sf, opposed=opp, by_season=by, corr=corr), open(OUT/"totals_results.json","w"), indent=1)
