"""Interim (NOT decision) Nov 14 slice of the pre-registered gap-blend test; frozen weights, no refit. Decision waits for pooled Nov 14-16 (>=20 games)."""
import sys,json
DP='/workspace/master-betting/research/grok_work/daily_panel'
src=open(f'{DP}/grade_day.py').read().split("out={'date'")[0]
sys.argv=['x','2026-11-14',f'{DP}/panel_2026-11-14_frozen.jsonl.gz'];ns={};exec(src,ns)
rows,L,S,ll,boot=ns['rows'],ns['L'],ns['S'],ns['ll'],ns['boot']
W=lambda r:0.45 if abs(r['p']-r['m'])<0.05 else (0.0 if abs(r['p']-r['m'])<0.10 else 0.05)
f=lambda r:ll(S(L(r['m'])+W(r)*(L(r['p'])-L(r['m']))),r['y'])-ll(r['m'],r['y'])
out=dict(n=len(rows),games=len({r['g'] for r in rows}),blend_minus_market=boot(rows,f))
json.dump(out,open('gapblend_interim_2026-11-14.json','w'),indent=1);print(out)
