"""Round 552 independent verifier: recheck counts, fold arithmetic, delta fit,
Platt fit, row-level scores, pooled effects, bootstrap CIs, Holm, ledger rows
and count markers from the CSV extracts and result.json.

Run locally (light: CSVs are ~6 MB total; no parquet reads).
"""
from __future__ import annotations

import glob
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.special import expit, logit
from scipy import stats as _stats

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "research" / "model_continuous"))
import look_ledger  # noqa: E402

SEED = 20261222
B = 2000
SAMPLE_ID = "closing_novig_overbias_shift_fs_wf_2023_2027"
EPS = 1e-6
FOLDS = {
    "nba": [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"])],
    "nfl": [(1, "2024", ["2023"]), (2, "2025", ["2023", "2024"])],
    "nhl": [(1, "2024-25", ["2023-24"]), (2, "2025-26", ["2023-24", "2024-25"]),
            (3, "2026-27", ["2023-24", "2024-25", "2025-26"])],
}
EXPECT = {
    "nba": dict(rows=73943, games=1297, test_rows=49231, test_games=874,
                markets={"player_assists": 18195, "player_points": 19347,
                         "player_rebounds": 19146, "player_threes": 17255}),
    "nfl": dict(rows=16396, games=561, test_rows=11570, test_games=388,
                markets={"player_receptions": 6406, "player_reception_yds": 6767,
                         "player_rush_yds": 3223}),
    "nhl": dict(rows=12866, games=389, test_rows=9660, test_games=284,
                markets={"player_points": 6870, "player_shots_on_goal": 5996}),
}
LOOKS = {
    "nba": "nba_closing_overbias_shift_dBrier",
    "nfl": "nfl_closing_overbias_shift_dBrier",
    "nhl": "nhl_closing_overbias_shift_dBrier",
}

checks = []


def chk(name, cond, detail=""):
    checks.append(dict(name=name, ok=bool(cond), detail=str(detail)))
    if not cond:
        print("FAIL:", name, detail)


def eta_of(p):
    pc = np.clip(np.asarray(p, float), EPS, 1.0 - EPS)
    return logit(pc)


def indep_fit_shift(p, y):
    eta = eta_of(p)
    yf = np.asarray(y, float)

    def g(d):
        return float(np.sum(expit(eta + d) - yf))

    lo, hi = -3.0, 3.0
    glo, ghi = g(lo), g(hi)
    if glo > 0:
        return lo
    if ghi < 0:
        return hi
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if g(mid) > 0:
            hi = mid
        else:
            lo = mid
        if hi - lo < 1e-13:
            break
    return 0.5 * (lo + hi)


def indep_fit_platt(p, y):
    eta = eta_of(p)
    yf = np.asarray(y, float)
    X = np.column_stack([np.ones_like(eta), eta])
    b = np.array([0.0, 1.0])
    for _ in range(100):
        mu = expit(X @ b)
        w = mu * (1 - mu)
        g = X.T @ (mu - yf)
        H = (X * w[:, None]).T @ X
        step = np.linalg.solve(H, g)
        b = b - step
        if np.max(np.abs(step)) < 1e-12:
            break
    return float(b[0]), float(b[1])


def boot(diff, cluster):
    diff = np.asarray(diff, float)
    codes, _ = pd.factorize(pd.Series(np.asarray(cluster)))
    sums = np.bincount(codes, weights=diff)
    cnts = np.bincount(codes).astype(float)
    G = len(cnts)
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, G, size=(B, G))
    bt = sums[idx].sum(axis=1) / np.maximum(cnts[idx].sum(axis=1), 1e-12)
    est = float(sums.sum() / cnts.sum())
    sd = float(np.std(bt, ddof=1))
    lo, hi = np.percentile(bt, [2.5, 97.5])
    p = float(2 * _stats.norm.sf(abs(est) / sd)) if sd > 0 else 1.0
    return est, [float(lo), float(hi)], sd, p, G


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


def main():
    res = json.load(open(OUT / "result.json"))
    shard_files = sorted(glob.glob(str(OUT / "agent37_run2" / "*" / "output" / "shard_*.json")))
    chk("one_agent37_shard_file", len(shard_files) == 1, shard_files)
    shard = json.load(open(shard_files[0]))
    chk("shard_round_seed", res["generated_seed"] == SEED and res["bootstrap_draws"] == B)
    chk("sample_id", res["sample_id"] == SAMPLE_ID)
    chk("promotion_false", res["promotion"] is False)

    pooled = {}
    rowmap = {}
    for sport in ("nba", "nfl", "nhl"):
        d = pd.read_csv(OUT / f"{sport}_panel.csv", dtype={"gid": str, "pid": str, "season": str, "market": str})
        ex = EXPECT[sport]
        chk(f"{sport}_rows", len(d) == ex["rows"], (len(d), ex["rows"]))
        chk(f"{sport}_games", d["gid"].nunique() == ex["games"], (d["gid"].nunique(), ex["games"]))
        chk(f"{sport}_markets", {k: int(v) for k, v in d["market"].value_counts().items()} == ex["markets"])
        chk(f"{sport}_p_raw_range", bool(((d["p_raw"] > 0) & (d["p_raw"] < 1)).all()))
        chk(f"{sport}_y_binary", set(d["y"].unique()) <= {0, 1})
        chk(f"{sport}_no_null_gid", bool(d["gid"].notna().all()) and bool(d["pid"].notna().all()))
        chk(f"{sport}_key_unique", not d.duplicated(["gid", "pid", "market"]).any())

        # folds
        for fold_id, test_season, train_seasons in FOLDS[sport]:
            train = d[d["season"].isin(train_seasons)]
            test = d[d["season"] == test_season]
            chk(f"{sport}_fold{fold_id}_train_test_gid_disjoint",
                len(set(train["gid"]) & set(test["gid"])) == 0)
            f = res["fits"][sport][str(fold_id)]
            chk(f"{sport}_fold{fold_id}_train_n", f["train_n"] == len(train), (f["train_n"], len(train)))
            chk(f"{sport}_fold{fold_id}_test_n", f["test_n"] == len(test), (f["test_n"], len(test)))
            delta = indep_fit_shift(train["p_raw"].to_numpy(), train["y"].to_numpy())
            chk(f"{sport}_fold{fold_id}_delta_repro", abs(delta - f["delta"]) < 1e-7,
                (delta, f["delta"]))
            chk(f"{sport}_fold{fold_id}_delta_converged", bool(f["converged"]) and abs(f["grad"]) < 1e-8,
                (f["converged"], f["grad"]))
            a, b = indep_fit_platt(train["p_raw"].to_numpy(), train["y"].to_numpy())
            chk(f"{sport}_fold{fold_id}_platt_repro",
                abs(a - f["platt_a"]) < 1e-4 and abs(b - f["platt_b"]) < 1e-4,
                (a, b, f["platt_a"], f["platt_b"]))
            for mk, g in train.groupby("market"):
                dm = indep_fit_shift(g["p_raw"].to_numpy(), g["y"].to_numpy())
                chk(f"{sport}_fold{fold_id}_{mk}_delta_market_repro",
                    abs(dm - f["delta_by_market"][str(mk)]) < 1e-7)
        # row-level reproduction from shard
        rows = pd.DataFrame(shard["rows"][sport])
        chk(f"{sport}_shard_rows", len(rows) == ex["test_rows"], len(rows))
        chk(f"{sport}_shard_games", rows["gid"].nunique() == ex["test_games"], rows["gid"].nunique())
        merged = rows.merge(d, on=["gid", "pid", "market", "season"], suffixes=("", "_csv"))
        chk(f"{sport}_row_join_complete", len(merged) == ex["test_rows"] and not merged.duplicated(["gid", "pid", "market"]).any(), len(merged))
        chk(f"{sport}_row_p_raw_match", float(np.max(np.abs(merged["p_raw"] - merged["p_raw_csv"]))) < 1e-12)
        chk(f"{sport}_row_y_match", (merged["y"].astype(int) == merged["y_csv"].astype(int)).all())
        p_cal_check = np.empty(len(merged))
        for fold_id, _, _ in FOLDS[sport]:
            sel = merged["fold"] == fold_id
            f = res["fits"][sport][str(fold_id)]
            p_cal_check[sel.to_numpy()] = expit(eta_of(merged.loc[sel, "p_raw"].to_numpy()) + f["delta"])
        chk(f"{sport}_row_p_cal_repro", float(np.max(np.abs(p_cal_check - merged["p_cal"].to_numpy()))) < 1e-9)
        b_raw = (merged["p_raw"].to_numpy() - merged["y"].to_numpy()) ** 2
        b_cal = (p_cal_check - merged["y"].to_numpy()) ** 2
        chk(f"{sport}_row_brier_raw_repro", float(np.max(np.abs(b_raw - merged["brier_raw"].to_numpy()))) < 1e-9)
        chk(f"{sport}_row_brier_cal_repro", float(np.max(np.abs(b_cal - merged["brier_cal"].to_numpy()))) < 1e-9)
        d_b = b_cal - b_raw
        est, ci, sd, p_look, G = boot(d_b, merged["gid"].to_numpy())
        look = LOOKS[sport]
        m = res["looks"][look]
        chk(f"{sport}_look_n", m["n"] == ex["test_rows"])
        chk(f"{sport}_look_games", m["n_games"] == ex["test_games"] and G == ex["test_games"])
        chk(f"{sport}_look_effect_repro", abs(m["effect"] - est) < 1e-10, (m["effect"], est))
        chk(f"{sport}_look_ci_repro", abs(m["ci"][0] - ci[0]) < 1e-10 and abs(m["ci"][1] - ci[1]) < 1e-10)
        chk(f"{sport}_look_p_repro", abs(m["p_norm"] - p_look) < 1e-9, (m["p_norm"], p_look))
        chk(f"{sport}_look_brier_means",
            abs(m["brier_raw"] - float(b_raw.mean())) < 1e-12
            and abs(m["brier_cal"] - float(b_cal.mean())) < 1e-12)
        # log-loss
        p = merged["p_raw"].to_numpy()
        y = merged["y"].to_numpy()
        pc = p_cal_check
        l_raw = -(y * np.log(np.clip(p, EPS, 1)) + (1 - y) * np.log(np.clip(1 - p, EPS, 1)))
        l_cal = -(y * np.log(np.clip(pc, EPS, 1)) + (1 - y) * np.log(np.clip(1 - pc, EPS, 1)))
        chk(f"{sport}_look_ll_repro", abs(m["delta_logloss"] - float((l_cal - l_raw).mean())) < 1e-10)
        chk(f"{sport}_look_ll_means",
            abs(m["ll_raw"] - float(l_raw.mean())) < 1e-10
            and abs(m["ll_cal"] - float(l_cal.mean())) < 1e-10)
        # per-fold values
        for fold_id, test_season, _ in FOLDS[sport]:
            g = merged[merged["fold"] == fold_id]
            pf = res["descriptives"][sport]["per_fold"][f"fold{fold_id}"]
            chk(f"{sport}_fold{fold_id}_per_fold_n", pf["n"] == len(g) and pf["test_season"] == test_season)
            e2, ci2, _, p2, _ = boot((g["brier_cal"] - g["brier_raw"]).to_numpy(), g["gid"].to_numpy())
            chk(f"{sport}_fold{fold_id}_per_fold_effect", abs(pf["delta_brier"] - e2) < 1e-10)
            chk(f"{sport}_fold{fold_id}_realized_over",
                abs(pf["realized_over"] - float(g["y"].mean())) < 1e-12)
            chk(f"{sport}_fold{fold_id}_mean_p_raw",
                abs(pf["mean_p_raw"] - float(g["p_raw"].mean())) < 1e-12)
        # per-market
        for mk, g in merged.groupby("market"):
            pm = res["descriptives"][sport]["per_market"][str(mk)]
            chk(f"{sport}_{mk}_n", pm["n"] == len(g))
            chk(f"{sport}_{mk}_realized_over",
                abs(pm["realized_over"] - float(g["y"].mean())) < 1e-12)
            em, _, _, _, _ = boot((g["brier_cal"] - g["brier_raw"]).to_numpy(), g["gid"].to_numpy())
            chk(f"{sport}_{mk}_delta_brier", abs(pm["delta_brier"] - em) < 1e-10)
        # game-equal
        gm = merged.assign(db=merged["brier_cal"] - merged["brier_raw"]).groupby("gid")["db"].mean()
        eg, _, _, _, _ = boot(gm.to_numpy(), gm.index.to_numpy())
        chk(f"{sport}_game_equal_effect",
            abs(res["descriptives"][sport]["game_equal_sensitivity"]["effect"] - eg) < 1e-10)
        pooled[sport] = dict(realized=float(y.mean()), mean_p_raw=float(p.mean()),
                             delta_brier=est, ci=ci, p=p_look)
        rowmap[sport] = (est, p, ex["test_rows"])

    # Holm
    names = [LOOKS[s] for s in ("nba", "nfl", "nhl")]
    ps = [res["looks"][n]["p_norm"] for n in names]
    adj = holm(ps)
    for n, q in zip(names, adj):
        chk(f"holm_{n}", abs(res["looks"][n]["holm_p"] - q) < 1e-12)
    # CI containment and guard flags
    for n in names:
        m = res["looks"][n]
        ci = m["registered_ci"]
        chk(f"ci_contains_effect_{n}", ci[0] < m["effect"] < ci[1] and ci == m["ci"])
        chk(f"ci_guard_flag_false_{n}", m["ci_guard_adjusted"] is False)
    # Ledger
    rows = [r for r in look_ledger._read() if r["sample_id"] == SAMPLE_ID]
    chk("ledger_rows_3", len(rows) == 3, len(rows))
    chk("ledger_closed", look_ledger.is_closed(SAMPLE_ID))
    for n in names:
        r = [x for x in rows if x["variant"] == n]
        chk(f"ledger_row_{n}", len(r) == 1 and r[0]["round"] == "552")
        if r:
            m = res["looks"][n]
            chk(f"ledger_effect_{n}", abs(r[0]["effect"] - m["effect"]) < 1e-12 and r[0]["n"] == m["n"])
            chk(f"ledger_ci_{n}", r[0]["ci"] == m["ci"])
    # Counts markers
    c = res["counts"]
    chk("counts_exposed_rows", c["exposed_bookmaker_close_proxy_rows"] == 70461)
    chk("counts_zero_rk", c["exposed_real_kalshi_comparisons"] == 0)
    chk("counts_zero_prospective", c["prospective_legs"] == 0 and c["held_out_oos"] == 0
        and c["clock_snapshots"] == 0 and c["promotions"] == 0)
    # diagnostics
    for sport in ("nba", "nfl", "nhl"):
        dg = res["diagnostics"][sport]
        chk(f"{sport}_diag_max_grad", dg["max_grad"] < 1e-8, dg["max_grad"])

    out = dict(n_checks=len(checks), n_pass=sum(1 for x in checks if x["ok"]),
               all_pass=all(x["ok"] for x in checks), checks=checks,
               pooled=pooled)
    (OUT / "verification.json").write_text(json.dumps(out, indent=2, sort_keys=True))
    print(f"{out['n_pass']}/{out['n_checks']} checks PASS")
    if not out["all_pass"]:
        sys.exit(1)


if __name__ == "__main__":
    main()
