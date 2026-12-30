import json, collections, glob, os
from datetime import datetime, timezone, timedelta
ROOT='/workspace/master-betting'
rows=[json.loads(l) for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()]
DAYS=('2026-12-27','2026-12-28','2026-12-29')
fills=[r for r in rows if r.get('event')=='combo_fill' and (r.get('ts_pt') or '')[:10] in DAYS]

def pt(s):
    try:
        t=datetime.fromisoformat(str(s).replace('Z','+00:00'))
        if t.tzinfo is None:
            if len(str(s))==10:  # date only -> treat as that date 00:00 PT
                t=t.replace(tzinfo=timezone(timedelta(hours=-8)))
            else:
                t=t.replace(tzinfo=timezone.utc)
        return t
    except Exception:
        return None

def path_of(r):
    pl=r.get('placer') or ''
    t=r.get('ticket') or r.get('tag') or ''
    if r.get('untracked') or t.startswith('untracked'):
        return 'untracked/manual (no placer receipt)'
    if 'fast_parlay_placer' in pl:
        if r.get('prob_floor_note') and 'v2' in str(r.get('prob_floor_note')):
            return 'fast_parlay_placer --leg-policy v2'
        if any(str(l.get('cal_source','')).startswith('v2') for l in r.get('legs') or []):
            return 'fast_parlay_placer --leg-policy v2'
        return 'fast_parlay_placer default (legacy)'
    return 'manual RFQ: '+pl

def floor_of(r):
    t=r.get('ticket') or ''
    if 'LIVE80' in t: return 0.80
    if 'LOCKS75' in t: return 0.75
    if 'ALT80' in t or 'EVE_85' in t: return 0.85 if 'EVE_85' in t else 0.80
    mf=r.get('model_floor')
    if isinstance(mf,(int,float)) and mf>0: return float(mf)
    return 0.90

# parent legs for topups without legs
by_ticker={}
for r in fills:
    if r.get('legs'):
        by_ticker.setdefault(r.get('ticker'), r['legs'])

out=[]
for r in fills:
    legs=r.get('legs') or by_ticker.get(r.get('ticker')) or []
    placed=pt(r.get('ts_pt'))
    n=len(legs)
    has=fresh=lt_floor=lt_ask=lt90=noask=0
    stale=0
    srcs=collections.Counter()
    floor=floor_of(r)
    for l in legs:
        mp=l.get('model_p')
        if mp is None: mp=l.get('p_cal')
        ask=l.get('side_ask')
        try: ask=float(ask) if ask is not None else None
        except: ask=None
        if ask is None: noask+=1
        if mp is None:
            continue
        mp=float(mp); has+=1
        g=pt(l.get('model_generated'))
        is_fresh=False
        if g is not None and placed is not None:
            age=(placed-g).total_seconds()/3600
            # fresh: generated within 24h before placement (allow small clock skew after)
            is_fresh = -1 <= age <= 24
        if is_fresh: fresh+=1
        else: stale+=1
        if mp < floor-1e-9: lt_floor+=1
        if mp < 0.90-1e-9: lt90+=1
        if ask is not None and mp < ask-1e-9: lt_ask+=1
        srcs[(l.get('model_source') or l.get('prob_source') or '?')[:50]]+=1
    out.append(dict(ts=r.get('ts_pt'), ticket=r.get('ticket') or r.get('tag'), path=path_of(r), placer=r.get('placer'),
        stake=r.get('stake'), n_legs=n, legs_from_parent=(not r.get('legs')), floor=floor,
        with_model=has, pct_model=round(100*has/n,1) if n else None,
        fresh=fresh, pct_fresh=round(100*fresh/n,1) if n else None, stale=stale,
        model_lt_floor=lt_floor, model_lt_90=lt90, model_lt_ask=lt_ask,
        audit=r.get('prebet_audit_verdict'), prob_floor_note=r.get('prob_floor_note'),
        sources=dict(srcs)))
json.dump(out, open(ROOT+'/research/audit/gb198_work/forensics_tickets.json','w'), indent=1)
for o in out:
    print(o['ts'][5:16], o['ticket'], '|', o['path'][:45], '| legs', o['n_legs'], 'floor', o['floor'], '| model%', o['pct_model'], 'fresh%', o['pct_fresh'], '| <floor', o['model_lt_floor'], '<.90', o['model_lt_90'], '<ask', o['model_lt_ask'], '| audit', o['audit'])
