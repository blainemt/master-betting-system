"""Phase 4 dataset builders: attach strictly pre-game schedule/context features (p4_sched) to graded legs.
Datasets (each a DataFrame with pt_date, y, p0, lp, event_id, selection-derived sgn, and own/opp (props) or home/away (games) feature columns):
  nba_props / nhl_props   Dabble props with model_prob (phase 1-3 calibration pkl + Dec 8-9 forward rows)
  nba_games / nhl_games   graded Kalshi SPREAD/ML ('side') and TOTAL rows, informative prices only (0.10-0.90); baseline = Kalshi ask (venue_implied)
  ncaab_games             DraftKings/ESPN BET explicit closes graded against final scores (home-spread cover, over); baseline = de-vigged close
"""
import numpy as np, pandas as pd
import p4_sched
from p2_core import prep
D = '/workspace/master-betting/research/matchup_features'
F = p4_sched.FEATS
ABOVE = ['2026-11-15']

def _own(S, pre):  # S indexed (gid, team) -> columns with prefix
    return S.add_prefix(pre)

def _sched_tables():
    out = {}
    for lg, f in (('nba', p4_sched.nba), ('nhl', p4_sched.nhl)):
        s = f(); out[lg] = s
    return out

def _attach_team(r, S, gid_col='gid'):
    """r has gid, team, opp (opp may be NaN for NHL until gid known); adds o_* (team's own) and p_* (opponent's) features."""
    a = S[['gid', 'team', 'opp', 'home'] + F].rename(columns={c: 'o_' + c for c in F + ['home']}).rename(columns={'opp': 'opp_s'})
    r = r.merge(a, on=['gid', 'team'], how='left')
    b = S[['gid', 'team'] + F].rename(columns={'team': 'opp_s', **{c: 'p_' + c for c in F}})
    return r.merge(b, on=['gid', 'opp_s'], how='left')

def nba_props(S):
    a = prep(pd.read_pickle(f'{D}/scratch_features.pkl'))
    f = pd.read_pickle(f'{D}/scratch_fwd_nba_feat.pkl'); f = prep(f)
    cols = ['id', 'event_id', 'player', 'market', 'selection', 'line', 'pt_date', 'y', 'model_prob', 'p0', 'lp', 'sgn', 'team', 'opp']
    r = pd.concat([a[cols], f[cols]], ignore_index=True)
    r = r[r.pt_date >= '2026-11-15'].copy(); r['gid'] = r.event_id.astype(str); r['event_id'] = r.gid
    r = _attach_team(r, S['nba']); r = r[r.o_rest.notna() & r.p_rest.notna()].copy()
    return r

def nhl_props(S):
    a = prep(pd.read_pickle(f'{D}/scratch_calib_nhl_dabble.pkl')); f = prep(pd.read_pickle(f'{D}/scratch_fwd_nhl.pkl'))
    cols = ['id', 'event_id', 'player', 'market', 'selection', 'line', 'pt_date', 'y', 'model_prob', 'p0', 'lp', 'sgn', 'start_utc']
    y = pd.concat([a[cols], f[cols]], ignore_index=True); y = y[y.pt_date >= '2026-11-15'].copy()
    y['gd'] = pd.to_datetime(y.start_utc, utc=True, format='ISO8601').dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d')
    g = pd.read_pickle(f'{D}/scratch_nhl_games.pkl')[['name', 'date', 'team']].drop_duplicates(['name', 'date']).sort_values('date')
    # team as-of: player's team in his last game strictly before the game date (no same-day / post-game information)
    y['gdt'] = pd.to_datetime(y.gd); g['dt'] = pd.to_datetime(g.date)
    y = y.sort_values('gdt'); g = g.sort_values('dt')
    m = pd.merge_asof(y, g[['name', 'dt', 'team']].rename(columns={'name': 'player'}), left_on='gdt', right_on='dt', by='player', allow_exact_matches=False, direction='backward')
    # sched row for that team on the game date (gives gid, opponent, venue)
    s = S['nhl'][['gid', 'team', 'date']].rename(columns={'date': 'gd'})
    m = m.merge(s, on=['team', 'gd'], how='left')
    sch = S['nhl']; m['event_id_espn'] = m.event_id; m['event_id'] = m.gid
    m = m[m.gid.notna()].copy()
    m = m.merge(sch[['gid', 'team', 'opp']].rename(columns={'opp': 'opp_s0'}), on=['gid', 'team'], how='left')
    m['opp'] = m.opp_s0
    m = _attach_team(m.drop(columns=['opp_s0']), sch)
    m['event_id'] = m.event_id_espn.astype(str)
    return m[m.o_rest.notna() & m.p_rest.notna()].copy()

def games(S, lg):
    d = pd.read_pickle(f'{D}/scratch_p4_games.pkl'); d = d[(d.league == lg) & (d.pt_date >= '2026-11-15')].copy()
    d = d[(d.venue_implied > 0.10) & (d.venue_implied < 0.90)].copy()
    d['event_id'] = d.event_id.astype(str)
    d['p0'] = d.venue_implied; d['lp'] = np.log(d.p0 / (1 - d.p0))
    if lg == 'nba':
        ev = pd.read_pickle(f'{D}/scratch_events.pkl')[['event_id', 'home', 'away']].astype({'event_id': str}); ev['gid'] = ev.event_id
        d = d.merge(ev[['event_id', 'home', 'away', 'gid']], on='event_id', how='inner')
    else:
        gl = pd.read_pickle(f'{D}/scratch_game_lines.pkl'); gl = gl[gl.sport == 'NHL'].dropna(subset=['source_event_id']).drop_duplicates('source_event_id')
        gl = gl[['source_event_id', 'home', 'away', 'game_date']].astype({'source_event_id': str}).rename(columns={'source_event_id': 'event_id'})
        d = d.merge(gl, on='event_id', how='inner')
        sc = S['nhl'][S['nhl'].home == 1][['gid', 'team', 'opp', 'date']].rename(columns={'team': 'home', 'opp': 'away', 'date': 'gdate'})
        d = d.merge(sc, on=['home', 'away'], how='left'); d = d[(pd.to_datetime(d.gdate) - pd.to_datetime(d.game_date)).abs().dt.days <= 1]
        d = d.sort_values('id').drop_duplicates('id')
    h = S[lg][['gid', 'team'] + F].rename(columns={'team': 'home', **{c: 'h_' + c for c in F}})
    a = S[lg][['gid', 'team'] + F].rename(columns={'team': 'away', **{c: 'a_' + c for c in F}})
    d = d.merge(h, on=['gid', 'home'], how='left').merge(a, on=['gid', 'away'], how='left')
    d = d[d.h_rest.notna() & d.a_rest.notna()].copy()
    d['kind'] = np.where(d.market == 'TOTAL', 'total', 'side')
    d['sgn'] = np.where(d.selection.isin(['over', 'home']), 1.0, -1.0)
    return d

def _amer(o):
    o = np.asarray(o, float); return np.where(o < 0, -o / (-o + 100), 100 / (o + 100))

def ncaab():
    S = p4_sched.ncaab(); S['gid'] = S.gid.astype(str)
    c = pd.read_parquet('/workspace/master-betting/data/cbb/closing_lines.parquet').sort_values(['game_id', 'priority']).drop_duplicates('game_id')
    g = pd.read_parquet('/workspace/master-betting/data/cbb/games.parquet')
    m = c.merge(g[['game_id', 'start_utc', 'final', 'home_score', 'away_score', 'neutral']], on='game_id'); m = m[m.final == True].copy()
    m['gid'] = m.game_id.astype(str); m['pt_date'] = pd.to_datetime(m.start_utc, utc=True).dt.tz_convert('America/Los_Angeles').dt.strftime('%Y-%m-%d')
    h = S[S.side == 'home'][['gid'] + F].rename(columns={c_: 'h_' + c_ for c_ in F}); a = S[S.side == 'away'][['gid'] + F].rename(columns={c_: 'a_' + c_ for c_ in F})
    m = m.merge(h, on='gid').merge(a, on='gid')
    rows = []
    for kind, ok, ph, pa, y in (
        ('side', m.home_spread.notna() & m.home_spread_odds.notna() & m.away_spread_odds.notna(), _amer(m.home_spread_odds), _amer(m.away_spread_odds),
         np.where(m.home_score + m.home_spread > m.away_score, 1, np.where(m.home_score + m.home_spread < m.away_score, 0, -1))),
        ('total', m.total.notna() & m.over_odds.notna() & m.under_odds.notna(), _amer(m.over_odds), _amer(m.under_odds),
         np.where(m.home_score + m.away_score > m.total, 1, np.where(m.home_score + m.away_score < m.total, 0, -1)))):
        t = m.copy(); t['p0'] = ph / (ph + pa); t['y'] = y; t['kind'] = kind
        t = t[ok.values & (t.y >= 0)]; rows.append(t)
    d = pd.concat(rows, ignore_index=True)
    d['lp'] = np.log(d.p0.clip(0.01, 0.99) / (1 - d.p0.clip(0.01, 0.99))); d['sgn'] = 1.0; d['event_id'] = d.gid
    return d[(d.season.isin([2024, 2025, 2026, 2027]))] if 'season' in d else d

def build_all():
    S = _sched_tables()
    out = dict(nba_props=nba_props(S), nhl_props=nhl_props(S), nba_games=games(S, 'nba'), nhl_games=games(S, 'nhl'), ncaab=ncaab())
    return out

if __name__ == '__main__':
    o = build_all()
    for k, v in o.items():
        print(k, v.shape, v.pt_date.min(), v.pt_date.max(), 'games', v.event_id.nunique())
        if 'kind' in v: print(v.groupby('kind').agg(n=('y', 'size'), g=('event_id', 'nunique'), hit=('y', 'mean'), p=('p0', 'mean')).round(3).to_string())
        else: print(' hit', round(v.y.mean(), 3), 'mean p0', round(v.p0.mean(), 3))
    pd.to_pickle(o, f'{D}/scratch_p4_datasets.pkl')
