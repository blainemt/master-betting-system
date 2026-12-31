#!/usr/bin/env python3
"""Round 611: settle the fresh never-scored 2026-12-27 PT late-graded leftover
real-Kalshi slice (147 tickers round 577 excluded for missing box scores/scores:
101 NHL player points + 46 NFL JAX@DAL game lines) with the frozen round 577
mappers, validate the mappers on already-settled prior cohorts, cross-check
against contract results, and write the compact cohort CSV + meta JSON.

Read-only on prior round CSVs, data/raw/grading/espn_nhl_*.json,
data/raw/nfl_games.csv, forward_tracker/log.jsonl, forward_tracker/results.jsonl
and chalk_capture/data/settled.jsonl. Writes only under round_611.
Light local extraction (no model fit, no bootstrap) per CoS-108.
"""
from __future__ import annotations

import collections
import csv
import importlib.util
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
R577_CSV = ROOT / "research/model_continuous/round_577/legs_dec27_qtl_residual.csv"
R610_CSV = ROOT / "research/model_continuous/round_610/legs_dec29_qtl_late_games_yes.csv"
R593_CSV = ROOT / "research/model_continuous/round_593/legs_dec28_qtl_nfl_yes.csv"
R577_SCRIPT = ROOT / "research/model_continuous/round_577/extract_577.py"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
TAG = "26DEC27"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E577 = _load_module("extract_577_frozen", R577_SCRIPT)


def load_contract_results():
    ft = {}
    with open(FT_RESULTS) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
                ft[str(o["ticker"])] = o
            except Exception:
                pass
    ch = {}
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
                ch[str(o["ticker"])] = o
            except Exception:
                pass
    return ft, ch


def tracker_tickers():
    tr = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                tr.add(str(json.loads(line).get("ticker")))
            except Exception:
                pass
    return tr


def binary_from_result(o):
    if not o:
        return None, "absent"
    r = str(o.get("result", "")).lower()
    if r in ("yes", "no"):
        return (1 if r == "yes" else 0), r
    return None, r or "unknown"


def settle_nhl_row(rec, cache):
    gid = str(rec["game_id"])
    if gid not in cache:
        cache[gid] = E577.load_espn_grading_box(gid, "nhl")
    lookup, src = cache[gid]
    if lookup is None:
        return None, None, f"no_final_boxscore:{src}"
    hits = E577.match_player(lookup, str(rec.get("team")), str(rec.get("player")))
    if not hits:
        return None, None, "player_absent_from_boxscore_nonbinary_DNP_scalar"
    h = hits[0]
    if len(hits) > 1 or h["dnp"] or not h["stats"]:
        return None, None, "ambiguous_or_dnp_flag_or_empty_stats"
    sv = E577.stat_value(h["labels"], h["stats"], str(rec["market"]).lower())
    if sv is None:
        return None, None, "stat_not_found"
    try:
        line_val = float(rec["line"])
    except Exception:
        return None, None, "missing_line"
    return (1 if sv > line_val else 0), sv, ""


def main():
    raw = pd.read_csv(R577_CSV)
    cand = raw[raw["exclude_reason"].isin(["no_final_boxscore:no_grading_file", "missing_score"])].copy()
    cand["ticker"] = cand["ticker"].astype(str)
    tr = tracker_tickers()
    ft, ch = load_contract_results()
    nfl_rows = E577.load_nfl_games()
    nhl_cache = {}

    out_cols = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                "line", "ask", "bid", "model_p", "cal_p", "model_source", "in_tracker",
                "matched", "stat_value", "settled_yes", "y", "exclude_reason",
                "ft_result", "ft_bin", "ch_result", "ch_bin", "final_exclude_reason"]
    rows = []
    excl = collections.Counter()
    settled_counts = collections.Counter()
    for r in cand.to_dict(orient="records"):
        rec = {
            "ticker": str(r["ticker"]), "side": "yes", "sport": str(r["sport"]).lower(),
            "market": str(r["market"]).lower(),
            "player": r["player"] if pd.notna(r.get("player")) else "",
            "team": r["team"] if pd.notna(r.get("team")) else "",
            "game_id": str(r["game_id"]), "date": str(r["date"])[:10],
            "line": "" if pd.isna(r.get("line")) else float(r["line"]),
            "ask": float(r["ask"]), "bid": "" if pd.isna(r.get("bid")) else float(r["bid"]),
            "model_p": float(r["model_p"]), "cal_p": float(r["cal_p"]),
            "model_source": r.get("model_source") if pd.notna(r.get("model_source")) else "",
            "in_tracker": str(r["ticker"]) in tr,
            "matched": 0, "stat_value": "", "settled_yes": "", "y": "", "exclude_reason": "",
        }
        if rec["sport"] == "nhl" and rec["market"] == "player_points":
            y, sv, reason = settle_nhl_row(rec, nhl_cache)
            if y is not None:
                rec["matched"] = 1; rec["stat_value"] = sv; rec["settled_yes"] = y; rec["y"] = y
                settled_counts["nhl|player_points"] += 1
            else:
                rec["exclude_reason"] = reason; excl[reason] += 1
        elif rec["sport"] == "nfl" and rec["market"] in ("moneyline", "spread", "total"):
            matched, sv, sy, reason = E577.settle_nfl(rec, nfl_rows)
            if matched:
                rec["matched"] = 1; rec["stat_value"] = sv; rec["settled_yes"] = sy; rec["y"] = 1 if sy == 1 else 0
                settled_counts[f"nfl|{rec['market']}"] += 1
            else:
                rec["exclude_reason"] = reason; excl[reason] += 1
        else:
            rec["exclude_reason"] = "unhandled_sport_market"; excl["unhandled_sport_market"] += 1

        # contract cross-check
        ftr = ft.get(rec["ticker"]); chr_ = ch.get(rec["ticker"])
        ft_bin, ft_res = binary_from_result(ftr)
        ch_bin, ch_res = binary_from_result(chr_)
        rec["ft_result"] = ft_res; rec["ft_bin"] = "" if ft_bin is None else ft_bin
        rec["ch_result"] = ch_res; rec["ch_bin"] = "" if ch_bin is None else ch_bin
        conflicts = []
        if rec["matched"] == 1:
            if ft_bin is not None and ft_bin != rec["y"]:
                conflicts.append("ft")
            if ch_bin is not None and ch_bin != rec["y"]:
                conflicts.append("ch")
        rec["final_exclude_reason"] = rec["exclude_reason"] or ("contract_conflict:" + ",".join(conflicts) if conflicts else "")
        rows.append(rec)

    with open(ROUND / "legs_dec27_qtl_late_games_yes.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=out_cols)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    matched = [r for r in rows if r["matched"] == 1 and not r["final_exclude_reason"]]
    conflicts = [r for r in rows if r["matched"] == 1 and (r["ft_bin"] != "" and r["ft_bin"] != r["y"] or r["ch_bin"] != "" and r["ch_bin"] != r["y"])]
    cross = collections.Counter()
    for r in rows:
        if r["matched"] == 1:
            if r["ft_bin"] != "":
                cross["ft"] += 1
            if r["ch_bin"] != "":
                cross["ch"] += 1

    # Validation: re-settle already-settled prior cohorts with the same frozen mappers.
    val = {}
    # NHL vs r577 settled NHL
    d577 = pd.read_csv(R577_CSV)
    v577 = d577[(d577["sport"].astype(str).str.lower() == "nhl") & (d577["y"].notna())]
    m = mis = 0; mism_rows = []
    for r in v577.to_dict(orient="records"):
        y, sv, reason = settle_nhl_row(r, nhl_cache)
        if y is None:
            continue
        if int(y) == int(float(r["y"])):
            m += 1
        else:
            mis += 1; mism_rows.append(str(r["ticker"]))
    val["nhl_r577_settled"] = {"matched": m, "mismatches": mis, "mismatch_rows": mism_rows[:10]}
    # NHL vs r610 settled NHL
    d610 = pd.read_csv(R610_CSV)
    v610 = d610[(d610["sport"].astype(str).str.lower() == "nhl") & (d610["y"].notna())]
    m2 = mis2 = 0; mism_rows2 = []
    for r in v610.to_dict(orient="records"):
        y, sv, reason = settle_nhl_row(r, nhl_cache)
        if y is None:
            continue
        if int(y) == int(float(r["y"])):
            m2 += 1
        else:
            mis2 += 1; mism_rows2.append(str(r["ticker"]))
    val["nhl_r610_settled"] = {"matched": m2, "mismatches": mis2, "mismatch_rows": mism_rows2[:10]}
    # NFL vs r577 settled NFL
    v577n = d577[(d577["sport"].astype(str).str.lower() == "nfl") & (d577["matched"] == 1) & (d577["y"].notna())]
    m3 = mis3 = 0; mism_rows3 = []
    for r in v577n.to_dict(orient="records"):
        ok, sv, sy, reason = E577.settle_nfl(r, nfl_rows)
        if ok and int(sy) == int(float(r["y"])):
            m3 += 1
        else:
            mis3 += 1; mism_rows3.append(str(r["ticker"]))
    val["nfl_r577_settled"] = {"matched": m3, "mismatches": mis3, "mismatch_rows": mism_rows3[:10]}
    # NFL vs r593 settled NFL
    d593 = pd.read_csv(R593_CSV)
    v593 = d593[(d593["sport"].astype(str).str.lower() == "nfl") & (d593["y"].notna())]
    m4 = mis4 = 0; mism_rows4 = []
    for r in v593.to_dict(orient="records"):
        ok, sv, sy, reason = E577.settle_nfl(r, nfl_rows)
        if ok and int(sy) == int(float(r["y"])):
            m4 += 1
        else:
            mis4 += 1; mism_rows4.append(str(r["ticker"]))
    val["nfl_r593_settled"] = {"matched": m4, "mismatches": mis4, "mismatch_rows": mism_rows4[:10]}

    meta = {
        "date_pt": "2026-12-27",
        "sample_id": "shadow_fixes_post_dec27_qtl_residual_late_games_yes_2026",
        "candidate_tickers": int(len(cand)),
        "settled_binary_legs": int(len(matched)),
        "excluded_legs": int(len(cand) - len(matched)),
        "excluded_reasons": dict(excl),
        "settled_by_sport_market": dict(settled_counts),
        "games": sorted(set(r["game_id"] for r in matched)),
        "games_by_sport": {sp: len(set(r["game_id"] for r in matched if r["sport"] == sp)) for sp in sorted(set(r["sport"] for r in matched))},
        "dates": sorted(set(r["date"] for r in matched)),
        "side_counts": dict(collections.Counter(r["side"] for r in matched)),
        "y_ones": int(sum(int(r["y"]) for r in matched)),
        "y_mean": round(sum(int(r["y"]) for r in matched) / max(len(matched), 1), 6),
        "ask_min": round(min(r["ask"] for r in rows), 4), "ask_max": round(max(r["ask"] for r in rows), 4),
        "model_p_min": round(min(r["model_p"] for r in rows), 4), "model_p_max": round(max(r["model_p"] for r in rows), 4),
        "band_080_099": int(sum(1 for r in matched if 0.80 <= r["model_p"] <= 0.99)),
        "in_tracker": int(sum(1 for r in matched if r["in_tracker"])),
        "not_tracker": int(sum(1 for r in matched if not r["in_tracker"])),
        "contract_cross_check": {
            "rows_with_ft": cross.get("ft", 0), "rows_with_ch": cross.get("ch", 0),
            "conflicts": len(conflicts),
            "conflict_tickers": [r["ticker"] for r in conflicts][:10],
            "agreement": (cross.get("ft", 0) + cross.get("ch", 0) - sum(1 for r in conflicts if r["ft_bin"] != "" and r["ft_bin"] != r["y"]) - sum(1 for r in conflicts if r["ch_bin"] != "" and r["ch_bin"] != r["y"])),
        },
        "mapper_validation": val,
        "note": "frozen round 577 mappers on the 147 late-graded Dec 27 leftovers; contract cross-checks against forward_tracker/results.jsonl and chalk_capture/data/settled.jsonl",
    }
    (ROUND / "extract_611_meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
