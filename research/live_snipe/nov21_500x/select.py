import json,math,sys
from collections import defaultdict
sys.path.insert(0,'.')
import importlib.util
spec=importlib.util.spec_from_file_location('b','build_cands.py'); 
src=open('build_cands.py').read().split('def main():')[0].replace("exec(open('/tmp/kq.py').read().split('import sys')[0])","")
ns={'__file__':'build_cands.py'}; exec(src,ns); quality=ns['quality']
c=json.load(open('cands.json'))
EXCL={'LAC@DAL'}
by=defaultdict(list)
for x in c:
    if x['game_short'] in EXCL: continue
    by[x['game_short']].append(x)
def w(g):
    best={}
    for x in by[g]:
        if x['player'] not in best or x['ask']<best[x['player']]['ask']: best[x['player']]=x
    return -math.log(math.prod(b['ask'] for b in best.values()))
games=sorted(by,key=lambda g:-w(g))
# T5 (800x+) gets ~60% of wealth, T4 the rest
G={'T4':[],'T5':[]}; W={'T4':0,'T5':0}
for g in games:
    t='T5' if W['T5']*0.40 <= W['T4']*0.60 else 'T4'
    G[t].append(g); W[t]+=w(g)
print({k:(v,round(math.exp(W[k]))) for k,v in G.items()})
TGT={'T4':float(sys.argv[1]),'T5':float(sys.argv[2])}
out={}
for t,gs in G.items():
    el=sorted([x for g in gs for x in by[g]],key=quality)
    picked,pl,post,pj=[],set(),1.0,1.0
    for x in el:
        if x['player'] in pl: continue
        picked.append(x); pl.add(x['player']); post/=x['ask']; pj*=x['p']
        if post>=TGT[t]: break
    print(t,len(picked),'posted',round(post),'model',round(1/pj),'games',sorted({x['game_short'] for x in picked}))
    legs=[dict(ticker=x['ticker'],event=x['event'],sport=x['sport'],game=x['game'],start_utc=x['start_utc'],tip_pt=x['tip_pt'],leg=x['leg'],side=x['side'],price=x['ask'],ask_now=x['ask'],p=x['p'],raw_p=x['raw_p'],kind='PROP',player=x['player'],market=x['market'],line=x['line'],blowout_high=x.get('blowout_high'),game_short=x['game_short'],projected_minutes=x.get('projected_minutes')) for x in picked]
    json.dump(legs,open(f'legs_{t}.json','w'),indent=1,default=str)
json.dump(G,open('partition.json','w'),indent=1)
