#!/usr/bin/env python3
"""Round 550: extract the residual Dec 26, 2026 PT quote-time-log cohort
(tickers never scored by round 549's forward-tracker slice) and settle it from
the final ESPN box scores in data/raw/grading/.

Read-only on research/model_continuous/quote_time_log/log/*.parquet,
data/raw/grading/espn_*.json and round_549/legs_dec26.csv. Writes only
research/model_continuous/round_550/legs_dec26_qtl_residual.csv and meta JSON.
Light local extraction (no model fit, no bootstrap) per CoS-108.
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
GRADING = ROOT / "data/raw/grading"
R549_LEGS = ROOT / "research/model_continuous/round_549/legs_dec26.csv"
DATE_PT = "2026-12-26"

# Kalshi team code -> ESPN abbreviation
TEAM_MAP = {"TBL": "TB", "NJD": "NJ", "LAK": "LA", "SJS": "SJ", "WAS": "WSH"}

MARKET_MAP = {
    "prop_points": "player_points",
    "prop_rebounds": "player_rebounds",
    "prop_assists": "player_assists",
    "prop_threes": "player_threes",
    "spread": "spread",
    "total": "total",
    "moneyline": "moneyline",
}


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_key(s: str):
    p = norm(s).split()
    return (p[0], p[-1]) if len(p) >= 2 else (p[0], "")


def load_box(gid: str, sport: str):
    f = GRADING / f"espn_{sport}_{gid}.json"
    if not f.exists():
        return None
    d = json.load(open(f))
    comp = d.get("header", {}).get("competitions", [{}])[0]
    st = comp.get("status", {}).get("type", {})
    if not st.get("completed"):
        return None
    out = {}
    for t in d.get("boxscore", {}).get("players", []):
        team = t.get("team", {}).get("abbreviation")
        for grp in t.get("statistics", []):
            labels = grp.get("labels") or []
            for a in grp.get("athletes", []):
                nm = a.get("athlete", {}).get("displayName")
                stats = a.get("stats") or []
                if not nm:
                    continue
                out.setdefault((team, norm(nm)), []).append(
                    {
                        "labels": labels,
                        "stats": stats,
                        "dnp": bool(a.get("didNotPlay")),
                        "reason": a.get("reason"),
                    }
                )
    return out


def load_final_score(gid: str, sport: str = "nfl"):
    f = GRADING / f"espn_{sport}_{gid}.json"
    if not f.exists():
        return None
    d = json.load(open(f))
    comp = d.get("header", {}).get("competitions", [{}])[0]
    st = comp.get("status", {}).get("type", {})
    if not st.get("completed"):
        return None
    scores = {}
    for c in comp.get("competitors", []):
        abbr = c.get("team", {}).get("abbreviation")
        sc = c.get("score")
        if abbr is None or sc is None:
            continue
        try:
            scores[abbr] = float(sc)
        except Exception:
            return None
    return scores if len(scores) == 2 else None


def match_player(lookup: dict, team: str, player: str):
    team = TEAM_MAP.get(team, team)
    n = norm(re.sub(r"\(#\d+\)", "", player))
    hits = lookup.get((team, n))
    if hits:
        return hits
    k = name_key(n)
    cands = []
    for (tm, nm), v in lookup.items():
        if tm == team and name_key(nm) == k:
            cands.extend(v)
    return cands or None


def stat_value(labels, stats, market: str):
    d = dict(zip(labels, stats))
    if market == "player_points":
        if "PTS" in d:
            return float(d["PTS"])
        if "G" in d and "A" in d:
            return float(d["G"]) + float(d["A"])
        return None
    if market == "player_rebounds":
        return float(d["REB"]) if "REB" in d else None
    if market == "player_assists":
        return float(d["AST"]) if "AST" in d else None
    if market == "player_threes":
        return float(str(d["3PT"]).split("-")[0]) if "3PT" in d else None
    return None


def main():
    import pandas as pd

    # r549 scored tickers (excluded ticker-by-ticker)
    r549 = pd.read_csv(R549_LEGS)
    r549_tickers = set(r549["ticker"].astype(str))

    cols = [
        "snapshot_ts_utc", "game_date_pt", "ticker", "sport", "market_type",
        "series", "game_id", "side", "ask", "bid", "ask_valid", "pregame",
        "minutes_to_tip", "model_p", "player", "team", "line", "model_source",
    ]
    parts = []
    n_snaps = 0
    for f in sorted(glob.glob(QUOTE_GLOB)):
        n_snaps += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[d["game_date_pt"].astype(str) == DATE_PT]
        if len(d):
            parts.append(d)
    q_all = pd.concat(parts, ignore_index=True)
    n_dec26_rows = int(len(q_all))
    n_dec26_tickers = int(q_all["ticker"].nunique())
    n_dec26_snaps = int(q_all["snapshot_ts_utc"].nunique())

    q = q_all.copy()
    for c in ("ask", "bid", "model_p", "minutes_to_tip", "line"):
        q[c] = pd.to_numeric(q[c], errors="coerce")
    q["side"] = q["side"].astype(str).str.lower()
    q = q[
        (q["pregame"] == True)
        & (q["ask_valid"] == True)
        & (q["minutes_to_tip"] > 0)
        & (q["ask"] > 0) & (q["ask"] < 1)
        & (q["model_p"] > 0) & (q["model_p"] < 1)
        & (q["side"].isin(["yes", "no"]))
    ].copy()
    q = q.sort_values("snapshot_ts_utc")
    q = q.groupby(["ticker", "side"], as_index=False).tail(1)
    n_joinable_ticker_sides = int(len(q))

    # drop any ticker scored by round 549
    q = q[~q["ticker"].astype(str).isin(r549_tickers)].copy()
    n_after_r549_excl = int(len(q))
    # canonical YES side only (one row per contract); pre-registered from the start
    q = q[q["side"] == "yes"].copy()
    q["sport"] = q["sport"].astype(str).str.lower()
    q["market_type"] = q["market_type"].astype(str).str.lower()
    q["market"] = q["market_type"].map(MARKET_MAP).fillna(q["market_type"])
    q["line"] = pd.to_numeric(q["line"], errors="coerce")

    box_cache = {}
    score_cache = {}
    rows = []
    excl = collections.Counter()
    matched_counts = collections.Counter()

    for r in q.to_dict(orient="records"):
        rec = {
            "ticker": r["ticker"],
            "side": "yes",
            "sport": r["sport"],
            "market": r["market"],
            "player": r["player"] if r.get("player") is not None else "",
            "team": r["team"] if r.get("team") is not None else "",
            "game_id": str(r["game_id"]) if r.get("game_id") is not None else "",
            "date": DATE_PT,
            "threshold": "",
            "line": "" if pd.isna(r.get("line")) else float(r["line"]),
            "ask": float(r["ask"]),
            "bid": "" if pd.isna(r.get("bid")) else float(r["bid"]),
            "model_p": float(r["model_p"]),
            "cal_p": float(r["model_p"]),
            "model_source": r.get("model_source") if r.get("model_source") is not None else "",
            "matched": 0,
            "stat_value": "",
            "settled_yes": "",
            "y": "",
            "exclude_reason": "",
        }
        sport = rec["sport"]
        market = rec["market"]
        gid = rec["game_id"]
        try:
            line_val = float(rec["line"])
        except Exception:
            line_val = None

        if market in ("player_points", "player_rebounds", "player_assists", "player_threes"):
            key = (sport, gid)
            if key not in box_cache:
                box_cache[key] = load_box(gid, sport)
            lookup = box_cache[key]
            hits = match_player(lookup, rec["team"], rec["player"]) if lookup else None
            if lookup is None:
                rec["exclude_reason"] = "no_final_boxscore"
                excl["no_final_boxscore"] += 1
            elif not hits:
                rec["exclude_reason"] = "player_absent_from_boxscore_nonbinary_DNP_scalar"
                excl["player_absent_from_boxscore_nonbinary_DNP_scalar"] += 1
            else:
                h = hits[0]
                if len(hits) > 1 or h["dnp"] or not h["stats"]:
                    rec["exclude_reason"] = "ambiguous_or_dnp_flag_or_empty_stats"
                    excl["ambiguous_or_dnp_flag_or_empty_stats"] += 1
                else:
                    sv = stat_value(h["labels"], h["stats"], market)
                    if sv is None:
                        rec["exclude_reason"] = "stat_not_found"
                        excl["stat_not_found"] += 1
                    elif line_val is None:
                        rec["exclude_reason"] = "missing_line"
                        excl["missing_line"] += 1
                    else:
                        settled_yes = 1 if sv > line_val else 0
                        rec["stat_value"] = sv
                        rec["settled_yes"] = settled_yes
                        rec["threshold"] = line_val + 0.5
                        rec["y"] = 1 if settled_yes == 1 else 0  # side == yes
                        rec["matched"] = 1
                        matched_counts[(sport, market)] += 1
        elif sport == "nfl" and market in ("moneyline", "spread", "total"):
            if gid not in score_cache:
                score_cache[gid] = load_final_score(gid, "nfl")
            scores = score_cache[gid]
            if scores is None:
                rec["exclude_reason"] = "no_final_score"
                excl["no_final_score"] += 1
            elif line_val is None and market in ("spread", "total"):
                rec["exclude_reason"] = "missing_line"
                excl["missing_line"] += 1
            else:
                suffix = str(rec["ticker"]).split("-")[-1]
                if market == "moneyline":
                    code = suffix
                    team = TEAM_MAP.get(code, code)
                    if team not in scores:
                        rec["exclude_reason"] = "team_not_in_final"
                        excl["team_not_in_final"] += 1
                    else:
                        opp = [k for k in scores if k != team][0]
                        settled_yes = 1 if scores[team] > scores[opp] else 0
                        rec["stat_value"] = scores[team]
                        rec["settled_yes"] = settled_yes
                        rec["y"] = 1 if settled_yes == 1 else 0
                        rec["matched"] = 1
                        matched_counts[(sport, market)] += 1
                elif market == "spread":
                    code = re.sub(r"\d+$", "", suffix)
                    team = TEAM_MAP.get(code, code)
                    if team not in scores:
                        rec["exclude_reason"] = "team_not_in_final"
                        excl["team_not_in_final"] += 1
                    else:
                        opp = [k for k in scores if k != team][0]
                        margin = scores[team] - scores[opp]
                        settled_yes = 1 if margin > line_val else 0
                        rec["stat_value"] = margin
                        rec["settled_yes"] = settled_yes
                        rec["y"] = 1 if settled_yes == 1 else 0
                        rec["matched"] = 1
                        matched_counts[(sport, market)] += 1
                else:  # total
                    total = sum(scores.values())
                    settled_yes = 1 if total > line_val else 0
                    rec["stat_value"] = total
                    rec["settled_yes"] = settled_yes
                    rec["y"] = 1 if settled_yes == 1 else 0
                    rec["matched"] = 1
                    matched_counts[(sport, market)] += 1
        else:
            rec["exclude_reason"] = "unhandled_sport_market"
            excl["unhandled_sport_market"] += 1
        rows.append(rec)

    out_cols = [
        "ticker", "side", "sport", "market", "player", "team", "game_id",
        "date", "threshold", "line", "ask", "bid", "model_p", "cal_p",
        "model_source", "matched", "stat_value", "settled_yes", "y", "exclude_reason",
    ]
    out_csv = ROUND / "legs_dec26_qtl_residual.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    matched_rows = [r for r in rows if r["matched"] == 1]
    meta = {
        "code": "26DEC26",
        "date_pt": DATE_PT,
        "quote_snapshots_scanned": n_snaps,
        "dec26_rows_total": n_dec26_rows,
        "dec26_snapshots_with_rows": n_dec26_snaps,
        "dec26_unique_tickers": n_dec26_tickers,
        "joinable_ticker_sides_pre_exclusion": n_joinable_ticker_sides,
        "r549_tickers_excluded": len(r549_tickers),
        "ticker_sides_after_r549_exclusion": n_after_r549_excl,
        "yes_side_candidates": len(rows),
        "settled_binary_legs": len(matched_rows),
        "excluded_legs": len(rows) - len(matched_rows),
        "excluded_reasons": dict(excl),
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in sorted(matched_counts.items())},
        "games": len(set(r["game_id"] for r in matched_rows)),
        "games_by_sport": {
            sp: len(set(r["game_id"] for r in matched_rows if r["sport"] == sp))
            for sp in sorted(set(r["sport"] for r in matched_rows))
        },
        "ask_min": round(min(r["ask"] for r in rows), 4) if rows else None,
        "ask_max": round(max(r["ask"] for r in rows), 4) if rows else None,
        "model_p_min": round(min(r["model_p"] for r in rows), 4) if rows else None,
        "model_p_max": round(max(r["model_p"] for r in rows), 4) if rows else None,
        "note": "residual Dec 26 PT quote-log slice, YES-only one row per contract, tickers scored by round 549 excluded; settled from final ESPN box scores/scores",
    }
    (ROUND / "legs_dec26_qtl_residual_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
