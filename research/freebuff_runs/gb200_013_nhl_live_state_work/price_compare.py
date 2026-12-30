#!/usr/bin/env python3
"""Compare frozen live-state rules with available live Kalshi prices.
A) Dec 9-13 joined spread ladders: leading-side -1.5 rung ask (win by 2+) vs observed win-by-2+.
B) Dec 8 live Kalshi game-line ticket rows with live_state_reason (small supporting sample).
"""
import json, glob, math, csv, collections, os, statistics
from datetime import datetime
from zoneinfo import ZoneInfo

OUT = os.path.dirname(os.path.abspath(__file__))
BASE = '/workspace/master-betting/research'
LIVE = f'{BASE}/gb200_zero_miss/inputs/live_states_preholdout.jsonl'
JOINED = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/2026-12-*.jsonl'))
BATCHES = sorted(glob.glob(f'{BASE}/live_game/capture/joined_ladder/batches_2026-12-*.jsonl'))
frozen = json.load(open(f'{OUT}/frozen_rules.json'))
ET = ZoneInfo('America/New_York')

# load discovery states/finals same as discover.py
states=[]; finals={}
with open(LIVE) as f:
    for line in f:
        r=json.loads(line)
        if r.get('league')!='nhl': continue
        if r.get('is_final'): finals[r['event_id']]=r
        elif r.get('status')=='in' and r.get('period') is not None: states.append(r)
disc=[]
for r in states:
    ed=r.get('date')
    if ed is None:
        ed=datetime.fromisoformat(r['start_utc'].replace('Z','+00:00')).astimezone(ET).strftime('%Y-%m-%d')
    if ed < '2026-12-28':
        r['et_date']=ed; disc.append(r)
seen=set(); ded=[]
for r in disc:
    k=(r['event_id'],r['period'],r['sec_remaining'],r['home_score'],r['away_score'])
    if k in seen: continue
    seen.add(k); ded.append(r)
winner={e:('home' if f['home_score']>f['away_score'] else 'away') for e,f in finals.items()}
fm={e:f['home_score']-f['away_score'] for e,f in finals.items()}
for r in ded:
    m=r['margin_home']; r['abs_margin']=abs(m)
    r['lead_side']='home' if m>0 else ('away' if m<0 else None)
    if r['lead_side']:
        r['y']=1 if winner.get(r['event_id'])==r['lead_side'] else 0
        lfm=fm.get(r['event_id'],0); lfm=lfm if r['lead_side']=='home' else -lfm
        r['y_by2']=1 if lfm>=2 else 0
    else:
        r['y']=None; r['y_by2']=None

# price join
rungs={}
for bf in BATCHES:
    with open(bf) as f:
        for line in f:
            try: b=json.loads(line)
            except Exception: continue
            if b.get('league')=='nhl': rungs[b.get('batch_id')]=b.get('rungs') or []
lookup={}
for jf in JOINED:
    with open(jf) as f:
        for line in f:
            try: j=json.loads(line)
            except Exception: continue
            if j.get('league')!='nhl': continue
            sp=(j.get('markets') or {}).get('SPREAD')
            if not sp: continue
            rs=rungs.get(sp.get('batch_id'))
            if not rs: continue
            by_team=collections.defaultdict(dict)
            for rg in rs:
                tk=rg.get('ticker') or ''; suf=tk.split('-')[-1] if '-' in tk else ''
                if len(suf)>=2 and suf[-1].isdigit():
                    by_team[suf[:-1]][rg.get('line')]=rg
            lookup[j.get('snap_id')]={'age_s':sp.get('age_s'), 'by_team':by_team}
for r in ded:
    p=lookup.get(f"{r['event_id']}|{r['fetched_at']}")
    r['price']=None
    if not p: continue
    team=r['home_abbr'] if r['lead_side']=='home' else r['away_abbr']
    rs=p['by_team'].get(team)
    if not rs: continue
    rg=rs.get(-1.5)
    if rg is None:
        lines=sorted(rs.keys())
        if not lines: continue
        rg=rs[min(lines,key=lambda x:abs(x+1.5))]
    r['price']={'ask':rg.get('yes_ask'),'bid':rg.get('yes_bid'),'line':rg.get('line'),'age_s':p['age_s']}

def match_rule(rule, r):
    period=r.get('period')
    if period is None or r['lead_side'] is None: return False
    pl=rule['period_label']
    if pl=='P3' and period!=3: return False
    if pl=='P2' and period!=2: return False
    if pl=='OT' and period<4: return False
    if pl=='P4' and period!=4: return False
    a=r['abs_margin']
    if rule['margin_op']=='>=' and a<rule['margin_val']: return False
    if rule['margin_op']=='==' and a!=rule['margin_val']: return False
    return rule['tlo']<=r['sec_remaining']<=rule['thi']

rows_out=[]
for rule in frozen['rules']:
    sel=[r for r in ded if match_rule(rule,r) and r['y'] is not None and r.get('price') and r['price'].get('ask') is not None]
    for age_cap,label in [(600,'le600'),(180,'le180')]:
        s=[r for r in sel if (r['price'].get('age_s') or 9999)<=age_cap]
        if not s: continue
        ask=statistics.mean(r['price']['ask'] for r in s)
        y2=statistics.mean(r['y_by2'] for r in s)
        y1=statistics.mean(r['y'] for r in s)
        # cluster SE of edge y2 - ask by game (paired)
        n=len(s); by=collections.defaultdict(list)
        for r in s: by[r['event_id']].append(r['y_by2']-r['price']['ask'])
        G=len(by)
        if G>1:
            # variance of paired diff: treat per-game mean diff
            md=sum(sum(v) for v in by.values())/n
            s2=sum((sum(x-md for x in v))**2 for v in by.values())
            se=math.sqrt((G/(G-1.0))*s2/(n*n))
        else: se=0.0
        rows_out.append({'rule_id':rule['id'],'label':rule['label'],'age_window':label,'n_snap':n,
                         'n_games':len(set(r['event_id'] for r in s)),'n_dates':len(set(r['et_date'] for r in s)),
                         'mean_spread_minus1p5_ask':round(ask,4),'observed_win_by2_rate':round(y2,4),
                         'observed_win_outright_rate':round(y1,4),
                         'edge_winby2_minus_ask':round(y2-ask,4),'cluster_se_edge':round(se,4),
                         'z_edge':round((y2-ask)/se,2) if se>0 else ''})
with open(f'{OUT}/live_price_comparison.csv','w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows_out[0].keys())); w.writeheader()
    for x in rows_out: w.writerow(x)

# B) live KXNHLGAME ticket rows with live_state_reason (Dec 8)
tickets=[]
with open(f'{BASE}/gb200_zero_miss/inputs/real_legs_preholdout.jsonl') as f:
    for line in f:
        r=json.loads(line)
        if (r.get('sport') or '').lower()!='nhl': continue
        if not r.get('live_state_reason'): continue
        if r.get('market')!='KXNHLGAME': continue
        tickets.append({k:r.get(k) for k in ['date','placed','ticker','side','ask','live_state_reason','result','final']})
with open(f'{OUT}/live_ticket_ml_quotes.json','w') as f:
    json.dump(tickets,f,indent=2)
print('matched price rows', len(rows_out))
for x in rows_out: print(x)
print('\nKXNHLGAME live ticket quotes', len(tickets))
for t in tickets: print(t)
