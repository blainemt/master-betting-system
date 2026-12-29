#!/usr/bin/env python3
"""
Exp 325: NFL Key-Number Dead-Zone & Alt-Spread Ladder Discontinuity (KXNFLSPREAD)
Walk-Forward OOS (2016-2025) & Real Kalshi Settled-Ask Audit (Dec 2026).

Preregistered spec: research/strategy_lab/exp325_spec.md
SHA-256: 306bc4d2c6237453301a54977eec16930ed7781af1f79da07d95727fbec68e4d
Paper-only, offline, read-only on all data sources.
"""
import csv
import glob
import gzip
import json
import math
import re
import sqlite3
from collections import defaultdict
from datetime import datetime
from pathlib import Path
import numpy as np

ROOT = Path("/workspace/master-betting")
OUT_JSON = ROOT / "research/strategy_lab/exp325_results.json"
OUT_MD = ROOT / "research/strategy_lab/exp325_results.md"
SPEC_SHA = "306bc4d2c6237453301a54977eec16930ed7781af1f79da07d95727fbec68e4d"

SEED = 325
B_BOOT = 4000
H_KERNEL = 2.5

KEY_K = {3, 7, 10, 14}
SHORT_K = {2, 6, 9, 13}
DEAD_K = {4, 5, 8, 11, 12}

# Kalshi team code -> nflverse team code
KALSHI_TO_NFL = {
    "ARI": "ARI", "ATL": "ATL", "BAL": "BAL", "BUF": "BUF", "CAR": "CAR",
    "CHI": "CHI", "CIN": "CIN", "CLE": "CLE", "DAL": "DAL", "DEN": "DEN",
    "DET": "DET", "GB": "GB", "HOU": "HOU", "IND": "IND", "JAC": "JAX",
    "JAX": "JAX", "KC": "KC", "LV": "LV", "LAC": "LAC", "LAR": "LA",
    "LA": "LA", "MIA": "MIA", "MIN": "MIN", "NE": "NE", "NO": "NO",
    "NYG": "NYG", "NYJ": "NYJ", "PHI": "PHI", "PIT": "PIT", "SF": "SF",
    "SEA": "SEA", "TB": "TB", "TEN": "TEN", "WAS": "WAS",
}


def norm_cdf(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def kalshi_fee(p, coeff):
    p = min(max(float(p), 0.0001), 0.9999)
    return math.ceil(coeff * p * (1.0 - p) * 10000.0) / 10000.0


def load_nfl_games():
    games = []
    with open(ROOT / "data/raw/nfl_games.csv", newline="") as f:
        for r in csv.DictReader(f):
            if not (r["spread_line"]):
                continue
            try:
                season = int(r["season"])
                week = int(r["week"])
                sline = float(r["spread_line"])
            except ValueError:
                continue
            scored = bool(r["home_score"] and r["away_score"])
            hs = float(r["home_score"]) if scored else None
            as_ = float(r["away_score"]) if scored else None
            margin = (hs - as_) if scored else None
            games.append({
                "game_id": r["game_id"],
                "season": season,
                "week": week,
                "cluster": f"{season}-W{week:02d}",
                "gameday": r["gameday"],
                "home": r["home_team"],
                "away": r["away_team"],
                "spread_line": sline,
                "home_score": hs,
                "away_score": as_,
                "margin": margin,
                "scored": scored,
            })
    # Verify nflverse sign convention: spread_line > 0 => home favored => corr(spread_line, home-away) > 0
    s_arr = np.array([g["spread_line"] for g in games if g["scored"]])
    m_arr = np.array([g["margin"] for g in games if g["scored"]])
    corr = float(np.corrcoef(s_arr, m_arr)[0, 1])
    assert corr > 0.3, f"Unexpected spread_line sign convention: corr={corr}"
    return games, corr


def load_kalshi_live_ladder():
    con = sqlite3.connect(f"file:{ROOT / 'data/snapshots.db'}?mode=ro", uri=True)
    rows = con.execute("""
        SELECT kalshi_event, ticker, floor_strike, yes_bid, yes_ask, no_bid, no_ask, fetched_at
        FROM kalshi_ladder_snapshot
        WHERE series = 'KXNFLSPREAD'
    """).fetchall()
    con.close()
    hs_band = []
    hs_all = []
    latest = {}
    for ev, t, st, yb, ya, nb, na, ft in rows:
        if yb is None or ya is None:
            continue
        yb, ya = float(yb), float(ya)
        nb = float(nb) if nb is not None else 1.0 - ya
        na = float(na) if na is not None else 1.0 - yb
        if ya > 1.5:
            yb, ya, nb, na = yb / 100.0, ya / 100.0, nb / 100.0, na / 100.0
        if 0.01 <= yb <= ya <= 0.99:
            mid = 0.5 * (yb + ya)
            hs = 0.5 * (ya - yb)
            hs_all.append(hs)
            if (0.75 <= mid <= 0.92) or (0.08 <= mid <= 0.25):
                hs_band.append(hs)
        if t not in latest or ft > latest[t]["fetched_at"]:
            latest[t] = {
                "event": ev, "ticker": t, "strike": float(st) if st is not None else None,
                "yes_bid": yb, "yes_ask": ya, "no_bid": nb, "no_ask": na, "fetched_at": ft,
            }
    return {
        "n_rows": len(rows),
        "mean_hs_all": float(np.mean(hs_all)) if hs_all else 0.005,
        "median_hs_all": float(np.median(hs_all)) if hs_all else 0.005,
        "mean_hs_band": float(np.mean(hs_band)) if hs_band else 0.005,
        "median_hs_band": float(np.median(hs_band)) if hs_band else 0.005,
        "latest": sorted(latest.values(), key=lambda x: (x["ticker"].rsplit("-", 1)[-1][:3], x["strike"] or 0)),
    }


def load_settled_kalshi_nfl(games):
    # Load finalized settlements
    settled = {}
    with open(ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl") as f:
        for line in f:
            if "KXNFLSPREAD" not in line:
                continue
            r = json.loads(line)
            if r.get("status") == "finalized" and r.get("result") in ("yes", "no"):
                settled[r["ticker"]] = r["result"]

    # Load latest pre-game snapshot per (ticker, side) with hours_to_occ > 0
    latest = {}
    for p in sorted(glob.glob(str(ROOT / "research/strategy_lab/chalk_capture/data/snap_*.jsonl.gz"))):
        with gzip.open(p, "rt") as f:
            for line in f:
                if "KXNFLSPREAD" not in line:
                    continue
                r = json.loads(line)
                h = r.get("hours_to_occ")
                if h is None or h <= 0:
                    continue
                t = r["ticker"]
                side = r["side"]
                if t not in settled:
                    continue
                key = (t, side)
                # Keep closest to kickoff (smallest positive hours_to_occ)
                if key not in latest or h < latest[key]["hours_to_occ"]:
                    latest[key] = r

    # Index 2026 NFL games by (home, away) and by unordered team pair + approximate date
    games_2026 = [g for g in games if g["season"] == 2026]
    by_pair = defaultdict(list)
    for g in games_2026:
        by_pair[frozenset([g["home"], g["away"]])].append(g)

    # Parse event ticker e.g. KXNFLSPREAD-26DEC06BUFNE -> teams + date
    mon_map = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
               "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}

    records = []
    matched_events = set()
    unmatched_events = set()
    for (ticker, side), r in latest.items():
        ask = float(r["ask"])
        bid = float(r["bid"]) if r.get("bid") is not None else max(0.01, ask - 0.01)
        if not (0.70 <= ask <= 0.95):
            continue
        strike = float(r["strike"])
        k = int(math.floor(strike))
        res = settled[ticker]
        hit = 1.0 if res == side else 0.0
        ev = r["event"]
        suffix = ticker.rsplit("-", 1)[-1]
        m = re.match(r"^([A-Z]+)([0-9]+)$", suffix)
        team_k = m.group(1) if m else ""
        team_nfl = KALSHI_TO_NFL.get(team_k, team_k)

        # Match to 2026 nfl_games.csv
        ev_tail = ev.split("-", 1)[-1]  # e.g. 26DEC06BUFNE
        dm = re.match(r"^([0-9]{2})([A-Z]{3})([0-9]{2})([A-Z]+)$", ev_tail)
        game_match = None
        if dm:
            yy, mmm, dd, teams_str = dm.groups()
            ev_date = f"20{yy}-{mon_map[mmm]:02d}-{int(dd):02d}"
            # Find matching 2026 game where team_nfl plays and gameday is within 2 days
            for g in games_2026:
                if team_nfl in (g["home"], g["away"]):
                    d_diff = abs((datetime.strptime(g["gameday"], "%Y-%m-%d") - datetime.strptime(ev_date, "%Y-%m-%d")).days)
                    if d_diff <= 2:
                        game_match = g
                        break
        if game_match:
            matched_events.add(ev)
        else:
            unmatched_events.add(ev)

        records.append({
            "ticker": ticker,
            "event": ev,
            "side": side,
            "ask": ask,
            "bid": bid,
            "mid": 0.5 * (ask + bid),
            "spread": ask - bid,
            "strike": strike,
            "k": k,
            "hit": hit,
            "team_nfl": team_nfl,
            "hours_to_occ": float(r["hours_to_occ"]),
            "game": game_match,
        })
    return records, sorted(matched_events), sorted(unmatched_events)


def emp_prob_gt(train_spreads, train_margins, spread_val, strike, is_home):
    """Gaussian-kernel conditional empirical P(team_margin > strike | spread_line=spread_val)."""
    w = np.exp(-0.5 * ((train_spreads - spread_val) / H_KERNEL) ** 2)
    w_sum = float(np.sum(w))
    if w_sum <= 1e-12:
        return 0.5
    if is_home:
        hits = (train_margins > strike).astype(float)
    else:
        hits = ((-train_margins) > strike).astype(float)
    p = float(np.sum(w * hits) / w_sum)
    return min(max(p, 1e-4), 1.0 - 1e-4)


def cluster_boot_mean(cluster_to_vals, rng):
    """Weighted cluster bootstrap of mean over observations across clusters."""
    clusters = sorted(cluster_to_vals.keys())
    G = len(clusters)
    if G == 0:
        return {"n": 0, "clusters": 0, "mean": None, "ci95": [None, None], "p": 1.0}
    sums = np.array([float(np.sum(cluster_to_vals[c])) for c in clusters])
    cnts = np.array([len(cluster_to_vals[c]) for c in clusters], dtype=float)
    n_tot = int(np.sum(cnts))
    obs = float(np.sum(sums) / np.sum(cnts))
    if G < 2:
        return {"n": n_tot, "clusters": G, "mean": obs, "ci95": [obs, obs], "p": 1.0}
    idx = rng.integers(0, G, size=(B_BOOT, G))
    b_means = np.sum(sums[idx], axis=1) / np.sum(cnts[idx], axis=1)
    lo, hi = float(np.percentile(b_means, 2.5)), float(np.percentile(b_means, 97.5))
    c_le = int(np.sum(b_means <= 0.0))
    c_ge = int(np.sum(b_means >= 0.0))
    p = min(1.0, (1.0 + 2.0 * min(c_le, c_ge)) / (B_BOOT + 1.0))
    return {"n": n_tot, "clusters": G, "mean": obs, "ci95": [lo, hi], "p": float(p)}


def cluster_boot_diff(c_a, c_b, rng):
    """Cluster bootstrap of mean(A) - mean(B) sharing cluster universe."""
    clusters = sorted(set(c_a.keys()) | set(c_b.keys()))
    G = len(clusters)
    if G == 0:
        return {"n_a": 0, "n_b": 0, "clusters": 0, "mean": None, "ci95": [None, None], "p": 1.0}
    sa = np.array([float(np.sum(c_a.get(c, []))) for c in clusters])
    na = np.array([len(c_a.get(c, [])) for c in clusters], dtype=float)
    sb = np.array([float(np.sum(c_b.get(c, []))) for c in clusters])
    nb = np.array([len(c_b.get(c, [])) for c in clusters], dtype=float)
    tot_a, tot_b = int(np.sum(na)), int(np.sum(nb))
    if tot_a == 0 or tot_b == 0:
        return {"n_a": tot_a, "n_b": tot_b, "clusters": G, "mean": None, "ci95": [None, None], "p": 1.0}
    obs = float(np.sum(sa) / tot_a - np.sum(sb) / tot_b)
    idx = rng.integers(0, G, size=(B_BOOT, G))
    ba_n = np.sum(na[idx], axis=1)
    bb_n = np.sum(nb[idx], axis=1)
    valid = (ba_n > 0) & (bb_n > 0)
    b_diffs = np.sum(sa[idx[valid]], axis=1) / ba_n[valid] - np.sum(sb[idx[valid]], axis=1) / bb_n[valid]
    lo, hi = float(np.percentile(b_diffs, 2.5)), float(np.percentile(b_diffs, 97.5))
    c_le = int(np.sum(b_diffs <= 0.0))
    c_ge = int(np.sum(b_diffs >= 0.0))
    p = min(1.0, (1.0 + 2.0 * min(c_le, c_ge)) / (len(b_diffs) + 1.0))
    return {"n_a": tot_a, "n_b": tot_b, "clusters": G, "mean": obs, "ci95": [lo, hi], "p": float(p)}


def cluster_boot_roi(c_cost, c_pay, rng):
    """Cluster bootstrap of total net profit / total cost."""
    clusters = sorted(c_cost.keys())
    G = len(clusters)
    if G == 0:
        return {"n": 0, "clusters": 0, "mean": None, "ci95": [None, None], "p": 1.0}
    sc = np.array([float(np.sum(c_cost[c])) for c in clusters])
    sp = np.array([float(np.sum(c_pay[c])) for c in clusters])
    n_tot = int(sum(len(c_cost[c]) for c in clusters))
    obs = float((np.sum(sp) - np.sum(sc)) / np.sum(sc))
    if G < 2:
        return {"n": n_tot, "clusters": G, "mean": obs, "ci95": [obs, obs], "p": 1.0}
    idx = rng.integers(0, G, size=(B_BOOT, G))
    bc = np.sum(sc[idx], axis=1)
    bp = np.sum(sp[idx], axis=1)
    b_roi = (bp - bc) / bc
    lo, hi = float(np.percentile(b_roi, 2.5)), float(np.percentile(b_roi, 97.5))
    c_le = int(np.sum(b_roi <= 0.0))
    c_ge = int(np.sum(b_roi >= 0.0))
    p = min(1.0, (1.0 + 2.0 * min(c_le, c_ge)) / (B_BOOT + 1.0))
    return {"n": n_tot, "clusters": G, "mean": obs, "ci95": [lo, hi], "p": float(p)}


def bh_and_holm(pvals):
    m = len(pvals)
    order = np.argsort(pvals)
    bh = np.empty(m)
    holm = np.empty(m)
    # BH
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        i = order[rank_rev]
        val = pvals[i] * m / (rank_rev + 1)
        prev = min(prev, val)
        bh[i] = min(1.0, prev)
    # Holm
    prev_h = 0.0
    for rank in range(m):
        i = order[rank]
        val = pvals[i] * (m - rank)
        prev_h = max(prev_h, val)
        holm[i] = min(1.0, prev_h)
    return bh.tolist(), holm.tolist()


def main():
    rng = np.random.default_rng(SEED)
    games, spread_corr = load_nfl_games()
    scored_games = [g for g in games if g["scored"]]
    live_ladder = load_kalshi_live_ladder()
    hs_real = live_ladder["mean_hs_band"]

    # Walk-forward OOS 2016-2025
    oos_seasons = list(range(2016, 2026))
    c_key_no = defaultdict(list)
    c_short_no = defaultdict(list)
    c_dead_no = defaultdict(list)
    c_key_yes = defaultdict(list)
    c_past_yes = defaultdict(list)
    c_ll_no = defaultdict(list)
    c_ll_yes = defaultdict(list)
    c_taker_cost = defaultdict(list)
    c_taker_pay = defaultdict(list)
    c_maker_cost = defaultdict(list)
    c_maker_pay = defaultdict(list)

    season_diag = {}
    oos_game_count = 0

    for yr in oos_seasons:
        tr = [g for g in scored_games if 1999 <= g["season"] < yr]
        te = [g for g in scored_games if g["season"] == yr]
        oos_game_count += len(te)
        tr_s = np.array([g["spread_line"] for g in tr])
        tr_m = np.array([g["margin"] for g in tr])
        sigma_t = float(np.std(tr_m - tr_s, ddof=1))

        yr_key_no = []
        yr_short_no = []
        yr_ll_no = []

        for g in te:
            cl = g["cluster"]
            sl = g["spread_line"]
            mg = g["margin"]
            # Evaluate both home and away team alt-spread rungs k.5, k=1..24
            for is_home in (True, False):
                mu_t = sl if is_home else -sl
                act_t = mg if is_home else -mg
                for k in range(1, 25):
                    strike = k + 0.5
                    p_g_yes = min(max(1.0 - norm_cdf((strike - mu_t) / sigma_t), 1e-4), 1.0 - 1e-4)
                    p_g_no = 1.0 - p_g_yes
                    hit_yes = 1.0 if act_t > strike else 0.0
                    hit_no = 1.0 - hit_yes

                    # NO side in [0.75, 0.92]
                    if 0.75 <= p_g_no <= 0.92:
                        p_e_yes = emp_prob_gt(tr_s, tr_m, sl, strike, is_home)
                        p_e_no = 1.0 - p_e_yes
                        ll_g = -(hit_no * math.log(p_g_no) + (1.0 - hit_no) * math.log(1.0 - p_g_no))
                        ll_e = -(hit_no * math.log(p_e_no) + (1.0 - hit_no) * math.log(1.0 - p_e_no))
                        diff_ll = ll_g - ll_e
                        c_ll_no[cl].append(diff_ll)
                        yr_ll_no.append(diff_ll)
                        err = hit_no - p_g_no
                        if k in KEY_K:
                            c_key_no[cl].append(err)
                            yr_key_no.append(err)
                            ask_sim = min(0.99, p_g_no + hs_real)
                            c_taker_cost[cl].append(ask_sim + kalshi_fee(ask_sim, 0.07))
                            c_taker_pay[cl].append(hit_no)
                            c_maker_cost[cl].append(p_g_no + kalshi_fee(p_g_no, 0.0175))
                            c_maker_pay[cl].append(hit_no)
                        elif k in SHORT_K:
                            c_short_no[cl].append(err)
                            yr_short_no.append(err)
                        elif k in DEAD_K:
                            c_dead_no[cl].append(err)

                    # YES side in [0.75, 0.92]
                    if 0.75 <= p_g_yes <= 0.92:
                        p_e_yes = emp_prob_gt(tr_s, tr_m, sl, strike, is_home)
                        ll_g = -(hit_yes * math.log(p_g_yes) + (1.0 - hit_yes) * math.log(1.0 - p_g_yes))
                        ll_e = -(hit_yes * math.log(p_e_yes) + (1.0 - hit_yes) * math.log(1.0 - p_e_yes))
                        c_ll_yes[cl].append(ll_g - ll_e)
                        err = hit_yes - p_g_yes
                        if k in SHORT_K:
                            c_key_yes[cl].append(err)
                        elif k in KEY_K:
                            c_past_yes[cl].append(err)

        season_diag[str(yr)] = {
            "n_games": len(te),
            "sigma_train": round(sigma_t, 3),
            "key_cushion_no_pp": round(100.0 * float(np.mean(yr_key_no)), 3) if yr_key_no else None,
            "short_key_no_pp": round(100.0 * float(np.mean(yr_short_no)), 3) if yr_short_no else None,
            "diff_key_minus_short_pp": round(100.0 * (float(np.mean(yr_key_no)) - float(np.mean(yr_short_no))), 3) if (yr_key_no and yr_short_no) else None,
            "ll_gain_no": round(float(np.mean(yr_ll_no)), 5) if yr_ll_no else None,
        }

    # Pre-2016 (2006-2015) descriptive stability check
    pre_key_no, pre_short_no = [], []
    for yr in range(2006, 2016):
        tr = [g for g in scored_games if 1999 <= g["season"] < yr]
        te = [g for g in scored_games if g["season"] == yr]
        tr_s = np.array([g["spread_line"] for g in tr])
        tr_m = np.array([g["margin"] for g in tr])
        sigma_t = float(np.std(tr_m - tr_s, ddof=1))
        for g in te:
            sl, mg = g["spread_line"], g["margin"]
            for is_home in (True, False):
                mu_t = sl if is_home else -sl
                act_t = mg if is_home else -mg
                for k in range(1, 25):
                    strike = k + 0.5
                    p_g_no = norm_cdf((strike - mu_t) / sigma_t)
                    if 0.75 <= p_g_no <= 0.92:
                        hit_no = 1.0 if act_t < strike else 0.0
                        if k in KEY_K:
                            pre_key_no.append(hit_no - p_g_no)
                        elif k in SHORT_K:
                            pre_short_no.append(hit_no - p_g_no)

    # Block 3: Real Settled Kalshi KXNFLSPREAD Audit (Dec 2026)
    real_recs, matched_evs, unmatched_evs = load_settled_kalshi_nfl(games)
    # Train empirical PMF on 1999-2025 for 2026 games (strictly OOS)
    tr_2025 = [g for g in scored_games if 1999 <= g["season"] <= 2025]
    tr_s25 = np.array([g["spread_line"] for g in tr_2025])
    tr_m25 = np.array([g["margin"] for g in tr_2025])
    sigma_25 = float(np.std(tr_m25 - tr_s25, ddof=1))

    rk_cost, rk_pay = defaultdict(list), defaultdict(list)
    rs_cost, rs_pay = defaultdict(list), defaultdict(list)
    rd_cost, rd_pay = defaultdict(list), defaultdict(list)
    rk_ha, rs_ha = defaultdict(list), defaultdict(list)
    ry_cost, ry_pay = defaultdict(list), defaultdict(list)
    rk_em_mid, rs_em_mid = defaultdict(list), defaultdict(list)
    real_yes_split = {"KEY_HOOK_YES": [], "PAST_KEY_YES": [], "DEAD_ZONE_YES": [], "OTHER_YES": []}

    for r in real_recs:
        ev = r["event"]
        ask = r["ask"]
        cost = ask + kalshi_fee(ask, 0.07)
        hit = r["hit"]
        k = r["k"]
        if r["side"] == "no":
            if k in KEY_K:
                rk_cost[ev].append(cost)
                rk_pay[ev].append(hit)
                rk_ha[ev].append(hit - ask)
            elif k in SHORT_K:
                rs_cost[ev].append(cost)
                rs_pay[ev].append(hit)
                rs_ha[ev].append(hit - ask)
            elif k in DEAD_K:
                rd_cost[ev].append(cost)
                rd_pay[ev].append(hit)
            if r["game"] is not None:
                g = r["game"]
                is_home = (r["team_nfl"] == g["home"])
                p_e_no = 1.0 - emp_prob_gt(tr_s25, tr_m25, g["spread_line"], r["strike"], is_home)
                if k in KEY_K:
                    rk_em_mid[ev].append(p_e_no - r["mid"])
                elif k in SHORT_K:
                    rs_em_mid[ev].append(p_e_no - r["mid"])
        else:
            ry_cost[ev].append(cost)
            ry_pay[ev].append(hit)
            if k in SHORT_K:
                real_yes_split["KEY_HOOK_YES"].append((hit, ask, cost))
            elif k in KEY_K:
                real_yes_split["PAST_KEY_YES"].append((hit, ask, cost))
            elif k in DEAD_K:
                real_yes_split["DEAD_ZONE_YES"].append((hit, ask, cost))
            else:
                real_yes_split["OTHER_YES"].append((hit, ask, cost))

    # Compute all 16 pre-registered cells
    cells = [
        ("C01", "OOS 2016-25 KEY_CUSHION_NO hit-p_gauss (pp)", "pp", cluster_boot_mean(c_key_no, rng)),
        ("C02", "OOS 2016-25 SHORT_KEY_NO hit-p_gauss (pp)", "pp", cluster_boot_mean(c_short_no, rng)),
        ("C03", "OOS 2016-25 KEY_CUSHION_NO minus SHORT_KEY_NO (pp)", "pp", cluster_boot_diff(c_key_no, c_short_no, rng)),
        ("C04", "OOS 2016-25 DEAD_ZONE_NO hit-p_gauss (pp)", "pp", cluster_boot_mean(c_dead_no, rng)),
        ("C05", "OOS 2016-25 KEY_HOOK_YES hit-p_gauss (pp)", "pp", cluster_boot_mean(c_key_yes, rng)),
        ("C06", "OOS 2016-25 PAST_KEY_YES hit-p_gauss (pp)", "pp", cluster_boot_mean(c_past_yes, rng)),
        ("C07", "OOS 2016-25 M_emp vs M_gauss Log-Loss gain (NO)", "ll", cluster_boot_mean(c_ll_no, rng)),
        ("C08", "OOS 2016-25 M_emp vs M_gauss Log-Loss gain (YES)", "ll", cluster_boot_mean(c_ll_yes, rng)),
        ("C09", "Sim Kalshi Taker ROI KEY_CUSHION_NO vs M_gauss (%)", "roi", cluster_boot_roi(c_taker_cost, c_taker_pay, rng)),
        ("C10", "Sim Kalshi Maker ROI KEY_CUSHION_NO vs M_gauss (%)", "roi", cluster_boot_roi(c_maker_cost, c_maker_pay, rng)),
        ("C11", "Real Kalshi Dec26 KEY_CUSHION_NO Taker ROI (%)", "roi", cluster_boot_roi(rk_cost, rk_pay, rng)),
        ("C12", "Real Kalshi Dec26 SHORT_KEY_NO Taker ROI (%)", "roi", cluster_boot_roi(rs_cost, rs_pay, rng)),
        ("C13", "Real Kalshi Dec26 DEAD_ZONE_NO Taker ROI (%)", "roi", cluster_boot_roi(rd_cost, rd_pay, rng)),
        ("C14", "Real Kalshi Dec26 KEY_CUSHION_NO - SHORT_KEY_NO hit-ask (pp)", "pp", cluster_boot_diff(rk_ha, rs_ha, rng)),
        ("C15", "Real Kalshi Dec26 YES rungs Taker ROI (%)", "roi", cluster_boot_roi(ry_cost, ry_pay, rng)),
        ("C16", "Real Kalshi Dec26 NO (p_emp-mid): KEY_CUSHION - SHORT_KEY (pp)", "pp", cluster_boot_diff(rk_em_mid, rs_em_mid, rng)),
    ]

    pvals = [c[3]["p"] for c in cells]
    bh_q, holm_p = bh_and_holm(pvals)
    cell_results = []
    for i, (cid, desc, unit, st) in enumerate(cells):
        scale = 100.0 if unit in ("pp", "roi") else 1.0
        rec = {
            "id": cid,
            "desc": desc,
            "unit": unit,
            "n": st.get("n", f"{st.get('n_a',0)}/{st.get('n_b',0)}"),
            "clusters": st["clusters"],
            "est": round(st["mean"] * scale, 4) if st["mean"] is not None else None,
            "ci95": [round(st["ci95"][0] * scale, 4), round(st["ci95"][1] * scale, 4)] if st["ci95"][0] is not None else [None, None],
            "p": round(st["p"], 5),
            "bh_q": round(bh_q[i], 5),
            "holm_p": round(holm_p[i], 5),
        }
        cell_results.append(rec)

    # Live full-ladder audit: KXNFLSPREAD-26DEC24HOUPHI (HOU at PHI or PHI at HOU)
    # Find game in nfl_games.csv
    hou_phi = [g for g in games if g["season"] == 2026 and {g["home"], g["away"]} == {"HOU", "PHI"}]
    live_audit = []
    if hou_phi:
        g = hou_phi[-1]
        sl = g["spread_line"]
        for row in [r for r in live_ladder["latest"] if r["event"] == "KXNFLSPREAD-26DEC24HOUPHI"]:
            t = row["ticker"]
            suf = t.rsplit("-", 1)[-1]
            m = re.match(r"^([A-Z]+)([0-9]+)$", suf)
            if not m or row["strike"] is None:
                continue
            tm = KALSHI_TO_NFL.get(m.group(1), m.group(1))
            is_home = (tm == g["home"])
            mu_t = sl if is_home else -sl
            st_val = row["strike"]
            p_g_yes = 1.0 - norm_cdf((st_val - mu_t) / sigma_25)
            p_e_yes = emp_prob_gt(tr_s25, tr_m25, sl, st_val, is_home)
            mid_yes = 0.5 * (row["yes_bid"] + row["yes_ask"])
            live_audit.append({
                "ticker": t, "team": tm, "strike": st_val, "k": int(math.floor(st_val)),
                "kalshi_yes_mid": round(mid_yes, 4),
                "p_emp_yes": round(p_e_yes, 4),
                "p_gauss_yes": round(p_g_yes, 4),
                "kalshi_minus_emp_pp": round(100.0 * (mid_yes - p_e_yes), 2),
                "kalshi_minus_gauss_pp": round(100.0 * (mid_yes - p_g_yes), 2),
            })

    out = {
        "exp": 325,
        "spec_sha256": SPEC_SHA,
        "generated_at": datetime.now().isoformat(),
        "data_summary": {
            "nfl_scored_games_1999_2025": len([g for g in scored_games if 1999 <= g["season"] <= 2025]),
            "oos_games_2016_2025": oos_game_count,
            "spread_line_margin_corr": round(spread_corr, 4),
            "kalshi_live_hs_band_mean": round(hs_real, 5),
            "kalshi_live_hs_band_median": round(live_ladder["median_hs_band"], 5),
            "real_settled_legs_70_95": len(real_recs),
            "real_settled_matched_events": len(matched_evs),
            "real_settled_unmatched_events": len(unmatched_evs),
        },
        "cells": cell_results,
        "season_diag_2016_2025": season_diag,
        "pre2016_check_2006_2015": {
            "n_key_no": len(pre_key_no),
            "key_cushion_no_pp": round(100.0 * float(np.mean(pre_key_no)), 3),
            "n_short_no": len(pre_short_no),
            "short_key_no_pp": round(100.0 * float(np.mean(pre_short_no)), 3),
            "diff_pp": round(100.0 * (float(np.mean(pre_key_no)) - float(np.mean(pre_short_no))), 3),
        },
        "real_yes_split_counts": {k: len(v) for k, v in real_yes_split.items()},
        "live_ladder_hou_phi": live_audit,
    }
    OUT_JSON.write_text(json.dumps(out, indent=2) + "\n")

    # Write concise markdown report
    md = [
        "# Exp 325 Results: NFL Key-Number Dead-Zone & Alt-Spread Ladder Discontinuity (KXNFLSPREAD)",
        "",
        f"- **Spec SHA-256:** `{SPEC_SHA}`",
        f"- **OOS Games (2016-2025):** {oos_game_count} (expanding train 1999..t-1; `corr(spread_line, home-away) = {spread_corr:.4f}`)",
        f"- **Real Kalshi Half-Spread (75-92% band, snapshots.db):** mean `{hs_real*100:.2f}c`, median `{live_ladder['median_hs_band']*100:.2f}c`",
        f"- **Real Settled Kalshi KXNFLSPREAD (Dec 2026 chalk_capture, ask 0.70-0.95):** {len(real_recs)} legs across {len(matched_evs)} matched games ({len(unmatched_evs)} unmatched)",
        "",
        "## Formal Pre-Registered Cells (N_cells = 16, B = 4,000, BH + Holm)",
        "",
        "| Cell | Description | n | Clusters | Est | 95% CI | p | BH q | Holm p |",
        "|---|---|---:|---:|---:|---|---:|---:|---:|",
    ]
    for r in cell_results:
        u = "pp" if r["unit"] == "pp" else ("%" if r["unit"] == "roi" else "")
        est_s = f"{r['est']:+.3f}{u}" if r["est"] is not None else "None"
        ci_s = f"[{r['ci95'][0]:+.3f}, {r['ci95'][1]:+.3f}]" if r["ci95"][0] is not None else "None"
        md.append(f"| {r['id']} | {r['desc']} | {r['n']} | {r['clusters']} | {est_s} | {ci_s} | {r['p']:.4f} | {r['bh_q']:.4f} | {r['holm_p']:.4f} |")

    md.append("")
    md.append("## Season-by-Season Stability (2016-2025)")
    for yr, d in season_diag.items():
        md.append(f"- **{yr}** (n={d['n_games']}, sigma={d['sigma_train']}): KEY_NO={d['key_cushion_no_pp']:+.2f}pp, SHORT_NO={d['short_key_no_pp']:+.2f}pp, diff={d['diff_key_minus_short_pp']:+.2f}pp, LL_gain={d['ll_gain_no']:+.5f}")

    OUT_MD.write_text("\n".join(md) + "\n")
    print(json.dumps({"status": "ok", "data_summary": out["data_summary"], "cells": cell_results, "pre2016": out["pre2016_check_2006_2015"], "live_ladder_count": len(live_audit)}, indent=2))


if __name__ == "__main__":
    main()
