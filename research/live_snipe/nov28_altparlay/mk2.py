import json, math, collections, sys
src=open('build_tickets.py').read().split("games = sorted(by")[0]
exec(src)
games=sorted(by, key=lambda g:(by[g][0]['tip_pt'],g))
def build(target, minp, keyf, avoid=set(), maxper=4):
    legs=[]; used=set()
    pools={g:sorted([c for c in by[g] if c['p']>=minp and c['ask_size']>=15 and c['ask_now']<=c['p'] and key(c['player']) not in CAUTION], key=lambda c:(key(c['player']) in avoid, keyf(c))) for g in games}
    rnd=0
    while math.prod(c['ask_now'] for c in legs or [dict(ask_now=1)])>1/target and rnd<maxper:
        for g in games:
            # prefer opposite team within game
            cand=[c for c in pools[g] if key(c['player']) not in used]
            have=[l for l in legs if l['game']==g]
            if not cand: continue
            pref=[c for c in cand if c['team'] not in {h['team'] for h in have}] or cand
            c=pref[0]; legs.append(c); used.add(key(c['player']))
            if math.prod(x['ask_now'] for x in legs)<=1/target: break
        rnd+=1
    return legs
def summ(t,legs):
    pa=math.prod(c['ask_now'] for c in legs); mj=math.prod(c['p'] for c in legs)
    print(t,len(legs),'posted',round(1/pa,1),'model_joint',f'{mj:.3%}','games',len({c['game'] for c in legs}),collections.Counter(c['game'] for c in legs).most_common(1),'min p',round(min(c['p'] for c in legs),3),'mean p',round(sum(c['p'] for c in legs)/len(legs),3))
A=build(150,0.82,lambda c:-(c['p']-c['ask_now'])); summ('A',A)
ka={key(c['player']) for c in A}
B=build(600,0.80,lambda c:c['ask_now'],avoid=ka); summ('B',B)
kb={key(c['player']) for c in B}
C=build(1700,0.75,lambda c:c['ask_now'],avoid=ka|kb); summ('C',C)
print('overlap AB',len(ka&kb),'AC',len(ka&{key(c['player']) for c in C}),'BC',len(kb&{key(c['player']) for c in C}))
json.dump(dict(A=A,B=B,C=C),open('draft.json','w'),default=str)
print('--- round 2')
A=json.load(open('legs_A.json')); ka={key(c['player']) for c in A}
B2=build(300,0.80,lambda c:c['ask_now'],avoid=ka); summ('B2',B2)
kb={key(c['player']) for c in B2}
C2=build(800,0.77,lambda c:c['ask_now'],avoid=ka|kb); summ('C2',C2)
json.dump(B2,open('legs_B2.json','w'),indent=1,default=str); json.dump(C2,open('legs_C2.json','w'),indent=1,default=str)
print('--- round 3')
kc={key(c['player']) for c in C2}
D=build(2300,0.77,lambda c:c['ask_now'],avoid=ka|kc,maxper=6); summ('D',D)
json.dump(D,open('legs_D.json','w'),indent=1,default=str)
print(len({key(c['player']) for c in D}&(ka|kc)), min(c['ask_size'] for c in D))
print('--- round 4')
E4=build(230,0.80,lambda c:c['ask_now'],avoid=ka|kc); summ('E',E4)
json.dump(E4,open('legs_E.json','w'),indent=1,default=str)
print(len({key(c['player']) for c in E4}&(ka|kc)), min(c['ask_size'] for c in E4))
