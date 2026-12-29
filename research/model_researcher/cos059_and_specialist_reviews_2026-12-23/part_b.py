from audit_common import *
from audit_common import ROOT, HERE
import numpy as np, pandas as pd

# ============================================================================
# PART B: NCAAB C1-C4
# ============================================================================
MAJ = {2.0, 4.0, 7.0, 8.0, 23.0}


def add_ctx(T):
    hc = T["home_conference"].astype(float); ac = T["away_conference"].astype(float)
    hm = hc.isin(MAJ); am = ac.isin(MAJ)
    T["MAJ"] = np.where(hm & ~am & ac.notna(), 1.0, np.where(am & ~hm & hc.notna(), -1.0, 0.0))
    T["D1x_sign"] = np.where(hc.isna() & ac.notna(), -1.0, np.where(ac.isna() & hc.notna(), 1.0, 0.0))
    T["D1x"] = (T["D1x_sign"] != 0).astype(float)
    T["NEU"] = T["neutral"].astype(float)
    T["early"] = (T["min_games"] < 5).astype(float)
    return T


def ridge(X, y, lam):
    X = np.asarray(X, float); y = np.asarray(y, float)
    Xm = X[:, 1:].mean(0); Xs = X[:, 1:].std(0) + 1e-9
    Z = np.c_[np.ones(len(X)), (X[:, 1:] - Xm) / Xs]
    P = np.eye(Z.shape[1]) * lam; P[0, 0] = 0
    b = np.linalg.solve(Z.T @ Z + P, Z.T @ y)
    # back to raw scale
    coef = np.zeros_like(b); coef[1:] = b[1:] / Xs; coef[0] = b[0] - np.sum(b[1:] * Xm / Xs)
    return coef


def choose_lam(X, y, dates):
    # inner chronological split: last 20% of training dates as validation
    ud = np.sort(np.unique(dates)); cut = ud[int(len(ud) * 0.8)] if len(ud) > 5 else ud[-1]
    tr = dates < cut; va = ~tr
    if tr.sum() < 50 or va.sum() < 20:
        return 1.0
    best = (1e18, 1.0)
    for lam in [0.1, 1.0, 10.0, 100.0, 1000.0]:
        c = ridge(X[tr], y[tr], lam)
        e = np.mean((y[va] - X[va] @ c) ** 2)
        if e < best[0] - 1e-12:
            best = (e, lam)
    return best[1]


def design_c1_margin(T, mu, anc):
    return np.c_[np.ones(len(T)), mu - anc, T["MAJ"], T["NEU"], T["D1x_sign"], T["early"]]


def design_c1_total(T, mu, anc):
    return np.c_[np.ones(len(T)), mu - anc, T["NEU"], T["D1x"], T["early"], T["coaching_pace"].fillna(0.0)]


def design_c2_margin(T, mu):
    return np.c_[np.ones(len(T)), mu, T["MAJ"], T["NEU"], T["D1x_sign"]]


def design_c2_total(T, mu):
    return np.c_[np.ones(len(T)), mu, T["NEU"], T["D1x"], T["coaching_pace"].fillna(0.0)]


def load_multiseason():
    f = pd.read_parquet(ROOT / "research/ncaab/capture/forecast_scratch/features.parquet"); f["game_id"] = f["game_id"].astype(str)
    c = pd.read_parquet(ROOT / "data/cbb/closing_lines.parquet"); c["game_id"] = c["game_id"].astype(str)
    cp = pd.read_parquet(ROOT / "research/ncaab/coaching_pace_look/factor_frame_ext.parquet", columns=["game_id", "coaching_pace"]); cp["game_id"] = cp["game_id"].astype(str)
    m = f.merge(c[["game_id", "home_spread", "total", "home_ml", "away_ml"]], on="game_id", how="left").merge(cp.drop_duplicates("game_id"), on="game_id", how="left")
    m = m[m["final"].astype(bool) & m["home_score"].notna()].copy()
    m["margin"] = m["home_score"] - m["away_score"]; m["tot"] = m["home_score"] + m["away_score"]
    m["start"] = pd.to_datetime(m["start_utc"], utc=True)
    m["date"] = m["start"].dt.tz_convert("America/Los_Angeles").dt.strftime("%Y-%m-%d")
    rows = []
    for s in [2024, 2025, 2026, 2027]:
        tr = m[m["season"] < s]
        bm = np.polyfit(tr["raw_margin"], tr["margin"], 1); bt = np.polyfit(tr["raw_total"], tr["tot"], 1)
        te = m[m["season"] == s].copy()
        te["mu_m"] = np.polyval(bm, te["raw_margin"]); te["mu_t"] = np.polyval(bt, te["raw_total"])
        rows.append(te)
    T = pd.concat(rows)
    T = T[np.isfinite(T["home_spread"]) & np.isfinite(T["total"])].copy()
    T = T[~T["date"].str[-5:].isin(["11-28", "11-29"])]
    T["anc_m"] = -T["home_spread"]; T["anc_t"] = T["total"]
    def imp(x):
        x = pd.to_numeric(x, errors="coerce")
        return np.where(x < 0, -x / (-x + 100.0), 100.0 / (x + 100.0))
    ih = imp(T["home_ml"]); ia = imp(T["away_ml"])
    T["ml_novig"] = ih / (ih + ia)
    return add_ctx(T)


def part_b_multiseason():
    from model import gt_probability
    T = load_multiseason()
    out = {"note": "Proxy market = sportsbook close (not Kalshi). Official-model proxy mean = raw forecast linearly calibrated on strictly earlier seasons. Weekly (Monday) refit within each test season on strictly earlier games.",
           "folds": {}}
    T["week"] = pd.to_datetime(T["date"]).dt.to_period("W-SUN").dt.start_time.dt.strftime("%Y-%m-%d")
    for s in [2025, 2026, 2027]:
        te_all = T[(T["season"] == s) & (T["start"] < pd.Timestamp("2026-11-28", tz="UTC"))]
        preds = []
        for wk, te in te_all.groupby("week"):
            tr = T[(T["start"] < pd.to_datetime(wk).tz_localize("America/Los_Angeles").tz_convert("UTC")) & (T["season"] >= 2024)]
            if len(tr) < 500:
                continue
            te = te.copy()
            for tgt, mu, anc, act, d1, d2 in [("m", "mu_m", "anc_m", "margin", design_c1_margin, design_c2_margin),
                                              ("t", "mu_t", "anc_t", "tot", design_c1_total, design_c2_total)]:
                X1 = d1(tr, tr[mu].to_numpy(), tr[anc].to_numpy()); y1 = (tr[act] - tr[anc]).to_numpy()
                lam1 = choose_lam(X1, y1, tr["date"].to_numpy())
                c1 = ridge(X1, y1, lam1)
                te["c1_" + tgt] = te[anc].to_numpy() + d1(te, te[mu].to_numpy(), te[anc].to_numpy()) @ c1
                X2 = d2(tr, tr[mu].to_numpy()); y2 = tr[act].to_numpy()
                lam2 = choose_lam(X2, y2, tr["date"].to_numpy())
                c2 = ridge(X2, y2, lam2)
                te["c2_" + tgt] = d2(te, te[mu].to_numpy()) @ c2
                # residual SD from training residuals
                r1 = y1 - X1 @ c1; r2 = y2 - X2 @ c2
                te["sd1_" + tgt] = float(np.std(r1)); te["sd2_" + tgt] = float(np.std(r2))
                if tgt == "m":
                    te["b_model_resid_coef"] = float(c1[1])
                else:
                    te["b_model_resid_coef_t"] = float(c1[1])
            sd_m0 = float(np.std(tr["margin"] - tr["mu_m"])); sd_t0 = float(np.std(tr["tot"] - tr["mu_t"]))
            te["sd0_m"] = sd_m0; te["sd0_t"] = sd_t0
            preds.append(te)
        P = pd.concat(preds)
        g = P["gid"] if "gid" in P else P["game_id"]
        fold = {"n_games": int(len(P)), "weeks": int(P["week"].nunique()),
                "b_model_resid_margin_range": [float(P["b_model_resid_coef"].min()), float(P["b_model_resid_coef"].max())],
                "b_model_resid_total_range": [float(P["b_model_resid_coef_t"].min()), float(P["b_model_resid_coef_t"].max())]}
        for tgt, act in [("m", "margin"), ("t", "tot")]:
            base_mu = P["mu_" + tgt]; anc = P["anc_" + tgt]
            fold["mae_" + tgt] = {k: float(np.mean(np.abs(P[act] - v))) for k, v in
                                  [("model", base_mu), ("market_close", anc), ("C1", P["c1_" + tgt]), ("C2", P["c2_" + tgt])]}
            for k, v in [("C1_minus_market", P["c1_" + tgt]), ("C2_minus_model", P["c2_" + tgt]), ("model_minus_market", base_mu)]:
                ref = anc if k != "C2_minus_model" else base_mu
                d = np.abs(P[act] - v) - np.abs(P[act] - ref)
                fold["dmae_" + tgt + "_" + k] = boot_mean(d.to_numpy(), P["game_id"].to_numpy())
            X = np.c_[np.ones(len(P)), base_mu, anc]
            b = np.linalg.lstsq(X, P[act].to_numpy(), rcond=None)[0]
            fold["encompassing_" + tgt] = {"b_model": float(b[1]), "b_market": float(b[2])}
        # binary: home win, home covers close spread, total over close
        hw = (P["margin"] > 0).astype(float).to_numpy()
        probs = {
            "model": gt_probability(P["mu_m"].to_numpy(), P["sd0_m"].to_numpy(), 0, no_ties=True),
            "market_close_normal": gt_probability(P["anc_m"].to_numpy(), P["sd0_m"].to_numpy(), 0, no_ties=True),
            "market_close_novig_ml": P["ml_novig"].to_numpy(),
            "C1": gt_probability(P["c1_m"].to_numpy(), P["sd1_m"].to_numpy(), 0, no_ties=True),
            "C2": gt_probability(P["c2_m"].to_numpy(), P["sd2_m"].to_numpy(), 0, no_ties=True),
        }
        fold["home_win_brier"] = {k: float(np.nanmean((v - hw) ** 2)) for k, v in probs.items()}
        ok = np.isfinite(probs["market_close_novig_ml"])
        fold["home_win_d_brier_C1_minus_novig"] = boot_mean(((probs["C1"] - hw) ** 2 - (probs["market_close_novig_ml"] - hw) ** 2)[ok], P["game_id"].to_numpy()[ok])
        fold["home_win_d_brier_model_minus_novig"] = boot_mean(((probs["model"] - hw) ** 2 - (probs["market_close_novig_ml"] - hw) ** 2)[ok], P["game_id"].to_numpy()[ok])
        # ATS / totals at closing line (push excluded)
        ats = P[P["margin"] != -P["home_spread"]]
        y_cov = (ats["margin"] > -ats["home_spread"]).astype(float).to_numpy()
        pa = {"model": gt_probability(ats["mu_m"].to_numpy(), ats["sd0_m"].to_numpy(), -ats["home_spread"].to_numpy()),
              "C1": gt_probability(ats["c1_m"].to_numpy(), ats["sd1_m"].to_numpy(), -ats["home_spread"].to_numpy()),
              "C2": gt_probability(ats["c2_m"].to_numpy(), ats["sd2_m"].to_numpy(), -ats["home_spread"].to_numpy())}
        fold["home_cover_close_brier"] = {**{k: float(np.mean((v - y_cov) ** 2)) for k, v in pa.items()}, "coinflip": float(np.mean((0.5 - y_cov) ** 2))}
        fold["home_cover_d_brier_C1_minus_coinflip"] = boot_mean((pa["C1"] - y_cov) ** 2 - (0.5 - y_cov) ** 2, ats["game_id"].to_numpy())
        tt = P[P["tot"] != P["total"]]
        y_ov = (tt["tot"] > tt["total"]).astype(float).to_numpy()
        pt = {"model": gt_probability(tt["mu_t"].to_numpy(), tt["sd0_t"].to_numpy(), tt["total"].to_numpy()),
              "C1": gt_probability(tt["c1_t"].to_numpy(), tt["sd1_t"].to_numpy(), tt["total"].to_numpy()),
              "C2": gt_probability(tt["c2_t"].to_numpy(), tt["sd2_t"].to_numpy(), tt["total"].to_numpy())}
        fold["over_close_brier"] = {**{k: float(np.mean((v - y_ov) ** 2)) for k, v in pt.items()}, "coinflip": float(np.mean((0.5 - y_ov) ** 2))}
        fold["over_close_d_brier_C1_minus_coinflip"] = boot_mean((pt["C1"] - y_ov) ** 2 - (0.5 - y_ov) ** 2, tt["game_id"].to_numpy())
        maj = P[P["MAJ"] != 0]
        fold["major_vs_nonmajor"] = {"n": int(len(maj)), "model_underrate_major": float(((maj["margin"] - maj["mu_m"]) * maj["MAJ"]).mean()),
                                     "market_underrate_major": float(((maj["margin"] - maj["anc_m"]) * maj["MAJ"]).mean())}
        out["folds"][str(s)] = fold
    return out, T
