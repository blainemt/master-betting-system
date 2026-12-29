"""Regular-season (non-early) CBB reliability cohort.

p_cal is the n-weighted observed rate from reliability.csv cohort 'all'
minus early_min_games_lt5. The 'all' cohort mixes early-season games and
overstates regular-season spread and moneyline reliability by 5-10 pts
(Blindspots 2026-12-03, research/blindspots/2026-12-03_cbb-pcal-all-cohort-overstates-spreads.md).
Totals are essentially unchanged.
"""
from pathlib import Path
import pandas as pd

def _csv_path():
    here = Path(__file__).with_name('reliability.csv')
    if here.exists():
        return here
    return Path('/workspace/master-betting/research/cbb/reliability.csv')


CSV = _csv_path()


def regular_table(df=None):
    if df is None:
        df = pd.read_csv(CSV)
    # Prefer an explicit cohort written by evaluate.py; otherwise derive n-weighted all-minus-early.
    explicit = df[df.cohort == 'regular']
    if len(explicit):
        return explicit.copy()
    all_ = df[df.cohort == 'all']
    early = df[df.cohort == 'early_min_games_lt5']
    rows = []
    for r in all_.itertuples():
        e = early[(early.kind == r.kind) & (early.bucket == r.bucket)]
        n_all, obs_all, pred_all = float(r.n), float(r.observed), float(r.predicted)
        if len(e):
            n_e = float(e.n.iloc[0])
            obs_e = float(e.observed.iloc[0])
            pred_e = float(e.predicted.iloc[0])
        else:
            n_e = obs_e = pred_e = 0.0
        n = n_all - n_e
        if n <= 0:
            obs, pred, n = obs_all, pred_all, n_all
        else:
            obs = (n_all * obs_all - n_e * obs_e) / n
            pred = (n_all * pred_all - n_e * pred_e) / n
        obs = min(1.0, max(0.0, obs))
        pred = min(1.0, max(0.0, pred))
        rows.append(dict(cohort='regular', kind=r.kind, bucket=r.bucket, n=n, predicted=pred, observed=obs, gap=obs - pred))
    return pd.DataFrame(rows)


def _bucket(table, kind, p):
    sub = table[table.kind == kind]
    for r in sub.itertuples():
        lo, hi = [float(x.strip('%')) / 100 for x in r.bucket.split('-')]
        if lo <= p < hi + (1e-9 if hi >= 1 else 0):
            return float(r.observed), float(r.n)
    return None, 0


_REG = None
_ALL = None


def _tables():
    global _REG, _ALL
    if _REG is None:
        raw = pd.read_csv(CSV)
        _REG = regular_table(raw)
        _ALL = raw[raw.cohort == 'all']
    return _REG, _ALL


def bucket_obs(kind, p, table=None):
    """Observed hit rate and n in the regular-season (non-early) cohort."""
    if table is None:
        table, _ = _tables()
    return _bucket(table, kind, p)


def bucket_obs_all(kind, p, table=None):
    """Observed hit rate in the mixed 'all' cohort (legacy, overstates spreads/ML)."""
    if table is None:
        _, table = _tables()
    return _bucket(table, kind, p)


def recalibrate_leg(leg, table=None, table_all=None):
    """Rewrite p_cal to the regular-season bucket; keep p_cal_all for comparison."""
    p = float(leg['model_p'])
    obs, n = bucket_obs(leg['kind'], p, table)
    obs_all, n_all = bucket_obs_all(leg['kind'], p, table_all)
    out = dict(leg)
    out['p_cal'] = obs
    out['p_cal_regular'] = obs
    out['p_cal_all'] = obs_all if obs_all is not None else leg.get('p_cal')
    out['n_bucket'] = n
    out['n_bucket_all'] = n_all
    out['cal_cohort'] = 'regular'
    return out


def cbb_cal_use(ask, p_cal):
    """Builder policy: CBB cal_use is min(ask, p_cal_regular), never the raw ask."""
    if ask is None or p_cal is None:
        return None
    return min(float(ask), float(p_cal))
