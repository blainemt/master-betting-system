"""When does Kalshi first list each market? (Blaine Nov 25: "many times kalshi lists the night before ... double check when the best times to check new lines are")
Uses the public API open_time of recently settled + open markets (one row per event). Output results/listing_times.json. Read-only."""
import json, collections, datetime as dt
from zoneinfo import ZoneInfo
from common_oe import get, HERE, parse
PT = ZoneInfo('America/Los_Angeles'); API = 'https://api.elections.kalshi.com/trade-api/v2'
SER = ['KXNFLTOTAL', 'KXNCAAFTOTAL', 'KXNFLGAME', 'KXNBAGAME', 'KXNBATOTAL', 'KXNBAPTS', 'KXNBAAST', 'KXNHLGAME', 'KXNHLTOTAL', 'KXNCAAMBGAME']
out = {}
for s in SER:
    ev = {}
    for st in ('settled', 'open'):
        cur = ''
        for _ in range(6):
            js = get(f'{API}/markets?series_ticker={s}&status={st}&limit=1000' + (f'&cursor={cur}' if cur else ''))
            for m in js.get('markets', []):
                e = m['event_ticker']; ot = m.get('open_time'); occ = m.get('occurrence_datetime') or m.get('expected_expiration_time')
                if ot and occ and (e not in ev or ot < ev[e][0]): ev[e] = (ot, occ)
            cur = js.get('cursor')
            if not cur or not js.get('markets'): break
    leads = []; hours = collections.Counter()
    for ot, occ in ev.values():
        o = parse(ot); leads.append((parse(occ) - o).total_seconds() / 3600); hours[o.astimezone(PT).strftime('%a %I %p')] += 1
    leads.sort()
    if leads:
        out[s] = dict(events=len(leads), median_hours_before_game=round(leads[len(leads) // 2], 1), p10=round(leads[len(leads) // 10], 1), p90=round(leads[9 * len(leads) // 10], 1),
                      top_listing_times_PT=hours.most_common(6))
    print(s, out.get(s))
json.dump(out, open(f'{HERE}/results/listing_times.json', 'w'), indent=1)
