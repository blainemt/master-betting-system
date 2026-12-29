#!/usr/bin/env python3
"""chalk_capture: READ-ONLY daily capture of 0.90+ pregame leg asks and their settled outcomes (Strategy Lab, Dec 1 2026).
PUBLIC UNAUTHENTICATED GETs ONLY (https://api.elections.kalshi.com/trade-api/v2/markets...). No keys, no orders, no RFQs, no combo creation, no DB access, no daemon: every mode runs once and exits.
Modes:
  snap    pull open markets of the series below; append every side with ask in [LO, HI] whose occurrence_datetime is within the next MAXH hours (one row per ticker/side/hour-bucket) to data/snap_<PT date>.jsonl.gz
  settle  for every captured ticker whose occurrence_datetime is > 6h past, GET the market once more and append result + settlement_value_dollars to data/settled.jsonl (rows already settled are skipped)
  report  join snaps and settled rows; per sport/market-type hit-rate vs ask (h = sum(y)/sum(ask)), game-clustered bootstrap CI, IDEA-56 line (date_min/date_max/n_days/n_games, n_days<14 = TOO SHORT); prints only
Options: --out DIR (default: ./data next to this file; use /tmp/x for tests)   --horizon H (report: snapshot nearest to H hours before occurrence; default 5 = about S-2h since occurrence = start + 3h)
Daily run order (PT):  snap hourly 08:00-23:00 (or at least at 10:00, 14:00, 18:00)  ->  settle once at 06:00  ->  report once at 06:30.  See README.md."""
import os, sys, json, gzip, time, math, argparse, urllib.request, urllib.error, collections, random
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo
BASE = 'https://api.elections.kalshi.com/trade-api/v2'; PT = ZoneInfo('America/Los_Angeles'); HERE = os.path.dirname(os.path.abspath(__file__))
SERIES = [f'KX{lg}{t}' for lg in ('NBA', 'NHL', 'NFL', 'NCAAMB') for t in ('GAME', 'SPREAD', 'TOTAL')] + ['KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNBAPRA', 'KXNBASTL', 'KXNBABLK', 'KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL', 'KXNHLSAVE']
LO, HI, MAXH = 0.88, 0.995, 16.0
def get(path):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'User-Agent': 'chalk-capture/1 (read-only research)'}), timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(2 + 2 * k); continue
            if e.code == 404: return None
            raise
        except Exception: time.sleep(1 + k)
    return None
def sport_of(t):
    s = t.split('-')[0]
    for a, b in (('KXNCAAMB', 'CBB'), ('KXNBA', 'NBA'), ('KXNHL', 'NHL'), ('KXNFL', 'NFL')):
        if s.startswith(a): return b
    return 'OTHER'
def mtype_of(t):
    s = t.split('-')[0]
    for k in ('GAME', 'SPREAD', 'TOTAL'):
        if s.endswith(k): return k
    return 'PROP'
def now(): return datetime.now(timezone.utc)
def pdate(): return datetime.now(PT).strftime('%Y-%m-%d')
def pdt(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
def readgz(p):
    if not os.path.exists(p): return []
    with gzip.open(p, 'rt') as f: return [json.loads(l) for l in f if l.strip()]
def snap_files(out): return sorted(os.path.join(out, f) for f in os.listdir(out) if f.startswith('snap_') and f.endswith('.jsonl.gz')) if os.path.isdir(out) else []
def do_snap(out):
    os.makedirs(out, exist_ok=True); t0 = now(); seen_p = os.path.join(out, 'seen_buckets.json'); seen = set(json.load(open(seen_p))) if os.path.exists(seen_p) else set(); rows = []; calls = 0
    for ser in SERIES:
        cur = ''
        while True:
            j = get(f'/markets?series_ticker={ser}&status=open&limit=1000' + (f'&cursor={cur}' if cur else '')); calls += 1; time.sleep(0.12)
            if not j: break
            for m in j.get('markets', []):
                try: occ = pdt(m['occurrence_datetime'])
                except Exception: continue
                hrs = (occ - t0).total_seconds() / 3600
                if not (0 < hrs <= MAXH): continue
                for side in ('yes', 'no'):
                    a = float(m.get(f'{side}_ask_dollars') or 0); b = float(m.get(f'{side}_bid_dollars') or 0)
                    if not (LO <= a <= HI): continue
                    key = f"{m['ticker']}|{side}|{int(hrs)}"
                    if key in seen: continue
                    seen.add(key)
                    rows.append(dict(fetch_ts=t0.isoformat(), pt_date=pdate(), sport=sport_of(m['ticker']), mtype=mtype_of(m['ticker']), ticker=m['ticker'], event=m['event_ticker'], side=side, ask=a, bid=b, spread=round(a - b, 4),
                                     ask_size=float(m.get(f'{side}_ask_size_fp') or 0), vol24=float(m.get('volume_24h_fp') or 0), occ=m['occurrence_datetime'], hours_to_occ=round(hrs, 3), strike=m.get('floor_strike'), title=m.get('yes_sub_title')))
            cur = j.get('cursor') or ''
            if not cur: break
    if rows:
        with gzip.open(os.path.join(out, f'snap_{pdate()}.jsonl.gz'), 'at') as f:
            for r in rows: f.write(json.dumps(r) + '\n')
        json.dump(sorted(seen), open(seen_p, 'w'))
    print(json.dumps(dict(mode='snap', calls=calls, new_rows=len(rows), by_sport=dict(collections.Counter(r['sport'] for r in rows)), ts=t0.isoformat())))
def do_settle(out):
    os.makedirs(out, exist_ok=True); sp = os.path.join(out, 'settled.jsonl'); done = set()
    if os.path.exists(sp):
        for l in open(sp):
            if l.strip(): done.add(json.loads(l)['ticker'])
    todo = {}
    for f in snap_files(out):
        for r in readgz(f):
            if r['ticker'] in done or r['ticker'] in todo: continue
            if (now() - pdt(r['occ'])).total_seconds() > 6 * 3600: todo[r['ticker']] = r['occ']
    n = 0; pend = 0
    with open(sp, 'a') as f:
        for t in todo:
            j = get(f'/markets/{t}'); time.sleep(0.1)
            m = (j or {}).get('market')
            if not m: continue
            if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no', 'scalar'):
                f.write(json.dumps(dict(ticker=t, result=m['result'], settlement_value_dollars=m.get('settlement_value_dollars'), status=m['status'], fetch_ts=now().isoformat())) + '\n'); n += 1
            else: pend += 1
    print(json.dumps(dict(mode='settle', candidates=len(todo), settled_now=n, still_pending=pend)))
def do_report(out, horizon):
    S = {}
    for l in open(os.path.join(out, 'settled.jsonl')) if os.path.exists(os.path.join(out, 'settled.jsonl')) else []:
        if l.strip(): r = json.loads(l); S[r['ticker']] = r
    best = {}
    for f in snap_files(out):
        for r in readgz(f):
            k = (r['ticker'], r['side'])
            if r['ticker'] not in S: continue   # S is keyed by ticker string; k is (ticker, side) (fix Dec 3 2026, Data Guardian)
            if k not in best or abs(r['hours_to_occ'] - horizon) < abs(best[k]['hours_to_occ'] - horizon): best[k] = r
    rows = []
    for (t, side), r in best.items():
        s = S[t]; v = 1.0 if s['result'] == 'yes' else 0.0 if s['result'] == 'no' else float(s.get('settlement_value_dollars') or 0)
        y = v if side == 'yes' else 1 - v
        gm = r['event'].split('-')[1] if '-' in r['event'] else r['event']
        rows.append(dict(sport=r['sport'], mtype=r['mtype'], day=r['occ'][:10], game=r['sport'] + ':' + gm, a=r['ask'], y=y, binary=s['result'] in ('yes', 'no'), spread=r['spread']))
    def stat(sub, B=1000):
        if len(sub) < 30: return dict(n=len(sub), note='fewer than 30 legs')
        g = collections.defaultdict(lambda: [0.0, 0.0])
        for r in sub: g[r['game']][0] += r['y']; g[r['game']][1] += r['a']
        Y = [v[0] for v in g.values()]; A = [v[1] for v in g.values()]; rng = random.Random(1); hs = []
        for _ in range(B):
            ix = [rng.randrange(len(Y)) for _ in Y]; hs.append(sum(Y[i] for i in ix) / sum(A[i] for i in ix))
        hs.sort(); days = sorted({r['day'] for r in sub})
        return dict(n_legs=len(sub), n_games=len(g), date_min=days[0], date_max=days[-1], n_days=len(days), too_short=len(days) < 14, mean_ask=round(sum(r['a'] for r in sub) / len(sub), 4), hit=round(sum(r['y'] for r in sub) / len(sub), 4),
                    h=round(sum(Y) / sum(A), 4), h_ci95=[round(hs[int(.025 * B)], 4), round(hs[int(.975 * B) - 1], 4)], scalar_rate=round(1 - sum(r['binary'] for r in sub) / len(sub), 4))
    # Spread split per Strategy Lab Exp 192 (Dec 4 2026, Data Guardian): all-spread buckets mix wide dead-book asks and are NOT for decisions.
    BANDS = [('spread_le_0.02', lambda x: x <= 0.02), ('spread_0.02_0.05', lambda x: 0.02 < x <= 0.05), ('spread_gt_0.05', lambda x: x > 0.05)]
    def allsp(sub):
        d = stat(sub); d['not_for_decisions'] = 'mixes wide-spread dead-book asks; use spread bands'; return d
    res = {'horizon_hours_before_occurrence': horizon, 'ALL_090plus': allsp([r for r in rows if r['a'] >= 0.90])}
    for bn, bf in BANDS:
        res[f'ALL_090plus_{bn}'] = stat([r for r in rows if r['a'] >= 0.90 and bf(r['spread'])])
    for sp in sorted({r['sport'] for r in rows}):
        res[f'{sp}_090plus'] = allsp([r for r in rows if r['sport'] == sp and r['a'] >= 0.90])
        for bn, bf in BANDS:
            res[f'{sp}_090plus_{bn}'] = stat([r for r in rows if r['sport'] == sp and r['a'] >= 0.90 and bf(r['spread'])])
    print(json.dumps(res, indent=1))
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('mode', choices=['snap', 'settle', 'report']); ap.add_argument('--out', default=os.path.join(HERE, 'data')); ap.add_argument('--horizon', type=float, default=5.0); a = ap.parse_args()
    {'snap': lambda: do_snap(a.out), 'settle': lambda: do_settle(a.out), 'report': lambda: do_report(a.out, a.horizon)}[a.mode]()
