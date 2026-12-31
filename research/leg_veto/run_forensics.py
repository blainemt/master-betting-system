#!/usr/bin/env python3
"""
GB-219 Stage 1: Miss Forensics & Missing-Factors Empirical Audit
Strict Pre-Holdout (< 2026-12-28) analysis. Holdout (2026-12-28 to 2027-02-25) is NEVER touched for selection.
All SQLite DBs opened read-only (?mode=ro).
"""
import collections
import datetime
import json
import math
import os
import re
import sqlite3
from pathlib import Path

ROOT = Path("/workspace/master-betting")
PRE_HOLDOUT_CUTOFF = "2026-12-28"

MONTHS = {
    "JAN": "01", "FEB": "02", "MAR": "03", "APR": "04", "MAY": "05", "JUN": "06",
    "JUL": "07", "AUG": "08", "SEP": "09", "OCT": "10", "NOV": "11", "DEC": "12",
}
DATE_RE = re.compile(r"-(2[567])(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)(\d{2})")
GAME_RE = re.compile(r"-(?:2[567])(?:JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)\d{2}([A-Z0-9]+)")

ALTITUDE_TEAMS = {"DEN", "UTA", "COL", "UTAH", "BYU"}  # NBA/NHL/NFL/NCAAB altitude home venues

def parse_ticker_date(tk: str):
    m = DATE_RE.search(tk or "")
    if not m:
        return None
    return f"20{m.group(1)}-{MONTHS[m.group(2)]}-{m.group(3)}"

def parse_ticker_game_code(tk: str):
    m = GAME_RE.search(tk or "")
    return m.group(1) if m else None

def parse_sport(lg: dict, tk: str):
    s = (lg.get("sport") or lg.get("sport_from_series") or "").strip().lower()
    if s in ("nba", "nfl", "nhl", "ncaab", "ncaaf", "mlb"):
        return s.upper()
    if s in ("cfb", "ncaafb"):
        return "NCAAF"
    if s in ("cbb", "ncaamb"):
        return "NCAAB"
    p = (tk or "").split("-")[0].upper()
    if "NCAAMB" in p or "CBB" in p: return "NCAAB"
    if "NCAAFB" in p or "CFB" in p: return "NCAAF"
    if "NBA" in p: return "NBA"
    if "NFL" in p: return "NFL"
    if "NHL" in p: return "NHL"
    if "MLB" in p: return "MLB"
    return "OTHER"

def parse_market_type(tk: str, series: str):
    p = (series or (tk or "").split("-")[0]).upper()
    prot = p.endswith("PROT")
    base = p[:-4] if prot else p
    # Game / team markets
    if base.endswith("TEAMTOTAL"): return ("team_total", "TEAM_TOTAL", prot)
    if base.endswith("TOTAL"): return ("total", "TOTAL", prot)
    if base.endswith("SPREAD"): return ("spread", "SPREAD", prot)
    if base.endswith("GAME"): return ("moneyline", "ML", prot)
    if any(k in base for k in ("1Q", "1H", "2H", "P1", "P2", "Q1", "H1")):
        return ("period", base, prot)
    # Player props
    for suffix, stat in [
        ("PRA", "PRA"), ("PTS", "PTS"), ("REB", "REB"), ("AST", "AST"),
        ("3PT", "3PM"), ("3PM", "3PM"), ("BLK", "BLK"), ("STL", "STL"),
        ("DD", "DD"), ("TD", "TD"), ("GOAL", "GOAL"), ("SOG", "SOG"),
        ("RECYDS", "REC_YDS"), ("RUSHYDS", "RUSH_YDS"), ("PASSYDS", "PASS_YDS"),
        ("PASS", "PASS"), ("RUSH", "RUSH"), ("REC", "REC"), ("ANYTD", "ANYTD"),
        ("HR", "HR"), ("HIT", "HIT"), ("K", "SO"), ("TB", "TB"),
    ]:
        if base.endswith(suffix):
            return ("player_prop", stat, prot)
    return ("other", base, prot)

def parse_line_from_ticker(tk: str):
    if not tk:
        return None
    parts = tk.split("-")
    if len(parts) < 3:
        return None
    last = parts[-1]
    # e.g. "20", "15", "225", "4.5", "SACZLAVINE8-1" -> "1", "ATL5" -> 5
    m = re.match(r"^[A-Z]*(-?\d+(?:\.\d+)?)$", last)
    if m:
        try:
            return float(m.group(1))
        except Exception:
            return None
    return None

def parse_model_source_cat(ms: str):
    if not ms:
        return "none/legacy"
    s = str(ms).lower()
    if "market" in s or "live_kalshi" in s or "kalshi_mid" in s:
        return "market_fallback"
    if "predictions/" in s:
        return "predictions_json"
    if "model_rerun" in s:
        return "model_rerun"
    if "ncaab_capture" in s or "cbb_track" in s:
        return "ncaab_forecast"
    if "sport_priors" in s:
        return "sport_priors"
    if "blend" in s:
        return "blend"
    if "forecast" in s:
        return "forecast"
    return "other:" + s[:25]

def load_combos():
    # First pass: index placement rows by ref_id / order_id / id to recover placed_at and combo size
    placements = {}
    all_rows = []
    with open(ROOT / "data/real_kalshi_combos.jsonl") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            c = json.loads(line)
            all_rows.append(c)
            placed_at = c.get("placed_at") or c.get("ts") or c.get("created_at")
            for key_field in ("ref_id", "order_id", "id"):
                val = c.get(key_field)
                if val and placed_at and val not in placements:
                    placements[val] = {
                        "placed_at": placed_at,
                        "tag": c.get("tag"),
                        "n_legs": c.get("n_legs"),
                        "stake": c.get("stake"),
                    }

    # Second pass: collect deduped graded legs
    dedup_model = {}     # key=(ticker, side) -> record (model_p present, non-market source)
    dedup_nomodel = {}   # key=(ticker, side) -> record (no model_p or market source)
    combo_game_counts = collections.defaultdict(list)

    for c in all_rows:
        legs = c.get("legs")
        if not isinstance(legs, list) or not legs:
            continue
        pinfo = (
            placements.get(c.get("settlement_ref_id"))
            or placements.get(c.get("ref_id"))
            or placements.get(c.get("order_id"))
            or {}
        )
        placed_at = c.get("placed_at") or pinfo.get("placed_at") or ""
        # Count legs per game within this combo
        gcounts = collections.Counter()
        for lg in legs:
            if isinstance(lg, dict):
                tk = lg.get("market_ticker") or lg.get("ticker") or ""
                gc = parse_ticker_game_code(tk)
                if gc:
                    gcounts[gc] += 1

        for lg in legs:
            if not isinstance(lg, dict):
                continue
            tk = lg.get("market_ticker") or lg.get("ticker")
            sd = (lg.get("side") or "").lower()
            out = lg.get("outcome") or lg.get("result")
            if not tk or sd not in ("yes", "no") or out not in ("hit", "miss"):
                continue
            gdate = parse_ticker_date(tk) or (placed_at[:10] if placed_at else None)
            gc = parse_ticker_game_code(tk)
            key = (tk, sd)
            if gc:
                combo_game_counts[key].append(gcounts[gc])

            mp = lg.get("model_p")
            ms = lg.get("model_source")
            ms_cat = parse_model_source_cat(ms)
            sport = parse_sport(lg, tk)
            mcat, stat, prot = parse_market_type(tk, lg.get("series") or "")
            ask = lg.get("side_ask")
            if ask is None:
                ask = lg.get("ask") or lg.get("live_ask")
            p_cal = lg.get("p_cal") or lg.get("cal_p")
            p_adj = lg.get("p_adj")
            line_val = lg.get("line")
            if line_val is None:
                line_val = parse_line_from_ticker(tk)
            exp_val = lg.get("expiration_value")
            try:
                exp_num = float(exp_val) if exp_val is not None and str(exp_val).strip() != "" else None
            except Exception:
                exp_num = None

            rec = {
                "ticker": tk,
                "side": sd,
                "outcome": out,
                "hit": 1 if out == "hit" else 0,
                "miss": 1 if out == "miss" else 0,
                "game_date": gdate,
                "game_code": gc,
                "placed_at": placed_at,
                "sport": sport,
                "series": (lg.get("series") or tk.split("-")[0]).upper(),
                "market_cat": mcat,
                "stat": stat,
                "protected": bool(prot or lg.get("protected")),
                "model_p": float(mp) if mp is not None else None,
                "p_cal": float(p_cal) if p_cal is not None else None,
                "p_adj": float(p_adj) if p_adj is not None else None,
                "side_ask": float(ask) if ask is not None else None,
                "side_bid": float(lg["side_bid"]) if lg.get("side_bid") is not None else None,
                "model_source": ms,
                "model_source_cat": ms_cat,
                "player": lg.get("player") or lg.get("leg"),
                "line": float(line_val) if line_val is not None else None,
                "exp_val": exp_val,
                "exp_num": exp_num,
                "in_game": bool(c.get("in_game_legs")),
            }

            if mp is not None and ms_cat != "market_fallback":
                if key not in dedup_model:
                    dedup_model[key] = rec
                elif not dedup_model[key]["placed_at"] and placed_at:
                    dedup_model[key]["placed_at"] = placed_at
            else:
                if key not in dedup_nomodel:
                    dedup_nomodel[key] = rec

    for k, rec in dedup_model.items():
        gcs = combo_game_counts.get(k) or [1]
        rec["max_same_game_legs"] = max(gcs)
        rec["mean_same_game_legs"] = sum(gcs) / len(gcs)
        if rec["model_p"] is not None and rec["side_ask"] is not None:
            rec["edge"] = rec["model_p"] - rec["side_ask"]
        else:
            rec["edge"] = None
        if rec["side_ask"] is not None and rec["side_bid"] is not None:
            rec["ba_spread"] = rec["side_ask"] - rec["side_bid"]
        else:
            rec["ba_spread"] = None

    return dedup_model, dedup_nomodel

def enrich_with_dbs(records):
    """Read-only joins to game_lines.db, lineups.db, snapshots.db, news_watch.db, nhl_goalie_pretip.sqlite3."""
    # 1. game_lines.db: game_events + game_results + game_context + schedule (rest/B2B/3in4/altitude)
    gl_conn = sqlite3.connect(f"file:{ROOT / 'data/game_lines.db'}?mode=ro", uri=True)
    events = {}  # (sport, game_date, team_code_concat) -> event_dict
    team_dates = collections.defaultdict(list)  # (sport, team) -> sorted dates
    ev_rows = gl_conn.execute("""
        SELECT e.event_key, UPPER(e.sport), e.game_date, UPPER(e.home), UPPER(e.away),
               r.home_score, r.away_score, r.h1_home, r.h1_away, r.ot, c.features_json
        FROM game_events e
        LEFT JOIN game_results r ON e.event_key = r.event_key
        LEFT JOIN game_context c ON e.event_key = c.event_key
        WHERE e.game_date >= '2026-10-01' AND e.game_date < '2026-12-28'
    """).fetchall()

    # Build team schedule for B2B / 3-in-4 / road-trip
    for ek, sp, gd, home, away, hs, as_, h1h, h1a, ot, fjson in ev_rows:
        if sp == "CBB": sp = "NCAAB"
        if sp == "CFB": sp = "NCAAF"
        team_dates[(sp, home)].append((gd, "H"))
        team_dates[(sp, away)].append((gd, "A"))

    for k in team_dates:
        team_dates[k].sort()

    def rest_info(sp, team, gd):
        sched = team_dates.get((sp, team), [])
        prev = [d for d, _ in sched if d < gd]
        if not prev:
            return None, 0, 0
        d_cur = datetime.date.fromisoformat(gd)
        d_prev = datetime.date.fromisoformat(prev[-1])
        days_rest = (d_cur - d_prev).days
        in_4 = sum(1 for d in prev[-3:] if (d_cur - datetime.date.fromisoformat(d)).days <= 3)
        # consecutive away games
        road_streak = 0
        for d, ha in reversed(sched):
            if d > gd: continue
            if ha == "A": road_streak += 1
            else: break
        return days_rest, (1 if in_4 >= 2 else 0), road_streak

    # Also pull consensus main-line spread & total from game_lines (is_close=1 or avg)
    main_lines = {}
    for ek, mkt, line in gl_conn.execute("""
        SELECT event_key, market, AVG(line)
        FROM game_lines
        WHERE game_date >= '2026-10-01' AND game_date < '2026-12-28'
          AND market IN ('spread', 'spreads', 'total', 'totals')
          AND line IS NOT NULL
        GROUP BY event_key, market
    """).fetchall():
        main_lines.setdefault(ek, {})[mkt] = line

    for ek, sp, gd, home, away, hs, as_, h1h, h1a, ot, fjson in ev_rows:
        if sp == "CBB": sp = "NCAAB"
        if sp == "CFB": sp = "NCAAF"
        ctx = {}
        if fjson:
            try: ctx = json.loads(fjson)
            except Exception: pass
        hr, h34, hroad = rest_info(sp, home, gd)
        ar, a34, aroad = rest_info(sp, away, gd)
        ml = main_lines.get(ek, {})
        info = {
            "event_key": ek,
            "home": home, "away": away,
            "home_score": hs, "away_score": as_,
            "margin": abs(hs - as_) if (hs is not None and as_ is not None) else None,
            "total_pts": (hs + as_) if (hs is not None and as_ is not None) else None,
            "ot": bool(ot),
            "home_rest": hr, "away_rest": ar,
            "any_b2b": (hr == 1) or (ar == 1),
            "any_3in4": bool(h34 or a34),
            "max_road_streak": max(hroad, aroad),
            "altitude": home in ALTITUDE_TEAMS,
            "main_spread": ml.get("spread") or ml.get("spreads"),
            "main_total": ml.get("total") or ml.get("totals"),
            "ctx_keys": list(ctx.keys())[:10] if isinstance(ctx, dict) else [],
        }
        # Index by both away+home and home+away (Kalshi uses AWAYHOME e.g. SACLAL)
        events[(sp, gd, f"{away}{home}")] = info
        events[(sp, gd, f"{home}{away}")] = info
        # Also 3-letter prefix variants
        events[(sp, gd, f"{away[:3]}{home[:3]}")] = info
        events[(sp, gd, f"{home[:3]}{away[:3]}")] = info
    gl_conn.close()

    # 2. snapshots.db: injury_snapshot indexed by (date, player_lower)
    sn_conn = sqlite3.connect(f"file:{ROOT / 'data/snapshots.db'}?mode=ro", uri=True)
    inj_by_day_player = collections.defaultdict(set)
    for fetched_at, player, status in sn_conn.execute("""
        SELECT substr(fetched_at,1,10), LOWER(player), LOWER(status)
        FROM injury_snapshot
        WHERE fetched_at < '2026-12-28' AND player IS NOT NULL AND status IS NOT NULL
    """).fetchall():
        inj_by_day_player[(fetched_at, player)].add(status)
    sn_conn.close()

    # 3. news_watch.db: quote movement (first vs last ask for same ticker)
    nw_conn = sqlite3.connect(f"file:{ROOT / 'data/edge_watch/news_watch.db'}?mode=ro", uri=True)
    tickers_needed = list({r["ticker"] for r in records})
    quote_move = {}
    CHUNK = 400
    for i in range(0, len(tickers_needed), CHUNK):
        ch = tickers_needed[i:i+CHUNK]
        q = ",".join("?" * len(ch))
        rows = nw_conn.execute(f"""
            SELECT ticker,
                   MIN(fetched_at), MAX(fetched_at),
                   COUNT(*)
            FROM quote WHERE ticker IN ({q}) GROUP BY ticker
        """, ch).fetchall()
        for tk, tmin, tmax, cnt in rows:
            if cnt >= 2:
                r1 = nw_conn.execute("SELECT yes_ask, no_ask FROM quote WHERE ticker=? AND fetched_at=? LIMIT 1", (tk, tmin)).fetchone()
                r2 = nw_conn.execute("SELECT yes_ask, no_ask FROM quote WHERE ticker=? AND fetched_at=? LIMIT 1", (tk, tmax)).fetchone()
                if r1 and r2:
                    quote_move[tk] = (r1[0], r2[0], r1[1], r2[1], cnt)
    nw_conn.close()

    # 4. lineups.db: rw_proj_minutes indexed by (snapshot_day, player_lower)
    lu_conn = sqlite3.connect(f"file:{ROOT / 'data/lineups.db'}?mode=ro", uri=True)
    proj_min = {}
    for day, name, mins in lu_conn.execute("""
        SELECT snapshot_day, LOWER(name), AVG(minutes)
        FROM rw_proj_minutes
        WHERE snapshot_day < '2026-12-28' AND minutes IS NOT NULL
        GROUP BY snapshot_day, LOWER(name)
    """).fetchall():
        proj_min[(day, name)] = mins
    lu_conn.close()

    # Attach enrichments
    matched_ev = 0
    matched_qm = 0
    matched_inj = 0
    matched_min = 0
    for r in records:
        ev = events.get((r["sport"], r["game_date"], r["game_code"]))
        if ev:
            matched_ev += 1
            r.update({
                "ev_matched": True,
                "margin": ev["margin"],
                "total_pts": ev["total_pts"],
                "ot": ev["ot"],
                "any_b2b": ev["any_b2b"],
                "any_3in4": ev["any_3in4"],
                "max_road_streak": ev["max_road_streak"],
                "altitude": ev["altitude"],
                "main_spread": ev["main_spread"],
                "main_total": ev["main_total"],
                "blowout": (ev["margin"] is not None and (
                    (r["sport"] in ("NBA", "NCAAB") and ev["margin"] >= 18) or
                    (r["sport"] in ("NFL", "NCAAF") and ev["margin"] >= 17) or
                    (r["sport"] == "NHL" and ev["margin"] >= 3)
                )),
            })
        else:
            r["ev_matched"] = False
            for k in ("margin","total_pts","ot","any_b2b","any_3in4","max_road_streak","altitude","main_spread","main_total","blowout"):
                r[k] = None

        qm = quote_move.get(r["ticker"])
        if qm:
            matched_qm += 1
            y1, y2, n1, n2, cnt = qm
            if r["side"] == "yes" and y1 is not None and y2 is not None:
                r["ask_move"] = (y2 - y1) / 100.0 if max(y1, y2) > 1.5 else (y2 - y1)
            elif r["side"] == "no" and n1 is not None and n2 is not None:
                r["ask_move"] = (n2 - n1) / 100.0 if max(n1, n2) > 1.5 else (n2 - n1)
            else:
                r["ask_move"] = None
        else:
            r["ask_move"] = None

        pl = (r.get("player") or "").strip().lower()
        if pl and (r["game_date"], pl) in inj_by_day_player:
            matched_inj += 1
            r["inj_statuses"] = sorted(inj_by_day_player[(r["game_date"], pl)])
            r["had_inj_flag"] = True
        else:
            r["inj_statuses"] = []
            r["had_inj_flag"] = False

        if pl and (r["game_date"], pl) in proj_min:
            matched_min += 1
            r["proj_minutes"] = proj_min[(r["game_date"], pl)]
        else:
            r["proj_minutes"] = None

    return {"matched_ev": matched_ev, "matched_qm": matched_qm, "matched_inj": matched_inj, "matched_min": matched_min}

def summarize_group(rows, label_fn, min_n=10):
    buckets = collections.defaultdict(list)
    for r in rows:
        buckets[label_fn(r)].append(r)
    total_miss = sum(r["miss"] for r in rows)
    base_mr = total_miss / max(1, len(rows))
    out = []
    for k, sub in buckets.items():
        if len(sub) < min_n:
            continue
        n = len(sub)
        m = sum(r["miss"] for r in sub)
        mr = m / n
        pred_mr = 1.0 - sum(r["model_p"] for r in sub) / n
        lift = mr / base_mr if base_mr > 0 else 1.0
        out.append((k, n, m, 1.0 - mr, mr, pred_mr, lift, m / max(1, total_miss)))
    out.sort(key=lambda x: (-x[4], -x[2]))
    return out, base_mr

def print_table(title, rows, label_fn, min_n=10, top=20):
    out, base_mr = summarize_group(rows, label_fn, min_n=min_n)
    print(f"\n=== {title} (base miss={base_mr:.2%}) ===")
    print(f"{'Bucket':<28} {'N':>5} {'Miss':>5} {'Hit%':>7} {'Miss%':>7} {'PredM%':>7} {'Lift':>6} {'%AllM':>6}")
    for k, n, m, hr, mr, pmr, lift, share in out[:top]:
        print(f"{str(k):<28} {n:>5} {m:>5} {hr:>6.2%} {mr:>6.2%} {pmr:>6.2%} {lift:>5.2f}x {share:>5.1%}")

def main():
    dedup_model, dedup_nomodel = load_combos()
    ge85_all = [r for r in dedup_model.values() if r["model_p"] >= 0.85]
    pre = [r for r in ge85_all if r["game_date"] and r["game_date"] < PRE_HOLDOUT_CUTOFF]
    hold = [r for r in ge85_all if r["game_date"] and r["game_date"] >= PRE_HOLDOUT_CUTOFF]
    nodate = [r for r in ge85_all if not r["game_date"]]

    print(f"TOTAL model_p>=0.85 dedup: {len(ge85_all)}")
    print(f"  PRE-HOLDOUT (<{PRE_HOLDOUT_CUTOFF}): n={len(pre)} (misses={sum(r['miss'] for r in pre)}, hit={sum(r['hit'] for r in pre)/max(1,len(pre)):.4f}, pred={sum(r['model_p'] for r in pre)/max(1,len(pre)):.4f})")
    print(f"  HOLDOUT (>={PRE_HOLDOUT_CUTOFF}): n={len(hold)} [SEALED - NOT INSPECTED]")
    print(f"  NO_DATE: n={len(nodate)}")

    dates = sorted(set(r["game_date"] for r in pre))
    print(f"  Pre-holdout date range: {dates[0]} to {dates[-1]} ({len(dates)} distinct dates)")

    enrich_stats = enrich_with_dbs(pre)
    print(f"  DB Enrichments on pre-holdout: {enrich_stats}")

    # Save enriched pre-holdout dataset for Stage 2 modeling
    out_path = ROOT / "research/leg_veto/pre_holdout_ge85.jsonl"
    with open(out_path, "w") as f:
        for r in pre:
            f.write(json.dumps(r) + "\n")

    # Core breakdowns
    print_table("BY SPORT", pre, lambda r: r["sport"], min_n=5)
    print_table("BY MARKET CATEGORY", pre, lambda r: r["market_cat"], min_n=5)
    print_table("BY SPORT + MARKET_CAT", pre, lambda r: f"{r['sport']}:{r['market_cat']}", min_n=10)
    print_table("BY STAT (PLAYER PROPS)", [r for r in pre if r["market_cat"] == "player_prop"], lambda r: f"{r['sport']}:{r['stat']}", min_n=10)
    print_table("BY SIDE (YES vs NO)", pre, lambda r: r["side"], min_n=5)
    print_table("BY SPORT + SIDE", pre, lambda r: f"{r['sport']}:{r['side']}", min_n=10)
    print_table("BY MARKET_CAT + SIDE", pre, lambda r: f"{r['market_cat']}:{r['side']}", min_n=10)
    print_table("BY PROTECTED (*PROT) on PROPS", [r for r in pre if r["market_cat"] == "player_prop"], lambda r: f"prot={r['protected']}:{r['side']}", min_n=10)

    def mp_band(r):
        p = r["model_p"]
        if p < 0.87: return "0.85-0.87"
        if p < 0.90: return "0.87-0.90"
        if p < 0.93: return "0.90-0.93"
        if p < 0.95: return "0.93-0.95"
        if p < 0.97: return "0.95-0.97"
        return "0.97+"
    print_table("BY MODEL_P BAND", pre, mp_band, min_n=10)

    def ask_band(r):
        a = r["side_ask"]
        if a is None: return "missing_ask"
        if a < 0.75: return "<0.75"
        if a < 0.85: return "0.75-0.85"
        if a < 0.90: return "0.85-0.90"
        if a < 0.94: return "0.90-0.94"
        return "0.94+"
    print_table("BY SIDE_ASK BAND", pre, ask_band, min_n=10)

    def edge_band(r):
        e = r["edge"]
        if e is None: return "missing_edge"
        if e < -0.02: return "<-2pp (ask>model)"
        if e < 0.0: return "-2pp to 0pp"
        if e < 0.03: return "0pp to +3pp"
        if e < 0.07: return "+3pp to +7pp"
        if e < 0.12: return "+7pp to +12pp"
        return "+12pp+ (huge gap)"
    print_table("BY EDGE (model_p - side_ask)", pre, edge_band, min_n=10)

    print_table("BY MODEL_SOURCE_CAT", pre, lambda r: r["model_source_cat"], min_n=10)
    print_table("BY SAME-GAME LEG COUNT", pre, lambda r: "1_leg" if r["max_same_game_legs"] == 1 else ("2_legs" if r["max_same_game_legs"] == 2 else "3+_legs"), min_n=10)

    # DB-enriched missing factors!
    ev_sub = [r for r in pre if r["ev_matched"]]
    print(f"\n--- DB-ENRICHED FACTORS (n={len(ev_sub)} legs matched to game_lines.db) ---")
    print_table("BLOWOUT GAME (realized margin)", ev_sub, lambda r: f"blowout={r['blowout']}:{r['market_cat']}:{r['side']}", min_n=10)
    print_table("OVERTIME GAME", ev_sub, lambda r: f"ot={r['ot']}:{r['side']}", min_n=10)
    print_table("BACK-TO-BACK (any team B2B)", ev_sub, lambda r: f"b2b={r['any_b2b']}", min_n=10)
    print_table("3-IN-4 SCHEDULE", ev_sub, lambda r: f"3in4={r['any_3in4']}", min_n=10)
    print_table("ALTITUDE VENUE (DEN/UTA)", ev_sub, lambda r: f"alt={r['altitude']}", min_n=10)
    print_table("ROAD STREAK >= 3", ev_sub, lambda r: f"road3+={r['max_road_streak'] >= 3 if r['max_road_streak'] is not None else 'unk'}", min_n=10)

    qm_sub = [r for r in pre if r["ask_move"] is not None]
    if len(qm_sub) >= 20:
        print_table("POST-CAPTURE ASK MOVEMENT", qm_sub, lambda r: "dropped>=3c" if r["ask_move"] <= -0.03 else ("rose>=3c" if r["ask_move"] >= 0.03 else "flat"), min_n=5)

    # Near-miss vs catastrophic miss (how close was expiration_value to line?)
    prop_misses = [r for r in pre if r["miss"] == 1 and r["market_cat"] == "player_prop" and r["exp_num"] is not None and r["line"] is not None]
    if prop_misses:
        zero_exp = sum(1 for r in prop_misses if r["exp_num"] == 0 and r["side"] == "yes")
        by_one = sum(1 for r in prop_misses if abs(r["exp_num"] - r["line"]) <= 1.5)
        print(f"\n=== PROP MISS SEVERITY (n={len(prop_misses)} prop misses with exp_val & line) ===")
        print(f"  YES misses with realized stat == 0 (DNP/early exit/zero-out): {zero_exp} ({zero_exp/len(prop_misses):.1%})")
        print(f"  Misses within 1.5 of line (near-miss / hook): {by_one} ({by_one/len(prop_misses):.1%})")

    # WIDENING AUDIT: graded pre-holdout legs with NO model_p or market_fallback!
    nm_pre = [r for r in dedup_nomodel.values() if r["game_date"] and r["game_date"] < PRE_HOLDOUT_CUTOFF]
    nm_hi_ask = [r for r in nm_pre if r["side_ask"] is not None and r["side_ask"] >= 0.85]
    print(f"\n=== WIDENING OPPORTUNITY: UNMODELED PRE-HOLDOUT LEGS ===")
    print(f"  Total graded pre-holdout unmodeled/market-fallback legs: n={len(nm_pre)}, hit={sum(r['hit'] for r in nm_pre)/max(1,len(nm_pre)):.2%}")
    print(f"  Of those with side_ask >= 0.85: n={len(nm_hi_ask)}, hit={sum(r['hit'] for r in nm_hi_ask)/max(1,len(nm_hi_ask)):.2%}")
    by_sp_mkt = collections.Counter((r["sport"], r["market_cat"], r["stat"]) for r in nm_hi_ask)
    for (sp, mc, st), cnt in by_sp_mkt.most_common(12):
        sub = [r for r in nm_hi_ask if (r["sport"], r["market_cat"], r["stat"]) == (sp, mc, st)]
        hr = sum(r["hit"] for r in sub) / len(sub)
        print(f"    {sp}:{mc}:{st:<12} n={cnt:>4}  hit={hr:.2%}")

if __name__ == "__main__":
    main()
