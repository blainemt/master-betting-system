#!/usr/bin/env python3
"""As-of projected-lineup features (no confirmed-lineup information): for every batter who appeared in a game,
how often and where he started in his team's previous games (strictly earlier dates), overall and vs the opposing SP's hand.
Writes data/features/proj_lineup.parquet keyed by (game_pk, player_id)."""
import os, sys, numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from asof_common import D, games, load, sc
g = games(); bb = load('box_bat')
bb = bb.merge(g[['game_pk', 'date', 'home_id', 'away_id', 'home_sp_id', 'away_sp_id']], on='game_pk')
hand = sc('pg').groupby('pitcher').p_throws.agg(lambda s: s.mode().iat[0])
bb['opp_sp'] = np.where(bb.side == 'home', bb.away_sp_id, bb.home_sp_id); bb['sp_hand'] = pd.to_numeric(bb.opp_sp, errors='coerce').map(hand).fillna('R')
bb['slot'] = pd.to_numeric(bb.bat_order, errors='coerce')
# team-game sequence; pos = number of the team's games on strictly earlier dates (so doubleheader game 2 cannot see game 1)
tg = bb.groupby(['team_id', 'game_pk']).agg(date=('date', 'first'), sp_hand=('sp_hand', 'first')).reset_index().sort_values(['team_id', 'date', 'game_pk'])
tg['idx'] = tg.groupby('team_id').cumcount()
first_idx_on_date = tg.groupby(['team_id', 'date']).idx.transform('min'); tg['tpos'] = first_idx_on_date          # games with idx < pos are earlier dates
tg['hidx'] = tg.groupby(['team_id', 'sp_hand']).cumcount(); tg['hpos'] = tg.groupby(['team_id', 'sp_hand', 'date']).hidx.transform('min')
bb = bb.merge(tg[['team_id', 'game_pk', 'idx', 'tpos', 'hidx', 'hpos']], on=['team_id', 'game_pk'])
st = bb[bb.starter == 1]
# vectorized per (team, player): sorted start indices and cumulative slot sums
S = st.sort_values(['team_id', 'player_id', 'idx'])
grp = {k: (v.idx.values, np.concatenate([[0], np.cumsum(v.slot.fillna(5).values)]), v.hidx.values, v.sp_hand.values) for k, v in S.groupby(['team_id', 'player_id'])}
res = np.full((len(bb), 7), np.nan); keys = list(zip(bb.team_id.values, bb.player_id.values)); pos = bb.tpos.values; hpos = bb.hpos.values; hnd = bb.sp_hand.values
for i, k in enumerate(keys):
    v = grp.get(k)
    if v is None: res[i, :3] = 0; continue
    ix, cs, hix, hh = v; p = pos[i]
    hi = np.searchsorted(ix, p, 'left'); lo10 = np.searchsorted(ix, p - 10, 'left'); lo30 = np.searchsorted(ix, p - 30, 'left')
    n10 = hi - lo10; res[i, 0] = n10 / min(10, p) if p > 0 else np.nan; res[i, 1] = (hi - lo30) / min(30, p) if p > 0 else np.nan
    res[i, 3] = (cs[hi] - cs[lo10]) / n10 if n10 else np.nan
    res[i, 4] = p - ix[hi - 1] if hi > 0 else np.nan                                   # team games since his last start
    res[i, 5] = cs[hi] - cs[hi - 1] if hi > 0 else np.nan                               # slot in his last start
    m = hh[:hi] == hnd[i]; hs = hix[:hi][m]                                             # starts vs this hand before today
    res[i, 2] = ((hs >= hpos[i] - 20).sum() / min(20, hpos[i])) if hpos[i] > 0 else np.nan
    res[i, 6] = hi                                                                       # career starts for this team (data window)
cols = ['pl_start_l10', 'pl_start_l30', 'pl_start_vs_hand_l20', 'pl_slot_l10', 'pl_games_since_start', 'pl_last_slot', 'pl_team_starts']
o = pd.concat([bb[['game_pk', 'player_id', 'team_id', 'starter']].reset_index(drop=True), pd.DataFrame(res, columns=cols)], axis=1)
o['pl_proj_slot'] = o.pl_slot_l10.fillna(o.pl_last_slot).fillna(7.5)
o.to_parquet(f'{D}/features/proj_lineup.parquet', compression='zstd', index=False)
print(len(o)); print(o.groupby('starter')[cols].mean().round(3).T)
# quick check of projection quality: AUC of start-rate for starting
from sklearn.metrics import roc_auc_score
z = o.dropna(subset=['pl_start_l10']); print('AUC start_l10 -> started', round(roc_auc_score(z.starter, z.pl_start_l10), 3))
