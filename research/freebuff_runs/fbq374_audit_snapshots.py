"""FBQ-374 Read-only audit of early vs closing snapshot coverage in odds_hist.db."""
import sqlite3
import numpy as np
import pandas as pd

DB = 'file:/workspace/master-betting/data/odds_hist.db?mode=ro'
con = sqlite3.connect(DB, uri=True)
q = pd.read_sql_query(
    "select sport,event_id,commence_time,snapshot_ts,book,market,player,line,over_price,under_price "
    "from prop_lines", con)
ev = pd.read_sql_query("select sport,event_id,commence_time,home,away from events", con)
con.close()

q['ct'] = pd.to_datetime(q.commence_time, utc=True)
q['st'] = pd.to_datetime(q.snapshot_ts, utc=True)
q['lead_h'] = (q.ct - q.st).dt.total_seconds() / 3600.0

def imp(x):
    x = np.asarray(x, float)
    return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, -x / (-x + 100.0), np.nan))
q['po'] = imp(q.over_price)
q['pu'] = imp(q.under_price)
q = q.dropna(subset=['po', 'pu', 'line'])
q = q[(q.po > 0) & (q.pu > 0) & (q.po < 1) & (q.pu < 1)]
q['nv'] = q.po / (q.po + q.pu)

print('valid rows', len(q))
for sp, g in q.groupby('sport'):
    e = g.groupby('event_id').agg(
        tip=('ct', 'first'), n_all=('lead_h', 'size'),
        n_e12=('lead_h', lambda s: (s >= 12).sum()),
        n_e6=('lead_h', lambda s: (s > 6).sum()),
        n_e612=('lead_h', lambda s: ((s > 6) & (s <= 12)).sum()),
        n_close=('lead_h', lambda s: ((s >= 0) & (s < 1)).sum()),
    )
    e['date'] = e.tip.dt.tz_convert('America/New_York').dt.tz_localize(None).dt.strftime('%Y-%m-%d')
    sel = e[(e.n_e6 > 0) & (e.n_close > 0)]
    print('===', sp, 'events', len(e), 'early>6h', (e.n_e6 > 0).sum(),
          'early>=12h', (e.n_e12 > 0).sum(), 'early6-12h', (e.n_e612 > 0).sum(),
          'early+close', len(sel), 'date range', sel.date.min(), sel.date.max())
    sub = g[g.event_id.isin(sel.index)]
    # unique capture times in early and close
    ets = sub[sub.lead_h > 6].groupby('event_id').st.nunique()
    cts = sub[sub.lead_h < 1].groupby('event_id').st.nunique()
    print('  early snap_ts/event median/max', ets.median(), ets.max(),
          'close snap_ts/event median/max', cts.median(), cts.max())
    print('  lead_h early quantiles', np.round(sub[sub.lead_h > 6].lead_h.quantile([0, .1, .5, .9, 1]).values, 2),
          'close', np.round(sub[sub.lead_h < 1].lead_h.quantile([0, .1, .5, .9, 1]).values, 3))
    # same-line early/close pairing
    k = ['event_id', 'book', 'market', 'player', 'line']
    op = sub[sub.lead_h > 6].sort_values('lead_h', ascending=False).drop_duplicates(k, keep='last')
    cl = sub[sub.lead_h < 1].sort_values('lead_h').drop_duplicates(k, keep='last')
    m = op.merge(cl, on=k, suffixes=('_op', '_cl'))
    print('  same (event,book,market,player,line) pairs', len(m), 'books', m.book.nunique(),
          'd_nv mean/std', round(float((m.nv_cl - m.nv_op).mean()), 5),
          round(float((m.nv_cl - m.nv_op).std()), 5))
