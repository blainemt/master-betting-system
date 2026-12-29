# Oct 30 ~3:49 PM PT DRAFT ONLY: $25 8-pick DK YES-only slip ~4x (Blaine [pt461u]). Places nothing.
import sys,json,math,itertools
_s=open('safe8.py').read(); exec(_s[:_s.find('P.sort')].replace("if p<.85","if p<.25").replace('.5<ya<.995','.2<ya<.995').replace(".85<=pp<=.95",".75<=pp<=.92"))
EXCL2=EXCL|{'Naji Marshall'}
P=[x for x in P if x['player'] not in EXCL2 and x['start_pt'] and x['game']!='CHI@BOS']
# props: require Model>=price-0.02 (edge); alt lines are market (mid), ok
P=[x for x in P if not x['stat'].startswith('KX') and x['p']>=x['price']]  # parent steer: model-edge props only
C={}
for x in P:
    x['price']=max(x['price'],.01); C.setdefault(x['game'],[]).append(x)
def solve8(C,LO,HI):
    S={(0,0):(0.0,[])}; MAXB=int(math.log(HI)/.01)+1
    for g,L in C.items():
        o=[[c] for c in L]+[[a,b] for a,b in itertools.combinations(L,2) if a['player']!=b['player'] and not (a['stat'].startswith('KX') and b['stat'].startswith('KX'))]
        N=dict(S)
        for (n,bk),(lp,legs) in S.items():
            for oo in o:
                nn=n+len(oo); nb=bk+int(round(sum(-math.log(c['price']) for c in oo)/.01))
                if nn>8 or nb>MAXB: continue
                v=lp+sum(math.log(c['p']) for c in oo)
                if (nn,nb) not in N or N[(nn,nb)][0]<v: N[(nn,nb)]=(v,legs+oo)
        S=N
    ok=[(v,l) for (n,b),(v,l) in S.items() if n==8 and math.log(LO)<=sum(-math.log(c['price']) for c in l)<=math.log(HI)]
    return max(ok,key=lambda t:t[0]) if ok else None
print('props',len(P)); [print(' C',round(x['p'],3),x['price'],x['game'],x['player'],x['leg']) for x in sorted(P,key=lambda x:x['price']-x['p'])[:50]]
out={}
for lo,hi in [(300,1000),(1000,3000),(150,300)]:
    r=solve8(C,lo,hi)
    if not r: print(lo,hi,'INFEASIBLE'); continue
    v,l=r; pa=math.prod(c['price'] for c in l)
    print(f'{lo}-{hi}: {1/pa:.2f}x model {math.exp(v)*100:.1f}%')
    for c in sorted(l,key=lambda c:c['start_pt']): print('  ',c['start_pt'],c['game'],c['player'],c['team_tk'],c['leg'],round(c['p'],3),c['price'])
    out[f'{lo}_{hi}']=dict(mult=1/pa,model=math.exp(v),legs=l)
json.dump(out,open('kahuna8.json','w'),indent=1)
