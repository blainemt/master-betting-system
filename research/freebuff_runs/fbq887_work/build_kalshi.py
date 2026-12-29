# FBQ-887 work builder: Kalshi Dec-2026 NHL totals rung-level dataset
import pandas as pd, numpy as np, glob
from datetime import datetime
B = 'research/runpod_gpu/batch19_build/data/'
OUT = 'research/freebuff_runs/fbq887_work/'
QTL = 'research/model_continuous/quote_time_log/log/'

# ---- Dec 3-26 from kalshi_pregame_snapshots ----
k = pd.read_parquet(B + 'kalshi_pregame_snapshots.parquet',
                    columns=['snapshot_id', 'series', 'ticker', 'game_start_utc', 'minutes_to_tip', 'side', 'bid', 'ask'])
t = k[k['series'] == 'KXNHLTOTAL'].copy()
t['snap_ts'] = pd.to_datetime(t['snapshot_id'], format='%Y%m%dT%H%MZ', utc=True)
p1 = t.pivot_table(index=['snap_ts', 'ticker', 'game_start_utc', 'minutes_to_tip'], columns='side',
                   values=['bid', 'ask'], aggfunc='first').reset_index()
p1.columns = ['_'.join(c).strip('_') if isinstance(c, tuple) else c for c in p1.columns]
p1 = p1.rename(columns={'bid_yes': 'yes_bid', 'ask_yes': 'yes_ask', 'bid_no': 'no_bid', 'ask_no': 'no_ask'})
p1['src'] = 'snapshots_parquet'

# ---- Dec 27 from quote_time_log ----
files = [f for f in sorted(glob.glob(QTL + 'snap_2026122*.parquet'))]
recs = []
for f in files:
    x = pd.read_parquet(f, columns=['snapshot_ts_utc', 'sport', 'market_type', 'event_ticker', 'ticker', 'line',
                                    'game_date_pt', 'game_start_utc', 'side', 'bid', 'ask',
                                    'yes_bid', 'yes_ask', 'no_bid', 'no_ask', 'minutes_to_tip'])
    n = x[(x['sport'] == 'NHL') & (x['market_type'] == 'total') & (x['event_ticker'].str.contains('26DEC27'))]
    if len(n):
        recs.append(n)
if recs:
    q = pd.concat(recs)
    q = q.drop_duplicates(['snapshot_ts_utc', 'ticker'])
    q['snap_ts'] = pd.to_datetime(q['snapshot_ts_utc'], utc=True)
    p2 = q[['snap_ts', 'ticker', 'game_start_utc', 'minutes_to_tip', 'yes_bid', 'yes_ask', 'no_bid', 'no_ask']].copy()
    p2['src'] = 'quote_time_log'
    w = pd.concat([p1, p2], ignore_index=True)
else:
    w = p1
w['game_start'] = pd.to_datetime(w['game_start_utc'], utc=True)
w = w[w['snap_ts'] < w['game_start']].copy()
w['et_date'] = w['game_start'].dt.tz_convert('America/New_York').dt.date.astype(str)
w['ev'] = w['ticker'].str.rsplit('-', n=1).str[0]
w['rung'] = w['ticker'].str.rsplit('-', n=1).str[1].astype(int)
w['line'] = w['rung'] - 0.5
cut = pd.to_datetime(w['et_date'] + ' 15:00:00', utc=True)  # 10:00 ET (EST) = 15:00 UTC
wm = w[w['snap_ts'] < cut].sort_values('snap_ts').groupby('ticker').tail(1)
wa = w[w['snap_ts'] >= cut].sort_values('snap_ts').groupby('ticker').head(1)
wc = w.sort_values('snap_ts').groupby('ticker').tail(1)
tr = w[['ticker', 'ev', 'line', 'rung', 'et_date', 'game_start_utc']].drop_duplicates('ticker')
for name, df in [('m', wm), ('a', wa), ('c', wc)]:
    dd = df[['ticker', 'snap_ts', 'minutes_to_tip', 'yes_bid', 'yes_ask', 'no_bid', 'no_ask']].copy()
    dd.columns = ['ticker'] + [f'{name}_{c}' for c in dd.columns[1:]]
    tr = tr.merge(dd, on='ticker', how='left')
tr['minutes_to_tip'] = tr['c_minutes_to_tip']

# ---- parse event -> date/teams ----
k2b = {'NJ': 'NJD', 'LA': 'LAK', 'TB': 'TBL', 'SJ': 'SJS'}
kcodes = ['ANA', 'BOS', 'BUF', 'CAR', 'CBJ', 'CGY', 'CHI', 'COL', 'DAL', 'DET', 'EDM', 'FLA', 'LA', 'MIN', 'MTL',
          'NJ', 'NSH', 'NYI', 'NYR', 'OTT', 'PHI', 'PIT', 'SEA', 'SJ', 'STL', 'TB', 'TOR', 'UTA', 'VAN', 'VGK', 'WSH', 'WPG']
def parse_ev(e):
    ds = e.split('-')[1]
    dd = datetime.strptime(ds[:7], '%y%b%d').date().isoformat()
    rest = ds[7:]
    for a in kcodes:
        if rest.startswith(a):
            bb = rest[len(a):]
            if bb in kcodes:
                return dd, k2b.get(a, a), k2b.get(bb, bb)
    return None
tr[['gdate', 'away', 'home']] = tr['ev'].apply(lambda e: pd.Series(parse_ev(e)))

# ---- join master games ----
m = pd.read_pickle(OUT + 'master_games.pkl')
m['date'] = m['date'].astype(str)
m['gid'] = m['gid'].astype(str)
keep = ['gid', 'season', 'date', 'away', 'home', 'total', 'start_utc',
        'n_backup_sharemax', 'n_backup_tg', 'n_notn1',
        'a_backup_sharemax', 'h_backup_sharemax', 'a_backup_tg', 'h_backup_tg',
        'a_isn1_clean', 'h_isn1_clean', 'a_share_max', 'h_share_max', 'a_share_teamgames', 'h_share_teamgames',
        'a_goalie', 'h_goalie', 'a_q', 'h_q', 'qsum', 'pace5', 'b2b_any', 'rest_diff', 'luck5', 'goals5',
        'shots5_sum', 'a_sf5', 'a_sa5', 'h_sf5', 'h_sa5']
tr = tr.merge(m[keep], left_on=['gdate', 'away', 'home'], right_on=['date', 'away', 'home'], how='left')
print('kalshi tickers', len(tr), 'events', tr['ev'].nunique(), 'matched', tr['gid'].notna().sum())
# main line: closest to 50/50 at close
tr['c_ymid'] = (tr['c_yes_bid'] + tr['c_yes_ask']) / 2.0
tr['c_rank'] = tr.groupby('ev')['c_ymid'].transform(lambda s: (s - 0.5).abs().rank(method='min'))
tr['main'] = tr['c_rank'] == 1
tr['out_over'] = (tr['total'] > tr['line']).astype(float)
# drift
for s1, s2 in [('m', 'a'), ('a', 'c'), ('m', 'c')]:
    tr[f'd_{s1}{s2}_yes'] = tr[f'{s2}_yes_ask'] - tr[f'{s1}_yes_ask']
    tr[f'd_{s1}{s2}_no'] = tr[f'{s2}_no_ask'] - tr[f'{s1}_no_ask']
tr['d_mc_ymid'] = ((tr['c_yes_bid'] + tr['c_yes_ask']) / 2) - ((tr['m_yes_bid'] + tr['m_yes_ask']) / 2)
# tail flag: morning NO ask 0.80..0.96
tr['tail_no'] = tr['m_no_ask'].between(0.80, 0.96)
tr.to_pickle(OUT + 'kalshi_rungs.pkl')
ev = tr.drop_duplicates('ev').copy()
ev.to_pickle(OUT + 'kalshi_events.pkl')
print('events', ev['ev'].nunique(), 'dates', ev['et_date'].nunique())
print('by date', ev.groupby('et_date').size().to_dict())
print('backup dist events', ev['n_backup_sharemax'].value_counts().to_dict())
print('backup dist by split (train<=12-10)', ev.assign(sp=np.where(ev['et_date'] <= '2026-12-10', 'train', 'test')).groupby(['sp', 'n_backup_sharemax']).size().to_dict())
print('dates test', sorted(ev.loc[ev['et_date'] > '2026-12-10', 'et_date'].unique()))
print('morning coverage events', ev['m_snap_ts'].notna().sum(), 'post10', ev['a_snap_ts'].notna().sum(), 'close', ev['c_snap_ts'].notna().sum())
print('m missing events', ev.loc[ev['m_snap_ts'].isna(), 'ev'].tolist()[:10])
