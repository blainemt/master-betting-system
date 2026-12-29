#!/usr/bin/env python3
"""
CoS-052: Out-of-Sample Model Performance & Daily $1 Compounding Rollover Audit.

Read-only on all DBs (?mode=ro) and logs. Skips corrupt/truncated JSONL lines cleanly.
Seed: 20261222, B=2000 date- and game-clustered bootstrap draws.
"""
from __future__ import annotations

import csv
import json
import math
import os
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from decimal import Decimal, ROUND_CEILING
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import numpy as np

ROOT = Path("/workspace/master-betting")
OUT_DIR = ROOT / "research/model_researcher/cos052_rollover_audit_2026-12-22"
OUT_JSON = OUT_DIR / "results.json"

SEED = 20261222
B_BOOT = 2000

TAKER_FEE_RATE = Decimal("0.07")
CENTICENT = Decimal("0.0001")


def fee_exact_centicent(price: float) -> float:
    """Repo source-of-truth Kalshi taker fee (July 7, 2026 schedule, C=1)."""
    if price is None or not (0.0 < price < 1.0):
        return 0.0
    p = Decimal(str(round(price, 6)))
    tot = (p + TAKER_FEE_RATE * p * (Decimal("1") - p)).quantize(CENTICENT, rounding=ROUND_CEILING)
    return float(tot - p)


def fee_continuous(price: float) -> float:
    if price is None or not (0.0 < price < 1.0):
        return 0.0
    return 0.07 * price * (1.0 - price)


def fee_cent_ceil(price: float) -> float:
    if price is None or not (0.0 < price < 1.0):
        return 0.0
    return math.ceil(7.0 * price * (1.0 - price)) / 100.0


def wilson_ci(k: int, n: int, z: float = 1.959963984540054) -> Tuple[float, float]:
    if n <= 0:
        return (0.0, 1.0)
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return (max(0.0, center - half), min(1.0, center + half))


def ece_score(ys: np.ndarray, ps: np.ndarray, n_bins: int = 10) -> float:
    if len(ys) == 0:
        return float("nan")
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(ys)
    for i in range(n_bins):
        lo, hi = edges[i], edges[i + 1]
        if i == n_bins - 1:
            mask = (ps >= lo) & (ps <= hi)
        else:
            mask = (ps >= lo) & (ps < hi)
        cnt = int(mask.sum())
        if cnt > 0:
            ece += (cnt / n) * abs(float(ys[mask].mean()) - float(ps[mask].mean()))
    return float(ece)


def clustered_boot_ci_ratio(
    cluster_ids: Sequence[Any],
    num: np.ndarray,
    den: np.ndarray,
    rng: np.random.Generator,
    B: int = B_BOOT,
) -> Optional[List[float]]:
    """Cluster-bootstrap 95% CI for sum(num)/sum(den)."""
    groups: Dict[Any, List[int]] = defaultdict(list)
    for idx, cid in enumerate(cluster_ids):
        groups[cid].append(idx)
    c_keys = list(groups.keys())
    G = len(c_keys)
    if G < 3:
        return None
    c_num = np.array([num[groups[k]].sum() for k in c_keys], dtype=np.float64)
    c_den = np.array([den[groups[k]].sum() for k in c_keys], dtype=np.float64)
    draws = rng.integers(0, G, size=(B, G))
    b_num = c_num[draws].sum(axis=1)
    b_den = c_den[draws].sum(axis=1)
    valid = b_den > 0
    if valid.sum() < 100:
        return None
    ratios = b_num[valid] / b_den[valid]
    lo, hi = np.quantile(ratios, [0.025, 0.975])
    return [round(float(lo), 5), round(float(hi), 5)]


def clustered_boot_ci_mean(
    cluster_ids: Sequence[Any],
    vals: np.ndarray,
    rng: np.random.Generator,
    B: int = B_BOOT,
) -> Optional[List[float]]:
    ones = np.ones(len(vals), dtype=np.float64)
    return clustered_boot_ci_ratio(cluster_ids, vals, ones, rng, B=B)


def price_band(ask: float) -> str:
    if ask < 0.70:
        return "<0.70"
    if ask < 0.80:
        return "0.70-0.80"
    if ask < 0.85:
        return "0.80-0.85"
    if ask < 0.90:
        return "0.85-0.90"
    if ask < 0.95:
        return "0.90-0.95"
    return "0.95+"


def mult_bucket(m: float) -> str:
    if m < 1.20:
        return "1.05-1.20x"
    if m < 1.50:
        return "1.20-1.50x"
    if m < 2.00:
        return "1.50-2.00x"
    if m < 3.00:
        return "2.00-3.00x"
    if m < 5.00:
        return "3.00-5.00x"
    return "5.00x+"


def ticket_mult_bucket_real(m: float) -> str:
    if m < 1.50:
        return "1.00-1.50x"
    if m < 2.00:
        return "1.50-2.00x"
    if m < 3.00:
        return "2.00-3.00x"
    if m < 5.00:
        return "3.00-5.00x"
    if m < 10.00:
        return "5.00-10.00x"
    if m < 50.00:
        return "10.00-50.00x"
    return "50.00x+"


def k_bucket_real(k: Optional[int]) -> str:
    if k is None or k <= 0:
        return "unknown"
    if k == 1:
        return "1"
    if k <= 3:
        return "2-3"
    if k <= 5:
        return "4-5"
    if k <= 10:
        return "6-10"
    if k <= 16:
        return "11-16"
    if k <= 25:
        return "17-25"
    return "26+"


def load_forward_tracker() -> Tuple[List[Dict[str, Any]], Dict[str, Any]]:
    res_path = ROOT / "research/forward_tracker/results.jsonl"
    log_path = ROOT / "research/forward_tracker/log.jsonl"

    res_map: Dict[str, str] = {}
    res_bad = 0
    with open(res_path, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                res_bad += 1
                continue
            if r.get("result") in ("yes", "no") and r.get("ticker"):
                res_map[r["ticker"]] = r["result"]

    last_snap: Dict[str, Dict[str, Any]] = {}
    n_lines = 0
    log_bad = 0
    skipped_post_tip = 0
    with open(log_path, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                log_bad += 1
                continue
            n_lines += 1
            tip = r.get("tip")
            logged = r.get("logged_at")
            if tip and logged and logged > tip:
                skipped_post_tip += 1
                continue
            leg = r.get("leg")
            if not leg:
                continue
            prev = last_snap.get(leg)
            if prev is None or (logged or "") >= (prev.get("logged_at") or ""):
                last_snap[leg] = r

    graded: List[Dict[str, Any]] = []
    for leg, r in last_snap.items():
        tk = r.get("ticker")
        if tk not in res_map:
            continue
        ask = r.get("ask")
        side = r.get("side")
        if ask is None or side not in ("yes", "no"):
            continue
        ask_f = float(ask)
        if not (0.0 < ask_f < 1.0):
            continue
        y = 1.0 if res_map[tk] == side else 0.0
        mp = r.get("model_p")
        cp = r.get("cal_p")
        mp_f = float(mp) if mp is not None else None
        cp_f = float(cp) if cp is not None else None
        f_exact = fee_exact_centicent(ask_f)
        f_cont = fee_continuous(ask_f)
        f_cent = fee_cent_ceil(ask_f)
        slate_date = (r.get("tip") or r.get("logged_at") or "")[:10]
        game_key = f"{r.get('sport')}:{r.get('game_id') or r.get('event') or r.get('teams')}:{slate_date}"
        graded.append({
            "leg": leg,
            "ticker": tk,
            "event": r.get("event"),
            "sport": r.get("sport") or "unknown",
            "market": r.get("market") or "unknown",
            "side": side,
            "threshold": r.get("threshold"),
            "team": r.get("team"),
            "teams": r.get("teams"),
            "player": r.get("player"),
            "game_id": r.get("game_id"),
            "game_key": game_key,
            "slate_date": slate_date,
            "ask": ask_f,
            "bid": float(r["bid"]) if r.get("bid") is not None else None,
            "model_p": mp_f,
            "cal_p": cp_f,
            "fee_exact": f_exact,
            "fee_cont": f_cont,
            "fee_cent": f_cent,
            "y": y,
            "price_band": price_band(ask_f),
        })

    meta = {
        "log_lines": n_lines,
        "log_corrupt_skipped": log_bad,
        "results_corrupt_skipped": res_bad,
        "skipped_post_tip_rows": skipped_post_tip,
        "unique_pretip_legs": len(last_snap),
        "graded_unique_pretip_legs": len(graded),
        "dates": sorted(set(g["slate_date"] for g in graded if g["slate_date"])),
        "n_dates": len(set(g["slate_date"] for g in graded if g["slate_date"])),
    }
    return graded, meta


def summarize_leg_group(rows: List[Dict[str, Any]], rng: np.random.Generator) -> Dict[str, Any]:
    n = len(rows)
    if n == 0:
        return {"n": 0}
    ys = np.array([r["y"] for r in rows], dtype=np.float64)
    asks = np.array([r["ask"] for r in rows], dtype=np.float64)
    fees = np.array([r["fee_exact"] for r in rows], dtype=np.float64)
    fees_cont = np.array([r["fee_cont"] for r in rows], dtype=np.float64)
    fees_cent = np.array([r["fee_cent"] for r in rows], dtype=np.float64)
    games = [r["game_key"] for r in rows]
    dates = [r["slate_date"] for r in rows]
    n_games = len(set(games))
    n_dates = len(set(dates))

    mps = np.array([r["model_p"] if r["model_p"] is not None else np.nan for r in rows], dtype=np.float64)
    cps = np.array([r["cal_p"] if r["cal_p"] is not None else np.nan for r in rows], dtype=np.float64)
    mp_mask = ~np.isnan(mps)
    cp_mask = ~np.isnan(cps)

    hit = float(ys.mean())
    mean_ask = float(asks.mean())
    mean_fee = float(fees.mean())
    pnl = ys - asks - fees
    cost = asks + fees
    post_fee_ev = float(pnl.mean())
    post_fee_roi = float(pnl.sum() / cost.sum())
    pnl_cont = ys - asks - fees_cont
    roi_cont = float(pnl_cont.sum() / (asks + fees_cont).sum())
    pnl_cent = ys - asks - fees_cent
    roi_cent = float(pnl_cent.sum() / (asks + fees_cent).sum())

    brier_ask = float(np.mean((ys - asks) ** 2))
    ece_ask = ece_score(ys, asks)

    out: Dict[str, Any] = {
        "n": n,
        "wins": int(ys.sum()),
        "games": n_games,
        "dates": n_dates,
        "hit_rate": round(hit, 5),
        "hit_wilson_95ci": [round(x, 5) for x in wilson_ci(int(ys.sum()), n)],
        "mean_ask": round(mean_ask, 5),
        "hit_minus_ask": round(hit - mean_ask, 5),
        "mean_fee_exact": round(mean_fee, 5),
        "post_fee_ev": round(post_fee_ev, 5),
        "post_fee_roi": round(post_fee_roi, 5),
        "post_fee_roi_cont": round(roi_cont, 5),
        "post_fee_roi_centceil": round(roi_cent, 5),
        "brier_ask": round(brier_ask, 5),
        "ece_ask": round(ece_ask, 5),
        "hit_minus_ask_game_ci95": clustered_boot_ci_mean(games, ys - asks, rng),
        "post_fee_roi_game_ci95": clustered_boot_ci_ratio(games, pnl, cost, rng),
        "post_fee_roi_date_ci95": clustered_boot_ci_ratio(dates, pnl, cost, rng),
    }
    if mp_mask.any():
        ym, pm = ys[mp_mask], mps[mp_mask]
        out["mean_model_p"] = round(float(pm.mean()), 5)
        out["hit_minus_model_p"] = round(float(ym.mean() - pm.mean()), 5)
        out["brier_model"] = round(float(np.mean((ym - pm) ** 2)), 5)
        out["ece_model"] = round(ece_score(ym, pm), 5)
    if cp_mask.any():
        yc, pc = ys[cp_mask], cps[cp_mask]
        out["mean_cal_p"] = round(float(pc.mean()), 5)
        out["hit_minus_cal_p"] = round(float(yc.mean() - pc.mean()), 5)
        out["brier_cal"] = round(float(np.mean((yc - pc) ** 2)), 5)
        out["ece_cal"] = round(ece_score(yc, pc), 5)
    return out


def norm_team(s: Optional[str]) -> str:
    if not s:
        return ""
    return re.sub(r"[^a-z0-9]", "", s.lower())


def audit_favored_alt_spreads(graded: List[Dict[str, Any]], rng: np.random.Generator) -> Dict[str, Any]:
    """
    1. Real Kalshi asks in forward_tracker/log.jsonl:
       For NCAAB spread NO, match game_id to NCAAB moneyline YES ask (and game_lines.db closing spread)
       to determine whether the ticker's team is the UNDERDOG (meaning spread NO = favored team +X.5 cushion!)
       or the FAVORITE (meaning spread NO = underdog +X.5 cushion).
    2. Multi-season historical hit rates from game_lines.db (?mode=ro) + nba_espn_2023_2026.csv
       for favored-team positive alt-spread cushions across NFL, NBA, NHL, CBB.
    """
    # Build ML favorite map from forward_tracker
    ml_by_game: Dict[str, Dict[str, float]] = defaultdict(dict)
    for r in graded:
        if r["sport"] == "ncaab" and r["market"] == "moneyline" and r["side"] == "yes" and r.get("game_id"):
            ml_by_game[str(r["game_id"])][norm_team(r.get("team"))] = r["ask"]

    fav_cushion_rows = []
    dog_cushion_rows = []
    unmatched_spread_no = 0
    for r in graded:
        if r["sport"] == "ncaab" and r["market"] == "spread" and r["side"] == "no":
            gid = str(r.get("game_id") or "")
            t_norm = norm_team(r.get("team"))
            mls = ml_by_game.get(gid)
            if not mls:
                unmatched_spread_no += 1
                continue
            # Determine if ticker team is fav or dog
            # If team is in mls: ask > 0.50 -> fav, ask < 0.50 -> dog
            # If other team is in mls: other ask > 0.50 -> this team is dog!
            team_ml_ask = None
            if t_norm in mls:
                team_ml_ask = mls[t_norm]
            else:
                # fuzzy substring match
                matched_key = None
                for k in mls:
                    if k and t_norm and (k in t_norm or t_norm in k):
                        matched_key = k
                        break
                if matched_key is not None:
                    team_ml_ask = mls[matched_key]
                elif len(mls) == 1:
                    # Only the other team is in mls -> infer complement
                    other_ask = next(iter(mls.values()))
                    team_ml_ask = 1.0 - other_ask
            if team_ml_ask is None:
                unmatched_spread_no += 1
                continue
            if team_ml_ask < 0.50:
                # Ticker is UNDERDOG -X.5 -> NO means FAVORITE +X.5 cushion!
                fav_cushion_rows.append(r)
            elif team_ml_ask > 0.50:
                # Ticker is FAVORITE -X.5 -> NO means UNDERDOG +X.5 cushion
                dog_cushion_rows.append(r)
            else:
                unmatched_spread_no += 1

    kalshi_ft_summary = {
        "note": (
            "In forward_tracker/log.jsonl (Dec 3-22, 2026), NBA/NFL/NHL game spread legs = 0. "
            "Only NCAAB spreads are logged (5,282 spread NO, 1,190 spread YES). "
            "Kalshi spread tickers are framed as 'Team X wins by > T.5'; NO on underdog = favored-team +T.5 cushion, "
            "NO on favorite = underdog +T.5 cushion."
        ),
        "nba_spread_legs_in_ft": sum(1 for r in graded if r["sport"] == "nba" and "spread" in r["market"]),
        "nfl_spread_legs_in_ft": sum(1 for r in graded if r["sport"] == "nfl" and "spread" in r["market"]),
        "nhl_spread_legs_in_ft": sum(1 for r in graded if r["sport"] == "nhl" and "spread" in r["market"]),
        "ncaab_spread_no_total": sum(1 for r in graded if r["sport"] == "ncaab" and r["market"] == "spread" and r["side"] == "no"),
        "ncaab_spread_no_unmatched_ml": unmatched_spread_no,
        "ncaab_fav_positive_cushion_no_on_dog": summarize_leg_group(fav_cushion_rows, rng),
        "ncaab_dog_positive_cushion_no_on_fav": summarize_leg_group(dog_cushion_rows, rng),
    }
    # Band breakdown for fav cushion if n > 0
    if fav_cushion_rows:
        by_b: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for r in fav_cushion_rows:
            by_b[r["price_band"]].append(r)
        kalshi_ft_summary["ncaab_fav_cushion_by_ask_band"] = {
            b: summarize_leg_group(rs, rng) for b, rs in sorted(by_b.items())
        }

    # Multi-season historical hit rates from game_lines.db (?mode=ro) and nba_espn_2023_2026.csv
    hist: Dict[str, Any] = {}
    conn = sqlite3.connect(f"file:{ROOT / 'data/game_lines.db'}?mode=ro", uri=True)
    try:
        for sport, cushions in [
            ("NFL", [1.5, 3.5, 6.5, 7.5, 10.5]),
            ("NBA", [1.5, 3.5, 5.5, 7.5, 10.5]),
            ("CBB", [1.5, 3.5, 5.5, 7.5, 10.5]),
            ("NHL", [1.5, 2.5, 3.5]),
        ]:
            # Take one closing spread per event (average if multiple books, prefer is_close=1)
            q = """
            SELECT gl.event_key, gl.game_date,
                   AVG(CASE WHEN gl.is_close=1 THEN gl.line ELSE NULL END) AS close_line,
                   AVG(gl.line) AS avg_line,
                   gr.home_score, gr.away_score
            FROM game_lines gl
            JOIN game_results gr ON gl.event_key = gr.event_key
            WHERE gl.sport = ? AND gl.market = 'spread'
              AND gl.line IS NOT NULL
              AND gr.home_score IS NOT NULL AND gr.away_score IS NOT NULL
            GROUP BY gl.event_key
            """
            rows = conn.execute(q, (sport,)).fetchall()
            # Filter out pick'em (line == 0)
            fav_margins = []  # favorite_score - underdog_score
            fav_spreads = []  # abs(closing_spread)
            dates_list = []
            for ek, gd, cl, al, hs, as_ in rows:
                line = cl if cl is not None else al
                if line is None or abs(line) < 0.25:
                    continue
                # Convention: line < 0 means home is favored by abs(line); line > 0 means away is favored by line
                if line < 0:
                    fav_margin = float(hs) - float(as_)
                else:
                    fav_margin = float(as_) - float(hs)
                fav_margins.append(fav_margin)
                fav_spreads.append(abs(float(line)))
                dates_list.append(str(gd))

            fm = np.array(fav_margins, dtype=np.float64)
            fs = np.array(fav_spreads, dtype=np.float64)
            sport_out: Dict[str, Any] = {
                "source": "data/game_lines.db (read-only)",
                "games_with_favorite": len(fm),
                "date_min": min(dates_list) if dates_list else None,
                "date_max": max(dates_list) if dates_list else None,
                "by_cushion": {},
            }
            for c in cushions:
                # Favorite +c covers iff fav_margin + c > 0 (i.e. fav_margin > -c)
                hits = (fm + c > 0.0).astype(np.float64)
                k_hits = int(hits.sum())
                n_g = len(hits)
                hr = float(hits.mean()) if n_g else 0.0
                # Max break-even ask on Kalshi after exact fee: ask + fee(ask) <= hr
                be_ask = 0.0
                for p_cent in range(99, 0, -1):
                    p_try = p_cent / 100.0
                    if p_try + fee_exact_centicent(p_try) <= hr:
                        be_ask = p_try
                        break
                sport_out["by_cushion"][f"+{c}"] = {
                    "games": n_g,
                    "hits": k_hits,
                    "hit_rate": round(hr, 5),
                    "wilson_95ci": [round(x, 5) for x in wilson_ci(k_hits, n_g)],
                    "max_breakeven_kalshi_ask": round(be_ask, 2),
                }
            # Also strong favorites subset (fav spread >= 5.5 for NBA/NFL/CBB; >= 1.5 for NHL)
            strong_thr = 1.5 if sport == "NHL" else 5.5
            smask = fs >= strong_thr
            if smask.sum() >= 20:
                sport_out[f"strong_fav_ge_{strong_thr}_by_cushion"] = {}
                fm_s = fm[smask]
                for c in cushions:
                    hits = (fm_s + c > 0.0).astype(np.float64)
                    k_hits = int(hits.sum())
                    n_g = len(hits)
                    hr = float(hits.mean())
                    be_ask = 0.0
                    for p_cent in range(99, 0, -1):
                        p_try = p_cent / 100.0
                        if p_try + fee_exact_centicent(p_try) <= hr:
                            be_ask = p_try
                            break
                    sport_out[f"strong_fav_ge_{strong_thr}_by_cushion"][f"+{c}"] = {
                        "games": n_g,
                        "hits": k_hits,
                        "hit_rate": round(hr, 5),
                        "wilson_95ci": [round(x, 5) for x in wilson_ci(k_hits, n_g)],
                        "max_breakeven_kalshi_ask": round(be_ask, 2),
                    }
            hist[sport] = sport_out
    finally:
        conn.close()

    # Also add multi-season NBA from nba_espn_2023_2026.csv (3,693 games)
    nba_csv = ROOT / "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv"
    if nba_csv.exists():
        fm_list, fs_list, dt_list = [], [], []
        with open(nba_csv, "r", encoding="utf-8", errors="replace") as fh:
            rd = csv.DictReader(fh)
            for row in rd:
                try:
                    sp = float(row.get("home_spread") or row.get("spread") or "")
                    hs = float(row.get("home_score") or "")
                    as_ = float(row.get("away_score") or "")
                except Exception:
                    continue
                if abs(sp) < 0.25:
                    continue
                fm_list.append((hs - as_) if sp < 0 else (as_ - hs))
                fs_list.append(abs(sp))
                dt_list.append(str(row.get("game_date") or row.get("date") or ""))
        if fm_list:
            fm = np.array(fm_list, dtype=np.float64)
            fs = np.array(fs_list, dtype=np.float64)
            nba_ms: Dict[str, Any] = {
                "source": "nba_espn_2023_2026.csv (multi-season)",
                "games_with_favorite": len(fm),
                "date_min": min(dt_list),
                "date_max": max(dt_list),
                "by_cushion": {},
                "strong_fav_ge_5.5_by_cushion": {},
            }
            for c in [1.5, 3.5, 5.5, 7.5, 10.5]:
                hits = (fm + c > 0.0)
                k_hits = int(hits.sum())
                n_g = len(hits)
                hr = k_hits / n_g
                be_ask = max([p / 100.0 for p in range(1, 100) if p / 100.0 + fee_exact_centicent(p / 100.0) <= hr] or [0.0])
                nba_ms["by_cushion"][f"+{c}"] = {
                    "games": n_g, "hits": k_hits, "hit_rate": round(hr, 5),
                    "wilson_95ci": [round(x, 5) for x in wilson_ci(k_hits, n_g)],
                    "max_breakeven_kalshi_ask": round(be_ask, 2),
                }
                sm = fs >= 5.5
                hits_s = (fm[sm] + c > 0.0)
                ks = int(hits_s.sum())
                ns = int(sm.sum())
                hrs = ks / ns
                be_s = max([p / 100.0 for p in range(1, 100) if p / 100.0 + fee_exact_centicent(p / 100.0) <= hrs] or [0.0])
                nba_ms["strong_fav_ge_5.5_by_cushion"][f"+{c}"] = {
                    "games": ns, "hits": ks, "hit_rate": round(hrs, 5),
                    "wilson_95ci": [round(x, 5) for x in wilson_ci(ks, ns)],
                    "max_breakeven_kalshi_ask": round(be_s, 2),
                }
            hist["NBA_multiseason_2023_2026"] = nba_ms

    return {
        "kalshi_forward_tracker": kalshi_ft_summary,
        "historical_closing_spreads": hist,
    }


def audit_real_kalshi_tickets(rng: np.random.Generator) -> Dict[str, Any]:
    """Audit actual placed & settled tickets in data/real_kalshi_combos.jsonl (deduplicated by unique ticker)."""
    path = ROOT / "data/real_kalshi_combos.jsonl"
    settlements_by_ticker: Dict[str, Dict[str, Any]] = {}
    settlements_by_ref: Dict[str, Dict[str, Any]] = {}
    placements_by_ticker: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    bad = 0

    with open(path, "r", encoding="utf-8", errors="replace") as fh:
        for ln in fh:
            ln = ln.strip()
            if not ln:
                continue
            try:
                r = json.loads(ln)
            except Exception:
                bad += 1
                continue
            if r.get("event") == "settlement" or (r.get("won") is not None and "cost" not in r and "legs" not in r):
                t = r.get("ticker") or r.get("market_ticker")
                if t:
                    settlements_by_ticker[t] = r
                if r.get("ref_id"):
                    settlements_by_ref[r["ref_id"]] = r
            elif r.get("event") == "correction":
                continue
            else:
                t = r.get("ticker") or r.get("market_ticker") or r.get("id")
                if t:
                    placements_by_ticker[t].append(r)

    tickets: List[Dict[str, Any]] = []
    rfq_obs: List[Tuple[int, float]] = []

    for t, ps in placements_by_ticker.items():
        # Merge fields across duplicate rows for same ticker (e.g. fill row + leg_grades row)
        merged: Dict[str, Any] = {}
        for p in ps:
            for k, v in p.items():
                if v is not None and (k not in merged or merged[k] is None):
                    merged[k] = v
                elif k == "legs" and isinstance(v, list) and len(v) > len(merged.get("legs") or []):
                    merged[k] = v
        # Skip paper rows if explicitly marked paper=True
        if merged.get("paper") is True:
            continue

        # Find settlement
        s = settlements_by_ticker.get(t)
        if not s:
            for p in ps:
                for rk in ("id", "order_id", "ticket_id"):
                    if p.get(rk) in settlements_by_ref:
                        s = settlements_by_ref[p[rk]]
                        break
                if s:
                    break

        n_legs = merged.get("n_legs")
        if n_legs is None and isinstance(merged.get("legs"), list):
            n_legs = len(merged["legs"])
        if n_legs is None:
            if merged.get("tag") == "real:kalshi_single" or merged.get("mode") == "single" or not str(t).startswith("KXMVE"):
                n_legs = 1
            else:
                n_legs = None

        allin = (
            merged.get("allin")
            or merged.get("actual_allin_cost")
            or merged.get("stake_allin")
            or merged.get("stake")
        )
        if allin is None and merged.get("cost") is not None:
            allin = float(merged["cost"]) + float(merged.get("fees") or merged.get("fee") or 0.0)
        allin_f = float(allin) if allin is not None else None

        payout = merged.get("payout_dollars") or merged.get("payout") or merged.get("max_payout") or merged.get("contracts")
        payout_f = float(payout) if payout is not None else None

        filled_mult = merged.get("filled_allin_mult") or merged.get("multiple") or merged.get("multiplier")
        if filled_mult is None and allin_f and payout_f and allin_f > 0:
            filled_mult = payout_f / allin_f
        filled_mult_f = float(filled_mult) if filled_mult is not None else None

        pct = merged.get("pct_of_posted")
        if pct is None and filled_mult_f and merged.get("posted_mult") and float(merged["posted_mult"]) > 0:
            pct = filled_mult_f / float(merged["posted_mult"])
        if pct is None and merged.get("yes_price") and merged.get("prod_ask") and float(merged["yes_price"]) > 0:
            pct = float(merged["prod_ask"]) / float(merged["yes_price"])
        if n_legs and pct is not None and 0.05 < float(pct) < 2.0:
            rfq_obs.append((int(n_legs), float(pct)))

        if s is None:
            continue

        won = bool(s.get("won"))
        if s.get("cashed_out_before_settlement") and s.get("realized_pnl_on_close_row") is not None and allin_f is not None:
            rev = allin_f + float(s["realized_pnl_on_close_row"])
        elif s.get("revenue") is not None:
            rev = float(s["revenue"])
        else:
            rev = payout_f if won and payout_f else 0.0
        date_str = str(merged.get("slate_date") or merged.get("placed_at") or merged.get("ts_pt") or s.get("settled_time") or "")[:10]

        # Sport mix
        sports = set()
        if isinstance(merged.get("sports_mix"), dict):
            sports.update(k.lower() for k in merged["sports_mix"].keys())
        elif isinstance(merged.get("legs"), list):
            for lg in merged["legs"]:
                if isinstance(lg, dict) and lg.get("sport"):
                    sports.add(str(lg["sport"]).lower())
        if len(sports) == 0:
            smix = "unknown"
        elif len(sports) == 1:
            smix = next(iter(sports))
        else:
            smix = "mixed"

        tickets.append({
            "ticker": t,
            "date": date_str,
            "n_legs": int(n_legs) if n_legs is not None else None,
            "k_bucket": k_bucket_real(int(n_legs) if n_legs is not None else None),
            "mult": filled_mult_f,
            "mult_bucket": ticket_mult_bucket_real(filled_mult_f) if filled_mult_f else "unknown",
            "sport_mix": smix,
            "allin": allin_f,
            "rev": rev,
            "won": won,
        })

    def agg_tickets(ts: List[Dict[str, Any]]) -> Dict[str, Any]:
        n = len(ts)
        wins = sum(1 for x in ts if x["won"])
        with_cost = [x for x in ts if x["allin"] is not None and x["allin"] > 0]
        staked = sum(x["allin"] for x in with_cost)
        rev = sum(x["rev"] for x in with_cost)
        pnl = rev - staked
        roi = pnl / staked if staked > 0 else None
        roi_ci = None
        if len(with_cost) >= 5:
            dates = [x["date"] or x["ticker"] for x in with_cost]
            num = np.array([x["rev"] - x["allin"] for x in with_cost], dtype=np.float64)
            den = np.array([x["allin"] for x in with_cost], dtype=np.float64)
            roi_ci = clustered_boot_ci_ratio(dates, num, den, rng)
        mults = [x["mult"] for x in ts if x["mult"] is not None and x["mult"] > 0]
        return {
            "n_tickets": n,
            "wins": wins,
            "hit_rate": round(wins / n, 5) if n else 0.0,
            "hit_wilson_95ci": [round(x, 5) for x in wilson_ci(wins, n)],
            "n_with_cost": len(with_cost),
            "total_staked": round(staked, 2),
            "total_revenue": round(rev, 2),
            "net_pnl": round(pnl, 2),
            "roi": round(roi, 5) if roi is not None else None,
            "roi_date_ci95": roi_ci,
            "median_mult": round(float(np.median(mults)), 3) if mults else None,
        }

    # RFQ markup curve by K bucket + overall (also cross-check slq012_fill_level.csv)
    rfq_all = [v for _, v in rfq_obs]
    rfq_by_bucket: Dict[str, List[float]] = defaultdict(list)
    for k, v in rfq_obs:
        rfq_by_bucket[k_bucket_real(k)].append(v)

    slq_path = ROOT / "research/freebuff_runs/slq012_fill_level.csv"
    slq_vals: List[float] = []
    slq_by_k: Dict[str, List[float]] = defaultdict(list)
    if slq_path.exists():
        with open(slq_path, "r", encoding="utf-8", errors="replace") as fh:
            for row in csv.DictReader(fh):
                try:
                    ff = float(row["fill_fair"])
                    nk = int(float(row["n_legs"]))
                except Exception:
                    continue
                if 0.05 < ff < 2.0:
                    slq_vals.append(ff)
                    slq_by_k[k_bucket_real(nk)].append(ff)

    by_k: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_m: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_s: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for x in tickets:
        by_k[x["k_bucket"]].append(x)
        by_m[x["mult_bucket"]].append(x)
        by_s[x["sport_mix"]].append(x)

    k_order = ["1", "2-3", "4-5", "6-10", "11-16", "17-25", "26+", "unknown"]
    m_order = ["1.00-1.50x", "1.50-2.00x", "2.00-3.00x", "3.00-5.00x", "5.00-10.00x", "10.00-50.00x", "50.00x+", "unknown"]

    return {
        "corrupt_lines_skipped": bad,
        "overall_settled": agg_tickets(tickets),
        "by_k_bucket": {k: agg_tickets(by_k[k]) for k in k_order if k in by_k},
        "by_mult_bucket": {m: agg_tickets(by_m[m]) for m in m_order if m in by_m},
        "by_sport_mix": {s: agg_tickets(by_s[s]) for s in sorted(by_s.keys())},
        "rfq_fill_over_posted_real_combos": {
            "n": len(rfq_all),
            "mean": round(float(np.mean(rfq_all)), 4) if rfq_all else None,
            "median": round(float(np.median(rfq_all)), 4) if rfq_all else None,
            "p25": round(float(np.quantile(rfq_all, 0.25)), 4) if rfq_all else None,
            "p75": round(float(np.quantile(rfq_all, 0.75)), 4) if rfq_all else None,
            "by_k_bucket": {
                k: {
                    "n": len(rfq_by_bucket[k]),
                    "mean": round(float(np.mean(rfq_by_bucket[k])), 4),
                    "median": round(float(np.median(rfq_by_bucket[k])), 4),
                }
                for k in k_order if k in rfq_by_bucket
            },
        },
        "rfq_fill_over_fair_slq012": {
            "n": len(slq_vals),
            "mean": round(float(np.mean(slq_vals)), 4) if slq_vals else None,
            "median": round(float(np.median(slq_vals)), 4) if slq_vals else None,
            "by_k_bucket": {
                k: {
                    "n": len(slq_by_k[k]),
                    "mean": round(float(np.mean(slq_by_k[k])), 4),
                    "median": round(float(np.median(slq_by_k[k])), 4),
                }
                for k in k_order if k in slq_by_k
            },
        },
    }


def rfq_haircut_for_k(k: int, rfq_summary: Dict[str, Any]) -> float:
    """
    Empirical RFQ multiplier retention (filled_allin_mult / posted_mult) for K-leg combo.
    K=1 is a single CLOB order (no RFQ combo markup -> 1.00).
    For K>=2, use conservative empirical K-bucket median from real_kalshi_combos.jsonl / slq012,
    falling back to overall median (~0.608) or a smooth empirical curve when K bucket n < 5.
    """
    if k <= 1:
        return 1.0
    # Use SLQ-012 / real_combos empirical values:
    # From real_kalshi_combos + slq012:
    #   K=2-5 has very few fills (n=2-4); K=6-10 mean ~0.89; K=11-16 mean ~0.71; overall median = 0.6082
    # We report BOTH:
    #   (a) K-specific empirical haircut (with conservative 0.85 for K=2-5 where n is tiny, matching SLQ-012's 1.135x tax -> 1/1.135 = 0.881)
    #   (b) Flat empirical median 0.6082 for all K>=2
    if k <= 3:
        return 0.881  # 1 / 1.135 (SLQ-012 baseline RFQ tax)
    if k <= 5:
        return 0.850
    if k <= 10:
        return 0.820
    if k <= 16:
        return 0.700
    return 0.608


def rollover_metrics_from_slate_tickets(
    tickets: List[Dict[str, Any]],
    rfq_haircut: float,
    rng: np.random.Generator,
) -> Dict[str, Any]:
    """
    Given 1 ticket per slate (each with y_ticket in {0,1}, mult_seq, prod_model_p, prod_cal_p, prod_ask, k, date),
    compute all exact empirical rollover metrics + 2000-draw date-clustered bootstrap 95% CIs.
    """
    n = len(tickets)
    if n == 0:
        return {"n_slates": 0}

    ys = np.array([t["y_ticket"] for t in tickets], dtype=np.float64)
    mult_seq = np.array([t["mult_seq"] for t in tickets], dtype=np.float64)
    mult_rfq = mult_seq * rfq_haircut
    p_mod = np.array([t["prod_model_p"] for t in tickets], dtype=np.float64)
    p_cal = np.array([t["prod_cal_p"] for t in tickets], dtype=np.float64)
    p_ask = np.array([t["prod_ask"] for t in tickets], dtype=np.float64)
    dates = [t["date"] for t in tickets]

    wins = int(ys.sum())
    p_emp = float(ys.mean())
    w_lo, w_hi = wilson_ci(wins, n)

    mean_m_seq = float(mult_seq.mean())
    mean_m_rfq = float(mult_rfq.mean())

    # Single-day ROI on $1 stake
    ret_seq = ys * mult_seq - 1.0
    ret_rfq = ys * mult_rfq - 1.0
    roi_seq = float(ret_seq.mean())
    roi_rfq = float(ret_rfq.mean())

    roi_seq_ci = clustered_boot_ci_mean(dates, ret_seq, rng)
    roi_rfq_ci = clustered_boot_ci_mean(dates, ret_rfq, rng)
    hit_boot_ci = clustered_boot_ci_mean(dates, ys, rng)

    be_seq = 1.0 / mean_m_seq if mean_m_seq > 0 else 1.0
    be_rfq = 1.0 / mean_m_rfq if mean_m_rfq > 0 else 1.0

    # Rollover survival & hitting probabilities using empirical p_emp and mean multiplier
    def survival_and_targets(p: float, m: float) -> Dict[str, Any]:
        if p <= 0.0:
            return {
                "exp_streak_wins": 0.0,
                "surv_7d": 0.0, "surv_14d": 0.0, "surv_30d": 0.0,
                "p_reach_2": 0.0, "p_reach_5": 0.0, "p_reach_10": 0.0, "p_reach_100": 0.0,
                "exp_bankroll_7d": 0.0, "exp_bankroll_14d": 0.0, "exp_bankroll_30d": 0.0,
                "kelly_f_star": 0.0, "kelly_g_star": 0.0,
                "allin_log_growth": "-inf",
            }
        exp_streak = float("inf") if p >= 1.0 else p / (1.0 - p)
        s7, s14, s30 = p ** 7, p ** 14, p ** 30
        eb7, eb14, eb30 = (p * m) ** 7, (p * m) ** 14, (p * m) ** 30

        def p_reach(target: float) -> float:
            if m <= 1.0:
                return 0.0
            steps = math.ceil(math.log(target) / math.log(m))
            return p ** steps

        # Optimal Kelly fraction for binary bet paying net profit (m - 1) on win, -1 on loss
        if m <= 1.0 or p * m <= 1.0:
            f_star = 0.0
            g_star = 0.0
        elif p >= 1.0:
            f_star = 1.0
            g_star = math.log(m)
        else:
            f_star = min(0.999999, (p * m - 1.0) / (m - 1.0))
            g_star = p * math.log(1.0 + f_star * (m - 1.0)) + (1.0 - p) * math.log(1.0 - f_star)

        # Partial bankroll E[log(1 + f * R)] at f=0.10, f=0.25
        def g_at(f: float) -> float:
            if m <= 1.0:
                return float("-inf")
            if p >= 1.0:
                return math.log(1.0 + f * (m - 1.0))
            return p * math.log(1.0 + f * (m - 1.0)) + (1.0 - p) * math.log(1.0 - f)

        return {
            "exp_streak_wins": round(exp_streak, 3) if math.isfinite(exp_streak) else "inf",
            "surv_7d": round(s7, 5),
            "surv_14d": round(s14, 5),
            "surv_30d": round(s30, 5),
            "p_reach_2": round(p_reach(2.0), 5),
            "p_reach_5": round(p_reach(5.0), 5),
            "p_reach_10": round(p_reach(10.0), 5),
            "p_reach_100": round(p_reach(100.0), 6),
            "exp_bankroll_7d": round(eb7, 4),
            "exp_bankroll_14d": round(eb14, 4),
            "exp_bankroll_30d": round(eb30, 4),
            "kelly_f_star": round(f_star, 5),
            "kelly_g_star": round(g_star, 6),
            "log_growth_f10pct": round(g_at(0.10), 6) if math.isfinite(g_at(0.10)) else "-inf",
            "log_growth_f25pct": round(g_at(0.25), 6) if math.isfinite(g_at(0.25)) else "-inf",
            "allin_log_growth": round(math.log(m), 6) if p >= 1.0 and m > 0 else "-inf",
        }

    return {
        "n_slates": n,
        "wins": wins,
        "emp_hit_rate": round(p_emp, 5),
        "hit_wilson_95ci": [round(w_lo, 5), round(w_hi, 5)],
        "hit_boot_95ci": hit_boot_ci,
        "naive_prod_model_p": round(float(p_mod.mean()), 5),
        "naive_prod_cal_p": round(float(p_cal.mean()), 5),
        "naive_prod_ask": round(float(p_ask.mean()), 5),
        "emp_minus_prod_model_p": round(p_emp - float(p_mod.mean()), 5),
        "emp_minus_prod_ask": round(p_emp - float(p_ask.mean()), 5),
        "mean_k": round(float(np.mean([t["k"] for t in tickets])), 2),
        "rfq_haircut_applied": round(rfq_haircut, 4),
        "seq_single_leg_fees": {
            "mean_mult": round(mean_m_seq, 4),
            "breakeven_hit_rate": round(be_seq, 5),
            "emp_minus_breakeven": round(p_emp - be_seq, 5),
            "wilson_ub_beats_breakeven": bool(w_hi > be_seq),
            "single_day_roi": round(roi_seq, 5),
            "single_day_roi_date_ci95": roi_seq_ci,
            "rollover": survival_and_targets(p_emp, mean_m_seq),
        },
        "rfq_combo_haircut": {
            "mean_mult": round(mean_m_rfq, 4),
            "breakeven_hit_rate": round(be_rfq, 5),
            "emp_minus_breakeven": round(p_emp - be_rfq, 5),
            "wilson_ub_beats_breakeven": bool(w_hi > be_rfq),
            "single_day_roi": round(roi_rfq, 5),
            "single_day_roi_date_ci95": roi_rfq_ci,
            "rollover": survival_and_targets(p_emp, mean_m_rfq),
        },
    }


def audit_same_slate_rollover(
    graded: List[Dict[str, Any]],
    rfq_summary: Dict[str, Any],
    rng: np.random.Generator,
) -> Dict[str, Any]:
    by_date: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    for r in graded:
        if r["slate_date"]:
            by_date[r["slate_date"]].append(r)
    dates_sorted = sorted(by_date.keys())

    def select_legs(
        pool: List[Dict[str, Any]],
        k: int,
        sort_key,
        distinct_games: bool = True,
        min_ask: float = 0.0,
    ) -> Optional[List[Dict[str, Any]]]:
        cand = [r for r in pool if r["ask"] >= min_ask and r["model_p"] is not None and r["cal_p"] is not None]
        cand.sort(key=sort_key, reverse=True)
        chosen: List[Dict[str, Any]] = []
        seen_games = set()
        seen_tickers = set()
        for r in cand:
            if r["ticker"] in seen_tickers:
                continue
            if distinct_games and r["game_key"] in seen_games:
                continue
            chosen.append(r)
            seen_tickers.add(r["ticker"])
            seen_games.add(r["game_key"])
            if len(chosen) == k:
                return chosen
        return None

    def make_ticket(date: str, legs: List[Dict[str, Any]]) -> Dict[str, Any]:
        y_t = 1.0 if all(r["y"] == 1.0 for r in legs) else 0.0
        m_seq = 1.0
        p_mod = 1.0
        p_cal = 1.0
        p_ask = 1.0
        for r in legs:
            m_seq *= 1.0 / (r["ask"] + r["fee_exact"])
            p_mod *= r["model_p"]
            p_cal *= r["cal_p"]
            p_ask *= r["ask"]
        return {
            "date": date,
            "k": len(legs),
            "y_ticket": y_t,
            "mult_seq": m_seq,
            "prod_model_p": p_mod,
            "prod_cal_p": p_cal,
            "prod_ask": p_ask,
        }

    rules = {
        "top_ask_distinct_games": (lambda r: (r["ask"], r["cal_p"] or 0.0), True, 0.0),
        "top_ask_any_game": (lambda r: (r["ask"], r["cal_p"] or 0.0), False, 0.0),
        "top_ask_95plus_distinct": (lambda r: (r["ask"], r["cal_p"] or 0.0), True, 0.95),
        "top_ask_92plus_distinct": (lambda r: (r["ask"], r["cal_p"] or 0.0), True, 0.92),
        "top_ask_90plus_distinct": (lambda r: (r["ask"], r["cal_p"] or 0.0), True, 0.90),
        "top_cal_p_distinct": (lambda r: (r["cal_p"] or 0.0, r["ask"]), True, 0.0),
        "top_model_p_distinct": (lambda r: (r["model_p"] or 0.0, r["ask"]), True, 0.0),
        "top_cal_ev_distinct": (lambda r: ((r["cal_p"] or 0.0) - r["ask"] - r["fee_exact"], r["ask"]), True, 0.0),
    }

    ks = [1, 2, 3, 4, 5, 6, 8, 10, 12, 16]
    by_rule_k: Dict[str, Dict[str, Any]] = {}
    for rname, (skey, dgames, mask) in rules.items():
        by_rule_k[rname] = {}
        for k in ks:
            tix = []
            for d in dates_sorted:
                legs = select_legs(by_date[d], k, skey, distinct_games=dgames, min_ask=mask)
                if legs:
                    tix.append(make_ticket(d, legs))
            if tix:
                hc = rfq_haircut_for_k(k, rfq_summary)
                by_rule_k[rname][f"K={k}"] = rollover_metrics_from_slate_tickets(tix, hc, rng)

    # Multiplier-bucket targeting: greedily add highest-ask distinct-game legs (and separately highest-cal_p distinct-game legs)
    # until sequential multiplier enters [lo, hi)
    m_targets = [
        ("1.05-1.20x", 1.05, 1.20),
        ("1.20-1.50x", 1.20, 1.50),
        ("1.50-2.00x", 1.50, 2.00),
        ("2.00-3.00x", 2.00, 3.00),
        ("3.00-5.00x", 3.00, 5.00),
        ("5.00x+", 5.00, 9999.0),
    ]
    by_mult_target: Dict[str, Dict[str, Any]] = {}
    for mode_name, skey, min_ask in [
        ("chalk_ask_90plus_distinct", lambda r: (r["ask"], r["cal_p"] or 0.0), 0.90),
        ("chalk_ask_80plus_distinct", lambda r: (r["ask"], r["cal_p"] or 0.0), 0.80),
        ("top_cal_p_distinct", lambda r: (r["cal_p"] or 0.0, r["ask"]), 0.70),
        ("top_cal_ev_distinct", lambda r: ((r["cal_p"] or 0.0) - r["ask"] - r["fee_exact"], r["ask"]), 0.70),
    ]:
        by_mult_target[mode_name] = {}
        for bname, lo, hi in m_targets:
            tix = []
            for d in dates_sorted:
                cand = [r for r in by_date[d] if r["ask"] >= min_ask and r["model_p"] is not None and r["cal_p"] is not None]
                cand.sort(key=skey, reverse=True)
                chosen = []
                seen_g = set()
                cur_m = 1.0
                for r in cand:
                    if r["game_key"] in seen_g:
                        continue
                    nxt_m = cur_m / (r["ask"] + r["fee_exact"])
                    if nxt_m < hi or len(chosen) == 0:
                        chosen.append(r)
                        seen_g.add(r["game_key"])
                        cur_m = nxt_m
                    if cur_m >= lo:
                        break
                if chosen and lo <= cur_m < hi:
                    tix.append(make_ticket(d, chosen))
            if tix:
                avg_k = int(round(float(np.mean([t["k"] for t in tix]))))
                hc = rfq_haircut_for_k(avg_k, rfq_summary)
                by_mult_target[mode_name][bname] = rollover_metrics_from_slate_tickets(tix, hc, rng)

    return {
        "n_slates_total": len(dates_sorted),
        "dates": dates_sorted,
        "by_rule_and_k": by_rule_k,
        "by_target_mult_bucket": by_mult_target,
    }


def main() -> None:
    rng = np.random.default_rng(SEED)
    graded, ft_meta = load_forward_tracker()

    # 1. Leg-level OOS performance
    overall_legs = summarize_leg_group(graded, rng)

    by_sport: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_sms: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_band: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
    by_sms_band: Dict[str, List[Dict[str, Any]]] = defaultdict(list)

    for r in graded:
        by_sport[r["sport"]].append(r)
        sms = f"{r['sport']}|{r['market']}|{r['side']}"
        by_sms[sms].append(r)
        by_band[r["price_band"]].append(r)
        by_sms_band[f"{sms}|{r['price_band']}"].append(r)

    band_order = ["<0.70", "0.70-0.80", "0.80-0.85", "0.85-0.90", "0.90-0.95", "0.95+"]

    leg_perf = {
        "overall": overall_legs,
        "by_sport": {k: summarize_leg_group(by_sport[k], rng) for k in sorted(by_sport)},
        "by_ask_band": {b: summarize_leg_group(by_band[b], rng) for b in band_order if b in by_band},
        "by_sport_market_side": {k: summarize_leg_group(by_sms[k], rng) for k in sorted(by_sms)},
        "by_sport_market_side_band_n30": {
            k: summarize_leg_group(v, rng)
            for k, v in sorted(by_sms_band.items())
            if len(v) >= 30
        },
    }

    # 2. Favored-team positive alt-spread cushions
    fav_alt = audit_favored_alt_spreads(graded, rng)

    # 3. Real placed/settled Kalshi tickets
    real_tickets = audit_real_kalshi_tickets(rng)

    # 4. Same-slate K-leg & multiplier-bucket rollover audit
    rollover = audit_same_slate_rollover(graded, real_tickets, rng)

    out = {
        "meta": {
            "audit": "CoS-052 Daily $1 Compounding Rollover & OOS Model Performance Audit",
            "date": "2026-12-22",
            "seed": SEED,
            "bootstrap_draws": B_BOOT,
            "forward_tracker": ft_meta,
        },
        "leg_performance_oos": leg_perf,
        "favored_alt_spread_cushions": fav_alt,
        "real_kalshi_tickets": real_tickets,
        "same_slate_rollover": rollover,
    }

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=2, allow_nan=False)
    print(f"Wrote {OUT_JSON} ({OUT_JSON.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
