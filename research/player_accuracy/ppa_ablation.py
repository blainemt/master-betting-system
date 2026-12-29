"""Ablation: how much of model D's gain over the market is just a constant under-bias intercept (FBQ-011 style)?
D0 = intercept-only residual logit(p)=logit(p_mkt)+b0 fit on the same prior OOS seasons. Also D_noint = residual features only, b0 forced 0.
Writes eval_residual_ablation.csv and adds p_D0 to /tmp/ppa_ev.pkl for grading."""
import numpy as np, pandas as pd
from scipy import optimize
from player_engine import logit, sig, brier, ll, cluster_ci, RES_FEATS, Residual, STATS
import os
OUT = os.path.dirname(os.path.abspath(__file__))
b = pd.read_pickle("/tmp/ppa_b.pkl"); ev = pd.read_pickle("/tmp/ppa_ev.pkl")


def fit_b0(off, y):
    f = lambda c: -(y * np.log(sig(off + c)) + (1 - y) * np.log(1 - sig(off + c))).sum()
    return optimize.minimize_scalar(f, bounds=(-1, 1), method="bounded").x


class ResidualNoInt(Residual):
    def fit(self, Z, off, y):
        self.mu, self.sd = Z.mean(0), Z.std(0) + 1e-9; Zs = (Z - self.mu) / self.sd

        def f(w):
            p = sig(off + Zs @ w)
            return (-(y * np.log(np.clip(p, 1e-12, 1)) + (1 - y) * np.log(np.clip(1 - p, 1e-12, 1))).sum() + self.lam * (w ** 2).sum(),
                    Zs.T @ (p - y) + 2 * self.lam * w)
        self.w = optimize.minimize(f, np.zeros(Zs.shape[1]), jac=True, method="L-BFGS-B").x; return self

    def predict(self, Z, off):
        return sig(off + ((Z - self.mu) / self.sd) @ self.w)


ev["p_D0"] = np.nan; ev["p_Dni"] = np.nan; b0s = []
for name, trn in [("2024-25", ["2023-24H2"]), ("2025-26", ["2023-24H2", "2024-25"])]:
    for s in STATS:
        t1 = b[b.fold.isin(trn) & (b.stat == s)]; m = (ev.fold == name) & (ev.stat == s)
        c = fit_b0(logit(t1.p_A.values), t1.y.values); b0s.append(dict(fold=name, stat=s, b0=c))
        ev.loc[m, "p_D0"] = sig(logit(ev.loc[m, "p_A"].values) + c)
        R = ResidualNoInt().fit(t1[RES_FEATS].values, logit(t1.p_A.values), t1.y.values)
        ev.loc[m, "p_Dni"] = R.predict(ev.loc[m, RES_FEATS].values, logit(ev.loc[m, "p_A"].values))
rows = []
for fold in ["2024-25", "2025-26", "pooled"]:
    for s in STATS + ["all"]:
        e = ev if fold == "pooled" else ev[ev.fold == fold]
        if s != "all": e = e[e.stat == s]
        y = e.y.values; row = dict(fold=fold, stat=s.upper(), n=len(e))
        for M, ref in [("D0", "A"), ("D", "A"), ("Dni", "A"), ("D", "D0")]:
            d = brier(e[f"p_{M}"].values, y) - brier(e[f"p_{ref}"].values, y)
            mu, lo, hi = cluster_ci(d, e.gid.values, 500)
            row[f"dbrier_{M}_vs_{ref}"] = mu; row[f"lo_{M}_vs_{ref}"] = lo; row[f"hi_{M}_vs_{ref}"] = hi
        rows.append(row)
pd.DataFrame(rows).to_csv(f"{OUT}/eval_residual_ablation.csv", index=False)
pd.DataFrame(b0s).to_csv(f"{OUT}/eval_residual_intercepts.csv", index=False)
ev.to_pickle("/tmp/ppa_ev.pkl")
print(pd.DataFrame(rows).to_string(float_format=lambda x: f"{x:.5f}"))
print(pd.DataFrame(b0s).round(4).to_string())
