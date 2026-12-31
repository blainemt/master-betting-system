#!/usr/bin/env python3
"""Round 607 extraction + settlement mapper.

Cohort: fresh never-scored settled 2026-12-29 PT real-Kalshi canonical-YES legs
that round 603 / round 604 excluded for missing grading data at their extraction
time and that are now gradable:
  - 186 NBA player-prop tickers (game 401910219 HOU@LAL; r604 candidate rows
    with y NaN, grading file espn_nba_401910219.json now exists & completed)
  - 75 NCAAB game-line tickers (games 401926140 SDSUUCLA 43 + 401911344
    AFAUTAH 32; r603 candidate rows with y NaN, scoreboard_20261229.json now
    completed for those games)
Settles via the frozen round 604 (NBA boxscore) and round 603 (NCAAB scoreboard)
mappers unchanged. Cross-checks every settled row against
forward_tracker/results.jsonl and chalk_capture/data/settled.jsonl contract
results.

Read-only on snapshots, grading JSONs, scoreboards, prior-round files. Writes
only this round folder. Light local join (no fit/bootstrap; scoring off-box).
"""
from __future__ import annotations

import json
import importlib.util
import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
R603_CSV = ROOT / "research/model_continuous/round_603/legs_dec29_qtl_ncaab_yes.csv"
R604_CSV = ROOT / "research/model_continuous/round_604/legs_dec29_qtl_nba_nhl_yes.csv"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
GRADING = ROOT / "data/raw/grading"
NBA_GID = "401910219"
NCAAB_GIDS = {"401926140", "401911344"}
DATE = "2026-12-29"
TAG = "26DEC29"
SAMPLE_ID = "shadow_fixes_post_dec29_qtl_residual_games_yes_2026"


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


E604 = _load_module("extract_604_frozen", ROOT / "research/model_continuous/round_604/extract_604.py")
E603 = _load_module("extract_603_frozen", ROOT / "research/model_continuous/round_603/extract_603.py")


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


def settle_nba_rows(df: pd.DataFrame) -> pd.DataFrame:
    rosters, status = E604.build_rosters("nba", GRADING / f"espn_nba_{NBA_GID}.json")
    if rosters is None:
        raise SystemExit(f"NBA grading unavailable: {status}")
    ys, svs, reasons = [], [], []
    for _, r in df.iterrows():
        line = r["line"]
        line_v = None if pd.isna(line) else float(line)
        y, sv, reason = E604.settle_one("nba", str(r["market"]), r["player"], line_v, rosters)
        ys.append(y)
        svs.append(sv)
        reasons.append(reason)
    out = df.copy()
    out["y"] = ys
    out["stat_value"] = svs
    out["exclude_reason"] = reasons
    return out


def settle_ncaab_rows(df: pd.DataFrame) -> Tuple[pd.DataFrame, List[Dict[str, Any]]]:
    sb = E603.load_scoreboard("20261229")
    alias_log: List[Dict[str, Any]] = []
    ys, svs, reasons, matched = [], [], [], []
    for _, r in df.iterrows():
        rec = {
            "ticker": r["ticker"],
            "market": r["market"],
            "line": r.get("line"),
            "title": r.get("title", ""),
            "game_id": r["game_id"],
        }
        m, sv, sy, reason = E603.settle_ncaab(rec, sb, alias_log)
        matched.append(m)
        if m == 1:
            ys.append(int(sy))
            svs.append(sv)
            reasons.append("")
        else:
            ys.append(None)
            svs.append(None)
            reasons.append(reason)
    out = df.copy()
    out["matched"] = matched
    out["y"] = ys
    out["stat_value"] = svs
    out["exclude_reason"] = reasons
    return out, alias_log


def validate_nba_mapper() -> Dict[str, Any]:
    d = pd.read_csv(R604_CSV)
    v = d[d["y"].notna()].copy()
    v["y"] = pd.to_numeric(v["y"], errors="coerce")
    v["line"] = pd.to_numeric(v["line"], errors="coerce")
    cache: Dict[Tuple[str, str], Tuple[Optional[Dict[str, Any]], str]] = {}
    ys: List[Optional[int]] = []
    reasons: List[str] = []
    for _, r in v.iterrows():
        sp = str(r["sport"]).lower()
        gid = str(r["game_id"])
        key = (sp, gid)
        if key not in cache:
            cache[key] = E604.build_rosters(sp, GRADING / f"espn_{sp}_{gid}.json")
        rosters, status = cache[key]
        if rosters is None:
            ys.append(None)
            reasons.append(status)
            continue
        line_v = None if pd.isna(r["line"]) else float(r["line"])
        y, sv, reason = E604.settle_one(sp, str(r["market"]).lower(), r["player"], line_v, rosters)
        ys.append(y)
        reasons.append(reason)
    v["new_y"] = ys
    v["new_reason"] = reasons
    mapped = v[v["new_y"].notna()].copy()
    mism_n = int(sum(int(float(r["y"])) != int(float(r["new_y"])) for _, r in mapped.iterrows()))
    return {
        "available": True,
        "rows_input": int(len(v)),
        "mapped": int(len(mapped)),
        "agree": int(len(mapped) - mism_n),
        "mismatches": int(mism_n),
        "unmapped_reasons": v[v["new_y"].isna()]["new_reason"].value_counts().to_dict(),
        "unmapped_rows": int(v["new_y"].isna().sum()),
    }


def validate_ncaab_mapper() -> Dict[str, Any]:
    d = pd.read_csv(R603_CSV)
    v = d[d["matched"] == 1].copy()
    v["y"] = pd.to_numeric(v["y"], errors="coerce")
    v = v[v["y"].notna()].copy()
    sv, alias_log = settle_ncaab_rows(v)
    mapped = sv[sv["y"].notna()].copy()
    mism_n = 0
    for i in mapped.index:
        exp = int(float(v.loc[i, "y"]))
        got = int(float(sv.loc[i, "y"]))
        if exp != got:
            mism_n += 1
    return {
        "available": True,
        "rows_input": int(len(v)),
        "mapped": int(len(mapped)),
        "agree": int(len(mapped) - mism_n),
        "mismatches": int(mism_n),
        "unmapped_reasons": sv[sv["y"].isna()]["exclude_reason"].value_counts().to_dict(),
        "unmapped_rows": int(sv["y"].isna().sum()),
    }


def main():
    ft, ch = load_contract_results()

    # tracker membership
    trk = set()
    with open(FT_LOG) as fh:
        for line in fh:
            if TAG not in line:
                continue
            try:
                o = json.loads(line)
            except Exception:
                continue
            if o.get("ticker"):
                trk.add(str(o["ticker"]))

    # ---- NBA candidates from round 604 ----
    d604 = pd.read_csv(R604_CSV)
    nba = d604[(d604["game_id"].astype(str) == NBA_GID) & (d604["y"].isna())].copy()
    nba["sport"] = "NBA"
    nba["date"] = DATE
    nba["title"] = ""
    nba["in_tracker"] = nba["ticker"].astype(str).isin(trk)
    nba = settle_nba_rows(nba)

    # ---- NCAAB candidates from round 603 ----
    d603 = pd.read_csv(R603_CSV)
    nca = d603[(d603["game_id"].astype(str).isin(NCAAB_GIDS)) & (d603["y"].isna())].copy()
    nca["sport"] = "NCAAB"
    nca["date"] = DATE
    nca["in_tracker"] = nca["ticker"].astype(str).isin(trk)
    nca, alias_log = settle_ncaab_rows(nca)

    # common columns
    keep = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
            "line", "ask", "bid", "model_p", "model_source", "title", "in_tracker",
            "stat_value", "y", "exclude_reason"]
    for df in (nba, nca):
        if "player" not in df.columns:
            df["player"] = ""
        if "team" not in df.columns:
            df["team"] = ""
    # NCAAB may have title; NBA title blank; ensure all keep cols exist
    nba["title"] = ""
    out = pd.concat([nba[keep], nca[keep]], ignore_index=True)
    out["ticker"] = out["ticker"].astype(str)
    out["game_id"] = out["game_id"].astype(str)
    out["date"] = DATE
    out["side"] = out["side"].astype(str).str.lower()
    out["sport"] = out["sport"].astype(str)
    out["market"] = out["market"].astype(str).str.lower()
    out["player"] = out["player"].fillna("").astype(str)
    out["team"] = out["team"].fillna("").astype(str)
    out["title"] = out["title"].fillna("").astype(str)
    out["cal_p"] = out["model_p"]
    out["source_file"] = ["round_603" if s == "NCAAB" else "round_604" for s in out["sport"]]

    # contract-result cross-check (independent)
    cross = []
    for i, r in out.iterrows():
        t = r["ticker"]
        ft_bin, ft_res = binary_from_result(ft.get(t))
        ch_bin, ch_res = binary_from_result(ch.get(t))
        cross.append({
            "ft_result": ft_res, "ft_bin": ft_bin,
            "ch_result": ch_res, "ch_bin": ch_bin,
        })
    cr = pd.DataFrame(cross)
    out = pd.concat([out, cr], axis=1)

    # Exclude non-binary: mapper exclusion OR contract scalar/void conflict
    # (frozen rule: any scalar/void contract result is excluded; mismatch between
    # mapper y and a binary contract result stops scoring -> tracked separately)
    conflicts = []
    final_y, final_reason = [], []
    for i, r in out.iterrows():
        y = r["y"]
        if pd.isna(y):
            final_y.append(None)
            final_reason.append(str(r["exclude_reason"]))
            continue
        y_int = int(float(y))
        # contract cross-check: if either source is binary, must agree
        bins = [b for b in (r["ft_bin"], r["ch_bin"]) if pd.notna(b)]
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
    out["y_final"] = final_y
    out["final_exclude_reason"] = final_reason
    out["y"] = final_y
    out = out.drop(columns=["y"])
    out["y"] = final_y

    # write legs CSV
    cols_order = ["ticker", "side", "sport", "market", "player", "team", "game_id", "date",
                  "line", "ask", "bid", "model_p", "cal_p", "model_source", "title",
                  "in_tracker", "stat_value", "settled_yes", "y", "exclude_reason",
                  "final_exclude_reason", "ft_result", "ft_bin", "ch_result", "ch_bin", "source_file"]
    out = out[cols_order]
    out.to_csv(ROUND / "legs_dec29_qtl_residual_games_yes.csv", index=False)

    settled = out[out["y"].notna()].copy()
    settled["y"] = settled["y"].astype(int)
    meta = {
        "sample_id": SAMPLE_ID,
        "date_pt": DATE,
        "candidate_tickers": int(len(out)),
        "candidate_nba": int((out["sport"] == "NBA").sum()),
        "candidate_ncaab": int((out["sport"] == "NCAAB").sum()),
        "candidate_by_sport_market": {f"{k[0]}|{k[1]}": int(v) for k, v in out.groupby(["sport", "market"]).size().items()},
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
        "settlement_validation_nba_mapper_r604_settled": validate_nba_mapper(),
        "settlement_validation_ncaab_mapper_r603_settled": validate_ncaab_mapper(),
        "grading_file": "data/raw/grading/espn_nba_401910219.json",
        "scoreboard_file": "data/cbb/scoreboard_20261229.json",
        "alias_resolutions": alias_log,
    }
    with open(ROUND / "extract_607_meta.json", "w") as fh:
        json.dump(meta, fh, indent=2, sort_keys=True, default=str)
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
