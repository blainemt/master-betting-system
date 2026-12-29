#!/usr/bin/env python3
"""MR-47 parts F and R. Follows PREREG.md."""
import json, re, math, sys, copy, collections, datetime
import numpy as np, pandas as pd
from scipy.stats import norm
from scipy.special import ndtr
from scipy.optimize import least_squares
ROOT='/workspace/master-betting'; MY=ROOT+'/research/model_continuous/mr47_cbb_blowout_spread_no_2026-12-09'
sys.path.insert(0,ROOT); sys.dont_write_bytecode=True
from research.cbb import market_anchor as MA
SEED=20261203; B=2000
OUT={}
def bm(v):
    v=np.asarray(v,float); n=len(v)
    if n==0: return None
    r=np.random.default_rng(SEED); idx=r.integers(0,n,(B,n)); m=v[idx].mean(1)
    return [round(float(v.mean()),4),round(float(np.percentile(m,2.5)),4),round(float(np.percentile(m,97.5)),4)]
def fit(points):  # verbatim logic of research/strategy_lab/exp251_cbb_normal_fit.fit, returns signed S for fav
    pts=[(t,x,p) for t,x,p in points if 0.02<=p<=0.98]
    teams=sorted({t for t,_,_ in pts})
    if len(pts)<3 or len({x for _,x,_ in pts})<2 or not (1<=len(teams)<=2): return None
    A=teams[0]; sgn=np.array([1.0 if t==A else -1.0 for t,_,_ in pts]); xs=np.array([x for _,x,_ in pts]); ps=np.array([p for _,_,p in pts])
    def r(th): return ndtr((sgn*th[0]-xs)/th[1])-ps
    best=None
    for s0 in (-30,-15,0,15,30):
        try: o=least_squares(r,[s0,11.0],bounds=([-80,3],[80,40]))
        except Exception: continue
        if o.success and (best is None or o.cost<best.cost): best=o
    if best is None: return None
    S,sd=best.x
    return dict(A=A,SA=float(S),sd=float(sd),teams=teams,n=len(pts))
def p_team_gt(f,team,X):  # P(team margin > X) under ladder fit
    S=f['SA'] if team==f['A'] else -f['SA']
    return float(ndtr((S-X)/f['sd']))
def team_of(s): return s.split(' wins by over')[0].strip()
g=pd.read_parquet(ROOT+'/data/cbb/games.parquet'); g=g[g.final==True].copy(); g['gid']=g.game_id.astype(str)
G=g.set_index('gid')
FILES=['dec03_hp','dec04_hp','dec08_hp','dec09_hp']
latest={}   # game -> (fileidx, C list)
pools={}
for i,fn in enumerate(FILES):
    C=json.load(open(f'{ROOT}/research/live_snipe/{fn}/cbbpool.json'))
    C=copy.deepcopy(C); st=MA.apply(C); pools[fn]=(C,st)
    gs=collections.defaultdict(list)
    for c in C:
        if c.get('mkt')=='SPREAD': gs[str(c['game'])].append(c)
    for gid,cs in gs.items():
        lead=[c.get('lead_h') for c in cs if c.get('lead_h') is not None]
        if lead and min(lead)<=0: continue
        latest[gid]=(i,cs)
OUT['anchor_stats']={fn:pools[fn][1] for fn in FILES}
rows=[]; stats=collections.Counter()
for gid,(i,cs) in latest.items():
    pts=[]
    for c in cs:
        if c.get('bet_side')=='yes' and c.get('yes_bid') is not None and c.get('yes_ask') is not None and 0<c['yes_bid']<c['yes_ask']<1 and c.get('X') is not None:
            pts.append((team_of(c['yes_sub']),float(c['X']),(c['yes_bid']+c['yes_ask'])/2))
    f=fit(pts)
    for c in cs:
        if c.get('bet_side')!='no' or c.get('X') is None: continue
        hs=c.get('book_home_spread'); src='book'
        side=c['side']; X=float(c['X'])
        if hs is None or hs==0:
            stats['no_book']+=1
            if f is None or team_of(c['yes_sub']) not in f['teams']: continue
            Sg=f['SA'] if team_of(c['yes_sub'])==f['A'] else -f['SA']   # rung team's signed ladder spread (+ = favorite)
            if Sg<=0: continue
            S=Sg; src='fit'
        else:
            fav_home=hs<0
            if (side=='home')!=fav_home: continue   # rung team is the dog
            S=abs(hs)
        if X-S<15 and X<39.5: continue
        stats['cand']+=1
        if gid not in G.index: stats['unfinal']+=1; continue
        r=G.loc[gid]; mar=(r.home_score-r.away_score) if side=='home' else (r.away_score-r.home_score)
        y=float(mar<=math.floor(X))
        pl=None
        if f is not None and f['teams'] and team_of(c['yes_sub']) in f['teams']:
            pl=1-p_team_gt(f,team_of(c['yes_sub']),X)
        if pl is None: stats['no_ladder']+=1
        rows.append(dict(src=src,gid=gid,pool=FILES[i],t=c['t'],X=X,S=S,c=X-S,ask=c['ask'],bid=c['bid'],p_pre=c.get('p_cal_preanchor',c['p_cal']),p_anch=c['p_cal'],raw=c['model_p'],p_ladder=pl,mid=(c['ask']+c['bid'])/2,y=y,S_fit=None if f is None else abs(f['SA']),sd_fit=None if f is None else f['sd'],npts=None if f is None else f['n'],margin=float(mar)))
F=pd.DataFrame(rows); OUT['F_stats']=dict(stats); 
F.to_csv(MY+'/F_legs.csv',index=False)
mq=F[F.t.str.endswith('MARQ50')]; OUT['marq50_row']=mq.to_dict('records')
def summ(D,label):
    D=D.dropna(subset=['p_ladder']).copy()
    o=dict(label=label,n_legs=len(D),n_games=int(D.gid.nunique()))
    if len(D)==0: return o
    D['G_anch']=D.p_anch-D.p_ladder; D['G_pre']=D.p_pre-D.p_ladder; D['G_mid']=D.p_anch-D.mid; D['G_ask']=D.p_anch-D.ask
    D['short_anch']=D.p_anch-D.y; D['short_ladder']=D.p_ladder-D.y; D['short_mid']=D.mid-D.y; D['short_ask']=D.ask-D.y; D['short_pre']=D.p_pre-D.y
    D['dBrier']=(D.p_anch-D.y)**2-(D.p_ladder-D.y)**2
    D['dBrier_mid']=(D.p_anch-D.y)**2-(D.mid-D.y)**2
    gm=D.groupby('gid').mean(numeric_only=True)
    o['hit']=round(float(D.y.mean()),4); o['n_miss']=int((D.y==0).sum()); o['games_with_miss']=int(D[D.y==0].gid.nunique())
    for k in ['p_pre','p_anch','p_ladder','mid','ask']: o['mean_'+k]=round(float(D[k].mean()),4)
    for k in ['G_anch','G_pre','G_mid','G_ask','short_anch','short_pre','short_ladder','short_mid','short_ask','dBrier','dBrier_mid']: o[k]=bm(gm[k].values)
    o['share_games_G_anch_pos']=round(float((gm.G_anch>0).mean()),3)
    # sd part decomposition
    D['sdpart']=ndtr((D.X-D.S_fit)/11.1734)-ndtr((D.X-D.S_fit)/D.sd_fit)
    D['sdpart']=-D.sdpart   # p_NO under sd 11.1734 minus p_NO under ladder sd, at ladder centre: Phi((X-S)/11.17)-Phi((X-S)/sd_fit) (sign: NO prob)
    D['sdpart']=ndtr((D.X-D.S_fit)/11.1734)-ndtr((D.X-D.S_fit)/D.sd_fit)
    D['rest']=D.G_anch-D.sdpart
    gm2=D.groupby('gid').mean(numeric_only=True); o['G_anch_sd_part']=bm(gm2.sdpart.values); o['G_anch_rest']=bm(gm2.rest.values)
    o['median_sd_fit']=round(float(D.sd_fit.median()),2); o['median_S_minus_Sfit']=round(float((D.S-D.S_fit).median()),2)
    return o
F=F.copy(); Fb=F[F.src=='book']; F1=Fb[(Fb.c>=15)]; F2=Fb[Fb.X>=39.5]; F1s=F[(F.c>=15)]
cohorts={'EXPL_F1s_book+fit':F1s,'EXPL_F3_F1_p_anch>=.85':F1[F1.p_anch>=.85],'EXPL_F3s_F1s_p_anch>=.85':F1s[F1s.p_anch>=.85],'EXPL_F4_F1_p_pre>=.95':F1[F1.p_pre>=.95],'EXPL_F4s_F1s_p_pre>=.95':F1s[F1s.p_pre>=.95],'EXPL_F1_p_pre<.95':F1[F1.p_pre<.95],'F1':F1,'F1b_ask.825-.97':F1[(F1.ask>=.825)&(F1.ask<=.97)],'F2_X>=39.5':F2,'F1_noMARQ50':F1[~F1.t.str.endswith('MARQ50')],'F1_c>=17':F1[F1.c>=17]}
OUT['F']={k:summ(v,k) for k,v in cohorts.items()}
# unfinished/raw counts
OUT['F_dates']=sorted(F.pool.value_counts().to_dict().items())
# verify R&G ladder fits for MARQ event
ev='KXNCAAMBSPREAD-26DEC09UNHMARQ'
fits=[]
c9=pools['dec09_hp'][0]; cs=[c for c in c9 if c.get('ev')==ev and c.get('bet_side')=='yes']
pts=[(team_of(c['yes_sub']),float(c['X']),(c['yes_bid']+c['yes_ask'])/2) for c in cs if 0<c['yes_bid']<c['yes_ask']<1]
f=fit(pts); 
if f: fits.append(dict(src='pool dec09 14:13 PT',S=round(abs(f['SA']),2),sd=round(f['sd'],2),n=f['n'],P_NO_49_5=round(1-p_team_gt(f,'Marquette',49.5),4)))
# also leave-own-rung-out
pts2=[p for p in pts if p[1]!=49.5]; f2=fit(pts2)
if f2: fits.append(dict(src='pool dec09 14:13, own rung 49.5 excluded',S=round(abs(f2['SA']),2),sd=round(f2['sd'],2),n=f2['n'],P_NO_49_5=round(1-p_team_gt(f2,'Marquette',49.5),4)))
# tracker snapshots
byslot=collections.defaultdict(dict)
for l in open(ROOT+'/research/forward_tracker/log.jsonl'):
    if 'UNHMARQ' not in l: continue
    j=json.loads(l)
    if j['market']!='spread' or j['bid'] is None or j['ask'] is None: continue
    byslot[j['logged_at']][(j['ticker'],j['side'])]=j
# tracker rows are only logged on change; build cumulative last-known state per time
state={}; 
allrows=sorted([(t,k,v) for t,d in byslot.items() for k,v in d.items()])
times=sorted(byslot)
for t in times:
    for k,v in byslot[t].items(): state[k]=v
    if not ('2026-12-08T21' <= t <= '2026-12-09T17'): continue
    pts=[]
    for (tk,sd),j in state.items():
        a,b=j['ask'],j['bid']
        if not(0<b<a<1): continue
        mid=(a+b)/2; yes=mid if sd=='yes' else 1-mid
        # tracker only has the team in j['team'] for yes rows; threshold = j['threshold']
        pts.append((j['team'],float(j['threshold']),yes))
    ft=fit(pts)
    if ft: fits.append(dict(src='tracker state @'+t[5:16],S=round(abs(ft['SA']),2),sd=round(ft['sd'],2),n=ft['n'],P_NO_49_5=round(1-p_team_gt(ft,ft['teams'][0] if 'Marq' in ft['teams'][0] else ft['teams'][-1],49.5),4),teams=ft['teams']))
OUT['marq_fits']=fits
json.dump(OUT,open(MY+'/results_F.json','w'),indent=1,default=str)
print(json.dumps({k:OUT[k] for k in ['F_stats','anchor_stats','F_dates']},default=str)); print(json.dumps(OUT['marq50_row'],default=str)[:900])
for f in fits: print(f)
