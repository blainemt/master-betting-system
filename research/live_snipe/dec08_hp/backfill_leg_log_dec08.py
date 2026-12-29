"""Additive backfill of per-leg logging fields on the six Dec 8 wave tickets (FW1-3, FX1-3).
Targets: data/real_bets/dec08_{FW1,FW2,FW3,FX1}_6pm_wave_receipt.json, dec08_FX{2,3}_7pm_live_receipt.json,
and the placement rows (source dec08_hp/pp3.py) in data/real_kalshi_combos.jsonl.
Never overwrites an existing leg field. Offline: reads local pool snapshots only. Idempotent."""
import json, os, re, sys, datetime, collections
from datetime import datetime as dt
R = '/workspace/master-betting'; D = R + '/research/live_snipe/dec08_hp'
TAGS = ['FW1', 'FW2', 'FW3', 'FX1', 'FX2', 'FX3']
RECEIPTS = {t: R + '/data/real_bets/' + ('dec08_%s_6pm_wave_receipt.json' % t if t in ('FW1', 'FW2', 'FW3', 'FX1') else 'dec08_%s_7pm_live_receipt.json' % t) for t in TAGS}
JSONL = R + '/data/real_kalshi_combos.jsonl'
DRY = '--dry' in sys.argv

def mt(f): return datetime.datetime.fromtimestamp(os.path.getmtime(f)).astimezone().isoformat(timespec='seconds')
# side quotes from pool snapshots: (ticker, side) -> [(file, ts, side_ask, side_bid)]
SRC = collections.defaultdict(list)
for f in ['fw_pool.json', 'fw_pool_live.json', 'fw_pool_live2.json', 'fw_pool_live3.json', 'fw_pool_m.json']:
    p = json.load(open(D + '/' + f)); ts = p.get('ts') or mt(D + '/' + f)
    for l in p['legs']: SRC[(l['t'], l['side'])].append((f, ts, l['ask'], l['bid']))
CBB = collections.defaultdict(list)
for l in json.load(open(D + '/cbbpool.json')):
    CBB[(l['t'], l.get('bet_side') or l.get('side'))].append(l)
    for sd in ('yes', 'no'):
        if l.get(sd + '_bid') is not None: SRC[(l['t'], sd)].append(('cbbpool.json', l.get('ts_quote'), l.get(sd + '_ask'), l.get(sd + '_bid')))
for f in ['pool.json', 'pool_1351.json']:
    p = json.load(open(D + '/' + f)); ts = p['asks_refetched_pt']
    for l in p['legs']:
        for sd in ('yes', 'no'):
            if l.get(sd + '_bid') is not None: SRC[(l['t'], sd)].append((f, ts, l.get(sd + '_ask'), l.get(sd + '_bid')))
# accepted RFQ log rows (quote-time side ask), keyed by rfq id
QL = {}
for line in open(D + '/rfq_quotes.jsonl'):
    try: q = json.loads(line)
    except Exception: continue
    if q.get('accepted'): QL[q.get('rfq_id')] = {(l['ticker'], l['side']): l for l in q.get('legs', [])}

def P(ts): return dt.fromisoformat(ts) if ts else None

def yes_bid_bracket(ticker, ask, t_place):
    cs = [x for x in SRC.get((ticker, 'yes'), []) if x[1]]
    before = [x for x in cs if P(x[1]) <= t_place]; after = [x for x in cs if P(x[1]) > t_place]
    if not before or not after: return None, None
    nb = max(before, key=lambda x: P(x[1])); na = min(after, key=lambda x: P(x[1]))
    if nb[2] == ask and na[2] == ask and nb[3] is not None and nb[3] == na[3]:
        return nb[3], 'side bid %s in %s@%s (before) and %s@%s (after), side ask %s unchanged across placement' % (nb[3], nb[0], nb[1][11:19], na[0], na[1][11:19], ask)
    return None, None

def live_reason(l):
    if l.get('p_source') != 'live_ingame': return None
    m = re.search(r'\[(.*)\]\s*$', str(l.get('leg') or ''))
    return m.group(1) if m else None

def enrich(leg, rec):
    k = (leg['ticker'], leg['side']); src = str(leg.get('p_source') or '')
    add = {}; why = {}
    q = QL.get(rec.get('rfq'), {}).get(k)
    add['side_ask'] = leg['ask']
    why['side_ask'] = 'receipt leg ask (pool side ask)' + ('; matches accepted rfq_quotes.jsonl rfq %s side_ask' % rec['rfq'][:8] if q and q.get('side_ask') == leg['ask'] else '; NOT confirmed in rfq log')
    if leg['side'] == 'no':
        add['bid_at_place'] = round(1 - float(leg['ask']), 4)
        why['bid_at_place'] = 'YES bid = 1 - NO side ask (Kalshi identity; main-placer bid_at_place is the YES bid), from the recorded side ask'
    else:
        b, note = yes_bid_bracket(leg['ticker'], leg['ask'], P(rec['ts_pt']))
        add['bid_at_place'] = b
        why['bid_at_place'] = note or 'not recoverable: no pool snapshot of the YES bid at placement (snapshots before/after differ or missing)'
    if src.startswith('model'):
        if leg.get('sport') == 'cbb' and src == 'model':
            c = [x for x in CBB.get(k, []) if x.get('p_cal') == leg.get('p')]
            add['model_p'] = c[0]['model_p'] if c else None
            add['p_cal'] = leg.get('p')
            why['model_p'] = 'cbbpool.json raw model_p (same side; its p_cal equals receipt p)' if c else 'not recoverable'
            why['p_cal'] = 'receipt p (fwpool pre = cbbpool p_cal)'
        else:
            add['model_p'] = leg.get('p'); add['p_cal'] = None
            why['model_p'] = 'receipt p (fwpool pre = %s pmf)' % src.replace('model_rerun_', '')
            why['p_cal'] = 'none: rerun pmf p is uncalibrated'
    else:
        add['model_p'] = None; add['p_cal'] = None
        why['model_p'] = 'none at placement: leg labeled %s (receipt p null)' % src
        why['p_cal'] = 'none'
    add['model_floor'] = None
    why['model_floor'] = 'none: wave tickets had no construction model floor (GATE3 model-leg ask floor 0.78; market_fallback/live ask floor 0.85)'
    add['model_source'] = leg.get('p_source')
    add['live_state_reason'] = live_reason(leg)
    out = dict(leg); added = []
    for f, v in add.items():
        if f not in out:
            out[f] = v; added.append(f)
    if 'backfilled' not in out:
        out['backfilled'] = True
        out['backfill_sources'] = {f: why.get(f, 'receipt p_source' if f == 'model_source' else 'leg text [score/clock; cushion]' if f == 'live_state_reason' else '') for f in add}
        out['backfill_note'] = 'Bet Placer Dec 8 2026 logging backfill (additive; original fields unchanged)'
    return out

stats = collections.Counter()
def do_legs(rec, where):
    new = []
    for l in rec['legs']:
        e = enrich(l, rec); new.append(e)
        stats[(where, 'legs')] += 1
        for f in ('side_ask', 'bid_at_place', 'model_p', 'p_cal', 'live_state_reason'):
            if e.get(f) is not None: stats[(where, f)] += 1
    rec = dict(rec); rec['legs'] = new
    return rec

for t in TAGS:
    f = RECEIPTS[t]; s = open(f).read(); r = json.loads(s)
    r2 = do_legs(r, t + ':receipt')
    if not DRY: open(f, 'w').write(json.dumps(r2, indent=1, default=str))
lines = open(JSONL).read().split('\n')
oids = {json.load(open(RECEIPTS[t]))['order_id']: t for t in TAGS}
for i, line in enumerate(lines):
    if not line.strip(): continue
    r = json.loads(line)
    if r.get('order_id') in oids and r.get('source') == 'dec08_hp/pp3.py' and r.get('placer'):
        r2 = do_legs(r, oids[r['order_id']] + ':jsonl')
        lines[i] = json.dumps(r2, default=str)
if not DRY: open(JSONL, 'w').write('\n'.join(lines))
for k in sorted(stats): print(k, stats[k])
