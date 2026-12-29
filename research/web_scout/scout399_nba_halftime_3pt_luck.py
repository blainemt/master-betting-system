#!/usr/bin/env python3
"""Scout #399: NBA halftime score vs process (3PT shooting luck) and second-half margin.
Live intermission score-vs-process divergence angle. Read-only input:
  data/nba_factors/summary_slim/*.json (ESPN NBA play-by-play + quarter linescores, 2025-26 season;
  games dated Oct 2026 = 2026-27 are excluded so the holdout stays 2026-27 only).
Exploratory, not preregistered. No closing lines or live prices are used.
"""
import json, glob, os, re
import numpy as np, pandas as pd

BASE = "/workspace/master-betting"
files = sorted(glob.glob(os.path.join(BASE, "data/nba_factors/summary_slim/*.json")))

def dist_of(x):
    m = re.search(r"(\d+)-foot", x)
    return int(m.group(1)) if m else None

rows = []
stats = {"files": len(files), "excluded_2026_27": 0, "bad_final": 0, "bad_half": 0, "no_end_q2": 0, "used": 0, "ot_games": 0}
for f in files:
    d = json.load(open(f))
    if d["date"] >= "2026-07":
        stats["excluded_2026_27"] += 1
        continue
    comp = {c["homeAway"]: c for c in d["competitors"]}
    if len(comp) != 2 or len(comp["home"].get("linescores", [])) < 4:
        stats["bad_half"] += 1
        continue
    ids = {c["id"]: c["homeAway"] for c in d["competitors"]}
    plays = d["plays"]
    S = {s: dict(pts=0, p3a=0, p3m=0, p2a=0, p2m=0, fta=0, ftm=0, tov=0, oreb=0) for s in ("home", "away")}
    full = {"home": 0, "away": 0}
    ph = pa = 0
    half_feed = None
    for p in plays:
        dh = p["h"] - ph; da = p["a"] - pa; ph, pa = p["h"], p["a"]
        x = p.get("x") or ""; t = p.get("t") or ""
        side = ids.get(p.get("tm"))
        made = " makes " in x
        if side is not None and made:
            if t.startswith("Free Throw"):
                pts = 1
            else:
                delta = dh if side == "home" else da
                pts = delta if delta in (2, 3) else (3 if "three" in x else 2)
            full[side] += pts
        if p["p"] > 2 or side is None:
            if p["p"] == 3 and half_feed is None:
                half_feed = (p["h"] - dh, p["a"] - da)
            continue
        s = S[side]
        if t.startswith("Free Throw"):
            s["fta"] += 1
            if made: s["ftm"] += 1
        elif made or " misses " in x or "blocks" in x:
            dd = dist_of(x)
            if made:
                delta = dh if side == "home" else da
                is3 = (delta == 3) if delta in (2, 3) else ("three" in x or (dd is not None and dd >= 24))
            else:
                is3 = "three" in x or (dd is not None and dd >= 24)
            if is3:
                s["p3a"] += 1; s["p3m"] += int(made)
            else:
                s["p2a"] += 1; s["p2m"] += int(made)
            s["pts"] += (3 if is3 else 2) if made else 0
        elif t.startswith("Free Throw"):
            pass
        if "Turnover" in t or t == "Traveling":
            s["tov"] += 1
        if t == "Offensive Rebound":
            s["oreb"] += 1
        if t.startswith("Free Throw") and made:
            s["pts"] += 1
    fh, fa = int(comp["home"]["score"]), int(comp["away"]["score"])
    if full["home"] != fh or full["away"] != fa:
        stats["bad_final"] += 1
        continue
    lh = sum(int(l["displayValue"]) for l in comp["home"]["linescores"][:2])
    la = sum(int(l["displayValue"]) for l in comp["away"]["linescores"][:2])
    if S["home"]["pts"] != lh or S["away"]["pts"] != la:
        stats["bad_half"] += 1
        continue
    nper = len(comp["home"]["linescores"])
    if nper > 4: stats["ot_games"] += 1
    h2h = sum(int(l["displayValue"]) for l in comp["home"]["linescores"][2:4])
    h2a = sum(int(l["displayValue"]) for l in comp["away"]["linescores"][2:4])
    r = dict(gid=d["id"], date=d["date"][:10], periods=nper,
             ht_home=lh, ht_away=la, h2_home=h2h, h2_away=h2a, fin_home=fh, fin_away=fa)
    for s in ("home", "away"):
        for k, v in S[s].items():
            r[f"{s}_{k}"] = v
    rows.append(r)
    stats["used"] += 1

df = pd.DataFrame(rows)
print("PARSE STATS", stats)
print("games used", len(df), "date range", df.date.min(), df.date.max())
df["month"] = df.date.str[:7]
print("by month", df.month.value_counts().sort_index().to_dict())

# league first-half rates (pooled over used games)
p3 = (df.home_p3m.sum() + df.away_p3m.sum()) / (df.home_p3a.sum() + df.away_p3a.sum())
p2 = (df.home_p2m.sum() + df.away_p2m.sum()) / (df.home_p2a.sum() + df.away_p2a.sum())
pft = (df.home_ftm.sum() + df.away_ftm.sum()) / (df.home_fta.sum() + df.away_fta.sum())
print(f"first-half league rates: 3P% {p3:.4f} (3PA {df.home_p3a.sum()+df.away_p3a.sum()}), 2P% {p2:.4f}, FT% {pft:.4f}")

for s in ("home", "away"):
    df[f"{s}_luck3"] = 3 * (df[f"{s}_p3m"] - df[f"{s}_p3a"] * p3)
    df[f"{s}_luck2"] = 2 * (df[f"{s}_p2m"] - df[f"{s}_p2a"] * p2)
    df[f"{s}_luckft"] = df[f"{s}_ftm"] - df[f"{s}_fta"] * pft
df["M"] = df.ht_home - df.ht_away                  # halftime margin, home perspective
df["Y"] = df.h2_home - df.h2_away                  # 2nd-half margin (Q3+Q4 only), home perspective
df["L3"] = df.home_luck3 - df.away_luck3           # 1st-half 3PT luck margin
df["L2"] = df.home_luck2 - df.away_luck2
df["LFT"] = df.home_luckft - df.away_luckft
df["PROC"] = df.M - df.L3                          # halftime margin without 1st-half 3PT luck
df["final_margin"] = df.fin_home - df.fin_away
print(f"sd: M {df.M.std():.2f}, Y {df.Y.std():.2f}, L3 {df.L3.std():.2f}, PROC {df.PROC.std():.2f}")
print(f"corr(M, Y) {df.M.corr(df.Y):.4f}; corr(L3, PROC) {df.L3.corr(df.PROC):.4f}; share of Var(M) from L3 (cov/var) {(np.cov(df.L3, df.M)[0,1]/df.M.var()):.4f}")

def ols(y, X, names):
    X = np.column_stack([np.ones(len(y))] + X)
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    res = y - X @ beta
    n, k = X.shape
    XtXi = np.linalg.inv(X.T @ X)
    meat = X.T @ (X * (res ** 2)[:, None])
    cov = XtXi @ meat @ XtXi * n / (n - k)   # HC1; one row per game = game-clustered
    se = np.sqrt(np.diag(cov))
    return dict(zip(["const"] + names, zip(beta, se))), cov, ["const"] + names

def show(label, y, X, names):
    out, cov, nm = ols(np.asarray(y, float), [np.asarray(x, float) for x in X], names)
    print(f"  {label}: n={len(y)} " + "; ".join(f"{k} {b:+.4f} (se {s:.4f})" for k, (b, s) in out.items()))
    return out, cov, nm

print("\n=== A. 2nd-half margin on halftime margin and 1st-half 3PT luck margin (home perspective) ===")
show("Y ~ M", df.Y, [df.M], ["M"])
oA, covA, nmA = show("Y ~ M + L3", df.Y, [df.M, df.L3], ["M", "L3"])
oB, covB, nmB = show("Y ~ PROC + L3", df.Y, [df.PROC, df.L3], ["PROC", "L3"])
# difference L3 - PROC coefficient in model B
i, j = nmB.index("L3"), nmB.index("PROC")
diff = oB["L3"][0] - oB["PROC"][0]
sed = np.sqrt(covB[i, i] + covB[j, j] - 2 * covB[i, j])
print(f"  model B: coef(L3) - coef(PROC) = {diff:+.4f} (se {sed:.4f})")
show("Y ~ M + L3 + L2 + LFT", df.Y, [df.M, df.L3, df.L2, df.LFT], ["M", "L3", "L2", "LFT"])

print("\n=== B. stability by half of season ===")
df["half_season"] = np.where(df.date < "2026-01-01", "Oct-Dec 2025", "Jan-Apr 2026")
for hs, g in df.groupby("half_season"):
    show(f"{hs} Y ~ PROC + L3", g.Y, [g.PROC, g.L3], ["PROC", "L3"])
for mth, g in df.groupby(df.date.str[:4]):
    pass

print("\n=== C. leader perspective: does a luck-built halftime lead shrink more in the 2nd half? ===")
L = df[df.M != 0].copy()
sgn = np.sign(L.M)
L["lead_M"] = L.M.abs()
L["lead_L3"] = sgn * L.L3
L["lead_PROC"] = L.lead_M - L.lead_L3
L["lead_Y"] = sgn * L.Y
L["leader_won"] = (sgn * L.final_margin > 0).astype(float)
L["luck_share"] = L.lead_L3 / L.lead_M
print(f"  games with halftime leader: {len(L)}; halftime ties excluded: {(df.M == 0).sum()}")
show("lead_Y ~ lead_M + lead_L3", L.lead_Y, [L.lead_M, L.lead_L3], ["lead_M", "lead_L3"])
def bucket(r):
    if r.lead_L3 >= 3: return "1 luck-built (leader 3PT luck >= +3 pts)"
    if r.lead_L3 <= -3: return "3 process-built (leader 3PT luck <= -3 pts)"
    return "2 neutral (-3 < luck < +3)"
L["bucket"] = L.apply(bucket, axis=1)
for b, g in L.groupby("bucket"):
    print(f"  {b}: n={len(g)} mean lead {g.lead_M.mean():.2f}; leader 2nd-half margin {g.lead_Y.mean():+.2f} (se {g.lead_Y.std()/np.sqrt(len(g)):.2f}); leader won game {g.leader_won.mean():.4f} (se {np.sqrt(g.leader_won.mean()*(1-g.leader_won.mean())/len(g)):.4f})")
print("  same buckets within halftime lead 1-9:")
C = L[L.lead_M <= 9]
for b, g in C.groupby("bucket"):
    print(f"    {b}: n={len(g)} mean lead {g.lead_M.mean():.2f}; leader 2nd-half margin {g.lead_Y.mean():+.2f} (se {g.lead_Y.std()/np.sqrt(len(g)):.2f}); leader won game {g.leader_won.mean():.4f} (se {np.sqrt(g.leader_won.mean()*(1-g.leader_won.mean())/len(g)):.4f})")
print("  bucket stability by half of season (all leads):")
for hs, gg in L.groupby("half_season"):
    for b, g in gg.groupby("bucket"):
        print(f"    {hs} | {b}: n={len(g)} leader 2nd-half margin {g.lead_Y.mean():+.2f} (se {g.lead_Y.std()/np.sqrt(len(g)):.2f}); leader won {g.leader_won.mean():.4f}")

print("\n=== D. 2nd-half TOTAL: does 1st-half combined 3PT luck carry over? ===")
df["T2"] = df.h2_home + df.h2_away
df["T1"] = df.ht_home + df.ht_away
df["L3tot"] = df.home_luck3 + df.away_luck3
show("T2 ~ T1 + L3tot", df.T2, [df.T1, df.L3tot], ["T1", "L3tot"])
show("T2 ~ (T1 - L3tot) + L3tot", df.T2, [df.T1 - df.L3tot, df.L3tot], ["T1_minus_L3tot", "L3tot"])

print("\n=== E. 1st-half 3PT luck persistence into each team's own 2nd-half 3P% (team-game rows, game-clustered via team diff not needed: descriptive) ===")
tg = []
for s, o in (("home", "away"), ("away", "home")):
    tg.append(pd.DataFrame(dict(gid=df.gid, luck3=df[f"{s}_luck3"], p3a=df[f"{s}_p3a"], p3m=df[f"{s}_p3m"])))
print("  (skipped team 2nd-half shot split: not needed for the margin test)")
print("\nDONE")
