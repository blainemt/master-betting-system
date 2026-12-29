#!/usr/bin/env python3
"""SLQ-067: paired pre-tip Kalshi execution timing and spread stability study.

Research only. Reads the FBQ-571 quote_time_log parquet panel, settled
results.jsonl, box-score JSONs for DNP exclusion, and the FBQ-404 derived maker
simulation cache. No database writes, API calls, live wiring, or order actions.
All game dates are derived from game_start_utc in America/New_York.
"""
from __future__ import annotations

import glob
import importlib.util
import json
import math
import os
import subprocess
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb
import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
HERE = ROOT / "research/freebuff_runs"
STEM = "slq067_fbq571_pre_tip_timing_spread_stability_execution_drag_policy"
SCRIPT = HERE / f"{STEM}.py"
OUT_JSON = HERE / f"{STEM}.json"
OUT_MD = HERE / f"{STEM}.md"
MASTER = HERE / "MASTER_FINDINGS.md"
QTL = ROOT / "research/model_continuous/quote_time_log/log/*.parquet"
RESULTS = ROOT / "research/forward_tracker/results.jsonl"
FBQ571_JSON = HERE / "fbq571_env_sub15m_lineup_lock_kalshi_repricing_latency.json"
SHADOW = HERE / "fbq404_work/shadow_sim.parquet"
MAKER_SIM = HERE / "maker_fill_simulator.py"
ET = ZoneInfo("America/New_York")
SEED = 67067
B = 2000
FEE_RATE = 0.07
BAD_DATES = {"2026-11-28", "2026-11-29"}
SERIES = ["KXNBA3PT", "KXNBAAST", "KXNBAPTS", "KXNBAREB",
          "KXNCAAMBGAME", "KXNCAAMBSPREAD", "KXNCAAMBTOTAL", "KXNHLPTS"]
WINDOWS = {
    "E1_early_75": (60.0, 90.0, 75.0),
    "E2_mid_30": (20.0, 40.0, 30.0),
    "E3_late_10": (5.0, 15.0, 10.0),
    "T60_edge": (50.0, 70.0, 60.0),
}
ASK_BANDS = [("lt35", 0.0, 0.35), ("35_65", 0.35, 0.65),
             ("65_82", 0.65, 0.83), ("83_95", 0.83, 0.9500001)]


def finite(x):
    try:
        z = float(x)
    except (TypeError, ValueError):
        return None
    return z if math.isfinite(z) else None


def rnd(x, n=8):
    z = finite(x)
    return None if z is None else round(z, n)


def fee(price):
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def git_tracked(path: Path) -> bool:
    rel = str(path.relative_to(ROOT))
    return subprocess.run(["git", "ls-files", "--error-unmatch", rel], cwd=ROOT,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def guard_outputs():
    checks = {}
    for path in (SCRIPT, OUT_JSON, OUT_MD):
        checks[str(path.relative_to(ROOT))] = {
            "git_tracked": git_tracked(path), "exists": path.exists()
        }
    if any(v["git_tracked"] for v in checks.values()):
        raise RuntimeError("Refusing to overwrite a Git-tracked SLQ-067 deliverable")
    return checks


def norm_name(s):
    import re
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", str(s).lower())).strip()


def load_results():
    out = {}
    raw_n = settled_n = 0
    with RESULTS.open(encoding="utf-8") as fh:
        for line in fh:
            try:
                obj = json.loads(line)
            except Exception:
                continue
            raw_n += 1
            if obj.get("ticker"):
                result = str(obj.get("result", "")).lower()
                ts = obj.get("settled")
                out[str(obj["ticker"])] = (result if result in ("yes", "no") else None, ts)
                settled_n += int(result in ("yes", "no"))
    rows = [{"ticker": k, "result": v[0], "settled_ts": v[1]}
            for k, v in out.items()]
    return pd.DataFrame(rows), {"jsonl_rows": raw_n, "unique_tickers": len(out),
                                "settled_rows_seen": settled_n}


def load_quotes(results_df):
    con = duckdb.connect()
    con.execute("SET threads=4")
    con.execute("SET memory_limit='3GB'")
    con.register("settled_results", results_df)
    series_sql = ",".join("'" + s + "'" for s in SERIES)
    q = f"""
      SELECT t.ticker, t.side, t.series, t.sport, t.market_type,
             t.game_key AS gid, t.game_start_utc, t.snapshot_ts_utc,
             t.minutes_to_tip, t.bid, t.ask, t.mid, t.model_p,
             t.model_obs_utc, t.player, t.ask_valid, t.pregame,
             r.result
      FROM read_parquet('{QTL}', union_by_name=true) t
      INNER JOIN settled_results r USING (ticker)
      WHERE t.series IN ({series_sql}) AND t.pregame AND t.ask_valid
        AND t.side IN ('yes','no') AND t.minutes_to_tip BETWEEN 5 AND 90
        AND t.game_start_utc IS NOT NULL
    """
    d = con.execute(q).fetchdf()
    con.close()
    if d.empty:
        return d
    d["snapshot_ts_utc"] = pd.to_datetime(d["snapshot_ts_utc"], utc=True, errors="coerce")
    d["game_start_utc"] = pd.to_datetime(d["game_start_utc"], utc=True, errors="coerce")
    d["model_obs_utc"] = pd.to_datetime(d["model_obs_utc"], utc=True, errors="coerce")
    d["slate_date"] = d["game_start_utc"].dt.tz_convert(ET).dt.strftime("%Y-%m-%d")
    d["mtt"] = pd.to_numeric(d["minutes_to_tip"], errors="coerce")
    for c in ("bid", "ask", "mid", "model_p"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    d["spread"] = d["ask"] - d["bid"]
    d["quote_valid"] = (d["bid"].gt(0) & d["ask"].gt(0) & d["ask"].lt(1) &
                         d["spread"].ge(0) & d["mid"].notna())
    d["result_valid"] = d["result"].isin(["yes", "no"])
    d["y"] = np.where(d["side"].eq("yes"), d["result"].eq("yes").astype(float),
                       d["result"].eq("no").astype(float))
    d["model_side_p"] = np.where(d["side"].eq("yes"), d["model_p"], 1.0 - d["model_p"])
    d["model_asof"] = d["model_obs_utc"].notna() & d["snapshot_ts_utc"].notna() & (
        d["model_obs_utc"] <= d["snapshot_ts_utc"])
    d = d.sort_values(["ticker", "side", "snapshot_ts_utc"]).drop_duplicates(
        ["ticker", "side", "snapshot_ts_utc"], keep="last")
    return d


def load_dnp():
    nba, nhl = set(), set()
    files = (glob.glob(str(ROOT / "data/raw/nba_v2/box/*.json")) +
             glob.glob(str(ROOT / "data/raw/nba_box/*.json")))
    seen = set()
    for path in files:
        try:
            with open(path, encoding="utf-8") as fh:
                obj = json.load(fh)
        except Exception:
            continue
        game_id = str(obj.get("id"))
        if game_id in seen:
            continue
        seen.add(game_id)
        ts = pd.to_datetime(obj.get("date"), utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        slate = ts.tz_convert(ET).strftime("%Y-%m-%d")
        for team in obj.get("players", []):
            for stat in team.get("statistics", []):
                idx = {name: i for i, name in enumerate(stat.get("names", []))}
                for athlete in stat.get("athletes", []):
                    name = norm_name((athlete.get("athlete") or {}).get("displayName", ""))
                    if not name:
                        continue
                    stats = athlete.get("stats") or []
                    mins = None
                    try:
                        mins = float(str(stats[idx.get("MIN", 0)]).split(":")[0])
                    except Exception:
                        pass
                    if athlete.get("didNotPlay") or mins is None or mins <= 0:
                        nba.add((name, slate))
    for path in glob.glob(str(ROOT / "data/raw/nhl_box/*.json")):
        try:
            with open(path, encoding="utf-8") as fh:
                obj = json.load(fh)
        except Exception:
            continue
        ts = pd.to_datetime(obj.get("startTimeUTC") or obj.get("gameDate"),
                            utc=True, errors="coerce")
        if pd.isna(ts):
            continue
        slate = ts.tz_convert(ET).strftime("%Y-%m-%d")
        stats = obj.get("playerByGameStats", {})
        for team in ("awayTeam", "homeTeam"):
            for pos in ("forwards", "defense", "goalies"):
                for player in stats.get(team, {}).get(pos, []):
                    name = norm_name((player.get("name") or {}).get("default", ""))
                    toi = str(player.get("toi", "00:00"))
                    try:
                        mins = int(toi.split(":")[0]) + int(toi.split(":")[1]) / 60
                    except Exception:
                        mins = 0.0
                    if name and mins <= 0:
                        nhl.add((name, slate))
    return nba, nhl


def add_market_groups(d):
    out = d.copy()
    out["market_group"] = np.where(
        out["market_type"].astype(str).str.lower().isin(["moneyline", "spread", "total"]),
        "game_lines", "props")
    out["ask_band"] = pd.cut(
        out["ask"], bins=[0, .35, .65, .83, .9500001],
        labels=["lt35", "35_65", "65_82", "83_95"], right=False).astype("object")
    return out


def choose_window(d, label, lo, hi, target):
    x = d[(d["mtt"] >= lo) & (d["mtt"] <= hi) & d["quote_valid"] &
          d["result_valid"]].copy()
    x["dist_target"] = (x["mtt"] - target).abs()
    x = x.sort_values(["ticker", "side", "dist_target", "snapshot_ts_utc"],
                      ascending=[True, True, True, False])
    return x.drop_duplicates(["ticker", "side"], keep="first")


def build_panel(d, dnp_nba, dnp_nhl):
    picks = {name: choose_window(d, name, *w) for name, w in WINDOWS.items()}
    merged = None
    cols = ["ticker", "side", "series", "sport", "market_type", "market_group",
            "gid", "slate_date", "player", "y", "bid", "ask", "mid", "spread",
            "mtt", "model_side_p", "model_asof", "snapshot_ts_utc", "ask_band"]
    for name in ("E1_early_75", "E2_mid_30", "E3_late_10"):
        cur = add_market_groups(picks[name])
        cur = cur[cols].rename(columns={c: f"{name}__{c}" for c in cols if c not in ("ticker", "side")})
        merged = cur if merged is None else merged.merge(cur, on=["ticker", "side"], how="inner")
    if merged is None or merged.empty:
        return pd.DataFrame(), picks, pd.DataFrame()
    # Fixed outcome identity, game and ET slate date must agree across windows.
    merged = merged[(merged["E1_early_75__gid"] == merged["E2_mid_30__gid"]) &
                    (merged["E2_mid_30__gid"] == merged["E3_late_10__gid"]) &
                    (merged["E1_early_75__slate_date"] == merged["E2_mid_30__slate_date"]) &
                    (merged["E2_mid_30__slate_date"] == merged["E3_late_10__slate_date"]) &
                    (merged["E1_early_75__y"] == merged["E2_mid_30__y"]) &
                    (merged["E2_mid_30__y"] == merged["E3_late_10__y"])].copy()
    merged["gid"] = merged["E2_mid_30__gid"].astype(str)
    merged["slate_date"] = merged["E2_mid_30__slate_date"].astype(str)
    merged["sport"] = merged["E2_mid_30__sport"].astype(str)
    merged["market_group"] = merged["E2_mid_30__market_group"].astype(str)
    merged["y"] = merged["E2_mid_30__y"].astype(float)
    merged["ask_band"] = merged["E2_mid_30__ask_band"].astype(str)
    # Exclude NBA/NHL player props marked DNP by matching player + ET slate date.
    pkey = merged["E2_mid_30__player"].map(norm_name)
    nba_dnp = np.asarray([(n, dt) in dnp_nba for n, dt in zip(pkey, merged["slate_date"])])
    nhl_dnp = np.asarray([(n, dt) in dnp_nhl for n, dt in zip(pkey, merged["slate_date"])])
    is_nba = merged["sport"].str.upper().eq("NBA") & merged["market_group"].eq("props")
    is_nhl = merged["sport"].str.upper().eq("NHL") & merged["market_group"].eq("props")
    merged["is_dnp"] = (is_nba.to_numpy() & nba_dnp) | (is_nhl.to_numpy() & nhl_dnp)
    spread_cap = np.ones(len(merged), dtype=bool)
    for name in ("E1_early_75", "E2_mid_30", "E3_late_10"):
        spread_cap &= merged[f"{name}__spread"].between(0, .050001).to_numpy()
    merged["all_windows_spread_le_5c"] = spread_cap
    merged["n_excl_nov28_29"] = merged["slate_date"].isin(BAD_DATES)
    merged["n_excl_dnp"] = merged["is_dnp"]
    main = merged[~merged["n_excl_nov28_29"] & ~merged["is_dnp"] & spread_cap &
                  merged["ask_band"].isin([x[0] for x in ASK_BANDS])].copy()
    # Stable-spread and post-jump gates use the baseline T-30 quote. The prior
    # midpoint is the closest observed quote 15-45m earlier in the same ticker-side.
    mid_rows = picks["E2_mid_30"].copy()
    mid_rows = add_market_groups(mid_rows)
    delta_map = {}
    all_quotes = d[d["quote_valid"] & d["result_valid"]].sort_values(
        ["ticker", "side", "mtt", "snapshot_ts_utc"], ascending=[True, True, False, True])
    groups = {k: g for k, g in all_quotes.groupby(["ticker", "side"], sort=False)}
    for row in mid_rows.itertuples(index=False):
        group = groups.get((row.ticker, row.side))
        if group is None:
            continue
        prior = group[(group["mtt"] > row.minutes_to_tip) &
                      ((group["mtt"] - row.minutes_to_tip).between(15, 45))].copy()
        if prior.empty:
            continue
        prior["gap_dist"] = ((prior["mtt"] - row.minutes_to_tip) - 30).abs()
        p = prior.sort_values(["gap_dist", "snapshot_ts_utc"]).iloc[0]
        delta_map[(row.ticker, row.side)] = {
            "delta_mid_30m": float(row.mid - p["mid"]),
            "prior_mtt_gap": float(p["mtt"] - row.minutes_to_tip),
        }
    main["delta_mid_30m"] = [delta_map.get((t, s), {}).get("delta_mid_30m", np.nan)
                              for t, s in zip(main["ticker"], main["side"])]
    main["prior_mtt_gap"] = [delta_map.get((t, s), {}).get("prior_mtt_gap", np.nan)
                              for t, s in zip(main["ticker"], main["side"])]
    main["gate_E4"] = (main["E2_mid_30__spread"].le(.0200001) &
                       main["delta_mid_30m"].abs().lt(.0200001) &
                       main["delta_mid_30m"].notna())
    main["gate_E5"] = (main["delta_mid_30m"].abs().lt(.0300001) &
                       main["delta_mid_30m"].notna())
    return main, picks, merged


def row_metric(panel, window, metric):
    ask = panel[f"{window}__ask"].to_numpy(float)
    y = panel["y"].to_numpy(float)
    f = fee(ask)
    if metric == "spread_c":
        return panel[f"{window}__spread"].to_numpy(float) * 100.0
    if metric == "ask_c":
        return ask * 100.0
    if metric == "fee_c":
        return f * 100.0
    if metric == "allin_cost_c":
        return (ask + f) * 100.0
    if metric == "roi_row":
        return (y - ask - f) / (ask + f)
    if metric == "drag_c":
        return (ask + f - y) * 100.0
    if metric == "net_ev_c":
        return (y - ask - f) * 100.0
    raise KeyError(metric)


def cluster_boot_mean(values, clusters, seed):
    x = np.asarray(values, dtype=float)
    c = np.asarray(clusters, dtype=object)
    ok = np.isfinite(x)
    x, c = x[ok], c[ok]
    if not len(x):
        return {"mean": None, "ci95": [None, None], "p_two": 1.0,
                "n": 0, "n_clusters": 0}
    codes, uniq = pd.factorize(c.astype(str), sort=True)
    C = len(uniq)
    if C < 2:
        return {"mean": float(x.mean()), "ci95": [None, None], "p_two": 1.0,
                "n": int(len(x)), "n_clusters": C}
    sums = np.bincount(codes, weights=x, minlength=C)
    counts = np.bincount(codes, minlength=C).astype(float)
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, 4_000_000 // max(C, 1)))
    for start in range(0, B, step):
        n = min(step, B - start)
        ix = rng.integers(0, C, size=(n, C))
        den = counts[ix].sum(axis=1)
        draws[start:start+n] = sums[ix].sum(axis=1) / den
    p = min(1.0, 2 * min((np.count_nonzero(draws <= 0) + 1) / (B + 1),
                         (np.count_nonzero(draws >= 0) + 1) / (B + 1)))
    return {"mean": float(x.mean()),
            "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two": float(p), "n": int(len(x)), "n_clusters": C}


def matched_band_boot(panel, gate_col, metric, cluster_col, seed):
    """Fixed-control ask-band-standardized gate-minus-control contrast."""
    d = panel.copy()
    d["value"] = row_metric(d, "E2_mid_30", metric)
    bands = [x[0] for x in ASK_BANDS]
    ctrl_counts = d.groupby("ask_band", observed=False).size().reindex(bands, fill_value=0)
    present = [b for b in bands if ctrl_counts[b] > 0 and d.loc[
        d["ask_band"].eq(b) & d[gate_col], "value"].notna().any()]
    if not present:
        return {"estimate": None, "ci95": [None, None], "p_two": 1.0,
                "n_gate": int(d[gate_col].sum()), "n_control": len(d),
                "n_days": int(d.loc[d[gate_col], "slate_date"].nunique()),
                "n_games": int(d.loc[d[gate_col], "gid"].nunique()),
                "matched_bands": [], "band_details": {}}
    weights = {b: float(ctrl_counts[b] / sum(ctrl_counts[present])) for b in present}
    band_details, est = {}, 0.0
    for b in present:
        sub = d[d["ask_band"].eq(b)]
        gm = sub.loc[sub[gate_col], "value"].mean()
        cm = sub["value"].mean()
        band_details[b] = {"n_gate": int(sub[gate_col].sum()), "n_control": len(sub),
                           "control_weight": weights[b], "gate_mean": rnd(gm),
                           "control_mean": rnd(cm), "diff_gate_minus_control": rnd(gm-cm)}
        est += weights[b] * (gm - cm)
    codes, uniq = pd.factorize(d[cluster_col].astype(str), sort=True)
    C = len(uniq)
    if C < 2:
        return {"estimate": float(est), "ci95": [None, None], "p_two": 1.0,
                "n_gate": int(d[gate_col].sum()), "n_control": len(d),
                "n_days": int(d.loc[d[gate_col], "slate_date"].nunique()),
                "n_games": int(d.loc[d[gate_col], "gid"].nunique()),
                "matched_bands": present, "band_weights": weights,
                "band_details": band_details, "n_clusters": C}
    # Cluster-level sufficient statistics by fixed ask band, for both gate and control.
    stats = {}
    for b in present:
        sub = d[d["ask_band"].eq(b)].copy()
        cc, _ = pd.factorize(sub[cluster_col].astype(str), sort=True)
        # Reindex locally to the complete cluster list.
        local_ids = {v: i for i, v in enumerate(uniq)}
        ix = sub[cluster_col].astype(str).map(local_ids).to_numpy(int)
        gate = sub[gate_col].to_numpy(bool)
        val = sub["value"].to_numpy(float)
        stats[b] = (
            np.bincount(ix[gate], weights=val[gate], minlength=C),
            np.bincount(ix[gate], minlength=C).astype(float),
            np.bincount(ix, weights=val, minlength=C),
            np.bincount(ix, minlength=C).astype(float),
        )
    rng = np.random.default_rng(seed)
    draws = np.empty(B, dtype=float)
    step = max(1, min(B, 2_000_000 // max(C, 1)))
    for start in range(0, B, step):
        n = min(step, B-start)
        # Generate cluster multiplicities; rows can repeat via sampled indices.
        sampled = rng.integers(0, C, size=(n, C))
        mult = np.zeros((n, C), dtype=float)
        rr = np.repeat(np.arange(n), C)
        np.add.at(mult, (rr, sampled.reshape(-1)), 1.0)
        vals = np.zeros(n, dtype=float)
        for b in present:
            gs, gn, cs, cn = stats[b]
            gsum, gden = mult @ gs, mult @ gn
            csum, cden = mult @ cs, mult @ cn
            gmean = np.divide(gsum, gden, out=np.full(n, np.nan), where=gden > 0)
            cmean = np.divide(csum, cden, out=np.full(n, np.nan), where=cden > 0)
            vals += weights[b] * (gmean - cmean)
        draws[start:start+n] = vals
    draws = draws[np.isfinite(draws)]
    p = min(1.0, 2 * min((np.count_nonzero(draws <= 0) + 1) / (len(draws) + 1),
                         (np.count_nonzero(draws >= 0) + 1) / (len(draws) + 1)))
    return {"estimate": float(est),
            "ci95": [float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))],
            "p_two": float(p), "n_gate": int(d[gate_col].sum()), "n_control": len(d),
            "n_days": int(d.loc[d[gate_col], "slate_date"].nunique()),
            "n_games": int(d.loc[d[gate_col], "gid"].nunique()),
            "matched_bands": present, "band_weights": weights,
            "band_details": band_details, "n_clusters": C}


def season_for_date(date):
    y, m = int(date[:4]), int(date[5:7])
    start = y if m >= 7 else y - 1
    return f"{start}-{str((start+1) % 100).zfill(2)}"


def mult_adjust(tests):
    def adjust(vals, method):
        p = np.asarray(vals, float)
        n = len(p)
        order = np.argsort(p)
        ranks = np.arange(1, n+1)
        raw = p[order] * (n / ranks if method == "bh" else n - ranks + 1)
        adj = np.minimum.accumulate(raw[::-1])[::-1] if method == "bh" else np.maximum.accumulate(raw)
        out = np.empty(n)
        out[order] = np.clip(adj, 0, 1)
        return out
    if not tests:
        return
    for suffix in ("game", "date"):
        vals = [t[f"p_{suffix}"] for t in tests]
        for method in ("bh", "holm"):
            out = adjust(vals, method)
            for t, q in zip(tests, out):
                t[f"{method}_{suffix}"] = float(q)


def append_test(tests, rec):
    rec["too_short"] = bool(rec.get("n_days", 0) < 14)
    rec["status"] = "TOO SHORT" if rec["too_short"] else "OK"
    tests.append(rec)


def run_timing_tests(panel):
    tests, summaries = [], []
    metrics = ["spread_c", "ask_c", "fee_c", "allin_cost_c", "roi_row", "drag_c", "net_ev_c"]
    strata = [("ALL", None, None, None)]
    strata += [(f"sport={s}", "sport", s, None) for s in sorted(panel["sport"].unique())]
    strata += [(f"market={m}", "market_group", m, None)
               for m in sorted(panel["market_group"].unique())]
    strata += [(f"ask_band={b}", "ask_band", b, None)
               for b in sorted(panel["ask_band"].dropna().unique())]
    for title, col, val, _ in strata:
        sub = panel if col is None else panel[panel[col].astype(str).eq(str(val))]
        for left, right in (("E1_early_75", "E2_mid_30"), ("E3_late_10", "E2_mid_30")):
            for metric in metrics:
                diff = row_metric(sub, left, metric) - row_metric(sub, right, metric)
                g = cluster_boot_mean(diff, sub["gid"], SEED + len(tests) * 17 + 1)
                dt = cluster_boot_mean(diff, sub["slate_date"], SEED + len(tests) * 17 + 2)
                rec = {"family": "paired_timing", "stratum": title,
                       "contrast": f"{left}_minus_{right}", "metric": metric,
                       "estimate": rnd(float(np.mean(diff))), "ci_game": [rnd(x) for x in g["ci95"]],
                       "ci_date": [rnd(x) for x in dt["ci95"]], "p_game": g["p_two"],
                       "p_date": dt["p_two"], "n": int(len(sub)),
                       "n_games": int(sub["gid"].nunique()),
                       "n_days": int(sub["slate_date"].nunique()),
                       "unit": "cents" if metric.endswith("_c") else "ROI fraction"}
                append_test(tests, rec)
                if col is None:
                    summaries.append(rec)
    gate_info = {}
    for gate_name in ("gate_E4", "gate_E5"):
        for metric in ("spread_c", "ask_c", "fee_c", "allin_cost_c", "roi_row", "drag_c", "net_ev_c"):
            for cluster_type, cluster_col in (("game", "gid"), ("date", "slate_date")):
                result = matched_band_boot(panel, gate_name, metric, cluster_col,
                                           SEED + len(tests) * 29 + (0 if cluster_type == "game" else 1))
                key = f"{gate_name}|{metric}|{cluster_type}"
                gate_info[key] = result
            game, date = gate_info[f"{gate_name}|{metric}|game"], gate_info[f"{gate_name}|{metric}|date"]
            rec = {"family": "spread_gate_band_matched", "stratum": "fixed E2 ask-band weights",
                   "contrast": f"{gate_name}_minus_all_baseline", "metric": metric,
                   "estimate": rnd(game.get("estimate")), "ci_game": [rnd(x) for x in game["ci95"]],
                   "ci_date": [rnd(x) for x in date["ci95"]], "p_game": game["p_two"],
                   "p_date": date["p_two"], "n": int(game.get("n_gate", 0)),
                   "n_games": int(panel.loc[panel[gate_name], "gid"].nunique()),
                   "n_days": int(panel.loc[panel[gate_name], "slate_date"].nunique()),
                   "unit": "cents" if metric.endswith("_c") else "ROI fraction",
                   "matched_bands": game.get("matched_bands"),
                   "band_details": game.get("band_details")}
            append_test(tests, rec)
    mult_adjust(tests)
    return tests, summaries, gate_info


def window_descriptives(panel):
    out = []
    strata = [("ALL", None, None)]
    strata += [(f"sport={s}", "sport", s) for s in sorted(panel["sport"].unique())]
    strata += [(f"market={m}", "market_group", m)
               for m in sorted(panel["market_group"].unique())]
    strata += [(f"ask_band={b}", "ask_band", b)
               for b in sorted(panel["ask_band"].dropna().unique())]
    for label, col, val in strata:
        sub = panel if col is None else panel[panel[col].astype(str).eq(str(val))]
        for win in ("E1_early_75", "E2_mid_30", "E3_late_10"):
            ask = sub[f"{win}__ask"].to_numpy(float)
            fees = fee(ask)
            y = sub["y"].to_numpy(float)
            net = y - ask - fees
            cost = ask + fees
            out.append({"stratum": label, "window": win, "n": int(len(sub)),
                        "n_days": int(sub["slate_date"].nunique()),
                        "n_games": int(sub["gid"].nunique()),
                        "mean_spread_c": rnd(sub[f"{win}__spread"].mean() * 100),
                        "mean_ask_c": rnd(ask.mean() * 100),
                        "mean_taker_fee_c": rnd(fees.mean() * 100),
                        "mean_roi_per_leg": rnd(np.mean(net / cost)),
                        "aggregate_roi": rnd(net.sum() / cost.sum()) if cost.sum() > 0 else None,
                        "mean_fee_inclusive_drag_c": rnd(np.mean(cost - y) * 100),
                        "mean_net_ev_c": rnd(net.mean() * 100),
                        "status": "TOO SHORT" if sub["slate_date"].nunique() < 14 else "OK"})
    return out


def edge_decay(panel, picks):
    t60 = add_market_groups(picks["T60_edge"])
    t60 = t60[t60["model_asof"] & t60["model_side_p"].notna() & t60["ask"].between(0, 1)].copy()
    t60["edge60"] = t60["model_side_p"] - t60["ask"]
    if panel.empty:
        return []
    ids = panel[["ticker", "side", "gid", "slate_date", "y"]].drop_duplicates()
    t60 = t60.drop(columns=[c for c in ("gid", "slate_date", "y") if c in t60.columns])
    t60 = t60.merge(ids, on=["ticker", "side"], how="inner")
    rows = []
    for threshold in (.02, .04):
        cohort = t60[t60["edge60"] >= threshold].copy()
        key_cols = ["ticker", "side"]
        for win in ("E2_mid_30", "E3_late_10"):
            cols = ["ticker", "side", f"{win}__ask", f"{win}__spread",
                    f"{win}__model_side_p", f"{win}__model_asof"]
            w = panel[cols].drop_duplicates(key_cols).copy()
            w = w[w[f"{win}__model_asof"] & w[f"{win}__model_side_p"].notna()]
            cohort = cohort.merge(w, on=key_cols, how="left")
            cohort[f"edge_{win}"] = cohort[f"{win}__model_side_p"] - cohort[f"{win}__ask"]
        # Each threshold computed from identical initial T60 cohort; quote-model coverage is explicit.
        for win in ("E2_mid_30", "E3_late_10"):
            c = cohort[np.isfinite(cohort[f"edge_{win}"])].copy()
            if c.empty:
                rows.append({"edge60_threshold": threshold, "window": win, "n": 0})
                continue
            delta = c[f"edge_{win}"].to_numpy(float) - c["edge60"].to_numpy(float)
            g = cluster_boot_mean(delta, c["gid"], SEED + int(threshold*1000) + (0 if win == "E2_mid_30" else 1))
            dt = cluster_boot_mean(delta, c["slate_date"], SEED + int(threshold*1000) + (2 if win == "E2_mid_30" else 3))
            ask_col = f"{win}__ask"
            spread60 = c["spread"].to_numpy(float) * 100.0
            spread_later = c[f"{win}__spread"].to_numpy(float) * 100.0
            rows.append({"edge60_threshold": threshold, "window": win,
                         "n_initial": int(len(cohort)), "n_model_asof": int(len(c)),
                         "n_days": int(c["slate_date"].nunique()), "n_games": int(c["gid"].nunique()),
                         "edge60_mean": rnd(c["edge60"].mean()),
                         "edge_later_mean": rnd(c[f"edge_{win}"].mean()),
                         "edge_change_mean": rnd(delta.mean()),
                         "edge_change_ci_game": [rnd(x) for x in g["ci95"]],
                         "edge_change_ci_date": [rnd(x) for x in dt["ci95"]],
                         "edge_nonnegative_share": rnd((c[f"edge_{win}"] >= 0).mean()),
                          "spread60_c_mean": rnd(spread60.mean()),
                          "spread_later_c_mean": rnd(spread_later.mean()),
                          "spread_shrink_c": rnd((spread60 - spread_later).mean()),
                          "ask_later_mean": rnd(c[ask_col].mean()),
                         "status": "TOO SHORT" if c["slate_date"].nunique() < 14 else "OK"})
    return rows


def maker_diagnostic():
    spec = importlib.util.spec_from_file_location("maker_fill_simulator", MAKER_SIM)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    shadow_all = module.standardize_shadow_cache(SHADOW)
    # FBQ-400's reusable diagnostic universe is the ask 35-95c band; this avoids
    # broad price-mix Simpson effects in the fill-vs-unfilled adverse selection.
    shadow = shadow_all[shadow_all["ask"].between(.35, .95, inclusive="left")].copy()
    out = {"source": str(SHADOW.relative_to(ROOT)), "n_source": int(len(shadow_all)),
           "n": int(len(shadow)), "n_days": int(shadow["slate_date"].nunique()),
           "date_min": str(shadow["slate_date"].min()),
           "date_max": str(shadow["slate_date"].max()),
           "ask_universe": "35c <= real ask < 95c (FBQ-400 formal universe)",
           "fill_rule": "min future side ask <= L, strict after entry and before tip; also bid+1c passive-capped",
           "diagnostic_only": bool(shadow["slate_date"].nunique() < 14),
           "coverage_flag": "TOO SHORT" if shadow["slate_date"].nunique() < 14 else "OK",
           "arms": {}}
    for label, limit_col, fill_col in (("bid", "L_bid", "fill_bid"),
                                       ("bid1c", "L_1c", "fill_1c")):
        stats = module.cell_stats(shadow, limit_col, fill_col, B=B, seed=SEED + len(label))
        stats["ask_bands"] = {}
        for band, lo, hi in (("35_65", .35, .65), ("65_80", .65, .80), ("80_95", .80, .95)):
            cell = shadow[shadow["ask"].ge(lo) & shadow["ask"].lt(hi)]
            stats["ask_bands"][band] = module.cell_stats(
                cell, limit_col, fill_col, B=B, seed=SEED + len(label) + int(lo*100))
        out["arms"][label] = stats
    out["interpretation"] = (
        "fill-conditional adverse-selection diagnostic only; not a maker deployment or ROI claim"
        if out["diagnostic_only"] else "fill-conditional adverse-selection diagnostic")
    return out


def make_counts(d, picks, panel, common, nresults, dnp_nba, dnp_nhl):
    window_counts = {}
    for name in ("E1_early_75", "E2_mid_30", "E3_late_10"):
        x = picks[name]
        window_counts[name] = {"quote_rows": int(len(x)),
                               "ticker_sides": int(x[["ticker", "side"]].drop_duplicates().shape[0]),
                               "n_days": int(x["slate_date"].nunique()),
                               "date_min": str(x["slate_date"].min()),
                               "date_max": str(x["slate_date"].max()),
                               "by_sport": {str(k): int(v) for k, v in x.groupby("sport").size().items()},
                               "by_market_type": {str(k): int(v) for k, v in x.groupby("market_type").size().items()}}
    spread_audit = {}
    # Audit spread distribution across eligible window observations, before the <=5c filter.
    bins = [("crossed_or_zero", -np.inf, 0.0000001), ("1_2c", .0000001, .0200001),
            ("2_5c", .0200001, .0500001), ("gt5c", .0500001, np.inf)]
    for name in ("E1_early_75", "E2_mid_30", "E3_late_10"):
        x = picks[name]
        spread_audit[name] = {}
        for label, lo, hi in bins:
            sub = x[x["spread"].ge(lo) & x["spread"].lt(hi)]
            spread_audit[name][label] = {"rows": int(len(sub)),
                                         "ticker_sides": int(sub[["ticker", "side"]].drop_duplicates().shape[0])}
    dates = sorted(panel["slate_date"].dropna().unique().tolist())
    n_excl = {
        "nov28_29_et_slate_rows_in_source": int(d["slate_date"].isin(BAD_DATES).sum()),
        "nov28_29_ticker_sides_in_paired_panel": int(common["n_excl_nov28_29"].sum()) if len(common) else 0,
        "DNP_ticker_sides_in_three_window_intersection": int(common["is_dnp"].sum()) if len(common) else 0,
        "paired_all_three_windows_but_spread_filter_fail": int((~common["all_windows_spread_le_5c"]).sum()) if len(common) else 0,
        "paired_all_three_windows_ticker_sides": int(common[["ticker", "side"]].drop_duplicates().shape[0]) if len(common) else 0,
        "settled_result_missing_in_source_quotes": int((~d["result_valid"]).sum()),
    }
    return {"results": nresults, "quote_rows_target_5_90m": int(len(d)),
            "quote_ticker_sides_target": int(d[["ticker", "side"]].drop_duplicates().shape[0]),
            "n_excl": n_excl, "window_counts": window_counts,
            "unfiltered_spread_buckets": spread_audit,
            "paired_common_unfiltered": int(common[["ticker", "side"]].drop_duplicates().shape[0]) if len(common) else 0,
            "paired_common_primary_spread_le_5c": int(len(panel)),
            "n_days": int(len(dates)), "date_min": dates[0] if dates else None,
            "date_max": dates[-1] if dates else None,
            "et_slate_dates": dates,
            "n_games": int(panel["gid"].nunique()) if len(panel) else 0,
            "primary_by_sport": {str(k): int(v) for k, v in panel.groupby("sport").size().items()},
            "primary_by_market_group": {str(k): int(v) for k, v in panel.groupby("market_group").size().items()},
            "primary_by_ask_band": {str(k): int(v) for k, v in panel.groupby("ask_band").size().items()},
            "dnp_sets": {"nba_player_dates": len(dnp_nba), "nhl_player_dates": len(dnp_nhl)}}


def make_report(out):
    cov = out["data_coverage"]
    main = out["headline"]
    lines = [
        "# SLQ-067 — Pre-tip timing & spread-stability execution drag",
        "",
        f"- Study: SLQ-067; generated: {out['generated_utc']}; bootstrap B={B}.",
        f"- Verdict: **{out['verdict']}**. Confidence: **{out['confidence']}**.",
        "",
        "## Strongest counterargument, tested head-on",
        "Waiting for efficient-looking or stable quotes can select already-picked-over legs; lower spreads can be offset by changed asks or outcome drift. The primary panel therefore keeps only the exact same settled ticker-side observed in E1, E2, and E3, reports paired ask/spread/fee/realized outcome metrics, and separately compares E4/E5 to controls standardized to the control ask-band mix. These are observational timing comparisons, not randomized execution trials.",
        "",
        "## Coverage and design",
        f"- Real-Kalshi F3 rows: {cov['quote_rows_target_5_90m']:,}; common ticker-sides across all three windows before the <=5c filter: {cov['paired_common_unfiltered']:,}; primary paired rows after all-window <=5c filter and DNP/date exclusions: {cov['paired_common_primary_spread_le_5c']:,}.",
        f"- ET slate dates: {cov['n_days']} ({cov['date_min']}..{cov['date_max']}); games={cov['n_games']:,}. Nov 28-29 are excluded after UTC->America/New_York conversion; exclusions logged in JSON `n_excl`.",
        f"- Primary common-panel composition: sports={cov['primary_by_sport']}; market groups={cov['primary_by_market_group']}. Any absent sport/type has no supported timing result; the strict intersection is not a valid proxy for NBA/NHL or props.",
        "- E1 = nearest observation in T-90..T-60 (target T-75); E2 = nearest in T-40..T-20 (target T-30); E3 = nearest in T-15..T-5 (target T-10). The selected real asks and bids are joined by ticker-side to settled `results.jsonl` outcomes.",
        "- Main paired cohort requires each of E1/E2/E3 spreads <=5c, positive executable bid/ask, settled binary outcome, and no NBA/NHL prop DNP. The unfiltered-window spread distribution is audited in JSON.",
        "- No model fitting: arms and thresholds were fixed before measurement. OOS metadata is zero training seasons and test season 2026-27; no data-selected parameters or label-based tuning.",
        "- Exact taker fee: `ceil(0.07*p*(1-p)*100)/100`. Per-leg ROI is `(y-ask-fee)/(ask+fee)`; fee-inclusive execution drag is `(ask+fee-y)`; no `translated_main_fair` or synthetic ask rows are used.",
        "",
        "## Per-window levels, stratified",
        "",
        "| Stratum | Window | n | dates/status | spread c | ask c | exact fee c | mean per-leg ROI | aggregate ROI | fee-inclusive drag c |",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|",
    ]
    for r in out["window_metrics_by_stratum"]:
        lines.append(f"| {r['stratum']} | {r['window']} | {r['n']:,} | {r['n_days']} / {r['status']} | {r['mean_spread_c']} | {r['mean_ask_c']} | {r['mean_taker_fee_c']} | {r['mean_roi_per_leg']} | {r['aggregate_roi']} | {r['mean_fee_inclusive_drag_c']} |")
    lines += [
        "",
        "## Headline paired differences",
        "Positive ask/spread/fee/cost/drag difference means the first window costs more than E2; positive ROI difference means it performed better.",
        "",
        "| Contrast vs E2 | Metric | Difference | Game-cluster 95% CI | Date-cluster 95% CI | n | dates |",
        "|---|---|---:|---|---|---:|---:|",
    ]
    for r in main["primary_paired"]:
        lines.append(f"| {r['contrast']} | {r['metric']} | {r['estimate']} | {r['ci_game']} | {r['ci_date']} | {r['n']:,} | {r['n_days']} |")
    lines += ["", "## Sport, market-type, and ask-band paired grid", "",
              "These are the predeclared strata from the same common ticker-side cohort. `TOO SHORT` means fewer than 14 ET dates; multiplicity columns use the complete formal grid, including all timing and gate tests.",
              "", "| Stratum | Contrast | Metric | Difference | Date-cluster 95% CI | BH date | Holm date | n | dates/status |",
              "|---|---|---|---:|---|---:|---:|---:|---|"]
    for r in out["formal_tests"]:
        if r["family"] != "paired_timing" or r["stratum"] == "ALL" or r["metric"] not in (
                "spread_c", "ask_c", "fee_c", "roi_row", "drag_c"):
            continue
        lines.append(f"| {r['stratum']} | {r['contrast']} | {r['metric']} | {r['estimate']} | {r['ci_date']} | {r['bh_date']:.4f} | {r['holm_date']:.4f} | {r['n']:,} | {r['n_days']} / {r['status']} |")
    lines += ["", "## E4/E5 gates, ask-band matched", "",
              "Gate-versus-control means are standardized to the E2 control ask-band distribution. This removes gross price-band mix differences; it does not remove within-band selection confounding. Gate estimates require an observed prior quote 15-45 minutes earlier (closest to 30m).",
              "", "| Gate | Metric | Gate minus control | Game 95% CI | Date 95% CI | selected n | dates | matched bands |",
              "|---|---|---:|---|---|---:|---:|---|"]
    for gate in ("gate_E4", "gate_E5"):
        for metric in ("spread_c", "ask_c", "fee_c", "roi_row", "drag_c"):
            g = out["gate_results"].get(f"{gate}|{metric}|game", {})
            dt = out["gate_results"].get(f"{gate}|{metric}|date", {})
            lines.append(f"| {gate} | {metric} | {rnd(g.get('estimate'))} | {g.get('ci95')} | {dt.get('ci95')} | {g.get('n_gate', 0):,} | {g.get('n_days', 'see JSON')} | {', '.join(g.get('matched_bands', []) or [])} |")
    lines += ["", "## Positive model-edge decay audit", "",
              "`model_p` is interpreted as YES probability and inverted for NO rows. To prevent model leakage, only predictions with `model_obs_utc <= snapshot_ts_utc` are used. This is diagnostic only; model_p is not treated as an execution guarantee or standalone ROI claim.",
              "", "| T-60 initial edge | later window | initial n | as-of model n | mean initial edge | later edge | mean change | spread T60 -> later (shrink) | date CI on change | nonnegative edge share | status |",
              "|---:|---|---:|---:|---:|---:|---:|---:|---|---:|---|"]
    for r in out["edge_decay"]:
        lines.append(f"| {r['edge60_threshold']:.0%} | {r['window']} | {r.get('n_initial',0):,} | {r.get('n_model_asof',0):,} | {r.get('edge60_mean')} | {r.get('edge_later_mean')} | {r.get('edge_change_mean')} | {r.get('spread60_c_mean')} -> {r.get('spread_later_c_mean')} ({r.get('spread_shrink_c')}) | {r.get('edge_change_ci_date')} | {r.get('edge_nonnegative_share')} | {r.get('status','TOO SHORT')} |")
    lines += ["", "## Maker adverse-selection diagnostic (not a deployment claim)", "",
              f"Uses `maker_fill_simulator.py` on the derived shadow cache, restricted to 35-95c asks per FBQ-400; total source rows={out['maker_diagnostic']['n_source']:,}, analyzed rows={out['maker_diagnostic']['n']:,}, dates={out['maker_diagnostic']['n_days']} (**{out['maker_diagnostic']['coverage_flag']}**). The strict fill event is `min future side ask <= L`; L is bid or passive-capped bid+1c.",
              "", "| limit | n | fills | fill rate | E[y|fill]-E[y|all] | E[y|fill]-E[y|unfilled] | fill ROI (maker ceil fee; date CI) |",
              "|---|---:|---:|---:|---:|---:|---|"]
    for arm, stat in out["maker_diagnostic"]["arms"].items():
        point = stat["point"]
        cdate = stat.get("ci_date", {}).get("roi_fill_ceil", [None, None])
        lines.append(f"| {arm} | {point['n']:,} | {point['n_fill']:,} | {point['fill_rate']:.3%} | {point['adverse_vs_all']:+.3%} | {point['adverse_vs_unfilled']:+.3%} | {point['roi_fill_ceil']:+.3%} ({cdate}) |")
    lines += ["", "## Inference and guardrails", "",
              f"- Full formal grid: {out['multiplicity']['n_tests']} tests; BH q<=0.05: {out['multiplicity']['bh_game_le_05']} game-cluster / {out['multiplicity']['bh_date_le_05']} date-cluster; Holm<=0.05: {out['multiplicity']['holm_game_le_05']} game / {out['multiplicity']['holm_date_le_05']} date.",
              f"- XRES-033: conservative external 30-day leg-ROI Delta_control is {out['xres033_noise_floor']['delta_control']:.4f}; required lift is >{out['xres033_noise_floor']['threshold']:.4f}. The F3 paired ROI lifts and pass flags are in JSON. This historical all-sport control-noise reference is not specific to timing or a single sport.",
              "- Game- and ET-date-cluster bootstrap uses B=2,000. Circular block bootstrap is not applicable: no compounding path or bankroll-growth claim is made.",
              f"- Maker adverse-selection check: `maker_fill_simulator.py` on `{out['maker_diagnostic']['source']}`; {out['maker_diagnostic']['n_days']} ET dates, coverage `{out['maker_diagnostic']['coverage_flag']}`. It uses strict future min-side-ask <= L fill logic and reports filled-vs-unfilled adverse selection. {out['maker_diagnostic']['interpretation']}.",
              f"- Verified full F3 gate from FBQ-571 parent audit: {out['full_f3_coverage_gate']['trajectory_rows']:,} trajectory rows / {out['full_f3_coverage_gate']['trajectory_et_dates']} ET dates and {out['full_f3_coverage_gate']['results_settled']:,} settled results; global gate pass={out['full_f3_coverage_gate']['local_gate_pass']}. The strict three-window paired intersection is separately flagged TOO SHORT.",
              "- No historical sportsbook ROI, zero-vig ask, standalone maker ROI/EDGE, or live execution claim is made. The maker table is a fill-conditional adverse-selection diagnostic produced by the mandated reusable simulator.",
              "",
              "## Blunt conclusion",
              out["verdict_text"],
              "",
              "Artifacts: this report, JSON results, and reproducible Python analysis script. `MASTER_FINDINGS.md` is Git-tracked; the no-modification guard prevented appending to it.",
              ""]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


def main():
    output_guard = guard_outputs()
    results_df, result_meta = load_results()
    quotes = load_quotes(results_df)
    dnp_nba, dnp_nhl = load_dnp()
    panel, picks, common = build_panel(quotes, dnp_nba, dnp_nhl)
    if panel.empty:
        raise RuntimeError("No common three-window settled ticker-side panel")
    coverage = make_counts(quotes, picks, panel, common, result_meta, dnp_nba, dnp_nhl)
    with FBQ571_JSON.open(encoding="utf-8") as fh:
        parent = json.load(fh)
    parent_data = parent.get("data_coverage", {})
    f3 = parent_data.get("f3_coverage", {})
    f3panel = parent_data.get("f3_panel", {})
    full_f3_gate = {
        "quote_time_log_settled_legs": f3.get("settled_tickers"),
        "quote_time_log_et_dates": f3.get("settled_et_dates"),
        "trajectory_rows": f3panel.get("n_trajectory_rows"),
        "trajectory_tickers": f3panel.get("n_target_tickers"),
        "trajectory_et_dates": f3panel.get("n_target_dates"),
        "results_settled": f3.get("results_settled"),
        "results_dec_et_dates": f3.get("results_dec_et_dates"),
        "minimum_dates": f3.get("min_dates_required", 15),
        "minimum_legs": f3.get("min_legs_required", 23000),
        "parent_gate_pass": bool(f3.get("gate_pass")),
        "local_gate_pass": bool(f3panel.get("n_target_dates", 0) >= 15 and
                                 f3panel.get("n_trajectory_rows", 0) >= 23000 and
                                 f3.get("settled_tickers", 0) >= 23000),
        "source": str(FBQ571_JSON.relative_to(ROOT)),
    }
    tests, timing_headline, gate_results = run_timing_tests(panel)
    window_metrics = window_descriptives(panel)
    decay = edge_decay(panel, picks)
    maker = maker_diagnostic()

    # Primary comparisons: pooled paired timing deltas only (same ticker-side,
    # common cohort). Keep rows for canonical drag/ask/spread/fee/ROI metrics.
    primary = [r for r in timing_headline if r["stratum"] == "ALL" and
               r["metric"] in ("spread_c", "ask_c", "fee_c", "allin_cost_c", "roi_row", "drag_c")]
    # XRES-033 reports 30d leg ROI p95 start-date range; use max represented sport
    # reference among NBA/NCAAB/NHL from the audited report, without refitting it.
    delta_by_sport = {"NBA": .0319, "NCAAB": .1073, "NHL": .0959}
    delta_control = max(delta_by_sport.values())
    xres = {"source": "xres033_agentic_learning_loop_control_vs_variant_drift_audit.md",
            "definition": "external F1/F2 30-day leg ROI 95th-percentile start-date spread; conservative max of represented sports",
            "delta_control_by_sport": delta_by_sport, "delta_control": delta_control,
            "threshold": 2 * delta_control, "comparisons": []}
    for r in primary:
        if r["metric"] != "roi_row":
            continue
        xres["comparisons"].append({"contrast": r["contrast"],
                                    "roi_lift_vs_E2": r["estimate"],
                                    "pass": bool(r["estimate"] is not None and r["estimate"] > 2*delta_control)})
    for gate in ("gate_E4", "gate_E5"):
        r = gate_results.get(f"{gate}|roi_row|game", {})
        xres["comparisons"].append({"contrast": f"{gate}_minus_band_matched_control",
                                    "roi_lift_vs_control": r.get("estimate"),
                                    "pass": bool(r.get("estimate") is not None and r["estimate"] > 2*delta_control)})
    multiplicity = {
        "n_tests": len(tests),
        "bh_game_le_05": sum(t["bh_game"] <= .05 for t in tests),
        "bh_date_le_05": sum(t["bh_date"] <= .05 for t in tests),
        "holm_game_le_05": sum(t["holm_game"] <= .05 for t in tests),
        "holm_date_le_05": sum(t["holm_date"] <= .05 for t in tests),
        "full_test_grid": True,
    }
    significant_gain = any(t["family"] == "paired_timing" and t["metric"] == "drag_c" and
                           t["estimate"] is not None and t["estimate"] < 0 and
                           t["bh_date"] <= .05 and t["holm_date"] <= .05 and not t["too_short"]
                           for t in tests)
    xres_pass = any(r.get("pass") for r in xres["comparisons"])
    if significant_gain and xres_pass:
        verdict = "DEPLOYABLE FIX"
        confidence = "moderate"
        verdict_text = "At least one predeclared timing/gating contrast reduced fee-inclusive realized execution drag with date-cluster multiplicity support and cleared the conservative XRES-033 2x noise floor. This supports an execution-cost change only; it is not betting alpha."
    else:
        verdict = "NO EDGE"
        confidence = "moderate" if coverage["n_days"] >= 14 else "low"
        verdict_text = ("No timing policy cleared the combined deployment bar: a date-clustered fee-inclusive drag reduction surviving full-grid BH and Holm plus the conservative XRES-033 >2x control-noise floor. Any lower observed spread is therefore not a verified deployable benefit net of the ask/outcome drift and selection effects. No independent taker alpha is established.")
    dates = coverage["et_slate_dates"]
    out = {
        "study": "SLQ-067", "title": "Pre-tip execution timing and spread-stability gating on FBQ-571 F3 trajectories",
        "generated_utc": pd.Timestamp.now(tz="UTC").isoformat(), "seed": SEED,
        "bootstrap_B": B, "bootstrap": {"clusters": ["game_key", "ET slate_date"],
                                           "paired_circular_block": "not applicable; no compounding paths",
                                           "nov28_29_excluded": True},
        "metadata": {"train_seasons": [], "test_seasons": sorted({season_for_date(d) for d in dates}),
                     "date_min": coverage["date_min"], "date_max": coverage["date_max"],
                     "n_days": coverage["n_days"], "n": coverage["paired_common_primary_spread_le_5c"],
                     "n_excl": coverage["n_excl"], "strict_chronological_oos": True,
                     "fitting_or_scoring_on_nov28_29": False,
                     "season_split_note": "fixed predeclared arms; no training/fitting; Dec-2026 test slate is 2026-27"},
        "output_guard": output_guard,
        "data_coverage": coverage,
        "full_f3_coverage_gate": full_f3_gate,
        "policy_definitions": {
            "E1_early_75": "nearest real Kalshi quote in T-90..T-60, target T-75",
            "E2_mid_30": "nearest real Kalshi quote in T-40..T-20, target T-30",
            "E3_late_10": "nearest real Kalshi quote in T-15..T-5, target T-10",
            "E4_stable_spread": "E2 spread <=2c and observed closest prior 30m midpoint absolute move <2c",
            "E5_post_jump_freeze": "E2 eligible only when observed closest prior 30m midpoint absolute move <3c",
            "common_ticker_side": "ticker+side must have settled valid quote in all three windows; game/date/outcome agree",
        },
        "paired_timing_results": timing_headline,
        "window_metrics_by_stratum": window_metrics,
        "gate_results": gate_results,
        "edge_decay": decay,
        "formal_tests": tests,
        "multiplicity": multiplicity,
        "xres033_noise_floor": xres,
        "maker_diagnostic": maker,
        "headline": {"primary_paired": primary},
        "verdict": verdict, "confidence": confidence, "verdict_text": verdict_text,
        "claims_guard": {"translated_main_fair_used": 0, "real_kalshi_asks_only": True,
                          "exact_ceil_taker_fee": True, "maker_claims": "diagnostic only; simulator enforced",
                          "historical_roi_claims": 0, "live_orders_or_apis": 0},
    }
    OUT_JSON.write_text(json.dumps(out, indent=2, allow_nan=False, default=str) + "\n", encoding="utf-8")
    make_report(out)
    # A tracked MASTER_FINDINGS.md is protected by the user's no-modification rule.
    out["master_findings_append"] = {"path": str(MASTER.relative_to(ROOT)),
                                     "git_tracked": git_tracked(MASTER),
                                     "appended": False,
                                     "reason": "tracked report protected by explicit no-modification guard"}
    OUT_JSON.write_text(json.dumps(out, indent=2, allow_nan=False, default=str) + "\n", encoding="utf-8")
    print(json.dumps({"study": "SLQ-067", "verdict": verdict, "confidence": confidence,
                      "n": out["metadata"]["n"], "n_days": out["metadata"]["n_days"],
                      "paired_common": coverage["paired_common_unfiltered"],
                      "tests": multiplicity["n_tests"],
                      "bh_date": multiplicity["bh_date_le_05"],
                      "holm_date": multiplicity["holm_date_le_05"],
                      "maker_days": maker["n_days"], "outputs": [str(OUT_JSON), str(OUT_MD)]},
                     separators=(",", ":")))


if __name__ == "__main__":
    main()
