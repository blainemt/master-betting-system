"""Stage 1: expected minutes E[MIN] and minutes uncertainty SD[MIN] (LightGBM, leak-free pregame features)."""
import numpy as np, lightgbm as lgb
from features import MIN_FEATS

P = dict(objective="regression", learning_rate=0.04, num_leaves=31, min_data_in_leaf=200, feature_fraction=0.8,
         bagging_fraction=0.8, bagging_freq=1, lambda_l2=5.0, verbose=-1, seed=20261217, num_threads=1)


class MinutesModel:
    def __init__(self, feats=MIN_FEATS, rounds=500):
        self.feats, self.rounds = feats, rounds

    def fit(self, tr):
        tr = tr.sort_values("date")
        cut = tr.date.iloc[len(tr) // 2]
        a, b = tr[tr.date < cut], tr[tr.date >= cut]
        inner = lgb.train(P, lgb.Dataset(a[self.feats], a["min"]), self.rounds)
        res = np.abs(b["min"].values - inner.predict(b[self.feats]))
        sp = dict(P, objective="regression_l1")
        self.sd_model = lgb.train(sp, lgb.Dataset(b[self.feats].assign(e_min=inner.predict(b[self.feats])), res), 300)
        self.m = lgb.train(P, lgb.Dataset(tr[self.feats], tr["min"]), self.rounds)
        return self

    def predict(self, X):
        e = np.clip(self.m.predict(X[self.feats]), 0.5, 48)
        sd = self.sd_model.predict(X[self.feats].assign(e_min=e)) * 1.2533  # MAD->SD (normal)
        return e, np.clip(sd, 1.0, 20)
