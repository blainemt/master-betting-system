#!/usr/bin/env python3
"""Sweep 2 analyzer per prereg_2026-12-01_sweep2_leggrade.md. Reads scratch copy only."""
import json, math, random, collections
ROOT="/workspace/master-betting"
D=json.load(open('/workspace/scratch/market_scout_2026-12-01/sweep2_legs.json'))
S1=json.load(open(ROOT+'/research/market_scout/sweep1_results.json'))
plus={r['ticker']:r for r in S1['combos']['plus_ticket_rows']}
def sport(s):
    for k,v in [('KXNCAAF','NCAAF'),('KXNCAAMB','NCAAB'),('KXNCAAWB','NCAAW'),('KXNCAAB','NCAAB'),('KXNBA','NBA'),('KXNFL','NFL'),('KXNHL','NHL'),('KXMLB','MLB')]:
        if s.startswith(k): return v
    return 'soccer/other'
def game_key(event, series=None):
    # Locked in prereg_2026-12-01_sweep2_L3_gamekey_addendum.md
    s = series if series is not None else event.split('-')[0]
    gk = event.split('-')[1] if '-' in event else event
    return (sport(s), gk)
def ltype(s):
    if 'TEAMTOTAL' in s: return 'team_total'
    if 'SPREAD' in s: return 'spread'
    if 'TOTAL' in s: return 'total'
    if s.endswith('GAME') or 'GAME' in s and not any(x in s for x in ['PTS','REB','AST']): return 'ML'
    if 'BTTS' in s: return 'other'
    return 'player_prop'
def fee1(p): return math.ceil(round(0.07*p*(1-p)*100,9))/100
legs=[]; series=collections.Counter()
for r in D:
    if r.get('err'): continue
    for L in r['legs']:
        s=L['leg'].split('-')[0]; series[s]+=1
        res=L['result']; side=L['side']
        if res in ('yes','no'): hit=1 if res==side else 0; kind='binary'
        elif res=='scalar' or (L.get('settle') not in (None,'','0.0000','1.0000')): hit=None; kind='scalar'
        else: hit=None; kind='unsettled'
        legs.append(dict(combo=r['combo'],ts=r['ts'],event=L['event'],series=s,sport=sport(s),type=ltype(s),side=side,hit=hit,kind=kind,ask=L['ask']))
out={'n_combos':sum(1 for r in D if not r.get('err')),'n_combo_err':sum(1 for r in D if r.get('err')),'n_legs':len(legs),
     'kind':collections.Counter(l['kind'] for l in legs),'with_ask':sum(1 for l in legs if l['ask'] is not None),'top_series':series.most_common(40)}
# build unique by (leg ticker, side) with earliest ask
uniq={}
idx=0
for r in sorted([r for r in D if not r.get('err')], key=lambda x:x['ts']):
    for L in r['legs']:
        k=(L['leg'],L['side'])
        if k in uniq: continue
        s=L['leg'].split('-')[0]; res=L['result']
        hit=(1 if res==L['side'] else 0) if res in ('yes','no') else None
        uniq[k]=dict(leg=L['leg'],event=L['event'],sport=sport(s),type=ltype(s),hit=hit,ask=L['ask'],ts=r['ts'])
U=[u for u in uniq.values() if u['hit'] is not None and u['ask'] is not None]
out['n_unique_legs']=len(uniq); out['n_unique_graded_priced']=len(U)
buckets=[(0,.70,'<0.70'),(.70,.85,'0.70-0.85'),(.85,.93,'0.85-0.93'),(.93,.97,'0.93-0.97'),(.97,1.01,'>=0.97')]
def bk(p):
    for a,b,n in buckets:
        if a<=p<b: return n
def boot(rows, B=2000, seed=20261201):
    rng=random.Random(seed); g=collections.defaultdict(list)
    for x in rows: g[x['event']].append(x)
    keys=list(g); vals=[]
    for _ in range(B):
        sm=0; n=0; a=0
        for k in (rng.choice(keys) for _ in keys):
            for x in g[k]: sm+=x['hit']; a+=x['ask']; n+=1
        vals.append((sm-a)/n)
    vals.sort(); return vals[int(.025*B)], vals[int(.975*B)]
def cell(rows):
    n=len(rows); h=sum(x['hit'] for x in rows)/n; a=sum(x['ask'] for x in rows)/n
    roi=sum((x['hit']-x['ask']-fee1(x['ask']))/(x['ask']+fee1(x['ask'])) for x in rows)/n
    lo,hi=boot(rows) if len(set(x['event'] for x in rows))>1 else (None,None)
    half=sorted(rows,key=lambda x:x['ts']); m=n//2
    hd=[(sum(x['hit'] for x in hh)-sum(x['ask'] for x in hh))/len(hh) if hh else None for hh in (half[:m],half[m:])]
    return dict(n=n,events=len(set(x['event'] for x in rows)),hit=round(h,4),mean_ask=round(a,4),diff=round(h-a,4),ci=[lo and round(lo,4),hi and round(hi,4)],halves=[d and round(d,4) for d in hd],roi_1c_after_fee=round(roi,4))
L1={}
for t in sorted(set(u['type'] for u in U)):
    for _,_,b in buckets:
        rows=[u for u in U if u['type']==t and bk(u['ask'])==b]
        if rows: L1[f'{t}|{b}']=cell(rows)
    L1[f'{t}|ALL']=cell([u for u in U if u['type']==t])
for sp in sorted(set(u['sport'] for u in U)):
    rows=[u for u in U if u['sport']==sp]
    L1[f'sport:{sp}|ALL']=cell(rows)
    for t in sorted(set(u['type'] for u in rows)):
        rr=[u for u in rows if u['type']==t]
        if len(rr)>=30: L1[f'sport:{sp}|{t}']=cell(rr)
L1['ALL']=cell(U)
out['L1']=L1
# L2/L3 on 40+ tickets (per-ticket legs, not deduped)
L2=[]; obs=0; exp=0.0; sims=[]
rng=random.Random(20261201)
games_all=[]
for r in D:
    if r.get('err') or r['combo'] not in plus: continue
    lg=[dict(type=ltype(L['leg'].split('-')[0]),event=L['event'],hit=(1 if L['result']==L['side'] else 0) if L['result'] in ('yes','no') else None,ask=L['ask']) for L in r['legs']]
    miss=[x for x in lg if x['hit']==0]
    L2.append(dict(combo=r['combo'],n_legs=len(lg),n_graded=sum(1 for x in lg if x['hit'] is not None),n_miss=len(miss),miss_types=dict(collections.Counter(x['type'] for x in miss)),leg_types=dict(collections.Counter(x['type'] for x in lg)),exp_miss_at_ask=round(sum(1-x['ask'] for x in lg if x['ask'] is not None and x['hit'] is not None),3),n_priced=sum(1 for x in lg if x['ask'] is not None)))
    g=collections.defaultdict(list)
    for x in lg:
        if x['hit'] is not None and x['ask'] is not None: g[x['event']].append(x)
    for ev,xs in g.items():
        if len(xs)<2: continue
        games_all.append(xs)
        obs+= 1 if sum(1-x['hit'] for x in xs)>=2 else 0
        q=[1-x['ask'] for x in xs]
        p0=math.prod(1-qq for qq in q); p1=sum(qq*math.prod(1-q2 for j,q2 in enumerate(q) if j!=i) for i,qq in enumerate(q))
        exp+=1-p0-p1
for _ in range(5000):
    c=0
    for xs in games_all:
        m=sum(1 for x in xs if rng.random()<1-x['ask'])
        c+= m>=2
    sims.append(c)
p=sum(1 for c in sims if c>=obs)/len(sims)
out['L2_40plus']=L2
tot_miss=collections.Counter(); tot_legs=collections.Counter()
for t in L2:
    tot_miss.update(t['miss_types']); tot_legs.update(t['leg_types'])
out['L2_summary']=dict(tickets=len(L2),miss_by_type=tot_miss,legs_by_type=tot_legs,median_misses=sorted(t['n_miss'] for t in L2)[len(L2)//2] if L2 else None,total_miss=sum(t['n_miss'] for t in L2),total_exp_miss_at_ask=round(sum(t['exp_miss_at_ask'] for t in L2),2))
out['L3']=dict(games=len(games_all),obs_games_2plus_miss=obs,exp_independent=round(exp,2),ratio=round(obs/exp,3) if exp else None,p_ge_obs=p)
# L4 sanity: ticket leg-product vs sweep1 prod_ask
rat=[]
for r in D:
    if r.get('err'): continue
    asks=[L['ask'] for L in r['legs']]
    p1=plus.get(r['combo'],{}).get('prod_ask')
    if p1 and asks and all(a is not None for a in asks): rat.append(math.prod(asks)/p1)
rat.sort(); out['L4']=dict(n=len(rat),median_ratio=rat[len(rat)//2] if rat else None)
# --- prereg addendum 2026-12-01: game-level L3, D, all-hit, L1 game-cluster CI ---
# Original L3 (event grouping, 40+ per-ticket) is left in out["L3"] unchanged.

def l3_count(ticket_rows, keyfn, seed=20261201, B=5000):
    """Original L3 statistic: count of multi-leg groups with >=2 misses vs Poisson-binomial exp."""
    obs=0; exp=0.0; groups=[]
    for r in ticket_rows:
        g=collections.defaultdict(list)
        for L in r['legs']:
            if L['result'] not in ('yes','no') or L['ask'] is None or not (0 < L['ask'] < 1):
                continue
            hit=1 if L['result']==L['side'] else 0
            g[keyfn(L)].append(dict(hit=hit, ask=L['ask']))
        for ev,xs in g.items():
            if len(xs)<2: continue
            groups.append(xs)
            obs += 1 if sum(1-x['hit'] for x in xs)>=2 else 0
            q=[1-x['ask'] for x in xs]
            p0=math.prod(1-qq for qq in q)
            p1=sum(qq*math.prod(1-q2 for j,q2 in enumerate(q) if j!=i) for i,qq in enumerate(q))
            exp+=1-p0-p1
    rng=random.Random(seed)
    sims=[]
    for _ in range(B):
        c=0
        for xs in groups:
            m=sum(1 for x in xs if rng.random()<1-x['ask'])
            c+= m>=2
        sims.append(c)
    p=sum(1 for c in sims if c>=obs)/len(sims) if sims else None
    return dict(groups=len(groups), obs_groups_2plus_miss=obs, exp_independent=round(exp,2),
                ratio=round(obs/exp,3) if exp else None, p_ge_obs=p)

plus_rows=[r for r in D if not r.get('err') and r['combo'] in plus]
out['L3_event_40plus']=out['L3']  # alias of the original
out['L3_game_40plus']=l3_count(plus_rows, keyfn=lambda L: game_key(L['event']))
# also event-level recomputed with the same helper (sanity: should match original L3)
out['L3_event_40plus_recheck']=l3_count(plus_rows, keyfn=lambda L: L['event'])

def unique_rows(ticket_rows, ask_scope='first_in_scope'):
    """Unique (leg, side) with binary result and ask in (0,1). Earliest ask in this ticket set."""
    uniq={}
    for r in sorted(ticket_rows, key=lambda x:x['ts']):
        for L in r['legs']:
            if L['result'] not in ('yes','no') or L['ask'] is None or not (0 < L['ask'] < 1):
                continue
            k=(L['leg'], L['side'])
            if k in uniq: continue
            s=L['leg'].split('-')[0]
            uniq[k]=dict(leg=L['leg'], side=L['side'], event=L['event'], sport=sport(s),
                         game=game_key(L['event'], s), hit=1 if L['result']==L['side'] else 0,
                         miss=0 if L['result']==L['side'] else 1, ask=L['ask'])
    return list(uniq.values())

def dispersion(rows, group_field, seed=20261201, B=1000):
    g=collections.defaultdict(list)
    for x in rows:
        g[x[group_field]].append(x)
    g={k:v for k,v in g.items() if len(v)>=2}
    if not g:
        return dict(groups=0, legs=0, D=None, null_95=None, p=None, mean_shift=None, n_sim_ge=0, B=B)
    keys=sorted(g, key=lambda k: str(k))
    misses=[]; qs_raw=[]; membership=[]
    for k in keys:
        for x in g[k]:
            misses.append(x['miss']); qs_raw.append(1-x['ask']); membership.append(k)
    shift=(sum(misses)/len(misses)) - (sum(qs_raw)/len(qs_raw))
    qs=[min(1-1e-4, max(1e-4, q+shift)) for q in qs_raw]
    by=collections.defaultdict(list)
    for k,m,q in zip(membership, misses, qs):
        by[k].append((m,q))
    M=[]; E=[]; V=[]; group_qs=[]
    for k in keys:
        xs=by[k]
        M.append(sum(m for m,_ in xs))
        E.append(sum(q for _,q in xs))
        V.append(sum(q*(1-q) for _,q in xs))
        group_qs.append([q for _,q in xs])
    den=sum(V)
    Dobs=(sum((m-e)**2 for m,e in zip(M,E))/den) if den else None
    rng=__import__('numpy').random.default_rng(seed)
    sims=[]
    Earr=__import__('numpy').asarray(E, dtype=float)
    for _ in range(B):
        m=__import__('numpy').array([(rng.random(len(qs_g)) < __import__('numpy').asarray(qs_g)).sum() for qs_g in group_qs], dtype=float)
        sims.append(float(((m-Earr)**2).sum()/den))
    import numpy as _np
    sims=_np.asarray(sims)
    lo,hi=_np.percentile(sims, [2.5, 97.5])
    n_ge=int((sims>=Dobs).sum())
    p=n_ge/B
    return dict(groups=len(keys), legs=len(misses), D=round(Dobs,3),
                null_95=[round(float(lo),3), round(float(hi),3)],
                p=round(p,4), p_lt_0_001=(p<0.001), n_sim_ge=n_ge, B=B,
                mean_shift=round(shift,4))

all_rows=unique_rows([r for r in D if not r.get('err')])
plus_u=unique_rows(plus_rows)
sports_sorted=sorted(set(x['sport'] for x in all_rows))

Dtab={}
Dtab['all_event']=dispersion(all_rows, 'event')
Dtab['all_game']=dispersion(all_rows, 'game')
for sp in sports_sorted:
    sub=[x for x in all_rows if x['sport']==sp]
    d=dispersion(sub, 'game')
    if d['groups']>=20 or sp in ('NBA','NFL','NCAAF','NHL'):
        Dtab[f'sport:{sp}_game']=d
        Dtab[f'sport:{sp}_event']=dispersion(sub, 'event')
Dtab['plus40_event']=dispersion(plus_u, 'event')
Dtab['plus40_game']=dispersion(plus_u, 'game')
for sp in sports_sorted:
    sub=[x for x in plus_u if x['sport']==sp]
    d=dispersion(sub, 'game')
    if d['groups']>=5:
        Dtab[f'plus40_sport:{sp}_game']=d
out['D']=Dtab

def allhit_legsets(ticket_rows, keyfn):
    """Per (ticket, group) with >=2 priced graded legs: all-hit vs product of asks."""
    n=0; obs=0; exp=0.0
    for r in ticket_rows:
        g=collections.defaultdict(list)
        for L in r['legs']:
            if L['result'] not in ('yes','no') or L['ask'] is None or not (0 < L['ask'] < 1):
                continue
            hit=1 if L['result']==L['side'] else 0
            g[keyfn(L)].append(dict(hit=hit, ask=L['ask']))
        for ev,xs in g.items():
            if len(xs)<2: continue
            n+=1
            obs += 1 if all(x['hit'] for x in xs) else 0
            exp += math.prod(x['ask'] for x in xs)
    return dict(legsets=n, all_hit=obs, exp_product=round(exp,1),
                ratio=round(obs/exp,3) if exp else None)
all_tickets=[r for r in D if not r.get('err')]
out['allhit']=dict(
    all_tickets_game=allhit_legsets(all_tickets, lambda L: game_key(L['event'])),
    all_tickets_event=allhit_legsets(all_tickets, lambda L: L['event']),
    plus40_game=allhit_legsets(plus_rows, lambda L: game_key(L['event'])),
    plus40_event=allhit_legsets(plus_rows, lambda L: L['event']),
)

# L1 robustness: same cells, game-clustered bootstrap
def boot_game(rows, B=2000, seed=20261201):
    rng=random.Random(seed); g=collections.defaultdict(list)
    for x in rows:
        gk=game_key(x['event'], x['leg'].split('-')[0] if 'leg' in x else x['event'].split('-')[0])
        # U rows have sport/event but may not have 'leg' as series; use event
        g[gk].append(x)
    keys=list(g); vals=[]
    for _ in range(B):
        sm=0; n=0; a=0
        for k in (rng.choice(keys) for _ in keys):
            for x in g[k]: sm+=x['hit']; a+=x['ask']; n+=1
        vals.append((sm-a)/n)
    vals.sort(); return vals[int(.025*B)], vals[int(.975*B)]

# U entries have event and sport; add game via event
def game_ci(rows):
    if len(set(game_key(x['event']) for x in rows))<=1:
        return [None, None]
    lo,hi=boot_game(rows)
    return [round(lo,4), round(hi,4)]

flips=[]
L1g={}
for name,cellv in L1.items():
    # rebuild the same row sets
    pass

# Rebuild L1 row sets the same way as the original cells and compare CIs
def rows_for(name):
    if name=='ALL':
        return U
    if name.startswith('sport:') and name.endswith('|ALL'):
        sp=name.split(':',1)[1].split('|',1)[0]
        return [u for u in U if u['sport']==sp]
    if name.startswith('sport:'):
        rest=name.split(':',1)[1]; sp,t=rest.split('|',1)
        return [u for u in U if u['sport']==sp and u['type']==t]
    typ,b=name.split('|',1)
    if b=='ALL':
        return [u for u in U if u['type']==typ]
    return [u for u in U if u['type']==typ and bk(u['ask'])==b]

for name,cellv in L1.items():
    rows=rows_for(name)
    ci_g=game_ci(rows)
    L1g[name]=dict(n=cellv['n'], diff=cellv['diff'], ci_event=cellv['ci'], ci_game=ci_g)
    def excludes0(ci):
        if not ci or ci[0] is None or ci[1] is None: return False
        return ci[1]<0 or ci[0]>0
    ev=excludes0(cellv['ci']); gv=excludes0(ci_g)
    if cellv['n']>=50 and ev!=gv:
        flips.append(dict(cell=name, n=cellv['n'], diff=cellv['diff'], ci_event=cellv['ci'], ci_game=ci_g,
                          event_excludes0=ev, game_excludes0=gv))
out['L1_game_cluster_ci_flips']=flips
out['L1_game_cluster_ci']={k:v for k,v in L1g.items() if k in ('ALL','ML|0.70-0.85','sport:NFL|player_prop','total|0.85-0.93','player_prop|>=0.97','sport:NBA|ALL','sport:NBA|player_prop') or k in {f['cell'] for f in flips}}

json.dump(out, open(ROOT+'/research/market_scout/sweep2_results.json','w'), indent=1, default=str)
print('L3 original', out['L3'])
print('L3 event recheck', out['L3_event_40plus_recheck'])
print('L3 game 40+', out['L3_game_40plus'])
print('D')
for k,v in Dtab.items():
    print(' ', k, v)
print('allhit', json.dumps(out['allhit'], indent=2))
print('L1 CI flips', flips)
print('L1 game ci subset', json.dumps(out['L1_game_cluster_ci'], indent=2, default=str))
for k,v in L1.items(): print(k, v)
