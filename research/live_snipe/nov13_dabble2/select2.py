"""Pick 2 x 6-leg Dabble slips from pool.json. Each game on one slip only; <=2 legs/game (2nd = other team AND other stat);
one stat per player; stars excluded (Dabble shields their likely side); rank by min(model, market). Exhaustive game->slip split."""
import json,itertools,math,collections,sys
P=json.load(open('pool.json'))
STARS={'Jack Eichel','Adam Fox','Mitch Marner','Mika Zibanejad','Jalen Brunson','Shai Gilgeous-Alexander','James Harden','Filip Forsberg','J.T. Miller','Mark Stone','Roman Josi','Damian Lillard','Elias Pettersson','Quinn Hughes','Steven Stamkos'}
EXCL=set(sys.argv[1:])
# Teams with a NEW or uncertain absence the Nov 12 21:15 model file does not reflect (ESPN 10:32 AM PT): minutes/usage risk
BADTEAM={'IND','ORL','CLE','ATL','CHI','MEM','NO','HOU','SA','OKC'}
P=[c for c in P if c['player'] not in STARS|EXCL and c['team'] not in BADTEAM]
by=collections.defaultdict(list)
for c in P: by[c['game']].append(c)
def best_legs(game,k):
    L=[];seen=set()
    for c in by[game]:
        if c['player'] in seen: continue
        if L and (c['team']==L[0]['team'] or c['stat']==L[0]['stat']): continue
        L.append(c); seen.add(c['player'])
        if len(L)==k: break
    return L
games=list(by)
opts={g:{1:best_legs(g,1),2:best_legs(g,2)} for g in games}
best=None
# choose for each game: slip (A/B/none) and count (1/2)
for assign in itertools.product([None,('A',1),('A',2),('B',1),('B',2)],repeat=len(games)):
    S={'A':[],'B':[]}
    ok=True
    for g,a in zip(games,assign):
        if a is None: continue
        L=opts[g][a[1]]
        if len(L)<a[1]: ok=False;break
        S[a[0]]+=L
    if not ok or len(S['A'])!=6 or len(S['B'])!=6: continue
    if any(len({c['team'] for c in S[s]})<2 for s in S): continue
    sc=sum(math.log(c['floor_p']) for s in S for c in S[s])
    if best is None or sc>best[0]: best=(sc,S)
sc,S=best
out={}
for s in 'AB':
    L=sorted(S[s],key=lambda c:(c['start_utc'],c['game']))
    jm=math.prod(c['model_p'] for c in L); jk=math.prod(c['mkt_p'] for c in L); jd=math.prod(c['dabble_novig_p'] for c in L)
    out[s]=dict(legs=L,joint_model=jm,joint_mkt_min=jk,joint_dabble_novig=jd,mult_prod=math.prod(c['mult'] for c in L))
    print('SLIP',s,'joint model %.4f mkt(min) %.4f dabble-novig %.4f shieldprod %.3f -> 40x*=%.1fx'%(jm,jk,jd,out[s]['mult_prod'],40*out[s]['mult_prod']))
    for c in L: print('  ',c['start_pt'],c['game'][:30],'|',c['player'],c['team'],c['side'],c['line'],c['stat'],'m',c['model_p'],'d',c['dabble_novig_p'],'k',c['kalshi_mid_p'],c['american'],round(c['proj_min'] or 0,1))
used={c['game'] for s in 'AB' for c in S[s]}
print('unused games',[g for g in games if g not in used])
json.dump(out,open('slips.json','w'),indent=1)
