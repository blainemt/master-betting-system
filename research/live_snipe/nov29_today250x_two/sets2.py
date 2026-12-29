import json,math
C=json.load(open('pool.json'))
G=['MINSAC','LACGSW','LVCLE']
ok=[c for c in C if c['model_p']>=0.70 and c['ask']<=c['model_p']+0.08]
# one leg per (player,series): softest (highest ask)
best={}
for c in ok:
    key=(c['player'],c['ser'])
    if key not in best or c['ask']>best[key]['ask']: best[key]=c
L=sorted(best.values(),key=lambda c:(c['exist'],-c['ask']))
print('uniq',len(L),'new',sum(not c['exist'] for c in L),'posted all',round(1/math.prod(c['ask'] for c in L)))
for c in L: print(c['game'],c['player'][:16],c['ser'][4:],c['line'],c['ask'],c['model_p'],c['live_stat'],'EX' if c['exist'] else '')
json.dump(L,open('ladder.json','w'))
