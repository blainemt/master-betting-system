"""Counterfactual ticket arrangement over the legs actually played Dec 3-8 2026.
Read-only research; no orders. Run: python3 arrange.py [--json out.json]"""
import collections,math,json,sys,statistics
from pool import load
from feats import mkt_type,sport
T=load()
# drop the 2-leg mistake ticket (not a parlay attempt)
T=[t for t in T if t['tag']!='QDa']
def mult(legs): return math.prod(1/max(l['ask'],0.01) for l in legs)
def pool_for(day):
    P={}
    for t in T:
        if t['day']!=day: continue
        for l in t['legs']:
            k=(l['ticker'],l['side'])
            if k not in P:
                l=dict(l); l['mt']=mkt_type(l); l['sp']=sport(l); l['cal']=l.get('cal_p') or l.get('p') or l['ask']; P[k]=l
    return P
def graded(P): return {k:l for k,l in P.items() if l['out'] in('hit','miss','void')}
def status(legs):
    m=sum(l['out']=='miss' for l in legs); o=sum(l['out']=='open' for l in legs)
    return m,o
# ---------- scores (ex-ante only) ----------
def s_ask(l,ctx): return l['ask']
def s_cal(l,ctx): return min(l['cal'],0.995)
def s_min(l,ctx): return min(l['ask'],l['cal'])
def cell(l): return (l['sp'],l['mt'],l['side'])
def s_cell(l,ctx):
    # shrunk training-day hit rate of the leg's cell, scaled by price; no lookahead (ctx built from earlier days)
    h,n=ctx['cells'].get(cell(l),(0,0)); prior=ctx['base']; k=20
    rate=(h+k*prior)/(n+k)
    return l['ask']*rate/prior
SCORES={'ask':s_ask,'cal':s_cal,'min':s_min,'cell':s_cell}
# ---------- builders ----------
def one_rung(legs,score):
    best={}
    for l in legs:
        g=l['grp']
        if g not in best or score(l)>score(best[g]): best[g]=l
    return list(best.values())
def fill(target,cands,ok=lambda l,cur:True):
    cur=[]
    for l in cands:
        if mult(cur)>=target: break
        if ok(l,cur): cur.append(l)
    return cur if mult(cur)>=target*0.95 else None
def build(rule,pool,targets,score,cap=99):
    legs=list(pool.values())
    rung = 'rung' in rule
    if rung: legs=one_rung(legs,score)
    if 'safe90' in rule: legs=[l for l in legs if l['ask']>=0.90]
    if 'cellf' in rule: legs=[l for l in legs if score(l)>=l['ask']*0.99]  # drop cells that ran below base
    legs.sort(key=score,reverse=True)
    out=[];uses=collections.Counter();game_owner={}
    order=sorted(range(len(targets)),key=lambda i:targets[i])
    tickets=[None]*len(targets)
    if rule.startswith('shared'):
        for i in order:
            tickets[i]=fill(targets[i],legs,lambda l,c:uses[l['ticker'],l['side']]<cap and l['grp'] not in {x['grp'] for x in c})
            for l in tickets[i] or []: uses[l['ticker'],l['side']]+=1
    elif rule.startswith('disjoint'):
        # each game owned by at most one ticket; smallest targets get the safest games
        for i in order:
            mine=set()
            def ok(l,c):
                g=l['game']
                if game_owner.get(g,i)!=i: return False
                return l['grp'] not in {x['grp'] for x in c}
            t=fill(targets[i],legs,ok)
            tickets[i]=t
            for l in t or []: game_owner[l['game']]=i
    elif rule.startswith('blocks'):
        # correlation-aware: whole games (all chosen legs of a game) go together, games disjoint across tickets
        games=collections.defaultdict(list)
        for l in legs: games[l['game']].append(l)
        gl=sorted(games.values(),key=lambda ls:-min(score(x) for x in ls))
        used=set()
        for i in order:
            cur=[]
            for ls in gl:
                if mult(cur)>=targets[i]: break
                if id(ls) in used: continue
                cur+=ls; used.add(id(ls))
            tickets[i]=cur if mult(cur)>=targets[i]*0.95 else None
            if tickets[i] is None:
                for ls in gl:
                    if any(x in cur for x in ls): used.discard(id(ls))
    elif rule.startswith('isolate'):
        # risk isolation: safe legs (score>=q) are shared by all but the biggest-target ticket; the biggest ticket absorbs the risky legs
        q=sorted([score(l) for l in legs])[len(legs)//3] if legs else 1
        safe=[l for l in legs if score(l)>=q]; risky=[l for l in legs if score(l)<q]
        big=order[-1]
        for i in order[:-1]:
            tickets[i]=fill(targets[i],safe,lambda l,c:uses[l['ticker'],l['side']]<cap and l['grp'] not in {x['grp'] for x in c})
            for l in tickets[i] or []: uses[l['ticker'],l['side']]+=1
        tickets[big]=fill(targets[big],risky+safe,lambda l,c:l['grp'] not in {x['grp'] for x in c})
    return tickets
def evaluate(tickets,stakes,fill_ratio):
    won=0;ret=0;closest=99;built=0;pend=0;miss_list=[]
    for t,s in zip(tickets,stakes):
        if t is None: ret+=s; continue  # not placed, stake kept
        built+=1;m,o=status(t);miss_list.append(m)
        closest=min(closest,m)
        if m==0 and o==0: won+=1; ret+=s*mult([l for l in t if l['out']!='void'])*fill_ratio
        elif m==0: pend+=1
    return dict(built=built,won=won,pending=pend,ret=round(ret,2),closest=closest,
                le1=sum(m<=1 for m in miss_list),mean_miss=round(statistics.mean(miss_list),2) if miss_list else None)
def oracle(pool,targets,cap=99):
    hits=[l for l in pool.values() if l['out']=='hit']
    hits.sort(key=lambda l:l['ask'])  # cheapest (biggest multiplier) first -> fewest legs
    allm=mult(hits)
    # disjoint all-hit tickets possible (greedy, smallest targets first)
    rem=list(hits); n=0
    for tg in sorted(targets):
        cur=[]
        while rem and mult(cur)<tg: cur.append(rem.pop(0))
        if mult(cur)>=tg: n+=1
        else: break
    return dict(hit_legs=len(hits),all_hit_mult=f"{allm:.3g}",disjoint_winners=n,shared_winners=len(targets) if allm>=max(targets) else 0)
def ctx_for(day,days):
    prev=[d for d in days if d<day]
    c=collections.defaultdict(lambda:[0,0]);h=n=0
    for d in prev:
        for l in graded(pool_for(d)).values():
            if l['out']=='void': continue
            c[cell(l)][0]+=l['out']=='hit'; c[cell(l)][1]+=1; h+=l['out']=='hit'; n+=1
    return dict(cells={k:tuple(v) for k,v in c.items()},base=(h/n if n else 0.82))
RULES=['shared','shared_rung','shared_cap3_rung','disjoint','disjoint_rung','blocks_rung','isolate_rung','shared_rung_safe90','disjoint_rung_safe90','shared_rung_cellf','disjoint_rung_cellf']
def run():
    days=sorted({t['day'] for t in T});res={}
    for d in days:
        tk=[t for t in T if t['day']==d]
        P=pool_for(d); G=graded(P)
        # Dec 8: use only tickets whose legs are mostly graded; pool = graded legs only
        targets=[mult(t['legs']) for t in tk]; stakes=[t['stake'] for t in tk]
        fr=statistics.median([t['payout']/(t['stake']*mult(t['legs'])) for t in tk if t['payout']])
        actual=[[P[(l['ticker'],l['side'])] for l in t['legs']] for t in tk]
        ctx=ctx_for(d,days)
        r={'n_tickets':len(tk),'staked':round(sum(stakes),2),'fill_ratio':round(fr,3),'pool':len(P),'graded':len(G),
           'oracle':oracle(G,targets),'actual':evaluate(actual,stakes,fr)}
        for sc in SCORES:
            if sc=='cell' and not ctx['cells']: continue
            for rule in RULES:
                if 'cellf' in rule and sc!='cell': continue
                capm=3 if 'cap3' in rule else 99
                tks=build(rule,G,targets,lambda l:SCORES[sc](l,ctx),capm)
                r[f'{rule}|{sc}']=evaluate(tks,stakes,fr)
        res[d]=r
    return res
if __name__=='__main__':
    res=run()
    for d,r in res.items():
        print('\n###',d,{k:r[k] for k in ('n_tickets','staked','fill_ratio','pool','graded')})
        print(' oracle',r['oracle']); print(' actual',r['actual'])
        for k,v in r.items():
            if '|' in k: print(f'  {k:32s}',v)
    if '--json' in sys.argv: json.dump(res,open(sys.argv[sys.argv.index('--json')+1],'w'),indent=1)
