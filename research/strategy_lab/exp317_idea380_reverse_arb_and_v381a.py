#!/usr/bin/env python3
"""
Exp 317 — IDEA-380 + V-380a + V-381a:
  1) FanDuel vs Kalshi reverse-arbitrage NO fade & YES veto (exact Exp 313 causal dataset)
  2) DraftKings / BetMGM inventory & NBA/NHL game-line reverse-divergence check (V-380a)
  3) Exp 309 2-wave same-night maker rollover paired with Exp 312 H3 (>=90m, delta_spread <= 0c) (V-381a)
PAPER ONLY. Strict read-only.
"""
import bisect
import glob
import hashlib
import json
import math
import os
import random
import re
import sqlite3
from collections import defaultdict
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
SQ_DB = ROOT / "research/line_movement/shadow_logger/shadow_quotes.db"
RESULTS_PATH = ROOT / "research/forward_tracker/results.jsonl"
SPEC_PATH = ROOT / "research/strategy_lab/exp317_spec.md"
OUT_JSON = ROOT / "research/strategy_lab/exp317_idea380_reverse_arb_and_v381a.json"
OUT_MD = ROOT / "research/strategy_lab/exp317_idea380_reverse_arb_and_v381a.md"

IS_MAX_NIGHT = "2026-12-13"
OOS_MIN_NIGHT = "2026-12-14"
MAX_STALE_SEC = 600
N_BOOT = 2000
SEED = 20261223
PT = ZoneInfo("America/Los_Angeles")


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def fee_taker_exact(p):
    return 0.07 * p * (1.0 - p)


def fee_taker_ceil(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def fee_maker_exact(p):
    return 0.0175 * p * (1.0 - p)


def fee_maker_ceil(p):
    return math.ceil(0.0175 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def roi_val(y, p, fee):
    c = p + fee
    return (y - c) / c if c > 0 else 0.0


def american_to_prob(odds):
    if odds is None or odds == 0:
        return None
    if odds > 0:
        return 100.0 / (odds + 100.0)
    return (-odds) / (-odds + 100.0)


def norm_alpha(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def find_latest_causal(ts_list, val_list, target_ts, max_stale=MAX_STALE_SEC):
    idx = bisect.bisect_right(ts_list, target_ts) - 1
    if idx < 0:
        return None, None
    bts = ts_list[idx]
    if target_ts - bts > max_stale:
        return None, None
    return bts, val_list[idx]


def cluster_boot_mean(rows, val_fn, cluster_key, n_boot=N_BOOT, seed=SEED):
    if not rows:
        return {"n": 0, "n_clusters": 0, "mean": None, "ci95": [None, None], "p_two": None}
    by_c = defaultdict(list)
    for r in rows:
        by_c[r[cluster_key]].append(val_fn(r))
    keys = sorted(by_c.keys())
    c_sums = [sum(by_c[k]) for k in keys]
    c_cnts = [len(by_c[k]) for k in keys]
    tot_n = sum(c_cnts)
    obs = sum(c_sums) / tot_n
    nc = len(keys)
    if nc < 2:
        return {"n": tot_n, "n_clusters": nc, "mean": round(obs, 6), "ci95": [None, None], "p_two": None}
    rng = random.Random(seed)
    boots = []
    ge0 = le0 = 0
    for _ in range(n_boot):
        s = c = 0.0
        for _ in range(nc):
            idx = rng.randrange(nc)
            s += c_sums[idx]
            c += c_cnts[idx]
        m = s / c
        boots.append(m)
        if m >= 0.0:
            ge0 += 1
        if m <= 0.0:
            le0 += 1
    boots.sort()
    return {
        "n": tot_n,
        "n_clusters": nc,
        "mean": round(obs, 6),
        "ci95": [round(float(boots[int(0.025 * n_boot)]), 6), round(float(boots[int(0.975 * n_boot)]), 6)],
        "p_two": round(min(1.0, 2.0 * min(ge0, le0) / n_boot), 5),
    }


def cluster_boot_diff(rows_a, rows_b, val_fn, cluster_key, n_boot=N_BOOT, seed=SEED):
    if not rows_a or not rows_b:
        return {"n_a": len(rows_a), "n_b": len(rows_b), "n_clusters": 0, "mean_a": None, "mean_b": None, "diff": None, "ci95": [None, None], "p_two": None}
    ca_map = defaultdict(list)
    cb_map = defaultdict(list)
    for r in rows_a:
        ca_map[r[cluster_key]].append(val_fn(r))
    for r in rows_b:
        cb_map[r[cluster_key]].append(val_fn(r))
    keys = sorted(set(ca_map.keys()) | set(cb_map.keys()))
    as_l = [sum(ca_map[k]) for k in keys]
    ac_l = [len(ca_map[k]) for k in keys]
    bs_l = [sum(cb_map[k]) for k in keys]
    bc_l = [len(cb_map[k]) for k in keys]
    ma = sum(as_l) / sum(ac_l)
    mb = sum(bs_l) / sum(bc_l)
    obs = ma - mb
    nc = len(keys)
    if nc < 2:
        return {"n_a": len(rows_a), "n_b": len(rows_b), "n_clusters": nc, "mean_a": round(ma, 6), "mean_b": round(mb, 6), "diff": round(obs, 6), "ci95": [None, None], "p_two": None}
    rng = random.Random(seed)
    boots = []
    ge0 = le0 = 0
    for _ in range(n_boot):
        sa = ca = sb = cb = 0.0
        for _ in range(nc):
            idx = rng.randrange(nc)
            sa += as_l[idx]; ca += ac_l[idx]
            sb += bs_l[idx]; cb += bc_l[idx]
        if ca == 0 or cb == 0:
            continue
        d = (sa / ca) - (sb / cb)
        boots.append(d)
        if d >= 0.0:
            ge0 += 1
        if d <= 0.0:
            le0 += 1
    boots.sort()
    nb = len(boots)
    return {
        "n_a": len(rows_a),
        "n_b": len(rows_b),
        "n_clusters": nc,
        "mean_a": round(ma, 6),
        "mean_b": round(mb, 6),
        "diff": round(obs, 6),
        "ci95": [round(float(boots[int(0.025 * nb)]), 6), round(float(boots[int(0.975 * nb)]), 6)],
        "p_two": round(min(1.0, 2.0 * min(ge0, le0) / nb), 5),
    }


def bh_adjust(pvals):
    valid = [(i, p) for i, p in enumerate(pvals) if p is not None]
    out = [None] * len(pvals)
    if not valid:
        return out
    m = len(valid)
    valid.sort(key=lambda x: x[1])
    running = 1.0
    for r in range(m - 1, -1, -1):
        idx, p = valid[r]
        running = min(running, p * m / (r + 1))
        out[idx] = round(min(1.0, running), 5)
    return out


def holm_adjust(pvals):
    valid = [(i, p) for i, p in enumerate(pvals) if p is not None]
    out = [None] * len(pvals)
    if not valid:
        return out
    m = len(valid)
    valid.sort(key=lambda x: x[1])
    running = 0.0
    for r0, (idx, p) in enumerate(valid):
        running = max(running, min(1.0, p * (m - r0)))
        out[idx] = round(running, 5)
    return out


def load_settlements():
    voids = set()
    vp = ROOT / "research/bugs/settle_status_cache.jsonl"
    if vp.exists():
        with open(vp) as f:
            for line in f:
                if not line.strip():
                    continue
                d = json.loads(line)
                if d.get("result") == "scalar" or d.get("status") == "void_scalar":
                    if d.get("ticker"):
                        voids.add(d["ticker"])
    settled = {}
    settled_ts = {}
    n_scalar = 0
    with open(RESULTS_PATH) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get("ticker")
            if not t:
                continue
            res = str(r.get("kalshi_result") or r.get("result") or "").lower()
            if res == "scalar" or r.get("status") == "void_scalar" or t in voids:
                n_scalar += 1
                continue
            if res in ("yes", "no"):
                settled[t] = 1 if res == "yes" else 0
                if r.get("settled"):
                    ts = pd.to_datetime(r["settled"], format="ISO8601", utc=True, errors="coerce")
                    if pd.notna(ts):
                        settled_ts[t] = ts
    return settled, settled_ts, n_scalar


def run_idea380_and_v380a(settled):
    con = sqlite3.connect(f"file:{SQ_DB}?mode=ro", uri=True)
    cur = con.cursor()

    # Book inventory
    book_inv = cur.execute("SELECT book, sport, kind, COUNT(*) FROM book_quotes GROUP BY book, sport, kind ORDER BY 1, 4 DESC").fetchall()

    meta_rows = cur.execute(
        "SELECT tid, ticker, series, sport, kind, event_ticker, tip_utc, tip_ts, night, title, strike "
        "FROM meta_ticker WHERE tip_ts IS NOT NULL"
    ).fetchall()

    settled_meta = {}
    fd_nba_targets = defaultdict(list)
    dk_game_targets = defaultdict(list)  # (sport, tip_utc[:10], mkey) -> list of (tid, title, strike)
    for tid, ticker, series, sport, kind, ev, tip_utc, tip_ts, night, title, strike in meta_rows:
        if ticker not in settled or night in ("2026-11-28", "2026-11-29"):
            continue
        m = {
            "tid": tid, "ticker": ticker, "series": series, "sport": sport, "kind": kind,
            "event_ticker": ev, "game_key": ev.split("-")[1] if "-" in ev else ev,
            "tip_utc": tip_utc or "", "tip_ts": int(tip_ts), "night": night, "title": title or "",
            "strike": strike, "y": settled[ticker],
        }
        settled_meta[tid] = m
        if series in ("KXNBAPTS", "KXNBAREB", "KXNBAAST", "KXNBA3PT") and sport == "nba":
            player_raw = m["title"].split(":")[0].strip()
            try:
                k_val = int(float(strike))
                fd_nba_targets[(m["tip_utc"][:10], series, k_val, norm_alpha(player_raw))].append(tid)
            except Exception:
                pass
        if series in ("KXNBATOTAL", "KXNHLTOTAL", "KXNBASPREAD", "KXNHLSPREAD", "KXNBAGAME", "KXNHLGAME"):
            dk_game_targets[(sport, m["tip_utc"][:10], series)].append(tid)

    # Load Kalshi pre-tip quotes for all relevant tids (FD NBA props + DK game lines)
    rel_tids = sorted({tid for v in fd_nba_targets.values() for tid in v} | {tid for v in dk_game_targets.values() for tid in v})
    late_q = {}      # tid -> (ts, ya, na, yb, nb) latest in [T-2h, T-1m]
    maker_q = {}     # tid -> (ts, ya, na, yb, nb, n_bid1, filled_opt, filled_strict) at closest to T-60m in [T-2h, T-30m]
    q_sql = (
        "SELECT ts, yes_bid, yes_ask, no_bid, no_ask, last_price, volume "
        "FROM kalshi_quotes WHERE tid = ? AND ts >= ? AND ts <= ? "
        "AND yes_bid IS NOT NULL AND yes_ask IS NOT NULL AND yes_bid > 0 AND yes_ask < 1 AND yes_ask >= yes_bid "
        "ORDER BY ts ASC"
    )
    for tid in rel_tids:
        tip = settled_meta[tid]["tip_ts"]
        qs = cur.execute(q_sql, (tid, tip - 7200, tip - 60)).fetchall()
        if not qs:
            continue
        # Latest in [T-2h, T-1m]
        l = qs[-1]
        yb, ya = float(l[1]), float(l[2])
        nb = round(1.0 - ya, 4)
        na = round(1.0 - yb, 4)
        late_q[tid] = (int(l[0]), ya, na, yb, nb)

        # Maker entry: closest to tip - 3600 with lead >= 1800 and spread >= 2c
        best_i = -1
        best_d = 1e18
        for i, q in enumerate(qs):
            lead = tip - int(q[0])
            if 1800 <= lead <= 7200 and (float(q[2]) - float(q[1])) >= 0.0199:
                d = abs(int(q[0]) - (tip - 3600))
                if d < best_d:
                    best_d = d
                    best_i = i
        if best_i >= 0:
            q0 = qs[best_i]
            ts0, yb0, ya0, vol0 = int(q0[0]), float(q0[1]), float(q0[2]), float(q0[6] or 0.0)
            nb0 = round(1.0 - ya0, 4)
            na0 = round(1.0 - yb0, 4)
            n_bid1 = round(nb0 + 0.01, 2)
            if 0.01 <= n_bid1 <= 0.98:
                f_opt = f_st = False
                for sq in qs[best_i + 1:]:
                    s_yb, s_lp, s_vol = float(sq[1]), sq[5], float(sq[6] or 0.0)
                    s_na = round(1.0 - s_yb, 4)
                    if s_na <= n_bid1 + 1e-9:
                        f_opt = f_st = True
                        break
                    if s_lp is not None and (1.0 - float(s_lp)) <= n_bid1 + 1e-9 and s_vol > vol0:
                        f_opt = True
                        if (1.0 - float(s_lp)) < n_bid1 - 1e-9:
                            f_st = True
                maker_q[tid] = (ts0, ya0, na0, yb0, nb0, n_bid1, f_opt, f_st)

    # Stream FanDuel NBA milestone props (exact Exp 313 SQL LIKE + FD_MKEY_RE)
    fd_pat = re.compile(r"^(?:TO_SCORE_(\d+)\+_POINTS|TO_RECORD_(\d+)\+_REBOUNDS|TO_RECORD_(\d+)\+_ASSISTS|(\d+)\+_MADE_THREES)\|", re.I)
    fd_raw = defaultdict(list)
    for ts, start_utc, mkey, side, price in cur.execute(
        "SELECT ts, start_utc, mkey, side, price FROM book_quotes "
        "WHERE book='fanduel' AND sport='nba' AND kind='prop' AND ("
        "mkey LIKE 'TO_SCORE_%+_POINTS|%' OR "
        "mkey LIKE 'TO_RECORD_%+_REBOUNDS|%' OR "
        "mkey LIKE 'TO_RECORD_%+_ASSISTS|%' OR "
        "mkey LIKE '%+_MADE_THREES|%')"
    ):
        if not start_utc or not mkey or not side or price is None:
            continue
        mo = fd_pat.search(mkey)
        if not mo:
            continue
        if mo.group(1):
            series, k_val = "KXNBAPTS", int(mo.group(1))
        elif mo.group(2):
            series, k_val = "KXNBAREB", int(mo.group(2))
        elif mo.group(3):
            series, k_val = "KXNBAAST", int(mo.group(3))
        elif mo.group(4):
            series, k_val = "KXNBA3PT", int(mo.group(4))
        else:
            continue
        key = (start_utc[:10], series, k_val, norm_alpha(side))
        if key in fd_nba_targets:
            p_raw = american_to_prob(float(price))
            if p_raw is not None and 0.001 < p_raw < 0.999:
                fd_raw[key].append((int(ts), p_raw))

    fd_ts = {}
    fd_p = {}
    for key, arr in fd_raw.items():
        arr.sort(key=lambda x: x[0])
        fd_ts[key] = [x[0] for x in arr]
        fd_p[key] = [x[1] for x in arr]
    del fd_raw

    # Stream DraftKings NBA/NHL game lines (totals & ML) for V-380a
    dk_raw = defaultdict(dict)
    for ts, sport, start_utc, home, away, mkey, side, pts, price in cur.execute(
        "SELECT ts, sport, start_utc, home, away, mkey, side, points, price FROM book_quotes "
        "WHERE book='draftkings' AND kind='game' AND mkey IN ('total','ml')"
    ):
        if not start_utc or price is None:
            continue
        if mkey == "total" and pts is not None:
            dk_raw[(sport, start_utc[:10], "total", round(float(pts), 1), int(ts), norm_alpha(home), norm_alpha(away))][side] = float(price)
        elif mkey == "ml":
            dk_raw[(sport, start_utc[:10], "ml", 0.0, int(ts), norm_alpha(home), norm_alpha(away))][side] = float(price)

    # Index DK totals by (sport, date, line) -> list of (ts, home, away, p_over_nv)
    dk_tot_series = defaultdict(list)
    for (sport, dt, mkey, pts, ts, hn, an), sdict in dk_raw.items():
        if mkey == "total" and "over" in sdict and "under" in sdict:
            po = american_to_prob(sdict["over"])
            pu = american_to_prob(sdict["under"])
            if po and pu and (po + pu) > 0:
                dk_tot_series[(sport, dt, pts)].append((ts, hn, an, po / (po + pu)))
    del dk_raw
    con.close()

    # Assemble FanDuel matched rows (late taker + maker entry)
    fd_rows = []
    fd_maker_rows = []
    for key, tids in fd_nba_targets.items():
        if key not in fd_ts:
            continue
        ts_arr, p_arr = fd_ts[key], fd_p[key]
        for tid in tids:
            m = settled_meta[tid]
            if tid in late_q:
                l_ts, ya, na, yb, nb = late_q[tid]
                bts, p_raw = find_latest_causal(ts_arr, p_arr, l_ts)
                if p_raw is not None:
                    fd_rows.append({
                        "tid": tid, "ticker": m["ticker"], "series": m["series"], "sport": m["sport"],
                        "night": m["night"], "game_key": m["game_key"], "y": m["y"], "y_no": 1 - m["y"],
                        "yes_ask": ya, "no_ask": na, "yes_bid": yb, "no_bid": nb, "spread": round(ya - yb, 4),
                        "p_fd_raw": p_raw, "stale_sec": l_ts - bts,
                    })
            if tid in maker_q:
                m_ts, ya0, na0, yb0, nb0, n_bid1, f_opt, f_st = maker_q[tid]
                bts, p_raw = find_latest_causal(ts_arr, p_arr, m_ts)
                if p_raw is not None:
                    fd_maker_rows.append({
                        "tid": tid, "ticker": m["ticker"], "series": m["series"], "sport": m["sport"],
                        "night": m["night"], "game_key": m["game_key"], "y": m["y"], "y_no": 1 - m["y"],
                        "yes_ask": ya0, "no_ask": na0, "n_bid1": n_bid1, "spread": round(ya0 - yb0, 4),
                        "p_fd_raw": p_raw, "filled_opt": f_opt, "filled_strict": f_st,
                    })

    # Fit IS-only 1-param power de-vig alpha (exact Exp 313)
    fd_is = [r for r in fd_rows if r["night"] <= IS_MAX_NIGHT]
    best_alpha = 1.0
    best_ll = 1e9
    for step in range(100, 301):
        a = step / 100.0
        ll = sum(-(r["y"] * math.log(min(0.999, max(0.001, r["p_fd_raw"] ** a))) + (1 - r["y"]) * math.log(1.0 - min(0.999, max(0.001, r["p_fd_raw"] ** a)))) for r in fd_is) / max(1, len(fd_is))
        if ll < best_ll:
            best_ll = ll
            best_alpha = a
    for r in fd_rows:
        r["p_fd_devig"] = r["p_fd_raw"] ** best_alpha
        r["edge_fd_minus_yes"] = r["p_fd_devig"] - r["yes_ask"]
        r["roi_no_taker_ceil"] = roi_val(r["y_no"], r["no_ask"], fee_taker_ceil(r["no_ask"]))
        r["roi_no_taker_exact"] = roi_val(r["y_no"], r["no_ask"], fee_taker_exact(r["no_ask"]))
        r["roi_yes_taker_ceil"] = roi_val(r["y"], r["yes_ask"], fee_taker_ceil(r["yes_ask"]))
        r["roi_yes_taker_exact"] = roi_val(r["y"], r["yes_ask"], fee_taker_exact(r["yes_ask"]))
    for r in fd_maker_rows:
        r["p_fd_devig"] = r["p_fd_raw"] ** best_alpha
        r["edge_fd_minus_yes"] = r["p_fd_devig"] - r["yes_ask"]
        r["roi_no_maker_ceil"] = roi_val(r["y_no"], r["n_bid1"], fee_maker_ceil(r["n_bid1"]))
        r["roi_no_maker_exact"] = roi_val(r["y_no"], r["n_bid1"], fee_maker_exact(r["n_bid1"]))

    # Match DK totals to Kalshi KXNBATOTAL / KXNHLTOTAL
    dk_rows = []
    for (sport, dt, series), tids in dk_game_targets.items():
        if series not in ("KXNBATOTAL", "KXNHLTOTAL"):
            continue
        for tid in tids:
            if tid not in late_q:
                continue
            m = settled_meta[tid]
            mo = re.search(r"Over ([0-9]+.?[0-9]*)", m["title"])
            if not mo:
                continue
            pts = round(float(mo.group(1)), 1)
            cands = dk_tot_series.get((sport, dt, pts))
            if not cands:
                continue
            # Match DK team prefix against Kalshi game_key (e.g. 26DEC08SASMEM)
            gkn = m["game_key"].lower()
            matched_arr = [(ts, p) for (ts, hn, an, p) in cands if (hn[:3] in gkn and an[:3] in gkn) or (hn[:2] in gkn and an[:2] in gkn)]
            if not matched_arr:
                continue
            matched_arr.sort(key=lambda x: x[0])
            l_ts, ya, na, yb, nb = late_q[tid]
            bts, p_nv = find_latest_causal([x[0] for x in matched_arr], [x[1] for x in matched_arr], l_ts)
            if p_nv is None:
                continue
            dk_rows.append({
                "tid": tid, "ticker": m["ticker"], "series": series, "sport": sport,
                "night": m["night"], "game_key": m["game_key"], "y": m["y"], "y_no": 1 - m["y"],
                "yes_ask": ya, "no_ask": na, "spread": round(ya - yb, 4),
                "p_dk_devig": p_nv, "edge_dk_minus_yes": p_nv - ya,
                "roi_no_taker_ceil": roi_val(1 - m["y"], na, fee_taker_ceil(na)),
                "roi_no_taker_exact": roi_val(1 - m["y"], na, fee_taker_exact(na)),
                "roi_yes_taker_ceil": roi_val(m["y"], ya, fee_taker_ceil(ya)),
                "roi_yes_taker_exact": roi_val(m["y"], ya, fee_taker_exact(ya)),
            })

    return book_inv, best_alpha, fd_rows, fd_maker_rows, dk_rows


def run_v381a(settled, settled_ts):
    snaps = sorted(glob.glob(str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")))
    cols = [
        "snapshot_ts_utc", "sport", "series", "event_ticker", "game_id",
        "game_start_utc", "game_date_pt", "ticker", "side", "bid", "ask",
        "ask_valid", "pregame", "minutes_to_tip",
    ]
    dfs = []
    for f in snaps:
        try:
            df = pd.read_parquet(f, columns=cols)
            m = (
                df["sport"].isin(["NBA", "NHL"])
                & df["ticker"].isin(settled)
                & df["ticker"].isin(settled_ts)
                & df["ask_valid"].fillna(False)
                & df["pregame"].fillna(False)
                & df["game_date_pt"].between("2026-12-03", "2026-12-22")
            )
            if m.any():
                dfs.append(df.loc[m])
        except Exception:
            continue
    raw = pd.concat(dfs, ignore_index=True)
    raw["snap_utc"] = pd.to_datetime(raw["snapshot_ts_utc"], format="ISO8601", utc=True, errors="coerce")
    raw["start_utc"] = pd.to_datetime(raw["game_start_utc"], format="ISO8601", utc=True, errors="coerce")
    raw = raw.dropna(subset=["snap_utc", "start_utc", "ask"])
    raw["side"] = raw["side"].astype(str).str.lower()
    raw["spread"] = raw["ask"] - raw["bid"].fillna(0.0)
    raw = raw.sort_values(["ticker", "side", "snap_utc"])

    # Closing pregame quote per (ticker, side) — exact Exp 309 baseline
    close_df = raw.drop_duplicates(subset=["ticker", "side"], keep="last").copy()

    # Early pregame quote (minutes_to_tip >= 90) per (ticker, side): take latest quote with minutes_to_tip >= 90
    early_raw = raw[raw["minutes_to_tip"] >= 90.0]
    early_df = early_raw.drop_duplicates(subset=["ticker", "side"], keep="last")[["ticker", "side", "spread", "ask", "minutes_to_tip"]].rename(
        columns={"spread": "early_spread", "ask": "early_ask", "minutes_to_tip": "early_mtt"}
    )
    qtl = close_df.merge(early_df, on=["ticker", "side"], how="left")
    qtl["delta_spread"] = qtl["spread"] - qtl["early_spread"]
    qtl["h3_pass"] = qtl["early_spread"].notna() & (qtl["delta_spread"] <= 0.0001)
    qtl["y_yes"] = qtl["ticker"].map(settled).astype(np.int8)
    qtl["settled_utc"] = qtl["ticker"].map(settled_ts)
    qtl["hit"] = np.where(qtl["side"] == "yes", qtl["y_yes"], 1 - qtl["y_yes"]).astype(np.int8)
    qtl["gid"] = qtl["game_id"].fillna(qtl["event_ticker"]).astype(str)
    qtl["start_pt"] = qtl["start_utc"].dt.tz_convert(PT)
    qtl["start_hour_pt"] = qtl["start_pt"].dt.hour + qtl["start_pt"].dt.minute / 60.0
    qtl_liq = qtl[qtl["spread"] <= 0.08].copy()

    def build_pairs(sub_df, seed_off=0):
        rng = np.random.default_rng(SEED + seed_off)
        rows = []
        for d, gd in sub_df.groupby("game_date_pt"):
            w1 = gd[gd["start_hour_pt"] <= 16.5]
            w2 = gd[gd["start_hour_pt"] >= 18.75]
            if len(w1) == 0 or len(w2) == 0:
                continue
            w1_set = np.array([t.timestamp() for t in w1["settled_utc"]], dtype=np.float64)
            w2_tip = np.array([t.timestamp() for t in w2["start_utc"]], dtype=np.float64)
            w1_a = w1["ask"].to_numpy(dtype=np.float64)
            w2_a = w2["ask"].to_numpy(dtype=np.float64)
            w1_y = w1["hit"].to_numpy(dtype=np.float64)
            w2_y = w2["hit"].to_numpy(dtype=np.float64)
            w1_g = w1["gid"].to_numpy()
            w2_g = w2["gid"].to_numpy()
            if len(w1) * len(w2) <= 50000:
                mat = (w1_set[:, None] + 300.0 <= w2_tip[None, :]) & (w1_g[:, None] != w2_g[None, :])
                ii, jj = np.where(mat)
                if len(ii) > 500:
                    pick = rng.choice(len(ii), size=500, replace=False)
                    ii, jj = ii[pick], jj[pick]
            else:
                ii = rng.integers(0, len(w1), size=5000)
                jj = rng.integers(0, len(w2), size=5000)
                ok = (w1_set[ii] + 300.0 <= w2_tip[jj]) & (w1_g[ii] != w2_g[jj])
                ii, jj = ii[ok][:500], jj[ok][:500]
            for i, j in zip(ii, jj):
                a1, a2 = w1_a[i], w2_a[j]
                y1, y2 = w1_y[i], w2_y[j]
                c1_me = a1 + fee_maker_exact(a1)
                c2_me = a2 + fee_maker_exact(a2)
                c1_mc = a1 + fee_maker_ceil(a1)
                c2_mc = a2 + fee_maker_ceil(a2)
                rows.append({
                    "night": str(d),
                    "roi_me": (y1 * y2) / (c1_me * c2_me) - 1.0,
                    "roi_mc": (y1 * y2) / (c1_mc * c2_mc) - 1.0,
                    "hit": y1 * y2,
                    "prod_ask": a1 * a2,
                })
        return rows

    res_v381a = {}
    for lab, lo, hi, soff in [("50_92c", 0.50, 0.92, 1), ("80_92c", 0.80, 0.92, 2)]:
        sub_all = qtl_liq[qtl_liq["ask"].between(lo, hi)]
        sub_h3 = sub_all[sub_all["h3_pass"]]
        sub_fail = sub_all[~sub_all["h3_pass"]]
        p_all = build_pairs(sub_all, soff)
        p_h3 = build_pairs(sub_h3, soff + 10)
        res_v381a[lab] = {
            "n_legs_all": int(len(sub_all)),
            "n_legs_h3": int(len(sub_h3)),
            "h3_pass_share": round(len(sub_h3) / max(1, len(sub_all)), 4),
            "leg_roi_me_all": round(float(np.mean([(y - (a + fee_maker_exact(a))) / (a + fee_maker_exact(a)) for a, y in zip(sub_all["ask"], sub_all["hit"])])), 5) if len(sub_all) else None,
            "leg_roi_me_h3": round(float(np.mean([(y - (a + fee_maker_exact(a))) / (a + fee_maker_exact(a)) for a, y in zip(sub_h3["ask"], sub_h3["hit"])])), 5) if len(sub_h3) else None,
            "leg_roi_me_fail": round(float(np.mean([(y - (a + fee_maker_exact(a))) / (a + fee_maker_exact(a)) for a, y in zip(sub_fail["ask"], sub_fail["hit"])])), 5) if len(sub_fail) else None,
            "pairs_all": p_all,
            "pairs_h3": p_h3,
        }
    return res_v381a


def summarize_mean(cid, label, rows, key_c, key_e, ask_k, y_k, ckey="game_key", eligible_n=None):
    nights = sorted({r["night"] for r in rows})
    nd = len(nights)
    gc = cluster_boot_mean(rows, lambda r: r[key_c], ckey)
    dc = cluster_boot_mean(rows, lambda r: r[key_c], "night")
    ge = cluster_boot_mean(rows, lambda r: r[key_e], ckey)
    hit = round(sum(r[y_k] for r in rows) / len(rows), 5) if rows else None
    px = round(sum(r[ask_k] for r in rows) / len(rows), 5) if rows else None
    return {
        "cell_id": cid, "label": label, "n": len(rows),
        "n_eligible": eligible_n,
        "fill_rate": round(len(rows) / eligible_n, 4) if eligible_n else None,
        "n_clusters": gc["n_clusters"], "n_days": nd, "too_short": nd < 14,
        "date_min": nights[0] if nights else None, "date_max": nights[-1] if nights else None,
        "hit_rate": hit, "mean_price": px,
        "roi_primary": gc["mean"], "ci95_primary": gc["ci95"], "p_primary": gc["p_two"],
        "ci95_date": dc["ci95"], "p_date": dc["p_two"], "roi_alt": ge["mean"],
    }


def summarize_diff(cid, label, rows_a, rows_b, key_c, key_e, ckey="game_key"):
    all_r = rows_a + rows_b
    nights = sorted({r["night"] for r in all_r})
    nd = len(nights)
    gc = cluster_boot_diff(rows_a, rows_b, lambda r: r[key_c], ckey)
    dc = cluster_boot_diff(rows_a, rows_b, lambda r: r[key_c], "night")
    ge = cluster_boot_diff(rows_a, rows_b, lambda r: r[key_e], ckey)
    return {
        "cell_id": cid, "label": label, "n_a": len(rows_a), "n_b": len(rows_b),
        "n_clusters": gc["n_clusters"], "n_days": nd, "too_short": nd < 14,
        "date_min": nights[0] if nights else None, "date_max": nights[-1] if nights else None,
        "mean_a": gc.get("mean_a"), "mean_b": gc.get("mean_b"),
        "diff_primary": gc["diff"], "ci95_primary": gc["ci95"], "p_primary": gc["p_two"],
        "ci95_date": dc["ci95"], "p_date": dc["p_two"], "diff_alt": ge["diff"],
    }


def main():
    spec_sha = sha256_file(SPEC_PATH)
    settled, settled_ts, n_scalar = load_settlements()
    book_inv, alpha, fd_rows, fd_maker_rows, dk_rows = run_idea380_and_v380a(settled)
    v381a = run_v381a(settled, settled_ts)

    fd_oos = [r for r in fd_rows if r["night"] >= OOS_MIN_NIGHT]
    fd_is = [r for r in fd_rows if r["night"] <= IS_MAX_NIGHT]
    fdm_oos = [r for r in fd_maker_rows if r["night"] >= OOS_MIN_NIGHT]
    dk_oos = [r for r in dk_rows if r["night"] >= OOS_MIN_NIGHT]

    pts_oos = [r for r in fd_oos if r["series"] == "KXNBAPTS"]
    pts_m_oos = [r for r in fdm_oos if r["series"] == "KXNBAPTS"]

    e_r05 = [r for r in fdm_oos if r["edge_fd_minus_yes"] >= 0.03]
    f_r05 = [r for r in e_r05 if r["filled_opt"]]
    e_r06 = [r for r in pts_m_oos if r["edge_fd_minus_yes"] >= 0.03]
    f_r06 = [r for r in e_r06 if r["filled_opt"]]

    cells = [
        summarize_mean("R01", "IDEA-380 FD all NBA props edge>=+3c NO Taker", [r for r in fd_oos if r["edge_fd_minus_yes"] >= 0.03], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean("R02", "IDEA-380 FD all NBA props edge>=+5c NO Taker", [r for r in fd_oos if r["edge_fd_minus_yes"] >= 0.05], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean("R03", "IDEA-380 FD KXNBAPTS edge>=+3c NO Taker", [r for r in pts_oos if r["edge_fd_minus_yes"] >= 0.03], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean("R04", "IDEA-380 FD KXNBAPTS edge>=+5c NO Taker", [r for r in pts_oos if r["edge_fd_minus_yes"] >= 0.05], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_mean("R05", "IDEA-380 FD all NBA props edge>=+3c NO Maker bid+1c", f_r05, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", eligible_n=len(e_r05)),
        summarize_mean("R06", "IDEA-380 FD KXNBAPTS edge>=+3c NO Maker bid+1c", f_r06, "roi_no_maker_ceil", "roi_no_maker_exact", "n_bid1", "y_no", eligible_n=len(e_r06)),
        summarize_diff("R07", "IDEA-380 YES Veto diff (>=+3c vs <+3c) FD all NBA props (all asks)", [r for r in fd_oos if r["edge_fd_minus_yes"] >= 0.03], [r for r in fd_oos if r["edge_fd_minus_yes"] < 0.03], "roi_yes_taker_ceil", "roi_yes_taker_exact"),
        summarize_diff("R08", "IDEA-380 YES Veto diff (>=+3c vs <+3c) FD all NBA props (yes_ask>=0.80)", [r for r in fd_oos if r["yes_ask"] >= 0.80 and r["edge_fd_minus_yes"] >= 0.03], [r for r in fd_oos if r["yes_ask"] >= 0.80 and r["edge_fd_minus_yes"] < 0.03], "roi_yes_taker_ceil", "roi_yes_taker_exact"),
        summarize_diff("R09", "IDEA-380 YES Veto diff (>=+3c vs <+3c) FD KXNBAPTS (all asks)", [r for r in pts_oos if r["edge_fd_minus_yes"] >= 0.03], [r for r in pts_oos if r["edge_fd_minus_yes"] < 0.03], "roi_yes_taker_ceil", "roi_yes_taker_exact"),
        summarize_diff("R10", "IDEA-380 YES Veto diff (>=+3c vs <+3c) FD KXNBAPTS (yes_ask>=0.80)", [r for r in pts_oos if r["yes_ask"] >= 0.80 and r["edge_fd_minus_yes"] >= 0.03], [r for r in pts_oos if r["yes_ask"] >= 0.80 and r["edge_fd_minus_yes"] < 0.03], "roi_yes_taker_ceil", "roi_yes_taker_exact"),
        summarize_mean("R11", "V-380a DK NBA/NHL game totals edge>=+3c NO Taker", [r for r in dk_oos if r["edge_dk_minus_yes"] >= 0.03], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        summarize_diff("R12", "V-380a DK NBA/NHL game totals YES Veto diff (>=+3c vs <+3c)", [r for r in dk_oos if r["edge_dk_minus_yes"] >= 0.03], [r for r in dk_oos if r["edge_dk_minus_yes"] < 0.03], "roi_yes_taker_ceil", "roi_yes_taker_exact"),
        summarize_diff("R13", "V-381a 2-wave maker rollover 50-92c H3-filtered vs unfiltered (exact maker)", v381a["50_92c"]["pairs_h3"], v381a["50_92c"]["pairs_all"], "roi_me", "roi_mc", ckey="night"),
        summarize_diff("R14", "V-381a 2-wave maker rollover 80-92c H3-filtered vs unfiltered (exact maker)", v381a["80_92c"]["pairs_h3"], v381a["80_92c"]["pairs_all"], "roi_me", "roi_mc", ckey="night"),
        summarize_mean("R15", "V-381a 2-wave maker rollover 50-92c H3-filtered vs 0 (exact maker)", v381a["50_92c"]["pairs_h3"], "roi_me", "roi_mc", "prod_ask", "hit", ckey="night"),
        summarize_mean("R16", "V-381a 2-wave maker rollover 80-92c H3-filtered vs 0 (exact maker)", v381a["80_92c"]["pairs_h3"], "roi_me", "roi_mc", "prod_ask", "hit", ckey="night"),
    ]

    pvals = [c["p_primary"] for c in cells]
    for c, bq, hq in zip(cells, bh_adjust(pvals), holm_adjust(pvals)):
        c["bh_q"] = bq
        c["holm_p"] = hq

    # IS check for R01, R03, R07
    is_check = {
        "IS_R01_no_taker": summarize_mean("IS_R01", "IS FD all >=+3c NO Taker", [r for r in fd_is if r["edge_fd_minus_yes"] >= 0.03], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
        "IS_R03_no_taker": summarize_mean("IS_R03", "IS FD KXNBAPTS >=+3c NO Taker", [r for r in fd_is if r["series"] == "KXNBAPTS" and r["edge_fd_minus_yes"] >= 0.03], "roi_no_taker_ceil", "roi_no_taker_exact", "no_ask", "y_no"),
    }
    v381a_meta = {
        k: {kk: vv for kk, vv in v.items() if not kk.startswith("pairs_")}
        for k, v in v381a.items()
    }

    out = {
        "exp": 317,
        "title": "IDEA-380 + V-380a + V-381a: Soft-Book vs Exchange Reverse-Arb Veto + Early-Entry Rollover Filter",
        "spec_sha256": spec_sha,
        "n_scalar_excluded": n_scalar,
        "fd_is_alpha": alpha,
        "n_fd_is": len(fd_is),
        "n_fd_oos": len(fd_oos),
        "n_dk_oos": len(dk_oos),
        "shadow_quotes_book_inventory": [{"book": b, "sport": s, "kind": k, "rows": n} for (b, s, k, n) in book_inv],
        "v381a_leg_summary": v381a_meta,
        "is_check": is_check,
        "n_formal_cells": len(cells),
        "cells": cells,
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2)

    lines = [
        "# Exp 317 — IDEA-380 + V-380a + V-381a",
        f"- **Spec SHA-256:** {spec_sha}",
        f"- **FanDuel IS power de-vig alpha:** {alpha:.2f} (n_IS={len(fd_is)}, n_OOS={len(fd_oos)}). **DK matched game totals OOS:** n={len(dk_oos)} (DK has 0 player-prop/milestone ladders in shadow_quotes.db; BetMGM absent).",
        "",
        "## Formal Family (16 cells, B=2,000 clustered 95% CIs, BH + Holm)",
        "| Cell | Label | n | Days | Primary ROI / Diff | Primary 95% CI | Date 95% CI | Alt Fee | p | BH q | Holm p |",
        "|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|",
    ]
    for c in cells:
        if "diff_primary" in c:
            n_s = f"{c['n_a']}/{c['n_b']}"
            val = f"{c['diff_primary']*100:+.2f}%" if c["diff_primary"] is not None else "n/a"
            alt = f"{c['diff_alt']*100:+.2f}%" if c["diff_alt"] is not None else "n/a"
        else:
            n_s = f"{c['n']}" + (f" ({c['fill_rate']*100:.0f}%)" if c["fill_rate"] is not None else "")
            val = f"{c['roi_primary']*100:+.2f}%" if c["roi_primary"] is not None else "n/a"
            alt = f"{c['roi_alt']*100:+.2f}%" if c["roi_alt"] is not None else "n/a"
        ci1 = f"[{c['ci95_primary'][0]*100:+.2f}%, {c['ci95_primary'][1]*100:+.2f}%]" if c["ci95_primary"][0] is not None else "n/a"
        ci2 = f"[{c['ci95_date'][0]*100:+.2f}%, {c['ci95_date'][1]*100:+.2f}%]" if c["ci95_date"][0] is not None else "n/a"
        lines.append(f"| {c['cell_id']} | {c['label']} | {n_s} | {c['n_days']} | {val} | {ci1} | {ci2} | {alt} | {c['p_primary']} | {c['bh_q']} | {c['holm_p']} |")

    with open(OUT_MD, "w") as f:
        f.write("\n".join(lines) + "\n")
    print("WROTE", OUT_JSON, OUT_MD)
    print(f"FD alpha={alpha:.2f}, n_FD_IS={len(fd_is)}, n_FD_OOS={len(fd_oos)}, n_DK_OOS={len(dk_oos)}")
    print("V-381a leg summary:", json.dumps(v381a_meta))
    for c in cells:
        if "diff_primary" in c:
            print(f"{c['cell_id']} {c['label']}: n={c['n_a']}/{c['n_b']} d={c['n_days']} mA={c['mean_a']} mB={c['mean_b']} diff={c['diff_primary']} ci={c['ci95_primary']} p={c['p_primary']} bh={c['bh_q']} holm={c['holm_p']}")
        else:
            print(f"{c['cell_id']} {c['label']}: n={c['n']} fill={c['fill_rate']} d={c['n_days']} hit={c['hit_rate']} px={c['mean_price']} roi={c['roi_primary']} alt={c['roi_alt']} ci={c['ci95_primary']} p={c['p_primary']} bh={c['bh_q']} holm={c['holm_p']}")
    print("IS check:", json.dumps(is_check))


if __name__ == "__main__":
    main()
