#!/usr/bin/env python3
"""Compare shadow model vs Kalshi (game mid, spread & total ladders). Read-only; writes CSVs next to this file."""
import json, re, csv, math
from scipy.stats import norm
S=json.load(open('/workspace/master-betting/data/predictions/cfb_games_bowls_shadow_2026-12-08.json'))
K=json.load(open('/tmp/bowlshadow/kalshi_ladders.json'))
def nm(s):
    s=s.lower().replace('&','and').replace('.','').replace("'",'')
    s=re.sub(r'\(.*?\)','',s); s=re.sub(r'\s+',' ',s).strip()
    s=re.sub(r'\bst$','state',s); s=s.replace(' st ',' state ')
    return s
ALIAS={'uconn':'uconn','miami oh':'miami (oh)'}
def match(kname,espn):
    a=nm(kname); b=nm(espn or '')
    if a=='miami oh': a='miami (oh)'
    if a=='middle tennessee' and b.startswith('middle tennessee'): return True
    if a=='appalachian state' and b.startswith('app state'): return True
    return b==a or b.startswith(a+' ') or (a=='uconn' and b.startswith('uconn'))
# game winner
games={}
for m in K['KXNCAAFGAME']:
    ev=m['event_ticker'].split('-',1)[1]; games.setdefault(ev,[]).append(m)
def mid(m):
    b=float(m['yes_bid_dollars']);a=float(m['yes_ask_dollars'])
    return (a+b)/2 if a>0 else None,b,a
rows=[];ladder=[];unmatched=[]
for g in S['games']:
    hn,an=g['home_name'],g['away_name']
    if g['event_id']=='401874421': hn,an='South Carolina State','Prairie View A&M'
    ev=None
    for e,ms in games.items():
        names=[m.get('yes_sub_title','') for m in ms]
        if any(match(n,hn) for n in names) and any(match(n,an) for n in names): ev=e;break
    if not ev: unmatched.append((g['event_id'],hn,an)); continue
    mean=g['research_distributions']['margin']['mean'];sd=g['research_distributions']['margin']['sd']
    tm=g['research_distributions']['total']['mean'];tsd=g['research_distributions']['total']['sd']
    ph=float(norm.cdf(mean/sd))
    hm=next(m for m in games[ev] if match(m['yes_sub_title'],hn))
    mm,b,a=mid(hm)
    rows.append(dict(espn_id=g['event_id'],date_PT=g['date_PT'],away=an,home=hn,kalshi_event=ev,model_margin_home=round(mean,2),model_total=round(tm,1),
        mkt_home_spread=g['market'].get('home_spread'),mkt_total=g['market'].get('total'),model_p_home=round(ph,3),kalshi_home_bid=b,kalshi_home_ask=a,
        kalshi_home_mid=round(mm,3) if mm else None,gap_pts=round(100*(ph-mm),1) if mm else None,hist_home=g['history_games_in_panel']['home'],hist_away=g['history_games_in_panel']['away']))
    # spread ladder: "<Team> wins by over X"
    for m in K['KXNCAAFSPREAD']:
        if m['event_ticker'].split('-',1)[1]!=ev: continue
        x=m['floor_strike'];t=m['yes_sub_title']
        side_home=match(t.split(' wins by')[0],hn)
        mu=mean if side_home else -mean
        p=float(norm.sf(x,loc=mu,scale=sd))
        mm2,b2,a2=mid(m)
        ladder.append(dict(espn_id=g['event_id'],game=f'{an} @ {hn}',kind='spread',market=t,line=x,model_p=round(p,3),bid=b2,ask=a2,mid=round(mm2,3) if mm2 else None,gap_pts=round(100*(p-mm2),1) if mm2 else None,tight=(a2-b2)<=0.08))
    for m in K['KXNCAAFTOTAL']:
        if m['event_ticker'].split('-',1)[1]!=ev: continue
        x=m['floor_strike'];p=float(norm.sf(x,loc=tm,scale=tsd));mm2,b2,a2=mid(m)
        ladder.append(dict(espn_id=g['event_id'],game=f'{an} @ {hn}',kind='total',market=m['yes_sub_title'],line=x,model_p=round(p,3),bid=b2,ask=a2,mid=round(mm2,3) if mm2 else None,gap_pts=round(100*(p-mm2),1) if mm2 else None,tight=(a2-b2)<=0.08))
for fn,rs in [('bowl_shadow_vs_kalshi_games.csv',rows),('bowl_shadow_vs_kalshi_ladders.csv',ladder)]:
    with open(fn,'w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rs[0]));w.writeheader();w.writerows(rs)
print(len(rows),'matched games;',len(ladder),'ladder rungs; unmatched:',unmatched)
