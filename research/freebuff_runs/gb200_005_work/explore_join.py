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
rows=[]; final_map={}
for e,rs in ev.items():
    fin=[r for r in rs if r.get('is_final')]
    if not fin: continue
    fm=fin[-1]['margin_home']; final_map[e]=fm
    slate=et_date(rs[0]['start_utc'])
    for r in rs:
        if r.get('is_final') or r.get('status')!='in': continue
        m=r.get('margin_home')
        if m is None or m==0: continue
        leader='home' if m>0 else 'away'
        lwon=1 if ((m>0 and fm>0) or (m<0 and fm<0)) else 0
        rows.append(dict(event_id=e,slate_date=slate,fetched_at=r['fetched_at'],period=int(r['period']),sec=float(r['sec_remaining']),
                         margin=abs(float(m)),leader=leader,leader_won=lwon,final_margin=fm,home=r['home_abbr'],away=r['away_abbr']))
st=pd.DataFrame(rows); st['ts']=pd.to_datetime(st['fetched_at'],utc=True)
print('states',len(st),'games',st.event_id.nunique(),'dates',st.slate_date.nunique())
pl=[]
for p in PRICE_FILES:
    with gzip.open(p,'rt') as f:
        for l in f:
            d=json.loads(l)
            if d.get('market')=='ML': pl.append(d)
pr=pd.DataFrame(pl)
pr['ts']=pd.to_datetime(pr['ts'],utc=True)
pr['slate_date_price']=pr.ts.map(lambda t: t.tz_convert('America/New_York').date().isoformat())
print('price rows',len(pr),'events',pr.event_id.nunique(),'dates',pr.slate_date_price.nunique(),sorted(pr.slate_date_price.unique()))
yes=pr[(pr.side=='YES') & (pr.selection.isin(['home','away']))].copy()
print('events overlap states',len(set(yes.event_id)&set(st.event_id)),'price-only',len(set(yes.event_id)-set(st.event_id)))
# map each quote to latest state at/before quote within 120s (quote-centered)
pieces=[]
st['state_ts']=st['ts']
for sel in ['home','away']:
    sel_leader = 'home' if sel=='home' else 'away'
    q=yes[yes.selection==sel].sort_values('ts')
    # attach leader won from quote's y? y is side YES outcome = selection wins. For leader selection, y = leader_won.
    s=st[st.leader==sel_leader].sort_values('ts')
    # merge quote to state backward: for each quote find state <= quote
    m=pd.merge_asof(q,s,on='ts',by='event_id',direction='backward',tolerance=pd.Timedelta('120s'),suffixes=('_q',''))
    pieces.append(m)
j=pd.concat(pieces,ignore_index=True)
j['age_s']=(j.ts-j.state_ts).dt.total_seconds()
match=j[j.event_id_y.notna()].copy() if 'event_id_y' in j else j[j.fetched_at.notna()].copy()
print('quotes total',len(j),'matched state',len(match),'events',match.event_id_x.nunique() if 'event_id_x' in match else match.event_id.nunique(),'dates',match.slate_date.nunique())
print(match.groupby('slate_date').agg(n=('ask','size'),games=('event_id_x' if 'event_id_x' in match else 'event_id','nunique')).to_string())
# verify y == leader_won
print('y vs leader_won mismatch', (match.y!=match.leader_won).sum())
print('ask stats',match.ask.describe().to_dict())
# state rule snapshot stats with price-matched quote-level
print('\n--- state-only Q4 corners ---')
for sec_thr in [60,120,180,300,420,600,720]:
    for mg in [5,8,10,12,15,20,25]:
        s=st[(st.period==4)&(st.sec<=sec_thr)&(st.margin>=mg)]
        if len(s)>=50:
            q=match[(match.period==4)&(match.sec<=sec_thr)&(match.margin>=mg)]
            b=q[q.ask.between(.80,.95, inclusive='both')]
            print(f'sec<={sec_thr} m>={mg}: snaps n={len(s)} games={s.event_id.nunique()} hit={s.leader_won.mean():.4f} | quotes n={len(q)} games={q.event_id_x.nunique() if "event_id_x" in q else q.event_id.nunique()} hit={q.leader_won.mean() if len(q) else float("nan"):.4f} ask={q.ask.mean() if len(q) else float("nan"):.4f} edge={q.leader_won.mean()-q.ask.mean() if len(q) else float("nan"):.4f} | ask80-95 n={len(b)} hit={b.leader_won.mean() if len(b) else float("nan")}')
# Q3
print('\n--- Q3 corners quote-level ---')
for sec_thr in [720,900,1080,1200,1320]:
    for mg in [10,12,15,18,20,25]:
        q=match[(match.period==3)&(match.sec<=sec_thr)&(match.margin>=mg)]
        if len(q)>=20:
            print(f'Q3 sec<={sec_thr} m>={mg}: n={len(q)} games={q.event_id_x.nunique()} hit={q.leader_won.mean():.4f} ask={q.ask.mean():.4f} edge={q.leader_won.mean()-q.ask.mean():.4f}')
