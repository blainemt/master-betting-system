# scout id 288: Kalshi combo pricing on our real tickets. Combo fill price vs product of leg side_asks (combo markup), and realized wins vs product(side_ask), product(p_cal), fill price. Reads data/real_kalshi_combos.jsonl (append-only log, read only). exploratory.
import json, math, collections
out=[]
def P(*a):
    s=' '.join(str(x) for x in a); print(s); out.append(s)
fill={}
G={}
for l in open('data/real_kalshi_combos.jsonl'):
    try: x=json.loads(l)
    except: continue
    if x.get('row_type')=='leg_grades':
        if x.get('graded_complete') and x.get('ticket_result') in ('yes','no') and x.get('ticket_type')=='combo' and not x.get('n_void'):
            G[x['ticker']]=x   # later rows supersede
    else:
        tk=x.get('ticker') or x.get('combo_ticker'); fp=x.get('fill_yes_price')
        if tk and isinstance(fp,(int,float)) and 0<fp<1: fill[tk]=fp
rows=[]
for tk,x in G.items():
    L=x['legs']
    if not L or any(not isinstance(g.get('side_ask'),(int,float)) for g in L): continue
    A=math.prod(g['side_ask'] for g in L)
    C=math.prod(g['p_cal'] for g in L) if all(isinstance(g.get('p_cal'),(int,float)) for g in L) else None
    rows.append(dict(tk=tk,n=len(L),A=A,C=C,F=fill.get(tk),won=1.0 if x.get('ticket_result')=='yes' else 0.0,hits=sum(g.get('outcome')=='hit' for g in L),eh=sum(g['side_ask'] for g in L)))
P('graded combo tickets with all leg asks:',len(rows),' with fill price:',sum(r['F'] is not None for r in rows),' with all p_cal:',sum(r['C'] is not None for r in rows))
F=[r for r in rows if r['F'] is not None]
if F:
    mk=sorted(r['F']/r['A'] for r in F)
    P('combo fill / product(leg side_ask): median %.3f, p25 %.3f, p75 %.3f, n=%d'%(mk[len(mk)//2],mk[len(mk)//4],mk[3*len(mk)//4],len(mk)))
    for lo,hi in [(2,4),(4,7),(7,11),(11,99)]:
        t=[r['F']/r['A'] for r in F if lo<=r['n']<hi]
        if len(t)>=10: t.sort(); P(f'  legs {lo}-{hi-1}: n={len(t)} median fill/product {t[len(t)//2]:.3f}')
for lo,hi in [(2,4),(4,7),(7,11),(11,99)]:
    t=[r for r in rows if lo<=r['n']<hi]
    if len(t)<10: continue
    tc=[r for r in t if r['C'] is not None]; tf=[r for r in t if r['F'] is not None]
    P(f'legs {lo}-{hi-1}: tickets {len(t)} wins {sum(r["won"] for r in t):.0f} | exp wins product(ask) {sum(r["A"] for r in t):.2f}'+(f' | product(p_cal) {sum(r["C"] for r in tc):.2f} (n={len(tc)}, wins {sum(r["won"] for r in tc):.0f})' if tc else '')+(f' | fill price {sum(r["F"] for r in tf):.2f} (n={len(tf)}, wins {sum(r["won"] for r in tf):.0f})' if tf else '')+f' | legs hit {sum(r["hits"] for r in t)} vs sum ask {sum(r["eh"] for r in t):.1f} of {sum(r["n"] for r in t)}')
open('research/web_scout/scout288_combo_markup_real.out.txt','w').write('\n'.join(out)+'\n')
