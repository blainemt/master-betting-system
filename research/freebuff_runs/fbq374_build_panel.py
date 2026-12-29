"""FBQ-374 Step 1: build strictly causal early/closing snapshot panel (read-only odds_hist.db)."""
import json
import os
import sqlite3
import numpy as np
import pandas as pd

BASE = '/workspace/master-betting'
RUN = BASE + '/research/freebuff_runs'
WORK = RUN + '/fbq374_work'
os.makedirs(WORK, exist_ok=True)
DB = 'file:' + BASE + '/data/odds_hist.db?mode=ro'
TACT = BASE + '/research/matchup_features/cos061_tactical'
BAD_MMDD = {'11-28', '11-29'}


def imp(x):
    x = np.asarray(x, float)
    with np.errstate(divide='ignore', invalid='ignore'):
        return np.where(x > 0, 100.0 / (x + 100.0), np.where(x < 0, -x / (-x + 100.0), np.nan))


def load_odds():
    con = sqlite3.connect(DB, uri=True)
    q = pd.read_sql_query(
        "select sport,event_id,commence_time,snapshot_ts,book,market,player,line,over_price,under_price "
        "from prop_lines", con)
    ev = pd.read_sql_query("select sport,event_id,commence_time,home,away from events", con)
    con.close()
    q['ct'] = pd.to_datetime(q.commence_time, utc=True)
    q['st'] = pd.to_datetime(q.snapshot_ts, utc=True)
    q['lead_h'] = (q.ct - q.st).dt.total_seconds() / 3600.0
    q = q[(q.lead_h >= 0)].copy()
    q['po'] = imp(q.over_price.values)
    q['pu'] = imp(q.under_price.values)
    q = q[np.isfinite(q.po) & np.isfinite(q.pu) & (q.po > 0) & (q.pu > 0) & (q.po < 1) & (q.pu < 1) & q.line.notna()].copy()
    q['nv'] = q.po / (q.po + q.pu)
    q['date_et'] = q.ct.dt.tz_convert('America/New_York').dt.tz_localize(None).dt.strftime('%Y-%m-%d')
    return q, ev


def build_snapshots(q, window, lo, hi=None):
    """Earliest snapshot in window paired with latest <1h closing snapshot, same book+line."""
    w = q[q.lead_h >= lo]
    if hi is not None:
        w = w[w.lead_h <= hi]
    k = ['event_id', 'book', 'market', 'player', 'line']
    op = (w.sort_values('lead_h', ascending=False)
          .drop_duplicates(k, keep='last')[k + ['nv', 'st', 'lead_h', 'sport', 'date_et', 'ct']]
          .rename(columns={'nv': 'p_open', 'st': 'st_open', 'lead_h': 'lead_open'}))
    cl = (q[q.lead_h < 1].sort_values('lead_h')
          .drop_duplicates(k, keep='first')[k + ['nv', 'st', 'lead_h']]
          .rename(columns={'nv': 'p_close', 'st': 'st_close', 'lead_h': 'lead_close'}))
    m = op.merge(cl, on=k, how='inner', validate='one_to_one')
    assert (m.lead_open >= lo - 1e-9).all(), 'early window lookahead violation'
    if hi is not None:
        assert (m.lead_open <= hi + 1e-9).all()
    assert (m.lead_close >= 0).all() and (m.lead_close < 1).all(), 'close lookahead violation'
    assert (m.st_open <= m.st_close).all(), 'snapshot ordering violation'
    kk = ['event_id', 'market', 'player', 'line']
    cons = m.groupby(kk + ['sport', 'date_et'], as_index=False).agg(
        p_open=('p_open', 'mean'), p_close=('p_close', 'mean'),
        n_books=('book', 'nunique'), lead_open=('lead_open', 'mean'),
        lead_close=('lead_close', 'mean'), tip=('ct', 'first'))
    cons = cons[cons.n_books >= 2].copy()
    cons['clv_over'] = cons.p_close - cons.p_open
    cons['window'] = window
    return cons


def load_bridges():
    nba = pd.read_parquet(RUN + '/sharp_legs.parquet',
                          columns=['event_id', 'gid', 'pid', 'player', 'stat', 'actual', 'date', 'season'])
    nba['market'] = nba.stat.map({'pts': 'player_points', 'reb': 'player_rebounds',
                                  'ast': 'player_assists', 'tpm': 'player_threes'})
    nba['season'] = nba.season.astype(str)
    nba['sport'] = 'basketball_nba'

    nhl = pd.read_parquet(RUN + '/fs_nhl_contracts_features.parquet',
                          columns=['event_id', 'gid', 'pid', 'player', 'stat', 'actual', 'date', 'season'])
    nhl['market'] = nhl.stat.map({'sog': 'player_shots_on_goal', 'pts': 'player_points',
                                  'goals': 'player_goals'})
    nhl['season'] = nhl.season.astype(str)
    nhl['sport'] = 'icehockey_nhl'

    nfl = pd.read_parquet(RUN + '/fs_nfl_contracts_features.parquet',
                          columns=['event_id', 'gid', 'pid', 'player', 'market', 'actual', 'date', 'nfl_season'])
    nfl['stat'] = nfl.market.map({'player_reception_yds': 'rec_yds', 'player_receptions': 'rec',
                                  'player_rush_yds': 'rush_yds', 'player_passing_yds': 'pass_yds'})
    nfl['season'] = nfl.nfl_season.astype(str)
    nfl['sport'] = 'americanfootball_nfl'

    br = pd.concat([nba[['sport', 'event_id', 'gid', 'pid', 'player', 'market', 'stat', 'actual', 'date', 'season']],
                    nhl[['sport', 'event_id', 'gid', 'pid', 'player', 'market', 'stat', 'actual', 'date', 'season']],
                    nfl[['sport', 'event_id', 'gid', 'pid', 'player', 'market', 'stat', 'actual', 'date', 'season']]],
                   ignore_index=True)
    br['gid'] = br.gid.astype(str)
    br['pid'] = br.pid.astype(str)
    br = br.dropna(subset=['event_id', 'market', 'stat', 'actual'])
    br = br.drop_duplicates(['sport', 'event_id', 'market', 'player', 'gid', 'pid'])
    return br


def main():
    q, ev = load_odds()
    print('odds valid rows', len(q), flush=True)
    wins = [('gt6', 6.0, None), ('gt12', 12.0, None), ('6_12', 6.0, 12.0)]
    snaps = pd.concat([build_snapshots(q, w, lo, hi) for w, lo, hi in wins], ignore_index=True)
    print('snapshot consensus rows by window', snaps.window.value_counts().to_dict(), flush=True)
    br = load_bridges()
    print('outcome bridge rows', len(br), flush=True)
    # join on (event_id, market, player) — allow same player name variants via exact match
    m = snaps.merge(br.drop(columns=['date', 'sport']), on=['event_id', 'market', 'player'], how='inner')
    m['date'] = m.date_et
    m = m[~m['date'].str.slice(5, 10).isin(BAD_MMDD)].copy()
    m['over'] = np.where(m.actual > m.line, 1.0, np.where(m.actual < m.line, 0.0, np.nan))
    m = m[m.over.notna()].copy()
    print('early+outcome rows', len(m), flush=True)
    print(m.groupby(['sport', 'season', 'window']).agg(
        n=('over', 'size'), games=('gid', 'nunique'), dates=('date', 'nunique')).to_string(), flush=True)

    # attach CoS-061 tactical features
    tac = {
        'basketball_nba': pd.read_parquet(TACT + '/nba_tactical_features.parquet'),
        'icehockey_nhl': pd.read_parquet(TACT + '/nhl_tactical_features.parquet'),
        'americanfootball_nfl': pd.read_parquet(TACT + '/nfl_tactical_features.parquet'),
    }
    for sp, d in tac.items():
        d['gid'] = d.gid.astype(str)
        d['pid'] = d.pid.astype(str)
        d['tkey'] = d.gid + '|' + d.pid
        tac[sp] = d.drop_duplicates('tkey')
    m['tkey'] = m.gid + '|' + m.pid
    for sp, d in tac.items():
        idx = m.sport == sp
        fcols = [c for c in d.columns if c.startswith('ta_') or c.startswith('tb_')]
        m.loc[idx, fcols] = m.loc[idx, ['tkey']].merge(d[['tkey'] + fcols], on='tkey', how='left')[fcols].values
    m['has_tac'] = m[[c for c in m.columns if c.startswith('ta_') or c.startswith('tb_')]].notna().any(axis=1)
    print('with tactical features', int(m.has_tac.sum()), flush=True)
    m = m[m.has_tac].copy()
    m.to_parquet(WORK + '/fbq374_early_panel.parquet', index=False)
    print('saved panel', m.shape, flush=True)
    print(m.groupby(['sport', 'season', 'window']).agg(
        n=('over', 'size'), games=('gid', 'nunique'), dates=('date', 'nunique'),
        p_open=('p_open', 'mean'), p_close=('p_close', 'mean'), clv=('clv_over', 'mean'),
        hit=('over', 'mean')).to_string(), flush=True)


if __name__ == '__main__':
    main()
