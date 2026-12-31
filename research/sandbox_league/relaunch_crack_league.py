#!/usr/bin/env python3
"""Retargeted Market-Cracking Sandbox League Launcher (Agent37 + Local).

Runs 6 competing creative Crack Pods (oddsmaker_vs_sharp, news_lag_hunters,
ladder_consistency, rfq_correlation, bias_miners, wild_ideas) across NBA, NCAAB,
and NFL Spread & Total R2 datasets (real pregame vigged sportsbook odds, strictly
pre-holdout <= 2026-12-26).

Frozen OOS finalists are scored ONCE via research/crack/harness.py (game-clustered
95% bootstrap CIs, BH-FDR, multiple-testing ledger, telemetry).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA_R2 = ROOT / "research" / "bettor_society" / "data_r2"
RESULTS_DIR = HERE / "results"
WORK_DIR = ROOT / "research" / "freebuff_runs" / "crack_sandbox_relaunch_work"
RUNNER = ROOT / "research" / "agent37_fleet" / "agent37_runner.py"
CUTOFF = "2026-12-26"

SPORTS = ["NBA", "NCAAB", "NFL"]
MARKETS = ["SPREAD", "TOTAL"]
MARKET_FILES = {
    ("NBA", "SPREAD"): "NBA_SPREAD_R2.parquet",
    ("NBA", "TOTAL"): "NBA_TOTAL_R2.parquet",
    ("NCAAB", "SPREAD"): "NCAAB_SPREAD_R2.parquet",
    ("NCAAB", "TOTAL"): "NCAAB_TOTAL_R2.parquet",
    ("NFL", "SPREAD"): "NFL_SPREAD_R2.parquet",
    ("NFL", "TOTAL"): "NFL_TOTAL_R2.parquet",
}

EXCLUDE_COLS = {
    "era", "season", "game_date", "game_id", "y", "alt_hit_pos", "alt_hit_neg",
    "home_team", "away_team", "home_spread_odds", "away_spread_odds",
    "over_odds", "under_odds", "h_closing_spread", "a_closing_spread",
    "h_closing_total", "a_closing_total", "split",
}

POD_SPECS = [
    {
        "pod": "oddsmaker_vs_sharp",
        "name": "Oddsmaker-vs-Sharp Arena",
        "keywords": ["std", "move", "gap", "sharp", "steam", "oa_", "nbooks", "ml", "market_p", "p_mkt"],
        "mut_scale": 0.18,
        "interactions": False,
    },
    {
        "pod": "news_lag_hunters",
        "name": "News-Lag & Fatigue Hunters",
        "keywords": ["rest", "b2b", "inj", "min", "rot", "travel", "days", "form", "l3", "l5"],
        "mut_scale": 0.20,
        "interactions": False,
    },
    {
        "pod": "ladder_consistency",
        "name": "Ladder-Consistency & Key-Number Hunters",
        "keywords": ["spread", "total_line", "p_mkt", "market_p", "ml", "prob", "std"],
        "mut_scale": 0.16,
        "interactions": True,
    },
    {
        "pod": "rfq_correlation",
        "name": "RFQ-Correlation & Co-Movement Hunters",
        "keywords": ["spread", "total", "pace", "tempo", "exp_total", "off", "def", "net", "srs"],
        "mut_scale": 0.20,
        "interactions": True,
    },
    {
        "pod": "bias_miners",
        "name": "Behavioral Bias Miners",
        "keywords": ["p_mkt", "market_p", "home_spread", "spread_line", "total_line", "streak", "win", "ml", "rank"],
        "mut_scale": 0.18,
        "interactions": False,
    },
    {
        "pod": "wild_ideas",
        "name": "Wild-Ideas Moonshot Pod",
        "keywords": [],  # full feature pool + nonlinear interactions + 3x mutation
        "mut_scale": 0.45,
        "interactions": True,
    },
]


def _american_to_decimal(series: pd.Series) -> tuple[np.ndarray, np.ndarray]:
    a = pd.to_numeric(series, errors="coerce").to_numpy(dtype=np.float64)
    ok = np.isfinite(a) & (np.abs(a) >= 100.0) & (np.abs(a) <= 10000.0)
    dec = np.where(a >= 0.0, 1.0 + a / 100.0, 1.0 + 100.0 / np.maximum(np.abs(a), 1.0))
    return dec, ok & (dec > 1.01)


def _locate_parquet(filename: str) -> Path:
    p = DATA_R2 / filename
    if p.exists():
        return p
    for cand in Path.cwd().rglob(filename):
        return cand
    raise FileNotFoundError(f"Could not locate {filename} in {DATA_R2} or {Path.cwd()}")


def _chronological_split(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["game_date"] = df["game_date"].astype(str).str.slice(0, 10)
    df = df[df["game_date"] <= CUTOFF].sort_values(["game_date", "game_id"]).reset_index(drop=True)
    dates = sorted(df["game_date"].unique())
    n_d = len(dates)
    d_tr = dates[int(0.60 * n_d)]
    d_va = dates[int(0.80 * n_d)]
    df["split"] = np.where(df["game_date"] < d_tr, "train", np.where(df["game_date"] < d_va, "val", "test"))
    return df


def _select_features(df: pd.DataFrame, pod_spec: dict, max_feats: int = 28) -> tuple[np.ndarray, list[str]]:
    tr = (df["split"] == "train").to_numpy()
    numeric = [c for c in df.columns if c not in EXCLUDE_COLS and pd.api.types.is_numeric_dtype(df[c])]
    kws = pod_spec["keywords"]
    if kws:
        cand = [c for c in numeric if any(k in c.lower() for k in kws)]
    else:
        cand = list(numeric)
    if len(cand) < 4:
        cand = list(numeric)
    kept = []
    for c in cand:
        vals = pd.to_numeric(df.loc[tr, c], errors="coerce").to_numpy(dtype=np.float64)
        if np.isfinite(vals).mean() >= 0.30 and np.nanstd(vals) > 1e-8:
            kept.append(c)
    kept = kept[:max_feats]
    X = df[kept].apply(pd.to_numeric, errors="coerce").to_numpy(dtype=np.float64)
    mu = np.nanmean(X[tr], axis=0)
    sd = np.nanstd(X[tr], axis=0)
    ok = np.isfinite(mu) & np.isfinite(sd) & (sd > 1e-8)
    X = np.clip(np.nan_to_num((X[:, ok] - mu[ok]) / sd[ok], nan=0.0, posinf=0.0, neginf=0.0), -4.0, 4.0)
    kept = [f for f, k in zip(kept, ok) if k]

    # Add creative pairwise nonlinear interactions for interaction-enabled pods
    if pod_spec.get("interactions") and X.shape[1] >= 4:
        n_inter = min(10, X.shape[1] // 2)
        inter_cols = []
        inter_names = []
        for i in range(n_inter):
            j = (i + 1) % X.shape[1]
            prod = np.clip(X[:, i] * X[:, j], -6.0, 6.0)
            inter_cols.append(prod)
            inter_names.append(f"{kept[i]}__x__{kept[j]}")
        if inter_cols:
            X = np.hstack([X, np.column_stack(inter_cols)])
            kept.extend(inter_names)
    return X.astype(np.float32), kept


def _evolve_pod(
    X: np.ndarray,
    y: np.ndarray,
    p1: np.ndarray,
    p0: np.ndarray,
    dec1: np.ndarray,
    dec0: np.ndarray,
    valid: np.ndarray,
    split: np.ndarray,
    game_ids: np.ndarray,
    game_dates: np.ndarray,
    pod_spec: dict,
    pop: int,
    gens: int,
    seed: int,
) -> dict:
    """Vectorized evolutionary search strictly optimizing net edge vs vigged market price."""
    rng = np.random.default_rng(seed)
    d = X.shape[1]
    tr = valid & (split == "train")
    va = valid & (split == "val")
    te = valid & (split == "test")

    X_tr, y_tr, p1_tr, p0_tr = X[tr], y[tr], p1[tr], p0[tr]
    X_va, y_va, p1_va, p0_va = X[va], y[va], p1[va], p0[va]
    X_te, y_te, p1_te, p0_te, dec1_te, dec0_te = X[te], y[te], p1[te], p0[te], dec1[te], dec0[te]
    gid_te, gdate_te = game_ids[te], game_dates[te]

    # Parameter vector per agent: W (pop, d), bias (pop,), threshold tau (pop,)
    W = rng.normal(0.0, 0.25 / math.sqrt(max(d, 1)), size=(pop, d)).astype(np.float32)
    b = rng.normal(0.0, 0.05, size=(pop,)).astype(np.float32)
    tau = rng.uniform(0.015, 0.08, size=(pop,)).astype(np.float32)

    mut_scale = float(pod_spec["mut_scale"])
    gen_logs = []

    def _score_pop(Xm, ym, p1m, p0m):
        # Model logit shift relative to market fair prob -> predicted p_hat
        # Fair market logit
        p_fair = p1m / np.maximum(p1m + p0m, 1e-6)
        p_fair = np.clip(p_fair, 0.05, 0.95)
        mkt_logit = np.log(p_fair / (1.0 - p_fair)).astype(np.float32)
        shift = Xm @ W.T + b[None, :]  # (N, pop)
        logit = np.clip(mkt_logit[:, None] + np.clip(shift, -1.5, 1.5), -6.0, 6.0)
        p_hat = 1.0 / (1.0 + np.exp(-logit))
        edge1 = p_hat - p1m[:, None]
        edge0 = (1.0 - p_hat) - p0m[:, None]
        bet1 = (edge1 > tau[None, :]) & (edge1 >= edge0)
        bet0 = (edge0 > tau[None, :]) & (edge0 > edge1)
        # Net edge per $1 payout contract after real vig: y - cost
        net1 = (ym - p1m)[:, None]
        net0 = ((1.0 - ym) - p0m)[:, None]
        tot_net = (bet1 * net1 + bet0 * net0).sum(axis=0)
        n_bets = (bet1 | bet0).sum(axis=0).astype(np.float64)
        # Shrunk market-price fitness: penalizes tiny sample sizes
        fitness = np.where(n_bets >= 40, tot_net / (n_bets + 60.0), -0.5)
        return fitness, n_bets, tot_net

    for g in range(gens):
        fit, nb, tnet = _score_pop(X_tr, y_tr, p1_tr, p0_tr)
        order = np.argsort(-fit)
        gen_logs.append({
            "gen": g,
            "best_train_fit": round(float(fit[order[0]]), 6),
            "median_train_fit": round(float(np.median(fit)), 6),
            "best_n_bets": int(nb[order[0]]),
        })
        if g == gens - 1:
            break
        # Cull bottom 50%, breed replacements from top 20%
        n_keep = pop // 2
        n_elite = max(10, pop // 5)
        W_keep = W[order[:n_keep]]
        b_keep = b[order[:n_keep]]
        tau_keep = tau[order[:n_keep]]

        n_new = pop - n_keep
        pa = rng.integers(0, n_elite, size=n_new)
        pb = rng.integers(0, n_elite, size=n_new)
        mask = rng.random((n_new, d)) < 0.5
        W_new = np.where(mask, W_keep[pa], W_keep[pb]) + rng.normal(0.0, mut_scale / math.sqrt(max(d, 1)), size=(n_new, d)).astype(np.float32)
        b_new = 0.5 * (b_keep[pa] + b_keep[pb]) + rng.normal(0.0, 0.03, size=n_new).astype(np.float32)
        tau_new = np.clip(0.5 * (tau_keep[pa] + tau_keep[pb]) + rng.normal(0.0, 0.01, size=n_new).astype(np.float32), 0.01, 0.15)

        W = np.vstack([W_keep, W_new])
        b = np.concatenate([b_keep, b_new])
        tau = np.concatenate([tau_keep, tau_new])

    # Select top 2 finalists strictly on VALIDATION split (never touching test)
    va_fit, va_nb, va_net = _score_pop(X_va, y_va, p1_va, p0_va)
    va_order = np.argsort(-va_fit)
    top_idxs = [int(i) for i in va_order[:2]]

    # Emit frozen test predictions for top 2 finalists so harness.py scores them on host
    p_fair_te = np.clip(p1_te / np.maximum(p1_te + p0_te, 1e-6), 0.05, 0.95)
    mkt_logit_te = np.log(p_fair_te / (1.0 - p_fair_te)).astype(np.float32)

    finalists = []
    for rank, idx in enumerate(top_idxs, 1):
        w_i, b_i, tau_i = W[idx], float(b[idx]), float(tau[idx])
        shift_te = np.clip(X_te @ w_i + b_i, -1.5, 1.5)
        p_hat_te = 1.0 / (1.0 + np.exp(-np.clip(mkt_logit_te + shift_te, -6.0, 6.0)))
        edge1 = p_hat_te - p1_te
        edge0 = (1.0 - p_hat_te) - p0_te
        bet1 = (edge1 > tau_i) & (edge1 >= edge0)
        bet0 = (edge0 > tau_i) & (edge0 > edge1)
        active = bet1 | bet0

        y_sel = np.where(bet1[active], y_te[active], 1.0 - y_te[active])
        mp_sel = np.where(bet1[active], p1_te[active], p0_te[active])
        dec_sel = np.where(bet1[active], dec1_te[active], dec0_te[active])
        nv_sel = np.where(bet1[active], p_fair_te[active], 1.0 - p_fair_te[active])
        mod_sel = np.where(bet1[active], p_hat_te[active], 1.0 - p_hat_te[active])
        gid_sel = gid_te[active]
        gdate_sel = gdate_te[active]

        finalists.append({
            "rank": rank,
            "val_fitness": round(float(va_fit[idx]), 6),
            "val_n_bets": int(va_nb[idx]),
            "val_edge_pp": round(float(va_net[idx] / max(va_nb[idx], 1.0) * 100.0), 3),
            "tau": round(tau_i, 4),
            "test_n": int(active.sum()),
            "test_rows": {
                "y": [int(v) for v in y_sel.tolist()],
                "market_p": [round(float(v), 5) for v in mp_sel.tolist()],
                "decimal_odds": [round(float(v), 5) for v in dec_sel.tolist()],
                "novig_p": [round(float(v), 5) for v in nv_sel.tolist()],
                "model_p": [round(float(v), 5) for v in mod_sel.tolist()],
                "game_ids": [str(v) for v in gid_sel.tolist()],
                "game_dates": [str(v) for v in gdate_sel.tolist()],
            },
        })

    return {
        "pod": pod_spec["pod"],
        "pod_name": pod_spec["name"],
        "n_features": int(d),
        "variants_tested": int(pop * gens),
        "gen_logs": gen_logs,
        "finalists": finalists,
    }


def run_sport_worker(sport: str, seed: int, pop: int, gens: int, out_dir: Path) -> Path:
    t0 = time.time()
    evolutions = []
    for m_idx, market in enumerate(MARKETS):
        fn = MARKET_FILES[(sport, market)]
        df = _chronological_split(pd.read_parquet(_locate_parquet(fn)))
        y = pd.to_numeric(df["y"], errors="coerce").to_numpy(dtype=np.float64)
        if market == "SPREAD":
            dec1, ok1 = _american_to_decimal(df["home_spread_odds"])
            dec0, ok0 = _american_to_decimal(df["away_spread_odds"])
        else:
            dec1, ok1 = _american_to_decimal(df["over_odds"])
            dec0, ok0 = _american_to_decimal(df["under_odds"])
        valid = ok1 & ok0 & np.isfinite(y) & ((y == 0) | (y == 1))
        p1 = np.where(valid, 1.0 / dec1, 0.5).astype(np.float32)
        p0 = np.where(valid, 1.0 / dec0, 0.5).astype(np.float32)
        y_safe = np.where(valid, y, 0.0).astype(np.float32)
        gids = df["game_id"].astype(str).to_numpy()
        gdates = df["game_date"].astype(str).to_numpy()
        splits = df["split"].astype(str).to_numpy()

        for p_idx, pod_spec in enumerate(POD_SPECS):
            X, kept = _select_features(df, pod_spec)
            if X.shape[1] == 0:
                continue
            evo = _evolve_pod(
                X, y_safe, p1, p0, dec1, dec0, valid, splits, gids, gdates,
                pod_spec, pop=pop, gens=gens,
                seed=seed + m_idx * 100 + p_idx * 17,
            )
            evo["sport"] = sport
            evo["market"] = market
            evo["features_sample"] = kept[:10]
            evolutions.append(evo)
            best_f = evo["finalists"][0] if evo["finalists"] else {}
            print(
                f"[{sport} {market} {pod_spec['pod']}] d={X.shape[1]} variants={evo['variants_tested']} "
                f"val_edge={best_f.get('val_edge_pp')}pp test_n={best_f.get('test_n')}",
                flush=True,
            )

    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"crack_{sport}.json"
    payload = {
        "sport": sport,
        "seed": seed,
        "pop": pop,
        "gens": gens,
        "cutoff": CUTOFF,
        "elapsed_sec": round(time.time() - t0, 2),
        "evolutions": evolutions,
    }
    out_path.write_text(json.dumps(payload, separators=(",", ":")))
    print(f"[{sport}] wrote {out_path} in {payload['elapsed_sec']}s", flush=True)
    return out_path


def dispatch_agent37(seed: int, pop: int, gens: int, max_cost: float) -> tuple[list[Path], dict]:
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    run_id = time.strftime("%Y%m%d_%H%M%S", time.gmtime())
    out_root = WORK_DIR / f"agent37_out_{run_id}"
    script_rel = os.path.relpath(Path(__file__).resolve(), WORK_DIR)
    jobs = []
    for sport in SPORTS:
        inputs = [os.path.relpath(DATA_R2 / MARKET_FILES[(sport, m)], WORK_DIR) for m in MARKETS]
        jobs.append({
            "name": f"crack_{sport}",
            "script": script_rel,
            "args": ["--worker", "--sport", sport, "--seed", str(seed), "--pop", str(pop), "--gens", str(gens)],
            "inputs": inputs,
        })
    manifest = WORK_DIR / f"crack_manifest_{run_id}.json"
    manifest.write_text(json.dumps({"jobs": jobs}, indent=2))
    cmd = [
        sys.executable, str(RUNNER), "run-batch",
        "--manifest", str(manifest),
        "--pip", "numpy", "--pip", "pandas", "--pip", "pyarrow",
        "--memory", "4", "--timeout", "1800",
        "--max-cost", str(max_cost),
        "--output-dir", str(out_root),
    ]
    print("[agent37] launching:", " ".join(cmd), flush=True)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    (WORK_DIR / f"stdout_{run_id}.txt").write_text(proc.stdout or "")
    (WORK_DIR / f"stderr_{run_id}.txt").write_text(proc.stderr or "")
    if proc.returncode != 0:
        raise RuntimeError(f"Agent37 batch failed (rc={proc.returncode}):\n{proc.stderr[-2000:]}")
    try:
        meta = json.loads(proc.stdout)
    except Exception:
        meta = {"raw_stdout": proc.stdout[-1000:]}
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    saved = []
    for sport in SPORTS:
        matches = list(out_root.rglob(f"crack_{sport}.json"))
        if not matches:
            raise RuntimeError(f"Missing crack_{sport}.json under {out_root}")
        dest = RESULTS_DIR / f"crack_{sport}.json"
        dest.write_text(matches[0].read_text())
        saved.append(dest)
    return saved, {"compute": "agent37", "run_id": run_id, "output_root": str(out_root), "meta": meta}


def score_finalists_with_harness(result_files: list[Path], run_meta: dict) -> dict:
    from research.crack.harness import evaluate_signal, run_batch

    eval_rows = []
    total_variants = 0
    total_evos = 0

    for rf in result_files:
        data = json.loads(rf.read_text())
        for evo in data["evolutions"]:
            total_evos += 1
            total_variants += int(evo["variants_tested"])
            for fin in evo["finalists"]:
                tr = fin["test_rows"]
                hid = f"SBX-{evo['sport']}-{evo['market'][:3]}-{evo['pod'][:6].upper()}-R{fin['rank']}"
                res = evaluate_signal(
                    hypothesis_id=hid,
                    title=f"{evo['pod_name']} #{fin['rank']}",
                    sport=evo["sport"],
                    market=evo["market"],
                    y=tr["y"],
                    market_p=tr["market_p"],
                    model_p=tr["model_p"],
                    novig_p=tr["novig_p"],
                    decimal_odds=tr["decimal_odds"],
                    game_ids=tr["game_ids"],
                    game_dates=tr["game_dates"],
                    price_kind="sportsbook",
                    batch_name="sandbox_crack_v1",
                    n_boot=1000,
                    sports_cause=f"Sandbox {evo['pod']} evolved pregame signal on real vigged odds.",
                    notes=f"val_edge={fin['val_edge_pp']}pp (val_n={fin['val_n_bets']}), tau={fin['tau']}",
                    log_ledger=False,  # log compact batch summary below
                    emit_telemetry=False,
                )
                res["pod"] = evo["pod"]
                res["val_edge_pp"] = fin["val_edge_pp"]
                eval_rows.append(res)

    eval_rows = run_batch(eval_rows, batch_name="sandbox_crack_v1", log_ledger=True, emit_telemetry=True)
    eval_rows.sort(key=lambda r: (r["edge_vs_price_after_fee"] if r["edge_vs_price_after_fee"] is not None else -9.0), reverse=True)

    candidates = [r for r in eval_rows if r["status"] == "CANDIDATE_EDGE"]
    merged = {
        "updated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "compute": run_meta,
        "total_evolutions": total_evos,
        "total_variants_tested": total_variants,
        "n_finalists": len(eval_rows),
        "n_candidate_edge": len(candidates),
        "finalists": eval_rows,
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "crack_merged_finalists.json").write_text(json.dumps(merged, indent=2) + "\n")

    # Write CRACK_LEADERBOARD.md
    lines = [
        "# Market-Cracking Sandbox League — Leaderboard (Retargeted v1)",
        "",
        f"**Completed (UTC):** {merged['updated_utc']} | **Compute:** `{run_meta.get('compute')}` | **Cutoff:** `<= {CUTOFF}`",
        f"**Scale:** **{total_variants:,}** strategy variants across **{total_evos}** evolutions (6 creative Crack Pods × 3 sports × 2 markets).",
        f"**Frozen OOS Finalists:** **{len(eval_rows)}** scored ONCE via `research/crack/harness.py` (BH-FDR across all {len(eval_rows)} finalists).",
        f"**CANDIDATE_EDGE Survivors (q <= 0.05, CI > 0, n >= 100):** **{len(candidates)}**",
        "",
        "## Top 15 Frozen OOS Finalists (by Net Edge vs Vigged Market Price)",
        "",
        "| ID | Pod | Sport | Market | n (games) | Edge vs Price | 95% Clustered CI | ROI | Δ LogLoss | BH q | Status |",
        "|---|---|---|---|---:|---:|---:|---:|---:|---:|---|",
    ]
    for r in eval_rows[:15]:
        e = r["edge_vs_price_after_fee"]
        ci = r["edge_ci_95"]
        roi = r["roi_after_fee"]
        dll = r["delta_logloss"]
        es = f"{e*100:+.2f}pp" if e is not None else "—"
        cis = f"[{ci[0]*100:+.2f},{ci[1]*100:+.2f}]pp" if ci[0] is not None else "—"
        rs = f"{roi*100:+.2f}%" if roi is not None else "—"
        ds = f"{dll:+.5f}" if dll is not None else "—"
        lines.append(
            f"| {r['hypothesis_id']} | {r['pod']} | {r['sport']} | {r['market']} | {r['n']} ({r['n_games']}) | {es} | {cis} | {rs} | {ds} | {r['q_value']:.4f} | {r['status']} |"
        )
    lines.append("")
    (HERE / "CRACK_LEADERBOARD.md").write_text("\n".join(lines) + "\n")
    return merged


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--worker", action="store_true")
    ap.add_argument("--sport", choices=SPORTS)
    ap.add_argument("--compute", choices=["agent37", "local"], default="agent37")
    ap.add_argument("--seed", type=int, default=20261231)
    ap.add_argument("--pop", type=int, default=1500)
    ap.add_argument("--gens", type=int, default=8)
    ap.add_argument("--max-cost", type=float, default=1.0)
    args = ap.parse_args()

    if args.worker:
        run_sport_worker(args.sport, args.seed, args.pop, args.gens, Path("output"))
        return

    if args.compute == "agent37":
        files, meta = dispatch_agent37(args.seed, args.pop, args.gens, args.max_cost)
    else:
        RESULTS_DIR.mkdir(parents=True, exist_ok=True)
        files = [run_sport_worker(sp, args.seed, args.pop, args.gens, RESULTS_DIR) for sp in SPORTS]
        meta = {"compute": "local"}

    merged = score_finalists_with_harness(files, meta)
    print(
        f"=== SANDBOX CRACK RELAUNCH DONE: variants={merged['total_variants_tested']:,} "
        f"finalists={merged['n_finalists']} candidates={merged['n_candidate_edge']} ==="
    )
    for r in merged["finalists"][:8]:
        e = r["edge_vs_price_after_fee"]
        ci = r["edge_ci_95"]
        if e is not None:
            print(
                f"  {r['hypothesis_id']:26s} | n={r['n']:4d} | edge={e*100:+6.2f}pp "
                f"CI=[{ci[0]*100:+6.2f},{ci[1]*100:+6.2f}] | q={r['q_value']:.4f} | {r['status']}"
            )


if __name__ == "__main__":
    main()
