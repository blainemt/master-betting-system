import json,math
C=[c for c in json.load(open('pool.json')) if c['inj_ok'] and c['yes_bid']>0]
G=['ATLMIN','BALHOU','NOCIN','NYGIND','NYJMIA','TENJAC','NELAC','WASARI','SEASF','LVCLE']
def pick(game,lo,hi,side='no',sers=('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS'),used=(),want_model=True,prefer='high'):
    """one leg per player: candidates with side ask in [lo,hi]; prefer highest ask (and model>=ask if available)"""
    out=[]
    for c in C:
        if c['game']!=game or c['ser'] not in sers or c['player'] in used: continue
        a=c['no_ask'] if side=='no' else c['yes_ask']
        if not lo<=a<=hi: continue
        mp=None if c['model_yes'] is None else (1-c['model_yes'] if side=='no' else c['model_yes'])
        if want_model and mp is None: continue
        out.append((a,mp,c))
    out.sort(key=lambda x:(-x[0], -(x[1] or 0)))
    return out
ALLS=('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS','KXNFLTD')
def mk(n,lo,hi,per_game,used=None,sers=('KXNFLRECYDS','KXNFLRSHYDS','KXNFLPASSYDS'),side='no',games=None,tdline1=True):
    legs=[];used=set(used or [])
    for r in range(per_game):
        for g in (games or G):
            p=pick(g,lo,hi,side=side,sers=sers,used=used,want_model=False)
            if tdline1: p=[x for x in p if x[2]['ser']!='KXNFLTD' or x[2]['t'].endswith('-1')]
            # yard legs need model p >= ask-0.02 when model exists; ATD has none
            p=[x for x in p if x[1] is None or x[1]>=x[0]-0.02]
            p=[x for x in p if x[2]['ser']=='KXNFLTD' or x[1] is not None]
            if p: legs.append((p[0][2]['t'],side)); used.add(p[0][2]['player'])
            if len(legs)>=n: return legs,used
    return legs,used
def ladder(lo,hi,sers=ALLS,side='no',model_req=True,used=None):
    """all distinct-player legs, best (highest-ask) per player, sorted by ask desc"""
    used=set(used or []); best={}
    for g in G:
        for a,mp,c in pick(g,lo,hi,side=side,sers=sers,want_model=False):
            if c['ser']=='KXNFLTD' and not c['t'].endswith('-1'): continue
            if c['ser']!='KXNFLTD' and (mp is None or mp<a-0.02): continue
            if c['player'] in used: continue
            if c['player'] not in best or a>best[c['player']][0]: best[c['player']]=(a,c)
    L=sorted(best.values(),key=lambda x:-x[0]); return [(c['t'],side,a) for a,c in L]
def cut(L,targets):
    out={};p=1;i=0
    for tg in targets:
        while i<len(L) and 1/p<tg: p*=L[i][2]; i+=1
        out[tg]=[(t,s) for t,s,a in L[:i]]
    return out
def rr(lo,hi,used=(),sers=ALLS):
    Lc=[x for x in ladder(lo,hi,sers=sers) if P[x[0]]['player'] not in used]
    byg={}
    for t,s,a in Lc: byg.setdefault(t.split('-')[1],[]).append((t,s,a))
    out=[]
    while any(byg.values()):
        for g in list(byg):
            if byg[g]: out.append(byg[g].pop(0))
    return out
P={c['t']:c for c in C}
