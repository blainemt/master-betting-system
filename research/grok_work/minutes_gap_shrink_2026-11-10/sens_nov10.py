"""Declared sensitivities for Nov 10 minutes-gap grade (exclude da Silva; exclude NY/MIA/UTAH teams; per game)."""
import json,math,sys
sys.argv=['x'];import io,contextlib
buf=io.StringIO()
with contextlib.redirect_stdout(buf):exec(open('grade_nov10.py').read())
def ll(p,y):p=min(1-1e-6,max(1e-6,p));return -(y*math.log(p)+(1-y)*math.log(1-p))
def summ(G):
    hi=[r for r in G if abs(r['gap'])>=3];lo=[r for r in G if abs(r['gap'])<3]
    D=lambda s:sum(ll(r['p'],r['y'])-ll(r['m'],r['y']) for r in s)/len(s)
    inc=sum(ll(r['p'],r['y']) for r in G)/len(G);rule=sum(ll(r['m'] if abs(r['gap'])>=3 else r['p'],r['y']) for r in G)/len(G);mk=sum(ll(r['m'],r['y']) for r in G)/len(G)
    return dict(n=len(G),n_hi=len(hi),diff=round(D(hi)-D(lo),4) if hi and lo else None,inc=round(inc,4),rule=round(rule,4),mkt=round(mk,4))
G=[r for r in rows if r['gap'] is not None]
print('keys',list(G[0].keys()))
out={'all':summ(G),'ex_daSilva':summ([r for r in G if r['player']!='Tristan da Silva'])}
tk=[k for k in ('team','tm','team_abbr') if k in G[0]]
if tk:out['ex_NY_MIA_UTAH']=summ([r for r in G if r[tk[0]] not in ('NY','NYK','MIA','UTAH','UTA')])
out['per_game']={g:summ([r for r in G if r['g']==g]) for g in sorted({r['g'] for r in G})}
out['rule_beats_inc_games']=sum(v['rule']<v['inc'] for v in out['per_game'].values())
json.dump(out,open('sens_nov10.json','w'),indent=1);print(json.dumps(out,indent=1))
