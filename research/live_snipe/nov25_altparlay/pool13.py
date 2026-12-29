"""Nov 13 pool: Blaine rules (t1019u). Model p>=.75 AND Kalshi ask>=.75; gap=p-ask <.08; ask-bid<=.06; size>=1;
no hard rejections; injury-tagged props excluded; no PRA/ML."""
import json,collections,sys
R=json.load(open('scored.json'))
M={m['ticker']:m for m in json.load(open(sys.argv[1] if len(sys.argv)>1 else 'markets_raw.json'))}
HARD={'injury','minutes','push','team_mismatch','game_mismatch','unknown_team','inactive','stale_game_line','stale_team_total','excluded_game','size'}
FT={tuple(x) for x in json.load(open('flag_teams.json'))}
out=[]
for r in R:
    if r.get('p') is None or r['status']!='active' or set(r['rej'])&HARD: continue
    if r['series']=='KXNBAPRA' or r['market']=='ML': continue
    if r['kind']=='PROP' and str(r.get('injury') or 'Not listed').lower() not in ('not listed','active','none',''): continue
    m=M.get(r['ticker']); 
    if not m: continue
    yb=float(m.get('yes_bid_dollars') or 0); ya=float(m.get('yes_ask_dollars') or 0)
    raw=r.get('raw_p',r['p'])
    for side in ('yes','no'):
        if side=='yes': p=r['p']; ask=ya; bid=yb; size=float(m.get('yes_ask_size_fp') or 0)
        else: p=min(1-raw,1-r['p']); ask=round(1-yb,4) if yb>0 else 0; bid=round(1-ya,4) if ya>0 else 0; size=float(m.get('yes_bid_size_fp') or 0)
        if not (0.75<=ask<=0.97 and p>=0.75 and size>=1): continue
        gap=p-ask
        if gap>=0.08: continue
        if r['kind']=='GAME' and gap>float(__import__('os').environ.get('GGAP','0.05')): continue
        if ask-bid>0.06: continue
        if side=='no' and r['series']=='KXNHLPTS': continue  # Nov 14: skip NHL player-point NO
        if side=='no' and r['kind']=='PROP' and r['series'] in ('KXNBAREB','KXNBAAST') and float(r.get('line') or 0)<=2.5: continue  # low-rung NO
        if side=='no' and r['kind']=='PROP' and r['series'] in ('KXNBA3PT','KXNHLGOAL') and float(r.get('line') or 0)<=0.5: continue
        if side=='no' and r['kind']=='PROP' and r['series'] in ('KXNHLSOG','KXNHLSHOTS') and float(r.get('line') or 0)<=1.5: continue
        if side=='no' and r['series'] in ('KXNBASPREAD','KXNHLSPREAD') and ask>0.88: continue  # fav-won't-cover-X cap
        if side=='no' and r['series']=='KXNFLRECYDS' and float(r.get('line') or 0)<=29.5: continue  # Nov15 NFL low-rung NO
        if side=='no' and r['series']=='KXNFLRSHYDS' and float(r.get('line') or 0)<=29.5: continue
        if side=='no' and r['series']=='KXNFLREC' and float(r.get('line') or 0)<=2.5: continue
        if side=='no' and r['series']=='KXNFLPASSYDS' and float(r.get('line') or 0)<=149.5: continue
        # Nov 15 injury fix: Q/D star -> drop only his legs (score.py) + his team's minute-dependent team total / spread
        if r['kind']=='GAME' and r['market'] in ('TEAM_TOTAL','SPREAD') and (r['sport'],r.get('team')) in FT: continue
        if r['series']=='KXNBA3PT' and side=='yes' and float(r.get('line') or 0)<=0.5 and p<=ask-0.05: continue  # Blaine: drop 1+ threes model 5+ below Kalshi
        c=dict(r); c.update(side=side,p=p,price=ask,ask_now=ask,bid_now=bid,gap=gap,spread=round(ask-bid,3))
        c['leg']=(r['leg'] if side=='yes' else 'NOT: '+r['leg'])
        out.append(c)
print(len(out)); print(collections.Counter((c['sport'],c['kind'],c['market'],c['side']) for c in out))
print(collections.Counter(c['game'] for c in out))
json.dump(out,open('pool.json','w'),indent=1)
for c in sorted(out,key=lambda c:(c['tip_pt'],c['game'],c['market'],-c['ask_now'])):
    print(c['tip_pt'][11:16],c['game'],c['market'],c['leg'][:60],c['side'],c['ask_now'],c['spread'],round(c['p'],3))
