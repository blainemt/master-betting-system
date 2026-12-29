#!/usr/bin/env python3
"""NS-5: diagnose NFL 80-90%+ raw overconfidence (-24.4 pp, Nightly Deep 982257f9b) and
test leakage-free walk-forward calibration fixes.

Read-only everywhere: master.db via file:...?mode=ro (only to rebuild the exact nightly row set),
Issues Bot fresh-input rescoring CSV, nflverse nfl_games.csv / weekly stats / snap counts,
nflverse injuries_2026.csv (public download saved beside this script), and the p0 multi-season
CV (2021-2024) + holdout (2025) prediction npz files. Writes only into ns5_work/.

Run from repo root: python3 research/nfl_specialist/ns5_overconfidence_fix.py
"""
import json, re, sqlite3, sys, unicodedata
from datetime import datetime
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
OUT = f"{ROOT}/research/nfl_specialist/ns5_work"
PT = ZoneInfo("America/Los_Angeles")
sys.path.insert(0, ROOT)
rng = np.random.default_rng(20261223)

# ---------------------------------------------------------------- 1. exact nightly row set
def nightly_rows():
    from scripts.model_reliability import model_source
    c = sqlite3.connect(f"file:{ROOT}/data/master.db?mode=ro", uri=True); c.row_factory = sqlite3.Row
    seen = {}
    for r in c.execute("""SELECT p.*, e.start_utc AS est, e.home_abbr, e.away_abbr FROM pick_log p JOIN events e USING(event_id)
            WHERE p.result IN ('win','loss') AND p.model_prob IS NOT NULL AND p.shown_at < e.start_utc
            AND ifnull(p.flags,'') NOT LIKE '%placed_in_game%' AND p.selection IN ('over','under') ORDER BY p.shown_at, p.id"""):
        if r["league"] != "nfl" or not model_source(r):
            continue
        k = (r["event_id"], r["player"] or "", r["market"], r["selection"], r["line"])
        if k in seen:
            continue
        m = r["market_nv"] if r["market_nv"] is not None else r["fair_prob"]
        d = dict(r); d["m"] = m if m is not None and 0 < m < 1 else None
        d["y"] = int(r["result"] == "win"); d["slate"] = datetime.fromisoformat(r["est"]).astimezone(PT).date().isoformat()
        seen[k] = d
    c.close()
    keep = ["id","shown_at","event_id","player","market","selection","line","venue","venue_implied","model_prob","m","y","slate",
            "cal_p","projected_stat","actual","home_abbr","away_abbr","ranking_source","est","leg_key"]
    return pd.DataFrame(list(seen.values()))[keep]

def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", "", s); s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s); return " ".join(s.split())

def sunday_week(s):
    d = pd.to_datetime(s)
    return (d + pd.to_timedelta((6 - d.dt.weekday) % 7, unit="D")).where(d.dt.weekday != 0, d - pd.Timedelta(days=1)).dt.strftime("%Y-%m-%d")

D = nightly_rows()
D["mtype"] = D.market.str.replace("PROP:player_", "", regex=False)
D["week"] = sunday_week(D.slate)
D["nflweek"] = ((pd.to_datetime(D.week) - pd.Timestamp("2026-09-13")).dt.days // 7 + 1).astype(int)
D["p"] = D.model_prob.astype(float)
# market price: no-vig when logged, else the venue price (Kalshi ask) -- flagged
D["mkt"] = D.m.where(D.m.notna(), D.venue_implied)
D["mkt_is_ask"] = D.m.isna() & D.venue_implied.notna()

# fresh-input rescoring (Issues Bot, Dec 9): p0 artifact re-scored with complete snap counts
L = pd.read_csv(f"{ROOT}/research/issues_bot/nfl_prop_calib_fix/legs_fresh.csv")
D = D.merge(L[["id", "p_fresh", "mu_fresh", "team", "position", "game_id"]], on="id", how="left")

# game context from nflverse schedule (closing spread/total, roof, wind)
G = pd.read_csv(f"{ROOT}/data/raw/nfl_games.csv"); G = G[G.season == 2026].copy()
D["gd"] = pd.to_datetime(D.est, utc=True, format="mixed").dt.tz_convert("America/New_York").dt.strftime("%Y-%m-%d")
D["home_nv"] = D.home_abbr.replace({"LAR": "LA", "WSH": "WAS"})
D = D.merge(G[["gameday", "home_team", "game_id", "week", "spread_line", "total_line", "roof", "wind", "home_score", "away_score"]],
            left_on=["gd", "home_nv"], right_on=["gameday", "home_team"], how="left", suffixes=("", "_g"))
D["game_id"] = D.game_id.fillna(D.game_id_g)
D["nflweek"] = D.week_g.fillna(D.nflweek).astype(int)
D["indoor"] = D.roof.isin(["dome", "closed"])

# prior-weeks player form (strictly earlier NFL weeks)
S = pd.read_csv(f"{ROOT}/data/raw/nfl_week_2026.csv", low_memory=False)
S["k"] = S.player_display_name.map(norm)
N = pd.read_csv(f"{ROOT}/data/raw/nfl_v2/snap_counts_2026.csv"); N["k"] = N.player.map(norm)
I = pd.read_csv(f"{OUT}/injuries_2026.csv"); I["k"] = I.full_name.map(norm)
col = {"receptions": "receptions", "reception_yds": "receiving_yards", "rush_yds": "rushing_yards", "pass_yds": "passing_yards", "targets6": "targets"}
D["k"] = D.player.map(norm)
def form(r):
    c = col.get(r.mtype); o = {}
    p = S[(S.k == r.k) & (S.week < r.nflweek)].sort_values("week")
    if c and len(p):
        o["gp"] = len(p); o["szn_avg"] = p[c].mean(); o["l3_avg"] = p[c].tail(3).mean()
    sn = N[(N.k == r.k) & (N.week < r.nflweek)].sort_values("week")
    if len(sn): o["l3_snap"] = sn.offense_pct.tail(3).mean()
    inj = I[(I.k == r.k) & (I.week == r.nflweek)]
    st = inj.report_status.dropna()
    o["inj"] = st.iloc[0] if len(st) else "none"
    return pd.Series(o)
D = pd.concat([D, D.apply(form, axis=1)], axis=1)
D["proj_ratio"] = D.projected_stat / D.szn_avg.replace(0, np.nan)
D["gap"] = D.p - D.mkt
# stale-snap bug window: served Nov 12-22 (Issues Bot root cause); restore Nov 23 1:33 PM PT
shown_pt = pd.to_datetime(D.shown_at, utc=True, format="mixed").dt.tz_convert(PT)
D["bug_window"] = (shown_pt >= pd.Timestamp("2026-11-12", tz=PT)) & (shown_pt < pd.Timestamp("2026-11-23 13:33", tz=PT))
# team spread from the player's perspective (spread_line > 0 means home favored, nflverse convention)
D["team_spread"] = np.where(D.team == D.home_team, D.spread_line, -D.spread_line)
D.to_pickle(f"{OUT}/ns5_rows.pkl")

# ---------------------------------------------------------------- metrics
def ll(y, p):
    p = np.clip(np.asarray(p, float), 1e-3, 1 - 1e-3); y = np.asarray(y, float)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
def brier(y, p): return float(np.mean((np.asarray(y, float) - np.asarray(p, float)) ** 2))
def ece(y, p, bins=10):
    y = np.asarray(y, float); p = np.asarray(p, float); e = 0.0
    idx = np.clip((p * bins).astype(int), 0, bins - 1)
    for b in range(bins):
        s = idx == b
        if s.any(): e += s.mean() * abs(y[s].mean() - p[s].mean())
    return float(e)
def bucket(y, p, lo=0.8, hi=1.01):
    p = np.asarray(p, float); y = np.asarray(y, float); s = (p >= lo) & (p < hi)
    if not s.any(): return dict(n=0, pred=None, hit=None, gap=None)
    return dict(n=int(s.sum()), pred=round(float(p[s].mean()), 4), hit=round(float(y[s].mean()), 4), gap=round(float(y[s].mean() - p[s].mean()), 4))
def metrics(y, p):
    return dict(n=int(len(y)), brier=round(brier(y, p), 5), ll=round(ll(y, p), 5), ece=round(ece(y, p), 4),
                b80_90=bucket(y, p, 0.8, 0.9), b80plus=bucket(y, p, 0.8), b90plus=bucket(y, p, 0.9))

R = {"nightly_set": dict(n=len(D), slates=[D.slate.min(), D.slate.max()], venues=D.venue.value_counts().to_dict(),
                         game_join_missing=int(D.game_id.isna().sum()), fresh_matched=int(D.p_fresh.notna().sum()),
                         form_matched=int(D.szn_avg.notna().sum()))}

# ---------------------------------------------------------------- 2. reproduce and break down the flag
y = D.y.values
R["reproduce"] = {b: bucket(y, D.p.values, *r) for b, r in {"80-90": (0.8, 0.9), "90-95": (0.9, 0.95), "95+": (0.95, 1.01), "80+": (0.8, 1.01)}.items()}
R["reproduce"]["all_brier_raw"] = round(brier(y, D.p.values), 5)
mk = D.m.notna(); R["reproduce"]["market_brier_on_logged_m"] = round(brier(D.y[mk], D.m[mk]), 5); R["reproduce"]["n_logged_m"] = int(mk.sum())

H = D[D.p >= 0.8].copy()
def seg(df, by):
    rows = []
    for k, g in df.groupby(by, dropna=False):
        rows.append(dict(zip(by if isinstance(by, list) else [by], k if isinstance(k, tuple) else (k,)),
                         n=len(g), hit=round(g.y.mean(), 4), pred=round(g.p.mean(), 4), gap_pp=round(100 * (g.y.mean() - g.p.mean()), 2),
                         mkt=round(g.mkt.mean(), 4) if ('mkt' in g and g.mkt.notna().any()) else None,
                         excess_misses=round(float((g.p - g.y).sum()), 2)))
    return sorted(rows, key=lambda r: -r["n"])

H["line_type"] = np.where(H.venue == "Dabble", "Dabble main", np.where(H.venue == "Kalshi", "Kalshi (alt/ticket)", H.venue))
H["gap_bin"] = pd.cut(H.gap, [-1, 0.0, 0.10, 0.20, 0.30, 1], labels=["<=0", "0-10", "10-20", "20-30", ">30"]).astype(str)
H["mkt_bin"] = pd.cut(H.mkt, [0, 0.6, 0.7, 0.8, 1.0], labels=["<=60", "60-70", "70-80", ">80"]).astype(str)
H["spread_regime"] = np.where(H.team_spread.abs() >= 7, "blowout-ish |spread|>=7", np.where(H.team_spread.abs() <= 3, "close |spread|<=3", "mid 3-7"))
H["team_role"] = np.where(H.team_spread >= 7, "team favored by 7+", np.where(H.team_spread <= -7, "team dog by 7+", "within 7"))
H["total_regime"] = np.where(H.total_line >= 47, "high >=47", np.where(H.total_line <= 41, "low <=41", "mid 41-47"))
H["weather"] = np.where(H.indoor, "indoor", np.where(H.wind >= 15, "outdoor wind>=15", "outdoor wind<15/na"))
H["proj_ratio_bin"] = pd.cut(H.proj_ratio, [0, 0.6, 0.8, 1.0, 10], labels=["<=.6", ".6-.8", ".8-1.0", ">1.0"]).astype(str)
H["l3_side"] = np.where(H.l3_avg.isna(), "na", np.where(((H.selection == "under") & (H.l3_avg < H.line)) | ((H.selection == "over") & (H.l3_avg > H.line)), "l3 on leg side", "l3 against leg"))
H["period"] = np.where(H.bug_window, "stale-snap window (served Nov 12-22)", "other weeks")
bd = {}
for name, by in [("venue", "venue"), ("venue_x_market_x_side", ["venue", "mtype", "selection"]), ("side", "selection"),
                ("week", "week"), ("period", "period"), ("bug_window_x_venue", ["bug_window", "venue"]),
                ("injury_designation", "inj"), ("spread_regime", "spread_regime"), ("team_role", "team_role"),
                ("total_regime", "total_regime"), ("weather", "weather"), ("model_minus_market_gap", "gap_bin"),
                ("market_price_bin", "mkt_bin"), ("proj_over_season_avg", "proj_ratio_bin"), ("last3_vs_line", "l3_side"),
                ("ranking_source", "ranking_source")]:
    bd[name] = seg(H, by)
R["breakdown_80plus"] = bd
H80 = H[(H.p < 0.9)]
R["breakdown_80_90_only"] = {k: seg(H80, by) for k, by in [("venue", "venue"), ("week", "week"), ("period", "period"), ("venue_x_market_x_side", ["venue", "mtype", "selection"])]}
# contribution: share of total excess misses (sum of p - y) by venue/period
tot_ex = float((H.p - H.y).sum())
R["excess_miss_total_80plus"] = round(tot_ex, 2)
R["excess_miss_share"] = {f"{v}|{'bug' if b else 'other'}": round(float((g.p - g.y).sum()) / tot_ex, 4) for (v, b), g in H.groupby(["venue", "bug_window"])}
# fresh-input counterfactual on the same legs
hf = H[H.p_fresh.notna()]
R["fresh_counterfactual_80plus"] = dict(n=len(hf), served=bucket(hf.y.values, hf.p.values), fresh_p_on_same_legs=dict(mean_p_fresh=round(float(hf.p_fresh.mean()), 4), hit=round(float(hf.y.mean()), 4), gap=round(float(hf.y.mean() - hf.p_fresh.mean()), 4),
                                        brier_served=round(brier(hf.y, hf.p), 5), brier_fresh=round(brier(hf.y, hf.p_fresh), 5)),
                                        fresh_still_80plus=bucket(hf.y.values, hf.p_fresh.values, 0.8),
                                        n_fresh_still_80plus=int((hf.p_fresh >= 0.8).sum()))
# all-rows bucket table served vs fresh
fm = D.p_fresh.notna()
R["all_rows_served_vs_fresh_matched"] = dict(served=metrics(D.y[fm], D.p[fm]), fresh=metrics(D.y[fm], D.p_fresh[fm]))
worst = H.sort_values("p", ascending=False).head(15)
R["top_confidence_80plus"] = worst[["slate", "venue", "player", "mtype", "selection", "line", "p", "mkt", "projected_stat", "szn_avg", "p_fresh", "actual", "y", "inj"]].round(3).to_dict("records")
H.to_csv(f"{OUT}/legs_80plus_context.csv", index=False)

# ---------------------------------------------------------------- 3. walk-forward fixes on the nightly set (week folds)
weeks = sorted(D.week.unique())
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))

def fit_k(tr):
    best, bk = 1e9, 0.0
    t = tr[tr.mkt.notna()]
    for k in np.linspace(0, 1, 101):
        b = brier(t.y, t.mkt + k * (t.p - t.mkt))
        if b < best - 1e-12: best, bk = b, k
    return float(bk)

def platt(tr, col="p"):
    lr = LogisticRegression(C=1.0).fit(logit(tr[col].values).reshape(-1, 1), tr.y.values); return lr
def apply_platt(lr, p): return lr.predict_proba(logit(np.asarray(p)).reshape(-1, 1))[:, 1]

def beta_fit(tr):
    X = np.c_[np.log(np.clip(tr.p, 1e-4, 1)), -np.log(np.clip(1 - tr.p, 1e-4, 1))]
    return LogisticRegression(C=1.0).fit(X, tr.y.values)
def beta_apply(lr, p):
    X = np.c_[np.log(np.clip(p, 1e-4, 1)), -np.log(np.clip(1 - p, 1e-4, 1))]
    return lr.predict_proba(X)[:, 1]

MIN_PRIOR = 300
# Market price when no price is logged (615 Dabble rows, mostly targets6): fall back to the prior-fold Platt
# recalibration of the served p, never to 0.5.
preds = {k: np.full(len(D), np.nan) for k in ["raw", "market", "shrink", "platt", "platt_side", "beta", "iso", "iso_side", "fresh", "fresh_shrink", "guard"]}
params = []
Dv = D.reset_index(drop=True)
for w in weeks:
    te_idx = Dv.index[Dv.week == w].values
    tr = Dv[Dv.week < w]
    te = Dv.loc[te_idx]
    preds["raw"][te_idx] = te.p.values
    lp_fb = platt(tr) if len(tr) >= 50 else None
    fb = apply_platt(lp_fb, te.p.values) if lp_fb is not None else te.p.values
    has_m_te = te.mkt.notna().values
    m_fb = np.where(has_m_te, te.mkt.fillna(0.5).values, fb)
    preds["market"][te_idx] = m_fb
    # fresh inputs where available, otherwise served
    pf = te.p_fresh.fillna(te.p).values
    preds["fresh"][te_idx] = pf
    if len(tr) < MIN_PRIOR:
        for k in ["shrink", "platt", "platt_side", "beta", "iso", "iso_side", "fresh_shrink", "guard"]:
            preds[k][te_idx] = np.where(has_m_te, te.mkt.fillna(0.5).values, pf) if k in ("shrink", "fresh_shrink", "guard") else pf
        params.append(dict(week=w, n_prior=len(tr), note="warm-up: market price (or fresh p if no price)"))
        continue
    k = fit_k(tr)
    lp = platt(tr); bt = beta_fit(tr)
    iso = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99).fit(tr.p.values, tr.y.values)
    side_models = {}
    for s in ["over", "under"]:
        ts = tr[tr.selection == s]
        side_models[s] = (platt(ts), IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99).fit(ts.p.values, ts.y.values))
    # fresh shrink: weight fit on prior folds using fresh p where available
    trf = tr.assign(p=tr.p_fresh.fillna(tr.p))
    kf = fit_k(trf)
    # guard thresholds chosen on prior folds only (grid), objective: Brier of guarded shrink on prior rows
    best = (1e9, None)
    for rmin in [0.0, 0.6, 0.7, 0.8]:
        for gmax in [0.15, 0.20, 0.30, 1.0]:
            base = trf.p.values.copy()
            stale = (trf.selection.values == "under") & (trf.proj_ratio.values < rmin)
            base = np.where(stale & trf.mkt.notna().values, trf.mkt.values, base)
            gapv = base - trf.mkt.values
            capped = np.where(trf.mkt.notna().values, trf.mkt.values + np.clip(gapv, -gmax, gmax), base)
            pg = np.where(trf.mkt.notna().values, trf.mkt.values + kf * (capped - trf.mkt.values), capped)
            b = brier(trf.y.values, pg)
            if b < best[0] - 1e-12: best = (b, (rmin, gmax))
    rmin, gmax = best[1]
    out = {}
    m_te = te.mkt.values; has_m = te.mkt.notna().values
    pl_te = apply_platt(lp, te.p.values)
    out["shrink"] = np.where(has_m, m_te + k * (te.p.values - m_te), pl_te)
    out["platt"] = apply_platt(lp, te.p.values)
    out["beta"] = beta_apply(bt, te.p.values)
    out["iso"] = iso.predict(te.p.values)
    ps = np.empty(len(te)); iso_s = np.empty(len(te))
    for s in ["over", "under"]:
        msk = te.selection.values == s
        ps[msk] = apply_platt(side_models[s][0], te.p.values[msk]); iso_s[msk] = side_models[s][1].predict(te.p.values[msk])
    out["platt_side"] = ps; out["iso_side"] = iso_s
    out["fresh_shrink"] = np.where(has_m, m_te + kf * (pf - m_te), pf)
    base = pf.copy()
    stale = (te.selection.values == "under") & (te.proj_ratio.values < rmin)
    base = np.where(stale & has_m, m_te, base)
    capped = np.where(has_m, m_te + np.clip(base - m_te, -gmax, gmax), base)
    out["guard"] = np.where(has_m, m_te + kf * (capped - m_te), capped)
    for kk, v in out.items(): preds[kk][te_idx] = v
    params.append(dict(week=w, n_prior=len(tr), k_shrink=round(k, 3), k_fresh_shrink=round(kf, 3), guard_proj_ratio_min=rmin, guard_gap_cap=gmax,
                       platt_coef=round(float(lp.coef_[0][0]), 4), platt_intercept=round(float(lp.intercept_[0]), 4)))
for kk, v in preds.items(): Dv[f"q_{kk}"] = v
Dv.to_pickle(f"{OUT}/ns5_wf_preds.pkl")

first_eval = [p["week"] for p in params if "note" not in p][0]
ev = Dv.week >= first_eval
R["wf_2026_params"] = params
R["wf_2026_eval_weeks"] = sorted(Dv.week[ev].unique())
methods = list(preds.keys())
R["wf_2026_pooled"] = {mth: metrics(Dv.y[ev], Dv[f"q_{mth}"][ev]) for mth in methods}
R["wf_2026_pooled_dabble"] = {mth: metrics(Dv.y[ev & (Dv.venue == "Dabble")], Dv[f"q_{mth}"][ev & (Dv.venue == "Dabble")]) for mth in methods}
hm = ev & Dv.mkt.notna()
R["wf_2026_pooled_priced_only"] = {mth: metrics(Dv.y[hm], Dv[f"q_{mth}"][hm]) for mth in methods}
R["wf_2026_priced_only_n_unpriced"] = int((ev & Dv.mkt.isna()).sum())
post = ev & ~Dv.bug_window
R["wf_2026_pooled_outside_bug_window"] = {mth: metrics(Dv.y[post], Dv[f"q_{mth}"][post]) for mth in methods}
R["wf_2026_by_week"] = {w: {mth: metrics(Dv.y[Dv.week == w], Dv[f"q_{mth}"][Dv.week == w]) for mth in methods} for w in R["wf_2026_eval_weeks"]}
# game-clustered bootstrap of Brier difference vs raw (negative = better)
def boot(df, a, b, draws=2000):
    games = df.event_id.unique(); diffs = []
    gi = {g: df.index[df.event_id == g].values for g in games}
    da = (df[a] - df.y) ** 2; db = (df[b] - df.y) ** 2
    for _ in range(draws):
        pick = rng.choice(games, len(games)); idx = np.concatenate([gi[g] for g in pick])
        diffs.append(db.loc[idx].mean() - da.loc[idx].mean())
    d = db.mean() - da.mean()
    return dict(delta_brier=round(float(d), 5), ci95=[round(float(np.percentile(diffs, 2.5)), 5), round(float(np.percentile(diffs, 97.5)), 5)], games=len(games))
E = Dv[ev]
R["wf_2026_brier_vs_raw_game_bootstrap"] = {mth: boot(E, "q_raw", f"q_{mth}") for mth in methods if mth != "raw"}
R["wf_2026_brier_vs_market_game_bootstrap"] = {mth: boot(E, "q_market", f"q_{mth}") for mth in methods if mth not in ("raw", "market")}
# 80+ legs (by RAW p) -- what each fix says about the legs the floor would have picked
raw80 = E[E.q_raw >= 0.8]
R["wf_2026_raw80plus_legs_after_fix"] = {mth: dict(n=len(raw80), hit=round(float(raw80.y.mean()), 4), mean_p=round(float(raw80[f"q_{mth}"].mean()), 4),
                                                   brier=round(brier(raw80.y, raw80[f"q_{mth}"]), 5)) for mth in methods}
R["wf_2026_legs_still_80plus_after_fix"] = {mth: bucket(E.y.values, E[f"q_{mth}"].values, 0.8) for mth in methods}

# ---------------------------------------------------------------- 4. multi-season p0 CV/holdout (pseudo-lines), season walk-forward
F = pd.read_pickle(f"{ROOT}/models/v2/nfl/artifacts/features.pkl")
GALL = pd.read_csv(f"{ROOT}/data/raw/nfl_games.csv").set_index("game_id")
ms = []
for m in ["player_receptions", "player_reception_yds", "player_rush_yds", "player_pass_yds", "targets6"]:
    fr = F[F.market == m].copy(); fr["key"] = fr.game_id + ":" + fr.player_id
    for f, tag in [(f"{ROOT}/models/v2/nfl/artifacts/p0/{m}_cv.npz", "cv"), (f"{ROOT}/models/v2/nfl/artifacts/p0/{m}_p0_v2_ensemble_no_dvp_holdout.npz", "holdout2025")]:
        z = np.load(f, allow_pickle=True)
        z = pd.DataFrame(dict(key=z["id"], p_over_main=z["p"][:, 0], y_over_main=z["truth"][:, 0], p_over_fixed=z["p"][:, 1], y_over_fixed=z["truth"][:, 1], src=tag))
        j = z.merge(fr[["key", "season", "week", "date", "line", "fixed_line", "dome", "total_line", "implied_total", "team", "game_id", "history_n"]], on="key", how="left")
        j["market"] = m; ms.append(j)
MS = pd.concat(ms, ignore_index=True)
R["multiseason_join"] = dict(rows=len(MS), unmatched=int(MS.season.isna().sum()), by_season_src={f"{s}|{src}": int(n) for (s, src), n in MS.groupby(["season", "src"]).size().items()})
MS = MS[MS.season.notna()].copy(); MS["season"] = MS.season.astype(int)
MS = MS.merge(GALL[["spread_line", "home_team", "wind", "roof"]], left_on="game_id", right_index=True, how="left", suffixes=("", "_g"))
MS["team_spread"] = np.where(MS.team == MS.home_team, MS.spread_line, -MS.spread_line)
# long format: over and under for both line types
parts = []
for lt, pc, yc, lc in [("pseudo_main", "p_over_main", "y_over_main", "line"), ("fixed", "p_over_fixed", "y_over_fixed", "fixed_line")]:
    if lt == "fixed":
        sub = MS[MS.market != "targets6"]  # targets6 fixed line == main line
    else:
        sub = MS
    for side in ["over", "under"]:
        t = sub[["market", "season", "week", "date", "game_id", "src", "dome", "total_line", "team_spread", "wind"]].copy()
        t["line_type"] = lt; t["side"] = side; t["line"] = sub[lc].values
        t["p"] = sub[pc].values if side == "over" else 1 - sub[pc].values
        t["y"] = sub[yc].values if side == "over" else 1 - sub[yc].values
        parts.append(t)
ML = pd.concat(parts, ignore_index=True)
ML = ML[ML.season.between(2021, 2025)]
R["multiseason_raw_by_season"] = {int(s): metrics(g.y, g.p) for s, g in ML.groupby("season")}
h = ML[ML.p >= 0.8]
R["multiseason_80plus_by"] = {
    "market_x_side": seg(h, ["market", "side"]),
    "line_type_x_side": seg(h, ["line_type", "side"]),
    "season": seg(h, "season"),
}
h2 = h.copy()
h2["spread_regime"] = np.where(h2.team_spread.abs() >= 7, "|spread|>=7", np.where(h2.team_spread.abs() <= 3, "|spread|<=3", "3-7"))
h2["total_regime"] = np.where(h2.total_line >= 47, ">=47", np.where(h2.total_line <= 41, "<=41", "41-47"))
h2["weather"] = np.where(h2.dome == 1, "indoor", np.where(h2.wind >= 15, "wind>=15", "outdoor"))
R["multiseason_80plus_by"].update({k: seg(h2, k) for k in ["spread_regime", "total_regime", "weather"]})
# under tail: P(under) high means model expects a low outcome
R["multiseason_buckets_raw"] = {b: bucket(ML.y.values, ML.p.values, *r) for b, r in {"<50": (0, 0.5), "50-60": (0.5, 0.6), "60-70": (0.6, 0.7), "70-80": (0.7, 0.8), "80-90": (0.8, 0.9), "90+": (0.9, 1.01)}.items()}

# season-by-season walk-forward: fit on seasons < s, score season s (s = 2023, 2024, 2025)
def ms_fit_apply(tr, te):
    out = {"raw": te.p.values}
    lp = platt(tr); out["platt"] = apply_platt(lp, te.p.values)
    out["beta"] = beta_apply(beta_fit(tr), te.p.values)
    out["iso"] = IsotonicRegression(out_of_bounds="clip", y_min=0.01, y_max=0.99).fit(tr.p.values, tr.y.values).predict(te.p.values)
    # per market x side Platt
    ps = np.empty(len(te))
    for (mk_, sd), g in tr.groupby(["market", "side"]):
        msk = ((te.market == mk_) & (te.side == sd)).values
        if msk.any(): ps[msk] = apply_platt(platt(g), te.p.values[msk])
    out["platt_market_side"] = ps
    # tail damping: temperature on the logit, T fit on prior seasons by log loss
    bestT, bl = 1.0, 1e9
    for T in np.linspace(0.5, 2.0, 31):
        q = 1 / (1 + np.exp(-logit(tr.p.values) / T)); v = ll(tr.y, q)
        if v < bl: bl, bestT = v, T
    out["temp_tail_damping"] = 1 / (1 + np.exp(-logit(te.p.values) / bestT))
    # variance inflation proxy: shrink logit toward 0 only for the tails (same as temperature) -- record T
    return out, dict(T=round(float(bestT), 3), platt_coef=round(float(lp.coef_[0][0]), 4))
ms_rows = []; ms_params = {}
for s in [2023, 2024, 2025]:
    tr = ML[ML.season < s]; te = ML[ML.season == s].copy()
    out, prm = ms_fit_apply(tr, te); ms_params[s] = dict(prm, n_train=len(tr), n_test=len(te))
    for k_, v in out.items(): te[f"q_{k_}"] = v
    ms_rows.append(te)
MT = pd.concat(ms_rows, ignore_index=True)
mm_ = ["raw", "platt", "beta", "iso", "platt_market_side", "temp_tail_damping"]
R["multiseason_wf_params"] = ms_params
R["multiseason_wf_by_season"] = {int(s): {k_: metrics(g.y, g[f"q_{k_}"]) for k_ in mm_} for s, g in MT.groupby("season")}
R["multiseason_wf_pooled"] = {k_: metrics(MT.y, MT[f"q_{k_}"]) for k_ in mm_}
R["multiseason_wf_brier_vs_raw_game_bootstrap"] = {k_: boot(MT.rename(columns={"game_id": "event_id"}), "q_raw", f"q_{k_}") for k_ in mm_ if k_ != "raw"}
MT.to_pickle(f"{OUT}/ns5_multiseason_preds.pkl")

json.dump(R, open(f"{OUT}/ns5_results.json", "w"), indent=1, default=str)
print(json.dumps({k: R[k] for k in ["nightly_set", "reproduce", "excess_miss_share", "fresh_counterfactual_80plus"]}, indent=1, default=str))
print("done")
