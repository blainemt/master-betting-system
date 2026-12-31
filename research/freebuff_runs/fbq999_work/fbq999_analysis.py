#!/usr/bin/env python3
"""FBQ-999: Dabble 16-leg Hedge payouts, targeted Kalshi NO/Opposite hedges, holding and cash-outs.

Research-only. Reads exported research parquet/json inputs from AGENT37_INPUT_DIR (or local
research/freebuff_runs/fbq999_work/input). Writes compact JSON + OOS preds CSV to AGENT37_OUTPUT_DIR.
No SQLite, no live APIs, no secrets, no DB writes.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

ROOT = Path("/workspace/master-betting")
RUNS = ROOT / "research/freebuff_runs"
WORK = RUNS / "fbq999_work"

def _resolve_input() -> Path:
    cands = []
    env = os.environ.get("AGENT37_INPUT_DIR")
    if env:
        p = Path(env)
        cands += [p, p / "input", p / "fbq999_input"]
    cands += [WORK / "input", Path.cwd(), Path.cwd() / "input"]
    for c in cands:
        if (c / "f3_legs.parquet").exists() and (c / "fs_legs.parquet").exists():
            return c
    raise FileNotFoundError(f"fbq999 inputs not found in {cands}")

def _resolve_output() -> Path:
    env = os.environ.get("AGENT37_OUTPUT_DIR")
    out = Path(env) if env else (WORK / "out")
    out.mkdir(parents=True, exist_ok=True)
    return out

IN = _resolve_input()
OUT = _resolve_output()
SEED = 9992026
N_BOOT = 600
N_SLIPS_F3 = 20
N_SLIPS_HIST = 10
FEE_RATE = 0.07

PAYOUT_TABLE = {0: 10000.0, 1: 250.0, 2: 20.0, 3: 8.0, 4: 3.0, 5: 1.0, 6: 0.5}

LEDGER: list[dict] = []
_rng_counter = 0

def log(msg: str) -> None:
    print(f"[fbq999] {msg}", flush=True)

def hseed(*parts) -> int:
    s = "|".join(map(str, parts))
    return int.from_bytes(hashlib.sha256(s.encode()).digest()[:8], "little") % (2**31 - 1)

def fee_ceil(p: float) -> float:
    p = float(min(max(p, 0.0), 1.0))
    return math.ceil(FEE_RATE * p * (1.0 - p) * 100.0 - 1e-9) / 100.0

def payout_for_misses(m: int) -> float:
    return PAYOUT_TABLE.get(int(m), 0.0)

def add_ledger(test_id: str, family: str, fold: str, metric: str, obs, p_value, note: str = "", extra=None):
    LEDGER.append({
        "test_id": test_id, "family": family, "fold": fold, "metric": metric,
        "obs": None if obs is None or (isinstance(obs, float) and not np.isfinite(obs)) else float(obs),
        "p_value": None if p_value is None or (isinstance(p_value, float) and not np.isfinite(p_value)) else float(p_value),
        "note": note, "extra": extra or {},
    })

def cluster_bootstrap_stats(values: np.ndarray, clusters: np.ndarray, kind: str = "mean",
                            outlay: np.ndarray | None = None, n_boot: int = N_BOOT, seed: int | None = None):
    """Return obs, 95% CI, two-sided p, one-sided p(P<=0). kind=mean|ratio."""
    values = np.asarray(values, dtype=float)
    clusters = np.asarray(clusters).astype(str)
    if len(values) == 0:
        return {"obs": None, "ci_low": None, "ci_high": None, "p_two": None, "p_one_le0": None, "n_clusters": 0}
    uniq, inv = np.unique(clusters, return_inverse=True)
    rng = np.random.default_rng((SEED if seed is None else seed) + 17)
    if kind == "ratio":
        outlay = np.asarray(outlay, dtype=float)
        cn = np.bincount(inv, weights=values, minlength=len(uniq))
        co = np.bincount(inv, weights=outlay, minlength=len(uniq))
        obs = float(values.sum() / outlay.sum()) if outlay.sum() != 0 else float("nan")
        idx = rng.integers(0, len(uniq), size=(n_boot, len(uniq)))
        bn = cn[idx].sum(axis=1)
        bo = co[idx].sum(axis=1)
        samples = bn / np.where(bo != 0, bo, np.nan)
    else:
        cm = np.bincount(inv, weights=values, minlength=len(uniq))
        cc = np.bincount(inv, minlength=len(uniq))
        obs = float(values.mean())
        idx = rng.integers(0, len(uniq), size=(n_boot, len(uniq)))
        samples = cm[idx].sum(axis=1) / cc[idx].sum(axis=1)
    samples = samples[np.isfinite(samples)]
    if len(samples) < 20:
        return {"obs": obs, "ci_low": None, "ci_high": None, "p_two": None, "p_one_le0": None, "n_clusters": int(len(uniq))}
    ci = np.percentile(samples, [2.5, 97.5]).tolist()
    p_le = float((samples <= 0).mean())
    p_ge = float((samples >= 0).mean())
    p_two = min(1.0, 2.0 * min(p_le, p_ge))
    return {"obs": obs, "ci_low": float(ci[0]), "ci_high": float(ci[1]),
            "p_two": float(p_two), "p_one_le0": float(p_le), "n_clusters": int(len(uniq))}

# ---------------- panels ----------------
def load_picks_f3() -> pd.DataFrame:
    df = pq.read_table(IN / "f3_legs.parquet").to_pandas()
    df["side"] = df["side"].astype(str).str.lower()
    yes = df[df["side"] == "yes"].set_index("ticker")
    no = df[df["side"] == "no"].set_index("ticker")
    common = sorted(set(yes.index) & set(no.index))
    y = yes.loc[common]
    n = no.loc[common]
    rows = []
    for side_name, src, opp, pick_hit_col, opp_hit_col in [
        ("yes", y, n, "hit", "hit"),
        ("no", n, y, "hit", "hit"),
    ]:
        pass
    # build two candidate rows per contract, side chosen deterministically later
    for side_name, src, opp in [("yes", y, n), ("no", n, y)]:
        t = src.reset_index()
        t["pick_side"] = side_name
        t["ask_pick"] = t["ask"].astype(float)
        t["ask_hedge"] = opp["ask"].reindex(t["ticker"]).values.astype(float)
        t["mid_other"] = opp["mid"].reindex(t["ticker"]).values.astype(float)
        t["hit_pick"] = t["hit"].astype(int)
        t["hit_other"] = opp["hit"].reindex(t["ticker"]).values.astype(int)
        t["contract_id"] = t["ticker"].astype(str)
        t["date"] = pd.to_datetime(t["et_date"]).dt.strftime("%Y-%m-%d")
        t["sport"] = t["sport"].astype(str).str.upper()
        t["player_key"] = np.where(t["player"].notna(), t["player"].astype(str).str.lower(), t["contract_id"])
        t["game_key"] = t["game_key"].astype(str)
        t["team_key"] = np.where(t["team"].notna(), t["team"].astype(str), t["game_key"])
        t["p_market"] = t["mid"].astype(float)
        t["p_other_market"] = t["mid_other"].astype(float)
        t["model_p"] = t["model_p"].astype(float)
        rows.append(t[["date", "sport", "contract_id", "pick_side", "player_key", "game_key", "team_key",
                       "p_market", "p_other_market", "ask_pick", "ask_hedge", "hit_pick", "hit_other",
                       "model_p", "series", "market_type", "spread", "line"]])
    out = pd.concat(rows, ignore_index=True)
    out["fee_hedge"] = out["ask_hedge"].apply(fee_ceil)
    return out

def load_picks_hist() -> pd.DataFrame:
    df = pq.read_table(IN / "fs_legs.parquet").to_pandas()
    df["date"] = pd.to_datetime(df["date"]).dt.strftime("%Y-%m-%d")
    df["sport"] = df["sport"].astype(str).str.upper()
    df["side"] = df["side"].astype(str).str.upper()
    out_rows = []
    for sport in sorted(df["sport"].unique()):
        d = df[df["sport"] == sport].copy()
        if sport == "NCAAB":
            key = ["date", "gid", "market", "line"]
        else:
            key = ["date", "gid", "player_key", "market", "line"]
        y = d[d["side"] == "YES"].drop_duplicates(key, keep="first").set_index(key)
        n = d[d["side"] == "NO"].drop_duplicates(key, keep="first").set_index(key)
        common = y.index.intersection(n.index)
        y = y.loc[common]
        n = n.loc[common]
        for side_name, src, opp in [("YES", y, n), ("NO", n, y)]:
            t = src.reset_index()
            t["pick_side"] = side_name
            t["ask_pick"] = t["ask"].astype(float)
            t["ask_hedge"] = opp["ask"].reindex(pd.MultiIndex.from_frame(t[key])).values.astype(float)
            t["fair_other"] = opp["fair"].reindex(pd.MultiIndex.from_frame(t[key])).values.astype(float)
            t["hit_pick"] = t["hit"].astype(int)
            t["hit_other"] = opp["hit"].reindex(pd.MultiIndex.from_frame(t[key])).values.astype(int)
            t["contract_id"] = t[key].astype(str).agg("|".join, axis=1)
            t["game_key"] = t["gid"].astype(str)
            if sport == "NCAAB":
                t["player_key"] = t["contract_id"]
                t["team_key"] = t["game_key"]
            else:
                t["player_key"] = t["player_key"].astype(str).str.lower()
                t["team_key"] = t["game_key"]
            t["p_market"] = t["fair"].astype(float)
            t["p_other_market"] = t["fair_other"]
            t["model_p"] = np.nan
            t["spread"] = np.nan
            t["series"] = ""
            t["market_type"] = t["market"].astype(str)
            t["season"] = t["season"].astype(str)
            out_rows.append(t[["date", "sport", "season", "contract_id", "pick_side", "player_key", "game_key",
                               "team_key", "p_market", "p_other_market", "ask_pick", "ask_hedge",
                               "hit_pick", "hit_other", "model_p", "series", "market_type", "spread", "line"]])
    out = pd.concat(out_rows, ignore_index=True)
    out["fee_hedge"] = out["ask_hedge"].apply(fee_ceil)
    return out

def filter_picks(picks: pd.DataFrame, is_f3: bool) -> pd.DataFrame:
    p = picks.copy()
    ok = (
        p["p_market"].between(0.20, 0.80)
        & p["p_other_market"].between(0.20, 0.80)
        & p["ask_pick"].between(0.05, 0.92)
        & p["ask_hedge"].between(0.05, 0.92)
        & p["hit_pick"].isin([0, 1])
        & (p["hit_pick"] + p["hit_other"] == 1)
        & ((p["ask_pick"] - p["p_market"]) <= 0.05 + 1e-9)
        & ((p["ask_hedge"] - p["p_other_market"]) <= 0.05 + 1e-9)
    )
    if is_f3:
        ok = ok & (p["spread"] <= 0.05 + 1e-9)
    else:
        ok = ok & (p["season"].isin(["2023-24", "2024-25", "2025-26"]))
    return p[ok].copy()

def choose_one_side_per_contract(picks: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    df = picks.copy()
    # deterministic side per contract
    df["_s"] = [hseed(seed, c) % 2 for c in df["contract_id"]]
    df = df[((df["_s"] == 0) & (df["pick_side"].isin(["YES", "yes"]))) |
            ((df["_s"] == 1) & (df["pick_side"].isin(["NO", "no"])))]
    return df.drop_duplicates("contract_id").drop(columns=["_s"]).reset_index(drop=True)

def sample_rows(g: pd.DataFrame, k: int, rng) -> pd.DataFrame:
    if len(g) <= k:
        return g
    idx = rng.choice(len(g), size=k, replace=False)
    return g.iloc[np.sort(idx)]

def make_slips(picks: pd.DataFrame, n_slips_per_date: int, source_tag: str, seed: int, strict_ncaab_games: bool) -> list[dict]:
    slips = []
    for (date, sport), g in picks.groupby(["date", "sport"]):
        rng = np.random.default_rng(hseed(seed, source_tag, date, sport))
        if sport == "NCAAB" and strict_ncaab_games:
            games = []
            for gid, gg in g.groupby("game_key"):
                if len(gg) == 0:
                    continue
                games.append(gg.iloc[int(rng.integers(0, len(gg)))])
            if len(games) < 16:
                continue
            gdf = pd.DataFrame(games).reset_index(drop=True)
            pool = sample_rows(gdf, min(20, len(gdf)), rng)
            if len(pool) < 16:
                continue
            for _ in range(n_slips_per_date):
                for attempt in range(60):
                    sub = pool.iloc[np.sort(rng.choice(len(pool), size=16, replace=False))]
                    if sub["game_key"].nunique() >= 2:
                        slips.append({"date": date, "sport": sport, "source": source_tag, "legs": sub.to_dict("records")})
                        break
        elif sport == "NCAAB":
            # F3 relaxed: unique contract; require at least 2 games
            if len(g) < 16:
                continue
            pool = sample_rows(g, min(20, len(g)), rng)
            for _ in range(n_slips_per_date):
                for attempt in range(60):
                    sub = pool.iloc[np.sort(rng.choice(len(pool), size=16, replace=False))]
                    if sub["game_key"].nunique() >= 2:
                        slips.append({"date": date, "sport": sport, "source": source_tag, "legs": sub.to_dict("records")})
                        break
        else:
            # props sports: one pick per player in pool, unique players in slip
            per_player = []
            for pl, gg in g.groupby("player_key"):
                per_player.append(gg.iloc[int(rng.integers(0, len(gg)))])
            if len(per_player) < 16:
                continue
            gdf = pd.DataFrame(per_player).reset_index(drop=True)
            # historical NHL has only 1 game per date; allow 1 gid but flag same-game
            min_teams = 1 if (source_tag.startswith("hist") and sport == "NHL") else 2
            if gdf["team_key"].nunique() < min_teams:
                continue
            pool = sample_rows(gdf, min(20, len(gdf)), rng)
            if len(pool) < 16:
                continue
            for _ in range(n_slips_per_date):
                for attempt in range(60):
                    sub = pool.iloc[np.sort(rng.choice(len(pool), size=16, replace=False))]
                    if sub["player_key"].nunique() == 16 and sub["team_key"].nunique() >= min_teams:
                        slips.append({"date": date, "sport": sport, "source": source_tag, "legs": sub.to_dict("records")})
                        break
    return slips

def expected_payout_misses(p_list: list[float]) -> float:
    dp = np.zeros(len(p_list) + 1, dtype=float)
    dp[0] = 1.0
    for p in p_list:
        q = 1.0 - p
        nxt = np.zeros_like(dp)
        nxt[:-1] += dp[:-1] * p
        nxt[1:] += dp[:-1] * q
        dp = nxt
    return float(sum(dp[m] * payout_for_misses(m) for m in range(len(dp))))

def evaluate_slips(slips: list[dict]) -> pd.DataFrame:
    recs = []
    hedge_specs = [("h1_n05", [1], 0.5), ("h1_n1", [1], 1.0), ("h1_n2", [1], 2.0),
                   ("h2_n1", [1, 2], 1.0), ("h1_model_n1", [1], 1.0)]
    for s in slips:
        legs = s["legs"]
        p = np.array([float(l["p_market"]) for l in legs])
        hits = np.array([int(l["hit_pick"]) for l in legs], dtype=int)
        ask_pick = np.array([float(l["ask_pick"]) for l in legs])
        ask_hedge = np.array([float(l["ask_hedge"]) for l in legs])
        fee_h = np.array([float(l["fee_hedge"]) for l in legs])
        costs = ask_hedge + fee_h
        misses = int(16 - hits.sum())
        ret = payout_for_misses(misses)
        dp = expected_payout_misses(p.tolist())
        order_mkt = np.argsort(p, kind="stable")
        mp = np.array([float(l["model_p"]) if (l.get("model_p") is not None and np.isfinite(l.get("model_p"))) else float(l["p_market"]) for l in legs])
        order_model = np.argsort(mp, kind="stable")
        games = [str(l["game_key"]) for l in legs]
        anchor_game = games[int(order_mkt[0])]
        rec = {
            "date": s["date"], "sport": s["sport"], "source": s["source"],
            "n_legs": 16, "hits": int(hits.sum()), "misses": misses, "dabble_ret": float(ret),
            "exp_ret": float(dp), "n_unique_games": len(set(games)),
            "anchor_game": anchor_game,
            "u_net": float(ret - 1.0), "u_outlay": 1.0, "u_roi": float(ret - 1.0),
            "u_severe_half": bool((ret - 1.0) <= -0.5), "u_total_loss": bool(ret == 0.0),
            "weak_p": float(p[int(order_mkt[0])]), "weak_hedge_cost": float(costs[int(order_mkt[0])]),
        }
        for name, idx_list, N in hedge_specs:
            idxs = order_model[:len(idx_list)] if name == "h1_model_n1" else order_mkt[:len(idx_list)]
            hcost = float(costs[idxs].sum())
            hmisses = float(sum(1.0 - hits[i] for i in idxs))
            p_miss = float(sum(1.0 - p[i] for i in idxs))
            net = float(ret - 1.0 + N * (hmisses - hcost))
            outlay = float(1.0 + N * hcost)
            exp_net = float(dp - 1.0 + N * (p_miss - hcost))
            exp_out = float(1.0 + N * hcost)
            rec[f"{name}_net"] = net
            rec[f"{name}_outlay"] = outlay
            rec[f"{name}_roi"] = net / outlay
            rec[f"{name}_exp_net"] = exp_net
            rec[f"{name}_exp_roi"] = exp_net / exp_out
            rec[f"{name}_cost"] = outlay - 1.0
            rec[f"{name}_severe_half"] = bool(net <= -0.5)
            rec[f"{name}_total_loss_payout"] = bool(ret == 0.0)
        recs.append(rec)
    return pd.DataFrame(recs)

def summarize_cell(df: pd.DataFrame, cell_name: str, family: str, fold: str, ledger_enable: bool = True):
    out = {"cell": cell_name, "n_slips": int(len(df)), "n_dates": int(df["date"].nunique()),
           "n_games": int(df["anchor_game"].nunique()) if len(df) else 0,
           "sports": sorted(df["sport"].unique().tolist()) if len(df) else []}
    if len(df) == 0:
        return out
    hedge_names = [("h1_n05", "hedged_weak1_N0.5"), ("h1_n1", "hedged_weak1_N1"),
                   ("h1_n2", "hedged_weak1_N2"), ("h2_n1", "hedged_weak2_N1"),
                   ("h1_model_n1", "hedged_weak_model_N1")]
    # unhedged baseline
    u_metrics = {
        "agg_roi": float(df["u_net"].sum() / df["u_outlay"].sum()),
        "eq_roi": float(df["u_roi"].mean()),
        "mean_net": float(df["u_net"].mean()),
        "exp_ret": float(df["exp_ret"].mean()),
        "exp_roi": float(df["exp_ret"].mean() - 1.0),
        "severe_half_rate": float(df["u_severe_half"].mean()),
        "total_loss_rate": float(df["u_total_loss"].mean()),
        "mean_net_in_total_loss": float(df.loc[df["u_total_loss"], "u_net"].mean()) if df["u_total_loss"].any() else None,
    }
    # boot CI unhedged agg roi
    u_boot_date = cluster_bootstrap_stats(df["u_net"].values, df["date"].values, kind="ratio", outlay=df["u_outlay"].values)
    u_boot_game = cluster_bootstrap_stats(df["u_net"].values, df["anchor_game"].values, kind="ratio", outlay=df["u_outlay"].values)
    u_metrics["agg_roi_date_ci"] = [u_boot_date["ci_low"], u_boot_date["ci_high"]]
    u_metrics["agg_roi_date_p_one"] = u_boot_date["p_one_le0"]
    u_metrics["agg_roi_game_ci"] = [u_boot_game["ci_low"], u_boot_game["ci_high"]]
    out["unhedged"] = u_metrics
    if ledger_enable:
        add_ledger(f"{fold}|{cell_name}|unhedged|agg_roi", family, fold, "agg_roi",
                   u_metrics["agg_roi"], u_boot_date["p_one_le0"], "one-sided p(P<=0)", {"date_ci": u_metrics["agg_roi_date_ci"]})
    cells = {}
    for key, label in hedge_names:
        net = df[f"{key}_net"].values
        outlay = df[f"{key}_outlay"].values
        roi = df[f"{key}_roi"].values
        cost = df[f"{key}_cost"].values
        exp_net = df[f"{key}_exp_net"].values
        exp_roi = df[f"{key}_exp_roi"].values
        agg_roi = float(net.sum() / outlay.sum())
        bd = cluster_bootstrap_stats(net, df["date"].values, kind="ratio", outlay=outlay)
        bg = cluster_bootstrap_stats(net, df["anchor_game"].values, kind="ratio", outlay=outlay)
        diff_net = net - df["u_net"].values
        diff_roi = roi - df["u_roi"].values
        dd = cluster_bootstrap_stats(diff_net, df["date"].values, kind="mean")
        dg = cluster_bootstrap_stats(diff_net, df["anchor_game"].values, kind="mean")
        drd = cluster_bootstrap_stats(diff_roi, df["date"].values, kind="mean")
        severe_half = float(df[f"{key}_severe_half"].mean())
        total_loss = float(df[f"{key}_total_loss_payout"].mean())
        mloss = float(net[df["dabble_ret"].values == 0].mean()) if (df["dabble_ret"].values == 0).any() else None
        sev_red = u_metrics["severe_half_rate"] - severe_half
        cost_per_red = float(cost.mean() / sev_red) if sev_red > 1e-12 else None
        cm = {
            "agg_roi": agg_roi, "eq_roi": float(roi.mean()), "mean_net": float(net.mean()),
            "mean_cost": float(cost.mean()), "exp_ret": float(df["exp_ret"].mean()),
            "exp_net": float(exp_net.mean()), "exp_agg_roi": float(exp_net.sum() / outlay.sum()),
            "exp_eq_roi": float(exp_roi.mean()),
            "agg_roi_date_ci": [bd["ci_low"], bd["ci_high"]], "agg_roi_date_p_one": bd["p_one_le0"],
            "agg_roi_game_ci": [bg["ci_low"], bg["ci_high"]],
            "delta_net_mean": float(diff_net.mean()),
            "delta_net_date_ci": [dd["ci_low"], dd["ci_high"]], "delta_net_date_p_two": dd["p_two"],
            "delta_net_game_ci": [dg["ci_low"], dg["ci_high"]], "delta_net_game_p_two": dg["p_two"],
            "delta_roi_mean": float(diff_roi.mean()),
            "delta_roi_date_ci": [drd["ci_low"], drd["ci_high"]], "delta_roi_date_p_two": drd["p_two"],
            "severe_half_rate": severe_half, "total_loss_rate": total_loss,
            "mean_net_in_total_loss": mloss,
            "severe_half_reduction_vs_unhedged": float(sev_red),
            "cost_per_severe_half_reduction": cost_per_red,
        }
        cells[label] = cm
        if ledger_enable:
            add_ledger(f"{fold}|{cell_name}|{label}|agg_roi", family, fold, "agg_roi",
                       agg_roi, bd["p_one_le0"], "hedged agg ROI one-sided p(P<=0)",
                       {"date_ci": cm["agg_roi_date_ci"], "game_ci": cm["agg_roi_game_ci"]})
            add_ledger(f"{fold}|{cell_name}|{label}|delta_net", family, fold, "delta_net_mean",
                       cm["delta_net_mean"], dd["p_two"], "hedged-unhedged paired mean net",
                       {"date_ci": cm["delta_net_date_ci"], "game_ci": cm["delta_net_game_ci"]})
    out["cells"] = cells
    out["severe_loss_rate_unhedged"] = u_metrics["total_loss_rate"]
    return out

# ---------------- H3 cash-outs ----------------
def analyze_h3():
    ex = json.load(open(IN / "kalshi_closes_extract.json"))
    rows = ex.get("rows", [])
    closed = [r for r in rows if r.get("closed_pt")]
    out_rows = []
    for r in closed:
        try:
            cp = pd.Timestamp(r["closed_pt"])
            if cp.tzinfo is None:
                cp = cp.tz_localize("UTC")
            et = cp.tz_convert("America/New_York")
            et_date = et.strftime("%Y-%m-%d")
            cp_utc = cp.tz_convert("UTC")
        except Exception:
            et_date = None
            cp_utc = None
        res = r.get("settlement_result")
        contracts = float(r.get("contracts") or 0.0)
        rev = float(r.get("revenue") or 0.0)
        stake = float(r.get("stake") or 0.0)
        hold_payout = None
        hold_pnl = None
        exit_adv = None
        if r.get("settlement_found") and res in ("yes", "no"):
            hold_payout = contracts if (res == "yes" and str(r.get("side")).lower() == "yes") else (0.0 if res == "no" else None)
            if hold_payout is not None:
                hold_pnl = hold_payout - stake
                exit_adv = rev - hold_payout
        out_rows.append({
            "ref_id": r.get("ref_id"), "ticker": r.get("ticker"), "slate_date": r.get("slate_date"),
            "closed_pt": r.get("closed_pt"), "et_date": et_date,
            "closed_utc": cp_utc.isoformat() if cp_utc is not None else None,
            "settled_time": r.get("settled_time"), "settlement_found": bool(r.get("settlement_found")),
            "settlement_result": res, "contracts": contracts, "stake": stake, "revenue": rev,
            "yes_price": r.get("yes_price"), "fees": r.get("fees"),
            "hold_payout_if_binary": hold_payout, "exit_minus_hold": exit_adv,
            "exit_pnl": rev - stake, "hold_pnl": hold_pnl,
            "legs_hit_at_close": r.get("legs_hit_at_close"), "legs_open_at_close": r.get("legs_open_at_close"),
            "legs_missed_at_close": r.get("legs_missed_at_close"),
        })
    d = pd.DataFrame(out_rows)
    summary = {
        "n_close_rows_total": len(rows),
        "n_closed_pt": int(len(d)),
        "et_dates": sorted([x for x in d["et_date"].dropna().unique().tolist()]),
        "n_et_dates": int(d["et_date"].nunique()),
        "et_date_counts": d["et_date"].value_counts().to_dict(),
        "settlement_result_counts": d["settlement_result"].fillna("unmatched").value_counts().to_dict(),
        "n_matched_any": int(d["settlement_found"].sum()),
        "n_matched_binary": int(d["exit_minus_hold"].notna().sum()),
        "n_scalar_matched": int(((d["settlement_found"]) & (d["settlement_result"] == "scalar")).sum()),
        "n_unmatched": int((~d["settlement_found"]).sum()),
    }
    b = d[d["exit_minus_hold"].notna()].copy()
    if len(b):
        adv = b["exit_minus_hold"].values.astype(float)
        ci_t = cluster_bootstrap_stats(adv, b["ref_id"].values, kind="mean")
        ci_d = cluster_bootstrap_stats(adv, b["et_date"].values, kind="mean")
        summary.update({
            "binary_n": int(len(b)),
            "binary_et_dates": sorted(b["et_date"].unique().tolist()),
            "binary_n_et_dates": int(b["et_date"].nunique()),
            "mean_exit_minus_hold": float(adv.mean()),
            "median_exit_minus_hold": float(np.median(adv)),
            "share_cashout_better": float((adv > 0).mean()),
            "share_tie": float((adv == 0).mean()),
            "sum_exit_minus_hold": float(adv.sum()),
            "sum_cashout_proceeds": float(b["revenue"].sum()),
            "sum_hold_proceeds": float(b["hold_payout_if_binary"].sum()),
            "sum_stake": float(b["stake"].sum()),
            "ci_ticket": ci_t, "ci_et_date": ci_d,
            "mean_exit_pnl": float(b["exit_pnl"].mean()),
            "mean_hold_pnl": float(b["hold_pnl"].mean()),
            "mean_yes_price_sold": float(pd.to_numeric(b["yes_price"], errors="coerce").mean()),
            "dates_adequate_gate": bool(b["et_date"].nunique() >= 15),
        })
        add_ledger("H3|cashout_minus_hold|ticket_boot", "H3_cashout", "H3_Dec2026", "mean_exit_minus_hold",
                   float(adv.mean()), ci_t["p_two"], "ticket bootstrap two-sided", {"n": int(len(b)), "et_dates": int(b["et_date"].nunique())})
        add_ledger("H3|cashout_minus_hold|et_date_boot", "H3_cashout", "H3_Dec2026", "mean_exit_minus_hold",
                   float(adv.mean()), ci_d["p_two"], "ET-date cluster bootstrap (few dates)", {"n_dates": int(b["et_date"].nunique())})
    summary["rows"] = out_rows
    return summary

# ---------------- feature discovery ----------------
def fit_logit_irls(X: np.ndarray, y: np.ndarray, max_iter: int = 40, ridge: float = 1e-6):
    beta = np.zeros(X.shape[1], dtype=float)
    for _ in range(max_iter):
        z = np.clip(X @ beta, -30, 30)
        mu = 1.0 / (1.0 + np.exp(-z))
        w = np.clip(mu * (1 - mu), 1e-8, None)
        H = (X * w[:, None]).T @ X + ridge * np.eye(X.shape[1])
        g = X.T @ (y - mu) - ridge * beta
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        beta += step
        if np.max(np.abs(step)) < 1e-7:
            break
    return beta

def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))

def brier_ll(y, p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return (p - y) ** 2, -(y * np.log(p) + (1 - y) * np.log(1 - p))

def build_pbp_features():
    base = pq.read_table(IN / "fs_nba_base.parquet").to_pandas()
    base["date_et"] = pd.to_datetime(base["date_et"]).dt.strftime("%Y-%m-%d")
    base["gid"] = base["gid"].astype(str)
    base["pid"] = base["pid"].astype(str)
    lm = pq.read_table(IN / "landmarks.parquet").to_pandas()
    lm["date_et"] = pd.to_datetime(lm["date_et"]).dt.strftime("%Y-%m-%d")
    lm["gid"] = lm["gid"].astype(str)
    lm["pid"] = lm["pid"].astype(str)
    lm["stint_sec"] = pd.to_numeric(lm["stint_sec"], errors="coerce")
    lm["fouls"] = pd.to_numeric(lm["fouls"], errors="coerce")
    lm["margin_abs"] = pd.to_numeric(lm["margin_abs"], errors="coerce")
    lm["elapsed_min"] = pd.to_numeric(lm["elapsed_min"], errors="coerce")
    lm["min_so_far"] = pd.to_numeric(lm["min_so_far"], errors="coerce")
    lm["box_min"] = pd.to_numeric(lm["box_min"], errors="coerce")
    lm["stint_vol_g"] = lm.groupby(["gid", "pid"])["stint_sec"].transform(lambda s: s.max() - s.min() if s.notna().any() else np.nan)
    lm["early_foul_g"] = ((lm["landmark"] == 1) & (lm["fouls"] >= 2)).astype(float)
    lm["close_lm_g"] = ((lm["elapsed_min"] >= 24) & (lm["margin_abs"] <= 5)).astype(float)
    lm["blowout_lm_g"] = (lm["margin_abs"] >= 15).astype(float)
    lm["q4_min_row"] = lm["box_min"] - lm["min_so_far"]
    g = lm.groupby(["gid", "date_et", "pid"], as_index=False).agg(
        stint_vol_game=("stint_vol_g", "max"),
        early_foul=("early_foul_g", "max"),
        close_share=("close_lm_g", "mean"),
        blowout_share=("blowout_lm_g", "mean"),
        box_min=("box_min", "max"),
        q4_min=("q4_min_row", "max"),
    )
    g["early_foul"] = g["early_foul"].astype(float)
    # aggregate per (pid,date_et) then trailing prior 20 dates strictly prior
    p = g.groupby(["pid", "date_et"], as_index=False).agg(
        stint_vol_game=("stint_vol_game", "mean"),
        early_foul=("early_foul", "mean"),
        close_share=("close_share", "mean"),
        blowout_share=("blowout_share", "mean"),
        box_min=("box_min", "mean"),
        q4_min=("q4_min", "mean"),
    )
    p = p.sort_values(["pid", "date_et"]).reset_index(drop=True)
    for c in ["stint_vol_game", "early_foul", "close_share", "blowout_share", "box_min", "q4_min"]:
        p[c + "_prior20"] = p.groupby("pid")[c].transform(lambda s: s.shift(1).rolling(20, min_periods=3).mean())
    # bring back to gid-level rows
    feat_map = g[["gid", "date_et", "pid"]].merge(
        p[["pid", "date_et", "stint_vol_game_prior20", "early_foul_prior20", "close_share_prior20",
           "blowout_share_prior20", "box_min_prior20", "q4_min_prior20"]],
        on=["pid", "date_et"], how="left")
    df = base.merge(feat_map, on=["gid", "date_et", "pid"], how="left")
    pr = pq.read_table(IN / "priors.parquet").to_pandas()
    pr["date_et"] = pd.to_datetime(pr["date"]).dt.strftime("%Y-%m-%d")
    pr["pid"] = pr["pid"].astype(str)
    pr["pts_vol"] = pd.to_numeric(pr["prior_sd_pts"], errors="coerce") / (pd.to_numeric(pr["prior_pts_per_game"], errors="coerce") + 0.5)
    pr.loc[pd.to_numeric(pr["n_prior"], errors="coerce") < 3, "pts_vol"] = np.nan
    df = df.merge(pr[["pid", "date_et", "pts_vol"]], on=["pid", "date_et"], how="left")
    return df

def analyze_features():
    df = build_pbp_features()
    cands = {
        "pbp_stint_vol_prior20": "stint_vol_game_prior20",
        "pbp_early_foul_rate_prior20": "early_foul_prior20",
        "pbp_close_game_share_prior20": "close_share_prior20",
        "pbp_blowout_share_prior20": "blowout_share_prior20",
        "pbp_box_min_prior20": "box_min_prior20",
        "pbp_q4_min_prior20": "q4_min_prior20",
        "pbp_pts_vol_prior20": "pts_vol",
    }
    df["y"] = df["over"].astype(float)
    df["pm"] = pd.to_numeric(df["nv_over"], errors="coerce").clip(0.02, 0.98)
    df["lg"] = logit(df["pm"])
    folds = [
        ("F1_2024-25", ["2023-24"], "2024-25"),
        ("F2_2025-26", ["2023-24", "2024-25"], "2025-26"),
    ]
    results = []
    summary_by_cand = {c: {"cells": [], "deltas": []} for c in cands}
    for cname, col in cands.items():
        for fname, train_seasons, test_season in folds:
            full_test = df[(df["season"] == test_season) & df["pm"].notna() & df["y"].notna()]
            sub = df[df[col].notna() & df["pm"].notna() & df["y"].notna()].copy()
            tr = sub[sub["season"].isin(train_seasons)]
            te = sub[sub["season"] == test_season]
            cell = {"candidate": cname, "fold": fname, "source_col": col,
                    "coverage_test_season": float(full_test[col].notna().mean()) if len(full_test) else None,
                    "coverage_all": float(df[col].notna().mean()), "n_train": int(len(tr)), "n_test": int(len(te))}
            if len(tr) < 200 or len(te) < 200:
                cell.update({"status": "insufficient"})
                results.append(cell)
                summary_by_cand[cname]["cells"].append(cell)
                for metric in ["brier", "logloss"]:
                    add_ledger(f"FEAT|{cname}|{fname}|{metric}", "feature_discovery", fname, metric, None, None,
                               "insufficient rows", {"n_train": int(len(tr)), "n_test": int(len(te))})
                continue
            mu_x = float(tr[col].mean()); sd_x = float(tr[col].std())
            if not np.isfinite(sd_x) or sd_x <= 0:
                sd_x = 1.0
            tr_x = np.clip((tr[col].values - mu_x) / sd_x, -5, 5)
            te_x = np.clip((te[col].values - mu_x) / sd_x, -5, 5)
            Xb_tr = np.column_stack([np.ones(len(tr)), tr["lg"].values])
            Xb_te = np.column_stack([np.ones(len(te)), te["lg"].values])
            Xc_tr = np.column_stack([Xb_tr, tr_x])
            Xc_te = np.column_stack([Xb_te, te_x])
            bb = fit_logit_irls(Xb_tr, tr["y"].values)
            bc = fit_logit_irls(Xc_tr, tr["y"].values)
            pb = 1.0 / (1.0 + np.exp(-np.clip(Xb_te @ bb, -30, 30)))
            pc = 1.0 / (1.0 + np.exp(-np.clip(Xc_te @ bc, -30, 30)))
            brier_b, ll_b = brier_ll(te["y"].values, pb)
            brier_c, ll_c = brier_ll(te["y"].values, pc)
            db = brier_c - brier_b
            dl = ll_c - ll_b
            bd = cluster_bootstrap_stats(db, te["date_et"].values, kind="mean")
            ld = cluster_bootstrap_stats(dl, te["date_et"].values, kind="mean")
            cell.update({
                "status": "ok",
                "brier_base": float(brier_b.mean()), "brier_model": float(brier_c.mean()),
                "delta_brier": float(db.mean()), "p_brier_date": bd["p_two"],
                "brier_date_ci": [bd["ci_low"], bd["ci_high"]],
                "logloss_base": float(ll_b.mean()), "logloss_model": float(ll_c.mean()),
                "delta_logloss": float(dl.mean()), "p_logloss_date": ld["p_two"],
                "logloss_date_ci": [ld["ci_low"], ld["ci_high"]],
                "cand_coef": float(bc[2]), "base_coef_market": float(bc[1]),
            })
            results.append(cell)
            summary_by_cand[cname]["cells"].append(cell)
            summary_by_cand[cname]["deltas"].append({"fold": fname, "dBrier": float(db.mean()), "dLL": float(dl.mean())})
            add_ledger(f"FEAT|{cname}|{fname}|brier", "feature_discovery", fname, "brier",
                       float(db.mean()), bd["p_two"], "delta Brier model(with candidate) - market-logit base; negative better",
                       {"n_test": int(len(te)), "coverage": cell["coverage_all"], "ci": cell["brier_date_ci"]})
            add_ledger(f"FEAT|{cname}|{fname}|logloss", "feature_discovery", fname, "logloss",
                       float(dl.mean()), ld["p_two"], "delta log-loss model(with candidate) - base; negative better",
                       {"n_test": int(len(te)), "coverage": cell["coverage_all"], "ci": cell["logloss_date_ci"]})
    # candidate summary table
    csum = {}
    for cname, v in summary_by_cand.items():
        ok = [c for c in v["cells"] if c.get("status") == "ok"]
        dbs = [c["delta_brier"] for c in ok]
        dls = [c["delta_logloss"] for c in ok]
        ps = [c["p_brier_date"] for c in ok if c.get("p_brier_date") is not None] + [c["p_logloss_date"] for c in ok if c.get("p_logloss_date") is not None]
        promoted = bool(len(ok) == 2 and all(c["delta_brier"] < 0 and c["delta_logloss"] < 0 and (c["p_brier_date"] or 1) <= 0.05 and (c["p_logloss_date"] or 1) <= 0.05 for c in ok))
        csum[cname] = {
            "coverage_all": float(df[v["cells"][0]["source_col"]].notna().mean()),
            "n_cells": len(ok),
            "median_delta_brier": float(np.median(dbs)) if dbs else None,
            "median_delta_logloss": float(np.median(dls)) if dls else None,
            "share_folds_improve_brier": float(np.mean([x < 0 for x in dbs])) if dbs else None,
            "share_folds_improve_logloss": float(np.mean([x < 0 for x in dls])) if dls else None,
            "min_p_date": float(min(ps)) if ps else None,
            "promoted": promoted,
        }
    return {"candidate_definitions": cands, "cells": results, "summary": csum,
            "sources": {"fs_nba_base": "research/runpod_gpu/batch16_build/data/fs_nba_base.parquet (gid,pid,date_et,season,market,line,nv_over,over)",
                        "landmarks": "research/freebuff_runs/fbq959_work/landmarks.parquet (gid,date_et,pid,landmark,fouls,stint_sec,margin_abs,elapsed_min,min_so_far,box_min)",
                        "priors": "research/freebuff_runs/fbq959_work/priors.parquet (pid,date,n_prior,prior_pts_per_game,prior_sd_pts,prior_min)"}}

def analyze_f3_model_calibration():
    df = pq.read_table(IN / "f3_legs.parquet").to_pandas()
    df["side"] = df["side"].astype(str).str.lower()
    d = df[df["model_p"].notna() & df["mid"].notna() & df["hit"].isin([0, 1])].copy()
    d["et_date"] = pd.to_datetime(d["et_date"]).dt.strftime("%Y-%m-%d")
    p_m = np.clip(d["mid"].astype(float).values, 0.001, 0.999)
    p_mod = np.clip(d["model_p"].astype(float).values, 0.001, 0.999)
    y = d["hit"].astype(float).values
    bm, lmod = brier_ll(y, p_mod)
    bmk, lmk = brier_ll(y, p_m)
    db = bm - bmk
    dl = lmod - lmk
    res = {
        "n": int(len(d)), "dates": int(d["et_date"].nunique()),
        "coverage_model_p_all": float(df["model_p"].notna().mean()),
        "brier_model": float(bm.mean()), "brier_market": float(bmk.mean()),
        "logloss_model": float(lmod.mean()), "logloss_market": float(lmk.mean()),
        "delta_brier_model_minus_market": float(db.mean()),
        "delta_logloss_model_minus_market": float(dl.mean()),
    }
    for key, arr in [("brier", db), ("logloss", dl)]:
        bd = cluster_bootstrap_stats(arr, d["et_date"].values, kind="mean")
        bg = cluster_bootstrap_stats(arr, d["game_key"].values, kind="mean")
        res[f"{key}_date_ci"] = [bd["ci_low"], bd["ci_high"]]
        res[f"{key}_date_p_two"] = bd["p_two"]
        res[f"{key}_game_ci"] = [bg["ci_low"], bg["ci_high"]]
        res[f"{key}_game_p_two"] = bg["p_two"]
        add_ledger(f"F3|model_p_vs_mid|{key}", "f3_calibration", "F3_2026-27_Dec", key,
                   float(arr.mean()), bd["p_two"], "model_p (frozen quote_time_log) minus Kalshi mid; negative better",
                   {"date_ci": res[f"{key}_date_ci"], "game_ci": res[f"{key}_game_ci"], "n": int(len(d))})
    res["B1_market_close"] = "INCONCLUSIVE: no Dec-2026 consensus closing baseline locally"
    return res

def make_preds_f3():
    df = pq.read_table(IN / "f3_legs.parquet").to_pandas()
    df["side"] = df["side"].astype(str).str.lower()
    df["et_date"] = pd.to_datetime(df["et_date"]).dt.strftime("%Y-%m-%d")
    p_market = pd.to_numeric(df["mid"], errors="coerce").clip(0.0001, 0.9999)
    p_model = pd.to_numeric(df["model_p"], errors="coerce")
    p_model = p_model.where(p_model.notna(), p_market).clip(0.0001, 0.9999)
    out = pd.DataFrame({
        "p_model": p_model.round(6),
        "p_market": p_market.round(6),
        "ask": pd.to_numeric(df["ask"], errors="coerce").round(4),
        "outcome": df["hit"].astype(int),
        "et_date": df["et_date"],
        "game_id": df["game_key"].astype(str),
        "fold": "F3_2026-27_Dec",
        "ticker": df["ticker"].astype(str),
        "side": df["side"],
        "sport": df["sport"].astype(str).str.upper(),
    })
    return out

def bh_holm(ledger: list[dict]):
    idx = [i for i, r in enumerate(ledger) if r.get("p_value") is not None]
    if not idx:
        return
    p = np.array([ledger[i]["p_value"] for i in idx], dtype=float)
    m = len(p)
    order = np.argsort(p)
    ranks = np.empty(m, dtype=int)
    ranks[order] = np.arange(1, m + 1)
    # BH
    q_sorted = p[order] * m / np.arange(1, m + 1)
    q_sorted = np.minimum.accumulate(q_sorted[::-1])[::-1]
    q = np.empty(m); q[order] = np.minimum(q_sorted, 1.0)
    # Holm
    holm_sorted = p[order] * (m - np.arange(1, m + 1) + 1)
    holm_sorted = np.maximum.accumulate(holm_sorted)
    holm = np.empty(m); holm[order] = np.minimum(holm_sorted, 1.0)
    for j, i in enumerate(idx):
        ledger[i]["bh_q"] = float(q[j])
        ledger[i]["holm_p"] = float(holm[j])

def main():
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    meta = json.load(open(IN / "input_meta.json"))
    payouts = json.load(open(IN / "dabble_payouts.json"))
    log("loaded metadata & payouts")
    check_payout = {int(k): float(v) for k, v in payouts["hedge"]["16"].items()}
    assert check_payout == PAYOUT_TABLE, f"payout table mismatch {check_payout}"

    # ----- F3 panel -----
    picks_f3_all = load_picks_f3()
    picks_f3 = filter_picks(picks_f3_all, is_f3=True)
    picks_f3 = choose_one_side_per_contract(picks_f3, seed=SEED)
    log(f"F3 picks after filter: rows={len(picks_f3)} dates={picks_f3['date'].nunique()} sports={picks_f3.groupby('sport').size().to_dict()}")
    slips_f3 = make_slips(picks_f3, N_SLIPS_F3, source_tag="F3_kalshi_real_ask", seed=SEED, strict_ncaab_games=False)
    log(f"F3 slips built: {len(slips_f3)}")
    df_f3 = evaluate_slips(slips_f3)
    f3_pooled = summarize_cell(df_f3, "F3_all_sports", "H1_F3_real_kalshi", "F3_2026-27_Dec")
    f3_by_sport = {}
    for sp in sorted(df_f3["sport"].unique()):
        sub = df_f3[df_f3["sport"] == sp].copy()
        f3_by_sport[sp] = summarize_cell(sub, f"F3_{sp}", "H1_F3_real_kalshi", "F3_2026-27_Dec")

    # ----- historical transfer folds -----
    picks_hist_all = load_picks_hist()
    picks_hist = filter_picks(picks_hist_all, is_f3=False)
    picks_hist = choose_one_side_per_contract(picks_hist, seed=SEED)
    log(f"hist picks after filter: rows={len(picks_hist)} dates={picks_hist['date'].nunique()} sports={picks_hist.groupby('sport').size().to_dict()}")
    hist_folds = {
        "F1_2024-25": ("2024-25", "F1_test_2024-25"),
        "F2_2025-26": ("2025-26", "F2_test_2025-26"),
    }
    hist_results = {}
    for fold_key, (season, test_tag) in hist_folds.items():
        p = picks_hist[picks_hist["season"] == season].copy()
        slips = make_slips(p, N_SLIPS_HIST, source_tag="hist_real_vig_proxy", seed=SEED, strict_ncaab_games=True)
        log(f"hist {fold_key} slips: {len(slips)} by sport={Counter(s['sport'] for s in slips)}")
        d = evaluate_slips(slips)
        res = {"pooled": summarize_cell(d, f"{fold_key}_all_sports", "H1_hist_transfer", test_tag) if len(d) else None, "by_sport": {}}
        if len(d):
            for sp in sorted(d["sport"].unique()):
                res["by_sport"][sp] = summarize_cell(d[d["sport"] == sp].copy(), f"{fold_key}_{sp}", "H1_hist_transfer", test_tag)
            # diagnostic NHL same-game caveat already encoded
        hist_results[fold_key] = res

    # ----- H3 -----
    h3 = analyze_h3()
    log(f"H3 closed_pt={h3['n_closed_pt']} binary_matched={h3.get('binary_n')} et_dates={h3.get('binary_n_et_dates')}")

    # ----- H2 -----
    h2 = {
        "verdict": "INCONCLUSIVE",
        "reason": "No timestamped live Kalshi quote panel locally; quote_time_log is pregame-only (pregame_false=0 across 3,846,254 rows) and live_states carries scores/period/clock only, no prices. Sequential post-settle hedges cannot be priced at the required time without stale-quote leakage.",
        "quote_time_log_files": meta["quote_time_log"]["files"],
        "quote_time_log_rows": meta["quote_time_log"]["rows"],
        "quote_time_log_pregame_false": meta["quote_time_log"]["pregame_false"],
        "live_states_rows": meta["live_states"]["rows"],
        "live_states_dates": meta["live_states"]["n_dates"],
        "live_states_leagues": meta["live_states"]["leagues"],
    }

    # ----- features & calibration -----
    feat = analyze_features()
    log("feature discovery done")
    f3_cal = analyze_f3_model_calibration()

    # ----- multiplicity -----
    bh_holm(LEDGER)
    fam = defaultdict(lambda: {"n": 0, "p_nonnull": 0, "bh_le_05": 0, "holm_le_05": 0, "min_p": None})
    for r in LEDGER:
        f = fam[r["family"]]
        f["n"] += 1
        if r.get("p_value") is not None:
            f["p_nonnull"] += 1
            if r.get("bh_q") is not None and r["bh_q"] <= 0.05:
                f["bh_le_05"] += 1
            if r.get("holm_p") is not None and r["holm_p"] <= 0.05:
                f["holm_le_05"] += 1
            mp = r["p_value"]
            f["min_p"] = mp if f["min_p"] is None else min(f["min_p"], mp)
    mult = {
        "total_tests": len(LEDGER),
        "tests_with_p": sum(1 for r in LEDGER if r.get("p_value") is not None),
        "bh_le_05": sum(1 for r in LEDGER if r.get("bh_q") is not None and r["bh_q"] <= 0.05),
        "holm_le_05": sum(1 for r in LEDGER if r.get("holm_p") is not None and r["holm_p"] <= 0.05),
        "by_family": dict(fam),
        "min_p_overall": min([r["p_value"] for r in LEDGER if r.get("p_value") is not None], default=None),
    }

    # ----- gate & verdict -----
    prim = f3_pooled["cells"]["hedged_weak1_N1"]
    u = f3_pooled["unhedged"]
    n_slips = f3_pooled["n_slips"]
    n_dates = f3_pooled["n_dates"]
    n_games = f3_pooled["n_games"]
    # primary test p (date one-sided hedged ROI) locate in ledger
    prim_ledger = next((r for r in LEDGER if r["test_id"] == "F3_2026-27_Dec|F3_all_sports|hedged_weak1_N1|agg_roi"), {})
    gate = {
        "hedged_agg_roi_gt0": bool(prim["agg_roi"] > 0),
        "hedged_roi_date_ci_lower_gt0": bool(prim["agg_roi_date_ci"][0] is not None and prim["agg_roi_date_ci"][0] > 0),
        "hedged_roi_game_ci_lower_gt0": bool(prim["agg_roi_game_ci"][0] is not None and prim["agg_roi_game_ci"][0] > 0),
        "bh_q_le_0_05_primary": bool(prim_ledger.get("bh_q") is not None and prim_ledger.get("bh_q") <= 0.05),
        "holm_le_0_05_primary": bool(prim_ledger.get("holm_p") is not None and prim_ledger.get("holm_p") <= 0.05),
        "n_ge_50": bool(n_slips >= 50),
        "et_dates_ge_15": bool(n_dates >= 15),
        "consistent_direction_full_season_folds": None,
        "beats_kalshi_mid_brier_and_logloss": bool(f3_cal["delta_brier_model_minus_market"] < 0 and f3_cal["delta_logloss_model_minus_market"] < 0),
        "B1_market_close_available": False,
    }
    # direction consistency: F1 & F2 pooled hedged h1_n1 agg roi >0?
    dirs = []
    for fk in hist_folds:
        r = hist_results[fk].get("pooled")
        if r and r.get("cells"):
            dirs.append(r["cells"]["hedged_weak1_N1"]["agg_roi"] > 0)
    gate["consistent_direction_full_season_folds"] = bool(len(dirs) == 2 and all(dirs))
    gate["hist_fold_hedged_roi_positive"] = dirs
    EDGE = bool(all([gate["hedged_agg_roi_gt0"], gate["hedged_roi_date_ci_lower_gt0"],
                     gate["hedged_roi_game_ci_lower_gt0"], gate["bh_q_le_0_05_primary"],
                     gate["holm_le_0_05_primary"], gate["n_ge_50"], gate["et_dates_ge_15"],
                     gate["consistent_direction_full_season_folds"], gate["beats_kalshi_mid_brier_and_logloss"],
                     gate["B1_market_close_available"]]))
    # deployable-fix check: replicated severe-loss reduction vs unhedged, same sign in F1/F2, date CI lower>0?
    sev_red_prim = prim["severe_half_reduction_vs_unhedged"]
    # CI for paired severe indicator difference (unhedged - hedged)
    sev_diff = df_f3["u_severe_half"].astype(float).values - df_f3["h1_n1_severe_half"].astype(float).values
    sev_boot_d = cluster_bootstrap_stats(sev_diff, df_f3["date"].values, kind="mean")
    sev_boot_g = cluster_bootstrap_stats(sev_diff, df_f3["anchor_game"].values, kind="mean")
    severe_ci_pos = bool(sev_boot_d["ci_low"] is not None and sev_boot_d["ci_low"] > 0 and sev_boot_g["ci_low"] > 0)
    deployable = bool(severe_ci_pos and gate["consistent_direction_full_season_folds"] and prim["mean_cost"] and prim["mean_cost"] <= 0.05)
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if deployable else "NO EDGE")
    gate["deployable_fix_condition"] = deployable
    gate["severe_half_reduction_date_ci"] = [sev_boot_d["ci_low"], sev_boot_d["ci_high"]]
    gate["severe_half_reduction_date_p_two"] = sev_boot_d["p_two"]
    gate["severe_half_reduction_game_ci"] = [sev_boot_g["ci_low"], sev_boot_g["ci_high"]]
    gate["severe_half_reduction_game_p_two"] = sev_boot_g["p_two"]
    add_ledger("F3|all_sports|severe_half_reduction_h1_n1|date", "H1_F3_real_kalshi", "F3_2026-27_Dec",
               "severe_half_reduction", float(sev_diff.mean()), sev_boot_d["p_two"], "unhedged minus hedged severe-half indicator",
               {"date_ci": gate["severe_half_reduction_date_ci"], "game_ci": gate["severe_half_reduction_game_ci"]})
    # recompute multiplicity after adding severe test
    LEDGER.clear() if False else None
    # add severe test was after BH; recompute BH/Holm on full ledger
    bh_holm(LEDGER)
    mult["total_tests"] = len(LEDGER)
    mult["tests_with_p"] = sum(1 for r in LEDGER if r.get("p_value") is not None)
    mult["bh_le_05"] = sum(1 for r in LEDGER if r.get("bh_q") is not None and r["bh_q"] <= 0.05)
    mult["holm_le_05"] = sum(1 for r in LEDGER if r.get("holm_p") is not None and r["holm_p"] <= 0.05)
    prim_ledger = next((r for r in LEDGER if r["test_id"] == "F3_2026-27_Dec|F3_all_sports|hedged_weak1_N1|agg_roi"), {})
    gate["bh_q_le_0_05_primary"] = bool(prim_ledger.get("bh_q") is not None and prim_ledger.get("bh_q") <= 0.05)
    gate["holm_le_0_05_primary"] = bool(prim_ledger.get("holm_p") is not None and prim_ledger.get("holm_p") <= 0.05)
    EDGE = bool(all([gate["hedged_agg_roi_gt0"], gate["hedged_roi_date_ci_lower_gt0"],
                     gate["hedged_roi_game_ci_lower_gt0"], gate["bh_q_le_0_05_primary"],
                     gate["holm_le_0_05_primary"], gate["n_ge_50"], gate["et_dates_ge_15"],
                     gate["consistent_direction_full_season_folds"], gate["beats_kalshi_mid_brier_and_logloss"],
                     gate["B1_market_close_available"]]))
    verdict = "EDGE" if EDGE else ("DEPLOYABLE FIX" if deployable else "NO EDGE")

    # F3 pick/sport coverage details
    f3_coverage = {
        "rows_panel": int(pq.ParquetFile(IN / "f3_legs.parquet").metadata.num_rows),
        "rows_filtered_candidate_sides": int(len(picks_f3_all)),
        "contracts_after_filter_chosen_side": int(len(picks_f3)),
        "dates_after_filter": int(picks_f3["date"].nunique()),
        "sports_after_filter": picks_f3.groupby("sport").size().to_dict(),
        "n_slips": int(len(df_f3)),
        "slips_by_sport": df_f3["sport"].value_counts().to_dict() if len(df_f3) else {},
        "slips_dates_by_sport": df_f3.groupby("sport")["date"].nunique().to_dict() if len(df_f3) else {},
        "expected_unhedged_payout_mean": float(df_f3["exp_ret"].mean()) if len(df_f3) else None,
        "realized_hits_distribution": df_f3["hits"].value_counts().sort_index().to_dict() if len(df_f3) else {},
    }
    hist_coverage = {
        "rows_filtered_candidate_sides": int(len(picks_hist_all)),
        "contracts_after_filter_chosen_side": int(len(picks_hist)),
        "dates_after_filter": int(picks_hist["date"].nunique()),
        "sports_after_filter": picks_hist.groupby("sport").size().to_dict(),
    }

    preds = make_preds_f3()
    preds_path = OUT / "fbq999_strat_dabble16_kalshi_hedge_cashout_preds.csv"
    preds.to_csv(preds_path, index=False)

    results = {
        "study": "FBQ-999",
        "generated_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "verdict": verdict,
        "EDGE": EDGE,
        "DEPLOYABLE_FIX": deployable,
        "preregistration": json.load(open(WORK / "preregistration.json")) if (WORK / "preregistration.json").exists() else None,
        "input_meta": meta,
        "data_coverage": {"f3": f3_coverage, "hist": hist_coverage, "coverage_gate_f3_15dates_23k": bool(meta["f3_panel"]["rows"] >= 23000 and picks_f3["date"].nunique() >= 15)},
        "f3_primary": f3_pooled,
        "f3_by_sport": f3_by_sport,
        "historical_transfer": hist_results,
        "h2_sequential": h2,
        "h3_cashouts": h3,
        "feature_discovery": feat,
        "f3_model_calibration": f3_cal,
        "pass_fail_gate": gate,
        "multiplicity": mult,
        "multiplicity_ledger": LEDGER,
        "preds_rows": int(len(preds)),
        "runtime_sec": round(time.time() - t0, 2),
    }
    out_path = OUT / "study_results.json"
    with open(out_path, "w") as f:
        json.dump(results, f, indent=1, default=lambda o: None if (isinstance(o, float) and not np.isfinite(o)) else str(o))
    log(f"wrote {out_path} and {preds_path} runtime={results['runtime_sec']}s verdict={verdict}")

if __name__ == "__main__":
    main()
