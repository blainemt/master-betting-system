import json
from mr42_lib import *
c=pd.read_csv('C_scout_rows.csv')
P,T,PO=pooled()
c=c.rename(columns={'win':'y'})
m=c.merge(T[['ticker','side','model_p','p_cal']],on=['ticker','side'],how='left')
Pk=set(zip(P.ticker,P.side))
m['placed']=[(a,b) in Pk for a,b in zip(m.ticker,m.side)]
m['series']=m.ticker.str.split('-').str[0]; m['sport']='cbb'
m['game']='cbb|'+m.ticker.map(gametoken); m['band']=[band(a) for a in m.ask]
m['stratum']=m.sport+'|'+m.series+'|'+m.side+'|'+m.band.astype(str)
m['gap']=m.pb-m.ask
print(len(m),m.model_p.notna().sum(),m.placed.sum())
out={'n_scout_rows':len(m),'with_model_p':int(m.model_p.notna().sum()),'placed':int(m.placed.sum())}
d=m[m.model_p.notna()].reset_index(drop=True)
out['ALL_scout_legs']=auc_boot(d,['pb','model_p','ask'],(('pb','ask'),('model_p','ask'),('pb','model_p')))
for name,sub in (('spread',d[d.mk=='spread']),('total',d[d.mk=='total'])):
    out['mk_'+name]=auc_boot(sub.reset_index(drop=True),['pb','model_p','ask'],(('pb','ask'),('model_p','ask')))
out['ask_ge_.80']=auc_boot(d[d.ask>=.8].reset_index(drop=True),['pb','model_p','ask'],(('pb','ask'),('model_p','ask')))
pl=d[d.placed].reset_index(drop=True)
out['PLACED_subset']=auc_boot(pl,['pb','model_p','ask'],(('pb','ask'),('model_p','ask'))) if len(pl)>=30 else {'n':len(pl),'note':'too few'}
# gap-rich filter
rich=d[d.gap<=-0.03]; out['rich_vs_book_ge3c']=dict(n=len(rich),hit_minus_ask=round(float((rich.y-rich.ask).mean()),4))
json.dump(out,open('results_C.json','w'),indent=1,default=str)
for k,v in out.items(): print(k,json.dumps(v)[:600])
