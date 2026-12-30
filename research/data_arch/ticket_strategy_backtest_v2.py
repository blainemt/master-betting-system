"""Follow-up ticket backtest: legs-per-game caps and NCAAB limits. Pre-holdout only."""
import sys, json, math, collections
sys.path.insert(0, 'research/data_arch')
from leg_universe import load, mp, game_key
L = [d for d in load() if d.get('ask') is not None]
W = {'design': lambda s: s <= '2026-12-20', 'validation': lambda s: '2026-12-21' <= s <= '2026-12-27'}
BAD = {'KXNCAAMBTOTAL', 'KXNBAPTSPROT', 'KXNFLRECPROT', 'KXNFLRECYDSPROT', 'KXNFLSPREAD'}
CBB_ML = {'KXNCAAMBGAME', 'KXNCAAMBML'}
def ncaab_limited(d):
    if d['sport'] != 'cbb': return True
    if d['market'] in CBB_ML: return d['ask'] >= 0.90
    if d['market'] == 'KXNCAAMBSPREAD': return d['ask'] >= 0.95
    return False
RULES = {
 'T1_ask93_nobad_1pg': dict(min_ask=0.93, mpg=1),
 'T2_ask93_nobad_2pg': dict(min_ask=0.93, mpg=2),
 'T3_ask93_nobad_3pg': dict(min_ask=0.93, mpg=3),
 'T4_ask90_nobad_2pg': dict(min_ask=0.90, mpg=2),
 'T5_ask93_nobad_2pg_ncaablimit': dict(min_ask=0.93, mpg=2, ncaab_limit=True),
 'T6_ask95_nobad_2pg': dict(min_ask=0.95, mpg=2),
 'T7_ask93_nobad_2pg_noCBB': dict(min_ask=0.93, mpg=2, no_cbb=True),
}
def pool(slate, r):
    v=[]
    for d in L:
        if d['slate_date']!=slate: continue
        if d['ask'] < r['min_ask'] or d['ask'] > 0.995: continue
        if d['market'] in BAD: continue
        if d.get('placed_in_game') is True: continue
        if r.get('no_cbb') and d['sport']=='cbb': continue
        if r.get('ncaab_limit') and not ncaab_limited(d): continue
        v.append(d)
    g=collections.defaultdict(list)
    for d in v: g[game_key(d['ticker'])].append(d)
    out=[]
    for k,xs in g.items():
        xs.sort(key=lambda d:-d['ask']); out += xs[:r['mpg']]
    out.sort(key=lambda d:-d['ask'])
    return out
rep={}
for name,r in RULES.items():
    rep[name]={}
    for w,f in W.items():
        slates=sorted(set(d['slate_date'] for d in L if f(d['slate_date'])))
        rep[name][w]={}
        for t in [3,5,10,20]:
            res=[]
            for s in slates:
                p=pool(s,r); legs=[]; m=1.0
                for d in p:
                    if m>=t: break
                    legs.append(d); m*=1/d['ask']
                if not legs: continue
                miss=sum(d['result']=='miss' for d in legs)
                res.append(dict(slate=s,n=len(legs),mult=round(m,2),won=miss==0,miss=miss,cbb=sum(d['sport']=='cbb' for d in legs)))
            n=len(res)
            rep[name][w][t]=dict(tickets=n,won=sum(x['won'] for x in res),avg_mult=round(sum(x['mult'] for x in res)/n,2) if n else 0,
                avg_legs=round(sum(x['n'] for x in res)/n,1) if n else 0,cbb_legs=sum(x['cbb'] for x in res),
                pnl_2p50=round(sum((2.5*x['mult'] if x['won'] else 0)-2.5 for x in res),2),detail=res)
        print(name,w,' | '.join(f"{t}x:{o['won']}/{o['tickets']} avg{o['avg_mult']}x legs{o['avg_legs']} cbb{o['cbb_legs']} pnl${o['pnl_2p50']}" for t,o in rep[name][w].items()))
json.dump(rep, open('research/data_arch/ticket_strategy_backtest_v2.json','w'), indent=1)
