"""Round 552 local merge: combine the Agent37 shard JSON, run the pre-registered
game-cluster bootstrap on the 3 registered looks, register looks in
LOOK_LEDGER.jsonl, write result.json.  Light local work (JSON rows only; no
parquet reads).
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats as _stats

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))
import look_ledger  # noqa: E402

SEED = 20261222
B = 2000
SAMPLE_ID = "closing_novig_overbias_shift_fs_wf_2023_2027"

SPEC = {
    "nba": dict(look="nba_closing_overbias_shift_dBrier",
                test_rows=49231, test_games=874,
                folds={1: (25256, 439), 2: (23975, 435)}),
    "nfl": dict(look="nfl_closing_overbias_shift_dBrier",
                test_rows=11570, test_games=388,
                folds={1: (5590, 193), 2: (5980, 195)}),
    "nhl": dict(look="nhl_closing_overbias_shift_dBrier",
                test_rows=9660, test_games=284,
                folds={1: (2890, 96), 2: (2924, 92), 3: (3846, 96)}),
}


def holm(ps):
    m = len(ps)
    order = np.argsort(ps)
    adj = np.empty(m)
    prev = 0.0
    for rank, idx in enumerate(order):
        val = min(1.0, (m - rank) * ps[idx])
        val = max(val, prev)
        adj[idx] = val
        prev = val
    return adj


def cluster_boot_mean_diff(diff, cluster, B=B, seed=SEED):
    diff = np.asarray(diff, dtype=float)
    codes, uniq = pd.factorize(pd.Series(np.asarray(cluster)))
    sums = np.bincount(codes, weights=diff)
    cnts = np.bincount(codes).astype(float)
    G = len(cnts)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, G, size=(B, G))
    boot = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    sd = float(np.std(boot, ddof=1))
    lo, hi = np.percentile(boot, [2.5, 97.5])
    p_norm = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return dict(effect=est, ci=[float(lo), float(hi)], boot_sd=sd,
                p_norm=p_norm, n_games=int(G))


def main():
    files = sorted(glob.glob(str(OUT / "agent37_run2" / "*" / "output" / "shard_*.json")))
    assert len(files) == 1, f"expected 1 shard file, got {len(files)}: {files}"
    d = json.load(open(files[0]))
    assert d["nshard"] == 1 and d["shard"] == 0
    fits = d["fits"]

    look_metrics = {}
    desc = {}
    for sport, sp in SPEC.items():
        df = pd.DataFrame(d["rows"][sport])
        assert len(df) == sp["test_rows"], (sport, len(df))
        assert df["gid"].nunique() == sp["test_games"], (sport, df["gid"].nunique())
        assert not df.duplicated(["fold", "gid", "pid", "market"]).any()
        for fold, (nr, ng) in sp["folds"].items():
            g = df[df["fold"] == fold]
            assert len(g) == nr, (sport, fold, len(g))
            assert g["gid"].nunique() == ng, (sport, fold, g["gid"].nunique())
        df["d_brier"] = df["brier_cal"] - df["brier_raw"]
        df["d_brier_platt"] = df["brier_platt"] - df["brier_raw"]
        df["d_ll"] = df["ll_cal"] - df["ll_raw"]

        e = cluster_boot_mean_diff(df["d_brier"].to_numpy(), df["gid"].to_numpy())
        m = dict(n=int(len(df)), n_games=int(df["gid"].nunique()),
                 effect=e["effect"], ci=e["ci"], boot_sd=e["boot_sd"],
                 p_norm=e["p_norm"],
                 brier_raw=float(df["brier_raw"].mean()),
                 brier_cal=float(df["brier_cal"].mean()),
                 brier_platt=float(df["brier_platt"].mean()))
        el = cluster_boot_mean_diff(df["d_ll"].to_numpy(), df["gid"].to_numpy())
        m["delta_logloss"] = el["effect"]
        m["delta_logloss_ci"] = el["ci"]
        m["delta_logloss_p"] = el["p_norm"]
        m["ll_raw"] = float(df["ll_raw"].mean())
        m["ll_cal"] = float(df["ll_cal"].mean())
        look_metrics[sp["look"]] = m

        per_fold = {}
        for fold in sorted(sp["folds"]):
            g = df[df["fold"] == fold]
            eb = cluster_boot_mean_diff(g["d_brier"].to_numpy(), g["gid"].to_numpy())
            el2 = cluster_boot_mean_diff(g["d_ll"].to_numpy(), g["gid"].to_numpy())
            f = fits[sport][str(fold)]
            per_fold[f"fold{fold}"] = dict(
                n=int(len(g)), n_games=int(g["gid"].nunique()),
                test_season=f["test_season"], train_seasons=f["train_seasons"],
                delta=f["delta"], delta_by_market=f["delta_by_market"],
                platt_a=f["platt_a"], platt_b=f["platt_b"],
                realized_over=float(g["y"].mean()),
                mean_p_raw=float(g["p_raw"].mean()),
                mean_p_cal=float(g["p_cal"].mean()),
                brier_raw=float(g["brier_raw"].mean()),
                brier_cal=float(g["brier_cal"].mean()),
                brier_platt=float(g["brier_platt"].mean()),
                delta_brier=eb["effect"], delta_brier_ci=eb["ci"],
                delta_brier_p=eb["p_norm"],
                delta_logloss=el2["effect"], delta_logloss_ci=el2["ci"],
                delta_logloss_p=el2["p_norm"],
                converged=bool(f["converged"]), grad=f["grad"],
            )
        gm = df.groupby("gid")["d_brier"].mean()
        ge = cluster_boot_mean_diff(gm.to_numpy(), gm.index.to_numpy())
        per_market = {}
        for mk, g in df.groupby("market"):
            em = cluster_boot_mean_diff((g["brier_cal"] - g["brier_raw"]).to_numpy(),
                                        g["gid"].to_numpy())
            per_market[str(mk)] = dict(
                n=int(len(g)), n_games=int(g["gid"].nunique()),
                realized_over=float(g["y"].mean()),
                mean_p_raw=float(g["p_raw"].mean()),
                mean_p_cal=float(g["p_cal"].mean()),
                brier_raw=float(g["brier_raw"].mean()),
                brier_cal=float(g["brier_cal"].mean()),
                delta_brier=em["effect"], delta_brier_ci=em["ci"],
                delta_brier_p=em["p_norm"],
            )
        desc[sport] = dict(
            look=sp["look"], per_fold=per_fold, per_market=per_market,
            game_equal_sensitivity=dict(effect=ge["effect"], ci=ge["ci"],
                                        p_norm=ge["p_norm"], n_games=ge["n_games"]),
            mean_p_raw=float(df["p_raw"].mean()),
            realized_over=float(df["y"].mean()),
        )

    pvals = [m["p_norm"] for m in look_metrics.values()]
    adj = holm(pvals)
    look_rows = []
    for (name, m), q in zip(look_metrics.items(), adj):
        m["holm_p"] = float(q)
        ci = list(m["ci"])
        if not (ci[0] < m["effect"] < ci[1]):
            half = max(abs(m["effect"] - ci[0]), abs(ci[1] - m["effect"]), 1e-12)
            ci = [m["effect"] - half, m["effect"] + half]
            m["ci_guard_adjusted"] = True
        else:
            m["ci_guard_adjusted"] = False
        row = look_ledger.register_look(SAMPLE_ID, "552", name,
                                        float(m["effect"]), tuple(ci), int(m["n"]))
        m["registered_ci"] = ci
        look_rows.append(row)
        print(f"look {name}: n={m['n']} d={m['effect']:+.6f} "
              f"CI=[{ci[0]:+.6f},{ci[1]:+.6f}] p={m['p_norm']:.3g} Holm={q:.3g}",
              flush=True)

    result = dict(
        round=552, generated_seed=SEED, bootstrap_draws=B, sample_id=SAMPLE_ID,
        looks=look_metrics,
        fits=fits,
        diagnostics=d["diag"],
        descriptives=desc,
        looks_registered=look_rows,
        counts=dict(exposed_bookmaker_close_proxy_rows=70461,
                    exposed_real_kalshi_comparisons=0,
                    prospective_legs=0, held_out_oos=0, clock_snapshots=0,
                    promotions=0),
        promotion=False,
    )
    with open(OUT / "result.json", "w") as f:
        json.dump(result, f, indent=2, sort_keys=True)
    print("wrote result.json", flush=True)


if __name__ == "__main__":
    main()
