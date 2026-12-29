"""flip_no: cheap YES legs (YES ask <= 0.25) on NBA starters, flipped to the NO side when OUR model says NO is >=85%.
Blaine 6:29 PM PT Dec 2 (Suggs 4+ reb at 25c sat at 1). The standing rule 'no YES under 25c' is unchanged (guards.price_ok); this only adds NO candidates, tag 'flip_no'.
NO side is priced with the probability policy: p_policy = NO ask - 0.015 (never raw cal_p), NO ask + NO fee from the pool leg (pool.py stores the NO ask/NO fee for side=='no')."""
CLEAN_OFF={None,'','not listed','Available','n/a'}; CLEAN_ESPN={None,'','not listed','Active','n/a'}; CLEAN_FC={None,'','Not listed','Available','n/a'}
YES_MAX=0.25; MIN_P=0.85; MIN_MINUTES=28.0; NO_ASK_MAX=0.97
def policy_p_no(no_ask): return no_ask-0.015
def yes_ask_of(leg):
    if leg.get('yes_ask') is not None: return float(leg['yes_ask'])
    return round(1.0-float(leg['bid']),4)   # leg['bid'] on a NO leg is the NO bid; YES ask = 1 - NO bid
def is_flip_no(leg,minutes=None):
    """(ok, reason). leg is a pool.json leg dict (side/ask/bid/model_p/lg/status fields)."""
    if leg.get('side')!='no': return False,'not a NO leg'
    if leg.get('lg')!='nba': return False,'flip is NBA starters only (no minutes feed for NHL)'
    ya=yes_ask_of(leg)
    if ya>YES_MAX+1e-9: return False,f'YES ask {ya:.2f}>0.25'
    if not leg.get('model_p') or leg['model_p']>=0.999: return False,'saturated/missing model p'
    if leg['model_p']<MIN_P: return False,f"model NO p {leg['model_p']:.3f}<0.85"
    if leg['ask']>NO_ASK_MAX: return False,'NO ask>0.97'
    pm=leg.get('proj_min') if leg.get('proj_min') is not None else minutes
    if pm is None or pm<MIN_MINUTES: return False,f'projected minutes {pm}<28 (not a stable starter)'
    if leg.get('off_status') not in CLEAN_OFF or leg.get('espn_status') not in CLEAN_ESPN or leg.get('snap_status') not in CLEAN_ESPN or leg.get('fc_status') not in CLEAN_FC:
        return False,'Q/O/D/DTD or not clean'
    if leg.get('status') not in (None,'active'): return False,'market not active'
    return True,''
def tag_flip_legs(legs,minutes_of=None):
    """returns the flip_no legs (copies) tagged with tag='flip_no', cal_use=policy p (NO ask-0.015), proj_min. minutes_of: callable(leg)->projected minutes."""
    out=[]
    for l in legs:
        m=minutes_of(l) if minutes_of else None
        ok,_=is_flip_no(l,m)
        if ok: out.append(dict(l,tag='flip_no',yes_ask=yes_ask_of(l),proj_min=l.get('proj_min',m),cal_use=policy_p_no(l['ask'])))
    return out
def minutes_lookup(forecast_players):
    """forecast_players: nba forecast['players'] dict -> callable(leg) using display name + team"""
    import re
    def n(s): return re.sub(r'[^a-z ]','',str(s).lower().replace(' jr.','').replace(' sr.','').replace(' iii','').replace(' iv','').replace(' ii','')).strip()
    idx={}
    for v in forecast_players.values(): idx[(n(v.get('display')),v.get('team'))]=v.get('projected_minutes')
    return lambda l: idx.get((n(l.get('player') or l.get('leg')),l.get('team')))
