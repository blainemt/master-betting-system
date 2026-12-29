"""Offline own-model recalibration and abstaining near-lock classifier.

No exchange, credentials, RFQs, orders, source-data writes or serving imports.
Wilson bounds describe calibration cells, not individual-leg guarantees.
"""
import math
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.linear_model import LogisticRegression


def wilson(w, n, z=1.959963984540054):
    if not n:
        return [0.0, 1.0]
    p = w / n
    d = 1 + z*z/n
    c = (p + z*z/(2*n))/d
    h = z*math.sqrt(p*(1-p)/n + z*z/(4*n*n))/d
    return [max(0.0, c-h), min(1.0, c+h)]


def summary(rows, prob='p'):
    n = len(rows)
    if not n:
        return dict(n=0, wins=0, hit=None, wilson95=wilson(0, 0))
    w = sum(r['y'] for r in rows)
    ps = np.array([r[prob] for r in rows], dtype=float)
    y = np.array([r['y'] for r in rows])
    ps = np.clip(ps, 1e-8, 1-1e-8)
    return dict(n=n, wins=w, hit=w/n, wilson95=wilson(w,n),
                mean_p=float(ps.mean()), brier=float(np.mean((ps-y)**2)),
                logloss=float(np.mean(-y*np.log(ps)-(1-y)*np.log1p(-ps))),
                games=len({r.get('event_id', r.get('game')) for r in rows}),
                dates=len({r['date'] for r in rows}))


def frame(rows):
    import pandas as pd
    out = []
    for r in rows:
        p = min(.999, max(.001, r['p']))
        mean = r.get('projected_stat')
        line = r.get('line')
        valid = mean is not None and line is not None and mean > 0
        side = str(r.get('selection', '')).lower()
        sign = -1 if side in ('under', 'no', 'less') else 1
        distance = sign*(mean-line)/math.sqrt(mean+1) if valid else 0
        out.append(dict(logit=math.log(p/(1-p)), distance=max(-8,min(8,distance)),
                        missing_distance=int(not valid), league=r['league'],
                        market=r['market'], side=side))
    return pd.DataFrame(out)


class NearLock:
    def fit(self, train, calibration):
        self.pre = make_pipeline(ColumnTransformer([
            ('num', StandardScaler(), ['logit', 'distance', 'missing_distance']),
            ('cat', OneHotEncoder(handle_unknown='ignore'), ['league', 'market', 'side'])]),
            LogisticRegression(C=.1, max_iter=1000))
        self.pre.fit(frame(train), [r['y'] for r in train])
        scores = self.pre.decision_function(frame(calibration))
        self.cal = LogisticRegression(C=.1, max_iter=1000)
        self.cal.fit(scores.reshape(-1,1), [r['y'] for r in calibration])
        self.cells = {}
        seen = set()
        for r,p in zip(calibration, self.predict(calibration)):
            key = self.cell(r,p)
            # An alternate rung does not provide a new independent player/game trial.
            unit = key+(r['event_id'], r.get('player') or '', r['market'], r['selection'])
            if unit in seen:
                continue
            seen.add(unit)
            self.cells.setdefault(key, []).append(r)
        self.artifact = dict(
            train=summary(train), calibration=summary(calibration),
            feature_names=list(self.pre[0].get_feature_names_out()),
            coefficients=self.pre[1].coef_[0].tolist(), intercept=float(self.pre[1].intercept_[0]),
            calibration_slope=float(self.cal.coef_[0,0]), calibration_intercept=float(self.cal.intercept_[0]),
            cells=[dict(key=list(k), **summary(v)) for k,v in sorted(self.cells.items())],
            promotion='research_only', suggested_real_stake=0)
        return self

    def predict(self, rows):
        if not rows:
            return np.array([])
        scores = self.pre.decision_function(frame(rows))
        return self.cal.predict_proba(scores.reshape(-1,1))[:,1]

    @staticmethod
    def cell(row,p):
        return (row['league'], row['market'], str(row['selection']).lower(), min(19,int(p*20)))

    def classify(self, row, floor=.92):
        p = float(self.predict([row])[0])
        cell = self.cells.get(self.cell(row,p), [])
        evidence = summary(cell)
        passes = (p >= floor and evidence['n'] >= 50 and evidence.get('games',0) >= 30
                  and evidence.get('dates',0) >= 2 and evidence['wilson95'][0] >= floor)
        return dict(p=p, evidence=evidence, floor=floor, near_lock=passes,
                    live_admitted=False, suggested_real_stake=0,
                    reason='historical cell passes; current quotes unvalidated' if passes else 'insufficient independent tail evidence')


def covering_wheel(n, tickets=12, copies=4, seed=20261104):
    """Balanced outcome-blind wheel. Each leg appears exactly copies times.

    k ~= copies*n/tickets. Single-failure survivor lower bound=tickets-copies.
    Returns all ticket slots, including empty ones (empty = held cash in replay).
    """
    if not 0 < copies <= tickets:
        raise ValueError('copies must be within ticket count')
    rng = np.random.default_rng(seed)
    perm = rng.permutation(n)
    out = [[] for _ in range(tickets)]
    for leg in perm:
        # Randomize ties among the least-loaded tickets. A fixed stride equal
        # to copies would accidentally create repeated disjoint tickets.
        tie = rng.random(tickets)
        slots=sorted(range(tickets),key=lambda i:(len(out[i]),tie[i]))[:copies]
        for slot in slots:
            out[slot].append(int(leg))
    return out


def quote_cost(ask_product, retention=.8, fee_rate=.07):
    # Retention is the payout multiple retained, not a discount on purchase cost.
    q = ask_product/retention
    if not 0 < q < 1:
        return None
    return q+fee_rate*q*(1-q)


def kelly(p, multiple):
    if multiple <= 1:
        return 0.0
    return max(0.0, min(1.0, (p*multiple-1)/(multiple-1)))
