import json,collections
S=json.load(open('settlements_raw.json'))
rows=[json.loads(l) for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl') if l.strip()]
J={r.get('market_ticker'):r for r in rows}
C=[s for s in S if 'KXMVE' in s['ticker']]
def band(m): return '<10x' if m<10 else '10-49x' if m<50 else '50-149x' if m<150 else '150-499x' if m<500 else '500x+'
def lb(n): return '?' if n is None else '<=10' if n<=10 else '11-20' if n<=20 else '21-30' if n<=30 else '31+'
B=collections.defaultdict(lambda:[0,0,0,0]);Lb=collections.defaultdict(lambda:[0,0,0,0]);Sp=collections.defaultdict(lambda:[0,0,0,0])
tc=tr=0
for s in C:
    cost=float(s['yes_total_cost_dollars'])+float(s['no_total_cost_dollars'])+float(s['fee_cost']); cnt=float(s['yes_count_fp'])+float(s['no_count_fp'])
    if cost<=0: continue
    rev=s['revenue']/100; m=cnt/cost; tc+=cost; tr+=rev
    r=J.get(s['ticker'],{}); n=r.get('size')
    lf=r.get('legs_file'); sp='?'
    if lf:
        try:
            L=json.load(open('/workspace/master-betting/'+lf)); sp='+'.join(sorted({l['ticker'][2:5] for l in L}))
        except Exception: pass
    for D,k in ((B,band(m)),(Lb,lb(n)),(Sp,sp)):
        D[k][0]+=1;D[k][1]+=cost;D[k][2]+=rev;D[k][3]+=rev>0
print('combos',len(C),'cost %.2f rev %.2f'%(tc,tr))
for name,D in (('BAND',B),('LEGS',Lb),('SPORT',Sp)):
    print(name)
    for k,v in sorted(D.items()): print(f'  {k:12s} n={v[0]:3d} stake=${v[1]:8.2f} ret=${v[2]:7.2f} wins={v[3]} ROI={(v[2]-v[1])/v[1]*100:6.1f}%')
