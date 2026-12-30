import json, collections
from datetime import datetime, timezone, timedelta
ROOT='/workspace/master-betting'
rows=[json.loads(l) for l in open(ROOT+'/data/real_kalshi_combos.jsonl') if l.strip()]
DAYS=('2026-12-27','2026-12-28','2026-12-29')
fills=[r for r in rows if r.get('event')=='combo_fill' and (r.get('ts_pt') or '')[:10] in DAYS]
by_ticker={}
for r in fills:
    if r.get('legs'): by_ticker.setdefault(r.get('ticker'), r['legs'])
PT=timezone(timedelta(hours=-8))
def pt(s):
    try:
        s=str(s); t=datetime.fromisoformat(s.replace('Z','+00:00'))
        if t.tzinfo is None: t=t.replace(tzinfo=PT if len(s)==10 else timezone.utc)
        return t
    except Exception: return None
def path_of(r):
    pl=r.get('placer') or ''
    t=r.get('ticket') or r.get('tag') or ''
    if r.get('untracked') or t.startswith('untracked'): return 'untracked (no placer receipt)'
    if 'fast_parlay_placer' in pl:
        if any(str(l.get('cal_source','')).startswith('v2') for l in r.get('legs') or []) or 'v2' in str(r.get('prob_floor_note')):
            return 'fast_parlay_placer --leg-policy v2'
        return 'fast_parlay_placer default (legacy)'
    for k in ('rinser','retry','dec29_pm','nbanhl','live80','dec29_live'):
        if k in pl: return 'manual RFQ '+k.replace('dec29_','')
    return 'manual RFQ '+pl
def floor_of(r):
    t=r.get('ticket') or ''
    if 'LIVE80' in t: return 0.80
    if 'LOCKS75' in t: return 0.75
    if 'ALT80' in t or 'EVE_85' in t: return 0.80 if 'ALT80' in t else 0.85
    return 0.90
agg=collections.defaultdict(collections.Counter)
tickets=collections.defaultdict(list)
detail=[]
for r in fills:
    p=path_of(r); a=agg[p]
    legs=r.get('legs') or by_ticker.get(r.get('ticker')) or []
    placed=pt(r.get('ts_pt')); floor=floor_of(r)
    a['fills']+=1; tickets[p].append(r.get('ticket'))
    if not legs:
        a['fills_without_legs']+=1; continue
    tf=0
    for l in legs:
        a['legs']+=1
        mp=l.get('model_p')
        ask=l.get('side_ask')
        try: ask=float(ask) if ask is not None else None
        except: ask=None
        reasons=[]
        if mp is None:
            a['no_model']+=1; reasons.append('no_model_p')
        else:
            mp=float(mp); a['with_model']+=1
            g=pt(l.get('model_generated'))
            fresh = g is not None and placed is not None and -1 <= (placed-g).total_seconds()/3600 <= 24
            if fresh: a['fresh']+=1
            else: a['stale_or_undated']+=1; reasons.append('stale_or_undated_model')
            if str(l.get('cal_source','')).startswith('v2'): a['v2_market_anchored']+=1
            if mp < floor-1e-9: a['model_lt_floor']+=1; reasons.append('model_below_floor')
            if mp < 0.90-1e-9: a['model_lt_90']+=1
            if ask is not None and mp < ask-1e-9: a['model_lt_ask']+=1; reasons.append('model_below_ask')
        if ask is not None and ask < floor-1e-9: a['ask_lt_floor']+=1
        if not reasons: a['passes_model_gate']+=1; tf+=1
    a['tickets_all_legs_pass'] += int(tf==len(legs))
    detail.append(dict(ticket=r.get('ticket'), path=p, ts=r.get('ts_pt'), legs=len(legs), pass_legs=tf, floor=floor, stake=r.get('stake')))
for p,a in agg.items():
    L=max(a['legs'],1)
    print('\n##',p)
    print(' fills',a['fills'],'legs',a['legs'],'| with model_p',a['with_model'],f"({100*a['with_model']/L:.1f}%)",'| fresh model_p',a['fresh'],f"({100*a['fresh']/L:.1f}%)",'| stale/undated',a['stale_or_undated'])
    print(' model<floor',a['model_lt_floor'],'| model<0.90',a['model_lt_90'],'| model<side_ask',a['model_lt_ask'],'| side_ask<floor',a['ask_lt_floor'],'| v2 market-anchored',a['v2_market_anchored'])
    print(' legs passing full model gate',a['passes_model_gate'],f"({100*a['passes_model_gate']/L:.1f}%)",'| fills where every leg passes',a['tickets_all_legs_pass'],'of',a['fills'])
json.dump(detail, open(ROOT+'/research/audit/gb198_work/path_detail.json','w'), indent=1)
