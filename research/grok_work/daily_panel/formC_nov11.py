"""Pre-stated 2026-11-11 23:38 PT (c frozen at 0.10 from Nov 5 grid; Nov 10 borderline): form C p'=p+min(1,|p-m|/0.10)*(m-p) on the frozen Nov 11 panel.
SUCCESS iff LL(formC)-LL(market) game-cluster CI < 0. Also vs 50/50. Paper only."""
import sys
sys.argv=['x','2026-11-11','panel_2026-11-11_frozen.jsonl.gz']
src=open('grade_day.py').read().split("out={'date'")[0]
exec(src)
C=lambda r:cl(r['p']+min(1,abs(r['p']-r['m'])/0.10)*(r['m']-r['p']))
out=dict(n=len(rows),games=len({r['g'] for r in rows}),
 LL=dict(model=round(sum(ll(r['p'],r['y']) for r in rows)/len(rows),4),market=round(sum(ll(r['m'],r['y']) for r in rows)/len(rows),4),
  formC=round(sum(ll(C(r),r['y']) for r in rows)/len(rows),4),b5050=round(sum(ll((r['p']+r['m'])/2,r['y']) for r in rows)/len(rows),4)),
 formC_minus_market=boot(rows,lambda r:ll(C(r),r['y'])-ll(r['m'],r['y'])),formC_minus_5050=boot(rows,lambda r:ll(C(r),r['y'])-ll((r['p']+r['m'])/2,r['y'])))
out['success']=out['formC_minus_market'][1][1]<0
json.dump(out,open('formC_2026-11-11.json','w'),indent=1);print(json.dumps(out,indent=1))
