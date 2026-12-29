"""PART B props tests B19-B25 and PART E E1, E2, E4 on NBA cross-book props (PREREG v1). -> results/b_props.csv, results/e_props.json"""
import json, math, numpy as np, pandas as pd
m=pd.read_parquet('data/props_panel.parquet')
def imp(o): o=np.asarray(o,float); return np.where(o<0,-o/(-o+100),100/(o+100))
def dec(o): o=np.asarray(o,float); return np.where(o<0,1+100/(-o),1+o/100)
m['io']=imp(m.over_price); m['iu']=imp(m.under_price); m['ovr']=m.io+m.iu-1; m['nv']=m.io/(m.io+m.iu)
m=m[(m.ovr>-0.02)&(m.ovr<0.25)]
m['push']=m.stat==m.line; m['y']=(m.stat>m.line).astype(float); m.loc[m.push,'y']=np.nan
m['key']=m.event_id+'|'+m.market+'|'+m.pn
g=m.groupby('key'); m['nb']=g.book.transform('size'); m['med']=g.line.transform('median')
atmed=m[m.line==m.med]; cons=atmed.groupby('key').nv.mean().rename('cons_nv'); m=m.join(cons,on='key')
RETAIL=['draftkings','fanduel','betmgm','williamhill_us']; OFF=['betonlineag','bovada','mybookieag']
def clus(df,prof):
    df=df.assign(_p=prof).dropna(subset=['_p'])
    n=len(df)
    if n<30: return dict(n=n)
    e=df.groupby('event_id')._p.agg(['sum','size']); roi=e['sum'].sum()/e['size'].sum()
    G=len(e); resid=e['sum']-roi*e['size']; se=math.sqrt((resid**2).sum()*G/(G-1))/e['size'].sum()
    z=roi/se if se>0 else 0
    return dict(n=n,games=G,roi=round(roi,4),z=round(z,2),p=math.erfc(abs(z)/math.sqrt(2)),hit=round(float(np.nanmean(df.w)),4))
def bet(df,side):
    w=np.where(side=='over',df.y,1-df.y); pr=np.where(side=='over',df.over_price,df.under_price)
    prof=np.where(np.isnan(w),np.nan,np.where(w==1,dec(pr)-1,-1.0)); return w,prof
rows=[]
def add(tid,df,side,note=''):
    side=np.asarray(side) if not isinstance(side,str) else np.full(len(df),side)
    w,p=bet(df,side); df=df.assign(w=w)
    for s in ['2023-24','2024-25','2025-26','PRIMARY']:
        mm=(df.season_lbl.isin(['2023-24','2024-25'])) if s=='PRIMARY' else (df.season_lbl==s)
        r=clus(df[mm.values],p[mm.values]); r.update(test=tid,window=s,note=note); rows.append(r)
# B19 outlier book
thr=np.where(m.market=='player_points',1.0,0.5); ok=(m.nb>=3)
lo=ok&(m.line-m.med<=-thr); hi=ok&(m.line-m.med>=thr)
d=m[lo|hi]; side=np.where((d.line<d.med),'over','under'); add('B19',d,side); add('B19_opp',d,np.where(side=='over','under','over'))
# B20 retail unders
d=m[m.book.isin(RETAIL)]; add('B20',d,'under'); add('B20_opp',d,'over')
# per-prop consensus best price rows (one bet per prop): at median line
am=m[m.line==m.med].copy()
bo=am.loc[am.groupby('key').over_price.idxmax()].set_index('key'); bu=am.loc[am.groupby('key').under_price.idxmax()].set_index('key')
P=bo[['event_id','market','pn','line','y','season_lbl','cons_nv','l3','starter','n_star_out','nb']].copy(); P['over_price']=bo.over_price; P['under_price']=bu.under_price.reindex(P.index)
P['q']=P.groupby(['season_lbl','market']).line.rank(pct=True)
d=P[P.q<=.25]; add('B21',d,'under'); add('B21_opp',d,'over')
d=P[P.q>=.75]; add('B21_star_under',d,'under',note='descriptive contrast')
hot=P.l3>=1.25*P.line; cold=P.l3<=0.75*P.line
add('B22',P[hot],'under'); add('B22_opp',P[hot],'over'); add('B23',P[cold],'over'); add('B23_opp',P[cold],'under')
d=P[(P.market=='player_points')&(P.n_star_out>=1)&(P.starter==1)]; add('B24',d,'over'); add('B24_opp',d,'under')
fo=P.cons_nv-imp(P.over_price); fu=(1-P.cons_nv)-imp(P.under_price)
so=(fo>=0.03)&(fo>=fu); su=(fu>=0.03)&(fu>fo)
d=P[so|su]; add('B25',d,np.where(so[so|su],'over','under'),note='best price vs consensus nv>=3pp')
R=pd.DataFrame(rows); R.to_csv('results/b_props.csv',index=False)
# ---------- E1 E2 E4
E={}
def ll(p,y): p=np.clip(p,1e-4,1-1e-4); return -(y*np.log(p)+(1-y)*np.log(1-p))
e1={}
for s,gs in m.groupby('season_lbl'):
    disp=gs[gs.nb>=3].groupby('key').line.std().mean()
    cal=gs.dropna(subset=['y']); 
    e1[s]=dict(median_overround=round(float(gs.ovr.median()),4),overround_by_book={b:round(float(x),4) for b,x in gs.groupby('book').ovr.median().items()},
               line_sd_across_books=round(float(disp),4),over_hit=round(float(cal.y.mean()),4),mean_nv_over=round(float(cal.nv.mean()),4),
               cal_gap_over=round(float(cal.y.mean()-cal.nv.mean()),4),n=len(gs),books_per_prop=round(float(gs.nb.mean()),2))
E['E1']=e1
# E2 accuracy: each book at median line vs consensus on same props
e2={}
am2=am.dropna(subset=['y'])
for s,gs in am2.groupby('season_lbl'):
    out={}
    for b,gb in gs.groupby('book'):
        if len(gb)<2000: continue
        d=(ll(gb.nv.values,gb.y.values)-ll(gb.cons_nv.values,gb.y.values)); ev=gb.event_id.values
        t=pd.DataFrame(dict(d=d,e=ev)).groupby('e').d.agg(['sum','size']); mu=t['sum'].sum()/t['size'].sum()
        G=len(t); se=math.sqrt(((t['sum']-mu*t['size'])**2).sum()*G/(G-1))/t['size'].sum()
        out[b]=dict(n=len(gb),ll_minus_consensus=round(mu,5),z=round(mu/se,2),brier=round(float(np.mean((gb.nv-gb.y)**2)),5))
    e2[s]=out
E['E2']=e2
# E4 shading asymmetry on stars (top quartile line): over markup vs under markup relative to consensus nv
m['q']=m.groupby(['season_lbl','market']).line.rank(pct=True)
st=m[(m.q>=.75)&(m.line==m.med)].copy(); st['mk_over']=st.io-st.cons_nv; st['mk_under']=st.iu-(1-st.cons_nv); st['asym']=st.mk_over-st.mk_under
st['tier']=np.where(st.book.isin(RETAIL),'retail',np.where(st.book.isin(OFF),'offshore','other'))
E['E4']={f'{s}|{t}':dict(n=len(g),asym=round(float(g.asym.mean()),4),se=round(float(g.asym.std()/math.sqrt(len(g))),4)) for (s,t),g in st.groupby(['season_lbl','tier'])}
bn=m[(m.q<=.25)&(m.line==m.med)].copy(); bn['asym']=(bn.io-bn.cons_nv)-(bn.iu-(1-bn.cons_nv)); bn['tier']=np.where(bn.book.isin(RETAIL),'retail',np.where(bn.book.isin(OFF),'offshore','other'))
E['E4_bench']={f'{s}|{t}':dict(n=len(g),asym=round(float(g.asym.mean()),4)) for (s,t),g in bn.groupby(['season_lbl','tier'])}
json.dump(E,open('results/e_props.json','w'),indent=1,default=float)
print(json.dumps(E,indent=0,default=float)[:6000])
print(R.to_string())
