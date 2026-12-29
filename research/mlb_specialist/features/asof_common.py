"""Shared as-of helpers. Rule: a feature for a game on date D only uses rows with date < D."""
import os, re, numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
YRS = list(range(2018, 2027))
SLOT_PA = {1: 4.65, 2: 4.55, 3: 4.45, 4: 4.35, 5: 4.25, 6: 4.13, 7: 4.01, 8: 3.90, 9: 3.77}  # typical PA by lineup slot

def load(kind, yrs=YRS):
    fs = [f'{D}/{kind}_{y}.parquet' if kind.startswith('sc_agg') else f'{D}/{kind}/{y}.parquet' for y in yrs]
    return pd.concat([pd.read_parquet(f) for f in fs if os.path.exists(f) and os.path.getsize(f) > 0], ignore_index=True)

def sc(kind):  # kind 'pg' or 'bg'
    fs = [f'{D}/sc_agg/{kind}_{y}.parquet' for y in YRS if os.path.exists(f'{D}/sc_agg/{kind}_{y}.parquet')]
    d = pd.concat([pd.read_parquet(f) for f in fs], ignore_index=True); d['date'] = pd.to_datetime(d.game_date); return d

def games():
    g = load('games'); g = g[g.game_type.isin(['R', 'F', 'D', 'L', 'W'])].copy(); g['date'] = pd.to_datetime(g.official_date)
    w = g.wx_wind.fillna('').str.extract(r'(\d+)\s*mph,?\s*(.*)'); spd = pd.to_numeric(w[0], errors='coerce').fillna(0); dr = w[1].fillna('')
    g['wind_out'] = spd * np.select([dr.str.startswith('Out'), dr.str.startswith('In')], [1, -1], 0)
    g['wind_cross'] = spd * dr.isin(['L To R', 'R To L']).astype(int)
    g['roof'] = g.wx_condition.isin(['Dome', 'Roof Closed']).astype(int)
    g['precip'] = g.wx_condition.isin(['Rain', 'Drizzle', 'Snow']).astype(int)
    return g

def prior_sums(df, keys, cols, date='date'):
    """Totals per key over strictly earlier dates (rows on the same date are excluded). Returns one row per key+date."""
    d = df.groupby(keys + [date])[cols].sum().reset_index().sort_values(keys + [date])
    d[cols] = (d.groupby(keys)[cols].cumsum() - d[cols]).values
    return d

def asof_merge(left, right, keys, cols, date='date', suffix=''):
    """For each left row, the latest right row (per key) with right.date < left.date; right = output of prior_sums advanced by one day
    is avoided by using totals INCLUDING that date then merge_asof with allow_exact_matches=False."""
    left = left.copy(); right = right.copy(); orig = left[keys + [date]].copy()
    for k in keys:
        if pd.api.types.is_numeric_dtype(left[k]) or pd.api.types.is_numeric_dtype(right[k]):
            left[k] = pd.to_numeric(left[k], errors='coerce').astype('float64'); right[k] = pd.to_numeric(right[k], errors='coerce').astype('float64')
        else: left[k] = left[k].astype(str); right[k] = right[k].astype(str)
    left[date] = pd.to_datetime(left[date]).astype('datetime64[ns]'); right[date] = pd.to_datetime(right[date]).astype('datetime64[ns]')
    right = right.dropna(subset=keys)
    r = right.groupby(keys + [date])[cols].sum().reset_index().sort_values(date)
    r[cols] = r.sort_values(keys + [date]).groupby(keys)[cols].cumsum().reindex(r.index)
    l = left.reset_index().sort_values(date)
    m = pd.merge_asof(l, r.rename(columns={c: c + suffix for c in cols}), on=date, by=keys, allow_exact_matches=False, direction='backward')
    m = m.sort_values('index').set_index('index').rename_axis(None)
    m[keys + [date]] = orig.loc[m.index].values if len(keys) > 1 else orig.loc[m.index]
    for c in keys + [date]: m[c] = m[c].astype(orig[c].dtype)
    return m
