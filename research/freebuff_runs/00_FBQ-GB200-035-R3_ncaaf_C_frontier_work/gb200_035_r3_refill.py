#!/usr/bin/env python3
"""GB200-035 C_frontier NCAAF — refill pass 3 (research only).

NEW variants + red-team of earlier candidates.
- NCAAF only; reads derived extracts read-only; no DBs.
- Holdout rows (slate date >= 2026-12-28) never used for discovery.
- Real observed Kalshi asks only (no synthetic/fair-price ROI claim, no maker claim).
- Multiple-testing ledger for every new variant; BH(q=0.10) + Bonferroni.
- Local compute only (10.8k rows).
"""
from __future__ import annotations

import itertools
import json
import math
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import t as tdist

ROOT = Path("/workspace/master-betting")
INP = ROOT / "research/gb200_zero_miss/inputs"
R1_OUT = ROOT / "research/freebuff_runs/00_FBQ-GB200-035_ncaaf_C_frontier_fb_work"
R2_OUT = ROOT / "research/freebuff_runs/00_FBQ-GB200-035-R2_ncaaf_C_frontier_work"
OUT = ROOT / "research/freebuff_runs/00_FBQ-GB200-035-R3_ncaaf_C_frontier_work"
SUPP = ROOT / "research/claude_handoff/real_ticket_legs_export.csv"
OUT.mkdir(parents=True, exist_ok=True)

HOLDOUT_START = "2026-12-28"
F1_END, F2_START, F2_END, F3_START = "2026-10-17", "2026-10-20", "2026-11-07", "2026-11-10"
RNG_SEED = 20261230
B_BOOT = 500
MAX_DRAWS = 100
MIN_N_TICKET = 100
MIN_N_LEG = 100
MIN_DATES_TICKET = 10
MIN_FOLD_N_TICKET = 20
MIN_FOLD_N_LEG = 15
EPS = 1e-9


# ----------------------------------------------------------------------------
# helpers
# ----------------------------------------------------------------------------
def stable_seed(s):
    return RNG_SEED + (zlib.crc32(str(s).encode()) % 100000)


def fold_of(date):
    if date <= F1_END:
        return "F1"
    if F2_START <= date <= F2_END:
        return "F2"
    if date >= F3_START:
        return "F3"
    return "F?"


def bh(pvals, q=0.10):
    p = np.asarray(pvals, dtype=float)
    p = np.where(np.isnan(p), 1.0, p)
    n = len(p)
    out = np.zeros(n, dtype=bool)
    if n == 0:
        return out
    order = np.argsort(p)
    thresh = q * (np.arange(1, n + 1) / n)
    passed = p[order] <= thresh
    k = np.max(np.where(passed)[0]) + 1 if passed.any() else 0
    out[order[:k]] = True
    return out


def cluster_ratio_p(num, den):
    """One-sided cluster-robust p for pooled ratio theta=sum(num)/sum(den) > 0."""
    n = np.asarray(num, dtype=float)
    d = np.asarray(den, dtype=float)
    ok = np.isfinite(n) & np.isfinite(d)
    n, d = n[ok], d[ok]
    m = len(n)
    tot_d = float(np.sum(d))
    if m < 2 or tot_d <= 0:
        return float("nan")
    theta = float(np.sum(n) / tot_d)
    resid = n - theta * d
    var = float(np.sum(resid * resid)) / (tot_d * tot_d)
    if var <= 0:
        return 0.0 if theta > 0 else 1.0
    tstat = theta / math.sqrt(var)
    return float(tdist.sf(tstat, df=m - 1))


def cluster_ols_diff(y, group, clusters):
    """OLS y ~ 1 + group (binary) with cluster-robust SE; two-sided p for group coef."""
    y = np.asarray(y, dtype=float)
    g = np.asarray(group, dtype=float)
    cl = np.asarray(clusters)
    ok = np.isfinite(y) & np.isfinite(g)
    y, g, cl = y[ok], g[ok], cl[ok]
    if len(y) < 4 or g.sum() == 0 or (1 - g).sum() == 0:
        return dict(diff=float("nan"), se=float("nan"), p=float("nan"), n=int(len(y)), clusters=0)
    X = np.column_stack([np.ones(len(y)), g])
    XtX_inv = np.linalg.inv(X.T @ X)
    beta = XtX_inv @ (X.T @ y)
    u = y - X @ beta
    uniq = pd.unique(cl)
    meat = np.zeros((2, 2))
    for c in uniq:
        m = cl == c
        xg = X[m].T @ u[m]
        meat += np.outer(xg, xg)
    G = len(uniq)
    if G < 2:
        return dict(diff=float(beta[1]), se=float("nan"), p=float("nan"), n=int(len(y)), clusters=int(G))
    cov = XtX_inv @ meat @ XtX_inv * (G / (G - 1))
    se = float(math.sqrt(max(cov[1, 1], 1e-18)))
    tstat = float(beta[1] / se)
    p = float(2 * tdist.sf(abs(tstat), df=G - 1))
    return dict(diff=float(beta[1]), se=se, p=p, n=int(len(y)), clusters=int(G))


def leg_stats(sub, name, family="leg_filter"):
    """Per-leg calibration with date- and game-cluster p, LODO, LOGO, folds."""
    n = len(sub)
    if n == 0:
        return dict(
            family=family, rule=name, n=0, dates=0, games=0,
            hit=np.nan, ask=np.nan, mid=np.nan, edge_ask=np.nan, edge_mid=np.nan,
            p_ask_t=np.nan, p_ask_game=np.nan, p_mid_t=np.nan,
            folds_same=0, folds_tested=0, fold_ok=False,
            lodo_min_edge=np.nan, lodo_dates_pos=0,
            logo_min_edge=np.nan, logo_games_pos=0,
            frac_dates_pos=np.nan,
        )
    d = sub.copy()
    d["h"] = d.hit.astype(float)
    d["a"] = d.ask.astype(float)
    d["m"] = d.mid.astype(float)
    h = d.h.to_numpy(float)
    a = d.a.to_numpy(float)
    m = d.m.to_numpy(float)
    dates = d.date.astype(str).to_numpy()
    games = (d.date.astype(str) + "|" + d.game.astype(str)).to_numpy()
    edge = float(h.mean() - a.mean())
    gd = d.groupby("date").agg(h=("h", "sum"), a=("a", "sum"), n=("h", "size"))
    p_ask_t = cluster_ratio_p(gd.h.values - gd.a.values, gd.n.values)
    gd2 = d.assign(games_key=games).groupby("games_key").agg(h=("h", "sum"), a=("a", "sum"), n=("h", "size"))
    p_ask_game = cluster_ratio_p(gd2.h.values - gd2.a.values, gd2.n.values)
    gdm = d.groupby("date").agg(m=("m", "sum"))
    p_mid_t = cluster_ratio_p(gd.h.values - gdm.m.values, gd.n.values)
    folds = {}
    same = tested = 0
    for f in ("F1", "F2", "F3"):
        x = d[d.date.map(fold_of) == f]
        if len(x) >= MIN_FOLD_N_LEG:
            e = float(x.hit.mean() - x.ask.mean())
            folds[f] = (len(x), e)
            tested += 1
            if np.sign(e) == np.sign(edge) and e != 0:
                same += 1
        else:
            folds[f] = (len(x), float("nan"))
    ud = sorted(pd.unique(dates))
    if len(ud) >= 2:
        lodo = [float((h[dates != dt].mean() - a[dates != dt].mean())) for dt in ud if (dates != dt).any()]
        lodo_min = min(lodo)
        lodo_pos = int(sum(1 for v in lodo if v > 0))
    else:
        lodo_min, lodo_pos = float("nan"), 0
    ug = sorted(pd.unique(games))
    if len(ug) >= 2:
        logo = [float(h[games != gg].mean() - a[games != gg].mean())
                for gg in ug if (games != gg).any()]
        logo_min = min(logo)
        logo_pos = int(sum(1 for v in logo if v > 0))
    else:
        logo_min, logo_pos = float("nan"), 0
    de = (gd.h.values - gd.a.values) / np.maximum(gd.n.values, 1)
    return dict(
        family=family, rule=name, n=int(n), dates=int(d.date.nunique()), games=int(d.game.nunique()),
        hit=float(h.mean()), ask=float(a.mean()), mid=float(m.mean()),
        edge_ask=float(h.mean() - a.mean()), edge_mid=float(h.mean() - m.mean()),
        p_ask_t=p_ask_t, p_ask_game=p_ask_game, p_mid_t=p_mid_t,
        folds_same=int(same), folds_tested=int(tested),
        fold_ok=bool(tested >= 2 and same == tested and tested > 0),
        f1_n=folds["F1"][0], f1_edge=folds["F1"][1],
        f2_n=folds["F2"][0], f2_edge=folds["F2"][1],
        f3_n=folds["F3"][0], f3_edge=folds["F3"][1],
        lodo_min_edge=lodo_min, lodo_dates_pos=lodo_pos,
        logo_min_edge=logo_min, logo_games_pos=logo_pos,
        frac_dates_pos=float((de > 0).mean()),
    )


def select_one_per_game(pool, rule="high_ask", rng_seed=None):
    q = pool.copy()
    if rule == "high_ask":
        q = q.sort_values(["ask", "side", "kalshi_ticker"], ascending=[False, True, True])
        q = q.drop_duplicates(["date", "game"])
    elif rule == "low_ask":
        q = q.sort_values(["ask", "side", "kalshi_ticker"], ascending=[True, True, True])
        q = q.drop_duplicates(["date", "game"])
    elif rule == "narrow_width":
        q = q.sort_values(["width", "ask", "side", "kalshi_ticker"], ascending=[True, False, True, True])
        q = q.drop_duplicates(["date", "game"])
    elif rule == "high_mid":
        q = q.sort_values(["mid", "ask", "side", "kalshi_ticker"], ascending=[False, False, True, True])
        q = q.drop_duplicates(["date", "game"])
    elif rule == "random":
        rng = np.random.default_rng(rng_seed)
        r = rng.random(len(q))
        q = q.assign(_r=r).sort_values(["_r"]).drop_duplicates(["date", "game"])
    elif rule == "single_leg_only":
        cnt = q.groupby(["date", "game"])["kalshi_ticker"].transform("size")
        q = q[cnt == 1].copy()
    else:
        raise ValueError(rule)
    return q


def day_arrays(q):
    out = {}
    for date, g in q.groupby("date", sort=True):
        out[str(date)] = (g.hit.to_numpy(np.int8), g.ask.to_numpy(np.float64))
    return out


def eval_cell(day_arr, floor, k, filter_name, max_draws=MAX_DRAWS, draw_seed_name=None, min_games=0):
    """Empirical ticket simulation within each slate date (<=1 leg per game)."""
    rows = []
    pays = []
    for date in sorted(day_arr):
        h, a = day_arr[date]
        G = len(h)
        if G < k or G < min_games:
            continue
        sh = f"{filter_name}|{floor:.3f}|{k}|{date}"
        if draw_seed_name:
            sh += f"|{draw_seed_name}"
        rng = np.random.default_rng(stable_seed(sh) % (2**31 - 1))
        comb = math.comb(G, k) if k <= G else 0
        if comb <= max_draws:
            idx = np.array(list(itertools.combinations(range(G), k)), dtype=np.int64)
        else:
            idx = rng.random((max_draws, G)).argpartition(k - 1, axis=1)[:, :k]
        hh = h[idx]
        aa = a[idx]
        all_hit = hh.min(axis=1).astype(np.float64)
        payout = np.prod(1.0 / aa, axis=1)
        implied = np.prod(aa, axis=1)
        pays.append(payout)
        rows.append(dict(
            date=date, n=len(idx), hit_sum=float(all_hit.sum()),
            implied_sum=float(implied.sum()),
            ev_sum=float((all_hit * payout).sum() - len(idx)),
        ))
    if not rows:
        return None
    agg = pd.DataFrame(rows)
    n_tickets = int(agg.n.sum())
    n_dates = int(len(agg))
    hit_sum = float(agg.hit_sum.sum())
    implied_sum = float(agg.implied_sum.sum())
    ev_sum = float(agg.ev_sum.sum())
    p_zero = hit_sum / n_tickets
    implied = implied_sum / n_tickets
    edge_hit = p_zero - implied
    roi = ev_sum / n_tickets
    all_pays = np.concatenate(pays) if pays else np.array([np.nan])
    date_edge = (agg.hit_sum.values - agg.implied_sum.values) / agg.n.values
    p_hit_t = cluster_ratio_p(agg.hit_sum.values - agg.implied_sum.values, agg.n.values)
    p_roi_t = cluster_ratio_p(agg.ev_sum.values, agg.n.values)
    w = agg.n.values.astype(float)
    hs, imps, evs = agg.hit_sum.values, agg.implied_sum.values, agg.ev_sum.values
    m = len(agg)
    if m >= 3:
        rng = np.random.default_rng(stable_seed(f"{filter_name}|{floor}|{k}"))
        bidx = rng.integers(0, m, size=(B_BOOT, m))
        den = np.maximum(w[bidx].sum(1), 1e-9)
        bs_hit = (hs[bidx].sum(1) - imps[bidx].sum(1)) / den
        p_hit_boot = float((bs_hit <= 0).mean())
    else:
        p_hit_boot = float("nan")
    if n_dates >= 3:
        lodo_edges = []
        lodo_rois = []
        for i in range(n_dates):
            ni = agg.n.values[i]
            lodo_edges.append((hit_sum - agg.hit_sum.values[i] - (implied_sum - agg.implied_sum.values[i])) / (n_tickets - ni))
            lodo_rois.append((ev_sum - agg.ev_sum.values[i]) / (n_tickets - ni))
        lodo_min_edge = float(np.min(lodo_edges))
        lodo_min_roi = float(np.min(lodo_rois))
    else:
        lodo_min_edge = lodo_min_roi = float("nan")
    agg["fold"] = agg.date.map(fold_of)
    fold_stats = {}
    same = tested = 0
    for f in ("F1", "F2", "F3"):
        x = agg[agg.fold == f]
        if len(x) == 0:
            fold_stats[f] = dict(n=0, dates=0, p_zero=np.nan, implied=np.nan, edge=np.nan, roi=np.nan)
            continue
        nx = float(x.n.sum())
        pz = float(x.hit_sum.sum() / nx)
        imp = float(x.implied_sum.sum() / nx)
        ed = pz - imp
        fold_stats[f] = dict(n=int(nx), dates=int(len(x)), p_zero=pz, implied=imp, edge=ed,
                             roi=float(x.ev_sum.sum() / nx))
        if nx >= MIN_FOLD_N_TICKET:
            tested += 1
            if np.sign(ed) == np.sign(edge_hit) and ed != 0:
                same += 1
    return dict(
        n_tickets=n_tickets, n_dates=n_dates, p_zero=float(p_zero),
        p_zero_date_equal=float((agg.hit_sum / agg.n).mean()),
        implied=float(implied), edge_hit=float(edge_hit), roi=float(roi),
        payout_median=float(np.median(all_pays)), payout_mean=float(np.mean(all_pays)),
        p_hit=p_hit_t, p_roi=p_roi_t, p_hit_boot=p_hit_boot,
        frac_dates_pos=float((date_edge > 0).mean()),
        median_date_edge=float(np.median(date_edge)),
        lodo_min_edge=lodo_min_edge, lodo_min_roi=lodo_min_roi,
        folds_same=same, folds_tested=tested,
        f1_n=fold_stats["F1"]["n"], f1_dates=fold_stats["F1"]["dates"], f1_edge=fold_stats["F1"]["edge"],
        f2_n=fold_stats["F2"]["n"], f2_dates=fold_stats["F2"]["dates"], f2_edge=fold_stats["F2"]["edge"],
        f3_n=fold_stats["F3"]["n"], f3_dates=fold_stats["F3"]["dates"], f3_edge=fold_stats["F3"]["edge"],
    )


def empty_res():
    return dict(
        n_tickets=0, n_dates=0, p_zero=np.nan, p_zero_date_equal=np.nan, implied=np.nan,
        edge_hit=np.nan, roi=np.nan, payout_median=np.nan, payout_mean=np.nan,
        p_hit=np.nan, p_roi=np.nan, p_hit_boot=np.nan, frac_dates_pos=np.nan,
        median_date_edge=np.nan, lodo_min_edge=np.nan, lodo_min_roi=np.nan,
        folds_same=0, folds_tested=0,
        f1_n=0, f1_dates=0, f1_edge=np.nan, f1_roi=np.nan,
        f2_n=0, f2_dates=0, f2_edge=np.nan, f2_roi=np.nan,
        f3_n=0, f3_dates=0, f3_edge=np.nan, f3_roi=np.nan,
    )


def clean(v):
    if isinstance(v, (float, np.floating)) and (np.isnan(v) or np.isinf(v)):
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating,)):
        return float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    return v


# ----------------------------------------------------------------------------
# load + features
# ----------------------------------------------------------------------------
print("loading NCAAF subset...", flush=True)
kdf = pd.read_csv(INP / "kalshi_legs_85_95.csv.gz")
n = kdf[kdf.sport == "NCAAF"].copy()
n["date"] = n.date.astype(str)
n["hit"] = pd.to_numeric(n.outcome_hit, errors="coerce")
n["ask"] = pd.to_numeric(n.ask, errors="coerce")
n["bid"] = pd.to_numeric(n.bid, errors="coerce")
n = n[n.ask.notna() & n.hit.notna()].copy()
n["hit"] = n.hit.astype(int)
n["mid"] = (n.ask + n.bid) / 2.0
n["width"] = (n.ask - n.bid).round(4)
n["qmin"] = pd.to_numeric(n.quote_minutes_before_start, errors="coerce")
n["game"] = n.game.astype(str)
n["kalshi_ticker"] = n.kalshi_ticker.astype(str)
n["stat_family"] = n.stat_family.astype(str)
n["side"] = n.side.astype(str)
n["fold"] = n.date.map(fold_of)

n["gamecode"] = n.kalshi_ticker.str.split("-").str[1].str.replace(r"^\d{2}[A-Z]{3}\d{2}", "", regex=True)
n["legcode"] = n.kalshi_ticker.str.split("-").str[2]
n["team_tok"] = n.legcode.str.replace(r"\d+$", "", regex=True)
n["leg_line"] = pd.to_numeric(n.legcode.str.extract(r"(\d+)$")[0], errors="coerce")
n["game_key"] = n.date + "|" + n.gamecode.astype(str)
n["pos"] = "na"
m_sp_pos = n.stat_family != "Total"
gc = n.loc[m_sp_pos, "gamecode"].astype(str)
tm = n.loc[m_sp_pos, "team_tok"].astype(str)
starts = np.array([g.startswith(t) for g, t in zip(gc, tm)])
ends = np.array([g.endswith(t) for g, t in zip(gc, tm)])
both = int((starts & ends).sum())
pos_vals = ["away" if s else ("home" if e else "other") for s, e in zip(starts, ends)]
n.loc[m_sp_pos, "pos"] = pos_vals

sp = n[n.stat_family == "Spread"].groupby("game_key")["leg_line"].transform("max")
tt = n[n.stat_family == "Total"].groupby("game_key")["leg_line"].transform("max")
n["game_spread"] = np.nan
n["game_total"] = np.nan
n.loc[n.stat_family == "Spread", "game_spread"] = sp
n.loc[n.stat_family == "Total", "game_total"] = tt
n["game_spread"] = n["game_spread"].fillna(n["leg_line"].where(n.stat_family == "Spread"))
n["game_total"] = n["game_total"].fillna(n["leg_line"].where(n.stat_family == "Total"))

n["fam_max_line"] = n.groupby(["game_key", "stat_family"])["leg_line"].transform("max")
n["alt_dist"] = (n.fam_max_line - n.leg_line).round(4)
n["alt_dist_all"] = n["alt_dist"].copy()
n.loc[n.stat_family == "ML", "alt_dist_all"] = 0.0
n["main_line"] = ((n.alt_dist_all.fillna(0) == 0) & n.stat_family.isin(["Spread", "Total", "ML"])).astype(bool)
n["team_fam_max"] = n.groupby(["game_key", "stat_family", "team_tok"])["leg_line"].transform("max")
n["team_alt_dist"] = (n.team_fam_max - n.leg_line).round(4)
n["tickers_game"] = n.groupby("game_key")["kalshi_ticker"].transform("nunique")
n["quote_times_game"] = n.groupby("game_key")["qmin"].transform("nunique")
n["rel_width"] = n["width"] / n["ask"]

holdout_kalshi = int((n.date >= HOLDOUT_START).sum())
disc = n[n.date < HOLDOUT_START].copy()
n_pos_matched = int((n.loc[m_sp_pos, "pos"] != "na").sum())
n_pos_total = int(m_sp_pos.sum())
n_pos_other = int((n.loc[m_sp_pos, "pos"] == "other").sum())
print(f"NCAAF legs n={len(n)} dates={n.date.nunique()} games={n.game.nunique()} "
      f"holdout_rows(>={HOLDOUT_START})={holdout_kalshi}", flush=True)
print(f"pos coverage: matched {n_pos_matched}/{n_pos_total} game_team legs, other={n_pos_other}, "
      f"both_start_end={both}", flush=True)
print(f"overall hit={disc.hit.mean():.5f} ask={disc.ask.mean():.5f} mid={disc.mid.mean():.5f}", flush=True)

W = disc.width <= 0.01 + EPS
Q60 = disc.qmin.eq(60)
Q30 = disc.qmin.eq(30)
SPREAD = disc.stat_family.eq("Spread")
TOTAL = disc.stat_family.eq("Total")
ML = disc.stat_family.eq("ML")
NONTOTAL = disc.stat_family.isin(["Spread", "ML"])
NO = disc.side.eq("no")
YES = disc.side.eq("yes")
LINE7 = disc.leg_line.le(7)
LINE8P = disc.leg_line.ge(8)
ALT15 = disc.alt_dist_all.le(15)
MAIN = disc.main_line
TG = disc.tickers_game
KEEP = SPREAD & LINE7 & NO & Q60 & W
TG_NOT510 = ~TG.between(5, 10, inclusive="both")
AWAY = disc.pos.eq("away")
HOME = disc.pos.eq("home")

# ----------------------------------------------------------------------------
# NEW filters (Family D3 frontier, F3 ask-ceiling, E3 per-leg)
# ----------------------------------------------------------------------------
new_filters = [
    ("Spread+60m+width<=1c+pos=away", SPREAD & Q60 & W & AWAY),
    ("Spread+60m+width<=1c+pos=home", SPREAD & Q60 & W & HOME),
    ("non-Total+60m+width<=1c+pos=away", NONTOTAL & Q60 & W & AWAY),
    ("non-Total+60m+width<=1c+pos=home", NONTOTAL & Q60 & W & HOME),
    ("KEEP+pos=away+tickers_not5_10", KEEP & AWAY & TG_NOT510),
    ("KEEP+pos=home+tickers_not5_10", KEEP & HOME & TG_NOT510),
    ("Spread+60m+width<=1c+pos=away+tickers_not5_10", SPREAD & Q60 & W & AWAY & TG_NOT510),
    ("non-Total+side=no+60m+width<=1c+pos=away", NONTOTAL & NO & Q60 & W & AWAY),
    ("non-Total+side=no+60m+width<=1c+pos=home", NONTOTAL & NO & Q60 & W & HOME),
    ("Spread+30m+width<=1c+side=no", SPREAD & Q30 & W & NO),
    ("Spread+30m+width<=1c", SPREAD & Q30 & W),
    ("Spread+line>=8+60m+width<=1c", SPREAD & LINE8P & Q60 & W),
    ("Total+60m+width<=1c", TOTAL & Q60 & W),
    ("Spread+line<=7+60m+width<=1c+pos=away", SPREAD & LINE7 & Q60 & W & AWAY),
]
leg_single_new = [
    ("Spread+60m+width<=1c+pos=away", SPREAD & Q60 & W & AWAY),
    ("Spread+60m+width<=1c+pos=home", SPREAD & Q60 & W & HOME),
    ("non-Total+60m+width<=1c+pos=away", NONTOTAL & Q60 & W & AWAY),
    ("non-Total+60m+width<=1c+pos=home", NONTOTAL & Q60 & W & HOME),
    ("Spread+line<=7+60m+width<=1c+pos=away", SPREAD & LINE7 & Q60 & W & AWAY),
    ("Spread+line<=7+60m+width<=1c+pos=home", SPREAD & LINE7 & Q60 & W & HOME),
    ("KEEP+pos=away+tickers_not5_10", KEEP & AWAY & TG_NOT510),
    ("KEEP+pos=home+tickers_not5_10", KEEP & HOME & TG_NOT510),
    ("Spread+60m+width<=1c+pos=away+tickers_not5_10", SPREAD & Q60 & W & AWAY & TG_NOT510),
    ("non-Total+side=no+60m+width<=1c+pos=away", NONTOTAL & NO & Q60 & W & AWAY),
    ("non-Total+side=no+60m+width<=1c+pos=home", NONTOTAL & NO & Q60 & W & HOME),
    ("Spread+30m+width<=1c+side=no", SPREAD & Q30 & W & NO),
    ("Spread+30m+width<=1c+side=yes", SPREAD & Q30 & W & YES),
    ("Spread+30m+width<=1c", SPREAD & Q30 & W),
    ("Spread+line>=8+60m+width<=1c", SPREAD & LINE8P & Q60 & W),
    ("Total+60m+width<=1c", TOTAL & Q60 & W),
    ("Total+60m+width<=1c+side=no", TOTAL & Q60 & W & NO),
    ("Total+60m+width<=1c+side=yes", TOTAL & Q60 & W & YES),
]
# sanity: dedupe masks among new per-leg rules
seen_masks = {}
for name, mask in leg_single_new:
    sig = hash(mask.fillna(False).to_numpy().tobytes())
    if sig in seen_masks:
        print("WARN duplicate leg mask:", name, seen_masks[sig], flush=True)
    seen_masks[sig] = name

# ----------------------------------------------------------------------------
# Family E3: NEW per-leg filters
# ----------------------------------------------------------------------------
print("Family E3: new per-leg filters...", flush=True)
leg_rows = []
for name, mask in leg_single_new:
    st = leg_stats(disc[mask], name, family="leg_filter_new")
    leg_rows.append(st)

for r in leg_rows:
    r["evaluable"] = bool(r["n"] >= MIN_N_LEG)
p_col = "p_ask_game"
ev_idx = [i for i, r in enumerate(leg_rows) if r["evaluable"]]
pv = np.array([leg_rows[i][p_col] for i in ev_idx], dtype=float)
bh_e = bh(pv, q=0.10) if len(pv) else np.array([], dtype=bool)
bonf_e = (pv <= 0.05 / max(len(pv), 1)) if len(pv) else np.array([], dtype=bool)
for r in leg_rows:
    r["bh_pass"] = False
    r["bonf_pass"] = False
    r["bh_global"] = False
    r["bonf_global"] = False
for j, i in enumerate(ev_idx):
    leg_rows[i]["bh_pass"] = bool(bh_e[j])
    leg_rows[i]["bonf_pass"] = bool(bonf_e[j])

# ----------------------------------------------------------------------------
# Family D3: NEW filtered frontier; Family F3: ask-ceiling frontier
# ----------------------------------------------------------------------------
print("Family D3/F3: new frontier filters...", flush=True)
floors_D = [0.85, 0.90, 0.93]
ks_D = [1, 2, 3, 5, 8, 10, 12, 14]
front_rows = []
for name, mask in new_filters:
    sub = disc[mask]
    if len(sub) == 0:
        print("WARN empty filter", name, flush=True)
    for fl in floors_D:
        pool = sub[sub.ask >= fl - EPS]
        if len(pool) == 0:
            for k in ks_D:
                base = dict(
                    family="frontier_new", filter=name, floor=fl, k=k,
                    cell=f"{name}|floor={fl:.2f}|k={k}",
                    pool_n=0, pool_hit=np.nan, pool_ask=np.nan,
                    sel_n=0, sel_hit=np.nan, sel_ask=np.nan,
                    analytic_p0=np.nan, analytic_payout=np.nan, analytic_ev=np.nan,
                    sel_p0=np.nan, sel_payout=np.nan, sel_ev=np.nan,
                )
                base.update(empty_res())
                front_rows.append(base)
            continue
        q = select_one_per_game(pool, "high_ask")
        day_arr = day_arrays(q)
        all_h = q.hit.to_numpy(float)
        all_a = q.ask.to_numpy(float)
        sel_n = len(q)
        sel_hit = float(all_h.mean())
        sel_ask = float(all_a.mean())
        sel_gmean = float(np.exp(np.log(all_a).mean()))
        for k in ks_D:
            base = dict(
                family="frontier_new", filter=name, floor=fl, k=k,
                cell=f"{name}|floor={fl:.2f}|k={k}",
                pool_n=int(len(pool)), pool_hit=float(pool.hit.mean()),
                pool_ask=float(pool.ask.mean()),
                sel_n=int(sel_n), sel_hit=sel_hit, sel_ask=sel_ask,
                analytic_p0=float(pool.hit.mean() ** k),
                analytic_payout=float((1.0 / float(np.exp(np.log(pool.ask).mean()))) ** k),
                analytic_ev=float((pool.hit.mean() ** k) * ((1.0 / float(np.exp(np.log(pool.ask).mean()))) ** k) - 1),
                sel_p0=float(sel_hit ** k),
                sel_payout=float((1.0 / sel_gmean) ** k),
                sel_ev=float((sel_hit ** k) * ((1.0 / sel_gmean) ** k) - 1),
            )
            res = eval_cell(day_arr, fl, k, name)
            base.update(empty_res() if res is None else res)
            front_rows.append(base)

# Family F3: ask-ceiling frontier (floor fixed 0.85, cap on ask)
ceiling_pools = [
    ("all", pd.Series(True, index=disc.index)),
    ("Spread+60m+width<=1c+pos=away", SPREAD & Q60 & W & AWAY),
]
caps = [0.87, 0.89, 0.91, 0.93]
for pname, pmask in ceiling_pools:
    for cap in caps:
        name = f"CAP_{pname}|cap={cap:.2f}"
        sub = disc[pmask & (disc.ask <= cap + EPS) & (disc.ask >= 0.85 - EPS)]
        if len(sub) == 0:
            for k in ks_D:
                base = dict(
                    family="frontier_cap", filter=name, floor=0.85, k=k,
                    cell=f"{name}|floor=0.85|cap={cap:.2f}|k={k}",
                    pool_n=0, pool_hit=np.nan, pool_ask=np.nan,
                    sel_n=0, sel_hit=np.nan, sel_ask=np.nan,
                    analytic_p0=np.nan, analytic_payout=np.nan, analytic_ev=np.nan,
                    sel_p0=np.nan, sel_payout=np.nan, sel_ev=np.nan,
                )
                base.update(empty_res())
                front_rows.append(base)
            continue
        q = select_one_per_game(sub, "high_ask")
        day_arr = day_arrays(q)
        all_h = q.hit.to_numpy(float)
        all_a = q.ask.to_numpy(float)
        sel_n = len(q)
        sel_hit = float(all_h.mean())
        sel_ask = float(all_a.mean())
        sel_gmean = float(np.exp(np.log(all_a).mean()))
        for k in ks_D:
            base = dict(
                family="frontier_cap", filter=name, floor=0.85, k=k,
                cell=f"{name}|floor=0.85|cap={cap:.2f}|k={k}",
                pool_n=int(len(sub)), pool_hit=float(sub.hit.mean()),
                pool_ask=float(sub.ask.mean()),
                sel_n=int(sel_n), sel_hit=sel_hit, sel_ask=sel_ask,
                analytic_p0=float(sub.hit.mean() ** k),
                analytic_payout=float((1.0 / float(np.exp(np.log(sub.ask).mean()))) ** k),
                analytic_ev=float((sub.hit.mean() ** k) * ((1.0 / float(np.exp(np.log(sub.ask).mean()))) ** k) - 1),
                sel_p0=float(sel_hit ** k),
                sel_payout=float((1.0 / sel_gmean) ** k),
                sel_ev=float((sel_hit ** k) * ((1.0 / sel_gmean) ** k) - 1),
            )
            res = eval_cell(day_arr, 0.85, k, name)
            base.update(empty_res() if res is None else res)
            front_rows.append(base)

fdf = pd.DataFrame(front_rows)
fdf["evaluable"] = (fdf.n_tickets >= MIN_N_TICKET) & (fdf.n_dates >= MIN_DATES_TICKET)
fdf["bh_pass"] = False
fdf["bonf_pass"] = False
fdf["bh_global"] = False
fdf["bonf_global"] = False
ev_f = fdf.index[fdf.evaluable].tolist()
pv_f = fdf.loc[ev_f, "p_hit"].fillna(1.0).to_numpy(float)
bh_f = bh(pv_f, q=0.10) if len(pv_f) else np.array([], dtype=bool)
bonf_f = (pv_f <= 0.05 / max(len(pv_f), 1)) if len(pv_f) else np.array([], dtype=bool)
fdf.loc[ev_f, "bh_pass"] = bh_f
fdf.loc[ev_f, "bonf_pass"] = bonf_f
fdf["fold_ok"] = (fdf.folds_tested >= 2) & (fdf.folds_same == fdf.folds_tested)
fdf["disc_pass"] = fdf.evaluable & fdf.bh_pass & fdf.bonf_pass & fdf.fold_ok
fdf["verdict"] = np.where(fdf.disc_pass, "INCONCLUSIVE", "NOT CONFIRMED")

# global across all NEW formal evaluable variants (D3 + F3 + E3)
all_p = list(pv_f) + list(pv)
all_p = np.where(np.isnan(all_p), 1.0, all_p)
bh_g = bh(all_p, q=0.10) if len(all_p) else np.array([], dtype=bool)
bonf_g = (all_p <= 0.05 / max(len(all_p), 1)) if len(all_p) else np.array([], dtype=bool)
if len(ev_f):
    fdf.loc[ev_f, "bh_global"] = bh_g[:len(ev_f)]
    fdf.loc[ev_f, "bonf_global"] = bonf_g[:len(ev_f)]
for j, i in enumerate(ev_idx):
    leg_rows[i]["bh_global"] = bool(bh_g[len(ev_f) + j])
    leg_rows[i]["bonf_global"] = bool(bonf_g[len(ev_f) + j])

# combined BH with prior 035 evaluable p-values (R1 632 + R2 145 = 777)
prior_p = []
try:
    pl = pd.read_csv(R1_OUT / "ledger_035_frontier.csv")
    if "evaluable" in pl.columns:
        pe = pl[pl.evaluable == True]  # noqa: E712
        for _, r in pe.iterrows():
            if r["family"] == "leg_filter_C":
                p = r.get("p_ask_t", np.nan)
            else:
                p = r.get("p_hit", np.nan)
            if pd.notna(p):
                prior_p.append(float(p))
except Exception as e:  # noqa: BLE001
    print("prior R1 ledger read note:", e, flush=True)
try:
    pl2 = pd.read_csv(R2_OUT / "ledger_035_R2_frontier.csv")
    pe2 = pl2[pl2.evaluable == True]  # noqa: E712
    for _, r in pe2.iterrows():
        p = r.get("p_hit", np.nan)
        if pd.notna(p):
            prior_p.append(float(p))
    pl2l = pd.read_csv(R2_OUT / "ledger_035_R2_leg.csv")
    pe2l = pl2l[pl2l.evaluable == True]  # noqa: E712
    for _, r in pe2l.iterrows():
        p = r.get("p_ask_game", np.nan)
        if pd.notna(p):
            prior_p.append(float(p))
except Exception as e:  # noqa: BLE001
    print("prior R2 ledger read note:", e, flush=True)
prior_p = np.array(prior_p, dtype=float)
print("prior 035 evaluable p count:", len(prior_p), flush=True)
comb_p = np.concatenate([prior_p, all_p]) if len(prior_p) else all_p
bh_comb = bh(comb_p, q=0.10) if len(comb_p) else np.array([], dtype=bool)
bonf_comb = (comb_p <= 0.05 / max(len(comb_p), 1)) if len(comb_p) else np.array([], dtype=bool)
if len(ev_f):
    fdf.loc[ev_f, "bh_comb_prior035"] = bh_comb[len(prior_p):len(prior_p) + len(ev_f)]
    fdf.loc[ev_f, "bonf_comb_prior035"] = bonf_comb[len(prior_p):len(prior_p) + len(ev_f)]
else:
    fdf["bh_comb_prior035"] = False
    fdf["bonf_comb_prior035"] = False
for j, i in enumerate(ev_idx):
    pos = len(prior_p) + len(ev_f) + j
    leg_rows[i]["bh_comb_prior035"] = bool(bh_comb[pos]) if pos < len(bh_comb) else False
    leg_rows[i]["bonf_comb_prior035"] = bool(bonf_comb[pos]) if pos < len(bonf_comb) else False
for r in leg_rows:
    r["disc_pass"] = bool(r["evaluable"] and r["bh_pass"] and r["bonf_pass"] and r["fold_ok"])
    r["verdict"] = "INCONCLUSIVE" if r["disc_pass"] else "NOT CONFIRMED"

# ----------------------------------------------------------------------------
# RED-TEAM controls
# ----------------------------------------------------------------------------
print("Red-team controls...", flush=True)
rt_rows = []


def redteam_frontier(label, mask, floor, k, selection, seed_name=None, max_draws=MAX_DRAWS, min_games=0, kind="redteam_frontier"):
    sub = disc[mask]
    pool = sub[sub.ask >= floor - EPS]
    if len(pool) == 0:
        return
    if selection == "random":
        q = select_one_per_game(pool, "random", rng_seed=stable_seed(f"{label}|{seed_name}"))
    else:
        q = select_one_per_game(pool, selection)
    da = day_arrays(q)
    fprefix = label.split("|")[0] + (f"|mg{min_games}" if min_games else "")
    res = eval_cell(da, floor, k, fprefix, max_draws=max_draws, draw_seed_name=seed_name, min_games=min_games)
    row = dict(
        kind=kind, label=label, selection=selection,
        seed=seed_name or "", floor=floor, k=k, max_draws=max_draws,
        min_games=min_games,
        pool_n=int(len(pool)), sel_n=int(len(q)),
        sel_hit=float(q.hit.mean()) if len(q) else np.nan,
        sel_ask=float(q.ask.mean()) if len(q) else np.nan,
        sel_width=float(q.width.mean()) if len(q) else np.nan,
    )
    row.update(empty_res() if res is None else res)
    rt_rows.append(row)


def redteam_drop_slates(label, mask, floor, k):
    sub = disc[mask]
    pool = sub[sub.ask >= floor - EPS]
    if len(pool) == 0:
        return
    q = select_one_per_game(pool, "high_ask")
    da = day_arrays(q)
    fprefix = label.split("|")[0]
    rows = []
    for date in sorted(da):
        h, a = da[date]
        G = len(h)
        if G < k:
            continue
        rng = np.random.default_rng(stable_seed(f"{fprefix}|{floor:.3f}|{k}|{date}") % (2**31 - 1))
        comb = math.comb(G, k)
        if comb <= MAX_DRAWS:
            idx = np.array(list(itertools.combinations(range(G), k)), dtype=np.int64)
        else:
            idx = rng.random((MAX_DRAWS, G)).argpartition(k - 1, axis=1)[:, :k]
        hh, aa = h[idx], a[idx]
        all_hit = hh.min(axis=1).astype(float)
        payout = np.prod(1.0 / aa, axis=1)
        implied = np.prod(aa, axis=1)
        rows.append(dict(date=date, n=len(idx), hit=float(all_hit.sum()), imp=float(implied.sum()),
                         ev=float((all_hit * payout).sum() - len(idx))))
    if not rows:
        return
    agg = pd.DataFrame(rows).sort_values("n", ascending=False)
    for drop in (1, 2, 3):
        keep = agg.iloc[drop:]
        if len(keep) < 3:
            continue
        nt = keep.n.sum()
        p0 = keep.hit.sum() / nt
        imp = keep.imp.sum() / nt
        rt_rows.append(dict(
            kind="redteam_slate_drop", label=label, selection="high_ask_drop_top_slates",
            seed=f"drop{drop}", floor=floor, k=k, max_draws=MAX_DRAWS, min_games=0,
            pool_n=int(len(pool)), sel_n=int(len(q)), sel_hit=np.nan, sel_ask=np.nan,
            sel_width=np.nan, n_tickets=int(nt), n_dates=int(len(keep)),
            p_zero=float(p0), implied=float(imp), edge_hit=float(p0 - imp),
            roi=float(keep.ev.sum() / nt), payout_median=np.nan, payout_mean=np.nan,
            p_hit=np.nan, p_roi=np.nan, p_hit_boot=np.nan,
            frac_dates_pos=float((keep.hit.values - keep.imp.values > 0).mean()),
            median_date_edge=float(np.median((keep.hit.values - keep.imp.values) / keep.n.values)),
            lodo_min_edge=np.nan, lodo_min_roi=np.nan, folds_same=0, folds_tested=0,
            f1_n=0, f1_dates=0, f1_edge=np.nan, f1_roi=np.nan,
            f2_n=0, f2_dates=0, f2_edge=np.nan, f2_roi=np.nan,
            f3_n=0, f3_dates=0, f3_edge=np.nan, f3_roi=np.nan,
        ))


# --- Red-team R2 top discovery shapes ---
R2SHAPE = SPREAD & Q60 & W & TG_NOT510
ALT15SHAPE = SPREAD & ALT15 & Q60 & W
MAINSHAPE = NONTOTAL & Q60 & W & MAIN
rt_masks_rt = {
    "RESID_R2shape_notKEEP": R2SHAPE & ~KEEP,
    "RESID_R2shape_notKEEPaway": R2SHAPE & ~(KEEP & AWAY),
    "R2shape_posaway": R2SHAPE & AWAY,
    "R2shape_poshome": R2SHAPE & HOME,
    "R2shape_ask<=0.93": R2SHAPE & (disc.ask <= 0.93 + EPS),
}
rt_shapes = [
    ("Spread+60m+width<=1c+tickers_not5_10|floor=0.85|k=10", "R2SHAPE", 0.85, 10, R2SHAPE),
    ("Spread+alt_dist<=15+60m+width<=1c|floor=0.85|k=8", "ALT15SHAPE", 0.85, 8, ALT15SHAPE),
    ("non-Total+60m+width<=1c+main_line|floor=0.90|k=14", "MAINSHAPE", 0.90, 14, MAINSHAPE),
]
for label, mname, fl, k, mask in rt_shapes:
    redteam_frontier(label, mask, fl, k, "high_ask")
    for sel in ("low_ask", "narrow_width", "high_mid", "single_leg_only"):
        redteam_frontier(label, mask, fl, k, sel)
    for s in (1, 2, 3):
        redteam_frontier(label, mask, fl, k, "random", seed_name=f"rnd{s}")
    redteam_drop_slates(label, mask, fl, k)

# primary R2 shape deeper diagnostics
prim_label = "Spread+60m+width<=1c+tickers_not5_10|floor=0.85|k=10"
redteam_frontier(prim_label, R2SHAPE, 0.85, 10, "high_ask", seed_name="draws300_a", max_draws=300)
redteam_frontier(prim_label, R2SHAPE, 0.85, 10, "high_ask", seed_name="draws300_b", max_draws=300)
for mg in (12, 14):
    redteam_frontier(prim_label, R2SHAPE, 0.85, 10, "high_ask", seed_name=f"min_games{mg}", min_games=mg)
for key, mask in rt_masks_rt.items():
    label = f"RESID_{key}|floor=0.85|k=10"
    redteam_frontier(label, mask, 0.85, 10, "high_ask", kind="redteam_resid")

# --- Red-team per-leg prior and new candidates ---
rt_leg_masks = [
    ("RT_leg: KEEP+pos=away [reproduce R2]", KEEP & AWAY),
    ("RT_leg: KEEP+pos=home [reproduce R2]", KEEP & HOME),
    ("RT_leg: KEEP [reproduce R2]", KEEP),
    ("RT_leg: KEEP+tickers_not5_10 [reproduce R2]", KEEP & TG_NOT510),
    ("RT_leg: Spread+line<=7+60m+width<=1c [reproduce R2]", SPREAD & LINE7 & Q60 & W),
    ("RT_leg: KEEP+pos=away not tickers5_10 [reproduce new]", KEEP & AWAY & TG_NOT510),
    ("RT_leg: Spread+60m+width<=1c+pos=away [reproduce new]", SPREAD & Q60 & W & AWAY),
    ("RT_leg: Spread+60m+width<=1c+pos=home [reproduce new]", SPREAD & Q60 & W & HOME),
    ("RT_new: Spread+60m+width<=1c+pos=away drop top3 date-mean-min", SPREAD & Q60 & W & AWAY),
    ("RT_new: Spread+60m+width<=1c+pos=away ask<=0.90", SPREAD & Q60 & W & AWAY & (disc.ask <= 0.90 + EPS)),
    ("RT_new: Spread+60m+width<=1c+pos=away ask>0.90", SPREAD & Q60 & W & AWAY & (disc.ask > 0.90 + EPS)),
    ("RT_new: Spread+60m+width<=1c+pos=away width<=1c & quote30", SPREAD & Q30 & W & AWAY),
]
for name, mask in rt_leg_masks:
    st = leg_stats(disc[mask], name, family="redteam_leg")
    st = {k: (v.item() if hasattr(v, "item") else v) for k, v in st.items()}
    st["kind"] = "redteam_leg"
    st["rule_label"] = name
    rt_rows.append(st)

# nested contrasts (cluster-robust OLS): away vs home edge inside pools
contrast_rows = []
for pool_name, pmask in [
    ("KEEP", KEEP),
    ("Spread+60m+width<=1c", SPREAD & Q60 & W),
    ("Spread+line<=7+60m+width<=1c", SPREAD & LINE7 & Q60 & W),
    ("non-Total+60m+width<=1c", NONTOTAL & Q60 & W),
]:
    d = disc[pmask & (AWAY | HOME)].copy()
    d["edge"] = d.hit.astype(float) - d.ask.astype(float)
    d["is_away"] = d.pos.eq("away").astype(float)
    game_cl = (d.date.astype(str) + "|" + d.game.astype(str)).to_numpy()
    date_cl = d.date.astype(str).to_numpy()
    g = cluster_ols_diff(d.edge.to_numpy(), d.is_away.to_numpy(), game_cl)
    dt = cluster_ols_diff(d.edge.to_numpy(), d.is_away.to_numpy(), date_cl)
    contrast_rows.append(dict(
        kind="redteam_contrast", pool=pool_name,
        n_away=int((d.is_away == 1).sum()), n_home=int((d.is_away == 0).sum()),
        edge_away=float(d.loc[d.is_away == 1, "edge"].mean()),
        edge_home=float(d.loc[d.is_away == 0, "edge"].mean()),
        diff_proxy=float(d.loc[d.is_away == 1, "edge"].mean() - d.loc[d.is_away == 0, "edge"].mean()),
        diff_game=float(g["diff"]), se_game=float(g["se"]), p_game=float(g["p"]),
        diff_date=float(dt["diff"]), se_date=float(dt["se"]), p_date=float(dt["p"]),
        n_games=int(g["clusters"]), n_dates=int(dt["clusters"]),
    ))

# concentration diagnostics for key per-leg candidates
conc_rows = []
for cname, cmask in [
    ("KEEP+pos=away", KEEP & AWAY),
    ("Spread+60m+width<=1c+pos=away", SPREAD & Q60 & W & AWAY),
    ("KEEP", KEEP),
]:
    d = disc[cmask]
    if len(d) == 0:
        continue
    game_counts = d.groupby(["date", "game"]).size().sort_values(ascending=False)
    date_counts = d.groupby("date").size().sort_values(ascending=False)
    team_counts = d.team_tok.value_counts()
    # drop best dates by edge and best games by edge
    de = d.groupby("date").apply(lambda x: x.hit.mean() - x.ask.mean(), include_groups=False).sort_values(ascending=False)
    ge = d.groupby(["date", "game"]).apply(lambda x: x.hit.mean() - x.ask.mean(), include_groups=False).sort_values(ascending=False)
    top_dates = list(de.index[:3])
    top_games = set(ge.index[:5])
    keep_d = d[~d.date.isin(top_dates)]
    keep_g = d[~pd.Series(list(zip(d.date, d.game))).map(lambda x: x in top_games).to_numpy()]
    conc_rows.append(dict(
        kind="redteam_concentration", candidate=cname, n=int(len(d)),
        dates=int(d.date.nunique()), games=int(d.game.nunique()),
        top_date_share=float(date_counts.iloc[0] / len(d)),
        top3_date_share=float(date_counts.iloc[:3].sum() / len(d)),
        top_game_share=float(game_counts.iloc[0] / len(d)),
        top5_game_share=float(game_counts.iloc[:5].sum() / len(d)),
        top_team_share=float(team_counts.iloc[0] / len(d)),
        n_teams=int(len(team_counts)),
        drop_top3_dates_edge=float(keep_d.hit.mean() - keep_d.ask.mean()) if len(keep_d) else float("nan"),
        drop_top5_games_edge=float(keep_g.hit.mean() - keep_g.ask.mean()) if len(keep_g) else float("nan"),
    ))

rt_df = pd.DataFrame(rt_rows)
contrast_df = pd.DataFrame(contrast_rows)
conc_df = pd.DataFrame(conc_rows)

# ----------------------------------------------------------------------------
# best new shapes, frozen rule, holdout scoring
# ----------------------------------------------------------------------------
def best_at_payout(family_df, threshold, min_n=MIN_N_TICKET, min_dates=MIN_DATES_TICKET):
    q = family_df[(family_df.n_tickets >= min_n) & (family_df.n_dates >= min_dates) &
                  (family_df.payout_median >= threshold)]
    if q.empty:
        return None
    q = q.sort_values(["p_zero", "payout_median"], ascending=[False, False])
    return {k: clean(v) for k, v in q.iloc[0].to_dict().items()}


best_new = {str(th): best_at_payout(fdf, th) for th in (1.5, 2.0, 3.0)}
frozen_new = best_new.get("2.0")
if frozen_new is None:
    q = fdf[(fdf.evaluable) & (fdf.payout_median >= 2.0)]
    frozen_new = None if q.empty else {k: clean(v) for k, v in q.sort_values("p_zero", ascending=False).iloc[0].to_dict().items()}

prior_frozen = {"filter": "Spread+60m+width<=1c+tickers_not5_10", "floor": 0.85, "k": 10, "verdict": "NOT CONFIRMED"}

holdout = dict(
    official_kalshi_rows_ge_holdout=int(holdout_kalshi),
    official_kalshi_max_date=str(n.date.max()),
    supplemental_note="real_ticket_legs_export.csv; UTC->America/New_York ET slate_date; scoring only",
)
try:
    rd = pd.read_parquet(INP / "real_distinct_legs.parquet")
    rd_c = rd[rd.sport.astype(str).str.lower().eq("cfb")].copy()
    rd_c["placed_date"] = rd_c.placed_date.astype(str)
    holdout["official_real_distinct_cfb_rows"] = int(len(rd_c))
    holdout["official_real_distinct_cfb_max_date"] = str(rd_c.placed_date.max()) if len(rd_c) else None
    holdout["official_real_distinct_cfb_holdout_rows"] = int(rd_c.is_holdout.sum()) if "is_holdout" in rd_c else 0
    holdout["official_real_distinct_cfb_rows_ge_holdout"] = int((rd_c.placed_date >= HOLDOUT_START).sum())
except Exception as e:  # noqa: BLE001
    holdout["real_distinct_error"] = str(e)

try:
    sdf = pd.read_csv(SUPP)
    sc = sdf[sdf.sport.astype(str).str.lower().eq("ncaaf")].copy()
    sc["t"] = pd.to_datetime(sc.time_placed_utc, utc=True, errors="coerce")
    sc["slate_et"] = sc.t.dt.tz_convert("America/New_York").dt.date.astype(str)
    h = sc[sc.slate_et >= HOLDOUT_START].copy()
    settled = h[h.leg_result.isin(["hit", "miss"])].copy()
    holdout["supplemental_rows_et_ge_holdout"] = int(len(h))
    holdout["supplemental_settled_rows"] = int(len(settled))
    holdout["supplemental_settled_dates"] = sorted(settled.slate_et.dropna().unique().tolist())
    holdout["supplemental_settled_hit"] = float((settled.leg_result == "hit").mean()) if len(settled) else None
    holdout["supplemental_settled_mean_fill_price"] = float(pd.to_numeric(settled.fill_price, errors="coerce").mean()) if len(settled) else None
    holdout["supplemental_settled_n_games"] = int(settled.game_or_event.nunique()) if len(settled) else 0
    holdout["supplemental_all_dates"] = sorted(h.slate_et.dropna().unique().tolist())
    holdout["supplemental_unfinalized_rows"] = int((~h.leg_result.isin(["hit", "miss"])).sum())
    max_games_one_date = int(settled.groupby("slate_et").game_or_event.nunique().max()) if len(settled) else 0
    holdout["holdout_max_distinct_games_per_slate"] = max_games_one_date

    def score_frozen(fr):
        if not fr:
            return None
        k = int(fr.get("k", 1) or 1)
        out = dict(rule=fr.get("cell", fr.get("filter", "")), k=k)
        out["holdout_ticket_n"] = int(len(settled)) if k <= 1 and len(settled) else 0
        if k <= 1 and len(settled):
            out["holdout_ticket_p_zero"] = float((settled.leg_result == "hit").mean())
            out["holdout_ticket_mean_price"] = float(pd.to_numeric(settled.fill_price, errors="coerce").mean())
            out["verdict"] = "INCONCLUSIVE"
            out["note"] = "one settled slate game; ceil per-leg rule has fields absent in export"
        else:
            out["holdout_ticket_p_zero"] = None
            out["holdout_ticket_mean_price"] = None
            out["verdict"] = "NOT CONFIRMED"
            out["note"] = (f"k={k} distinct-game tickets require >= {k} settled games on one slate; "
                           f"settled holdout has {max_games_one_date} game; plus width/quote fields absent")
        return out

    holdout["frozen_new_rule_score"] = score_frozen(frozen_new)
    holdout["prior_frozen_rule_score"] = score_frozen(prior_frozen)
except Exception as e:  # noqa: BLE001
    holdout["supplemental_error"] = str(e)

# ----------------------------------------------------------------------------
# write artifacts + summary
# ----------------------------------------------------------------------------
fdf_out = fdf.copy()
fdf_out.to_csv(OUT / "frontier_new_035_R3.csv", index=False)
leg_df = pd.DataFrame(leg_rows)
leg_df.to_csv(OUT / "per_leg_new_035_R3.csv", index=False)
rt_df.to_csv(OUT / "redteam_035_R3.csv", index=False)
contrast_df.to_csv(OUT / "contrasts_035_R3.csv", index=False)
conc_df.to_csv(OUT / "concentration_035_R3.csv", index=False)
fdf_out.to_csv(OUT / "ledger_035_R3_frontier.csv", index=False)
leg_df.to_csv(OUT / "ledger_035_R3_leg.csv", index=False)

summary = {
    "study": "GB200-035-R3 C_frontier NCAAF (refill pass 3)",
    "research_only": True,
    "created_pt": pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"),
    "universe": {
        "n": int(len(disc)), "dates": int(disc.date.nunique()), "games": int(disc.game.nunique()),
        "date_min": str(disc.date.min()), "date_max": str(disc.date.max()),
        "ask_min": float(disc.ask.min()), "ask_max": float(disc.ask.max()),
        "hit": float(disc.hit.mean()), "ask": float(disc.ask.mean()), "mid": float(disc.mid.mean()),
        "edge_vs_ask": float(disc.hit.mean() - disc.ask.mean()),
        "edge_vs_mid": float(disc.hit.mean() - disc.mid.mean()),
        "holdout_rows_ge_holdout": int(holdout_kalshi),
        "pos_matched_game_team": n_pos_matched, "pos_total_game_team": n_pos_total,
        "pos_other": n_pos_other, "pos_both_start_end": both,
        "games_per_slate": {
            "mean": float(disc.groupby("date").game.nunique().mean()),
            "median": float(disc.groupby("date").game.nunique().median()),
            "max": int(disc.groupby("date").game.nunique().max()),
        },
    },
    "variant_counts": {
        "new_filters_D3": int(len(new_filters)),
        "ceiling_filters_F3": int(len(ceiling_pools) * len(caps)),
        "new_leg_rules_E3": int(len(leg_single_new)),
        "new_frontier_cells_generated": int(len(fdf_out)),
        "new_frontier_cells_evaluable": int(len(ev_f)),
        "new_per_leg_variants_generated": int(len(leg_rows)),
        "new_per_leg_variants_evaluable": int(len(ev_idx)),
        "new_formal_total_generated": int(len(fdf_out) + len(leg_rows)),
        "new_formal_total_evaluable": int(len(all_p)),
        "redteam_controls": int(len(rt_df)),
        "redteam_contrasts": int(len(contrast_df)),
        "redteam_concentration": int(len(conc_df)),
        "prior_035_formal_variants": 803 + 455,
        "prior_035_evaluable_global_m": int(len(prior_p)),
        "combined_prior035_plus_new_evaluable_m": int(len(comb_p)),
    },
    "multiplicity": {
        "bh_q": 0.10, "bonferroni_alpha": 0.05,
        "primary_per_leg_p": "game-cluster (date|game) one-sided t",
        "primary_ticket_p": "date-cluster one-sided t",
        "frontier_new_evaluable": int(len(ev_f)),
        "frontier_new_bh_pass": int(sum(1 for x in fdf_out.loc[ev_f, "bh_pass"] if x)),
        "frontier_new_bonf_pass": int(sum(1 for x in fdf_out.loc[ev_f, "bonf_pass"] if x)),
        "frontier_new_fold_ok": int(sum(1 for x in fdf_out.loc[ev_f, "fold_ok"] if x)),
        "frontier_new_disc_pass": int(fdf_out.disc_pass.sum()),
        "per_leg_new_evaluable": int(len(ev_idx)),
        "per_leg_new_bh_pass": int(sum(1 for i in ev_idx if leg_rows[i]["bh_pass"])),
        "per_leg_new_bonf_pass": int(sum(1 for i in ev_idx if leg_rows[i]["bonf_pass"])),
        "per_leg_new_disc_pass": int(sum(1 for r in leg_rows if r["disc_pass"])),
        "global_new_bh_pass": int(bh_g.sum()) if len(bh_g) else 0,
        "global_new_bonf_pass": int(bonf_g.sum()) if len(bonf_g) else 0,
        "combined_prior035_bh_pass": int(bh_comb.sum()) if len(bh_comb) else 0,
        "combined_prior035_bonf_pass": int(bonf_comb.sum()) if len(bonf_comb) else 0,
        "prior035_bh_pass_in_combined": int(sum(1 for x in bh_comb[:len(prior_p)] if x)) if len(prior_p) else 0,
        "prior035_bonf_pass_in_combined": int(sum(1 for x in bonf_comb[:len(prior_p)] if x)) if len(prior_p) else 0,
    },
    "best_new_at_payout": best_new,
    "frozen_new_rule": frozen_new,
    "prior_frozen_rule": prior_frozen,
    "holdout": holdout,
    "top_new_frontier_cells": [],
    "top_new_per_leg": [],
    "redteam_summary": {},
    "redteam_contrasts": [],
    "redteam_concentration": [],
    "frontier_map_top_by_payout": {},
}

q = fdf_out[(fdf_out.n_tickets >= MIN_N_TICKET) & (fdf_out.n_dates >= MIN_DATES_TICKET)].sort_values("p_hit")
for _, r in q.head(20).iterrows():
    summary["top_new_frontier_cells"].append({
        "cell": r.cell, "filter": r.filter, "floor": float(r.floor), "k": int(r.k),
        "family": r.family,
        "n_tickets": int(r.n_tickets), "n_dates": int(r.n_dates),
        "p_zero": float(r.p_zero), "implied": float(r.implied), "edge_hit": float(r.edge_hit),
        "roi": float(r.roi), "payout_median": float(r.payout_median),
        "p_hit": clean(r.p_hit), "frac_dates_pos": clean(r.frac_dates_pos),
        "lodo_min_edge": clean(r.lodo_min_edge),
        "folds": f"{int(r.folds_same)}/{int(r.folds_tested)}",
        "bh_pass": bool(r.bh_pass), "bonf_pass": bool(r.bonf_pass),
        "bh_global": bool(r.bh_global), "bonf_global": bool(r.bonf_global),
        "bh_comb_prior035": bool(r.bh_comb_prior035), "bonf_comb_prior035": bool(r.bonf_comb_prior035),
        "disc_pass": bool(r.disc_pass), "verdict": r.verdict,
    })
q2 = fdf_out[(fdf_out.n_tickets >= MIN_N_TICKET) & (fdf_out.n_dates >= MIN_DATES_TICKET) &
             (fdf_out.payout_median >= 2.0)].sort_values("p_zero", ascending=False)
for _, r in q2.head(20).iterrows():
    summary["frontier_map_top_by_payout"].setdefault("payout_ge_2", []).append({
        "cell": r.cell, "n_tickets": int(r.n_tickets), "n_dates": int(r.n_dates),
        "p_zero": float(r.p_zero), "implied": float(r.implied),
        "edge_hit": float(r.edge_hit), "payout_median": float(r.payout_median),
        "roi": float(r.roi), "p_hit": clean(r.p_hit),
        "folds": f"{int(r.folds_same)}/{int(r.folds_tested)}",
        "disc_pass": bool(r.disc_pass), "verdict": r.verdict,
    })
lq = leg_df.sort_values("p_ask_game") if "p_ask_game" in leg_df.columns else leg_df
for _, r in lq.head(20).iterrows():
    summary["top_new_per_leg"].append({
        "rule": r.rule, "n": int(r.n), "dates": int(r.dates), "games": int(r.games),
        "hit": float(r.hit), "ask": float(r.ask), "mid": float(r.mid),
        "edge_ask": float(r.edge_ask), "edge_mid": float(r.edge_mid),
        "p_ask_date": clean(r.p_ask_t), "p_ask_game": clean(r.p_ask_game),
        "lodo_min_edge": clean(r.lodo_min_edge), "logo_min_edge": clean(r.logo_min_edge),
        "folds": f"{int(r.folds_same)}/{int(r.folds_tested)}",
        "bh_pass": bool(r.bh_pass), "bonf_pass": bool(r.bonf_pass),
        "bh_global": bool(r.bh_global), "bonf_global": bool(r.bonf_global),
        "bh_comb_prior035": bool(r.bh_comb_prior035),
        "bonf_comb_prior035": bool(r.bonf_comb_prior035),
        "evaluable": bool(r.evaluable), "disc_pass": bool(r.disc_pass), "verdict": r.verdict,
    })
if len(rt_df):
    qrt = rt_df[rt_df.kind.isin(["redteam_frontier", "redteam_slate_drop", "redteam_resid"])].copy()
    for _, r in qrt.iterrows():
        summary["redteam_summary"].setdefault(str(r.label), []).append({
            "kind": r.kind, "selection": r.selection, "seed": r.seed,
            "min_games": int(r.min_games) if "min_games" in r and pd.notna(r.min_games) else 0,
            "n_tickets": int(r.n_tickets) if pd.notna(r.n_tickets) else 0,
            "n_dates": int(r.n_dates) if pd.notna(r.n_dates) else 0,
            "p_zero": clean(r.p_zero), "implied": clean(r.implied),
            "edge_hit": clean(r.edge_hit), "roi": clean(r.roi),
            "payout_median": clean(r.payout_median),
            "sel_hit": clean(r.sel_hit), "sel_ask": clean(r.sel_ask),
            "p_hit": clean(r.p_hit),
            "folds": f"{int(r.folds_same) if pd.notna(r.folds_same) else 0}/{int(r.folds_tested) if pd.notna(r.folds_tested) else 0}",
        })
summary["redteam_leg"] = []
for _, r in rt_df[rt_df.kind.eq("redteam_leg")].iterrows():
    summary["redteam_leg"].append({
        "rule": r.get("rule"), "n": int(r.n), "dates": int(r.dates), "games": int(r.games),
        "hit": float(r.hit), "ask": float(r.ask),
        "edge_ask": float(r.edge_ask), "edge_mid": float(r.edge_mid),
        "p_ask_date": clean(r.get("p_ask_t")), "p_ask_game": clean(r.get("p_ask_game")),
        "lodo_min_edge": clean(r.get("lodo_min_edge")), "logo_min_edge": clean(r.get("logo_min_edge")),
        "folds": f"{int(r.folds_same)}/{int(r.folds_tested)}",
    })
for _, r in contrast_df.iterrows():
    summary["redteam_contrasts"].append({k: clean(v) for k, v in r.to_dict().items()})
for _, r in conc_df.iterrows():
    summary["redteam_concentration"].append({k: clean(v) for k, v in r.to_dict().items()})

(OUT / "summary_035_R3.json").write_text(json.dumps(summary, indent=2, default=str))
(OUT / "holdout_score_035_R3.json").write_text(json.dumps(holdout, indent=2, default=str))
print("done.", flush=True)
print("new formal:", summary["variant_counts"]["new_formal_total_generated"],
      "evaluable:", summary["variant_counts"]["new_formal_total_evaluable"],
      "redteam:", summary["variant_counts"]["redteam_controls"], flush=True)
print("multiplicity:", json.dumps(summary["multiplicity"]), flush=True)
for th in ("1.5", "2.0", "3.0"):
    b = best_new.get(th)
    print(f"best_new payout>={th}:", None if b is None else
          f"{b['cell']} n={b['n_tickets']} dates={b['n_dates']} p0={b['p_zero']:.3f} pay={b['payout_median']:.2f} edge={b['edge_hit']:+.3f} p={b['p_hit']} folds={b['folds_same']}/{b['folds_tested']} bh={b['bh_pass']} bonf={b['bonf_pass']} disc={b['disc_pass']}", flush=True)
print("top per-leg by p_game:", flush=True)
for r in summary["top_new_per_leg"][:10]:
    print(f"  {r['rule'][:58]:58s} n={r['n']:4d} g={r['games']:3d} hit={r['hit']:.4f} ask={r['ask']:.4f} edge={r['edge_ask']:+.4f} p={r['p_ask_game']:.2e} folds={r['folds']} bh={r['bh_pass']} bonf={r['bonf_pass']} disc={r['disc_pass']}", flush=True)
print("holdout:", json.dumps(holdout)[:800], flush=True)
print("redteam shapes:", flush=True)
for lbl, rows in summary["redteam_summary"].items():
    print(" ", lbl, flush=True)
    for r in rows:
        if r["selection"] in ("high_ask", "low_ask", "narrow_width", "high_mid", "single_leg_only", "random"):
            print(f"    {r['selection']:16s} {str(r['seed']):10s} n={r['n_tickets']:4d} p0={r['p_zero']} edge={r['edge_hit']} sel_hit={r['sel_hit']} sel_ask={r['sel_ask']}", flush=True)
print("contrasts:", flush=True)
for r in summary["redteam_contrasts"]:
    print(f"  {r['pool']:32s} away={r['n_away']:4d} home={r['n_home']:4d} edge_away={r['edge_away']} edge_home={r['edge_home']} diff={r['diff_game']} p_game={r['p_game']} p_date={r['p_date']}", flush=True)
print("concentration:", flush=True)
for r in summary["redteam_concentration"]:
    print(" ", json.dumps(r), flush=True)
