import json,collections,math
P=json.load(open('safe47/pool.json')); R={}
for f in ['tonight/scored.json','tmrw/scored.json','props/scored.json','nfl29/scored.json']:
    for r in json.load(open(f)): R[r['ticker']]=r
orig=json.load(open('/workspace/master-betting/data/real_bets/kalshi_nov28_eve_BIG_47leg_legs.json'))
def gk(c): return (c['event'],c.get('player') if c['kind']=='PROP' else c['series'])
ok=lambda c: 0.78<=c['ask_now']<=0.95 and 0<c['p']-c['ask_now']<0.08 and c['p']>=0.88 and c['ask_size']>=10 and c.get('injury') in (None,'None','Not listed','Active','active','none','')
G=collections.defaultdict(list)
for c in P:
    if ok(c): G[gk(c)].append(c)
def pick(opts):
    safe=[c for c in opts if c['p']>=0.92]
    if safe: return min(safe,key=lambda c:c['ask_now'])
    return max(opts,key=lambda c:c['p'])
chosen={};
for o in orig:
    k=gk(R[o['ticker']])
    if k in chosen: continue
    if G.get(k): chosen[k]=pick(G[k])
print('replaced',len(chosen),'of',len(orig))
miss=[o['leg'] for o in orig if gk(R[o['ticker']]) not in chosen]
print('no safe option:',miss)
# fill: other groups, per game max 2 per... 
games=collections.Counter(c['game'] for c in chosen.values())
extra=[]
for k,opts in G.items():
    if k in chosen: continue
    extra.append(pick(opts))
extra.sort(key=lambda c:(-(c['p']),c['ask_now']))
json.dump(dict(chosen=list(chosen.values()),extra=extra),open('safe47/sel.json','w'),indent=1,default=str)
print(len(extra),'extras'); print(games)
for c in chosen.values(): print(c['game'],c['tip_pt'][5:16],c['leg'],c['ask_now'],round(c['p'],3))
print('--extras')
for c in extra[:60]: print(c['game'],c['tip_pt'][5:16],c['leg'],c['ask_now'],round(c['p'],3))
