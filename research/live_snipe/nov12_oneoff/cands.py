import json,collections
R=json.load(open('scored.json'))
M={m['ticker']:m for m in json.load(open('markets_raw.json'))}
BADREJ={'injury','minutes','push','team_mismatch','game_mismatch','unknown_team','inactive','stale_game_line','stale_team_total','excluded_game'}
out=[]
for r in R:
    if r.get('p') is None or r['status']!='active' or set(r['rej'])&BADREJ: continue
    if r.get('market')=='player_pra' or r['series']=='KXNBAPRA': continue
    if r['kind']=='PROP' and str(r.get('injury') or 'Not listed').lower() not in ('not listed','active','probable','none'): continue
    m=M[r['ticker']]
    yb=float(m.get('yes_bid_dollars') or 0); ya=float(m.get('yes_ask_dollars') or 0)
    raw=r.get('raw_p',r['p'])
    for side in ('yes','no'):
        if side=='yes': p=r['p']; ask=ya; size=float(m.get('yes_ask_size_fp') or 0)
        else:
            p=min(1-raw,1-r['p']) if r['kind']=='GAME' else min(1-raw,1-r['p'])
            ask=round(1-yb,4) if yb>0 else 0; size=float(m.get('yes_bid_size_fp') or 0)
        if not(0.75<=p<0.995 and 0.70<=ask<=0.97 and abs(p-ask)<=0.10 and size>=1): continue
        if r['market']=='ML': continue
        c=dict(r); c.update(side=side,p=p,price=ask,ask_now=ask,gap=p-ask)
        c['leg']=(r['leg'] if side=='yes' else 'NOT: '+r['leg'])
        out.append(c)
print(len(out))
print(collections.Counter((c['sport'],c['market'],c['side']) for c in out))
print(collections.Counter(c['game'] for c in out))
json.dump(out,open('cands.json','w'),indent=1)
for c in sorted(out,key=lambda c:(c['tip_pt'],c['game'],-c['p'])):
    if c['kind']=='PROP' or c['sport']=='nhl' or c['side']=='no': print(c['tip_pt'][11:16],c['game'],c['leg'][:50],c['side'],c['ask_now'],round(c['p'],3))
