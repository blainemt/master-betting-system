import json,csv
old={ (r['sport'],r['relation'],r['legs']):r for r in json.load(open('correlation_rules_v1.json'))['rules'] if r['grp']=='kalshi'}
new={ (r['sport'],r['relation'],r['legs']):r for r in json.load(open('correlation_rules.json'))['rules'] if r['grp']=='kalshi'}
rows=[]
for k,n in new.items():
    o=old.get(k)
    if n['relation']=='unrelated_ctrl': continue
    if not o: 
        if n['n_pairs']>=100: rows.append((k,None,n,'NEW'))
        continue
    if o['n_pairs']<100 and n['n_pairs']<100: continue
    rows.append((k,o,n,''))
def fmt(r): return f"phi {r['phi']:+.2f} [{r['phi_ci95'][0]:+.2f},{r['phi_ci95'][1]:+.2f}] n{r['n_pairs']}/{r['n_games_or_dates']}g {r['recommendation']}/{r['confidence'][:4]}" if r['phi'] is not None and r['phi_ci95'][0] is not None else f"phi {r['phi']} n{r['n_pairs']} {r['recommendation']}"
chg=[]
for k,o,n,tag in rows:
    if o is None: chg.append(('new',k,'-',fmt(n))); continue
    flip=(o['phi'] or 0)*(n['phi'] or 0)<0 and max(abs(o['phi']),abs(n['phi']))>=0.05
    recchg=o['recommendation']!=n['recommendation'] or o['confidence']!=n['confidence']
    if flip or recchg: chg.append(('FLIP' if flip else 'rec-change',k,fmt(o),fmt(n)))
for c in sorted(chg,key=lambda c:(c[0],c[1])): print(c[0],'|',c[1][0],c[1][1][:18],c[1][2],'|OLD',c[2],'|NEW',c[3])
import collections
print(collections.Counter((r['recommendation'],r['confidence']) for r in new.values()))
