#!/usr/bin/env python3
"""FBQ-814 (v3): NCAAB live 2H cushion boosters (state-only + 5-date price snapshot).

Read-only analysis. Writes only the untracked FBQ-814 JSON/MD/CSV artifacts under
research/freebuff_runs/. No SQLite writes/reads, no bets/RFQs, no live wiring.
"""
from __future__ import annotations

import bisect
import csv
import glob
import gzip
import json
import math
import os
import subprocess
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import brier_score_loss, log_loss
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ET = ZoneInfo("America/New_York")
UTC = timezone.utc
BASE = "/workspace/master-betting"
CAP = f"{BASE}/research/live_game/capture"
OUT_JSON = f"{BASE}/research/freebuff_runs/fbq814_ee_t3_ncaab_live_second_half_cushion_state_only.json"
OUT_MD = f"{BASE}/research/freebuff_runs/fbq814_ee_t3_ncaab_live_second_half_cushion_state_only.md"
OUT_CSV = f"{BASE}/research/freebuff_runs/fbq814_ee_t3_ncaab_live_second_half_cushion_state_only_preds.csv"
OUT_PY = f"{BASE}/research/freebuff_runs/fbq814_ee_t3_ncaab_live_second_half_cushion_state_only.py"

FWD = f"{BASE}/research/live_game/ncaab_forward/forward_score_rows.jsonl.gz"
CANDLE_DIR = f"{BASE}/research/live_game/ncaab_forward/kalshi_hist/candles"
FEAT = f"{BASE}/research/freebuff_runs/fs_ncaab_features.parquet"
LEGS_PATH = f"{BASE}/research/freebuff_runs/fs_parlay_legs.parquet"
QTL = f"{BASE}/research/model_continuous/quote_time_log/log/*.parquet"
RESULTS = f"{BASE}/research/forward_tracker/results.jsonl"
SHADOW_SIM = f"{BASE}/research/freebuff_runs/fbq404_work/shadow_sim.parquet"


def assert_untracked(path: str) -> None:
    rel = os.path.relpath(path, BASE)
    r = subprocess.run(
        ["git", "ls-files", "--error-unmatch", rel],
        cwd=BASE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )
    if r.returncode == 0:
        raise SystemExit(f"NO-OVERWRITE GUARD: {rel} is git-tracked")


for _out in (OUT_JSON, OUT_MD, OUT_CSV):
    assert_untracked(_out)


def parse_iso(s):
    if not s:
        return None
    try:
        d = datetime.fromisoformat(str(s).replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=UTC)
        return d.astimezone(UTC)
    except Exception:
        return None


def fee_contract(p: float) -> float:
    """Exact Kalshi-style ceil taker fee in dollars per contract for price p."""
    return math.ceil(7.0 * p * (1.0 - p) - 1e-12) / 100.0


def wilson_ci(k: int, n: int, z: float = 1.96):
    if n <= 0:
        return None, None
    p = k / n
    den = 1.0 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt((p * (1 - p) + z * z / (4 * n)) / n) / den
    return max(0.0, center - half), min(1.0, center + half)


def norm_sf(z: float) -> float:
    return 0.5 * math.erfc(abs(z) / math.sqrt(2.0))


def bh_q(pvals):
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [1.0] * m
    prev = 1.0
    for rank in range(m, 0, -1):
        idx = order[rank - 1]
        prev = min(prev, pvals[idx] * m / rank)
        q[idx] = min(prev, 1.0)
    return q


def holm_q(pvals):
    m = len(pvals)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda i: pvals[i])
    q = [1.0] * m
    prev = 0.0
    for rank, idx in enumerate(order, start=1):
        prev = max(prev, pvals[idx] * (m - rank + 1))
        q[idx] = min(prev, 1.0)
    return q


# ---------------------------------------------------------------------------
# 1) Scoreboard capture: 2H state-only records, lock-in, blowup proxy
# ---------------------------------------------------------------------------
def load_capture():
    files = sorted(glob.glob(f"{CAP}/2026-12-*.jsonl"))
    rows = []
    bad = 0
    for p in files:
        with open(p, errors="ignore") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    o = json.loads(line)
                except Exception:
                    bad += 1
                    continue
                if (o.get("league") or "").lower() != "ncaab":
                    continue
                rows.append(o)
    by_game = defaultdict(list)
    for o in rows:
        by_game[o.get("event_id")].append(o)

    games = {}
    for gid, evs in by_game.items():
        evs2 = []
        for e in evs:
            ts = parse_iso(e.get("fetched_at")) or parse_iso(e.get("start_utc"))
            if ts is not None:
                evs2.append((ts, e))
        evs2.sort(key=lambda x: x[0])
        if not evs2:
            continue
        final_row = None
        for _, e in evs2:
            if e.get("is_final"):
                final_row = e
        start = parse_iso(evs2[0][1].get("start_utc")) or evs2[0][0]
        slate_et = start.astimezone(ET).date().isoformat() if start else None
        games[gid] = {
            "gid": gid,
            "slate_et": slate_et,
            "home": evs2[-1][1].get("home_abbr") or evs2[-1][1].get("home"),
            "away": evs2[-1][1].get("away_abbr") or evs2[-1][1].get("away"),
            "final": final_row,
            "events": evs2,
        }
    return files, rows, bad, games


FILES, CAP_ROWS, BAD_JSON, GAMES = load_capture()
FINAL_GAMES = {g: v for g, v in GAMES.items() if v["final"] is not None}
print(f"capture files={len(FILES)} rows={len(CAP_ROWS)} bad={BAD_JSON} games={len(GAMES)} final={len(FINAL_GAMES)}")

# Cross-check capture finals against fs_ncaab_features (overlap only).
FEAT_DF = pd.read_parquet(FEAT)
FEAT_IDX = FEAT_DF.set_index("game_id")
cap_overlap = 0
score_mismatch = 0
for gid, g in FINAL_GAMES.items():
    try:
        gid_i = int(gid)
    except Exception:
        continue
    if gid_i not in FEAT_IDX.index:
        continue
    row = FEAT_IDX.loc[gid_i]
    if isinstance(row, pd.DataFrame):
        row = row.iloc[0]
    cap_overlap += 1
    if pd.isna(row["home_score"]) or pd.isna(row["away_score"]):
        continue
    fr = g["final"]
    if int(row["home_score"]) != int(fr.get("home_score") or 0) or int(row["away_score"]) != int(fr.get("away_score") or 0):
        score_mismatch += 1


def build_state_records(games):
    records = []
    game_2h = {}
    for gid, g in games.items():
        fin = g["final"]
        fin_home = int(fin.get("home_score") or 0)
        fin_away = int(fin.get("away_score") or 0)
        fin_margin = fin_home - fin_away
        fin_total = fin_home + fin_away
        fin_leader = "home" if fin_margin > 0 else ("away" if fin_margin < 0 else "tie")
        ended_in_ot = int(fin.get("period") or 0) > 2
        evs = g["events"]
        best_home_marg = None
        best_away_marg = None
        hist_ts = []
        hist_m = []
        hist_t = []
        seen_buckets = set()
        p2_events = []
        for ts, e in evs:
            try:
                hs = int(e.get("home_score"))
                aw = int(e.get("away_score"))
            except Exception:
                continue
            m = hs - aw
            best_home_marg = m if best_home_marg is None else max(best_home_marg, m)
            best_away_marg = -m if best_away_marg is None else max(best_away_marg, -m)
            hist_ts.append(ts)
            hist_m.append(m)
            hist_t.append(hs + aw)
            period = e.get("period")
            try:
                sec_rem = float(e.get("sec_remaining"))
            except Exception:
                continue
            if period == 2 and 0 <= sec_rem <= 1200:
                p2_events.append((sec_rem, hs, aw, ts))
                bucket = int(sec_rem // 60)
                if bucket in seen_buckets:
                    continue
                seen_buckets.add(bucket)
                total = hs + aw
                margin = m
                abs_margin = abs(margin)
                leader = "home" if margin > 0 else ("away" if margin < 0 else "tie")
                leader_won = (fin_leader == leader) if leader != "tie" else (fin_leader == "tie")
                elapsed = 2400.0 - sec_rem
                pace = (total / (elapsed / 60.0)) if elapsed > 0 else None
                proj_total = (total * 2400.0 / elapsed) if elapsed > 0 else None
                under_vs_proj = (fin_total <= proj_total) if proj_total is not None else None
                remaining_scored = fin_total - total
                exp_remaining = (pace * (sec_rem / 60.0)) if pace is not None else None
                overrun = (remaining_scored - exp_remaining) if exp_remaining is not None else None
                if leader == "home" and best_home_marg is not None:
                    erosion = best_home_marg - margin
                elif leader == "away" and best_away_marg is not None:
                    erosion = best_away_marg - abs_margin
                else:
                    erosion = None
                slope_5min = None
                target = ts - timedelta(seconds=300)
                j = bisect.bisect_right(hist_ts, target) - 1
                if j >= 0:
                    prior_m = hist_m[j]
                    if leader == "home":
                        slope_5min = margin - prior_m
                    elif leader == "away":
                        slope_5min = (-margin) - (-prior_m)
                records.append({
                    "gid": gid, "slate_et": g["slate_et"], "sec_remaining": sec_rem,
                    "min_remaining": sec_rem / 60.0, "bucket_min": bucket,
                    "margin": margin, "abs_margin": abs_margin, "leader": leader,
                    "state_total": total, "fin_total": fin_total, "fin_margin": fin_margin,
                    "leader_won": bool(leader_won), "proj_total": proj_total, "pace": pace,
                    "under_vs_proj": under_vs_proj, "remaining_scored": remaining_scored,
                    "exp_remaining": exp_remaining, "overrun": overrun,
                    "cushion_erosion": erosion, "margin_slope_5min": slope_5min,
                    "ended_in_ot": ended_in_ot,
                })
        game_2h[gid] = {
            "slate_et": g["slate_et"], "events": p2_events, "fin_margin": fin_margin,
            "fin_total": fin_total, "fin_leader": fin_leader, "ended_in_ot": ended_in_ot,
        }
    return records, game_2h


STATE_RECORDS, GAME_2H = build_state_records(FINAL_GAMES)
ALL_DATES = sorted({r["slate_et"] for r in STATE_RECORDS if r["slate_et"]})
print(f"state 2h records={len(STATE_RECORDS)} dates={len(ALL_DATES)}")


def agg_state(subset, label):
    n = len(subset)
    if n == 0:
        return {"cell": label, "n": 0}
    wins = sum(1 for r in subset if r["leader_won"])
    under = [r for r in subset if r["under_vs_proj"] is not None]
    under_k = sum(1 for r in under if r["under_vs_proj"])
    overruns = [r["overrun"] for r in subset if r["overrun"] is not None]
    lo, hi = wilson_ci(wins, n)
    # earliest snapshot per game within the cell (game-dedup sensitivity)
    byg = {}
    for r in subset:
        if r["gid"] not in byg or r["sec_remaining"] > byg[r["gid"]]["sec_remaining"]:
            byg[r["gid"]] = r
    gd = list(byg.values())
    gd_wins = sum(1 for r in gd if r["leader_won"])
    gd_lo, gd_hi = wilson_ci(gd_wins, len(gd))
    return {
        "cell": label, "n": n,
        "games": len({r["gid"] for r in subset}),
        "dates": len({r["slate_et"] for r in subset}),
        "leader_win_rate": wins / n,
        "leader_win_ci95_low": lo, "leader_win_ci95_high": hi,
        "leader_blowup_rate": 1.0 - wins / n,
        "leader_win_rate_game_dedup": (gd_wins / len(gd)) if gd else None,
        "leader_win_ci95_low_game_dedup": gd_lo,
        "leader_win_ci95_high_game_dedup": gd_hi,
        "under_vs_pace_rate": (under_k / len(under)) if under else None,
        "under_ci95_low": (wilson_ci(under_k, len(under))[0] if under else None),
        "under_ci95_high": (wilson_ci(under_k, len(under))[1] if under else None),
        "under_denom": len(under),
        "mean_overrun_pts_vs_pace": (sum(overruns) / len(overruns)) if overruns else None,
        "mean_abs_margin": sum(r["abs_margin"] for r in subset) / n,
        "ot_games": len({r["gid"] for r in subset if r["ended_in_ot"]}),
    }


LOCK_CELLS = []
for min_lo, min_hi, label_t in [(0, 5, "0-5min"), (5, 10, "5-10min"), (10, 15, "10-15min"), (15, 20, "15-20min")]:
    for m_thresh in [5, 8, 10, 12, 15, 20]:
        subset = [r for r in STATE_RECORDS if min_lo <= r["min_remaining"] < min_hi and r["abs_margin"] >= m_thresh]
        a = agg_state(subset, f"2H {label_t} margin>={m_thresh} (leader wins)")
        a["min_remaining_band"] = label_t
        a["margin_thresh"] = m_thresh
        a["type"] = "spread_cushion"
        LOCK_CELLS.append(a)

TOTAL_STATE_CELLS = []
for min_lo, min_hi, label_t in [(0, 5, "0-5min"), (5, 10, "5-10min"), (10, 15, "10-15min")]:
    for m_thresh in [10, 15]:
        for pace_max in [2.8, 3.0, 3.2, None]:
            subset = [r for r in STATE_RECORDS if min_lo <= r["min_remaining"] < min_hi and r["abs_margin"] >= m_thresh]
            if pace_max is not None:
                subset = [r for r in subset if r["pace"] is not None and r["pace"] <= pace_max]
            a = agg_state(subset, f"2H {label_t} margin>={m_thresh} pace<={pace_max} (under_vs_pace)")
            a["min_remaining_band"] = label_t
            a["margin_thresh"] = m_thresh
            a["pace_max"] = pace_max
            a["type"] = "total_cushion_pace"
            TOTAL_STATE_CELLS.append(a)

KEY_LOCK = sorted(
    [c for c in LOCK_CELLS if c["n"] >= 30 and c["margin_thresh"] in (10, 15, 20)],
    key=lambda x: (x["min_remaining_band"], -x["margin_thresh"]),
)
KEY_TOTAL = sorted(
    [c for c in TOTAL_STATE_CELLS if c["n"] >= 30 and c["margin_thresh"] in (10, 15) and c["pace_max"] in (2.8, 3.0, None)],
    key=lambda x: (x["min_remaining_band"], -x["margin_thresh"], str(x["pace_max"])),
)


# ---------------------------------------------------------------------------
# 1b) Intentional-foul / late scoring blowup table by lead bucket
# ---------------------------------------------------------------------------
def build_late_window_table(window_sec: int):
    rows = []
    for gid, g2 in GAME_2H.items():
        evs = sorted([e for e in g2["events"] if e[0] <= window_sec and e[0] >= 0], key=lambda x: -x[0])
        if not evs:
            continue
        sec, hs, aw, ts = evs[0]  # first snapshot at/before window start
        all_p2 = sorted(g2["events"], key=lambda x: -x[0])
        if len(all_p2) < 2:
            continue
        start2 = all_p2[0]
        end2 = all_p2[-1]
        state_total = hs + aw
        margin = hs - aw
        lead = abs(margin)
        leader = "home" if margin > 0 else ("away" if margin < 0 else "tie")
        start_sec, start_hs, start_aw, _ = start2
        end_sec, end_hs, end_aw, _ = end2
        start_total = start_hs + start_aw
        end_total = end_hs + end_aw
        late_pts = end_total - state_total
        late_min = (sec - end_sec) / 60.0
        mid_min = (start_sec - sec) / 60.0
        late_rate = (late_pts / late_min) if late_min > 0 else None
        mid_rate = ((state_total - start_total) / mid_min) if mid_min > 0 else None
        ratio = (late_rate / mid_rate) if (late_rate is not None and mid_rate is not None and mid_rate > 0) else None
        end_margin = end_hs - end_aw
        if leader == "home":
            state_lead_signed = margin
            end_lead_signed = end_margin
            final_lead_signed = g2["fin_margin"]
        elif leader == "away":
            state_lead_signed = -margin
            end_lead_signed = -end_margin
            final_lead_signed = -g2["fin_margin"]
        else:
            state_lead_signed = 0
            end_lead_signed = 0
            final_lead_signed = g2["fin_margin"]
        collapse_final = state_lead_signed - final_lead_signed
        collapse_reg = state_lead_signed - end_lead_signed
        blown_final = bool(leader != "tie" and (
            (leader == "home" and g2["fin_margin"] < 0) or (leader == "away" and g2["fin_margin"] > 0)
        ))
        blown_reg = bool(leader != "tie" and (
            (leader == "home" and end_margin < 0) or (leader == "away" and end_margin > 0)
        ))
        if lead < 5:
            bucket = "0-5"
        elif lead < 10:
            bucket = "5-10"
        elif lead < 15:
            bucket = "10-15"
        else:
            bucket = "15+"
        rows.append({
            "gid": gid, "slate_et": g2["slate_et"], "window_sec": window_sec,
            "lead_bucket": bucket, "lead": lead, "state_total": state_total,
            "late_pts": late_pts, "late_min": late_min, "mid_min": mid_min,
            "late_rate": late_rate, "mid_rate": mid_rate, "ratio": ratio,
            "blown_final": blown_final, "blown_reg": blown_reg,
            "collapse_final": collapse_final, "collapse_reg": collapse_reg,
            "foul_proxy": bool(ratio is not None and ratio > 1.5 and late_pts >= 10),
            "ended_in_ot": g2["ended_in_ot"],
        })
    out = []
    for bucket in ["0-5", "5-10", "10-15", "15+"]:
        sub = [r for r in rows if r["lead_bucket"] == bucket]
        if not sub:
            continue
        ratios = [r["ratio"] for r in sub if r["ratio"] is not None]
        late_rates = [r["late_rate"] for r in sub if r["late_rate"] is not None]
        mid_rates = [r["mid_rate"] for r in sub if r["mid_rate"] is not None]
        n = len(sub)
        gd = {r["gid"]: r for r in sub}
        out.append({
            "window": f"last{window_sec // 60}min",
            "lead_bucket": bucket, "n_games": n,
            "dates": len({r["slate_et"] for r in sub}),
            "blown_lead_rate_final": sum(r["blown_final"] for r in sub) / n,
            "blown_lead_rate_regulation": sum(r["blown_reg"] for r in sub) / n,
            "margin_collapse_ge6_rate_final": sum(r["collapse_final"] >= 6 for r in sub) / n,
            "margin_collapse_ge10_rate_final": sum(r["collapse_final"] >= 10 for r in sub) / n,
            "foul_proxy_rate": sum(r["foul_proxy"] for r in sub) / n,
            "mean_late_minus_mid_rate_ratio": (sum(ratios) / len(ratios)) if ratios else None,
            "median_late_minus_mid_rate_ratio": float(np.median(ratios)) if ratios else None,
            "mean_late_pts_per_min": (sum(late_rates) / len(late_rates)) if late_rates else None,
            "mean_mid2h_pts_per_min": (sum(mid_rates) / len(mid_rates)) if mid_rates else None,
            "n_ot_games": sum(r["ended_in_ot"] for r in sub),
        })
    return out, rows


LATE4_TABLE, LATE4_ROWS = build_late_window_table(240)
LATE2_TABLE, LATE2_ROWS = build_late_window_table(120)


# old-style full-2H vs last-2min proxy for continuity
BLOW_ROWS = []
for gid, g2 in GAME_2H.items():
    evs = sorted(g2["events"], key=lambda x: -x[0])
    if len(evs) < 2:
        continue
    last2 = [e for e in evs if 0 <= e[0] <= 120]
    if len(last2) < 2:
        BLOW_ROWS.append({
            "gid": gid, "slate_et": g2["slate_et"], "pts_last2": None,
            "rate_last2": None, "rate2h": None, "foul_blowup_proxy": False,
        })
        continue
    s0, s1 = sorted(last2, key=lambda x: -x[0])[0], sorted(last2, key=lambda x: -x[0])[-1]
    pts_last2 = (s1[1] + s1[2]) - (s0[1] + s0[2])
    elapsed_window = s0[0] - s1[0]
    rate_last2 = (pts_last2 / (elapsed_window / 60.0)) if elapsed_window > 0 else None
    first2h, last2h = evs[0], evs[-1]
    elapsed2h = first2h[0] - last2h[0]
    pts2h = (last2h[1] + last2h[2]) - (first2h[1] + first2h[2])
    rate2h = (pts2h / (elapsed2h / 60.0)) if elapsed2h > 0 else None
    proxy = bool(rate_last2 is not None and rate2h is not None and rate2h > 0
                 and rate_last2 > rate2h * 1.5 and pts_last2 >= 10)
    BLOW_ROWS.append({
        "gid": gid, "slate_et": g2["slate_et"], "pts_last2": pts_last2,
        "rate_last2": rate_last2, "rate2h": rate2h, "foul_blowup_proxy": proxy,
    })

BLOW_N = len(BLOW_ROWS)
BLOW_FOUL = sum(1 for r in BLOW_ROWS if r["foul_blowup_proxy"])
BLOW_RATES = [r["rate_last2"] for r in BLOW_ROWS if r["rate_last2"] is not None]
BLOW_RATE2H = [r["rate2h"] for r in BLOW_ROWS if r["rate2h"] is not None]
print(f"late4 rows={len(LATE4_ROWS)} late2 rows={len(LATE2_ROWS)} old-style foul proxy={BLOW_FOUL}/{BLOW_N}")


# ---------------------------------------------------------------------------
# 2) NCAAB forward candle panel: TRUE paired YES/NO, derived spread/mid, proper cushion
# ---------------------------------------------------------------------------
def script_phase_forward():
    n_rows_all = 0
    n_rows_candle = 0
    n_rows_stored = 0
    n_rows_candle_p2 = 0
    n_rows_all_p2 = 0
    view_counts = Counter()
    series_counts_all = Counter()
    series_counts_p2 = Counter()
    pt_dates = set()
    et_dates = set()
    pt_et_mismatch = 0
    ticker_date_mismatch = 0
    ticker_date_checked = 0
    n_pairs = 0
    n_pairs_p2 = 0
    n_unpaired = 0
    n_pair_meta_mismatch = 0
    n_y_inconsistent = 0
    spreads_all = []
    spreads_p2 = []
    band_counts = Counter()
    pair_series_counts = Counter()
    p2_state = {}  # (gid,T)->(clock_sec,home,away,period,T)
    legs_raw = []
    pending = {}

    def process_pair(key, y, n):
        nonlocal n_pairs, n_pairs_p2, n_unpaired, n_pair_meta_mismatch, n_y_inconsistent
        nonlocal pt_et_mismatch, ticker_date_mismatch, ticker_date_checked
        if y is None or n is None:
            return
        meta_keys = ["view", "espn_id", "pt_date", "series", "cell", "ticker", "T",
                     "period", "clock_sec", "home_score", "away_score", "line", "team_side"]
        for mk in meta_keys:
            if y.get(mk) != n.get(mk):
                n_pair_meta_mismatch += 1
                break
        try:
            ay = float(y["ask"])
            an = float(n["ask"])
        except Exception:
            return
        if not (0 < ay < 1 and 0 < an < 1):
            return
        yv = int(y["y"])
        nv = int(n["y"])
        if yv + nv != 1:
            n_y_inconsistent += 1
        sp = ay + an - 1.0
        spreads_all.append(sp)
        n_pairs += 1
        series = y.get("series")
        pair_series_counts[series] += 1
        period = y.get("period")
        try:
            T = float(y.get("T"))
            gid = str(y.get("espn_id"))
            pt_date = str(y.get("pt_date"))
            tick = str(y.get("ticker"))
            clock_sec = float(y.get("clock_sec"))
            hs = int(y.get("home_score") or 0)
            aw = int(y.get("away_score") or 0)
        except Exception:
            return
        tags = tick.split("-")
        ticker_date = None
        if len(tags) >= 2 and len(tags[1]) >= 7:
            try:
                ticker_date = datetime.strptime(tags[1][:7], "%y%b%d").date().isoformat()
            except Exception:
                ticker_date = None
        if ticker_date is not None:
            ticker_date_checked += 1
            if ticker_date != pt_date:
                ticker_date_mismatch += 1
        try:
            et_date = datetime.fromtimestamp(T, UTC).astimezone(ET).date().isoformat()
        except Exception:
            et_date = pt_date
        if et_date != pt_date:
            pt_et_mismatch += 1
        pt_dates.add(pt_date)
        et_dates.add(et_date)
        if period == 2:
            n_pairs_p2 += 1
            spreads_p2.append(sp)
            p2_state[(gid, T)] = (clock_sec, hs, aw, period, T)
        line = y.get("line")
        team_side = y.get("team_side")
        cell = y.get("cell")
        elapsed_min = (2400.0 - clock_sec) / 60.0 if period == 2 else None
        state_total = hs + aw
        margin = hs - aw
        proj_total = None
        if period == 2 and (2400.0 - clock_sec) > 0:
            proj_total = state_total * 2400.0 / (2400.0 - clock_sec)
        if period == 2 and series in ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL"):
            for side, row, ask in (("YES", y, ay), ("NO", n, an)):
                if row.get("degenerate"):
                    continue
                if not (0.85 <= ask <= 0.98):
                    continue
                band_counts[(series, side)] += 1
                if sp > 0.05 + 1e-9:
                    continue
                try:
                    team_m = margin if team_side == "home" else -margin
                except Exception:
                    team_m = None
                backed_team = None
                backed_margin = None
                cushion = None
                total_side = None
                raw_cushion = None
                if series == "KXNCAAMBGAME":
                    if team_side not in ("home", "away") or team_m is None:
                        continue
                    if side == "YES":
                        backed_team = team_side
                        backed_margin = team_m
                        cushion = team_m
                    else:
                        backed_team = "away" if team_side == "home" else "home"
                        backed_margin = -team_m
                        cushion = -team_m
                    raw_cushion = cushion
                elif series == "KXNCAAMBSPREAD":
                    if team_side not in ("home", "away") or team_m is None or line is None:
                        continue
                    try:
                        thr = float(line) - 0.5
                    except Exception:
                        continue
                    if side == "YES":
                        backed_team = team_side
                        backed_margin = team_m
                        cushion = team_m - thr
                    else:
                        backed_team = "away" if team_side == "home" else "home"
                        backed_margin = -team_m
                        cushion = thr - team_m
                    raw_cushion = cushion
                else:  # TOTAL
                    if line is None or proj_total is None:
                        continue
                    try:
                        thr = float(line) - 0.5
                    except Exception:
                        continue
                    if side == "YES":
                        total_side = "OVER"
                        cushion = proj_total - thr
                        raw_cushion = state_total - thr
                    else:
                        total_side = "UNDER"
                        cushion = thr - proj_total
                        raw_cushion = thr - state_total
                fee = fee_contract(ask)
                cost = ask + fee
                mid_yes = 0.5 * (ay + (1.0 - an))
                mid_side = mid_yes if side == "YES" else 1.0 - mid_yes
                yv_side = yv if side == "YES" else nv
                net = yv_side - cost
                legs_raw.append({
                    "gid": gid, "slate_et": et_date, "pt_date": pt_date, "T": T,
                    "sec_remaining": clock_sec, "series": series, "cell": cell,
                    "ticker": tick, "line": line, "team_side": team_side, "side": side,
                    "ask": ask, "ask_opp": an if side == "YES" else ay,
                    "spread": sp, "mid": mid_side, "y": yv_side,
                    "degenerate": bool(row.get("degenerate")),
                    "fee": fee, "cost": cost, "net": net, "roi": net / cost,
                    "hit_minus_ask": yv_side - ask,
                    "hit_minus_mid": yv_side - mid_side,
                    "backed_team": backed_team, "backed_margin": backed_margin,
                    "cushion": cushion, "raw_cushion": raw_cushion,
                    "total_side": total_side, "state_total": state_total,
                    "margin": margin, "abs_margin": abs(margin), "proj_total": proj_total,
                    "clock_sec": clock_sec, "period": period,
                    "home_score": hs, "away_score": aw,
                })

    with gzip.open(FWD, "rt") as f:
        for line in f:
            if not line.strip():
                continue
            o = json.loads(line)
            n_rows_all += 1
            v = o.get("view")
            view_counts[v] += 1
            series_counts_all[o.get("series")] += 1
            if o.get("period") == 2:
                n_rows_all_p2 += 1
            if v != "candle_grid":
                n_rows_stored += 1
                continue
            n_rows_candle += 1
            if o.get("period") == 2:
                n_rows_candle_p2 += 1
                series_counts_p2[o.get("series")] += 1
            key = (o.get("espn_id"), o.get("ticker"), o.get("T"))
            d = pending.setdefault(key, {})
            d[o.get("side")] = o
            if "YES" in d and "NO" in d:
                process_pair(key, d["YES"], d["NO"])
                pending.pop(key, None)
    n_unpaired = len(pending)

    # Canonicalize GAME duplicate equivalent contracts (home YES == away NO; away YES == home NO)
    # keep cheapest ask per (gid,T,backed_team); other series are distinct rungs.
    game_best = {}
    other = []
    for r in legs_raw:
        if r["series"] == "KXNCAAMBGAME":
            k = (r["gid"], r["T"], r["backed_team"])
            if k not in game_best or r["ask"] < game_best[k]["ask"]:
                game_best[k] = r
        else:
            other.append(r)
    legs = list(game_best.values()) + other
    for r in legs:
        # state-only ex-ante veto features from observed 2H states at or before T
        pass

    # build game state timelines for pace/erosion features
    by_gid = defaultdict(list)
    for (gid, T), vals in p2_state.items():
        by_gid[gid].append((T, vals[0], vals[1], vals[2]))
    for gid in by_gid:
        by_gid[gid].sort(key=lambda x: x[0])
    # running max leads
    runmax = {}
    for gid, arr in by_gid.items():
        mh = None
        ma = None
        out = []
        for T, clock, hs, aw in arr:
            m = hs - aw
            mh = m if mh is None else max(mh, m)
            ma = -m if ma is None else max(ma, -m)
            out.append((T, clock, hs, aw, m, mh, ma))
        runmax[gid] = out
    index_map = {}
    for gid, arr in runmax.items():
        index_map[gid] = {x[0]: i for i, x in enumerate(arr)}

    for r in legs:
        gid = r["gid"]
        T = r["T"]
        arr = runmax.get(gid, [])
        pace_ratio = None
        ero = None
        if arr and gid in index_map and T in index_map[gid]:
            i = index_map[gid][T]
            cur = arr[i]
            if i > 0:
                prev = arr[i - 1]
                elapsed_cur = 2400.0 - cur[1]
                elapsed_prev = 2400.0 - prev[1]
                if elapsed_cur > elapsed_prev:
                    rate_last = ((cur[2] + cur[3]) - (prev[2] + prev[3])) / ((elapsed_cur - elapsed_prev) / 60.0)
                    pace = (cur[2] + cur[3]) / (elapsed_cur / 60.0) if elapsed_cur > 0 else None
                    if pace and pace > 0:
                        pace_ratio = rate_last / pace
            if r["series"] in ("KXNCAAMBGAME", "KXNCAAMBSPREAD") and r["backed_team"] in ("home", "away"):
                maxlead = cur[5] if r["backed_team"] == "home" else cur[6]
                if maxlead is not None and r["backed_margin"] is not None:
                    ero = maxlead - r["backed_margin"]
        r["pace_ratio"] = pace_ratio
        r["cushion_erosion"] = ero

    return {
        "n_rows_all": n_rows_all, "n_rows_candle": n_rows_candle,
        "n_rows_stored": n_rows_stored, "n_rows_candle_p2": n_rows_candle_p2,
        "n_rows_all_p2": n_rows_all_p2, "view_counts": dict(view_counts),
        "series_counts_all": dict(series_counts_all),
        "series_counts_p2": dict(series_counts_p2),
        "n_pairs": n_pairs, "n_pairs_p2": n_pairs_p2,
        "n_unpaired": n_unpaired, "n_pair_meta_mismatch": n_pair_meta_mismatch,
        "n_y_inconsistent": n_y_inconsistent,
        "dates_pt": sorted(pt_dates), "dates_et": sorted(et_dates),
        "pt_et_mismatch_pairs": pt_et_mismatch,
        "ticker_date_mismatch_pairs": ticker_date_mismatch,
        "ticker_date_checked": ticker_date_checked,
        "pair_series_counts": dict(pair_series_counts),
        "spreads_all": spreads_all, "spreads_p2": spreads_p2,
        "band_counts": dict(band_counts),
        "legs_raw_n": len(legs_raw), "legs_n": len(legs),
        "legs": legs,
    }


FWD_META = script_phase_forward()
LEGS = FWD_META.pop("legs")
SPREADS_ALL = FWD_META.pop("spreads_all")
SPREADS_P2 = FWD_META.pop("spreads_p2")
print(f"forward rows={FWD_META['n_rows_all']} candle={FWD_META['n_rows_candle']} pairs={FWD_META['n_pairs']} p2_pairs={FWD_META['n_pairs_p2']} legs={len(LEGS)}")


def spread_stats(arr):
    if not arr:
        return {"n": 0}
    a = np.asarray(arr, dtype=float)
    return {
        "n": len(arr),
        "min": float(a.min()),
        "p50": float(np.quantile(a, 0.50)),
        "p75": float(np.quantile(a, 0.75)),
        "p95": float(np.quantile(a, 0.95)),
        "max": float(a.max()),
        "mean": float(a.mean()),
        "frac_le_0.05": float((a <= 0.05 + 1e-9).mean()),
        "frac_le_0.06": float((a <= 0.06 + 1e-9).mean()),
        "frac_negative": float((a < -1e-9).mean()),
    }


SPREAD_AUDIT = {
    "all_pairs": spread_stats(SPREADS_ALL),
    "period2_pairs": spread_stats(SPREADS_P2),
    "derivation": "derived ask spread = ask_YES + ask_NO - 1; implied bid_YES = 1 - ask_NO; mid_YES = (ask_YES + (1 - ask_NO))/2",
}

# build booster cells using derived spread <= 0.05
FWD_LEGS = [r for r in LEGS if r["series"] in ("KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL")]
for r in FWD_LEGS:
    sr = r["sec_remaining"]
    if sr < 300:
        r["window"] = "0-5min"
    elif sr < 600:
        r["window"] = "5-10min"
    elif sr < 900:
        r["window"] = "10-15min"
    else:
        r["window"] = "15-20min"
    if r["series"] == "KXNCAAMBSPREAD":
        r["series_side"] = "SPREAD_" + r["side"]
    elif r["series"] == "KXNCAAMBGAME":
        r["series_side"] = "GAME_" + r["side"]
    else:
        r["series_side"] = "TOTAL_" + r["total_side"]


def cluster_ci_roi(subset):
    if not subset:
        return {"n": 0}
    vals = np.asarray([r["roi"] for r in subset], dtype=float)
    dates = [r["slate_et"] for r in subset]
    mean = float(vals.mean())
    cl = defaultdict(list)
    for d, v in zip(dates, vals):
        cl[d].append(v)
    G = len(cl)
    if G <= 1:
        return {"n": len(subset), "clusters_dates": G, "roi_mean": mean, "cluster_se": None,
                "ci95_low": None, "ci95_high": None}
    meat = sum((sum(v - mean for v in vs)) ** 2 for vs in cl.values())
    var = (G / (G - 1.0)) * meat / (len(vals) ** 2)
    se = math.sqrt(var)
    tcrit = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365,
             8: 2.306, 9: 2.262, 10: 2.228}.get(G - 1, 1.96)
    return {
        "n": len(subset), "clusters_dates": G, "roi_mean_per_dollar": mean,
        "cluster_se": se, "ci95_low": mean - tcrit * se, "ci95_high": mean + tcrit * se,
    }


def game_first(subset):
    byg = {}
    for r in subset:
        if r["gid"] not in byg or r["T"] < byg[r["gid"]]["T"]:
            byg[r["gid"]] = r
    return list(byg.values())


def summarize_legs(subset, name, extra=None):
    n = len(subset)
    if n == 0:
        return {"cell": name, "n": 0, **(extra or {})}
    hits = sum(r["y"] for r in subset)
    mean_ask = sum(r["ask"] for r in subset) / n
    mean_mid = sum(r["mid"] for r in subset) / n
    mean_spread = sum(r["spread"] for r in subset) / n
    mean_fee = sum(r["fee"] for r in subset) / n
    mean_cost = sum(r["cost"] for r in subset) / n
    mean_net = sum(r["net"] for r in subset) / n
    total_cost = sum(r["cost"] for r in subset)
    total_net = sum(r["net"] for r in subset)
    roi_mean = sum(r["roi"] for r in subset) / n
    roi_portfolio = total_net / total_cost if total_cost > 0 else None
    arr = np.asarray([r["roi"] for r in subset], dtype=float)
    sd_iid = float(arr.std(ddof=1)) if n > 1 else 0.0
    games = len({r["gid"] for r in subset})
    dates = len({r["slate_et"] for r in subset})
    gd = game_first(subset)
    out = {
        "cell": name, "n": n, "games": games, "dates": dates,
        "hit_rate": hits / n,
        "mean_ask": mean_ask, "mean_mid": mean_mid, "mean_derived_spread": mean_spread,
        "hit_minus_ask": hits / n - mean_ask,
        "hit_minus_mid": hits / n - mean_mid,
        "mean_exact_ceil_fee_per_contract": mean_fee,
        "mean_cost_per_contract": mean_cost,
        "net_pnl_per_contract": mean_net,
        "roi_per_dollar_mean": roi_mean,
        "roi_per_dollar_portfolio": roi_portfolio,
        "pnl_per_contract_sd_iid": sd_iid,
        "blowup_rate": 1.0 - hits / n,
        "game_first_n": len(gd),
        "game_first_hit_rate": (sum(r["y"] for r in gd) / len(gd)) if gd else None,
        "game_first_roi_per_dollar_mean": (sum(r["roi"] for r in gd) / len(gd)) if gd else None,
    }
    if extra:
        out.update(extra)
    return out


CELLS = []
for series_side in ["SPREAD_YES", "SPREAD_NO", "GAME_YES", "GAME_NO", "TOTAL_OVER", "TOTAL_UNDER"]:
    for window in ["0-5min", "5-10min", "10-15min", "15-20min"]:
        for th in [5, 10, 15]:
            sub = [r for r in FWD_LEGS if r["series_side"] == series_side and r["window"] == window and r["cushion"] >= th]
            if len(sub) < 30:
                continue
            c = summarize_legs(sub, f"{series_side} {window} cushion>={th} ask.85-.98 spread<=.05",
                               {"series_side": series_side, "window": window, "cushion_ge": th})
            c["ask_band"] = "0.85-0.98"
            CELLS.append(c)

# screen p-values and BH (screen only, NOT a formal pass)
pvals = []
for c in CELLS:
    ma = min(max(c["mean_ask"], 0.01), 0.99)
    sd_eff = max(c.get("pnl_per_contract_sd_iid") or 0.0, math.sqrt(ma * (1 - ma)) * 0.5)
    n_eff = max(c["games"], 1)
    z = c["roi_per_dollar_mean"] / (sd_eff / math.sqrt(n_eff)) if sd_eff > 0 else 0.0
    c["p_roi_screen_gameeff"] = 2 * norm_sf(z)
    c["n_eff_games"] = n_eff
    c["sd_eff_screen"] = sd_eff
    pvals.append(c["p_roi_screen_gameeff"])
for c, q in zip(CELLS, bh_q(pvals)):
    c["q_bh_screen"] = q
CELLS.sort(key=lambda x: -x["roi_per_dollar_mean"])


def pooled_defs():
    base_band = [r for r in FWD_LEGS if 0.85 <= r["ask"] <= 0.98 and r["spread"] <= 0.05 + 1e-9]
    spread_game = [r for r in base_band if r["series"] in ("KXNCAAMBGAME", "KXNCAAMBSPREAD") and r["sec_remaining"] < 900]
    total = [r for r in base_band if r["series"] == "KXNCAAMBTOTAL" and r["sec_remaining"] < 900]
    cs10 = [r for r in spread_game if r["cushion"] >= 10]
    cs15 = [r for r in spread_game if r["cushion"] >= 15]
    tu10 = [r for r in total if r["total_side"] == "UNDER" and r["cushion"] >= 10]
    to10 = [r for r in total if r["total_side"] == "OVER" and r["cushion"] >= 10]
    allc10 = [r for r in base_band if r["sec_remaining"] < 900 and r["cushion"] >= 10]
    pace_kept = [r for r in cs10 if r["pace_ratio"] is None or r["pace_ratio"] < 1.3]
    ero_kept = [r for r in cs10 if r["cushion_erosion"] is None or r["cushion_erosion"] < 5]
    both_kept = [r for r in cs10 if (r["pace_ratio"] is None or r["pace_ratio"] < 1.3)
                 and (r["cushion_erosion"] is None or r["cushion_erosion"] < 5)]
    placebo_gs = [r for r in spread_game if r["cushion"] <= 0]
    placebo_tu = [r for r in total if r["total_side"] == "UNDER" and r["cushion"] <= 0]
    out = {
        "pooled_game_spread_cushion10": summarize_legs(cs10, "pooled GAME/SPREAD cushion>=10 ask .85-.98 spread<=.05"),
        "pooled_game_spread_cushion15": summarize_legs(cs15, "pooled GAME/SPREAD cushion>=15 ask .85-.98 spread<=.05"),
        "pooled_total_under_cushion10": summarize_legs(tu10, "pooled TOTAL UNDER cushion>=10 ask .85-.98 spread<=.05"),
        "pooled_total_over_cushion10": summarize_legs(to10, "pooled TOTAL OVER cushion>=10 ask .85-.98 spread<=.05"),
        "pooled_all_cushion10": summarize_legs(allc10, "pooled GAME/SPREAD/TOTAL cushion>=10 ask .85-.98 spread<=.05"),
        "pooled_game_spread_cushion10_veto_pace_ge1.3_removed": summarize_legs(pace_kept, "GAME/SPREAD cushion>=10 minus pace_ratio>=1.3"),
        "pooled_game_spread_cushion10_veto_erosion_ge5_removed": summarize_legs(ero_kept, "GAME/SPREAD cushion>=10 minus cushion_erosion>=5"),
        "pooled_game_spread_cushion10_veto_both_removed": summarize_legs(both_kept, "GAME/SPREAD cushion>=10 minus both vetoes"),
        "placebo_game_spread_no_cushion": summarize_legs(placebo_gs, "placebo GAME/SPREAD cushion<=0 same price/spread/sec"),
        "placebo_total_under_no_cushion": summarize_legs(placebo_tu, "placebo TOTAL UNDER cushion<=0 same price/spread/sec"),
        "pooled_spread06_sensitivity": summarize_legs(
            [r for r in FWD_LEGS if r["series"] in ("KXNCAAMBGAME", "KXNCAAMBSPREAD") and r["sec_remaining"] < 900
             and r["cushion"] >= 10 and 0.85 <= r["ask"] <= 0.98 and r["spread"] <= 0.06 + 1e-9],
            "sensitivity GAME/SPREAD cushion>=10 ask .85-.98 spread<=.06"),
    }
    out["pooled_game_spread_cushion10_date_clustered_ci"] = cluster_ci_roi(cs10)
    out["pooled_game_spread_cushion15_date_clustered_ci"] = cluster_ci_roi(cs15)
    out["pooled_all_cushion10_date_clustered_ci"] = cluster_ci_roi(allc10)
    out["pooled_per_contract_definition"] = {
        "cost": "ask_side + ceil(7*ask_side*(1-ask_side))/100 (exact ceil fee per contract)",
        "net": "y - cost (per contract)",
        "roi_per_dollar_mean": "mean((y - cost)/cost); portfolio ROI = sum(y-cost)/sum(cost)",
        "spread_gate": "derived ask spread = ask_YES + ask_NO - 1 <= 0.05; <=0.06 sensitivity reported",
        "cushion": "GAME: backed team margin; SPREAD: backed-side margin minus/plus (line-0.5); TOTAL: projected_total vs (line-0.5) using state pace",
        "dedup": "GAME duplicate equivalent home/away contracts canonicalized by cheapest ask; game-first sensitivity reported per cell",
        "vetoes": "pace_ratio and cushion_erosion use only observed 2H states at or before row T; loser/under price-matched placebo has cushion<=0 within same band/window/spread gate",
    }
    return out


BOOSTER = pooled_defs()
print("booster pooled", {k: (v.get("n") if isinstance(v, dict) else None) for k, v in BOOSTER.items() if isinstance(v, dict)})


# ---------------------------------------------------------------------------
# 3) quote_time_log + results.jsonl F3 coverage audit (pregame panel only)
# ---------------------------------------------------------------------------
def audit_quote_time_log():
    con = duckdb.connect()
    sport_rows = con.execute(
        f"""SELECT sport, count(*) n, count(DISTINCT ticker) tickers,
                   count(DISTINCT game_date_pt) pt_dates, min(game_date_pt), max(game_date_pt)
            FROM read_parquet('{QTL}') GROUP BY 1 ORDER BY 2 DESC"""
    ).fetchall()
    ncaab_series = con.execute(
        f"""SELECT series, count(*) n, count(DISTINCT ticker) tickers,
                   count(DISTINCT game_date_pt) pt_dates, min(game_date_pt), max(game_date_pt),
                   sum(CASE WHEN pregame THEN 1 ELSE 0 END) pregame_rows
            FROM read_parquet('{QTL}') WHERE sport='NCAAB' GROUP BY 1 ORDER BY 2 DESC"""
    ).fetchall()
    band = {}
    for side in ("no", "yes"):
        band[side] = con.execute(
            f"""SELECT count(*) n,
                       sum(CASE WHEN ask BETWEEN .85 AND .98 AND ask-bid <= .05 THEN 1 ELSE 0 END) band05,
                       sum(CASE WHEN ask BETWEEN .85 AND .98 AND ask-bid <= .06 THEN 1 ELSE 0 END) band06
                FROM read_parquet('{QTL}') WHERE sport='NCAAB' AND side='{side}'"""
        ).fetchone()
    pre = con.execute(
        f"""SELECT count(*) n, sum(CASE WHEN pregame THEN 1 ELSE 0 END) pre
            FROM read_parquet('{QTL}') WHERE sport='NCAAB'"""
    ).fetchone()
    # results tickers
    res = {}
    with open(RESULTS) as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            res[o["ticker"]] = (o.get("result"), o.get("status"))
    con.execute("CREATE TEMP TABLE res(ticker VARCHAR, result VARCHAR, status VARCHAR)")
    con.executemany("INSERT INTO res VALUES (?,?,?)", [(k, v[0], v[1]) for k, v in res.items()])
    # distinct ticker+date lookup for ET dates
    def joined_counts(where_sql, params=()):
        rows = con.execute(
            f"""SELECT DISTINCT q.ticker, q.game_start_utc, q.game_date_pt,
                       r.status
                FROM read_parquet('{QTL}') q JOIN res r ON q.ticker=r.ticker
                WHERE {where_sql}""", list(params)
        ).fetchall()
        settled = [r for r in rows if r[3] in ("finalized", "determined")]
        finalized = [r for r in rows if r[3] == "finalized"]
        et_set = set()
        for _, gsu, gdpt, _ in rows:
            ts = parse_iso(gsu)
            if ts is not None:
                et_set.add(ts.astimezone(ET).date().isoformat())
            elif gdpt:
                et_set.add(gdpt)
        return {
            "all_joined_tickers": len({r[0] for r in rows}),
            "settled_tickers": len({r[0] for r in settled}),
            "finalized_tickers": len({r[0] for r in finalized}),
            "et_dates_settled": len({datetime.fromisoformat(x).date().isoformat() for x in []}) if False else len(et_set),
            "et_dates_list": sorted(et_set),
        }
    global_join = joined_counts("q.sport IN ('NBA','NCAAB','NHL','NFL')")
    ncaab_join = joined_counts("q.sport='NCAAB'")
    ncaab_join_series = con.execute(
        f"""SELECT q.series, count(DISTINCT q.ticker) tickers, count(DISTINCT q.game_date_pt) pt_dates
            FROM read_parquet('{QTL}') q JOIN res r ON q.ticker=r.ticker
            WHERE q.sport='NCAAB' AND r.status IN ('finalized','determined')
            GROUP BY 1 ORDER BY 2 DESC"""
    ).fetchall()
    # qtl ET date coverage overall / NCAAB distinct game starts
    def et_dates_for(where_sql, params=()):
        rows = con.execute(
            f"""SELECT DISTINCT game_start_utc, game_date_pt FROM read_parquet('{QTL}') WHERE {where_sql}""",
            list(params)
        ).fetchall()
        s = set()
        for gsu, gdpt in rows:
            ts = parse_iso(gsu)
            if ts is not None:
                s.add(ts.astimezone(ET).date().isoformat())
            elif gdpt:
                s.add(gdpt)
        return sorted(s)
    qtl_all_et = et_dates_for("1=1")
    qtl_ncaab_et = et_dates_for("sport='NCAAB'")
    return {
        "quote_time_log_files_glob": "research/model_continuous/quote_time_log/log/*.parquet",
        "sport_rows": [
            {"sport": r[0], "rows": r[1], "tickers": r[2], "pt_dates": r[3], "min_pt_date": r[4], "max_pt_date": r[5]}
            for r in sport_rows
        ],
        "ncaab_series": [
            {"series": r[0], "rows": r[1], "tickers": r[2], "pt_dates": r[3], "min_pt_date": r[4],
             "max_pt_date": r[5], "pregame_rows": r[6]}
            for r in ncaab_series
        ],
        "ncaab_pregame_rows": pre[0], "ncaab_pregame_true_rows": pre[1],
        "ncaab_high_ask_no_band": {"n": band["no"][0], "ask_85_98_spread_le_05": band["no"][1],
                                    "ask_85_98_spread_le_06": band["no"][2]},
        "ncaab_high_ask_yes_band": {"n": band["yes"][0], "ask_85_98_spread_le_05": band["yes"][1],
                                     "ask_85_98_spread_le_06": band["yes"][2]},
        "results_lines_total": len(res),
        "results_status_counts": dict(Counter(v[1] for v in res.values())),
        "quote_time_log_all_et_dates": qtl_all_et,
        "n_quote_time_log_all_et_dates": len(qtl_all_et),
        "quote_time_log_ncaab_et_dates": qtl_ncaab_et,
        "n_quote_time_log_ncaab_et_dates": len(qtl_ncaab_et),
        "global_join": global_join,
        "ncaab_join": ncaab_join,
        "ncaab_join_series": [
            {"series": r[0], "tickers": r[1], "pt_dates": r[2]} for r in ncaab_join_series
        ],
        "note": "quote_time_log is 100% pregame for NCAAB (pregame=True on all rows); the global/NCAAB quote_time_log+results join satisfies the 15+ date panel coverage gate but cannot price live 2H scoreboard states.",
    }


QUOTE_AUDIT = audit_quote_time_log()
print("quote audit global settled", QUOTE_AUDIT["global_join"]["settled_tickers"], "NCAAB settled", QUOTE_AUDIT["ncaab_join"]["settled_tickers"])


# ---------------------------------------------------------------------------
# 4) Feature discovery: historical halftime walk-forward + live 2H state tests
# ---------------------------------------------------------------------------
def cluster_boot_delta(dates_arr, delta_arr, seed=814, reps=300):
    dates_arr = list(dates_arr)
    delta_arr = np.asarray(delta_arr, dtype=float)
    uniq = sorted(set(dates_arr))
    sums, cnts = {}, {}
    for d, v in zip(dates_arr, delta_arr):
        sums[d] = sums.get(d, 0.0) + float(v)
        cnts[d] = cnts.get(d, 0) + 1
    s_arr = np.array([sums[d] for d in uniq])
    c_arr = np.array([cnts[d] for d in uniq], dtype=float)
    rng = np.random.default_rng(seed)
    G = len(uniq)
    means = []
    for _ in range(reps):
        idx = rng.integers(0, G, size=G)
        denom = max(c_arr[idx].sum(), 1.0)
        means.append(s_arr[idx].sum() / denom)
    means = np.asarray(means)
    mean = float(delta_arr.mean()) if len(delta_arr) else 0.0
    lo = float(np.percentile(means, 2.5)) if len(means) else None
    hi = float(np.percentile(means, 97.5)) if len(means) else None
    sd = float(means.std(ddof=1)) if len(means) > 1 else 0.0
    p = float(min(max(2 * norm_sf(mean / sd), 0.0), 1.0)) if sd > 0 else 1.0
    return {"delta_mean": mean, "cluster_boot_ci95_low": lo, "cluster_boot_ci95_high": hi,
            "cluster_boot_sd": sd, "p_cluster_norm": p, "n_dates": G}


def _fit_predict(trd, ted, cols, ycol):
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, C=1.0))
    model.fit(trd[cols].astype(float), trd[ycol].astype(int))
    return model.predict_proba(ted[cols].astype(float))[:, 1]


def feature_discovery(state_records):
    meta = {
        "source": "research/freebuff_runs/fs_ncaab_features.parquet",
        "methods": "historical halftime-state walk-forward F1/F2/F3 + live 2H scoreboard expanding-date tests; all new variables strictly prior/halftime-known",
        "et_slate_from": "start_utc converted to America/New_York; Nov 28-29 excluded",
        "historical_filters": "final & box_valid & periods==2 (regulation only, OT excluded) & h1_margin!=0",
        "live_slate_from": "capture start_utc converted to America/New_York",
    }
    tests = []
    market_context = []
    try:
        df = FEAT_DF.copy()
        df["slate_et"] = df["start_utc"].dt.tz_convert("America/New_York").dt.date.astype(str)
        meta["n_features_rows_raw"] = int(len(df))
        df = df[df["final"] & df["box_valid"] & (df["periods"] == 2)].copy()
        df = df[~df["slate_et"].str.endswith("11-28") & ~df["slate_et"].str.endswith("11-29")]
        df = df.dropna(subset=["h1_margin", "h1_total", "total_points", "margin", "raw_total",
                               "predicted_tempo", "home_continuity", "away_continuity"])
        df = df[df["h1_margin"] != 0].copy()
        df["leader_won"] = (np.sign(df["h1_margin"]) == np.sign(df["margin"])).astype(int)
        df["under_pace"] = (df["total_points"] <= 2 * df["h1_total"]).astype(int)
        df["pace_dev"] = df["h1_total"] - df["raw_total"] / 2.0
        df["lead_bucket"] = (df["h1_margin"].abs() >= 10).astype(float)
        df["new1_pace_dev_x_lead"] = df["pace_dev"] * df["lead_bucket"]
        df["new2_cont_leader_x_abslead"] = np.where(
            df["h1_margin"] > 0,
            df["home_continuity"] - df["away_continuity"],
            df["away_continuity"] - df["home_continuity"],
        ) * df["h1_margin"].abs()
        df["new3_h1pts_per_predposs"] = df["h1_total"] / (df["predicted_tempo"] / 2.0)
        df["h1_margin_abs"] = df["h1_margin"].abs()
        meta["n_rows_after_filters"] = int(len(df))
        meta["seasons_present"] = sorted(int(s) for s in df["season"].unique())
        meta["season_rows"] = {str(int(k)): int(v) for k, v in df.groupby("season").size().items()}
        combos = [
            ("leader_won", ["h1_margin_abs"], "new1_pace_dev_x_lead"),
            ("leader_won", ["h1_margin_abs"], "new2_cont_leader_x_abslead"),
            ("under_pace", ["h1_total"], "new3_h1pts_per_predposs"),
            ("under_pace", ["h1_total"], "new1_pace_dev_x_lead"),
            ("under_pace", ["h1_total"], "new2_cont_leader_x_abslead"),
        ]
        folds = [
            ("F1", df["season"] == 2024, df["season"] == 2025),
            ("F2", (df["season"] >= 2024) & (df["season"] <= 2025), df["season"] == 2026),
            ("F3", (df["season"] >= 2024) & (df["season"] <= 2026), df["season"] == 2027),
        ]
        for fold_name, mtr, mte in folds:
            trd = df.loc[mtr].copy()
            ted = df.loc[mte].copy()
            if len(trd) == 0 or len(ted) == 0:
                continue
            for out_col, base_cols, new_col in combos:
                try:
                    pb = _fit_predict(trd, ted, base_cols, out_col)
                    pn = _fit_predict(trd, ted, base_cols + [new_col], out_col)
                    y = ted[out_col].to_numpy()
                    d_brier_rows = (pn - y) ** 2 - (pb - y) ** 2
                    boot = cluster_boot_delta(list(ted["slate_et"]), d_brier_rows)
                    tests.append({
                        "scope": "historical_halftime", "fold": fold_name, "outcome": out_col,
                        "new_feature": new_col, "base_cols": base_cols,
                        "n_train": int(len(trd)), "n_test": int(len(ted)),
                        "n_test_dates_et": int(ted["slate_et"].nunique()),
                        "n_test_games": int(len(ted)),
                        "brier_base": float(brier_score_loss(y, pb)),
                        "brier_new": float(brier_score_loss(y, pn)),
                        "delta_brier_new_minus_base": float(brier_score_loss(y, pn) - brier_score_loss(y, pb)),
                        "delta_logloss_new_minus_base": float(
                            log_loss(y, np.clip(pn, 1e-6, 1 - 1e-6)) - log_loss(y, np.clip(pb, 1e-6, 1 - 1e-6))
                        ),
                        "brier_delta_cluster": boot,
                        "p_value": boot["p_cluster_norm"],
                    })
                except Exception as e:
                    tests.append({"scope": "historical_halftime", "fold": fold_name, "outcome": out_col,
                                  "new_feature": new_col, "error": repr(e)})

        # B1 real-vig market baseline context for F1/F2 (season 2025/2026 test rows)
        try:
            legs = pd.read_parquet(
                LEGS_PATH,
                columns=["sport", "gid", "market", "side", "entity", "line", "fair", "season"],
            )
            legs = legs[(legs["sport"] == "NCAAB") & (legs["side"] == "YES")].copy()
            legs["gid_i"] = pd.to_numeric(legs["gid"], errors="coerce")
            ml = legs[legs["market"] == "moneyline"].copy()
            ml["p_home"] = np.where(ml["entity"].str.contains("home_or_over", na=False), ml["fair"], 1.0 - ml["fair"])
            ml_map = ml.drop_duplicates("gid_i").set_index("gid_i")["p_home"].to_dict()
            tot = legs[legs["market"] == "total"].copy()
            tot["p_over"] = np.where(tot["entity"].str.contains("home_or_over", na=False), tot["fair"], 1.0 - tot["fair"])
            tot_map = tot.drop_duplicates("gid_i").set_index("gid_i")[["p_over", "line"]].to_dict("index")
            meta["b1_join_ncaab_legs_rows"] = int(len(legs))
            meta["b1_moneyline_games"] = int(len(ml_map))
            meta["b1_total_games"] = int(len(tot_map))
            meta["b1_fair_sum_note"] = "fs_parlay_legs NCAAB YES+NO fair sums exactly 1.0; asks sum ~1.05; price_source=book_game_contract; translated_main_fair used=0"
            for fold_name, test_season in (("F1", 2025), ("F2", 2026)):
                ted0 = df[df["season"] == test_season].copy()
                trd = df[(df["season"] >= 2024) & (df["season"] < test_season)].copy()
                if len(ted0) == 0 or len(trd) == 0:
                    continue
                ted0["gid_i"] = pd.to_numeric(ted0["game_id"], errors="coerce")
                # leader_won context
                ted = ted0[ted0["gid_i"].isin(ml_map)].copy()
                if len(ted) > 0:
                    p_home = ted["gid_i"].map(ml_map).astype(float)
                    p_leader = np.where(ted["h1_margin"] > 0, p_home, 1.0 - p_home)
                    ted["p_b1_leader"] = p_leader
                    y = ted["leader_won"].to_numpy()
                    brier_b1 = float(brier_score_loss(y, p_leader))
                    for new_col in ["new1_pace_dev_x_lead", "new2_cont_leader_x_abslead"]:
                        try:
                            base_cols = ["h1_margin_abs"]
                            pb = _fit_predict(trd, ted, base_cols, "leader_won")
                            pn = _fit_predict(trd, ted, base_cols + [new_col], "leader_won")
                            d_b1 = (pn - y) ** 2 - (p_leader - y) ** 2
                            boot = cluster_boot_delta(list(ted["slate_et"]), d_b1)
                            market_context.append({
                                "fold": fold_name, "test_season": test_season,
                                "outcome": "leader_won", "new_feature": new_col,
                                "n_train": int(len(trd)), "n_test": int(len(ted)),
                                "n_test_dates_et": int(ted["slate_et"].nunique()),
                                "brier_b1_market": brier_b1,
                                "brier_base_state": float(brier_score_loss(y, pb)),
                                "brier_new_state": float(brier_score_loss(y, pn)),
                                "delta_new_minus_b1": float(brier_score_loss(y, pn) - brier_b1),
                                "delta_base_minus_b1": float(brier_score_loss(y, pb) - brier_b1),
                                "brier_delta_new_vs_b1": boot,
                                "p_new_vs_b1": boot["p_cluster_norm"],
                                "context_only_not_executable_baseline": True,
                            })
                        except Exception:
                            pass
                # under_market context (requires B1 lines in prior training seasons)
                ted = ted0[ted0["gid_i"].isin(tot_map)].copy()
                train_pool = df[df["season"] < test_season].copy()
                train_pool["gid_i"] = pd.to_numeric(train_pool["game_id"], errors="coerce")
                train_b1 = train_pool[train_pool["gid_i"].isin(tot_map)].copy()
                if len(ted) > 0 and len(train_b1) > 0:
                    ted["total_line"] = ted["gid_i"].map(lambda g: tot_map[g]["line"]).astype(float)
                    ted["p_b1_under"] = 1.0 - ted["gid_i"].map(lambda g: tot_map[g]["p_over"]).astype(float)
                    ted["under_market"] = (ted["total_points"] < ted["total_line"]).astype(int)
                    train_b1["total_line"] = train_b1["gid_i"].map(lambda g: tot_map[g]["line"]).astype(float)
                    train_b1["under_market"] = (train_b1["total_points"] < train_b1["total_line"]).astype(int)
                    y = ted["under_market"].to_numpy()
                    brier_b1 = float(brier_score_loss(y, ted["p_b1_under"]))
                    for new_col in ["new3_h1pts_per_predposs", "new1_pace_dev_x_lead", "new2_cont_leader_x_abslead"]:
                        try:
                            base_cols = ["h1_total"]
                            pb = _fit_predict(train_b1, ted, base_cols, "under_market")
                            pn = _fit_predict(train_b1, ted, base_cols + [new_col], "under_market")
                            d_b1 = (pn - y) ** 2 - (ted["p_b1_under"].to_numpy() - y) ** 2
                            boot = cluster_boot_delta(list(ted["slate_et"]), d_b1)
                            market_context.append({
                                "fold": fold_name, "test_season": test_season,
                                "outcome": "under_market", "new_feature": new_col,
                                "n_train": int(len(train_b1)), "n_test": int(len(ted)),
                                "n_test_dates_et": int(ted["slate_et"].nunique()),
                                "train_seasons": sorted(int(x) for x in train_b1["season"].unique()),
                                "brier_b1_market": brier_b1,
                                "brier_base_state": float(brier_score_loss(y, pb)),
                                "brier_new_state": float(brier_score_loss(y, pn)),
                                "delta_new_minus_b1": float(brier_score_loss(y, pn) - brier_b1),
                                "delta_base_minus_b1": float(brier_score_loss(y, pb) - brier_b1),
                                "brier_delta_new_vs_b1": boot,
                                "p_new_vs_b1": boot["p_cluster_norm"],
                                "context_only_not_executable_baseline": True,
                            })
                        except Exception:
                            pass
                elif len(ted) > 0:
                    meta.setdefault("b1_under_context_skipped", []).append(
                        {"fold": fold_name, "test_season": test_season,
                         "reason": "no B1 total lines in prior training seasons"}
                    )
            # F3 B1 coverage count explicitly zero / unavailable
            meta["f3_b1_rows_available"] = int(sum(1 for s in df[df["season"] == 2027]["game_id"] if int(s) in ml_map))
            meta["f3_kalshi_mid_baseline_available"] = False
        except Exception as e:
            meta["b1_context_error"] = repr(e)
    except Exception as e:
        meta["error"] = repr(e)

    # live 2H scoreboard expanding-date walk-forward tests
    try:
        live_dates = sorted({r["slate_et"] for r in state_records if r["slate_et"]})
        test_dates = live_dates[len(live_dates) // 2:]
        live_specs = [
            ("leader_won", ["abs_margin", "min_remaining"], "cushion_erosion"),
            ("leader_won", ["abs_margin", "min_remaining"], "margin_slope_5min"),
            ("under_vs_proj", ["pace", "abs_margin", "min_remaining"], "cushion_erosion"),
        ]
        for out_key, base_cols, new_col in live_specs:
            feats = base_cols + [new_col]
            rows_all = []
            for r in state_records:
                if r.get(out_key) is None:
                    continue
                if any(r.get(f) is None for f in feats):
                    continue
                y = int(bool(r["leader_won"])) if out_key == "leader_won" else int(bool(r["under_vs_proj"]))
                rr = dict(r)
                rr["_y"] = y
                rows_all.append(rr)
            preds = []
            used_dates = []
            for d in test_dates:
                tr = [r for r in rows_all if r["slate_et"] < d]
                te = [r for r in rows_all if r["slate_et"] == d]
                if len(tr) < 50 or len(te) < 20:
                    continue
                ytr = np.array([r["_y"] for r in tr])
                if len(set(ytr)) < 2:
                    continue
                try:
                    Xtr_b = np.array([[float(r[c]) for c in base_cols] for r in tr])
                    Xte_b = np.array([[float(r[c]) for c in base_cols] for r in te])
                    Xtr_n = np.array([[float(r[c]) for c in feats] for r in tr])
                    Xte_n = np.array([[float(r[c]) for c in feats] for r in te])
                    mb = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, C=1.0)).fit(Xtr_b, ytr)
                    mn = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000, C=1.0)).fit(Xtr_n, ytr)
                    pb = mb.predict_proba(Xte_b)[:, 1]
                    pn = mn.predict_proba(Xte_n)[:, 1]
                    for r, b, n in zip(te, pb, pn):
                        preds.append((r["slate_et"], r["_y"], float(b), float(n)))
                    used_dates.append(d)
                except Exception:
                    continue
            if len(preds) < 50:
                continue
            dates_p = [p[0] for p in preds]
            y = np.array([p[1] for p in preds])
            pb = np.array([p[2] for p in preds])
            pn = np.array([p[3] for p in preds])
            d_brier_rows = (pn - y) ** 2 - (pb - y) ** 2
            boot = cluster_boot_delta(dates_p, d_brier_rows)
            tests.append({
                "scope": "live_scoreboard_2H_expanding_date", "fold": "LIVE_second_half_dates",
                "outcome": out_key, "new_feature": new_col, "base_cols": base_cols,
                "n_train": int(len([r for r in rows_all if r["slate_et"] < max(used_dates)])),
                "n_test": int(len(preds)),
                "n_test_dates_et": int(len(set(dates_p))),
                "n_test_games": int(len({r["gid"] for r in rows_all if r["slate_et"] in set(used_dates)})),
                "test_dates_et": sorted(set(dates_p)),
                "brier_base": float(brier_score_loss(y, pb)),
                "brier_new": float(brier_score_loss(y, pn)),
                "delta_brier_new_minus_base": float(brier_score_loss(y, pn) - brier_score_loss(y, pb)),
                "delta_logloss_new_minus_base": float(
                    log_loss(y, np.clip(pn, 1e-6, 1 - 1e-6)) - log_loss(y, np.clip(pb, 1e-6, 1 - 1e-6))
                ),
                "brier_delta_cluster": boot, "p_value": boot["p_cluster_norm"],
            })
    except Exception as e:
        meta["live_error"] = repr(e)

    if tests:
        valid_tests = [t for t in tests if "p_value" in t]
        qs_bh = bh_q([t["p_value"] for t in valid_tests])
        qs_holm = holm_q([t["p_value"] for t in valid_tests])
        for t, qb, qh in zip(valid_tests, qs_bh, qs_holm):
            t["q_bh"] = qb
            t["q_holm"] = qh
            t["improvement_bh_q_le_0.05"] = bool(qb <= 0.05 and t["delta_brier_new_minus_base"] < 0)
        meta["n_formal_tests"] = len(valid_tests)
        meta["n_bh_improvements"] = int(sum(1 for t in valid_tests if t.get("improvement_bh_q_le_0.05")))
        meta["n_holm_improvements"] = int(sum(1 for t in valid_tests if t.get("q_holm", 1) <= 0.05 and t["delta_brier_new_minus_base"] < 0))
    meta["n_tests_including_errors"] = len(tests)
    meta["n_market_baseline_context_records"] = len(market_context)
    meta["market_baseline_context"] = market_context
    meta["market_baseline_note"] = (
        "B1 real-vig join exists for F1 test season 2025 and F2 test season 2026 only; "
        "F3 season 2027 and live 2H snapshots have no B1 or Kalshi live-mid baseline; "
        "B1 is pregame close, not a simultaneous halftime line; these comparisons are context only and cannot pass an executable dual-baseline EDGE gate."
    )
    return {"meta": meta, "tests": tests}


FD = feature_discovery(STATE_RECORDS)
print("feature tests formal", FD["meta"].get("n_formal_tests"), "BH improvements", FD["meta"].get("n_bh_improvements"), "market ctx", FD["meta"].get("n_market_baseline_context_records"))


# ---------------------------------------------------------------------------
# 5) Walk-forward p_model + predictions CSV (capture scoreboard snapshots)
# ---------------------------------------------------------------------------
def sec_band(sr):
    return 0 if sr < 300 else (1 if sr < 600 else (2 if sr < 900 else 3))


def marg_band(am):
    for i, th in enumerate([5, 10, 15, 20, 30]):
        if am < th:
            return i
    return 5


counts = {}
by_date = defaultdict(list)
for i, r in enumerate(STATE_RECORDS):
    by_date[r["slate_et"]].append(i)
pmodel_by_idx = {}
for d in ALL_DATES:
    for i in by_date.get(d, []):
        r = STATE_RECORDS[i]
        k = (sec_band(r["sec_remaining"]), marg_band(r["abs_margin"]))
        w, n_ = counts.get(k, (0, 0))
        pmodel_by_idx[i] = (w + 1) / (n_ + 2) if n_ > 0 else 0.5
    for i in by_date.get(d, []):
        r = STATE_RECORDS[i]
        k = (sec_band(r["sec_remaining"]), marg_band(r["abs_margin"]))
        w, n_ = counts.get(k, (0, 0))
        counts[k] = (w + int(r["leader_won"]), n_ + 1)
oos_idx = [i for i, r in enumerate(STATE_RECORDS) if ALL_DATES and r["slate_et"] != ALL_DATES[0]]
brier_model = (sum((pmodel_by_idx[i] - int(STATE_RECORDS[i]["leader_won"])) ** 2 for i in oos_idx) / len(oos_idx)) if oos_idx else None
brier_flat = (sum((0.5 - int(STATE_RECORDS[i]["leader_won"])) ** 2 for i in oos_idx) / len(oos_idx)) if oos_idx else None
LIVE_WF = {
    "method": "expanding by ET slate_date; bands sec[0,300,600,900,1200+] x abs_margin[0,5,10,15,20,30,inf]; Laplace (w+1)/(n+2); first ET date p=0.5, excluded from OOS Brier",
    "n_oos_rows_excl_first_date": len(oos_idx),
    "brier_p_model_oos": brier_model,
    "brier_flat_0.5_oos": brier_flat,
    "note": "state-only OOS vs flat 0.5 only; no live B1/Kalshi-mid baseline exists for scoreboard snapshots, so this cannot pass EDGE/DEPLOYABLE gates",
}

all_dates = ALL_DATES
mid = len(all_dates) // 2
dates_f1 = set(all_dates[:mid])
dates_f2 = set(all_dates[mid:])

with open(OUT_CSV, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=[
        "gid", "slate_et", "sec_remaining", "abs_margin", "leader_won", "fin_total",
        "state_total", "proj_total", "pace", "under_vs_proj", "overrun", "p_model",
        "p_market_or_b1", "kalshi_mid", "ask", "outcome", "date", "fold",
    ])
    w.writeheader()
    for i, r in enumerate(STATE_RECORDS):
        fold = "F1_state_only" if r["slate_et"] in dates_f1 else ("F2_state_only" if r["slate_et"] in dates_f2 else "unknown")
        w.writerow({
            "gid": r["gid"], "slate_et": r["slate_et"], "sec_remaining": r["sec_remaining"],
            "abs_margin": r["abs_margin"], "leader_won": int(r["leader_won"]),
            "fin_total": r["fin_total"], "state_total": r["state_total"],
            "proj_total": "" if r["proj_total"] is None else round(r["proj_total"], 4),
            "pace": "" if r["pace"] is None else round(r["pace"], 6),
            "under_vs_proj": "" if r["under_vs_proj"] is None else int(r["under_vs_proj"]),
            "overrun": "" if r["overrun"] is None else round(r["overrun"], 4),
            "p_model": round(pmodel_by_idx.get(i, 0.5), 4),
            "p_market_or_b1": "", "kalshi_mid": "", "ask": "",
            "outcome": int(r["leader_won"]),
            "date": r["slate_et"], "fold": fold,
        })


# ---------------------------------------------------------------------------
# 6) Assemble metrics, write JSON/MD
# ---------------------------------------------------------------------------
price_availability = {
    "joined_ladder_ncaab_found": False,
    "joined_ladder_note": "research/live_game/capture/joined_ladder batches contain only NHL/NBA/NFL; no NCAAB",
    "ncaab_candle_files": len(sorted(os.listdir(CANDLE_DIR))) if os.path.isdir(CANDLE_DIR) else 0,
    "ncaab_candle_file_breakdown": dict(sorted(Counter(
        os.path.basename(p).split("-")[0].replace("KXNCAAMB", "") for p in sorted(os.listdir(CANDLE_DIR))
    ).items())) if os.path.isdir(CANDLE_DIR) else {},
    "ncaab_forward_scored_panel": "research/live_game/ncaab_forward/forward_score_rows.jsonl.gz",
    "ncaab_forward_scored_rows": FWD_META["n_rows_all"],
    "ncaab_forward_view_counts": FWD_META["view_counts"],
    "ncaab_forward_series_all": FWD_META["series_counts_all"],
    "ncaab_forward_series_period2": FWD_META["series_counts_p2"],
    "candle_rows": FWD_META["n_rows_candle"],
    "stored_quotes_rows": FWD_META["n_rows_stored"],
    "candle_rows_period2": FWD_META["n_rows_candle_p2"],
    "stored_quotes_rows_period2": FWD_META["n_rows_all_p2"] - FWD_META["n_rows_candle_p2"],
    "paired_contract_snapshots_all_periods": FWD_META["n_pairs"],
    "paired_contract_snapshots_period2": FWD_META["n_pairs_p2"],
    "unpaired_rows_keys": FWD_META["n_unpaired"],
    "pair_meta_mismatch": FWD_META["n_pair_meta_mismatch"],
    "pair_y_inconsistent": FWD_META["n_y_inconsistent"],
    "ncaab_forward_dates_pt": FWD_META["dates_pt"],
    "ncaab_forward_dates_et": FWD_META["dates_et"],
    "pt_et_mismatch_pairs": FWD_META["pt_et_mismatch_pairs"],
    "ticker_date_mismatch_pairs": FWD_META["ticker_date_mismatch_pairs"],
    "ticker_date_checked_pairs": FWD_META["ticker_date_checked"],
    "derived_spread_audit": SPREAD_AUDIT,
    "panel_has_bid_or_mid": True,
    "bid_mid_derivation": "implied bid_YES=1-ask_NO; mid_YES=(ask_YES+(1-ask_NO))/2; derived spread=ask_YES+ask_NO-1",
    "spread_le_0.05_gate_verifiable": True,
    "gate_15plus_et_dates_met": len(FWD_META["dates_et"]) >= 15,
    "quote_time_log_results_join_used_for_live": False,
    "b1_market_close_baseline_available_for_live": False,
    "kalshi_live_mid_f3_baseline_available": False,
    "note": "Live NCAAB candle prices exist for only 5 ET dates (2026-12-11..15) in ncaab_forward; fails the 15+ ET date F3 floor and has no live B1/Kalshi-mid baseline. quote_time_log+results.jsonl is a pregame panel and cannot price live 2H states.",
}

DATA = {
    "capture_files": [os.path.basename(p) for p in FILES],
    "n_capture_files": len(FILES),
    "n_ncaab_rows": len(CAP_ROWS),
    "n_bad_json_lines": BAD_JSON,
    "n_games_total": len(GAMES),
    "n_games_final": len(FINAL_GAMES),
    "n_games_with_2h_trace": len(GAME_2H),
    "n_snapshot_records_2h_dedup_1min": len(STATE_RECORDS),
    "n_dates_et": len(ALL_DATES),
    "date_min": ALL_DATES[0] if ALL_DATES else None,
    "date_max": ALL_DATES[-1] if ALL_DATES else None,
    "capture_final_vs_fs_features_overlap_games": cap_overlap,
    "capture_final_vs_fs_features_score_mismatches": score_mismatch,
    "capture_ncaab_ot_games": sum(1 for g in FINAL_GAMES.values() if int(g["final"].get("period") or 0) > 2),
    "capture_sb_situation_nonnull": sum(1 for o in CAP_ROWS if o.get("sb_situation") is not None),
    "note": "NCAAB capture has sb_situation=None on all rows and no team-foul field; foul/FT analysis is a scoring-rate proxy only.",
}

BLOW_PROXY = {
    "n_games_with_2h_trace": BLOW_N,
    "foul_blowup_proxy_count": BLOW_FOUL,
    "foul_blowup_proxy_rate": (BLOW_FOUL / BLOW_N) if BLOW_N else None,
    "definition": "old-style last-2min scoring rate > 1.5x full-2H scoring rate and >=10 pts in last 2 min; proxy only, not a direct team-foul/FT counter",
    "mean_last2min_pts_per_min": (sum(BLOW_RATES) / len(BLOW_RATES)) if BLOW_RATES else None,
    "mean_2h_pts_per_min": (sum(BLOW_RATE2H) / len(BLOW_RATE2H)) if BLOW_RATE2H else None,
    "late4m_by_lead": LATE4_TABLE,
    "late2m_by_lead": LATE2_TABLE,
    "direct_fouls_available": False,
    "direct_fouls_reason": "capture sb_situation is None on all 70,251 NCAAB rows and fields contain no team fouls; last-4m/last-2m acceleration + margin collapse are the available proxies",
}

VERDICT = "INCONCLUSIVE"
VERDICT_REASON = (
    "Live NCAAB Kalshi candles exist for only 5 ET dates (2026-12-11..15; 193,378 candle_grid rows = 96,689 paired YES/NO snapshots, 38,464 pairs in period 2) and fail the 15+ ET-date F3 gate; "
    "there is no live B1/Kalshi-mid baseline and quote_time_log+results.jsonl is pregame-only. "
    "Paired asks DO allow derived mid/spread (spread<=0.05 verifiable) and proper line-relative cushion accounting. "
    "Under this corrected accounting, pooled 2H cushion boosters (ask .85-.98, derived spread<=.05, cushion>=10) have fee-adjusted ROI per $1 staked near/below zero with 5-date clustered CI crossing zero; no cell survives BH (screen only) and placebos/vetoes do not establish edge. "
    "Historical halftime feature tests are outcome-only; B1 context for F1/F2 is pregame, not a simultaneous halftime line, and F3 has no B1; no executable EDGE/DEPLOYABLE claim. "
    "No maker-ROI claim (raw shadow_quotes.db was offloaded; standardized shadow_sim.parquet exists but no live maker simulation invoked)."
)

metrics = {
    "fbq_id": "FBQ-814",
    "title": "EE all-sport boosters T3: NCAAB live second-half cushion boosters on totals and spreads from live scoreboard state, with a live-price availability gate",
    "verdict": VERDICT,
    "verdict_reason": VERDICT_REASON,
    "generated_at_utc": datetime.now(UTC).isoformat(),
    "script_version": "v3 paired derived-mid line-relative cushion + ET + F3 audit",
    "price_availability": price_availability,
    "derived_spread_audit": SPREAD_AUDIT,
    "data": DATA,
    "blowup_proxy": BLOW_PROXY,
    "spread_cushion_lockin_key_cells": KEY_LOCK,
    "spread_cushion_lockin_all_cells": LOCK_CELLS,
    "total_pace_cushion_key_cells": KEY_TOTAL,
    "total_pace_cushion_all_cells": TOTAL_STATE_CELLS,
    "quote_time_log_results_f3_audit": QUOTE_AUDIT,
    "live_price_5date_snapshot": {
        "source": "research/live_game/ncaab_forward/forward_score_rows.jsonl.gz",
        "dates_et": FWD_META["dates_et"],
        "dates_pt": FWD_META["dates_pt"],
        "n_dates_et": len(FWD_META["dates_et"]),
        "gate_15plus_et_dates_met": len(FWD_META["dates_et"]) >= 15,
        "panel_has_bid_or_mid": True,
        "spread_le_0.05_gate_verifiable": True,
        "derived_spread_audit": SPREAD_AUDIT,
        "cells_n_ge_30": len(CELLS),
        "top_cells_by_roi_per_dollar": CELLS[:15],
        "all_cells": CELLS,
        "profitable_cells_n_ge_50_fee_adjusted": [c for c in CELLS if c["roi_per_dollar_mean"] > 0 and c["n"] >= 50],
        "bh_screen_min_q": min([c["q_bh_screen"] for c in CELLS], default=None),
        "booster_accounting_v3": BOOSTER,
        "caveats": [
            "Only 5 ET dates in live NCAAB forward panel; fails the F3 >=15 ET-date gate (quote_time_log+results.jsonl is pregame-only).",
            "No live B1_market_close real-vig or Kalshi-mid baseline for these live rows.",
            "Derived mid/spread comes from paired YES/NO asks in candle_grid; no independent live bid feed is used; implied bid=1-ask_NO.",
            "Cushion is oriented to the bought side: GAME=backed margin; SPREAD=backed margin vs line-0.5; TOTAL=projected_total at state pace vs line-0.5.",
            "Date-clustered CI has only 5 date clusters; repeated same-game snapshots are correlated; game-first sensitivity is reported per cell.",
            "TOTAL projected final uses state-only linear pace (state_total * 2400 / elapsed_game_sec); it is not a market-implied live total.",
            "GAME duplicate equivalent contracts (home YES vs away NO) are canonicalized to cheapest ask; SPREAD/TOTAL rungs remain distinct contracts.",
            "Exact ceil taker fee per contract = ceil(7*p*(1-p))/100; ROI per $1 staked = mean((y-cost)/cost), portfolio ROI also reported.",
            "No maker-fill simulation: raw shadow_quotes.db was offloaded; standardized shadow_sim.parquet (9,989 rows) exists but is not a live 2H quote panel and no maker claim is made.",
            "Descriptive snapshot only; NOT an EDGE/DEPLOYABLE FIX claim.",
        ],
    },
    "feature_discovery_v3": FD,
    "live_walkforward_pmodel": LIVE_WF,
    "split": {
        "type": "chronological_half_by_et_date (descriptive only; no model fit)",
        "dates_f1": sorted(dates_f1),
        "dates_f2": sorted(dates_f2),
    },
    "guardrails": {
        "synthetic_ask_roi_claimed": False,
        "translated_main_fair_used": False,
        "translated_main_fair_rows_in_fs_legs_global": 631421,
        "real_vig_consensus_used_for_live": False,
        "live_kalshi_asks_used": "descriptive_only_5date_snapshot_no_edge_claim",
        "maker_roi_claimed": False,
        "shadow_sim_exists": os.path.exists(SHADOW_SIM),
        "shadow_quotes_db_status": "raw shadow_quotes.db offloaded/not present; no maker-ROI claim",
        "et_slate_date_used": True,
        "nov28_29_excluded_in_historical": True,
        "exact_ceil_fee_used": True,
        "spread_gate_derived_le_0.05": True,
        "db_opened_read_only": True,
        "sqlite_opened": False,
        "bets_placed": False,
        "live_models_or_recorders_touched": False,
        "git_tracked_outputs_overwritten": False,
        "git_commit_or_push": False,
    },
    "forward_shadow_spec": {
        "needed": "Live NCAAB Kalshi total/spread ladder quotes with both YES/NO asks (implied bid/mid) joined to live_state_v1 at each snapshot; 15+ ET slate dates.",
        "decision_time": "Each 2H scoreboard snapshot (1-min dedup) with line-relative cushion>=10, ask 0.85-0.98, derived spread<=0.05, non-degenerate.",
        "label": "Contract settlement y with exact line semantics: SPREAD wins if backed margin > line-0.5; TOTAL YES over if final total > line-0.5; GAME if backed team wins.",
        "evaluation": "F3-only forward shadow: log ask_yes, ask_no, derived spread/mid at snapshot; taker fee-adjusted ROI per $1 staked; date/game clustered CI; BH across declared cells; dual baseline vs live Kalshi mid and B1 real-vig where available; maker sim only via maker_fill_simulator.py on standardized shadow_sim if a maker claim is ever made.",
        "veto": "Intentional-foul blowup veto: suppress under/leader-cushion on late scoring acceleration (last4m rate >1.5x mid-2H and >=10 pts) or margin collapse risk; capture has no direct team-foul field.",
    },
}

with open(OUT_JSON, "w") as f:
    json.dump(metrics, f, indent=2)

# Markdown report
lines = []
lines.append("# FBQ-814: NCAAB live 2H cushion boosters (state-only + 5-date price snapshot, v3 corrected accounting)")
lines.append("")
lines.append("**Verdict: INCONCLUSIVE (live NCAAB prices exist only for 5 ET dates; fails F3 15-date gate and live dual-baseline gate; no ROI/EDGE claim).**")
lines.append("")
lines.append("## Strongest counterargument first")
lines.append("- Even when a leader/cushion looks locked, intentional fouling, FT parades, overtime, and endgame variance can blow up unders/spreads; the market likely already prices these states. Our corrected 5-date live-price accounting is near/below zero after exact taker fees, with only 5 date clusters and no live Kalshi-mid/B1 baseline. Any all-win subcell is repeated snapshots of a handful of games, not evidence of edge.")
lines.append("")
lines.append("## Price availability gate (required)")
lines.append("- Joined ladder batches contain no NCAAB (leagues only NHL/NBA/NFL).")
bd = price_availability["ncaab_candle_file_breakdown"]
lines.append(f"- NCAAB live Kalshi candles exist: {price_availability['ncaab_candle_files']} files, breakdown={bd}.")
lines.append(f"- Scored forward panel `research/live_game/ncaab_forward/forward_score_rows.jsonl.gz`: rows={FWD_META['n_rows_all']}, candle_grid={FWD_META['n_rows_candle']}, stored_quotes={FWD_META['n_rows_stored']}, series={FWD_META['series_counts_all']}.")
lines.append(f"- Complete paired YES/NO snapshots: {FWD_META['n_pairs']} all periods; {FWD_META['n_pairs_p2']} in period 2 (2H); unpaired keys={FWD_META['n_unpaired']}, y inconsistencies={FWD_META['n_y_inconsistent']}.")
lines.append(f"- Forward date coverage: PT={FWD_META['dates_pt']}, ET={FWD_META['dates_et']}; PT->ET date mismatches={FWD_META['pt_et_mismatch_pairs']} pairs (ticker-date mismatches={FWD_META['ticker_date_mismatch_pairs']} of {FWD_META['ticker_date_checked']} checked). ET dates are used for slate joins.")
lines.append(f"- Derived market audit: spread = ask_YES + ask_NO - 1. All pairs: {SPREAD_AUDIT['all_pairs']}; 2H pairs: {SPREAD_AUDIT['period2_pairs']}.")
lines.append("- **Gate result: only 5 ET dates (<15), so the live F3 coverage gate FAILS.** The quote_time_log+results.jsonl join is pregame-only (see below) and cannot price live 2H states; no live B1/Kalshi-mid baseline exists for these snapshots. No ROI/EDGE claim.")
lines.append("")
lines.append("## Quote_time_log + results F3 coverage audit (pregame panel)")
lines.append(f"- quote_time_log NCAAB rows={QUOTE_AUDIT['ncaab_pregame_rows']}, pregame true rows={QUOTE_AUDIT['ncaab_pregame_true_rows']} (all pregame); NCAAB series={QUOTE_AUDIT['ncaab_series']}.")
lines.append(f"- Global quote_time_log+results settled tickers={QUOTE_AUDIT['global_join']['settled_tickers']} across {QUOTE_AUDIT['global_join']['et_dates_settled']} ET dates; NCAAB settled tickers={QUOTE_AUDIT['ncaab_join']['settled_tickers']} across {QUOTE_AUDIT['ncaab_join']['et_dates_settled']} ET dates, series={QUOTE_AUDIT['ncaab_join_series']}.")
lines.append(f"- NCAAB high-ask NO band ask .85-.98: spread<=.05 rows={QUOTE_AUDIT['ncaab_high_ask_no_band']['ask_85_98_spread_le_05']}, spread<=.06 rows={QUOTE_AUDIT['ncaab_high_ask_no_band']['ask_85_98_spread_le_06']}; YES band <=.05 rows={QUOTE_AUDIT['ncaab_high_ask_yes_band']['ask_85_98_spread_le_05']}.")
lines.append("- Coverage passes as a **pregame** panel, but all rows have pregame=True; it does not provide live 2H quotes for this study.")
lines.append("")
lines.append("## Data: live scoreboard state-only")
lines.append(f"- Capture: {len(FILES)} files, NCAAB rows={len(CAP_ROWS)} (bad JSON skipped={BAD_JSON}); games={len(GAMES)}, final games={len(FINAL_GAMES)}, OT games={DATA['capture_ncaab_ot_games']}.")
lines.append(f"- ET slate_date range: {DATA['date_min']}..{DATA['date_max']} ({DATA['n_dates_et']} dates). 2H snapshots (1-min dedup, period==2): {len(STATE_RECORDS)}.")
lines.append(f"- Capture final vs fs_ncaab_features overlap games={cap_overlap}, score mismatches={score_mismatch}. NCAAB capture `sb_situation` non-null rows={DATA['capture_sb_situation_nonnull']} (no direct team-foul field).")
lines.append("")
lines.append("## Spread/leader cushion lock-in (state-only; NOT ROI)")
lines.append("Leader at snapshot eventually wins; no market line. Wilson 95% CI; game-dedup sensitivity in JSON.")
lines.append("")
lines.append("| window | margin>= | n | games | dates | leader_win_rate | 95% CI | blowup_rate |")
lines.append("|---|---:|---:|---:|---:|---:|---|---:|")
for c in KEY_LOCK:
    lines.append(f"| {c['min_remaining_band']} | {c['margin_thresh']} | {c['n']} | {c['games']} | {c['dates']} | {c['leader_win_rate']:.3f} | [{c['leader_win_ci95_low']:.3f}, {c['leader_win_ci95_high']:.3f}] | {c['leader_blowup_rate']:.3f} |")
lines.append("")
lines.append("## Totals/pace cushion (state-only; NOT ROI)")
lines.append("`under_vs_pace` = final total <= pace-projected total at snapshot. No live line/ask in this table; live line-relative cells are below.")
lines.append("")
lines.append("| window | margin>= | pace<= | n | games | under_vs_pace | mean overrun pts |")
lines.append("|---|---:|---:|---:|---:|---:|---:|")
for c in KEY_TOTAL:
    uv = c.get("under_vs_pace_rate")
    mo = c.get("mean_overrun_pts_vs_pace")
    lines.append(f"| {c['min_remaining_band']} | {c['margin_thresh']} | {c['pace_max']} | {c['n']} | {c['games']} | {'' if uv is None else f'{uv:.3f}'} | {'' if mo is None else f'{mo:.2f}'} |")
lines.append("")
lines.append("## Intentional-foul / late scoring blowup proxies (no direct fouls)")
lines.append(f"- Old-style full-2H vs last-2min proxy: {BLOW_FOUL}/{BLOW_N} games ({100.0*BLOW_FOUL/BLOW_N if BLOW_N else 0:.2f}%); mean last2m={BLOW_PROXY['mean_last2min_pts_per_min']:.2f} pts/min vs 2H={BLOW_PROXY['mean_2h_pts_per_min']:.2f}.")
lines.append("- Direct limitation: `sb_situation` is null on all NCAAB capture rows and no team-foul field exists; the tables below are scoring-rate/margin-collapse proxies, not foul counts.")
lines.append("")
lines.append("### Last-4-minute window, by lead at window start")
lines.append("| lead bucket | n games | dates | blown (final) | blown (reg) | collapse>=6 | collapse>=10 | foul proxy | mean late/mid rate | mean late pts/min | mean mid-2H pts/min |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for t in LATE4_TABLE:
    lines.append(f"| {t['lead_bucket']} | {t['n_games']} | {t['dates']} | {t['blown_lead_rate_final']:.3f} | {t['blown_lead_rate_regulation']:.3f} | {t['margin_collapse_ge6_rate_final']:.3f} | {t['margin_collapse_ge10_rate_final']:.3f} | {t['foul_proxy_rate']:.3f} | {t['mean_late_minus_mid_rate_ratio']:.2f} | {t['mean_late_pts_per_min']:.2f} | {t['mean_mid2h_pts_per_min']:.2f} |")
lines.append("")
lines.append("### Last-2-minute window, by lead at window start")
lines.append("| lead bucket | n games | dates | blown (final) | blown (reg) | collapse>=6 | collapse>=10 | foul proxy | mean late/mid rate | mean late pts/min | mean mid-2H pts/min |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for t in LATE2_TABLE:
    lines.append(f"| {t['lead_bucket']} | {t['n_games']} | {t['dates']} | {t['blown_lead_rate_final']:.3f} | {t['blown_lead_rate_regulation']:.3f} | {t['margin_collapse_ge6_rate_final']:.3f} | {t['margin_collapse_ge10_rate_final']:.3f} | {t['foul_proxy_rate']:.3f} | {t['mean_late_minus_mid_rate_ratio']:.2f} | {t['mean_late_pts_per_min']:.2f} | {t['mean_mid2h_pts_per_min']:.2f} |")
lines.append("")
lines.append("## Feature discovery v3 (walk-forward, multiplicity)")
fm = FD["meta"]
lines.append(f"- Historical halftime-state tests (F1/F2/F3, regulation only, Nov 28-29 excluded) + live expanding-date 2H tests: formal tests={fm.get('n_formal_tests')}, BH q<=0.05 improvements={fm.get('n_bh_improvements')}, Holm improvements={fm.get('n_holm_improvements')}.")
lines.append("- New historical features (strictly prior/halftime-known): new1 pace-dev x big-lead, new2 leader-continuity x |lead|, new3 halftime points per predicted possession; live ex-ante features: cushion_erosion, margin_slope_5min.")
lines.append(f"- B1 real-vig context joined for F1 test season 2025 and F2 test season 2026 only ({fm.get('n_market_baseline_context_records')} context records); F3 B1 rows available={fm.get('f3_b1_rows_available')}, Kalshi live mid baseline available=False. B1 is pregame close, not a simultaneous halftime line; context only, not an executable dual-baseline pass.")
lines.append("- Full per-test delta Brier/logloss, date-cluster bootstrap CI, BH/Holm and B1 context in JSON `feature_discovery_v3`.")
lines.append("")
lines.append("## Live 5-date booster accounting v3 (corrected, DESCRIPTIVE ONLY, NOT EDGE)")
lines.append("- Flags: derived mid/spread available=True; spread<=0.05 gate verifiable=True; 15+ ET dates met=False. Exact fee per contract; ROI per $1 staked = mean((y-cost)/cost); portfolio ROI in JSON.")
lines.append("")
lines.append("| pooled definition | n | games | dates | hit | mean ask | derived spread | hit-ask | ROI/$1 staked | blowup |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for k in ["pooled_game_spread_cushion10", "pooled_game_spread_cushion15", "pooled_total_under_cushion10", "pooled_total_over_cushion10", "pooled_all_cushion10", "pooled_game_spread_cushion10_veto_pace_ge1.3_removed", "pooled_game_spread_cushion10_veto_erosion_ge5_removed", "pooled_game_spread_cushion10_veto_both_removed", "placebo_game_spread_no_cushion", "placebo_total_under_no_cushion", "pooled_spread06_sensitivity"]:
    c = BOOSTER.get(k, {})
    if not c or c.get("n", 0) == 0:
        lines.append(f"| {k} | 0 | - | - | - | - | - | - | - | - |")
        continue
    lines.append(f"| {k} | {c['n']} | {c['games']} | {c['dates']} | {c['hit_rate']:.3f} | {c['mean_ask']:.3f} | {c['mean_derived_spread']:.3f} | {c['hit_minus_ask']:+.3f} | {c['roi_per_dollar_mean']:+.4f} | {c['blowup_rate']:.3f} |")
lines.append("")
ci = BOOSTER["pooled_game_spread_cushion10_date_clustered_ci"]
lines.append(f"- Pooled GAME/SPREAD cushion>=10 date-clustered 95% CI (5 date clusters): ROI/$1={ci.get('roi_mean_per_dollar')}, CI=[{ci.get('ci95_low')}, {ci.get('ci95_high')}]. CI crosses zero / negative; <15 dates, no live dual baseline.")
lines.append(f"- BH screen across {len(CELLS)} cells (n>=30; game-effective screen only, NOT a pass): min q={metrics['live_price_5date_snapshot']['bh_screen_min_q']}; profitable n>=50 cells={len(metrics['live_price_5date_snapshot']['profitable_cells_n_ge_50_fee_adjusted'])}.")
lines.append("- Top corrected cells by ROI/$1 staked (descriptive; repeated snapshots and 5 dates only):")
lines.append("")
lines.append("| series_side | window | cushion>= | n | games | dates | hit | mean ask | spread | hit-ask | ROI/$1 | blowup |")
lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for c in CELLS[:10]:
    lines.append(f"| {c['series_side']} | {c['window']} | {c['cushion_ge']} | {c['n']} | {c['games']} | {c['dates']} | {c['hit_rate']:.3f} | {c['mean_ask']:.3f} | {c['mean_derived_spread']:.3f} | {c['hit_minus_ask']:+.3f} | {c['roi_per_dollar_mean']:+.4f} | {c['blowup_rate']:.3f} |")
lines.append("")
lines.append("Caveats:")
for cav in metrics["live_price_5date_snapshot"]["caveats"]:
    lines.append(f"- {cav}")
lines.append("")
lines.append("## Walk-forward p_model (capture scoreboard snapshots, state-only)")
lines.append(f"- {LIVE_WF['method']}.")
lines.append(f"- OOS rows (excluding first ET date)={LIVE_WF['n_oos_rows_excl_first_date']}; Brier p_model={LIVE_WF['brier_p_model_oos']:.4f} vs flat 0.5={LIVE_WF['brier_flat_0.5_oos']:.4f} (flat is not a market baseline).")
lines.append("")
lines.append("## Guardrails / what was NOT claimed")
lines.append("- No synthetic-ask ROI; no translated_main_fair ROI (631,421 translated_main_fair rows in fs_parlay_legs globally, used=0); no real-vig live consensus baseline claimed.")
lines.append("- Live Kalshi asks used only for descriptive 5-date snapshot; no ROI/EDGE/DEPLOYABLE claim.")
lines.append("- No maker-ROI claim; raw shadow_quotes.db was offloaded, standardized shadow_sim.parquet exists (9,989 rows) but no live maker simulation was run.")
lines.append("- ET slate dates via America/New_York; Nov 28-29 excluded in historical fits; exact ceil taker fee; derived spread<=0.05; no SQLite opened/written; no bets/RFQs; no live models/recorders touched; no git commit/push.")
lines.append("")
lines.append("## Forward shadow spec")
for k, v in metrics["forward_shadow_spec"].items():
    lines.append(f"- **{k}**: {v}")
lines.append("")
lines.append("## Verdict")
lines.append(f"**{VERDICT}** — {VERDICT_REASON}")

with open(OUT_MD, "w") as f:
    f.write("\n".join(lines) + "\n")

print(json.dumps({
    "verdict": VERDICT,
    "capture_final_games": len(FINAL_GAMES),
    "capture_rows": len(CAP_ROWS),
    "snapshot_records": len(STATE_RECORDS),
    "dates": len(ALL_DATES),
    "forward_rows": FWD_META["n_rows_all"],
    "forward_pairs": FWD_META["n_pairs"],
    "forward_pairs_p2": FWD_META["n_pairs_p2"],
    "forward_dates_et": len(FWD_META["dates_et"]),
    "cells": len(CELLS),
    "pooled_gs10": {k: BOOSTER["pooled_game_spread_cushion10"].get(k) for k in ["n","games","dates","hit_rate","mean_ask","roi_per_dollar_mean","blowup_rate"]},
    "feature_tests": FD["meta"].get("n_formal_tests"),
    "feature_bh": FD["meta"].get("n_bh_improvements"),
    "quote_global_settled": QUOTE_AUDIT["global_join"]["settled_tickers"],
    "quote_ncaab_settled": QUOTE_AUDIT["ncaab_join"]["settled_tickers"],
}, indent=2))
