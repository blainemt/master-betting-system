#!/usr/bin/env python3
"""
Exp 324: NFL Outdoor High-Wind (>=15 mph) & Freezing-Cold (<=32F) Right-Tail Truncation,
Variance Compression & Dome-Visitor Asymmetry: Multi-Season Walk-Forward OOS (1999-2026)
& Real Kalshi KXNFLTOTAL / KXNFLSPREAD Calibration.

Preregistered spec: research/strategy_lab/exp324_spec.md
SHA-256: 047096fe5d29d9bcb943d4ee95210ce3d923c7b13799aef46fe3fd316d92381f
Paper-only, read-only on all data sources.
"""
import csv
import json
import math
import sqlite3
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np

ROOT = Path("/workspace/master-betting")
OUT_JSON = ROOT / "research/strategy_lab/exp324_results.json"
OUT_MD = ROOT / "research/strategy_lab/exp324_results.md"
SPEC_SHA = "047096fe5d29d9bcb943d4ee95210ce3d923c7b13799aef46fe3fd316d92381f"

SEED = 324
B_BOOT = 4000


def american_profit_per_dollar(odds_val):
    """Return net profit per $1 risked on a win given American odds."""
    if odds_val is None or math.isnan(odds_val) or odds_val == 0:
        odds_val = -110.0
    if odds_val > 0:
        return odds_val / 100.0
    return 100.0 / abs(odds_val)


def kalshi_fee(p, coeff):
    """Exact Kalshi quadratic fee rounded up to centicent (0.0001)."""
    p = min(max(p, 0.0001), 0.9999)
    return math.ceil(coeff * p * (1.0 - p) * 10000.0) / 10000.0


def load_kalshi_nfl_spreads():
    """Read real KXNFLTOTAL and KXNFLSPREAD half-spreads from data/snapshots.db (read-only)."""
    con = sqlite3.connect(f"file:{ROOT / 'data/snapshots.db'}?mode=ro", uri=True)
    res = {}
    for prefix in ("KXNFLTOTAL", "KXNFLSPREAD"):
        rows = con.execute(
            """
            SELECT yes_bid, yes_ask, no_bid, no_ask, floor_strike
            FROM kalshi_ladder_snapshot
            WHERE ticker LIKE ?
            """,
            (prefix + "%",),
        ).fetchall()
        hs_80 = []
        hs_all = []
        for yb, ya, nb, na, strike in rows:
            # Normalize cents vs dollars
            if yb is None or ya is None:
                continue
            yb, ya = float(yb), float(ya)
            if ya > 1.5:
                yb, ya = yb / 100.0, ya / 100.0
            if 0.01 <= yb <= ya <= 0.99:
                mid = 0.5 * (yb + ya)
                hs = 0.5 * (ya - yb)
                hs_all.append(hs)
                # 75-90% probability band on either YES or NO side
                if (0.75 <= mid <= 0.90) or (0.10 <= mid <= 0.25):
                    hs_80.append(hs)
        res[prefix] = {
            "n_rows": len(rows),
            "n_valid": len(hs_all),
            "n_band_75_90": len(hs_80),
            "mean_half_spread_all": float(np.mean(hs_all)) if hs_all else 0.015,
            "median_half_spread_all": float(np.median(hs_all)) if hs_all else 0.015,
            "mean_half_spread_80band": float(np.mean(hs_80)) if hs_80 else 0.015,
            "median_half_spread_80band": float(np.median(hs_80)) if hs_80 else 0.015,
        }
    con.close()
    return res


def load_nfl_games():
    games = []
    with open(ROOT / "data/raw/nfl_games.csv", newline="") as f:
        for r in csv.DictReader(f):
            if not (r["home_score"] and r["away_score"] and r["total_line"] and r["spread_line"]):
                continue
            try:
                season = int(r["season"])
                week = int(r["week"])
                hs = float(r["home_score"])
                as_ = float(r["away_score"])
                tline = float(r["total_line"])
                sline = float(r["spread_line"])
            except ValueError:
                continue
            roof = (r["roof"] or "").strip().lower()
            temp = float(r["temp"]) if r["temp"] not in ("", "NA", None) else None
            wind = float(r["wind"]) if r["wind"] not in ("", "NA", None) else None
            u_odds = float(r["under_odds"]) if r["under_odds"] not in ("", "NA", None) else None
            o_odds = float(r["over_odds"]) if r["over_odds"] not in ("", "NA", None) else None
            h_spr_odds = float(r["home_spread_odds"]) if r["home_spread_odds"] not in ("", "NA", None) else None
            a_spr_odds = float(r["away_spread_odds"]) if r["away_spread_odds"] not in ("", "NA", None) else None
            total = hs + as_
            margin = hs - as_  # home - away
            games.append({
                "game_id": r["game_id"],
                "season": season,
                "week": week,
                "cluster": f"{season}-W{week:02d}",
                "gameday": r["gameday"],
                "home": r["home_team"],
                "away": r["away_team"],
                "home_score": hs,
                "away_score": as_,
                "total": total,
                "total_line": tline,
                "total_resid": total - tline,
                "margin": margin,
                "spread_line": sline,
                "home_ats_resid": margin - sline,
                "roof": roof,
                "is_outdoor": roof in ("outdoors", "open"),
                "is_indoor": roof in ("dome", "closed"),
                "temp": temp,
                "wind": wind,
                "under_odds": u_odds,
                "over_odds": o_odds,
                "home_spread_odds": h_spr_odds,
                "away_spread_odds": a_spr_odds,
            })

    # Verify spread_line sign convention strictly
    fav_home = [g["margin"] for g in games if g["spread_line"] >= 7.0]
    dog_home = [g["margin"] for g in games if g["spread_line"] <= -7.0]
    assert np.mean(fav_home) > 5.0 and np.mean(dog_home) < -5.0, "Unexpected spread_line sign!"

    # Infer each team's home roof strictly from home games <= season (zero future leakage)
    team_season_roof = defaultdict(lambda: defaultdict(int))
    for g in games:
        team_season_roof[(g["home"], g["season"])][g["roof"]] += 1

    def is_dome_team(team, season):
        # Use same-season or most recent prior season home roof
        for s in range(season, season - 4, -1):
            counts = team_season_roof.get((team, s))
            if counts:
                top = max(counts.items(), key=lambda kv: kv[1])[0]
                return top in ("dome", "closed")
        return False

    for g in games:
        g["away_is_dome_team"] = is_dome_team(g["away"], g["season"])
        g["home_is_dome_team"] = is_dome_team(g["home"], g["season"])

    return games


def cluster_boot_mean(vals, clusters, rng, B=B_BOOT):
    """Cluster bootstrap for mean, returning point, lo95, hi95, p_two_sided."""
    vals = np.asarray(vals, dtype=float)
    n = len(vals)
    if n == 0:
        return {"n": 0, "n_clusters": 0, "point": None, "ci_lo": None, "ci_hi": None, "p": 1.0}
    by_c = defaultdict(list)
    for v, c in zip(vals, clusters):
        by_c[c].append(v)
    c_keys = sorted(by_c.keys())
    c_sums = np.array([sum(by_c[k]) for k in c_keys], dtype=float)
    c_cnts = np.array([len(by_c[k]) for k in c_keys], dtype=float)
    K = len(c_keys)
    pt = float(np.mean(vals))
    if K < 2:
        return {"n": n, "n_clusters": K, "point": pt, "ci_lo": pt, "ci_hi": pt, "p": 1.0}
    idx = rng.integers(0, K, size=(B, K))
    b_means = c_sums[idx].sum(axis=1) / c_cnts[idx].sum(axis=1)
    lo, hi = float(np.quantile(b_means, 0.025)), float(np.quantile(b_means, 0.975))
    p_le = float(np.mean(b_means <= 0.0))
    p_ge = float(np.mean(b_means >= 0.0))
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    return {"n": int(n), "n_clusters": int(K), "point": pt, "ci_lo": lo, "ci_hi": hi, "p": p_two}


def cluster_boot_sd_diff(vals_a, clust_a, vals_b, clust_b, rng, B=B_BOOT):
    """Cluster bootstrap for sd(A) - sd(B) resampling shared (season, week) clusters."""
    by_a = defaultdict(list)
    for v, c in zip(vals_a, clust_a):
        by_a[c].append(v)
    by_b = defaultdict(list)
    for v, c in zip(vals_b, clust_b):
        by_b[c].append(v)
    all_c = sorted(set(by_a.keys()) | set(by_b.keys()))
    K = len(all_c)
    a_list = [np.array(by_a[c], dtype=float) for c in all_c]
    b_list = [np.array(by_b[c], dtype=float) for c in all_c]
    pt_a = float(np.std(vals_a, ddof=1))
    pt_b = float(np.std(vals_b, ddof=1))
    pt = pt_a - pt_b
    # Precompute sum, sumsq, count per cluster for fast exact SD bootstrap
    a_n = np.array([len(x) for x in a_list], dtype=float)
    a_s = np.array([x.sum() if len(x) else 0.0 for x in a_list], dtype=float)
    a_s2 = np.array([(x * x).sum() if len(x) else 0.0 for x in a_list], dtype=float)
    b_n = np.array([len(x) for x in b_list], dtype=float)
    b_s = np.array([x.sum() if len(x) else 0.0 for x in b_list], dtype=float)
    b_s2 = np.array([(x * x).sum() if len(x) else 0.0 for x in b_list], dtype=float)

    idx = rng.integers(0, K, size=(B, K))
    an = a_n[idx].sum(axis=1)
    as_ = a_s[idx].sum(axis=1)
    as2 = a_s2[idx].sum(axis=1)
    bn = b_n[idx].sum(axis=1)
    bs_ = b_s[idx].sum(axis=1)
    bs2 = b_s2[idx].sum(axis=1)

    valid = (an > 1) & (bn > 1)
    va = np.maximum(0.0, (as2[valid] - (as_[valid] ** 2) / an[valid]) / (an[valid] - 1.0))
    vb = np.maximum(0.0, (bs2[valid] - (bs_[valid] ** 2) / bn[valid]) / (bn[valid] - 1.0))
    diffs = np.sqrt(va) - np.sqrt(vb)
    lo, hi = float(np.quantile(diffs, 0.025)), float(np.quantile(diffs, 0.975))
    p_two = min(1.0, 2.0 * min(float(np.mean(diffs <= 0.0)), float(np.mean(diffs >= 0.0))))
    return {
        "n_a": len(vals_a), "n_b": len(vals_b), "n_clusters": K,
        "sd_a": pt_a, "sd_b": pt_b, "point": pt, "ci_lo": lo, "ci_hi": hi, "p": p_two
    }


def bh_fdr(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m - 1, -1, -1):
        i = order[rank]
        val = min(prev, pvals[i] * m / (rank + 1))
        q[i] = val
        prev = val
    return q.tolist()


def holm_bonf(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    out = np.empty(m, dtype=float)
    prev = 0.0
    for rank in range(m):
        i = order[rank]
        val = max(prev, min(1.0, pvals[i] * (m - rank)))
        out[i] = val
        prev = val
    return out.tolist()


def main():
    rng = np.random.default_rng(SEED)
    kalshi_cal = load_kalshi_nfl_spreads()
    hs_80 = kalshi_cal["KXNFLTOTAL"]["mean_half_spread_80band"]
    games = load_nfl_games()

    # Expanding-window walk-forward calibration for 2016..2026
    wf_params = {}
    for s in range(2016, 2027):
        train_resids = np.array([g["total_resid"] for g in games if g["season"] < s], dtype=float)
        # Snap strikes to half-point offsets to match real Kalshi half-point strikes (no pushes)
        q80 = round(float(np.quantile(train_resids, 0.80)) * 2.0) / 2.0
        if q80 == int(q80):
            q80 += 0.5
        q85 = round(float(np.quantile(train_resids, 0.85)) * 2.0) / 2.0
        if q85 == int(q85):
            q85 += 0.5
        q20 = round(float(np.quantile(train_resids, 0.20)) * 2.0) / 2.0
        if q20 == int(q20):
            q20 -= 0.5
        # Exact training fair probability at those half-point offsets
        p_80u = float(np.mean(train_resids < q80))
        p_85u = float(np.mean(train_resids < q85))
        p_80o = float(np.mean(train_resids > q20))
        wf_params[s] = {
            "n_train": len(train_resids),
            "q80": q80, "p_80u": p_80u,
            "q85": q85, "p_85u": p_85u,
            "q20": q20, "p_80o": p_80o,
            "train_sd": float(np.std(train_resids, ddof=1)),
        }

    oos = [g for g in games if 2016 <= g["season"] <= 2026]
    pre = [g for g in games if g["season"] < 2016]

    # Attach walk-forward alt-line evaluations to each OOS game
    for g in oos:
        wp = wf_params[g["season"]]
        # 80% alt-UNDER (NO rung)
        k80u = g["total_line"] + wp["q80"]
        hit_80u = 1.0 if g["total"] < k80u else (0.0 if g["total"] > k80u else None)
        p80u = wp["p_80u"]
        ask_80u = min(0.99, p80u + hs_80)
        fee_t_80u = kalshi_fee(ask_80u, 0.07)
        fee_m_80u = kalshi_fee(p80u, 0.0175)
        g["hit_80u"] = hit_80u
        g["exc_80u"] = (hit_80u - p80u) if hit_80u is not None else None
        g["roi_t_80u"] = ((hit_80u - ask_80u - fee_t_80u) / (ask_80u + fee_t_80u)) if hit_80u is not None else None
        g["roi_m_80u"] = ((hit_80u - p80u - fee_m_80u) / (p80u + fee_m_80u)) if hit_80u is not None else None

        # 85% alt-UNDER (NO rung)
        k85u = g["total_line"] + wp["q85"]
        hit_85u = 1.0 if g["total"] < k85u else (0.0 if g["total"] > k85u else None)
        g["exc_85u"] = (hit_85u - wp["p_85u"]) if hit_85u is not None else None

        # 80% alt-OVER (YES rung)
        k80o = g["total_line"] + wp["q20"]
        hit_80o = 1.0 if g["total"] > k80o else (0.0 if g["total"] < k80o else None)
        g["exc_80o"] = (hit_80o - wp["p_80o"]) if hit_80o is not None else None

        # Main-line exact-vig UNDER ROI (push = 0.0 return)
        if g["total"] < g["total_line"]:
            g["main_under_roi"] = american_profit_per_dollar(g["under_odds"])
        elif g["total"] > g["total_line"]:
            g["main_under_roi"] = -1.0
        else:
            g["main_under_roi"] = 0.0

        # Main-line exact-vig Home ATS ROI (push = 0.0 return)
        if g["margin"] > g["spread_line"]:
            g["home_ats_roi"] = american_profit_per_dollar(g["home_spread_odds"])
        elif g["margin"] < g["spread_line"]:
            g["home_ats_roi"] = -1.0
        else:
            g["home_ats_roi"] = 0.0

    # Define subsets
    def is_hw(g): return g["is_outdoor"] and g["wind"] is not None and g["wind"] >= 15.0
    def is_ew(g): return g["is_outdoor"] and g["wind"] is not None and g["wind"] >= 18.0
    def is_fc(g): return g["is_outdoor"] and g["temp"] is not None and g["temp"] <= 32.0
    def is_wc(g): return is_hw(g) or is_fc(g)
    def is_mw(g): return g["is_outdoor"] and g["wind"] is not None and 10.0 <= g["wind"] < 15.0
    def is_calm(g): return g["is_outdoor"] and g["wind"] is not None and g["wind"] <= 5.0 and g["temp"] is not None and g["temp"] >= 55.0
    def is_dome_harsh(g):
        return (
            g["is_outdoor"]
            and g["away_is_dome_team"]
            and not g["home_is_dome_team"]
            and ((g["temp"] is not None and g["temp"] <= 35.0) or (g["wind"] is not None and g["wind"] >= 15.0))
        )

    sub_hw = [g for g in oos if is_hw(g)]
    sub_ew = [g for g in oos if is_ew(g)]
    sub_fc = [g for g in oos if is_fc(g)]
    sub_mw = [g for g in oos if is_mw(g)]
    sub_calm = [g for g in oos if is_calm(g)]
    sub_dh = [g for g in oos if is_dome_harsh(g)]
    sub_wc_2026 = [g for g in oos if g["season"] == 2026 and is_wc(g)]

    def eval_mean(subset, field):
        pairs = [(g[field], g["cluster"]) for g in subset if g[field] is not None]
        return cluster_boot_mean([x[0] for x in pairs], [x[1] for x in pairs], rng)

    cells = [
        ("C01", "HIGH_WIND (>=15 mph) total_resid (pts)", "H1: < 0", eval_mean(sub_hw, "total_resid")),
        ("C02", "HIGH_WIND exact-vig main UNDER ROI", "H1: > 0", eval_mean(sub_hw, "main_under_roi")),
        ("C03", "EXTREME_WIND (>=18 mph) total_resid (pts)", "H1: < 0", eval_mean(sub_ew, "total_resid")),
        ("C04", "EXTREME_WIND exact-vig main UNDER ROI", "H1: > 0", eval_mean(sub_ew, "main_under_roi")),
        ("C05", "FREEZING_COLD (<=32F) total_resid (pts)", "H1: < 0", eval_mean(sub_fc, "total_resid")),
        ("C06", "FREEZING_COLD exact-vig main UNDER ROI", "H1: > 0", eval_mean(sub_fc, "main_under_roi")),
        ("C07", "HIGH_WIND vs CALM SD(total_resid) diff (pts)", "H1: < 0",
         cluster_boot_sd_diff(
             [g["total_resid"] for g in sub_hw], [g["cluster"] for g in sub_hw],
             [g["total_resid"] for g in sub_calm], [g["cluster"] for g in sub_calm], rng
         )),
        ("C08", "HIGH_WIND 80%-band alt-UNDER (NO) hit-p_fair", "H1: > 0", eval_mean(sub_hw, "exc_80u")),
        ("C09", "HIGH_WIND 80%-band alt-UNDER (NO) Kalshi Taker ROI", "H1: > 0", eval_mean(sub_hw, "roi_t_80u")),
        ("C10", "HIGH_WIND 80%-band alt-UNDER (NO) Kalshi Maker ROI (mid)", "H1: > 0", eval_mean(sub_hw, "roi_m_80u")),
        ("C11", "HIGH_WIND 85%-band alt-UNDER (NO) hit-p_fair", "H1: > 0", eval_mean(sub_hw, "exc_85u")),
        ("C12", "HIGH_WIND 80%-band alt-OVER (YES) VETO hit-p_fair", "H1: < 0", eval_mean(sub_hw, "exc_80o")),
        ("C13", "EXTREME_WIND 80%-band alt-UNDER (NO) Kalshi Taker ROI", "H1: > 0", eval_mean(sub_ew, "roi_t_80u")),
        ("C14", "FREEZING_COLD 80%-band alt-UNDER (NO) hit-p_fair", "H1: > 0", eval_mean(sub_fc, "exc_80u")),
        ("C15", "DOME_VISITOR_HARSH home ATS resid (pts)", "H1: > 0", eval_mean(sub_dh, "home_ats_resid")),
        ("C16", "DOME_VISITOR_HARSH exact-vig fade-dome ATS ROI", "H1: > 0", eval_mean(sub_dh, "home_ats_roi")),
        ("C17", "MILD_WIND_CTRL (10-14 mph) total_resid (falsification)", "H0: = 0", eval_mean(sub_mw, "total_resid")),
        ("C18", "Held-out 2026 WIND_OR_COLD 80%-band alt-UNDER hit-p_fair", "H1: > 0", eval_mean(sub_wc_2026, "exc_80u")),
    ]

    pvals = [c[3]["p"] for c in cells]
    bh_qs = bh_fdr(pvals)
    holm_ps = holm_bonf(pvals)

    formal_out = []
    for (cid, desc, h1, st), bq, hp in zip(cells, bh_qs, holm_ps):
        row = {"cell": cid, "desc": desc, "h1": h1, **st, "bh_q": bq, "holm_p": hp}
        formal_out.append(row)

    # Era & season diagnostics (descriptive)
    def summarize_era(subset, label):
        resids = [g["total_resid"] for g in subset]
        return {
            "label": label,
            "n": len(subset),
            "mean_total_resid": float(np.mean(resids)) if resids else None,
            "sd_total_resid": float(np.std(resids, ddof=1)) if len(resids) > 1 else None,
            "mean_total_line": float(np.mean([g["total_line"] for g in subset])) if subset else None,
        }

    by_season_hw = {}
    for s in range(2016, 2027):
        ss = [g for g in sub_hw if g["season"] == s]
        by_season_hw[str(s)] = {
            "n": len(ss),
            "mean_resid": float(np.mean([g["total_resid"] for g in ss])) if ss else None,
            "main_under_roi": float(np.mean([g["main_under_roi"] for g in ss])) if ss else None,
            "exc_80u": float(np.mean([g["exc_80u"] for g in ss if g["exc_80u"] is not None])) if ss else None,
            "roi_t_80u": float(np.mean([g["roi_t_80u"] for g in ss if g["roi_t_80u"] is not None])) if ss else None,
        }

    # Modern 2021-2026 subset check
    hw_2126 = [g for g in sub_hw if g["season"] >= 2021]
    ew_2126 = [g for g in sub_ew if g["season"] >= 2021]
    fc_2126 = [g for g in sub_fc if g["season"] >= 2021]
    dh_2126 = [g for g in sub_dh if g["season"] >= 2021]

    modern_check = {
        "HIGH_WIND_2021_2026": {
            "n": len(hw_2126),
            "mean_resid": eval_mean(hw_2126, "total_resid"),
            "main_under_roi": eval_mean(hw_2126, "main_under_roi"),
            "exc_80u": eval_mean(hw_2126, "exc_80u"),
            "roi_t_80u": eval_mean(hw_2126, "roi_t_80u"),
            "exc_80o": eval_mean(hw_2126, "exc_80o"),
        },
        "EXTREME_WIND_2021_2026": {
            "n": len(ew_2126),
            "mean_resid": eval_mean(ew_2126, "total_resid"),
            "main_under_roi": eval_mean(ew_2126, "main_under_roi"),
            "roi_t_80u": eval_mean(ew_2126, "roi_t_80u"),
        },
        "FREEZING_COLD_2021_2026": {
            "n": len(fc_2126),
            "mean_resid": eval_mean(fc_2126, "total_resid"),
            "exc_80u": eval_mean(fc_2126, "exc_80u"),
        },
        "DOME_VISITOR_HARSH_2021_2026": {
            "n": len(dh_2126),
            "home_ats_resid": eval_mean(dh_2126, "home_ats_resid"),
            "home_ats_roi": eval_mean(dh_2126, "home_ats_roi"),
        },
    }

    pre2016_check = {
        "HIGH_WIND_1999_2015": summarize_era([g for g in pre if is_hw(g)], "HW 1999-2015"),
        "EXTREME_WIND_1999_2015": summarize_era([g for g in pre if is_ew(g)], "EW 1999-2015"),
        "FREEZING_COLD_1999_2015": summarize_era([g for g in pre if is_fc(g)], "FC 1999-2015"),
        "CALM_OUTDOOR_1999_2015": summarize_era([g for g in pre if is_calm(g)], "CALM 1999-2015"),
        "CALM_OUTDOOR_2016_2026": summarize_era(sub_calm, "CALM 2016-2026"),
        "INDOOR_2016_2026": summarize_era([g for g in oos if g["is_indoor"]], "INDOOR 2016-2026"),
    }

    out = {
        "exp": 324,
        "spec_sha256": SPEC_SHA,
        "generated_at": datetime.now().isoformat(),
        "total_games": len(games),
        "oos_games_2016_2026": len(oos),
        "kalshi_spread_calibration": kalshi_cal,
        "wf_params_sample": {"2016": wf_params[2016], "2021": wf_params[2021], "2026": wf_params[2026]},
        "formal_cells": formal_out,
        "by_season_high_wind": by_season_hw,
        "modern_2021_2026": modern_check,
        "era_controls": pre2016_check,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2))

    # Print compact summary table
    print("=== KALSHI SPREAD CALIBRATION ===")
    for k, v in kalshi_cal.items():
        print(f"  {k}: rows={v['n_rows']}, band75_90={v['n_band_75_90']}, mean_hs_80={v['mean_half_spread_80band']:.4f}, med_hs_80={v['median_half_spread_80band']:.4f}")
    print("\n=== 18 FORMAL CELLS (2016-2026 OOS, B=4000 week-clustered) ===")
    for r in formal_out:
        n_disp = r.get("n", f"{r.get('n_a')}/{r.get('n_b')}")
        pt = r["point"]
        lo, hi = r["ci_lo"], r["ci_hi"]
        if pt is None:
            print(f"  {r['cell']} | n={str(n_disp):>7} | pt=   N/A [    N/A,     N/A] | p={r['p']:.4f} | BHq={r['bh_q']:.4f} | Holm={r['holm_p']:.4f} | {r['desc']}")
        else:
            print(f"  {r['cell']} | n={str(n_disp):>7} | pt={pt:+.4f} [{lo:+.4f}, {hi:+.4f}] | p={r['p']:.4f} | BHq={r['bh_q']:.4f} | Holm={r['holm_p']:.4f} | {r['desc']}")
    print("\n=== MODERN 2021-2026 DIAGNOSTICS ===")
    for k, v in modern_check.items():
        print(f"  {k} (n={v['n']}):")
        for mk, mv in v.items():
            if mk == "n": continue
            print(f"    {mk}: pt={mv['point']:+.4f} [{mv['ci_lo']:+.4f}, {mv['ci_hi']:+.4f}] p={mv['p']:.4f}")
    print("\n=== PRE-2016 & CONTROLS ===")
    for k, v in pre2016_check.items():
        print(f"  {k}: n={v['n']}, mean_resid={v['mean_total_resid']:+.3f}, sd={v['sd_total_resid']:.3f}, mean_line={v['mean_total_line']:.2f}")
    print("\n=== HIGH_WIND BY SEASON (2016-2026) ===")
    for s, v in by_season_hw.items():
        if v["n"] == 0:
            print(f"  {s}: n= 0 (missing weather data)")
        else:
            print(f"  {s}: n={v['n']:2d}, resid={v['mean_resid']:+.2f}, mainU_roi={v['main_under_roi']:+.3f}, exc80u={v['exc_80u']:+.3f}, taker80u={v['roi_t_80u']:+.3f}")


if __name__ == "__main__":
    main()
