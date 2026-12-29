import sys,json,time
sys.path.insert(0,'/workspace/master-betting/research/live_snipe'); import kq
P='/trade-api/v2'
d=json.load(open('/workspace/master-betting/research/reset_dec15/open_combos2.json'))
out={'pulled_at':time.strftime('%Y-%m-%d %H:%M:%S %Z'),'combos':{},'legs':{}}
legs=set()
for tk,c in d['combos'].items():
    s,b=kq.req('GET',P+'/markets/'+tk); out['combos'][tk]=b.get('market') if isinstance(b,dict) else b
    for l in (out['combos'][tk] or {}).get('mve_selected_legs',[]): legs.add(l['market_ticker'])
for lt in sorted(legs):
    s,b=kq.req('GET',P+'/markets/'+lt); out['legs'][lt]=b.get('market') if isinstance(b,dict) else b
s,b=kq.req('GET',P+'/portfolio/positions?limit=200'); out['positions']=b
json.dump(out,open(sys.argv[1],'w'),indent=1)
print(out['pulled_at'], len(out['combos']), len(out['legs']))
