#!/usr/bin/env python3
"""Round 610 extraction + settlement.

Cohort: fresh never-scored settled 2026-12-29 PT real-Kalshi canonical-YES legs
that round 604 excluded for missing grading data at its extraction time and
that are now gradable (7 late-graded games):
  - 655 NBA player-prop tickers (games 401910214, 401910215, 401910216)
  - 214 NHL player-points tickers (games 401893024, 401893025, 401893026, 401893027)
Candidates come from the closed round 604 candidate CSV
(round_604/legs_dec29_qtl_nba_nhl_yes.csv rows with y NaN and those game_ids).
Settles via the frozen round 604 mapper unchanged. Cross-checks every settled
row against forward_tracker/results.jsonl and
chalk_capture/data/settled.jsonl contract results, and validates the mapper on
the already-settled r604 (1,322) and r607 (248) cohorts.

Read-only on grading JSONs, prior-round files, contract files. Writes only this
round folder. Light local join (no fit/bootstrap; scoring runs off-box).
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
R604_CSV = ROOT / "research/model_continuous/round_604/legs_dec29_qtl_nba_nhl_yes.csv"
R607_CSV = ROOT / "research/model_continuous/round_607/legs_dec29_qtl_residual_games_yes.csv"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
GRADING = ROOT / "data/raw/grading"
GIDS = {"401910214", "401910215", "401910216",
        "401893024", "401893025", "401893026", "401893027"}
DATE = "2026-12-29"
TAG = "26DEC29"
SAMPLE_ID = "shadow_fixes_post_dec29_qtl_late_games_yes_2026"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E604 = _load_module("extract_604_frozen", ROOT / "research/model_continuous/round_604/extract_604.py")


def load_contract_results() -> Tuple[Dict[str, Dict[str, Any]], Dict[str, Dict[str, Any]]]:
    ft = {}
    with open(FT_RESULTS) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if TAG in str(o.get("ticker", "")):
                ft[str(o["ticker"])] = o
    ch = {}
    with open(CHALK_SETTLED) as fh:
        for line in fh:
            try:
                o = json.loads(line)
            except Exception:
                continue
            if TAG in str(o.get("ticker", "")):
                ch[str(o["ticker"])] = o
    return ft, ch


def binary_from_result(o: Optional[Dict[str, Any]]) -> Tuple[Optional[int], str]:
    if not o:
        return None, "absent"
    r = str(o.get("result", "")).lower()
    if r in ("yes", "no"):
        return (1 if r == "yes" else 0), r
    return None, r or "unknown"


def settle_rows(df: pd.DataFrame) -> pd.DataFrame:
    cache: Dict[Tuple[str, str], Tuple[Optional[Dict[str, Any]], str]] = {}
    ys, svs, reasons = [], [], []
    for _, r in df.iterrows():
        sp = str(r["sport"]).lower()
        gid = str(r["game_id"])
        key = (sp, gid)
        if key not in cache:
            cache[key] = E604.build_rosters(sp, GRADING / f"espn_{sp}_{gid}.json")
        rosters, status = cache[key]
        if rosters is None:
            ys.append(None); svs.append(None); reasons.append(status); continue
        line = r["line"]
        line_v = None if pd.isna(line) else float(line)
        y, sv, reason = E604.settle_one(sp, str(r["market"]).lower(), r["player"], line_v, rosters)
        ys.append(y); svs.append(sv); reasons.append(reason)
    out = df.copy()
    out["y"] = ys
    out["stat_value"] = svs
    out["exclude_reason"] = reasons
    return out


def validate_mapper(csv_path: Path) -> Dict[str, Any]:
    d = pd.read_csv(csv_path)
    v = d[d["y"].notna()].copy()
    v["sport"] = v["sport"].astype(str).str.upper()
    v["market"] = v["market"].astype(str).str.lower()
    v["game_id"] = v["game_id"].astype(str)
    v["line"] = pd.to_numeric(v["line"], errors="coerce")
    sv = settle_rows(v)
    mapped = sv[sv["y"].notna()].copy()
    mism = 0
    for i in mapped.index:
        if int(float(v.loc[i, "y"])) != int(float(sv.loc[i, "y"])):
            mism += 1
    return {
        "available": True,
        "rows_input": int(len(v)),
        "mapped": int(len(mapped)),
        "agree": int(len(mapped) - mism),
        "mismatches": int(mism),
        "unmapped_reasons": sv[sv["y"].isna()]["exclude_reason"].value_counts().to_dict(),
        "unmapped_rows": int(sv["y"].isna().sum()),
    }


def main():
    fb = R604_CSV
    d604 = pd.read_csv(fb)
    cand = d604[(d604["game_id"].astype(str).isin(GIDS)) & (d604["y"].isna())].copy()
    cand = cand.reset_index(drop=True)
    cand["sport"] = cand["sport"].astype(str).str.upper()
    cand["market"] = cand["market"].astype(str).str.lower()
    cand["game_id"] = cand["game_id"].astype(str)
    cand["date"] = DATE
    cand["cal_p"] = cand["model_p"]
    cand["in_tracker"] = cand["ticker"].astype(str).isin(_load_tracker())

    out = settle_rows(cand)

    ft, ch = load_contract_results()
    cross = []
    for _, r in out.iterrows():
        t = r["ticker"]
        ft_bin, ft_res = binary_from_result(ft.get(t))
        ch_bin, ch_res = binary_from_result(ch.get(t))
        cross.append({"ft_result": ft_res, "ft_bin": ft_bin, "ch_result": ch_res, "ch_bin": ch_bin})
    out = pd.concat([out, pd.DataFrame(cross)], axis=1)

    conflicts = []
    final_y, final_reason = [], []
    for _, r in out.iterrows():
        y = r["y"]
        if pd.isna(y):
            final_y.append(None)
            final_reason.append(str(r["exclude_reason"]))
            continue
        y_int = int(float(y))
        conflict = False
        for k in ("ft", "ch"):
            b = r[k + "_bin"]
            if pd.notna(b) and int(b) != y_int:
                conflict = True
        if conflict:
            conflicts.append({"ticker": r["ticker"], "y": y_int,
                              "ft": r["ft_result"], "ch": r["ch_result"]})
        if r["ft_result"] in ("scalar", "void") or r["ch_result"] in ("scalar", "void"):
            final_y.append(None)
            final_reason.append("contract_scalar_or_void")
            continue
        final_y.append(y_int)
        final_reason.append("")

    out["settled_yes"] = final_y
    out["y"] = final_y
    out["final_exclude_reason"] = final_reason

    cols_order = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                  "line", "ask", "bid", "model_p", "cal_p", "model_source", "kalshi_title",
                  "yes_sub_title", "snapshot_ts_utc", "minutes_to_tip", "in_tracker",
                  "stat_value", "settled_yes", "y", "exclude_reason",
                  "final_exclude_reason", "ft_result", "ft_bin", "ch_result", "ch_bin"]
    out = out[cols_order]
    out.to_csv(ROUND / "legs_dec29_qtl_late_games_yes.csv", index=False)

    settled = out[out["y"].notna()].copy()
    settled["y"] = settled["y"].astype(int)
    meta = {
        "sample_id": SAMPLE_ID,
        "date_pt": DATE,
        "candidate_source": "research/model_continuous/round_604/legs_dec29_qtl_nba_nhl_yes.csv",
        "candidate_tickers": int(len(out)),
        "candidate_nba": int((out["sport"] == "NBA").sum()),
        "candidate_nhl": int((out["sport"] == "NHL").sum()),
        "candidate_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in out.groupby(["sport", "market"]).size().items()},
        "candidate_by_game": {f"{k[0]}|{k[1]}": int(v) for k, v in out.groupby(["sport", "game_id"]).size().items()},
        "candidate_in_tracker": int(out["in_tracker"].sum()),
        "candidate_not_tracker": int((~out["in_tracker"]).sum()),
        "settled_binary_legs": int(len(settled)),
        "settled_tickers": int(settled["ticker"].nunique()),
        "settled_games": int(settled["game_id"].nunique()),
        "settled_games_by_sport": {sp: int(sub["game_id"].nunique()) for sp, sub in settled.groupby("sport")},
        "settled_by_sport": {str(k): int(v) for k, v in settled["sport"].value_counts().items()},
        "settled_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in settled.groupby(["sport", "market"]).size().items()},
        "settled_by_source": {str(k): int(v) for k, v in settled["model_source"].value_counts().items()},
        "side_counts": {str(k): int(v) for k, v in settled["side"].value_counts().items()},
        "in_tracker_settled": int(settled["in_tracker"].sum()),
        "not_tracker_settled": int((~settled["in_tracker"]).sum()),
        "exclusion_reasons": out[out["y"].isna()]["final_exclude_reason"].value_counts().to_dict(),
        "mapper_exclusion_reasons": out[out["settled_yes"].isna()]["exclude_reason"].value_counts().to_dict(),
        "cross_check_conflicts": conflicts,
        "cross_check_binary_agreement": int(sum(
            1 for _, r in out.iterrows() if pd.notna(r["y"]) and
            all(int(r[k + "_bin"]) == int(r["y"]) for k in ("ft", "ch") if pd.notna(r[k + "_bin"]))
        )),
        "contract_scalar_or_void_excluded": int((out["final_exclude_reason"] == "contract_scalar_or_void").sum()),
        "y_ones": int(settled["y"].sum()),
        "y_mean": round(float(settled["y"].mean()), 6) if len(settled) else None,
        "ask_min": float(settled["ask"].min()) if len(settled) else None,
        "ask_max": float(settled["ask"].max()) if len(settled) else None,
        "model_p_min": float(settled["model_p"].min()) if len(settled) else None,
        "model_p_max": float(settled["model_p"].max()) if len(settled) else None,
        "band_080_099": int(((settled["model_p"] >= 0.80) & (settled["model_p"] <= 0.99)).sum()),
        "settlement_validation_mapper_r604_settled": validate_mapper(R604_CSV),
        "settlement_validation_mapper_r607_settled": validate_mapper(R607_CSV),
        "grading_files": sorted({f"espn_{str(r['sport']).lower()}_{r['game_id']}.json" for _, r in settled.iterrows()}),
    }
    (ROUND / "extract_610_meta.json").write_text(json.dumps(meta, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


def _load_tracker() -> set:
    s = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("ticker"):
                s.add(str(o["ticker"]))
    return s


if __name__ == "__main__":
    main()
