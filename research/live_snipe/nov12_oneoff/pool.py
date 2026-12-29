import json,collections
R=json.load(open('scored.json'))
M={m['ticker']:m for m in json.load(open('markets_raw.json'))}
HARD={'injury','minutes','push','team_mismatch','game_mismatch','unknown_team','inactive','stale_game_line','stale_team_total','excluded_game'}
out=[]
for r in R:
    if r.get('p') is None or r['status']!='active' or set(r['rej'])&HARD: continue
    if r['series']=='KXNBAPRA' or r['market']=='ML': continue
    if r['kind']=='PROP' and str(r.get('injury') or 'Not listed').lower() not in ('not listed','active','none',''): continue
    m=M[r['ticker']]; yb=float(m.get('yes_bid_dollars') or 0); ya=float(m.get('yes_ask_dollars') or 0)
    raw=r.get('raw_p',r['p'])
    for side in ('yes','no'):
        if side=='yes': p=r['p']; ask=ya; bid=yb; size=float(m.get('yes_ask_size_fp') or 0)
        else: p=min(1-raw,1-r['p']); ask=round(1-yb,4) if yb>0 else 0; bid=round(1-ya,4) if ya>0 else 0; size=float(m.get('yes_bid_size_fp') or 0)
        if not (0.60<=ask<=0.95 and size>=1): continue
        gap=p-ask
        if gap>=0.10 or gap< -0.06: continue
        if ask-bid>0.06: continue
        c=dict(r); c.update(side=side,p=p,price=ask,ask_now=ask,bid_now=bid,gap=gap,spread=round(ask-bid,3))
        c['leg']=(r['leg'] if side=='yes' else 'NOT: '+r['leg'])
        out.append(c)
print(len(out))
print(collections.Counter((c['sport'],c['kind'],c['side']) for c in out))
print(collections.Counter(c['game'] for c in out))
json.dump(out,open('pool.json','w'),indent=1)
for c in sorted(out,key=lambda c:(c['tip_pt'],c['game'],c['kind'],-c['ask_now'])):
    print(c['tip_pt'][11:16],c['game'],c['kind'],c['leg'][:60],c['side'],c['ask_now'],c['spread'],round(c['p'],3))
