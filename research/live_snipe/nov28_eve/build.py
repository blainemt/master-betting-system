import json, math, sys, collections
sys.path.insert(0,'tonight')
from spec_helpers import key
A=json.load(open('pool_all.json'))
DROP_PLAYERS={'Olamide Zaccheaus','Brenton Strange'}   # key teammates OUT (ATL WRs Branch/Dotson; JAX WR P.Washington) -> volume trending up
DROP_GAMES={'MIA @ CLE'}   # Mobley OUT, game model ignores injuries
def ok(c):
    if c['player'] in DROP_PLAYERS or c['game'] in DROP_GAMES: return False
    if c['game']=='IND @ CHI' and c['market']=='TOTAL': return False  # Giddey DTD
    fee=0.07*c['ask_now']*(1-c['ask_now'])
    return c['p']>=c['ask_now']+fee and c['p']-c['ask_now']<0.08
P=[c for c in A if ok(c)]
def slot(c): return (c['game'],c['market'],c.get('team') if c['market']=='TEAM_TOTAL' else '', key(c['player']) if c['kind']=='PROP' else '')
def sc(c): return math.log(1/c['ask_now'])/math.log(1/c['p'])
def build(target,pmin,per=2,used_pen=0.15,avoid=set(),maxpen=None):
    pool=[c for c in P if c['p']>=pmin and c['ticker'] not in avoid]
    pool.sort(key=lambda c:-(sc(c)-(used_pen if c['used_today'] else 0)))
    legs=[];pg=collections.Counter();slots=set();mk=set()
    for c in pool:
        if math.prod(l['ask_now'] for l in legs or [dict(ask_now=1)])<=1/target: break
        g=c['game']
        if pg[g]>=per or slot(c) in slots: continue
        m=(g,'SP' if c['market']=='SPREAD' else 'TT' if c['market'] in('TOTAL','TEAM_TOTAL') else 'P'+key(c['player']))
        if m in mk: continue
        legs.append(c);pg[g]+=1;slots.add(slot(c));mk.add(m)
    return legs
def summ(t,L):
    pa=math.prod(c['ask_now'] for c in L); mj=math.prod(c['p'] for c in L)
    print(t,'n',len(L),'posted',round(1/pa,1),'model_joint',f'{mj:.3%}','games',len({c['game'] for c in L}),'used',sum(c['used_today'] for c in L),'minp',round(min(c['p'] for c in L),3),dict(collections.Counter((c['sport'],c['kind']) for c in L)),'first',min(c['tip_pt'] for c in L)[5:16])
if __name__=='__main__':
    print('pool',len(P))
    tgt=float(sys.argv[1]); pmin=float(sys.argv[2]); tag=sys.argv[3]; pen=float(sys.argv[4]) if len(sys.argv)>4 else 0.15
    L=build(tgt,pmin,used_pen=pen); summ(tag,L)
    for c in sorted(L,key=lambda c:c['tip_pt']): print('  ',c['tip_pt'][5:16],c['game'],c['leg'][:58],c['ask_now'],round(c['p'],3),'U' if c['used_today'] else '')
    json.dump(L,open(f'legs_{tag}.json','w'),indent=1,default=str)
