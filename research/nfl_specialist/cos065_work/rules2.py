import pandas as pd, numpy as np
L=pd.read_pickle('/tmp/cos065_legs.pkl')
L['pk']=L.game_id+'|'+L.player.astype(str)+'|'+L.mtype+'|'+L.sel+'|'+L.line.round(1).astype(str)
# normalize player names across sources: use game_id+team+position? use player_id not stored; use normalized name
import re,unicodedata
def norm(s):
    s=unicodedata.normalize('NFKD',str(s)).encode('ascii','ignore').decode().lower()
    s=re.sub(r"[^a-z ]","",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b","",s); return " ".join(s.split())
L['pk']=L.game_id+'|'+L.player.map(norm)+'|'+L.mtype+'|'+L.sel+'|'+L.line.round(1).astype(str)
print('rows',len(L),'unique',L.pk.nunique())
L['grp']=np.where(L.venue=='Kalshi combo','combo','pick_log')
U=L.sort_values('grp').drop_duplicates('pk').copy()  # prefer combo row
U.to_pickle('/tmp/cos065_U.pkl')
print(U.groupby(['grp','side']).agg(n=('y','size'),hit=('y','mean')).round(3))
print(U.groupby(['side']).agg(n=('y','size'),hit=('y','mean')).round(3))
# coarse groups
U['src']=np.select([U.venue=='Kalshi combo', U.venue.str.contains('Dabble')],['combo','dabble'],'picklog other')
def summ(x,by):
    return x.groupby(by,dropna=False).agg(n=('y','size'),hits=('y','sum'),hit=('y','mean')).round(3).to_string()
for side in ['YES','NO']:
    S=U[U.side==side]
    print('\n########',side)
    print(summ(S,['src','mtype']))
