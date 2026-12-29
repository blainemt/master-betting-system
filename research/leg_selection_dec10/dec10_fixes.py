import json,math,collections,statistics as st
G=json.load(open('dec10_graded_ft.json'))
STEP={'KXNBAPTS':5,'KXNBAREB':2,'KXNBAAST':2,'KXNBA3PT':1}
LOW=lambda r:(r['series']=='KXNBA3PT' and r['thr']<=1) or (r['series'] in('KXNBAREB','KXNBAAST') and r['thr']<=2)
def nxt(a,k,n=1):
    for _ in range(n): a=min(0.99,1-k*(1-a))
    return a
def evaluate(rows,rule,k):
    new=[]
    for r in rows:
        o=r.get('state2') or 'open'; a=r['ask']; act=r.get('actual_box'); final=r.get('game_status')=='STATUS_FINAL'
        if rule in('A1','A2','A1+C','A1+L') and r['side']=='no' and r['series'] in STEP and act is not None:
            n=1 if rule!='A2' else 2
            nt=r['thr']+n*STEP[r['series']]
            a=nxt(a,k,n)
            if act>=nt: o='miss'
            else: o='hit' if final else 'open'
        if rule in('L','A1+L') and r['side']=='yes' and LOW(r): continue
        if rule in('C','A1+C') and r['side']=='yes' and r['series'] in STEP and (r.get('ft_proj_min') or 99)<26: continue
        new.append((o,a))
    return new
def summ(new):
    m=sum(o=='miss' for o,a in new); op=sum(o=='open' for o,a in new); h=sum(o=='hit' for o,a in new)
    return m,op,h,1/math.prod(a for o,a in new)
res={}
for k in (0.3,0.36):
    print('==== k =',k)
    for tag,rows in G.items():
        base=summ([(r.get('state2') or 'open',r['ask']) for r in rows])
        line=f'{tag:7s} base: miss {base[0]} open {base[1]} hit {base[2]} mult {base[3]:.0f}x'
        for rule in ('A1','A2','L','C','A1+L','A1+C'):
            s=summ(evaluate(rows,rule,k)); line+=f' | {rule}: miss {s[0]} open {s[1]} mult {s[3]:.0f}x'
        print(line)
# today's family hit vs ask
fam=collections.defaultdict(list)
seen=set()
for tag,rows in G.items():
    for r in rows:
        if r.get('state2') in('hit','miss') and (r['ticker'],r['side']) not in seen:
            seen.add((r['ticker'],r['side'])); fam[(r['series'],r['side'],'low' if LOW(r) else 'hi')].append(r)
print('\nToday family: n hit ask')
for k,v in sorted(fam.items()):
    print(k,len(v),round(st.mean(x['state2']=='hit' for x in v),3),round(st.mean(x['ask'] for x in v),3),'misses',sum(x['state2']=='miss' for x in v))
# NO misses exactly-on-line
no=[r for rows in G.values() for r in rows if r['side']=='no' and r.get('state2')=='miss']
print('NO misses',len(no),'exactly on thr',sum(1 for r in no if r['actual_box']==r['thr']))
