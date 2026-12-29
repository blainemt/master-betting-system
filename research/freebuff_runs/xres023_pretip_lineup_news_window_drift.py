#!/usr/bin/env python3
"""XRES-023: pre-tip lineup/news window price drift (research only; all inputs read-only).

PREREGISTERED DESIGN (fixed in this header before any test-season scoring was run)
- Universe: fbq137 consensus export (sport NBA or NHL; seasons 2023-24..2026-27; snapshot n_books>=2;
  2026-11-28/29 excluded). One prop-line = (sport, season, event_id, pkey, market, line).
- PRE snapshot (entry price, p_pre): snapshot with mtt>=60 min and smallest mtt (latest pre-window price).
- LATE snapshot (closest to tip, p_late): snapshot with mtt<60 and smallest mtt. Used ONLY for the drift
  test and the non-tradeable late-price reference; never as a model input.
- Prior-only model m (features fixed before tip, from fs_* files):
    NBA  m  = 1 - Phi((line - mean_stat)/max(sd_stat,0.5))   (fs_nba_base)
    NBA  m2 = prior_over_main (empirical share of prior games over line)   (fs_nba_base)
    NHL  m  = 1 - PoissonCDF(floor(line); mu), mu = rate60_prior * toi_prior/60
            rate60_prior = sog_rate60_prior (shots) or point_rate60_prior (points)  (fs_nhl_contracts_features)
- Rows are identical across variants: a row is in the universe only if every model input for its sport exists.
- BASELINE (frozen, no model): p = p_pre.
- CHALLENGER C1 (primary, both sports): p = p_pre + g*(m - p_pre); g in {0,0.05,...,1} chosen per sport per
  fold by minimum training-season log-loss (training seasons only).
- CHALLENGER C2 (secondary, NBA only): same as C1 with m2.
- DRIFT H1 (descriptive test of the hypothesis): on paired rows (p_late present), OLS slope of
  (p_late - p_pre) on (m - p_pre); slope>0 means the last hour moves prices toward the prior-only model.
- FOLDS: NBA F1 train 2023-24 -> test 2024-25; NBA F2 train 2023-24,2024-25 -> test 2025-26;
  NBA F3 not available (no NBA 2026-27 rows in fbq137). NHL F1/F2 as NBA; NHL F3 train 2023-24..2025-26 ->
  test 2026-27 YTD (fbq137 2026-27 rows are Oct 7-20 2026). Zero gid overlap and train<test dates are asserted.
- SCORES: Brier and log-loss in the over frame (identical to side-of-bet frame). Paired difference =
  challenger - baseline (negative = challenger better). Game-clustered and date-clustered bootstrap
  (B=2000, seed 20261221) on the per-row paired difference. Conservative p = max(game, date) one-sided.
- MULTIPLICITY: BH and Holm over all tests in this file (C1 slices x 2 metrics, C2 slices x 2 metrics, drift slices).
- GATE: DEPLOYABLE FIX requires C1 to improve Brier and log-loss in every fold (ALL F1/F2/F3) and pooled, with
  both cluster CI upper bounds < 0 and BH q <= 0.05. EDGE additionally requires executable Kalshi asks with a
  pre-tip timestamp; none exist in the local data, so EDGE is structurally unavailable and is reported as such.
- ROI: frozen_evaluator.py CLI on canonical side-of-bet tables (sportsbook proxy prices, exact taker fee).
  ROI here is descriptive only; proxy prices can never earn EDGE.
"""
import json
import math
import os
import subprocess
import sys

import numpy as np
import pandas as pd
from scipy import stats

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(HERE, "xres023_work")
CSV = os.path.join(HERE, "fbq137_book_time_to_tip_calibration_consensus_export.csv")
FS_NBA = os.path.join(HERE, "fs_nba_base.parquet")
FS_NHL = os.path.join(HERE, "fs_nhl_contracts_features.parquet")
ESS = os.path.join(HERE, "ess001_trades.parquet")
OUT_JSON = os.path.join(HERE, "xres023_pretip_lineup_news_window_drift.json")
OUT_PREDS = os.path.join(HERE, "xres023_pretip_lineup_news_window_drift_preds.csv")
EVAL = os.path.join(HERE, "frozen_evaluator.py")
BLIND = os.path.join(HERE, "blind_recompute.py")
STUDY = "XRES-023"
EXCL = {"2026-11-28", "2026-11-29"}
B = 2000
SEED = 20261221
G = np.round(np.arange(0.0, 1.0 + 1e-9, 0.05), 2)
FOLDS = {
    "NBA": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26")],
    "NHL": [("F1", ["2023-24"], "2024-25"), ("F2", ["2023-24", "2024-25"], "2025-26"),
            ("F3", ["2023-24", "2024-25", "2025-26"], "2026-27")],
}
CLIP = 1e-4
MIN_TRAIN = 50  # preregistered: folds with fewer training rows are NOT_RUN


def clip(p):
    return np.clip(p, 0.005, 0.995)


def build_panel():
    cols = ["sport", "season", "event_id", "gid", "date", "market", "pkey", "line_r", "mtt", "n_books", "p", "outcome"]
    c = pd.read_csv(CSV, usecols=cols)
    c = c[c.sport.isin(["NBA", "NHL"]) & (c.n_books >= 2) & (~c.date.isin(EXCL))].copy()
    c["pkey"] = c.pkey.astype(str).str.lower().str.strip()
    c["lkey"] = c.line_r.round(2)
    key = ["sport", "season", "event_id", "pkey", "market", "lkey"]
    pre = c[c.mtt >= 60].sort_values("mtt").drop_duplicates(key)
    late = c[c.mtt < 60].sort_values("mtt").drop_duplicates(key)
    pre = pre.rename(columns={"p": "p_pre", "mtt": "mtt_pre"})
    late = late[key + ["p", "mtt"]].rename(columns={"p": "p_late", "mtt": "mtt_late"})
    panel = pre.merge(late, on=key, how="left")
    panel = panel.rename(columns={"outcome": "y", "line_r": "line"})
    panel["line"] = panel["lkey"]
    # NBA prior-only model inputs
    nba = pd.read_parquet(FS_NBA, columns=["event_id", "player", "market", "line", "mean_stat", "sd_stat", "prior_over_main"])
    nba["pkey"] = nba.player.astype(str).str.lower().str.strip()
    nba["lkey"] = nba.line.round(2)
    nba = nba.drop_duplicates(["event_id", "pkey", "market", "lkey"])[["event_id", "pkey", "market", "lkey", "mean_stat", "sd_stat", "prior_over_main"]]
    nhl = pd.read_parquet(FS_NHL, columns=["event_id", "player", "market", "line", "toi_prior", "sog_rate60_prior", "point_rate60_prior"])
    nhl["pkey"] = nhl.player.astype(str).str.lower().str.strip()
    nhl["lkey"] = nhl.line.round(2)
    nhl = nhl.drop_duplicates(["event_id", "pkey", "market", "lkey"])[["event_id", "pkey", "market", "lkey", "toi_prior", "sog_rate60_prior", "point_rate60_prior"]]
    p_nba = panel[panel.sport == "NBA"].merge(nba, on=["event_id", "pkey", "market", "lkey"], how="left")
    p_nhl = panel[panel.sport == "NHL"].merge(nhl, on=["event_id", "pkey", "market", "lkey"], how="left")
    p_nba["m"] = clip(1 - stats.norm.cdf((p_nba.line - p_nba.mean_stat) / np.maximum(p_nba.sd_stat, 0.5)))
    p_nba["m2"] = clip(p_nba.prior_over_main)
    rate = np.where(p_nhl.market == "player_shots_on_goal", p_nhl.sog_rate60_prior, p_nhl.point_rate60_prior)
    mu = rate * p_nhl.toi_prior / 60.0
    p_nhl["m"] = clip(1 - stats.poisson.cdf(np.floor(p_nhl.line), mu))
    p_nhl["m2"] = np.nan
    out = pd.concat([p_nba, p_nhl], ignore_index=True)
    out = out[out.p_pre.notna() & out.m.notna() & out.y.notna()].copy()
    out["date"] = out.date.astype(str)
    out["gid"] = out.gid.astype(str)
    # identical rows across variants: NBA needs m2 too
    keep = (out.sport == "NHL") | out.m2.notna()
    out = out[keep].copy()
    out["y"] = out.y.astype(int)
    out["p_pre"] = out.p_pre.astype(float)
    return out.reset_index(drop=True)


def bce(p, y):
    q = np.clip(p, CLIP, 1 - CLIP)
    return -(y * np.log(q) + (1 - y) * np.log(1 - q))


def fit_g(p, m, y):
    best = None
    for g in G:
        ll = float(np.mean(bce(clip(p + g * (m - p)), y)))
        if best is None or ll < best[1] - 1e-15:
            best = (float(g), ll)
    return best[0]


def cluster_boot(d, cl, rng, ratio_fn=None):
    codes, uniq = pd.factorize(cl)
    k = len(uniq)
    sums = np.bincount(codes, weights=d, minlength=k)
    cnts = np.bincount(codes, minlength=k).astype(float)
    idx = rng.integers(0, k, size=(B, k))
    return sums[idx].sum(1) / np.maximum(cnts[idx].sum(1), 1.0)


def paired_stats(d, gid, date, rng):
    mean = float(np.mean(d))
    bg = cluster_boot(d, gid, rng)
    bd = cluster_boot(d, date, rng)
    ci_g = np.percentile(bg, [2.5, 97.5])
    ci_d = np.percentile(bd, [2.5, 97.5])
    p_g = float(np.mean(bg >= 0))
    p_d = float(np.mean(bd >= 0))
    return {"n": int(len(d)), "mean_diff": mean, "game_ci": [float(ci_g[0]), float(ci_g[1])],
            "date_ci": [float(ci_d[0]), float(ci_d[1])], "p_game": p_g, "p_date": p_d,
            "p_conservative": max(p_g, p_d)}


def slope_boot(x, dlt, gid, date, rng):
    """Cluster bootstrap of OLS slope of dlt on x (with intercept) using cluster sums."""
    out = {}
    for name, cl in (("game", gid), ("date", date)):
        codes, uniq = pd.factorize(cl)
        k = len(uniq)
        S = {}
        for nm, v in (("n", np.ones_like(x)), ("x", x), ("d", dlt), ("xx", x * x), ("xd", x * dlt)):
            S[nm] = np.bincount(codes, weights=v, minlength=k)
        idx = rng.integers(0, k, size=(B, k))
        n = S["n"][idx].sum(1); sx = S["x"][idx].sum(1); sd = S["d"][idx].sum(1)
        sxx = S["xx"][idx].sum(1); sxd = S["xd"][idx].sum(1)
        den = n * sxx - sx * sx
        slope = np.where(np.abs(den) > 1e-12, (n * sxd - sx * sd) / np.where(np.abs(den) > 1e-12, den, 1.0), np.nan)
        out[name] = slope
    return out


def drift_stats(x, dlt, gid, date, rng):
    n = len(x)
    if n < 3 or np.var(x) < 1e-12:
        return {"n": int(n), "slope": None, "note": "insufficient variation"}
    X = np.column_stack([np.ones(n), x])
    beta = np.linalg.lstsq(X, dlt, rcond=None)[0]
    bs = slope_boot(x, dlt, gid, date, rng)
    sg = bs["game"][np.isfinite(bs["game"])]
    sd_ = bs["date"][np.isfinite(bs["date"])]
    p_g = float(np.mean(sg <= 0)); p_d = float(np.mean(sd_ <= 0))
    return {"n": int(n), "slope": float(beta[1]), "intercept": float(beta[0]),
            "game_ci": [float(np.percentile(sg, 2.5)), float(np.percentile(sg, 97.5))],
            "date_ci": [float(np.percentile(sd_, 2.5)), float(np.percentile(sd_, 97.5))],
            "p_game_le0": p_g, "p_date_le0": p_d, "p_conservative": max(p_g, p_d)}


def bh(pvals):
    p = np.asarray(pvals, float); m = len(p)
    o = np.argsort(p); q = np.empty(m); prev = 1.0
    for rank in range(m, 0, -1):
        i = o[rank - 1]
        prev = min(prev, p[i] * m / rank)
        q[i] = prev
    return q


def holm(pvals):
    p = np.asarray(pvals, float); m = len(p)
    o = np.argsort(p); h = np.empty(m); prev = 0.0
    for rank, i in enumerate(o):
        prev = max(prev, min(1.0, (m - rank) * p[i]))
        h[i] = prev
    return h


def side_frame(df, p_chal):
    """Canonical side-of-bet table. Over-side when p_chal >= p_pre (baseline is always over)."""
    over = p_chal >= df.p_pre.values
    p_pre = df.p_pre.values
    return pd.DataFrame({
        "outcome": np.where(over, df.y.values, 1 - df.y.values).astype(int),
        "date": df.date.values, "gid": df.gid.values,
        "p_market": np.where(over, p_pre, 1 - p_pre),
        "p_model": np.where(over, p_chal, 1 - p_chal),
        "sport": df.sport.values, "split": df.fold.values,
    })


def run_eval(path, variant, status="discard"):
    res = subprocess.run([sys.executable, EVAL, "eval", "--preds", path, "--study-id", STUDY,
                          "--variant-id", variant, "--status", status, "--family", "xres023_pretip_drift",
                          "--bootstrap", "2000", "--out", path + ".metrics.json"],
                         capture_output=True, text=True, cwd=HERE)
    if res.returncode != 0:
        raise RuntimeError(f"evaluator failed for {variant}: {res.stderr[-800:]}")
    with open(path + ".metrics.json") as f:
        m = json.load(f)
    os.remove(path + ".metrics.json")
    return m


def main():
    os.makedirs(WORK, exist_ok=True)
    rng = np.random.default_rng(SEED)
    panel = build_panel()
    panel["fold"] = ""
    panel["train"] = False
    fold_meta = {}
    results = {"C1": {}, "C2": {}, "DRIFT": {}}
    rows_all = []
    base_loss_all = {}
    for sport, flist in FOLDS.items():
        sp = panel[panel.sport == sport].copy()
        for fname, train_seasons, test_season in flist:
            tr = sp[sp.season.isin(train_seasons)]
            te = sp[sp.season == test_season].copy()
            if len(te) == 0:
                fold_meta[f"{sport}_{fname}"] = {"status": "NOT_RUN", "reason": "no test rows"}
                continue
            if len(tr) < MIN_TRAIN:
                fold_meta[f"{sport}_{fname}"] = {"status": "NOT_RUN", "reason": f"train rows {len(tr)} < {MIN_TRAIN} (pre-window snapshots absent in training seasons)",
                                                 "n_train": int(len(tr)), "n_test": int(len(te)), "train_seasons": train_seasons, "test_season": test_season}
                continue
            gid_overlap = len(set(tr.gid) & set(te.gid))
            chron = bool(tr.date.max() < te.date.min())
            assert gid_overlap == 0 and chron, (sport, fname)
            g1 = fit_g(tr.p_pre.values, tr.m.values, tr.y.values)
            c1 = clip(te.p_pre.values + g1 * (te.m.values - te.p_pre.values))
            te["p_base"] = te.p_pre.values
            te["p_c1"] = c1
            te["g_c1"] = g1
            fold_meta[f"{sport}_{fname}"] = {"train_seasons": train_seasons, "test_season": test_season,
                                            "n_train": int(len(tr)), "n_test": int(len(te)),
                                            "n_test_paired_late": int(te.p_late.notna().sum()),
                                            "gid_overlap": gid_overlap, "train_before_test": chron,
                                            "g_c1": g1, "train_date_max": tr.date.max(), "test_date_min": te.date.min(),
                                            "test_date_max": te.date.max()}
            if sport == "NBA":
                g2 = fit_g(tr.p_pre.values, tr.m2.values, tr.y.values)
                te["p_c2"] = clip(te.p_pre.values + g2 * (te.m2.values - te.p_pre.values))
                fold_meta[f"{sport}_{fname}"]["g_c2"] = g2
            te["fold"] = fname
            rows_all.append(te)
    test = pd.concat(rows_all, ignore_index=True)
    test["p_c2"] = test.get("p_c2", pd.Series(np.nan, index=test.index))
    # slices
    slices = [("NBA", "F1"), ("NBA", "F2"), ("NBA", "POOLED"), ("NHL", "F1"), ("NHL", "F2"), ("NHL", "F3"),
              ("NHL", "POOLED"), ("ALL", "F1"), ("ALL", "F2"), ("ALL", "F3"), ("ALL", "POOLED")]

    def sl(df, sport, fold):
        m = np.ones(len(df), bool)
        if sport != "ALL":
            m &= (df.sport == sport).values
        if fold != "POOLED":
            m &= (df.fold == fold).values
        return df[m]

    tests = []
    for variant in ("C1", "C2"):
        for sport, fold in slices:
            s = sl(test, sport, fold)
            if variant == "C2":
                if sport not in ("NBA",) or fold not in ("F1", "F2", "POOLED"):
                    continue
            if len(s) == 0:
                continue
            pc = s["p_c1"].values if variant == "C1" else s["p_c2"].values
            for metric in ("brier", "logloss"):
                if metric == "brier":
                    d = (pc - s.y.values) ** 2 - (s.p_base.values - s.y.values) ** 2
                else:
                    d = bce(pc, s.y.values) - bce(s.p_base.values, s.y.values)
                st = paired_stats(d, s.gid.values, s.date.values, rng)
                st.update({"variant": variant, "sport": sport, "fold": fold, "metric": metric})
                st["improves_all_ci"] = bool(st["game_ci"][1] < 0 and st["date_ci"][1] < 0)
                tests.append(st)
    # drift H1
    drift_tests = []
    for sport, fold in slices:
        s = sl(test, sport, fold)
        s = s[s.p_late.notna()]
        if len(s) == 0:
            continue
        x = (s.m.values - s.p_pre.values)
        dl = (s.p_late.values - s.p_pre.values)
        st = drift_stats(x, dl, s.gid.values, s.date.values, rng)
        st.update({"sport": sport, "fold": fold, "variant": "DRIFT_H1", "metric": "slope_toward_model"})
        # CONTROL (added after the first run): permute m within the slice. Any slope here is mechanical
        # (shared -p_pre term / pre-window noise), not information about the model.
        perm = rng.permutation(s.m.values)
        pl = drift_stats(perm - s.p_pre.values, dl, s.gid.values, s.date.values, rng)
        st["placebo_slope_permuted_m"] = pl.get("slope")
        st["placebo_game_ci"] = pl.get("game_ci")
        st["placebo_date_ci"] = pl.get("date_ci")
        drift_tests.append(st)
    # late-price reference (not tradeable): Brier of p_late vs baseline on paired rows
    late_ref = []
    for sport, fold in slices:
        s = sl(test, sport, fold)
        s = s[s.p_late.notna()]
        if len(s) == 0:
            continue
        d = (s.p_late.values - s.y.values) ** 2 - (s.p_pre.values - s.y.values) ** 2
        st = paired_stats(d, s.gid.values, s.date.values, rng)
        st.update({"sport": sport, "fold": fold, "variant": "LATE_REF_not_tradeable", "metric": "brier"})
        late_ref.append(st)
    # multiplicity over all inferential tests (conservative p)
    fam = tests + drift_tests
    pv = [t["p_conservative"] for t in fam]
    q = bh(pv); h = holm(pv)
    for t, qq, hh in zip(fam, q, h):
        t["bh_q"] = float(qq); t["holm_p"] = float(hh)
    # canonical evaluator tables (side-of-bet frame, sportsbook proxy prices)
    test["fold"] = test.fold.astype(str)
    eval_rows = {}
    for sport in ("NBA", "NHL", "ALL"):
        s = test if sport == "ALL" else test[test.sport == sport]
        eval_rows[f"BASE_{sport}"] = side_frame(s, s.p_base.values)
        eval_rows[f"C1_{sport}"] = side_frame(s, s.p_c1.values)
    s_nba = test[test.sport == "NBA"]
    eval_rows["C2_NBA"] = side_frame(s_nba, s_nba.p_c2.values)
    eval_metrics = {}
    reuse = "--reuse-eval" in sys.argv
    if reuse:
        # re-run without appending duplicate rows to the append-only evaluator log: reuse the first run's metrics
        with open(OUT_JSON) as f:
            eval_metrics = json.load(f)["evaluator"]
    else:
        for name, df in eval_rows.items():
            path = os.path.join(WORK, f"{name}.csv")
            df[["outcome", "date", "gid", "p_market", "p_model"]].to_csv(path, index=False)
            eval_metrics[name] = run_eval(path, name)
    # headline canonical file (C1 pooled ALL test rows), exact five columns
    eval_rows["C1_ALL"][["outcome", "date", "gid", "p_market", "p_model"]].to_csv(OUT_PREDS, index=False)
    # blind recompute on headline claim (claim numbers from the C1_ALL evaluator output)
    claim_path = os.path.join(WORK, "headline_claim.json")
    with open(claim_path, "w") as f:
        # scalar metrics only (calibration_bins lists are not claims)
        json.dump({"metrics": {k: v for k, v in eval_metrics["C1_ALL"]["metrics"].items() if isinstance(v, (int, float))}}, f)
    blind = subprocess.run([sys.executable, BLIND, "--preds", OUT_PREDS, "--claimed", claim_path, "--json"],
                           capture_output=True, text=True, cwd=HERE)
    try:
        blind_out = json.loads(blind.stdout)
    except Exception:
        blind_out = {"raw_stdout": blind.stdout[-800:], "raw_stderr": blind.stderr[-800:]}
    blind_out["exit_code"] = blind.returncode
    # ESS001 descriptive: transaction prints (not asks), per ticker-side early vs late windows
    ess = {}
    try:
        e = pd.read_parquet(ESS, columns=["series", "ticker", "side", "minutes_to_close", "p_taker"])
        e = e[e.series.astype(str).str.match(r"^KX(NBA|NHL)")]
        e["win"] = np.where(e.minutes_to_close >= 60, "early", "late")
        g = e.groupby(["series", "ticker", "side", "win"]).p_taker.mean().unstack("win").dropna().reset_index()
        g["drift"] = g["late"] - g["early"]
        by = {}
        for s_, x in g.groupby("series"):
            by[s_] = {"n": int(len(x)), "mean_late_minus_early": float(x["drift"].mean())}
        ess = {"n_ticker_side_with_both_windows": int(len(g)), "by_series": by,
               "mean_late_minus_early_all": float(g["drift"].mean()) if len(g) else None,
               "note": "Kalshi transaction prints (p_taker), not timestamped asks; descriptive only; no gate role."}
    except Exception as ex:  # pragma: no cover
        ess = {"error": str(ex)[:200]}
    out = {
        "study_id": STUDY,
        "design": "see module docstring (preregistered)",
        "n_universe_rows": int(len(panel)),
        "n_test_rows": int(len(test)),
        "bootstrap_draws": B, "seed": SEED,
        "folds": fold_meta,
        "tests": tests,
        "drift_tests": drift_tests,
        "late_reference_not_tradeable": late_ref,
        "evaluator": eval_metrics,
        "blind_recompute_headline": blind_out,
        "ess001_descriptive": ess,
        "headline_slice": "C1_ALL pooled test rows (NBA F1,F2 + NHL F1,F2,F3)",
    }
    with open(OUT_JSON, "w") as f:
        json.dump(out, f, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    # cleanup intermediate prediction dumps (keep headline canonical CSV)
    for name in eval_rows:
        p = os.path.join(WORK, f"{name}.csv")
        if os.path.exists(p):
            os.remove(p)
    if os.path.exists(claim_path):
        os.remove(claim_path)
    try:
        os.rmdir(WORK)
    except OSError:
        pass
    print(json.dumps({"n_test": len(test), "tests": [(t["variant"], t["sport"], t["fold"], t["metric"], round(t["mean_diff"], 6), round(t["bh_q"], 4)) for t in tests],
                      "drift": [(t["sport"], t["fold"], t.get("slope"), t.get("p_conservative")) for t in drift_tests]}, default=str, indent=1))


if __name__ == "__main__":
    main()
