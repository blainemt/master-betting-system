#!/usr/bin/env python3
"""Append only venue-final settlements. No scoring, look, or DB access."""
from collections import defaultdict, Counter
from datetime import timedelta
import json
from urllib.parse import urlencode
import capture as c


def classify(m, side, game_final):
    """Require venue finality; only binary score after official game finality."""
    settled = c.dt(m.get('settlement_ts'))
    if m.get('status') != 'finalized' or not settled or settled > c.now(): return None
    result = str(m.get('result') or '').lower()
    if result in ('yes','no'):
        if not game_final: return None
        return 'win' if result == side.lower() else 'loss'
    # Fractional fair-value settlement is a void. Do not guess DNP versus cancellation.
    if result in ('scalar','void','cancelled','canceled','push','dnp'):
        return {'scalar':'void_unclassified','void':'void_unclassified','cancelled':'cancelled','canceled':'cancelled','push':'push','dnp':'dnp'}[result]
    return None


def settled_markets(event):
    cursor = ''; out = []
    while True:
        q={'event_ticker':event,'status':'settled','limit':1000}
        if cursor: q['cursor']=cursor
        url=c.API+'/markets?'+urlencode(q); result=c.get(url)
        out += [(m,url) for m in result.get('markets',[])]
        nxt=result.get('cursor')
        if not nxt: return out
        if nxt==cursor: raise ValueError('repeated cursor')
        cursor=nxt


def grade_once():
    captures=c.read_jsonl(c.CAPTURES); done={g['capture_id'] for g in c.read_jsonl(c.GRADES)}
    pending=[r for r in captures if r['capture_id'] not in done and c.dt(r['start_utc']) < c.now()-timedelta(hours=1)]
    groups=defaultdict(list)
    for r in pending: groups[(r['sport'],r['slate'],r['event_id'],r['event_ticker'])].append(r)
    schedules={}; counts=Counter()
    for (sport,slate,eid,event), rows in groups.items():
        try:
            if (sport,slate) not in schedules: schedules[(sport,slate)]={x['id']:x for x in c.schedule(sport,slate)}
            game=schedules[(sport,slate)].get(eid,{})
            # No access to early resolved binary results while the game is in progress.
            if game.get('state')=='pre' or game.get('state')=='in': continue
            markets=settled_markets(event)
            by={m['ticker']:(m,url) for m,url in markets}; added=[]
            for r in rows:
                if r['ticker'] not in by: continue
                m,url=by[r['ticker']]; outcome=classify(m,r['side'],game.get('state')=='post' and game.get('completed',False))
                if outcome is None: continue
                grade={'capture_id':r['capture_id'],'outcome':outcome,'graded_at_utc':c.stamp(c.now()),
                       'settlement_utc':m['settlement_ts'],'grade_source':url,'venue_result':m.get('result'),
                       'settlement_value_dollars':m.get('settlement_value_dollars'),'expiration_value':m.get('expiration_value'),
                       'game_status':game.get('status'),'game_final':game.get('completed',False)}
                added.append(grade); counts[outcome]+=1
            c.append(c.GRADES,added)
        except Exception as e: print(f'{c.stamp(c.now())} grading source error {event}: {type(e).__name__}: {e}',flush=True)
    print(json.dumps({'grade_checked_utc':c.stamp(c.now()),'pending_count':len(pending),'recorded_count':sum(counts.values())}),flush=True)
    return dict(counts)

if __name__=='__main__': grade_once()
