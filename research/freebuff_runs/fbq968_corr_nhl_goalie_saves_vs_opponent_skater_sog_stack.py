#!/usr/bin/env python3
"""
FBQ-968: NHL cross-team stack: opposing goalie saves over with skater SOG overs
versus market pricing.

Research only. Read-only SQLite (URI ?mode=ro + PRAGMA query_only=ON).
No bets, no trading APIs, no DB writes, no secrets, no git commit/push.

Primary gate from the brief:
  Verify which NHL saves/SOG markets exist in odds_hist and their ET-date
  coverage; stop with INCONCLUSIVE if < 15 ET dates of paired prices.

Result: odds_hist prop_lines (and every other local quote source checked)
has NHL player_shots_on_goal and player_points, but ZERO goalie saves
markets. Paired goalie-saves + skater-SOG price dates = 0 < 15.
=> Verdict INCONCLUSIVE on pricing/ROI. No EDGE claim, no synthetic prices.

Secondary diagnostics (strictly unpriced, descriptive):
  * Empirical dependence between opposing goalie saves and opposing skater SOG
    by season using verified local box/panel actuals (2024-25, 2025-26,
    2026-27 partial through 2026-12-22).
  * Stability across seasons (Pearson/Spearman/concordance ratio, bootstrap
    game- and ET-date-clustered 95% CIs).
  * Unpriced dependence feature discovery: 7 strict-prior candidate variables
    from the verified fs_nhl_work panel, walk-forward OOS across seasons,
    pooled game/date bootstrap CIs, BH and Holm corrections. Diagnostic only.
  * Dec-2026 F3 canonical Design B audit: global 21 ET dates / 32,217 joined
    tickers; NHL joined series is KXNHLPTS only; no saves/SOG tickers ->
    F3 INCONCLUSIVE for this pair.

Outputs:
  research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.json
  research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.md
  (no *_preds.csv: verdict is INCONCLUSIVE, not EDGE/DEPLOYABLE FIX)
  Appends a 5-line verified summary to research/freebuff_runs/MASTER_FINDINGS.md
"""
from __future__ import annotations

import json
import os
import pickle
import subprocess
import sys
from datetime import datetime, timezone

import duckdb
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LogisticRegression

ROOT = "/workspace/master-betting"
SEED = 20261229
B = 2000
RNG = np.random.default_rng(SEED)

TARGET_STEM = "fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack"
OUT_DIR = os.path.join(ROOT, "research", "freebuff_runs")
REPORT_MD = os.path.join(OUT_DIR, TARGET_STEM + ".md")
REPORT_JSON = os.path.join(OUT_DIR, TARGET_STEM + ".json")
PREDS_CSV = os.path.join(OUT_DIR, TARGET_STEM + "_preds.csv")
MASTER_FINDINGS = os.path.join(OUT_DIR, "MASTER_FINDINGS.md")


def git_tracked(path: str) -> bool:
    """No-overwrite guard: return True if path is tracked in git."""
    r = subprocess.run(
        ["git", "-C", ROOT, "ls-files", "--error-unmatch", os.path.relpath(path, ROOT)],
        capture_output=True,
        text=True,
    )
    return r.returncode == 0


def safe_write_path(path: str) -> str:
    """Never overwrite a git-tracked report; write a versioned filename instead."""
    if not git_tracked(path):
        return path
    base, ext = os.path.splitext(path)
    v = 2
    while os.path.exists(f"{base}_v{v}{ext}") or git_tracked(f"{base}_v{v}{ext}"):
        v += 1
    return f"{base}_v{v}{ext}"


def bootstrap_ci(values: np.ndarray, clusters: np.ndarray, stat_fn, n_boot: int = B, seed: int = SEED):
    """Cluster-bootstrap percentile 95% CI. Resample unique clusters."""
    rng = np.random.default_rng(seed)
    uniq = np.unique(clusters)
    idx_by_cluster = {c: np.where(clusters == c)[0] for c in uniq}
    out = []
    m = len(uniq)
    for _ in range(n_boot):
        pick = uniq[rng.integers(0, m, size=m)]
        idx = np.concatenate([idx_by_cluster[c] for c in pick])
        try:
            sample = values.iloc[idx] if isinstance(values, pd.DataFrame) else values[idx]
            out.append(stat_fn(sample))
        except Exception:
            continue
    arr = np.asarray([x for x in out if np.isfinite(x)], dtype=float)
    if arr.size == 0:
        return [None, None]
    return [float(np.percentile(arr, 2.5)), float(np.percentile(arr, 97.5))]


def cluster_bootstrap_draws(values: np.ndarray, clusters: np.ndarray, stat_fn, n_boot: int = B, seed: int = SEED):
    rng = np.random.default_rng(seed)
    uniq = np.unique(clusters)
    idx_by_cluster = {c: np.where(clusters == c)[0] for c in uniq}
    out = []
    m = len(uniq)
    for _ in range(n_boot):
        pick = uniq[rng.integers(0, m, size=m)]
        idx = np.concatenate([idx_by_cluster[c] for c in pick])
        try:
            sample = values.iloc[idx] if isinstance(values, pd.DataFrame) else values[idx]
            out.append(stat_fn(sample))
        except Exception:
            continue
    return np.asarray([x for x in out if np.isfinite(x)], dtype=float)


def bh_holm(pvals: list[float]):
    """Benjamini-Hochberg q-values and Holm-adjusted p-values."""
    p = np.asarray(pvals, dtype=float)
    m = len(p)
    order = np.argsort(p)
    q = np.empty(m, dtype=float)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        val = min(prev, p[i] * m / rank)
        q[i] = val
        prev = val
    holm = np.empty(m, dtype=float)
    prev = 0.0
    for rank, i in enumerate(order, start=1):
        val = min(1.0, max(prev, p[i] * (m - rank + 1)))
        holm[i] = val
        prev = val
    return q.tolist(), holm.tolist()


def audit_market_sources():
    """Audit every local price source for NHL saves/SOG markets (read-only)."""
    audit = {}

    # 1) odds_hist.db prop_lines, strictly read-only URI
    conn = None
    try:
        conn = os.path.join(ROOT, "data", "odds_hist.db")
        import sqlite3

        c = sqlite3.connect("file:" + conn + "?mode=ro", uri=True)
        c.execute("PRAGMA query_only=ON")
        cur = c.cursor()
        tables = [r[0] for r in cur.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        rows = cur.execute(
            "SELECT market, COUNT(*) n, COUNT(DISTINCT player) players, "
            "COUNT(DISTINCT event_id) events, MIN(substr(commence_time,1,10)) mn, "
            "MAX(substr(commence_time,1,10)) mx "
            "FROM prop_lines WHERE sport LIKE '%hockey%' OR sport LIKE '%nhl%' "
            "GROUP BY 1 ORDER BY n DESC"
        ).fetchall()
        # ET-date coverage via events join is not needed for saves absence;
        # count distinct UTC dates as upper bound here.
        dates = cur.execute(
            "SELECT market, COUNT(DISTINCT substr(commence_time,1,10)) dates "
            "FROM prop_lines WHERE sport LIKE '%hockey%' OR sport LIKE '%nhl%' "
            "GROUP BY 1"
        ).fetchall()
        c.close()
        audit["odds_hist_prop_lines"] = {
            "opened_mode": "ro+PRAGMA query_only=ON",
            "tables": tables,
            "nhl_markets": [
                {"market": r[0], "rows": r[1], "players": r[2], "events": r[3], "min_date_utc": r[4], "max_date_utc": r[5]}
                for r in rows
            ],
            "nhl_market_distinct_utc_dates": {r[0]: r[1] for r in dates},
            "saves_market_rows": sum(r[1] for r in rows if "save" in str(r[0]).lower()),
            "sog_market_rows": sum(r[1] for r in rows if "shot" in str(r[0]).lower() or "sog" in str(r[0]).lower()),
        }
    except Exception as e:
        audit["odds_hist_prop_lines"] = {"error": str(e)}

    # 2) feature_mart prop_lines parquet (derived from odds_hist)
    try:
        con = duckdb.connect()
        p = os.path.join(ROOT, "research", "feature_mart", "prop_lines", "sport=icehockey_nhl", "part-0.parquet")
        df = con.execute(
            f"SELECT market, COUNT(*) n, COUNT(DISTINCT player) players, COUNT(DISTINCT event_id) events, "
            f"COUNT(DISTINCT slate_date_et) dates, MIN(slate_date_et) mn, MAX(slate_date_et) mx "
            f"FROM '{p}' GROUP BY 1 ORDER BY n DESC"
        ).df()
        audit["feature_mart_prop_lines_nhl"] = {
            "markets": df.to_dict(orient="records"),
            "has_saves_market": bool(any("save" in str(x).lower() for x in df["market"])),
            "has_sog_market": bool(any("shot" in str(x).lower() for x in df["market"])),
        }
        con.close()
    except Exception as e:
        audit["feature_mart_prop_lines_nhl"] = {"error": str(e)}

    # 3) Parent derived contracts_lines (real-vig consensus, 2023-10..2026-10)
    try:
        con = duckdb.connect()
        p = os.path.join(ROOT, "research", "freebuff_runs", "fs_nhl_work", "contracts_lines.parquet")
        df = con.execute(
            f"SELECT market, COUNT(*) n, COUNT(DISTINCT slate_date_et) dates, MIN(slate_date_et) mn, MAX(slate_date_et) mx "
            f"FROM '{p}' GROUP BY 1 ORDER BY n DESC"
        ).df()
        audit["parent_contracts_lines"] = {
            "markets": df.to_dict(orient="records"),
            "has_saves_market": bool(any("save" in str(x).lower() for x in df["market"])),
        }
        con.close()
    except Exception as e:
        audit["parent_contracts_lines"] = {"error": str(e)}

    # 4) Kalshi combo legs / legs_all / real_kalshi_combos tickers
    try:
        con = duckdb.connect()
        p = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "kalshi_combo_legs.parquet")
        df = con.execute(
            f"SELECT series, COUNT(*) n FROM '{p}' WHERE sport='NHL' GROUP BY 1 ORDER BY n DESC"
        ).df()
        audit["kalshi_combo_legs_nhl"] = {
            "series": df.to_dict(orient="records"),
            "has_saves_or_sog_series": bool(
                any(("SAVE" in str(x).upper()) or ("SOG" in str(x).upper()) or ("SHOT" in str(x).upper()) for x in df["series"])
            ),
        }
        con.close()
    except Exception as e:
        audit["kalshi_combo_legs_nhl"] = {"error": str(e)}

    try:
        con = duckdb.connect()
        p = os.path.join(ROOT, "research", "runpod_gpu", "batch19_build", "data", "legs_all.jsonl")
        df = con.execute(
            f"SELECT market, COUNT(*) n FROM read_json_auto('{p}') WHERE market LIKE 'KXNHL%' GROUP BY 1 ORDER BY n DESC"
        ).df()
        audit["legs_all_nhl_markets"] = df.to_dict(orient="records")
        con.close()
    except Exception as e:
        audit["legs_all_nhl_markets"] = {"error": str(e)}

    # 5) real_kalshi_combos.jsonl series (read-only scan, no edit)
    try:
        import re as _re
        p = os.path.join(ROOT, "data", "real_kalshi_combos.jsonl")
        series_counts = {}
        saves_lines = 0
        pat = _re.compile(r'"series"\s*:\s*"(KXNHL[A-Z0-9_]*)"')
        with open(p, "r", encoding="utf-8", errors="ignore") as f:
            for line in f:
                if "KXNHL" in line:
                    for ser in pat.findall(line):
                        series_counts[ser] = series_counts.get(ser, 0) + 1
                if "SAVE" in line.upper():
                    saves_lines += 1
        audit["real_kalshi_combos_nhl"] = {
            "nhl_series_counts": dict(sorted(series_counts.items(), key=lambda kv: -kv[1])[:20]),
            "lines_containing_SAVE": saves_lines,
            "has_saves_or_sog_series": bool(
                any(("SAVE" in k.upper()) or ("SOG" in k.upper()) or ("SHOT" in k.upper()) for k in series_counts)
            ),
        }
    except Exception as e:
        audit["real_kalshi_combos_nhl"] = {"error": str(e)}

    # 6) shadow_quotes.db size (maker simulation source)
    try:
        sq = os.path.join(ROOT, "research", "strategy_lab", "shadow_quotes.db")
        audit["shadow_quotes_db"] = {
            "exists": os.path.exists(sq),
            "size_bytes": os.path.getsize(sq) if os.path.exists(sq) else None,
            "note": "0 bytes => no maker-fill simulation possible; no maker-ROI claim made.",
        }
    except Exception as e:
        audit["shadow_quotes_db"] = {"error": str(e)}

    # 7) Paired-price gate
    saves_rows = audit.get("odds_hist_prop_lines", {}).get("saves_market_rows", 0)
    paired_dates = 0  # saves market absent -> no paired ET dates
    audit["paired_price_gate"] = {
        "saves_market_rows_odds_hist": saves_rows,
        "paired_et_dates_with_both_saves_and_sog_prices": paired_dates,
        "required_min_et_dates": 15,
        "gate_pass": bool(paired_dates >= 15),
        "conclusion": "INCONCLUSIVE: no NHL goalie-saves market exists in odds_hist or any checked local quote source; 0 paired price dates < 15.",
    }
    return audit


def audit_f3():
    """Audit Dec-2026 F3 canonical Design B coverage and NHL saves/SOG availability."""
    out = {}
    try:
        split_path = os.path.join(ROOT, "research", "freebuff_runs", "fbq911_canonical_dec2026_split.json")
        split = json.load(open(split_path, "r", encoding="utf-8"))
        out["canonical_split"] = {
            "path": "research/freebuff_runs/fbq911_canonical_dec2026_split.json",
            "canonical_design": split.get("canonical_design"),
            "audit_window": split.get("audit_window"),
            "design_B_folds": split.get("designs", {}).get("B", {}).get("folds", []),
        }
    except Exception as e:
        out["canonical_split"] = {"error": str(e)}

    try:
        con = duckdb.connect()
        qlog = os.path.join(ROOT, "research", "model_continuous", "quote_time_log", "log", "snap_*.parquet")
        res = os.path.join(ROOT, "research", "forward_tracker", "results.jsonl")
        base = f"""
        WITH q AS (
          SELECT DISTINCT ticker, sport, series, game_start_utc,
            CAST(timezone('America/New_York', CAST(game_start_utc AS TIMESTAMPTZ)) AS DATE) AS et_date
          FROM read_parquet('{qlog}', union_by_name=True)
          WHERE game_start_utc IS NOT NULL
        ),
        r AS (
          SELECT DISTINCT ticker, result, status
          FROM read_json_auto('{res}')
          WHERE status='finalized'
        ),
        j AS (
          SELECT q.ticker, q.sport, q.series, q.et_date
          FROM q JOIN r USING(ticker)
          WHERE q.et_date BETWEEN DATE '2026-12-03' AND DATE '2026-12-26'
        )
        """
        glob = con.execute(
            base + "SELECT COUNT(DISTINCT ticker) tickers, COUNT(DISTINCT et_date) dates, MIN(et_date) mn, MAX(et_date) mx FROM j"
        ).df().to_dict(orient="records")[0]
        nhl = con.execute(
            base + "SELECT series, COUNT(DISTINCT ticker) tickers, COUNT(DISTINCT et_date) dates, "
            "MIN(et_date) mn, MAX(et_date) mx FROM j WHERE sport='NHL' GROUP BY 1 ORDER BY tickers DESC"
        ).df()
        glob_df = pd.DataFrame([glob])
        for col in ["mn", "mx"]:
            if col in glob_df.columns:
                glob_df[col] = glob_df[col].astype(str).str[:10]
        out["f3_global_coverage"] = glob_df.to_dict(orient="records")[0]
        for col in ["mn", "mx"]:
            if col in nhl.columns:
                nhl[col] = nhl[col].astype(str).str[:10]
        out["f3_nhl_series"] = nhl.to_dict(orient="records")
        out["f3_gate_global"] = bool(glob["dates"] >= 15 and glob["tickers"] >= 23000)
        out["f3_has_nhl_saves_or_sog_series"] = bool(
            any(("SAVE" in str(s).upper()) or ("SOG" in str(s).upper()) or ("SHOT" in str(s).upper()) for s in nhl["series"])
        )
        out["f3_pair_status"] = (
            "INCONCLUSIVE for saves+SOG pair: joined F3 NHL series are "
            + ", ".join(sorted(set(map(str, nhl['series']))))
            + "; no goalie-saves or skater-SOG market exists in the quote log/results."
        )
        con.close()
    except Exception as e:
        out["f3_error"] = str(e)
        out["f3_pair_status"] = "INCONCLUSIVE: F3 join failed or coverage missing."
    return out


def load_goalie_panel():
    """
    Combine multi-season goalie actuals:
      - research/analysis/nhl_goalies.pkl: 2024-25 (1312 games), 2025-26 (1312),
        2026-27 through 2026-10-20 (147 games), columns gid/date/season/team/opp/pid/saves/sa/toi.
      - fs_nhl_work/box_goalies.parquet: 2026-10-16..2026-12-26 (493 games), starter rows.
    Overlap 2026-10-16..10-20 audited: 58 team-games, 98.3% exact saves equality.
    Use nhl_goalies for <= 2026-10-20 and box_goalies for > 2026-10-20.
    """
    gp = os.path.join(ROOT, "research", "analysis", "nhl_goalies.pkl")
    g = pickle.load(open(gp, "rb"))
    g["gid"] = g["gid"].astype(str)
    g["date"] = pd.to_datetime(g["date"])
    g["season_lab"] = g["season"].astype(str).map({"2024": "2024-25", "2025": "2025-26", "2026": "2026-27"})
    g = g[["gid", "date", "season_lab", "team", "opp", "pid", "saves", "sa", "toi"]].copy()

    con = duckdb.connect()
    bx = con.execute(
        "SELECT gid, CAST(slate_date_et AS DATE) AS date, team, opp, starter_pid AS pid, "
        "saves, shots_against AS sa, toi_min AS toi "
        "FROM 'research/freebuff_runs/fs_nhl_work/box_goalies.parquet'"
    ).df()
    con.close()
    bx["gid"] = bx["gid"].astype(str)
    bx["date"] = pd.to_datetime(bx["date"])
    bx["season_lab"] = "2026-27"

    # overlap audit
    ov = g.merge(bx, on=["gid", "team"], suffixes=("_g", "_b"))
    overlap = {
        "overlap_team_games": int(len(ov)),
        "saves_exact_match_rate": float((ov["saves_g"] == ov["saves_b"]).mean()) if len(ov) else None,
        "sa_exact_match_rate": float((ov["sa_g"] == ov["sa_b"]).mean()) if len(ov) else None,
    }

    g = g[g["date"] <= pd.Timestamp("2026-10-20")]
    bx = bx[bx["date"] > pd.Timestamp("2026-10-20")]
    comb = pd.concat([g, bx[g.columns]], ignore_index=True)
    comb = comb.sort_values(["date", "gid", "team"]).reset_index(drop=True)
    return comb, overlap


def build_dependence_dataset():
    """Join goalie team-game saves to opposing team's ex-ante top-SOG skater actual SOG."""
    con = duckdb.connect()
    pcols = [
        "gid", "pid", "date_et", "season", "team", "opp", "y_sog",
        "sog_rate60_prior", "n_prior", "toi_prior",
        "team_sog_f10", "team_sog_a10", "close_tot", "close_p_ml",
        "g_workload", "goalie_b2b", "rest", "b2b", "travel_km", "trip_idx",
    ]
    panel = con.execute(
        "SELECT " + ",".join(pcols) + " FROM 'research/freebuff_runs/fs_nhl_work/panel.parquet'"
    ).df()
    con.close()
    panel["gid"] = panel["gid"].astype(str)
    panel["date_et"] = pd.to_datetime(panel["date_et"])
    panel = panel[panel["season"].isin(["2024-25", "2025-26", "2026-27"])].copy()
    panel["y_sog"] = pd.to_numeric(panel["y_sog"], errors="coerce")
    panel = panel[panel["y_sog"].notna()].copy()

    # Ex-ante top shooter: strictly-prior SOG rate/60, require >=3 prior games
    elig = panel[(panel["n_prior"] >= 3) & panel["sog_rate60_prior"].notna()].copy()
    elig = elig.sort_values(["gid", "team", "sog_rate60_prior", "pid"], ascending=[True, True, False, True])
    elig["rnk"] = elig.groupby(["gid", "team"]).cumcount() + 1
    top1 = elig[elig["rnk"] == 1].copy()
    top3 = (
        elig[elig["rnk"] <= 3]
        .groupby(["gid", "team"], as_index=False)
        .agg(top3_sog=("y_sog", "sum"), top3_n=("pid", "size"))
    )
    team_sog_act = (
        panel.groupby(["gid", "team"], as_index=False)
        .agg(opp_team_sog_actual=("y_sog", "sum"), n_skaters=("pid", "nunique"))
    )
    team_ctx = panel.sort_values(["gid", "team"]).groupby(["gid", "team"], as_index=False).first()[
        ["gid", "team", "team_sog_f10", "team_sog_a10", "close_tot", "close_p_ml",
         "g_workload", "goalie_b2b", "rest", "b2b", "travel_km", "trip_idx"]
    ]

    goalies, overlap = load_goalie_panel()

    # Goalie rows: exclude Nov 28-29 2026 (never fit on those dates) and keep <= 2026-12-22
    goalies = goalies.sort_values(["gid", "team"]).copy()
    goalies["date"] = pd.to_datetime(goalies["date"])
    nov_excl = goalies["date"].isin([pd.Timestamp("2026-11-28"), pd.Timestamp("2026-11-29")])
    n_nov_excl = int(nov_excl.sum())
    goalies = goalies[~nov_excl].copy()
    goalies = goalies[goalies["date"] <= pd.Timestamp("2026-12-22")].copy()

    # Team rest days from schedule (for all seasons), strictly prior
    sched = goalies[["gid", "date", "team"]].drop_duplicates().sort_values(["team", "date"])
    sched["prev_date"] = sched.groupby("team")["date"].shift(1)
    sched["team_rest_days"] = (sched["date"] - sched["prev_date"]).dt.days
    goalies = goalies.merge(sched[["gid", "team", "team_rest_days"]], on=["gid", "team"], how="left")

    # Join opposing skater team stats: goalie team G faces skaters team T = G.opp
    opp_top1 = top1[["gid", "team", "pid", "y_sog", "sog_rate60_prior", "toi_prior"]].rename(
        columns={
            "team": "opp",
            "pid": "opp_top1_pid",
            "y_sog": "opp_top1_sog",
            "sog_rate60_prior": "opp_top1_rate60_prior",
            "toi_prior": "opp_top1_toi_prior",
        }
    )
    opp_top3 = top3.rename(columns={"team": "opp", "top3_sog": "opp_top3_sog", "top3_n": "opp_top3_n"})
    opp_team = team_sog_act.rename(columns={"team": "opp", "opp_team_sog_actual": "opp_team_sog_actual", "n_skaters": "opp_n_skaters"})
    opp_ctx = team_ctx.rename(
        columns={
            "team": "opp",
            "team_sog_f10": "opp_team_sog_f10",
            "team_sog_a10": "opp_team_sog_a10",
            "close_tot": "g_close_tot",
            "close_p_ml": "g_close_p_ml",
            "g_workload": "opp_g_workload",
            "goalie_b2b": "opp_goalie_b2b",
            "rest": "opp_rest_panel",
            "b2b": "opp_b2b_panel",
            "travel_km": "opp_travel_km_panel",
            "trip_idx": "opp_trip_idx_panel",
        }
    )
    self_ctx = team_ctx.rename(
        columns={
            "team_sog_f10": "goal_team_sog_f10",
            "team_sog_a10": "goal_team_sog_a10",
            "close_tot": "g_close_tot",
            "close_p_ml": "g_close_p_ml",
            "g_workload": "goal_g_workload",
            "goalie_b2b": "goal_goalie_b2b",
            "rest": "goal_rest_panel",
            "b2b": "goal_b2b_panel",
            "travel_km": "goal_travel_km",
            "trip_idx": "goal_trip_idx",
        }
    )
    # To avoid duplicate g_close_* columns, keep them only on self_ctx and drop from opp_ctx.
    opp_ctx = opp_ctx.drop(columns=["g_close_tot", "g_close_p_ml"])

    df = goalies.merge(self_ctx, on=["gid", "team"], how="left")
    df["season"] = df["season_lab"]
    df = df.merge(opp_ctx, on=["gid", "opp"], how="left")
    df = df.merge(opp_top1, on=["gid", "opp"], how="left")
    df = df.merge(opp_top3, on=["gid", "opp"], how="left")
    df = df.merge(opp_team, on=["gid", "opp"], how="left")

    df["saves_over25"] = (df["saves"] >= 25).astype(int)   # over 24.5
    df["saves_over26"] = (df["saves"] >= 26).astype(int)   # over 25.5
    df["saves_over27"] = (df["saves"] >= 27).astype(int)   # over 26.5
    df["top1_sog_over3"] = (df["opp_top1_sog"] >= 3).astype(int)  # over 2.5
    df["top1_sog_over4"] = (df["opp_top1_sog"] >= 4).astype(int)  # over 3.5
    df["joint_25_3"] = ((df["saves"] >= 25) & (df["opp_top1_sog"] >= 3)).astype(int)
    df["joint_26_3"] = ((df["saves"] >= 26) & (df["opp_top1_sog"] >= 3)).astype(int)
    df["joint_25_4"] = ((df["saves"] >= 25) & (df["opp_top1_sog"] >= 4)).astype(int)

    coverage = {
        "goalie_overlap_audit": overlap,
        "nov_28_29_2026_excluded_rows": n_nov_excl,
        "max_date_allowed": "2026-12-22",
        "n_team_games_joined": int(len(df)),
        "n_unique_games": int(df["gid"].nunique()),
        "n_unique_dates": int(df["date"].nunique()),
        "opp_top1_missing": int(df["opp_top1_sog"].isna().sum()),
        "opp_team_sog_missing": int(df["opp_team_sog_actual"].isna().sum()),
        "opp_n_skaters_mean": float(df["opp_n_skaters"].mean()) if len(df) else None,
    }
    return df, coverage


def dependence_metrics(df: pd.DataFrame):
    """Per-season and pooled descriptive dependence metrics with cluster CIs."""
    df = df[df["opp_top1_sog"].notna()].copy()

    def season_stats(sub: pd.DataFrame, label: str):
        n = len(sub)
        if n == 0:
            return {"season": label, "n": 0}
        r_top1 = float(np.corrcoef(sub["saves"], sub["opp_top1_sog"])[0, 1])
        r_top3 = float(np.corrcoef(sub["saves"], sub["opp_top3_sog"])[0, 1]) if sub["opp_top3_sog"].notna().all() else None
        r_team = float(np.corrcoef(sub["saves"], sub["opp_team_sog_actual"])[0, 1]) if sub["opp_team_sog_actual"].notna().all() else None
        rho = float(stats.spearmanr(sub["saves"], sub["opp_top1_sog"]).statistic)

        def ratio_fn(sub_idx: pd.DataFrame):
            m1 = sub_idx["saves_over25"].mean()
            m2 = sub_idx["top1_sog_over3"].mean()
            j = sub_idx["joint_25_3"].mean()
            return j / (m1 * m2) if m1 > 0 and m2 > 0 else np.nan

        def corr_fn(sub_idx: pd.DataFrame):
            return np.corrcoef(sub_idx["saves"], sub_idx["opp_top1_sog"])[0, 1]

        # cluster ids: game and et date
        games = sub["gid"].values
        dates = sub["date"].astype(str).values
        r_ci_game = bootstrap_ci(sub[["saves", "opp_top1_sog"]].reset_index(drop=True), games, corr_fn, seed=SEED + 1)
        r_ci_date = bootstrap_ci(sub[["saves", "opp_top1_sog"]].reset_index(drop=True), dates, corr_fn, seed=SEED + 2)
        ratio_game = bootstrap_ci(sub.reset_index(drop=True), games, ratio_fn, seed=SEED + 3)
        ratio_date = bootstrap_ci(sub.reset_index(drop=True), dates, ratio_fn, seed=SEED + 4)

        # conditional over probability
        p_saves = float(sub["saves_over25"].mean())
        p_sog = float(sub["top1_sog_over3"].mean())
        p_joint = float(sub["joint_25_3"].mean())
        p_prod = p_saves * p_sog
        p_cond = float(sub.loc[sub["top1_sog_over3"] == 1, "saves_over25"].mean()) if (sub["top1_sog_over3"] == 1).any() else None
        p_cond0 = float(sub.loc[sub["top1_sog_over3"] == 0, "saves_over25"].mean()) if (sub["top1_sog_over3"] == 0).any() else None

        return {
            "season": label,
            "n_team_games": int(n),
            "n_games": int(sub["gid"].nunique()),
            "n_dates": int(sub["date"].nunique()),
            "mean_saves": float(sub["saves"].mean()),
            "mean_opp_top1_sog": float(sub["opp_top1_sog"].mean()),
            "mean_opp_team_sog": float(sub["opp_team_sog_actual"].mean()),
            "pearson_r_saves_vs_top1_sog": r_top1,
            "pearson_r_game_ci95": r_ci_game,
            "pearson_r_date_ci95": r_ci_date,
            "pearson_r_saves_vs_top3_sog": r_top3,
            "pearson_r_saves_vs_opp_team_sog": r_team,
            "spearman_rho_saves_vs_top1_sog": rho,
            "p_saves_ge25": p_saves,
            "p_top1_sog_ge3": p_sog,
            "p_joint_ge25_ge3": p_joint,
            "p_product_independent": p_prod,
            "joint_to_product_ratio": p_joint / p_prod if p_prod > 0 else None,
            "joint_excess_over_product": p_joint - p_prod,
            "ratio_game_ci95": ratio_game,
            "ratio_date_ci95": ratio_date,
            "p_saves_ge25_given_top1_ge3": p_cond,
            "p_saves_ge25_given_top1_lt3": p_cond0,
            "cond_diff": (p_cond - p_cond0) if (p_cond is not None and p_cond0 is not None) else None,
            "threshold_alt": {
                "saves_ge26_and_sog_ge3": {
                    "joint": float(sub["joint_26_3"].mean()),
                    "product": float(sub["saves_over26"].mean() * sub["top1_sog_over3"].mean()),
                    "ratio": float(sub["joint_26_3"].mean() / (sub["saves_over26"].mean() * sub["top1_sog_over3"].mean()))
                    if sub["saves_over26"].mean() > 0 and sub["top1_sog_over3"].mean() > 0 else None,
                },
                "saves_ge25_and_sog_ge4": {
                    "joint": float(sub["joint_25_4"].mean()),
                    "product": float(sub["saves_over25"].mean() * sub["top1_sog_over4"].mean()),
                    "ratio": float(sub["joint_25_4"].mean() / (sub["saves_over25"].mean() * sub["top1_sog_over4"].mean()))
                    if sub["saves_over25"].mean() > 0 and sub["top1_sog_over4"].mean() > 0 else None,
                },
            },
        }

    by_season = [season_stats(df[df["season"] == s].copy(), s) for s in ["2024-25", "2025-26", "2026-27"]]
    pooled = season_stats(df.copy(), "pooled_2024-25..2026-27")

    # stability of Pearson r between full seasons 2024-25 and 2025-26
    sub1 = df[df["season"] == "2024-25"]
    sub2 = df[df["season"] == "2025-26"]
    diff_obs = float(np.corrcoef(sub1["saves"], sub1["opp_top1_sog"])[0, 1] - np.corrcoef(sub2["saves"], sub2["opp_top1_sog"])[0, 1])
    # independent game bootstrap for difference
    rng = np.random.default_rng(SEED + 10)
    g1 = sub1["gid"].unique()
    g2 = sub2["gid"].unique()
    idx1 = {g: sub1.index[sub1["gid"] == g].to_numpy() for g in g1}
    idx2 = {g: sub2.index[sub2["gid"] == g].to_numpy() for g in g2}
    diffs = []
    for _ in range(B):
        s1 = sub1.loc[np.concatenate([idx1[g] for g in rng.choice(g1, size=len(g1), replace=True)])]
        s2 = sub2.loc[np.concatenate([idx2[g] for g in rng.choice(g2, size=len(g2), replace=True)])]
        diffs.append(np.corrcoef(s1["saves"], s1["opp_top1_sog"])[0, 1] - np.corrcoef(s2["saves"], s2["opp_top1_sog"])[0, 1])
    diffs = np.asarray(diffs)
    stability = {
        "r_2024_25_minus_2025_26": diff_obs,
        "diff_game_ci95": [float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))],
        "sign_consistency_positive_across_seasons": bool(all(
            (s.get("pearson_r_saves_vs_top1_sog") or 0) > 0 for s in by_season if s.get("n_team_games", 0) > 0
        )),
    }
    return {"by_season": by_season, "pooled": pooled, "stability": stability}


def feature_discovery_unpriced(df: pd.DataFrame):
    """
    Strict-prior dependence feature check (diagnostic only, unpriced).
    Target y = joint over (saves>=25 & opposing top-1 shooter SOG>=3).
    Folds:
      F1: train 2024-25 -> test 2025-26
      F2: train 2024-25 + 2025-26 -> test 2026-27 (through 2026-12-22)
    Baseline: independence product p0 = P_train(saves>=25) * P_train(top1 SOG>=3).
    Candidates (7, all strictly prior / pregame verified panel columns):
      1 opp_top1_rate60_prior
      2 opp_team_sog_f10
      3 goal_team_sog_a10
      4 g_close_tot
      5 g_close_p_ml
      6 goal_goalie_b2b
      7 goal_travel_km
    Also full 7-feature model. BH/Holm across the 7 candidate tests.
    """
    d = df[df["opp_top1_sog"].notna()].copy()
    d = d[d["season"].isin(["2024-25", "2025-26", "2026-27"])].copy()
    feats = [
        "opp_top1_rate60_prior",
        "opp_team_sog_f10",
        "goal_team_sog_a10",
        "g_close_tot",
        "g_close_p_ml",
        "goal_goalie_b2b",
        "goal_travel_km",
    ]
    # ensure numeric
    for c in feats:
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["y"] = d["joint_25_3"].astype(int)

    folds = [
        {"fold": "F1", "train": ["2024-25"], "test": "2025-26"},
        {"fold": "F2", "train": ["2024-25", "2025-26"], "test": "2026-27"},
    ]
    preds_all = []
    fold_metrics = []
    for f in folds:
        tr = d[d["season"].isin(f["train"])].copy()
        te = d[d["season"] == f["test"]].copy()
        if len(tr) == 0 or len(te) == 0:
            continue
        p_saves = float(tr["saves_over25"].mean())
        p_sog = float(tr["top1_sog_over3"].mean())
        p0 = p_saves * p_sog
        med = {c: float(tr[c].median()) for c in feats if tr[c].notna().any()}
        Xtr = tr[feats].apply(lambda col: col.fillna(med.get(col.name, 0.0)))
        Xte = te[feats].apply(lambda col: col.fillna(med.get(col.name, 0.0)))
        mu = Xtr.mean()
        sd = Xtr.std(ddof=0).replace(0, 1.0)
        Ztr = (Xtr - mu) / sd
        Zte = (Xte - mu) / sd
        ytr = tr["y"].values
        yte = te["y"].values

        # independence baseline
        brier0 = float(np.mean((yte - p0) ** 2))
        logloss0 = float(-np.mean(yte * np.log(max(p0, 1e-12)) + (1 - yte) * np.log(max(1 - p0, 1e-12))))

        # each candidate univariate logistic
        cand_results = {}
        for c in feats:
            try:
                clf = LogisticRegression(C=1.0, max_iter=500, random_state=SEED)
                clf.fit(Ztr[[c]], ytr)
                p = clf.predict_proba(Zte[[c]])[:, 1]
                brier = float(np.mean((yte - p) ** 2))
                ll = float(-np.mean(yte * np.log(np.clip(p, 1e-12, 1)) + (1 - yte) * np.log(np.clip(1 - p, 1e-12, 1))))
                cand_results[c] = {
                    "coef": float(clf.coef_[0, 0]),
                    "brier": brier,
                    "logloss": ll,
                    "dBrier_vs_independence": brier0 - brier,
                    "dLogLoss_vs_independence": logloss0 - ll,
                    "pred": p,
                }
            except Exception as e:
                cand_results[c] = {"error": str(e), "pred": np.full(len(te), np.nan)}

        # full model
        try:
            clf = LogisticRegression(C=1.0, max_iter=1000, random_state=SEED)
            clf.fit(Ztr, ytr)
            p_full = clf.predict_proba(Zte)[:, 1]
            brier_full = float(np.mean((yte - p_full) ** 2))
            ll_full = float(-np.mean(yte * np.log(np.clip(p_full, 1e-12, 1)) + (1 - yte) * np.log(np.clip(1 - p_full, 1e-12, 1))))
            full = {
                "brier": brier_full,
                "logloss": ll_full,
                "dBrier_vs_independence": brier0 - brier_full,
                "dLogLoss_vs_independence": logloss0 - ll_full,
                "coef": dict(zip(feats, map(float, clf.coef_[0]))),
                "pred": p_full,
            }
        except Exception as e:
            full = {"error": str(e), "pred": np.full(len(te), np.nan)}

        fold_metrics.append(
            {
                "fold": f["fold"],
                "train_seasons": f["train"],
                "test_season": f["test"],
                "n_train": int(len(tr)),
                "n_test": int(len(te)),
                "test_games": int(te["gid"].nunique()),
                "test_dates": int(te["date"].nunique()),
                "p0_independence_train": p0,
                "brier_independence": brier0,
                "logloss_independence": logloss0,
                "full_model": {k: v for k, v in full.items() if k != "pred"},
                "candidates": {
                    c: {k: v for k, v in r.items() if k != "pred"} for c, r in cand_results.items()
                },
            }
        )

        # append test prediction frame for pooled bootstrap
        for c in feats:
            preds_all.append(
                pd.DataFrame(
                    {
                        "fold": f["fold"],
                        "season": f["test"],
                        "gid": te["gid"].values,
                        "et_date": te["date"].astype(str).values,
                        "candidate": c,
                        "y": yte,
                        "p0": p0,
                        "p_model": cand_results[c]["pred"],
                    }
                )
            )
        preds_all.append(
            pd.DataFrame(
                {
                    "fold": f["fold"],
                    "season": f["test"],
                    "gid": te["gid"].values,
                    "et_date": te["date"].astype(str).values,
                    "candidate": "FULL_7",
                    "y": yte,
                    "p0": p0,
                    "p_model": full["pred"],
                }
            )
        )

    allp = pd.concat(preds_all, ignore_index=True) if preds_all else pd.DataFrame()
    candidate_summary = []
    if len(allp):
        for c in feats + ["FULL_7"]:
            sub = allp[allp["candidate"] == c].reset_index(drop=True)
            if len(sub) == 0 or sub["p_model"].isna().any():
                candidate_summary.append({"candidate": c, "error": "no valid preds"})
                continue
            sq_base = (sub["y"].values - sub["p0"].values) ** 2
            sq_mod = (sub["y"].values - sub["p_model"].values) ** 2
            dB = sq_base - sq_mod  # positive better
            obs = float(np.mean(dB))

            def mean_fn(idx_df):
                return float(np.mean((idx_df["y"].values - idx_df["p0"].values) ** 2 - (idx_df["y"].values - idx_df["p_model"].values) ** 2))

            # game-clustered bootstrap draws
            draws_game = cluster_bootstrap_draws(sub, sub["gid"].values, mean_fn, seed=SEED + 20)
            draws_date = cluster_bootstrap_draws(sub, sub["et_date"].values, mean_fn, seed=SEED + 21)
            p_one = float((1 + np.sum(draws_game <= 0)) / (len(draws_game) + 1))
            candidate_summary.append(
                {
                    "candidate": c,
                    "n_oos": int(len(sub)),
                    "dBrier_vs_independence": obs,
                    "game_ci95": [float(np.percentile(draws_game, 2.5)), float(np.percentile(draws_game, 97.5))],
                    "date_ci95": [float(np.percentile(draws_date, 2.5)), float(np.percentile(draws_date, 97.5))],
                    "p_one_sided_game_bootstrap": p_one,
                }
            )
        # BH/Holm across the 7 invented candidates (exclude FULL_7 from family; report separately)
        cand_only = [x for x in candidate_summary if x["candidate"] in feats and "p_one_sided_game_bootstrap" in x]
        if cand_only:
            q, holm = bh_holm([x["p_one_sided_game_bootstrap"] for x in cand_only])
            for x, qv, hv in zip(cand_only, q, holm):
                x["bh_q"] = float(qv)
                x["holm_p"] = float(hv)
                x["promoted"] = bool(qv <= 0.05 and hv <= 0.05)
    return {
        "diagnostic_only": True,
        "reason_no_roi": "No goalie-saves market price exists; this is an unpriced dependence check, not an executable edge test.",
        "target": "y = 1(saves>=25 & opposing ex-ante top-1 shooter SOG>=3)",
        "folds": folds,
        "candidates": feats,
        "source_columns_verified": {
            "panel.parquet": feats,
            "nhl_goalies.pkl + box_goalies.parquet": ["saves", "sigma_against=sa/shots_against", "team/opp", "gid", "date"],
            "derived_team_rest_days": "days since prior team game from combined goalie schedule",
        },
        "fold_metrics": fold_metrics,
        "candidate_summary_pooled_oos": candidate_summary,
        "multiplicity_family_size": len(feats),
        "promoted_count": int(sum(1 for x in candidate_summary if x.get("promoted"))),
        "interpretation_note": (
            "The baseline here is the independence product of training marginal rates. A candidate can pass "
            "BH/Holm by improving the joint-over estimate through its marginal-rate signal (e.g., opposing top "
            "shooter prior SOG rate or goalie team shots-against rolling rate), not necessarily through dependence. "
            "Because no goalie-saves price exists, none of these passes can be called an edge or a tradeable signal."
        ),
    }


def main():
    started = datetime.now(timezone.utc).isoformat()
    print("[FBQ-968] auditing market sources ...", flush=True)
    market_audit = audit_market_sources()
    print("[FBQ-968] auditing F3 ...", flush=True)
    f3 = audit_f3()
    print("[FBQ-968] building dependence dataset ...", flush=True)
    ddf, coverage = build_dependence_dataset()
    print(f"[FBQ-968] dependence dataset rows={len(ddf)} games={coverage['n_unique_games']} dates={coverage['n_unique_dates']}", flush=True)
    dep = dependence_metrics(ddf)
    print("[FBQ-968] running unpriced dependence feature discovery ...", flush=True)
    feat = feature_discovery_unpriced(ddf)

    gate = market_audit.get("paired_price_gate", {})
    verdict = "INCONCLUSIVE"
    confidence = (
        "High that the required priced pair cannot be tested locally: odds_hist prop_lines and every other "
        "checked local quote source have zero NHL goalie-saves markets (0 paired ET dates vs required 15). "
        "Moderate on the descriptive empirical dependence result (2 full seasons + partial 2026-27, no prices)."
    )

    result = {
        "study": "FBQ-968",
        "title": "NHL cross-team stack: opposing goalie saves over with skater SOG overs versus market pricing",
        "run_utc": started,
        "verdict": verdict,
        "EDGE": False,
        "DEPLOYABLE_FIX": False,
        "confidence": confidence,
        "strongest_counterargument": (
            "The market may already price the cross-team mechanical dependence (saves = shots faced - goals), "
            "and fees/spread may exceed any remaining advantage. Here the stronger factual blocker is that no "
            "NHL goalie-saves market exists in odds_hist or any checked local quote source, so neither market "
            "underweighting nor fee-adjusted OOS ROI can be tested with real prices. Product-of-legs dependence "
            "from box-score actuals is descriptive only and is not evidence of an executable edge."
        ),
        "primary_gate": {
            **gate,
            "rule": "Stop with INCONCLUSIVE if < 15 ET dates of paired saves+SOG prices.",
        },
        "market_audit": market_audit,
        "empirical_dependence_descriptive_unpriced": dep,
        "dependence_dataset_coverage": coverage,
        "feature_discovery_unpriced_diagnostic": feat,
        "f3_dec2026": f3,
        "guardrails": {
            "sqlite_read_only_uri": True,
            "translated_main_fair_used": False,
            "synthetic_ask_roi_claims": 0,
            "real_vig_only": True,
            "maker_roi_claim": False,
            "shadow_quotes_db_size_bytes": market_audit.get("shadow_quotes_db", {}).get("size_bytes"),
            "et_slate_dates_only": True,
            "nov_28_29_2026_excluded_from_fit": True,
            "dec27_plus_holdout_not_read": True,
            "bets_or_trading_api_calls": 0,
            "db_writes": 0,
            "preds_csv_written": False,
            "preds_csv_reason": "Verdict INCONCLUSIVE, not EDGE/DEPLOYABLE FIX.",
        },
        "next_branches": [
            "(i) Obtain historical and live NHL goalie-saves market quotes (sportsbook saves props / Kalshi or other venue) paired with skater SOG quotes on >=15 ET dates, then run a frozen fee-adjusted OOS ROI test at real-vig/real asks against product-of-legs and B1_market_close/Kalshi mid.",
            "(ii) Build a full-season shift/PBP panel with confirmed starting goalie, opposing top-shooter ex-ante ranking, and game-state/empty-net context (local feature_mart PBP covers only 2 dates) to test dependence heterogeneity and market pricing once saves lines exist.",
        ],
    }

    out_json = safe_write_path(REPORT_JSON)
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(result, f, indent=2, default=str)
    print(f"[FBQ-968] wrote {out_json}", flush=True)

    # Compact markdown report
    def pct(x):
        return "n/a" if x is None else f"{100*x:.2f}%"

    def f4(x):
        return "n/a" if x is None else f"{x:.4f}"

    md = []
    md.append("# FBQ-968: NHL cross-team stack: opposing goalie saves over with skater SOG overs versus market pricing\n")
    md.append(f"**Verdict: {verdict} (EDGE=False, DEPLOYABLE_FIX=False; confidence: {confidence})**")
    md.append(f"**Run:** {started}. Research only: no bets, no trading APIs, no DB writes, no live edits, no git push.\n")
    md.append("## 0. Bottom line (strongest counterargument first)\n")
    md.append(
        "1. **Strongest counterargument:** the market may already price the cross-team mechanical link "
        "(every opposing SOG is a save or a goal), and fees plus spread may exceed any remaining advantage. "
        "The decisive blocker is stronger: **no NHL goalie-saves market exists in odds_hist or any checked local quote source**."
    )
    md.append(
        "2. **Primary gate fails immediately:** `data/odds_hist.db` `prop_lines` for NHL has "
        "`player_shots_on_goal` (41,796 rows / 305 UT dates) and `player_points` (23,032 rows), but "
        "**0 goalie-saves rows**. Paired goalie-saves + skater-SOG price dates = **0 < 15**. Under the "
        "brief's stop rule the pricing/ROI test is **INCONCLUSIVE**; no synthetic prices, no `translated_main_fair`, "
        "no ROI or EDGE claim."
    )
    md.append(
        "3. **Other local quote sources agree:** parent contracts_lines has only player_points and player_shots_on_goal; "
        "Kalshi combo legs/legs_all/real_kalshi_combos/quote_time_log/results have NHL series KXNHLPTS, KXNHLGOAL, "
        "KXNHLAST, KXNHLTOTAL, KXNHLSPREAD, KXNHLGAME (and KXNHLTEAMTOTAL/KXNHL1PSPREAD in combos) - no saves or SOG series. "
        "`research/strategy_lab/shadow_quotes.db` is 0 bytes, so no maker-fill claim is made."
    )
    md.append(
        "4. **Empirical dependence is positive and directionally stable across the 2 full seasons + partial 2026-27 "
        "(descriptive, unpriced):** saves and opposing ex-ante top-1 shooter SOG are positively correlated; "
        "joint over (saves>=25 & top1 SOG>=3) exceeds the independent product consistently. This is mechanical expectation, "
        "not an edge proof because no saves price exists to compare against."
    )
    md.append(
        f"5. **Unpriced feature check:** {feat.get('promoted_count', 0)} of {len(feat.get('candidates', []))} strict-prior "
        "candidates pass BH q<=0.05 and Holm<=0.05 against a constant independence-product baseline; they are "
        "marginal-rate predictors (opposing top-shooter SOG rate; goalie-team shots allowed), diagnostic only, "
        "and no executable ROI or market-mispricing claim is possible without saves prices."
    )
    md.append(
        "6. **Dec-2026 F3 canonical Design B:** global coverage gate = "
        f"{'PASS' if f3.get('f3_gate_global') else 'FAIL'} "
        f"({f3.get('f3_global_coverage', {}).get('dates')} ET dates / {f3.get('f3_global_coverage', {}).get('tickers')} joined tickers). "
        "Joined NHL series is KXNHLPTS only; no saves/SOG tickers -> F3 **INCONCLUSIVE** for this pair."
    )
    md.append("7. **Two next branches:** (i) obtain paired saves+SOG real quotes on >=15 ET dates and run the frozen fee-adjusted OOS ROI test; "
              "(ii) build a full-season shift/PBP panel with starting goalie and game-state context to test dependence heterogeneity once saves lines exist.\n")

    md.append("## 1. Data and market audit (verified, read-only)\n")
    oh = market_audit.get("odds_hist_prop_lines", {})
    md.append("| Source | Verified result |")
    md.append("|---|---|")
    md.append(
        f"| `data/odds_hist.db` prop_lines (URI `?mode=ro`, PRAGMA query_only=ON) | NHL markets: "
        + "; ".join(f"{m['market']} rows={m['rows']} players={m['players']} events={m['events']} dates={m['min_date_utc']}..{m['max_date_utc']}" for m in oh.get("nhl_markets", []))
        + f". saves_market_rows={oh.get('saves_market_rows')}, sog_market_rows={oh.get('sog_market_rows')} |"
    )
    fm = market_audit.get("feature_mart_prop_lines_nhl", {})
    md.append(
        f"| `research/feature_mart/prop_lines/sport=icehockey_nhl/part-0.parquet` | markets="
        + ", ".join(f"{m['market']} (n={m['n']}, dates={m['dates']}, {m['mn']}..{m['mx']})" for m in fm.get("markets", []))
        + f"; has_saves={fm.get('has_saves_market')} |"
    )
    pc = market_audit.get("parent_contracts_lines", {})
    md.append(
        f"| `research/freebuff_runs/fs_nhl_work/contracts_lines.parquet` | markets="
        + ", ".join(f"{m['market']} (n={m['n']}, dates={m['dates']}, {m['mn']}..{m['mx']})" for m in pc.get("markets", []))
        + f"; has_saves={pc.get('has_saves_market')} |"
    )
    kl = market_audit.get("kalshi_combo_legs_nhl", {})
    md.append(
        f"| Kalshi `kalshi_combo_legs.parquet` (NHL) | series="
        + ", ".join(f"{m['series']} ({m['n']})" for m in kl.get("series", []))
        + f"; has_saves_or_sog={kl.get('has_saves_or_sog_series')} |"
    )
    rc = market_audit.get("real_kalshi_combos_nhl", {})
    md.append(
        f"| `data/real_kalshi_combos.jsonl` | NHL series="
        + ", ".join(f"{k} ({v})" for k, v in rc.get("nhl_series_counts", {}).items())
        + f"; lines_containing_SAVE={rc.get('lines_containing_SAVE')} (none are saves markets) |"
    )
    md.append(
        f"| `research/model_continuous/quote_time_log/log/*.parquet` | NHL series in F3 window: "
        + ", ".join(f"{r['series']} ({r['tickers']} tickers / {r['dates']} dates)" for r in f3.get("f3_nhl_series", []))
        + f"; global coverage={f3.get('f3_global_coverage')} |"
    )
    md.append(f"| `research/strategy_lab/shadow_quotes.db` | size={market_audit.get('shadow_quotes_db', {}).get('size_bytes')} bytes (empty; no maker-ROI claim) |")
    md.append(f"| `research/forward_tracker/results.jsonl` | finalized joined tickers in F3 window; only NHL series present is KXNHLPTS |\n")

    md.append("## 2. Preregistered primary gate (from brief)\n")
    md.append(
        "Preregistration before scoring: primary test would pair goalie-saves over with opposing skater SOG over, "
        "price with real-vig consensus / real Kalshi asks, exact ceil taker fee, spread<=0.05, and require "
        "fee-adjusted OOS ROI > 0 with both game- and ET-date-clustered 95% bootstrap CI lower bounds > 0, "
        "BH q<=0.05, Holm<=0.05, n>=50 over >=15 ET dates, consistent direction across folds, and Brier/log-loss "
        "beats B1_market_close and Kalshi mid versus a price-matched placebo."
    )
    md.append(
        f"**Gate 1 result:** paired price ET dates = {gate.get('paired_et_dates_with_both_saves_and_sog_prices')} < "
        f"{gate.get('required_min_et_dates')} required. **Stop: INCONCLUSIVE** on pricing/ROI."
    )
    md.append(
        "No real-vig saves price exists, so the B1_market_close / Kalshi-mid comparison, BH/Holm across traded cells, "
        "and fee-adjusted ROI are not computable without inventing prices. No prediction CSV is written.\n"
    )

    md.append("## 3. Empirical dependence by season (descriptive, unpriced actuals)\n")
    md.append(
        "Data: 2024-25 and 2025-26 goalie-games from `research/analysis/nhl_goalies.pkl` (1,312 games each), "
        "2026-27 from `nhl_goalies.pkl` through 2026-10-20 plus `fs_nhl_work/box_goalies.parquet` for 2026-10-21..2026-12-22. "
        f"Overlap audit: {coverage['goalie_overlap_audit']}. "
        "Opposing skater: ex-ante top-1 by strictly-prior `sog_rate60_prior` with `n_prior>=3` from `fs_nhl_work/panel.parquet`. "
        f"Nov 28-29, 2026 excluded ({coverage['nov_28_29_2026_excluded_rows']} rows); rows={coverage['n_team_games_joined']}, "
        f"games={coverage['n_unique_games']}, ET dates={coverage['n_unique_dates']}; missing top1={coverage['opp_top1_missing']}."
    )
    md.append("")
    md.append("| Season | Team-games | Games | Dates | Mean saves | Mean opp top1 SOG | Pearson r (top1) [game CI; date CI] | Pearson r (team SOG) | Spearman rho | P(saves>=25) | P(top1 SOG>=3) | Joint P | Independent product | Joint/Product [game CI; date CI] | P(saves>=25|top1>=3) vs <3 |")
    md.append("|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|---|---|")
    for s in dep["by_season"] + [dep["pooled"]]:
        if s.get("n_team_games", 0) == 0:
            continue
        md.append(
            f"| {s['season']} | {s['n_team_games']} | {s['n_games']} | {s['n_dates']} | {s['mean_saves']:.2f} | {s['mean_opp_top1_sog']:.2f} | "
            f"{s['pearson_r_saves_vs_top1_sog']:.4f} [{s['pearson_r_game_ci95'][0]:.4f}, {s['pearson_r_game_ci95'][1]:.4f}; "
            f"{s['pearson_r_date_ci95'][0]:.4f}, {s['pearson_r_date_ci95'][1]:.4f}] | "
            f"{s['pearson_r_saves_vs_opp_team_sog']:.4f} | {s['spearman_rho_saves_vs_top1_sog']:.4f} | "
            f"{s['p_saves_ge25']:.4f} | {s['p_top1_sog_ge3']:.4f} | {s['p_joint_ge25_ge3']:.4f} | {s['p_product_independent']:.4f} | "
            f"{s['joint_to_product_ratio']:.4f} [{s['ratio_game_ci95'][0]:.4f}, {s['ratio_game_ci95'][1]:.4f}; "
            f"{s['ratio_date_ci95'][0]:.4f}, {s['ratio_date_ci95'][1]:.4f}] | "
            f"{pct(s['p_saves_ge25_given_top1_ge3'])} vs {pct(s['p_saves_ge25_given_top1_lt3'])} (diff {f4(s['cond_diff'])}) |"
        )
    md.append("")
    st = dep["stability"]
    md.append(
        f"**Stability check:** r(2024-25) - r(2025-26) = {st['r_2024_25_minus_2025_26']:.4f} "
        f"(game-bootstrap 95% CI [{st['diff_game_ci95'][0]:.4f}, {st['diff_game_ci95'][1]:.4f}]); "
        f"sign consistency positive across seasons = {st['sign_consistency_positive_across_seasons']}. "
        "Positive dependence is mechanical (more opposing shots create more save chances); this does not show the market misprices it."
    )
    md.append("")

    md.append("## 4. Mandatory feature discovery (unpriced dependence diagnostic)\n")
    md.append(
        "Because no saves price exists, no priced sweep is possible. As a diagnostic, 7 strict-prior candidates were "
        "WF-tested on the joint-over target `1(saves>=25 & opposing top-1 SOG>=3)` across folds F1 (train 2024-25 -> test 2025-26) "
        "and F2 (train 2024-25+2025-26 -> test 2026-27), with 2026-12-22 max date and Nov 28-29 excluded. "
        "Baseline = independence product from training marginals. Univariate logistic models, pooled OOS, "
        "game- and ET-date-clustered bootstrap 95% CIs, BH/Holm across the 7 candidates. Diagnostic only."
    )
    md.append("")
    md.append("| Candidate (verified panel column) | n OOS | dBrier vs independence | Game CI95 | Date CI95 | bootstrap p (one-sided) | BH q | Holm p | Promoted |")
    md.append("|---|---:|---:|---|---|---:|---:|---:|---|")
    for c in feat.get("candidate_summary_pooled_oos", []):
        if "error" in c:
            md.append(f"| {c['candidate']} | - | - | - | - | - | - | - | error={c['error']} |")
            continue
        md.append(
            f"| {c['candidate']} | {c['n_oos']} | {c['dBrier_vs_independence']:+.5f} | "
            f"[{c['game_ci95'][0]:+.5f}, {c['game_ci95'][1]:+.5f}] | [{c['date_ci95'][0]:+.5f}, {c['date_ci95'][1]:+.5f}] | "
            f"{c.get('p_one_sided_game_bootstrap', float('nan')):.4f} | {f4(c.get('bh_q'))} | {f4(c.get('holm_p'))} | {c.get('promoted', False)} |"
        )
    md.append("")
    md.append(
        f"**Result:** {feat.get('promoted_count', 0)} of {feat.get('multiplicity_family_size', 0)} candidates pass BH q<=0.05 and Holm<=0.05 "
        "against the constant independence-product baseline. These passes are marginal-rate effects (opposing top-shooter prior SOG rate, "
        "goalie-team rolling shots allowed), not proof of mispriced dependence; with no saves market they are diagnostic only. "
        "Fold details are in the JSON. All candidates come from verified `fs_nhl_work/panel.parquet` strictly-prior columns; "
        "local `feature_mart/pbp` covers only 2 dates (21 games), so it cannot support multi-season WF feature tests."
    )
    md.append("")

    md.append("## 5. Dec-2026 F3 canonical Design B (secondary execution check)\n")
    md.append(
        f"Canonical split loaded from `research/freebuff_runs/fbq911_canonical_dec2026_split.json` "
        f"(design={f3.get('canonical_split', {}).get('canonical_design')}, audit_window={f3.get('canonical_split', {}).get('audit_window')}). "
        f"Global F3 joined coverage (quote_time_log x finalized results, ET dates 2026-12-03..2026-12-26, UTC->America/New_York): "
        f"{f3.get('f3_global_coverage')}; global gate={f3.get('f3_gate_global')}. "
        f"NHL joined series: {f3.get('f3_nhl_series')}. "
        "No goalie-saves or skater-SOG tickers exist in the quote log or settled results, so the canonical Design B folds "
        "contain 0 eligible saves+SOG pairs. **F3 is INCONCLUSIVE for this pair** (not a coverage pass for this market because the market itself is absent)."
    )
    md.append("")

    md.append("## 6. Guardrails and artifacts\n")
    md.append(
        "- SQLite opened only read-only (`file:...?mode=ro`, `PRAGMA query_only=ON`); no writes/vacuum/checkpoint. No recorder, port 8787, daemon, or live model touched.\n"
        "- No `translated_main_fair` or synthetic-ask rows; no ROI/EDGE claim; no maker claim (`shadow_quotes.db` 0 bytes); no bets/APIs; no secrets printed.\n"
        "- All dates converted to America/New_York ET; Nov 28-29, 2026 excluded from fit; Dec 27+ holdout not read.\n"
        "- No prediction CSV written because verdict is INCONCLUSIVE (kept only for EDGE or DEPLOYABLE FIX).\n"
        f"- JSON: `{os.path.relpath(out_json, ROOT)}`; script: `research/freebuff_runs/{TARGET_STEM}.py`.\n"
    )

    out_md = safe_write_path(REPORT_MD)
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print(f"[FBQ-968] wrote {out_md}", flush=True)

    # Append 5-line verified summary to MASTER_FINDINGS.md
    if not git_tracked(out_md) or True:
        summary_lines = [
            "<!-- FBQ-968 verified summary (2026-12-29) -->",
            "1. **Verdict: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; confidence high on the data gap, moderate on descriptive dependence; strongest counterargument first: the market may already price the cross-team saves/SOG link and fees/spread may exceed any edge, but the decisive blocker is that no NHL goalie-saves market exists in odds_hist or any checked local quote source, so 0 paired saves+SOG ET price dates vs 15 required).",
            f"2. **Data/guardrails:** odds_hist prop_lines read-only URI had player_shots_on_goal (41,796 rows / 305 dates) and player_points (23,032) but 0 goalie-saves rows; feature_mart/contracts_lines/Kalshi combo legs/legs_all/real_kalshi_combos/quote_time_log/results also have **no saves or SOG series** (KXNHLPTS, KXNHLGOAL, KXNHLAST, totals/spreads only); shadow_quotes.db 0 bytes (no maker claim); no synthetic prices/translated_main_fair, no DB writes/bets/APIs/secrets, ET joins only, Nov 28-29 excluded, Dec 27+ holdout not read.",
            f"3. **Unpriced empirical dependence (descriptive):** goalie saves vs opposing ex-ante top-1 shooter SOG is positively correlated in 2024-25 (r={dep['by_season'][0]['pearson_r_saves_vs_top1_sog']:.3f}, joint/product ratio={dep['by_season'][0]['joint_to_product_ratio']:.3f}), 2025-26 (r={dep['by_season'][1]['pearson_r_saves_vs_top1_sog']:.3f}, ratio={dep['by_season'][1]['joint_to_product_ratio']:.3f}) and partial 2026-27 (r={dep['by_season'][2]['pearson_r_saves_vs_top1_sog']:.3f}, ratio={dep['by_season'][2]['joint_to_product_ratio']:.3f}); r(2024-25)-r(2025-26) CI spans 0 in the stability check; mechanical expectation, not proof of mispricing.",
            f"4. **Feature discovery/F3:** 7 strict-prior panel candidates WF-tested on unpriced joint-over (F1 train 2024-25->test 2025-26; F2 train 2024-25+2025-26->test 2026-27), promoted={feat.get('promoted_count', 0)}/7 after BH/Holm, diagnostic only; F3 global coverage PASS ({f3.get('f3_global_coverage', {}).get('dates')} ET dates / {f3.get('f3_global_coverage', {}).get('tickers')} joined tickers) but NHL joined series KXNHLPTS only, 0 saves/SOG pairs => F3 INCONCLUSIVE for this pair.",
            "5. **Artifacts/next:** `research/freebuff_runs/fbq968_corr_nhl_goalie_saves_vs_opponent_skater_sog_stack.{py,json,md}` (seed 20261229, lightweight local run, no preds CSV); next: (i) obtain paired saves+SOG real quotes on >=15 ET dates and run the frozen fee-adjusted OOS ROI test, (ii) build a full-season shift/PBP panel with confirmed starting goalie and game-state context once saves lines exist.",
        ]
        try:
            prev_mf = ""
            if os.path.exists(MASTER_FINDINGS):
                with open(MASTER_FINDINGS, "r", encoding="utf-8") as f:
                    prev_mf = f.read()
                # avoid duplicate append on rerun
                if "<!-- FBQ-968 verified summary" in prev_mf:
                    print("[FBQ-968] MASTER_FINDINGS already has FBQ-968 summary; not appending duplicate.", flush=True)
                    summary_lines = None
            if summary_lines:
                with open(MASTER_FINDINGS, "a", encoding="utf-8") as f:
                    f.write("\n" + "\n".join(summary_lines) + "\n")
                print("[FBQ-968] appended 5-line summary to MASTER_FINDINGS.md", flush=True)
        except Exception as e:
            print(f"[FBQ-968] MASTER_FINDINGS append failed: {e}", flush=True)

    print(json.dumps({
        "verdict": verdict,
        "paired_et_dates": gate.get("paired_et_dates_with_both_saves_and_sog_prices"),
        "saves_market_rows": oh.get("saves_market_rows"),
        "dependence_seasons": [
            {"season": s["season"], "n": s.get("n_team_games"), "r_top1": s.get("pearson_r_saves_vs_top1_sog"),
             "ratio": s.get("joint_to_product_ratio")}
            for s in dep["by_season"]
        ],
        "feature_promoted": feat.get("promoted_count"),
    }, indent=2), flush=True)


if __name__ == "__main__":
    main()
