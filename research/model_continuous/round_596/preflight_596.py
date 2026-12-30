#!/usr/bin/env python3
"""Round 596 outcome-free preflight.

Fresh never-scored settled 2026-12-28 PT NCAAB slice assembled from two
sources that no prior model_continuous round scored:

  A. Round 589 QTL NCAAB candidate legs that were excluded with
     `no_completed_scoreboard_event` (y null in
     research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv);
     their 3 games are now STATUS_FINAL in data/cbb/scoreboard_20261228.json.
  B. Forward-tracker `26DEC28` residual tickers: tickers in
     research/forward_tracker/results.jsonl for 26DEC28 that are not in any
     prior model_continuous scored leg/event CSV; pre-tip legs from
     research/forward_tracker/log.jsonl (last row per ticker,side).

Union rule (same as round 593): exclude tickers in prior model_continuous
scored leg/event CSVs, forward_tracker results, and
research/strategy_lab/chalk_capture/data/settled.jsonl.

Reads only metadata / statuses. Does NOT compute y, hit, Brier, log loss or
ROI. Writes preflight_596.json.
"""
from __future__ import annotations

import collections
import glob
import json
from pathlib import Path

import pandas as pd

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
LOG_DIR = ROOT / "research/model_continuous/quote_time_log/log"
FT_LOG = ROOT / "research/forward_tracker/log.jsonl"
FT_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
CHALK_SETTLED = ROOT / "research/strategy_lab/chalk_capture/data/settled.jsonl"
R589_LEGS = ROOT / "research/model_continuous/round_589/legs_dec28_qtl_ncaab_residual.csv"
SCOREBOARD = ROOT / "data/cbb/scoreboard_20261228.json"
DATE = "2026-12-28"
TAG = "-26DEC28"


def scored_union():
    """Tickers in prior model_continuous scored legs/events (y not null)."""
    union = set()
    nonnull_union = set()
    n_files = 0
    per_file = {}
    for p in sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/legs*.csv"))) + \
            sorted(glob.glob(str(ROOT / "research/model_continuous/round_*/events*.csv"))):
        if "/round_596/" in p:
            continue
        try:
            dd = pd.read_csv(p)
        except Exception:
            continue
        n_files += 1
        s = set()
        for c in ("ticker", "ticker_ml", "ticker_sp"):
            if c in dd.columns:
                s |= set(dd[c].dropna().astype(str))
        union |= s
        if "y" in dd.columns and "ticker" in dd.columns:
            nonnull_union |= set(dd.loc[dd["y"].notna(), "ticker"].dropna().astype(str))
        else:
            nonnull_union |= s
        if s:
            per_file[p.split("/round_")[-1]] = len(s)
    return union, nonnull_union, n_files, per_file


def load_chalk_dec28():
    s = {}
    for line in open(CHALK_SETTLED):
        try:
            d = json.loads(line)
        except Exception:
            continue
        t = str(d.get("ticker", ""))
        if TAG in t:
            s[t] = d
    return s


def load_ft_results_dec28():
    s = {}
    for line in open(FT_RESULTS):
        if TAG not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        s[str(d["ticker"])] = d
    return s


def load_ft_log_dec28():
    rows = []
    for line in open(FT_LOG):
        if TAG not in line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        rows.append(d)
    return pd.DataFrame(rows)


def completed_scoreboard_games():
    sb = json.load(open(SCOREBOARD))
    comp = {}
    n = 0
    for e in sb["events"]:
        st = (e.get("status") or {}).get("type", {})
        if st.get("completed"):
            n += 1
            comp[str(e.get("id"))] = {
                "name": e.get("name"),
                "date": e.get("date"),
            }
    return comp, len(sb["events"]), n


def main():
    fb = json.load(open(ROOT / "research/model_continuous/round_589/preflight_589.json"))
    # --- A. QTL residual previously excluded (y null in round 589 legs)
    r589 = pd.read_csv(R589_LEGS)
    excl = r589[r589["y"].isna()].copy()
    assert len(excl) == int(fb["excluded_rows"]) if "excluded_rows" in fb else len(excl) > 0
    qtl_tickers = sorted(excl["ticker"].astype(str))
    qtl_games = sorted(set(excl["game_id"].astype(str)))
    comp, n_events, n_comp = completed_scoreboard_games()
    qtl_games_final = [g for g in qtl_games if g in comp]

    # --- B. forward_tracker results 26DEC28 residual
    union_all, union_scored, n_leg_files, per_file = scored_union()
    res = load_ft_results_dec28()
    log = load_ft_log_dec28()
    log["ticker"] = log["ticker"].astype(str)
    log = log.sort_values("logged_at")
    last = log.groupby(["ticker", "side"], as_index=False).tail(1)
    chalk = load_chalk_dec28()

    # tickers not in ANY prior scored legs/events CSV (scored union)
    ft_resid_t = [t for t in sorted(res) if t not in union_scored]
    ft_resid = last[last["ticker"].isin(set(ft_resid_t))].copy()
    ft_resid["status"] = ft_resid["ticker"].map(lambda t: res[t]["status"])
    ft_fin = ft_resid[ft_resid["status"] == "finalized"].copy()
    ft_void = ft_resid[ft_resid["status"] == "void"]

    # --- combined union check
    qtl_chalk = [t for t in qtl_tickers if t in chalk]
    qtl_nonchalk = [t for t in qtl_tickers if t not in chalk]
    ft_chalk = ft_fin[ft_fin["ticker"].isin(chalk)]
    ft_nonchalk = ft_fin[~ft_fin["ticker"].isin(chalk)]
    overlap = sorted(set(qtl_tickers) & set(ft_resid_t))

    qtl_nc = excl[excl["ticker"].isin(set(qtl_nonchalk))].copy()
    sb = json.load(open(SCOREBOARD))
    sb_names = {str(e.get("id")): e.get("name") for e in sb["events"]}
    qtl_nc["teams"] = qtl_nc["game_id"].astype(str).map(sb_names)
    qtl_nc["model_version"] = qtl_nc["model_source"].astype(str).str.replace("ncaab_shadow:", "", regex=False)
    comb_nc = pd.concat([
        qtl_nc.assign(side="yes", source="r589_qtl_excluded_now_final"),
        ft_nonchalk.assign(source="ft_results_residual")
    ], ignore_index=True)
    comb_nc["market"] = comb_nc.get("market", comb_nc.get("market_type")).astype(str).str.lower()
    comb_nc["model_p"] = pd.to_numeric(comb_nc["model_p"], errors="coerce")
    comb_nc["ask"] = pd.to_numeric(comb_nc["ask"], errors="coerce")
    comb_nc["game_id"] = comb_nc["game_id"].astype(str)
    comb_nc["teams"] = comb_nc["teams"].astype(str)

    meta = {
        "date_pt": DATE,
        "sport": "NCAAB",
        "round_589_excluded_candidates": int(len(excl)),
        "round_589_excluded_games": qtl_games,
        "round_589_excluded_games_now_final": qtl_games_final,
        "scoreboard_events": int(n_events),
        "scoreboard_completed": int(n_comp),
        "prior_leg_files_examined": int(n_leg_files),
        "prior_scored_union_tickers": int(len(union_scored)),
        "ft_results_dec28_tickers": int(len(res)),
        "ft_results_dec28_status": {str(k): int(v) for k, v in collections.Counter(
            (v["status"], v.get("result")) for v in res.values()).items()},
        "ft_log_dec28_rows": int(len(log)),
        "ft_log_dec28_last_legs": int(len(last)),
        "ft_residual_tickers": int(len(ft_resid_t)),
        "ft_residual_last_legs": int(len(ft_resid)),
        "ft_residual_finalized": int(len(ft_fin)),
        "ft_residual_void": int(len(ft_void)),
        "qtl_tickers": int(len(qtl_tickers)),
        "qtl_in_chalk_settled": int(len(qtl_chalk)),
        "qtl_not_in_chalk_settled": int(len(qtl_nonchalk)),
        "ft_finalized_in_chalk_settled": int(len(ft_chalk)),
        "ft_finalized_not_in_chalk_settled": int(len(ft_nonchalk)),
        "overlap_qtl_vs_ft_residual": int(len(overlap)),
        "combined_unscored_finalized": int(len(qtl_tickers) + len(ft_fin)),
        "combined_nonchalk_finalized": int(len(comb_nc)),
        "combined_nonchalk_games": int(comb_nc["game_id"].nunique()),
        "combined_nonchalk_by_source": {str(k): int(v) for k, v in comb_nc["source"].value_counts().items()},
        "combined_nonchalk_by_market": {str(k): int(v) for k, v in comb_nc["market"].value_counts().items()},
        "combined_nonchalk_by_side": {str(k): int(v) for k, v in comb_nc["side"].value_counts().items()},
        "combined_nonchalk_by_game": {f"{k[0]}|{k[1]}": int(v) for k, v in comb_nc.groupby(["game_id", "teams"]).size().items()},
        "combined_nonchalk_model_versions": {str(k): int(v) for k, v in comb_nc["model_version"].value_counts().items()},
        "combined_nonchalk_ask_min": float(comb_nc["ask"].min()),
        "combined_nonchalk_ask_max": float(comb_nc["ask"].max()),
        "combined_nonchalk_model_p_min": float(comb_nc["model_p"].min()),
        "combined_nonchalk_model_p_max": float(comb_nc["model_p"].max()),
        "combined_nonchalk_bands": {
            "p<=0.50": int((comb_nc["model_p"] <= 0.50).sum()),
            "0.50<p<=0.80": int(((comb_nc["model_p"] > 0.50) & (comb_nc["model_p"] <= 0.80)).sum()),
            "0.80<p<=0.90": int(((comb_nc["model_p"] > 0.80) & (comb_nc["model_p"] <= 0.90)).sum()),
            "p>0.90": int((comb_nc["model_p"] > 0.90).sum()),
            "0.80<=p<=0.99": int(((comb_nc["model_p"] >= 0.80) & (comb_nc["model_p"] <= 0.99)).sum()),
        },
        "combined_nonchalk_model_sources": {str(k): int(v) for k, v in comb_nc["model_source"].value_counts().items()},
        "qtl_excluded_games_detail": {g: comp.get(g) for g in qtl_games},
        "chalk_capture_mtime_pt": None,
    }
    import datetime
    meta["chalk_capture_mtime_pt"] = datetime.datetime.fromtimestamp(
        CHALK_SETTLED.stat().st_mtime).isoformat()
    meta["ft_results_mtime_pt"] = datetime.datetime.fromtimestamp(
        FT_RESULTS.stat().st_mtime).isoformat()
    meta["scoreboard_mtime_pt"] = datetime.datetime.fromtimestamp(
        SCOREBOARD.stat().st_mtime).isoformat()
    (ROUND / "preflight_596.json").write_text(json.dumps(meta, indent=2, sort_keys=True, default=str) + "\n")
    print(json.dumps(meta, indent=2, sort_keys=True, default=str))


if __name__ == "__main__":
    main()
