#!/usr/bin/env python3
"""
Exp 313 — Cross-Venue Sharp-Book (Pinnacle & FanDuel) vs Kalshi
Pricing Dislocation & Lead-Lag (shadow_quotes.db).

PAPER ONLY. Read-only offline backtest on shadow_quotes.db + forward_tracker/results.jsonl.
"""
import bisect
import hashlib
import json
import math
import os
import random
import re
import sqlite3
import sys
from collections import Counter, defaultdict
from datetime import datetime

ROOT = "/workspace/master-betting"
SQ_DB = os.path.join(ROOT, "research/line_movement/shadow_logger/shadow_quotes.db")
RESULTS_PATH = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
SPEC_PATH = os.path.join(ROOT, "research/strategy_lab/exp313_spec.md")
OUT_JSON = os.path.join(ROOT, "research/strategy_lab/exp313_cross_venue_book_kalshi.json")
OUT_MD = os.path.join(ROOT, "research/strategy_lab/exp313_cross_venue_book_kalshi.md")

IS_MAX_NIGHT = "2026-12-13"
OOS_MIN_NIGHT = "2026-12-14"
N_BOOT = 2000
SEED = 20261223
MAX_STALE_SEC = 600
LATE_WINDOW_MIN_BEFORE = 60
LATE_WINDOW_MAX_BEFORE = 7200
EARLY_GAP_MIN = 1800

PINN_PROP_STAT = {
    "KXNBAPTS": "total points",
    "KXNBAREB": "total rebounds",
    "KXNBAAST": "total assists",
    "KXNBA3PT": "total threes made",
    "KXNHLPTS": "total points",
}

FD_MKEY_RE = re.compile(
    r"^(?:TO_SCORE_(\d+)\+_POINTS|TO_RECORD_(\d+)\+_REBOUNDS|TO_RECORD_(\d+)\+_ASSISTS|(\d+)\+_MADE_THREES)\|"
)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def american_to_prob(price):
    if price is None or price == 0:
        return None
    p = float(price)
    if p < 0:
        return (-p) / (-p + 100.0)
    return 100.0 / (p + 100.0)


def fee_taker_exact(p):
    return 0.07 * p * (1.0 - p)


def fee_taker_ceil(p):
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def roi_val(y, p, fee):
    cost = p + fee
    if cost <= 0:
        return 0.0
    return (y - cost) / cost


def norm_alpha(s):
    return re.sub(r"[^a-z]", "", s.lower())


def norm_alnum(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def team_matches(kal_name, book_name):
    kn = norm_alnum(kal_name)
    bn = norm_alnum(book_name)
    if not kn or not bn:
        return False
    if kn == bn or kn in bn or bn in kn:
        return True
    # Handle common abbreviations like "St." -> "State"
    kn2 = norm_alnum(kal_name.replace("St.", "State").replace("St ", "State "))
    bn2 = norm_alnum(book_name.replace("St.", "State").replace("St ", "State "))
    return kn2 == bn2 or kn2 in bn2 or bn2 in kn2


def load_settlements():
    settled = {}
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
            res = r.get("kalshi_result") or r.get("result")
            if res == "scalar" or r.get("status") == "void_scalar":
                n_scalar += 1
                continue
            if res in ("yes", "no"):
                settled[t] = 1 if res == "yes" else 0
    return settled, n_scalar


def cluster_boot_mean(rows, val_fn, cluster_key, n_boot=N_BOOT, seed=SEED):
    if not rows:
        return {"mean": None, "ci_lo": None, "ci_hi": None, "p_val": None, "n_clusters": 0}
    clusters = defaultdict(list)
    for r in rows:
        clusters[r[cluster_key]].append(val_fn(r))
    keys = sorted(clusters.keys())
    k = len(keys)
    sums = [sum(clusters[c]) for c in keys]
    cnts = [len(clusters[c]) for c in keys]
    obs = sum(sums) / sum(cnts)
    if k < 2:
        return {"mean": obs, "ci_lo": obs, "ci_hi": obs, "p_val": 1.0, "n_clusters": k}
    rng = random.Random(seed)
    boots = []
    for _ in range(n_boot):
        s_num = 0.0
        s_den = 0
        for _ in range(k):
            idx = rng.randrange(k)
            s_num += sums[idx]
            s_den += cnts[idx]
        boots.append(s_num / s_den)
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    ge0 = sum(1 for b in boots if b >= 0.0)
    le0 = sum(1 for b in boots if b <= 0.0)
    p_val = min(1.0, 2.0 * min(ge0, le0) / n_boot)
    return {"mean": obs, "ci_lo": lo, "ci_hi": hi, "p_val": p_val, "n_clusters": k}


def bh_adjust(pvals):
    m = len(pvals)
    indexed = sorted(enumerate(pvals), key=lambda x: (1.0 if x[1] is None else x[1]))
    adj = [None] * m
    prev = 1.0
    for rank_rev in range(m - 1, -1, -1):
        orig_i, pv = indexed[rank_rev]
        rank = rank_rev + 1
        if pv is None:
            adj[orig_i] = None
            continue
        val = min(prev, pv * m / rank)
        adj[orig_i] = val
        prev = val
    return adj


def holm_adjust(pvals):
    m = len(pvals)
    indexed = sorted(enumerate(pvals), key=lambda x: (1.0 if x[1] is None else x[1]))
    adj = [None] * m
    prev = 0.0
    for rank0, (orig_i, pv) in enumerate(indexed):
        if pv is None:
            adj[orig_i] = None
            continue
        val = max(prev, min(1.0, pv * (m - rank0)))
        adj[orig_i] = val
        prev = val
    return adj


def find_latest_causal(ts_list, val_list, target_ts, max_stale=MAX_STALE_SEC):
    idx = bisect.bisect_right(ts_list, target_ts) - 1
    if idx < 0:
        return None, None
    bts = ts_list[idx]
    if target_ts - bts > max_stale:
        return None, None
    return bts, val_list[idx]


def main():
    spec_sha = sha256_file(SPEC_PATH)
    settled, n_scalar = load_settlements()
    print(f"Loaded {len(settled)} binary settled tickers (excluded {n_scalar} scalar/void_scalar).")
    print(f"Spec SHA-256: {spec_sha}")

    con = sqlite3.connect(f"file:{SQ_DB}?mode=ro", uri=True)
    cur = con.cursor()

    # 1. Load settled meta_ticker rows
    meta_rows = cur.execute(
        "SELECT tid, ticker, series, sport, kind, event_ticker, tip_utc, tip_ts, night, title, strike "
        "FROM meta_ticker"
    ).fetchall()

    # Build NCAAB event_game_key -> team names map from all NCAAB meta_ticker titles
    ncaab_ev_teams = defaultdict(set)
    for m in meta_rows:
        _, _, _, sport, _, ev, _, _, _, title, _ = m
        if sport == "ncaab" and "-" in ev:
            gkey = ev.split("-")[1]
            if " wins by over " in title:
                ncaab_ev_teams[gkey].add(title.split(" wins by over ")[0].strip())
            elif " wins |" in title:
                ncaab_ev_teams[gkey].add(title.split(" wins |")[0].strip())

    settled_meta = {}
    for m in meta_rows:
        tid, ticker, series, sport, kind, ev, tip_utc, tip_ts, night, title, strike = m
        if ticker not in settled or tip_ts is None:
            continue
        settled_meta[tid] = {
            "tid": tid,
            "ticker": ticker,
            "series": series,
            "sport": sport,
            "kind": kind,
            "event_ticker": ev,
            "game_key": ev.split("-")[1] if "-" in ev else ev,
            "tip_utc": tip_utc,
            "tip_ts": int(tip_ts),
            "night": night,
            "title": title,
            "strike": strike,
            "y": settled[ticker],
        }
    print(f"Matched {len(settled_meta)} settled meta_ticker rows.")

    # 2. Load late & early pre-tip Kalshi quotes for settled tids
    late_q = {}   # tid -> (ts, yes_ask, no_ask, yes_bid, no_bid)
    early_q = {}  # tid -> (ts, yes_ask, no_ask, yes_bid, no_bid)
    # Query in chunks of tids to use index cleanly
    tid_list = sorted(settled_meta.keys())
    CHUNK = 500
    for i in range(0, len(tid_list), CHUNK):
        sub = tid_list[i:i + CHUNK]
        ph = ",".join("?" * len(sub))
        q = (
            f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes "
            f"WHERE tid IN ({ph}) ORDER BY tid, ts"
        )
        cur_tid = None
        cur_rows = []

        def flush_tid(t_id, rows):
            if not rows:
                return
            tip = settled_meta[t_id]["tip_ts"]
            # Find latest quote in [tip - 7200, tip - 60]
            late = None
            for ts, yb, ya, nb, na in reversed(rows):
                if ts > tip - LATE_WINDOW_MIN_BEFORE:
                    continue
                if ts < tip - LATE_WINDOW_MAX_BEFORE:
                    break
                if ya is not None and na is not None and 0.01 < ya < 0.99 and 0.01 < na < 0.99:
                    late = (ts, float(ya), float(na), float(yb) if yb is not None else None, float(nb) if nb is not None else None)
                    break
            if late is None:
                return
            late_q[t_id] = late
            late_ts = late[0]
            # Find earliest quote >= 30m before late_ts
            for ts, yb, ya, nb, na in rows:
                if ts > late_ts - EARLY_GAP_MIN:
                    break
                if ya is not None and na is not None and 0.01 < ya < 0.99 and 0.01 < na < 0.99:
                    early_q[t_id] = (ts, float(ya), float(na), float(yb) if yb is not None else None, float(nb) if nb is not None else None)
                    break

        for row in cur.execute(q, sub):
            t_id = row[0]
            if t_id != cur_tid:
                flush_tid(cur_tid, cur_rows)
                cur_tid = t_id
                cur_rows = [row[1:]]
            else:
                cur_rows.append(row[1:])
        flush_tid(cur_tid, cur_rows)

    print(f"Tickers with valid pre-tip late Kalshi quote: {len(late_q)} (with >=30m early quote: {len(early_q)}).")

    # 3. Build target lookup keys for Pinnacle Props, Pinnacle NCAAB, and FanDuel NBA Props
    # 3a. Pinnacle Props: (sport, player_stat_lower, line) -> list of tids
    pinn_prop_targets = defaultdict(list)
    # 3b. FanDuel NBA Milestones: (tip_date, series, K, player_norm) -> list of tids
    fd_nba_targets = defaultdict(list)
    # 3c. NCAAB Totals & Spreads: group by tip_utc -> list of (tid, series, parsed_val, team_for_spread, ev_teams)
    ncaab_by_tip = defaultdict(list)

    for tid, q in late_q.items():
        m = settled_meta[tid]
        series = m["series"]
        sport = m["sport"]
        title = m["title"]
        if series in PINN_PROP_STAT:
            player_raw = title.split(":")[0].strip()
            try:
                k_val = int(float(m["strike"]))
                line = float(k_val) - 0.5
            except Exception:
                continue
            pinn_prop_targets[(sport, (player_raw + " " + PINN_PROP_STAT[series]).lower(), line)].append(tid)
            if sport == "nba":
                fd_nba_targets[(m["tip_utc"][:10], series, k_val, norm_alpha(player_raw))].append(tid)
        elif series == "KXNCAAMBTOTAL":
            mo = re.search(r"Over ([0-9]+\.?[0-9]*)", title)
            if mo:
                ncaab_by_tip[m["tip_utc"]].append((tid, "total", round(float(mo.group(1)), 1), None, ncaab_ev_teams.get(m["game_key"], set())))
        elif series == "KXNCAAMBSPREAD":
            mo = re.search(r"^(.+?)\s+wins by over ([0-9]+\.?[0-9]*)", title)
            if mo:
                team_str = mo.group(1).strip()
                val = round(float(mo.group(2)), 1)
                ncaab_by_tip[m["tip_utc"]].append((tid, "spread", val, team_str, ncaab_ev_teams.get(m["game_key"], set())))

    # 4. Stream Pinnacle Props from book_quotes
    print("Streaming Pinnacle NBA/NHL prop quotes...")
    # Store (sport, mkey_lower, pts, ts) -> {over: price, under: price}
    pinn_prop_raw = defaultdict(dict)
    for ts, sport, mkey, side, pts, price in cur.execute(
        "SELECT ts, sport, mkey, side, points, price FROM book_quotes "
        "WHERE book='pinnacle' AND kind='prop' AND sport IN ('nba','nhl') AND side IN ('over','under')"
    ):
        if pts is None or price is None:
            continue
        key = (sport, mkey.lower(), float(pts))
        if key in pinn_prop_targets:
            pinn_prop_raw[(key, int(ts))][side] = float(price)

    pinn_prop_series = defaultdict(list)  # key -> sorted list of (ts, p_over_nv)
    for (key, ts), sides in pinn_prop_raw.items():
        if "over" in sides and "under" in sides:
            po = american_to_prob(sides["over"])
            pu = american_to_prob(sides["under"])
            if po and pu and (po + pu) > 0:
                pinn_prop_series[key].append((ts, po / (po + pu)))
    pinn_prop_ts = {}
    pinn_prop_p = {}
    for key, arr in pinn_prop_series.items():
        arr.sort(key=lambda x: x[0])
        pinn_prop_ts[key] = [x[0] for x in arr]
        pinn_prop_p[key] = [x[1] for x in arr]
    del pinn_prop_raw, pinn_prop_series

    # 5. Stream Pinnacle NCAAB Game quotes (totals & spreads)
    print("Streaming Pinnacle NCAAB game quotes...")
    # Map (start_utc, home, away, mkey, abs_pts, ts) -> {(side, pts): price}
    ncaab_tips_set = set(ncaab_by_tip.keys())
    pinn_ncaab_raw = defaultdict(dict)
    pinn_ncaab_games = defaultdict(set)  # start_utc -> set of (home, away)
    for ts, start_utc, home, away, mkey, side, pts, price in cur.execute(
        "SELECT ts, start_utc, home, away, mkey, side, points, price FROM book_quotes "
        "WHERE book='pinnacle' AND sport='ncaab' AND kind='game' AND mkey IN ('total','spread')"
    ):
        if start_utc not in ncaab_tips_set or pts is None or price is None:
            continue
        pinn_ncaab_games[start_utc].add((home, away))
        abs_p = round(abs(float(pts)), 1)
        pinn_ncaab_raw[(start_utc, home, away, mkey, abs_p, int(ts))][(side, round(float(pts), 1))] = float(price)

    # Build time series for matched NCAAB (tid -> sorted [(ts, p_yes_nv)])
    pinn_ncaab_ts = {}
    pinn_ncaab_p = {}
    # Pre-index pinn_ncaab_raw by (start_utc, home, away, mkey, abs_p)
    pinn_ncaab_by_key = defaultdict(list)
    for (start_utc, home, away, mkey, abs_p, ts), sdict in pinn_ncaab_raw.items():
        pinn_ncaab_by_key[(start_utc, home, away, mkey, abs_p)].append((ts, sdict))
    del pinn_ncaab_raw

    n_ncaab_tot_m = 0
    n_ncaab_spd_m = 0
    for tip_utc, items in ncaab_by_tip.items():
        games = list(pinn_ncaab_games.get(tip_utc, ()))
        if not games:
            continue
        for tid, mkey, val, team_str, ev_teams in items:
            if mkey == "total":
                # Match unique game via ev_teams
                cands = []
                for home, away in games:
                    if any(team_matches(tn, home) or team_matches(tn, away) for tn in ev_teams):
                        cands.append((home, away))
                if len(cands) != 1:
                    continue
                home, away = cands[0]
                arr = pinn_ncaab_by_key.get((tip_utc, home, away, "total", val), [])
                if not arr:
                    continue
                pts_series = []
                for ts, sdict in arr:
                    po = american_to_prob(sdict.get(("over", val)))
                    pu = american_to_prob(sdict.get(("under", val)))
                    if po and pu and (po + pu) > 0:
                        pts_series.append((ts, po / (po + pu)))
                if pts_series:
                    pts_series.sort(key=lambda x: x[0])
                    pinn_ncaab_ts[tid] = [x[0] for x in pts_series]
                    pinn_ncaab_p[tid] = [x[1] for x in pts_series]
                    n_ncaab_tot_m += 1
            elif mkey == "spread":
                # Match unique game & side (home vs away) for team_str winning by > val (i.e. team -val)
                cands = []
                for home, away in games:
                    mh = team_matches(team_str, home)
                    ma = team_matches(team_str, away)
                    if mh and not ma:
                        cands.append((home, away, "home"))
                    elif ma and not mh:
                        cands.append((home, away, "away"))
                if len(cands) != 1:
                    continue
                home, away, fav_side = cands[0]
                opp_side = "away" if fav_side == "home" else "home"
                arr = pinn_ncaab_by_key.get((tip_utc, home, away, "spread", val), [])
                if not arr:
                    continue
                pts_series = []
                for ts, sdict in arr:
                    pf = american_to_prob(sdict.get((fav_side, -val)))
                    po = american_to_prob(sdict.get((opp_side, val)))
                    if pf and po and (pf + po) > 0:
                        pts_series.append((ts, pf / (pf + po)))
                if pts_series:
                    pts_series.sort(key=lambda x: x[0])
                    pinn_ncaab_ts[tid] = [x[0] for x in pts_series]
                    pinn_ncaab_p[tid] = [x[1] for x in pts_series]
                    n_ncaab_spd_m += 1

    print(f"Pinnacle NCAAB matched series: totals={n_ncaab_tot_m}, spreads={n_ncaab_spd_m}.")

    # 6. Stream FanDuel Full-Game NBA K+ Milestones
    print("Streaming FanDuel full-game NBA K+ milestone quotes...")
    fd_series_raw = defaultdict(list)  # key -> list of (ts, p_fd_raw)
    for ts, start_utc, mkey, side, price in cur.execute(
        "SELECT ts, start_utc, mkey, side, price FROM book_quotes "
        "WHERE book='fanduel' AND sport='nba' AND kind='prop' AND ("
        "mkey LIKE 'TO_SCORE_%+_POINTS|%' OR "
        "mkey LIKE 'TO_RECORD_%+_REBOUNDS|%' OR "
        "mkey LIKE 'TO_RECORD_%+_ASSISTS|%' OR "
        "mkey LIKE '%+_MADE_THREES|%')"
    ):
        if price is None or not side:
            continue
        mo = FD_MKEY_RE.match(mkey)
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
            p_raw = american_to_prob(price)
            if p_raw is not None and 0.001 < p_raw < 0.999:
                fd_series_raw[key].append((int(ts), p_raw))

    fd_ts = {}
    fd_p = {}
    for key, arr in fd_series_raw.items():
        arr.sort(key=lambda x: x[0])
        fd_ts[key] = [x[0] for x in arr]
        fd_p[key] = [x[1] for x in arr]
    del fd_series_raw
    con.close()

    # 7. Assemble Pinnacle matched records & FanDuel matched records
    pinn_rows = []
    for key, tids in pinn_prop_targets.items():
        if key not in pinn_prop_ts:
            continue
        ts_arr, p_arr = pinn_prop_ts[key], pinn_prop_p[key]
        for tid in tids:
            m = settled_meta[tid]
            l_ts, ya, na, yb, nb = late_q[tid]
            bts, p_nv = find_latest_causal(ts_arr, p_arr, l_ts)
            if p_nv is None:
                continue
            dp_book, dp_kal_yes, dp_kal_no = None, None, None
            if tid in early_q:
                e_ts, e_ya, e_na, _, _ = early_q[tid]
                _, p_nv_e = find_latest_causal(ts_arr, p_arr, e_ts)
                if p_nv_e is not None:
                    dp_book = p_nv - p_nv_e
                    dp_kal_yes = ya - e_ya
                    dp_kal_no = na - e_na
            pinn_rows.append({
                "tid": tid, "ticker": m["ticker"], "series": m["series"], "sport": m["sport"],
                "bucket": "prop", "night": m["night"], "game_key": m["game_key"], "y": m["y"],
                "yes_ask": ya, "no_ask": na, "p_nv": p_nv,
                "dp_book": dp_book, "dp_kal_yes": dp_kal_yes, "dp_kal_no": dp_kal_no,
                "stale_sec": l_ts - bts,
            })

    for tid, ts_arr in pinn_ncaab_ts.items():
        p_arr = pinn_ncaab_p[tid]
        m = settled_meta[tid]
        l_ts, ya, na, yb, nb = late_q[tid]
        bts, p_nv = find_latest_causal(ts_arr, p_arr, l_ts)
        if p_nv is None:
            continue
        dp_book, dp_kal_yes, dp_kal_no = None, None, None
        if tid in early_q:
            e_ts, e_ya, e_na, _, _ = early_q[tid]
            _, p_nv_e = find_latest_causal(ts_arr, p_arr, e_ts)
            if p_nv_e is not None:
                dp_book = p_nv - p_nv_e
                dp_kal_yes = ya - e_ya
                dp_kal_no = na - e_na
        pinn_rows.append({
            "tid": tid, "ticker": m["ticker"], "series": m["series"], "sport": m["sport"],
            "bucket": "ncaab", "night": m["night"], "game_key": m["game_key"], "y": m["y"],
            "yes_ask": ya, "no_ask": na, "p_nv": p_nv,
            "dp_book": dp_book, "dp_kal_yes": dp_kal_yes, "dp_kal_no": dp_kal_no,
            "stale_sec": l_ts - bts,
        })

    fd_rows = []
    for key, tids in fd_nba_targets.items():
        if key not in fd_ts:
            continue
        ts_arr, p_arr = fd_ts[key], fd_p[key]
        for tid in tids:
            m = settled_meta[tid]
            l_ts, ya, na, yb, nb = late_q[tid]
            bts, p_raw = find_latest_causal(ts_arr, p_arr, l_ts)
            if p_raw is None:
                continue
            dp_book, dp_kal_yes, dp_kal_no = None, None, None
            if tid in early_q:
                e_ts, e_ya, e_na, _, _ = early_q[tid]
                _, p_raw_e = find_latest_causal(ts_arr, p_arr, e_ts)
                if p_raw_e is not None:
                    dp_book = p_raw - p_raw_e
                    dp_kal_yes = ya - e_ya
                    dp_kal_no = na - e_na
            fd_rows.append({
                "tid": tid, "ticker": m["ticker"], "series": m["series"], "sport": m["sport"],
                "night": m["night"], "game_key": m["game_key"], "y": m["y"],
                "yes_ask": ya, "no_ask": na, "p_fd_raw": p_raw,
                "dp_book": dp_book, "dp_kal_yes": dp_kal_yes, "dp_kal_no": dp_kal_no,
                "stale_sec": l_ts - bts,
            })

    print(f"Causal matched rows: Pinnacle={len(pinn_rows)} (IS={sum(1 for r in pinn_rows if r['night']<=IS_MAX_NIGHT)}, OOS={sum(1 for r in pinn_rows if r['night']>=OOS_MIN_NIGHT)}), "
          f"FanDuel NBA={len(fd_rows)} (IS={sum(1 for r in fd_rows if r['night']<=IS_MAX_NIGHT)}, OOS={sum(1 for r in fd_rows if r['night']>=OOS_MIN_NIGHT)}).")

    # 8. Fit 1-parameter power de-vig alpha >= 1.0 STRICTLY on IS FanDuel NBA rows
    fd_is = [r for r in fd_rows if r["night"] <= IS_MAX_NIGHT]
    best_alpha = 1.0
    best_ll = 1e9
    for step in range(100, 301):
        a = step / 100.0
        ll = 0.0
        for r in fd_is:
            p = min(0.999, max(0.001, r["p_fd_raw"] ** a))
            ll -= (r["y"] * math.log(p) + (1 - r["y"]) * math.log(1.0 - p))
        ll /= max(1, len(fd_is))
        if ll < best_ll:
            best_ll = ll
            best_alpha = a
    # Compute raw IS log-loss for comparison
    raw_ll = sum(-(r["y"] * math.log(r["p_fd_raw"]) + (1 - r["y"]) * math.log(1.0 - r["p_fd_raw"])) for r in fd_is) / max(1, len(fd_is))
    print(f"IS-only FanDuel power de-vig fit: alpha={best_alpha:.2f} (IS logloss {raw_ll:.5f} -> {best_ll:.5f}, n_IS={len(fd_is)}).")
    for r in fd_rows:
        r["p_fd_devig"] = r["p_fd_raw"] ** best_alpha

    # 9. Define all 24 pre-registered cells
    def eval_cell(rows_subset, side, book_p_key):
        n = len(rows_subset)
        if n == 0:
            return {
                "n": 0, "n_games": 0, "n_days": 0, "flag": "EMPTY",
                "hit": None, "mean_ask": None, "mean_book_p": None,
                "roi_ceil": None, "roi_exact": None,
                "gCI": [None, None], "dCI": [None, None], "p_val": None,
            }
        ask_key = "yes_ask" if side == "YES" else "no_ask"
        y_fn = (lambda r: r["y"]) if side == "YES" else (lambda r: 1 - r["y"])
        bp_fn = (lambda r: r[book_p_key]) if side == "YES" else (lambda r: 1.0 - r[book_p_key])
        roi_ceil_fn = lambda r: roi_val(y_fn(r), r[ask_key], fee_taker_ceil(r[ask_key]))
        roi_exact_fn = lambda r: roi_val(y_fn(r), r[ask_key], fee_taker_exact(r[ask_key]))

        g_res = cluster_boot_mean(rows_subset, roi_ceil_fn, "game_key")
        d_res = cluster_boot_mean(rows_subset, roi_ceil_fn, "night")
        exact_mean = sum(roi_exact_fn(r) for r in rows_subset) / n
        hit = sum(y_fn(r) for r in rows_subset) / n
        mean_ask = sum(r[ask_key] for r in rows_subset) / n
        mean_bp = sum(bp_fn(r) for r in rows_subset) / n
        n_days = len(set(r["night"] for r in rows_subset))
        n_games = len(set(r["game_key"] for r in rows_subset))
        flag = "TOO SHORT (n_days<6)" if n_days < 6 else "OK"
        return {
            "n": n, "n_games": n_games, "n_days": n_days, "flag": flag,
            "hit": round(hit, 4), "mean_ask": round(mean_ask, 4), "mean_book_p": round(mean_bp, 4),
            "roi_ceil": round(g_res["mean"], 4),
            "roi_exact": round(exact_mean, 4),
            "gCI": [round(g_res["ci_lo"], 4), round(g_res["ci_hi"], 4)],
            "dCI": [round(d_res["ci_lo"], 4), round(d_res["ci_hi"], 4)],
            "p_val": round(g_res["p_val"], 4),
        }

    cell_defs = [
        # Family A — Pinnacle Exact Two-Way No-Vig Dislocation (8 cells)
        ("A1_PINN_YES_GE3c", "pinn", "YES", "p_nv", lambda r: r["p_nv"] - r["yes_ask"] >= 0.03),
        ("A2_PINN_YES_GE5c", "pinn", "YES", "p_nv", lambda r: r["p_nv"] - r["yes_ask"] >= 0.05),
        ("A3_PINN_NO_GE3c", "pinn", "NO", "p_nv", lambda r: (1.0 - r["p_nv"]) - r["no_ask"] >= 0.03),
        ("A4_PINN_NO_GE5c", "pinn", "NO", "p_nv", lambda r: (1.0 - r["p_nv"]) - r["no_ask"] >= 0.05),
        ("A5_PINN_NCAAB_YES_GE3c", "pinn", "YES", "p_nv", lambda r: r["bucket"] == "ncaab" and r["p_nv"] - r["yes_ask"] >= 0.03),
        ("A6_PINN_NCAAB_NO_GE3c", "pinn", "NO", "p_nv", lambda r: r["bucket"] == "ncaab" and (1.0 - r["p_nv"]) - r["no_ask"] >= 0.03),
        ("A7_PINN_PROP_YES_GE3c", "pinn", "YES", "p_nv", lambda r: r["bucket"] == "prop" and r["p_nv"] - r["yes_ask"] >= 0.03),
        ("A8_PINN_PROP_NO_GE3c", "pinn", "NO", "p_nv", lambda r: r["bucket"] == "prop" and (1.0 - r["p_nv"]) - r["no_ask"] >= 0.03),
        # Family B — FanDuel Full-Game NBA K+ Milestone Bound & Dislocation (10 cells)
        ("B1_FD_NO_BOUND_GE1c", "fd", "NO", "p_fd_raw", lambda r: (1.0 - r["p_fd_raw"]) - r["no_ask"] >= 0.01),
        ("B2_FD_NO_BOUND_GE3c", "fd", "NO", "p_fd_raw", lambda r: (1.0 - r["p_fd_raw"]) - r["no_ask"] >= 0.03),
        ("B3_FD_NO_DEVIG_GE3c", "fd", "NO", "p_fd_devig", lambda r: (1.0 - r["p_fd_devig"]) - r["no_ask"] >= 0.03),
        ("B4_FD_NO_DEVIG_GE5c", "fd", "NO", "p_fd_devig", lambda r: (1.0 - r["p_fd_devig"]) - r["no_ask"] >= 0.05),
        ("B5_FD_YES_DEVIG_GE3c", "fd", "YES", "p_fd_devig", lambda r: r["p_fd_devig"] - r["yes_ask"] >= 0.03),
        ("B6_FD_YES_DEVIG_GE5c", "fd", "YES", "p_fd_devig", lambda r: r["p_fd_devig"] - r["yes_ask"] >= 0.05),
        ("B7_FD_YES_PTS_GE3c", "fd", "YES", "p_fd_devig", lambda r: r["series"] == "KXNBAPTS" and r["p_fd_devig"] - r["yes_ask"] >= 0.03),
        ("B8_FD_YES_3PT_GE3c", "fd", "YES", "p_fd_devig", lambda r: r["series"] == "KXNBA3PT" and r["p_fd_devig"] - r["yes_ask"] >= 0.03),
        ("B9_FD_NO_PTS_GE3c", "fd", "NO", "p_fd_devig", lambda r: r["series"] == "KXNBAPTS" and (1.0 - r["p_fd_devig"]) - r["no_ask"] >= 0.03),
        ("B10_FD_NO_3PT_GE3c", "fd", "NO", "p_fd_devig", lambda r: r["series"] == "KXNBA3PT" and (1.0 - r["p_fd_devig"]) - r["no_ask"] >= 0.03),
        # Family C — Cross-Venue Lead-Lag: Book Move vs Stale Kalshi Ask (6 cells)
        ("C1_FD_LEAD_YES_GE3c", "fd", "YES", "p_fd_raw", lambda r: r["dp_book"] is not None and r["dp_book"] >= 0.03 and r["dp_kal_yes"] <= 0.01),
        ("C2_FD_LEAD_YES_GE5c", "fd", "YES", "p_fd_raw", lambda r: r["dp_book"] is not None and r["dp_book"] >= 0.05 and r["dp_kal_yes"] <= 0.01),
        ("C3_FD_LEAD_NO_GE3c", "fd", "NO", "p_fd_raw", lambda r: r["dp_book"] is not None and (-r["dp_book"]) >= 0.03 and r["dp_kal_no"] <= 0.01),
        ("C4_FD_LEAD_NO_GE5c", "fd", "NO", "p_fd_raw", lambda r: r["dp_book"] is not None and (-r["dp_book"]) >= 0.05 and r["dp_kal_no"] <= 0.01),
        ("C5_PINN_LEAD_YES_GE3c", "pinn", "YES", "p_nv", lambda r: r["dp_book"] is not None and r["dp_book"] >= 0.03 and r["dp_kal_yes"] <= 0.01),
        ("C6_PINN_LEAD_NO_GE3c", "pinn", "NO", "p_nv", lambda r: r["dp_book"] is not None and (-r["dp_book"]) >= 0.03 and r["dp_kal_no"] <= 0.01),
    ]

    results = []
    for name, src, side, bp_key, pred in cell_defs:
        pool = pinn_rows if src == "pinn" else fd_rows
        is_sub = [r for r in pool if r["night"] <= IS_MAX_NIGHT and pred(r)]
        oos_sub = [r for r in pool if r["night"] >= OOS_MIN_NIGHT and pred(r)]
        results.append({
            "cell": name, "source": src, "side": side,
            "IS": eval_cell(is_sub, side, bp_key),
            "OOS": eval_cell(oos_sub, side, bp_key),
        })

    # BH & Holm across all 24 OOS cells
    oos_pvals = [r["OOS"]["p_val"] for r in results]
    bh_q = bh_adjust(oos_pvals)
    holm_q = holm_adjust(oos_pvals)
    n_winners = 0
    n_leads = 0
    for i, r in enumerate(results):
        r["OOS"]["bh_q"] = round(bh_q[i], 4) if bh_q[i] is not None else None
        r["OOS"]["holm_q"] = round(holm_q[i], 4) if holm_q[i] is not None else None
        o = r["OOS"]
        pos_sig = (o["roi_ceil"] is not None and o["roi_ceil"] > 0 and o["gCI"][0] is not None and o["gCI"][0] > 0 and o["bh_q"] is not None and o["bh_q"] < 0.05 and o["n"] >= 30)
        if pos_sig and o["n_days"] >= 6:
            r["verdict"] = "WINNER"
            n_winners += 1
        elif pos_sig:
            r["verdict"] = "LEAD_TOO_SHORT"
            n_leads += 1
        elif o["roi_ceil"] is not None and o["roi_ceil"] < 0 and o["gCI"][1] is not None and o["gCI"][1] < 0 and o["bh_q"] is not None and o["bh_q"] < 0.05:
            r["verdict"] = "SIG_TRAP"
        else:
            r["verdict"] = "NO_EDGE"

    # Also compute baseline (unfiltered) OOS ROI for Pinnacle & FanDuel YES/NO for context
    baselines = {
        "PINN_ALL_YES_OOS": eval_cell([r for r in pinn_rows if r["night"] >= OOS_MIN_NIGHT], "YES", "p_nv"),
        "PINN_ALL_NO_OOS": eval_cell([r for r in pinn_rows if r["night"] >= OOS_MIN_NIGHT], "NO", "p_nv"),
        "FD_ALL_YES_OOS": eval_cell([r for r in fd_rows if r["night"] >= OOS_MIN_NIGHT], "YES", "p_fd_devig"),
        "FD_ALL_NO_OOS": eval_cell([r for r in fd_rows if r["night"] >= OOS_MIN_NIGHT], "NO", "p_fd_devig"),
    }

    summary = {
        "exp": 313,
        "spec_sha256": spec_sha,
        "n_settled_binary": len(settled),
        "n_scalar_excluded": n_scalar,
        "pinnacle_matched_total": len(pinn_rows),
        "pinnacle_matched_is": sum(1 for r in pinn_rows if r["night"] <= IS_MAX_NIGHT),
        "pinnacle_matched_oos": sum(1 for r in pinn_rows if r["night"] >= OOS_MIN_NIGHT),
        "fanduel_matched_total": len(fd_rows),
        "fanduel_matched_is": sum(1 for r in fd_rows if r["night"] <= IS_MAX_NIGHT),
        "fanduel_matched_oos": sum(1 for r in fd_rows if r["night"] >= OOS_MIN_NIGHT),
        "fanduel_is_devig_alpha": best_alpha,
        "fanduel_is_logloss_raw": round(raw_ll, 5),
        "fanduel_is_logloss_devig": round(best_ll, 5),
        "n_formal_cells": len(results),
        "n_oos_winners": n_winners,
        "n_oos_leads_too_short": n_leads,
        "baselines": baselines,
        "cells": results,
    }

    with open(OUT_JSON, "w") as f:
        json.dump(summary, f, indent=2)

    print("\n=== BASELINES (OOS) ===")
    for k, v in baselines.items():
        print(f"  {k}: n={v['n']} ({v['n_games']}g, {v['n_days']}d) hit={v['hit']} ask={v['mean_ask']} bp={v['mean_book_p']} roi_ceil={v['roi_ceil']} gCI={v['gCI']}")

    print("\n=== 24 FORMAL CELLS (OOS primary, IS secondary) ===")
    for r in results:
        o = r["OOS"]
        is_ = r["IS"]
        print(
            f"{r['cell']:24s} | OOS n={o['n']:4d} ({o['n_games']:3d}g,{o['n_days']}d) "
            f"hit={str(o['hit']):6s} ask={str(o['mean_ask']):6s} roi_c={str(o['roi_ceil']):7s} "
            f"gCI={str(o['gCI']):18s} bh={str(o['bh_q']):6s} holm={str(o['holm_q']):6s} "
            f"| IS n={is_['n']:4d} roi_c={str(is_['roi_ceil']):7s} | {r['verdict']}"
        )

    # Write concise MD report
    md_lines = [
        "# Exp 313 — Cross-Venue Sharp-Book (Pinnacle & FanDuel) vs Kalshi Pricing Dislocation & Lead-Lag",
        "",
        f"- **Spec SHA-256:** `{spec_sha}` (hash-locked `exp313_spec.md`)",
        f"- **Coverage:** Pinnacle exact two-way matched = **{len(pinn_rows)}** (IS {summary['pinnacle_matched_is']}, OOS {summary['pinnacle_matched_oos']}); FanDuel full-game NBA K+ matched = **{len(fd_rows)}** (IS {summary['fanduel_matched_is']}, OOS {summary['fanduel_matched_oos']}).",
        f"- **IS-only FanDuel power de-vig:** `alpha = {best_alpha:.2f}` (IS log-loss `{raw_ll:.5f} -> {best_ll:.5f}`).",
        f"- **Formal OOS Verdict:** **{n_winners}/24 WINNERS**, **{n_leads}/24 LEAD_TOO_SHORT**.",
        "",
        "## OOS Results Table (24 Formal Cells, Cent-Ceil Taker Fee)",
        "",
        "| Cell | OOS n (g, d) | Hit | Ask | Book p | ROI ceil | ROI exact | Game 95% CI | Date 95% CI | BH q | Holm q | IS n / ROI | Verdict |",
        "|---|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---|---|",
    ]
    for r in results:
        o = r["OOS"]
        is_ = r["IS"]
        fmt_pct = lambda x: "NA" if x is None else f"{x*100:+.2f}%"
        fmt_ci = lambda c: "NA" if c[0] is None else f"[{c[0]*100:+.2f}%, {c[1]*100:+.2f}%]"
        fmt_p = lambda x: "NA" if x is None else f"{x:.3f}"
        md_lines.append(
            f"| {r['cell']} | {o['n']} ({o['n_games']}g, {o['n_days']}d) | {fmt_p(o['hit'])} | {fmt_p(o['mean_ask'])} | {fmt_p(o['mean_book_p'])} | "
            f"{fmt_pct(o['roi_ceil'])} | {fmt_pct(o['roi_exact'])} | {fmt_ci(o['gCI'])} | {fmt_ci(o['dCI'])} | "
            f"{fmt_p(o['bh_q'])} | {fmt_p(o['holm_q'])} | {is_['n']} / {fmt_pct(is_['roi_ceil'])} | {r['verdict']} |"
        )
    with open(OUT_MD, "w") as f:
        f.write("\n".join(md_lines) + "\n")
    print(f"\nSaved {OUT_JSON} and {OUT_MD}")


if __name__ == "__main__":
    main()
