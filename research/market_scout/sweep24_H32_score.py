#!/usr/bin/env python3
"""Sweep 24 / H32: NBA & NHL Kalshi Game-Line FLB & Devigged Sportsbook Gap Audit.

Preregistration: research/market_scout/prereg_2026-12-24_H32_nba_nhl_gameline_flb_and_book_gap.md
Strictly read-only over data/master.db (mode=ro&immutable=1).
"""
import json
import math
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np

DB_URI = "file:data/master.db?mode=ro&immutable=1"
OUT_JSON = Path("research/market_scout/sweep24_H32_results_2026-12-24.json")
SEED = 20261224
B_BOOT = 2000


def parse_iso(ts: str) -> datetime:
    if ts.endswith("Z"):
        ts = ts[:-1] + "+00:00"
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def amer_to_prob(odds: float):
    if odds is None:
        return None
    try:
        o = float(odds)
    except (TypeError, ValueError):
        return None
    if o == 0:
        return None
    if -1.0 < o < 1.0:
        # already probability if stored as decimal in (0,1)
        return o if 0.0 < o < 1.0 else None
    if o >= 100:
        return 100.0 / (o + 100.0)
    if o <= -100:
        return (-o) / ((-o) + 100.0)
    return None


def fee_centicent(p: float) -> float:
    raw = 0.07 * p * (1.0 - p)
    total = math.ceil(round((p + raw) * 10000.0, 9)) / 10000.0
    return max(0.0, total - p)


def fee_1c(p: float) -> float:
    return math.ceil(round(0.07 * p * (1.0 - p) * 100.0, 9)) / 100.0


def price_bucket(p: float) -> str:
    if p < 0.20:
        return "L1 [0.02,0.20)"
    if p < 0.40:
        return "L2 [0.20,0.40)"
    if p < 0.60:
        return "M  [0.40,0.60)"
    if p < 0.80:
        return "F1 [0.60,0.80)"
    if p < 0.90:
        return "F2 [0.80,0.90)"
    return "F3 [0.90,0.98]"


def spread_bucket(sp) -> str:
    if sp is None:
        return "null"
    if sp <= 0.020001:
        return "tight (<=0.02)"
    if sp <= 0.050001:
        return "medium (0.02,0.05]"
    return "wide (>0.05)"


def gap_bucket(g: float) -> str:
    if g < 0.0:
        return "< 0"
    if g < 0.01:
        return "[0, +0.01)"
    if g < 0.02:
        return "[+0.01, +0.02)"
    return ">= +0.02"


def grade_row(market: str, selection: str, line, home_score: int, away_score: int):
    sel = (selection or "").lower()
    if market == "ML":
        if home_score == away_score:
            return None  # tie/push
        if sel == "home":
            return 1 if home_score > away_score else 0
        if sel == "away":
            return 1 if away_score > home_score else 0
        return None
    if line is None:
        return None
    if market == "SPREAD":
        if sel == "home":
            diff = home_score + line - away_score
        elif sel == "away":
            diff = away_score + line - home_score
        else:
            return None
        if abs(diff) < 1e-9:
            return None  # push
        return 1 if diff > 0 else 0
    if market == "TOTAL":
        tot = home_score + away_score
        if abs(tot - line) < 1e-9:
            return None  # push
        if sel == "over":
            return 1 if tot > line else 0
        if sel == "under":
            return 1 if tot < line else 0
        return None
    return None


def cluster_boot_stats(rows: list, rng: np.random.Generator):
    n = len(rows)
    if n == 0:
        return {"n": 0, "n_games": 0}
    by_ev = defaultdict(list)
    for r in rows:
        by_ev[r["event_id"]].append(r)
    ev_keys = list(by_ev.keys())
    n_games = len(ev_keys)

    ev_hits = np.array([sum(x["hit"] for x in by_ev[k]) for k in ev_keys], dtype=np.float64)
    ev_asks = np.array([sum(x["ask"] for x in by_ev[k]) for k in ev_keys], dtype=np.float64)
    ev_cnts = np.array([len(by_ev[k]) for k in ev_keys], dtype=np.float64)
    ev_cost = np.array([sum(x["cost"] for x in by_ev[k]) for k in ev_keys], dtype=np.float64)
    ev_pnl = np.array([sum(x["pnl"] for x in by_ev[k]) for k in ev_keys], dtype=np.float64)
    ev_cost1 = np.array([sum(x["cost_1c"] for x in by_ev[k]) for k in ev_keys], dtype=np.float64)
    ev_pnl1 = np.array([sum(x["pnl_1c"] for x in by_ev[k]) for k in ev_keys], dtype=np.float64)

    tot_cnt = ev_cnts.sum()
    hit_rate = float(ev_hits.sum() / tot_cnt)
    mean_ask = float(ev_asks.sum() / tot_cnt)
    gap_pp = (hit_rate - mean_ask) * 100.0
    net_roi = float(ev_pnl.sum() / ev_cost.sum()) * 100.0
    net_roi_1c = float(ev_pnl1.sum() / ev_cost1.sum()) * 100.0
    gross_roi = float((ev_hits.sum() - ev_asks.sum()) / ev_asks.sum()) * 100.0

    idx = rng.integers(0, n_games, size=(B_BOOT, n_games))
    b_pnl = ev_pnl[idx].sum(axis=1)
    b_cost = ev_cost[idx].sum(axis=1)
    b_roi = (b_pnl / b_cost) * 100.0

    b_hits = ev_hits[idx].sum(axis=1)
    b_asks = ev_asks[idx].sum(axis=1)
    b_cnt = ev_cnts[idx].sum(axis=1)
    b_gap = ((b_hits - b_asks) / b_cnt) * 100.0

    roi_lo, roi_hi = np.percentile(b_roi, [2.5, 97.5])
    gap_lo, gap_hi = np.percentile(b_gap, [2.5, 97.5])

    return {
        "n": int(n),
        "n_games": int(n_games),
        "hit_rate_pct": round(hit_rate * 100.0, 2),
        "mean_ask_pct": round(mean_ask * 100.0, 2),
        "gap_pp": round(gap_pp, 2),
        "gap_ci": [round(float(gap_lo), 2), round(float(gap_hi), 2)],
        "gross_roi_pct": round(gross_roi, 2),
        "net_roi_pct": round(net_roi, 2),
        "net_roi_ci": [round(float(roi_lo), 2), round(float(roi_hi), 2)],
        "net_roi_1c_pct": round(net_roi_1c, 2),
    }


def cluster_boot_diff(rows_a: list, rows_b: list, rng: np.random.Generator):
    if not rows_a or not rows_b:
        return None
    by_ev_a = defaultdict(list)
    by_ev_b = defaultdict(list)
    all_evs = set()
    for r in rows_a:
        by_ev_a[r["event_id"]].append(r)
        all_evs.add(r["event_id"])
    for r in rows_b:
        by_ev_b[r["event_id"]].append(r)
        all_evs.add(r["event_id"])
    ev_keys = sorted(all_evs)
    ng = len(ev_keys)

    pa = np.array([sum(x["pnl"] for x in by_ev_a[k]) for k in ev_keys], dtype=np.float64)
    ca = np.array([sum(x["cost"] for x in by_ev_a[k]) for k in ev_keys], dtype=np.float64)
    pb = np.array([sum(x["pnl"] for x in by_ev_b[k]) for k in ev_keys], dtype=np.float64)
    cb = np.array([sum(x["cost"] for x in by_ev_b[k]) for k in ev_keys], dtype=np.float64)

    diff_pt = (pa.sum() / ca.sum() - pb.sum() / cb.sum()) * 100.0
    idx = rng.integers(0, ng, size=(B_BOOT, ng))
    sca = ca[idx].sum(axis=1)
    scb = cb[idx].sum(axis=1)
    valid = (sca > 0) & (scb > 0)
    bd = (pa[idx].sum(axis=1)[valid] / sca[valid] - pb[idx].sum(axis=1)[valid] / scb[valid]) * 100.0
    lo, hi = np.percentile(bd, [2.5, 97.5])
    return {
        "diff_roi_pp": round(float(diff_pt), 2),
        "ci": [round(float(lo), 2), round(float(hi), 2)],
        "n_a": len(rows_a),
        "n_b": len(rows_b),
        "n_games_union": ng,
    }


def main():
    con = sqlite3.connect(DB_URI, uri=True)
    events = con.execute(
        """
        SELECT event_id, league, start_utc, home, away, home_score, away_score
        FROM events
        WHERE completed = 1
          AND league IN ('nba', 'nhl')
          AND start_utc >= '2026-10-20'
          AND start_utc < '2026-12-25'
          AND home_score IS NOT NULL
          AND away_score IS NOT NULL
        ORDER BY start_utc
        """
    ).fetchall()

    print(f"Loaded {len(events)} completed NBA/NHL events")
    ev_map = {}
    for eid, lg, st, home, away, hs, as_ in events:
        st_dt = parse_iso(st)
        ev_map[eid] = {
            "event_id": eid,
            "league": lg,
            "start_utc": st,
            "start_dt": st_dt,
            "cutoff_dt": st_dt - timedelta(minutes=2),
            "period": "Dec" if st >= "2026-12-01" else "Oct-Nov",
            "home_score": int(hs),
            "away_score": int(as_),
        }

    # Pull last pre-tip Kalshi quote per (event_id, market, selection, line)
    # and all pre-tip DraftKings & LowVig.ag quotes per event
    kalshi_last = {}  # (eid, market, selection, line) -> dict
    book_snaps = defaultdict(lambda: defaultdict(dict))  # (book, eid, market, line_key, fetched_at) -> {sel: prob}
    dk_main_lines = {}  # (eid, market) -> (latest_fetched_at, line)

    eids = list(ev_map.keys())
    BATCH = 40
    for i in range(0, len(eids), BATCH):
        batch = eids[i : i + BATCH]
        ph = ",".join("?" * len(batch))
        # Kalshi
        q_kal = con.execute(
            f"""
            SELECT event_id, market, selection, line, ask, spread, volume, fetched_at
            FROM quotes
            WHERE event_id IN ({ph})
              AND book = 'Kalshi'
              AND market IN ('ML', 'SPREAD', 'TOTAL')
              AND pregame = 1
              AND ask IS NOT NULL
              AND ask >= 0.02
              AND ask <= 0.98
            """,
            batch,
        )
        for eid, mkt, sel, line, ask, spread, vol, fa in q_kal:
            if not fa:
                continue
            fa_dt = parse_iso(fa)
            if fa_dt > ev_map[eid]["cutoff_dt"]:
                continue
            sel_l = (sel or "").lower()
            line_k = None if line is None else round(float(line), 2)
            key = (eid, mkt, sel_l, line_k)
            prev = kalshi_last.get(key)
            if prev is None or fa_dt > prev["fa_dt"]:
                kalshi_last[key] = {
                    "event_id": eid,
                    "league": ev_map[eid]["league"],
                    "period": ev_map[eid]["period"],
                    "market": mkt,
                    "selection": sel_l,
                    "line": line_k,
                    "ask": float(ask),
                    "spread": None if spread is None else float(spread),
                    "volume": None if vol is None else float(vol),
                    "fetched_at": fa,
                    "fa_dt": fa_dt,
                }

        # DraftKings + LowVig.ag
        q_bk = con.execute(
            f"""
            SELECT event_id, book, market, selection, line, price, fetched_at
            FROM quotes
            WHERE event_id IN ({ph})
              AND book IN ('DraftKings', 'LowVig.ag')
              AND market IN ('ML', 'SPREAD', 'TOTAL')
              AND pregame = 1
              AND price IS NOT NULL
            """,
            batch,
        )
        for eid, bk, mkt, sel, line, price, fa in q_bk:
            if not fa:
                continue
            fa_dt = parse_iso(fa)
            if fa_dt > ev_map[eid]["cutoff_dt"]:
                continue
            prob = amer_to_prob(price)
            if prob is None:
                continue
            sel_l = (sel or "").lower()
            line_k = None if line is None else round(float(line), 2)
            # For SPREAD, pair home line L with away line -L using canonical home_line
            if mkt == "SPREAD" and line_k is not None:
                canon_line = line_k if sel_l == "home" else round(-line_k, 2)
            else:
                canon_line = line_k
            book_snaps[(bk, eid, mkt, canon_line)][fa][sel_l] = (prob, fa_dt, line_k)
            if bk == "DraftKings" and mkt in ("SPREAD", "TOTAL") and canon_line is not None:
                prev_m = dk_main_lines.get((eid, mkt))
                if prev_m is None or fa_dt > prev_m[0]:
                    dk_main_lines[(eid, mkt)] = (fa_dt, canon_line)

    # Pre-build devigged snapshots per (book, eid, mkt, canon_line) -> list of (fa_dt, {sel: p_fair})
    devig_index = defaultdict(list)
    for (bk, eid, mkt, canon_line), by_fa in book_snaps.items():
        pair_sels = ("home", "away") if mkt in ("ML", "SPREAD") else ("over", "under")
        for fa, sel_dict in by_fa.items():
            if pair_sels[0] in sel_dict and pair_sels[1] in sel_dict:
                p0, dt0, _ = sel_dict[pair_sels[0]]
                p1, _, _ = sel_dict[pair_sels[1]]
                s = p0 + p1
                if 0.95 <= s <= 1.25:
                    devig_index[(bk, eid, mkt, canon_line)].append(
                        (dt0, {pair_sels[0]: p0 / s, pair_sels[1]: p1 / s})
                    )

    # Grade Kalshi rows and join DK / LowVig
    graded = []
    pushes = 0
    for key, r in kalshi_last.items():
        ev = ev_map[r["event_id"]]
        hit = grade_row(r["market"], r["selection"], r["line"], ev["home_score"], ev["away_score"])
        if hit is None:
            pushes += 1
            continue
        p = r["ask"]
        f_cc = fee_centicent(p)
        f_1c = fee_1c(p)
        cost = p + f_cc
        cost_1c = p + f_1c
        r["hit"] = hit
        r["fee"] = f_cc
        r["cost"] = cost
        r["pnl"] = (1.0 - cost) if hit == 1 else -cost
        r["cost_1c"] = cost_1c
        r["pnl_1c"] = (1.0 - cost_1c) if hit == 1 else -cost_1c
        r["bucket"] = price_bucket(p)
        r["spread_bucket"] = spread_bucket(r["spread"])

        # Main vs Alt
        if r["market"] == "ML":
            r["line_type"] = "main"
            canon_line = None
        else:
            canon_line = r["line"] if (r["market"] == "TOTAL" or r["selection"] == "home") else (None if r["line"] is None else round(-r["line"], 2))
            dk_m = dk_main_lines.get((r["event_id"], r["market"]))
            if dk_m is not None and canon_line is not None and abs(canon_line - dk_m[1]) < 1e-6:
                r["line_type"] = "main"
            elif dk_m is not None:
                r["line_type"] = "alt"
            else:
                r["line_type"] = "unknown"

        # Nearest DK / LowVig within +-60 min
        for bk, field in [("DraftKings", "p_dk"), ("LowVig.ag", "p_lv")]:
            cands = devig_index.get((bk, r["event_id"], r["market"], canon_line))
            best_p = None
            best_dt_sec = 3601.0
            if cands:
                for dt0, pmap in cands:
                    dsec = abs((dt0 - r["fa_dt"]).total_seconds())
                    if dsec < best_dt_sec:
                        best_dt_sec = dsec
                        best_p = pmap[r["selection"]]
            r[field] = best_p
            if best_p is not None:
                r[f"gap_{field}"] = best_p - cost
        graded.append(r)

    print(f"Graded Kalshi pre-tip sides: {len(graded)} (pushes/ties excluded: {pushes})")

    rng = np.random.default_rng(SEED)
    out = {
        "meta": {
            "n_events_total": len(events),
            "n_nba_events": sum(1 for e in ev_map.values() if e["league"] == "nba"),
            "n_nhl_events": sum(1 for e in ev_map.values() if e["league"] == "nhl"),
            "n_graded_sides": len(graded),
            "n_pushes_excluded": pushes,
            "bootstrap_B": B_BOOT,
            "seed": SEED,
        },
        "H32a_flb": {},
        "H32a_flb_diff": {},
        "H32a_by_market": {},
        "H32a_main_vs_alt": {},
        "H32b_dk_gap": {},
        "H32b_lowvig_gap_nba_octnov": {},
        "H32c_spread_width": {},
    }

    BUCKETS = [
        "L1 [0.02,0.20)",
        "L2 [0.20,0.40)",
        "M  [0.40,0.60)",
        "F1 [0.60,0.80)",
        "F2 [0.80,0.90)",
        "F3 [0.90,0.98]",
    ]

    # H32a pooled by sport & period
    for lg in ["nba", "nhl"]:
        out["H32a_flb"][lg] = {}
        out["H32a_flb_diff"][lg] = {}
        for per in ["Full", "Oct-Nov", "Dec"]:
            sub = [r for r in graded if r["league"] == lg and (per == "Full" or r["period"] == per)]
            out["H32a_flb"][lg][per] = {"ALL": cluster_boot_stats(sub, rng)}
            for b in BUCKETS:
                out["H32a_flb"][lg][per][b] = cluster_boot_stats([r for r in sub if r["bucket"] == b], rng)
            favs = [r for r in sub if r["bucket"] in ("F2 [0.80,0.90)", "F3 [0.90,0.98]")]
            dogs = [r for r in sub if r["bucket"] in ("L1 [0.02,0.20)", "L2 [0.20,0.40)")]
            out["H32a_flb_diff"][lg][per] = cluster_boot_diff(favs, dogs, rng)

    # H32a by (sport, market, bucket) - Full and Dec
    for lg in ["nba", "nhl"]:
        out["H32a_by_market"][lg] = {}
        for mkt in ["ML", "SPREAD", "TOTAL"]:
            out["H32a_by_market"][lg][mkt] = {}
            for per in ["Full", "Oct-Nov", "Dec"]:
                sub = [r for r in graded if r["league"] == lg and r["market"] == mkt and (per == "Full" or r["period"] == per)]
                out["H32a_by_market"][lg][mkt][per] = {"ALL": cluster_boot_stats(sub, rng)}
                for b in BUCKETS:
                    out["H32a_by_market"][lg][mkt][per][b] = cluster_boot_stats([r for r in sub if r["bucket"] == b], rng)

    # H32a main vs alt on SPREAD and TOTAL
    for lg in ["nba", "nhl"]:
        out["H32a_main_vs_alt"][lg] = {}
        for lt in ["main", "alt"]:
            sub = [r for r in graded if r["league"] == lg and r["market"] in ("SPREAD", "TOTAL") and r["line_type"] == lt]
            out["H32a_main_vs_alt"][lg][lt] = {"ALL": cluster_boot_stats(sub, rng)}
            for b in BUCKETS:
                out["H32a_main_vs_alt"][lg][lt][b] = cluster_boot_stats([r for r in sub if r["bucket"] == b], rng)

    # H32b DK gap
    GAP_BUCKETS = ["< 0", "[0, +0.01)", "[+0.01, +0.02)", ">= +0.02"]
    for lg in ["all", "nba", "nhl"]:
        out["H32b_dk_gap"][lg] = {}
        for per in ["Full", "Oct-Nov", "Dec"]:
            sub = [
                r for r in graded
                if r.get("p_dk") is not None
                and (lg == "all" or r["league"] == lg)
                and (per == "Full" or r["period"] == per)
            ]
            out["H32b_dk_gap"][lg][per] = {"ALL": cluster_boot_stats(sub, rng)}
            for gb in GAP_BUCKETS:
                out["H32b_dk_gap"][lg][per][gb] = cluster_boot_stats(
                    [r for r in sub if gap_bucket(r["gap_p_dk"]) == gb], rng
                )
            out["H32b_dk_gap"][lg][per][">= +0.01_pooled"] = cluster_boot_stats(
                [r for r in sub if r["gap_p_dk"] >= 0.01], rng
            )

    # H32b LowVig sharp-book benchmark (Oct-Nov NBA)
    lv_sub = [r for r in graded if r["league"] == "nba" and r.get("p_lv") is not None]
    out["H32b_lowvig_gap_nba_octnov"]["ALL"] = cluster_boot_stats(lv_sub, rng)
    for gb in GAP_BUCKETS:
        out["H32b_lowvig_gap_nba_octnov"][gb] = cluster_boot_stats(
            [r for r in lv_sub if gap_bucket(r["gap_p_lv"]) == gb], rng
        )
    out["H32b_lowvig_gap_nba_octnov"][">= +0.01_pooled"] = cluster_boot_stats(
        [r for r in lv_sub if r["gap_p_lv"] >= 0.01], rng
    )

    # H32c spread width
    SP_BUCKETS = ["tight (<=0.02)", "medium (0.02,0.05]", "wide (>0.05)", "null"]
    for lg in ["nba", "nhl"]:
        out["H32c_spread_width"][lg] = {}
        for per in ["Full", "Oct-Nov", "Dec"]:
            sub = [r for r in graded if r["league"] == lg and (per == "Full" or r["period"] == per)]
            out["H32c_spread_width"][lg][per] = {}
            for sb in SP_BUCKETS:
                out["H32c_spread_width"][lg][per][sb] = cluster_boot_stats(
                    [r for r in sub if r["spread_bucket"] == sb], rng
                )
            tight = [r for r in sub if r["spread_bucket"] == "tight (<=0.02)"]
            wide = [r for r in sub if r["spread_bucket"] == "wide (>0.05)"]
            out["H32c_spread_width"][lg][per]["diff_tight_minus_wide"] = cluster_boot_diff(tight, wide, rng)

    OUT_JSON.write_text(json.dumps(out, indent=2))
    print(f"Wrote {OUT_JSON}")

    # Compact console summary
    print("\n=== H32a POOLED FLB (Full) ===")
    for lg in ["nba", "nhl"]:
        print(f"--- {lg.upper()} (FLB diff F2uF3 - L1uL2 = {out['H32a_flb_diff'][lg]['Full']}) ---")
        for b in ["ALL"] + BUCKETS:
            s = out["H32a_flb"][lg]["Full"][b]
            if s["n"] == 0: continue
            s_dec = out["H32a_flb"][lg]["Dec"][b]
            print(f"  {b:16s} | n={s['n']:5d} ({s['n_games']:3d}g) hit={s['hit_rate_pct']:5.2f}% ask={s['mean_ask_pct']:5.2f}% gap={s['gap_pp']:+5.2f}pp | netROI={s['net_roi_pct']:+6.2f}% {s['net_roi_ci']} | Dec={s_dec.get('net_roi_pct', 'NA')}%")

    print("\n=== H32a PASSING CELLS CHECK (sport x market x bucket: n>=100, games>=30, Full CI_lo>0) ===")
    passing = []
    for lg in ["nba", "nhl"]:
        for mkt in ["ML", "SPREAD", "TOTAL"]:
            for b in BUCKETS:
                s = out["H32a_by_market"][lg][mkt]["Full"][b]
                if s["n"] >= 100 and s["n_games"] >= 30 and s["net_roi_ci"][0] > 0:
                    s_dec = out["H32a_by_market"][lg][mkt]["Dec"][b]
                    passing.append((lg, mkt, b, s, s_dec))
    print("Passing cells:", len(passing))
    for lg, mkt, b, s, s_dec in passing:
        print(f"  PASS? {lg} {mkt} {b}: Full={s['net_roi_pct']}% {s['net_roi_ci']} (n={s['n']}) | Dec={s_dec.get('net_roi_pct')}% {s_dec.get('net_roi_ci')} (n={s_dec.get('n')})")

    print("\n=== H32b DK EXACT-LINE GAP (ALL NBA+NHL, Full & Dec) ===")
    for gb in ["ALL"] + GAP_BUCKETS + [">= +0.01_pooled"]:
        s = out["H32b_dk_gap"]["all"]["Full"][gb]
        sd = out["H32b_dk_gap"]["all"]["Dec"][gb]
        if s["n"] == 0: continue
        print(f"  {gb:16s} | n={s['n']:4d} ({s['n_games']:3d}g) hit={s['hit_rate_pct']:5.2f}% ask={s['mean_ask_pct']:5.2f}% | netROI={s['net_roi_pct']:+6.2f}% {s['net_roi_ci']} | Dec n={sd['n']} ROI={sd.get('net_roi_pct')}%")

    print("\n=== H32b LOWVIG SHARP-BOOK GAP (Oct-Nov NBA) ===")
    for gb in ["ALL"] + GAP_BUCKETS + [">= +0.01_pooled"]:
        s = out["H32b_lowvig_gap_nba_octnov"][gb]
        if s["n"] == 0: continue
        print(f"  {gb:16s} | n={s['n']:4d} ({s['n_games']:3d}g) hit={s['hit_rate_pct']:5.2f}% ask={s['mean_ask_pct']:5.2f}% | netROI={s['net_roi_pct']:+6.2f}% {s['net_roi_ci']}")

    print("\n=== H32c SPREAD WIDTH (Full) ===")
    for lg in ["nba", "nhl"]:
        print(f"--- {lg.upper()} diff(tight-wide)={out['H32c_spread_width'][lg]['Full']['diff_tight_minus_wide']} ---")
        for sb in SP_BUCKETS:
            s = out["H32c_spread_width"][lg]["Full"][sb]
            if s["n"] == 0: continue
            print(f"  {sb:20s} | n={s['n']:5d} ({s['n_games']:3d}g) netROI={s['net_roi_pct']:+6.2f}% {s['net_roi_ci']}")


if __name__ == "__main__":
    main()
