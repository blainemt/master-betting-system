#!/usr/bin/env python3
"""As-of feature store for starting pitchers (K and outs props).
Rule: every feature for a game on date D uses only games with official_date < D (same-day games excluded,
so doubleheader game 1 never leaks into game 2). Writes data/features/starters.parquet and asserts the rule.
Sources: data/games, data/box_pit, data/box_bat (MLB Stats API), 2018-2026."""
import os, numpy as np, pandas as pd
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); D = os.path.join(ROOT, 'data')
YRS = [y for y in range(2018, 2027) if os.path.exists(f'{D}/box_pit/{y}.parquet')]
g = pd.concat([pd.read_parquet(f'{D}/games/{y}.parquet') for y in YRS])
g = g[g.game_type.isin(['R', 'F', 'D', 'L', 'W'])]
g['date'] = pd.to_datetime(g.official_date)
p = pd.concat([pd.read_parquet(f'{D}/box_pit/{y}.parquet') for y in YRS]).merge(
    g[['game_pk', 'date', 'season', 'game_type', 'home_id', 'away_id', 'venue_id', 'hp_ump_id', 'wx_temp_f', 'day_night', 'game_utc']], on='game_pk')
b = pd.concat([pd.read_parquet(f'{D}/box_bat/{y}.parquet') for y in YRS]).merge(g[['game_pk', 'date', 'season']], on='game_pk')
for c in ['outs', 'battersFaced', 'numberOfPitches', 'strikeOuts', 'baseOnBalls', 'hits', 'homeRuns', 'earnedRuns']: p[c] = pd.to_numeric(p[c], errors='coerce').fillna(0)
p['opp_id'] = np.where(p.side == 'home', p.away_id, p.home_id); p['home'] = (p.side == 'home').astype(int)

def prior_cum(df, key, cols, by_season=False):
    """daily totals per key, then cumulative sums over strictly earlier dates."""
    grp = [key, 'season'] if by_season else [key]
    d = df.groupby(grp + ['date'])[cols].sum().reset_index().sort_values(grp + ['date'])
    cs = d.groupby(grp)[cols].cumsum() - d[cols]
    d[[f'{c}' for c in cols]] = cs.values
    return d  # values = totals over dates < date

# league K/BF by season (for shrinkage prior: previous season only, known before the season)
lg = p.groupby('season').agg(K=('strikeOuts', 'sum'), BF=('battersFaced', 'sum'))
lg['k_rate'] = lg.K / lg.BF
prev_lg = {y: lg.k_rate.get(y - 1, lg.k_rate.iloc[0]) for y in lg.index}

# pitcher career and season cumulative (all appearances)
cols = ['strikeOuts', 'battersFaced', 'outs', 'numberOfPitches', 'baseOnBalls', 'hits', 'homeRuns']
pa = p.assign(starts=p.is_starter, apps=1)
car = prior_cum(pa, 'player_id', cols + ['starts', 'apps']).rename(columns={c: 'car_' + c for c in cols + ['starts', 'apps']})
sea = prior_cum(pa, 'player_id', cols + ['starts', 'apps'], by_season=True).rename(columns={c: 'sea_' + c for c in cols + ['starts', 'apps']})

st = p[p.is_starter == 1].copy().sort_values(['player_id', 'date', 'game_pk'])
st = st.merge(car, on=['player_id', 'date'], how='left').merge(sea, on=['player_id', 'season', 'date'], how='left')

# last-N starts (strictly earlier dates): shift within pitcher over starts, then rolling
def lastn(s, n): return s.shift(1).rolling(n, min_periods=1).mean()
gp_ = st.groupby('player_id')
for n in (3, 5, 10):
    for c, nm in [('battersFaced', 'bf'), ('outs', 'outs'), ('numberOfPitches', 'pit'), ('strikeOuts', 'k')]:
        st[f'l{n}_{nm}'] = gp_[c].transform(lambda s, n=n: lastn(s, n))
st['l5_kbf'] = gp_['strikeOuts'].transform(lambda s: s.shift(1).rolling(5, min_periods=1).sum()) / gp_['battersFaced'].transform(lambda s: s.shift(1).rolling(5, min_periods=1).sum())
st['prev_start_date'] = gp_['date'].shift(1)
st['last_start_pitches'] = gp_['numberOfPitches'].shift(1)
# guard: a doubleheader-day duplicate start (rare) must not see itself
same = st.prev_start_date == st.date
st.loc[same, [c for c in st.columns if c.startswith('l') and c[1].isdigit()] + ['last_start_pitches']] = np.nan
st['days_rest'] = (st.date - st.prev_start_date).dt.days
# last appearance of any kind
app_dates = p.groupby(['player_id', 'date']).size().reset_index()[['player_id', 'date']].sort_values(['player_id', 'date'])
app_dates['prev_app'] = app_dates.groupby('player_id').date.shift(1)
st = st.merge(app_dates, on=['player_id', 'date'], how='left'); st['days_since_app'] = (st.date - st.prev_app).dt.days

m = 150.0  # shrinkage BF
st['lg_k_prev'] = st.season.map(prev_lg)
st['car_kbf_shr'] = (st.car_strikeOuts.fillna(0) + m * st.lg_k_prev) / (st.car_battersFaced.fillna(0) + m)
st['sea_kbf_shr'] = (st.sea_strikeOuts.fillna(0) + m * st.car_kbf_shr) / (st.sea_battersFaced.fillna(0) + m)
st['car_bbbf'] = st.car_baseOnBalls / st.car_battersFaced
st['sea_bf_per_start'] = st.sea_battersFaced / st.sea_apps.replace(0, np.nan)
st['car_start_share'] = st.car_starts / st.car_apps.replace(0, np.nan)
st['sea_start_share'] = st.sea_starts / st.sea_apps.replace(0, np.nan)

# opponent batting K rate (prior dates; season and previous season)
tb = b.groupby(['team_id', 'season', 'date']).agg(K=('strikeOuts', 'sum'), PA=('plateAppearances', 'sum')).reset_index().sort_values(['team_id', 'season', 'date'])
tb[['K', 'PA']] = tb.groupby(['team_id', 'season'])[['K', 'PA']].cumsum() - tb[['K', 'PA']]
tb_season = b.groupby(['team_id', 'season']).agg(K=('strikeOuts', 'sum'), PA=('plateAppearances', 'sum'))
prevK = (tb_season.K / tb_season.PA).rename('opp_k_prevseason').reset_index(); prevK['season'] += 1
st = st.merge(tb.rename(columns={'team_id': 'opp_id', 'K': 'opp_K', 'PA': 'opp_PA'}), on=['opp_id', 'season', 'date'], how='left').merge(prevK.rename(columns={'team_id': 'opp_id'}), on=['opp_id', 'season'], how='left')
st['opp_k_prevseason'] = st.opp_k_prevseason.fillna(st.lg_k_prev)
st['opp_kpa_shr'] = (st.opp_K.fillna(0) + 600 * st.opp_k_prevseason) / (st.opp_PA.fillna(0) + 600)

# home-plate umpire K rate (prior dates, career within data), shrunk
pu = p.groupby(['hp_ump_id', 'date']).agg(K=('strikeOuts', 'sum'), BF=('battersFaced', 'sum')).reset_index().sort_values(['hp_ump_id', 'date'])
pu[['K', 'BF']] = pu.groupby('hp_ump_id')[['K', 'BF']].cumsum() - pu[['K', 'BF']]
st = st.merge(pu.rename(columns={'K': 'ump_K', 'BF': 'ump_BF'}), on=['hp_ump_id', 'date'], how='left')
st['ump_kbf_rel'] = ((st.ump_K.fillna(0) + 2000 * st.lg_k_prev) / (st.ump_BF.fillna(0) + 2000)) / st.lg_k_prev
# park K factor (prior seasons, starters + relievers, relative to league), shrunk
pk = p.groupby(['venue_id', 'season']).agg(K=('strikeOuts', 'sum'), BF=('battersFaced', 'sum')).reset_index().sort_values(['venue_id', 'season'])
pk[['K', 'BF']] = pk.groupby('venue_id')[['K', 'BF']].cumsum() - pk[['K', 'BF']]
st = st.merge(pk.rename(columns={'K': 'park_K', 'BF': 'park_BF'}), on=['venue_id', 'season'], how='left')
st['park_kbf_rel'] = ((st.park_K.fillna(0) + 5000 * st.lg_k_prev) / (st.park_BF.fillna(0) + 5000)) / st.lg_k_prev
st['month'] = st.date.dt.month; st['night'] = (st.day_night == 'night').astype(int)
st['postseason'] = (st.game_type != 'R').astype(int)

FEATS = ['car_kbf_shr', 'sea_kbf_shr', 'l5_kbf', 'car_bbbf', 'car_battersFaced', 'car_starts', 'sea_starts', 'car_start_share', 'sea_start_share',
         'l3_bf', 'l5_bf', 'l10_bf', 'l3_outs', 'l5_outs', 'l10_outs', 'l3_pit', 'l5_pit', 'l10_pit', 'l3_k', 'l5_k', 'l10_k', 'sea_bf_per_start',
         'last_start_pitches', 'days_rest', 'days_since_app', 'opp_kpa_shr', 'opp_k_prevseason', 'ump_kbf_rel', 'park_kbf_rel', 'lg_k_prev',
         'home', 'wx_temp_f', 'month', 'night', 'postseason']
out = st[['game_pk', 'date', 'game_utc', 'season', 'player_id', 'name', 'team_id', 'opp_id', 'strikeOuts', 'outs', 'battersFaced', 'numberOfPitches'] + FEATS].rename(columns={'strikeOuts': 'y_k', 'outs': 'y_outs'})
# leakage audit: the latest source date used is the previous appearance; must be strictly before game date
assert (st.prev_app.isna() | (st.date > st.prev_app)).all(), 'prev appearance not before game date'
assert (st.prev_start_date.isna() | (st.prev_start_date < st.date) | same).all()
os.makedirs(f'{D}/features', exist_ok=True)
out.to_parquet(f'{D}/features/starters.parquet', compression='zstd', index=False)
print('starter rows', len(out), 'seasons', sorted(out.season.unique()), 'features', len(FEATS))
