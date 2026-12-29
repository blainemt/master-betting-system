#!/usr/bin/env python3
"""MR-73: IDEA-381 pre-tip microstructure toxicity, V-379b small-slate x high-total, V-380b book-vs-Kalshi penalty.
PAPER ONLY. All SQLite opened read-only (?mode=ro). No live wiring. Deterministic SEED=20261223, B=2000.
Run: nice -n 15 env OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=2 MKL_NUM_THREADS=2 NUMEXPR_NUM_THREADS=2 python3 run_idea381_batch.py
Part 1 reads p1_dataset.csv produced by build_p1_dataset.py (same folder)."""
import bisect, gc, json, math, os, re, resource, sqlite3, subprocess, sys
from collections import defaultdict
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

SEED = 20261223
B = 2000
ROOT = "/workspace/master-betting"
OUT = os.path.dirname(os.path.abspath(__file__))
SQ = os.path.join(ROOT, "research/line_movement/shadow_logger/shadow_quotes.db")
RES = os.path.join(ROOT, "research/forward_tracker/results.jsonl")
GL = os.path.join(ROOT, "data/game_lines.db")
NBA_CSV = os.path.join(ROOT, "research/model_continuous/idea370_nba_spread_sigma_2026-12-17/data_raw/nba_espn_2023_2026.csv")
NFL_CSV = os.path.join(ROOT, "data/raw/nfl_games.csv")
EPS = 1e-6


def fee_ceil(p):
    return np.ceil(7.0 * p * (1.0 - p) - 1e-9) / 100.0


def fee_exact(p):
    return 0.07 * p * (1.0 - p)


def logit(p):
    p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-x))


def brier(y, p):
    return (np.asarray(y, float) - np.asarray(p, float)) ** 2


def logloss(y, p):
    p = np.clip(np.asarray(p, float), EPS, 1 - EPS)
    y = np.asarray(y, float)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def r5(x):
    if x is None:
        return None
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), 5)
    return x


def clean(o):
    if isinstance(o, dict):
        return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return r5(float(o))
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def cluster_boot(values, clusters, B=B, seed=SEED):
    """Bootstrap the mean of `values` resampling clusters with replacement. Returns mean, CI, two-sided p."""
    values = np.asarray(values, float)
    n = len(values)
    if n == 0:
        return {"n": 0, "mean": None, "ci": [None, None], "p": None, "n_clusters": 0}
    codes, uniq = pd.factorize(pd.Series(clusters).astype(str))
    k = len(uniq)
    s = np.bincount(codes, weights=values, minlength=k)
    c = np.bincount(codes, minlength=k).astype(float)
    rng = np.random.default_rng(seed)
    boots = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, k, k)
        boots[b] = s[idx].sum() / max(c[idx].sum(), 1e-12)
    mean = float(values.mean())
    lo, hi = np.percentile(boots, [2.5, 97.5])
    p_le = float(np.mean(boots <= 0))
    p_ge = float(np.mean(boots >= 0))
    p = min(1.0, 2 * min(p_le, p_ge))
    p = max(p, 1.0 / B)
    return {"n": int(n), "mean": mean, "ci": [float(lo), float(hi)], "p": p, "n_clusters": int(k)}


def boot_both(values, games, dates):
    g = cluster_boot(values, games)
    d = cluster_boot(values, dates)
    return {"n": g["n"], "mean": g["mean"], "game_ci": g["ci"], "game_p": g["p"], "n_games": g["n_clusters"],
            "date_ci": d["ci"], "date_p": d["p"], "n_dates": d["n_clusters"]}


def bh_holm(pvals):
    m = len(pvals)
    if m == 0:
        return [], []
    order = np.argsort(pvals)
    bh = np.empty(m)
    prev = 1.0
    for rank in range(m, 0, -1):
        i = order[rank - 1]
        prev = min(prev, pvals[i] * m / rank)
        bh[i] = prev
    holm = np.empty(m)
    run = 0.0
    for rank in range(1, m + 1):
        i = order[rank - 1]
        run = max(run, min(1.0, (m - rank + 1) * pvals[i]))
        holm[i] = run
    return bh.tolist(), holm.tolist()


def fit_logit(X, y):
    lr = LogisticRegression(C=1e6, max_iter=5000, solver="lbfgs")
    lr.fit(X, y)
    return lr


def peak_rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024.0


# =====================================================================
# PART 1 — IDEA-381
# =====================================================================
def part1():
    d = pd.read_csv(os.path.join(OUT, "p1_dataset.csv"))
    d["split"] = np.where(d.night <= "2026-12-13", "IS", "OOS")
    d = d[d.night <= "2026-12-21"]
    info = {
        "n_settled_shadow_tickers_with_quotes": int(len(d)),
        "is_nights": sorted(d[d.split == "IS"].night.unique().tolist()),
        "oos_nights": sorted(d[d.split == "OOS"].night.unique().tolist()),
        "event_overlap_is_oos": int(len(set(d[d.split == "IS"].event_ticker) & set(d[d.split == "OOS"].event_ticker))),
    }
    b = d.dropna(subset=["early_lead_s", "late_lead_s"]).copy()
    b["early_spread"] = (b.early_ya - b.early_yb).round(4)
    b["spread_late"] = (b.late_ya - b.late_yb).round(4)
    b["delta_spread"] = (b.spread_late - b.early_spread).round(4)
    b["yes_mid_late"] = (b.late_ya + b.late_yb) / 2.0
    tot = b.late_ybs + b.late_yas
    b["yes_obi"] = np.where(tot > 0, (b.late_ybs - b.late_yas) / tot.replace(0, np.nan), np.nan)
    b["no_ask_late"] = (1 - b.late_yb).round(4)
    b["yes_ask_late"] = b.late_ya
    info["n_with_early_and_late"] = int(len(b))
    info["n_with_early_late_by_split_sport_kind"] = {
        "|".join(map(str, k)): int(v) for k, v in b.groupby(["split", "sport", "kind"]).size().items()}
    info["early_lead_min_quantiles"] = {str(q): float(b.early_lead_s.quantile(q) / 60) for q in (0, .5, .95, 1)}
    info["late_lead_min_quantiles"] = {str(q): float(b.late_lead_s.quantile(q) / 60) for q in (0, .5, .95, 1)}
    info["delta_spread_desc"] = {"mean": float(b.delta_spread.mean()), "sd": float(b.delta_spread.std()),
                                 "share_ge_2c": float((b.delta_spread >= 0.02 - 1e-9).mean()),
                                 "share_late_ge_10c": float((b.spread_late >= 0.10 - 1e-9).mean())}

    universes = {
        "ALL": b,
        "NBA_PROPS": b[(b.sport == "nba") & (b.kind == "prop")],
        "NCAAB": b[b.sport == "ncaab"],
    }
    calib = {}
    formal = []  # (name, p)
    for uname, u in universes.items():
        for side in ("YES", "NO"):
            uu = u.dropna(subset=["yes_obi"]).copy()
            if side == "YES":
                uu["y"] = uu.y_yes
                uu["mid"] = uu.yes_mid_late
            else:
                uu["y"] = 1 - uu.y_yes
                uu["mid"] = 1 - uu.yes_mid_late
            tr = uu[uu.split == "IS"]
            te = uu[uu.split == "OOS"]
            key = f"{uname}|{side}"
            if len(tr) < 50 or len(te) < 30 or tr.y.nunique() < 2:
                calib[key] = {"n_is": int(len(tr)), "n_oos": int(len(te)), "status": "TOO_SMALL"}
                continue
            lm_tr = logit(tr.mid.values)[:, None]
            lm_te = logit(te.mid.values)[:, None]
            feats_tr = np.column_stack([lm_tr[:, 0], tr.delta_spread * 100, tr.spread_late * 100, tr.yes_obi])
            feats_te = np.column_stack([lm_te[:, 0], te.delta_spread * 100, te.spread_late * 100, te.yes_obi])
            recal = fit_logit(lm_tr, tr.y.values)
            tox = fit_logit(feats_tr, tr.y.values)
            p_raw = te.mid.values
            p_recal = recal.predict_proba(lm_te)[:, 1]
            p_tox = tox.predict_proba(feats_te)[:, 1]
            res = {
                "n_is": int(len(tr)), "n_oos": int(len(te)), "n_oos_games": int(te.event_ticker.nunique()),
                "n_oos_nights": int(te.night.nunique()),
                "oos_hit": float(te.y.mean()),
                "recal_coef": {"a0": float(recal.intercept_[0]), "b0_logit_mid": float(recal.coef_[0][0])},
                "tox_coef": {"a": float(tox.intercept_[0]), "b_logit_mid": float(tox.coef_[0][0]),
                             "b_delta_spread_per_cent": float(tox.coef_[0][1]),
                             "b_spread_late_per_cent": float(tox.coef_[0][2]), "b_yes_obi": float(tox.coef_[0][3])},
                "oos_brier": {"raw_mid": float(brier(te.y, p_raw).mean()), "recal_mid": float(brier(te.y, p_recal).mean()),
                              "tox": float(brier(te.y, p_tox).mean())},
                "oos_logloss": {"raw_mid": float(logloss(te.y, p_raw).mean()), "recal_mid": float(logloss(te.y, p_recal).mean()),
                                "tox": float(logloss(te.y, p_tox).mean())},
                "oos_mean_pred": {"raw_mid": float(p_raw.mean()), "recal_mid": float(p_recal.mean()), "tox": float(p_tox.mean())},
            }
            for base_name, p_base in (("vs_raw_mid", p_raw), ("vs_recal_mid", p_recal)):
                dB = brier(te.y, p_tox) - brier(te.y, p_base)
                dL = logloss(te.y, p_tox) - logloss(te.y, p_base)
                res[f"delta_brier_{base_name}"] = boot_both(dB, te.event_ticker.values, te.night.values)
                res[f"delta_logloss_{base_name}"] = boot_both(dL, te.event_ticker.values, te.night.values)
                formal.append((f"P1_CALIB_{key}_{base_name}_dBrier", res[f"delta_brier_{base_name}"]["game_p"]))
            # recal vs raw (context)
            res["delta_brier_recal_vs_raw"] = boot_both(brier(te.y, p_recal) - brier(te.y, p_raw), te.event_ticker.values, te.night.values)
            calib[key] = res
    if formal:
        bh, holm = bh_holm([p for _, p in formal])
        for (nm, p), q, h in zip(formal, bh, holm):
            parts = nm.split("_")
            key = nm[len("P1_CALIB_"):].rsplit("_vs_", 1)[0]
            base = "vs_" + nm.rsplit("_vs_", 1)[1].replace("_dBrier", "")
            calib[key][f"delta_brier_{base}"]["bh_q"] = q
            calib[key][f"delta_brier_{base}"]["holm_p"] = h
    info["calibration_family_m"] = len(formal)

    # ---- veto tests on ask >= 0.80 (side-specific ask at late snapshot), YES/NO unpooled ----
    def roi_rows(df, side):
        ask = df.yes_ask_late.values if side == "YES" else df.no_ask_late.values
        y = df.y_yes.values if side == "YES" else 1 - df.y_yes.values
        rc = (y - ask - fee_ceil(ask)) / (ask + fee_ceil(ask))
        re_ = (y - ask - fee_exact(ask)) / (ask + fee_exact(ask))
        return ask, y, rc, re_

    def veto_eval(df, side, flag):
        ask, y, rc, re_ = roi_rows(df, side)
        keep = ~flag
        out = {"n_all": int(len(df)), "n_vetoed": int(flag.sum()), "n_kept": int(keep.sum()),
               "games_all": int(df.event_ticker.nunique()), "nights": int(df.night.nunique())}
        if len(df) == 0:
            return out
        out["roi_ceil_all"] = float(rc.mean())
        out["roi_exact_all"] = float(re_.mean())
        out["hit_all"] = float(y.mean())
        out["mean_ask_all"] = float(ask.mean())
        if flag.sum() > 0:
            out["roi_ceil_vetoed"] = float(rc[flag].mean())
            out["hit_vetoed"] = float(y[flag].mean())
            out["mean_ask_vetoed"] = float(ask[flag].mean())
            out["hit_minus_ask_vetoed"] = float((y[flag] - ask[flag]).mean())
        if keep.sum() > 0:
            out["roi_ceil_kept"] = float(rc[keep].mean())
            out["hit_kept"] = float(y[keep].mean())
        if flag.sum() == 0 or keep.sum() == 0:
            out["lift_ceil"] = None
            return out
        # lift = ROI_kept - ROI_all ; influence-style cluster bootstrap on the joint statistic
        games = df.event_ticker.astype(str).values
        dates = df.night.astype(str).values

        def lift_boot(clusters):
            codes, uniq = pd.factorize(pd.Series(clusters))
            k = len(uniq)
            s_all = np.bincount(codes, weights=rc, minlength=k)
            c_all = np.bincount(codes, minlength=k).astype(float)
            s_k = np.bincount(codes, weights=rc * keep, minlength=k)
            c_k = np.bincount(codes, weights=keep.astype(float), minlength=k)
            rng = np.random.default_rng(SEED)
            boots = []
            for _ in range(B):
                idx = rng.integers(0, k, k)
                if c_k[idx].sum() <= 0:
                    continue
                boots.append(s_k[idx].sum() / c_k[idx].sum() - s_all[idx].sum() / c_all[idx].sum())
            boots = np.array(boots)
            lo, hi = np.percentile(boots, [2.5, 97.5])
            p = max(1.0 / B, min(1.0, 2 * min(float(np.mean(boots <= 0)), float(np.mean(boots >= 0)))))
            return [float(lo), float(hi)], p
        out["lift_ceil"] = float(rc[keep].mean() - rc.mean())
        out["lift_game_ci"], out["lift_game_p"] = lift_boot(games)
        out["lift_date_ci"], out["lift_date_p"] = lift_boot(dates)
        return out

    vetoes = {}
    vformal = []
    for split in ("IS", "OOS"):
        for uname, u in universes.items():
            for side in ("YES", "NO"):
                uu = u[u.split == split]
                ask = uu.yes_ask_late.values if side == "YES" else uu.no_ask_late.values
                hi = uu[ask >= 0.80 - 1e-9]
                for vname, flag in (("delta_spread_ge_2c", (hi.delta_spread >= 0.02 - 1e-9).values),
                                    ("spread_late_ge_10c", (hi.spread_late >= 0.10 - 1e-9).values)):
                    k = f"{split}|{uname}|{side}|{vname}"
                    vetoes[k] = veto_eval(hi, side, flag)
                    if split == "OOS" and vetoes[k].get("lift_game_p") is not None:
                        vformal.append((k, vetoes[k]["lift_game_p"]))
    if vformal:
        bh, holm = bh_holm([p for _, p in vformal])
        for (k, _), q, h in zip(vformal, bh, holm):
            vetoes[k]["lift_bh_q"] = q
            vetoes[k]["lift_holm_p"] = h
    info["veto_family_m_oos"] = len(vformal)

    # ---- YES_OBI >= +0.50 toxicity replication (Exp312 entry snapshot ~T-60m and late ~T-15m) ----
    obi = {}
    e = d.dropna(subset=["exp312_yb", "exp312_ya"]).copy()
    t312 = e.exp312_ybs + e.exp312_yas
    e["obi"] = np.where(t312 > 0, (e.exp312_ybs - e.exp312_yas) / t312.replace(0, np.nan), np.nan)
    e["yes_ask"] = e.exp312_ya
    l = b.copy()
    l["obi"] = l.yes_obi
    l["yes_ask"] = l.yes_ask_late
    for snap_name, df in (("exp312_entry_T60m", e), ("late_T15m", l)):
        for split in ("IS", "OOS", "ALL"):
            dd = df if split == "ALL" else df[df.split == split]
            for uname, mask in (("ALL", dd.sport.notna()), ("NBA_PROPS", (dd.sport == "nba") & (dd.kind == "prop")),
                                ("NCAAB", dd.sport == "ncaab")):
                sub = dd[mask & dd.obi.notna() & (dd.yes_ask >= 0.15) & (dd.yes_ask <= 0.90)]
                hi = sub[sub.obi >= 0.50]
                k = f"{snap_name}|{split}|{uname}|YES"
                if len(hi) == 0:
                    obi[k] = {"n": 0}
                    continue
                ask = hi.yes_ask.values
                y = hi.y_yes.values
                rc = (y - ask - fee_ceil(ask)) / (ask + fee_ceil(ask))
                r = boot_both(rc, hi.event_ticker.values, hi.night.values)
                r.update({"hit": float(y.mean()), "mean_ask": float(ask.mean()), "hit_minus_ask": float((y - ask).mean()),
                          "n_universe": int(len(sub))})
                # complement: rest of universe
                rest = sub[sub.obi < 0.50]
                if len(rest):
                    a2 = rest.yes_ask.values
                    y2 = rest.y_yes.values
                    r["roi_ceil_rest"] = float(((y2 - a2 - fee_ceil(a2)) / (a2 + fee_ceil(a2))).mean())
                obi[k] = r
    # Exp312 H3 replication: mean spread early vs late
    h3 = d.dropna(subset=["exp312_early_spread", "exp312_late_spread"])
    info["exp312_h3_spread_replication"] = {
        s: {"n": int(len(h3[h3.split == s])), "early_mean_c": float(h3[h3.split == s].exp312_early_spread.mean() * 100),
            "late_mean_c": float(h3[h3.split == s].exp312_late_spread.mean() * 100)} for s in ("IS", "OOS")}
    return {"info": info, "calibration": calib, "vetoes": vetoes, "yes_obi_toxicity": obi}


# =====================================================================
# PART 2 — V-379b
# =====================================================================
def load_nba():
    rows = []
    d = pd.read_csv(NBA_CSV)
    d = d.dropna(subset=["total", "home_score", "away_score"])
    for r in d.itertuples():
        rows.append({"season": r.season, "event_id": f"nba_{r.event_id}", "date": str(r.game_date)[:10],
                      "total": float(r.total), "actual": float(r.home_score) + float(r.away_score), "src": "espn_csv"})
    con = sqlite3.connect(f"file:{GL}?mode=ro", uri=True)
    q = """SELECT e.source_event_id, e.game_date, r.home_score, r.away_score,
      (SELECT line FROM game_lines gl WHERE gl.event_key=e.event_key AND gl.market='total' ORDER BY gl.is_close DESC, gl.fetched_at DESC LIMIT 1),
      (SELECT is_close FROM game_lines gl WHERE gl.event_key=e.event_key AND gl.market='total' ORDER BY gl.is_close DESC, gl.fetched_at DESC LIMIT 1)
      FROM game_events e JOIN game_results r ON e.event_key=r.event_key
      WHERE e.sport='NBA' AND e.season=2026 AND r.home_score IS NOT NULL AND r.away_score IS NOT NULL"""
    n_close = 0
    n_all = 0
    for eid, gd, hs, as_, tot, isc in con.execute(q).fetchall():
        if tot is None:
            continue
        n_all += 1
        n_close += int(isc == 1)
        rows.append({"season": "2026-27", "event_id": f"nba_{eid}", "date": str(gd)[:10], "total": float(tot),
                      "actual": float(hs) + float(as_), "src": "game_lines_db"})
    con.close()
    df = pd.DataFrame(rows).drop_duplicates("event_id")
    df.attrs["nba_2627_lines"] = {"n": n_all, "n_flagged_close": n_close}
    return df


def load_nfl():
    f = pd.read_csv(NFL_CSV)
    f = f[(f.season >= 2016)].dropna(subset=["total_line", "home_score", "away_score"])
    df = pd.DataFrame({"season": f.season.astype(int).astype(str), "event_id": "nfl_" + f.game_id.astype(str),
                       "date": f.gameday.astype(str), "total": f.total_line.astype(float),
                       "actual": f.home_score.astype(float) + f.away_score.astype(float), "weekday": f.weekday})
    return df.drop_duplicates("event_id")


def ols(X, y):
    X1 = np.column_stack([np.ones(len(X)), X])
    beta, *_ = np.linalg.lstsq(X1, y, rcond=None)
    return beta


def ols_pred(beta, X):
    return np.column_stack([np.ones(len(X)), X]) @ beta


def part2_league(df, folds, league, high_rule):
    df = df.copy()
    df["n_games_on_date"] = df.groupby("date").event_id.transform("count")
    df["small"] = (df.n_games_on_date <= 3).astype(float)
    df["resid"] = df.actual - df.total
    out = {"folds": {}, "desc": {}}
    out["desc"]["small_slate_games_by_season"] = {s: int(g.small.sum()) for s, g in df.groupby("season")}
    out["desc"]["games_by_season"] = {s: int(len(g)) for s, g in df.groupby("season")}
    pooled = defaultdict(list)
    formal = []
    for fname, train_seasons, test_season in folds:
        tr = df[df.season.isin(train_seasons)].copy()
        te = df[df.season == test_season].copy()
        overlap = len(set(tr.event_id) & set(te.event_id))
        if high_rule == "nfl44":
            q_high = 44.0
            q_rule = "pre-specified NFL >= 44 (Exp 314)"
        elif high_rule == "nba230_or_tertile":
            tert = float(tr.total.quantile(2 / 3))
            q_high = 230.0 if True else tert
            q_rule = f"NBA >= 230 (pre-specified); train top-tertile = {tert}"
        for thr_name, qh in ([("ge230", 230.0), ("train_top_tertile", float(tr.total.quantile(2 / 3)))] if league == "NBA" else [("ge44", 44.0)]):
            for dd in (tr, te):
                dd["high"] = (dd.total >= qh - 1e-9).astype(float)
                dd["ix"] = dd.small * dd.high
            tmu = float(tr.total.mean())
            ytr = tr.resid.values
            # B1_recal: resid ~ a + b*(total - mean)
            b_recal = ols((tr.total.values - tmu)[:, None], ytr)
            # candidate: + small + high + small*high
            Xc_tr = np.column_stack([tr.total.values - tmu, tr.small.values, tr.high.values, tr.ix.values])
            b_cand = ols(Xc_tr, ytr)
            # push handling
            nopush_tr = np.abs(ytr) > 1e-9
            o_tr = (ytr > 0).astype(int)
            s_recal = max(float(np.std(ytr - ols_pred(b_recal, (tr.total.values - tmu)[:, None]), ddof=1)), 1e-6)
            s_cand = max(float(np.std(ytr - ols_pred(b_cand, Xc_tr), ddof=1)), 1e-6)
            s_raw = max(float(np.std(ytr, ddof=1)), 1e-6)
            mu_recal_tr = ols_pred(b_recal, (tr.total.values - tmu)[:, None])
            mu_cand_tr = ols_pred(b_cand, Xc_tr)
            # logistic calibration of over prob on predicted residual (train, non-push)
            lg_recal = fit_logit((mu_recal_tr[nopush_tr] / s_recal)[:, None], o_tr[nopush_tr])
            lg_cand = fit_logit((mu_cand_tr[nopush_tr] / s_cand)[:, None], o_tr[nopush_tr])
            lg_raw = fit_logit(np.zeros((int(nopush_tr.sum()), 1)), o_tr[nopush_tr])  # intercept-only base rate
            # test predictions
            yte = te.resid.values
            mu_raw = np.zeros(len(te))
            mu_recal = ols_pred(b_recal, (te.total.values - tmu)[:, None])
            Xc_te = np.column_stack([te.total.values - tmu, te.small.values, te.high.values, te.ix.values])
            mu_cand = ols_pred(b_cand, Xc_te)
            nopush = np.abs(yte) > 1e-9
            o = (yte > 0).astype(int)
            p_raw_half = np.full(len(te), 0.5)
            p_raw_base = lg_raw.predict_proba(np.zeros((len(te), 1)))[:, 1]
            p_recal = lg_recal.predict_proba((mu_recal / s_recal)[:, None])[:, 1]
            p_cand = lg_cand.predict_proba((mu_cand / s_cand)[:, None])[:, 1]
            fk = f"{fname}|{thr_name}"
            fr = {"train_seasons": train_seasons, "test_season": test_season, "event_overlap_train_test": int(overlap),
                  "high_threshold": qh, "n_train": int(len(tr)), "n_test": int(len(te)), "n_test_nonpush": int(nopush.sum()),
                  "n_test_small": int(te.small.sum()), "n_test_ix": int(te.ix.sum()), "n_test_dates": int(te.date.nunique()),
                  "coef_recal": {"a": float(b_recal[0]), "b_total": float(b_recal[1])},
                  "coef_cand": {"a": float(b_cand[0]), "b_total": float(b_cand[1]), "b_small": float(b_cand[2]),
                                "b_high": float(b_cand[3]), "b_ix_small_x_high": float(b_cand[4])},
                  "test_mean_resid_ix_games": float(yte[te.ix.values == 1].mean()) if te.ix.sum() > 0 else None,
                  "test_mean_resid_other": float(yte[te.ix.values == 0].mean()),
                  "metrics": {}}
            for nm, p, mu in (("raw_close_half", p_raw_half, mu_raw), ("raw_close_baserate", p_raw_base, mu_raw),
                              ("B1_recal", p_recal, mu_recal), ("candidate", p_cand, mu_cand)):
                fr["metrics"][nm] = {"brier": float(brier(o[nopush], p[nopush]).mean()),
                                     "logloss": float(logloss(o[nopush], p[nopush]).mean()),
                                     "mae": float(np.abs(yte - mu).mean())}
            comps = {"cand_vs_B1_recal": (p_cand, p_recal, mu_cand, mu_recal),
                     "cand_vs_raw_close": (p_cand, p_raw_base, mu_cand, mu_raw)}
            store = {"event": te.event_id.values, "date": te.date.values, "nopush": nopush, "o": o, "yte": yte}
            for cname, (pc, pb, mc, mb) in comps.items():
                dB = np.full(len(te), np.nan); dL = np.full(len(te), np.nan)
                dB[nopush] = brier(o[nopush], pc[nopush]) - brier(o[nopush], pb[nopush])
                dL[nopush] = logloss(o[nopush], pc[nopush]) - logloss(o[nopush], pb[nopush])
                dM = np.abs(yte - mc) - np.abs(yte - mb)
                fr[cname] = {"delta_brier": boot_both(dB[nopush], te.event_id.values[nopush], te.date.values[nopush]),
                             "delta_logloss": boot_both(dL[nopush], te.event_id.values[nopush], te.date.values[nopush]),
                             "delta_mae": boot_both(dM, te.event_id.values, te.date.values)}
                pooled[(thr_name, cname)].append(pd.DataFrame({"dB": dB, "dL": dL, "dM": dM, "event": te.event_id.values,
                                                                "date": te.date.values, "fold": fname, "ix": te.ix.values}))
                if not fname.endswith("SECONDARY"):
                    formal.append((fk, cname))
            out["folds"][fk] = fr
    # pooled across primary folds
    out["pooled_primary"] = {}
    pf = []
    for (thr_name, cname), parts in pooled.items():
        P = pd.concat(parts, ignore_index=True)
        P = P[~P.fold.str.endswith("SECONDARY")]
        if len(P) == 0:
            continue
        np_mask = P.dB.notna().values
        rr = {"n": int(len(P)), "n_ix": int(P.ix.sum()), "folds": sorted(P.fold.unique().tolist()),
              "delta_brier": boot_both(P.dB.values[np_mask], P.event.values[np_mask], P.date.values[np_mask]),
              "delta_logloss": boot_both(P.dL.values[np_mask], P.event.values[np_mask], P.date.values[np_mask]),
              "delta_mae": boot_both(P.dM.values, P.event.values, P.date.values)}
        out["pooled_primary"][f"{thr_name}|{cname}"] = rr
        pf.append((f"{thr_name}|{cname}", rr["delta_brier"]["game_p"]))
    if pf:
        bh, holm = bh_holm([p for _, p in pf])
        for (k, _), q, h in zip(pf, bh, holm):
            out["pooled_primary"][k]["delta_brier"]["bh_q"] = q
            out["pooled_primary"][k]["delta_brier"]["holm_p"] = h
    # descriptive: residual difference small&high vs others, by season, with game CI
    df["high44"] = (df.total >= (44.0 if league == "NFL" else 230.0) - 1e-9)
    desc = {}
    for s, g in df.groupby("season"):
        a = g[(g.small == 1) & g.high44]
        oth = g[~((g.small == 1) & g.high44)]
        desc[s] = {"n_ix": int(len(a)), "mean_resid_ix": float(a.resid.mean()) if len(a) else None,
                   "mean_resid_other": float(oth.resid.mean()),
                   "over_rate_ix": float((a.resid > 0).sum() / max((a.resid != 0).sum(), 1)) if len(a) else None}
    out["desc"]["ix_residual_by_season"] = desc
    if league == "NFL":
        snf = df[df.weekday.isin(["Sunday", "Monday"]) & (df.small == 1)]
        out["desc"]["small_slate_weekday_counts"] = {k: int(v) for k, v in df[df.small == 1].weekday.value_counts().items()}
    return out


def part2():
    nba = load_nba()
    nfl = load_nfl()
    res = {"nba_source_note": {"espn_csv": NBA_CSV.replace(ROOT + "/", ""), "game_lines_db_2026_27": nba.attrs.get("nba_2627_lines"),
                               "note_2026_27": "game_lines.db NBA 2026-27 totals: latest captured line used when no is_close row exists (same rule as IDEA-375 loader)"},
           "nfl_source_note": NFL_CSV.replace(ROOT + "/", "")}
    res["NBA"] = part2_league(nba, [
        ("F1_23-24_to_24-25", ["2023-24"], "2024-25"),
        ("F2_23-25_to_25-26", ["2023-24", "2024-25"], "2025-26"),
        ("F3_23-26_to_26-27_YTD_SECONDARY", ["2023-24", "2024-25", "2025-26"], "2026-27")], "NBA", "nba230_or_tertile")
    res["NFL"] = part2_league(nfl, [
        ("F1_2023_to_2024", ["2023"], "2024"),
        ("F2_2023-24_to_2025", ["2023", "2024"], "2025"),
        ("F3_2023-25_to_2026_SECONDARY", ["2023", "2024", "2025"], "2026")], "NFL", "nfl44")
    # NFL extended descriptive incl. 2016-2022 for regime context
    nfl2 = nfl.copy()
    nfl2["n"] = nfl2.groupby("date").event_id.transform("count")
    ix = (nfl2.n <= 3) & (nfl2.total >= 44)
    nfl2["resid"] = nfl2.actual - nfl2.total
    res["NFL"]["desc"]["ix_minus_other_resid_by_season_2016plus"] = {
        s: {"n_ix": int((ix & (nfl2.season == s)).sum()),
            "diff": float(nfl2[ix & (nfl2.season == s)].resid.mean() - nfl2[~ix & (nfl2.season == s)].resid.mean())
            if (ix & (nfl2.season == s)).sum() > 0 else None}
        for s in sorted(nfl2.season.unique())}
    return res


# =====================================================================
# PART 3 — V-380b
# =====================================================================
FD_MKEY_RE = re.compile(r"^(?:TO_SCORE_(\d+)\+_POINTS|TO_RECORD_(\d+)\+_REBOUNDS|TO_RECORD_(\d+)\+_ASSISTS|(\d+)\+_MADE_THREES)\|")
PINN_PROP_STAT = {"KXNBAPTS": "total points", "KXNBAREB": "total rebounds", "KXNBAAST": "total assists", "KXNBA3PT": "total threes made"}


def american_to_prob(price):
    p = float(price)
    if p == 0:
        return None
    return (-p) / (-p + 100.0) if p < 0 else 100.0 / (p + 100.0)


def norm_alpha(s):
    return re.sub(r"[^a-z]", "", s.lower())


def latest_causal(ts_list, val_list, target, max_stale=600):
    i = bisect.bisect_right(ts_list, target) - 1
    if i < 0 or target - ts_list[i] > max_stale:
        return None, None
    return ts_list[i], val_list[i]


def build_book_kalshi():
    settled = {}
    for line in open(RES):
        try:
            r = json.loads(line)
        except Exception:
            continue
        t = r.get("ticker")
        res = r.get("kalshi_result") or r.get("result")
        if not t or res == "scalar" or r.get("status") == "void_scalar":
            continue
        if res in ("yes", "no"):
            settled[t] = 1 if res == "yes" else 0
    con = sqlite3.connect(f"file:{SQ}?mode=ro", uri=True)
    meta = con.execute("SELECT tid, ticker, series, sport, kind, event_ticker, tip_utc, tip_ts, night, title, strike FROM meta_ticker").fetchall()
    sm = {}
    for tid, ticker, series, sport, kind, ev, tip_utc, tip_ts, night, title, strike in meta:
        if ticker not in settled or tip_ts is None:
            continue
        sm[tid] = dict(tid=tid, ticker=ticker, series=series, sport=sport, kind=kind, event_ticker=ev, tip_utc=tip_utc,
                       tip_ts=int(tip_ts), night=night, title=title or "", strike=strike, y=settled[ticker])
    late_q = {}
    tids = sorted(sm)
    for i in range(0, len(tids), 500):
        sub = tids[i:i + 500]
        ph = ",".join("?" * len(sub))
        cur = None
        rows = []

        def flush(t, rr):
            if t is None or not rr:
                return
            tip = sm[t]["tip_ts"]
            for ts, yb, ya, nb, na in reversed(rr):
                if ts > tip - 60:
                    continue
                if ts < tip - 7200:
                    break
                if ya is not None and na is not None and 0.01 < ya < 0.99 and 0.01 < na < 0.99:
                    late_q[t] = (ts, float(ya), float(na), float(yb) if yb is not None else None)
                    break
        for row in con.execute(f"SELECT tid, ts, yes_bid, yes_ask, no_bid, no_ask FROM kalshi_quotes WHERE tid IN ({ph}) ORDER BY tid, ts", sub):
            if row[0] != cur:
                flush(cur, rows)
                cur = row[0]
                rows = []
            rows.append(row[1:])
        flush(cur, rows)
    fd_targets = defaultdict(list)
    pinn_targets = defaultdict(list)
    for tid in late_q:
        m = sm[tid]
        if m["series"] in PINN_PROP_STAT:
            player = m["title"].split(":")[0].strip()
            try:
                k = int(float(m["strike"]))
            except Exception:
                continue
            pinn_targets[(m["sport"], (player + " " + PINN_PROP_STAT[m["series"]]).lower(), float(k) - 0.5)].append(tid)
            if m["sport"] == "nba":
                fd_targets[(m["tip_utc"][:10], m["series"], k, norm_alpha(player))].append(tid)
    # Pinnacle two-way no-vig
    praw = defaultdict(dict)
    for ts, sport, mkey, side, pts, price in con.execute(
            "SELECT ts, sport, mkey, side, points, price FROM book_quotes WHERE book='pinnacle' AND kind='prop' AND sport IN ('nba','nhl') AND side IN ('over','under')"):
        if pts is None or price is None:
            continue
        key = (sport, mkey.lower(), float(pts))
        if key in pinn_targets:
            praw[(key, int(ts))][side] = float(price)
    pser = defaultdict(list)
    for (key, ts), sd in praw.items():
        if "over" in sd and "under" in sd:
            po, pu = american_to_prob(sd["over"]), american_to_prob(sd["under"])
            if po and pu:
                pser[key].append((ts, po / (po + pu)))
    del praw
    pinn = []
    for key, tl in pinn_targets.items():
        if key not in pser:
            continue
        arr = sorted(pser[key])
        ts_arr = [a[0] for a in arr]
        p_arr = [a[1] for a in arr]
        for tid in tl:
            m = sm[tid]
            l_ts, ya, na, yb = late_q[tid]
            bts, pnv = latest_causal(ts_arr, p_arr, l_ts)
            if pnv is None:
                continue
            pinn.append(dict(tid=tid, series=m["series"], sport=m["sport"], night=m["night"], event_ticker=m["event_ticker"],
                             y=m["y"], yes_ask=ya, no_ask=na, yes_bid=yb, p_book=pnv, book_ts=bts, kal_ts=l_ts))
    del pser
    # FanDuel one-sided milestones
    fdraw = defaultdict(list)
    for ts, start_utc, mkey, side, price in con.execute(
            "SELECT ts, start_utc, mkey, side, price FROM book_quotes WHERE book='fanduel' AND sport='nba' AND kind='prop' AND ("
            "mkey LIKE 'TO_SCORE_%+_POINTS|%' OR mkey LIKE 'TO_RECORD_%+_REBOUNDS|%' OR mkey LIKE 'TO_RECORD_%+_ASSISTS|%' OR mkey LIKE '%+_MADE_THREES|%')"):
        if price is None or not side:
            continue
        mo = FD_MKEY_RE.match(mkey)
        if not mo:
            continue
        if mo.group(1):
            series, k = "KXNBAPTS", int(mo.group(1))
        elif mo.group(2):
            series, k = "KXNBAREB", int(mo.group(2))
        elif mo.group(3):
            series, k = "KXNBAAST", int(mo.group(3))
        else:
            series, k = "KXNBA3PT", int(mo.group(4))
        key = (start_utc[:10], series, k, norm_alpha(side))
        if key in fd_targets:
            p = american_to_prob(price)
            if p is not None and 0.001 < p < 0.999:
                fdraw[key].append((int(ts), p))
    con.close()
    fd = []
    for key, tl in fd_targets.items():
        if key not in fdraw:
            continue
        arr = sorted(fdraw[key])
        ts_arr = [a[0] for a in arr]
        p_arr = [a[1] for a in arr]
        for tid in tl:
            m = sm[tid]
            l_ts, ya, na, yb = late_q[tid]
            bts, p = latest_causal(ts_arr, p_arr, l_ts)
            if p is None:
                continue
            fd.append(dict(tid=tid, series=m["series"], sport="nba", night=m["night"], event_ticker=m["event_ticker"],
                           y=m["y"], yes_ask=ya, no_ask=na, yes_bid=yb, p_fd_raw=p, book_ts=bts, kal_ts=l_ts))
    fd = pd.DataFrame(fd)
    if len(fd):
        is_mask = fd.night <= "2026-12-13"
        best_a, best_ll = 1.0, 1e9
        for step in range(100, 301):
            a = step / 100
            ll = logloss(fd.y.values[is_mask], np.clip(fd.p_fd_raw.values[is_mask] ** a, 0.001, 0.999)).mean()
            if ll < best_ll:
                best_ll, best_a = ll, a
        fd["p_book"] = fd.p_fd_raw ** best_a
        fd.attrs["alpha"] = best_a
    return fd, pd.DataFrame(pinn)


def blend_eval(df, label, book_name):
    df = df.copy()
    df["mid"] = (df.yes_ask + df.yes_bid) / 2.0
    df = df.dropna(subset=["mid", "p_book"])
    df["split"] = np.where(df.night <= "2026-12-13", "IS", "OOS")
    is_df = df[df.split == "IS"]
    out = {"label": label, "book": book_name, "n_total": int(len(df)), "n_is": int(len(is_df)),
           "n_oos": int((df.split == "OOS").sum()),
           "is_nights": sorted(is_df.night.unique().tolist()),
           "oos_nights": sorted(df[df.split == "OOS"].night.unique().tolist()),
           "event_overlap_is_oos": int(len(set(is_df.event_ticker) & set(df[df.split == "OOS"].event_ticker))),
           "n_oos_games": int(df[df.split == "OOS"].event_ticker.nunique()),
           "book_staleness_s_median": float((df.kal_ts - df.book_ts).median()) if len(df) else None}
    if len(is_df) < 30:
        out["status"] = "TOO_SMALL"
        return out
    # IS-fit blend weight w on book (p = w*book + (1-w)*mid), grid
    best_w, best = 0.0, 1e9
    for w in np.linspace(0, 1, 21):
        p = w * is_df.p_book.values + (1 - w) * is_df.mid.values
        ll = logloss(is_df.y.values, p).mean()
        if ll < best - 1e-12:
            best, best_w = ll, float(w)
    out["is_fit_blend_weight_on_book"] = best_w
    # IS logistic stack
    stack = fit_logit(np.column_stack([logit(is_df.mid.values), logit(is_df.p_book.values)]), is_df.y.values)
    recal_mid = fit_logit(logit(is_df.mid.values)[:, None], is_df.y.values)
    out["is_stack_coef"] = {"a": float(stack.intercept_[0]), "b_logit_mid": float(stack.coef_[0][0]), "b_logit_book": float(stack.coef_[0][1])}

    def preds(dd):
        mid = dd.mid.values
        bk = dd.p_book.values
        gap = bk - mid
        flag = gap > 0.03
        P = {}
        P["a_equal_blend"] = 0.5 * bk + 0.5 * mid
        P["a2_is_fit_blend"] = best_w * bk + (1 - best_w) * mid
        P["a3_is_logit_stack"] = stack.predict_proba(np.column_stack([logit(mid), logit(bk)]))[:, 1]
        P["b_kalshi_mid"] = mid
        P["b2_recal_mid"] = recal_mid.predict_proba(logit(mid)[:, None])[:, 1]
        P["book_only"] = bk
        c = P["a_equal_blend"].copy(); c[flag] = mid[flag]
        P["c_penalty_switch_to_mid"] = c
        c2 = P["a2_is_fit_blend"].copy(); c2[flag] = mid[flag]
        P["c2_isfit_penalty_switch_to_mid"] = c2
        c3 = P["a_equal_blend"].copy(); c3[flag] = 0.25 * bk[flag] + 0.75 * mid[flag]
        P["c3_penalty_weight_shift"] = c3
        return P, flag

    out["splits"] = {}
    formal = []
    for split in ("IS", "OOS"):
        dd = df[df.split == split]
        if len(dd) == 0:
            continue
        P, flag = preds(dd)
        y = dd.y.values
        sr = {"n": int(len(dd)), "n_flag_book_gt_mid_3c": int(flag.sum()), "hit": float(y.mean()),
              "mean_mid": float(dd.mid.mean()), "mean_book": float(dd.p_book.mean()),
              "flag_hit": float(y[flag].mean()) if flag.sum() else None,
              "flag_mean_mid": float(dd.mid.values[flag].mean()) if flag.sum() else None,
              "flag_mean_book": float(dd.p_book.values[flag].mean()) if flag.sum() else None,
              "models": {}, "comparisons": {}}
        for nm, p in P.items():
            sr["models"][nm] = {"brier": float(brier(y, p).mean()), "logloss": float(logloss(y, p).mean())}
        comps = [("c_penalty_switch_to_mid", "a_equal_blend"), ("c_penalty_switch_to_mid", "b_kalshi_mid"),
                 ("c2_isfit_penalty_switch_to_mid", "a2_is_fit_blend"), ("c3_penalty_weight_shift", "a_equal_blend"),
                 ("a_equal_blend", "b_kalshi_mid"), ("a2_is_fit_blend", "b_kalshi_mid"), ("a3_is_logit_stack", "b2_recal_mid"),
                 ("book_only", "b_kalshi_mid")]
        for m1, m0 in comps:
            dB = brier(y, P[m1]) - brier(y, P[m0])
            dL = logloss(y, P[m1]) - logloss(y, P[m0])
            sr["comparisons"][f"{m1}__minus__{m0}"] = {
                "delta_brier": boot_both(dB, dd.event_ticker.values, dd.night.values),
                "delta_logloss": boot_both(dL, dd.event_ticker.values, dd.night.values)}
        # ROI: buy YES at yes_ask when model p_yes - ask >= 0.02 ; buy NO at no_ask when (1-p) - no_ask >= 0.02
        roi = {}
        ya = dd.yes_ask.values
        na = dd.no_ask.values
        for nm, p in P.items():
            bets_r, bets_g, bets_d, bets_side = [], [], [], []
            for i in range(len(dd)):
                if p[i] - ya[i] >= 0.02:
                    f = fee_ceil(ya[i])
                    bets_r.append((y[i] - ya[i] - f) / (ya[i] + f)); bets_side.append("YES")
                elif (1 - p[i]) - na[i] >= 0.02:
                    f = fee_ceil(na[i])
                    bets_r.append(((1 - y[i]) - na[i] - f) / (na[i] + f)); bets_side.append("NO")
                else:
                    continue
                bets_g.append(dd.event_ticker.values[i]); bets_d.append(dd.night.values[i])
            if bets_r:
                rr = boot_both(bets_r, bets_g, bets_d)
                rr["n_yes"] = bets_side.count("YES"); rr["n_no"] = bets_side.count("NO")
                rr["profit_per_1usd_total"] = float(np.sum(bets_r))
            else:
                rr = {"n": 0}
            roi[nm] = rr
        # flagged subset: YES taker at ask
        if flag.sum():
            f = fee_ceil(ya[flag])
            roi["flagged_buy_YES_at_ask"] = boot_both((y[flag] - ya[flag] - f) / (ya[flag] + f), dd.event_ticker.values[flag], dd.night.values[flag])
            roi["flagged_buy_YES_at_ask"]["hit"] = float(y[flag].mean())
            roi["flagged_buy_YES_at_ask"]["mean_ask"] = float(ya[flag].mean())
            pts = flag & (dd.series.values == "KXNBAPTS")
            if pts.sum():
                f = fee_ceil(ya[pts])
                roi["flagged_KXNBAPTS_buy_YES_at_ask"] = boot_both((y[pts] - ya[pts] - f) / (ya[pts] + f), dd.event_ticker.values[pts], dd.night.values[pts])
        # selection-based penalty: bets picked by the baseline blend (edge >= 2c), drop those with book > mid + 3c
        for base in ("a_equal_blend", "a2_is_fit_blend", "a3_is_logit_stack"):
            p = P[base]
            sel = []
            for i in range(len(dd)):
                if p[i] - ya[i] >= 0.02:
                    f = fee_ceil(ya[i]); sel.append((i, (y[i] - ya[i] - f) / (ya[i] + f)))
                elif (1 - p[i]) - na[i] >= 0.02:
                    f = fee_ceil(na[i]); sel.append((i, ((1 - y[i]) - na[i] - f) / (na[i] + f)))
            if not sel:
                roi[f"selveto_{base}"] = {"n_selected": 0}
                continue
            idx = np.array([i for i, _ in sel]); rr_ = np.array([v for _, v in sel])
            fl = flag[idx]
            g = dd.event_ticker.values[idx]; dte = dd.night.values[idx]
            o = {"n_selected": int(len(idx)), "n_flagged": int(fl.sum()), "roi_all": float(rr_.mean())}
            if fl.sum():
                o["roi_flagged"] = float(rr_[fl].mean())
            if (~fl).sum():
                o["roi_kept"] = float(rr_[~fl].mean())
            if fl.sum() and (~fl).sum():
                keep = ~fl
                def lb(clusters):
                    codes, uniq = pd.factorize(pd.Series(clusters).astype(str)); k = len(uniq)
                    s_all = np.bincount(codes, weights=rr_, minlength=k); c_all = np.bincount(codes, minlength=k).astype(float)
                    s_k = np.bincount(codes, weights=rr_ * keep, minlength=k); c_k = np.bincount(codes, weights=keep.astype(float), minlength=k)
                    rng = np.random.default_rng(SEED); bs = []
                    for _ in range(B):
                        ii = rng.integers(0, k, k)
                        if c_k[ii].sum() <= 0:
                            continue
                        bs.append(s_k[ii].sum() / c_k[ii].sum() - s_all[ii].sum() / c_all[ii].sum())
                    bs = np.array(bs)
                    return [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))], max(1.0 / B, min(1.0, 2 * min(float(np.mean(bs <= 0)), float(np.mean(bs >= 0)))))
                o["lift"] = float(rr_[keep].mean() - rr_.mean())
                o["lift_game_ci"], o["lift_game_p"] = lb(g)
                o["lift_date_ci"], o["lift_date_p"] = lb(dte)
            roi[f"selveto_{base}"] = o
        sr["roi_ceil_edge_ge_2c"] = roi
        out["splits"][split] = sr
    return out


def part3():
    fd, pinn = build_book_kalshi()
    res = {"fd_alpha": fd.attrs.get("alpha"), "fd_rows": int(len(fd)), "pinn_rows": int(len(pinn))}
    if len(fd):
        res["FD_NBA"] = blend_eval(fd, "FanDuel NBA K+ milestone (one-sided, IS power de-vig)", "fanduel")
    if len(pinn):
        res["PINN_NBA"] = blend_eval(pinn[pinn.sport == "nba"], "Pinnacle NBA props (two-way no-vig)", "pinnacle")
        res["PINN_NHL"] = blend_eval(pinn[pinn.sport == "nhl"], "Pinnacle NHL props (two-way no-vig)", "pinnacle")
    return res


def main():
    parts = sys.argv[1:] or ["1", "2", "3"]
    results = {"meta": {"task": "MR-73", "seed": SEED, "B": B, "fee_ceil": "ceil(7*ask*(1-ask))/100", "fee_exact": "0.07*ask*(1-ask)"}}
    for p in parts:
        fn = {"1": part1, "2": part2, "3": part3}[p]
        results[f"part{p}"] = fn()
        print(f"part {p} done; peak RSS MB {peak_rss():.1f}", flush=True)
        gc.collect()
    try:
        results["meta"]["git_head_before_commit"] = subprocess.check_output(["git", "-C", ROOT, "rev-parse", "--short", "HEAD"]).decode().strip()
    except Exception:
        pass
    results["meta"]["peak_rss_mb"] = peak_rss()
    path = os.path.join(OUT, "results.json" if len(parts) == 3 else f"results_part{'_'.join(parts)}.json")
    with open(path, "w") as f:
        json.dump(clean(results), f, indent=1)
    print("wrote", path)


if __name__ == "__main__":
    main()
