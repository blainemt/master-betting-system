#!/usr/bin/env python3
"""Round 014: NBA player_points NO legs, cushion (threshold - season-to-date ppg) vs Kalshi ask. See PREREG.md.
Usage: run_r014.py --from 2026-12-03 --to 2026-12-13 [--tag exposed]"""
import argparse, json, time, urllib.request, unicodedata, re, collections
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np, pandas as pd
PT=ZoneInfo('America/Los_Angeles'); H=Path(__file__).resolve().parent
LOG='/workspace/master-betting/research/forward_tracker/log.jsonl'; KAL='https://api.elections.kalshi.com/trade-api/v2'
ap=argparse.ArgumentParser(); ap.add_argument('--from',dest='f',required=True); ap.add_argument('--to',required=True); ap.add_argument('--tag',default='exposed'); a=ap.parse_args()
lo=datetime.fromisoformat(a.f).replace(tzinfo=PT); hi=datetime.fromisoformat(a.to).replace(tzinfo=PT)+timedelta(days=1)
def norm(s):
    s=unicodedata.normalize('NFKD',s).encode('ascii','ignore').decode().lower()
    s=re.sub(r'[^a-z ]','',s); s=re.sub(r'\b(jr|sr|ii|iii|iv)\b','',s); return ' '.join(s.split())
# box scores
hist=collections.defaultdict(list)  # norm name -> [(utc datetime, pts)]
for ln in open(H/'box.jsonl'):
    g=json.loads(ln); gd=datetime.fromisoformat(g['date'].replace('Z','+00:00'))
    for p in g['players']:
        try: mn=float(p['min']); pts=float(p['pts'])
        except (TypeError,ValueError): continue
        if p['dnp'] or mn<=0: continue
        hist[norm(p['name'])].append((gd,pts,g['gid']))
legs={}
with open(LOG) as fh:
    for ln in fh:
        if 'player_points' not in ln or '"nba"' not in ln: continue
        r=json.loads(ln)
        if r.get('sport')!='nba' or r.get('market')!='player_points': continue
        tip=datetime.fromisoformat(r['tip']).astimezone(PT); la=datetime.fromisoformat(r['logged_at']).astimezone(PT)
        if not(lo<=tip<hi) or la>=tip: continue
        if r['leg'] not in legs or r['logged_at']>=legs[r['leg']]['logged_at']: legs[r['leg']]=r
def J(u):
    for i in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(u,headers={'Accept':'application/json','User-Agent':'Mozilla/5.0'}),timeout=30))
        except Exception:
            if i==2: raise
            time.sleep(2)
res={}
for e in sorted({r['event'] for r in legs.values()}):
    try:
        for m in J(f'{KAL}/markets?event_ticker={e}&limit=1000').get('markets',[]): res[m['ticker']]=(m.get('status'),m.get('result'))
    except Exception as ex: print('warn',e,ex)
    time.sleep(0.12)
rows=[]; cnt=collections.Counter()
for r in legs.values():
    st,rs=res.get(r['ticker'],(None,None))
    if st!='finalized' or rs not in ('yes','no'): cnt['unfinalized']+=1; continue
    tip=datetime.fromisoformat(r['tip']); lead=(tip-datetime.fromisoformat(r['logged_at'])).total_seconds()/3600
    h=[x for x in hist.get(norm(r['player']),[]) if x[0] < tip - timedelta(hours=3)]
    same=[x for x in hist.get(norm(r['player']),[]) if str(x[2])==str(r['game_id'])]
    if norm(r['player']) not in hist: cnt['unmatched']+=1
    n=len(h); mean=np.mean([x[1] for x in h]) if n else np.nan; sd=max(np.std([x[1] for x in h],ddof=1),3.0) if n>1 else np.nan
    T=float(r['threshold']); bid=r.get('bid')
    rows.append(dict(date=tip.astimezone(PT).strftime('%Y-%m-%d'),game=str(r['game_id']),player=r['player'],T=T,side=r['side'],ask=r['ask'],bid=bid,
        mid=(r['ask']+bid)/2 if bid is not None else np.nan,lead_h=lead,y=int(rs==r['side']),n_prior=n,ppg=mean,sd=sd,
        c=T-mean if n else np.nan,z=(T-0.5-mean)/sd if n>1 else np.nan,box_pts=same[0][1] if same else np.nan,model_p=r.get('cal_p') if r.get('cal_p') is not None else r.get('model_p')))
df=pd.DataFrame(rows)
out=H/f'rows_{a.f}_{a.to}.csv'; df.to_csv(out,index=False)
# sanity: Kalshi result vs box score (YES means pts >= T)
chk=df.dropna(subset=['box_pts']); agree=((chk.box_pts>=chk['T']).astype(int)==np.where(chk.side=='yes',chk.y,1-chk.y)).mean() if len(chk) else np.nan
print(f'legs {len(legs)}; finalized {len(df)}; counts {dict(cnt)}; box-vs-Kalshi agreement {agree:.4f} on {len(chk)}')
coh=df[(df.side=='no')&(df.ask>=.80)&(df.ask<=.97)&(df.lead_h<=4)]
print('NO .80-.97 lead<=4h:',len(coh),'| with >=5 prior games:',(coh.n_prior>=5).sum(),'| lead q10/med/q90',coh.lead_h.quantile([.1,.5,.9]).round(2).tolist())
coh=coh[coh.n_prior>=5].copy(); coh['r']=coh.y-coh.ask; coh['rm']=coh.y-coh.mid
coh['split']=np.where(coh.date<='2026-12-08','DISC','CONF')
rng=np.random.default_rng(14); B=4000
def boot(d,stat):
    gs=d.game.unique(); idx={g:np.where(d.game.values==g)[0] for g in gs}; v=[]
    for _ in range(B):
        s=rng.choice(gs,len(gs)); ii=np.concatenate([idx[g] for g in s]); v.append(stat(d.iloc[ii]))
    v=np.array(v); v=v[~np.isnan(v)]
    if len(v)==0: return (stat(d),np.nan,np.nan)
    return stat(d),np.percentile(v,2.5),np.percentile(v,97.5)
def slope(d):
    x=d.c.values; y=d.r.values
    return np.nan if x.std()==0 else np.polyfit(x,y,1)[0]
def mean_r(d): return d.r.mean()
def mean_rm(d): return d.rm.mean()
LOWCUT=0
bands=[(.80,.86),(.86,.92),(.92,.971)]
def strat_hl(d):
    global LOWCUT
    tot=0;w=0
    for b0,b1 in bands:
        s=d[(d.ask>=b0)&(d.ask<b1)]; hh=s[s.c>=5]; ll=s[s.c<LOWCUT]
        if len(hh) and len(ll): k=min(len(hh),len(ll)); tot+=k*(hh.r.mean()-ll.r.mean()); w+=k
    return tot/w if w else np.nan
R={}; L=[]
def fmt(t): return f'{t[0]*100:+.2f} [{t[1]*100:+.2f}, {t[2]*100:+.2f}]'
for name,d in [('POOLED',coh)]+[(s,coh[coh.split==s]) for s in ('DISC','CONF')]:
    if len(d)<20: L.append(f'{name}: n={len(d)} too few'); continue
    hgh=d[d.c>=5]; low=d[d.c<0]
    res_=dict(n=len(d),games=d.game.nunique(),dates=d.date.nunique(),hit=d.y.mean(),ask=d.ask.mean(),
        all_r=boot(d,mean_r),slope=boot(d,slope),n_high=len(hgh),high_r=boot(hgh,mean_r) if len(hgh)>=10 else None,high_rm=boot(hgh,mean_rm) if len(hgh)>=10 else None,
        n_low=len(low),low_r=boot(low,mean_r) if len(low)>=10 else None,strat_hl=boot(d,strat_hl))
    R[name]=res_
    L.append(f"{name}: {res_['n']} legs/{res_['games']} games/{res_['dates']} dates; hit {res_['hit']:.3f} vs ask {res_['ask']:.3f}; all y-ask {fmt(res_['all_r'])}pp; slope per pt {fmt(res_['slope'])}pp")
    if res_['high_r']: L.append(f"   HIGH c>=5 n={len(hgh)} hit {hgh.y.mean():.3f} ask {hgh.ask.mean():.3f}: y-ask {fmt(res_['high_r'])}pp, y-mid {fmt(res_['high_rm'])}pp")
    if res_['low_r']: L.append(f"   LOW c<0 n={len(low)} hit {low.y.mean():.3f} ask {low.ask.mean():.3f}: y-ask {fmt(res_['low_r'])}pp")
    L.append(f"   band-stratified HIGH-LOW(c<0) {fmt(res_['strat_hl'])}pp")
    LOWCUT=5; t5=boot(d,strat_hl); LOWCUT=0
    L.append(f"   [deviation, descriptive] band-stratified HIGH(c>=5)-REST(c<5) {fmt(t5)}pp")
# cushion terciles + ask-band table (pooled)
coh['cq']=pd.cut(coh.c,[-99,0,5,10,99],labels=['c<0','0-5','5-10','>=10'])
L.append('\n| ask band | cushion | n | hit | ask | y-ask pp | y-mid pp |'); L.append('|---|---|---|---|---|---|---|')
for b0,b1 in bands:
    for q in ['c<0','0-5','5-10','>=10']:
        s=coh[(coh.ask>=b0)&(coh.ask<b1)&(coh.cq==q)]
        if len(s): L.append(f'| {b0:.2f}-{b1:.2f} | {q} | {len(s)} | {s.y.mean():.3f} | {s.ask.mean():.3f} | {s.r.mean()*100:+.1f} | {s.rm.mean()*100:+.1f} |')
# H3 safer rung
allno=df[(df.side=='no')&(df.lead_h<=4)].set_index(['game','player','T'])
pairs=[]
for (g,p,T),x in allno.iterrows():
    if not(.80<=x.ask<=.97): continue
    k=(g,p,T+5)
    if k in allno.index:
        u=allno.loc[k]
        if isinstance(u,pd.DataFrame): u=u.iloc[0]
        if u.ask<=.99: pairs.append(dict(game=g,date=x.date,d=(u.y-u.ask)-(x.y-x.ask),lo_r=x.y-x.ask,hi_r=u.y-u.ask,lo_ask=x.ask,hi_ask=u.ask))
pp=pd.DataFrame(pairs)
if len(pp):
    pp['r']=pp.d
    t=boot(pp,lambda d:d.r.mean())
    L.append(f'\nH3 safer rung (NO at T+5 vs NO at T, same player-game): {len(pp)} pairs/{pp.game.nunique()} games; lower-rung y-ask {pp.lo_r.mean()*100:+.2f}pp (ask {pp.lo_ask.mean():.3f}), upper-rung y-ask {pp.hi_r.mean()*100:+.2f}pp (ask {pp.hi_ask.mean():.3f}); paired diff {fmt(t)}pp')
    R['H3']=dict(n=len(pp),diff=t)
# model p within cohort
mp=coh.dropna(subset=['model_p'])
if len(mp): L.append(f'\nmodel p on cohort: n={len(mp)} Brier model {((mp.model_p-mp.y)**2).mean():.4f} vs ask {((mp.ask-mp.y)**2).mean():.4f}; corr(model_p-ask, c) {np.corrcoef(mp.model_p-mp.ask,mp.c)[0,1]:+.3f}')
txt='\n'.join(L); print(txt)
(H/f'results_{a.f}_{a.to}.txt').write_text(txt+'\n')
json.dump({k:{kk:(list(vv) if isinstance(vv,tuple) else vv) for kk,vv in v.items()} for k,v in R.items()},open(H/f'results_{a.f}_{a.to}.json','w'),default=float,indent=1)
