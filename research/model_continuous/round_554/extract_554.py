#!/usr/bin/env python3
"""Round 554: extract the fresh never-scored settled quote-time-log residual
cohort — Dec 18, Dec 21, Dec 22, 2026 PT NBA player props (25 games) — and
settle them from completed NBA box scores (data/raw/nba_v2/box preferred,
data/raw/nba_box fallback for the 3 Dec 22 PT games). Tickers already scored
by forward_tracker (log/results), chalk settlements, or any prior round
leg/event file are excluded. YES side only (one canonical side per contract).

Read-only on quote_time_log/log/*.parquet, data/raw/nba_v2/box/*.json,
data/raw/nba_box/*.json and prior-round leg files. Writes only
research/model_continuous/round_554/. Light local extraction (no model fit,
no bootstrap) per CoS-108.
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
NBA_V2_BOX = ROOT / "data/raw/nba_v2/box"
NBA_BOX = ROOT / "data/raw/nba_box"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
ELIGIBLE_DATES = {"2026-12-18", "2026-12-21", "2026-12-22"}
PROP_MKTS = {"prop_points", "prop_rebounds", "prop_assists", "prop_threes"}
MARKET_MAP = {
    "prop_points": "player_points",
    "prop_rebounds": "player_rebounds",
    "prop_assists": "player_assists",
    "prop_threes": "player_threes",
}
TEAM_MAP = {"TBL": "TB", "NJD": "NJ", "LAK": "LA", "SJS": "SJ", "WAS": "WSH"}
EXCL_GLOBS = [
    "research/model_continuous/round_*/legs*.csv",
    "research/model_continuous/round_*/events*.csv",
]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    s = s.lower().replace(".", "").replace("'", "").replace("-", " ")
    s = re.sub(r"\s+", " ", s).strip()
    return s


def name_key(s: str):
    p = norm(s).split()
    return (p[0], p[-1]) if len(p) >= 2 else (p[0], "")


def load_box(gid: str):
    """Return (lookup, source) or (None, reason). Prefer nba_v2/box (has header
    completion flag); fall back to nba_box with final player stats."""
    f = NBA_V2_BOX / f"{gid}.json"
    src = "nba_v2_box"
    if f.exists():
        d = json.load(open(f))
        try:
            comp = d["header"]["competitions"][0]
            if not comp.get("status", {}).get("type", {}).get("completed"):
                return None, "box_not_completed"
        except Exception:
            return None, "box_bad_header"
    else:
        f = NBA_BOX / f"{gid}.json"
        src = "nba_box"
        if not f.exists():
            return None, "no_final_boxscore"
        d = json.load(open(f))
    out = {}
    for t in d.get("players", []):
        team = t.get("team", {}).get("abbreviation") if isinstance(t.get("team"), dict) else t.get("team")
        for grp in t.get("statistics", []):
            labels = grp.get("labels") or []
            for a in grp.get("athletes", []):
                nm = a.get("athlete", {}).get("displayName")
                stats = a.get("stats") or []
                if not nm:
                    continue
                out.setdefault((team, norm(nm)), []).append({
                    "labels": labels,
                    "stats": stats,
                    "dnp": bool(a.get("didNotPlay")),
                    "reason": a.get("reason"),
                })
    if not out:
        return None, "empty_boxscore"
    return out, src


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
        return float(d["PTS"]) if "PTS" in d else None
    if market == "player_rebounds":
        return float(d["REB"]) if "REB" in d else None
    if market == "player_assists":
        return float(d["AST"]) if "AST" in d else None
    if market == "player_threes":
        return float(str(d["3PT"]).split("-")[0]) if "3PT" in d else None
    return None


def settle_one(rec, box_cache):
    gid = str(rec["game_id"])
    if gid not in box_cache:
        box_cache[gid] = load_box(gid)
    lookup, src = box_cache[gid]
    if lookup is None:
        return 0, "", "", src
    hits = match_player(lookup, rec["team"], rec["player"])
    if not hits:
        return 0, "", "", "player_absent_from_boxscore_nonbinary_DNP_scalar"
    h = hits[0]
    if len(hits) > 1 or h["dnp"] or not h["stats"]:
        return 0, "", "", "ambiguous_or_dnp_flag_or_empty_stats"
    sv = stat_value(h["labels"], h["stats"], rec["market"])
    if sv is None:
        return 0, "", "", "stat_not_found"
    try:
        line_val = float(rec["line"])
    except Exception:
        return 0, "", "", "missing_line"
    if line_val != line_val:  # NaN
        return 0, "", "", "missing_line"
    return 1, sv, (1 if sv > line_val else 0), ""


def build_cohort():
    import pandas as pd

    excl = {}
    for name, path in [("ft_log", FT_LOG), ("ft_results", FT_RESULTS)]:
        s = set()
        with open(path) as fh:
            for line in fh:
                if '"ticker"' in line:
                    try: s.add(str(json.loads(line)["ticker"]))
                    except Exception: pass
        excl[name] = s
    chalk = set()
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try: chalk.add(str(json.loads(line)["ticker"]))
            except Exception: pass
    excl["chalk"] = chalk

    leg_files = []
    for pat in EXCL_GLOBS:
        leg_files += sorted(glob.glob(str(ROOT / pat)))
    leg_files = sorted(set(leg_files))
    for p in leg_files:
        try: dd = pd.read_csv(p)
        except Exception: continue
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in dd.columns:
                s |= set(dd[c].dropna().astype(str))
        if s: excl[Path(p).name + "|" + p.split("/round_")[-1].split("/")[0]] = s
    union = set().union(*excl.values())

    cols = ["snapshot_ts_utc","game_date_pt","ticker","sport","market_type","series",
            "game_id","side","ask","bid","ask_valid","pregame","minutes_to_tip",
            "model_p","player","team","line","model_source"]
    parts = []
    n_snaps = 0
    for f in sorted(glob.glob(QUOTE_GLOB)):
        n_snaps += 1
        dd = pd.read_parquet(f, columns=cols)
        dd = dd[dd["game_date_pt"].astype(str) >= "2026-12-18"]
        if len(dd):
            parts.append(dd)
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
    q_valid = q.copy()
    q["game_date_pt"] = q["game_date_pt"].astype(str)
    q["sport"] = q["sport"].astype(str).str.lower()
    q["market_type"] = q["market_type"].astype(str).str.lower()
    q = q[q["side"] == "yes"].copy()
    q = q[~q["ticker"].astype(str).isin(union)].copy()
    elig = q[
        q["game_date_pt"].isin(ELIGIBLE_DATES)
        & (q["sport"] == "nba")
        & (q["market_type"].isin(PROP_MKTS))
    ].copy()
    stats = {
        "quote_snapshots_scanned": n_snaps,
        "rows_dec18plus_total": n_rows,
        "joinable_ticker_sides_pre_exclusion": int(len(q_valid)),
        "yes_after_exclusion_all_sports_dates": int(len(q)),
        "exclusion_set_union_size": len(union),
        "leg_files_examined": len(leg_files),
        "eligible_candidates": int(len(elig)),
        "eligible_by_date_market": {f"{k[0]}|{k[1]}": int(v) for k, v in
            elig.groupby(["game_date_pt", "market_type"]).size().items()},
        "eligible_games": int(elig["game_id"].nunique()),
    }
    return q_valid, elig, stats


def main():
    import pandas as pd

    q_valid, elig, stats = build_cohort()
    elig = elig.copy()
    elig["market"] = elig["market_type"].map(MARKET_MAP).fillna(elig["market_type"])
    box_cache = {}
    rows = []
    excl_reason = collections.Counter()
    matched_counts = collections.Counter()
    box_sources = collections.Counter()
    for r in elig.to_dict(orient="records"):
        rec = {
            "ticker": r["ticker"],
            "side": "yes",
            "sport": "nba",
            "market": r["market"],
            "player": r["player"] if r.get("player") is not None else "",
            "team": r["team"] if r.get("team") is not None else "",
            "game_id": str(r["game_id"]),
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
        matched, sv, settled_yes, reason = settle_one(rec, box_cache)
        if matched:
            rec["stat_value"] = sv
            rec["settled_yes"] = settled_yes
            rec["threshold"] = float(rec["line"]) + 0.5
            rec["y"] = 1 if settled_yes == 1 else 0
            rec["matched"] = 1
            matched_counts[(rec["market"],)] += 1
            box_sources[box_cache[rec["game_id"]][1]] += 1
        else:
            rec["exclude_reason"] = reason
            excl_reason[reason] += 1
        rows.append(rec)

    out_cols = ["ticker","side","sport","market","player","team","game_id","date",
                "threshold","line","ask","bid","model_p","cal_p","model_source",
                "matched","stat_value","settled_yes","y","exclude_reason"]
    out_csv = ROUND / "legs_dec18_21_22_qtl_box_residual.csv"
    with open(out_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=out_cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    # --- settlement-rule validation on already-settled NBA tickers ---
    meta_by_ticker = {}
    for rr in q_valid.to_dict(orient="records"):
        meta_by_ticker.setdefault(str(rr["ticker"]), rr)

    def validate_against(records, label):
        n_tot = n_settle = n_match = 0
        detail = collections.Counter()
        for rr in records:
            t = str(rr["ticker"])
            n_tot += 1
            m = meta_by_ticker.get(t)
            if m is None:
                detail["missing_quote_row"] += 1
                continue
            mk_raw = str(rr.get("market_type", rr.get("market", ""))).lower()
            mk = MARKET_MAP.get(mk_raw, mk_raw)
            if mk not in MARKET_MAP.values():
                detail["non_prop_market_skipped"] += 1
                continue
            line = rr.get("line")
            if line is None or str(line) == "nan" or str(line) == "":
                line = m.get("line")
            rec = {
                "ticker": t, "sport": "nba", "market": mk,
                "player": m.get("player") or "", "team": m.get("team") or "",
                "game_id": str(m.get("game_id")), "line": line,
            }
            matched, sv, settled_yes, reason = settle_one(rec, box_cache)
            if not matched:
                detail[reason] += 1
                continue
            n_settle += 1
            y_ref = int(round(float(rr["y"])))
            if int(settled_yes) == y_ref:
                n_match += 1
            else:
                detail["mismatch"] += 1
        return {"label": label, "rows": n_tot, "box_settleable": n_settle,
                "matches_y": n_match, "details": dict(detail)}

    r544 = pd.read_csv(ROOT / "research/model_continuous/round_544/legs_residual.csv")
    r544_nba = r544[r544["sport"].astype(str).str.lower() == "nba"].copy()
    r544_nba["market_type"] = r544_nba["market_type"].astype(str).str.lower()
    val544 = validate_against(r544_nba.to_dict(orient="records"), "round544 NBA props Dec18/21/22/23")

    r553 = pd.read_csv(ROOT / "research/model_continuous/round_553/legs_dec23_24_qtl_espn_residual.csv")
    r553_nba = r553[(r553["sport"].astype(str).str.lower() == "nba") & (r553["matched"] == 1)].copy()
    val553 = validate_against(r553_nba.to_dict(orient="records"), "round553 NBA props Dec23")

    matched_rows = [r for r in rows if r["matched"] == 1]
    meta = {
        "date_pt_eligible": "2026-12-18, 2026-12-21, 2026-12-22 NBA player props",
        "quote_snapshots_scanned": stats["quote_snapshots_scanned"],
        "total_rows_dec18plus": stats["rows_dec18plus_total"],
        "joinable_ticker_sides_pre_exclusion": stats["joinable_ticker_sides_pre_exclusion"],
        "exclusion_set_union_size": stats["exclusion_set_union_size"],
        "leg_files_examined": stats["leg_files_examined"],
        "yes_after_exclusion_all_sports_dates": stats["yes_after_exclusion_all_sports_dates"],
        "eligible_candidates": int(len(rows)),
        "eligible_by_date_market": stats["eligible_by_date_market"],
        "settled_binary_legs": len(matched_rows),
        "excluded_legs": len(rows) - len(matched_rows),
        "excluded_reasons": dict(excl_reason),
        "settled_by_market": {k[0]: v for k, v in sorted(matched_counts.items())},
        "box_sources": dict(box_sources),
        "games": len(set(r["game_id"] for r in matched_rows)),
        "dates": sorted(set(r["date"] for r in matched_rows)),
        "ask_min": round(min(r["ask"] for r in rows), 4) if rows else None,
        "ask_max": round(max(r["ask"] for r in rows), 4) if rows else None,
        "model_p_min": round(min(r["model_p"] for r in rows), 6) if rows else None,
        "model_p_max": round(max(r["model_p"] for r in rows), 6) if rows else None,
        "settlement_rule_validation_r544_nba": val544,
        "settlement_rule_validation_r553_nba": val553,
        "note": "fresh never-scored quote-log residual: Dec 18/21/22 2026 PT NBA player props, YES-only one row per contract, all prior-scored ticker sets excluded, settled from completed NBA box scores",
    }
    (ROUND / "legs_dec18_21_22_qtl_box_residual_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
