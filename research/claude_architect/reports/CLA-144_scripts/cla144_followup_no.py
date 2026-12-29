#!/usr/bin/env python3
"""CLA-144 follow-up: robustness of the one real-leg signal (points NO ceilings on high self-creators).

Reads legs144.csv (written by cla144_eval_legs.py) and feat144.jsonl. Read-only elsewhere.
"""
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[_v] = "1"

import json
import math
import re
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, "/workspace/master-betting/research/claude_architect/reports/CLA-144_scripts")
from cla144_eval_legs import cl_mean, cl_diff, ols_cl, logit_fit, lgt, nk, OUT  # noqa: E402

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 400)
pd.set_option("display.max_columns", 40)


def main():
    L = pd.read_csv(OUT + "legs144.csv", dtype={"gid": str, "g": str})
    extra = []
    with open(OUT + "feat144.jsonl") as f:
        for line in f:
            r = json.loads(line)
            if r["se"] != "2627":
                continue
            ft = r["f"]
            wp = ft.get("wp") or []
            extra.append({"g": r["g"], "nk": nk(r.get("nm")), "fga_pg": ft.get("fga_pg"), "sdw": float(np.std(wp, ddof=1)) if len(wp) > 2 else np.nan,
                          "mx": max(wp) if wp else np.nan, "id": r["id"], "pts": r["pts"], "pos": r.get("pos")})
    E = pd.DataFrame(extra)
    L = L.merge(E, left_on=["gid", "nk"], right_on=["g", "nk"], how="left", suffixes=("", "_e"))
    N = L[(L.market == "player_points") & (L.side == "no")].copy()
    N["e"] = N.hit - N.mid
    N["ratio"] = N.thr / N.mu.clip(lower=2)
    N["zdist"] = (N.thr - N.mu) / N.sdw.clip(lower=2)
    print("points NO legs", len(N), "dates", N.sd.nunique(), "players", N.nk.nunique())
    dates = sorted(N.sd.unique())
    half = {d: (0 if i < len(dates) // 2 else 1) for i, d in enumerate(dates)}
    N["half"] = N.sd.map(half)
    out = []

    def cell(lab, S):
        if len(S) == 0:
            return
        m, se, n, g = cl_mean(S.e, S.sd)
        m2, se2, _, g2 = cl_mean(S.e, S.nk)
        ma, sea, _, _ = cl_mean(S.hit - S.ask, S.sd)
        out.append({"cell": lab, "n": n, "dates": g, "players": g2, "ask": round(S.ask.mean(), 4), "mid": round(S.mid.mean(), 4), "hit": round(S.hit.mean(), 4),
                    "hit_minus_ask": round(ma, 4), "hit_minus_mid": round(m, 4), "se_date": round(se, 4) if se == se else np.nan,
                    "se_player": round(se2, 4) if se2 == se2 else np.nan, "z_date": round(m / se, 2) if se == se and se > 0 else np.nan,
                    "z_player": round(m / se2, 2) if se2 == se2 and se2 > 0 else np.nan, "mu": round(S.mu.mean(), 1), "thr": round(S.thr.mean(), 1)})

    tn = {0: "low", 1: "mid", 2: "high"}
    for bn, bf in (("ask>=0.90", N.ask >= 0.90), ("0.80<=ask<0.90", (N.ask >= 0.80) & (N.ask < 0.90)), ("0.50<=ask<0.80", (N.ask >= 0.50) & (N.ask < 0.80)), ("all asks", N.ask > 0)):
        for t in (0, 1, 2):
            cell("%s | sca_sh %s" % (bn, tn[t]), N[bf & (N.t_sca_sh == t)])
    for h in (0, 1):
        for t in (0, 2):
            cell("ask>=0.90 | date half %d (%s..%s) | sca_sh %s" % (h + 1, min(d for d in dates if half[d] == h), max(d for d in dates if half[d] == h), tn[t]),
                 N[(N.ask >= 0.90) & (N.half == h) & (N.t_sca_sh == t)])
    for h in (0, 1):
        for t in (0, 2):
            cell("all asks | date half %d | sca_sh %s" % (h + 1, tn[t]), N[(N.half == h) & (N.t_sca_sh == t)])
    for rl, rf in (("thr<=20", N.thr <= 20), ("thr 25-30", (N.thr >= 25) & (N.thr <= 30)), ("thr>=35", N.thr >= 35)):
        for t in (0, 1, 2):
            cell("ask>=0.90 | %s | sca_sh %s" % (rl, tn[t]), N[(N.ask >= 0.90) & rf & (N.t_sca_sh == t)])
    cell("gate-eligible (thr>=35, ask>=0.92) | all", N[(N.thr >= 35) & (N.ask >= 0.92)])
    for t in (0, 1, 2):
        cell("gate-eligible (thr>=35, ask>=0.92) | sca_sh %s" % tn[t], N[(N.thr >= 35) & (N.ask >= 0.92) & (N.t_sca_sh == t)])
    for ml, mf in (("mu<12", N.mu < 12), ("mu 12-20", (N.mu >= 12) & (N.mu < 20)), ("mu>=20", N.mu >= 20)):
        for t in (0, 1, 2):
            cell("ask>=0.90 | %s | sca_sh %s" % (ml, tn[t]), N[(N.ask >= 0.90) & mf & (N.t_sca_sh == t)])
    for t in (0, 1, 2):
        cell("ask>=0.90 | sc_efg %s" % tn[t], N[(N.ask >= 0.90) & (N.t_sc_efg == t)])
        cell("ask>=0.90 | od_sh %s" % tn[t], N[(N.ask >= 0.90) & (N.t_od_sh == t)])
    cell("ask>=0.90 | sca_sh high AND sc_efg high", N[(N.ask >= 0.90) & (N.t_sca_sh == 2) & (N.t_sc_efg == 2)])
    cell("ask>=0.90 | sca_sh high AND sc_efg not high", N[(N.ask >= 0.90) & (N.t_sca_sh == 2) & (N.t_sc_efg != 2)])
    cell("ask>=0.90 | sca_sh not high AND sc_efg high", N[(N.ask >= 0.90) & (N.t_sca_sh != 2) & (N.t_sc_efg == 2)])
    C = pd.DataFrame(out)
    C.to_csv(OUT + "followup_no_cells.csv", index=False)
    print(C.to_string(index=False))

    # OLS with rivals
    print("\nOLS (hit - mid) on standardised regressors, points NO legs")
    res = []
    for bn, S in (("ask>=0.90", N[N.ask >= 0.90]), ("all asks", N)):
        S = S.dropna(subset=["sca_sh", "mu", "fga_pg", "pmin", "ratio", "zdist", "sc_efg", "od_sh"])
        z = lambda c: ((S[c] - S[c].mean()) / (S[c].std() + 1e-9)).to_numpy()
        specs = {"sca_sh alone": ["sca_sh"], "mu alone": ["mu"], "fga_pg alone": ["fga_pg"], "zdist alone": ["zdist"],
                 "sca_sh + mu": ["sca_sh", "mu"], "sca_sh + fga_pg": ["sca_sh", "fga_pg"], "sca_sh + zdist": ["sca_sh", "zdist"],
                 "sca_sh + mu + fga_pg + pmin + zdist + mid": ["sca_sh", "mu", "fga_pg", "pmin", "zdist", "mid"],
                 "od_sh + mu + fga_pg + pmin + zdist + mid": ["od_sh", "mu", "fga_pg", "pmin", "zdist", "mid"],
                 "sc_efg + mu + fga_pg + pmin + zdist + mid": ["sc_efg", "mu", "fga_pg", "pmin", "zdist", "mid"]}
        y = S.e.to_numpy(dtype=float)
        for sn, cols in specs.items():
            X = np.column_stack([np.ones(len(S))] + [z(c) for c in cols])
            be, sv = ols_cl(y, X, S.sd)
            be2, sv2 = ols_cl(y, X, S.nk)
            for c, b, s, s2 in zip(cols, be[1:], sv[1:], sv2[1:]):
                res.append({"band": bn, "spec": sn, "term": c, "n": len(S), "coef_per_sd": round(b, 4), "z_date": round(b / s, 2), "z_player": round(b / s2, 2)})
    R = pd.DataFrame(res)
    R.to_csv(OUT + "followup_no_ols.csv", index=False)
    print(R.to_string(index=False))
    print("corr sca_sh~mu %.3f  sca_sh~fga_pg %.3f  sca_sh~zdist %.3f  sca_sh~od_sh %.3f" % (
        N.sca_sh.corr(N.mu), N.sca_sh.corr(N.fga_pg), N.sca_sh.corr(N.zdist), N.sca_sh.corr(N.od_sh)))

    # walk-forward with rivals
    print("\nwalk-forward second stage with rival features, points NO legs")
    wf = []
    arms = {"mid only (recal)": [], "+sca_sh": ["sca_sh"], "+mu": ["mu"], "+fga_pg": ["fga_pg"], "+zdist": ["zdist"], "+mu+fga_pg+zdist": ["mu", "fga_pg", "zdist"],
            "+mu+fga_pg+zdist+sca_sh": ["mu", "fga_pg", "zdist", "sca_sh"]}
    S0 = N.dropna(subset=["sca_sh", "mu", "fga_pg", "zdist"]).copy()
    preds = []
    for i, d in enumerate(dates):
        if i < 5:
            continue
        tr = S0[S0.sd < d]
        te = S0[S0.sd == d]
        if len(tr) < 150 or len(te) == 0:
            continue
        row = {"sd": te.sd.to_numpy(), "hit": te.hit.to_numpy(dtype=float), "mid": te.mid.to_numpy(), "ask": te.ask.to_numpy(), "t": te.t_sca_sh.to_numpy()}
        for an, cols in arms.items():
            mns = {c: tr[c].mean() for c in cols}
            sds = {c: tr[c].std() + 1e-9 for c in cols}
            Xtr = np.column_stack([lgt(tr.mid.to_numpy())] + [((tr[c] - mns[c]) / sds[c]).to_numpy() for c in cols])
            Xte = np.column_stack([lgt(te.mid.to_numpy())] + [((te[c] - mns[c]) / sds[c]).to_numpy() for c in cols])
            w = logit_fit(Xtr, tr.hit.to_numpy(dtype=float))
            row[an] = 1 / (1 + np.exp(-(w[0] + Xte @ w[1:])))
        preds.append(pd.DataFrame(row))
    Q = pd.concat(preds, ignore_index=True)
    Q.to_csv(OUT + "followup_no_wf_rows.csv", index=False)
    for bn, S in (("ask>=0.90", Q[Q.ask >= 0.90]), ("all asks", Q)):
        b0 = (S["mid only (recal)"] - S.hit) ** 2
        for an in arms:
            d, se, n, g = cl_mean((S[an] - S.hit) ** 2 - b0, S.sd)
            wf.append({"band": bn, "arm": an, "n": n, "dates": g, "brier": round(((S[an] - S.hit) ** 2).mean(), 5), "d_vs_recal": round(d, 6),
                       "se": round(se, 6), "z": round(d / se, 2) if se and se > 0 else 0.0, "mean_p": round(S[an].mean(), 4), "hit": round(S.hit.mean(), 4)})
        b1 = (S["+mu+fga_pg+zdist"] - S.hit) ** 2
        d, se, n, g = cl_mean((S["+mu+fga_pg+zdist+sca_sh"] - S.hit) ** 2 - b1, S.sd)
        wf.append({"band": bn, "arm": "sca_sh on top of rivals", "n": n, "dates": g, "brier": np.nan, "d_vs_recal": round(d, 6), "se": round(se, 6),
                   "z": round(d / se, 2), "mean_p": np.nan, "hit": np.nan})
        # calibration of the +sca_sh arm in the high tercile
        for t in (0, 2):
            T = S[S.t == t]
            wf.append({"band": bn, "arm": "calibration in sca_sh %s: mid / recal / +sca_sh" % tn[t], "n": len(T), "dates": T.sd.nunique(),
                       "brier": np.nan, "d_vs_recal": round(T.mid.mean(), 4), "se": round(T["mid only (recal)"].mean(), 4), "z": np.nan,
                       "mean_p": round(T["+sca_sh"].mean(), 4), "hit": round(T.hit.mean(), 4)})
    W = pd.DataFrame(wf)
    W.to_csv(OUT + "followup_no_wf.csv", index=False)
    print(W.to_string(index=False))

    # player concentration in the flagged cell
    print("\nplayer concentration: points NO, ask>=0.90, sca_sh high")
    Fl = N[(N.ask >= 0.90) & (N.t_sca_sh == 2)]
    by = Fl.groupby("player").agg(legs=("hit", "size"), misses=("hit", lambda s: int((1 - s).sum())), ask=("ask", "mean"), mu=("mu", "mean"),
                                  sca_sh=("sca_sh", "mean")).sort_values(["misses", "legs"], ascending=False)
    print(by.head(15).round(3).to_string())
    print("players", len(by), "legs", int(by.legs.sum()), "misses", int(by.misses.sum()), "expected misses at mid", round(float((1 - Fl.mid).sum()), 1),
          "at ask", round(float((1 - Fl.ask).sum()), 1))
    # leave-one-player-out
    lo = []
    for p in by.index:
        S = Fl[Fl.player != p]
        lo.append(S.e.mean())
    print("leave-one-player-out hit-minus-mid range: %.4f .. %.4f (full %.4f)" % (min(lo), max(lo), Fl.e.mean()))
    # unique game-player events (several rungs of one player in one game are one event)
    ev = Fl.groupby(["gid", "player"]).agg(legs=("hit", "size"), misses=("hit", lambda s: int((1 - s).sum())), pts=("pts", "first"), mu=("mu", "first"))
    print("unique player-games in flagged cell", len(ev), "with any miss", int((ev.misses > 0).sum()))
    Lo = N[(N.ask >= 0.90) & (N.t_sca_sh == 0)]
    ev0 = Lo.groupby(["gid", "player"]).agg(legs=("hit", "size"), misses=("hit", lambda s: int((1 - s).sum())))
    print("unique player-games in low cell", len(ev0), "with any miss", int((ev0.misses > 0).sum()))

    # same check on points YES floors for completeness (does the creator under-hit floors too?)
    Y = L[(L.market == "player_points") & (L.side == "yes")].copy()
    Y["e"] = Y.hit - Y.mid
    out2 = []
    for bn, bf in (("ask>=0.90", Y.ask >= 0.90), ("ask>=0.85", Y.ask >= 0.85), ("all asks", Y.ask > 0)):
        for t in (0, 1, 2):
            S = Y[bf & (Y.t_sca_sh == t)]
            if len(S) == 0:
                continue
            m, se, n, g = cl_mean(S.e, S.sd)
            out2.append({"cell": "points YES %s | sca_sh %s" % (bn, tn[t]), "n": n, "dates": g, "ask": round(S.ask.mean(), 4), "hit": round(S.hit.mean(), 4),
                         "hit_minus_mid": round(m, 4), "se": round(se, 4)})
    print(pd.DataFrame(out2).to_string(index=False))


if __name__ == "__main__":
    main()
