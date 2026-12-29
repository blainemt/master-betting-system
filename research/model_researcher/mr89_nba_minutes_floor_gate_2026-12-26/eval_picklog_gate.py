import pandas as pd, numpy as np, re, unicodedata, json
OUT='research/model_researcher/mr89_nba_minutes_floor_gate_2026-12-26/'
def norm_name(s):
    s=unicodedata.normalize("NFKD",str(s)).encode("ascii","ignore").decode().lower()
    s=re.sub(r"[^a-z ]"," ",s); s=re.sub(r"\b(jr|sr|ii|iii|iv|v)\b"," ",s)
    return " ".join([t for t in s.split() if t])
box=pd.read_parquet(OUT+'nba_box_minutes.parquet')
box=box[~box.dnp & (box['min']>0)].sort_values('game_utc')
byk={k:v for k,v in box.groupby('pk')}
def l5(pk,sd):
    v=byk.get(pk)
    if v is None: return (np.nan,np.nan,np.nan)
    prev=v[v.slate_date<sd].tail(5)
    if len(prev)<3: return (np.nan,np.nan,np.nan)
    return (float(prev['min'].min()), float(np.percentile(prev['min'],10)), float(prev.starter.mean()))
df=pd.read_parquet(OUT+'picklog_raw.parquet')
df['d']=df.start_utc_pt
st=pd.to_datetime(df.start_utc,utc=True,errors='coerce')
df['et']=st.dt.tz_convert('America/New_York').dt.date.astype(str)
df['pk']=df.player.map(norm_name)
g=df[df.result.isin(['win','loss'])&df.p.notna()].copy()
g['win']=(g.result=='win').astype(int)
nba=g.league=='nba'
F=[l5(p,s) if n else (np.nan,)*3 for p,s,n in zip(g.pk,g.et,nba)]
g[['l5_min','l5_p10','l5_sr']]=pd.DataFrame(F,index=g.index)
has=g.l5_min.notna()
g['R1']=nba&has&(g.l5_min<18); g['R2']=nba&has&(g.l5_p10<=18); g['R3']=nba&has&(g.l5_sr<0.5)
B=2000
def ci_gap(d, seed=42):
    # clustered by event_id: hit - mean p
    if len(d)==0: return None
    cl=d.event_id.fillna(d.leg_key).astype(str).values
    uc,inv=np.unique(cl,return_inverse=True)
    diff=(d.win-d.p).values
    s=np.bincount(inv,weights=diff,minlength=len(uc)); n=np.bincount(inv,minlength=len(uc))
    rng=np.random.default_rng(seed)
    W=rng.multinomial(len(uc),np.ones(len(uc))/len(uc),size=B)
    bs=(W@s)/(W@n)
    return [round(float(np.percentile(bs,2.5))*100,2), round(float(np.percentile(bs,97.5))*100,2)]
out={}
for lo,lab in [('2026-12-19','7d'),('2026-11-26','30d')]:
  w=g[(g.d>=lo)&(g.d<='2026-12-25')]
  for blo,bhi,bl in [(0.8,0.85,'80-85'),(0.85,0.9,'85-90'),(0.8,1.01,'80+')]:
    b=w[(w.p>=blo)&(w.p<bhi)]
    dd=b.sort_values('shown_at').drop_duplicates('leg_key',keep='last')
    for view,bb in [('rows',b),('dedup',dd)]:
      key=f'{lab}|{bl}|{view}'
      e={'n':len(bb),'hit':round(bb.win.mean(),4),'p':round(bb.p.mean(),4),'gap_pp':round((bb.win.mean()-bb.p.mean())*100,2),'gap_ci_event':ci_gap(bb),
         'nba_share':round(float((bb.league=='nba').mean()),3),'l5_missing_nba':int(((bb.league=='nba')&bb.l5_min.isna()).sum())}
      for rn in ['R1','R2','R3']:
        fl=bb[bb[rn]]; rt=bb[~bb[rn]]
        e[rn]={'flag_n':len(fl),'flag_hit':round(fl.win.mean(),4) if len(fl) else None,'flag_p':round(fl.p.mean(),4) if len(fl) else None,
               'ret_n':len(rt),'ret_hit':round(rt.win.mean(),4),'ret_p':round(rt.p.mean(),4),'ret_gap_pp':round((rt.win.mean()-rt.p.mean())*100,2),'ret_gap_ci_event':ci_gap(rt)}
      # venue removal diagnostic
      for v in ['Dabble','Underdog','Kalshi']:
        s=bb[bb.venue==v]
        e[f'venue_{v}']={'n':len(s),'hit':round(s.win.mean(),4) if len(s) else None,'p':round(s.p.mean(),4) if len(s) else None,'fair':round(s.fair_prob.mean(),4) if s.fair_prob.notna().any() else None}
      nd=bb[bb.venue!='Dabble']
      e['ex_Dabble']={'n':len(nd),'hit':round(nd.win.mean(),4),'p':round(nd.p.mean(),4),'gap_pp':round((nd.win.mean()-nd.p.mean())*100,2),'gap_ci_event':ci_gap(nd)}
      # model vs fair disagreement
      dis=bb[bb.fair_prob.notna() & ((bb.p-bb.fair_prob)>=0.15)]
      agr=bb[~(bb.fair_prob.notna() & ((bb.p-bb.fair_prob)>=0.15))]
      e['p_minus_fair_ge15']={'n':len(dis),'hit':round(dis.win.mean(),4) if len(dis) else None,'p':round(dis.p.mean(),4) if len(dis) else None,'fair':round(dis.fair_prob.mean(),4) if len(dis) else None}
      e['rest']={'n':len(agr),'hit':round(agr.win.mean(),4) if len(agr) else None,'p':round(agr.p.mean(),4) if len(agr) else None}
      out[key]=e
json.dump(out,open(OUT+'picklog_gate_results.json','w'),indent=1)
for k,e in out.items():
    print('\n',k,{x:e[x] for x in ['n','hit','p','gap_pp','gap_ci_event','nba_share','l5_missing_nba']})
    for rn in ['R1','R2','R3']:
        x=e[rn]; print('   drop',rn,'flag',x['flag_n'],x['flag_hit'],'ret',x['ret_n'],x['ret_hit'],x['ret_p'],'gap',x['ret_gap_pp'],x['ret_gap_ci_event'])
    print('   venues',{v:e['venue_'+v] for v in ['Dabble','Underdog','Kalshi']})
    print('   exDabble',e['ex_Dabble'],' disagree',e['p_minus_fair_ge15'],' rest',e['rest'])
