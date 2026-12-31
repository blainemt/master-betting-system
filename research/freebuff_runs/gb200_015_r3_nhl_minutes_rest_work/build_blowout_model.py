#!/usr/bin/env python3
"""GB200-015 R3: pregame-only NHL blowout-risk model.

Predicts P(|final margin| >= 3) from strictly pregame schedule features.
Historical seasons 2024/2025/2026 are scored leave-one-season-out (never by a
model trained on itself); season 2027 is scored by a model trained on 2024-2026.
Writes blowout_model.json (probabilities + validation). Lightweight logistic.
"""
import json, warnings
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import roc_auc_score, brier_score_loss
import sched_r3 as S
import common_r3 as C

warnings.filterwarnings("ignore")

SEASONS = ["2024", "2025", "2026", "2027"]
FEATS = ["abs_gd_gap", "abs_win_gap", "gd_gap", "win_gap", "exp_total",
         "home_blowout10", "away_blowout10", "home_close10", "away_close10",
         "min_rest", "rest_sum", "any_b2b", "any_three4", "any_four6",
         "home_win10", "away_win10", "home_gf10", "home_ga10",
         "away_gf10", "away_ga10", "tz_shift"]


def build_games(season):
    path = f"{C.ROOT}/data/lake/sport=nhl/table=schedule/season={season}/part.parquet"
    tg, tg_map, gm = S.load_schedule_full(path, season_tag=season)
    rows = []
    for gk, r in gm.items():
        rows.append({"season": season, "gkey": gk, **{k: r.get(k) for k in
                     ["game_margin", "date"] + FEATS}})
    d = pd.DataFrame(rows)
    d["y_blowout"] = np.where(d.game_margin.notna(), (d.game_margin >= 3).astype(float), np.nan)
    return d


def fit_predict(train, test, test_cov_rows=None):
    t = test if test_cov_rows is None else test_cov_rows
    feats = [f for f in FEATS if train[f].notna().mean() > 0.6 and t[f].notna().mean() > 0.6]
    tr = train.dropna(subset=["y_blowout"] + feats).copy()
    te = test.copy()
    for f in feats:
        med = tr[f].median()
        tr[f] = tr[f].fillna(med)
        te[f] = te[f].fillna(med)
    sc = StandardScaler().fit(tr[feats])
    clf = LogisticRegression(C=1.0, max_iter=500, solver="lbfgs")
    clf.fit(sc.transform(tr[feats]), tr.y_blowout.astype(int))
    p = clf.predict_proba(sc.transform(te[feats]))[:, 1]
    coef = {f: round(float(c), 4) for f, c in zip(feats, clf.coef_[0])}
    return p, coef, len(tr), len(feats)


def main():
    games = {s: build_games(s) for s in SEASONS}
    p_map = {}
    val = {"features": FEATS, "loso": {}, "current_season": {}}

    for s in ["2024", "2025", "2026"]:
        tr = pd.concat([games[x] for x in ["2024", "2025", "2026"] if x != s], ignore_index=True)
        te = games[s]
        p, coef, ntr, nf = fit_predict(tr, te, te[te.game_margin.notna()])
        for gk, pp in zip(te.gkey, p):
            p_map[f"{s}|{gk}"] = round(float(pp), 5)
        ev = te.dropna(subset=["y_blowout"])
        ev_p = p[te.y_blowout.notna().values]
        val["loso"][s] = {
            "train_n": ntr, "n_features": nf, "eval_n": int(len(ev)),
            "base_blowout_rate": round(float(ev.y_blowout.mean()), 4),
            "auc": round(float(roc_auc_score(ev.y_blowout, ev_p)), 4)
            if ev.y_blowout.nunique() > 1 else None,
            "brier": round(float(brier_score_loss(ev.y_blowout, ev_p)), 4) if len(ev) > 10 else None,
        }

    tr = pd.concat([games[x] for x in ["2024", "2025", "2026"]], ignore_index=True)
    te = games["2027"]
    te_cov = te[te.date <= '2026-12-29']
    p, coef, ntr, nf = fit_predict(tr, te, te_cov)
    for gk, pp in zip(te.gkey, p):
        p_map[f"2027|{gk}"] = round(float(pp), 5)
    ev = te.dropna(subset=["y_blowout"])
    ev_p = p[te.y_blowout.notna().values]
    val["current_season"] = {
        "train_n": ntr, "n_features": nf, "eval_n": int(len(ev)),
        "date_max_scored": str(ev.date.max()) if len(ev) else None,
        "base_blowout_rate": round(float(ev.y_blowout.mean()), 4) if len(ev) else None,
        "auc": round(float(roc_auc_score(ev.y_blowout, ev_p)), 4)
        if len(ev) and ev.y_blowout.nunique() > 1 else None,
        "brier": round(float(brier_score_loss(ev.y_blowout, ev_p)), 4) if len(ev) else None,
        "coef": coef,
    }
    if len(ev) >= 50:
        q = pd.qcut(ev_p, 5, labels=False, duplicates="drop")
        cal = []
        for b in sorted(np.unique(q)):
            m = q == b
            cal.append({"bin": int(b), "n": int(m.sum()),
                        "p_mean": round(float(ev_p[m].mean()), 3),
                        "actual_blowout_rate": round(float(ev.y_blowout.values[m].mean()), 3)})
        val["current_season"]["calibration_quintiles"] = cal

    json.dump({"p_by_season_gkey": p_map, "validation": val},
              open(f"{C.WORK}/blowout_model.json", "w"), indent=1)
    print(json.dumps(val, indent=1)[:3800])
    print("saved p for", len(p_map), "games")


if __name__ == "__main__":
    main()
