"""PART C (PREREG section 7): NBA legs whose model p was issued BEFORE the ask/bid snapshot. Source: data/real_kalshi_combos.jsonl legs (model_p from the pool issuance at `pool_built`, ask/bid at `ts_pt` placement). Descriptive."""
import sys, os, json, numpy as np, pandas as pd, re
D=os.path.dirname(os.path.abspath(__file__)); R='/workspace/master-betting'
sys.path.insert(0,f'{R}/research/model_continuous/nba_dud_mixture_2026-12-04'); sys.path.insert(0,R)
from boxlib import box; from models.grade_evidence import matched_rows, explicit_dnp
rng=np.random.default_rng(20261203); B=2000; LOG=[]
def pr(*a):
    s=' '.join(str(x) for x in a); print(s); LOG.append(s)
rows=[json.loads(l) for l in open(f'{R}/data/real_kalshi_combos.jsonl')]
S={'KXNBAPTS':'PTS','KXNBAREB':'REB','KXNBAAST':'AST','KXNBA3PT':'3PT'}; legs={}
for r in rows:
    lg=r.get('legs')
    if not lg or not r.get('pool_built') or not r.get('ts_pt'): continue
    for l in lg:
        if not isinstance(l,dict) or l.get('sport')!='nba': continue
        ser=l['ticker'].split('-')[0]
        if ser not in S: continue
        k=l['ticker']+'|'+str(l.get('side'))
        if k in legs and legs[k]['pool_built']<=r['pool_built']: continue   # keep the EARLIEST issuance for each leg
        legs[k]=dict(ticker=k,series=ser,stat=S[ser],thr=float(l['ticker'].split('-')[-1]),player=l['leg'],game=str(l.get('game')),tip=l.get('tip'),model_p=l.get('model_p'),cal_p=l.get('cal_p'),side=l.get('side'),ask=l.get('side_ask',l.get('ask_at_place')),bid=l.get('side_bid',l.get('bid_at_place')),pool_built=r['pool_built'],ts_pt=r['ts_pt'],slate=r.get('slate_date'))
L=pd.DataFrame(legs.values()); pr('distinct NBA legs',len(L),'; earliest-issuance kept')
L['lead_issue_min']=(pd.to_datetime(L.ts_pt,utc=True,format='ISO8601')-pd.to_datetime(L.pool_built,utc=True,format='ISO8601')).dt.total_seconds()/60
L['tipd']=pd.to_datetime(L.tip,utc=True,format='ISO8601'); L=L[L.tipd<pd.Timestamp('2026-12-04 08:00',tz='UTC')].copy()   # before Dec 4 PT: graded dates only
pr('graded-date legs',len(L),'issue->quote gap min (5/50/95%):',np.percentile(L.lead_issue_min,[5,50,95]).round(1).tolist(),'dates',L.tipd.dt.tz_convert('America/Los_Angeles').dt.strftime('%m-%d').value_counts().sort_index().to_dict())
import glob
GM={}
for f in glob.glob(f'{R}/data/raw/grading/espn_nba_*.json')+glob.glob(f'{R}/research/model_continuous/lead_time_calib_2026-12-04/box_cache/espn_nba_*.json'):
    try:
        b=json.load(open(f)); c=b['header']['competitions'][0]; d=pd.to_datetime(c['date'],utc=True).tz_convert('America/New_York').strftime('%y%b%d').upper()
        t={x['homeAway']:x['team']['abbreviation'] for x in c['competitors']}; GM[(d,t['away']+t['home'])]=os.path.basename(f).split('_')[-1][:-5]
    except Exception: pass
L['eid']=[GM.get((t.split('-')[1][:7],t.split('-')[1][7:])) for t in L.ticker]; pr('mapped to event id',L.eid.notna().sum(),'of',len(L)); L=L[L.eid.notna()].copy(); L['game']=L.eid
def res(r):
    b=box(r.game)
    if b is None: return 'nobox',np.nan
    rows_=matched_rows(b,'nba',r.player)
    if not rows_: return 'nomatch',np.nan
    if explicit_dnp(b,'nba',r.player): return 'dnp',np.nan
    for cat,row in rows_:
        lab=cat.get('labels') or []; st=row.get('stats') or []
        if len(st)<len(lab) or not st: continue
        v=dict(zip(lab,st))
        try:
            m=str(v.get('MIN','')); mins=float(m.split(':')[0]) if m not in('','--') else 0
            if not mins>0: return 'min0',np.nan
            x=float(str(v[r.stat if r.stat!='3PT' else '3PT']).split('-')[0]); return 'ok',x
        except Exception: continue
    return 'nomatch',np.nan
o=[res(r) for r in L.itertuples()]; L['st']=[a for a,_ in o]; L['val']=[b for _,b in o]; pr('status',L.st.value_counts().to_dict())
L['spread']=L.ask-L.bid; L['hit']=np.where(L.side=='no',(L.val<L.thr),(L.val>=L.thr)).astype(float); pr('sides',L.side.value_counts().to_dict())
def boot(x,name):
    x=x[x.st=='ok']; 
    if len(x)<5: pr(f'  {name:28s} n={len(x)} (too few)'); return
    g=x.assign(e=x.hit-x.model_p).groupby('game').agg(e=('e','sum'),n=('e','size')); n=len(g); idx=rng.integers(n,size=(B,n)); S_=g.values[idx].sum(1); v=S_[:,0]/S_[:,1]
    pr(f'  {name:28s} n={len(x):4d} games={n:3d} p={x.model_p.mean():.4f} hit={x.hit.mean():.4f} gap(hit-p)={g.e.sum()/g.n.sum()*100:+.2f}pp [{np.percentile(v,2.5)*100:+.2f},{np.percentile(v,97.5)*100:+.2f}]')
for lo in (.8,):
    H=L[L.model_p>=lo]; pr(f'\nlegs with issuance model_p >= {lo}: spread distribution (ask-bid):',H.spread.describe().round(3).to_dict())
    boot(H,'all'); boot(H[H.spread<=.02],'spread<=.02 (tight)'); boot(H[(H.spread>.02)&(H.spread<=.05)],'.02<spread<=.05'); boot(H[H.spread>.05],'spread>.05 (wide)')
    for st in S.values(): boot(H[H.stat==st],f'stat {st}')
    boot(H[H.model_p<.9],'p in [.80,.90)'); boot(H[H.model_p>=.9],'p>=.90')
open(f'{D}/results_partc.txt','w').write('\n'.join(LOG)); L.to_csv(f'{D}/partc_legs.csv',index=False)
