"""Empirical 2026 play rates by final injury designation and last practice status (nflverse injuries + snap counts,
weeks 1-13). 'Played' = any offensive/defensive/ST snap that week. Offense skill positions reported separately."""
import pandas as pd, numpy as np, re, unicodedata
I=pd.read_csv('/tmp/nflv/injuries_2026.csv'); N=pd.read_csv('/tmp/nflv/snap_2026.csv')
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower(); s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv|v)\b','',s); return ' '.join(s.split())
I['k']=I.full_name.map(norm); N['k']=N.player.map(norm)
N['snaps']=N[['offense_snaps','defense_snaps','st_snaps']].fillna(0).sum(axis=1)
played=N.groupby(['k','team','week']).agg(snaps=('snaps','sum'),off_pct=('offense_pct','max')).reset_index()
X=I.merge(played,on=['k','team','week'],how='left'); X['played']=X.snaps.fillna(0)>0
X['status']=X.report_status.fillna('No game status')
X['prac']=X.practice_status.fillna('none').str.replace(' In Practice','').str.replace(' in Practice','')
skill=X.position.isin(['QB','RB','WR','TE'])
out=[]
for nm,x in [('all positions',X),('QB/RB/WR/TE',X[skill])]:
    t=x.groupby('status').agg(n=('played','size'),played=('played','mean'),med_off_pct_if_played=('off_pct',lambda s: s[s>0].median())).round(3); t['group']=nm; out.append(t.reset_index())
    t=x[x.status=='Questionable'].groupby('prac').agg(n=('played','size'),played=('played','mean'),med_off_pct_if_played=('off_pct',lambda s: s[s>0].median())).round(3); t['group']=nm+' | Questionable by last practice'; out.append(t.reset_index().rename(columns={'prac':'status'}))
R=pd.concat(out); print(R.to_string()); R.to_csv('research/nfl_specialist/audit_out/designation_play_rates_2026.csv',index=False)
print('match rate injury rows -> snap rows:',round(X.snaps.notna().mean(),3),'weeks',X.week.min(),X.week.max())
