#!/usr/bin/env python3
"""Round 545: Scout #396 exposed real-Kalshi test of the NBA one-point margin band.

Kalshi NBA moneyline mid minus the same team's "wins by over 1.5" spread-rung
mid implies P(team wins by exactly 1).  Scored on already-settled real-Kalshi
quote_time_log snapshots (Dec 3-25, 2026 PT) against completed finals in
data/raw/nba_v2/updates/2026-12-26/*.json.

STRICTLY READ-ONLY on quote snapshots, summaries/updates and engine fee
functions.  Writes only inside research/model_continuous/round_545/ plus the
look ledger registration through research/model_continuous/look_ledger.py.
"""
from __future__ import annotations

import collections
import glob
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
ROUND = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "research/model_continuous"))

from engine import shadow_fixes as sf  # read-only exact ceil fee
import look_ledger

SAMPLE_ID = "nba_ml_vs_1p5_onepoint_band_qtl_dec3_25_exposed_2026"
ROUND_ID = "545"
N_LOOKS = 3
SEED = 2026545
N_BOOT = 2000
BAND_LO, BAND_HI = 0.35, 0.65
MID_LO, MID_HI = 0.45, 0.55

QUOTE_GLOB = str(ROOT / "research/model_continuous/quote_time_log/log/snap_*.parquet")
UPDATES_GLOB = str(ROOT / "data/raw/nba_v2/updates/2026-12-26/*.json")

OUT_RESULT = ROUND / "result.json"
OUT_LEGS = ROUND / "legs_onepoint.csv"

KALSHI_TO_ESPN = {
    "GSW": "GS", "NYK": "NY", "NOP": "NO", "SAS": "SA", "WAS": "WSH", "UTA": "UTAH",
}


def cluster_boot_mean(values, clusters, n_draws=N_BOOT, seed=SEED):
    """Game-cluster percentile bootstrap for the mean; returns effect, CI, raw p."""
    values = np.asarray(values, dtype=float)
    n = len(values)
    if n == 0:
        return None
    cl_map = collections.defaultdict(list)
    for i, c in enumerate(clusters):
        cl_map[str(c)].append(i)
    keys = list(cl_map.keys())
    k = len(keys)
    c_sum = np.array([float(np.sum(values[cl_map[g]])) for g in keys], dtype=float)
    c_n = np.array([float(len(cl_map[g])) for g in keys], dtype=float)
    if k < 5:
        return {
            "n": int(n), "games": int(k), "effect": float(np.mean(values)),
            "ci": None, "boot_sd": None, "raw_p": None,
            "note": "insufficient_clusters(<5); CI and p not reported",
        }
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, k, size=(n_draws, k))
    boot = c_sum[idx].sum(axis=1) / c_n[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    effect = float(np.mean(values))
    sd = float(np.std(boot, ddof=1))
    if sd == 0.0:
        p = 0.0 if effect != 0.0 else 1.0
    else:
        p = float(math.erfc(abs(effect) / sd / math.sqrt(2.0)))
    return {
        "n": int(n), "games": int(k), "effect": effect,
        "ci": [float(lo), float(hi)], "boot_sd": sd, "raw_p": p,
    }


def holm(pvals, alpha=0.05):
    m = len(pvals)
    order = sorted(range(m), key=lambda i: pvals[i])
    adj = [1.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, (m - rank) * pvals[i])
        running = max(running, val)
        adj[i] = running
    return adj, [a <= alpha for a in adj]


def team_key_spread(ticker):
    suffix = str(ticker).split("-")[-1]
    return re.sub(r"\d+$", "", suffix)


def load_settled_games():
    settled = {}
    for f in sorted(glob.glob(UPDATES_GLOB)):
        d = json.load(open(f))
        for e in d.get("events", []):
            comp = (e.get("competitions") or [{}])[0]
            st = comp.get("status", {})
            if not st.get("type", {}).get("completed"):
                continue
            cs = {c.get("homeAway"): c for c in comp.get("competitors", [])}
            if "home" not in cs or "away" not in cs:
                continue
            settled[str(e.get("id"))] = {
                "home": cs["home"]["team"]["abbreviation"],
                "away": cs["away"]["team"]["abbreviation"],
                "home_score": int(cs["home"]["score"]),
                "away_score": int(cs["away"]["score"]),
                "detail": st.get("type", {}).get("detail"),
                "period": st.get("period"),
                "source_file": Path(f).name,
            }
    return settled


def main():
    # 1) Preflight look capacity BEFORE reading any outcome values.
    existing_looks = look_ledger.look_count(SAMPLE_ID)
    if existing_looks == 0:
        preflight = look_ledger.check_planned_looks({SAMPLE_ID: N_LOOKS})
    elif existing_looks == N_LOOKS:
        preflight = {SAMPLE_ID: {"existing": existing_looks, "planned": N_LOOKS,
                                 "remaining": 0, "already_registered": True}}
    else:
        raise RuntimeError(f"unexpected existing look count {existing_looks}")
    print("look preflight", preflight)

    # 2) Settled game membership (no outcome metric computed here).
    settled_games = load_settled_games()
    print(f"completed games in updates: {len(settled_games)}")

    # 3) Load quote snapshots: NBA moneyline + line==1.5 spread rung.
    cols = ["side", "sport", "series", "ticker", "game_id", "game_date_pt",
            "snapshot_ts_utc", "minutes_to_tip", "pregame", "ask_valid",
            "yes_bid", "yes_ask", "no_bid", "no_ask", "mid", "line", "bid", "ask"]
    files = sorted(glob.glob(QUOTE_GLOB))
    frames = []
    for f in files:
        t = pq.read_table(f, columns=cols).to_pandas()
        t = t[(t["sport"] == "NBA") & (t["series"].isin(["KXNBAGAME", "KXNBASPREAD"]))]
        if len(t):
            frames.append(t)
    q = pd.concat(frames, ignore_index=True)
    q["team_abbr"] = np.where(
        q["series"] == "KXNBAGAME",
        q["ticker"].str.rsplit("-", n=1).str[-1],
        q["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True),
    )
    q = q[(q["series"] == "KXNBAGAME")
          | ((q["series"] == "KXNBASPREAD") & (q["line"] == 1.5))].copy()

    qual = q[
        (q["pregame"] == True) & (q["ask_valid"] == True)
        & q["bid"].notna() & q["ask"].notna() & q["mid"].notna()
        & q["minutes_to_tip"].between(5, 240)
    ].copy()
    qual["snap"] = qual["snapshot_ts_utc"]

    yes = qual[qual["side"] == "yes"].copy()
    # game-snapshots with both teams' ML + both teams' 1.5 rungs (4 distinct tickers)
    g = yes.groupby(["game_id", "snap"]).agg(
        ml_n=("ticker", lambda s: yes.loc[s.index][yes.loc[s.index, "series"] == "KXNBAGAME"]["ticker"].nunique()),
        sp_n=("ticker", lambda s: yes.loc[s.index][yes.loc[s.index, "series"] == "KXNBASPREAD"]["ticker"].nunique()),
        game_date_pt=("game_date_pt", "first"),
        mtt=("minutes_to_tip", "mean"),
    ).reset_index()
    g = g[(g["ml_n"] == 2) & (g["sp_n"] == 2)].copy()
    g["settled"] = g["game_id"].astype(str).isin(settled_games)
    n_eligible_unsettled = int(g.loc[~g["settled"], "game_id"].nunique())
    g = g[g["settled"]].copy()
    g["dist"] = (g["mtt"] - 30.0).abs()
    # smallest |mtt-30|; ties broken by LATER snapshot_ts_utc (per PREREG)
    g = g.sort_values(["game_id", "dist", "snap"], ascending=[True, True, False])
    sel = g.drop_duplicates("game_id", keep="first").copy()
    print(f"snapshots on disk={len(files)}; eligible game-snapshots(settled)={len(g)}; "
          f"selected settled games={len(sel)}; unsettled games with 4 tickers={n_eligible_unsettled}")

    keys = sel[["game_id", "snap"]]
    yes = yes.merge(keys, on=["game_id", "snap"], how="inner")
    no = qual[qual["side"] == "no"].merge(keys, on=["game_id", "snap"], how="inner")
    no["team_abbr"] = np.where(
        no["series"] == "KXNBAGAME",
        no["ticker"].str.rsplit("-", n=1).str[-1],
        no["ticker"].str.rsplit("-", n=1).str[-1].str.replace(r"\d+$", "", regex=True),
    )

    ml = yes[yes["series"] == "KXNBAGAME"][
        ["game_id", "team_abbr", "ticker", "mid", "ask", "bid", "yes_bid", "yes_ask"]
    ].copy()
    sp = yes[yes["series"] == "KXNBASPREAD"][
        ["game_id", "team_abbr", "ticker", "mid", "ask", "bid", "yes_bid", "yes_ask"]
    ].copy()
    sp_no = no[no["series"] == "KXNBASPREAD"][
        ["game_id", "team_abbr", "ask", "no_ask"]
    ].rename(columns={"ask": "no_ask_row"})

    ts = ml.merge(sp, on=["game_id", "team_abbr"], suffixes=("_ml", "_sp"))
    ts = ts.merge(sp_no[["game_id", "team_abbr", "no_ask_row"]], on=["game_id", "team_abbr"], how="left")
    ts["no_ask_sp"] = 1.0 - ts["yes_bid_sp"]
    ts["no_ask_diff"] = (ts["no_ask_sp"] - ts["no_ask_row"]).abs()

    ts["q_win1"] = ts["mid_ml"] - ts["mid_sp"]
    ts["fee_ml"] = sf.kalshi_taker_fee_ceil(ts["ask_ml"].to_numpy())
    ts["fee_no"] = sf.kalshi_taker_fee_ceil(ts["no_ask_sp"].to_numpy())
    ts["total_cost"] = ts["ask_ml"] + ts["no_ask_sp"] + ts["fee_ml"] + ts["fee_no"]
    ts["cost_fee"] = ts["total_cost"] - 1.0
    ts["cost_quoted"] = ts["ask_ml"] - ts["yes_bid_sp"]
    ts = ts.merge(sel[["game_id", "snap", "game_date_pt", "mtt"]], on="game_id", how="left")

    # 4) Join completed finals and compute outcomes.
    def outcome(row):
        st = settled_games[str(row["game_id"])]
        kmap = KALSHI_TO_ESPN.get(row["team_abbr"], row["team_abbr"])
        if kmap == st["home"]:
            margin = st["home_score"] - st["away_score"]
        elif kmap == st["away"]:
            margin = st["away_score"] - st["home_score"]
        else:
            raise RuntimeError(f"team mismatch {row['game_id']} {row['team_abbr']} {st}")
        return margin

    ts["margin"] = ts.apply(outcome, axis=1)
    ts["y_win1"] = (ts["margin"] == 1).astype(float)
    ts["y_lose1"] = (ts["margin"] == -1).astype(float)
    ts["edge_realized_minus_implied"] = ts["y_win1"] - ts["q_win1"]
    ts["edge_exec_fee"] = ts["y_win1"] - ts["cost_fee"]

    ts = ts.sort_values(["game_date_pt", "game_id", "team_abbr"]).reset_index(drop=True)
    ts.to_csv(OUT_LEGS, index=False)

    n_teamsides = len(ts)
    n_games = ts["game_id"].nunique()
    n_dates = ts["game_date_pt"].nunique()
    assert n_teamsides == 218 and n_games == 109, (n_teamsides, n_games)
    assert int(ts["no_ask_diff"].max() * 1e9) == 0 or ts["no_ask_diff"].max() < 1e-12

    band35 = ts["mid_ml"].between(BAND_LO, BAND_HI)
    band45 = ts["mid_ml"].between(MID_LO, MID_HI)

    looks = [
        {"variant": "onepoint_35_65_realized_minus_implied",
         "mask": band35.to_numpy(), "metric": "edge_realized_minus_implied"},
        {"variant": "onepoint_45_55_realized_minus_implied",
         "mask": band45.to_numpy(), "metric": "edge_realized_minus_implied"},
        {"variant": "onepoint_35_65_execution_profit_fee",
         "mask": band35.to_numpy(), "metric": "edge_exec_fee"},
    ]
    look_out = []
    for lk in looks:
        sub = ts[lk["mask"]]
        r = cluster_boot_mean(sub[lk["metric"]].to_numpy(), sub["game_id"].to_numpy())
        r["variant"] = lk["variant"]
        r["metric"] = lk["metric"]
        look_out.append(r)
    pvals = [r["raw_p"] for r in look_out]
    adj, rej = holm(pvals)
    for r, a, j in zip(look_out, adj, rej):
        r["holm_p"] = float(a)
        r["holm_reject_0.05"] = bool(j)
        print("LOOK", r["variant"], "n", r["n"], "games", r["games"],
              "effect", round(r["effect"], 6),
              "ci", [round(x, 6) for x in r["ci"]],
              "raw_p", f"{r['raw_p']:.3g}", "holm_p", f"{r['holm_p']:.3g}")

    # register in the look ledger (idempotent)
    for r in look_out:
        look_ledger.register_look(SAMPLE_ID, ROUND_ID, r["variant"], r["effect"], r["ci"], r["n"])

    # 5) Descriptive (not registered).
    def clopper_pearson(k, n, alpha=0.05):
        """Exact two-sided binomial CI (Clopper-Pearson); works at k=0 and k=n."""
        if n == 0:
            return [None, None]
        try:
            from scipy.stats import beta as _beta
            lo = 0.0 if k == 0 else float(_beta.ppf(alpha / 2.0, k, n - k + 1))
            hi = 1.0 if k == n else float(_beta.ppf(1.0 - alpha / 2.0, k + 1, n - k))
            return [lo, hi]
        except Exception:
            lo = 0.0 if k == 0 else float(k / (n + 1))
            hi = 1.0 if k == n else float(min(1.0, (k + 1) / n))
            return [lo, hi]

    def band_stats(mask):
        s = ts[mask]
        n = len(s)
        k = int(s["y_win1"].sum())
        ci = clopper_pearson(k, n)
        implied = float(s["q_win1"].mean()) if n else None
        return {
            "team_sides": int(n),
            "games": int(s["game_id"].nunique()),
            "mean_ml_mid": float(s["mid_ml"].mean()) if n else None,
            "mean_q_win1": implied,
            "median_q_win1": float(s["q_win1"].median()) if n else None,
            "realized_win1_count": k,
            "realized_win1_rate": float(s["y_win1"].mean()) if n else None,
            "realized_win1_exact_binom_ci95": ci,
            "implied_mean_inside_exact_ci": bool(ci[0] <= implied <= ci[1]) if implied is not None and ci[0] is not None else None,
            "realized_lose1_count": int(s["y_lose1"].sum()),
            "realized_lose1_rate": float(s["y_lose1"].mean()) if n else None,
            "mean_edge_realized_minus_implied": float(s["edge_realized_minus_implied"].mean()) if n else None,
            "mean_cost_quoted": float(s["cost_quoted"].mean()) if n else None,
            "mean_cost_fee": float(s["cost_fee"].mean()) if n else None,
            "mean_edge_exec_fee": float(s["edge_exec_fee"].mean()) if n else None,
        }

    band_breakdown = {
        "all": band_stats(pd.Series(True, index=ts.index)),
        "ml_35_45": band_stats(ts["mid_ml"].between(0.35, 0.45)),
        "ml_45_55": band_stats(band45),
        "ml_55_65": band_stats(ts["mid_ml"].between(0.55, 0.65)),
    }

    # q2 by the scout's complementary formula vs opponent ladder difference
    ts["q_lose1_opp"] = np.nan
    opp_q = ts.set_index(["game_id", "team_abbr"])["q_win1"].to_dict()
    # map opponent team per game
    teams_by_game = ts.groupby("game_id")["team_abbr"].apply(list).to_dict()
    q_lose = []
    q_lose_scout = []
    for _, row in ts.iterrows():
        tlist = teams_by_game[row["game_id"]]
        opp = [x for x in tlist if x != row["team_abbr"]][0]
        qo = opp_q[(row["game_id"], opp)]
        q_lose.append(qo)
        # scout formula: [1 - mid(opp wins by >1.5)] - mid(ML team)
        q_lose_scout.append((1.0 - ts.loc[(ts["game_id"] == row["game_id"]) & (ts["team_abbr"] == opp), "mid_sp"].iloc[0]) - row["mid_ml"])
    ts["q_lose1_opp"] = q_lose
    ts["q_lose1_scout"] = q_lose_scout

    desc = {
        "cohort": {
            "team_sides": int(n_teamsides),
            "games": int(n_games),
            "dates": int(n_dates),
            "date_min": str(ts["game_date_pt"].min()),
            "date_max": str(ts["game_date_pt"].max()),
            "kalshi_market_tickers_quoted": int(ts["ticker_ml"].nunique() + ts["ticker_sp"].nunique()),
            "snapshot_files_scanned": int(len(files)),
            "unsettled_games_with_4_tickers_excluded": int(n_eligible_unsettled),
            "mean_minutes_to_tip": float(ts["mtt"].mean()),
            "max_abs_no_ask_identity_diff": float(ts["no_ask_diff"].max()),
        },
        "bound_checks": {
            "q_win1_negative_count": int((ts["q_win1"] < 0).sum()),
            "q_win1_negative_rows": ts.loc[ts["q_win1"] < 0, ["game_id", "team_abbr", "mid_ml", "mid_sp", "q_win1"]].to_dict("records"),
            "q_win1_min": float(ts["q_win1"].min()),
            "q_win1_max": float(ts["q_win1"].max()),
            "ml_ask_lt_bid_count": int((ts["ask_ml"] < ts["bid_ml"]).sum()),
            "spread_ask_lt_bid_count": int((ts["ask_sp"] < ts["bid_sp"]).sum()),
        },
        "band_breakdown": band_breakdown,
        "game_level": {
            "games_abs_margin_1": int(ts.groupby("game_id")["margin"].first().abs().eq(1).sum()),
            "games_abs_margin_1_rate": float(ts.groupby("game_id")["margin"].first().abs().eq(1).mean()),
            "games_abs_margin_1_exact_binom_ci95": clopper_pearson(
                int(ts.groupby("game_id")["margin"].first().abs().eq(1).sum()), int(ts["game_id"].nunique())),
            "games_margin_plusminus_1_team_sides": int((ts["y_win1"].sum() + ts["y_lose1"].sum())),
        },
        "execution_caveat": {
            "note": "Bootstrap percentile CIs with 0 or 1 realized events are degenerate "
                    "(they reflect quote dispersion, not event-rate uncertainty); exact "
                    "Clopper-Pearson binomial CIs are reported in band_breakdown.",
            "band_35_65_mean_cost_fee": float(ts.loc[band35, "cost_fee"].mean()),
            "band_35_65_realized_win1_exact_upper95": clopper_pearson(
                int(ts.loc[band35, "y_win1"].sum()), int(band35.sum()))[1],
            "band_45_55_mean_q_win1": float(ts.loc[band45, "q_win1"].mean()),
            "band_45_55_realized_win1_exact_upper95": clopper_pearson(
                int(ts.loc[band45, "y_win1"].sum()), int(band45.sum()))[1],
        },
        "q_lose1_comparison": {
            "mean_abs_opp_vs_scout_formula_diff": float((ts["q_lose1_opp"] - ts["q_lose1_scout"]).abs().mean()),
            "realized_lose1_rate": float(ts["y_lose1"].mean()),
            "mean_q_lose1_opp": float(ts["q_lose1_opp"].mean()),
            "mean_q_lose1_scout": float(ts["q_lose1_scout"].mean()),
        },
        "by_date": {
            str(k): {
                "team_sides": int(len(v)),
                "games": int(v["game_id"].nunique()),
                "mean_edge_realized_minus_implied": float(v["edge_realized_minus_implied"].mean()),
            }
            for k, v in ts.groupby("game_date_pt")
        },
        "by_team": {
            str(k): {"team_sides": int(len(v)),
                     "realized_win1": int(v["y_win1"].sum()),
                     "mean_q_win1": float(v["q_win1"].mean())}
            for k, v in ts.groupby("team_abbr")
        },
    }

    result = {
        "round": ROUND_ID,
        "sample_id": SAMPLE_ID,
        "prereg": "PREREG.md",
        "scout_hypothesis": "Scout #396 (2026-12-23) NBA ML vs 1.5 spread one-point band",
        "settlement_source": "data/raw/nba_v2/updates/2026-12-26/*.json (completed finals, ESPN game_id)",
        "quote_source": "research/model_continuous/quote_time_log/log/snap_*.parquet",
        "exposed_vs_oos": "exposed real-Kalshi diagnostic; settled before PREREG; 0 held-out OOS",
        "look_preflight": preflight,
        "registered_looks": look_out,
        "descriptive": desc,
        "counts": {
            "exposed_team_sides": int(n_teamsides),
            "exposed_games": int(n_games),
            "exposed_dates": int(n_dates),
            "prospective_n": 0,
            "held_out_oos": 0,
            "clock_snapshots": 0,
            "promotions": 0,
        },
        "no_promotion": True,
    }
    with open(OUT_RESULT, "w") as fh:
        json.dump(result, fh, indent=2, sort_keys=False, default=str)
    print("wrote", OUT_RESULT, "and", OUT_LEGS)
    print("counts", result["counts"])


if __name__ == "__main__":
    main()
