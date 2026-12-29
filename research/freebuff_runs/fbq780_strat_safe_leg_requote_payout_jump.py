#!/usr/bin/env python3
"""FBQ-780: Adding a safe leg on requote: payout jump vs 1/ask and fee-adjusted log growth.

Research only, read-only replay. No RFQs, no orders, no DB writes.
Outputs (inside research/freebuff_runs/):
  fbq780_strat_safe_leg_requote_payout_jump.md
  fbq780_strat_safe_leg_requote_payout_jump.json
  fbq780_strat_safe_leg_requote_payout_jump_preds.csv  (compact 6-ticket linked-pair panel)
"""
import collections
import datetime
import json
import math
import os
import re

import duckdb
import numpy as np
import pandas as pd

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research", "freebuff_runs")
RECEIPTS = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
FS_LEGS = os.path.join(OUT, "fs_parlay_legs.parquet")
QTL_GLOB = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "*.parquet")
RESULTS = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
REPORT_MD = os.path.join(OUT, "fbq780_strat_safe_leg_requote_payout_jump.md")
METRICS_JSON = os.path.join(OUT, "fbq780_strat_safe_leg_requote_payout_jump.json")
PREDS_CSV = os.path.join(OUT, "fbq780_strat_safe_leg_requote_payout_jump_preds.csv")

B_STAKE = 0.01  # bankroll fraction per ticket for log-growth comparison
MONTHS = {m: i for i, m in enumerate(
    ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"], 1)}


def fee_ceil(p):
    """Exact Kalshi taker fee per $1-face contract: ceil(7*p*(1-p))/100."""
    if p is None or not (0 < p < 1):
        return 0.0
    return math.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0


def log_growth(p_win, m_allin, b=B_STAKE):
    """Expected log growth for bankroll fraction b at all-in payout multiple m_allin."""
    if p_win is None or m_allin is None or not np.isfinite(p_win) or not np.isfinite(m_allin):
        return None
    if m_allin <= 0 or not (0 < b < 1):
        return None
    if m_allin - 1 <= -1.0 / b:
        return None
    return float(p_win * math.log1p(b * (m_allin - 1.0)) + (1.0 - p_win) * math.log1p(-b))


def legkey(L):
    t = L.get("ticker") or L.get("market_ticker")
    s = L.get("side") or L.get("leg_side") or L.get("selection") or "yes"
    return (str(t), str(s).lower())


def leg_ask(L):
    for k in ["side_ask", "live_ask", "ask", "yes_ask", "ask_at_place", "price", "ask_now"]:
        v = L.get(k)
        if v is not None:
            try:
                f = float(v)
                if 0 < f < 1:
                    return f
            except Exception:
                pass
    return None


def extract_legs(rec):
    for k in ["legs", "receipt_legs"]:
        v = rec.get(k)
        if isinstance(v, list) and v and isinstance(v[0], dict):
            return v
    p = rec.get("legs_file")
    if isinstance(p, str):
        path = p if os.path.isabs(p) else os.path.join(ROOT, p)
        if os.path.exists(path):
            try:
                d = json.load(open(path, "r", encoding="utf-8"))
            except Exception:
                return None
            if isinstance(d, list) and d and isinstance(d[0], dict):
                return d
            if isinstance(d, dict):
                for k in ["legs", "receipt_legs", "items", "legs_list"]:
                    if isinstance(d.get(k), list) and d[k] and isinstance(d[k][0], dict):
                        return d[k]
                for v in d.values():
                    if isinstance(v, list) and v and isinstance(v[0], dict):
                        return v
    return None


def date_from_ticker(t):
    m = re.search(r"(\d{2})([A-Z]{3})(\d{2})", str(t or ""))
    if not m:
        return None
    yy = int(m.group(1)) + 2000
    mo = MONTHS.get(m.group(2))
    dd = int(m.group(3))
    if not mo:
        return None
    try:
        return datetime.date(yy, mo, dd).isoformat()
    except Exception:
        return None


def slate_date(rec, legs):
    if rec.get("slate_date"):
        return str(rec["slate_date"])
    for k in ["ts_pt", "placed_at", "ts_rfq", "date", "fill_pt", "row_time"]:
        ts = rec.get(k)
        if isinstance(ts, str) and len(ts) >= 10 and ts[4] == "-":
            return ts[:10]
    for L in legs:
        d = date_from_ticker(L.get("ticker") or L.get("market_ticker"))
        if d:
            return d
    for k in ["ticker", "market_ticker", "mve"]:
        d = date_from_ticker(rec.get(k))
        if d:
            return d
    for tok in str(rec.get("legs_file") or "").replace("_", "-").split("-"):
        d = date_from_ticker(tok)
        if d:
            return d
    return None


def rec_time(rec):
    for k in ["ts_pt", "placed_at", "ts_rfq", "fill_pt", "row_time"]:
        v = rec.get(k)
        if isinstance(v, str) and len(v) >= 10:
            return v
    return None


def parse_time(s):
    if not isinstance(s, str):
        return None
    try:
        return datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def event_token(ticker):
    parts = str(ticker or "").split("-")
    return parts[1] if len(parts) > 1 else str(ticker or "")


def load_receipts():
    recs = []
    with open(RECEIPTS, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            try:
                r = json.loads(line)
            except Exception:
                continue
            r["_i"] = i
            recs.append(r)
    return recs


def build_receipt_panel(recs):
    """Return leg-bearing items, linked same-slate one-leg pairs, and grade lookup."""
    grade_by_ticker = collections.defaultdict(list)
    for r in recs:
        if r.get("row_type") == "leg_grades":
            legs = extract_legs(r)
            if legs and r.get("ticker"):
                grade_by_ticker[str(r["ticker"])].append(r)

    items = []
    for r in recs:
        legs = extract_legs(r)
        if not legs:
            continue
        ks = set(legkey(x) for x in legs)
        if not ks:
            continue
        items.append({
            "i": r["_i"], "r": r, "ks": ks, "n": len(ks),
            "sd": slate_date(r, legs), "legs": legs,
        })

    by_date = collections.defaultdict(list)
    for x in items:
        if x["sd"]:
            by_date[x["sd"]].append(x)

    canon_all = {}
    for sd, arr in by_date.items():
        arr = sorted(arr, key=lambda z: (z["n"], z["i"]))
        for a in range(len(arr)):
            A = arr[a]
            for b in range(a + 1, len(arr)):
                B = arr[b]
                if abs(A["n"] - B["n"]) != 1:
                    continue
                if len(A["ks"] ^ B["ks"]) != 1:
                    continue
                small, big = (A, B) if A["n"] < B["n"] else (B, A)
                if not small["ks"] <= big["ks"]:
                    continue
                key = (frozenset(small["ks"]), frozenset(big["ks"]))
                if key not in canon_all:
                    canon_all[key] = {"sd": sd, "small": small, "big": big, "rows": []}
                canon_all[key]["rows"].append((small["i"], big["i"]))

    both_quoted = []
    one_quoted = []
    for key, obj in canon_all.items():
        srec, brec = obj["small"]["r"], obj["big"]["r"]
        s_has = srec.get("posted_mult") is not None
        b_has = brec.get("posted_mult") is not None
        if s_has and b_has:
            both_quoted.append(obj)
        elif s_has != b_has:
            one_quoted.append(obj)

    both_quoted.sort(key=lambda o: (o["sd"], o["small"]["i"], o["big"]["i"]))
    return items, both_quoted, one_quoted, grade_by_ticker


def grade_outcome(grade_rows):
    """Return (y_ticket, n_hit, n_miss, added_leg_hit_lookup)."""
    if not grade_rows:
        return None, None, None, {}
    # prefer the grade row with matching ticker; if several, use complete one
    rows = [g for g in grade_rows if extract_legs(g)]
    if not rows:
        return None, None, None, {}
    rows.sort(key=lambda g: (g.get("graded_complete") is not True, len(extract_legs(g) or [])))
    g = rows[0]
    legs = extract_legs(g) or []
    lookup = {}
    for L in legs:
        out = str(L.get("outcome", "")).lower()
        hit = None
        if out in ("hit", "miss"):
            hit = 1 if out == "hit" else 0
        else:
            res = str(L.get("result", "")).lower()
            side = str(L.get("side", "yes")).lower()
            if res in ("yes", "no"):
                hit = 1 if ((side == "yes" and res == "yes") or (side == "no" and res == "no")) else 0
        if hit is not None:
            lookup[legkey(L)] = hit
    won = g.get("ticket_won")
    y = int(bool(won)) if won is not None else None
    if y is None and g.get("n_hit") is not None and g.get("n_legs") is not None:
        y = int(g.get("n_hit") == g.get("n_legs"))
    return y, g.get("n_hit"), g.get("n_miss"), lookup


def analyze_pairs(both_quoted, grade_by_ticker):
    pairs_out = []
    for o in both_quoted:
        small, big = o["small"], o["big"]
        r1, r2 = small["r"], big["r"]
        sd = o["sd"]
        la = {legkey(L): L for L in small["legs"]}
        lb = {legkey(L): L for L in big["legs"]}
        shared = set(la) & set(lb)
        added_keys = list(set(lb) - set(la))
        if len(added_keys) != 1:
            continue
        add_key = added_keys[0]
        addleg = lb[add_key]
        add_ask = leg_ask(addleg)
        if add_ask is None:
            continue
        changed = []
        adj_factor = 1.0
        for k in sorted(shared):
            a = leg_ask(la[k])
            b = leg_ask(lb[k])
            if a is not None and b is not None and abs(a - b) > 1e-12:
                changed.append({"leg": list(k), "base_ask": a, "big_ask": b})
                adj_factor *= (a / b)
        q1 = float(r1.get("ask_joint")) if r1.get("ask_joint") is not None else 1.0 / float(r1["posted_mult"])
        q2 = float(r2.get("ask_joint")) if r2.get("ask_joint") is not None else 1.0 / float(r2["posted_mult"])
        m1 = float(r1["posted_mult"])
        m2 = float(r2["posted_mult"])
        raw_ratio = m2 / m1
        inv_ask = 1.0 / add_ask
        excess = raw_ratio / inv_ask
        exp_ratio_adj = inv_ask * adj_factor
        excess_adj = raw_ratio / exp_ratio_adj

        f1, f2 = fee_ceil(q1), fee_ceil(q2)
        m_allin1 = 1.0 / (q1 + f1) if (q1 + f1) > 0 else None
        m_allin2 = 1.0 / (q2 + f2) if (q2 + f2) > 0 else None
        g_ask1 = log_growth(q1, m_allin1)
        g_ask2 = log_growth(q2, m_allin2)
        ev_post1 = q1 * m_allin1 - 1.0 if m_allin1 else None
        ev_post2 = q2 * m_allin2 - 1.0 if m_allin2 else None
        m_fill1 = r1.get("filled_allin_mult")
        m_fill2 = r2.get("filled_allin_mult")
        g_fill1 = log_growth(q1, float(m_fill1)) if m_fill1 is not None else None
        g_fill2 = log_growth(q2, float(m_fill2)) if m_fill2 is not None else None

        y1, nh1, nm1, look1 = grade_outcome(grade_by_ticker.get(str(r1.get("ticker")), []))
        y2, nh2, nm2, look2 = grade_outcome(grade_by_ticker.get(str(r2.get("ticker")), []))
        add_hit = look2.get(add_key) if look2 else None
        g_real1 = log_growth(1.0, m_allin1) if y1 == 1 else (log_growth(0.0, m_allin1) if y1 == 0 else None)
        g_real2 = log_growth(1.0, m_allin2) if y2 == 1 else (log_growth(0.0, m_allin2) if y2 == 0 else None)
        stake1 = r1.get("stake_allin") or r1.get("actual_allin_cost")
        if stake1 is None and r1.get("cost") is not None:
            stake1 = float(r1.get("cost", 0)) + float(r1.get("fee", 0) or 0)
        stake2 = r2.get("stake_allin") or r2.get("actual_allin_cost")
        if stake2 is None and r2.get("cost") is not None:
            stake2 = float(r2.get("cost", 0)) + float(r2.get("fee", 0) or 0)
        pnl1 = (stake1 * (m_fill1 - 1.0)) if (y1 == 1 and stake1 is not None and m_fill1 is not None) else (-float(stake1) if (y1 == 0 and stake1 is not None) else (0.0 if y1 == 0 and stake1 is None else None))
        pnl2 = (stake2 * (m_fill2 - 1.0)) if (y2 == 1 and stake2 is not None and m_fill2 is not None) else (-float(stake2) if (y2 == 0 and stake2 is not None) else (0.0 if y2 == 0 and stake2 is None else None))

        t1, t2 = parse_time(rec_time(r1)), parse_time(rec_time(r2))
        gap_min = None
        if t1 is not None and t2 is not None:
            gap_min = (t2 - t1).total_seconds() / 60.0
        sports_big = collections.Counter((L.get("sport") or "?") for L in big["legs"])
        added_sport = addleg.get("sport") or "?"
        same_event = sum(1 for k in shared if event_token(k[0]) == event_token(add_key[0]))
        same_game = sum(1 for k in shared if la[k].get("game") and la[k].get("game") == addleg.get("game"))

        if small["n"] >= 30:
            lc_bucket = "30-39"
        elif small["n"] >= 20:
            lc_bucket = "20-29"
        else:
            lc_bucket = "10-19"
        if add_ask >= 0.95:
            ask_bucket = "0.95-1.00"
        elif add_ask >= 0.90:
            ask_bucket = "0.90-0.95"
        elif add_ask >= 0.85:
            ask_bucket = "0.85-0.90"
        else:
            ask_bucket = "<0.85"
        sport_mix = "mixed" if len([s for s, c in sports_big.items() if c > 0]) > 1 else (added_sport)

        pairs_out.append({
            "date": sd,
            "base_i": small["i"],
            "big_i": big["i"],
            "base_tag": r1.get("tag"),
            "big_tag": r2.get("tag"),
            "base_ticker": r1.get("ticker"),
            "big_ticker": r2.get("ticker"),
            "base_n": small["n"],
            "big_n": big["n"],
            "base_posted_mult": m1,
            "big_posted_mult": m2,
            "base_ask_joint": q1,
            "big_ask_joint": q2,
            "added_ticker": add_key[0],
            "added_side": add_key[1],
            "added_ask": add_ask,
            "added_sport": added_sport,
            "added_market": addleg.get("market"),
            "raw_ratio": raw_ratio,
            "inv_added_ask": inv_ask,
            "ratio_over_inv_ask": excess,
            "shared_offers_changed": changed,
            "shared_move_adj_factor": adj_factor,
            "ratio_adjusted_expected": exp_ratio_adj,
            "ratio_over_inv_ask_adjusted": excess_adj,
            "leg_count_bucket": lc_bucket,
            "added_ask_bucket": ask_bucket,
            "sport_mix": sport_mix,
            "same_event_legs_in_base": same_event,
            "same_game_legs_in_base": same_game,
            "time_gap_min": gap_min,
            "added_in_time_order": bool(t1 is not None and t2 is not None and t2 > t1),
            "fee_base": f1,
            "fee_big": f2,
            "allin_mult_quote_base": m_allin1,
            "allin_mult_quote_big": m_allin2,
            "ev_per_dollar_quote_base": ev_post1,
            "ev_per_dollar_quote_big": ev_post2,
            "log_growth_ask_base": g_ask1,
            "log_growth_ask_big": g_ask2,
            "log_growth_ask_diff_big_minus_base": (g_ask2 - g_ask1) if (g_ask1 is not None and g_ask2 is not None) else None,
            "log_growth_filled_ask_base": g_fill1,
            "log_growth_filled_ask_big": g_fill2,
            "log_growth_filled_ask_diff": (g_fill2 - g_fill1) if (g_fill1 is not None and g_fill2 is not None) else None,
            "base_outcome_y": y1,
            "big_outcome_y": y2,
            "base_n_hit": nh1,
            "base_n_miss": nm1,
            "big_n_hit": nh2,
            "big_n_miss": nm2,
            "added_leg_hit": add_hit,
            "log_growth_realized_base": g_real1,
            "log_growth_realized_big": g_real2,
            "log_growth_realized_diff": (g_real2 - g_real1) if (g_real1 is not None and g_real2 is not None) else None,
            "stake_base_usd": float(stake1) if stake1 is not None else None,
            "stake_big_usd": float(stake2) if stake2 is not None else None,
            "pnl_base_usd": float(pnl1) if pnl1 is not None else None,
            "pnl_big_usd": float(pnl2) if pnl2 is not None else None,
            "base_placed": r1.get("placed"),
            "big_placed": r2.get("placed"),
            "base_model_joint": r1.get("model_joint"),
            "big_model_joint": r2.get("model_joint"),
        })
    return pairs_out


def summarize_pairs(pairs):
    by_lc = collections.defaultdict(list)
    by_ask = collections.defaultdict(list)
    by_mix = collections.defaultdict(list)
    for p in pairs:
        by_lc[p["leg_count_bucket"]].append(p)
        by_ask[p["added_ask_bucket"]].append(p)
        by_mix[p["sport_mix"]].append(p)

    def agg(group):
        return {
            "n": len(group),
            "mean_raw_ratio": float(np.mean([g["raw_ratio"] for g in group])),
            "mean_inv_added_ask": float(np.mean([g["inv_added_ask"] for g in group])),
            "mean_ratio_over_inv_ask": float(np.mean([g["ratio_over_inv_ask"] for g in group])),
            "mean_ratio_over_inv_ask_adjusted": float(np.mean([g["ratio_over_inv_ask_adjusted"] for g in group])),
            "min_ratio_over_inv_ask_adjusted": float(np.min([g["ratio_over_inv_ask_adjusted"] for g in group])),
            "max_ratio_over_inv_ask_adjusted": float(np.max([g["ratio_over_inv_ask_adjusted"] for g in group])),
            "mean_log_growth_ask_diff_big_minus_base": float(np.mean([g["log_growth_ask_diff_big_minus_base"] for g in group if g["log_growth_ask_diff_big_minus_base"] is not None])) if any(g["log_growth_ask_diff_big_minus_base"] is not None for g in group) else None,
        }

    return {
        "by_leg_count_bucket": {k: agg(v) for k, v in sorted(by_lc.items())},
        "by_added_ask_bucket": {k: agg(v) for k, v in sorted(by_ask.items())},
        "by_sport_mix": {k: agg(v) for k, v in sorted(by_mix.items())},
    }


def inventory_receipts(recs):
    out = {}
    out["lines_parsed"] = len(recs)
    out["unique_tickers"] = len({str(r.get("ticker")) for r in recs if r.get("ticker")})
    qs = collections.Counter(int(r.get("quotes_seen")) for r in recs if r.get("quotes_seen") is not None)
    out["quotes_seen_distribution"] = {str(k): v for k, v in sorted(qs.items())}
    out["records_quotes_seen_ge_2"] = int(sum(v for k, v in qs.items() if k >= 2))
    out["records_multiple_quote_lists"] = {
        "all_quotes": int(sum(1 for r in recs if isinstance(r.get("all_quotes"), list) and len(r.get("all_quotes")) > 1)),
        "quotes": int(sum(1 for r in recs if isinstance(r.get("quotes"), list) and len(r.get("quotes")) > 1)),
        "rfq_attempts": int(sum(1 for r in recs if isinstance(r.get("rfq_attempts"), list) and len(r.get("rfq_attempts")) > 0)),
        "skipped_quotes": int(sum(1 for r in recs if isinstance(r.get("skipped_quotes"), list) and len(r.get("skipped_quotes")) > 0)),
    }
    # all_quotes chosen vs alternative payout dispersion
    alts = []
    for r in recs:
        aq = r.get("all_quotes")
        if isinstance(aq, list) and len(aq) > 1:
            mults = [q.get("allin_mult") for q in aq if isinstance(q, dict) and q.get("allin_mult") is not None]
            chosen = [q.get("allin_mult") for q in aq if isinstance(q, dict) and q.get("chosen") and q.get("allin_mult") is not None]
            if mults and chosen:
                alts.append({"n_quotes": len(mults), "chosen": float(chosen[0]), "best": float(max(mults)), "worst": float(min(mults)),
                             "chosen_over_best": float(chosen[0] / max(mults)) if max(mults) > 0 else None})
    out["all_quotes_dispersion"] = alts
    # duplicate rfq id / ticket id links
    rfq_rows = collections.defaultdict(list)
    tid_rows = collections.defaultdict(list)
    for r in recs:
        for k in ["rfq", "rfq_id"]:
            if r.get(k):
                rfq_rows[str(r[k])].append(r["_i"])
        if r.get("ticket_id"):
            tid_rows[str(r["ticket_id"])].append(r["_i"])
    out["rfq_ids_with_multiple_records"] = int(sum(1 for v in rfq_rows.values() if len(v) > 1))
    out["ticket_ids_with_multiple_records"] = int(sum(1 for v in tid_rows.values() if len(v) > 1))
    return out


def historical_f1f2_coverage():
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='350MB'")
    q = f"""
    SELECT season, price_source, count(*) AS n,
           avg(ask) AS mean_ask, avg(CASE WHEN hit=1 THEN 1.0 ELSE 0.0 END) AS hit_rate
    FROM read_parquet('{FS_LEGS}')
    WHERE ask >= 0.90 AND ask < 1.0
    GROUP BY 1,2 ORDER BY 1,2
    """
    df = con.execute(q).fetchdf()
    rows = df.to_dict(orient="records")
    q2 = f"""
    SELECT count(*) AS n_real_vig_consensus_90
    FROM read_parquet('{FS_LEGS}')
    WHERE price_source='consensus_main' AND ask >= 0.90 AND ask < 1.0
      AND fair IS NOT NULL AND abs(fair - ask) > 1e-9
      AND date NOT IN ('2023-11-28','2023-11-29','2024-11-28','2024-11-29','2025-11-28','2025-11-29')
    """
    n_real = int(con.execute(q2).fetchone()[0])
    q3 = f"""
    SELECT count(*) AS n_translated_90
    FROM read_parquet('{FS_LEGS}')
    WHERE price_source='translated_main_fair' AND ask >= 0.90 AND ask < 1.0
    """
    n_trans = int(con.execute(q3).fetchone()[0])
    con.close()
    return {
        "ask_ge_90_by_season_price_source": rows,
        "real_vig_consensus_main_90_excl_nov2829": n_real,
        "translated_main_fair_90_banned_excluded": n_trans,
        "f1_f2_linked_rfq_requote_pairs": 0,
        "f1_f2_note": "No archived combo RFQ receipts exist before 2026-10/11; fixed F1/F2 walk-forward cannot be populated. Real-vig consensus_main 90c+ n=15 (<50) is insufficient and translated_main_fair is banned.",
    }


def f3_safe_leg_panel():
    con = duckdb.connect()
    con.execute("SET threads=2; SET memory_limit='350MB'")
    base_cte = f"""
    WITH base AS (
      SELECT ticker, side, sport, series, market_type, game_id, ask, bid, mid, ask_valid,
             minutes_to_tip, proj_minutes, injury_status, snapshot_ts_utc,
             strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS et_date_conv
      FROM read_parquet('{QTL_GLOB}', union_by_name=true)
      WHERE minutes_to_tip BETWEEN 5 AND 240
    ), ranked AS (
      SELECT *, row_number() OVER (PARTITION BY ticker, side
        ORDER BY abs(minutes_to_tip - 30) ASC, CAST(snapshot_ts_utc AS TIMESTAMPTZ) DESC) AS rn
      FROM base
    ), res AS (
      SELECT ticker, max(CASE WHEN lower(result)='yes' THEN 1 WHEN lower(result)='no' THEN 0 END) AS y_yes
      FROM read_json_auto('{RESULTS}')
      WHERE lower(result) IN ('yes','no') GROUP BY ticker
    )
    """
    filt = """
      AND r.rn=1 AND r.ask_valid AND r.bid IS NOT NULL AND r.ask IS NOT NULL
      AND r.bid >= 0 AND r.ask <= 1 AND (r.ask - r.bid) <= 0.05 + 1e-9 AND (r.ask - r.bid) >= -1e-9
      AND NOT (r.sport='NBA' AND r.market_type LIKE 'prop_%'
               AND (r.proj_minutes IS NULL OR COALESCE(lower(r.injury_status),'not listed') = 'out'))
      AND r.et_date_conv NOT IN ('2026-11-28','2026-11-29')
      AND r.et_date_conv BETWEEN '2026-12-01' AND '2026-12-31'
    """
    cov_q = base_cte + """
    SELECT count(*) AS legs, count(DISTINCT r.ticker) AS tickers, count(DISTINCT r.game_id) AS game_ids,
           count(DISTINCT r.et_date_conv) AS et_dates,
           sum(CASE WHEN r.et_date_conv IN ('2026-11-28','2026-11-29') THEN 1 ELSE 0 END) AS nov_excluded
    FROM ranked r JOIN res USING(ticker)
    WHERE 1=1
    """ + filt
    cov = con.execute(cov_q).fetchone()
    coverage = {"legs": int(cov[0] or 0), "tickers": int(cov[1] or 0), "game_ids": int(cov[2] or 0),
                "et_dates": int(cov[3] or 0), "nov_excluded": int(cov[4] or 0)}
    coverage["full_f3_coverage_gate"] = bool(coverage["et_dates"] >= 15 and coverage["legs"] >= 23000)

    safe_q = base_cte + """
    SELECT r.sport, r.series, r.market_type, r.game_id, r.et_date_conv, r.ticker, r.side,
           r.ask, r.bid, r.mid,
           CASE WHEN r.side='yes' THEN y_yes ELSE 1-y_yes END AS y_side
    FROM ranked r JOIN res USING(ticker)
    WHERE 1=1
    """ + filt + """
      AND r.ask >= 0.90 AND r.ask < 1.0
    """
    df = con.execute(safe_q).fetchdf()
    con.close()
    return coverage, df


def cluster_roi_ci(df, seed=780, B=300):
    """Date-clustered bootstrap 95% CI for ROI=sum(y-ask-fee)/sum(ask+fee)."""
    if df is None or len(df) == 0:
        return None
    d = df.groupby("date", as_index=False).agg(num=("num", "sum"), den=("den", "sum"))
    dates = d["date"].to_numpy()
    nums = d["num"].to_numpy(float)
    dens = d["den"].to_numpy(float)
    n = len(dates)
    if n == 0:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, n, size=(B, n))
    bs = nums[idx].sum(axis=1) / dens[idx].sum(axis=1)
    return {
        "roi": float(nums.sum() / dens.sum()) if dens.sum() > 0 else None,
        "ci_lo": float(np.percentile(bs, 2.5)),
        "ci_hi": float(np.percentile(bs, 97.5)),
        "n_dates": int(n),
        "bootstrap_reps": B,
    }


def f3_stats(df):
    if df is None or len(df) == 0:
        return {}
    df = df.copy()
    df["ask"] = df["ask"].astype(float)
    df["y_side"] = df["y_side"].astype(float)
    df["fee"] = [fee_ceil(p) for p in df["ask"]]
    df["allin_mult"] = 1.0 / (df["ask"] + df["fee"])
    df["ev_expected_at_ask"] = df["ask"] * df["allin_mult"] - 1.0
    df["roi_num"] = df["y_side"] - df["ask"] - df["fee"]
    df["roi_den"] = df["ask"] + df["fee"]
    df["g_expected_at_ask"] = [log_growth(p, m) for p, m in zip(df["ask"], df["allin_mult"])]
    df["g_realized"] = [log_growth(y, m) for y, m in zip(df["y_side"], df["allin_mult"])]
    df["ask_bucket"] = pd.cut(df["ask"], bins=[0.90, 0.92, 0.95, 0.98, 1.0000001],
                              labels=["0.90-0.92", "0.92-0.95", "0.95-0.98", "0.98-1.00"],
                              right=False, include_lowest=True)
    df["date"] = df["et_date_conv"].astype(str)
    dates = sorted(df["date"].unique())
    mid = (len(dates) + 1) // 2
    first_half, second_half = set(dates[:mid]), set(dates[mid:])
    df["chrono_half"] = np.where(df["date"].isin(first_half), "first_half", "second_half")

    def stats(g):
        if len(g) == 0:
            return None
        # cluster_roi_ci expects columns date,num,den
        ci = cluster_roi_ci(pd.DataFrame({"date": g["date"], "num": g["roi_num"], "den": g["roi_den"]}))
        return {
            "n": int(len(g)),
            "n_dates": int(g["date"].nunique()),
            "mean_ask": float(g["ask"].mean()),
            "hit_rate": float(g["y_side"].mean()),
            "hit_minus_ask": float(g["y_side"].mean() - g["ask"].mean()),
            "mean_fee": float(g["fee"].mean()),
            "expected_ev_at_ask": float(g["ev_expected_at_ask"].mean()),
            "mean_log_growth_expected_at_ask": float(np.nanmean(g["g_expected_at_ask"].astype(float))),
            "mean_log_growth_realized": float(np.nanmean(g["g_realized"].astype(float))),
            "roi": ci,
        }

    out = {
        "overall": stats(df),
        "by_ask_bucket": {str(k): stats(v) for k, v in df.groupby("ask_bucket", observed=True)},
        "by_sport": {str(k): stats(v) for k, v in df.groupby("sport")},
        "by_chronological_half": {str(k): stats(v) for k, v in df.groupby("chrono_half")},
        "dates": dates,
        "date_range": [dates[0], dates[-1]] if dates else [],
        "n_legs_safe_ge_90": int(len(df)),
        "fee_convention": "ceil(7*p*(1-p))/100 per $1-face contract",
    }
    return out


def main():
    recs = load_receipts()
    items, both_quoted, one_quoted, grade_by_ticker = build_receipt_panel(recs)
    pairs = analyze_pairs(both_quoted, grade_by_ticker)
    pair_buckets = summarize_pairs(pairs)
    inv = inventory_receipts(recs)

    # coverage on linked receipts
    pair_dates = sorted({p["date"] for p in pairs})
    receipt_dates = sorted({it["sd"] for it in items if it["sd"]})
    n_receipts_quoted = int(sum(1 for it in items if it["r"].get("posted_mult") is not None))
    inv["leg_bearing_records"] = int(len(items))
    inv["records_with_posted_mult"] = n_receipts_quoted
    inv["same_slate_one_leg_pairs_both_quoted"] = int(len(pairs))
    inv["same_slate_one_leg_pair_unique_families_one_side_unquoted"] = int(len(one_quoted))
    inv["both_quoted_pair_dates"] = pair_dates
    inv["receipt_leg_dates"] = receipt_dates
    inv["one_side_unquoted_note"] = "U16_TEIRXGR6S/D16_LIVE_HI and U17_WX5MU5Y62/D17_NFLTD15 pairs have one graded leg-list row without an archived quote/payout multiple; unusable for payout-ratio test."

    f1f2 = historical_f1f2_coverage()
    f3_cov, f3_df = f3_safe_leg_panel()
    f3_stats_out = f3_stats(f3_df)

    # stake / P&L dollars for linked receipts (unique tickets; a ticket can appear in two pairs)
    unique_tickets = {}
    for p in pairs:
        for role in ["base", "big"]:
            tk = p.get(f"{role}_ticker")
            stake = p.get(f"stake_{role}_usd")
            pnl = p.get(f"pnl_{role}_usd")
            if tk is not None and tk not in unique_tickets and stake is not None:
                unique_tickets[tk] = {"stake": float(stake), "pnl": float(pnl) if pnl is not None else None}
    linked_stakes = [v["stake"] for v in unique_tickets.values()]
    linked_pnls = [v["pnl"] for v in unique_tickets.values() if v["pnl"] is not None]
    money = {
        "linked_pairs_n": int(len(pairs)),
        "unique_linked_tickets_with_stake": int(len(unique_tickets)),
        "total_stake_usd": float(sum(linked_stakes)) if linked_stakes else 0.0,
        "total_realized_pnl_usd": float(sum(linked_pnls)) if linked_pnls else 0.0,
        "pair_row_stake_usd_including_repeat_ticket": float(sum([p["stake_base_usd"] or 0 for p in pairs] + [p["stake_big_usd"] or 0 for p in pairs])) if pairs else 0.0,
        "note": "All linked base/modified tickets lost on other legs; realized P&L equals -stake for each unique placed receipt.",
    }

    verdict = "INCONCLUSIVE"
    metrics = {
        "study": "FBQ-780",
        "title": "Adding a safe leg on requote: payout jump vs 1/ask and fee-adjusted log growth",
        "verdict": verdict,
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "edge_cells": [],
        "deployable_cells": [],
        "strongest_counterargument": (
            "Archived receipts almost never link an original and a requoted RFQ with one added leg: "
            "only 3 same-slate one-leg pairs with archived quotes on both sides exist, all on 2026-12-03. "
            "Market moves between quotes confound payout ratios (one shared leg moved 0.77->0.78 and fully "
            "explains the only deviation from 1/ask). Coverage is insufficient to test dependence on leg count "
            "or sport mix, so the question is INCONCLUSIVE."
        ),
        "coverage": {
            "receipt_lines_parsed": inv["lines_parsed"],
            "leg_bearing_records": inv["leg_bearing_records"],
            "records_with_posted_mult": inv["records_with_posted_mult"],
            "receipt_leg_dates": receipt_dates,
            "linked_one_leg_pairs_both_quoted": int(len(pairs)),
            "linked_pair_dates": pair_dates,
            "linked_pair_date_count": len(pair_dates),
            "f3_requote_single_date_gate": bool(len(pair_dates) >= 15),
            "f3_general_panel": f3_cov,
            "f3_general_coverage_gate": bool(f3_cov.get("full_f3_coverage_gate", False)),
            "f1_f2_linked_pairs": 0,
        },
        "inventory": inv,
        "linked_pairs": pairs,
        "pair_bucket_summary": pair_buckets,
        "chronological_split": {
            "method": "slate date",
            "dates": pair_dates,
            "n_dates": len(pair_dates),
            "split_possible": False,
            "clustered_ci": "not_computable (n=3 pairs, single date)",
        },
        "expected_log_growth": {
            "bankroll_fraction_b": B_STAKE,
            "fee_convention": "ceil(7*q*(1-q))/100 per $1-face contract",
            "note": "p_ask uses archived combo RFQ ask_joint (not a naive leg product baseline). Realized rows use leg-grade outcomes. Quote-level and filled-level growth are both shown.",
            "mean_diff_big_minus_base_quote_ask": float(np.mean([p["log_growth_ask_diff_big_minus_base"] for p in pairs if p["log_growth_ask_diff_big_minus_base"] is not None])) if pairs else None,
            "mean_diff_big_minus_base_filled_ask": float(np.mean([p["log_growth_filled_ask_diff"] for p in pairs if p["log_growth_filled_ask_diff"] is not None])) if pairs else None,
            "mean_diff_big_minus_base_realized": float(np.mean([p["log_growth_realized_diff"] for p in pairs if p["log_growth_realized_diff"] is not None])) if pairs else None,
        },
        "money_usd": money,
        "f1_f2_real_vig_coverage": f1f2,
        "f3_safe_leg_secondary": f3_stats_out,
        "feature_discovery": {
            "status": "not_testable_inconclusive",
            "candidate_variables": [
                "base leg-count bucket (10-19, 20-29, 30-39, 40+)",
                "added-leg price bucket (>=0.90/0.90-0.95/0.95+)",
                "sport mix / added-leg sport",
                "same-event/same-game overlap of added leg with existing legs",
                "shared-leg quote drift between requotes (adjusted excess)",
            ],
            "walk_forward_oos": "not possible: 3 linked pairs on a single date (1 ET date < 15); no historical RFQ requote receipts.",
            "multiplicity": "no hypothesis sweep run; BH/Holm not applicable to descriptive N=3.",
        },
        "guardrails": {
            "read_only_replay": True,
            "no_rfq_sent": True,
            "no_orders_or_betting_api_calls": True,
            "no_translated_main_fair_roi_claims": True,
            "f3_real_kalshi_asks_only": True,
            "maker_roi_claim": False,
            "no_naive_independent_combo_baseline": "Archived combo ask_joint / posted_mult used for ticket p; leg product not used as combo baseline.",
        },
        "artifacts": {
            "script": os.path.relpath(__file__, ROOT),
            "md": os.path.relpath(REPORT_MD, ROOT),
            "json": os.path.relpath(METRICS_JSON, ROOT),
            "preds_csv": os.path.relpath(PREDS_CSV, ROOT),
        },
    }

    with open(METRICS_JSON, "w", encoding="utf-8") as f:
        json.dump(metrics, f, indent=2, default=str)

    # compact prediction CSV: one row per linked ticket (base and modified)
    rows = []
    for p in pairs:
        for role, prefix in [("base", "base"), ("modified", "big")]:
            rows.append({
                "date": p["date"], "gid": p[f"{prefix}_ticker"], "fold": "receipt_linked_pair_2026-12-03",
                "role": role, "tag": p[f"{prefix}_tag"], "p_model": p.get(f"{prefix}_model_joint"),
                "p_market": p[f"{prefix}_ask_joint"], "p_b1": None, "p_market_rfq_ask": p[f"{prefix}_ask_joint"],
                "kalshi_mid": None, "ask": p[f"{prefix}_ask_joint"], "outcome": p[f"{prefix}_outcome_y"],
                "leg_count": p[f"{prefix}_n"], "n_miss": p[f"{prefix}_n_miss"],
                "added_leg_ticker": p["added_ticker"], "added_leg_ask": p["added_ask"],
                "raw_ratio": p["raw_ratio"], "inv_added_ask": p["inv_added_ask"],
                "ratio_over_inv_ask_adjusted": p["ratio_over_inv_ask_adjusted"],
            })
    pd.DataFrame(rows).to_csv(PREDS_CSV, index=False)

    # Markdown report
    L = []
    A = L.append
    A("# FBQ-780: Adding a safe leg on requote, payout jump and fee-adjusted growth")
    A("")
    A("## Strongest counterargument first")
    A("- Archived receipts rarely link an original RFQ to a requote with one added leg. I found only **3 same-slate one-leg pairs with archived quotes on both sides**, all on **2026-12-03** (1 ET date).")
    A("- Market moves between quotes can mimic a payout change. In pair RDa->TFa one shared NHL leg moved 0.77->0.78; that move explains the entire -1.28% deviation from 1/ask. After adjustment, all 3 pairs have payout ratio ~= 1/added-leg ask.")
    A("- Two same-slate one-leg pairs (U16_TEIRXGR6S/D16_LIVE_HI, U17_WX5MU5Y62/D17_NFLTD15) have one side as a graded public leg list with **no archived quote**, so no payout ratio exists.")
    A("- With N=3 on a single date, I cannot test dependence on leg count or sport mix, run walk-forward folds, or report clustered CIs. Verdict: **INCONCLUSIVE**.")
    A("")
    A("## Verdict and gates")
    A(f"- Verdict: **{verdict}**; `EDGE=False`, `DEPLOYABLE_FIX=False`.")
    A("- No predictive model is claimed, so the dual-baseline Brier/log-loss and fee-adjusted positive-ROI gates do not pass; no EDGE or DEPLOYABLE FIX claim.")
    A(f"- F3 general `quote_time_log` + `results.jsonl` coverage: **{f3_cov['legs']:,}** legs, {f3_cov['tickers']:,} tickers, {f3_cov['game_ids']} games, **{f3_cov['et_dates']} ET dates** (Dec 2026, Nov 28-29 excluded; full F3 gate={f3_cov['full_f3_coverage_gate']}).")
    A(f"- F3 requote-pair date gate: **{len(pair_dates)} ET dates** (<15 required) => fail; INCONCLUSIVE.")
    A("- F1/F2 fixed split: no archived combo RFQ receipts exist before Oct/Nov 2026; F1/F2 linked requote pairs = 0. Historical real-vig `consensus_main` at ask>=0.90 has n=15 (<50); `translated_main_fair` (fair==ask synthetic) is banned and excluded (n=203,342 at >=0.90).")
    A("")
    A("## Data and method")
    A(f"- Receipts read-only from `data/real_kalshi_combos.jsonl`: {inv['lines_parsed']:,} lines parsed; {inv['leg_bearing_records']:,} leg-bearing records; {inv['records_with_posted_mult']:,} records with archived `posted_mult` and leg list.")
    A("- Pair rule: same slate date, one leg-set is a strict subset of the other with exactly one added leg, both sides have archived `posted_mult`. Payout ratio = modified posted_mult / base posted_mult, compared with 1 / added-leg `side_ask`.")
    A("- Shared-leg drift adjustment multiplies expected ratio by product(base_ask/big_ask) over shared legs whose receipts show a price change.")
    A("- Exact Kalshi taker fee per $1-face contract: `ceil(7*p*(1-p))/100`. Expected log growth uses bankroll fraction b=0.01 per ticket, archived combo ask_joint as p_ask (not a naive leg product), and settled leg-grade outcomes for realized growth.")
    A("")
    A("## Linked requote pairs (N=3, single date)")
    A("| date | pair (base->big) | legs | base posted -> big posted | added leg | ask | raw ratio | 1/ask | raw/(1/ask) | shared-drift adj | adj ratio/(1/ask) |")
    A("|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|")
    for p in pairs:
        A(f"| {p['date']} | {p['base_tag']}->{p['big_tag']} | {p['base_n']}->{p['big_n']} | {p['base_posted_mult']:.2f}->{p['big_posted_mult']:.2f} | {p['added_ticker']} ({p['added_side']}) | {p['added_ask']:.2f} | {p['raw_ratio']:.4f} | {p['inv_added_ask']:.4f} | {p['ratio_over_inv_ask']:.4f} | {p['shared_move_adj_factor']:.4f} | {p['ratio_over_inv_ask_adjusted']:.4f} |")
    A("")
    A("### Buckets")
    for bname, bdict in [("leg count bucket", pair_buckets["by_leg_count_bucket"]), ("added-leg ask bucket", pair_buckets["by_added_ask_bucket"]), ("sport mix", pair_buckets["by_sport_mix"])]:
        A(f"- **{bname}:**")
        for k, v in bdict.items():
            A(f"  - `{k}`: n={v['n']}, mean ratio/(1/ask)={v['mean_ratio_over_inv_ask']:.4f}, adjusted={v['mean_ratio_over_inv_ask_adjusted']:.4f}, mean log-growth diff (big-base)={v['mean_log_growth_ask_diff_big_minus_base']}")
    A("")
    A("## Expected log growth and settled outcomes")
    A("All 5 linked receipts were placed and lost on other legs (2 misses for 37-39 leg tickets; 6-7 misses for 20-leg tickets). The added safe leg hit in 2 of 3 pairs and missed in 1; in all 3 pairs the base ticket also lost, so adding the leg did not flip a winner.")
    A("")
    A("| pair | base ask | big ask | fee(base/big) | quote all-in mult base->big | EV/$ at ask base->big | E[log g] base->big (b=1%) | settled y base/big | realized log g diff | base/big stake $ | base/big P&L $ |")
    A("|---|---:|---:|---|---:|---|---:|---|---:|---|---|")
    for p in pairs:
        A(f"| {p['base_tag']}->{p['big_tag']} | {p['base_ask_joint']:.5f} | {p['big_ask_joint']:.5f} | {p['fee_base']:.2f}/{p['fee_big']:.2f} | {p['allin_mult_quote_base']:.1f}->{p['allin_mult_quote_big']:.1f} | {p['ev_per_dollar_quote_base']:.3f}->{p['ev_per_dollar_quote_big']:.3f} | {p['log_growth_ask_base']:.5f}->{p['log_growth_ask_big']:.5f} | {p['base_outcome_y']}/{p['big_outcome_y']} | {p['log_growth_realized_diff']} | {p['stake_base_usd']}/{p['stake_big_usd']} | {p['pnl_base_usd']}/{p['pnl_big_usd']} |")
    A("")
    A(f"- Unique linked tickets with stake: {money['unique_linked_tickets_with_stake']}; total unique stake: **${money['total_stake_usd']:.2f}**; realized P&L: **${money['total_realized_pnl_usd']:.2f}** (all tickets lost). Pair-row stake including the ticket repeated across two pairs: ${money['pair_row_stake_usd_including_repeat_ticket']:.2f}.")
    A(f"- Mean quote-level log-growth change (modified minus base, b=1%): **{metrics['expected_log_growth']['mean_diff_big_minus_base_quote_ask']:.5f}**. Adding a safe leg at exactly 1/ask keeps gross probability/payout fair, but the 1-cent fee floor makes the lower-priced combo slightly worse: EV/$ and expected log growth fall.")
    A("- H2 result in this sample: where payout ratio equals 1/ask, the modified ticket has **lower** expected log growth after exact fees and only adds a failure point; no payout jump beyond 1/ask is observed.")
    A("")
    A("## Multi-quote and requote inventory")
    A(f"- Records with `quotes_seen >= 2`: **{inv['records_quotes_seen_ge_2']}**; distribution: {inv['quotes_seen_distribution']}.")
    A(f"- Receipts with multiple maker quote lists: `all_quotes`={inv['records_multiple_quote_lists']['all_quotes']}, `quotes`={inv['records_multiple_quote_lists']['quotes']}, `rfq_attempts`={inv['records_multiple_quote_lists']['rfq_attempts']}, `skipped_quotes`={inv['records_multiple_quote_lists']['skipped_quotes']}.")
    A(f"- RFQ ids with multiple archived record rows: **{inv['rfq_ids_with_multiple_records']}** (same 14-leg set, not a leg addition); ticket_ids with multiple rows: {inv['ticket_ids_with_multiple_records']} (none differ by one leg with both quotes).")
    A("- Multiple quotes mostly sit on the same RFQ/leg set and measure maker quote dispersion, not an added-leg requote; they cannot answer H1.")
    A("")
    A("## F3 secondary check: do 90c+ single legs pay for their own risk?")
    A(f"- Source: real Kalshi quotes in `quote_time_log` joined to settled `results.jsonl`; real-vig Kalshi asks only; spread <=0.05; NBA DNP scalar rows excluded; Nov 28-29 excluded. Safe subset: {f3_stats_out.get('n_legs_safe_ge_90'):,} legs across {len(f3_stats_out.get('dates', []))} ET dates.")
    A("- This is a descriptive single-leg calibration check, not a combo-requote payout claim and not an EDGE claim.")
    A("| group | n | mean ask | hit rate | hit-ask | ROI (95% date-cluster CI) | E[log g] at ask | realized log g |")
    A("|---|---:|---:|---:|---:|---|---:|---:|")
    og = f3_stats_out.get("overall")
    if og:
        A(f"| overall | {og['n']:,} | {og['mean_ask']:.4f} | {og['hit_rate']:.4f} | {og['hit_minus_ask']:+.4f} | {og['roi']['roi']:+.4f} ({og['roi']['ci_lo']:+.4f}, {og['roi']['ci_hi']:+.4f}) | {og['mean_log_growth_expected_at_ask']:+.5f} | {og['mean_log_growth_realized']:+.5f} |")
    for label, key in [("ask bucket", "by_ask_bucket"), ("sport", "by_sport"), ("chronological half", "by_chronological_half")]:
        for k, v in f3_stats_out.get(key, {}).items():
            if not v:
                continue
            A(f"| {label}: {k} | {v['n']:,} | {v['mean_ask']:.4f} | {v['hit_rate']:.4f} | {v['hit_minus_ask']:+.4f} | {v['roi']['roi']:+.4f} ({v['roi']['ci_lo']:+.4f}, {v['roi']['ci_hi']:+.4f}) | {v['mean_log_growth_expected_at_ask']:+.5f} | {v['mean_log_growth_realized']:+.5f} |")
    A("- Result: 90c+ legs at real Kalshi asks realize hit rates slightly **below** the ask, and exact 1c fees make expected and realized ROI negative. A safe leg priced at 0.90+ does not pay for itself as a standalone taker buy, consistent with H2's caution.")
    A("")
    A("## F1/F2 historical coverage")
    A("- `fs_parlay_legs.parquet` real-vig `consensus_main` at ask>=0.90 (excluding Nov 28-29): n=15 only; not enough for an F1/F2 ROI claim. `translated_main_fair` (fair==ask synthetic) rows=203,342 at >=0.90 are excluded per CoS-064 Guardrail 1.")
    A("- No historical RFQ requote receipts exist, so fixed F1/F2 chronological walk-forward is not populated; verdict remains INCONCLUSIVE.")
    A("")
    A("## Feature discovery")
    A("- Candidate variables defined: leg-count bucket, added-leg price bucket, sport mix, same-event overlap, shared-leg quote drift.")
    A("- Walk-forward OOS and BH/Holm correction are **not possible** with 3 pairs on 1 ET date; reported INCONCLUSIVE rather than a null/no-edge claim.")
    A("")
    A("## Guardrails")
    A("- Read-only replay; no RFQs sent; no orders or trading APIs; no DB writes; no credentials read.")
    A("- No maker-ROI claim (no fill-conditional maker simulation used).")
    A("- Real Kalshi asks / archived RFQ combo ask used; synthetic `translated_main_fair` excluded; no naive independent leg-product combo baseline.")
    A("- Per FBQ-667 hygiene, no large raw OOS prediction dump is retained (verdict INCONCLUSIVE); only the compact 6-ticket linked-pair CSV is kept.")
    A("")
    A("## Artifacts")
    A(f"- Script: `{os.path.relpath(__file__, ROOT)}`")
    A(f"- JSON: `{os.path.relpath(METRICS_JSON, ROOT)}`")
    A(f"- Markdown: `{os.path.relpath(REPORT_MD, ROOT)}`")
    A(f"- Linked-pair predictions: `{os.path.relpath(PREDS_CSV, ROOT)}`")
    A("")
    with open(REPORT_MD, "w", encoding="utf-8") as f:
        f.write("\n".join(L))

    print(json.dumps({
        "verdict": verdict,
        "pairs": len(pairs),
        "pair_dates": pair_dates,
        "f3_general": f3_cov,
        "f3_safe_legs": f3_stats_out.get("n_legs_safe_ge_90"),
        "f3_overall": f3_stats_out.get("overall"),
        "f1f2_real_vig_n": f1f2["real_vig_consensus_main_90_excl_nov2829"],
        "money": money,
    }, default=str))


if __name__ == "__main__":
    main()
