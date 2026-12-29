"""Build the game panel: results + consensus closing implied p / spread / total from stored ESPN per-book final pregame lines.
Writes data/panel.csv.gz (one row per completed regular-season game) and data/coverage.json. No outcome-based scoring here."""
import json, glob, os, gzip, numpy as np, pandas as pd
D=os.path.dirname(os.path.abspath(__file__)); DT=f'{D}/data'
def imp(a):
    a=float(a)
    return 100/(a+100) if a>0 else -a/(-a+100)
def devig2(x,y):
    if x is None or y is None or pd.isna(x) or pd.isna(y) or x==0 or y==0: return np.nan,np.nan
    ix,iy=imp(x),imp(y); s=ix+iy
    if not (1.0<=s<=1.20): return np.nan,np.nan
    return ix/s,s-1
G=[]; O=[]
for f in sorted(glob.glob(f'{DT}/games_*.jsonl')):
    G+= [json.loads(l) for l in open(f)]
for f in sorted(glob.glob(f'{DT}/odds_*.jsonl.gz')):
    O+= [json.loads(l) for l in gzip.open(f,'rt') if l.strip()]
games=pd.DataFrame(G).rename(columns={'as_':'as'}); 
og=pd.DataFrame([o for o in O if not o.get('_g')])
og=og[(og.live==0)&(~og.name.isin(['accuscore','teamrankings','consensus','betegy']))].drop_duplicates(['gid','prov']).copy()
for c in ['ml_h','ml_a','spread','sp_h','sp_a','total','over','under']: og[c]=pd.to_numeric(og[c],errors='coerce')
r=[devig2(a,b) for a,b in zip(og.ml_h,og.ml_a)]; og['ph']=[x[0] for x in r]; og['ml_vig']=[x[1] for x in r]
r=[devig2(a,b) for a,b in zip(og.sp_h,og.sp_a)]; og['pcov_h']=[x[0] for x in r]
r=[devig2(a,b) for a,b in zip(og.over,og.under)]; og['pover']=[x[0] for x in r]
og['dk']=(og.name=='DraftKings').astype(int)
def agg(g):
    ph=g.ph.dropna(); sp=g.spread.dropna(); tt=g.total.dropna()
    row=dict(n_book=len(g),n_ml=len(ph),p_close=ph.median() if len(ph) else np.nan,
        spread=sp.median() if len(sp) else np.nan,total=tt.median() if len(tt) else np.nan)
    if len(sp):
        m=g[np.isclose(g.spread,row['spread'])].pcov_h.dropna(); row['p_cover']=m.mean() if len(m) else np.nan
    if len(tt):
        m=g[np.isclose(g.total,row['total'])].pover.dropna(); row['p_over']=m.mean() if len(m) else np.nan
    d=g[g.dk==1]
    if len(d):
        d=d.iloc[0]; row.update(dk_p=d.ph,dk_spread=d.spread,dk_total=d.total)
    sb=g[(g.dk==1)|(g.name=='ESPN BET')].sort_values('dk',ascending=False)   # single book: DraftKings else ESPN BET
    if len(sb):
        d=sb.iloc[0]; row.update(sb_p=d.ph,sb_spread=d.spread,sb_total=d.total,sb_book=1.0 if d.dk==1 else 2.0)
    return pd.Series(row,dtype=float)
A=pd.DataFrame([dict(gid=k,**agg(g).to_dict()) for k,g in og.groupby('gid')])
P=games.merge(A,on='gid',how='left')
bad=(P.p_close.notna())&(P.spread.notna())&(P.spread.abs()>=2)&(((P.p_close>.5)&(P.spread>0))|((P.p_close<.5)&(P.spread<0)))
P['flag_incons']=bad.astype(int)
for c in ['p_close','spread','total','p_cover','p_over']: P.loc[bad,c]=np.nan
P['margin']=P.hs-P.as_ if 'as_' in P else P.hs-P['as']
P['tot']=P.hs+P['as']
P.sort_values(['sbdate','gid']).to_csv(f'{DT}/panel.csv.gz',index=False)
cov=P.groupby('season').agg(games=('gid','size'),ml=('p_close',lambda s:int(s.notna().sum())),spread=('spread',lambda s:int(s.notna().sum())),
    total=('total',lambda s:int(s.notna().sum())),dk=('dk_p',lambda s:int(s.notna().sum())),sb=('sb_p',lambda s:int(s.notna().sum())),incons=('flag_incons','sum'),med_books=('n_book','median')).reset_index()
print(cov.to_string()); cov.to_json(f'{DT}/coverage.json',orient='records')
