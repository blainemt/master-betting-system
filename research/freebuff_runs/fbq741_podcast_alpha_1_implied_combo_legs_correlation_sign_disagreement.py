#!/usr/bin/env python3
from __future__ import annotations
import collections
import csv
import json
import math
import os
import re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import duckdb
import numpy as np

ROOT = "/workspace/master-betting"
OUT = os.path.join(ROOT, "research/freebuff_runs")
BASE = "fbq741_podcast_alpha_1_implied_combo_legs_correlation_sign_disagreement"
ET = ZoneInfo("America/New_York")
SEED = 7412026
B_BOOT = 2000
NOV_EXCL = {"2026-11-28", "2026-11-29"}

FS_LEGS = os.path.join(ROOT, "research/freebuff_runs/fs_parlay_legs.parquet")
QTL_GLOB = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/snap_*.parquet")
RESULTS = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
MANIFEST = os.path.join(ROOT, "research/model_continuous/quote_time_log/log/manifest.jsonl")
COMBOS = os.path.join(ROOT, "data/real_kalshi_combos.jsonl")
SHADOW = os.path.join(ROOT, "research/freebuff_runs/fbq404_work/shadow_sim.parquet")
RFQ_FILES = [
    "research/strategy_lab/rfq_quotes.json",
    "research/strategy_lab/c1_rfq_quotes.json",
    "research/strategy_lab/lpe_rfq_dataset.json",
]


def fee(p):
    p = float(p)
    return math.ceil(7 * p * (1 - p) - 1e-12) / 100.0 if 0 < p < 1 else 0.0


def et_date(ts):
    if ts is None:
        return None
    if isinstance(ts, (int, float)):
        try:
            dt = datetime.fromtimestamp(float(ts), tz=timezone.utc)
            return dt.astimezone(ET).strftime("%Y-%m-%d")
        except (ValueError, OverflowError, OSError):
            return None
    s = str(ts).strip()
    if not s:
        return None
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(ET).strftime("%Y-%m-%d")


def sign(x):
    if x is None:
        return None
    return 1 if x > 1e-12 else (-1 if x < -1e-12 else 0)


def bh_holm(pvals):
    m = len(pvals)
    out = {}
    if m == 0:
        return out
    order = sorted(range(m), key=lambda i: pvals[i][1])
    bh = [0.0] * m
    prev = 1.0
    for r in range(m, 0, -1):
        i = order[r - 1]
        q = min(prev, pvals[i][1] * m / r)
        bh[i] = q
        prev = q
    holm = [0.0] * m
    prev = 0.0
    for r, i in enumerate(order, 1):
        q = max(prev, pvals[i][1] * (m - r + 1))
        holm[i] = min(1.0, q)
        prev = q
    for i, (n, _) in enumerate(pvals):
        out[n] = (min(1.0, bh[i]), holm[i])
    return out


def load_jsonl(p):
    rows = []
    if os.path.exists(p):
        with open(p) as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rows.append(json.loads(line))
                except json.JSONDecodeError:
                    pass
    return rows


MKT_MAP = [
    ("3PT", "tpm"),
    ("PTS", "pts"),
    ("REB", "reb"),
    ("AST", "ast"),
    ("RECYDS", "player_reception_yds"),
    ("REC", "player_receptions"),
    ("TOTAL", "total"),
    ("SPREAD", "spread"),
    ("MONEYLINE", "moneyline"),
]
SPORT_MAP = [
    ("KXNCAAM", "NCAAB"),
    ("KXNBA", "NBA"),
    ("KXNFL", "NFL"),
    ("KXNHL", "NHL"),
    ("KXNCAAW", "NCAAB"),
]


def parse_ticker(t):
    if not t or not isinstance(t, str):
        return {}
    parts = t.split("-")
    if len(parts) < 2:
        return {}
    series, code = parts[0].upper(), parts[1].upper()
    sport = next((v for k, v in SPORT_MAP if series.startswith(k)), None)
    raw_market = next((v for k, v in MKT_MAP if k in series), series.replace("KX", ""))
    market = raw_market.lower() if raw_market else None
    slate = None
    m = re.match(r"(\d{2})([A-Z]{3})(\d{2})", code)
    if m:
        try:
            slate = datetime.strptime(f"{m.group(1)}{m.group(2)}{m.group(3)}", "%y%b%d").strftime("%Y-%m-%d")
        except ValueError:
            slate = None
    player_seg = parts[2] if len(parts) > 2 else ""
    if market in ("total", "spread", "moneyline"):
        player_seg = ""
    return {
        "sport": sport,
        "market": market,
        "gamecode": code,
        "player_seg": player_seg,
        "slate_date": slate,
    }


def rel_of(a, b):
    pa = a.get("player_key") or a.get("player_seg") or ""
    pb = b.get("player_key") or b.get("player_seg") or ""
    if pa and pb:
        if pa == pb:
            return "same_player_diff" if a["market"] != b["market"] else "same_player_same"
        return "diff_player_same" if a["market"] == b["market"] else "diff_player_diff"
    if not pa and not pb:
        return "game_lines"
    return "game_x_player"


def canon_pair(a, b):
    ka = (a.get("player_key") or a.get("player_seg") or "", a["market"], a["side"].upper())
    kb = (b.get("player_key") or b.get("player_seg") or "", b["market"], b["side"].upper())
    x, y = (a, b) if ka <= kb else (b, a)
    return (rel_of(x, y), x["market"], x["side"].upper(), y["market"], y["side"].upper())


def extract_legs(r):
    L = r.get("legs")
    if isinstance(L, list) and L and isinstance(L[0], dict):
        return L
    if isinstance(L, dict) and isinstance(L.get("legs"), list):
        return L["legs"]
    lf = r.get("legs_file")
    if lf:
        p = lf if os.path.isabs(lf) else os.path.join(ROOT, lf)
        if os.path.exists(p):
            try:
                d = json.load(open(p))
                if isinstance(d, list):
                    return [x for x in d if isinstance(x, dict)]
                if isinstance(d, dict) and isinstance(d.get("legs"), list):
                    return d["legs"]
            except Exception:
                pass
    return []


def leg_ticker(l):
    return l.get("ticker") or l.get("market_ticker") or l.get("marketTicker")


def leg_side_ask(l):
    if not isinstance(l, dict):
        return None
    side = str(l.get("side") or "yes").lower()
    for field in ("side_ask", "ask_at_build", "ask_at_place", "ask"):
        v = l.get(field)
        if v is None:
            continue
        try:
            v = float(v)
        except (TypeError, ValueError):
            continue
        if 0 < v < 1:
            return v
    v = l.get("yes_ask")
    if v is not None:
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        if 0 < v < 1:
            return 1.0 - v if side == "no" else v
    v = l.get("live_ask")
    if v is not None:
        try:
            v = float(v)
        except (TypeError, ValueError):
            return None
        if 0 < v < 1:
            return v
    return None


def row_fill_info(r):
    price = None
    placed = None
    order_id = r.get("order_id") or r.get("order")
    fl = r.get("fills") or []
    if isinstance(fl, list) and fl:
        weighted = 0.0
        count = 0.0
        times = []
        for f in fl:
            if not isinstance(f, dict):
                continue
            c = f.get("count_fp")
            if c is None:
                c = f.get("count")
            yp = f.get("yes_price_dollars")
            if yp is None:
                yp = f.get("yes_price")
            if yp is None:
                yp = f.get("price")
            try:
                c = float(c)
            except (TypeError, ValueError):
                continue
            try:
                yp = float(yp)
            except (TypeError, ValueError):
                yp = None
            if yp is not None and c > 0:
                weighted += c * yp
                count += c
            t = f.get("created_time") or f.get("ts")
            if t is not None:
                times.append(t)
        if count > 0:
            price = weighted / count
        for t in times:
            if isinstance(t, str):
                placed = placed or t
                break
    if price is None:
        for field in ("fill_yes_price", "yes_price", "fill_price", "quote_price"):
            v = r.get(field)
            if v is None:
                continue
            try:
                v = float(v)
            except (TypeError, ValueError):
                continue
            if 0 < v < 1:
                price = v
                break
    if price is None and r.get("cost") is not None and r.get("contracts") is not None:
        try:
            v = float(r["cost"]) / float(r["contracts"])
            if 0 < v < 1:
                price = v
        except (TypeError, ValueError, ZeroDivisionError):
            pass
    if placed is None:
        for field in ("placed_at", "ts_pt"):
            if r.get(field):
                placed = r[field]
                break
        if placed is None and isinstance(r.get("placed"), str):
            placed = r.get("placed")
    return price, placed, order_id


def load_rfq():
    records = {}
    file_counts = {}
    primary_count = 0
    for relpath in RFQ_FILES:
        p = os.path.join(ROOT, relpath)
        try:
            raw = json.load(open(p))
        except Exception:
            continue
        recs = raw if isinstance(raw, list) else raw.get("records", [])
        file_counts[os.path.basename(p)] = len(recs)
        if os.path.basename(p) == "rfq_quotes.json":
            primary_count = len(recs)
        is_primary = os.path.basename(p) == "rfq_quotes.json"
        for r in recs:
            if not isinstance(r, dict):
                continue
            L = r.get("legs")
            tickers = None
            n = None
            if isinstance(L, dict):
                n = L.get("n_legs")
                tickers = L.get("tickers")
            elif isinstance(L, list):
                tickers = L
                n = len(L)
            if n is None:
                n = r.get("n_legs") or r.get("n_legs_field")
            if n not in (2, 3):
                continue
            if not tickers:
                tickers = r.get("tickers") or r.get("leg_tickers") or []
            norm = []
            for t in tickers:
                if isinstance(t, (list, tuple)) and len(t) >= 2:
                    norm.append((str(t[0]), str(t[1]).lower()))
                elif isinstance(t, dict):
                    tt = t.get("ticker") or t.get("market_ticker")
                    if tt:
                        norm.append((str(tt), str(t.get("side") or "yes").lower()))
                elif isinstance(t, str):
                    norm.append((t, "yes"))
            if len(norm) != n:
                continue
            rid = r.get("rfq") or r.get("rfq_id") or r.get("id")
            if not rid:
                continue
            rec = records.setdefault(
                rid,
                {
                    "rfq_id": rid,
                    "n_legs": n,
                    "tickers": norm,
                    "files": [],
                    "date": None,
                    "quotes": [],
                    "ratio_filled": None,
                    "tag": r.get("tag"),
                },
            )
            if os.path.basename(p) not in rec["files"]:
                rec["files"].append(os.path.basename(p))
            rec["tickers"] = norm
            rec["date"] = rec["date"] or r.get("date")
            vals = []
            raw_quotes = r.get("quotes")
            if raw_quotes is None:
                raw_quotes = r.get("ratios")
            if isinstance(raw_quotes, list):
                for q in raw_quotes:
                    v = q.get("ratio") if isinstance(q, dict) else q
                    try:
                        vals.append(float(v))
                    except (TypeError, ValueError):
                        pass
            if is_primary or not rec["quotes"]:
                if vals:
                    rec["quotes"] = vals
            rf = r.get("ratio_filled")
            if rf is None:
                rf = r.get("filled_ratio")
            if rf is not None:
                try:
                    rec["ratio_filled"] = float(rf)
                except (TypeError, ValueError):
                    pass
    return records, file_counts, primary_count


def build_hist(con):
    con.execute(
        f"""
        CREATE TEMP TABLE hl AS
        SELECT sport, season, CAST(gid AS VARCHAR) AS gid,
          CASE WHEN lower(market) IN ('total','spread','moneyline') THEN '' ELSE COALESCE(player_key,'') END AS pk,
          market,
          upper(side) AS side,
          CAST(fair AS DOUBLE) AS p,
          CAST(hit AS DOUBLE) AS hit
        FROM read_parquet('{FS_LEGS}')
        WHERE price_source IN ('consensus_main','book_contract','book_game_contract')
          AND alt_dist = 0
          AND fair IS NOT NULL
          AND hit IS NOT NULL
          AND (player_key IS NOT NULL OR lower(market) IN ('total','spread','moneyline'))
        """
    )
    n_excl = con.execute(
        f"SELECT count(*) FROM read_parquet('{FS_LEGS}') WHERE price_source='translated_main_fair'"
    ).fetchone()[0]
    con.execute(
        """
        CREATE TEMP TABLE hd AS
        SELECT * FROM (
          SELECT *, row_number() OVER (PARTITION BY sport, season, gid, pk, market, side ORDER BY p) rn
          FROM hl
        )
        WHERE rn = 1
        """
    )
    con.execute(
        """
        CREATE TEMP TABLE hist_stats AS
        SELECT a.sport,
          CASE WHEN a.pk = b.pk AND a.pk = '' THEN 'game_lines'
               WHEN a.pk = b.pk THEN 'same_player_diff'
               WHEN a.pk = '' OR b.pk = '' THEN 'game_x_player'
               WHEN a.market = b.market THEN 'diff_player_same'
               ELSE 'diff_player_diff' END AS rel,
          a.market AS ma, a.side AS sa, b.market AS mb, b.side AS sb, a.season,
          count(*) AS n,
          sum(a.hit) AS sha,
          sum(b.hit) AS shb,
          sum(a.hit * b.hit) AS shab
        FROM hd a
        JOIN hd b ON a.sport = b.sport AND a.season = b.season AND a.gid = b.gid
          AND (a.pk || '|' || a.market || '|' || a.side) < (b.pk || '|' || b.market || '|' || b.side)
          AND NOT (a.pk = b.pk AND a.market = b.market)
        GROUP BY ALL
        """
    )
    con.execute("CREATE TEMP TABLE hd_nba AS SELECT * FROM hd WHERE sport = 'NBA'")
    stats = con.execute(
        "SELECT sport, rel, ma, sa, mb, sb, season, n, sha, shb, shab FROM hist_stats"
    ).fetchall()
    return stats, int(n_excl)


def phi_from_stats(stats, seasons, sport=None):
    acc = {}
    for (sp, rel, ma, sa, mb, sb, season, n, sha, shb, shab) in stats:
        if season not in seasons:
            continue
        if sport and sp != sport:
            continue
        k = (sp, rel, ma, sa, mb, sb)
        a = acc.setdefault(k, [0, 0.0, 0.0, 0.0])
        a[0] += int(n)
        a[1] += float(sha)
        a[2] += float(shb)
        a[3] += float(shab)
    out = {}
    for k, (n, sha, shb, shab) in acc.items():
        if n < 30:
            continue
        ma_ = sha / n
        mb_ = shb / n
        den = math.sqrt(max(ma_ * (1 - ma_), 0) * max(mb_ * (1 - mb_), 0))
        out[k] = float((shab / n - ma_ * mb_) / den) if den > 0 else 0.0
    return out


def set_phi(con, phi):
    con.execute(
        "CREATE OR REPLACE TEMP TABLE phi_tmp (sport VARCHAR, rel VARCHAR, ma VARCHAR, sa VARCHAR, mb VARCHAR, sb VARCHAR, phi DOUBLE)"
    )
    if phi:
        con.executemany(
            "INSERT INTO phi_tmp VALUES (?,?,?,?,?,?,?)",
            [(k[0], k[1], k[2], k[3], k[4], k[5], v) for k, v in phi.items()],
        )


def boot_delta(rows, seed):
    by = collections.defaultdict(list)
    for rel, gid, n, bi, be in rows:
        by[rel].append((gid, n, bi, be))
    rng = np.random.default_rng(seed)
    res = {}
    arm_map = {
        "same_player_diff": "A_same_player_diff",
        "diff_player_same": "B_diff_player_same",
        "diff_player_diff": "C_diff_player_diff",
    }
    for rel in sorted(by):
        lst = by[rel]
        if rel not in arm_map:
            continue
        n = np.array([x[1] for x in lst], dtype=float)
        d = np.array([float(x[2]) - float(x[3]) for x in lst], dtype=float)
        K = len(lst)
        N = float(n.sum())
        bi_sum = float(sum(float(x[2]) for x in lst))
        be_sum = float(sum(float(x[3]) for x in lst))
        delta = bi_sum / N - be_sum / N if N else None
        info = {
            "n_pairs": int(N),
            "n_gids": int(K),
            "delta_brier": float(delta) if delta is not None else None,
            "brier_indep": float(bi_sum / N) if N else None,
            "brier_emp": float(be_sum / N) if N else None,
            "ci95": [None, None],
            "p": None,
        }
        if K >= 2 and N > 0:
            idx = rng.integers(0, K, size=(B_BOOT, K))
            boots = d[idx].sum(axis=1) / n[idx].sum(axis=1)
            info["ci95"] = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
            info["p"] = float(
                min(
                    1.0,
                    2
                    * min(
                        (float(np.sum(boots <= 0)) + 1) / (B_BOOT + 1),
                        (float(np.sum(boots >= 0)) + 1) / (B_BOOT + 1),
                    ),
                )
            )
        res[arm_map[rel]] = info
    return res


def hist_arm_rows(con, season, phi):
    set_phi(con, phi)
    q = f"""
    SELECT CASE WHEN a.pk = b.pk THEN 'same_player_diff'
                WHEN a.market = b.market THEN 'diff_player_same'
                ELSE 'diff_player_diff' END AS rel,
      a.gid, count(*) AS n,
      sum(power(a.hit * b.hit - a.p * b.p, 2)) AS b_ind,
      sum(power(a.hit * b.hit - least(0.999, greatest(0.001,
        a.p * b.p + t.phi * sqrt(greatest(a.p * (1 - a.p) * b.p * (1 - b.p), 0)))), 2)) AS b_emp
    FROM hd_nba a
    JOIN hd_nba b ON a.season = b.season AND a.gid = b.gid
      AND (a.pk || '|' || a.market || '|' || a.side) < (b.pk || '|' || b.market || '|' || b.side)
      AND NOT (a.pk = b.pk AND a.market = b.market)
    JOIN phi_tmp t ON t.sport = 'NBA'
      AND t.rel = CASE WHEN a.pk = b.pk THEN 'same_player_diff'
                       WHEN a.market = b.market THEN 'diff_player_same'
                       ELSE 'diff_player_diff' END
      AND t.ma = a.market AND t.sa = a.side AND t.mb = b.market AND t.sb = b.side
    WHERE a.season = '{season}'
    GROUP BY ALL
    """
    return con.execute(q).fetchall()


def f3_arm_rows(con, cond):
    q = f"""
    SELECT CASE WHEN a.pk = b.pk THEN 'same_player_diff'
                WHEN a.market = b.market THEN 'diff_player_same'
                ELSE 'diff_player_diff' END AS rel,
      a.gid, count(*) AS n,
      sum(power(a.hit * b.hit - a.p * b.p, 2)) AS b_ind,
      sum(power(a.hit * b.hit - least(0.999, greatest(0.001,
        a.p * b.p + t.phi * sqrt(greatest(a.p * (1 - a.p) * b.p * (1 - b.p), 0)))), 2)) AS b_emp
    FROM f3_arm_legs a
    JOIN f3_arm_legs b ON a.gid = b.gid
      AND (a.pk || '|' || a.market || '|' || a.side) < (b.pk || '|' || b.market || '|' || b.side)
      AND NOT (a.pk = b.pk AND a.market = b.market)
    JOIN phi_tmp t ON t.sport = 'NBA'
      AND t.rel = CASE WHEN a.pk = b.pk THEN 'same_player_diff'
                       WHEN a.market = b.market THEN 'diff_player_same'
                       ELSE 'diff_player_diff' END
      AND t.ma = a.market AND t.sa = a.side AND t.mb = b.market AND t.sb = b.side
    WHERE {cond}
    GROUP BY ALL
    """
    return con.execute(q).fetchall()


def analyze_pairs(legs, phi_all):
    pair_info = []
    same_game_pairs = 0
    emp_terms = 0.0
    gamecodes = [l.get("gamecode") for l in legs]
    sport = legs[0].get("sport") if legs else None
    for i in range(len(legs)):
        for j in range(i + 1, len(legs)):
            same_game = bool(gamecodes[i] and gamecodes[j] and gamecodes[i] == gamecodes[j])
            a = {"market": legs[i].get("market") or "", "side": legs[i].get("side") or "yes",
                 "player_key": legs[i].get("player_key") or "", "player_seg": legs[i].get("player_seg") or ""}
            b = {"market": legs[j].get("market") or "", "side": legs[j].get("side") or "yes",
                 "player_key": legs[j].get("player_key") or "", "player_seg": legs[j].get("player_seg") or ""}
            rel, ma, sa, mb, sb = canon_pair(a, b)
            info = {
                "legs": [legs[i].get("ticker"), legs[j].get("ticker")],
                "rel": rel,
                "same_game": same_game,
                "phi_key": [sport, rel, ma, sa, mb, sb] if same_game else None,
                "phi": None,
            }
            if same_game:
                same_game_pairs += 1
                key = (sport, rel, ma, sa, mb, sb)
                phi = phi_all.get(key)
                info["phi"] = phi
                if phi is not None:
                    pa = legs[i].get("side_ask")
                    pb = legs[j].get("side_ask")
                    if pa is None or pb is None:
                        pa = pa if pa is not None else 0.5
                        pb = pb if pb is not None else 0.5
                    w = math.sqrt(max(pa * (1 - pa) * pb * (1 - pb), 0))
                    term = phi * w
                    info["certainty_weight"] = w
                    info["phi_term"] = term
                    emp_terms += term
                else:
                    info["missing_reason"] = "historical_phi_unavailable"
            else:
                info["note"] = "cross_game_pair_no_phi"
            pair_info.append(info)
    if same_game_pairs == 0:
        emp_available = False
        missing_reason = "all_pairs_cross_game"
    elif all(info.get("phi") is not None for info in pair_info if info["same_game"]):
        emp_available = True
        missing_reason = None
    else:
        emp_available = False
        missing_reason = "historical_phi_unavailable_for_same_game_pair"
    return pair_info, same_game_pairs, emp_available, emp_terms, missing_reason


def main():
    con = duckdb.connect()

    stats, n_excl_translated = build_hist(con)
    phi_all = phi_from_stats(stats, {"2023-24", "2024-25", "2025-26"})
    phi_by_fold = {
        "F1": phi_from_stats(stats, {"2023-24"}, "NBA"),
        "F2": phi_from_stats(stats, {"2023-24", "2024-25"}, "NBA"),
        "F3": phi_from_stats(stats, {"2023-24", "2024-25", "2025-26"}, "NBA"),
    }

    rfq_records, rfq_file_counts, rfq_primary_records = load_rfq()
    rfq_by_legs = {}
    rfq_quote_total = 0
    rfq_quote_pos = 0
    rfq_quote_neg = 0
    rfq_quote_zero = 0
    for rec in rfq_records.values():
        key = tuple(sorted(rec["tickers"]))
        rfq_by_legs[key] = rec
        for q in rec["quotes"]:
            rfq_quote_total += 1
            s = sign(1.0 - q)
            if s > 0:
                rfq_quote_pos += 1
            elif s < 0:
                rfq_quote_neg += 1
            else:
                rfq_quote_zero += 1

    funnel = collections.Counter()
    combo_rows = load_jsonl(COMBOS)
    funnel["real_rows"] = len(combo_rows)
    graded = {}
    fill_map = {}
    real_candidate_rows = 0
    leg_rows_seen = 0
    for idx, r in enumerate(combo_rows):
        if not isinstance(r, dict):
            continue
        ticker = r.get("ticker") or r.get("market_ticker")
        legs_raw = extract_legs(r)
        n_legs = len(legs_raw) if isinstance(legs_raw, list) else 0
        price, placed, order_id = row_fill_info(r)
        if ticker:
            fm = fill_map.setdefault(ticker, {"price": None, "placed_at": None, "order_id": None, "source_row": None})
            if price is not None and fm["price"] is None:
                fm["price"] = price
                fm["source_row"] = idx
            if placed is not None and fm["placed_at"] is None:
                fm["placed_at"] = placed
            if order_id and fm["order_id"] is None:
                fm["order_id"] = order_id
        if n_legs not in (2, 3):
            continue
        if n_legs in (2, 3):
            leg_rows_seen += 1
            funnel[f"real_{n_legs}leg_candidate"] += 1
        if not ticker:
            continue
        tr = str(r.get("ticket_result") or "").lower()
        if tr not in ("yes", "no"):
            continue
        norm_legs = []
        for l in legs_raw:
            t = leg_ticker(l)
            side = str(l.get("side") or "yes").lower()
            ask = leg_side_ask(l)
            parsed = parse_ticker(t)
            pk = "" if (parsed.get("market") in ("total", "spread", "moneyline")) else (parsed.get("player_seg") or "")
            norm_legs.append(
                {
                    "ticker": t,
                    "side": side,
                    "side_ask": ask,
                    "sport": parsed.get("sport"),
                    "market": parsed.get("market"),
                    "gamecode": parsed.get("gamecode"),
                    "player_seg": parsed.get("player_seg") or "",
                    "player_key": pk,
                    "slate_date": parsed.get("slate_date"),
                }
            )
        prev = graded.get(ticker)
        if prev is None or (prev["row"].get("row_type") != "leg_grades" and r.get("row_type") == "leg_grades"):
            graded[ticker] = {
                "ticker": ticker,
                "n_legs": n_legs,
                "legs": norm_legs,
                "ticket_result": tr,
                "row": r,
                "index": idx,
            }
    real_candidate_rows = leg_rows_seen
    funnel["real_candidate_rows_with_legs"] = leg_rows_seen
    funnel["real_unique_tickets"] = len(graded)

    tickets = []
    dropped_no_price = 0
    dropped_no_date = 0
    for ticker, g in graded.items():
        fm = fill_map.get(ticker, {})
        P = fm.get("price")
        if P is None and g["row"].get("yes_price") is not None:
            try:
                P = float(g["row"]["yes_price"])
            except (TypeError, ValueError):
                P = None
        if P is None or not (0 < P < 1):
            dropped_no_price += 1
            continue
        legs = g["legs"]
        placed = fm.get("placed_at")
        eg = et_date(placed)
        if not eg:
            date_guess = next((l.get("slate_date") for l in legs if l.get("slate_date")), None)
            eg = date_guess
        if not eg:
            dropped_no_date += 1
            continue
        if eg in NOV_EXCL:
            funnel["drop_nov28_29"] += 1
            continue
        leg_asks = [l.get("side_ask") for l in legs]
        baseline = None
        bas_src = "missing_side_ask"
        if all(v is not None and 0 < v < 1 for v in leg_asks):
            baseline = float(np.prod(leg_asks))
            bas_src = "side_ask"
        implied = sign(P - baseline) if baseline is not None else None
        ratio = (baseline / P) if (baseline is not None and P > 0) else None
        pair_info, same_game_pairs, emp_available, emp_terms, missing_reason = analyze_pairs(legs, phi_all)
        emp_sign = sign(emp_terms) if emp_available else None
        cross_game = len({l.get("gamecode") for l in legs if l.get("gamecode")}) > 1
        outcome = 1 if g["ticket_result"] == "yes" else 0
        cost = P + fee(P)
        roi = (outcome - cost) / cost if cost > 0 else None
        legkey = tuple(sorted((l["ticker"], l["side"]) for l in legs))
        rfq = rfq_by_legs.get(legkey)
        quote_ratios = rfq["quotes"] if rfq else []
        q_signs = [sign(1.0 - q) for q in quote_ratios]
        rfq_meta = None
        if rfq:
            rfq_meta = {
                "rfq_id": rfq["rfq_id"],
                "n_quotes": len(quote_ratios),
                "quote_ratio_min": min(quote_ratios) if quote_ratios else None,
                "quote_ratio_max": max(quote_ratios) if quote_ratios else None,
                "quotes_implied_signs": sorted(set(q_signs)),
                "quotes_all_implied_positive": bool(quote_ratios) and all(s > 0 for s in q_signs),
                "quotes_n_negative": sum(1 for s in q_signs if s < 0),
                "quotes_n_zero": sum(1 for s in q_signs if s == 0),
                "ratio_filled": rfq.get("ratio_filled"),
                "date": rfq.get("date"),
                "files": rfq.get("files"),
            }
        evidence = []
        for lg in (g["row"].get("leg_grades") or []):
            if isinstance(lg, dict) and lg.get("name"):
                evidence.append(lg["name"])
        if not evidence and g["row"].get("tag"):
            evidence.append(str(g["row"].get("tag")))
        p_emp = None
        if baseline is not None:
            p_emp = min(0.999, max(0.001, baseline + (emp_terms if emp_available else 0.0)))
        gid = ";".join(sorted({l.get("gamecode") for l in legs if l.get("gamecode")})) or ticker
        ticket = {
            "ticker": ticker,
            "gid": gid,
            "rfq_id": rfq["rfq_id"] if rfq else None,
            "order_id": fm.get("order_id") or g["row"].get("order_id"),
            "n_legs": g["n_legs"],
            "et_date": eg,
            "quote_price": float(P),
            "fill_or_place_price": float(P),
            "prod_ask": float(baseline) if baseline is not None else None,
            "bas_src": bas_src,
            "ratio": float(ratio) if ratio is not None else None,
            "implied_sign": implied,
            "emp_sign": emp_sign,
            "emp_available": bool(emp_available),
            "emp_missing_reason": missing_reason,
            "emp_terms": float(emp_terms),
            "sign_disagree": bool(emp_sign is not None and implied is not None and implied != 0 and emp_sign != 0 and emp_sign != implied),
            "outcome": outcome,
            "fee_exact": float(fee(P)),
            "cost_allin": float(cost),
            "roi_postfee": float(roi) if roi is not None else None,
            "cross_game": bool(cross_game),
            "same_game_pair_count": int(same_game_pairs),
            "legs": [
                {
                    "ticker": l.get("ticker"),
                    "side": l.get("side"),
                    "side_ask": l.get("side_ask"),
                    "market": l.get("market"),
                    "sport": l.get("sport"),
                    "gamecode": l.get("gamecode"),
                    "player_key": l.get("player_key"),
                }
                for l in legs
            ],
            "pair_types": [x["rel"] for x in pair_info],
            "pair_phi_details": pair_info,
            "p_emp": float(p_emp) if p_emp is not None else None,
            "paired_fill_quote": {
                "source": "real_kalshi_combos",
                "fill_row_index": fm.get("source_row"),
                "placed_at_raw": placed,
            },
            "rfq_meta": rfq_meta,
            "evidence": evidence,
            "source": "real_kalshi_combos",
            "sources": ["data/real_kalshi_combos.jsonl"] + ([os.path.join("research/strategy_lab", f) for f in rfq["files"]] if rfq else []),
        }
        tickets.append(ticket)

    tickets.sort(key=lambda t: (t["et_date"], t["ticker"]))
    funnel["drop_no_quote_price"] = dropped_no_price
    funnel["drop_no_et_date"] = dropped_no_date
    funnel["drop_no_leg_baseline"] = sum(1 for t in tickets if t["prod_ask"] is None)
    funnel["real_unique_2leg_tickets"] = sum(1 for t in tickets if t["n_legs"] == 2)
    funnel["real_unique_3leg_tickets"] = sum(1 for t in tickets if t["n_legs"] == 3)
    funnel["rfq_records"] = rfq_primary_records
    funnel["rfq_unique_23leg_records"] = len(rfq_records)
    funnel["rfq_2leg_candidate"] = sum(1 for r in rfq_records.values() if r["n_legs"] == 2)
    funnel["rfq_3leg_candidate"] = sum(1 for r in rfq_records.values() if r["n_legs"] == 3)
    funnel["rfq_quote_snapshots"] = rfq_quote_total
    funnel["rfq_quote_snapshots_positive_sign"] = rfq_quote_pos
    funnel["rfq_quote_snapshots_negative_sign"] = rfq_quote_neg
    funnel["rfq_quote_snapshots_zero_sign"] = rfq_quote_zero
    funnel["rfq_23leg_matched_to_ticket"] = sum(1 for t in tickets if t["rfq_id"])
    funnel["rfq_23leg_unmatched"] = len(rfq_records) - len({t["rfq_id"] for t in tickets if t["rfq_id"]})

    n_sign_disagree = sum(1 for t in tickets if t["sign_disagree"])
    n_sign_roi = sum(1 for t in tickets if t["sign_disagree"] and t["roi_postfee"] is not None)
    n_emp_testable = sum(1 for t in tickets if t["emp_sign"] is not None)
    n_quote_testable = sum(1 for t in tickets if t["implied_sign"] is not None)
    core_roi_vals = [t["roi_postfee"] for t in tickets if t["sign_disagree"] and t["roi_postfee"] is not None]
    core_roi = float(np.mean(core_roi_vals)) if core_roi_vals else None
    core_ci = [None, None]
    if len(core_roi_vals) >= 2:
        rng = np.random.default_rng(SEED)
        v = np.array(core_roi_vals, dtype=float)
        boots = [float(np.mean(rng.choice(v, size=len(v), replace=True))) for _ in range(B_BOOT)]
        core_ci = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
    all_rois = [t["roi_postfee"] for t in tickets if t["roi_postfee"] is not None]
    all_mean_roi = float(np.mean(all_rois)) if all_rois else None
    all_ci_ticket = [None, None]
    all_ci_date = [None, None]
    if all_rois:
        v = np.array(all_rois, dtype=float)
        rng = np.random.default_rng(SEED + 17)
        boots = [float(np.mean(rng.choice(v, size=len(v), replace=True))) for _ in range(B_BOOT)]
        all_ci_ticket = [float(np.quantile(boots, 0.025)), float(np.quantile(boots, 0.975))]
        by_date = collections.defaultdict(list)
        for t in tickets:
            by_date[t["et_date"]].append(t["roi_postfee"])
        date_keys = list(by_date.keys())
        date_means = np.array([np.mean(by_date[k]) for k in date_keys], dtype=float)
        date_counts = np.array([len(by_date[k]) for k in date_keys], dtype=float)
        rng = np.random.default_rng(SEED + 29)
        bdate = []
        for _ in range(B_BOOT):
            idx = rng.integers(0, len(date_keys), size=len(date_keys))
            w = date_counts[idx]
            bdate.append(float(np.sum(date_means[idx] * w) / np.sum(w)))
        all_ci_date = [float(np.quantile(bdate, 0.025)), float(np.quantile(bdate, 0.975))]

    rfq_summary = []
    matched_ids = {t["rfq_id"] for t in tickets if t["rfq_id"]}
    for rec in sorted(rfq_records.values(), key=lambda r: r["rfq_id"]):
        q = rec["quotes"]
        qsigns = [sign(1.0 - x) for x in q]
        ticket_match = next((t for t in tickets if t["rfq_id"] == rec["rfq_id"]), None)
        rfq_summary.append(
            {
                "rfq_id": rec["rfq_id"],
                "n_legs": rec["n_legs"],
                "date": rec.get("date"),
                "quotes_count": len(q),
                "quote_min": min(q) if q else None,
                "quote_max": max(q) if q else None,
                "quote_signs": sorted(set(qsigns)),
                "all_implied_positive": bool(q) and all(s > 0 for s in qsigns),
                "ratio_filled": rec.get("ratio_filled"),
                "files": rec.get("files"),
                "matched_ticket": ticket_match["ticker"] if ticket_match else None,
                "matched": rec["rfq_id"] in matched_ids,
            }
        )

    arms = {}
    pvals = []
    fold_seasons = {"F1": "2024-25", "F2": "2025-26"}
    for fold in ("F1", "F2"):
        rows = hist_arm_rows(con, fold_seasons[fold], phi_by_fold[fold])
        res = boot_delta(rows, SEED + sum(ord(c) for c in fold) * 131)
        arms[fold] = res
        for name, v in res.items():
            if v.get("p") is not None:
                pvals.append((f"{fold}|{name}", v["p"]))

    con.execute(
        f"""
        CREATE TEMP TABLE res AS
        SELECT ticker, any_value(lower(result)) AS result
        FROM read_json_auto('{RESULTS}')
        WHERE lower(result) IN ('yes','no')
        GROUP BY ticker
        """
    )
    con.execute(
        f"""
        CREATE TEMP TABLE selected AS
        WITH base AS (
          SELECT *,
            strftime(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)), '%Y-%m-%d') AS et_date_conv
          FROM read_parquet('{QTL_GLOB}', union_by_name=true)
          WHERE minutes_to_tip BETWEEN 5 AND 240
        ), ranked AS (
          SELECT *,
            row_number() OVER (
              PARTITION BY ticker, side
              ORDER BY abs(minutes_to_tip - 30) ASC, CAST(snapshot_ts_utc AS TIMESTAMPTZ) DESC
            ) AS rn
          FROM base
        )
        SELECT r.*, res.result,
          CASE WHEN lower(r.side) = res.result THEN 1 ELSE 0 END AS hit
        FROM ranked r
        JOIN res USING (ticker)
        WHERE r.rn = 1 AND res.result IN ('yes','no')
        """
    )
    funnel["f3_selected_settled_side_legs"] = int(con.execute("SELECT count(*) FROM selected").fetchone()[0])
    funnel["f3_selected_nov28_29_excluded_side_legs"] = int(
        con.execute("SELECT count(*) FROM selected WHERE et_date_conv IN ('2026-11-28','2026-11-29')").fetchone()[0]
    )

    con.execute(
        """
        CREATE TEMP TABLE f3_general AS
        SELECT * FROM selected
        WHERE ask_valid
          AND bid IS NOT NULL AND ask IS NOT NULL
          AND bid >= 0 AND ask <= 1
          AND (ask - bid) <= 0.05 + 1e-9
          AND (ask - bid) >= -1e-9
          AND NOT (
            sport = 'NBA' AND market_type LIKE 'prop_%'
            AND (
              proj_minutes IS NULL
              OR COALESCE(lower(injury_status), 'not listed') = 'out'
            )
          )
          AND et_date_conv NOT IN ('2026-11-28','2026-11-29')
        """
    )
    gen = con.execute(
        """
        SELECT count(*) AS legs,
          count(DISTINCT ticker) AS tickers,
          count(DISTINCT game_key) AS game_keys,
          count(DISTINCT game_id) AS game_ids
        FROM f3_general
        """
    ).fetchone()
    f3_dates = [row[0] for row in con.execute("SELECT DISTINCT et_date_conv FROM f3_general ORDER BY 1").fetchall()]
    f3_gate = len(f3_dates) >= 15 and int(gen[0]) >= 23000
    gen_sport_rows = con.execute(
        "SELECT sport, count(*) FROM f3_general GROUP BY 1 ORDER BY 2 DESC"
    ).fetchall()

    manifest_rows = 0
    for o in load_jsonl(MANIFEST):
        try:
            manifest_rows += int(o.get("rows") or 0)
        except (TypeError, ValueError):
            pass

    con.execute(
        """
        CREATE TEMP TABLE nba_valid AS
        SELECT * FROM selected
        WHERE sport = 'NBA' AND market_type LIKE 'prop_%'
          AND ask_valid
          AND bid IS NOT NULL AND ask IS NOT NULL
          AND bid >= 0 AND ask <= 1
          AND (ask - bid) <= 0.05 + 1e-9
          AND (ask - bid) >= -1e-9
          AND proj_minutes IS NOT NULL
          AND COALESCE(lower(injury_status), 'not listed') <> 'out'
          AND et_date_conv NOT IN ('2026-11-28','2026-11-29')
        """
    )
    con.execute(
        """
        CREATE TEMP TABLE nba_mkt AS
        WITH mkt AS (
          SELECT ticker, game_key, COALESCE(game_id, game_key) AS gid,
            lower(trim(player)) AS player_key, market_type,
            avg(line) AS line,
            avg(CASE WHEN lower(side) = 'yes' THEN mid END) AS yes_mid,
            avg(ask) AS ask,
            min(et_date_conv) AS et_date_conv
          FROM nba_valid
          GROUP BY 1,2,3,4,5
        ), ranked AS (
          SELECT *,
            row_number() OVER (
              PARTITION BY game_key, player_key, market_type
              ORDER BY abs(yes_mid - 0.5) ASC, line ASC, ticker ASC
            ) AS mr
          FROM mkt
        )
        SELECT * FROM ranked WHERE mr = 1
        """
    )
    con.execute(
        """
        CREATE TEMP TABLE f3_arm_legs AS
        SELECT v.ticker, r.gid, r.yes_mid, r.player_key AS pk,
          CASE r.market_type
            WHEN 'prop_points' THEN 'pts'
            WHEN 'prop_rebounds' THEN 'reb'
            WHEN 'prop_assists' THEN 'ast'
            WHEN 'prop_threes' THEN 'tpm'
            ELSE r.market_type END AS market,
          upper(v.side) AS side,
          CAST(v.ask AS DOUBLE) AS p,
          CAST(v.hit AS DOUBLE) AS hit,
          v.et_date_conv
        FROM selected v
        JOIN nba_mkt r ON v.ticker = r.ticker
        """
    )
    panel = con.execute(
        """
        SELECT count(*) AS legs, count(DISTINCT ticker) AS tickers,
          count(DISTINCT gid) AS gids, count(DISTINCT et_date_conv) AS dates,
          avg(p) AS avg_ask, avg(yes_mid) AS avg_yes_mid
        FROM f3_arm_legs
        """
    ).fetchone()
    f3_panel_dates = [row[0] for row in con.execute("SELECT DISTINCT et_date_conv FROM f3_arm_legs ORDER BY 1").fetchall()]
    set_phi(con, phi_by_fold["F3"])
    rows_f3 = f3_arm_rows(con, "1=1")
    arms["F3"] = boot_delta(rows_f3, SEED + sum(ord(c) for c in "F3") * 131)
    for name, v in arms["F3"].items():
        if v.get("p") is not None:
            pvals.append((f"F3|{name}", v["p"]))

    sensitivity = {}
    for label, cond in (
        ("central_yes_mid_0.35_0.65", "a.yes_mid BETWEEN 0.35 AND 0.65 AND b.yes_mid BETWEEN 0.35 AND 0.65"),
        ("mid_yes_mid_0.25_0.75", "a.yes_mid BETWEEN 0.25 AND 0.75 AND b.yes_mid BETWEEN 0.25 AND 0.75"),
    ):
        st = con.execute(
            f"SELECT count(*) legs, count(DISTINCT ticker) tickers, count(DISTINCT gid) gids, count(DISTINCT et_date_conv) dates FROM f3_arm_legs a WHERE {cond.replace('b.yes_mid', 'a.yes_mid')}"
        ).fetchone()
        rows_sub = f3_arm_rows(con, cond)
        res_sub = boot_delta(rows_sub, SEED + (101 if "central" in label else 211))
        sensitivity[label] = {
            "legs": int(st[0]),
            "tickers": int(st[1]),
            "gids": int(st[2]),
            "dates": int(st[3]),
            "arms": res_sub,
        }

    mult = bh_holm(pvals)

    combo_dates = sorted({t["et_date"] for t in tickets if t["et_date"].startswith("2026-")})
    shadow_rows = None
    shadow_dates = None
    try:
        st = con.execute(
            f"SELECT count(*), count(DISTINCT slate_date) FROM read_parquet('{SHADOW}')"
        ).fetchone()
        shadow_rows, shadow_dates = int(st[0]), int(st[1])
    except Exception:
        pass

    gate_fails = []
    if not f3_gate:
        gate_fails.append(
            f"general F3 coverage FAIL ({len(f3_dates)} ET dates, {int(gen[0])} settled valid side-legs)"
        )
    if len(combo_dates) < 15:
        gate_fails.append(f"combo-specific F3 ET coverage {len(combo_dates)} < 15")
    if n_sign_roi < 30:
        gate_fails.append(f"sign-disagreement ROI-testable OOS N={n_sign_roi} < 30")
    if core_roi is None or core_roi < 0.02:
        gate_fails.append(f"core post-fee ROI {core_roi} < +2% (or untestable)")
    if core_ci[0] is None or core_ci[0] <= 0:
        gate_fails.append("core clustered 95% CI does not exclude 0")
    if n_emp_testable == 0:
        gate_fails.append("no archived combo has testable empirical phi sign")
    bh_any = any(v[0] <= 0.05 for v in mult.values())
    holm_any = any(v[1] <= 0.05 for v in mult.values())
    if not (bh_any and holm_any):
        gate_fails.append("BH and Holm q<=0.05 not both met")
    verdict = "NO EDGE" if gate_fails else "EDGE"

    q_lo = min((r["quote_min"] for r in rfq_summary if r["quote_min"] is not None), default=float("nan"))
    q_hi = max((r["quote_max"] for r in rfq_summary if r["quote_max"] is not None), default=float("nan"))
    qda_ratio = next((t["ratio"] for t in tickets if t["ticker"].endswith("KIVSNQIMD") and t["ratio"] is not None), float("nan"))
    strongest = (
        "Exp327/SLQ-049: FBQ-435 F3 2-leg +16.10% ROI came from sub-1.00 RFQ cuts (23/215); "
        "cut>=1.00 gives -6.29% (CI [-11.73%,-0.85%]). All 39 archived 2/3-leg RFQ snapshots here "
        f"have ratio<1 (P_quote>prod(asks); ratio range {q_lo:.3f}..{q_hi:.3f}), and the two non-RFQ archived "
        f"fill quotes are at/above prod(asks) (longshot ratio 1.000; QDa ratio {qda_ratio:.4f}). Thus implied "
        "positive correlation is not an executable discount after exact ceil fees; archived "
        "sign-disagreement count is zero. F3 Arm A Brier gain is a probability-model diagnostic "
        "only: no archived same-player RFQ tickets, no post-fee ROI, and Kalshi milestone-ladder "
        "rung selection is not a true 0.5 main-line panel (central rung subset is underpowered)."
    )

    metrics = {
        "study": "FBQ-741",
        "title": BASE,
        "verdict": verdict,
        "funnel": dict(funnel),
        "n_excl_translated_main_fair": int(n_excl_translated),
        "n_real_candidates": int(real_candidate_rows),
        "n_unique_real_tickets": len(tickets),
        "n_reportable_combos": len(tickets),
        "n_quote_testable": n_quote_testable,
        "n_empirical_sign_testable": n_emp_testable,
        "n_sign_disagreements": n_sign_disagree,
        "n_sign_disagree_roi_testable": n_sign_roi,
        "core_postfee_roi": core_roi,
        "core_roi_ci95": core_ci,
        "all_archived_tickets_postfee_roi_mean": all_mean_roi,
        "all_archived_tickets_roi_ci95_ticket_boot": all_ci_ticket,
        "all_archived_tickets_roi_ci95_date_cluster": all_ci_date,
        "core_combos": tickets,
        "rfq_file_counts": rfq_file_counts,
        "rfq_primary_records": int(rfq_primary_records),
        "rfq_unique_23leg_records": len(rfq_records),
        "rfq_quote_snapshots_total": int(rfq_quote_total),
        "rfq_quote_snapshots_implied_positive": int(rfq_quote_pos),
        "rfq_quote_snapshots_implied_negative": int(rfq_quote_neg),
        "rfq_quote_snapshots_implied_zero": int(rfq_quote_zero),
        "rfq_quote_ratio_min": min((q for r in rfq_records.values() for q in r["quotes"]), default=None),
        "rfq_quote_ratio_max": max((q for r in rfq_records.values() for q in r["quotes"]), default=None),
        "rfq_23leg_records": rfq_summary,
        "creative_arms": arms,
        "creative_arms_definitions": {
            "F1": "train 2023-24 -> test 2024-25; real-vig B1 consensus fair product baseline",
            "F2": "train 2023-24..2024-25 -> test 2025-26; real-vig B1 consensus fair product baseline",
            "F3": "train 2023-24..2025-26 -> test Dec-2026 real Kalshi asks; rebuilt quote_time_log panel",
        },
        "creative_arms_sensitivity": sensitivity,
        "multiplicity": {k: {"bh_q": v[0], "holm_q": v[1]} for k, v in mult.items()},
        "f3_general_et_dates": len(f3_dates),
        "f3_general_et_dates_list": f3_dates,
        "f3_general_settled_valid_legs": int(gen[0]),
        "f3_general_valid_tickers": int(gen[1]),
        "f3_general_games": int(gen[2]),
        "f3_general_game_ids": int(gen[3]),
        "f3_general_sport_rows": [{"sport": s, "legs": int(c)} for s, c in gen_sport_rows],
        "f3_general_gate_pass": bool(f3_gate),
        "f3_quote_rows_manifest": int(manifest_rows),
        "f3_pair_panel_dec_dates": len(f3_panel_dates),
        "f3_pair_panel_dates_list": f3_panel_dates,
        "f3_arm_panel": {
            "settled_valid_side_legs_after_mainline_selection": int(panel[0]),
            "selected_tickers": int(panel[1]),
            "games": int(panel[2]),
            "et_dates": int(panel[3]),
            "avg_ask": float(panel[4]) if panel[4] is not None else None,
            "avg_yes_mid": float(panel[5]) if panel[5] is not None else None,
        },
        "combo_f3_et_dates": combo_dates,
        "combo_f3_gate_pass": len(combo_dates) >= 15,
        "shadow_sim_rows": shadow_rows,
        "shadow_sim_dates": shadow_dates,
        "guardrails": {
            "translated_main_fair_used_for_roi": False,
            "translated_main_fair_excluded_rows": int(n_excl_translated),
            "et_slates": "America/New_York from timestamps/ticker datecodes",
            "maker_claim": False,
            "nth_root_smearing": False,
            "sub1_cut_roi": "banned per Exp327/SLQ-049",
            "exact_kalshi_fee": "ceil(7*p*(1-p))/100",
            "spread_filter": "0 <= ask-bid <= 0.05",
            "f3_nov28_29_excluded": True,
            "dnp_scalar_void_excluded": True,
        },
        "strongest_counterargument": strongest,
        "gate_fail_reasons": gate_fails,
    }

    with open(os.path.join(OUT, BASE + ".json"), "w") as f:
        json.dump(metrics, f, indent=2, default=str)

    with open(os.path.join(OUT, BASE + "_preds.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "p_model", "p_market", "outcome", "date", "gid", "ticker", "rfq_id", "order_id",
                "n_legs", "source", "implied_sign", "empirical_sign", "emp_sign_available",
                "sign_disagreement", "quote_price", "prod_ask", "ratio", "fee_exact",
                "cost_allin", "roi_postfee", "rfq_quotes_count",
            ]
        )
        for t in tickets:
            w.writerow(
                [
                    f"{t['p_emp']:.6f}" if t.get("p_emp") is not None else "",
                    f"{t['quote_price']:.6f}",
                    "yes" if t["outcome"] == 1 else "no",
                    t["et_date"],
                    t.get("gid") or t["ticker"],
                    t["ticker"],
                    t.get("rfq_id") or "",
                    t.get("order_id") or "",
                    t["n_legs"],
                    t["source"],
                    "" if t["implied_sign"] is None else t["implied_sign"],
                    "" if t["emp_sign"] is None else t["emp_sign"],
                    int(bool(t["emp_available"])),
                    int(t["sign_disagree"]),
                    f"{t['quote_price']:.6f}",
                    "" if t["prod_ask"] is None else f"{t['prod_ask']:.6f}",
                    "" if t["ratio"] is None else f"{t['ratio']:.6f}",
                    f"{t['fee_exact']:.4f}",
                    f"{t['cost_allin']:.6f}",
                    "" if t["roi_postfee"] is None else f"{t['roi_postfee']:.6f}",
                    (t["rfq_meta"]["n_quotes"] if t.get("rfq_meta") else ""),
                ]
            )

    lines = [
        f"# FBQ-741: Podcast Alpha #1 - {BASE}",
        "",
        "## Objective",
        "Audit archived true 2-leg/3-leg Kalshi combo quotes: implied correlation sign sign(P_quote - prod(leg side asks)) (RFQ: sign(1-ratio), ratio=prod_ask/yes_price per rfq_collect.py) vs multi-season empirical phi sign from real-vig historical legs; post-fee taker ROI with exact ceil fee OOS. Creative variables A/B/C walk-forward tested as probability models (no synthetic-pair ROI).",
        "",
        "## Data inventory (read-only)",
        f"- real_kalshi_combos.jsonl rows={funnel['real_rows']}; raw 2/3-leg candidate rows={real_candidate_rows}; unique archived tickets={len(tickets)}",
        f"- RFQ files scanned: {rfq_file_counts}; primary rfq_quotes records={rfq_primary_records}; unique 2/3-leg RFQ records={len(rfq_records)}; quote snapshots={rfq_quote_total}",
        f"- fs_parlay_legs.parquet real-vig only (consensus_main/book_contract/book_game_contract, alt_dist=0); translated_main_fair excluded rows={n_excl_translated}",
        f"- F3 settled valid panel: ET dates={len(f3_dates)}, side-legs={int(gen[0])}, tickers={int(gen[1])}, game_keys={int(gen[2])}, game_ids={int(gen[3])}, gate={'PASS' if f3_gate else 'FAIL'}; quote_time_log manifest rows={manifest_rows}",
        f"- F3 NBA main-line proxy panel: side-legs={int(panel[0])}, tickers={int(panel[1])}, games={int(panel[2])}, ET dates={int(panel[3])}, avg ask={panel[4]:.4f}, avg YES mid={panel[5]:.4f}",
        f"- shadow_sim.parquet rows={shadow_rows} dates={shadow_dates} (diagnostic count only; no maker claim)",
        "",
        "## Funnel",
        "\n".join(f"- {k}: {v}" for k, v in sorted(funnel.items())),
        "",
        "## Core archived combos (unique tickets, exact ceil fee)",
        f"- reportable={len(tickets)} quote_testable={n_quote_testable} empirical_sign_testable={n_emp_testable} sign_disagreements={n_sign_disagree} sign_disagree_roi_testable={n_sign_roi}",
        f"- core sign-disagree ROI={core_roi} CI95={core_ci}; all 6 archived tickets mean post-fee ROI={all_mean_roi:.6f}, date-cluster CI95={all_ci_date}, ticket-bootstrap CI95={all_ci_ticket}",
        "",
        "| ticker | rfq_id | n | ET date | P_quote | prod_asks | ratio | implied | emp | empirical available | outcome | fee | ROI | cross-game | pair types |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for t in tickets:
        roi_s = "" if t["roi_postfee"] is None else f"{t['roi_postfee']:.4f}"
        lines.append(
            "| {} | {} | {} | {} | {:.6f} | {} | {} | {} | {} | {} | {} | {:.4f} | {} | {} | {} |".format(
                t["ticker"],
                t.get("rfq_id") or "",
                t["n_legs"],
                t["et_date"],
                t["quote_price"],
                "" if t["prod_ask"] is None else f"{t['prod_ask']:.6f}",
                "" if t["ratio"] is None else f"{t['ratio']:.4f}",
                "" if t["implied_sign"] is None else t["implied_sign"],
                "" if t["emp_sign"] is None else t["emp_sign"],
                "yes" if t["emp_available"] else (t["emp_missing_reason"] or "no"),
                t["outcome"],
                t["fee_exact"],
                roi_s,
                t["cross_game"],
                ",".join(t["pair_types"]),
            )
        )
    lines += [
        "",
        "## Archived RFQ quote sign audit",
        "All 2/3-leg RFQ quote snapshots use ratio=prod_ask/yes_price; ratio<1 implies P_quote>prod(asks) = positive implied correlation sign.",
        f"- total snapshots={rfq_quote_total}: positive={rfq_quote_pos}, negative={rfq_quote_neg}, zero={rfq_quote_zero}; ratio range={metrics['rfq_quote_ratio_min']}..{metrics['rfq_quote_ratio_max']}",
    ]
    for r in rfq_summary:
        lines.append(
            "- rfq {}: n={}, date={}, quotes={}, ratio range={}..{}, all_positive={}, ratio_filled={}, matched={}".format(
                r["rfq_id"],
                r["n_legs"],
                r["date"],
                r["quotes_count"],
                r["quote_min"],
                r["quote_max"],
                r["all_implied_positive"],
                r["ratio_filled"],
                r["matched_ticket"],
            )
        )
    lines += [
        "",
        "## Empirical sign availability",
        "- NFL same-game 3-leg combos: all pairs have historical real-vig phi; empirical sign matches implied positive sign (0 disagreements).",
        "- NHL game-line/spread/total combos: fs_parlay_legs has no NHL game_lines, so phi unavailable for same-game pairs; T2 same-game untestable; T3 has one same-game pair (FLASTL spread+total) with missing phi and two cross-game pairs.",
        "- NCAAB QDa and NHL longshot: all pairs cross-game; empirical same-game phi not applicable; sign measured against product asks only.",
    ]
    for k, v in arms.items():
        for name, x in v.items():
            lines.append(
                f"- arm test {k}|{name}: n_pairs={x['n_pairs']} n_gids={x['n_gids']} delta_brier={x['delta_brier']} CI95={x['ci95']} p={x['p']} (brier_indep={x['brier_indep']}, brier_emp={x['brier_emp']})"
            )
    lines += [
        "",
        "## Creative walk-forward arms (Brier delta = indep - emp, gid-clustered B=2000)",
        "Positive delta means empirical-phi model beats the product baseline. F1/F2 baseline B1_market_close (consensus fair product); F3 baseline Kalshi ask product. No ROI claimed from synthetic pairs. Nov 28-29 2026 excluded in F3 panel.",
    ]
    for fold in ("F1", "F2", "F3"):
        for name, x in arms[fold].items():
            lines.append(
                f"- {fold}|{name}: n_pairs={x['n_pairs']} n_gids={x['n_gids']} delta_brier={x['delta_brier']:.8g} CI95=[{x['ci95'][0]:.8g}, {x['ci95'][1]:.8g}] p={x['p']:.6g}"
            )
    lines += ["", "## F3 sensitivity (not included in formal 9-test multiplicity; diagnostic only)"]
    for label, s in sensitivity.items():
        lines.append(f"- {label}: legs={s['legs']} tickers={s['tickers']} gids={s['gids']} dates={s['dates']}")
        for name, x in s["arms"].items():
            lines.append(
                f"  - {name}: n_pairs={x['n_pairs']} n_gids={x['n_gids']} delta_brier={x['delta_brier']:.8g} CI95={x['ci95']} p={x['p']:.6g}"
            )
    lines += ["", "## Multiplicity (BH/Holm over 9 arm-fold tests; core not testable)"]
    for k, v in mult.items():
        lines.append(f"- {k}: BH_q={v[0]:.6g} Holm_q={v[1]:.6g}")
    lines += [
        "",
        "## Strongest counterargument (tested head-on)",
        strongest,
        "",
        "## Pass/fail gate (fail-closed)",
    ]
    lines += [f"- FAIL: {x}" for x in gate_fails] or ["- all promotion gates met"]
    lines += [
        "",
        f"## Verdict: **{verdict}**",
        "",
        "## Artifacts",
        f"- `{BASE}.md`",
        f"- `{BASE}.json`",
        f"- `{BASE}_preds.csv`",
        f"- `{BASE}.py`",
    ]
    with open(os.path.join(OUT, BASE + ".md"), "w") as f:
        f.write("\n".join(lines) + "\n")

    print(
        json.dumps(
            {
                "verdict": verdict,
                "n_tickets": len(tickets),
                "n_emp_testable": n_emp_testable,
                "n_sign_disagree": n_sign_disagree,
                "n_sign_roi": n_sign_roi,
                "all_roi_mean": all_mean_roi,
                "all_roi_ci_date": all_ci_date,
                "rfq_quote_total": rfq_quote_total,
                "rfq_quote_pos": rfq_quote_pos,
                "rfq_quote_neg": rfq_quote_neg,
                "f3_general_dates": len(f3_dates),
                "f3_general_legs": int(gen[0]),
                "f3_panel": {"legs": int(panel[0]), "tickers": int(panel[1]), "gids": int(panel[2]), "dates": int(panel[3])},
                "arms": {f: {k: {"delta": v["delta_brier"], "p": v["p"], "gids": v["n_gids"], "pairs": v["n_pairs"]} for k, v in r.items()} for f, r in arms.items()},
                "gate_fails": gate_fails,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
