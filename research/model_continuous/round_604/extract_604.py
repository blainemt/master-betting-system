#!/usr/bin/env python3
"""Round 604 extraction + settlement mapper.

Cohort: fresh never-scored 2026-12-29 PT NBA + NHL quote-time-log YES tickers
(served model_p, ask; prior scored tickers excluded by preflight).
Settles from completed ESPN grading boxscores (data/raw/grading/espn_{sport}_{gid}.json).
Also validates the settlement mapper against round 550's Dec 26 settled legs and
round 592's Dec 28 NBA+NHL legs (NOT scored here).

Read-only on snapshots, grading JSONs, prior-round files. Writes only this
round folder. Light local join (no fit/bootstrap; scoring runs off-box).
"""
from __future__ import annotations

import glob
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
R550_LEGS = ROOT / "research/model_continuous/round_550/legs_dec26_qtl_residual.csv"
R592_LEGS = ROOT / "research/model_continuous/round_592/legs_dec28_qtl_nba_nhl_yes.csv"
GRADING = ROOT / "data/raw/grading"
DATE = "2026-12-29"
TAG = "26DEC29"
SAMPLE_ID = "shadow_fixes_post_dec29_qtl_nba_nhl_yes_2026"

MARKET_MAP = {
    ("NBA", "prop_points"): "player_points",
    ("NBA", "prop_rebounds"): "player_rebounds",
    ("NBA", "prop_assists"): "player_assists",
    ("NBA", "prop_threes"): "player_threes",
    ("NHL", "prop_points"): "player_points",
}
SUFFIXES = {"jr", "sr", "ii", "iii", "iv", "v"}


def norm_name(s: Any) -> str:
    if s is None:
        return ""
    t = unicodedata.normalize("NFKD", str(s))
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = t.lower()
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    toks = [x for x in t.split() if x]
    while len(toks) > 1 and toks[-1] in SUFFIXES:
        toks.pop()
    return " ".join(toks)


def _completed(d: Dict[str, Any]) -> bool:
    comp = d.get("header", {}).get("competitions", [{}])[0]
    st = comp.get("status", {}).get("type", {})
    return bool(st.get("completed"))


def _load_json(path: Path) -> Optional[Dict[str, Any]]:
    if not path.exists():
        return None
    try:
        return json.load(open(path))
    except Exception:
        return None


def _stat_num(v: Any) -> Optional[float]:
    if v is None:
        return None
    s = str(v).strip()
    if s in ("", "-", "--", "NaN", "nan", "null", "None"):
        return None
    try:
        return float(s)
    except Exception:
        return None


def _three_made(v: Any) -> Optional[float]:
    if v is None:
        return 0.0
    s = str(v).strip()
    if s in ("", "-", "--", "NaN", "nan", "null", "None"):
        return 0.0
    if "-" in s:
        part = s.split("-")[0].strip()
        try:
            return float(part)
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


def build_rosters(sport: str, grading_path: Path) -> Tuple[Optional[Dict[str, Dict[str, Any]]], str]:
    """Return {norm_name: {'sport':..,'dnp':bool,'stats':{...}}} and a status."""
    d = _load_json(grading_path)
    if d is None:
        return None, "missing_grading_file"
    if not _completed(d):
        return None, "grading_not_completed"
    rosters: Dict[str, Dict[str, Any]] = {}
    bs = d.get("boxscore", {})
    if sport == "nba":
        for team in bs.get("players", []) or []:
            stats_groups = team.get("statistics", []) or []
            if not stats_groups:
                continue
            g = stats_groups[0]
            names = list(g.get("names", []) or [])
            idx = {str(nm): i for i, nm in enumerate(names)}
            for a in g.get("athletes", []) or []:
                ath = a.get("athlete", {}) or {}
                nm = norm_name(ath.get("displayName"))
                if not nm:
                    continue
                vals = a.get("stats")
                did_not_play = bool(a.get("didNotPlay"))
                stats: Dict[str, Optional[float]] = {}
                for key, code in (("pts", "PTS"), ("reb", "REB"), ("ast", "AST")):
                    j = idx.get(code)
                    stats[key] = None if (j is None or not isinstance(vals, list) or j >= len(vals)) else _stat_num(vals[j])
                j3 = idx.get("3PT")
                stats["tpm"] = None if (j3 is None or not isinstance(vals, list) or j3 >= len(vals)) else _three_made(vals[j3])
                if nm not in rosters:
                    rosters[nm] = {"sport": "nba", "dnp": did_not_play, "stats": stats,
                                   "has_stats_list": isinstance(vals, list) and len(vals) > 0}
                else:
                    rosters[nm]["dnp"] = rosters[nm]["dnp"] and did_not_play
    elif sport == "nhl":
        for team in bs.get("players", []) or []:
            for g in team.get("statistics", []) or []:
                gname = str(g.get("name", "")).lower()
                if gname not in ("forwards", "defenses", "skaters"):
                    continue
                keys = list(g.get("keys", []) or [])
                kidx = {str(k): i for i, k in enumerate(keys)}
                for a in g.get("athletes", []) or []:
                    ath = a.get("athlete", {}) or {}
                    nm = norm_name(ath.get("displayName"))
                    if not nm:
                        continue
                    vals = a.get("stats")
                    stats = {}
                    for key, code in (("goals", "goals"), ("assists", "assists")):
                        j = kidx.get(code)
                        stats[key] = None if (j is None or not isinstance(vals, list) or j >= len(vals)) else _stat_num(vals[j])
                    if nm not in rosters:
                        rosters[nm] = {"sport": "nhl", "dnp": False, "stats": stats,
                                       "has_stats_list": isinstance(vals, list) and len(vals) > 0}
    else:
        return None, "unsupported_sport"
    return rosters, "ok"


def settle_one(sport: str, market: str, player: Any, line: float, rosters: Dict[str, Dict[str, Any]]) -> Tuple[Optional[int], Optional[float], str]:
    nm = norm_name(player)
    if not nm or nm not in rosters:
        return None, None, "unmatched_player"
    rec = rosters[nm]
    stats = rec["stats"]
    if rec["dnp"] or not rec.get("has_stats_list", False):
        return None, None, "dnp_or_empty_stats"
    sp = sport.lower()
    if sp == "nba":
        key = {"player_points": "pts", "player_rebounds": "reb",
               "player_assists": "ast", "player_threes": "tpm"}.get(market)
    else:
        key = "points" if market == "player_points" else None
    if key is None:
        return None, None, "unhandled_market"
    if sp == "nhl":
        g = stats.get("goals")
        a = stats.get("assists")
        if g is None or a is None:
            return None, None, "stat_missing"
        val = float(g) + float(a)
    else:
        val = stats.get(key)
        if val is None:
            return None, None, "stat_missing"
    if line is None:
        return None, None, "missing_line"
    if abs(val - line) < 1e-9:
        return None, val, "push"
    return (1 if val > line else 0), val, ""


def build_cohort() -> Tuple[pd.DataFrame, int]:
    cols = ["snapshot_ts_utc", "snapshot_ts_pt", "game_date_pt", "ticker", "sport",
            "market_type", "game_id", "game_key", "event_ticker", "game_start_utc",
            "side", "ask", "bid", "ask_valid", "pregame", "minutes_to_tip", "model_p",
            "model_p_raw", "model_source", "model_version", "line", "player", "team",
            "kalshi_title", "yes_sub_title"]
    parts = []
    n_files = 0
    for f in sorted(glob.glob(QUOTE_GLOB)):
        n_files += 1
        d = pd.read_parquet(f, columns=cols)
        d = d[(d["game_date_pt"].astype(str) == DATE)
              & (d["sport"].astype(str).str.upper().isin(["NBA", "NHL"]))]
        if not len(d):
            continue
        for c in ("ask", "bid", "model_p", "model_p_raw", "minutes_to_tip", "line"):
            d[c] = pd.to_numeric(d[c], errors="coerce")
        d["side"] = d["side"].astype(str).str.lower()
        d = d[(d["pregame"] == True) & (d["ask_valid"] == True) & (d["minutes_to_tip"] > 0)
              & (d["ask"] > 0) & (d["ask"] < 1) & (d["model_p"] > 0) & (d["model_p"] < 1)
              & (d["side"].isin(["yes", "no"]))]
        if len(d):
            parts.append(d)
    q = pd.concat(parts, ignore_index=True)
    q = q.sort_values("snapshot_ts_utc").groupby(["ticker", "side"], as_index=False).tail(1)
    q["ticker"] = q["ticker"].astype(str)

    # prior scored union (same rule as preflight)
    union = set()
    with open(FT_RESULTS) as fh:
        for line in fh:
            if '"ticker"' in line:
                try:
                    union.add(str(json.loads(line)["ticker"]))
                except Exception:
                    pass
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                union.add(str(json.loads(line)["ticker"]))
            except Exception:
                pass
    leg_files = sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv")))
    leg_files += sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv")))
    for p in leg_files:
        if "/round_604/" in p:
            continue
        try:
            dd = pd.read_csv(p)
        except Exception:
            continue
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in dd.columns:
                union |= set(dd[c].dropna().astype(str))

    qy = q[q["side"] == "yes"].copy()
    qy = qy[~qy["ticker"].isin(union)].copy()
    qy["sport"] = qy["sport"].astype(str).str.upper()
    qy["market"] = [MARKET_MAP.get((sp, mk), None) for sp, mk in zip(qy["sport"], qy["market_type"].astype(str).str.lower())]
    qy["date"] = DATE
    qy["threshold"] = qy["line"]
    qy["cal_p"] = qy["model_p"]

    # tracker membership (descriptive)
    trk = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
                t = o.get("ticker")
                if t:
                    trk.add(str(t))
            except Exception:
                pass
    qy["in_tracker"] = qy["ticker"].isin(trk)
    return qy, n_files


def settle_frame(df: pd.DataFrame, sport_col: str, game_col: str, market_col: str,
                 player_col: str, line_col: str) -> pd.DataFrame:
    cache: Dict[Tuple[str, str], Tuple[Optional[Dict[str, Dict[str, Any]]], str]] = {}
    ys, vals, reasons = [], [], []
    for _, r in df.iterrows():
        sp = str(r[sport_col]).lower()
        gid = str(r[game_col])
        mk = str(r[market_col])
        key = (sp, gid)
        if key not in cache:
            cache[key] = build_rosters(sp, GRADING / f"espn_{sp}_{gid}.json")
        rosters, status = cache[key]
        if rosters is None:
            ys.append(None); vals.append(None); reasons.append(status); continue
        line = r[line_col]
        try:
            line_v = None if pd.isna(line) else float(line)
        except Exception:
            line_v = None
        y, sv, reason = settle_one(sp, mk, r[player_col], line_v, rosters)
        ys.append(y); vals.append(sv); reasons.append(reason)
    out = df.copy()
    out["y"] = ys
    out["stat_value"] = vals
    out["exclude_reason"] = reasons
    return out


def validate_on_round550(legs_path: Path = R550_LEGS) -> Dict[str, Any]:
    d = pd.read_csv(legs_path)
    v = d[d["sport"].astype(str).str.lower().isin(["nba", "nhl"])].copy()
    if "matched" in v.columns:
        v = v[(v["matched"] == 1) & v["y"].notna()].copy()
    else:
        v = v[v["y"].notna()].copy()
    v["sport"] = v["sport"].str.upper()
    v["market"] = v["market"].astype(str).str.lower()
    if "player" not in v.columns:
        return {"available": False, "reason": "no player column"}
    sv = settle_frame(v, "sport", "game_id", "market", "player", "line")
    mapped = sv[sv["y"].notna()].copy()
    if not len(mapped):
        return {"available": False, "rows_input": int(len(v)), "mapped": 0,
                "reasons": sv["exclude_reason"].value_counts().to_dict()}
    agree = int((mapped["y"].astype(int) == mapped["y"].astype(int)).sum())  # placeholder
    expected = pd.to_numeric(v.loc[mapped.index, "y"], errors="coerce")
    got = pd.to_numeric(mapped["y"], errors="coerce")
    mism = mapped[got.astype(int) != expected.astype(int)]
    return {
        "available": True,
        "rows_input": int(len(v)),
        "mapped": int(len(mapped)),
        "agree": int(len(mapped) - len(mism)),
        "mismatches": int(len(mism)),
        "unmapped_reasons": sv[sv["y"].isna()]["exclude_reason"].value_counts().to_dict(),
        "mismatch_examples": mism[["ticker", "sport", "market", "player", "line", "stat_value", "y"]].head(10).to_dict("records"),
    }


def main():
    cohort, n_files = build_cohort()
    settled = settle_frame(cohort, "sport", "game_id", "market", "player", "line")
    settled["settled_yes"] = settled["y"]
    cols_order = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                  "threshold", "line", "ask", "bid", "model_p", "cal_p", "model_source",
                  "model_version", "event_ticker", "kalshi_title", "yes_sub_title",
                  "snapshot_ts_utc", "minutes_to_tip", "in_tracker", "stat_value",
                  "settled_yes", "y", "exclude_reason"]
    out = settled[cols_order].copy()
    out.to_csv(ROUND / "legs_dec29_qtl_nba_nhl_yes.csv", index=False)

    val = validate_on_round550()
    val592 = validate_on_round550(R592_LEGS)
    matched = settled[settled["y"].notna()].copy()
    matched["y"] = matched["y"].astype(int)
    meta = {
        "sample_id": SAMPLE_ID,
        "date_pt": DATE,
        "snapshot_files_scanned": int(n_files),
        "candidate_unscored_yes_tickers": int(len(cohort)),
        "candidate_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in cohort.groupby(["sport", "market"]).size().items()},
        "candidate_games": int(cohort["game_id"].nunique()),
        "candidate_in_tracker": int(cohort["in_tracker"].sum()),
        "candidate_not_tracker": int((~cohort["in_tracker"]).sum()),
        "settled_binary_legs": int(len(matched)),
        "settled_tickers": int(matched["ticker"].nunique()),
        "settled_games": int(matched["game_id"].nunique()),
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in matched.groupby(["sport", "market"]).size().items()},
        "settled_by_sport": {k: int(v) for k, v in matched["sport"].value_counts().items()},
        "exclusion_reasons": settled[settled["y"].isna()]["exclude_reason"].value_counts().to_dict(),
        "y_ones": int(matched["y"].sum()),
        "y_mean": round(float(matched["y"].mean()), 6) if len(matched) else None,
        "ask_min": float(matched["ask"].min()) if len(matched) else None,
        "ask_max": float(matched["ask"].max()) if len(matched) else None,
        "model_p_min": float(matched["model_p"].min()) if len(matched) else None,
        "model_p_max": float(matched["model_p"].max()) if len(matched) else None,
        "band_080_099": int(((matched["model_p"] >= 0.80) & (matched["model_p"] <= 0.99)).sum()),
        "settlement_validation_round550": val,
        "settlement_validation_round592": val592,
        "grading_files": sorted({f"espn_{str(r['sport']).lower()}_{r['game_id']}.json" for _, r in matched.iterrows()}),
    }
    with open(ROUND / "extract_604_meta.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True)
    print(json.dumps(meta, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
