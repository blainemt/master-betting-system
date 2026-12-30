import json, gzip, collections, datetime
from zoneinfo import ZoneInfo
import pandas as pd, numpy as np
BASE='/workspace/master-betting'
STATES=BASE+'/research/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
PRICE_FILES=[
 BASE+'/research/live_game/forward/dec16_2026-12-16/dec16_rows_ml.jsonl.gz',
 BASE+'/research/live_game/forward/dec17_22_2026-12-22/dec17_22_rows_ml.jsonl.gz',
 BASE+'/research/live_game/forward/dec23_2026-12-23/dec23_rows_ml.jsonl.gz',
 BASE+'/research/live_game/forward/dec25_2026-12-25/dec25_rows_ml.jsonl.gz',
 BASE+'/research/live_game/forward/dec26_2026-12-26/dec26_rows_ml.jsonl.gz',
 BASE+'/research/live_game/forward/dec27_2026-12-27/dec27_rows_ml.jsonl.gz',
]
def et_date(utcstr):
    dt=datetime.datetime.fromisoformat(utcstr.replace('Z','+00:00'))
    return dt.astimezone(ZoneInfo('America/New_York')).date().isoformat()
ev=collections.defaultdict(list)
with open(STATES) as f:
    for l in f:
        d=json.loads(l)
        if d.get('league')=='nba': ev[d['event_id']].append(d)
rows=[]
for e,rs in ev.items():
    fin=[r for r in rs if r.get('is_final')]
    if not fin: continue
    fm=fin[-1]['margin_home']; slate=et_date(rs[0]['start_utc'])
    for r in rs:
        if r.get('is_final') or r.get('status')!='in': continue
        m=r.get('margin_home')
        if m is None or m==0: continue
        leader='home' if m>0 else 'away'
        lwon=1 if ((m>0 and fm>0) or (m<0 and fm<0)) else 0
        rows.append(dict(event_id=e,slate_date=slate,fetched_at=r['fetched_at'],period=int(r['period']),sec=float(r['sec_remaining']),
                         margin=abs(float(m)),leader=leader,leader_won=lwon,final_margin=fm,home=r['home_abbr'],away=r['away_abbr'],game_start=r['start_utc']))
st=pd.DataFrame(rows); st['state_ts']=pd.to_datetime(st['fetched_at'],utc=True)
pl=[]
for p in PRICE_FILES:
    with gzip.open(p,'rt') as f:
        for l in f:
            d=json.loads(l)
            if d.get('market')=='ML': pl.append(d)
pr=pd.DataFrame(pl); pr['ts']=pd.to_datetime(pr['ts'],utc=True)
# pivot ask yes/no by event, ts, selection
piv=pr.pivot_table(index=['event_id','ts','selection'],columns='side',values=['ask','y','model','candle_age_s','age_s'],aggfunc='first').reset_index()
piv.columns=['_'.join([c for c in col if c]) if isinstance(col,tuple) else col for col in piv.columns]
piv['spread']=piv['ask_YES']+piv['ask_NO']-1
piv['mid']=(piv['ask_YES']+(1-piv['ask_NO']))/2
print('piv rows',len(piv),'spread stats',piv.spread.describe().to_dict())
print('frac spread<=0.02', (piv.spread<=0.02).mean(), '<=0.05',(piv.spread<=0.05).mean(), '<=0.10',(piv.spread<=0.10).mean())
print('negative spread',(piv.spread< -1e-9).sum())
# quote-centered join: for each quote selection (leader? no, selection may or may not be leading). Need join state by event/time and check if selection==leader.
# Merge each quote row (both selections) to latest state at/before quote, then keep rows where selection==leader
qs=piv.sort_values('ts')
pieces=[]
for sel in ['home','away']:
    q=qs[qs.selection==sel].sort_values('ts')
    s=st.sort_values('state_ts')
    m=pd.merge_asof(q,s,left_on='ts',right_on='state_ts',by='event_id',direction='backward',tolerance=pd.Timedelta('120s'),suffixes=('','_st'))
    m['sel_leader']=m.leader==sel
    pieces.append(m)
j=pd.concat(pieces,ignore_index=True)
m=j[j.sel_leader & j.fetched_at.notna()].copy()
m['age_state_s']=(m.ts-m.state_ts).dt.total_seconds()
print('leader quotes matched',len(m),'events',m.event_id.nunique(),'dates',m.slate_date.nunique())
print(m.groupby('slate_date').agg(n=('ask_YES','size'),games=('event_id','nunique')).to_string())
# y_YES vs state leader_won
print('yYES mismatch', (m.y_YES!=m.leader_won).sum(), 'ask_YES null', m.ask_YES.isna().sum())
# filter tight spreads <=0.05 perhaps
for sp in [0.02,0.03,0.05,0.10,1.0]:
    f=m[m.spread<=sp]
    print(f'spread<={sp}: n={len(f)} games={f.event_id.nunique()} dates={f.slate_date.nunique()} hit={f.leader_won.mean():.4f} ask={f.ask_YES.mean():.4f} edge={f.leader_won.mean()-f.ask_YES.mean():.4f}')
# inspect ask_YES 0.80-0.95 with Q4 margin>=8
s=m[(m.period==4)&(m.sec<=720)&(m.margin>=8)&(m.ask_YES.between(.80,.95))]
print('\nBAND Q4 m>=8 ask80-95 n',len(s),'games',s.event_id.nunique(),'dates',s.slate_date.nunique(),'hit',s.leader_won.mean())
print(s[['event_id','home','away','ts','period','sec','margin','leader','leader_won','ask_YES','ask_NO','spread','candle_age_s_YES','age_state_s']].sort_values(['event_id','ts']).head(30).to_string())
print('\nper game counts band:')
print(s.groupby(['event_id','home','away']).agg(n=('ask_YES','size'),first=('ts','min'),last=('ts','max'),hit=('leader_won','first'),minask=('ask_YES','min'),maxask=('ask_YES','max'),maxspread=('spread','max'),maxmargin=('margin','max')).to_string())
# all rows ask80-95 by period
for per in [2,3,4,5]:
    z=m[(m.period==per)&(m.ask_YES.between(.80,.95))]
    print(f'period {per} ask80-95: n={len(z)} games={z.event_id.nunique()} dates={z.slate_date.nunique()} hit={z.leader_won.mean() if len(z) else float("nan"):.4f} meanspread={z.spread.mean() if len(z) else float("nan"):.4f} margin>=8 n={len(z[z.margin>=8])} hit={z[z.margin>=8].leader_won.mean() if (z.margin>=8).any() else float("nan"):.4f} games={z[z.margin>=8].event_id.nunique()}')
