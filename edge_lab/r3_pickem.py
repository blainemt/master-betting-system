"""R3 idea 3 coverage: Dabble legs with a same-strike Pinnacle quote (read-only)."""
import json, sqlite3, sys
from collections import defaultdict, Counter
from datetime import datetime
from pathlib import Path

DB = Path(__file__).resolve().parents[1]/'data/snapshots.db'


def implied(a):
    return 100/(a+100) if a > 0 else -a/(100-a)


def power_devig(po, pu):
    lo, hi = 0.5, 5.0
    for _ in range(80):
        k = (lo+hi)/2
        if po**k + pu**k > 1: lo = k
        else: hi = k
    k = (lo+hi)/2
    return po**k


def ts(s): return datetime.fromisoformat(s)


def legs(db=DB, threshold=.58, window_s=600):
    c = sqlite3.connect(f'file:{db}?mode=ro', uri=True)
    rows = c.execute("SELECT source,league,event_id,market,player,selection,line,price,fetched_at,slot FROM line_snapshot WHERE market LIKE 'PROP:%' AND source IN ('Dabble','Pinnacle') AND price IS NOT NULL").fetchall()
    caps = defaultdict(dict)  # (source,event,market,player,line,fetched)->{sel:price}
    for s, lg, e, m, p, sel, line, price, f, slot in rows:
        caps[s, lg, e, m, p, line, f, slot][sel] = price
    pin = defaultdict(list)
    for (s, lg, e, m, p, line, f, slot), q in caps.items():
        if s == 'Pinnacle' and {'over', 'under'} <= set(q): pin[lg, e, m, p, line].append((f, q))
    out = []; stats = Counter()
    for (s, lg, e, m, p, line, f, slot), q in caps.items():
        if s != 'Dabble': continue
        stats['dabble_legs'] += 1
        cands = [(abs((ts(pf)-ts(f)).total_seconds()), pf, pq) for pf, pq in pin.get((lg, e, m, p, line), [])]
        cands = [x for x in cands if x[0] <= window_s]
        if not cands: continue
        stats['same_strike'] += 1
        _, pf, pq = min(cands)
        po, pu = implied(pq['over']), implied(pq['under'])
        fo = power_devig(po, pu); fu = 1-fo
        side, fair = ('over', fo) if fo >= fu else ('under', fu)
        rec = dict(league=lg, event_id=e, market=m, player=p, line=line, slot=slot, dabble_fetched=f, pinnacle_fetched=pf, side=side, pinnacle_fair=fair, dabble_has_side=side in q, day=f[:10])
        out.append(rec)
        if fair >= threshold: stats['qualifying'] += 1
    return out, stats


if __name__ == '__main__':
    out, stats = legs()
    q = [r for r in out if r['pinnacle_fair'] >= .58]
    byday = Counter(r['day'] for r in q); byslot = Counter(r['slot'] for r in q)
    unique = {(r['event_id'], r['market'], r['player'], r['line'], r['side']) for r in q}
    res = dict(stats=dict(stats), qualifying_unique_legs=len(unique), by_day=dict(byday), by_slot=dict(byslot),
               fair_hist=dict(Counter(round(r['pinnacle_fair'], 2) for r in out)), markets=dict(Counter(r['market'] for r in q)),
               examples=sorted(q, key=lambda r: -r['pinnacle_fair'])[:15])
    print(json.dumps(res, indent=1, default=str))
