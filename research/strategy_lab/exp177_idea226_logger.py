#!/usr/bin/env python3
"""Exp 177 / IDEA-226 FROZEN forward logger. Run ONCE per cycle (no daemon). READ-ONLY on data/real_kalshi_combos.jsonl; public unauthenticated GETs only to https://api.elections.kalshi.com/trade-api/v2/markets (no key, no RFQ, no order).
Logs, append-only to exp177_idea226_forward_log.jsonl, for every spread NO receipt leg (CBB KXNCAAMBSPREAD primary; NBA KXNBASPREAD and NFL KXNFLSPREAD for V-226a) on receipts with PT date >= 2026-12-04:
  type=leg    ticket, ticker, event, sport, night, ts_pt, ask (Exp 157 v2 ask_of, NO rule), cal_p, cal_use
  type=class  ticker, favourite flag (dog / fav / UNCLASSIFIED*), source, main margin, distance, taken at first log of the ticker, BEFORE any result exists
  type=outcome ticker, result (yes/no) once Kalshi shows finalized/settled
Favourite rule (frozen, see exp177_FORWARD_SPEC_idea226.md): public GET of the event's spread ladder at log time; rungs with status active, yes_bid > 0, yes_ask < 1, ask - bid <= 0.10; rung '<TEAM><k>' = TEAM wins by over k - 0.5; put both teams on one margin axis (A = alphabetically first code: A rung at +(k-.5) with P = yes mid, B rung at -(k-.5) with P = 1 - yes mid); main margin m* = linear interpolation where P crosses .5; favourite = A if m* > 0 else B. If it does not bracket .5: favourite = team with the higher mid in the event's GAME (moneyline) market (two-sided); else UNCLASSIFIED. If now >= occurrence_datetime - 3h (about tip) the leg is UNCLASSIFIED_late. A NO leg on the favourite's rung is 'fav', on the other team's rung 'dog'."""
import os, re, json, time, datetime, importlib.util, urllib.request, urllib.parse
R = '/workspace/master-betting'; SD = f'{R}/research/strategy_lab'
LOG = os.environ.get('F177_LOG', f'{SD}/exp177_idea226_forward_log.jsonl'); START = os.environ.get('F177_START', '2026-12-04')
SER = {'KXNCAAMBSPREAD': 'CBB', 'KXNBASPREAD': 'NBA', 'KXNFLSPREAD': 'NFL'}
spec = importlib.util.spec_from_file_location('v2', f'{SD}/exp157_floor_tier_score_v2.py'); v2 = importlib.util.module_from_spec(spec); spec.loader.exec_module(v2)
BASE = 'https://api.elections.kalshi.com/trade-api/v2'
def get(path):
    for k in range(3):
        try: return json.load(urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=30))
        except Exception: time.sleep(1 + k)
    return None
def f(x):
    try: return float(x)
    except Exception: return None
def interp(t, p):
    z = sorted(zip(t, p))
    for i in range(len(z) - 1):
        (t0, p0), (t1, p1) = z[i], z[i + 1]
        if (p0 - .5) * (p1 - .5) <= 0 and p0 != p1: return t0 + (p0 - .5) / (p0 - p1) * (t1 - t0)
    return None
def two_sided(m, maxspread):
    b, a = f(m.get('yes_bid_dollars')), f(m.get('yes_ask_dollars'))
    return (b, a) if (b is not None and a is not None and b > 0 and a < 1 and a >= b and a - b <= maxspread and m.get('status') == 'active') else None
def classify(ticker):
    ser, ev = ticker.split('-')[0], '-'.join(ticker.split('-')[:2]); code = ticker.split('-')[2]
    m_ = re.match(r'^(.*?)(\d+)$', code); team = m_.group(1); out = dict(type='class', ticker=ticker, event=ev, team=team, taken_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))
    j = get(f'/markets?event_ticker={ev}&limit=300')
    if j is None: return None   # network failure: retry next run
    ms = j.get('markets', [])
    occ = None
    for m in ms:
        if m.get('occurrence_datetime'): occ = datetime.datetime.fromisoformat(m['occurrence_datetime'].replace('Z', '+00:00')); break
    if occ is None or datetime.datetime.now(datetime.timezone.utc) >= occ - datetime.timedelta(hours=3): return out | dict(cls='UNCLASSIFIED_late', source=None)
    pts = []
    for m in ms:
        ts = two_sided(m, .10)
        if not ts: continue
        c = m['ticker'].split('-')[2]; mm = re.match(r'^(.*?)(\d+)$', c)
        if mm: pts.append((mm.group(1), float(mm.group(2)), (ts[0] + ts[1]) / 2))
    teams = sorted({p[0] for p in pts})
    fav = main = None; src = None
    if len(teams) == 2:
        A = teams[0]; t = [(k - .5) if tm == A else -(k - .5) for tm, k, _ in pts]; p = [mid if tm == A else 1 - mid for tm, k, mid in pts]
        main = interp(t, p)
        if main is not None: fav = A if main > 0 else teams[1]; src = 'spread'
    if fav is None:
        g = get(f"/markets?event_ticker={ev.replace(ser, ser.replace('SPREAD', 'GAME'))}&limit=10")
        if g is None: return None
        mids = [(m['ticker'].split('-')[2], (f(m['yes_bid_dollars']) + f(m['yes_ask_dollars'])) / 2) for m in g.get('markets', []) if two_sided(m, .10)]
        if len(mids) == 2 and mids[0][1] != mids[1][1]: fav = max(mids, key=lambda x: x[1])[0]; src = 'ml'
    if fav is None: return out | dict(cls='UNCLASSIFIED', source=None)
    k = float(m_.group(2)); thr = None
    if main is not None:
        A = teams[0]; thr = (k - .5) if team == A else -(k - .5)
    return out | dict(cls='fav' if team == fav else 'dog', source=src, fav_team=fav, main_margin=None if main is None else round(main, 3), dist=None if main is None else round(abs(thr - main), 3))
prev = []
if os.path.exists(LOG): prev = [json.loads(l) for l in open(LOG)]
seen_leg = {(d['ticket'], d['ticker']) for d in prev if d['type'] == 'leg'}; seen_cls = {d['ticker'] for d in prev if d['type'] == 'class'}; seen_out = {d['ticker'] for d in prev if d['type'] == 'outcome'}
tk = lambda r: r.get('ticker') or r.get('market_ticker')
cur = {}
for line in open(f'{R}/data/real_kalshi_combos.jsonl'):
    r = json.loads(line)
    if r.get('legs') and str(r.get('ts_pt') or r.get('placed_at') or '')[:10] >= START: cur[tk(r)] = r
new = []
for k, r in cur.items():
    for l in r['legs']:
        t = l.get('ticker') or ''; s = t.split('-')[0]
        if s in SER and l.get('side') == 'no' and (k, t) not in seen_leg:
            new.append(dict(type='leg', ticket=k, tag=r.get('tag'), ticker=t, event='-'.join(t.split('-')[:2]), sport=SER[s], night=str(r.get('ts_pt') or r.get('placed_at'))[:10], ts_pt=r.get('ts_pt') or r.get('placed_at'),
                            ask=v2.ask_of(l), cal_p=l.get('cal_p'), cal_use=l.get('cal_use'), logged_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds')))
tick = sorted({d['ticker'] for d in prev + new if d['type'] == 'leg'})
for t in tick:
    if t not in seen_cls:
        c = classify(t)
        if c: new.append(c); seen_cls.add(t)
pend = [t for t in tick if t not in seen_out]
for i in range(0, len(pend), 40):
    j = get('/markets?limit=100&tickers=' + ','.join(pend[i:i + 40]))
    for m in (j or {}).get('markets', []):
        if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no') and m['ticker'] not in seen_out:
            new.append(dict(type='outcome', ticker=m['ticker'], result=m['result'], seen_pt=datetime.datetime.now().astimezone().isoformat(timespec='seconds'))); seen_out.add(m['ticker'])
if new:
    with open(LOG, 'a') as fh:
        for d in new: fh.write(json.dumps(d) + '\n')
print(f'receipts >= {START}: {len(cur)}; new lines: {len(new)} (leg {sum(d["type"]=="leg" for d in new)}, class {sum(d["type"]=="class" for d in new)}, outcome {sum(d["type"]=="outcome" for d in new)}); distinct spread-NO legs logged: {len(tick)}')
