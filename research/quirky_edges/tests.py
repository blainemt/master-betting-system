"""Quirky edges v1 tests — definitions frozen in PREREG.md (commit b4042e65). Writes results/results.csv + results/detail.json."""
import sys, os, json, numpy as np, pandas as pd, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *
os.makedirs(os.path.join(H,'results'),exist_ok=True)
R=[]  # rows: test, era, metrics
def add(test, kind, era, d, note=''):
    R.append(dict(test=test, kind=kind, era=era, note=note, **d))
def bet_test(test, df, kind, side, note=''):
    df=df.copy(); df['era']=df.season.map(season_era)
    for era,g in df.groupby('era'):
        if era=='OTHER' or len(g)==0: continue
        w,p=grade(g,kind,side); add(test,f'{kind}:{side}',era,summarize(w,p),note)
# ---------------- NBA base frames ----------------
nba=pd.read_parquet(f'{HT}/data/games_nba.parquet')
nba=nba[nba.post==0].copy()
for c in ['home','away']: nba[c]=nba[c].map(lambda x: NBA_MAP.get(x,x))
nba=nba[nba.home.isin(list(NBA_TZ)+['ATL','BOS','BKN','CHA','CLE','DET','IND','MIA','NYK','ORL','PHI','TOR','WAS'])]
nba['date']=pd.to_datetime(nba.date).dt.normalize()
pbp=pd.read_parquet(os.path.join(H,'data','nba_games_pbp.parquet'))
pbp['date']=pd.to_datetime(pbp.date.astype(str)).dt.normalize()
# schedule = PBP (2022-25 complete) + odds frame for other seasons
sch=pd.concat([pbp[['season','date','home','away']], nba[~nba.season.isin([2022,2023,2024,2025])][['season','date','home','away']]]).drop_duplicates(['date','home'])
tg=pd.concat([sch.assign(team=sch.home,is_home=1,opp=sch.away),sch.assign(team=sch.away,is_home=0,opp=sch.home)]).sort_values(['team','date'])
tg['prev_date']=tg.groupby(['team','season']).date.shift(1); tg['rest']=(tg.date-tg.prev_date).dt.days-1
tg['next_home']=tg.groupby(['team','season']).is_home.shift(-1)
# road streak length before this game (consecutive away games immediately before) and current road-trip length
def streaks(g):
    before=[]; c=0
    for h in g.is_home: before.append(c); c = c+1 if h==0 else 0
    g=g.copy(); g['away_before']=before
    # length of the road trip this game belongs to (for away games)
    trip=np.zeros(len(g),int); hv=g.is_home.values; i=0
    while i<len(hv):
        if hv[i]==0:
            j=i
            while j<len(hv) and hv[j]==0: j+=1
            trip[i:j]=j-i; i=j
        else: i+=1
    g['trip_len']=trip; return g
tg=pd.concat([streaks(g) for _,g in tg.groupby(['team','season'])])
TG={c:dict(zip(zip(tg.date,tg.team),tg[c])) for c in ['rest','away_before','trip_len','next_home']}
nb=nba.merge(pbp[['date','home','tip_utc','game_id']],on=['date','home'],how='left')
def tgv(df, who, col): return [TG[col].get((d,t),np.nan) for d,t in zip(df.date, df[who])]
nb['h_rest']=tgv(nb,'home','rest'); nb['a_rest']=tgv(nb,'away','rest')
nb['h_away_before']=tgv(nb,'home','away_before'); nb['a_trip']=tgv(nb,'away','trip_len'); nb['a_next_home']=tgv(nb,'away','next_home')
PAC=['LAL','LAC','GSW','SAC','POR']; EAST=[t for t in nb.home.unique() if nba_tz(t)=='America/New_York']
# ---- QO1/QO2 East visitor at Pacific arena
q=nb[nb.home.isin(PAC)&nb.away.isin(EAST)]
bet_test('QO1',q,'ats','home','East visitor at Pacific arena -> visitor fails to cover (bet home)')
bet_test('QO2',q,'total','under')
# ---- QO4 DST weeks
def dst_dates(y):
    nov=[dt.date(y,11,d) for d in range(1,8) if dt.date(y,11,d).weekday()==6][0]
    mar=[dt.date(y+1,3,d) for d in range(8,15) if dt.date(y+1,3,d).weekday()==6][0]
    return [pd.Timestamp(nov),pd.Timestamp(mar)]
nb['dst']=[any(0<=(d-x).days<=6 for x in dst_dates(s)) for d,s in zip(nb.date,nb.season)]
bet_test('QO4',nb[nb.dst],'total','under')
# ---- QO5 first home game after >=5 road ; QO6 final game of >=5 road trip ; QO7 visitor 0 rest at DEN/UTA
bet_test('QO5',nb[nb.h_away_before>=5],'ats','away','home after >=5-game road trip -> home fails (bet away)')
bet_test('QO6',nb[(nb.a_trip>=5)&(nb.a_next_home==1)],'ats','away')
bet_test('QO7',nb[nb.home.isin(['DEN','UTA'])&(nb.a_rest==0)],'ats','home')
# ---- QO8/QO9 Cup group play
cupf=os.path.join(H,'data','nba_cup_flags.csv')
if os.path.exists(cupf):
    cp=pd.read_csv(cupf); cp=cp[cp.note.fillna('').str.contains('Group')]
    cp['home']=cp.home.map(lambda x: NBA_MAP.get(x,x)); cp['date']=pd.to_datetime(cp.date)
    # ESPN scoreboard dates are US dates; match on +-0 days
    k=set(zip(cp.date,cp.home)); c=nb[[ (d,h) in k for d,h in zip(nb.date,nb.home)]].copy()
    fav_home=c[c.spread<0]; fav_away=c[c.spread>0]
    rows=pd.concat([fav_home.assign(side='home'),fav_away.assign(side='away')])
    rows['era']=rows.season.map(season_era)
    for era,g in rows.groupby('era'):
        w1,p1=grade(g[g.side=='home'],'ats','home'); w2,p2=grade(g[g.side=='away'],'ats','away')
        add('QO8','ats:favorite',era,summarize(np.r_[w1,w2],np.r_[p1,p2]))
    bet_test('QO9',c,'total','over')
else:
    add('QO8','ats:favorite','PRIMARY',dict(n=0),'UNTESTED: no cup flags'); add('QO9','total:over','PRIMARY',dict(n=0),'UNTESTED')
# ---- QO10 big spreads -> over
bet_test('QO10',nb[nb.spread.abs()>=13],'total','over')
# ---- tip local time (PBP tip for 2022-25; ESPN date_utc for others)
esp=pd.read_csv(f'{HT}/data/espn_nba.csv'); esp=esp[esp.season_type==2].copy()
esp['home']=esp.home.map(lambda x: NBA_MAP.get(x,x)); esp['utc']=pd.to_datetime(esp.date_utc,utc=True)
esp['date']=[u.tz_convert(ZoneInfo(nba_tz(h))).tz_localize(None).normalize() for u,h in zip(esp.utc,esp.home)]
eu=dict(zip(zip(esp.date,esp.home),esp.utc))
def tip_local(r):
    u=r.tip_utc if isinstance(r.tip_utc,str) else None
    t=pd.Timestamp(u) if u else eu.get((r.date,r.home))
    if t is None or pd.isna(t): return np.nan
    if t.tzinfo is None: t=t.tz_localize('UTC')
    return t.tz_convert(ZoneInfo(nba_tz(r.home))).hour + t.tz_convert(ZoneInfo(nba_tz(r.home))).minute/60
nb['tip_local']=nb.apply(tip_local,axis=1)
bet_test('QO11',nb[nb.tip_local<16],'total','under')
bet_test('QO23',nb[(nb.tip_local<16)&nb.home.isin(PAC)&nb.away.isin(EAST)],'ats','away')
# ---- QO12 marquee days
def mlk(y): return [pd.Timestamp(dt.date(y,1,d)) for d in range(15,22) if dt.date(y,1,d).weekday()==0][0]
first=nb.groupby('season').date.min()
nb['marquee']=[(d.month==12 and d.day==25) or d==mlk(s+1) or d==first[s] for d,s in zip(nb.date,nb.season)]
bet_test('QO12',nb[nb.marquee],'total','over')
# ---- QO13 first game after All-Star break
ASG={2021:'2022-02-20',2022:'2023-02-19',2023:'2024-02-18',2024:'2025-02-16',2025:'2026-02-15',**{y:None for y in range(2007,2021)}}
post=[]
for s,g in nb.groupby('season'):
    a=ASG.get(s)
    if not a: continue
    g2=g[g.date>pd.Timestamp(a)]; fd=g2.date.min()
    if pd.isna(fd): continue
    post.append(g2[g2.date<=fd+pd.Timedelta(days=1)])
if post: bet_test('QO13',pd.concat(post),'total','under')
# ---- R1 2023-24 post-ASG unders (and the same window 2024-25 as OOS)
r1=nb[(nb.season==2023)&(nb.date>=pd.Timestamp('2024-02-22'))]; w,p=grade(r1,'total','under'); add('R1','total:under','PRIMARY',summarize(w,p),'2023-24 post-ASG')
r1b=nb[(nb.season==2024)&(nb.date>=pd.Timestamp('2025-02-19'))]; w,p=grade(r1b,'total','under'); add('R1','total:under','OOS_2025',summarize(w,p),'2024-25 post-ASG (next-season replication)')
r1c=nb[(nb.season==2023)&(nb.date<pd.Timestamp('2024-02-22'))]; w,p=grade(r1c,'total','under'); add('R1_pre','total:under','DESCRIPTIVE',summarize(w,p),'2023-24 pre-ASG')
nb.to_parquet(os.path.join(H,'data','nba_joined.parquet'))
# ================= PBP tests (2022-23..2025-26) =================
pb=pbp[pbp.max_period>=4].copy().sort_values(['date','game_id'])
pb=pb[pb.a1_side.notna()&pb.a2_side.notna()&(pb.a1_side!=pb.a2_side)&(pb.h1_side!=pb.a1_side)]
pb['era']=pb.season.map(season_era)
# QV1: normal end per arena from earlier games (current+previous season), leave-current-out
flip=[]; hist={}
for r in pb.itertuples():
    key=r.home; hs=[x for x in hist.get(key,[]) if x[0]>=r.season-1]
    if len(hs)>=10:
        right=sum(1 for x in hs if x[1]=='right'); normal='right' if right>=len(hs)/2 else 'left'
        flip.append(int(r.a1_side!=normal))
    else: flip.append(np.nan)
    hist.setdefault(key,[]).append((r.season,r.a1_side))
pb['flip']=flip
# QV2: visitor's prior road flip rate
pred=[]; vh={}
for r in pb.itertuples():
    hs=[x for x in vh.get(r.away,[]) if x[0]>=r.season-1 and not np.isnan(x[1])]
    pred.append(np.nan if len(hs)<8 else float(np.mean([x[1] for x in hs])>=0.5))
    vh.setdefault(r.away,[]).append((r.season,r.flip))
pb['pred_flip']=pred
for era,g in pb.groupby('era'):
    add('QV1','points:D(flip)-D(normal)',era,welch(g[g.flip==1].D,g[g.flip==0].D))
    add('QV2','points:D(predflip)-D(not)',era,welch(g[g.pred_flip==1].D,g[g.pred_flip==0].D))
    add('QV2_flip_share','descriptive',era,dict(n=int(g.flip.notna().sum()),rate=round(float(g.flip.mean()),4)))
# who flips (team-season flip rate as visitor)
fr=pb.groupby(['season','away']).flip.agg(['mean','count']).reset_index()
fr[fr['mean']>=0.5].to_csv(os.path.join(H,'results','qv_flip_teams.csv'),index=False)
# QV3: flip games total vs close
j=pb.merge(nb[['date','home','total','over_odds','under_odds','hs','as_','spread']],on=['date','home'],how='inner')
bet_test('QV3',j[j.flip==1],'total','over')
# QV4: end effect persistence E = 0.5*(pts at right basket - pts at left basket)
def ptsR(r):
    hr = (r.h1 if r.h1_side=='right' else 0)+(r.h2 if r.h2_side=='right' else 0)
    ar = (r.a1 if r.a1_side=='right' else 0)+(r.a2 if r.a2_side=='right' else 0)
    tot=r.h1+r.h2+r.a1+r.a2; return 0.5*((hr+ar)-(tot-hr-ar))
pb['E']=pb.apply(ptsR,axis=1)
ae=pb.groupby(['home','season']).E.mean().unstack()
pairs=[(ae[s].values,ae[s+1].values) for s in [2022,2023,2024] if s+1 in ae]
x=np.concatenate([a for a,b in pairs]); y=np.concatenate([b for a,b in pairs]); m=~np.isnan(x)&~np.isnan(y)
r_=np.corrcoef(x[m],y[m])[0,1]; nn=m.sum(); z=np.arctanh(r_)*np.sqrt(nn-3)
add('QV4','corr arena end-effect t vs t+1','PRIMARY',dict(n=int(nn),rate=round(r_,4),z=round(z,3),p=math.erfc(abs(z)/math.sqrt(2))),'pairs 22->23,23->24,24->25')
pb[['season','home','E']].groupby(['home','season']).E.agg(['mean','count']).to_csv(os.path.join(H,'results','qv4_arena_end_effect.csv'))
# QO3: referee crew whistle (prior FTA per game per official)
pb['fta']=pb.h1_fta+pb.a1_fta+pb.h2_fta+pb.a2_fta
offh={}; crew=[]
for r in pb.itertuples():
    offs=[o for o in str(r.officials).split(',') if o]
    vals=[np.mean(offh[o]) for o in offs if len(offh.get(o,[]))>=15]
    crew.append(np.mean(vals) if len(vals)>=2 else np.nan)
    for o in offs: offh.setdefault(o,[]).append(r.fta)
pb['crew']=crew
thr=[]
for s,g in pb.groupby('season'):
    cv=g.crew.values; t=[np.nan if np.isnan(cv[:i]).sum()>i-100 else np.nanpercentile(cv[:i],66.7) for i in range(len(cv))]
    thr+=t
pb['crew_thr']=thr
pb['crew_hi']=pb.crew>pb.crew_thr
j=pb.merge(nb[['date','home','total','over_odds','under_odds','hs','as_','spread']],on=['date','home'],how='inner')
bet_test('QO3',j[j.crew_hi],'total','over')
# QO26: high-whistle first half -> lower D
pb['fta1']=pb.h1_fta+pb.a1_fta
pb['fta1_hi']=pb.groupby('season').fta1.transform(lambda s: s>s.quantile(0.667))
for era,g in pb.groupby('era'):
    add('QO26','points:D(hi 1H FTA)-D(rest)',era,welch(g[g.fta1_hi].D,g[~g.fta1_hi].D),'claim: negative')
pb.to_parquet(os.path.join(H,'data','nba_pbp_features.parquet'))
# ================= NFL (raw nflverse) =================
nf=pd.read_csv(f'{HT}/raw/nflverse_games.csv'); nf=nf[(nf.game_type=='REG')&nf.home_score.notna()&nf.total_line.notna()].copy()
nf=nf.drop(columns=['total']).rename(columns={'home_score':'hs','away_score':'as_','total_line':'total'})
nf['spread']=-nf.spread_line  # nflverse spread_line = home margin expected (positive = home fav) -> home line
nf['date']=pd.to_datetime(nf.gameday); nf['sport']='nfl'
nf['surface']=nf.surface.fillna('').str.strip()
# QO14 Thanksgiving / Christmas
tg_=nf[((nf.date.dt.month==11)&(nf.date.dt.weekday==3)&(nf.date.dt.day>=22)&(nf.date.dt.day<=28))|((nf.date.dt.month==12)&(nf.date.dt.day==25))]
bet_test('QO14',tg_,'total','under')
# QO15 grass -> under
bet_test('QO15',nf[nf.surface.isin(['grass','dessograss'])],'total','under')
add('QO15_turf','total:under','DESCRIPTIVE',dict(n=0),'see grass')
# QO16 crew chief prior total residual
nf=nf.sort_values('date'); rh={}; cv=[]
nf['resid']=nf.hs+nf.as_-nf.total
for r in nf.itertuples():
    h=[x for x in rh.get(r.referee,[]) if x[0]>=r.season-2]
    cv.append(np.mean([x[1] for x in h]) if len(h)>=16 else np.nan)
    if isinstance(r.referee,str): rh.setdefault(r.referee,[]).append((r.season,r.resid))
nf['ref_resid']=cv
nf['ref_hi']=nf.groupby('season').ref_resid.transform(lambda s: s>s.quantile(0.667))
bet_test('QO16',nf[nf.ref_hi],'total','over')
# QO24 dome team outdoors cold -> bet home (against the dome visitor)
dome=nf[nf.roof.isin(['dome','closed'])].groupby(['season','home_team']).size()
tot_home=nf.groupby(['season','home_team']).size()
domes=set(k for k,v in (dome/tot_home).items() if v>=0.5)
q=nf[(nf.roof=='outdoors')&(nf.temp<=40)&np.array([ (s,a) in domes for s,a in zip(nf.season,nf.away_team)])]
bet_test('QO24',q,'ats','home')
# QO25 night game Pacific visitor at Eastern home -> visitor covers
PACN={'LA','LAR','LAC','SD','OAK','LV','SF','SEA'}; EASTN={'NE','NYJ','NYG','BUF','MIA','PHI','PIT','BAL','WAS','CLE','CIN','DET','ATL','CAR','TB','JAX','IND'}
nf['hour']=nf.gametime.str[:2].astype(float)
bet_test('QO25',nf[(nf.hour>=20)&nf.away_team.isin(PACN)&nf.home_team.isin(EASTN)],'ats','away')
# R2/R3 NFL weeks 1-6 2024 and 2025 over rate (two-sided; reported as over)
for s,tid in [(2024,'R2'),(2025,'R3')]:
    g=nf[(nf.season==s)&(nf.week<=6)]; w,p=grade(g,'total','over'); add(tid,'total:over','PRIMARY' if s==2024 else 'OOS_2025',summarize(w,p),f'{s} weeks 1-6')
    g=nf[(nf.season==s)&(nf.week>6)]; w,p=grade(g,'total','over'); add(tid+'_rest','total:over','DESCRIPTIVE',summarize(w,p),f'{s} weeks 7+')
# ================= NHL =================
nh=pd.read_parquet(f'{HT}/data/games_nhl.parquet'); nh=nh[nh.post==0].copy()
for c in ['home','away']: nh[c]=nh[c].map(lambda x: NHL_MAP.get(x,x))
nh['date']=pd.to_datetime(nh.date)
WARM={'TB','FLA','DAL','VGK','ANA','LA','SJ','ARI'}
bet_test('QO17',nh[nh.home.isin(WARM)&nh.date.dt.month.isin([10,4])],'total','under')
en=pd.read_csv(f'{HT}/data/espn_nhl.csv'); en=en[en.season_type==2].copy()
en['hs']=en.home_score; en['as_']=en.away_score; en['total']=en.total_close; en['over_odds']=en.over_odds_close; en['under_odds']=en.under_odds_close
en['season']=en.season-1
en['loc_h']=[local_time(u,NHL_TZ.get(h,'America/New_York')).hour for u,h in zip(en.date_utc,en.home)]
bet_test('QO18',en[(en.loc_h<14)&en.total.notna()],'total','under')
# ================= MLB =================
em=pd.read_csv(f'{HT}/data/espn_mlb.csv'); em=em[(em.season_type==2)&em.total_close.notna()].copy()
em['hs']=em.home_score; em['as_']=em.away_score; em['total']=em.total_close; em['over_odds']=em.over_odds_close; em['under_odds']=em.under_odds_close
em['loct']=[local_time(u,MLB_TZ.get(h,'America/New_York')) for u,h in zip(em.date_utc,em.home)]
em['ldate']=[t.date() for t in em.loct]; em['lh']=[t.hour for t in em.loct]
allm=pd.read_csv(f'{HT}/data/espn_mlb.csv')
allm['loct']=[local_time(u,MLB_TZ.get(h,'America/New_York')) for u,h in zip(allm.date_utc,allm.home)]
night={}
for r in allm.itertuples():
    if r.loct.hour>=18:
        for t in (r.home,r.away): night[(t,r.loct.date())]=True
em['dan']=[ (lh<17) and night.get((h,d-dt.timedelta(1)),False) and night.get((a,d-dt.timedelta(1)),False) for lh,h,a,d in zip(em.lh,em.home,em.away,em.ldate)]
bet_test('QO19',em[em.dan],'total','under')
mlb=pd.read_parquet(f'{HT}/data/games_mlb.parquet'); mlb=mlb[mlb.post==0]
bet_test('QO20',mlb[mlb.home=='COL'],'total','under')
# R5 MLB 2023 pitch clock: through May 31 2023 over
mlb['date']=pd.to_datetime(mlb.date)
g=mlb[(mlb.season==2023)&(mlb.date<=pd.Timestamp('2023-05-31'))]; w,p=grade(g,'total','over'); add('R5','total:over','PRIMARY',summarize(w,p),'2023 through May 31')
g=mlb[(mlb.season==2023)&(mlb.date>pd.Timestamp('2023-05-31'))]; w,p=grade(g,'total','over'); add('R5_rest','total:over','DESCRIPTIVE',summarize(w,p),'2023 after May')
# ================= CFB =================
ec=pd.read_csv(f'{HT}/data/espn_cfb.csv'); ec=ec[ec.total_close.notna()].copy()
ec['hs']=ec.home_score; ec['as_']=ec.away_score; ec['total']=ec.total_close; ec['over_odds']=ec.over_odds_close; ec['under_odds']=ec.under_odds_close
ec['et']=[local_time(u,'America/New_York') for u in ec.date_utc]
ec['late']=[ (t.hour>=22) or (t.hour<4) for t in ec.et]
bet_test('QO21',ec[ec.late],'total','over')
cf=pd.read_parquet(f'{HT}/data/games_cfb.parquet'); cf=cf[cf.post==0].copy(); cf['date']=pd.to_datetime(cf.date)
cf['wk']=cf.groupby('season').date.transform(lambda s: ((s-s.min()).dt.days//7)+1)
g=cf[(cf.season==2023)&(cf.wk<=5)]; w,p=grade(g,'total','under'); add('R4','total:under','PRIMARY',summarize(w,p),'2023 weeks 1-5')
g=cf[(cf.season==2023)&(cf.wk>5)]; w,p=grade(g,'total','under'); add('R4_rest','total:under','DESCRIPTIVE',summarize(w,p),'2023 weeks 6+')
# ================= CBB =================
cb=pd.read_parquet(f'{HT}/data/games_cbb.parquet'); cb=cb[cb.post==0].copy(); cb['date']=pd.to_datetime(cb.date)
bet_test('QO22',cb[(cb.neutral==1)&(cb.date.dt.month==11)],'total','under')
# ================= R6 cross-sport early-season lag =================
frames={'nba':nb,'nhl':nh,'cfb':cf,'cbb':cb,'mlb':mlb,'nfl':nf.assign(post=0)}
r6=[]
for sp,df in frames.items():
    lo,hi=TOTAL_RANGE[sp]; df=df[df.total.notna()&df.hs.notna()&(df.total>=lo)&(df.total<=hi)].copy(); df['date']=pd.to_datetime(df.date); df['act']=df.hs+df.as_; df['sport']=sp
    for s in sorted(df.season.unique()):
        cur=df[df.season==s]; prev=df[df.season==s-1]
        if len(prev)<50 or len(cur)<20: continue
        d0=cur.date.min(); early=cur[cur.date<d0+pd.Timedelta(days=14)]
        if len(early)<10: continue
        sig=early.act.mean()-prev.act.mean()
        win=cur[(cur.date>=d0+pd.Timedelta(days=14))&(cur.date<d0+pd.Timedelta(days=45))]
        if sp=='nfl': win=cur[(cur.week>=3)&(cur.week<=6)]
        side='over' if sig>0 else 'under'
        w,p=grade(win,'total',side); r6.append(win.assign(w=w,p=p,sp=sp,sig=sig))
r6=pd.concat(r6); r6['era']=r6.season.map(season_era)
for era,g in r6.groupby('era'):
    if era=='OTHER': continue
    add('R6','total:lag-direction',era,summarize(g.w.values,g.p.values),'pooled sports')
r6.groupby(['sp','season']).agg(sig=('sig','first'),n=('w','count'),rate=('w','mean'),roi=('p','mean')).to_csv(os.path.join(H,'results','r6_by_sport_season.csv'))
# ================= BH across PRIMARY =================
res=pd.DataFrame(R)
prim=res[(res.era=='PRIMARY')&res.p.notna()].copy()
prim['q_bh']=bh(prim.p.values)
res=res.merge(prim[['test','kind','q_bh']],on=['test','kind'],how='left')
res.to_csv(os.path.join(H,'results','results.csv'),index=False)
print(res.to_string())
