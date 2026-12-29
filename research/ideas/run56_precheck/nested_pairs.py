# Pairs of RFQs whose leg sets differ by exactly one leg (or are identical): marginal payout of a leg vs its posted price.
import json, statistics as st, math, collections
Q=[q for q in json.load(open('research/ideas/run56_precheck/quotes_norm.json')) if q['legs'] and q['best_mult'] and q['posted']]
for q in Q: q['set']=frozenset(l[0] for l in q['legs']); q['pct']=q['best_mult']/q['posted']
print('rfqs',len(Q),'PCT median %.3f'%st.median(q['pct'] for q in Q),'PCT>1:',sum(q['pct']>1 for q in Q))
same=[];nest=[]
for i,a in enumerate(Q):
    for b in Q[i+1:]:
        if a['set']==b['set']: same.append((a,b))
        else:
            for x,y in ((a,b),(b,a)):
                if len(y['set'])==len(x['set'])+1 and x['set']<y['set']: nest.append((x,y))
print('identical-set pairs',len(same))
rs=[max(a['best_mult'],b['best_mult'])/min(a['best_mult'],b['best_mult']) for a,b in same]
if rs: print('  best ratio max/min median %.3f p90 %.3f max %.3f; pairs >=1.10: %d'%(st.median(rs),sorted(rs)[int(.9*len(rs))],max(rs),sum(r>=1.10 for r in rs)))
print('nested +1 leg pairs',len(nest))
gain=[]
for x,y in nest:
    post_ratio=y['posted']/x['posted']; q_ratio=y['best_mult']/x['best_mult']
    gain.append((q_ratio/post_ratio, q_ratio, post_ratio, x, y))
if gain:
    g=[t[0] for t in gain]
    print('  quote ratio / posted ratio: median %.3f, share >1: %d/%d, share >1.10: %d'%(st.median(g),sum(v>1 for v in g),len(g),sum(v>1.10 for v in g)))
    print('  added leg posted price (1/post_ratio) median %.3f'%st.median(1/t[2] for t in gain))
    print('  pairs where adding the leg RAISED the quote by more than its price (q_ratio>post_ratio) and q_ratio>1:', sum(t[0]>1 and t[1]>1 for t in gain))
    print('  pairs where adding a leg LOWERED the payout (q_ratio<1):', sum(t[1]<1 for t in gain))
    by=collections.Counter(t[3]['src'] for t in gain); print('  by source',by.most_common())
    for t in sorted(gain,key=lambda t:-t[0])[:8]:
        print('   top %.3f q %.1f->%.1f posted %.1f->%.1f n %s->%s %s %s/%s'%(t[0],t[3]['best_mult'],t[4]['best_mult'],t[3]['posted'],t[4]['posted'],len(t[3]['set']),len(t[4]['set']),t[3]['src'],t[3]['tag'],t[4]['tag']))
json.dump([dict(ratio=t[0],q=t[1],post=t[2],a=t[3]['rfq'],b=t[4]['rfq'],src=t[3]['src'],tags=[t[3]['tag'],t[4]['tag']],n=[len(t[3]['set']),len(t[4]['set'])]) for t in gain],open('research/ideas/run56_precheck/nested_pairs.json','w'),indent=0)
