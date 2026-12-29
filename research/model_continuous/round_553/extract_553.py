#!/usr/bin/env python3
"""Round 553: extract the fresh never-scored settled quote-time-log residual
cohort — Dec 23, 2026 PT NBA props (15 games) and Dec 24, 2026 PT NFL game
lines (1 game) — and settle them from completed ESPN finals in
data/raw/grading/.  Tickers already scored by forward_tracker (log/results)
or any prior round leg file (rounds 534/539/540/544/545/549/550/551) are
excluded; the NCAAB Dec 23 rows (40 candidates, 7 games) are excluded because
no NCAAB grading finals exist.  YES side only (one canonical side per contract).

Modes:
  --preflight : metadata-only counts/bands/overlap/grading-completion; never
                opens box-score stats or scores (safe before PREREG).
  (default)   : settle legs from ESPN finals, write legs CSV + meta JSON, and
                validate the settlement rule against round 544 Dec 23 NBA and
                round 540 Dec 24 NFL already-settled tickers.

Read-only on quote_time_log/log/*.parquet, data/raw/grading/espn_*.json and
prior-round leg files.  Writes only research/model_continuous/round_553/.
Light local extraction (no model fit, no bootstrap) per CoS-108.
"""
from __future__ import annotations

import collections
import csv
import glob
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
GRADING = ROOT / "data/raw/grading"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
EXCL_FILES = {
    "r534_events_testA": (ROOT / "research/model_continuous/round_534/events_testA.csv", ["ticker"]),
    "r534_legs_testB": (ROOT / "research/model_continuous/round_534/legs_testB.csv", ["ticker"]),
    "r539_legs": (ROOT / "research/model_continuous/round_539/legs.csv", ["ticker"]),
    "r540_legs_dec24": (ROOT / "research/model_continuous/round_540/legs_dec24.csv", ["ticker"]),
    "r544_legs_residual": (ROOT / "research/model_continuous/round_544/legs_residual.csv", ["ticker"]),
    "r545_legs_onepoint": (ROOT / "research/model_continuous/round_545/legs_onepoint.csv", ["ticker_ml", "ticker_sp"]),
    "r549_legs_dec26": (ROOT / "research/model_continuous/round_549/legs_dec26.csv", ["ticker"]),
    "r550_legs_dec26_qtl_residual": (ROOT / "research/model_continuous/round_550/legs_dec26_qtl_residual.csv", ["ticker"]),
    "r551_legs_dec25_qtl_espn_residual": (ROOT / "research/model_continuous/round_551/legs_dec25_qtl_espn_residual.csv", ["ticker"]),
}
ELIGIBLE = {("2026-12-23", "nba"), ("2026-12-24", "nfl")}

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


def settle_one(rec, box_cache, score_cache):
    """Return (matched, stat_value, settled_yes, reason) using ESPN finals."""
    sport = rec["sport"]
    market = rec["market"]
    gid = str(rec["game_id"])
    try:
        line_val = float(rec["line"])
    except Exception:
        line_val = None

    if market in ("player_points", "player_rebounds", "player_assists", "player_threes"):
        key = (sport, gid)
        if key not in box_cache:
            box_cache[key] = load_box(gid, sport)
        lookup = box_cache[key]
        if lookup is None:
            return 0, "", "", "no_final_boxscore"
        hits = match_player(lookup, rec["team"], rec["player"])
        if not hits:
            return 0, "", "", "player_absent_from_boxscore_nonbinary_DNP_scalar"
        h = hits[0]
        if len(hits) > 1 or h["dnp"] or not h["stats"]:
            return 0, "", "", "ambiguous_or_dnp_flag_or_empty_stats"
        sv = stat_value(h["labels"], h["stats"], market)
        if sv is None:
            return 0, "", "", "stat_not_found"
        if line_val is None:
            return 0, "", "", "missing_line"
        return 1, sv, (1 if sv > line_val else 0), ""
    if sport == "nfl" and market in ("moneyline", "spread", "total"):
        if gid not in score_cache:
            score_cache[gid] = load_final_score(gid, "nfl")
        scores = score_cache[gid]
        if scores is None:
            return 0, "", "", "no_final_score"
        if line_val is None and market in ("spread", "total"):
            return 0, "", "", "missing_line"
        suffix = str(rec["ticker"]).split("-")[-1]
        if market == "moneyline":
            code = suffix
            team = TEAM_MAP.get(code, code)
            if team not in scores:
                return 0, "", "", "team_not_in_final"
            opp = [k for k in scores if k != team][0]
            return 1, scores[team], (1 if scores[team] > scores[opp] else 0), ""
        if market == "spread":
            code = re.sub(r"\d+$", "", suffix)
            team = TEAM_MAP.get(code, code)
            if team not in scores:
                return 0, "", "", "team_not_in_final"
            opp = [k for k in scores if k != team][0]
            margin = scores[team] - scores[opp]
            return 1, margin, (1 if margin > line_val else 0), ""
        total = sum(scores.values())
        return 1, total, (1 if total > line_val else 0), ""
    return 0, "", "", "unhandled_sport_market"


def build_cohort():
    import pandas as pd

    excl = {}
    ft_log = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if '"ticker"' in line:
                try:
                    ft_log.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    ft_res = set()
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line:
                try:
                    ft_res.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    excl["ft_log"] = ft_log
    excl["ft_results"] = ft_res
    for name, (path, cols) in EXCL_FILES.items():
        d = pd.read_csv(path)
        s = set()
        for c in cols:
            if c in d.columns:
                s |= set(d[c].dropna().astype(str))
        excl[name] = s
    union = set().union(*excl.values())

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
        d = d[d["game_date_pt"].astype(str).isin(["2026-12-23", "2026-12-24"])]
        if len(d):
            parts.append(d)
    q_all = pd.concat(parts, ignore_index=True)
    n_rows = int(len(q_all))
    for c in ("ask", "bid", "model_p", "minutes_to_tip", "line"):
        q_all[c] = pd.to_numeric(q_all[c], errors="coerce")
    q_all["side"] = q_all["side"].astype(str).str.lower()
    q_all["sport"] = q_all["sport"].astype(str).str.lower()
    q = q_all[
        (q_all["pregame"] == True) & (q_all["ask_valid"] == True)
        & (q_all["minutes_to_tip"] > 0)
        & (q_all["ask"] > 0) & (q_all["ask"] < 1)
        & (q_all["model_p"] > 0) & (q_all["model_p"] < 1)
        & (q_all["side"].isin(["yes", "no"]))
    ].copy()
    q = q.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    n_joinable_sides = int(len(q))
    q_valid = q.copy()
    q["game_date_pt"] = q["game_date_pt"].astype(str)
    q["sport"] = q["sport"].astype(str).str.lower()
    q = q[q["side"] == "yes"].copy()
    q["eligible_sport_date"] = [(d, s) in ELIGIBLE for d, s in zip(q["game_date_pt"], q["sport"])]
    n_yes_before_excl = int(len(q))
    q = q[~q["ticker"].astype(str).isin(union)].copy()
    n_after_excl = int(len(q))
    stats = {
        "quote_snapshots_scanned": n_snaps,
        "two_date_rows_total": n_rows,
        "joinable_ticker_sides_pre_exclusion": n_joinable_sides,
        "yes_side_before_exclusion": n_yes_before_excl,
        "excluded_ticker_counts": {k: len(v) for k, v in excl.items()},
        "exclus_sets_union": len(union),
        "yes_after_exclusion": n_after_excl,
        "yes_after_exclusion_by_date_sport": {},
        "non_eligible_sport_date_after_exclusion": {},
    }
    q_elig = q[q["eligible_sport_date"]].copy()
    q_non = q[~q["eligible_sport_date"]].copy()
    for k, v in q.groupby(["game_date_pt", "sport"]).size().items():
        stats["yes_after_exclusion_by_date_sport"][f"{k[0]}|{k[1]}"] = int(v)
    for k, v in q_non.groupby(["game_date_pt", "sport"]).size().items():
        stats["non_eligible_sport_date_after_exclusion"][f"{k[0]}|{k[1]}"] = int(v)
    return q_valid, q_elig, q_non, stats, excl


def preflight():
    import pandas as pd
    q_valid, q_elig, q_non, stats, excl = build_cohort()
    out = dict(stats)
    out["candidate_rows"] = int(len(q_elig))
    out["candidates_by_sport_market"] = {}
    for (sp, mk), g in q_elig.groupby(["sport", "market_type"]):
        out["candidates_by_sport_market"][f"{sp}|{mk}"] = int(len(g))
    out["candidates_by_date_sport"] = {}
    for (d, sp), g in q_elig.groupby(["game_date_pt", "sport"]):
        out["candidates_by_date_sport"][f"{d}|{sp}"] = {
            "n": int(len(g)), "games": int(g["game_id"].nunique()),
            "ask_min": round(float(g["ask"].min()), 4), "ask_max": round(float(g["ask"].max()), 4),
            "model_p_min": round(float(g["model_p"].min()), 6),
            "model_p_max": round(float(g["model_p"].max()), 6),
            "model_sources": {str(k): int(v) for k, v in g["model_source"].fillna("NULL").value_counts().items()},
            "minutes_to_tip_min": round(float(g["minutes_to_tip"].min()), 2),
            "minutes_to_tip_median": round(float(g["minutes_to_tip"].median()), 2),
            "minutes_to_tip_max": round(float(g["minutes_to_tip"].max()), 2),
        }
    out["band_counts"] = {
        "0.80<=p<=0.99": int(((q_elig["model_p"] >= 0.80) & (q_elig["model_p"] <= 0.99)).sum()),
        "p>=0.95": int((q_elig["model_p"] >= 0.95).sum()),
        "0.90<=p<0.95": int(((q_elig["model_p"] >= 0.90) & (q_elig["model_p"] < 0.95)).sum()),
        "p>0.90": int((q_elig["model_p"] > 0.90).sum()),
        "nba_0.80<=p<=0.99": int(((q_elig["sport"] == "nba") & (q_elig["model_p"] >= 0.80) & (q_elig["model_p"] <= 0.99)).sum()),
        "nba_p>=0.95": int(((q_elig["sport"] == "nba") & (q_elig["model_p"] >= 0.95)).sum()),
    }
    # overlap with chalk_capture settled for 26DEC23 / 26DEC24
    chalk = set()
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            if "26DEC23" in line or "26DEC24" in line:
                try:
                    chalk.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    out["overlap_with_chalk_settled_dec23_24"] = int(q_elig["ticker"].astype(str).isin(chalk).sum())
    out["chalk_dec23_24_tickers_total"] = len(chalk)
    # grading completion check (no scores/stats read)
    checks = {}
    for (d, sp), g in q_elig.groupby(["game_date_pt", "sport"]):
        for gid in sorted(set(g["game_id"].dropna().astype(str))):
            f = GRADING / f"espn_{sp}_{gid}.json"
            if not f.exists():
                checks[f"{sp}|{gid}"] = "missing"
                continue
            dd = json.load(open(f))
            comp = dd.get("header", {}).get("competitions", [{}])[0]
            checks[f"{sp}|{gid}"] = bool(comp.get("status", {}).get("type", {}).get("completed"))
    out["grading_completed_by_game"] = checks
    out["grading_games_total"] = len(checks)
    out["grading_games_completed"] = int(sum(1 for v in checks.values() if v is True))
    (ROUND / "preflight.json").write_text(json.dumps(out, indent=2) + "\n")
    print(json.dumps(out, indent=2))


def main():
    import pandas as pd
    q_valid, q_elig, q_non, stats, excl = build_cohort()
    if "--preflight" in sys.argv:
        preflight()
        return

    q_elig = q_elig.copy()
    q_elig["market"] = q_elig["market_type"].map(MARKET_MAP).fillna(q_elig["market_type"])
    q_elig["line"] = pd.to_numeric(q_elig["line"], errors="coerce")
    box_cache, score_cache = {}, {}
    rows = []
    excl_reason = collections.Counter()
    matched_counts = collections.Counter()
    for r in q_elig.to_dict(orient="records"):
        rec = {
            "ticker": r["ticker"],
            "side": "yes",
            "sport": r["sport"],
            "market": r["market"],
            "player": r["player"] if r.get("player") is not None else "",
            "team": r["team"] if r.get("team") is not None else "",
            "game_id": str(r["game_id"]) if r.get("game_id") is not None else "",
            "date": r["game_date_pt"],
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
        matched, sv, settled_yes, reason = settle_one(rec, box_cache, score_cache)
        if matched:
            rec["stat_value"] = sv
            rec["settled_yes"] = settled_yes
            rec["threshold"] = float(rec["line"]) + 0.5 if rec["market"].startswith("player_") else rec["line"]
            rec["y"] = 1 if settled_yes == 1 else 0
            rec["matched"] = 1
            matched_counts[(rec["sport"], rec["market"])] += 1
        else:
            rec["exclude_reason"] = reason
            excl_reason[reason] += 1
        rows.append(rec)

    out_cols = [
        "ticker", "side", "sport", "market", "player", "team", "game_id",
        "date", "threshold", "line", "ask", "bid", "model_p", "cal_p",
        "model_source", "matched", "stat_value", "settled_yes", "y", "exclude_reason",
    ]
    out_csv = ROUND / "legs_dec23_24_qtl_espn_residual.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    # --- settlement-rule validation on already-settled round 544 Dec 23 NBA
    # tickers (chalk y) and round 540 Dec 24 NFL tickers (chalk y) ---
    meta_by_ticker = {}
    for rr in q_valid.to_dict(orient="records"):
        meta_by_ticker.setdefault(str(rr["ticker"]), rr)

    def validate_against(ticker_y_rows, sport_filter, market_map_col, date_filter=None):
        n_tot = n_settle = n_match = 0
        detail = collections.Counter()
        for rr in ticker_y_rows:
            t = str(rr["ticker"])
            n_tot += 1
            m = meta_by_ticker.get(t)
            if m is None:
                detail["missing_quote_row"] += 1
                continue
            sp = str(rr.get(sport_filter, m.get("sport"))).lower()
            mk_raw = str(rr.get(market_map_col, m.get("market_type"))).lower()
            mk = MARKET_MAP.get(mk_raw, mk_raw)
            rec = {
                "ticker": t, "sport": sp, "market": mk,
                "player": m.get("player") or "", "team": m.get("team") or "",
                "game_id": str(m.get("game_id")),
                "line": rr.get("line") if rr.get("line") is not None and str(rr.get("line")) != "nan" else m.get("line"),
            }
            matched, sv, settled_yes, reason = settle_one(rec, box_cache, score_cache)
            if not matched:
                detail[reason] += 1
                continue
            n_settle += 1
            y_ref = int(round(float(rr["y"])))
            if int(settled_yes) == y_ref:
                n_match += 1
            else:
                detail["mismatch"] += 1
        return {"rows": n_tot, "espn_settleable": n_settle, "matches_y": n_match, "details": dict(detail)}

    r544 = pd.read_csv(EXCL_FILES["r544_legs_residual"][0])
    r544_23 = r544[(r544["game_date_pt"].astype(str) == "2026-12-23") & (r544["sport"].astype(str).str.lower() == "nba")]
    val544 = validate_against(r544_23.to_dict(orient="records"), "sport", "market_type", "2026-12-23")
    r540 = pd.read_csv(EXCL_FILES["r540_legs_dec24"][0])
    SERIES_TO_MKT = {"kxnflspread": "spread", "kxnfltotal": "total", "kxnflgame": "moneyline"}
    r540_rows = []
    for rr in r540.to_dict(orient="records"):
        rr = dict(rr)
        rr["sport"] = "nfl"
        rr["market_type"] = SERIES_TO_MKT.get(str(rr.get("series", "")).lower(), str(rr.get("series", "")).lower())
        r540_rows.append(rr)
    val540 = validate_against(r540_rows, "sport", "market_type", "2026-12-24")

    matched_rows = [r for r in rows if r["matched"] == 1]
    meta = {
        "date_pt_eligible": "2026-12-23 NBA props + 2026-12-24 NFL game lines",
        "quote_snapshots_scanned": stats["quote_snapshots_scanned"],
        "total_rows_both_dates": stats["two_date_rows_total"],
        "joinable_ticker_sides_pre_exclusion": stats["joinable_ticker_sides_pre_exclusion"],
        "excluded_ticker_counts": stats["excluded_ticker_counts"],
        "yes_after_exclusion_by_date_sport": stats["yes_after_exclusion_by_date_sport"],
        "non_eligible_sport_date_after_exclusion": stats["non_eligible_sport_date_after_exclusion"],
        "yes_candidates_eligible": int(len(rows)),
        "settled_binary_legs": len(matched_rows),
        "excluded_legs": len(rows) - len(matched_rows),
        "excluded_reasons": dict(excl_reason),
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": v for k, v in sorted(matched_counts.items())},
        "games": len(set(r["game_id"] for r in matched_rows)),
        "games_by_sport": {
            sp: len(set(r["game_id"] for r in matched_rows if r["sport"] == sp))
            for sp in sorted(set(r["sport"] for r in matched_rows))
        },
        "ask_min": round(min(r["ask"] for r in rows), 4) if rows else None,
        "ask_max": round(max(r["ask"] for r in rows), 4) if rows else None,
        "model_p_min": round(min(r["model_p"] for r in rows), 6) if rows else None,
        "model_p_max": round(max(r["model_p"] for r in rows), 6) if rows else None,
        "settlement_rule_validation_r544_dec23_nba": val544,
        "settlement_rule_validation_r540_dec24_nfl": val540,
        "note": "fresh never-scored quote-log residual: Dec 23 2026 PT NBA props + Dec 24 2026 PT NFL game lines, YES-only one row per contract, all prior-scored ticker sets excluded, settled from completed ESPN finals",
    }
    (ROUND / "legs_dec23_24_qtl_espn_residual_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
