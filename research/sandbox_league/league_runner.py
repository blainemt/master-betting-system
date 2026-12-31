#!/usr/bin/env python3
"""Pro Bettor Paper-Trading Sandbox League (00_FBQ-PRO_BETTOR_SANDBOX_LEAGUE_RETRY).

Six paper-betting captains (pods), 1,000 vectorized numpy strategy agents per
captain, 5 generations of crossover/mutation/culling on training dates, finalist
selection on validation dates, one frozen test evaluation.

Data guardrails: exported research/bettor_society/data_r2/*.parquet files with
real pregame sportsbook American odds (vig included), rows filtered to
game_date <= 2026-12-26. Sports are separate models with fixed chronological
date splits (60% train / 20% validation / 20% final test). Paper only.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
import traceback
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

LEAGUE_DIR = Path(__file__).resolve().parent
ROOT = LEAGUE_DIR.parents[1]
DATA_R2 = ROOT / "research" / "bettor_society" / "data_r2"
WORK_DIR = ROOT / "research" / "freebuff_runs" / "00_FBQ-PRO_BETTOR_SANDBOX_LEAGUE_RETRY_work"
RESULTS_DIR = LEAGUE_DIR / "results"
ARENAS_DIR = LEAGUE_DIR / "arenas"
RUNNER = ROOT / "research" / "agent37_fleet" / "agent37_runner.py"

CUTOFF = "2026-12-26"
SEED_DEFAULT = 20261230
STAKE_USD = 10.0
START_BANKROLL = 1000.0
POD_ORDER = ["marcus", "elena", "victor", "kai", "nadia", "theo"]
SPORTS = ["NBA", "NCAAB", "NFL"]
MARKET_FILES = {
    ("NBA", "SPREAD"): "NBA_SPREAD_R2.parquet",
    ("NBA", "TOTAL"): "NBA_TOTAL_R2.parquet",
    ("NCAAB", "SPREAD"): "NCAAB_SPREAD_R2.parquet",
    ("NCAAB", "TOTAL"): "NCAAB_TOTAL_R2.parquet",
    ("NFL", "SPREAD"): "NFL_SPREAD_R2.parquet",
    ("NFL", "TOTAL"): "NFL_TOTAL_R2.parquet",
}

BANNED_EXACT = {
    "era", "season", "game_date", "y", "market_p", "alt_hit_pos", "alt_hit_neg",
    "game_id", "week", "half_era", "oa_event_id", "home_team", "away_team",
    "home_spread", "spread_line", "total_line", "home_ml", "away_ml",
    "home_moneyline", "away_moneyline", "home_spread_odds", "away_spread_odds",
    "over_odds", "under_odds",
}
BANNED_SUBSTR = ["p_mkt_", "odds", "moneyline", "alt_hit", "h_closing_", "a_closing_", "diff_closing_"]
FALLBACK_KEYWORDS = [
    "gap", "abs_spread", "rest", "pace", "tempo", "def", "off", "std", "qb",
    "rot", "star", "usg", "sharp", "steam", "move", "momentum", "efg", "wind",
]


def find_input_file(base: Path, name: str) -> Path:
    for p in sorted(Path(base).rglob(name)):
        if p.is_file():
            return p
    raise FileNotFoundError(f"Could not find {name} under {base}")


def stable_seed(seed: int, *parts) -> int:
    s = f"{seed}|" + "|".join(str(p) for p in parts)
    return (int(seed) + zlib.crc32(s.encode("utf-8"))) % (2 ** 32)


def load_pods_configs(base_dir: Path | None = None) -> dict:
    configs = {}
    search_roots = []
    if base_dir is not None:
        search_roots.append(Path(base_dir))
    search_roots.append(LEAGUE_DIR / "pods")
    for root in search_roots:
        if not root.exists():
            continue
        for cfg_path in sorted(root.rglob("config.json")):
            try:
                cfg = json.loads(cfg_path.read_text())
            except Exception:
                continue
            pod = str(cfg.get("pod") or cfg_path.parent.name).lower()
            if pod in POD_ORDER and pod not in configs:
                configs[pod] = cfg
    for pod in POD_ORDER:
        configs.setdefault(pod, {
            "pod": pod, "captain": pod.title(), "specialty": pod,
            "bankroll_usd": START_BANKROLL, "stake_usd": STAKE_USD,
            "proxy": True, "proxy_notes": "built-in fallback config",
            "keywords": FALLBACK_KEYWORDS, "min_train_coverage": 0.30,
            "max_features": 32, "population": 1000, "generations": 5,
            "finalists": 2, "description": f"{pod} paper strategy pod",
        })
    return configs


def american_to_decimal(o) -> tuple[np.ndarray, np.ndarray]:
    arr = pd.to_numeric(pd.Series(o), errors="coerce").to_numpy(dtype=np.float64)
    with np.errstate(invalid="ignore", divide="ignore"):
        dec = np.where(arr > 0, 1.0 + arr / 100.0, 1.0 + 100.0 / np.abs(arr))
    valid = np.isfinite(arr) & (np.abs(arr) >= 100.0) & (np.abs(arr) <= 5000.0) & np.isfinite(dec) & (dec > 1.0)
    dec = np.where(valid, dec, np.nan)
    return dec, valid


def load_dataset_frame(data_dir: Path, filename: str) -> tuple[pd.DataFrame, dict]:
    path = find_input_file(data_dir, filename)
    raw = pd.read_parquet(path)
    raw["game_date"] = raw["game_date"].astype(str).str[:10]
    rows_before = int(len(raw))
    df = raw[raw["game_date"] <= CUTOFF].copy()
    assert len(df) > 0, f"no rows <= {CUTOFF} in {filename}"
    assert df["game_date"].max() <= CUTOFF, "cutoff violation"
    df = df.sort_values(["game_date", "game_id"]).reset_index(drop=True)
    audit = {
        "file": path.name,
        "rows_total_in_file": rows_before,
        "rows_used_le_cutoff": int(len(df)),
        "rows_excluded_after_cutoff": int(rows_before - len(df)),
        "min_game_date": str(df["game_date"].min()),
        "max_game_date": str(df["game_date"].max()),
        "n_dates": int(df["game_date"].nunique()),
        "cutoff": CUTOFF,
    }
    return df, audit


def banned_feature(name: str) -> bool:
    if name in BANNED_EXACT:
        return True
    low = name.lower()
    return any(s in low for s in BANNED_SUBSTR)


def select_features(df: pd.DataFrame, cfg: dict) -> tuple[list[str], dict]:
    train_mask = df["split"] == "train"
    numeric = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and not banned_feature(c)]
    kws = [str(k).lower() for k in cfg.get("keywords", FALLBACK_KEYWORDS)]
    cand = [c for c in numeric if any(k in c.lower() for k in kws)]
    cov = {c: float(df.loc[train_mask, c].notna().mean()) for c in cand}
    thr = float(cfg.get("min_train_coverage", 0.30))
    feats = [c for c in cand if cov[c] >= thr]
    if len(feats) < 3:
        for c in numeric:
            if c in feats:
                continue
            cl = c.lower()
            if any(k in cl for k in FALLBACK_KEYWORDS):
                cv = float(df.loc[train_mask, c].notna().mean())
                if cv >= 0.25:
                    feats.append(c)
                    cov[c] = cv
    clean = []
    for c in feats:
        vals = pd.to_numeric(df.loc[train_mask, c], errors="coerce").to_numpy(dtype=np.float64)
        good = vals[np.isfinite(vals)]
        if good.size >= 10 and good.std() > 1e-8:
            clean.append(c)
    clean = sorted(set(clean), key=lambda c: (-cov.get(c, 0.0), c))
    clean = clean[: int(cfg.get("max_features", 36))]
    info = {
        "n_candidates": len(cand),
        "n_selected": len(clean),
        "min_train_coverage_used": thr,
        "train_coverage": {c: round(cov.get(c, 0.0), 4) for c in clean},
    }
    return clean, info


def prepare_feature_matrix(df: pd.DataFrame, feats: list[str]) -> tuple[np.ndarray, list[str]]:
    train_mask = (df["split"] == "train").to_numpy()
    X = df[feats].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float64)
    mu = np.nanmean(X[train_mask], axis=0)
    sd = np.nanstd(X[train_mask], axis=0)
    keep = np.isfinite(mu) & np.isfinite(sd) & (sd > 1e-8)
    X = (X[:, keep] - mu[keep]) / sd[keep]
    X = np.nan_to_num(X, nan=0.0, posinf=0.0, neginf=0.0)
    X = np.clip(X, -5.0, 5.0).astype(np.float32)
    kept_feats = [f for f, k in zip(feats, keep) if k]
    return X, kept_feats


def build_market_arrays(df: pd.DataFrame, X: np.ndarray, market: str) -> dict:
    y = pd.to_numeric(df["y"], errors="coerce").to_numpy(dtype=np.float64)
    if market == "SPREAD":
        dec1, ok1 = american_to_decimal(df["home_spread_odds"])
        dec0, ok0 = american_to_decimal(df["away_spread_odds"])
    else:
        dec1, ok1 = american_to_decimal(df["over_odds"])
        dec0, ok0 = american_to_decimal(df["under_odds"])
    valid = ok1 & ok0 & np.isfinite(y) & ((y == 0) | (y == 1))
    safe1 = np.where(valid, dec1, 2.0)
    safe0 = np.where(valid, dec0, 2.0)
    ysafe = np.where(valid, y, 0.0)
    ret1 = np.where(ysafe == 1, safe1 - 1.0, -1.0)
    ret0 = np.where(ysafe == 0, safe0 - 1.0, -1.0)
    p1 = 1.0 / safe1
    p0 = 1.0 / safe0
    return {
        "X": X.astype(np.float32),
        "y": ysafe.astype(np.float32),
        "dec1": safe1.astype(np.float64),
        "dec0": safe0.astype(np.float64),
        "p1": p1.astype(np.float32),
        "p0": p0.astype(np.float32),
        "ret1": ret1.astype(np.float32),
        "ret0": ret0.astype(np.float32),
        "valid": valid,
        "game_id": df["game_id"].astype(str).to_numpy(),
        "game_date": df["game_date"].astype(str).to_numpy(),
        "split": df["split"].astype(str).to_numpy(),
        "overround": (p1 + p0).astype(np.float32),
    }


def dataset_audit(df: pd.DataFrame) -> dict:
    audit = {
        "rows_le_cutoff": int(len(df)),
        "max_game_date": str(df["game_date"].max()),
        "cutoff_ok": bool(df["game_date"].max() <= CUTOFF),
        "n_dates": int(df["game_date"].nunique()),
        "duplicate_game_ids": int(df["game_id"].duplicated().sum()),
        "y_counts": {str(k): int(v) for k, v in df["y"].value_counts(dropna=False).head(5).items()},
        "y_nan": int(df["y"].isna().sum()),
        "market_p_mean": round(float(pd.to_numeric(df["market_p"], errors="coerce").mean()), 4),
        "market_p_frac_050": round(float((pd.to_numeric(df["market_p"], errors="coerce") == 0.5).mean()), 4),
    }
    for side, a, b in [("spread", "home_spread_odds", "away_spread_odds"), ("total", "over_odds", "under_odds")]:
        if a in df.columns and b in df.columns:
            d1, v1 = american_to_decimal(df[a])
            d0, v0 = american_to_decimal(df[b])
            ok = v1 & v0
            over = np.where(ok, 1.0 / np.where(ok, d1, 2.0) + 1.0 / np.where(ok, d0, 2.0), np.nan)
            audit[f"{side}_odds_valid_rows"] = int(ok.sum())
            audit[f"{side}_odds_null_or_invalid_rows"] = int((~ok).sum())
            audit[f"{side}_overround_mean"] = round(float(np.nanmean(over)), 5) if ok.any() else None
            audit[f"{side}_overround_min"] = round(float(np.nanmin(over)), 5) if ok.any() else None
            audit[f"{side}_overround_frac_gt_1"] = round(float(np.nanmean(over > 1.0)), 5) if ok.any() else None
    if "home_spread" in df.columns and "spread_line" in df.columns:
        audit["spread_line_equals_neg_home_spread_frac"] = round(
            float((df["spread_line"] == -df["home_spread"]).mean()), 4)
    if "diff_closing_spread" in df.columns and "home_spread" in df.columns and "h_closing_spread" in df.columns:
        audit["diff_closing_spread_equals_close_minus_home_frac"] = round(float(
            ((df["diff_closing_spread"] - (df["h_closing_spread"] - df["home_spread"])).abs() < 1e-6).mean()), 4)
    gap_cols = [c for c in ["total_gap_l10", "adj_total_gap", "total_gap_l4", "spread_gap_l10", "adj_spread_gap"] if c in df.columns]
    if gap_cols:
        row_score = np.zeros(len(df), dtype=np.float64)
        for c in gap_cols:
            row_score += np.abs(pd.to_numeric(df[c], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64))
    elif "abs_spread" in df.columns:
        row_score = np.abs(pd.to_numeric(df["abs_spread"], errors="coerce").fillna(0.0).to_numpy(dtype=np.float64)) / 10.0
    else:
        row_score = np.zeros(len(df), dtype=np.float64)
    tmp = pd.DataFrame({"game_date": df["game_date"].astype(str).to_numpy(), "score": row_score})
    audit["date_difficulty_proxy"] = tmp.groupby("game_date")["score"].mean().round(4).to_dict()
    return audit


def make_split_map(spread_df: pd.DataFrame, total_df: pd.DataFrame) -> tuple[dict, dict]:
    dates = sorted(set(spread_df["game_date"]).union(set(total_df["game_date"])))
    n = len(dates)
    i_tr = int(0.6 * n)
    i_va = int(0.8 * n)
    train_dates = dates[:i_tr]
    val_dates = dates[i_tr:i_va]
    test_dates = dates[i_va:]
    date_split = {}
    for d in train_dates:
        date_split[d] = "train"
    for d in val_dates:
        date_split[d] = "val"
    for d in test_dates:
        date_split[d] = "test"
    split_info = {
        "n_distinct_dates": n,
        "n_train_dates": len(train_dates), "n_val_dates": len(val_dates), "n_test_dates": len(test_dates),
        "train_min": train_dates[0], "train_max": train_dates[-1],
        "val_min": val_dates[0], "val_max": val_dates[-1],
        "test_min": test_dates[0], "test_max": test_dates[-1],
        "rule": "earliest 60% distinct sport dates train, next 20% validation, latest 20% test",
    }
    return date_split, split_info


def init_population(rng: np.random.Generator, A: int, d: int, prefix: str) -> dict:
    W = rng.normal(0.0, 0.6, size=(A, d)).astype(np.float32)
    keep = rng.random((A, d)) < rng.uniform(0.3, 0.9, size=(A, 1))
    W *= keep
    scale = np.exp(rng.normal(0.0, 0.5, size=A)).clip(0.2, 6.0).astype(np.float32)
    bias = rng.normal(0.0, 0.5, size=A).clip(-2.0, 2.0).astype(np.float32)
    tau = rng.uniform(0.02, 0.15, size=A).astype(np.float32)
    return {
        "W": W, "scale": scale, "bias": bias, "tau": tau,
        "ids": [f"{prefix}_g0_{i:04d}" for i in range(A)],
        "parents": [None] * A,
        "born_gen": np.zeros(A, dtype=np.int32),
    }


def _decisions_for_leg(X, rew, scale_vec, bias_vec, tau_vec, W, d):
    scores = X @ W.T
    z = scores * (scale_vec[None, :] / np.sqrt(max(d, 1))) + bias_vec[None, :]
    p = (1.0 / (1.0 + np.exp(-np.clip(z, -20.0, 20.0)))).astype(np.float32)
    e1 = p - rew["p1"][:, None]
    e0 = (1.0 - p) - rew["p0"][:, None]
    take1 = e1 >= e0
    edge = np.where(take1, e1, e0)
    active = (edge > tau_vec[None, :]) & rew["valid"][:, None]
    chosen_ret = np.where(take1, rew["ret1"][:, None], rew["ret0"][:, None])
    return chosen_ret.astype(np.float32), active, take1


def evaluate_population(data, agents: dict, split: str, is_marcus: bool,
                        d_s: int, d_t: int, chunk: int = 200):
    D = data[split]
    A = agents["W"].shape[0]
    W_all = agents["W"]
    scale = agents["scale"]
    bias = agents["bias"]
    tau = agents["tau"]
    n_out = np.zeros(A, dtype=np.float64)
    tot_out = np.zeros(A, dtype=np.float64)
    for start in range(0, A, chunk):
        end = min(A, start + chunk)
        sl = slice(start, end)
        if not is_marcus:
            ret, active, _ = _decisions_for_leg(D["X"], D, scale[sl], bias[sl], tau[sl], W_all[sl], d_s)
            active = active & D["valid"][:, None]
            ret = np.where(active, ret, 0.0)
        else:
            Ws = W_all[sl, :d_s]
            Wt = W_all[sl, d_s:d_s + d_t]
            Rs, act_s, _ = _decisions_for_leg(D["Xs"], D["s"], scale[sl], bias[sl], tau[sl], Ws, d_s)
            Rt, act_t, _ = _decisions_for_leg(D["Xt"], D["t"], scale[sl], bias[sl], tau[sl], Wt, d_t)
            active = act_s & act_t & D["s"]["valid"][:, None] & D["t"]["valid"][:, None]
            ret = np.where(active, 0.5 * Rs + 0.5 * Rt, 0.0)
        n_out[sl] = active.sum(axis=0)
        tot_out[sl] = ret.sum(axis=0)
    return n_out, tot_out


def fitness_from(n, tot, prior, min_bets):
    return (tot / (n + prior)) * np.minimum(1.0, n / max(min_bets, 1))


def run_evolution(market_data: dict, split_indices: dict, cfg_pod: dict,
                  is_marcus: bool, d_s: int, d_t: int, seed: int, prefix: str,
                  smoke: bool, feature_names, sport: str, market: str):
    rng = np.random.default_rng(seed)
    A = 60 if smoke else int(cfg_pod.get("population", 1000))
    G = 2 if smoke else int(cfg_pod.get("generations", 5))
    n_final = 1 if smoke else int(cfg_pod.get("finalists", 2))
    d_total = d_s + (d_t if is_marcus else 0)
    pop = init_population(rng, A, d_total, prefix)
    data = {}
    for split in ["train", "val", "test"]:
        idx = split_indices[split]
        if not is_marcus:
            data[split] = {k: (v[idx] if isinstance(v, np.ndarray) else v) for k, v in market_data.items()}
        else:
            data[split] = {
                "Xs": market_data["Xs"][idx], "Xt": market_data["Xt"][idx],
                "s": {k: (v[idx] if isinstance(v, np.ndarray) else v) for k, v in market_data["s"].items()},
                "t": {k: (v[idx] if isinstance(v, np.ndarray) else v) for k, v in market_data["t"].items()},
                "game_id": market_data["game_id"][idx],
                "game_date": market_data["game_date"][idx],
            }
    mut_rate = 0.15
    xover_rate = 0.50
    generations_log = []
    for gen in range(G):
        n_tr, tot_tr = evaluate_population(data, pop, "train", is_marcus, d_s, d_t)
        fit_tr = fitness_from(n_tr, tot_tr, prior=50.0, min_bets=100.0 if not smoke else 10.0)
        order = np.argsort(-fit_tr)
        top_roi = float(tot_tr[order[0]] / n_tr[order[0]]) if n_tr[order[0]] > 0 else 0.0
        generations_log.append({
            "gen": gen,
            "best_agent": pop["ids"][int(order[0])],
            "best_fitness": round(float(fit_tr[order[0]]), 6),
            "best_train_roi": round(top_roi, 6),
            "best_train_n": int(n_tr[order[0]]),
            "median_fitness": round(float(np.median(fit_tr)), 6),
            "n_evaluated": int(A),
            "n_culled": int(A // 2),
            "n_survivors": int(A - A // 2),
            "n_offspring": int(A - A // 2),
            "mutation_rate": mut_rate,
            "crossover_rate": xover_rate,
        })
        if gen == G - 1:
            break
        n_survive = max(2, A // 2)
        n_off = A - n_survive
        survive_idx = order[:n_survive]
        parent_pool = order[: max(2, A // 5)]
        newW = np.empty_like(pop["W"])
        newW[:n_survive] = pop["W"][survive_idx]
        new_scale = np.empty(A, dtype=np.float32)
        new_bias = np.empty(A, dtype=np.float32)
        new_tau = np.empty(A, dtype=np.float32)
        new_scale[:n_survive] = pop["scale"][survive_idx]
        new_bias[:n_survive] = pop["bias"][survive_idx]
        new_tau[:n_survive] = pop["tau"][survive_idx]
        new_ids = [pop["ids"][int(i)] for i in survive_idx] + [None] * n_off
        new_parents = [pop["parents"][int(i)] for i in survive_idx] + [None] * n_off
        new_born = np.empty(A, dtype=np.int32)
        new_born[:n_survive] = pop["born_gen"][survive_idx]
        new_born[n_survive:] = gen + 1
        p1 = rng.choice(parent_pool, size=n_off)
        p2 = rng.choice(parent_pool, size=n_off)
        cmask = rng.random((n_off, d_total)) < 0.5
        Woff = np.where(cmask, pop["W"][p1], pop["W"][p2]).astype(np.float32)
        pick1 = rng.random(n_off) < 0.5
        s_off = np.where(pick1, pop["scale"][p1], pop["scale"][p2]).astype(np.float32)
        b_off = np.where(pick1, pop["bias"][p1], pop["bias"][p2]).astype(np.float32)
        t_off = np.where(pick1, pop["tau"][p1], pop["tau"][p2]).astype(np.float32)
        m_mask = rng.random((n_off, d_total)) < mut_rate
        Woff += (m_mask * rng.normal(0.0, 0.30, size=(n_off, d_total))).astype(np.float32)
        reset = rng.random((n_off, d_total)) < 0.02
        Woff = np.where(reset, rng.normal(0.0, 0.6, size=(n_off, d_total)).astype(np.float32), Woff)
        s_off = (s_off * np.exp(rng.normal(0.0, 0.15, size=n_off))).clip(0.1, 8.0).astype(np.float32)
        b_off = (b_off + rng.normal(0.0, 0.15, size=n_off)).clip(-2.5, 2.5).astype(np.float32)
        t_off = (t_off + rng.normal(0.0, 0.015, size=n_off)).clip(0.01, 0.20).astype(np.float32)
        newW[n_survive:] = Woff
        new_scale[n_survive:] = s_off
        new_bias[n_survive:] = b_off
        new_tau[n_survive:] = t_off
        for j in range(n_off):
            new_ids[n_survive + j] = f"{prefix}_g{gen + 1}_{j:04d}"
            new_parents[n_survive + j] = (pop["ids"][int(p1[j])], pop["ids"][int(p2[j])])
        pop = {"W": newW, "scale": new_scale, "bias": new_bias, "tau": new_tau,
               "ids": new_ids, "parents": new_parents, "born_gen": new_born}
    n_va, tot_va = evaluate_population(data, pop, "val", is_marcus, d_s, d_t)
    fit_va = fitness_from(n_va, tot_va, prior=50.0, min_bets=30.0 if not smoke else 5.0)
    va_order = np.argsort(-fit_va)
    chosen = []
    seen = set()
    for idx in va_order:
        if int(idx) in seen:
            continue
        seen.add(int(idx))
        chosen.append(int(idx))
        if len(chosen) >= n_final:
            break
    finalist_records = []
    boot_R = 200 if smoke else 2000
    for rank, ai in enumerate(chosen, start=1):
        agent = {
            "W": pop["W"][ai:ai + 1], "scale": pop["scale"][ai:ai + 1],
            "bias": pop["bias"][ai:ai + 1], "tau": pop["tau"][ai:ai + 1],
            "id": pop["ids"][ai], "parents": pop["parents"][ai],
            "born_gen": int(pop["born_gen"][ai]),
        }
        val_res = score_single_finalist(data["val"], agent, is_marcus, d_s, d_t, seed, bootstrap_R=0)
        test_res = score_single_finalist(data["test"], agent, is_marcus, d_s, d_t, seed, bootstrap_R=boot_R)
        params = {
            "scale": round(float(agent["scale"][0]), 6),
            "bias": round(float(agent["bias"][0]), 6),
            "tau": round(float(agent["tau"][0]), 6),
        }
        if is_marcus:
            params["w_spread"] = [round(float(x), 5) for x in agent["W"][0, :d_s]]
            params["w_total"] = [round(float(x), 5) for x in agent["W"][0, d_s:d_s + d_t]]
        else:
            params["w"] = [round(float(x), 5) for x in agent["W"][0]]
        rec = {
            "agent": agent["id"], "pod": cfg_pod["pod"],
            "captain": cfg_pod.get("captain", cfg_pod["pod"].title()),
            "sport": sport, "market": market,
            "specialty": cfg_pod.get("specialty", ""),
            "proxy": bool(cfg_pod.get("proxy", False)),
            "proxy_notes": cfg_pod.get("proxy_notes", ""),
            "description": cfg_pod.get("description", ""),
            "finalist_rank_within_evolution": rank,
            "born_gen": agent["born_gen"],
            "parents": list(agent["parents"]) if agent["parents"] else None,
            "feature_names": list(feature_names[0]) + list(feature_names[1]) if isinstance(feature_names, tuple) else list(feature_names),
            "n_features": len(feature_names[0]) + len(feature_names[1]) if isinstance(feature_names, tuple) else len(feature_names),
            "params": params,
            "validation": {
                "split": "val", "selected_on": "val",
                "fitness": round(float(fit_va[ai]), 6),
                "n": int(val_res["n"]), "roi": round(float(val_res["roi"]), 6),
                "hit_rate": round(float(val_res["hit_rate"]), 6),
                "paper_pnl_usd": round(float(val_res["paper_pnl_usd"]), 4),
            },
            "test": test_res,
        }
        finalist_records.append(rec)
    return {
        "pod": cfg_pod["pod"], "sport": sport, "market": market,
        "population": int(A), "generations": int(G),
        "variants_tested": int(A * G), "n_finalists": len(finalist_records),
        "mutation_rate": mut_rate, "crossover_rate": xover_rate, "cull_fraction": 0.5,
        "feature_names": {"spread": list(feature_names[0]), "total": list(feature_names[1])} if isinstance(feature_names, tuple) else list(feature_names),
        "dataset_sizes": {s: int(len(split_indices[s])) for s in ["train", "val", "test"]},
        "generations_log": generations_log,
        "finalists": finalist_records,
        "final_population_best_val": {
            "agent": pop["ids"][int(va_order[0])],
            "val_fitness": round(float(fit_va[va_order[0]]), 6),
            "val_roi": round(float(tot_va[va_order[0]] / n_va[va_order[0]]), 6) if n_va[va_order[0]] > 0 else 0.0,
            "val_n": int(n_va[va_order[0]]),
        },
    }


def _agent_decisions(D, agent, is_marcus, d_s, d_t):
    scale = float(agent["scale"][0])
    bias = float(agent["bias"][0])
    tau = float(agent["tau"][0])
    W = agent["W"][0]
    if not is_marcus:
        ret, active, take1 = _decisions_for_leg(
            D["X"], D, np.array([scale], dtype=np.float32),
            np.array([bias], dtype=np.float32), np.array([tau], dtype=np.float32),
            W.reshape(1, -1), d_s)
        active = active[:, 0] & D["valid"]
        t1 = take1[:, 0]
        win = (t1 & (D["y"] == 1)) | ((~t1) & (D["y"] == 0))
        return active, ret[:, 0], win, None
    Ws = W[:d_s].reshape(1, -1)
    Wt = W[d_s:d_s + d_t].reshape(1, -1)
    s = D["s"]
    t = D["t"]
    Rs, act_s, take_s = _decisions_for_leg(
        D["Xs"], s, np.array([scale], dtype=np.float32),
        np.array([bias], dtype=np.float32), np.array([tau], dtype=np.float32), Ws, d_s)
    Rt, act_t, take_t = _decisions_for_leg(
        D["Xt"], t, np.array([scale], dtype=np.float32),
        np.array([bias], dtype=np.float32), np.array([tau], dtype=np.float32), Wt, d_t)
    active = act_s[:, 0] & act_t[:, 0] & s["valid"] & t["valid"]
    combo_ret = 0.5 * Rs[:, 0] + 0.5 * Rt[:, 0]
    p_s1 = 1.0 / s["dec1"]
    p_s0 = 1.0 / s["dec0"]
    p_t1 = 1.0 / t["dec1"]
    p_t0 = 1.0 / t["dec0"]
    ps_chosen = np.where(take_s[:, 0], p_s1, p_s0) / np.maximum(p_s1 + p_s0, 1e-9)
    pt_chosen = np.where(take_t[:, 0], p_t1, p_t0) / np.maximum(p_t1 + p_t0, 1e-9)
    baseline = ps_chosen * pt_chosen
    wins_s = (take_s[:, 0] & (s["y"] == 1)) | ((~take_s[:, 0]) & (s["y"] == 0))
    wins_t = (take_t[:, 0] & (t["y"] == 1)) | ((~take_t[:, 0]) & (t["y"] == 0))
    wins_joint = wins_s & wins_t
    return active, combo_ret, wins_joint, baseline


def score_single_finalist(D, agent, is_marcus, d_s, d_t, seed, bootstrap_R=2000):
    active, ret, win_or_joint, baseline = _agent_decisions(D, agent, is_marcus, d_s, d_t)
    idx = np.where(active)[0]
    had_active = len(idx)
    split_label = "test" if bootstrap_R > 0 else "val"
    if had_active == 0:
        return {
            "split": split_label, "n": 0, "wins": 0, "hit_rate": 0.0, "roi": 0.0,
            "paper_pnl_usd": 0.0, "paper_bankroll_usd": START_BANKROLL,
            "staked_usd": 0.0, "max_drawdown_usd": 0.0,
            "ci_low": 0.0, "ci_high": 0.0, "p_value": 1.0,
            "n_before_bankroll_stop": 0, "by_date": [],
        }
    r = ret[idx].astype(np.float64)
    w = win_or_joint[idx].astype(np.float64)
    gids = D["game_id"][idx]
    dates = D["game_date"][idx]
    pnl_seq = STAKE_USD * r
    cum = np.cumsum(pnl_seq)
    before = START_BANKROLL + np.concatenate(([0.0], cum[:-1]))
    affordable = before >= STAKE_USD
    if not affordable.all():
        first_bad = int(np.argmax(~affordable))
        r, w, gids, dates = r[:first_bad], w[:first_bad], gids[:first_bad], dates[:first_bad]
        pnl_seq, cum = pnl_seq[:first_bad], cum[:first_bad]
    n = int(len(r))
    if n == 0:
        return {
            "split": split_label, "n": 0, "wins": 0, "hit_rate": 0.0, "roi": 0.0,
            "paper_pnl_usd": 0.0, "paper_bankroll_usd": START_BANKROLL,
            "staked_usd": 0.0, "max_drawdown_usd": 0.0,
            "ci_low": 0.0, "ci_high": 0.0, "p_value": 1.0,
            "n_before_bankroll_stop": had_active, "by_date": [],
        }
    pnl = float(pnl_seq.sum())
    staked = float(STAKE_USD * n)
    roi = float(pnl / staked)
    wins = int(w.sum())
    bankroll = float(START_BANKROLL + pnl)
    path = np.concatenate(([START_BANKROLL], START_BANKROLL + cum))
    peak = np.maximum.accumulate(path)
    max_dd = float((peak - path).max())
    res = {
        "split": split_label, "n": n, "wins": wins, "hit_rate": float(wins / n),
        "roi": roi, "paper_pnl_usd": pnl, "paper_bankroll_usd": bankroll,
        "staked_usd": staked, "max_drawdown_usd": max_dd,
        "n_before_bankroll_stop": had_active,
    }
    if is_marcus and baseline is not None:
        res["marcus_independence_baseline_joint_prob"] = float(np.mean(baseline[idx][:n]))
    by_date = {}
    for k in range(n):
        d = str(dates[k])
        rec = by_date.setdefault(d, [0, 0.0, 0, 0.0])
        rec[0] += 1
        rec[1] += float(pnl_seq[k])
        rec[2] += int(w[k])
        rec[3] += STAKE_USD
    res["by_date"] = [[d, int(v[0]), round(v[1], 4), int(v[2]), round(v[3], 2)] for d, v in sorted(by_date.items())]
    if bootstrap_R <= 0:
        res["ci_low"] = roi
        res["ci_high"] = roi
        res["p_value"] = 1.0
        return res
    uniq, inv = np.unique(gids.astype(str), return_inverse=True)
    G = len(uniq)
    S = np.bincount(inv, weights=r, minlength=G)
    N = np.bincount(inv, minlength=G).astype(np.float64)
    if G >= 2:
        var_R = (G / (G - 1.0)) * float(np.sum((S - roi * N) ** 2))
        se = math.sqrt(max(var_R, 0.0)) / float(n)
    else:
        se = 0.0
    if se > 0:
        z = roi / se
        p_val = float(min(1.0, max(0.0, 0.5 * math.erfc(z / math.sqrt(2.0)))))
    else:
        p_val = 1.0
    rng = np.random.default_rng(stable_seed(seed, agent["id"]))
    if G >= 2:
        boots = np.empty(bootstrap_R, dtype=np.float64)
        step = max(1, min(bootstrap_R, int(2_000_000 // max(G, 1))))
        for start in range(0, bootstrap_R, step):
            end = min(bootstrap_R, start + step)
            picks = rng.integers(0, G, size=(end - start, G))
            denom = N[picks].sum(axis=1)
            numer = S[picks].sum(axis=1)
            boots[start:end] = np.where(denom > 0, numer / np.maximum(denom, 1e-12), 0.0)
        ci_low = float(np.percentile(boots, 2.5))
        ci_high = float(np.percentile(boots, 97.5))
    else:
        ci_low = roi
        ci_high = roi
    res["ci_low"] = ci_low
    res["ci_high"] = ci_high
    res["p_value"] = p_val
    res["n_game_clusters"] = int(G)
    res["cluster_robust_se"] = float(se)
    return res


def run_sport_worker(sport: str, data_dir: Path, seed: int, out_dir: Path,
                     smoke: bool = False, pods_cfg_dir: Path | None = None) -> Path:
    t0 = time.time()
    pods_cfg = load_pods_configs(pods_cfg_dir)
    spread_file = MARKET_FILES[(sport, "SPREAD")]
    total_file = MARKET_FILES[(sport, "TOTAL")]
    spread_df, spread_load_audit = load_dataset_frame(data_dir, spread_file)
    total_df, total_load_audit = load_dataset_frame(data_dir, total_file)
    date_split, split_info = make_split_map(spread_df, total_df)
    spread_df["split"] = spread_df["game_date"].map(date_split)
    total_df["split"] = total_df["game_date"].map(date_split)
    assert spread_df["split"].notna().all() and total_df["split"].notna().all()
    audits = {
        "SPREAD": {**spread_load_audit, **dataset_audit(spread_df)},
        "TOTAL": {**total_load_audit, **dataset_audit(total_df)},
    }
    evolutions = []
    marcus_summary = {}
    for market, df in [("SPREAD", spread_df), ("TOTAL", total_df)]:
        for pod in POD_ORDER:
            if pod == "marcus":
                continue
            cfg = pods_cfg[pod]
            feats, feat_info = select_features(df, cfg)
            if not feats:
                evolutions.append({
                    "pod": pod, "sport": sport, "market": market,
                    "error": "no features passed train coverage threshold",
                    "feature_info": feat_info, "finalists": [],
                    "generations_log": [], "variants_tested": 0,
                })
                continue
            X, kept_feats = prepare_feature_matrix(df, feats)
            arrays = build_market_arrays(df, X, market)
            idx = {s: np.where(arrays["split"] == s)[0] for s in ["train", "val", "test"]}
            if smoke:
                idx = {s: idx[s][:lim] for s, lim in [("train", 1200), ("val", 600), ("test", 600)]}
            ev_seed = stable_seed(seed, pod, sport, market)
            prefix = f"{pod}_{sport}_{market}"
            evo = run_evolution(arrays, idx, cfg, False, len(kept_feats), 0,
                                ev_seed, prefix, smoke, kept_feats, sport, market)
            evo["feature_info"] = feat_info
            evolutions.append(evo)
            print(f"[{sport} {market} {pod}] d={len(kept_feats)} variants={evo['variants_tested']} "
                  f"finalists={[ (f['validation']['roi'], f['test']['roi'], f['test']['n']) for f in evo['finalists'] ]}",
                  flush=True)
    cfg = pods_cfg["marcus"]
    feats_s, feat_info_s = select_features(spread_df, cfg)
    feats_t, feat_info_t = select_features(total_df, cfg)
    if feats_s and feats_t:
        Xs, kept_s = prepare_feature_matrix(spread_df, feats_s)
        Xt, kept_t = prepare_feature_matrix(total_df, feats_t)
        s_arr = build_market_arrays(spread_df, Xs, "SPREAD")
        t_arr = build_market_arrays(total_df, Xt, "TOTAL")
        t_pos = {gid: i for i, gid in enumerate(t_arr["game_id"])}
        cs, ct, seen = [], [], set()
        for i, gid in enumerate(s_arr["game_id"]):
            if gid in seen or gid not in t_pos:
                continue
            j = t_pos[gid]
            if s_arr["game_date"][i] != t_arr["game_date"][j]:
                continue
            seen.add(gid)
            cs.append(i)
            ct.append(j)
        cs = np.array(cs, dtype=np.int64)
        ct = np.array(ct, dtype=np.int64)
        combined = {
            "Xs": s_arr["X"][cs], "Xt": t_arr["X"][ct],
            "s": {k: (v[cs] if isinstance(v, np.ndarray) else v) for k, v in s_arr.items() if k != "X"},
            "t": {k: (v[ct] if isinstance(v, np.ndarray) else v) for k, v in t_arr.items() if k != "X"},
            "game_id": s_arr["game_id"][cs],
            "game_date": s_arr["game_date"][cs],
            "split": s_arr["split"][cs],
        }
        idx = {s: np.where(combined["split"] == s)[0] for s in ["train", "val", "test"]}
        if smoke:
            idx = {s: idx[s][:lim] for s, lim in [("train", 1200), ("val", 600), ("test", 600)]}
        ev_seed = stable_seed(seed, "marcus", sport, "SPREAD+TOTAL")
        prefix = f"marcus_{sport}_SGP"
        evo = run_evolution(combined, idx, cfg, True, len(kept_s), len(kept_t),
                            ev_seed, prefix, smoke, (kept_s, kept_t), sport, "SPREAD+TOTAL")
        full_test_idx = np.where(combined["split"] == "test")[0]
        if len(full_test_idx) > 0:
            ys = combined["s"]["y"][full_test_idx]
            yt = combined["t"]["y"][full_test_idx]
            pair_pmf = float(np.mean((ys == 1) & (yt == 1)))
            indep = float(np.mean(ys == 1) * np.mean(yt == 1))
            corr = float(np.corrcoef(ys, yt)[0, 1]) if len(ys) > 2 and np.std(ys) > 0 and np.std(yt) > 0 else 0.0
            marcus_summary = {
                "joined_games_total": int(len(combined["game_id"])),
                "test_joined_games": int(len(full_test_idx)),
                "test_home_over_joint_rate": round(pair_pmf, 5),
                "test_independence_product": round(indep, 5),
                "test_spread_total_outcome_corr": round(corr, 5),
                "note": "Genuinely observed joint outcomes from real spread and total rows on the same game_id. No invented parlay quote; paper P&L is the sum of real single-leg sportsbook-odds bets ($5 each).",
            }
        evo["feature_info"] = {"spread": feat_info_s, "total": feat_info_t}
        evo["marcus_summary"] = marcus_summary
        evolutions.append(evo)
        print(f"[{sport} SPREAD+TOTAL marcus] d={len(kept_s)}+{len(kept_t)} variants={evo['variants_tested']} "
              f"finalists={[ (f['validation']['roi'], f['test']['roi'], f['test']['n']) for f in evo['finalists'] ]}",
              flush=True)
    else:
        evolutions.append({
            "pod": "marcus", "sport": sport, "market": "SPREAD+TOTAL",
            "error": "no features passed train coverage threshold",
            "finalists": [], "generations_log": [], "variants_tested": 0,
        })
    result = {
        "sport": sport, "seed": seed, "smoke": bool(smoke), "cutoff": CUTOFF,
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "split_info": split_info,
        "dataset_audits": audits,
        "marcus_summary": marcus_summary,
        "evolutions": evolutions,
        "worker_elapsed_sec": round(time.time() - t0, 2),
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"sport_{sport}.json"
    tmp = out_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(result, separators=(",", ":")))
    os.replace(tmp, out_path)
    print(f"[{sport}] wrote {out_path} elapsed={result['worker_elapsed_sec']}s", flush=True)
    return out_path


def run_agent37_jobs(seed: int, max_cost: float, smoke: bool) -> dict:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    run_id = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
    out_root = WORK_DIR / f"agent37_out_{run_id}"
    script_rel = os.path.relpath(LEAGUE_DIR / "league_runner.py", WORK_DIR)
    pods_rel = os.path.relpath(LEAGUE_DIR / "pods", WORK_DIR)
    jobs = []
    for sport in SPORTS:
        inputs = [pods_rel]
        for market in ["SPREAD", "TOTAL"]:
            p = DATA_R2 / MARKET_FILES[(sport, market)]
            assert p.exists(), f"missing {p}"
            inputs.append(os.path.relpath(p, WORK_DIR))
        args = ["--worker", "--sport", sport, "--seed", str(seed)]
        if smoke:
            args.append("--smoke")
        jobs.append({"name": sport, "script": script_rel, "args": args, "inputs": inputs})
    manifest_path = WORK_DIR / "agent37_manifest.json"
    manifest_path.write_text(json.dumps({"jobs": jobs}, indent=2))
    cmd = [
        sys.executable, str(RUNNER), "run-batch",
        "--manifest", str(manifest_path),
        "--pip", "numpy", "--pip", "pandas", "--pip", "pyarrow",
        "--memory", "4", "--timeout", "1800",
        "--max-cost", str(max_cost),
        "--output-dir", str(out_root),
    ]
    print("[agent37] " + " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    (WORK_DIR / f"agent37_runner_stdout_{run_id}.json").write_text(proc.stdout or "")
    (WORK_DIR / f"agent37_runner_stderr_{run_id}.txt").write_text(proc.stderr or "")
    if proc.returncode != 0:
        print(proc.stdout[-4000:], file=sys.stderr)
        print(proc.stderr[-4000:], file=sys.stderr)
        raise RuntimeError(f"agent37_runner failed with exit code {proc.returncode}")
    try:
        summary = json.loads(proc.stdout)
    except Exception:
        summary = {"raw_stdout_tail": proc.stdout[-2000:]}
    print("[agent37] completed; output root:", out_root, flush=True)
    return {"run_id": run_id, "output_root": str(out_root), "summary": summary}


def collect_agent37_results(out_root: Path) -> list[Path]:
    found = {}
    for p in sorted(Path(out_root).rglob("sport_*.json")):
        found[p.stem.replace("sport_", "")] = p
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for sport in SPORTS:
        if sport not in found:
            raise RuntimeError(f"Agent37 output missing result for {sport} under {out_root}")
        dest = RESULTS_DIR / f"sport_{sport}.json"
        dest.write_text(found[sport].read_text())
        data = json.loads(dest.read_text())
        assert data.get("cutoff") == CUTOFF
        saved.append(dest)
    return saved


def run_local_all(seed: int, smoke: bool, data_dir: Path, out_dir: Path) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    return [run_sport_worker(sport, data_dir, seed, out_dir, smoke=smoke) for sport in SPORTS]


def bh_qvalues(pvals: np.ndarray) -> np.ndarray:
    p = np.asarray(pvals, dtype=np.float64)
    m = len(p)
    if m == 0:
        return p
    order = np.argsort(p)
    q_sorted = np.empty(m, dtype=np.float64)
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        rank = rank_idx + 1
        prev = min(prev, p[i] * m / rank)
        q_sorted[rank_idx] = min(prev, 1.0)
    q = np.empty(m, dtype=np.float64)
    for rank_idx in range(m):
        q[order[rank_idx]] = q_sorted[rank_idx]
    return q


PODS_META = {p: json.loads((LEAGUE_DIR / "pods" / p / "config.json").read_text()) for p in POD_ORDER}


def strip_difficulty(audits: dict) -> dict:
    out = {}
    for m, a in audits.items():
        aa = dict(a)
        aa.pop("date_difficulty_proxy", None)
        out[m] = aa
    return out


def merge_results(seed: int) -> dict:
    by_sport = {}
    for sport in SPORTS:
        p = RESULTS_DIR / f"sport_{sport}.json"
        if not p.exists():
            raise FileNotFoundError(f"missing result {p}")
        by_sport[sport] = json.loads(p.read_text())
    finalists, evolution_rows = [], []
    total_variants = 0
    total_evolutions = 0
    for sport in SPORTS:
        res = by_sport[sport]
        for evo in res.get("evolutions", []):
            total_variants += int(evo.get("variants_tested", 0))
            total_evolutions += 1
            evolution_rows.append({
                "sport": sport, "pod": evo.get("pod"), "market": evo.get("market"),
                "population": evo.get("population"), "generations": evo.get("generations"),
                "variants_tested": int(evo.get("variants_tested", 0)),
                "feature_info": evo.get("feature_info"),
                "marcus_summary": evo.get("marcus_summary"),
                "generations_log": evo.get("generations_log"),
                "final_population_best_val": evo.get("final_population_best_val"),
            })
            for f in evo.get("finalists", []):
                f = dict(f)
                f["sport"] = sport
                finalists.append(f)
    pvals = np.array([float(f.get("test", {}).get("p_value", 1.0)) for f in finalists], dtype=np.float64)
    qvals = bh_qvalues(pvals)
    for f, q in zip(finalists, qvals):
        t = f["test"]
        n = int(t.get("n", 0))
        roi = float(t.get("roi", 0.0))
        ci_low = float(t.get("ci_low", 0.0))
        qv = float(q)
        t["q_value"] = qv
        if n < 100:
            verdict = "INCONCLUSIVE"
        elif roi <= 0:
            verdict = "NO EDGE"
        elif ci_low > 0 and qv <= 0.05:
            verdict = "EDGE"
        else:
            verdict = "INCONCLUSIVE"
        f["verdict"] = verdict
        f["q_value"] = qv
    merged = {
        "seed": seed, "cutoff": CUTOFF, "sports": SPORTS, "pods": PODS_META,
        "n_evolutions": total_evolutions,
        "total_variants_tested": total_variants,
        "n_finalists": len(finalists),
        "bh_family_size": len(finalists),
        "bh_method": "Benjamini-Hochberg FDR across all frozen finalist one-sided cluster-robust test p-values",
        "finalists": finalists,
        "evolution_summaries": evolution_rows,
        "sport_results_meta": {
            s: {
                "split_info": by_sport[s].get("split_info"),
                "dataset_audits": strip_difficulty(by_sport[s].get("dataset_audits", {})),
                "marcus_summary": by_sport[s].get("marcus_summary"),
                "smoke": by_sport[s].get("smoke", False),
            } for s in SPORTS
        },
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "merged_finalists.json").write_text(json.dumps(merged, indent=1))
    return merged


def _detect_agent37_info() -> dict | None:
    files = sorted(WORK_DIR.glob("agent37_runner_stdout_*.json")) if WORK_DIR.exists() else []
    if not files:
        return None
    try:
        payload = json.loads(files[-1].read_text())
    except Exception:
        return None
    jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
    cost = sum(float(j.get("estimated_cost_usd", 0.0) or 0.0) for j in jobs if isinstance(j, dict))
    return {
        "used": bool(payload.get("success")) and len(jobs) > 0,
        "batch_id": payload.get("batch_id"),
        "runtime_seconds": payload.get("runtime_seconds"),
        "n_jobs": len(jobs),
        "estimated_cost_usd": round(cost, 6),
        "max_cost_usd_cap": 1.0,
        "source_file": files[-1].name,
    }


def write_ledger(merged: dict, agent37_info: dict | None = None) -> Path:
    path = LEAGUE_DIR / "multiple_testing_ledger.jsonl"
    lines = []
    if agent37_info is None:
        agent37_meta = _detect_agent37_info() or {"used": False, "max_cost_usd_cap": 1.0}
    else:
        payload = agent37_info.get("summary", {}) if isinstance(agent37_info, dict) else {}
        jobs = payload.get("jobs", []) if isinstance(payload, dict) else []
        cost = sum(float(j.get("estimated_cost_usd", 0.0) or 0.0) for j in jobs if isinstance(j, dict))
        agent37_meta = {
            "used": True,
            "batch_id": payload.get("batch_id"),
            "runtime_seconds": payload.get("runtime_seconds"),
            "n_jobs": len(jobs),
            "estimated_cost_usd": round(cost, 6),
            "max_cost_usd_cap": 1.0,
        }
    lines.append({
        "event": "run_summary",
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "seed": merged["seed"], "cutoff": merged["cutoff"],
        "pods": len(POD_ORDER), "population_per_pod": 1000, "generations": 5,
        "n_evolutions": merged["n_evolutions"],
        "total_strategy_variants_tested": merged["total_variants_tested"],
        "n_frozen_finalists": merged["n_finalists"],
        "bh_family_size": merged["bh_family_size"], "bh_method": merged["bh_method"],
        "agent37_compute": agent37_meta,
    })
    for evo in merged["evolution_summaries"]:
        lines.append({
            "event": "evolution",
            "sport": evo["sport"], "pod": evo["pod"], "market": evo["market"],
            "population": evo["population"], "generations": evo["generations"],
            "variants_tested": evo["variants_tested"],
        })
    for f in merged["finalists"]:
        t = f["test"]
        lines.append({
            "event": "finalist_test",
            "agent": f["agent"], "pod": f["pod"], "sport": f["sport"], "market": f["market"],
            "n": int(t.get("n", 0)), "roi": round(float(t.get("roi", 0.0)), 6),
            "hit_rate": round(float(t.get("hit_rate", 0.0)), 6),
            "ci_low": round(float(t.get("ci_low", 0.0)), 6),
            "p_value": round(float(t.get("p_value", 1.0)), 6),
            "q_value": round(float(f.get("q_value", 1.0)), 6),
            "verdict": f["verdict"],
        })
    path.write_text("\n".join(json.dumps(x, separators=(",", ":")) for x in lines) + "\n")
    return path


def leaderboard_records(merged: dict) -> list[dict]:
    recs = []
    for f in merged["finalists"]:
        t = f["test"]
        desc = (
            f"pod={f['pod']}; captain={f.get('captain', f['pod'])}; specialty={f.get('specialty','')}; "
            f"proxy={bool(f.get('proxy', False))}; generation={f.get('born_gen')}; "
            f"paper_bankroll_usd={round(float(t.get('paper_bankroll_usd', 0.0)), 2)}; "
            f"val_roi={float(f['validation'].get('roi', 0.0)):.4f}; val_n={int(f['validation'].get('n', 0))}; "
            f"ci95_low={float(t.get('ci_low', 0.0)):.4f}; ci95_high={float(t.get('ci_high', 0.0)):.4f}; "
            f"q_value={float(f.get('q_value', 1.0)):.4f}; verdict={f['verdict']}; "
            f"pricing=real sportsbook American odds with vig (not Kalshi fills, no maker claim); "
            f"{f.get('description','')}"
        )
        recs.append({
            "agent": f["agent"],
            "sport": f["sport"],
            "market": f["market"],
            "paper_pnl_usd": round(float(t.get("paper_pnl_usd", 0.0)), 4),
            "roi": round(float(t.get("roi", 0.0)), 6),
            "hit_rate": round(float(t.get("hit_rate", 0.0)), 6),
            "n": int(t.get("n", 0)),
            "validation": "test",
            "description": desc,
        })
    return recs


def write_leaderboard_jsonl(merged: dict) -> Path:
    path = LEAGUE_DIR / "leaderboard.jsonl"
    recs = leaderboard_records(merged)
    path.write_text("\n".join(json.dumps(r, separators=(",", ":")) for r in recs) + "\n")
    return path


def write_readme(merged: dict) -> Path:
    path = LEAGUE_DIR / "README.md"
    text = f"""# Pro Bettor Paper-Trading Sandbox League (retry build)

Paper-only historical research league. Six captains, 1,000 vectorized numpy agents per captain,
5 generations, fixed chronological splits per sport, frozen finalist test evaluation.
Seed: {merged['seed']}. Data cutoff: `{CUTOFF}` (no date after it was read into any model).

## Rerun command

```bash
cd /workspace/master-betting
python3 research/sandbox_league/league_runner.py --compute agent37 --seed 20261230 --max-cost 1.0
```

Offloads the evolution to Agent37 through `research/agent37_fleet/agent37_runner.py`
(3 sport shards, 4 GB RAM each, worst-case batch cost well under the $1.00 job cap).
Other documented modes:

```bash
nice -n 19 python3 research/sandbox_league/league_runner.py --compute local --smoke --seed 20261230
python3 research/sandbox_league/league_runner.py --from-results --seed 20261230
```

No cron job or scheduler is installed. To schedule later, run the command above from your own
scheduler (documented only).

## Data and fixed split
- Primary files: `research/bettor_society/data_r2/` spread and total datasets for NBA, NCAAB, NFL
  (`NBA_SPREAD_R2.parquet`, `NBA_TOTAL_R2.parquet`, `NCAAB_SPREAD_R2.parquet`, `NCAAB_TOTAL_R2.parquet`,
  `NFL_SPREAD_R2.parquet`, `NFL_TOTAL_R2.parquet`). Each row has real pregame sportsbook American odds
  (`home_spread_odds`/`away_spread_odds`, `over_odds`/`under_odds`) with vig included.
- `research/bettor_society/data/*.parquet` (round 1) have no pregame odds columns (only `market_p`
  fair probabilities), so they cannot meet the real-vig ROI rule and are not used for ROI claims.
- `real_oddsapi_alts.parquet` is alt-line only with no joined feature matrix; inspected but not used
  for ROI claims in this build.
- Every input row with `game_date > {CUTOFF}` is dropped and the maximum retained date is asserted.
- Fixed chronological split separately within each sport from the union of spread and total distinct
  dates: earliest 60% train, next 20% validation/selection, latest 20% final test. Sports are separate
  models; outputs report per sport and market.

## Strategy agents
- 6 pods x 1,000 agents = 6,000 agents per generation, 5 generations (30,000 pod-agent evaluations per
  sport-market; {merged['total_variants_tested']:,} total variant evaluations across
  {merged['n_evolutions']} evolutions).
- Genes: sparse linear feature weights, sigmoid scale, bias, edge threshold. 50% uniform crossover,
  15% weight mutation plus scalar mutation, bottom 50% culled each generation.
- Training fitness: shrunk ROI `total_return / (n + 50)` with a minimum-bets factor. Validation selects
  finalists; only frozen finalists are scored once on test.
- Pricing: real sportsbook American odds with vig. Fees are the vig embedded in the quoted odds.
  No zero-vig rows, no translated_main_fair. Sportsbook-based paper results, not Kalshi fills.
- Paper bankroll: <redacted> start per finalist, flat $10 per paper bet (Marcus splits $5/$5 across the
  two real single-leg odds). Betting stops if bankroll cannot cover the next stake.
- Gate: EDGE only if test ROI > 0, game-clustered 95% CI lower bound > 0, BH q <= 0.05, and n >= 100
  test bets. n < 100 -> INCONCLUSIVE; ROI <= 0 with n >= 100 -> NO EDGE; otherwise INCONCLUSIVE.

## Captain limitations / proxies
- **Marcus**: genuinely observed joint spread+total outcomes on the same game_id; no invented parlay
  quote; P&L is the sum of two real single-leg sportsbook bets.
- **Elena**: no verified 1Q/1H scoring lines or outcomes exist in the export -> early-script proxy.
- **Victor**: NBA/NCAAB have rotation/usage/rotation-shock features; NFL uses QB starts/rating and
  blowout-risk proxies (no minutes data).
- **Kai**: OddsAPI sharp/soft/steam fields cover only recent dates and are dropped when training
  coverage is insufficient; NFL closing-spread columns have a sign bug and are excluded. Line-gap and
  dispersion proxies are used where sharp features are unavailable.
- **Nadia**: no xG and no travel-mileage fields exist -> pace/defense/expected-total/rest/weather proxies.
- **Theo**: no travel-mileage or public-bet percentage fields exist -> rest/referee/market-vs-form gap proxies.

## Outputs
- `LEADERBOARD.md` and `leaderboard.jsonl`
- `arenas/BOOK_VS_SHARP_FINDINGS.md` (synthetic pricing clearly labeled)
- `arenas/GENETIC_LINEAGE.md`
- `arenas/COURTROOM_VERDICTS.md`
- `arenas/REPLAY_DOJO_REPORT.md`
- `arenas/BUG_BOUNTY_LOG.md`
- `multiple_testing_ledger.jsonl`
- `results/sport_*.json` (compact eval JSONs) and `results/merged_finalists.json`

## Notes
- No database access, no live code edits, no bets, no external messages, no maker-ROI claim.
- `TOOL_SCOUT.md` and `tool_scout_wiring_queue.json` are untouched.
- Work logs and Agent37 manifests live in
  `research/freebuff_runs/00_FBQ-PRO_BETTOR_SANDBOX_LEAGUE_RETRY_work/`.
"""
    path.write_text(text)
    return path


def write_leaderboard_md(merged: dict) -> Path:
    path = LEAGUE_DIR / "LEADERBOARD.md"
    finalists = merged["finalists"]
    n_edge = sum(1 for f in finalists if f["verdict"] == "EDGE")
    n_no = sum(1 for f in finalists if f["verdict"] == "NO EDGE")
    n_inc = sum(1 for f in finalists if f["verdict"] == "INCONCLUSIVE")
    lines = []
    lines.append("# Pro Bettor Paper-Trading Sandbox League - Leaderboard")
    lines.append("")
    lines.append(f"**Completed:** {time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime())}  ")
    lines.append(f"**Seed:** {merged['seed']} | **Data cutoff:** `{CUTOFF}` | **Pricing:** real pregame sportsbook American odds with vig (paper sportsbook results, not Kalshi fills; no maker-ROI claim)")
    lines.append("")
    lines.append("## Summary")
    lines.append(f"- Strategies tested: **{merged['total_variants_tested']:,}** variant evaluations across **{merged['n_evolutions']}** evolutions (6 pods x 1,000 agents x 5 generations).")
    lines.append(f"- Frozen finalists scored once on final test: **{len(finalists)}** (BH q <= 0.05 across this family).")
    lines.append(f"- Verdicts: **EDGE={n_edge}**, **NO EDGE={n_no}**, **INCONCLUSIVE={n_inc}**.")
    lines.append("- Gate: EDGE only if test fee-adjusted ROI > 0, game-clustered 95% CI lower bound > 0, BH q <= 0.05, n >= 100 test bets.")
    lines.append("- Paper bankroll: <redacted> start per finalist; flat $10 paper stake per bet; betting stops if bankroll < stake.")
    lines.append("- Splits per sport: earliest 60% of distinct dates train, next 20% validation (finalist selection), latest 20% frozen final test.")
    lines.append("")
    lines.append("## Pod summary")
    lines.append("")
    lines.append("| Captain (pod) | Specialty | Proxy? | Finalists | Best test ROI | Mean test ROI | EDGE verdicts | Paper P&L sum ($) |")
    lines.append("|---|---|---|---:|---:|---:|---:|---:|")
    for pod in POD_ORDER:
        meta = PODS_META[pod]
        fs = [f for f in finalists if f["pod"] == pod]
        if fs:
            best = max(f["test"]["roi"] for f in fs)
            mean = float(np.mean([f["test"]["roi"] for f in fs]))
            edge_n = sum(1 for f in fs if f["verdict"] == "EDGE")
            pnl = sum(f["test"]["paper_pnl_usd"] for f in fs)
        else:
            best = mean = pnl = 0.0
            edge_n = 0
        lines.append(f"| {meta.get('captain', pod.title())} ({pod}) | {meta.get('specialty','')} | "
                     f"{'yes' if meta.get('proxy') else 'no'} | {len(fs)} | {best*100:.2f}% | {mean*100:.2f}% | "
                     f"{edge_n} | {pnl:,.2f} |")
    lines.append("")
    lines.append("## Frozen finalist leaderboard (final test split = `test`)")
    lines.append("")
    lines.append("| # | Pod | Agent | Sport | Market | Paper bankroll ($) | Paper P&L ($) | Hit rate | n | ROI after fees | Split label | Val ROI | 95% CI low | BH q | Verdict | Description / proxy note |")
    lines.append("|---:|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---|---|")
    ordered = sorted(finalists, key=lambda f: (POD_ORDER.index(f["pod"]), f["sport"], f["market"], -f["test"]["roi"], f["agent"]))
    for i, f in enumerate(ordered, start=1):
        t = f["test"]
        v = f["validation"]
        note = f["description"]
        if f.get("proxy"):
            pn = f.get("proxy_notes", "")
            note = (pn if pn.upper().startswith("PROXY") else "PROXY: " + pn)[:180]
        lines.append(
            f"| {i} | {f['pod'].title()} | `{f['agent']}` | {f['sport']} | {f['market']} | "
            f"{t.get('paper_bankroll_usd', 0.0):,.2f} | {t.get('paper_pnl_usd', 0.0):,.2f} | "
            f"{t.get('hit_rate', 0.0)*100:.2f}% | {int(t.get('n', 0))} | {t.get('roi', 0.0)*100:.2f}% | "
            f"test (val-selected, frozen) | {v.get('roi', 0.0)*100:.2f}% | {t.get('ci_low', 0.0)*100:.2f}% | "
            f"{f.get('q_value', 1.0):.4f} | **{f['verdict']}** | {note.replace('|', '/')} |"
        )
    lines.append("")
    lines.append("## Data & validation guardrails verified")
    lines.append("- Every row used has `game_date <= 2026-12-26` and the maximum retained date was asserted per dataset.")
    lines.append("- No `translated_main_fair`, synthetic zero-vig, or `market_p` prices were used for ROI. Prices are real sportsbook American odds.")
    lines.append("- `data/*.parquet` round-1 files lack odds columns and were not used for ROI. `real_oddsapi_alts.parquet` has alt asks only and no feature matrix; not used here.")
    lines.append("- No December 2026 quote_time_log / results.jsonl forward sample or sealed holdout was read.")
    lines.append("- No database was opened. No live model or production code was edited. No bets or external messages were sent.")
    lines.append("- See `arenas/` for the five arena outputs, `multiple_testing_ledger.jsonl` for all variant counts, and `README.md` for rerun commands.")
    lines.append("")
    lines.append("## Wide candidate coverage note")
    lines.append(f"All {merged['total_variants_tested']:,} variant evaluations were run across all six pods, six sport-market datasets (spread/total for NBA, NCAAB, NFL), 1,000 agents per pod per evolution, 5 generations. The finalist table above reports every frozen validation-selected finalist, including negative results and proxies.")
    lines.append("")
    tmp = path.with_suffix(".md.tmp")
    tmp.write_text("\n".join(lines) + "\n")
    os.replace(tmp, path)
    return path


def run_arenas(merged: dict) -> list[str]:
    if str(ARENAS_DIR) not in sys.path:
        sys.path.insert(0, str(ARENAS_DIR))
    import importlib
    outputs = []
    for mod_name in ["arena_genetic_lab", "arena_book_vs_sharp", "arena_courtroom",
                     "arena_replay_dojo", "arena_bug_bounty"]:
        mod = importlib.import_module(mod_name)
        out = mod.run(merged=merged, results_dir=RESULTS_DIR, arenas_dir=ARENAS_DIR,
                      league_dir=LEAGUE_DIR, root=ROOT)
        outputs.append(str(out))
        print(f"[arena] wrote {out}", flush=True)
    return outputs


def finalize_reports(seed: int, agent37_info: dict | None = None) -> dict:
    merged = merge_results(seed)
    write_ledger(merged, agent37_info=agent37_info)
    write_readme(merged)
    write_leaderboard_jsonl(merged)
    run_arenas(merged)
    write_leaderboard_md(merged)
    keys_expected = ["agent", "sport", "market", "paper_pnl_usd", "roi", "hit_rate", "n", "validation", "description"]
    recs = [json.loads(x) for x in (LEAGUE_DIR / "leaderboard.jsonl").read_text().splitlines() if x.strip()]
    for r in recs:
        assert list(r.keys()) == keys_expected, f"unexpected JSONL keys {list(r.keys())}"
    print(f"[done] finalists={merged['n_finalists']} variants={merged['total_variants_tested']} "
          f"edge={sum(1 for f in merged['finalists'] if f['verdict']=='EDGE')}", flush=True)
    return merged


def main():
    ap = argparse.ArgumentParser(description="Pro Bettor Paper-Trading Sandbox League runner")
    ap.add_argument("--seed", type=int, default=SEED_DEFAULT)
    ap.add_argument("--compute", choices=["agent37", "local", "none"], default="agent37")
    ap.add_argument("--from-results", action="store_true")
    ap.add_argument("--smoke", action="store_true")
    ap.add_argument("--max-cost", type=float, default=1.0)
    ap.add_argument("--data-dir", type=str, default=str(DATA_R2))
    ap.add_argument("--out-dir", type=str, default=None)
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--sport", choices=SPORTS, default=None)
    args = ap.parse_args()
    if args.worker:
        in_dir = Path(os.environ.get("AGENT37_INPUT_DIR", args.data_dir))
        out_dir = Path(os.environ.get("AGENT37_OUTPUT_DIR", args.out_dir or str(WORK_DIR / "worker_out")))
        if args.sport is None:
            raise SystemExit("--worker requires --sport")
        run_sport_worker(args.sport, in_dir, args.seed, out_dir, smoke=args.smoke)
        return
    if args.from_results:
        finalize_reports(args.seed)
        return
    if args.compute == "agent37":
        info = run_agent37_jobs(args.seed, args.max_cost, args.smoke)
        collect_agent37_results(Path(info["output_root"]))
        finalize_reports(args.seed, agent37_info=info)
        return
    if args.compute == "local":
        out_dir = Path(args.out_dir) if args.out_dir else (WORK_DIR / ("smoke_results" if args.smoke else "local_results"))
        run_local_all(args.seed, args.smoke, Path(args.data_dir), out_dir)
        if args.smoke:
            print("[smoke] local smoke results written to", out_dir, "(reports not overwritten)")
        else:
            RESULTS_DIR.mkdir(parents=True, exist_ok=True)
            for sport in SPORTS:
                src = out_dir / f"sport_{sport}.json"
                (RESULTS_DIR / src.name).write_text(src.read_text())
            finalize_reports(args.seed)
        return
    print("Nothing to do; pass --compute agent37|local or --from-results", file=sys.stderr)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        traceback.print_exc()
        sys.exit(1)
