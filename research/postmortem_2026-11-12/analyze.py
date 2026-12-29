import json,math
D=json.load(open('legs_graded.json')); L=D['legs']
print('nov12 legs:')
for l in L:
    if l['date']=='11-12': print(l['ticket'],l['hit'],l['mkt'].get('status'),l['mkt'].get('result'),l['mkt'].get('expiration_value'),'|',l['leg'],l['game'],'p',l['p'],'ask',l['ask'])
def summ(rows,name):
    g=[r for r in rows if r['hit'] is not None and r['p'] is not None]
    if not g: return
    n=len(g);h=sum(r['hit'] for r in g);mp=sum(r['p'] for r in g)/n
    ga=[r for r in g if r['ask'] is not None]; ma=sum(r['ask'] for r in ga)/len(ga) if ga else float('nan')
    se=math.sqrt(h/n*(1-h/n)/n)
    print(f'{name}: n={n} hit={h/n:.3f} (±{1.96*se:.3f}) model={mp:.3f} ask={ma:.3f}')
for dt in ['11-10','11-11','11-12']:
    summ([r for r in L if r['date']==dt],dt)
summ(L,'pooled')
# dedupe by ticker/side
seen={};[seen.setdefault((r['ticker'],r['side']),r) for r in L]; U=list(seen.values())
summ(U,'pooled unique')
for dt in ['11-10','11-11','11-12']: summ([r for r in U if r['date']==dt],dt+' unique')
for a,b in [(0,.7),(.7,.8),(.8,1.01)]: summ([r for r in U if r['p'] is not None and a<=r['p']<b],f'unique p[{a},{b})')
summ([r for r in U if r['p'] and r['ask'] and r['p']-r['ask']>=.10],'gap>=10')
summ([r for r in U if r['p'] and r['ask'] and r['p']-r['ask']<.10],'gap<10')
summ([r for r in U if r['side']=='no'],'NO side'); summ([r for r in U if r['side']=='yes'],'YES side')
pend=[r for r in L if r['hit'] is None]; print('unsettled',len(pend),[ (r['date'],r['leg']) for r in pend][:20])
