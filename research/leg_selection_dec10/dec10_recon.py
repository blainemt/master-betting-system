import json,re,collections
T=json.load(open('dec10_ticket_legs.json')); M=json.load(open('dec10_market_results.json'))
def state(l):
    m=M[l['ticker']]; side=l['side']
    st=m.get('status'); res=m.get('result')
    if st in('finalized','determined') and res in('yes','no'):
        won = (res==side)
        return ('hit' if won else 'miss'), m.get('expiration_value')
    lp=float(m.get('last_price_dollars') or 0)
    if lp>=0.99: # live market, yes already reached (price 0.99)
        return ('hit' if side=='yes' else 'miss'),'live>=thr'
    return 'open',None
out={}
for tag,legs in T.items():
    rows=[]
    for l in legs:
        s,v=state(l)
        m=re.match(r'^(KX[A-Z0-9]+)-(\w+)-(\w+?)-(\d+)$',l['ticker'])
        rows.append(dict(ticker=l['ticker'],series=l.get('market') or m.group(1),game=m.group(2),side=l['side'],thr=int(m.group(4)),ask=l.get('side_ask') or l.get('ask'),model_p=l.get('model_p') or l.get('p'),leg=l.get('leg') or l.get('sub'),state=s,val=v,p_src=l.get('p_source') or l.get('model_source')))
    out[tag]=rows
json.dump(out,open('dec10_recon.json','w'),indent=0)
for tag,rows in out.items():
    c=collections.Counter(r['state'] for r in rows)
    prod=1
    for r in rows: prod*= (r['ask'] or 1)
    print(tag,len(rows),dict(c),'prod ask',round(prod,5),'mult',round(1/prod,1))
    for r in rows:
        if r['state']=='miss': print('   MISS',r['leg'],r['side'],'thr',r['thr'],'ask',r['ask'],'p',round(r['model_p'] or 0,3),'actual',r['val'],r['series'])
