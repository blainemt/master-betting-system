import pickle,csv,collections
from stats import group_stats
P=pickle.load(open('pairs.pkl','rb'))
CUT={'kalshi':'2026-12-05','dabble':'2026-10-30','legacy':'2026-11-15'}  # fit: date<=CUT, test: date>CUT
fit=[p for p in P if p['date']<=CUT[p['grp']]]; test=[p for p in P if p['date']>CUT[p['grp']]]
print(len(fit),len(test))
F={m['key']+'|'+m['grp']:m for m in group_stats([dict(p,key=p['key']) for p in fit],B=500)}
T={m['key']+'|'+m['grp']:m for m in group_stats([dict(p,key=p['key']) for p in test],B=500)}
rows=[]
for k,f in F.items():
    t=T.get(k)
    if not t: continue
    rows.append(dict(key=f['key'],grp=f['grp'],n_fit=f['n'],cl_fit=f['n_clusters'],lift_fit=f['lift'],phi_fit=f['phi'],lift_vs_ask_fit=f['lift_vs_ask'],
      n_test=t['n'],cl_test=t['n_clusters'],lift_test=t['lift'],lift_lo_test=t.get('lift_lo'),lift_hi_test=t.get('lift_hi'),phi_test=t['phi'],phi_lo_test=t.get('phi_lo'),phi_hi_test=t.get('phi_hi'),lift_vs_ask_test=t['lift_vs_ask']))
import math
def ok(x): return x==x and x is not None
for r in rows:
    r['same_sign_phi']=(r['phi_fit']*r['phi_test']>0) if ok(r['phi_fit']) and ok(r['phi_test']) else ''
    r['same_side_of_1_lift']=((r['lift_fit']-1)*(r['lift_test']-1)>0) if ok(r['lift_fit']) and ok(r['lift_test']) else ''
with open('oos_stats.csv','w',newline='') as fh:
    w=csv.DictWriter(fh,fieldnames=list(rows[0])); w.writeheader()
    for r in rows: w.writerow({k:(round(v,4) if isinstance(v,float) else v) for k,v in r.items()})
# summary: substantive groups (n>=100 & clusters>=10 in BOTH halves, structural/control excluded)
sub=[r for r in rows if r['n_fit']>=100 and r['n_test']>=100 and r['cl_fit']>=8 and r['cl_test']>=8 and 'ctrl' not in r['key'] and r['same_sign_phi']!='']
print('groups testable',len(sub))
for scope,fn in [('all',lambda r:True),('|phi_fit|>=0.10',lambda r:abs(r['phi_fit'])>=0.10),('|phi_fit|>=0.20',lambda r:abs(r['phi_fit'])>=0.20)]:
    s=[r for r in sub if fn(r)]
    if s: print(scope,len(s),'same-sign phi',sum(1 for r in s if r['same_sign_phi']),'; corr(phi_fit,phi_test)=',round(__import__('numpy').corrcoef([r['phi_fit'] for r in s],[r['phi_test'] for r in s])[0,1],3) if len(s)>2 else 'na')
