"""PART B game-line blind-spot tests B01-B18 + E5, E6, E7, E8 (PREREG v1). Writes results/b_games.csv, results/e_games.json"""
import json, numpy as np, pandas as pd, math
from common_be import *
from common import NBA_MAP, NHL_MAP
NHLX={'Los Angeles':'LA','NY Islanders':'NYI','NY Rangers':'NYR','St. Louis':'STL','San Jose':'SJ','Tampa Bay':'TB','New Jersey':'NJ','Vegas Golden Knights':'VGK','Utah':'UTA'}
MLBX={'CUB':'CHC','KAN':'KC','SDG':'SD','SFO':'SF','TAM':'TB','CHW':'CWS','WAS':'WSH','ATH':'OAK'}
def norm(s,t):
    if s=='nba': return NBA_MAP.get(t,NBA_MAP.get(str(t).replace(' ',''),t))
    if s=='nhl': return NHLX.get(t,NHL_MAP.get(str(t).replace(' ',''),t))
    if s=='mlb': return MLBX.get(t,t)
    return t
def win_ats(res): return np.where(res==0,np.nan,(res>0).astype(float))
def ats_side(d,side_home):
    """side_home: +1 bet home, -1 bet away, 0 none. returns w,p at -110"""
    m=side_home!=0; res=(d.margin+d.spread).values*side_home
    w=np.where(m&~np.isnan(res),win_ats(res),np.nan); p=np.where(np.isnan(w),np.nan,np.where(w==1,100/110,-1.0)); return w,p
def tot_side(d,mask,side):
    diff=(d.pts-d.total).values*(1 if side=='over' else -1); odds=(d.over_odds if side=='over' else d.under_odds).values
    w=np.where(mask&~np.isnan(diff),np.where(diff==0,np.nan,(diff>0).astype(float)),np.nan)
    p=np.array([np.nan if np.isnan(x) else profit(x==1, o if (not np.isnan(o) and abs(o)>=100) else -110) for x,o in zip(w,odds)]); return w,p
def ml_side(d,side_home):
    m=side_home!=0; hw=np.array((d.margin>0).astype(float).values); hw[d.margin.values==0]=np.nan
    w=np.where(m, np.where(side_home>0,hw,1-hw), np.nan); o=np.where(side_home>0,d.hml.values,d.aml.values).astype(float)
    w[np.isnan(o)]=np.nan
    p=np.array([np.nan if np.isnan(x) else profit(x==1,oo) for x,oo in zip(w,o)]); return w,p
def prep(s):
    d=load(s); d['home']=d.home.map(lambda t:norm(s,t)); d['away']=d.away.map(lambda t:norm(s,t))
    d['res']=d.margin+d.spread
    # long team table
    L=pd.concat([pd.DataFrame(dict(i=d.index,season=d.season,date=d.date,team=d.home,res=d.res,win=(d.margin>0).astype(float))),
                 pd.DataFrame(dict(i=d.index,season=d.season,date=d.date,team=d.away,res=-d.res,win=(d.margin<0).astype(float)))]).sort_values(['team','season','date','i'])
    gL=L.groupby(['team','season'])
    L['prev_res']=gL.res.shift(1); L['prev_date']=gL.date.shift(1); L['gno']=gL.cumcount()
    L['wpct']=gL.win.transform(lambda x:x.shift(1).expanding().mean())
    sd=d.groupby('season').res.std(); L['sd']=L.season.map(sd)
    H=L.drop_duplicates('i',keep='first') # placeholder
    for side,lab in [(d.home,'h'),(d.away,'a')]:
        key=L.set_index(['i','team'])
        idx=pd.MultiIndex.from_arrays([d.index,side])
        for c in ['prev_res','prev_date','gno','wpct','sd']:
            d[f'{lab}_{c}']=key[c].reindex(idx).values
    d['season_start']=d.groupby('season').date.transform('min'); d['sday']=(d.date-d.season_start).dt.days
    d['h_rest']=(d.date-pd.to_datetime(d.h_prev_date)).dt.days; d['a_rest']=(d.date-pd.to_datetime(d.a_prev_date)).dt.days
    return d
POP={'nfl':['DAL','GB','KC','PIT','SF','PHI'],'nba':['LAL','GSW','BOS','NYK'],'mlb':['NYY','LAD','BOS','CHC'],'nhl':['TOR','MTL','CHI','BOS','NYR']}
rows=[]
def add(tid,s,d,w,p,note=''):
    for e in ['PRIMARY','OOS','HOLDOUT','CONTEXT','MIDDLE']:
        m=(d.season.map(era)==e).values
        r=summ(w[m],p[m]); r.update(test=tid,sport=s,era=e,note=note); rows.append(r)
D={s:prep(s) for s in SPORTS}
for s in ['nfl','nba','cfb','cbb']:
    d=D[s]; th=-d.h_sd
    hb=(d.h_prev_res<=-d.h_sd); ab=(d.a_prev_res<=-d.a_sd)
    side=np.where(hb&~ab,1,np.where(ab&~hb,-1,0))
    for tid,sg,extra in [('B01',1,np.ones(len(d),bool)),('B02',-1,(d.sday<=30).values)]:
        sd_=np.where(extra,side*sg,0); w,p=ats_side(d,sd_); add(tid,s,d,w,p); w,p=ats_side(d,-sd_); add(tid+'_opp',s,d,w,p)
    mv=(d.spread-d.spread_open); ok=mv.abs().between(2,7)
    sd_=np.where(ok, -np.sign(mv)*-1,0)  # spread moved more negative (toward home) => bet away: side=-1 when mv<0
    sd_=np.where(ok, np.where(mv<0,-1,1),0); w,p=ats_side(d,sd_); add('B03',s,d,w,p); w,p=ats_side(d,-sd_); add('B03_opp',s,d,w,p)
for s in SPORTS:
    d=D[s]; mv=d.total-d.total_open; thr=0.5 if s in('nhl','mlb') else 2
    ok=(mv.abs()>=thr)&(mv.abs()<=7)
    for side,lab in [('under','B04'),('over','B04_opp')]:
        # against the move: total rose -> under
        m1=(ok&(mv>0)).values if side=='under' else (ok&(mv<0)).values
        w1,p1=tot_side(d,m1,'under' if lab=='B04' else 'under'); 
    wu,pu=tot_side(d,(ok&(mv>0)).values,'under'); wo,po=tot_side(d,(ok&(mv<0)).values,'over')
    w=np.where(np.isnan(wu),wo,wu); p=np.where(np.isnan(pu),po,pu); add('B04',s,d,w,p)
    wu,pu=tot_side(d,(ok&(mv<0)).values,'under'); wo,po=tot_side(d,(ok&(mv>0)).values,'over')
    w=np.where(np.isnan(wu),wo,wu); p=np.where(np.isnan(pu),po,pu); add('B04_opp',s,d,w,p)
for s,teams in POP.items():
    d=D[s]; hp=d.home.isin(teams); ap=d.away.isin(teams); side=np.where(hp&~ap,-1,np.where(ap&~hp,1,0))
    f=ats_side if s in('nfl','nba') else ml_side
    w,p=f(d,side); add('B05',s,d,w,p); w,p=f(d,-side); add('B05_opp',s,d,w,p)
d=D['cbb']; nov=(d.date.dt.month==11).values; side=np.where(nov,np.where(d.spread>0,1,np.where(d.spread<0,-1,0)),0)
w,p=ats_side(d,side); add('B06',s:='cbb',d,w,p); w,p=ats_side(d,-side); add('B06_opp','cbb',d,w,p)
d=D['cfb']; early=((d.date.dt.month==8)|((d.date.dt.month==9)&(d.date.dt.day<22))).values
side=np.where(early,np.where(d.spread>0,1,np.where(d.spread<0,-1,0)),0)
w,p=ats_side(d,side); add('B07','cfb',d,w,p); w,p=ats_side(d,-side); add('B07_opp','cfb',d,w,p)
w,p=tot_side(d,early,'under'); add('B08','cfb',d,w,p); w,p=tot_side(d,early,'over'); add('B08_opp','cfb',d,w,p)
d=D['cbb']
w,p=tot_side(d,(d.total>=160).values,'under'); add('B09','cbb',d,w,p); w,p=tot_side(d,(d.total>=160).values,'over'); add('B09_opp','cbb',d,w,p)
w,p=tot_side(d,(d.total<=125).values,'over'); add('B10','cbb',d,w,p); w,p=tot_side(d,(d.total<=125).values,'under'); add('B10_opp','cbb',d,w,p)
d=D['nba']; q95=d.groupby('season').total.quantile(.95).shift(1); q05=d.groupby('season').total.quantile(.05).shift(1)
hi=(d.total>=d.season.map(q95)).values; lo=(d.total<=d.season.map(q05)).values
w,p=tot_side(d,hi,'under'); add('B11','nba',d,w,p); w,p=tot_side(d,hi,'over'); add('B11_opp','nba',d,w,p)
w,p=tot_side(d,lo,'over'); add('B12','nba',d,w,p); w,p=tot_side(d,lo,'under'); add('B12_opp','nba',d,w,p)
for tid,ss in [('B13',['nhl']),('B14',['mlb']),('B15',['cfb','cbb'])]:
    for s in ss:
        d=D[s]; hd=(d.hml>=250)&~(d.aml>=250); ad=(d.aml>=250)&~(d.hml>=250)
        fav=np.where(hd,-1,np.where(ad,1,0))  # stated: bet favourite
        w,p=ml_side(d,fav); add(tid,s,d,w,p); w,p=ml_side(d,-fav); add(tid+'_opp',s,d,w,p)
d=D['nba']; late=((d.date.dt.month>=3)&(d.date.dt.month<=4)).values
hT=(d.h_wpct<.35)&(d.h_gno>=40)&(d.spread>0); aT=(d.a_wpct<.35)&(d.a_gno>=40)&(d.spread<0)
side=np.where(late&hT.values,1,np.where(late&aT.values,-1,0)); w,p=ats_side(d,side); add('B16','nba',d,w,p); w,p=ats_side(d,-side); add('B16_opp','nba',d,w,p)
d=D['nfl']; sr=((d.home_rest<=4)|(d.away_rest<=4)).values
w,p=tot_side(d,sr,'under'); add('B17','nfl',d,w,p); w,p=tot_side(d,sr,'over'); add('B17_opp','nfl',d,w,p)
d=D['nhl']; ab2=(d.a_rest==1)&~(d.h_rest==1); side=np.where(ab2,1,0)
w,p=ml_side(d,side); add('B18','nhl',d,w,p); w,p=ml_side(d,-side); add('B18_opp','nhl',d,w,p)
R=pd.DataFrame(rows); R.to_csv('results/b_games.csv',index=False)
# ---- E tests on games
E={}
from scipy.stats import spearmanr
# E5 churn: early (first 30 days) vs late spread MAE ratio, 2015-19 vs 2021-25
for s in ['cbb','cfb','nba','nfl']:
    d=D[s].dropna(subset=['res']).copy(); d['ae']=d.res.abs(); d['early']=d.sday<=30
    def ratio(g): return g[g.early].ae.mean()/g[~g.early].ae.mean()
    a=d[d.season.between(2015,2019)]; b=d[d.season.between(2021,2025)]
    rng=np.random.default_rng(1); bs=[]
    for _ in range(1000):
        bs.append(ratio(b.sample(len(b),replace=True,random_state=rng.integers(1e9)))-ratio(a.sample(len(a),replace=True,random_state=rng.integers(1e9))))
    E[f'E5_{s}']=dict(ratio_2015_19=round(ratio(a),4),ratio_2021_25=round(ratio(b),4),diff=round(ratio(b)-ratio(a),4),ci90=[round(x,4) for x in np.percentile(bs,[5,95])],p_one=float(np.mean(np.array(bs)<=0)))
# E6 secular drift: over rate vs YoY change in mean pts
ev=pd.read_csv('results/evolution_by_season.csv'); ev=ev[(ev.season<=2025)]
ev=ev.sort_values(['sport','season']); ev['dpts']=ev.groupby('sport').mean_pts.diff(); ev['ob']=ev.over_rate-0.5
x=ev.dropna(subset=['dpts','ob']); x=x[x.season>=2008]
x['z']=x.groupby('sport').dpts.transform(lambda v:(v-v.mean())/v.std())
r=spearmanr(x.z,x.ob); E['E6_all']=dict(n=len(x),rho=round(r.statistic,3),p=r.pvalue)
xp=x[x.season>=2015]; r=spearmanr(xp.z,xp.ob); E['E6_2015plus']=dict(n=len(xp),rho=round(r.statistic,3),p=r.pvalue)
E['E6_by_sport']={s:dict(rho=round(spearmanr(g.dpts,g.ob).statistic,3),n=len(g)) for s,g in x.groupby('sport')}
# E7 thin-market gap
e=ev.pivot(index='season',columns='sport',values='spread_eff')
gap=((e.cbb+e.cfb)/2-(e.nba+e.nfl)/2).dropna(); gg=gap[gap.index>=2015]
sl=np.polyfit(gg.index,gg.values,1)[0]; E['E7']=dict(gap_by_season={int(k):round(v,4) for k,v in gap.items()},slope_2015_2025=round(sl,5))
# E8 open->close info share SBR seasons
e8={}
for s in ['nba','cfb','cbb','nfl']:
    d=D[s].dropna(subset=['spread_open','res']); d=d[(d.spread-d.spread_open).abs()<=7]; d=d[d.season<=2021]
    d['g']=(d.margin+d.spread_open).abs()-(d.margin+d.spread).abs(); d['share']=d.g
    a=d[d.season<=2014]; b=d[d.season.between(2015,2021)]
    sa=a.g.mean()/(a.margin+a.spread_open).abs().mean(); sb=b.g.mean()/(b.margin+b.spread_open).abs().mean()
    diff=b.g.mean()-a.g.mean(); se=math.sqrt(a.g.var()/len(a)+b.g.var()/len(b))
    e8[s]=dict(share_context=round(sa,4),share_2015_21=round(sb,4),gain_context=round(a.g.mean(),4),gain_2015_21=round(b.g.mean(),4),z=round(diff/se,2),p=math.erfc(abs(diff/se)/math.sqrt(2)))
E['E8']=e8
json.dump(E,open('results/e_games.json','w'),indent=1,default=float)
print(json.dumps(E,indent=0,default=float)[:3000])
P=R[(R.era=='PRIMARY')&(R.n>0)][['test','sport','n','rate','roi','z','p']]
print(P.to_string())
