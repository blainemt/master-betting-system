import json,math
C=json.load(open('pool.json'))
def one_per(cs,key):
    b={}
    for c in sorted(cs,key=key): b.setdefault((c['player'],c['ser']),c)
    return list(b.values())
live=[c for c in C if not c['hit'] and not c['exist'] and 0.5<=c['ask']<=0.97 and c['bid']>=c['ask']-0.08]
hit=[c for c in C if c['hit'] and not c['exist'] and c['ask']<=0.99 and c['bid']>=c['ask']-0.05]
hit=one_per(hit,lambda c:c['ask'])  # one per player-stat
def pick(th,lo=None):
    cs=[c for c in live if c['model_p_live']>=th]
    return one_per(cs,lambda c:(c['ask']-c['model_p_live']))   # most model edge line per player-stat
P80=pick(0.80); P75=pick(0.75); P90=pick(0.90)
def post(s): return 1/math.prod(c['ask'] for c in s)
def show(n,s): 
    from collections import Counter
    print(n,len(s),'posted',round(post(s),1),Counter(c['game'] for c in s))
print('live p80',len(P80),'p75',len(P75),'p90',len(P90),'hit',len(hit),'hit post',round(post(hit),2))
show('P80',P80); show('P75',P75); show('P90',P90)
json.dump(dict(P80=P80,P75=P75,P90=P90,hit=hit),open('parts.json','w'))
for c in sorted(P75,key=lambda c:-c['model_p_live']): print(c['game'],c['player'],c['ser'][4:],c['line'],'cur',c['cur'],'ask',c['ask'],'p',c['model_p_live'],'pre',c['model_p_pre'])
