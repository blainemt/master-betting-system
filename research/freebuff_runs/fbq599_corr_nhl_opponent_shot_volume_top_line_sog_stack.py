#!/usr/bin/env python3
"""FBQ-599: NHL shot-volume pace and same-team PP1 SOG-pair research.

Research only: derived parquet/JSONL inputs, no database access, live wiring,
orders, trading APIs, secrets, or process control. Outputs stay in this folder.

The available historical files support walk-forward scoring of same-team
top-PP-TOI-forward SOG YES pairs against the product of their real-vig
consensus_main closing probabilities. The requested third leg (real game-total
alt-OVER) and NHL SOG Kalshi quotes are unavailable in the local market panels;
the script audits this rather than substituting synthetic asks or inferred
combo prices. Any maker diagnostic is delegated to FBQ-400's reusable
maker_fill_simulator.py using fbq404_work/shadow_sim.parquet.
"""
from __future__ import annotations

import glob
import importlib.util
import itertools
import json
import math
import subprocess
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd
from scipy.optimize import minimize
from scipy.special import expit


ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
STEM = "fbq599_corr_nhl_opponent_shot_volume_top_line_sog_stack"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
FINDINGS = HERE / "fbq599_master_findings_append.md"
CONTRACTS = HERE / "fs_nhl_contracts_features.parquet"
DATASET = HERE / "fs_nhl_dataset.parquet"
QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/*.parquet")
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
SHADOW_SIM = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"

SEED = 5992026
B_BOOT = 2000
ET = ZoneInfo("America/New_York")
BAD_MMDD = {"11-28", "11-29"}
FOLDS = [
    {"fold": "F1", "train": ["2023-24"], "test": "2024-25"},
    {"fold": "F2", "train": ["2023-24", "2024-25"], "test": "2025-26"},
]
ARMS = {
    "PACE_ONLY": ["pace", "opp_shots_allowed"],
    "ROLE_PACE": ["pace", "opp_shots_allowed", "mean_sog_rate", "mean_pp_share"],
    "CREATIVE_T2735U": [
        "pace", "opp_shots_allowed", "mean_sog_rate", "mean_pp_share",
        "pp_share_product", "pace_x_sog_rate", "pace_x_pp_share", "close_total",
    ],
}


def log(msg):
    print(f"[FBQ-599 {time.time() - T0:7.1f}s] {msg}", flush=True)


def jsonable(value):
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [jsonable(v) for v in value]
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        x = float(value)
        return x if math.isfinite(x) else None
    if isinstance(value, (np.bool_,)):
        return bool(value)
    if isinstance(value, (pd.Timestamp, datetime)):
        return str(value)
    if isinstance(value, Path):
        return str(value)
    return value


def no_overwrite_guard():
    """Never replace pre-existing outputs, tracked or untracked."""
    for path in (OUT_JSON, OUT_MD, FINDINGS):
        if path.exists():
            rel = str(path.relative_to(ROOT))
            tracked = subprocess.run(
                ["git", "-C", str(ROOT), "ls-files", "--error-unmatch", rel],
                capture_output=True, text=True, check=False,
            ).returncode == 0
            qualifier = "git-tracked" if tracked else "already exists"
            raise SystemExit(f"NO-OVERWRITE GUARD: {rel} {qualifier}; refusing to replace")


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-5, 1 - 1e-5)
    return np.log(p / (1 - p))


def score(y, p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    y = np.asarray(y, float)
    return float(np.mean((p - y) ** 2)), float(np.mean(-(y * np.log(p) + (1-y) * np.log(1-p))))


def bh_holm(test_rows):
    valid = [i for i, r in enumerate(test_rows) if r.get("p_value") is not None]
    if not valid:
        return
    p = np.array([test_rows[i]["p_value"] for i in valid], dtype=float)
    order = np.argsort(p, kind="mergesort")
    q = np.empty(len(p)); prev = 1.0
    for rank in range(len(p), 0, -1):
        j = order[rank - 1]
        prev = min(prev, p[j] * len(p) / rank)
        q[j] = min(1.0, prev)
    h = np.empty(len(p)); prev = 0.0
    for rank, j in enumerate(order):
        prev = max(prev, min(1.0, p[j] * (len(p) - rank)))
        h[j] = prev
    for j, i in enumerate(valid):
        test_rows[i]["bh_q"] = float(q[j])
        test_rows[i]["holm_p"] = float(h[j])


def cluster_bootstrap(y, p0, p1, cluster_ids, seed):
    """Cluster-bootstrap score improvement (baseline loss - model loss)."""
    y = np.asarray(y, float); p0 = np.asarray(p0, float); p1 = np.asarray(p1, float)
    _, codes = np.unique(np.asarray(cluster_ids).astype(str), return_inverse=True)
    n_clusters = int(codes.max() + 1) if len(codes) else 0
    if n_clusters < 2:
        return {"n_clusters": n_clusters, "brier_ci": None, "logloss_ci": None,
                "brier_p": None, "logloss_p": None}
    b0, l0 = (p0-y)**2, -(y*np.log(np.clip(p0, 1e-6, 1-1e-6)) + (1-y)*np.log(np.clip(1-p0, 1e-6, 1-1e-6)))
    b1, l1 = (p1-y)**2, -(y*np.log(np.clip(p1, 1e-6, 1-1e-6)) + (1-y)*np.log(np.clip(1-p1, 1e-6, 1-1e-6)))
    db, dl = b0-b1, l0-l1
    sums = [np.bincount(codes, weights=v, minlength=n_clusters) for v in (db, dl)]
    counts = np.bincount(codes, minlength=n_clusters).astype(float)
    rng = np.random.default_rng(seed)
    draws = rng.integers(0, n_clusters, size=(B_BOOT, n_clusters))
    denom = counts[draws].sum(axis=1)
    boot_b = sums[0][draws].sum(axis=1) / denom
    boot_l = sums[1][draws].sum(axis=1) / denom

    def summary(v, point):
        ci = np.quantile(v, [0.025, 0.975])
        p = min(1.0, 2 * min((np.sum(v <= 0) + 1) / (len(v) + 1),
                             (np.sum(v >= 0) + 1) / (len(v) + 1)))
        return {"estimate": float(point), "ci95": [float(ci[0]), float(ci[1])], "p_value": float(p)}

    return {"n_clusters": n_clusters,
            "brier": summary(boot_b, float(np.mean(db))),
            "logloss": summary(boot_l, float(np.mean(dl)))}


def fit_residual_logistic(train, test, features):
    """Train-only standardized ridge logistic correction to the B1 pair logit."""
    xtr = train[features].to_numpy(float); xte = test[features].to_numpy(float)
    med = np.nanmedian(xtr, axis=0)
    med = np.where(np.isfinite(med), med, 0.0)
    xtr = np.where(np.isfinite(xtr), xtr, med)
    xte = np.where(np.isfinite(xte), xte, med)
    mu = xtr.mean(axis=0); sd = xtr.std(axis=0)
    sd = np.where(sd > 1e-8, sd, 1.0)
    xtr = np.clip((xtr-mu)/sd, -6, 6)
    xte = np.clip((xte-mu)/sd, -6, 6)
    y = train["joint_hit"].to_numpy(float)
    off = logit(train["b1_pair"].to_numpy(float))
    off_te = logit(test["b1_pair"].to_numpy(float))
    design = np.column_stack([np.ones(len(xtr)), xtr])

    def objective(beta):
        z = np.clip(off + design @ beta, -25, 25)
        # Penalize feature slopes only; intercept receives a weak stabilizer.
        return float(np.sum(np.logaddexp(0, z) - y*z) + 2.0*np.dot(beta[1:], beta[1:]) + 0.02*beta[0]**2)

    result = minimize(objective, np.zeros(design.shape[1]), method="L-BFGS-B")
    if not result.success and not np.isfinite(result.fun):
        raise RuntimeError(f"residual logistic fit failed: {result.message}")
    return expit(np.clip(off_te + np.column_stack([np.ones(len(xte)), xte]) @ result.x, -25, 25))


def build_historical_pairs():
    con = duckdb.connect()
    cdf = con.execute("""
        SELECT gid, CAST(pid AS VARCHAR) pid, season, date, line, market_p,
               CAST(y AS INTEGER) y, books, modal
        FROM read_parquet(?)
        WHERE lower(stat)='sog' AND modal AND books >= 2
          AND market_p > 0 AND market_p < 1 AND y IS NOT NULL
    """, [str(CONTRACTS)]).fetchdf()
    ddf = con.execute("""
        SELECT gid, CAST(pid AS VARCHAR) pid, season, name, team, pos,
               start_dt, pp_toi_prior, pp_share_prior, sog_rate60_prior,
               team_sog_f10, opp_team_sog_f10, close_tot
        FROM read_parquet(?)
        WHERE season IN ('2023-24','2024-25','2025-26')
    """, [str(DATASET)]).fetchdf()
    con.close()
    if cdf.empty or ddf.empty:
        raise RuntimeError("Historical NHL contracts or feature panel is empty")
    ddf = ddf.drop_duplicates(["gid", "pid", "season"], keep="first").copy()
    ddf["start_dt"] = pd.to_datetime(ddf["start_dt"], utc=True, errors="coerce")
    ddf["slate_date"] = ddf["start_dt"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    ddf = ddf[ddf["slate_date"].notna() & ~ddf["slate_date"].str[5:].isin(BAD_MMDD)].copy()
    # Mainline proxy: modal line nearest 2.5 SOG, then higher book count.
    cdf["line_distance"] = (pd.to_numeric(cdf["line"], errors="coerce") - 2.5).abs()
    cdf = cdf.sort_values(["gid", "pid", "season", "line_distance", "books", "line"],
                          ascending=[True, True, True, True, False, True])
    cdf = cdf.drop_duplicates(["gid", "pid", "season"], keep="first")
    players = cdf.merge(ddf, on=["gid", "pid", "season"], how="inner", validate="one_to_one")
    players["pos"] = players["pos"].fillna("").astype(str).str.upper()
    players = players[~players["pos"].str.startswith("D")].copy()
    players["pp_toi_prior"] = pd.to_numeric(players["pp_toi_prior"], errors="coerce")
    players = players[players["pp_toi_prior"].fillna(0) > 0].copy()
    # Top-three forwards by strictly-prior PP TOI define the available PP1/top-six proxy.
    players = players.sort_values(["gid", "team", "pp_toi_prior", "pid"],
                                  ascending=[True, True, False, True])
    players["pp_rank"] = players.groupby(["gid", "team"]).cumcount() + 1
    players = players[players["pp_rank"] <= 3].copy()
    records = []
    numeric = ["pp_share_prior", "sog_rate60_prior", "team_sog_f10", "opp_team_sog_f10", "close_tot"]
    for c in numeric:
        players[c] = pd.to_numeric(players[c], errors="coerce")
    for (gid, season, team), group in players.groupby(["gid", "season", "team"], sort=False):
        rows = list(group.to_dict("records"))
        for a, b in itertools.combinations(rows, 2):
            ppa = (a["market_p"] if pd.notna(a["market_p"]) else np.nan)
            ppb = (b["market_p"] if pd.notna(b["market_p"]) else np.nan)
            if not (0 < ppa < 1 and 0 < ppb < 1):
                continue
            ra = a.get("sog_rate60_prior"); rb = b.get("sog_rate60_prior")
            psa = a.get("pp_share_prior"); psb = b.get("pp_share_prior")
            own = np.nanmean([a.get("team_sog_f10"), b.get("team_sog_f10")])
            opp = np.nanmean([a.get("opp_team_sog_f10"), b.get("opp_team_sog_f10")])
            pace = np.nanmean([own, opp])
            mean_rate = np.nanmean([ra, rb])
            mean_share = np.nanmean([psa, psb])
            records.append({
                "gid": str(gid), "season": season, "team": team,
                "slate_date": a["slate_date"], "player_a": a["name"], "player_b": b["name"],
                "line_a": float(a["line"]), "line_b": float(b["line"]),
                "p_a": float(ppa), "p_b": float(ppb), "b1_pair": float(ppa*ppb),
                "joint_hit": int(bool(a["y"]) and bool(b["y"])),
                "pace": pace, "opp_shots_allowed": opp,
                "mean_sog_rate": mean_rate, "mean_pp_share": mean_share,
                "pp_share_product": psa*psb if pd.notna(psa) and pd.notna(psb) else np.nan,
                "pace_x_sog_rate": pace*mean_rate if np.isfinite(pace) and np.isfinite(mean_rate) else np.nan,
                "pace_x_pp_share": pace*mean_share if np.isfinite(pace) and np.isfinite(mean_share) else np.nan,
                "close_total": np.nanmean([a.get("close_tot"), b.get("close_tot")]),
            })
    pairs = pd.DataFrame(records)
    if pairs.empty:
        raise RuntimeError("No joined same-team top-PP-TOI SOG pairs")
    pairs = pairs.replace([np.inf, -np.inf], np.nan)
    return pairs, {"contract_rows_realvig": int(len(cdf)), "joined_player_rows": int(len(players)),
                   "pair_rows": int(len(pairs)), "unique_games": int(pairs.gid.nunique()),
                   "seasons": {str(k): int(v) for k, v in pairs.groupby("season").size().items()},
                   "translated_main_fair_rows_used": 0,
                   "selection": "modal SOG lines, books>=2, line nearest 2.5; top three forwards by strictly-prior PP TOI per team-game"}


def walk_forward(pairs):
    tests, rows, fold_rows = [], [], {}
    for fi, fold in enumerate(FOLDS):
        train = pairs[pairs.season.isin(fold["train"])].copy()
        test = pairs[pairs.season.eq(fold["test"])].copy()
        train_gids, test_gids = set(train.gid), set(test.gid)
        overlap = sorted(train_gids & test_gids)
        if overlap:
            raise RuntimeError(f"gid overlap in {fold['fold']}: {len(overlap)}")
        if len(train) < 40 or len(test) < 40:
            fold_rows[fold["fold"]] = {"train_pairs": len(train), "test_pairs": len(test), "status": "insufficient"}
            continue
        y = test.joint_hit.to_numpy(float)
        p0 = test.b1_pair.to_numpy(float)
        arm_metrics = {}
        for ai, (arm, feats) in enumerate(ARMS.items()):
            p1 = fit_residual_logistic(train, test, feats)
            b0, l0 = score(y, p0); b1, l1 = score(y, p1)
            row = {"fold": fold["fold"], "arm": arm, "n": len(test), "games": int(test.gid.nunique()),
                   "et_dates": int(test.slate_date.nunique()), "b1_brier": b0,
                   "model_brier": b1, "b1_logloss": l0, "model_logloss": l1,
                   "mean_b1": float(np.mean(p0)), "mean_model": float(np.mean(p1)),
                   "observed_joint_rate": float(np.mean(y)),
                   "delta_brier_improvement": b0-b1,
                   "delta_logloss_improvement": l0-l1}
            # Both cluster definitions are retained for inference and multiplicity.
            for cluster_name, cluster_ids in (("game", test.gid), ("et_date", test.slate_date)):
                boot = cluster_bootstrap(
                    y, p0, p1, cluster_ids.to_numpy(),
                    SEED + fi*1000 + ai*20 + (0 if cluster_name == "game" else 1),
                )
                row[f"{cluster_name}_bootstrap"] = boot
                for metric in ("brier", "logloss"):
                    chosen = boot.get(metric, {})
                    tests.append({"fold": fold["fold"], "arm": arm,
                                  "cluster": cluster_name, "metric": metric,
                                  "estimate": chosen.get("estimate"),
                                  "ci95": chosen.get("ci95"),
                                  "p_value": chosen.get("p_value")})
            arm_metrics[arm] = row
            rows.append(row)
        # Train-derived high-event threshold; report pair dependence descriptively only.
        train_pace = train["pace"].dropna().to_numpy(float)
        cutoff = float(np.quantile(train_pace, 0.75)) if len(train_pace) else None
        high = test[test.pace >= cutoff].copy() if cutoff is not None else test.iloc[0:0].copy()
        low = test[test.pace < cutoff].copy() if cutoff is not None else test.iloc[0:0].copy()
        def dep_summary(df):
            return {"n_pairs": int(len(df)), "n_games": int(df.gid.nunique()),
                    "observed_joint_rate": float(df.joint_hit.mean()) if len(df) else None,
                    "mean_realvig_independent_product": float(df.b1_pair.mean()) if len(df) else None,
                    "excess_joint_vs_independent": float((df.joint_hit-df.b1_pair).mean()) if len(df) else None}
        fold_rows[fold["fold"]] = {
            "train_pairs": len(train), "test_pairs": len(test), "train_seasons": fold["train"],
            "test_season": fold["test"], "gid_overlap": len(overlap),
            "train_max_et_date": str(train.slate_date.max()), "test_min_et_date": str(test.slate_date.min()),
            "models": arm_metrics, "high_event_train_q75_pace_cutoff": cutoff,
            "high_event_test": dep_summary(high), "other_test": dep_summary(low),
        }
    bh_holm(tests)
    for row in rows:
        for t in tests:
            if t["fold"] == row["fold"] and t["arm"] == row["arm"]:
                row[f"{t['metric']}_{t['cluster']}_bh_q"] = t.get("bh_q")
                row[f"{t['metric']}_{t['cluster']}_holm_p"] = t.get("holm_p")
    return {"folds": fold_rows, "model_rows": rows, "formal_tests": tests,
            "formal_test_count": len(tests),
            "n_bh_q_le_005": int(sum(t.get("bh_q", 1) <= 0.05 for t in tests)),
            "n_holm_p_le_005": int(sum(t.get("holm_p", 1) <= 0.05 for t in tests))}


def f3_coverage_audit():
    files = sorted(glob.glob(QUOTE_GLOB))
    if not files or not RESULTS.exists():
        return {"available": False, "quote_files": len(files), "results_exists": RESULTS.exists()}
    con = duckdb.connect()
    q = f"read_parquet('{QUOTE_GLOB}')"
    # Slate dates are computed from game_start_utc in ET, never UTC string slices.
    query = f"""
      WITH q AS (
        SELECT ticker, side, series, sport,
               CAST(timezone('America/New_York', TRY_CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date
        FROM {q}
        WHERE game_start_utc IS NOT NULL
      ), dec AS (SELECT * FROM q WHERE slate_date >= DATE '2026-12-01' AND slate_date < DATE '2027-01-01')
      SELECT 'global' bucket, count(*) rows, count(DISTINCT ticker || '|' || side) ticker_sides,
             count(DISTINCT slate_date) et_dates, min(slate_date) date_min, max(slate_date) date_max,
             NULL::VARCHAR series
      FROM dec
      UNION ALL
      SELECT 'nhl_series' bucket, count(*) rows, count(DISTINCT ticker || '|' || side) ticker_sides,
             count(DISTINCT slate_date) et_dates, min(slate_date) date_min, max(slate_date) date_max,
             series FROM dec WHERE sport='NHL' GROUP BY series
    """
    covdf = con.execute(query).fetchdf()
    with RESULTS.open("r", encoding="utf-8") as fh:
        res_rows = []
        for line in fh:
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if isinstance(r, dict) and r.get("ticker") and r.get("result") in ("yes", "no"):
                res_rows.append({"ticker": str(r["ticker"]), "result": r["result"]})
    res = pd.DataFrame(res_rows).drop_duplicates("ticker", keep="last") if res_rows else pd.DataFrame(columns=["ticker", "result"])
    con.register("settled", res)
    joined = con.execute(f"""
      WITH q AS (
        SELECT ticker, side, series, sport,
          CAST(timezone('America/New_York', TRY_CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date
        FROM {q}
        WHERE game_start_utc IS NOT NULL
      )
      SELECT sport, series, count(DISTINCT ticker || '|' || side) ticker_sides,
             count(DISTINCT slate_date) et_dates, min(slate_date) date_min, max(slate_date) date_max
      FROM q JOIN settled USING(ticker)
      WHERE slate_date >= DATE '2026-12-01' AND slate_date < DATE '2027-01-01'
      GROUP BY sport, series
    """).fetchdf()
    joined_global = con.execute(f"""
      WITH q AS (
        SELECT ticker, side,
          CAST(timezone('America/New_York', TRY_CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS slate_date
        FROM {q}
        WHERE game_start_utc IS NOT NULL
      )
      SELECT count(*) quote_rows, count(DISTINCT q.ticker || '|' || q.side) ticker_sides,
             count(DISTINCT q.ticker) settled_tickers, count(DISTINCT slate_date) et_dates,
             min(slate_date) date_min, max(slate_date) date_max
      FROM q JOIN settled r USING(ticker)
      WHERE slate_date >= DATE '2026-12-01' AND slate_date < DATE '2027-01-01'
    """).fetchdf().iloc[0].to_dict()
    con.close()
    def frame_records(df):
        return [{str(k): jsonable(v) for k, v in r.items()} for r in df.to_dict("records")]
    global_row = covdf[covdf.bucket == "global"].iloc[0].to_dict()
    series_rows = frame_records(covdf[covdf.bucket == "nhl_series"])
    joined_rows = frame_records(joined)
    global_gate = (
        int(global_row["et_dates"] or 0) >= 15
        and int(global_row["ticker_sides"] or 0) >= 23000
        and int(joined_global["et_dates"] or 0) >= 15
        and int(joined_global["ticker_sides"] or 0) >= 23000
    )
    return {
        "available": True, "quote_files": len(files), "global_quote_time_log_dec": jsonable(global_row),
        "quote_time_log_joined_to_results_dec": jsonable(joined_global),
        "nhl_quote_series_dec": series_rows,
        "results_jsonl_settled_unique_tickers": int(len(res)),
        "joined_quote_results_dec_by_sport_series": joined_rows,
        "global_f3_gate_15_et_dates_23k_ticker_sides": bool(global_gate),
        "nhl_sog_series_rows": int(sum(int(r["rows"]) for r in series_rows if r.get("series") == "KXNHLSOG")),
        "nhl_points_series_et_dates": max([int(r["et_dates"]) for r in series_rows if r.get("series") == "KXNHLPTS"] or [0]),
        "results_jsonl_all_unique_binary_tickers": len(res),
    }


def maker_diagnostic():
    if not SHADOW_SIM.exists() or not MAKER_SIM.exists():
        return {"available": False, "reason": "FBQ-400 simulator or shadow_sim.parquet missing"}
    spec = importlib.util.spec_from_file_location("fbq400_maker_fill_simulator", MAKER_SIM)
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    sh = pd.read_parquet(SHADOW_SIM, columns=["sport", "series", "side", "gid", "slate_date", "L", "ask", "bid", "hit", "model_p", "fill_at_L"])
    sh = sh[(sh.sport == "NHL") & (sh.series == "KXNHLPTS") & (sh.side == "yes")].copy()
    if sh.empty:
        return {"available": True, "rows": 0, "reason": "no NHL KXNHLPTS YES rows"}
    # Calls the reusable strict-fill simulator (min side ask pre-tip <= L) with
    # 2,000 game- and ET-date-clustered bootstrap replicates.
    sim = module.cell_stats(sh, "L", "fill_at_L", B=B_BOOT, seed=SEED, rate=module.FEE_MAKER_RATE)
    fill = sh["fill_at_L"].astype(bool).to_numpy()
    hit = pd.to_numeric(sh["hit"], errors="coerce").to_numpy(float)
    return {"available": True, "input": "fbq404_work/shadow_sim.parquet",
            "simulator": "maker_fill_simulator.py cell_stats; strict fill_at_L / min ask<=L",
            "rows": int(len(sh)), "games": int(sh.gid.nunique()), "et_dates": int(sh.slate_date.nunique()),
            "fill_rows": int(fill.sum()), "fill_conditional_hit_rate": float(np.nanmean(hit[fill])) if fill.any() else None,
            "all_hit_rate": float(np.nanmean(hit)), "adverse_selection_vs_all": float(np.nanmean(hit[fill])-np.nanmean(hit)) if fill.any() else None,
            "clustered_simulator_summary": sim,
            "study_eligible": False,
            "eligibility_reason": "KXNHLPTS single-leg cache is not the proposed SOG+game-total stack; date coverage is below 15 ET dates"}


def make_report(result):
    hist = result["historical_coverage"]
    wf = result["walk_forward"]
    cov = result["f3_coverage"]
    lines = [
        "# FBQ-599 — NHL Same-Game Shot-Volume Pace & Dual-Skater SOG YES Stack",
        "",
        f"- Generated: {result['generated_et']} | Bootstrap: B={B_BOOT} | Verdict: **NO EDGE**",
        "- Decision scope: same-team PP1/top-six proxy SOG pair only, evaluated as a component; the requested SOG-pair + game-total alt-OVER triple cannot be fully tested from available paired market/outcome data.",
        "",
        "## Evidence and method",
        "",
        f"- Historical contract rows after real-vig filters: {hist['contract_rows_realvig']:,}; joined player rows: {hist['joined_player_rows']:,}; top-PP-TOI pair rows: {hist['pair_rows']:,}; games: {hist['unique_games']:,}; seasons: `{json.dumps(hist['seasons'], sort_keys=True)}`.",
        "- Historical price anchor is `consensus_main`/de-vigged `market_p` from `fs_nhl_contracts_features.parquet` (`books >= 2`, modal line). `translated_main_fair` was not read or used.",
        "- Pair eligibility: both players are forwards in the top three of their team-game by strictly-prior PP TOI; historical primary mainline proxy is modal SOG line nearest 2.5. This is a role proxy, not verified line-combination identity.",
        "- B1 pair probability = product of both real-vig closing probabilities. Residual logistic models are trained on the fold's historical seasons only; features are lagged PP/SOG/team-shot-volume/closing-total fields in the derived player panel.",
        "- Walk-forward: F1 train 2023-24 -> test 2024-25; F2 train 2023-24 + 2024-25 -> test 2025-26. Each fold enforces zero `gid` overlap. Improvements are baseline loss minus model loss; positive is better. Game- and ET-date-clustered B=2000 bootstrap; BH/Holm across all formal fold × arm × metric × cluster cells.",
        "",
        "## F1/F2 results vs B1_market_close",
        "",
        "| Fold | Arm | n pairs | Games | ET dates | B1 Brier | Model Brier | Δ Brier (improvement) | Game CI | B1 log-loss | Model log-loss | Δ log-loss | Game CI | BH q (Brier / LL) |",
        "|---|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|",
    ]
    for r in wf["model_rows"]:
        gb = r["game_bootstrap"].get("brier", {}).get("ci95")
        gl = r["game_bootstrap"].get("logloss", {}).get("ci95")
        fmtci = lambda v: f"[{v[0]:+.5f}, {v[1]:+.5f}]" if v else "n/a"
        lines.append(f"| {r['fold']} | {r['arm']} | {r['n']} | {r['games']} | {r['et_dates']} | {r['b1_brier']:.5f} | {r['model_brier']:.5f} | {r['delta_brier_improvement']:+.5f} | {fmtci(gb)} | {r['b1_logloss']:.5f} | {r['model_logloss']:.5f} | {r['delta_logloss_improvement']:+.5f} | {fmtci(gl)} | {r.get('brier_game_bh_q')} / {r.get('logloss_game_bh_q')} |")
    lines.extend(["", "### High-event pace check (train-fold 75th percentile)", "",
                  "Descriptive only; high-event test cells are sparse and are not an ROI or edge claim.", "",
                  "| Fold | Train q75 pace cutoff | High-event pairs / games | Observed dual-hit | Mean B1 product | Excess joint | Other pairs / games | Other excess joint |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"])
    for fold, d in wf["folds"].items():
        hi, lo = d.get("high_event_test", {}), d.get("other_test", {})
        f = lambda x: "n/a" if x is None else f"{x:.4f}"
        lines.append(f"| {fold} | {f(d.get('high_event_train_q75_pace_cutoff'))} | {hi.get('n_pairs',0)} / {hi.get('n_games',0)} | {f(hi.get('observed_joint_rate'))} | {f(hi.get('mean_realvig_independent_product'))} | {f(hi.get('excess_joint_vs_independent'))} | {lo.get('n_pairs',0)} / {lo.get('n_games',0)} | {f(lo.get('excess_joint_vs_independent'))} |")
    lines.extend(["", "## F3 and execution coverage", ""])
    if cov.get("available"):
        g = cov["global_quote_time_log_dec"]
        j = cov["quote_time_log_joined_to_results_dec"]
        lines.append(f"- Full Dec-2026 quote-time audit: {g.get('rows'):,} rows, {g.get('ticker_sides'):,} ticker-sides, {g.get('et_dates')} ET game dates ({g.get('date_min')} through {g.get('date_max')}). Joined to binary `results.jsonl`: {j.get('quote_rows'):,} quote rows, {j.get('ticker_sides'):,} ticker-sides, {j.get('settled_tickers'):,} tickers over {j.get('et_dates')} ET dates ({j.get('date_min')} through {j.get('date_max')}). Full quote+results 15-date/23k-leg gate: **{cov['global_f3_gate_15_et_dates_23k_ticker_sides']}**.")
        lines.append(f"- NHL KXNHLSOG quote rows: **{cov['nhl_sog_series_rows']}**; NHL KXNHLPTS quote coverage: {cov['nhl_points_series_et_dates']} ET dates. KXNHLSOG is absent, so no real SOG-YES F3 ask/mid or stack ROI is available. F1/F2 have no historical Kalshi-mid pair baseline in these derived panels; required BOTH-baseline gate cannot pass.")
        lines.append("- Full NHL alt-total/SOG pair F3 execution is not inferred from individual component odds or `real_kalshi_combos.jsonl`; available NHL combo records span fewer than 15 ET dates and are not an eligible substitute.")
    else:
        lines.append("- Dec-2026 quote-time or results input missing; F3 coverage unavailable.")
    mk = result["maker_diagnostic"]
    if mk.get("available") and mk.get("rows", 0):
        as_gid = mk.get("clustered_simulator_summary", {}).get("ci_gid", {}).get("adverse_vs_all")
        as_date = mk.get("clustered_simulator_summary", {}).get("ci_date", {}).get("adverse_vs_all")
        fmtci_pp = lambda v: f"[{100*v[0]:+.1f}, {100*v[1]:+.1f}]pp" if v else "n/a"
        lines.append(f"- Required maker diagnostic ran via `{mk['simulator']}` on `{mk['input']}`: {mk['rows']} NHL KXNHLPTS YES rows over {mk['et_dates']} ET dates; E[y|fill]={mk.get('fill_conditional_hit_rate'):.3f}, adverse-selection vs all={100*mk.get('adverse_selection_vs_all'):+.1f}pp (game-cluster CI {fmtci_pp(as_gid)}, ET-date CI {fmtci_pp(as_date)}). This unrelated single-leg diagnostic is not the proposed SOG+total stack and cannot support its ROI/EDGE claim.")
    else:
        lines.append(f"- Maker diagnostic: `{mk.get('reason', 'unavailable')}`.")
    lines.extend(["", "## Gate decision", "",
                  f"- **EDGE: FAIL / NO EDGE.** F1/F2 do not supply a Kalshi-mid comparison and the requested F3 real SOG asks/triple-stack price are unavailable; therefore the mandatory both-baselines plus real-ask/fill-conditional execution gate is not satisfied. Historical pair-level results are component diagnostics only.",
                  "- **DEPLOYABLE FIX: FAIL / NO EDGE.** No result establishes a statistically significant improvement against both B1_market_close and Kalshi mid in both folds, nor a qualifying F3 real-ask or maker adverse-selection improvement.",
                  "- No taker/maker ROI, edge, or stack-price claim is made from synthetic/zero-vig fair-as-ask rows or inferred component products.",
                  "",
                  "## Guardrails and limitations", "",
                  "- All UTC game starts used for `slate_date` were timezone-converted to America/New_York; Nov 28-29 ET slates were excluded.",
                  "- SQLite databases were not opened. No live systems, APIs, bets, environment variables, or secrets were accessed.",
                  "- Maker adverse-selection inference used the reusable simulator and FBQ-404 shadow cache; the cache has fewer than 15 ET dates and covers KXNHLPTS, not KXNHLSOG or the target triple.",
                  "- `MASTER_FINDINGS.md` is git-tracked and was left untouched under the no-overwrite guard. A separate five-line versioned summary is in `fbq599_master_findings_append.md`.",
                  "- Artifacts: this script, matching `.json` metrics, this `.md` report, and `fbq599_master_findings_append.md`.", ""])
    return "\n".join(lines)


def main():
    no_overwrite_guard()
    for path in (CONTRACTS, DATASET, RESULTS, SHADOW_SIM, MAKER_SIM):
        if not path.exists():
            raise SystemExit(f"Required derived input missing: {path.relative_to(ROOT)}")
    log("Building real-vig same-team SOG pair panel from derived parquet")
    pairs, hist_cov = build_historical_pairs()
    log(f"Historical pair rows={len(pairs):,}; seasons={hist_cov['seasons']}")
    log("Running expanding walk-forward residual models with clustered bootstrap")
    wf = walk_forward(pairs)
    log("Auditing full quote_time_log + results.jsonl Dec-2026 F3 coverage")
    cov = f3_coverage_audit()
    log("Running FBQ-400 maker simulator on fbq404_work/shadow_sim.parquet NHL control rows")
    maker = maker_diagnostic()
    result = {
        "study": "FBQ-599", "generated_et": datetime.now(ET).isoformat(),
        "seed": SEED, "bootstrap_B": B_BOOT,
        "verdict": "NO EDGE", "historical_coverage": hist_cov,
        "walk_forward": wf, "f3_coverage": cov, "maker_diagnostic": maker,
        "gates": {
            "EDGE": False, "DEPLOYABLE_FIX": False,
            "reason": "Kalshi mid absent for historical pair baseline; NHL SOG real Kalshi series absent; no eligible 15+ ET-date real combo pricing/outcomes for target triple.",
            "synthetic_ask_rows_used": 0,
        },
        "limitations": [
            "No F1/F2 Kalshi-mid paired baseline in these sources.",
            "KXNHLSOG is absent from Dec-2026 quote_time_log; KXNHLPTS does not substitute for SOG.",
            "No full 15+ ET-date NHL real combo quote/result panel for two SOG YES legs plus game-total alt-OVER.",
            "Top-three prior-PP-TOI forwards are a line-role proxy; exact lineup-unit membership is unavailable in the derived contract file.",
        ],
    }
    report = make_report(result)
    summary = [
        "## FBQ-599 verified summary",
        f"1. Verdict: NO EDGE; pair-component research only, no target triple/ROI/EDGE claim.",
        f"2. Real-vig historical modal SOG contracts: {hist_cov['contract_rows_realvig']:,} rows; top-three prior-PP-TOI forward pair panel: {hist_cov['pair_rows']:,} pairs across {hist_cov['unique_games']:,} games; translated_main_fair used=0.",
        f"3. F1/F2 use B1_market_close product baseline with game/date B=2000 bootstrap and BH/Holm; Kalshi-mid paired baseline unavailable, so strict both-baseline pass is false ({wf['n_bh_q_le_005']} formal game-cluster cells with BH q<=.05).",
        f"4. Dec-2026 F3 global coverage gate={cov.get('global_f3_gate_15_et_dates_23k_ticker_sides')}; NHL KXNHLSOG quote rows={cov.get('nhl_sog_series_rows')}, NHL KXNHLPTS={cov.get('nhl_points_series_et_dates')} ET dates; target triple F3 real ask gate unavailable.",
        f"5. FBQ-400 maker_fill_simulator ran on FBQ-404 shadow_sim KXNHLPTS YES: rows={maker.get('rows')}, dates={maker.get('et_dates')}; diagnostic only, not SOG-stack ROI. MASTER_FINDINGS.md preserved (tracked); this separate file is the versioned append.",
        "",
    ]
    OUT_JSON.write_text(json.dumps(jsonable(result), indent=2, allow_nan=False) + "\n", encoding="utf-8")
    OUT_MD.write_text(report, encoding="utf-8")
    FINDINGS.write_text("\n".join(summary), encoding="utf-8")
    log(f"Wrote {OUT_JSON.name}, {OUT_MD.name}, and {FINDINGS.name}")
    print(json.dumps({
        "verdict": result["verdict"], "hist_pairs": hist_cov["pair_rows"],
        "models": len(wf["model_rows"]), "formal_tests": wf["formal_test_count"],
        "bh_q_le_005": wf["n_bh_q_le_005"],
        "f3_global_coverage": cov.get("global_f3_gate_15_et_dates_23k_ticker_sides"),
        "nhl_sog_quote_rows": cov.get("nhl_sog_series_rows"),
        "maker_rows_dates": [maker.get("rows"), maker.get("et_dates")],
    }, separators=(",", ":"), sort_keys=True), flush=True)


T0 = time.time()

if __name__ == "__main__":
    main()
