#!/usr/bin/env python3
"""Scout #397 (CoS-061 player/schedule driver): NBA teams in their next game after playing overtime.
Tests the ATS (spread) side, which #11 (totals + star minutes after OT) did not cover, and re-checks #11 totals.
Read-only inputs:
  - data/nba_factors/team_games.pkl (2023-24..2025-26 team-games: dates, periods, rest, b2b, margins)
  - research/web_scout/scout396_espn_nba_hist_odds.json (ESPN core API closing spreads/MLs, DK else ESPN BET)
  - data/raw/nba_v2/summary/*.json (2026-27 games Oct 20 - Dec 22, ESPN pickcenter DK spread/total)
Exploratory, not preregistered.
"""
import json, glob, os, datetime as dt
import numpy as np, pandas as pd

BASE = "/workspace/master-betting"
WS = os.path.join(BASE, "research/web_scout")

def pick(items):
    for prov in ["DraftKings", "ESPN BET"]:
        for i in items:
            if i["provider"] == prov and i["home_close_spread"] not in (None, "", "OFF"):
                try:
                    return float(i["home_close_spread"].replace("+", "")), prov
                except Exception:
                    pass
    return None, None

# ---------- history ----------
tg = pd.read_pickle(os.path.join(BASE, "data/nba_factors/team_games.pkl"))
tg = tg[tg.season.isin([2023, 2024, 2025])].copy()
odds = json.load(open(os.path.join(WS, "scout396_espn_nba_hist_odds.json")))
hs = {}
for gid in tg.gid.unique():
    sp, prov = pick(odds.get(str(gid), []))
    if sp is not None:
        hs[str(gid)] = sp
tg["gid"] = tg.gid.astype(str)
tg["home_spread"] = tg.gid.map(hs)
tg["team_spread"] = np.where(tg.home == 1, tg.home_spread, -tg.home_spread)
tg["ats_resid"] = tg.margin + tg.team_spread          # team margin vs its closing spread; >0 = beat spread
tg["total"] = tg.pts + tg.opp_pts
tg["date_d"] = pd.to_datetime(tg.date)
# previous game result for the team
tg = tg.sort_values(["team", "date_d"])
tg["prev_margin"] = tg.groupby("team").margin.shift(1)
tg["prev_gid"] = tg.groupby("team").gid.shift(1)
# confirm prev_ot matches previous periods
chk = tg.dropna(subset=["prev_gid"])
prevper = tg.set_index(["team", "gid"]).periods
tg["prev_periods_calc"] = [prevper.get((t, g), np.nan) if isinstance(g, str) else np.nan for t, g in zip(tg.team, tg.prev_gid)]
agree = ((tg.prev_periods_calc > 4).astype(float) == tg.prev_ot.astype(float))[tg.prev_periods_calc.notna()]
print(f"prev_ot flag agrees with previous game periods>4: {agree.mean():.4f} (n={len(agree)})")

H = tg.dropna(subset=["home_spread", "prev_gid"]).copy()
H["rest"] = H.rest_days
H["opp_prev_ot"] = H.gid.map(lambda g: None)  # placeholder, filled below
opp_prev = H.set_index(["gid", "team"]).prev_ot
H["opp_prev_ot"] = [opp_prev.get((g, o), 0) for g, o in zip(H.gid, H.opp)]
H["src"] = "hist"

# ---------- 2026-27 so far ----------
rows = []
for f in glob.glob(os.path.join(BASE, "data/raw/nba_v2/summary/*.json")):
    try:
        d = json.load(open(f))
    except Exception:
        continue
    comp = d["header"]["competitions"][0]
    if not comp.get("status", {}).get("type", {}).get("completed"):
        continue
    cs = {c["homeAway"]: c for c in comp["competitors"]}
    pc = (d.get("pickcenter") or [{}])[0]
    if pc.get("spread") is None:
        continue
    per = max(len(cs["home"].get("linescores") or []), comp.get("status", {}).get("period") or 4)
    t = dt.datetime.fromisoformat(comp["date"].replace("Z", "+00:00")) - dt.timedelta(hours=6)  # approx US game date
    hp, ap = float(cs["home"]["score"]), float(cs["away"]["score"])
    for side in ["home", "away"]:
        me, op = (cs["home"], cs["away"]) if side == "home" else (cs["away"], cs["home"])
        m = (hp - ap) if side == "home" else (ap - hp)
        tsp = pc["spread"] if side == "home" else -pc["spread"]
        rows.append(dict(gid=comp["id"], team=me["team"]["abbreviation"], opp=op["team"]["abbreviation"], home=int(side == "home"),
                         date_d=pd.Timestamp(t.date()), periods=per, margin=m, team_spread=tsp, total=hp + ap,
                         ou=pc.get("overUnder"), season=2026))
S = pd.DataFrame(rows).sort_values(["team", "date_d"])
S["prev_periods_calc"] = S.groupby("team").periods.shift(1)
S["prev_ot"] = (S.prev_periods_calc > 4).astype(int)
S["prev_margin"] = S.groupby("team").margin.shift(1)
S["prev_date"] = S.groupby("team").date_d.shift(1)
S["rest"] = (S.date_d - S.prev_date).dt.days - 1
S["ats_resid"] = S.margin + S.team_spread
S = S.dropna(subset=["prev_date"]).copy()
opp_prev = S.set_index(["gid", "team"]).prev_ot
S["opp_prev_ot"] = [opp_prev.get((g, o), 0) for g, o in zip(S.gid, S.opp)]
S["src"] = "2026"

def cl_mean(x, clusters):
    """mean and cluster-robust se of the mean (cluster = game)."""
    x = np.asarray(x, float); n = len(x)
    if n < 2:
        return float("nan"), float("nan"), n
    m = x.mean()
    dfc = pd.DataFrame({"x": x - m, "c": clusters})
    s = dfc.groupby("c").x.sum()
    G = len(s)
    se = np.sqrt((s ** 2).sum() * G / max(G - 1, 1)) / n
    return m, se, n

def block(D, label, col="ats_resid"):
    print(f"--- {label} ({col}) ---")
    base = D[(D.prev_ot == 0)]
    for name, m in [("prev OT, any rest", D.prev_ot == 1),
                    ("prev OT, rest 0 (b2b)", (D.prev_ot == 1) & (D.rest == 0)),
                    ("prev OT, rest 1", (D.prev_ot == 1) & (D.rest == 1)),
                    ("prev OT, rest 2+", (D.prev_ot == 1) & (D.rest >= 2)),
                    ("no prev OT, rest 0 (b2b)", (D.prev_ot == 0) & (D.rest == 0)),
                    ("no prev OT, rest 1", (D.prev_ot == 0) & (D.rest == 1))]:
        g = D[m]
        mu, se, n = cl_mean(g[col], g.gid)
        cov = (g[col] > 0).mean() if n else float("nan")
        push = (g[col] == 0).mean() if n else float("nan")
        print(f"  {name:26s} n={n:4d} mean={mu:+.2f} se={se:.2f} cover={cov:.3f} push={push:.3f}")
    # diff vs same rest, no prev OT
    for rname, rm in [("rest 0", D.rest == 0), ("rest 1", D.rest == 1), ("all rest", D.rest >= 0)]:
        a = D[rm & (D.prev_ot == 1)]; b = D[rm & (D.prev_ot == 0)]
        if len(a) > 1 and len(b) > 1:
            ma, sa, na = cl_mean(a[col], a.gid); mb, sb, nb = cl_mean(b[col], b.gid)
            print(f"  diff prevOT - noPrevOT, {rname}: {ma - mb:+.2f} (se {np.sqrt(sa**2 + sb**2):.2f}; n {na} vs {nb})")

print("\n=== Historical 2023-24..2025-26: team ATS residual in the NEXT game after an OT game ===")
print(f"team-games with close spread and a previous game: {len(H)}; prev OT: {int(H.prev_ot.sum())}")
block(H, "all seasons pooled")
for s in [2023, 2024, 2025]:
    block(H[H.season == s], f"season {s}-{str(s+1)[-2:]}")

print("\n=== Controls: regression ats_resid ~ prev_ot + rest0 + rest1 + prev_ot*rest0 + team_spread + home (game-clustered) ===")
def ols_cluster(D, y, X, names):
    Y = D[y].values.astype(float)
    Xm = np.column_stack([np.ones(len(D))] + [D[c].values.astype(float) for c in X])
    beta, *_ = np.linalg.lstsq(Xm, Y, rcond=None)
    e = Y - Xm @ beta
    XtXi = np.linalg.inv(Xm.T @ Xm)
    meat = np.zeros((Xm.shape[1], Xm.shape[1]))
    for _, idx in pd.Series(range(len(D))).groupby(D.gid.values):
        ii = idx.values
        u = Xm[ii].T @ e[ii]
        meat += np.outer(u, u)
    V = XtXi @ meat @ XtXi
    se = np.sqrt(np.diag(V))
    for nm, b, s in zip(["const"] + names, beta, se):
        print(f"  {nm:18s} {b:+.3f} (se {s:.3f})")
Hc = H.copy()
Hc["po"] = Hc.prev_ot.astype(float)
Hc["r0"] = (Hc.rest == 0).astype(float)
Hc["r1"] = (Hc.rest == 1).astype(float)
Hc["po_r0"] = Hc.po * Hc.r0
Hc["home_f"] = Hc.home.astype(float)
Hc["prev_win"] = (Hc.prev_margin > 0).astype(float)
ols_cluster(Hc, "ats_resid", ["po", "r0", "r1", "po_r0", "team_spread", "home_f", "prev_win"], ["prev_ot", "rest0", "rest1", "prev_ot*rest0", "team_spread", "home", "prev_win"])

print("\n=== Split by previous OT result (won vs lost the OT game) ===")
for lab, m in [("won prev OT", (H.prev_ot == 1) & (H.prev_margin > 0)), ("lost prev OT", (H.prev_ot == 1) & (H.prev_margin < 0))]:
    g = H[m]; mu, se, n = cl_mean(g.ats_resid, g.gid)
    print(f"  {lab}: n={n} mean ATS resid {mu:+.2f} (se {se:.2f})")
print("=== Opponent also coming off OT? ===")
for lab, m in [("team prev OT, opp not", (H.prev_ot == 1) & (H.opp_prev_ot == 0)), ("both prev OT", (H.prev_ot == 1) & (H.opp_prev_ot == 1))]:
    g = H[m]; mu, se, n = cl_mean(g.ats_resid, g.gid)
    print(f"  {lab}: n={n} mean ATS resid {mu:+.2f} (se {se:.2f})")

print("\n=== #11 re-check: game total residual in the next game after a team played OT (team-rows) ===")
# totals not in scout396 odds file; use 2026-27 summaries only for totals
S["tot_resid"] = S.total - S.ou
print("\n=== 2026-27 so far (Oct 20 - Dec 22, inspected; descriptive only) ===")
print(f"team-games with a previous game: {len(S)}; prev OT: {int(S.prev_ot.sum())}; prev OT & rest 0: {int(((S.prev_ot==1)&(S.rest==0)).sum())}")
block(S, "2026-27 ATS")
block(S, "2026-27 totals (#11)", col="tot_resid")
