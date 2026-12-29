#!/usr/bin/env python3
"""EE2 Barely-Hit ("Lucky Win") & Inverse-Line Autopsy (read-only research).

Audits razor-thin winning legs and near-miss losing legs across:
  1. data/real_kalshi_combos.jsonl (settled graded legs, game date <= 2026-12-26)
  2. Dec-2026 F3 Kalshi NBA props real-quote panel (fbq795_work/f3_panel.parquet,
     actuals joined from batch19 nba box scores by gid+pid; ET slate dates) +
     real ladder quotes from quote_time_log (latest pregame snapshot).
  3. Historical backtests: research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet
     (player-prop markets with actuals; dates <= 2026-04-16 <= 2026-12-26).

Defines and checks whether the "inverse safe line" (opposite side at a rung that
clears the actual result with a cushion) and the same-side "safe line" (adjacent
easier rung) existed and would have hit.

HARD GUARDRAILS:
- Read-only inputs (no *.db opened; no SQLite writes). No live process/model edits.
- No ROI / EDGE claims at all. No maker-price claims -> maker_fill_simulator not needed.
- fs_parlay_legs translated_main_fair (fair == ask, zero-vig) is NEVER used for any
  priced/ROI/EDGE statement. Real-vig subsets (consensus_main; book_contract shown
  separately) are reported separately. F3 real Kalshi asks are reported separately.
- F3 uses full multi-date ET-date quote_time_log coverage (Dec 3-25 panel, 17 dates,
  >23k settled side legs) and box-score joins on gid+pid (ET slate date), never UTC
  string slicing.
- Lightweight local compute only (<512 MB RAM target); writes only compact JSON
  inside research/freebuff_runs/.
"""
from __future__ import annotations

import gc
import json
import re
import time
import unicodedata
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
AS_OF = "2026-12-26"
EPS = 1e-6
T0 = time.time()


def log(*a):
    print(f"[{time.time() - T0:6.1f}s]", *a, flush=True)


def pct(a, b):
    if not b:
        return None
    return round(100.0 * float(a) / float(b), 2)


def safe_float(x):
    try:
        if x is None or x == "":
            return None
        v = float(x)
        if not np.isfinite(v):
            return None
        return v
    except Exception:
        return None


def ask_bucket(a):
    if a is None or not np.isfinite(a):
        return None
    if a < 0.50:
        return "lt50"
    if a < 0.70:
        return "50_70"
    if a < 0.85:
        return "70_85"
    if a < 0.93:
        return "85_93"
    return "93_100"


def to_native(o):
    """Recursively make numpy types JSON-safe."""
    if isinstance(o, dict):
        return {str(k): to_native(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [to_native(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    return o


# ---------------------------------------------------------------------------
# Shared definitions block
# ---------------------------------------------------------------------------
DEFINITIONS = {
    "razor_thin_win": (
        "Winning leg whose outcome cleared the line by the minimum possible margin: "
        "real-ticket integer rungs = exact boundary (margin 0); half-point ladder = 0.5 unit."
    ),
    "thin_win": "Winning leg with margin <= 1 unit above the effective threshold "
                "(real tickets <=1; half-point ladders <=1.5).",
    "near_miss_loss": (
        "Losing leg that missed by the same minimum margin: real-ticket integer rungs "
        "margin == -1; half-point ladders loss distance 0.5 unit."
    ),
    "safe_same_side_line": (
        "Adjacent easier rung on the same side: YES uses the next lower available threshold; "
        "NO uses the next higher available threshold. It always hits when the original leg hits."
    ),
    "inverse_safe_line": (
        "Opposite-side rung that clears the actual result with a cushion: for a YES winner with "
        "actual A, NO at the smallest available threshold > A (nearest) and the smallest rung "
        "with NO cushion >= 1.0 unit ('comfortable'); for a NO winner, YES at the largest "
        "available threshold <= A (nearest) / <= A-1 (comfortable)."
    ),
    "price_sources": {
        "banned_for_pricing_claims": ["translated_main_fair (fair == ask, zero-vig, synthetic)"],
        "real_vig_consensus": ["consensus_main (NBA historical)"],
        "book_contract_shown_separately": ["book_contract (NFL/NHL historical book-implied; not Kalshi ask)"],
        "real_kalshi_asks": ["Dec-2026 F3 quote_time_log real yes/no asks"],
    },
    "et_slate_date_rule": (
        "All Dec-2026 F3 quote_time_log dates use timezone('America/New_York', game_start_utc); "
        "box joins use gid+pid (box date == ET slate date). Real-ticket game dates use the "
        "Kalshi ticker game-date stamp (YYMMMDD); settlement rows also carry UTC settled_time."
    ),
}


# ---------------------------------------------------------------------------
# Dec-2026 F3 real-quote ladder from quote_time_log (latest pregame snapshot)
# ---------------------------------------------------------------------------
def build_f3_ladder():
    t = time.time()
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    G = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
    q = f"""
      WITH q AS (
        SELECT ticker, series, side, line, bid, ask, minutes_to_tip, snapshot_ts_utc,
               CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) slate_date
        FROM read_parquet('{G}', union_by_name=true)
        WHERE series IN ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT')
          AND pregame AND ask_valid AND minutes_to_tip > 0 AND minutes_to_tip <= 240
          AND game_start_utc IS NOT NULL
      ), ranked AS (
        SELECT *, row_number() OVER (PARTITION BY ticker, side
                 ORDER BY minutes_to_tip ASC, snapshot_ts_utc DESC) rn
        FROM q
        WHERE slate_date BETWEEN DATE '2026-12-01' AND DATE '{AS_OF}'
      )
      SELECT ticker, series, side, line, bid, ask, minutes_to_tip, slate_date
      FROM ranked WHERE rn = 1
    """
    df = con.execute(q).df()
    con.close()
    df["ticker"] = df["ticker"].astype(str)
    df["side"] = df["side"].astype(str).str.lower()
    df["line"] = pd.to_numeric(df["line"], errors="coerce")
    df["bid"] = pd.to_numeric(df["bid"], errors="coerce")
    df["ask"] = pd.to_numeric(df["ask"], errors="coerce")
    y = df[df.side == "yes"].drop_duplicates("ticker")[
        ["ticker", "series", "line", "bid", "ask", "minutes_to_tip", "slate_date"]
    ].rename(columns={"bid": "yes_bid", "ask": "yes_ask"})
    n = df[df.side == "no"].drop_duplicates("ticker")[
        ["ticker", "bid", "ask"]
    ].rename(columns={"bid": "no_bid", "ask": "no_ask"})
    lad = y.merge(n, on="ticker", how="left")
    lad["date"] = pd.to_datetime(lad["slate_date"]).dt.strftime("%Y-%m-%d")
    lad["prefix"] = lad["ticker"].str.rsplit("-", n=1).str[0]
    lad["threshold"] = (lad["line"] + 0.5).round().astype("Int64")
    log("F3 ladder rows", len(lad), "tickers", lad.ticker.nunique(),
        "dates", lad.date.nunique(), lad.date.min(), lad.date.max(), f"{time.time()-t:.1f}s")

    # prefix -> sorted thresholds + ask maps
    prefix_map = {}
    for pfx, g in lad.groupby("prefix", sort=False):
        g = g.sort_values("threshold")
        prefix_map[pfx] = {
            "thr": g["threshold"].to_numpy(),
            "yes_ask": g["yes_ask"].to_numpy(),
            "no_ask": g["no_ask"].to_numpy(),
            "yes_bid": g["yes_bid"].to_numpy(),
            "no_bid": g["no_bid"].to_numpy(),
            "line": g["line"].to_numpy(),
        }
    return lad, prefix_map


# ---------------------------------------------------------------------------
# 1. Real tickets: data/real_kalshi_combos.jsonl
# ---------------------------------------------------------------------------
MONTH = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6,
         "JUL": 7, "AUG": 8, "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
DATE_RE = re.compile(r"-(\d{2})([A-Z]{3})(\d{2})")
THR_RE = re.compile(r"-(\d+)$")
TEAM_THR_RE = re.compile(r"-([A-Z]+)(\d+)$")


def ticker_date(mt):
    m = DATE_RE.search(mt or "")
    if not m:
        return ""
    yy, mm, dd = m.groups()
    if mm not in MONTH:
        return ""
    return f"20{yy}-{MONTH[mm]:02d}-{int(dd):02d}"


def analyze_real_tickets(prefix_map):
    t = time.time()
    path = ROOT / "data/real_kalshi_combos.jsonl"
    tickets = []
    n_future_tickets = 0
    with open(path, encoding="utf-8") as fh:
        for line in fh:
            try:
                r = json.loads(line)
            except Exception:
                continue
            legs = r.get("legs")
            if not (isinstance(legs, list) and legs and isinstance(legs[0], dict)
                    and "outcome" in legs[0]):
                continue
            dates = [ticker_date(lg.get("market_ticker", "")) for lg in legs
                     if isinstance(lg, dict)]
            dates = [d for d in dates if d]
            tdate = max(dates) if dates else ""
            if tdate and tdate > AS_OF:
                n_future_tickets += 1
                continue
            tickets.append(r)

    legs = []
    tk_rows = []
    for r in tickets:
        tkt = r.get("ticker")
        tres = r.get("ticket_result")
        n_miss_ticket = r.get("n_miss")
        n_hit_ticket = r.get("n_hit")
        tlegs = []
        for lg in r["legs"]:
            if not isinstance(lg, dict):
                continue
            outcome = lg.get("outcome")
            if outcome not in ("hit", "miss"):
                continue
            series = str(lg.get("series") or "")
            grp = "PROT" if "PROT" in series else "REG"
            mt = str(lg.get("market_ticker") or "")
            side = str(lg.get("side") or "").lower()
            sport = str(lg.get("sport") or lg.get("sport_from_series") or "")
            gdate = ticker_date(mt)
            ask = safe_float(lg.get("side_ask"))
            pcal = safe_float(lg.get("p_cal"))

            # threshold parse: team+line (spreads/team totals) vs numeric rung suffix
            thr = None
            if ("SPREAD" in series) or ("TEAMTOTAL" in series):
                m = TEAM_THR_RE.search(mt)
                if m:
                    thr = int(m.group(2))
            else:
                m = THR_RE.search(mt)
                if m:
                    thr = int(m.group(1))

            ev = lg.get("expiration_value")
            actual = None
            if isinstance(ev, str) and re.fullmatch(r"-?\d+(\.\d+)?", ev.strip()):
                actual = float(ev)
            elif isinstance(ev, (int, float)) and np.isfinite(ev):
                actual = float(ev)

            margin = None
            parse_valid = None
            if actual is not None and thr is not None and side in ("yes", "no"):
                # validated rule across all supported series: YES hits when actual >= threshold
                yes_hit = actual >= thr - EPS
                pred_hit = yes_hit if side == "yes" else (not yes_hit)
                parse_valid = bool(pred_hit == (outcome == "hit"))
                if parse_valid:
                    # signed margin: >=0 hit (0 = exact/razor), <0 miss distance
                    margin = (actual - thr) if side == "yes" else ((thr - 1) - actual)

            rec = {
                "ticket": tkt, "ticket_result": tres, "series": series,
                "base_series": series.replace("PROT", ""), "group": grp,
                "sport": sport, "date": gdate, "month": gdate[:7],
                "market_ticker": mt, "side": side, "outcome": outcome,
                "hit": outcome == "hit", "ask": ask, "p_cal": pcal,
                "actual": actual, "thr": thr, "margin": margin,
                "parse_valid": parse_valid, "n_miss_ticket": n_miss_ticket,
                "n_hit_ticket": n_hit_ticket,
            }
            legs.append(rec)
            tlegs.append(rec)
        tk_rows.append({"ticket": tkt, "ticket_result": tres,
                        "n_miss_ticket": n_miss_ticket, "n_hit_ticket": n_hit_ticket,
                        "legs": tlegs})

    df = pd.DataFrame(legs)
    n_legs = len(df)
    n_numeric = int(df["actual"].notna().sum())
    n_valid_margin = int(df["margin"].notna().sum())
    n_parse_bad = int(((df["actual"].notna()) & (df["thr"].notna()) &
                       (df["parse_valid"] == False)).sum()) if n_legs else 0  # noqa: E712
    hit_mask = df["hit"].to_numpy()
    margin = df["margin"].to_numpy(dtype=float)
    has_m = df["margin"].notna().to_numpy()

    def margin_stats(sub):
        m = sub["margin"].to_numpy(dtype=float)
        h = sub["hit"].to_numpy(dtype=bool)
        ok = np.isfinite(m)
        m, h = m[ok], h[ok]
        wins = h
        losses = ~h
        return {
            "n_margin": int(ok.sum()),
            "n_wins_margin": int(wins.sum()),
            "n_losses_margin": int(losses.sum()),
            "razor_wins": int(np.sum(wins & (np.abs(m) <= EPS))),
            "razor_win_share_of_wins_pct": pct(np.sum(wins & (np.abs(m) <= EPS)), wins.sum()),
            "thin_wins": int(np.sum(wins & (m <= 1 + EPS))),
            "thin_win_share_of_wins_pct": pct(np.sum(wins & (m <= 1 + EPS)), wins.sum()),
            "near_miss_losses": int(np.sum(losses & (m >= -1 - EPS) & (m < 0))),
            "near_miss_share_of_losses_pct": pct(np.sum(losses & (m >= -1 - EPS) & (m < 0)), losses.sum()),
        }

    # overall calibration using all hit/miss legs with ask
    price_records = []
    for grp in ["REG", "PROT", "ALL"]:
        sub = df if grp == "ALL" else df[df["group"] == grp]
        ask = sub["ask"].to_numpy(dtype=float)
        h = sub["hit"].to_numpy(dtype=bool)
        ok = np.isfinite(ask) & (ask > 0) & (ask < 1)
        price_records.append({
            "group": grp, "n": int(len(sub)), "n_ask": int(ok.sum()),
            "hit_rate_pct": pct(h.sum(), len(sub)),
            "mean_ask": round(float(np.nanmean(ask[ok])), 4) if ok.any() else None,
            "hit_minus_ask_pp": round(100 * (h[ok].mean() - ask[ok].mean()), 2) if ok.any() else None,
            "mean_p_cal": round(float(sub["p_cal"].dropna().mean()), 4) if sub["p_cal"].notna().any() else None,
            "hit_minus_pcal_pp": None,
        })
        if sub["p_cal"].notna().any():
            pc = sub["p_cal"].to_numpy(dtype=float)
            okp = np.isfinite(pc)
            price_records[-1]["hit_minus_pcal_pp"] = round(100 * (h[okp].mean() - pc[okp].mean()), 2)

    # ask bucket table (REG vs PROT and all)
    bucket_tables = {}
    for grp in ["REG", "PROT", "ALL"]:
        sub = df if grp == "ALL" else df[df["group"] == grp]
        rows = []
        for b in ["lt50", "50_70", "70_85", "85_93", "93_100"]:
            ss = sub[sub["ask"].apply(lambda a: ask_bucket(a) == b)]
            if len(ss) == 0:
                continue
            st = margin_stats(ss)
            rows.append({
                "bucket": b, "n": int(len(ss)),
                "hit_rate_pct": pct(ss["hit"].sum(), len(ss)),
                "mean_ask": round(float(ss["ask"].dropna().mean()), 4),
                "razor_win_share_of_wins_pct": st["razor_win_share_of_wins_pct"],
                "near_miss_share_of_losses_pct": st["near_miss_share_of_losses_pct"],
            })
        bucket_tables[grp] = rows

    # slice tables: series / base_series / sport / side / group
    def slice_table(key_col, min_n=100):
        out = []
        for k, sub in df.groupby(key_col, dropna=False):
            st = margin_stats(sub)
            if st["n_margin"] < min_n:
                continue
            out.append({
                "slice": str(k), "n_legs": int(len(sub)), **st,
                "hit_rate_pct": pct(sub["hit"].sum(), len(sub)),
                "mean_ask": round(float(sub["ask"].dropna().mean()), 4) if sub["ask"].notna().any() else None,
                "n_tickets": int(sub["ticket"].nunique()),
            })
        out.sort(key=lambda x: -(x["razor_win_share_of_wins_pct"] or 0))
        return out

    top_series = slice_table("base_series", 100)[:15]
    top_group = slice_table("group", 50)
    top_sport = slice_table("sport", 50)
    top_side = slice_table("side", 50)

    # ticket-level
    n_win_tickets = sum(1 for t in tk_rows if t["ticket_result"] == "yes")
    n_lose_tickets = sum(1 for t in tk_rows if t["ticket_result"] == "no")
    win_tickets_with_razor = 0
    win_ticket_razor_legs = 0
    lose_tickets_recoverable_strict = 0
    lose_tickets_with_near_miss = 0
    lose_ticket_examples = []
    for t in tk_rows:
        tlegs = t["legs"]
        if t["ticket_result"] == "yes":
            rz = sum(1 for x in tlegs if x["hit"] and x["margin"] is not None
                     and abs(x["margin"]) <= EPS)
            if rz:
                win_tickets_with_razor += 1
                win_ticket_razor_legs += rz
        elif t["ticket_result"] == "no":
            missed = [x for x in tlegs if not x["hit"]]
            parsed_missed = [x for x in missed if x["margin"] is not None]
            near = [x for x in missed if x["margin"] is not None
                    and abs(x["margin"] + 1) <= EPS]
            if near:
                lose_tickets_with_near_miss += 1
            n_miss_declared = t["n_miss_ticket"]
            if (missed and len(parsed_missed) == len(missed) and
                    (n_miss_declared is None or int(n_miss_declared) == len(missed)) and
                    all(abs(x["margin"] + 1) <= EPS for x in missed)):
                lose_tickets_recoverable_strict += 1
                if len(lose_ticket_examples) < 8:
                    lose_ticket_examples.append({
                        "ticket": t["ticket"], "n_legs": len(tlegs),
                        "n_miss": len(missed),
                        "missed": [{
                            "ticker": x["market_ticker"], "side": x["side"],
                            "series": x["series"], "thr": x["thr"],
                            "actual": x["actual"], "ask": x["ask"],
                            "group": x["group"],
                        } for x in missed],
                    })

    # ladder counterfactual for Dec-3..Dec-26 real legs using real quote ladder
    def ladder_lookup(mt):
        pfx = mt.rsplit("-", 1)[0]
        pm = prefix_map.get(pfx)
        if pm is None:
            return None
        m = THR_RE.search(mt)
        if not m:
            return None
        return pfx, int(m.group(1)), pm

    razor_win_rows = df[(df["hit"]) & (df["margin"].notna()) &
                        (np.abs(df["margin"].to_numpy(dtype=float)) <= EPS)]
    rw_ladder_n = 0
    rw_ladder_match_by_key = {}
    rw_ladder_all_by_key = {}
    rw_safe_exists = 0
    rw_inv_nearest_exists = 0
    rw_inv_comf_exists = 0
    rw_inv_comf_hit = 0
    rw_inv_margins = []
    rw_safe_ask_deltas = []
    rw_inv_ask_deltas = []
    rw_inv_pairs = []
    for x in razor_win_rows.to_dict("records"):
        if not (x["date"] >= "2026-12-03" and x["date"] <= AS_OF):
            continue
        lkey = f"{x['group']}|{x['base_series']}"
        rw_ladder_all_by_key[lkey] = rw_ladder_all_by_key.get(lkey, 0) + 1
        lk = ladder_lookup(x["market_ticker"])
        if lk is None:
            continue
        pfx, t, pm = lk
        thr = pm["thr"]
        if len(thr) == 0:
            continue
        rw_ladder_n += 1
        rw_ladder_match_by_key[lkey] = rw_ladder_match_by_key.get(lkey, 0) + 1
        A = float(x["actual"])
        side = x["side"]
        # same-side easier rung
        if side == "yes":
            idxs = np.where(thr < t)[0]
            safe_idx = idxs[-1] if len(idxs) else None
            if safe_idx is not None and np.isfinite(pm["yes_ask"][safe_idx]):
                rw_safe_exists += 1
                if x["ask"] is not None and np.isfinite(x["ask"]):
                    rw_safe_ask_deltas.append(float(pm["yes_ask"][safe_idx] - x["ask"]))
            # inverse: NO at smallest rung > A
            big = np.where(thr > A)[0]
            if len(big):
                i = big[0]
                if np.isfinite(pm["no_ask"][i]):
                    rw_inv_nearest_exists += 1
                comf = np.where((thr > A) & ((thr - 1 - A) >= 1 - EPS))[0]
                if len(comf):
                    j = comf[0]
                    if np.isfinite(pm["no_ask"][j]):
                        rw_inv_comf_exists += 1
                        pfx_thr = int(thr[j])
                        if A <= pfx_thr - 1:
                            rw_inv_comf_hit += 1
                        if x["ask"] is not None and np.isfinite(x["ask"]):
                            rw_inv_ask_deltas.append(float(pm["no_ask"][j] - x["ask"]))
                        rw_inv_margins.append(float(pfx_thr - 1 - A))
                        if len(rw_inv_pairs) < 6:
                            rw_inv_pairs.append({
                                "ticker": x["market_ticker"], "side": side, "thr": t,
                                "actual": A, "ask": x["ask"], "series": x["series"],
                                "group": x["group"],
                                "safe_rung_thr": int(thr[safe_idx]) if safe_idx is not None else None,
                                "safe_rung_yes_ask": (round(float(pm["yes_ask"][safe_idx]), 4)
                                                      if safe_idx is not None else None),
                                "inverse_safe_rung_thr": pfx_thr,
                                "inverse_safe_no_ask": round(float(pm["no_ask"][j]), 4),
                                "inverse_safe_margin": float(pfx_thr - 1 - A),
                            })
        else:
            idxs = np.where(thr > t)[0]
            safe_idx = idxs[0] if len(idxs) else None
            if safe_idx is not None and np.isfinite(pm["no_ask"][safe_idx]):
                rw_safe_exists += 1
                if x["ask"] is not None and np.isfinite(x["ask"]):
                    rw_safe_ask_deltas.append(float(pm["no_ask"][safe_idx] - x["ask"]))
            small = np.where(thr <= A)[0]
            if len(small):
                i = small[-1]
                if np.isfinite(pm["yes_ask"][i]):
                    rw_inv_nearest_exists += 1
                comf = np.where((thr <= A) & ((A - thr) >= 1 - EPS))[0]
                if len(comf):
                    j = comf[-1]
                    if np.isfinite(pm["yes_ask"][j]):
                        rw_inv_comf_exists += 1
                        pfx_thr = int(thr[j])
                        if A >= pfx_thr:
                            rw_inv_comf_hit += 1
                        if x["ask"] is not None and np.isfinite(x["ask"]):
                            rw_inv_ask_deltas.append(float(pm["yes_ask"][j] - x["ask"]))
                        rw_inv_margins.append(float(A - pfx_thr))
                        if len(rw_inv_pairs) < 6:
                            rw_inv_pairs.append({
                                "ticker": x["market_ticker"], "side": side, "thr": t,
                                "actual": A, "ask": x["ask"], "series": x["series"],
                                "group": x["group"],
                                "safe_rung_thr": int(thr[safe_idx]) if safe_idx is not None else None,
                                "safe_rung_no_ask": (round(float(pm["no_ask"][safe_idx]), 4)
                                                     if safe_idx is not None else None),
                                "inverse_safe_rung_thr": pfx_thr,
                                "inverse_safe_yes_ask": round(float(pm["yes_ask"][j]), 4),
                                "inverse_safe_margin": float(A - pfx_thr),
                            })

    dec_legs = df[(df["date"] >= "2026-12-03") & (df["date"] <= AS_OF)]
    n_dec_legs = int(len(dec_legs))
    n_dec_razor = int(len([x for x in razor_win_rows.to_dict("records")
                           if x["date"] >= "2026-12-03" and x["date"] <= AS_OF]))
    n_dec_prot_legs = int((dec_legs["group"] == "PROT").sum())
    ladder_match_rows = []
    for k in sorted(rw_ladder_all_by_key, key=lambda z: -rw_ladder_all_by_key[z])[:15]:
        ladder_match_rows.append({
            "key": k, "razor_wins_dec": rw_ladder_all_by_key[k],
            "with_quote_ladder": rw_ladder_match_by_key.get(k, 0),
        })
    prot_series_rows = []
    for s, sub in df[df["group"] == "PROT"].groupby("base_series"):
        if len(sub) >= 50:
            st = margin_stats(sub)
            prot_series_rows.append({
                "base_series": str(s), "n_legs": int(len(sub)),
                "n_margin": st["n_margin"],
                "razor_win_share_of_wins_pct": st["razor_win_share_of_wins_pct"],
                "near_miss_share_of_losses_pct": st["near_miss_share_of_losses_pct"],
                "hit_rate_pct": pct(sub["hit"].sum(), len(sub)),
            })
    prot_series_rows.sort(key=lambda z: -z["n_margin"])
    reg_series_rows = []
    for s, sub in df[df["group"] == "REG"].groupby("base_series"):
        if len(sub) >= 100:
            st = margin_stats(sub)
            reg_series_rows.append({
                "base_series": str(s), "n_legs": int(len(sub)),
                "n_margin": st["n_margin"],
                "razor_win_share_of_wins_pct": st["razor_win_share_of_wins_pct"],
                "near_miss_share_of_losses_pct": st["near_miss_share_of_losses_pct"],
                "hit_rate_pct": pct(sub["hit"].sum(), len(sub)),
            })
    reg_series_rows.sort(key=lambda z: -(z["n_margin"] or 0))

    # near-miss losses: safe same-side line would have hit (one rung easier)
    near_miss_rows = df[(~df["hit"]) & (df["margin"].notna()) &
                        (np.abs(df["margin"].to_numpy(dtype=float) + 1) <= EPS)]
    nm_n = len(near_miss_rows)
    nm_safe_hit_theory = int(nm_n)  # one threshold easier always clears actual

    result = {
        "coverage": {
            "tickets_leg_grades_le_as_of": len(tk_rows),
            "future_tickets_excluded": n_future_tickets,
            "graded_legs_hit_or_miss": n_legs,
            "legs_with_numeric_actual": n_numeric,
            "legs_with_valid_margin": n_valid_margin,
            "margin_coverage_pct": pct(n_valid_margin, n_legs),
            "numeric_parse_conflicts_excluded": n_parse_bad,
            "date_min": df["date"].min() if n_legs else None,
            "date_max": df["date"].max() if n_legs else None,
            "reg_legs": int((df["group"] == "REG").sum()),
            "prot_legs": int((df["group"] == "PROT").sum()),
            "reg_valid_margin": int(df[df.group == "REG"]["margin"].notna().sum()),
            "prot_valid_margin": int(df[df.group == "PROT"]["margin"].notna().sum()),
            "dec_legs": n_dec_legs,
            "dec_prot_legs": n_dec_prot_legs,
            "quote_ladder_window": "2026-12-03..2026-12-26 non-PROT NBA prop ladder; PROT absent from quote_time_log",
        },
        "overall_margin": margin_stats(df),
        "group_margin": {g: margin_stats(df[df.group == g]) for g in ["REG", "PROT"]},
        "price_calibration": price_records,
        "ask_buckets": bucket_tables,
        "top_series_by_razor_win_share": top_series,
        "slices": {
            "group": top_group, "sport": top_sport, "side": top_side,
        },
        "ticket_level": {
            "winning_tickets": n_win_tickets,
            "losing_tickets": n_lose_tickets,
            "win_tickets_with_razor_win_leg": win_tickets_with_razor,
            "win_tickets_with_razor_share_pct": pct(win_tickets_with_razor, n_win_tickets),
            "razor_win_legs_in_winning_tickets": win_ticket_razor_legs,
            "lose_tickets_with_near_miss_leg": lose_tickets_with_near_miss,
            "lose_tickets_recoverable_by_one_step_safe_line_strict": lose_tickets_recoverable_strict,
            "lose_tickets_recoverable_share_of_losses_pct": pct(lose_tickets_recoverable_strict, n_lose_tickets),
            "lose_ticket_examples": lose_ticket_examples,
        },
        "series_margin_breakdown": {
            "REG": reg_series_rows[:15],
            "PROT": prot_series_rows[:15],
        },
        "ladder_counterfactual_razor_wins_dec": {
            "note": "quote_time_log covers Dec-3..Dec-26 non-PROT NBA prop ladders only; NHL/NFL/other series have no ladder in quote_time_log so matching is partial (see ladder_match_by_series).",
            "razor_wins_dec": n_dec_razor,
            "razor_wins_with_quote_ladder": rw_ladder_n,
            "ladder_match_by_series": ladder_match_rows,
            "safe_same_side_rung_exists": rw_safe_exists,
            "safe_same_side_rung_exists_share_pct": pct(rw_safe_exists, rw_ladder_n),
            "inverse_nearest_rung_exists": rw_inv_nearest_exists,
            "inverse_nearest_rung_exists_share_pct": pct(rw_inv_nearest_exists, rw_ladder_n),
            "inverse_comfortable_rung_exists": rw_inv_comf_exists,
            "inverse_comfortable_rung_exists_share_pct": pct(rw_inv_comf_exists, rw_ladder_n),
            "inverse_comfortable_would_hit": rw_inv_comf_hit,
            "inverse_comfortable_would_hit_share_pct": pct(rw_inv_comf_hit, rw_inv_comf_exists),
            "inverse_comfortable_margin_median": (round(float(np.median(rw_inv_margins)), 3)
                                                   if rw_inv_margins else None),
            "safe_same_ask_delta_median": (round(float(np.median(rw_safe_ask_deltas)), 4)
                                           if rw_safe_ask_deltas else None),
            "inverse_safe_ask_delta_median": (round(float(np.median(rw_inv_ask_deltas)), 4)
                                              if rw_inv_ask_deltas else None),
            "examples": rw_inv_pairs,
        },
        "near_miss_losses": {
            "n_near_miss_losses": nm_n,
            "share_of_losses_pct": pct(nm_n, int((~df["hit"]).sum())),
            "safe_same_side_line_would_hit_theoretical_share_pct": 100.0 if nm_n else None,
        },
    }
    log("real tickets done", n_legs, "legs", n_valid_margin, "margin rows", f"{time.time()-t:.1f}s")
    return result, df


# ---------------------------------------------------------------------------
# 2. Dec-2026 F3 NBA props real-quote panel
# ---------------------------------------------------------------------------
def analyze_f3(lad, prefix_map):
    t = time.time()
    f = pd.read_parquet(
        OUT / "fbq795_work/f3_panel.parquet",
        columns=["ticker", "series", "market", "gid", "date", "slate_date", "line",
                 "yes_ask", "no_ask", "yes_bid", "no_bid", "y", "pid", "player"],
    )
    f["ticker"] = f["ticker"].astype(str)
    f["gid"] = f["gid"].astype(str)
    f["pid"] = f["pid"].astype(str)
    f["date"] = pd.to_datetime(f["slate_date"]).dt.strftime("%Y-%m-%d")
    f = f[f["date"] <= AS_OF].copy()

    box = pd.read_parquet(
        ROOT / "research/runpod_gpu/batch19_build/data/nba_box_player_games.parquet",
        columns=["game_id", "date", "pid", "player", "pts", "reb", "ast", "tpm"],
    )
    box["game_id"] = box["game_id"].astype(str)
    box["pid"] = box["pid"].astype(str)
    box = box.drop_duplicates(["game_id", "pid"])
    m = f.merge(box, left_on=["gid", "pid"], right_on=["game_id", "pid"],
                how="left", suffixes=("", "_box"), validate="many_to_one")
    m["actual"] = np.select(
        [m["market"].eq("pts"), m["market"].eq("reb"),
         m["market"].eq("ast"), m["market"].eq("tpm")],
        [m["pts"], m["reb"], m["ast"], m["tpm"]], default=np.nan)
    m["actual"] = pd.to_numeric(m["actual"], errors="coerce")
    n_no_actual = int(m["actual"].isna().sum())
    m = m[np.isfinite(m["actual"])].copy()
    m["line"] = pd.to_numeric(m["line"], errors="coerce")
    m["y"] = pd.to_numeric(m["y"], errors="coerce")
    m = m[np.isfinite(m["line"]) & m["y"].isin([0.0, 1.0])].copy()
    # validate actual vs y (yes hit iff actual > line)
    agree = float(((m["actual"] > m["line"]).astype(float) == m["y"]).mean())

    # Build side legs for each ticker: yes and no
    legs = []
    for side in ["yes", "no"]:
        d = m.copy()
        d["side"] = side
        d["ask"] = d["yes_ask"] if side == "yes" else d["no_ask"]
        d["bid"] = d["yes_bid"] if side == "yes" else d["no_bid"]
        d["hit"] = (d["y"] == 1.0) if side == "yes" else (d["y"] == 0.0)
        d["margin"] = (d["actual"] - d["line"]) if side == "yes" else (d["line"] - d["actual"])
        d["hit"] = d["hit"].astype(bool)
        # numeric sanity: hit == margin>0
        legs.append(d[["ticker", "series", "market", "date", "line", "actual", "side",
                       "ask", "bid", "hit", "margin", "player", "gid"]])
    L = pd.concat(legs, ignore_index=True)
    L["prefix"] = L["ticker"].str.rsplit("-", n=1).str[0]
    L["threshold"] = (L["line"] + 0.5).round().astype(int)

    # helper stats
    def f3_stats(sub):
        if len(sub) == 0:
            return {"n": 0}
        h = sub["hit"].to_numpy(bool)
        mg = sub["margin"].to_numpy(float)
        wins = h
        losses = ~h
        return {
            "n": int(len(sub)),
            "wins": int(wins.sum()),
            "losses": int(losses.sum()),
            "hit_rate_pct": pct(wins.sum(), len(sub)),
            "razor_wins": int(np.sum(wins & (mg <= 0.5 + EPS))),
            "razor_win_share_of_wins_pct": pct(np.sum(wins & (mg <= 0.5 + EPS)), wins.sum()),
            "thin_wins": int(np.sum(wins & (mg <= 1.5 + EPS))),
            "thin_win_share_of_wins_pct": pct(np.sum(wins & (mg <= 1.5 + EPS)), wins.sum()),
            "near_miss_losses": int(np.sum(losses & (mg >= -0.5 - EPS) & (mg < 0))),
            "near_miss_share_of_losses_pct": pct(np.sum(losses & (mg >= -0.5 - EPS) & (mg < 0)), losses.sum()),
            "mean_ask": (round(float(sub["ask"].dropna().mean()), 4)
                         if sub["ask"].notna().any() else None),
        }

    # counterfactual walking: for every side leg compute safe same-side rung and
    # inverse safe rung availability / price / hit from real ladder prefix_map
    n_safe_exists = 0
    n_safe_hit = 0
    n_inv_nearest_exists = 0
    n_inv_comf_exists = 0
    n_inv_comf_hit = 0
    safe_rows = 0
    inv_rows = 0
    inv_margins = []
    safe_ask_deltas = []
    inv_ask_deltas = []
    inv_examples = []
    cf_rows = []
    for x in L.itertuples(index=False):
        pm = prefix_map.get(x.prefix)
        cf = {"safe_exists": False, "safe_ask": None, "safe_line": None,
              "inv_nearest_exists": False, "inv_nearest_line": None,
              "inv_nearest_ask": None, "inv_nearest_margin": None,
              "inv_comf_exists": False, "inv_comf_line": None,
              "inv_comf_ask": None, "inv_comf_margin": None}
        if pm is not None:
            thr = pm["thr"]
            A = float(x.actual)
            if x.side == "yes":
                idxs = np.where(thr < x.threshold)[0]
                si = idxs[-1] if len(idxs) else None
                if si is not None and np.isfinite(pm["yes_ask"][si]):
                    cf["safe_exists"] = True
                    cf["safe_ask"] = float(pm["yes_ask"][si])
                    cf["safe_line"] = float(pm["line"][si])
                big = np.where(thr > A)[0]
                if len(big):
                    i = big[0]
                    if np.isfinite(pm["no_ask"][i]):
                        cf["inv_nearest_exists"] = True
                        cf["inv_nearest_line"] = float(pm["line"][i])
                        cf["inv_nearest_ask"] = float(pm["no_ask"][i])
                        cf["inv_nearest_margin"] = float(pm["line"][i] - A)
                comf = np.where((thr > A) & ((thr - 1 - A) >= 1.0 - EPS))[0]
                # threshold integer r; line = r-0.5; NO hits if A < line, margin = line - A
                # require line - A >= 1.0 => r - 0.5 - A >= 1.0 => r >= A+1.5 -> integer r >= ceil(A+1.5)
                # We'll evaluate directly on line cusion below instead.
                comf2 = np.where((thr > A) & ((thr - 0.5 - A) >= 1.0 - EPS))[0]
                if len(comf2):
                    j = comf2[0]
                    if np.isfinite(pm["no_ask"][j]):
                        cf["inv_comf_exists"] = True
                        cf["inv_comf_line"] = float(pm["line"][j])
                        cf["inv_comf_ask"] = float(pm["no_ask"][j])
                        cf["inv_comf_margin"] = float(pm["line"][j] - A)
            else:
                idxs = np.where(thr > x.threshold)[0]
                si = idxs[0] if len(idxs) else None
                if si is not None and np.isfinite(pm["no_ask"][si]):
                    cf["safe_exists"] = True
                    cf["safe_ask"] = float(pm["no_ask"][si])
                    cf["safe_line"] = float(pm["line"][si])
                small = np.where(thr <= A)[0]
                if len(small):
                    i = small[-1]
                    if np.isfinite(pm["yes_ask"][i]):
                        cf["inv_nearest_exists"] = True
                        cf["inv_nearest_line"] = float(pm["line"][i])
                        cf["inv_nearest_ask"] = float(pm["yes_ask"][i])
                        cf["inv_nearest_margin"] = float(A - pm["line"][i])
                comf = np.where((thr <= A) & ((A - (thr - 0.5)) >= 1.0 - EPS))[0]
                if len(comf):
                    j = comf[-1]
                    if np.isfinite(pm["yes_ask"][j]):
                        cf["inv_comf_exists"] = True
                        cf["inv_comf_line"] = float(pm["line"][j])
                        cf["inv_comf_ask"] = float(pm["yes_ask"][j])
                        cf["inv_comf_margin"] = float(A - pm["line"][j])
        cf_rows.append(cf)
        if x.hit:
            if cf["safe_exists"]:
                n_safe_exists += 1
                # safe same-side rung must hit when original wins
                if x.side == "yes":
                    ok_hit = x.actual > cf["safe_line"]
                else:
                    ok_hit = x.actual < cf["safe_line"]
                n_safe_hit += int(bool(ok_hit))
            if cf["safe_exists"] and x.ask is not None and np.isfinite(x.ask):
                safe_ask_deltas.append(cf["safe_ask"] - float(x.ask))
        if x.hit:
            safe_rows += 0
            inv_rows += 1
            if cf["inv_nearest_exists"]:
                n_inv_nearest_exists += 1
            if cf["inv_comf_exists"]:
                n_inv_comf_exists += 1
                inv_margins.append(cf["inv_comf_margin"])
                if x.side == "yes":
                    inv_ok = x.actual < cf["inv_comf_line"]
                else:
                    inv_ok = x.actual > cf["inv_comf_line"]
                n_inv_comf_hit += int(bool(inv_ok))
                if x.ask is not None and np.isfinite(x.ask):
                    inv_ask_deltas.append(cf["inv_comf_ask"] - float(x.ask))
                if len(inv_examples) < 8 and (abs(float(x.margin) - 0.5) <= EPS):
                    inv_examples.append({
                        "ticker": x.ticker, "side": x.side, "line": float(x.line),
                        "actual": float(x.actual), "ask": float(x.ask),
                        "safe_same_line": cf["safe_line"], "safe_same_ask": cf["safe_ask"],
                        "inv_nearest_line": cf["inv_nearest_line"],
                        "inv_nearest_ask": cf["inv_nearest_ask"],
                        "inv_comf_line": cf["inv_comf_line"],
                        "inv_comf_ask": cf["inv_comf_ask"],
                        "inv_comf_margin": cf["inv_comf_margin"],
                    })
    cf_df = pd.DataFrame(cf_rows)
    L2 = pd.concat([L.reset_index(drop=True), cf_df], axis=1)

    # razor-win counterfactual summary
    wz = L2[L2.hit]
    rz = L2[L2.hit & (L2.margin <= 0.5 + EPS)]
    rz_inv_comf_n = int(rz["inv_comf_exists"].sum())
    rz_inv_comf_hit = 0
    if rz_inv_comf_n:
        ok = np.where(rz.loc[rz.inv_comf_exists, "side"] == "yes",
                      rz.loc[rz.inv_comf_exists, "actual"] < rz.loc[rz.inv_comf_exists, "inv_comf_line"],
                      rz.loc[rz.inv_comf_exists, "actual"] > rz.loc[rz.inv_comf_exists, "inv_comf_line"])
        rz_inv_comf_hit = int(np.sum(ok))
    rz_safe_exists = int(rz["safe_exists"].sum())

    # price calibration buckets (real Kalshi asks)
    bucket_rows = []
    for b in ["lt50", "50_70", "70_85", "85_93", "93_100"]:
        ss = L2[L2["ask"].apply(lambda a: ask_bucket(a) == b)]
        if len(ss) == 0:
            continue
        st = f3_stats(ss)
        bucket_rows.append({"bucket": b, **st})

    def slice_table(key_col, min_n=200):
        out = []
        for k, sub in L2.groupby(key_col, dropna=False):
            st = f3_stats(sub)
            if st["n"] < min_n:
                continue
            st2 = dict(st)
            st2["slice"] = str(k)
            st2["safe_exists_share_of_wins_pct"] = pct(
                sub.loc[sub.hit, "safe_exists"].sum(), sub.hit.sum())
            st2["inv_comf_exists_share_of_wins_pct"] = pct(
                sub.loc[sub.hit, "inv_comf_exists"].sum(), sub.hit.sum())
            out.append(st2)
        out.sort(key=lambda x: -(x.get("razor_win_share_of_wins_pct") or 0))
        return out

    top_market = slice_table("market", 200)
    top_side = slice_table("side", 200)
    top_series = slice_table("series", 200)

    # blind spot table by market x side
    L2["ms"] = L2["market"].astype(str) + "/" + L2["side"].astype(str)
    top_ms = slice_table("ms", 200)

    out = {
        "coverage": {
            "source": "research/freebuff_runs/fbq795_work/f3_panel.parquet",
            "dates": int(L["date"].nunique()),
            "date_min": L["date"].min(),
            "date_max": L["date"].max(),
            "tickers": int(m["ticker"].nunique()),
            "side_legs": int(len(L)),
            "box_actual_join_missing": n_no_actual,
            "actual_vs_y_agreement": round(agree, 6),
            "gate_15_dates_23k_legs_pass": bool(L["date"].nunique() >= 15 and len(L) >= 23000),
            "ladder_source": "quote_time_log latest pregame snapshot (ET slate date), 4 NBA prop series",
            "et_conversion": "timezone('America/New_York', game_start_utc)",
        },
        "overall": f3_stats(L2),
        "by_market": top_market,
        "by_side": top_side,
        "by_market_side": top_ms,
        "ask_buckets": bucket_rows,
        "counterfactual": {
            "wins_total": int(len(wz)),
            "wins_with_safe_same_rung": n_safe_exists,
            "wins_with_safe_same_rung_share_pct": pct(n_safe_exists, len(wz)),
            "wins_safe_same_would_hit": n_safe_hit,
            "wins_safe_same_would_hit_share_pct": pct(n_safe_hit, n_safe_exists),
            "wins_with_inverse_nearest": n_inv_nearest_exists,
            "wins_with_inverse_nearest_share_pct": pct(n_inv_nearest_exists, len(wz)),
            "wins_with_inverse_comfortable": n_inv_comf_exists,
            "wins_with_inverse_comfortable_share_pct": pct(n_inv_comf_exists, len(wz)),
            "wins_inverse_comfortable_would_hit": n_inv_comf_hit,
            "wins_inverse_comfortable_would_hit_share_pct": pct(n_inv_comf_hit, n_inv_comf_exists),
            "safe_same_ask_delta_median": (round(float(np.median(safe_ask_deltas)), 4)
                                           if safe_ask_deltas else None),
            "inverse_comf_ask_delta_median": (round(float(np.median(inv_ask_deltas)), 4)
                                              if inv_ask_deltas else None),
            "inverse_comf_margin_median": (round(float(np.median(inv_margins)), 3)
                                           if inv_margins else None),
            "razor_wins": int(len(rz)),
            "razor_wins_with_safe_same_rung": rz_safe_exists,
            "razor_wins_safe_same_share_pct": pct(rz_safe_exists, len(rz)),
            "razor_wins_with_inverse_comfortable": rz_inv_comf_n,
            "razor_wins_inverse_comfortable_share_pct": pct(rz_inv_comf_n, len(rz)),
            "razor_wins_inverse_comfortable_would_hit": rz_inv_comf_hit,
            "razor_wins_inverse_comfortable_hit_share_pct": pct(rz_inv_comf_hit, rz_inv_comf_n),
            "examples_razor": inv_examples,
        },
    }
    log("F3 done", len(L), "side legs", L["date"].nunique(), "dates", f"{time.time()-t:.1f}s")
    return out


# ---------------------------------------------------------------------------
# 3. Historical backtests: fs_parlay_legs.parquet (player props with actuals)
# ---------------------------------------------------------------------------
def analyze_historical():
    t = time.time()
    parquet = str(ROOT / "research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet")
    con = duckdb.connect()
    con.execute("SET memory_limit='400MB'; SET threads=1;")
    sports = [r[0] for r in con.execute(
        f"SELECT DISTINCT sport FROM read_parquet('{parquet}') ORDER BY 1").fetchall()]
    sport_results = {}
    all_market_blind = []
    for sport in sports:
        q = f"""
        SELECT date, gid, entity, market, side, line, alt_dist, ask, price_source, hit, actual
        FROM read_parquet('{parquet}')
        WHERE sport = '{sport}' AND actual IS NOT NULL AND hit IN (0,1) AND line IS NOT NULL
        """
        df = con.execute(q).df()
        if len(df) == 0:
            continue
        n_rows = len(df)
        alt_nz = int(pd.to_numeric(df["alt_dist"], errors="coerce").ne(0).sum())
        side_yes = df["side"].astype(str).str.upper().eq("YES").to_numpy()
        line = pd.to_numeric(df["line"], errors="coerce").to_numpy(np.float32)
        actual = pd.to_numeric(df["actual"], errors="coerce").to_numpy(np.float32)
        hit = pd.to_numeric(df["hit"], errors="coerce").fillna(0).astype(np.int8).to_numpy()
        ask = pd.to_numeric(df["ask"], errors="coerce").to_numpy(np.float32)
        market_codes, market_levels = pd.factorize(df["market"].astype(str))
        ps_codes, ps_levels = pd.factorize(df["price_source"].astype(str))
        # group key = date|gid|entity|market
        dc, _ = pd.factorize(df["date"].astype(str))
        gid_c, _ = pd.factorize(df["gid"].astype(str))
        ec, _ = pd.factorize(df["entity"].astype(str))
        key = (((dc.astype(np.int64) * (int(gid_c.max()) + 1) + gid_c.astype(np.int64))
                * (int(ec.max()) + 1) + ec.astype(np.int64))
               * (int(market_codes.max()) + 1) + market_codes.astype(np.int64))
        g_uniques, g = np.unique(key, return_inverse=True)
        del df, key, dc, gid_c, ec
        gc.collect()

        margin = np.where(side_yes, actual - line, line - actual).astype(np.float32)
        hit_b = hit.astype(bool)
        # sanity check
        agree = float((hit_b == (margin > 0)).mean())
        win = hit_b
        lose = ~hit_b
        razor_win = win & (margin <= 0.5 + EPS)
        thin_win = win & (margin <= 1.5 + EPS)
        near_miss = lose & (margin >= -0.5 - EPS)

        # ladder: unique (g,line) with yes/no presence
        lad_df = pd.DataFrame({"g": g, "line": line, "sy": side_yes})
        lad = lad_df.groupby(["g", "line"], as_index=False).agg(
            has_yes=("sy", "max"),
            has_no=("sy", lambda x: (~x).any()),
        )
        del lad_df
        lad = lad.sort_values(["g", "line"]).reset_index(drop=True)
        lad["prev_line"] = lad.groupby("g")["line"].shift(1)
        lad["next_line"] = lad.groupby("g")["line"].shift(-1)
        # same-side safer neighbor maps keyed by (g,line)
        yes_lines = lad[lad["has_yes"]].copy()
        yes_lines["prev_yes"] = yes_lines.groupby("g")["line"].shift(1)
        no_lines = lad[lad["has_no"]].copy()
        no_lines["next_no"] = no_lines.groupby("g")["line"].shift(-1)
        safe_map = pd.merge(
            yes_lines[["g", "line", "prev_yes"]],
            no_lines[["g", "line", "next_no"]],
            on=["g", "line"], how="outer",
        )
        legs_safe = pd.DataFrame({"g": g, "line": line, "side_yes": side_yes})
        legs_safe = legs_safe.merge(safe_map, on=["g", "line"], how="left")
        safe_same = np.where(
            side_yes,
            np.isfinite(legs_safe["prev_yes"].to_numpy(dtype=float)),
            np.isfinite(legs_safe["next_no"].to_numpy(dtype=float)),
        )
        safe_same_line = np.where(
            side_yes,
            legs_safe["prev_yes"].to_numpy(dtype=float),
            legs_safe["next_no"].to_numpy(dtype=float),
        )
        # verify safe rung would hit for wins
        with np.errstate(invalid="ignore"):
            if side_yes.any():
                pass
        safe_hit_ok = np.where(
            side_yes,
            (actual > safe_same_line) & safe_same,
            (actual < safe_same_line) & safe_same,
        )
        del legs_safe, safe_map, yes_lines, no_lines
        gc.collect()

        # inverse rungs for winning legs via group loop over ladder lines
        inv_nearest_exists = np.zeros(n_rows, dtype=bool)
        inv_comf_exists = np.zeros(n_rows, dtype=bool)
        inv_nearest_margin = np.full(n_rows, np.nan, dtype=np.float32)
        inv_comf_margin = np.full(n_rows, np.nan, dtype=np.float32)
        win_idx = np.where(win)[0]
        if len(win_idx):
            order = np.argsort(g[win_idx], kind="stable")
            w_idx = win_idx[order]
            wg = g[w_idx]
            # ladder sorted by g,line already
            l_g = lad["g"].to_numpy()
            l_line = lad["line"].to_numpy(dtype=np.float32)
            l_hy = lad["has_yes"].to_numpy(bool)
            l_hn = lad["has_no"].to_numpy(bool)
            # group boundaries in ladder
            g_starts = np.searchsorted(l_g, np.arange(g.max() + 1), side="left")
            g_ends = np.searchsorted(l_g, np.arange(g.max() + 1), side="right")
            # iterate groups in win_idx
            u, first, counts = np.unique(wg, return_index=True, return_counts=True)
            for gi, st, cnt in zip(u, first, counts):
                sl = slice(st, st + cnt)
                rows = w_idx[sl]
                ls = l_line[g_starts[gi]:g_ends[gi]]
                hys = l_hy[g_starts[gi]:g_ends[gi]]
                hns = l_hn[g_starts[gi]:g_ends[gi]]
                if len(ls) == 0:
                    continue
                A = actual[rows]
                sy = side_yes[rows]
                # YES winners: inverse = NO at first line > A
                ysel = sy
                if ysel.any():
                    a = A[ysel]
                    idx = np.searchsorted(ls, a, side="right")
                    ok = idx < len(ls)
                    if ok.any():
                        valid_i = np.where(ok)[0]
                        idxv = idx[ok]
                        ok2 = hns[npv_clip(idxv, len(ls))]
                        ridx = rows[ysel][valid_i[ok2]]
                        inv_nearest_exists[ridx] = True
                        inv_nearest_margin[ridx] = ls[idxv[ok2]] - a[valid_i[ok2]]
                    # comfortable: line - A >= 1.0
                    idx2 = np.searchsorted(ls, a + 1.0, side="left")
                    ok = idx2 < len(ls)
                    if ok.any():
                        valid_i = np.where(ok)[0]
                        idxv = idx2[ok]
                        ok2 = hns[idxv]
                        ridx = rows[ysel][valid_i[ok2]]
                        inv_comf_exists[ridx] = True
                        inv_comf_margin[ridx] = ls[idxv[ok2]] - a[valid_i[ok2]]
                nsel = ~sy
                if nsel.any():
                    a = A[nsel]
                    idx = np.searchsorted(ls, a, side="left") - 1
                    ok = idx >= 0
                    if ok.any():
                        valid_i = np.where(ok)[0]
                        idxv = idx[ok]
                        ok2 = hys[idxv]
                        ridx = rows[nsel][valid_i[ok2]]
                        inv_nearest_exists[ridx] = True
                        inv_nearest_margin[ridx] = a[valid_i[ok2]] - ls[idxv[ok2]]
                    idx2 = np.searchsorted(ls, a - 1.0, side="right") - 1
                    ok = idx2 >= 0
                    if ok.any():
                        valid_i = np.where(ok)[0]
                        idxv = idx2[ok]
                        ok2 = hys[idxv]
                        ridx = rows[nsel][valid_i[ok2]]
                        inv_comf_exists[ridx] = True
                        inv_comf_margin[ridx] = a[valid_i[ok2]] - ls[idxv[ok2]]

        # summaries
        def summarize(mask):
            return {
                "n": int(mask.sum()),
                "wins": int((mask & win).sum()),
                "losses": int((mask & lose).sum()),
                "hit_rate_pct": pct((mask & win).sum(), mask.sum()),
                "razor_wins": int((mask & razor_win).sum()),
                "razor_win_share_of_wins_pct": pct((mask & razor_win).sum(), (mask & win).sum()),
                "thin_wins": int((mask & thin_win).sum()),
                "thin_win_share_of_wins_pct": pct((mask & thin_win).sum(), (mask & win).sum()),
                "near_miss_losses": int((mask & near_miss).sum()),
                "near_miss_share_of_losses_pct": pct((mask & near_miss).sum(), (mask & lose).sum()),
            }

        overall_mask = np.ones(n_rows, dtype=bool)
        res_sport = {
            "rows": n_rows,
            "alt_dist_nonzero_legs": alt_nz,
            "alt_dist_nonzero_share_pct": pct(alt_nz, n_rows),
            "ladder_note": ("dense alt ladder available (alt_dist 1-7 both sides)" if sport == "NBA"
                            else "sparse/truncated alt ladder; inverse-rung availability understates true availability"),
            "hit_vs_margin_agreement": round(agree, 6),
            "date_min": None,
            "date_max": None,
            "markets": [str(x) for x in market_levels],
            "price_sources": [str(x) for x in ps_levels],
            "overall": summarize(overall_mask),
            "by_market": [],
            "by_side": [],
            "by_market_side": [],
            "ask_buckets_non_synthetic": [],
            "price_source_split": [],
            "counterfactual": {},
            "safe_same_share_of_wins_pct": pct(
                int((win & safe_same).sum()), int(win.sum())),
            "safe_same_would_hit_share_pct": pct(
                int((win & safe_same & safe_hit_ok).sum()), int((win & safe_same).sum())),
            "wins_with_inv_nearest": int((win & inv_nearest_exists).sum()),
            "wins_with_inv_nearest_share_pct": pct(
                int((win & inv_nearest_exists).sum()), int(win.sum())),
            "wins_with_inv_comf": int((win & inv_comf_exists).sum()),
            "wins_with_inv_comf_share_pct": pct(
                int((win & inv_comf_exists).sum()), int(win.sum())),
            "near_miss_safe_same_share_pct": pct(
                int((near_miss & safe_same).sum()), int(near_miss.sum())),
        }
        # by market
        for mi, mlabel in enumerate(market_levels):
            mk = market_codes == mi
            if mk.sum() < 50:
                continue
            st = summarize(mk)
            if st["wins"] == 0:
                continue
            st["market"] = str(mlabel)
            st["safe_same_share_of_wins_pct"] = pct(
                int((mk & win & safe_same).sum()), int((mk & win).sum()))
            st["inv_comf_share_of_wins_pct"] = pct(
                int((mk & win & inv_comf_exists).sum()), int((mk & win).sum()))
            res_sport["by_market"].append(st)
        res_sport["by_market"].sort(
            key=lambda x: -(x.get("razor_win_share_of_wins_pct") or 0))
        # by side
        for sv, lab in [(True, "YES"), (False, "NO")]:
            mk = side_yes == sv
            st = summarize(mk)
            st["side"] = lab
            res_sport["by_side"].append(st)
        # market x side
        for mi, mlabel in enumerate(market_levels):
            for sv, lab in [(True, "YES"), (False, "NO")]:
                mk = (market_codes == mi) & (side_yes == sv)
                if mk.sum() < 100:
                    continue
                st = summarize(mk)
                if st["wins"] < 50:
                    continue
                st["market_side"] = f"{mlabel}/{lab}"
                st["safe_same_share_of_wins_pct"] = pct(
                    int((mk & win & safe_same).sum()), int((mk & win).sum()))
                st["inv_comf_share_of_wins_pct"] = pct(
                    int((mk & win & inv_comf_exists).sum()), int((mk & win).sum()))
                res_sport["by_market_side"].append(st)
        res_sport["by_market_side"].sort(
            key=lambda x: -(x.get("razor_win_share_of_wins_pct") or 0))

        # price calibration: real-vig subsets separately (never translated_main_fair)
        ps_names = [str(x) for x in ps_levels]
        for psi, pname in enumerate(ps_names):
            mk = ps_codes == psi
            st = summarize(mk)
            st["price_source"] = pname
            ok_ask = mk & np.isfinite(ask) & (ask > 0) & (ask < 1)
            st["mean_ask"] = (round(float(ask[ok_ask].mean()), 4)
                              if ok_ask.any() else None)
            st["hit_minus_ask_pp"] = (round(100 * (win[ok_ask].mean() - ask[ok_ask].mean()), 2)
                                      if ok_ask.any() else None)
            st["banned_synthetic_for_pricing"] = bool(pname == "translated_main_fair")
            res_sport["price_source_split"].append(st)

        # ask buckets for real-vig only (exclude translated_main_fair)
        real_mk = ps_codes != ps_names.index("translated_main_fair") if "translated_main_fair" in ps_names else np.ones(n_rows, bool)
        for b in ["lt50", "50_70", "70_85", "85_93", "93_100"]:
            if b == "lt50":
                bm = np.isfinite(ask) & (ask < 0.5)
            elif b == "50_70":
                bm = (ask >= 0.5) & (ask < 0.7)
            elif b == "70_85":
                bm = (ask >= 0.7) & (ask < 0.85)
            elif b == "85_93":
                bm = (ask >= 0.85) & (ask < 0.93)
            else:
                bm = (ask >= 0.93) & (ask <= 1.0)
            mk = real_mk & bm
            if mk.sum() == 0:
                continue
            st = summarize(mk)
            st["ask_bucket"] = b
            st["mean_ask"] = round(float(ask[mk].mean()), 4)
            st["hit_minus_ask_pp"] = round(100 * (win[mk].mean() - ask[mk].mean()), 2)
            res_sport["ask_buckets_non_synthetic"].append(st)

        # real-vig subset by market x side (consensus_main for NBA; book_contract for NFL/NHL)
        rv_rows = []
        for mi, mlabel in enumerate(market_levels):
            for sv, lab in [(True, "YES"), (False, "NO")]:
                mk = real_mk & (market_codes == mi) & (side_yes == sv)
                if mk.sum() < 100:
                    continue
                st = summarize(mk)
                if st["wins"] < 50:
                    continue
                ok_ask = mk & np.isfinite(ask) & (ask > 0) & (ask < 1)
                st["market_side"] = f"{mlabel}/{lab}"
                st["mean_ask"] = (round(float(ask[ok_ask].mean()), 4)
                                  if ok_ask.any() else None)
                st["hit_minus_ask_pp"] = (round(100 * (win[ok_ask].mean() - ask[ok_ask].mean()), 2)
                                          if ok_ask.any() else None)
                st["safe_same_share_of_wins_pct"] = pct(
                    int((mk & win & safe_same).sum()), int((mk & win).sum()))
                st["inv_comf_share_of_wins_pct"] = pct(
                    int((mk & win & inv_comf_exists).sum()), int((mk & win).sum()))
                rv_rows.append(st)
        rv_rows.sort(key=lambda x: -(x.get("razor_win_share_of_wins_pct") or 0))
        res_sport["non_synthetic_by_market_side"] = rv_rows
        res_sport["counterfactual"] = {
            "safe_same_share_of_wins_pct": res_sport["safe_same_share_of_wins_pct"],
            "safe_same_would_hit_share_pct": res_sport["safe_same_would_hit_share_pct"],
            "wins_with_inv_nearest_share_pct": res_sport["wins_with_inv_nearest_share_pct"],
            "wins_with_inv_comf_share_pct": res_sport["wins_with_inv_comf_share_pct"],
            "inv_comf_margin_median": (round(float(np.nanmedian(inv_comf_margin[win])), 3)
                                       if np.isfinite(inv_comf_margin[win]).any() else None),
            "near_miss_safe_same_share_pct": res_sport["near_miss_safe_same_share_pct"],
        }
        # dates from original not kept: recompute quickly is skipped; use min/max via query
        date_rng = con.execute(f"""
            SELECT MIN(date), MAX(date), COUNT(DISTINCT date), COUNT(DISTINCT season)
            FROM read_parquet('{parquet}') WHERE sport='{sport}'
              AND actual IS NOT NULL AND hit IN (0,1) AND line IS NOT NULL
        """).fetchone()
        res_sport["date_min"] = str(date_rng[0])
        res_sport["date_max"] = str(date_rng[1])
        res_sport["dates"] = int(date_rng[2])
        res_sport["seasons"] = int(date_rng[3])
        sport_results[sport] = res_sport
        log("historical", sport, "rows", n_rows, "done", f"{time.time()-t:.1f}s")
        gc.collect()

    con.close()
    # global real-vig-only aggregate across sports (clearly separated)
    return {
        "source": "research/runpod_gpu/batch16_build/data/fs_parlay_legs.parquet",
        "scope": "player-prop markets with non-null actual (spread/total/moneyline historical rows have null actual and are excluded)",
        "guardrail": "translated_main_fair (fair==ask, zero-vig) rows are kept only for descriptive outcome/ladder availability; all priced/calibration stats are separated by price_source; no ROI/EDGE claims.",
        "sports": sport_results,
    }


def npv_clip(idxv, n):
    return np.clip(idxv, 0, max(n - 1, 0))


def main():
    res = {
        "study": "EE2 Barely-Hit ('Lucky Win') & Inverse-Line Autopsy",
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "as_of": AS_OF,
        "definitions": DEFINITIONS,
        "guardrails": {
            "read_only": True,
            "sqlite_opened": False,
            "roi_or_edge_claims": False,
            "maker_roi_claims": False,
            "translated_main_fair_used_for_pricing": False,
            "f3_et_slate_dates": True,
            "f3_multi_date_coverage": True,
        },
    }
    lad, prefix_map = build_f3_ladder()
    res["real_tickets"], rt_df = analyze_real_tickets(prefix_map)
    res["f3_dec2026"] = analyze_f3(lad, prefix_map)
    res["historical_backtest"] = analyze_historical()

    out_json = OUT / "ee2_barely_hit_autopsy.json"
    with open(out_json, "w", encoding="utf-8") as fh:
        json.dump(to_native(res), fh, indent=2)
    log("wrote", out_json, "bytes", out_json.stat().st_size)


if __name__ == "__main__":
    main()
