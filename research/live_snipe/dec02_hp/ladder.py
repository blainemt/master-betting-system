"""Per-player threshold ladder (Blaine 6:29-6:30 PM PT Dec 2). For every (game, player, market series) gather ALL alt thresholds on both sides
(YES floors, NO on higher lines, flip_no included) and keep ONE leg: the highest probability under the corrected policy
(NBA YES 0.973*ask, NBA NO ask-0.015, NHL NO ask-0.015) that has a real price: spread <= 3c, displayed ask size >= MIN_SIZE, model agrees (model_p >= policy p),
clean injury status, and passes the standing price guard (no NBA YES >= 0.95, no YES < 0.25). Target is 0.85; if nothing reaches it the best below-target leg is kept and flagged."""
import sys,os
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import guards
TARGET=0.85; MAX_SPREAD=0.03; MIN_SIZE=10.0
CLEAN_OFF={None,'','not listed','Available','n/a'}; CLEAN_ESPN={None,'','not listed','Active','n/a'}; CLEAN_FC={None,'','Not listed','Available','n/a'}
def policy_p(leg):
    a=float(leg['ask']); side=leg.get('side','yes'); lg=leg.get('lg') or leg.get('sport')
    if lg=='nba': return a*0.973 if side=='yes' else a-0.015
    if lg=='nhl': return a-0.105 if (side=='no' and a>=0.90) else a-0.015   # Model Researcher R4 002c96813: NHL points NO at ask>=0.90 hit ~10.5pp under ask
    return a
def clean(leg): return (leg.get('off_status') in CLEAN_OFF and leg.get('espn_status') in CLEAN_ESPN and leg.get('snap_status') in CLEAN_ESPN and leg.get('fc_status') in CLEAN_FC and leg.get('status') in (None,'active'))
def real_price(leg,min_size=MIN_SIZE):
    """(ok, reason)"""
    bid=leg.get('bid'); ask=leg['ask']
    if not bid or ask-bid>MAX_SPREAD+1e-9: return False,'spread>3c'
    sz=leg.get('ask_size')
    if sz is None or float(sz)<min_size: return False,f'ask size {sz}<{min_size}'
    return True,''
def eligible(leg,min_size=MIN_SIZE):
    lg=leg.get('lg') or leg.get('sport')
    if lg=='nhl' and leg.get('side','yes')=='yes': return False,'NHL YES excluded'
    if not clean(leg): return False,'Q/O/D/DTD or not clean'
    ok,why=guards.price_ok(dict(leg,sport=lg),log_dir='/tmp')   # bypass override never applies in the ladder
    if not ok and 'FORCED' not in why: return False,why
    ok,why=real_price(leg,min_size)
    if not ok: return False,why
    p=policy_p(leg)
    if leg.get('model_p') is None or leg['model_p']<p: return False,'model below policy p'
    return True,''
def group_key(l): return (l.get('lg') or l.get('sport'),l['game'],l.get('player') or l.get('leg'),l.get('ser') or l.get('market'))
def pick(legs,min_size=MIN_SIZE):
    """legs: pool legs of ONE (game,player,series) ladder. returns chosen leg copy (tag 'ladder', policy p, hit_target flag) or None"""
    best=None
    for l in legs:
        ok,_=eligible(l,min_size)
        if not ok: continue
        p=policy_p(l)
        if best is None or (p,l['model_p'])>(best[0],best[1]['model_p']): best=(p,l)
    if best is None: return None
    p,l=best
    return dict(l,ladder_p=p,ladder_hit_target=p>=TARGET,ladder_n=len(legs),tag=l.get('tag') or ('flip_no' if (l.get('side')=='no' and (l.get('yes_ask') or 1)<=0.25) else 'ladder'))
def reduce(legs,min_size=MIN_SIZE):
    """one leg per (lg,game,player,series); non-prop legs (no player) pass through. returns (kept, stats)"""
    if legs and not any('ask_size' in l for l in legs):
        print('LADDER skipped: pool.json has no ask_size (rebuild pool.py)'); return list(legs)
    groups={}
    for l in legs: groups.setdefault(group_key(l),[]).append(l)
    out=[];ch=0
    for k,g in groups.items():
        c=pick(g,min_size)
        if c: out.append(c)
    return out
def changed_vs_legacy(legs,legacy_pick,min_size=MIN_SIZE):
    """players/markets where ladder choice differs from legacy_pick(group)->leg. returns list of (key, legacy_ticker, ladder_ticker)"""
    groups={}
    for l in legs: groups.setdefault(group_key(l),[]).append(l)
    res=[]
    for k,g in groups.items():
        a=pick(g,min_size); b=legacy_pick(g)
        if a and (b is None or a['t']!=b['t']): res.append((k,(b or {}).get('t'),a['t']))
    return res
