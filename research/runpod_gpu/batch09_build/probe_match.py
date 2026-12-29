import pandas as pd, re, unicodedata, numpy as np
MON={m:i for i,m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'],1)}
def toks(n):
    s=unicodedata.normalize('NFKD',str(n)).encode('ascii','ignore').decode().lower().replace('-',' ').replace('.',' ').replace("'",'')
    return [t for t in re.sub(r"[^a-z ]"," ",s).split() if t not in ('jr','sr','ii','iii','iv','v')]
def pkey(n):
    t=toks(n)
    if len(t)<2: return None
    return t[0][0]+''.join(t[1:])
ev=pd.read_parquet('sharp_events.parquet'); pl0=pd.read_parquet('sharp_players.parquet')


ev['ct']=pd.to_datetime(ev.commence_time, utc=True); ev['ldate']=(ev.ct.dt.tz_convert('America/New_York')).dt.tz_localize(None).dt.normalize()
print(ev.groupby('sport').size())
k=pd.read_parquet('kalshi_combo_legs.parquet')
def pe(mt):
    p=str(mt).split('-')
    if len(p)<2: return pd.NaT,None,None
    m=re.match(r'(\d{2})([A-Z]{3})(\d{2})(\d{4})?([A-Z0-9]+)$',p[1])
    if not m: return pd.NaT,p[1],None
    return pd.Timestamp(2000+int(m[1]),MON[m[2]],int(m[3])), p[1], m[5]
x=k.market_ticker.map(pe)
k['d']=[a[0] for a in x]; k['teams']=[a[2] for a in x]
k['sel']=k.market_ticker.map(lambda m: str(m).split('-')[2] if len(str(m).split('-'))>2 else '')
k['thr']=k.market_ticker.map(lambda m: str(m).split('-')[3] if len(str(m).split('-'))>3 else None)
k['sp']=k.sport.str.lower()
print(k.d.min(), k.d.max())
pl=pl0.copy()
pl['pk']=pl.player.map(pkey)
pl=pl.merge(ev,on=['sport','event_id'])
# match player props
res=[]
plg=dict(tuple(pl.groupby(['sport','ldate'])))
for r in k.itertuples():
    g=plg.get((r.sp,r.d))
    if g is None: res.append(None); continue
    sel=r.sel.lower()
    cand=g[[ (isinstance(pk,str) and pk in sel) for pk in g.pk]]
    # team code check: selection starts with team code that is prefix? require sel startswith a code in teams
    if len(cand)==0: res.append(None); continue
    # choose longest pk
    cand=cand.assign(L=cand.pk.str.len()).sort_values('L',ascending=False)
    best=cand.iloc[0]
    if cand.player.nunique()>1 and (cand.L==best.L).sum()>1 and cand[cand.L==best.L].player.nunique()>1:
        res.append('AMBIG'); continue
    res.append(best.player+'|'+best.event_id)
k['m']=res
k['is_team']=k.series.str.contains('GAME|SPREAD|TOTAL|1H|1Q|2H')
pp=k[~k.is_team]
pp=pp.assign(matched=pp.m.notna() & (pp.m!='AMBIG'))
print(pp.groupby(['sport','series']).agg(n=('m','size'),matched=('matched','sum'),ambig=('m',lambda s:(s=='AMBIG').sum())).to_string())
print('player prop legs matched', pp.matched.sum(), len(pp), 'unique markets', pp[pp.matched].market_ticker.nunique(), pp.market_ticker.nunique())
