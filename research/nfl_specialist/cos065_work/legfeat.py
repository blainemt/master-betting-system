import pandas as pd, numpy as np, re, unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r"[^a-z ]","",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",s); return " ".join(s.split())
P=pd.read_pickle('/tmp/cos065_panel2.pkl')
P26=P[P.season==2026].copy()
names=P26[['player_id','player_display_name']].dropna().drop_duplicates('player_id')
# fill names from weekly file
W=pd.read_csv('data/raw/nfl_week_2026.csv',usecols=['player_id','player_display_name']).drop_duplicates('player_id')
id2name=dict(zip(W.player_id,W.player_display_name))
P26['nm']=P26.player_id.map(id2name)
miss=P26.nm.isna()
print('panel rows missing name',miss.sum())
P26['k']=P26.nm.map(norm)
Gm=pd.read_csv('data/raw/nfl_games.csv'); Gm=Gm[Gm.season==2026][['game_id','gameday','week']]
P26=P26.merge(Gm[['game_id','gameday']],on='game_id',how='left')
feat=['game_id','player_id','k','nm','position','team','week','gameday','played','offense_pct','offense_snaps','receptions','targets','receiving_yards','carries','rushing_yards','attempts','passing_yards','tds','max_rec','rec25','rec40','max_rush','run20','max_lead_q4','margin','team_spread','total_line','roof','wind','prior_gp',
 'l_targets','l_receptions','l_receiving_yards','l_carries','l_rushing_yards','l_attempts','l_passing_yards','l_offense_pct','l3_snap','l3_snap_min','l_snap_cv','l_adot','l_carry_share','l_maxrec_max','l_rec25_rate','l_deep_rate','l_maxrush_max','l_tds','l_zero_rec','l_rec_le1','l_rush_lt10','l_rush_lt25','l_recyds_lt10','l3_tgt_min','l3_car_min','tgt_q4_trail14','rushyds_q4_trail14','recyds_q4_trail14']
F=P26[feat].copy()
# ---------- combos ----------
C=pd.read_pickle('/tmp/cos065_combo4.pkl')
C['src']='combos'
C=C.merge(F.drop(columns=['k','nm']),left_on=['gsis','game_id'],right_on=['player_id','game_id'],how='left',suffixes=('','_p'))
C['player']=C.pname
C.to_pickle('/tmp/cos065_C.pkl')
print('combos',len(C),'with panel row',C.player_id.notna().sum())
# ---------- pick_log ----------
g=pd.read_pickle('/tmp/cos065_pl.pkl')
g['src']='pick_log'
g['k']=g.player.map(norm)
g['gd']=pd.to_datetime(g.start.dt.tz_convert('America/New_York').dt.strftime('%Y-%m-%d'))
F2=F.copy(); F2['gdd']=pd.to_datetime(F2.gameday)
# match by name and gameday within 1 day; handle dup names
M=g.merge(F2,on='k',how='left')
M=M[(M.gdd-M.gd).abs()<=pd.Timedelta(days=1)]
M=M.drop_duplicates('id')
g=g.merge(M[['id']+[c for c in feat if c not in g.columns]],on='id',how='left')
print('pick_log legs',len(g),'matched panel',g.game_id.notna().sum(), 'player legs', g.player.notna().sum())
print(g[g.game_id.isna()&g.player.notna()][['player','pt','venue','mtype']].drop_duplicates('player').head(20).to_string())
g.to_pickle('/tmp/cos065_G.pkl')
