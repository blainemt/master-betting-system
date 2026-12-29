import json, math, collections, sys, re
src=open('build_tickets.py').read().split("games = sorted(by")[0]
exec(src)
games=sorted(by, key=lambda g:(by[g][0]['tip_pt'],g))
def pick(avail, n, minp, used, cheap=True):
    rows=[c for c in avail if c['p']>=minp and key(c['player']) not in used and c['ask_now']<=c['p'] and (key(c['player']) not in CAUTION)]
    rows.sort(key=lambda c:(c['ask_now'],-c['p']))
    out=[];teams=set()
    for c in rows:
        if len(out)>=n: break
        if c['team'] in teams and any(r['team'] not in teams and r not in out for r in rows[:12]): continue
        out.append(c); teams.add(c['team'])
    for c in rows:
        if len(out)>=n: break
        if c not in out: out.append(c)
    return out
def mk(spec, minp, used):
    legs=[]
    for g in games:
        n=spec.get(g, spec['_'])
        legs+=pick(by[g], n, minp, used)
    for c in legs: used.add(key(c['player']))
    return legs
def summ(t,legs):
    pa=math.prod(c['ask_now'] for c in legs); mj=math.prod(c['p'] for c in legs)
    print(t,len(legs),'posted',round(1/pa,1),'model_joint',f'{mj:.3%}','games',len({c['game'] for c in legs}),'min p',round(min(c['p'] for c in legs),3),'mean p',round(sum(c['p'] for c in legs)/len(legs),3))
used=set()
A=mk({'_':2},0.80,used); summ('A',A)
B=mk({'_':2},0.80,used); summ('B',B)
C=mk({'_':3},0.75,used); summ('C',C)
json.dump(dict(A=A,B=B,C=C),open('draft.json','w'),default=str)
