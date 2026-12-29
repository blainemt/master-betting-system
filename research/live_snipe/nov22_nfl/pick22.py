"""Nov 22 NFL hit tickets T1-T3 (Blaine t1121u/t1122u). Pool = pool13 rules (model>=.75 & ask>=.75, gap<.08, spread<=.06).
One leg per player (lowest-ask rung unless overridden), players disjoint across tickets, <=4 legs per game per ticket,
greedy balance of posted multiple. Injury-context drops (teammate Q/D/Out raises volume -> under riskier)."""
import json,math,collections
P=json.load(open('pool.json'))
DROP={'Jalon Daniels','Tre\' Harris','Brevyn Spann-Ford','Dawson Knox','Adonai Mitchell'}
# safer rung (min ask) for players whose role grows due to teammate Out/Q
MINASK={'Emmett Johnson':0.84,'Elic Ayomanor':0.94}
best={}
for c in P:
    pl=c['player']
    if pl in DROP or c['ask_now']<MINASK.get(pl,0): continue
    if pl not in best or c['ask_now']<best[pl]['ask_now']: best[pl]=c
L=sorted(best.values(),key=lambda c:c['ask_now'])
T={k:[] for k in ('T1','T2','T3')}
lg={k:0.0 for k in T}
for c in L:
    ok=[k for k in T if sum(x['game']==c['game'] for x in T[k])<4]
    if not ok: print('no slot',c['leg']); continue
    k=min(ok,key=lambda k:lg[k]); T[k].append(c); lg[k]+=-math.log(c['ask_now'])
for k,legs in T.items():
    pa=math.prod(c['ask_now'] for c in legs); pm=math.prod(c['p'] for c in legs)
    print(k,len(legs),'posted %.2fx mkt %.1f%% model %.1f%%'%(1/pa,100*pa,100*pm),dict(collections.Counter(c['game'] for c in legs)))
    for c in legs: print('   ',c['tip_pt'][11:16],c['game'],c['leg'][:55],c['ask_now'],round(c['p'],3))
    json.dump([dict(c,price=c['ask_now']) for c in legs],open(f'legs_{k}.json','w'),indent=1)
