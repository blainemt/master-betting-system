"""Build graded NCAAB leg panels (read-only inputs). Tracked: last shadow quote >=30min before tip, both sides of total/spread rungs + ML.
Used: placed-ticket legs from data/real_kalshi_combos.jsonl accept_fill events. Finals: ESPN public scoreboard (espn_finals.json)."""
import json,re,sys,collections,numpy as np,pandas as pd
from datetime import datetime,timedelta,timezone
from zoneinfo import ZoneInfo
from scipy.stats import norm
R0='/workspace/master-betting/'; sys.path.insert(0,R0); sys.path.insert(0,R0+'research/cbb')
from research.cbb.regular_cohort import regular_table,bucket_obs
rel=regular_table(pd.read_csv(R0+'research/cbb/reliability.csv'))
PT=ZoneInfo('America/Los_Angeles')
SH=R0+'research/cbb_track_2026-11-30/shadow/'
fin=json.load(open('espn_finals.json'))
F={}   # (run,game)->forecast ; latest per game list
fl=collections.defaultdict(list)
for l in open(SH+'forecasts.jsonl'):
    r=json.loads(l); 
    if r.get('dry_run'): continue
    F[(r['run_id'],r['game_id'])]=r; fl[r['game_id']].append(r)
def gt(mean,sd,line,no_ties=False):
    b=np.floor(line)+.5; p=norm.sf((b-mean)/sd)
    if no_ties:
        z=norm.cdf((.5-mean)/sd)-norm.cdf((-.5-mean)/sd); p=(p-z*(b<0))/(1-z)
    return float(np.clip(p,1e-6,1-1e-6))
def nn(s): return re.sub('[^a-z0-9]','',str(s).lower())
Q=collections.defaultdict(list)
for l in open(SH+'quotes.jsonl'):
    r=json.loads(l)
    if r.get('dry_run') or r['family'] not in('total','spread','winner'): continue
    d=datetime.fromisoformat(r['start_utc']).astimezone(PT).strftime('%Y-%m-%d')
    if not('2026-12-02'<=d<='2026-12-08'): continue
    Q[r['ticker']].append(r)
rows=[]; skipped=collections.Counter()
last_by_game=collections.defaultdict(list)
for t,L in Q.items():
    L.sort(key=lambda r:r['observed_at'])
    st=datetime.fromisoformat(L[0]['start_utc']); 
    ok=[r for r in L if datetime.fromisoformat(r['observed_at'])<=st-timedelta(minutes=30) and r.get('yes_bid') is not None and r.get('yes_ask') is not None and 0<r['yes_ask']<1 and r['yes_bid']>=0]
    if not ok: skipped['noquote']+=1; continue
    r=ok[-1]; last_by_game[r['game_id']].append(r)
    f=F.get((r['run_id'],r['game_id']))
    if f is None: skipped['nofc']+=1; continue
    g=fin.get(str(r['game_id']))
    if not g or not g['completed'] or g['hs'] is None: skipped['nofinal']+=1; continue
    tot=g['hs']+g['as_']; mar=g['hs']-g['as_']
    fam=r['family']; X=r['floor_strike']
    if fam=='total':
        if not re.match(r'^Over',r['yes_sub_title']): continue
        y=int(tot>X); kind='synthetic_alt_total'; mean,sd=f['mean_total'],f['sd_total']; p=gt(mean,sd,X); dirn=0
    elif fam=='spread':
        team=re.sub(r'\s+wins by.*$','',r['yes_sub_title'],flags=re.I); tn=nn(team)
        h,a=nn(f['home']),nn(f['away'])
        dirn=1 if (tn==h or tn in h or h in tn) else -1 if (tn==a or tn in a or a in tn) else None
        _c=r.get('model_p')
        if _c is None: skipped['spread_no_model_p']+=1; continue
        _d=[(abs(gt(d_*f['mean_margin'],f['sd_margin'],X,True)-_c),d_) for d_ in(1,-1)]; _dd=min(_d)[1]
        if dirn is None: dirn=_dd; skipped['spread_dir_by_p']+=1
        elif dirn!=_dd: skipped['spread_dir_conflict']+=1; dirn=_dd
        y=int(dirn*mar>X); kind='synthetic_alt_spread'; mean,sd=dirn*f['mean_margin'],f['sd_margin']; p=gt(mean,sd,X,True)
    else:
        team=r['yes_sub_title']; tn=nn(team); h,a=nn(f['home']),nn(f['away'])
        dirn=1 if (tn==h or tn in h or h in tn) else -1 if (tn==a or tn in a or a in tn) else None
        _c=r.get('model_p')
        if _c is None: skipped['ml_no_model_p']+=1; continue
        _d=[(abs(gt(d_*f['mean_margin'],f['sd_margin'],-0.5,True)-_c),d_) for d_ in(1,-1)]; _dd=min(_d)[1]
        if dirn is None: dirn=_dd; skipped['ml_dir_by_p']+=1
        elif dirn!=_dd: skipped['ml_dir_conflict']+=1; dirn=_dd
        y=int(dirn*mar>0); kind='moneyline'; mean,sd=dirn*f['mean_margin'],f['sd_margin']; p=gt(mean,sd,-0.5,True) if False else None; X=0.0
    chk=r.get('model_p')
    base=dict(ticker=t,game=r['game_id'],date=st.astimezone(PT).strftime('%Y-%m-%d'),fam=fam,kind=kind,strike=X,dirn=dirn,mean=mean,sd=sd,
              home=f['home'],away=f['away'],tot=tot,mar=mar,run=r['run_id'],obs=r['observed_at'],start=r['start_utc'],model_p_q=chk,mid=r.get('mid'),
              mean_total=f['mean_total'],mean_margin=f['mean_margin'],sd_total=f['sd_total'],sd_margin=f['sd_margin'],used=0)
    pm=chk if chk is not None else p
    obs,n=bucket_obs(kind,pm,rel)
    rows.append(dict(base,side='yes',p_model=pm,p_cal=obs,ask=r['yes_ask'],bid=r['yes_bid'],y=y,spr=r['yes_ask']-r['yes_bid']))
    if fam!='winner':
        obs2,n2=bucket_obs(kind,1-pm,rel)
        rows.append(dict(base,side='no',p_model=1-pm,p_cal=obs2,ask=r['no_ask'],bid=r['no_bid'],y=1-y,spr=r['no_ask']-r['no_bid']))
T=pd.DataFrame(rows); print('skipped',dict(skipped),'tracked rows',len(T),T.groupby('date').game.nunique().to_dict())
# consistency check of model_p vs normal recompute
chkd=[]
for r in T[(T.side=='yes')&(T.fam!='winner')].itertuples():
    pr=gt(r.mean,r.sd,r.strike,r.fam=='spread'); chkd.append(abs(pr-r.model_p_q))
print('model_p recompute max abs diff',np.nanmax(chkd),'median',np.nanmedian(chkd))
# Kalshi-implied main lines per game from the selected quotes
ml={}
for gid,L in last_by_game.items():
    tt=sorted([(r['floor_strike'],(r['yes_bid']+r['yes_ask'])/2) for r in L if r['family']=='total' and r['yes_sub_title'].startswith('Over') and r['yes_ask']<1 and r['yes_bid']>0],key=lambda x:x[0])
    mt=None
    if len(tt)>=2:
        xs=[a for a,b in tt]; ps=[b for a,b in tt]
        if min(ps)<=.5<=max(ps):
            for i in range(len(tt)-1):
                if ps[i]>=.5>=ps[i+1]:
                    mt=xs[i]+(ps[i]-.5)/max(ps[i]-ps[i+1],1e-9)*(xs[i+1]-xs[i]); break
    ml[gid]=mt
T['mkt_total']=T.game.map(ml)
T.to_csv('panel_tracked.csv',index=False)
print(T.mkt_total.notna().groupby(T.date).mean())
