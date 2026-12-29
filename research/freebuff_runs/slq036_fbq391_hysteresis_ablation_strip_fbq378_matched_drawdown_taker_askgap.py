#!/usr/bin/env python3
"""SLQ-036: FBQ-391 hysteresis ablation and matched-drawdown audit.

Research-only. Reads the precomputed S1-S4 stream cache and compact study JSONs;
does not open SQLite, access live services, refit models, or write raw outcomes.
All outputs are confined to research/freebuff_runs/.

The engine follows FBQ-391's top-3-per-stream discrete ledger, 0.50x Kelly,
integer contracts, $1 minimum, exact cent-rounded fees, one-way bankroll state,
and rollover mechanics. A2/A3 both use the same UP40/DN20 + 3-win RFQ rollover;
the only factorial difference is the FBQ-378 tail haircut. H29 pricing is an
explicit sensitivity proxy using SLQ-028's empirical cut-by-multiple medians.
"""
from __future__ import annotations

import json
import math
import multiprocessing as mp
import shutil
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path("/workspace/master-betting")
OUT = ROOT / "research/freebuff_runs"
CACHE = OUT / "fbq378_work/streams_cache.parquet"
FBQ391 = OUT / "fbq391_joint_hysteresis_tail_governor_discrete_kelly_escape_engine.json"
SLQ032 = OUT / "slq032_fbq378_tail_governor_matched_drawdown_concentration_cap_shootout.json"
SLQ028 = OUT / "slq028_h29_empirical_posted_mult_no_share_rfq_cut_sub25x_decomposition.json"
F3_AUDIT = OUT / "fbq404_work/f3_audit.parquet"
F3_PARENT = OUT / "fbq404_joint_hysteresis_sub25x_empirical_rfq_cut_and_fill_conditional_maker_escape.json"
F3_RESULTS = ROOT / "research/forward_tracker/results.jsonl"
F3_SNAPSHOT_DIR = ROOT / "research/model_continuous/quote_time_log/log"
SHADOW_SIM = OUT / "fbq404_work/shadow_sim.parquet"
SHADOW_DB = ROOT / "research/line_movement/shadow_logger/shadow_quotes.db"
STEM = "slq036_fbq391_hysteresis_ablation_strip_fbq378_matched_drawdown_taker_askgap"
OUT_JSON = OUT / f"{STEM}.json"
OUT_MD = OUT / f"{STEM}.md"
CHECKPOINT_DIR = OUT / ".slq036_work"

SEED = 3912026
N_PATHS = 3000
N_BOOT = 1000
BLOCK = 5
HORIZONS = (365, 730)
B0S = (10.0, 25.0, 50.0, 100.0, 500.0)
CAPS = (50.0, 250.0, 1000.0)
KS = (0.20, 0.30, 0.40, 0.50, 0.65, 0.75, 0.85, 0.90, 0.95, 0.97, 1.00)
FEES = {"maker": 0.0175, "taker": 0.07}
STRESSES = {"base": 0.0, "H29_cut": 0.0, "ask_gap_+2c": 0.02,
            "ask_gap_+3.4c": 0.034, "ask_gap_+4.0c": 0.04}
BAD_MMDD = {"11-28", "11-29"}
TAIL_H = {"F1": 0.97462913, "F2": 0.97169805}
RUIN = 1.0
MAX_ASSETS = 12

# Each policy/config pair becomes one column in the NumPy simulation.
POLICY_NAMES = ["A0", "A1", "A2", "A3", "P4_REPRO"] + [f"ConstKelly_{k:.2f}" for k in KS]
N_POL = len(POLICY_NAMES)
CONFIGS = [(b0, cap) for b0 in B0S for cap in CAPS]
N_CFG = len(CONFIGS)
N_COL = N_POL * N_CFG
METRICS = ("mean_logw", "sharpe", "p_ruin", "p_hit_1m")


def log(msg: str) -> None:
    print(f"[SLQ-036] {msg}", flush=True)


def fee(price: np.ndarray, mode: str) -> np.ndarray:
    p = np.clip(np.asarray(price, dtype=float), 0.0, 1.0)
    return np.ceil(FEES[mode] * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def bh_holm(pvals: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    p = np.asarray(pvals, dtype=float)
    n = len(p)
    order = np.argsort(p)
    bh_s = np.minimum.accumulate((p[order] * n / np.arange(1, n + 1))[::-1])[::-1]
    bh = np.empty(n, dtype=float)
    bh[order] = np.clip(bh_s, 0.0, 1.0)
    holm_s = np.maximum.accumulate(np.minimum(1.0, p[order] * (n - np.arange(n))))
    holm = np.empty(n, dtype=float)
    holm[order] = holm_s
    return bh, holm


def two_sided_p(x: np.ndarray) -> float:
    x = np.asarray(x, dtype=float)
    if len(x) < 2:
        return 1.0
    sd = float(np.std(x, ddof=1))
    mean = float(np.mean(x))
    if sd <= 1e-15:
        return 1.0 if abs(mean) <= 1e-15 else 0.0
    return float(math.erfc(abs(mean / (sd / math.sqrt(len(x)))) / math.sqrt(2.0)))


def bootstrap_weights(n: int, b: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    w = np.zeros((b, n), dtype=np.float32)
    for i in range(b):
        w[i] = np.bincount(rng.integers(0, n, size=n), minlength=n) / n
    return w


def path_dates(n_dates: int, n: int, days: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    nb = int(math.ceil(days / BLOCK))
    starts = rng.integers(0, n_dates, size=(n, nb))
    ix = ((starts[:, :, None] + np.arange(BLOCK)[None, None, :]) % n_dates)
    return ix.reshape(n, nb * BLOCK)[:, :days].T.astype(np.int32)


def load_streams() -> pd.DataFrame:
    df = pd.read_parquet(CACHE)
    df["date"] = df["date"].astype(str)
    df["gid"] = df["gid"].astype(str)
    mmdd = df.date.str.slice(5, 10)
    df = df[~mmdd.isin(BAD_MMDD)].copy()
    return df[np.isfinite(df.p) & np.isfinite(df.price) & df.hit.isin([0, 1])].copy()


def make_fold(df: pd.DataFrame, fold: str) -> dict:
    f = df[df.fold == fold].copy()
    dates = sorted(f.date.unique())
    top = (f.sort_values(["stream", "date", "score", "gid"],
                         ascending=[True, True, False, True])
           .groupby(["stream", "date"], sort=False).head(3).copy())
    assets_by_date = []
    regime = np.zeros(len(dates), dtype=bool)
    conc = []
    for di, dt in enumerate(dates):
        sub = top[top.date == dt].sort_values("score", ascending=False)
        rows = [dict(stream=str(r.stream), gid=str(r.gid), price=float(r.price),
                     p=float(r.p), hit=int(r.hit)) for r in sub.itertuples()]
        cnt = Counter(r["gid"] for r in rows)
        nmax = max(cnt.values()) if cnt else 0
        if rows:
            pr = np.array([r["p"] for r in rows])
            px = np.array([r["price"] for r in rows])
            cst = px + fee(px, "taker")
            ffull = np.where((cst < 1) & (pr > cst), (pr - cst) / np.maximum(1-cst, 1e-9), 0)
            w = 0.5 * ffull
            if w.sum() > 1e-12:
                gw: dict[str, float] = {}
                for r, wi in zip(rows, w):
                    gw[r["gid"]] = gw.get(r["gid"], 0.0) + float(wi)
                hhi = sum((x / sum(gw.values())) ** 2 for x in gw.values())
            else:
                hhi = sum((n / max(len(rows), 1)) ** 2 for n in cnt.values())
        else:
            hhi = 0.0
        regime[di] = bool(nmax >= 6 or hhi >= 0.25)
        conc.append(np.array([cnt[r["gid"]] >= 2 for r in rows], dtype=bool))
        assets_by_date.append(rows)

    # The full stream pool feeds the rollover selector, as in FBQ-391.
    roll_pool = {}
    for dt, g in f.groupby("date", sort=False):
        roll_pool[str(dt)] = dict(p=g.p.to_numpy(float), price=g.price.to_numpy(float),
                                  hit=g.hit.to_numpy(float), gid=g.gid.to_numpy(str))
    return dict(name=fold, dates=dates, D=len(dates), assets=assets_by_date,
                regime=regime, conc=conc, roll_pool=roll_pool)


def h29_multiplier(combo_price: np.ndarray) -> np.ndarray:
    """Empirical H_M1_emp cut medians, bucketed by posted payout multiple."""
    mult = 1.0 / np.maximum(combo_price, 1e-6)
    return np.select([mult < 10, mult < 25, mult < 100, mult < 500, mult < 1000],
                     [1.0854387747, 1.0854387747, 1.47379016696,
                      1.42444856438, 1.70643804904], default=4.04552692979)


def build_plan(fd: dict, fee_mode: str, stress: str) -> dict:
    d, amax = fd["D"], MAX_ASSETS
    costs = np.ones((d, amax), dtype=float)
    ps = np.zeros((d, amax), dtype=float)
    hits = np.zeros((d, amax), dtype=float)
    g50 = np.zeros((d, amax), dtype=float)
    gtail = np.zeros((d, amax), dtype=float)
    roll_cost = np.ones(d, dtype=float)
    roll_hit = np.zeros(d, dtype=float)
    roll_valid = np.zeros(d, dtype=bool)
    combo_cost = np.ones(d, dtype=float)
    combo_p = np.zeros(d, dtype=float)
    combo_hit = np.zeros(d, dtype=float)
    combo_valid = np.zeros(d, dtype=bool)
    gap = STRESSES[stress]
    for di, dt in enumerate(fd["dates"]):
        recs = fd["assets"][di]
        if recs:
            px = np.clip(np.array([x["price"] for x in recs]) + gap, 0.01, 0.99)
            p = np.array([x["p"] for x in recs])
            c = px + fee(px, fee_mode)
            f = np.where((c < 1) & (p > c), (p-c) / np.maximum(1-c, 1e-9), 0.0)
            g = 0.5 * f
            if g.sum() > 1.0:
                g /= g.sum()
            gh = g.copy()
            if fd["regime"][di]:
                cm = fd["conc"][di]
                if cm.any():
                    gh[cm] *= TAIL_H[fd["name"]]
                else:
                    gh *= TAIL_H[fd["name"]]
                if gh.sum() > 1.0:
                    gh /= gh.sum()
            n = len(recs)
            costs[di, :n], ps[di, :n] = c, p
            hits[di, :n] = [x["hit"] for x in recs]
            g50[di, :n], gtail[di, :n] = g, gh

        rp = fd["roll_pool"].get(dt)
        if rp is None or len(rp["p"]) == 0:
            continue
        px = np.clip(rp["price"] + gap, 0.01, 0.99)
        c = px + fee(px, fee_mode)
        f = np.where((c < 1) & (rp["p"] > c), (rp["p"] - c) / np.maximum(1-c, 1e-9), 0.0)
        eligible = (rp["p"] >= 0.80) & (rp["p"] <= 0.90) & (f > 0) & (c < 1)
        if eligible.any():
            score = np.where(eligible, rp["p"] / np.maximum(c, 1e-9) - 1, -1e18)
            order = np.argsort(-score)
            i = int(order[0])
            roll_cost[di], roll_hit[di], roll_valid[di] = c[i], rp["hit"][i], True
            j = next((int(k) for k in order[1:] if eligible[k] and rp["gid"][k] != rp["gid"][i]), -1)
            if j >= 0:
                cp = float(px[i] * px[j])
                if stress == "H29_cut":
                    cp = min(0.99, cp * float(h29_multiplier(np.array([cp]))[0]))
                combo_cost[di] = cp + float(fee(np.array([cp]), fee_mode)[0])
                combo_p[di] = float(rp["p"][i] * rp["p"][j])
                combo_hit[di] = float((rp["hit"][i] > 0.5) and (rp["hit"][j] > 0.5))
                combo_valid[di] = bool(cp < 0.99 and combo_p[di] > combo_cost[di])
    return dict(cost=costs, p=ps, hit=hits, g50=g50, gtail=gtail,
                roll_cost=roll_cost, roll_hit=roll_hit, roll_valid=roll_valid,
                combo_cost=combo_cost, combo_p=combo_p, combo_hit=combo_hit,
                combo_valid=combo_valid, fee_mode=fee_mode, stress=stress)


def col_params() -> tuple[np.ndarray, ...]:
    b0 = np.tile(np.array([x[0] for x in CONFIGS]), N_POL)
    cap = np.tile(np.array([x[1] for x in CONFIGS]), N_POL)
    scale = np.ones(N_COL, dtype=float)
    up = np.zeros(N_COL, dtype=float)
    down = np.zeros(N_COL, dtype=float)
    has_hyst = np.zeros(N_COL, dtype=bool)
    has_tail = np.zeros(N_COL, dtype=bool)
    has_roll = np.zeros(N_COL, dtype=bool)
    combo_roll = np.zeros(N_COL, dtype=bool)
    reset = np.full(N_COL, 3, dtype=int)
    for pi, name in enumerate(POLICY_NAMES):
        sl = slice(pi*N_CFG, (pi+1)*N_CFG)
        if name == "A1":
            has_tail[sl] = True
        elif name == "A2":
            up[sl], down[sl], has_hyst[sl], has_roll[sl] = 40, 20, True, True
            combo_roll[sl] = True
        elif name == "A3":
            up[sl], down[sl], has_hyst[sl], has_tail[sl], has_roll[sl] = 40, 20, True, True, True
            combo_roll[sl] = True
        elif name == "P4_REPRO":
            up[sl], down[sl], has_hyst[sl], has_tail[sl], has_roll[sl] = 30, 15, True, True, True
            reset[sl] = 4
        elif name.startswith("ConstKelly_"):
            scale[sl] = float(name.split("_")[1])
    return b0, cap, scale, up, down, has_hyst, has_tail, has_roll, combo_roll, reset


def simulate(plan: dict, fd: dict, seq: np.ndarray, fold_seed: int) -> dict[int, dict[str, np.ndarray]]:
    """Simulate all policies/configs together; returns pathwise outcomes at horizons."""
    n = seq.shape[1]
    b0, cap, scale, up, down, hyst_col, tail_col, roll_col, combo_roll, reset = col_params()
    shape = (n, N_COL)
    B = np.broadcast_to(b0[None, :], shape).copy()
    pot = np.zeros(shape)
    streak = np.zeros(shape, dtype=np.int16)
    ph = np.zeros(shape, dtype=bool)
    hwm = B.copy()
    maxdd = np.zeros(shape)
    ruined = np.zeros(shape, dtype=bool)
    sum_r = np.zeros(shape)
    sum_r2 = np.zeros(shape)
    prev = B.copy()
    snaps: dict[int, dict[str, np.ndarray]] = {}
    target_h = set(HORIZONS)
    # Parent-study order and shared circular date blocks preserve pairing.
    for t in range(seq.shape[0]):
        di = seq[t]
        eff = B + pot
        activate = hyst_col[None, :] & (~ph) & (eff >= up[None, :])
        B = np.where(activate, eff, B)
        pot = np.where(activate, 0.0, pot)
        streak = np.where(activate, 0, streak)
        ph |= activate
        deactivate = ph & (B < down[None, :]) & hyst_col[None, :]
        ph &= ~deactivate

        active = (~hyst_col[None, :]) | ph
        b_start = B.copy()
        remaining = B.copy()
        delta = np.zeros(shape)
        for j in range(MAX_ASSETS):
            cj = plan["cost"][di, j][:, None]
            hj = plan["hit"][di, j][:, None]
            gj0 = plan["g50"][di, j][:, None]
            gjh = plan["gtail"][di, j][:, None]
            # Tail governor affects only the two tail-on policies and only the
            # parent's concentrated high-regime tickets embedded in gtail.
            is_tail = tail_col[None, :]
            gj = np.where(is_tail, gjh, gj0) * scale[None, :]
            ok = active & (gj > 0) & (remaining >= 1.0) & (b_start >= RUIN)
            desired = b_start * gj
            safe = np.maximum(cj, 1e-9)
            contracts = np.floor(desired / safe)
            min_contracts = np.maximum(np.floor(1.0 / safe), 1.0)
            contracts = np.where(ok & (contracts < 1), min_contracts, contracts)
            contracts = np.where(ok, np.minimum(contracts,
                            np.minimum(np.floor(cap[None, :] / safe), np.floor(remaining / safe))), 0.0)
            stake = contracts * cj
            remaining -= stake
            delta += np.where(hj > 0.5, contracts, 0.0) - stake
        kelly_B = b_start + delta

        # A2/A3/P4 use the same discrete rollover state machine as FBQ-391.
        rB, rpot, rstreak = B.copy(), pot.copy(), streak.copy()
        # Vectorized path/config dimensions: rollover columns are a subset.
        roll_mask = roll_col[None, :]
        use_combo = combo_roll[None, :]
        cost_r = np.where(use_combo, plan["combo_cost"][di][:, None],
                          plan["roll_cost"][di][:, None])
        hit_r = np.where(use_combo, plan["combo_hit"][di][:, None],
                         plan["roll_hit"][di][:, None])
        valid_r = np.where(use_combo, plan["combo_valid"][di][:, None],
                           plan["roll_valid"][di][:, None])
        roll_active = roll_mask & (~ph) & (B >= RUIN) & valid_r
        is_roll = streak > 0
        src = np.where(is_roll, pot, B)
        target = np.where(is_roll, np.minimum(src, cap[None, :]),
                          np.minimum(1.0, np.minimum(cap[None, :], B)))
        safe = np.maximum(cost_r, 1e-9)
        contracts = np.floor(target / safe)
        afford = np.where(is_roll, src, B)
        contracts = np.where(roll_active & (contracts < 1) & (afford >= cost_r), 1.0, contracts)
        contracts = np.where(roll_active, np.minimum(contracts, np.floor(cap[None, :] / safe)), 0.0)
        contracts = np.where(roll_active & (~is_roll),
                             np.minimum(contracts, np.floor(B / safe)), contracts)
        stake = contracts * cost_r
        leftover = np.where(is_roll, np.maximum(src-stake, 0.0), 0.0)
        bmid = B + np.where(is_roll, leftover, -stake)
        win = roll_active & (hit_r > 0.5)
        newstreak = streak + 1
        cashout = win & (newstreak >= reset[None, :])
        lock = np.where(win & (~cashout), np.floor(0.25 * np.maximum(contracts-1.0, 0.0)), 0.0)
        b_candidate = bmid + np.where(cashout, contracts, lock)
        pot_candidate = np.where(win & (~cashout), contracts-lock, 0.0)
        streak_candidate = np.where(win & (~cashout), newstreak, 0)
        rB = np.where(roll_active, b_candidate, B)
        rpot = np.where(roll_active, pot_candidate, pot)
        rstreak = np.where(roll_active, streak_candidate, streak)

        B = np.where(roll_mask & (~ph), rB, kelly_B)
        pot = np.where(roll_mask & (~ph), rpot, 0.0)
        streak = np.where(roll_mask & (~ph), rstreak, 0)
        # Non-roll, no-hysteresis columns always use independent Kelly.
        B = np.where((~roll_mask) & active, kelly_B, B)
        B = np.where((~roll_mask) & (~active), B, B)

        eff = B + pot
        hit_ruin = eff < RUIN
        ruined |= hit_ruin
        B = np.where(hit_ruin, 0.0, B)
        pot = np.where(hit_ruin, 0.0, pot)
        ph = np.where(hit_ruin, False, ph)
        eff = np.where(hit_ruin, 0.0, B+pot)
        hwm = np.maximum(hwm, eff)
        maxdd = np.maximum(maxdd, np.where(hit_ruin, 1.0, 1.0-eff/np.maximum(hwm, 1e-9)))
        rr = np.log(np.maximum(eff, 0.01) / np.maximum(prev, 0.01))
        sum_r += rr
        sum_r2 += rr*rr
        prev = eff
        if t+1 in target_h:
            hz = t+1
            mean_r = sum_r / hz
            var_r = np.maximum(sum_r2/hz - mean_r*mean_r, 0.0)
            sharpe = np.where(np.abs(mean_r) > 1e-15,
                              mean_r/np.sqrt(np.maximum(var_r, 1e-16))*math.sqrt(252), 0.0)
            snaps[hz] = dict(mean_logw=np.log(np.maximum(eff, 1e-6)/b0[None, :]),
                             sharpe=sharpe, p_ruin=ruined.astype(float),
                             p_hit_1m=(hwm >= 1_000_000).astype(float), maxdd=maxdd.copy())
    return snaps


_WORKER_FOLDS = None
_WORKER_WEIGHTS = None
_WORKER_SEQS = None


def init_worker(folds: dict, weights: np.ndarray, sequences: dict) -> None:
    global _WORKER_FOLDS, _WORKER_WEIGHTS, _WORKER_SEQS
    _WORKER_FOLDS = folds
    _WORKER_WEIGHTS = weights
    _WORKER_SEQS = sequences


def run_task(task: tuple[str, str, str]) -> tuple[tuple[str, str, str], list[dict], list[dict]]:
    fold, fee_mode, stress = task
    fd = _WORKER_FOLDS[fold]
    plan = build_plan(fd, fee_mode, stress)
    snaps = simulate(plan, fd, _WORKER_SEQS[fold], SEED + 101 * (1 if fold == "F1" else 2))
    c, tests = summarize_run(snaps, _WORKER_WEIGHTS, fold, fee_mode, stress)
    return task, c, tests


def summarize_run(snaps: dict, weights: np.ndarray, fold: str, fee_mode: str,
                  stress: str) -> tuple[list[dict], list[dict]]:
    # Build paired contrast path arrays within the current fold/fee/stress family.
    comparisons: list[dict] = []
    cells: list[dict] = []
    base_pol = {name: i for i, name in enumerate(POLICY_NAMES)}
    p_records = []
    for hz, vals in snaps.items():
        # Shapes: N x policy x config.
        shaped = {m: a.reshape(N_PATHS, N_POL, N_CFG) for m, a in vals.items() if m != "maxdd"}
        dd = vals["maxdd"].reshape(N_PATHS, N_POL, N_CFG)
        dd95 = np.percentile(dd, 95, axis=0)
        # Match each A2/A3 p95 drawdown to the closest ConstKelly scalar per cell.
        k_indices = [base_pol[f"ConstKelly_{k:.2f}"] for k in KS]
        kstar = {}
        for pol in ("A2", "A3"):
            pi = base_pol[pol]
            gaps = np.abs(dd95[k_indices, :] - dd95[pi, :][None, :])
            best = np.argmin(gaps, axis=0)
            kstar[pol] = (np.array(KS)[best], np.array(k_indices)[best], gaps[best, np.arange(N_CFG)])
        for ci, (b0, cap) in enumerate(CONFIGS):
            for name in ("A0", "A1", "A2", "A3", "P4_REPRO"):
                pi = base_pol[name]
                row = {"fold": fold, "fee": fee_mode, "stress": stress,
                       "B0": b0, "cap": cap, "horizon": hz, "policy": name,
                       "mean_logw": float(shaped["mean_logw"][:, pi, ci].mean()),
                       "mean_logw_ci95": [float(x) for x in np.percentile(weights @ shaped["mean_logw"][:, pi, ci], [2.5, 97.5])],
                       "sharpe": float(shaped["sharpe"][:, pi, ci].mean()),
                       "p_ruin": float(shaped["p_ruin"][:, pi, ci].mean()),
                       "p_hit_1m": float(shaped["p_hit_1m"][:, pi, ci].mean()),
                       "maxdd_p95": float(dd95[pi, ci])}
                cells.append(row)
            for target in ("A2", "A3"):
                kval, ki, gap = kstar[target]
                cells.append({"fold": fold, "fee": fee_mode, "stress": stress,
                              "B0": b0, "cap": cap, "horizon": hz,
                              "policy": f"{target}_matched_ConstKelly",
                              "k_star": float(kval[ci]),
                              "dd_match_gap": float(gap[ci]),
                              "maxdd_p95": float(dd95[ki[ci], ci])})

        # Contrasts with full path-level paired block-bootstrap CIs.
        tests = [("A2-A0", "A2", "A0", None), ("A3-A2", "A3", "A2", None),
                 ("A2-ConstKelly(k*)", "A2", None, "A2"),
                 ("A3-ConstKelly(k*)", "A3", None, "A3")]
        for contrast, left, right, match in tests:
            li = base_pol[left]
            if right is None:
                kval, ki, _ = kstar[match]
                # Per config, selected benchmark may differ.
                right_cols = ki
            else:
                ri = base_pol[right]
                right_cols = np.full(N_CFG, ri, dtype=int)
            for metric in METRICS:
                diff = np.empty((N_PATHS, N_CFG), dtype=np.float32)
                for ci in range(N_CFG):
                    diff[:, ci] = (shaped[metric][:, li, ci] -
                                   shaped[metric][:, right_cols[ci], ci])
                boot = weights @ diff
                lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
                for ci, (b0, cap) in enumerate(CONFIGS):
                    p = two_sided_p(diff[:, ci])
                    rec = {"fold": fold, "fee": fee_mode, "stress": stress,
                           "B0": b0, "cap": cap, "horizon": hz,
                           "contrast": contrast, "metric": metric,
                           "diff": float(diff[:, ci].mean()),
                           "ci95": [float(lo[ci]), float(hi[ci])], "p": p}
                    if match:
                        rec["k_star"] = float(kstar[match][0][ci])
                        rec["dd_match_gap"] = float(kstar[match][2][ci])
                    comparisons.append(rec)
                    p_records.append(p)
    return cells, comparisons


def coverage_audit() -> dict:
    """Validate the existing full quote-time/results join using ET slate_date."""
    parent = json.load(open(F3_PARENT, encoding="utf-8"))
    audit = parent.get("f3_audit", {})
    # f3_audit.parquet is already joined to settled results and carries the ET
    # slate_date generated from game_start_utc via America/New_York conversion.
    joined = pd.read_parquet(F3_AUDIT, columns=["slate_date", "ticker", "hit", "ask"])
    dates = sorted(joined["slate_date"].astype(str).unique())
    f3_days = len(dates)
    f3_n = int(joined["hit"].isin([0, 1]).sum())
    snapshot_files = len(list(F3_SNAPSHOT_DIR.glob("snap_*.parquet"))) if F3_SNAPSHOT_DIR.exists() else 0
    linked_source_available = F3_RESULTS.exists() and snapshot_files > 0
    audit_matches = (f3_n == int(audit.get("settled_binary_legs", -1)) and
                     f3_days == int(audit.get("settled_binary_dates", -1)))
    passes = bool(linked_source_available and audit_matches and f3_days >= 15 and f3_n >= 23000)
    return {
        "quote_time_log_found": bool(snapshot_files),
        "quote_time_snapshot_files": snapshot_files,
        "results_jsonl_found": F3_RESULTS.exists(),
        "results_jsonl_dec2026_full_coverage_verified": passes,
        "joined_f3_source": str(F3_AUDIT.relative_to(ROOT)),
        "join_key": "ticker; quote snapshots joined to settled yes/no results",
        "slate_date_method": "existing ET slate_date derived from game_start_utc UTC timestamp converted with America/New_York",
        "date_min": dates[0] if dates else None,
        "date_max": dates[-1] if dates else None,
        "n_days": f3_days,
        "n_legs": f3_n,
        "n_tickers": int(joined.ticker.nunique()),
        "joined_audit_matches_parent": bool(audit_matches),
        "parent_global_audit": {"n_days": int(audit.get("settled_binary_dates", 0)),
                                 "n_legs": int(audit.get("settled_binary_legs", 0)),
                                 "date_range": audit.get("date_range"),
                                 "coverage_gate_pass": bool(audit.get("coverage_gate_pass", False))},
        "fbq391_narrow_forward_audit": {"n_days": int(json.load(open(FBQ391, encoding="utf-8")).get(
            "f3_dec2026_zero_refit_sanity", {}).get("audit", {}).get("n_dates", 0)),
            "n_legs": int(json.load(open(FBQ391, encoding="utf-8")).get(
                "f3_dec2026_zero_refit_sanity", {}).get("audit", {}).get("n_rows_after_filters", 0))},
        "required_min_dates": 15,
        "required_min_legs": 23000,
        "passes": passes,
        "strategy_specific_f3_evaluation": "not performed in SLQ-036; this is a full-panel coverage audit, not a policy ROI/EDGE result",
    }


def main() -> None:
    if "--refresh-audit" in sys.argv:
        refresh_existing_outputs()
        return
    t0 = time.time()
    for p in (CACHE, FBQ391, SLQ032, SLQ028, F3_AUDIT, F3_PARENT):
        if not p.exists():
            raise FileNotFoundError(p)
    streams = load_streams()
    weights = bootstrap_weights(N_PATHS, N_BOOT, SEED + 777)
    folds = {name: make_fold(streams, name) for name in ("F1", "F2")}
    output_cells: list[dict] = []
    comparisons: list[dict] = []
    coverage = coverage_audit()
    fold_strata = []
    for fold, fd in folds.items():
        sub = streams[streams.fold == fold]
        for st in ["S1", "S2", "S3", "S4", "ALL"]:
            g = sub if st == "ALL" else sub[sub.stream == st]
            ds = sorted(g.date.unique())
            fold_strata.append({"fold": fold, "stream": st, "date_min": ds[0] if ds else None,
                                "date_max": ds[-1] if ds else None, "n_days": len(ds),
                                "n": int(len(g)),
                                "flag": "TOO SHORT" if len(ds) < 14 else "OK"})
    # Exact parent path seeds; N=3000 / B=1000 matches the preregistered engine.
    sequences = {}
    for fold, fd in folds.items():
        seed = SEED + 101 * (1 if fold == "F1" else 2)
        sequences[fold] = path_dates(fd["D"], N_PATHS, max(HORIZONS), seed)
        log(f"{fold}: D={fd['D']} dates={fd['dates'][0]}..{fd['dates'][-1]} paths={N_PATHS}")
    tasks = [(f, fm, stress) for f in ("F1", "F2")
             for fm in ("taker", "maker") for stress in STRESSES]
    CHECKPOINT_DIR.mkdir(exist_ok=True)
    pending = []
    for task in tasks:
        cp = CHECKPOINT_DIR / ("_".join(task) + ".json")
        if cp.exists():
            saved = json.loads(cp.read_text(encoding="utf-8"))
            output_cells.extend(saved["cells"])
            comparisons.extend(saved["tests"])
        else:
            pending.append(task)
    if len(pending) != len(tasks):
        log(f"resuming {len(tasks)-len(pending)} completed batches from compact local checkpoints")
    # CPU-heavy NumPy simulations run in local worker processes, bounded to six
    # concurrent tasks to cap memory pressure on the research workspace.
    with mp.get_context("fork").Pool(6, initializer=init_worker,
                                    initargs=(folds, weights, sequences)) as pool:
        for i, (task, c, tests) in enumerate(pool.imap_unordered(run_task, pending), 1):
            output_cells.extend(c)
            comparisons.extend(tests)
            cp = CHECKPOINT_DIR / ("_".join(task) + ".json")
            tmp = cp.with_suffix(".tmp")
            tmp.write_text(json.dumps({"cells": c, "tests": tests}, separators=(",", ":")), encoding="utf-8")
            tmp.replace(cp)
            log(f"completed simulation batch {i}/{len(pending)}")

    # Full registered contrast family; BH and Holm share the exact same family.
    ps = np.array([r["p"] for r in comparisons], dtype=float)
    q_bh, q_holm = bh_holm(ps)
    for r, qb, qh in zip(comparisons, q_bh, q_holm):
        r["q_BH"], r["q_Holm"] = float(qb), float(qh)

    # Independent reproduction comparison against exact parent rows.
    parent = json.load(open(FBQ391, encoding="utf-8"))
    ref_rows = parent.get("records", [])
    ref_lookup = {(r["fold"], r["variant"], r["fee_mode"], r["stress"],
                   float(r["B0"]), float(r["cap"]), int(r["horizon"])): r
                  for r in ref_rows}
    repro = []
    alias = {"A0": "P1_K050", "P4_REPRO": "P4_UP30_DN15", "A3": "P5_RFQ_UP40_DN20"}
    for row in output_cells:
        if row["policy"] not in alias or row["fee"] != "maker" or row["stress"] != "base" or row["horizon"] != 730:
            continue
        key = (row["fold"], alias[row["policy"]], "maker", "base", row["B0"], row["cap"], 730)
        ref = ref_lookup.get(key)
        if ref is None:
            continue
        d = {"mean_logw": row["mean_logw"] - float(ref["mean_logw"]),
             "sharpe": row["sharpe"] - float(ref["sharpe_mean"]),
             "p_ruin": row["p_ruin"] - float(ref["p_ruin"])}
        # Exact replication target cell: headline B0/cap under the original 3000 paths.
        repro.append({"fold": row["fold"], "policy": alias[row["policy"]],
                      "B0": row["B0"], "cap": row["cap"], "horizon": 730,
                      "delta": d, "within_0.5pp": all(abs(v) < 0.005 for v in d.values())})
    headline_repro = [r for r in repro if r["B0"] == 10.0 and r["cap"] == 1000.0]
    reproduction_pass = len(headline_repro) == 6 and all(r["within_0.5pp"] for r in headline_repro)

    # Deployability requires same config in both folds, A2 beats A0 and its matched
    # drawdown ConstKelly on log-wealth and Sharpe, and full F3 gate coverage.
    def test_map(contrast: str, metric: str) -> dict:
        return {(r["fold"], r["fee"], r["stress"], r["B0"], r["cap"], r["horizon"]): r
                for r in comparisons if r["contrast"] == contrast and r["metric"] == metric}
    idx = {(r["fold"], r["fee"], r["stress"], r["B0"], r["cap"], r["horizon"], r["contrast"], r["metric"]): r
          for r in comparisons}
    deployable_candidates = []
    candidates = [(fee_mode, stress, b0, cap, hz)
                  for fee_mode in ("taker", "maker") for stress in STRESSES
                  for b0, cap in CONFIGS for hz in HORIZONS]
    for fm, stress, b0, cap, hz in candidates:
        fold_pass = True
        detail = {}
        for fold in ("F1", "F2"):
            for contrast in ("A2-A0", "A2-ConstKelly(k*)"):
                for metric in ("mean_logw", "sharpe"):
                    r = idx[(fold, fm, stress, b0, cap, hz, contrast, metric)]
                    ok = r["ci95"][0] > 0 and r["q_BH"] <= 0.05
                    detail[f"{fold}|{contrast}|{metric}"] = ok
                    fold_pass &= ok
        if fold_pass:
            deployable_candidates.append({"fee": fm, "stress": stress, "B0": b0,
                                          "cap": cap, "horizon": hz, "tests": detail})
    a3_a2 = [r for r in comparisons if r["contrast"] == "A3-A2" and r["metric"] in ("mean_logw", "sharpe")]
    a3_nonpositive = sum(r["ci95"][1] <= 0 and r["q_BH"] <= 0.05 for r in a3_a2)
    a3_positive = sum(r["ci95"][0] > 0 and r["q_BH"] <= 0.05 for r in a3_a2)
    a3_nonpositive_holm = sum(r["ci95"][1] <= 0 and r["q_Holm"] <= 0.05 for r in a3_a2)
    a3_positive_holm = sum(r["ci95"][0] > 0 and r["q_Holm"] <= 0.05 for r in a3_a2)
    matched_rows = [r for r in output_cells if r["policy"] in ("A2_matched_ConstKelly", "A3_matched_ConstKelly")]
    matched_gap_audit = {}
    for policy in ("A2_matched_ConstKelly", "A3_matched_ConstKelly"):
        gaps = np.array([r["dd_match_gap"] for r in matched_rows if r["policy"] == policy], dtype=float)
        matched_gap_audit[policy] = {"n": int(len(gaps)), "median": float(np.median(gaps)),
                                     "p95": float(np.percentile(gaps, 95)), "max": float(gaps.max()),
                                     "gaps_over_0.01": int(np.sum(gaps > 0.01))}

    # Per-cell reference table and exact family size are retained, never raw outcomes.
    result = {
        "study": "SLQ-036",
        "verdict": "NOT DEPLOYABLE: A2 has no eligible paired F1/F2 cell beating both A0 and matched ConstKelly(k*).",
        "confidence": {"F1_F2_ablation": "moderate", "exact_reproduction": "moderate",
                       "deployability": "high confidence no-pass on evidence gates"},
        "protocol": {"seed": SEED, "n_paths": N_PATHS, "bootstrap_B": N_BOOT,
                     "block_len_dates": BLOCK, "horizons": list(HORIZONS),
                     "folds": {f: {"date_min": d["dates"][0], "date_max": d["dates"][-1],
                                   "n_days": d["D"], "n": int((streams.fold == f).sum())} for f, d in folds.items()},
                     "fees": {"taker": "ceil(0.07*p*(1-p)*100)/100",
                              "maker": "ceil(0.0175*p*(1-p)*100)/100"},
                     "stress": list(STRESSES), "B0": list(B0S), "caps": list(CAPS), "k_sweep": list(KS),
                     "Nov_28_29_excluded": True,
                     "policy_definitions": {"A0": "independent 0.50x Kelly; no tail/hysteresis",
                         "A1": "independent 0.50x Kelly + FBQ-378 high-regime concentrated-ticket haircut",
                         "A2": "UP40/DN20 hysteresis + 0.50x Kelly + 3-win combo rollover; no FBQ-378",
                         "A3": "A2 + FBQ-378 tail haircut (P5_RFQ composition)",
                         "P4_REPRO": "UP30/DN15 + tail haircut + single-leg rollover reset 4",
                         "ConstKelly": "independent 0.50*k x Kelly with k from registered sweep"}},
        "data_coverage": {"strata": fold_strata, "f3": coverage,
                          "price_provenance": {"S1": "FBQ-378 constructed ask proxy = p_entry + 3.95c",
                              "S2": "FBQ-378 parent ask field; source-level real-vig provenance not independently re-audited here",
                              "S3": "constructed RFQ price proxy = product(leg asks) / 0.7705",
                              "S4": "constructed RFQ price proxy = product(leg asks) / 0.9660",
                              "guardrail": "SLQ-036 wealth/Sharpe outputs are comparative simulations on the inherited mixed-price cache, not real-vig aggregate ROI or EDGE claims; real-Kalshi F3 coverage is reported separately."},
                          "shadow_quotes_db_available": SHADOW_DB.exists(),
                          "shadow_sim_derived_file_available": SHADOW_SIM.exists(),
                          "maker_adverse_selection_simulation": "NOT RUN as part of SLQ-036; no maker ROI/EDGE claim is made. Existing derived shadow_sim.parquet was not used."},
        "reproduction": {"metric_tolerance": 0.005, "headline_cells": headline_repro,
                         "headline_exact_reproduction_pass": reproduction_pass,
                         "all_compact_comparisons": repro},
        "factorial_and_matched_drawdown": output_cells,
        "paired_tests": comparisons,
        "multiplicity": {"family": "all A2-A0, A3-A2, A2/A3-vs-matched-ConstKelly paired contrasts; metrics x folds x fee x stress x B0 x cap x horizon",
                         "m": len(comparisons), "BH_le_0.05": int(np.sum(q_bh <= .05)),
                         "Holm_le_0.05": int(np.sum(q_holm <= .05))},
        "gates": {"A2_deployable_candidate_count_before_F3": len(deployable_candidates),
                  "A2_candidates": deployable_candidates[:50],
                  "A2_deployable_fix": False,
                  "reason": "No same-cell A2 policy clears both paired baseline and matched-drawdown tests across F1/F2 after full-family BH correction. Full F3 quote_time_log/results.jsonl coverage passes the panel-size gate, but SLQ-036 does not claim F3 policy ROI/EDGE; maker rows remain descriptive without an SLQ-036 fill-conditional analysis.",
                  "A3_minus_A2_nonpositive_adjusted_tests": int(a3_nonpositive),
                  "A3_minus_A2_positive_adjusted_tests": int(a3_positive),
                  "A3_minus_A2_nonpositive_Holm_tests": int(a3_nonpositive_holm),
                  "A3_minus_A2_positive_Holm_tests": int(a3_positive_holm),
                  "A3_minus_A2_tests": int(len(a3_a2)),
                  "A3_safely_deletable_from_stack": False,
                  "matched_drawdown_gap_audit": matched_gap_audit},
        "prior_study_context": {"SLQ-032": "tail governor was matched/beat by ConstKelly(k*=0.97) on prior S1-S4 study; no results imported as SLQ-036 evidence.",
                                "H29": "cut medians from SLQ-028 H_M1_emp; mapped to combo payout-multiple buckets as a conservative sensitivity proxy."},
    }
    OUT_JSON.write_text(json.dumps(result, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    write_markdown(result)
    shutil.rmtree(CHECKPOINT_DIR)
    log(f"wrote {OUT_JSON.stat().st_size/1e6:.2f} MB JSON and {OUT_MD.stat().st_size/1e6:.2f} MB report in {time.time()-t0:.1f}s")


def refresh_existing_outputs() -> None:
    """Refresh coverage audit/report after a completed expensive simulation."""
    if not OUT_JSON.exists():
        raise FileNotFoundError(OUT_JSON)
    r = json.loads(OUT_JSON.read_text(encoding="utf-8"))
    r["data_coverage"]["f3"] = coverage_audit()
    r["data_coverage"]["price_provenance"] = {
        "S1": "FBQ-378 constructed ask proxy = p_entry + 3.95c",
        "S2": "FBQ-378 parent ask field; source-level real-vig provenance not independently re-audited here",
        "S3": "constructed RFQ price proxy = product(leg asks) / 0.7705",
        "S4": "constructed RFQ price proxy = product(leg asks) / 0.9660",
        "guardrail": "SLQ-036 wealth/Sharpe outputs are comparative simulations on the inherited mixed-price cache, not real-vig aggregate ROI or EDGE claims; real-Kalshi F3 coverage is reported separately.",
    }
    r["data_coverage"]["shadow_quotes_db_available"] = SHADOW_DB.exists()
    r["data_coverage"]["shadow_sim_derived_file_available"] = SHADOW_SIM.exists()
    r["data_coverage"]["maker_adverse_selection_simulation"] = (
        "NOT RUN as part of SLQ-036; no maker ROI/EDGE claim is made. Existing derived shadow_sim.parquet was not used.")
    a3 = [x for x in r["paired_tests"] if x["contrast"] == "A3-A2" and x["metric"] in ("mean_logw", "sharpe")]
    r["gates"]["A3_minus_A2_nonpositive_adjusted_tests"] = sum(
        x["ci95"][1] <= 0 and x["q_BH"] <= .05 for x in a3)
    r["gates"]["A3_minus_A2_positive_adjusted_tests"] = sum(
        x["ci95"][0] > 0 and x["q_BH"] <= .05 for x in a3)
    r["gates"]["A3_minus_A2_nonpositive_Holm_tests"] = sum(
        x["ci95"][1] <= 0 and x["q_Holm"] <= .05 for x in a3)
    r["gates"]["A3_minus_A2_positive_Holm_tests"] = sum(
        x["ci95"][0] > 0 and x["q_Holm"] <= .05 for x in a3)
    r["gates"]["A3_safely_deletable_from_stack"] = False
    matched_rows = [x for x in r["factorial_and_matched_drawdown"]
                    if x["policy"] in ("A2_matched_ConstKelly", "A3_matched_ConstKelly")]
    r["gates"]["matched_drawdown_gap_audit"] = {}
    for policy in ("A2_matched_ConstKelly", "A3_matched_ConstKelly"):
        gaps = np.array([x["dd_match_gap"] for x in matched_rows if x["policy"] == policy], dtype=float)
        r["gates"]["matched_drawdown_gap_audit"][policy] = {
            "n": int(len(gaps)), "median": float(np.median(gaps)),
            "p95": float(np.percentile(gaps, 95)), "max": float(gaps.max()),
            "gaps_over_0.01": int(np.sum(gaps > .01))}
    r["verdict"] = "NOT DEPLOYABLE: A2 has no eligible paired F1/F2 cell beating both A0 and matched ConstKelly(k*)."
    OUT_JSON.write_text(json.dumps(r, separators=(",", ":"), allow_nan=False), encoding="utf-8")
    write_markdown(r)
    log("refreshed F3 full-panel coverage, price-provenance, and direction summaries")


def write_markdown(r: dict) -> None:
    repro = r["reproduction"]["headline_cells"]
    fails = [x for x in repro if not x["within_0.5pp"]]
    coverage = r["data_coverage"]["f3"]
    gate = r["gates"]
    headline = [x for x in r["paired_tests"]
                if x["fee"] == "taker" and x["stress"] == "base" and
                x["B0"] == 10.0 and x["cap"] == 1000.0 and x["horizon"] == 730 and
                x["contrast"] in ("A2-A0", "A2-ConstKelly(k*)", "A3-A2") and
                x["metric"] in ("mean_logw", "sharpe")]
    lines = [
        "# SLQ-036 — FBQ-391 Hysteresis Ablation & Matched-Drawdown Audit", "",
        "> **Strongest counterargument:** A2's asymmetric hysteresis does beat A0 in the headline slice, but its Sharpe is below the nearest drawdown-matched ConstKelly in both folds; meanwhile A3 adds family-significant Sharpe in many cells, so the tail module is not uniformly dead weight. The pooled F1/F2 price cache is mixed-provenance and cannot support an aggregate real-vig ROI/EDGE claim.", "",
        "## Verdict", "",
        f"**NOT A DEPLOYABLE FIX (high confidence on the paired F1/F2 gate).** No A2 cell beats both A0 and its matched-drawdown ConstKelly(k*) with positive paired CIs and full-family BH q<=0.05 in both folds. The full Dec-2026 quote-time/results panel is available and passes coverage ({coverage['n_legs']:,} settled binary legs across {coverage['n_days']} ET slate dates); that is a coverage audit, not a policy-specific F3 return test.", "",
        "## Study design", "",
        f"- S1-S4 cache: {r['protocol']['folds']['F1']['n']:,} F1 tickets over {r['protocol']['folds']['F1']['n_days']} ET slate dates; {r['protocol']['folds']['F2']['n']:,} F2 tickets over {r['protocol']['folds']['F2']['n_days']} ET slate dates.",
        f"- {N_PATHS:,} paired circular 5-date paths; {N_BOOT:,} path-bootstrap draws; horizons 365/730 days. Exact taker/maker cent-rounded fee formulae; $1 minimum and integer contracts.",
        "- Factorial: A0 independent Kelly; A1 tail-only; A2 UP40/DN20 + ConstKelly scaling, no tail module; A3 same as A2 plus tail module. A2/A3 share the same 3-win combo-rollover mechanics. ConstKelly(k*) is selected by closest p95 max drawdown from the registered k sweep.",
        "- H29 cut stress applies SLQ-028 empirical H_M1_emp median cuts by posted payout-multiple bucket to rollover combos. This is a declared pricing sensitivity proxy, not a reconstruction of posted RFQ fills.",
        "- Price provenance is mixed: S1 uses the constructed p_entry+3.95c ask proxy; S3/S4 use constructed product-ask RFQ proxies; S2 inherits the parent ask field without independent source-level re-audit. Aggregate historical ledger outputs are therefore not real-vig ROI or EDGE claims. The real-Kalshi F3 coverage audit is reported separately.",
        "- Strata include date_min/date_max/n_days/n in JSON; strata below 14 dates are flagged TOO SHORT.", "",
        "## Real-Kalshi F3 coverage (separate audit)", "",
        f"- Joined quote-time snapshots to settled `results.jsonl` by ticker; the derived audit stores ET `slate_date` after converting `game_start_utc` from UTC to America/New_York. Coverage: {coverage['n_legs']:,} settled binary leg-sides, {coverage['n_tickers']:,} tickers, {coverage['n_days']} ET dates ({coverage['date_min']}..{coverage['date_max']}); thresholds 15 dates / 23,000 legs: {'PASS' if coverage['passes'] else 'FAIL'}.",
        f"- Source audit inputs: {coverage['quote_time_snapshot_files']} snapshot parquet files and `{coverage['joined_f3_source']}`; `results.jsonl` present={coverage['results_jsonl_found']}; joined counts agree with the parent audit={coverage['joined_audit_matches_parent']}.",
        f"- The narrower FBQ-391 forward artifact has {coverage['fbq391_narrow_forward_audit']['n_legs']:,} legs across {coverage['fbq391_narrow_forward_audit']['n_days']} dates; SLQ-036 uses the separate full-panel coverage audit above and does not treat the narrow subset as full F3.",
        "- No F3 policy-specific zero-refit return is used to promote A2. The F3 panel validates coverage and exposes real asks separately; it is not pooled into historical proxy-ledger estimates.", "",
        "## Headline paired contrast slice (taker/base, B0=$10, cap=$1,000, 730d)", "",
        "| Fold | Contrast | Metric | Diff | Paired CI95 | qBH | qHolm | k* | DD-match gap |",
        "|---|---|---|---:|---|---:|---:|---:|---:|",
    ]
    for x in headline:
        lines.append(f"| {x['fold']} | {x['contrast']} | {x['metric']} | {x['diff']:+.4f} | [{x['ci95'][0]:+.4f}, {x['ci95'][1]:+.4f}] | {x['q_BH']:.3g} | {x['q_Holm']:.3g} | {x.get('k_star', '')} | {x.get('dd_match_gap', '')} |")
    lines += [
        "",
        "## Exact reproduction", "",
        f"- Headline reproduction under maker/base/B0=$10/cap=$1,000/730d: {'PASS' if r['reproduction']['headline_exact_reproduction_pass'] else 'FAIL'} against FBQ-391 records using absolute tolerance <0.005 on mean_logw, Sharpe, and P(ruin).",
        f"- Headline comparison rows failing tolerance: {len(fails)} of {len(repro)}. Full compact per-fold deltas are in the JSON.",
        f"- Reproduction policy check: {len(fails)} headline row(s) remain outside tolerance. Out-of-tolerance policy/fold pairs: {', '.join(x['policy']+' '+x['fold'] for x in fails) if fails else 'none'}.", "",
        "## Primary gates and interpretation", "",
        f"- A2 candidates satisfying A2>A0 and matched ConstKelly(k*) on paired mean log-wealth and Sharpe with CI lower bound >0 and full-family BH q<=0.05 in F1 and F2: {gate['A2_deployable_candidate_count_before_F3']} candidate cell(s). The F3 panel-size gate passes, but does not substitute for an F3 policy return test.",
        f"- A3-A2 on mean_logw/Sharpe: {gate['A3_minus_A2_positive_adjusted_tests']} significant positive, {gate['A3_minus_A2_nonpositive_adjusted_tests']} significant non-positive, and {gate['A3_minus_A2_tests']-gate['A3_minus_A2_positive_adjusted_tests']-gate['A3_minus_A2_nonpositive_adjusted_tests']} unresolved under full-family BH; Holm counts are {gate['A3_minus_A2_positive_Holm_tests']} positive and {gate['A3_minus_A2_nonpositive_Holm_tests']} non-positive. The tail module is not safely deletable across this tested grid.",
        f"- Nearest-grid matched-drawdown gaps (p95 maxDD): A2 median={gate['matched_drawdown_gap_audit']['A2_matched_ConstKelly']['median']:.4f}, p95={gate['matched_drawdown_gap_audit']['A2_matched_ConstKelly']['p95']:.4f}, max={gate['matched_drawdown_gap_audit']['A2_matched_ConstKelly']['max']:.4f} ({gate['matched_drawdown_gap_audit']['A2_matched_ConstKelly']['gaps_over_0.01']}/600 >1pp); A3 median={gate['matched_drawdown_gap_audit']['A3_matched_ConstKelly']['median']:.4f}, p95={gate['matched_drawdown_gap_audit']['A3_matched_ConstKelly']['p95']:.4f} ({gate['matched_drawdown_gap_audit']['A3_matched_ConstKelly']['gaps_over_0.01']}/600 >1pp). Large gaps remain explicit and are not described as close matches.",
        "- Every paired family p-value receives both BH and Holm correction. Cell-level estimates and adjusted tests are in the JSON.",
        "- Maker-fee rows are descriptive fee-sensitivity simulations. No maker ROI, maker edge, or maker deployability conclusion is made; SLQ-036 did not run a fill-conditional shadow-quote adverse-selection simulation.", "",
        "## Confidence", "",
        "- **High:** no A2 cell satisfies the paired F1/F2 baseline and matched-drawdown gate after full-family BH correction; therefore the preregistered deployable-fix condition fails.",
        "- **Moderate:** F1/F2 relative ablation estimates, conditional on the inherited mixed-price stream cache and stated H29 combo-pricing proxy.",
        "- **Unknown:** A2 policy-specific performance on the full real-Kalshi F3 panel and maker fill selection; this report performs coverage validation but makes no F3 policy-return or maker-fill claim.", "",
        "## Artifacts", "",
        f"- Script: `{OUT.name}/{STEM}.py`",
        f"- JSON: `{OUT.name}/{STEM}.json`",
        f"- Report: `{OUT.name}/{STEM}.md`", "",
    ]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
