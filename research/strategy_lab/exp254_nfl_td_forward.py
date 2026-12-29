#!/usr/bin/env python3
"""Exp 254 forward ledger: NFL anytime-TD NO legs (market-priced, no model). Spec exp253_SPEC_scout252.md. PAPER, public unauthenticated GETs only, no orders.
  python3 exp254_nfl_td_forward.py snap    append NO-side rows for open KXNFLTD markets with 0 < hours_to_occ <= 8 (run each cycle on NFL game days)
  python3 exp254_nfl_td_forward.py score   per ticker last pre-occurrence row; settles tickers >6h past occurrence by public GET; counts only until the one-shot look"""
import os, sys, json, time, hashlib, datetime, urllib.request, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
F = X.F; API = 'https://api.elections.kalshi.com'; FWD = os.path.join(H, 'exp254_forward'); ROWS = os.path.join(FWD, 'snaps.jsonl'); RES = os.path.join(FWD, 'results.jsonl')
def gj(path, tries=4):
    for a in range(tries):
        try:
            with urllib.request.urlopen(API + path, timeout=60) as r: return json.load(r)
        except Exception: time.sleep(2 * (a + 1))
def pdt(s): return datetime.datetime.fromisoformat(s.replace('Z', '+00:00'))
def snap():
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(datetime.timezone.utc); cur = None; n = 0; keep = []
    while True:
        j = gj('/trade-api/v2/markets?series_ticker=KXNFLTD&status=open&limit=1000' + (f'&cursor={cur}' if cur else '')); time.sleep(0.15)
        if not j: break
        for m in j.get('markets', []):
            n += 1; occ = m.get('occurrence_datetime') or m.get('expected_expiration_time')
            if not occ: continue
            h = (pdt(occ) - now).total_seconds() / 3600.0
            if not (0 < h <= 8): continue
            a, b = m.get('no_ask_dollars'), m.get('no_bid_dollars')
            if a is None or b is None: continue
            keep.append(dict(ticker=m['ticker'], event=m['event_ticker'], strike=m.get('floor_strike'), no_ask=float(a), no_bid=float(b), occ=occ, hours_to_occ=round(h, 3), fetched_at=now.isoformat(timespec='seconds'), side='no'))
        cur = j.get('cursor')
        if not cur: break
    with open(ROWS, 'a') as fh:
        for r in keep: r['entry_sha256'] = hashlib.sha256(json.dumps(r, sort_keys=True).encode()).hexdigest(); fh.write(json.dumps(r) + '\n')
    print(json.dumps(dict(ts=F.now_pt(), cmd='snap', markets_seen=n, rows_appended=len(keep))))
def score():
    os.makedirs(FWD, exist_ok=True); last = {}
    if os.path.exists(ROWS):
        for l in open(ROWS):
            r = json.loads(l)
            if pdt(r['fetched_at']) >= pdt(r['occ']): continue
            if r['ticker'] not in last or r['hours_to_occ'] < last[r['ticker']]['hours_to_occ']: last[r['ticker']] = r
    res = {}
    if os.path.exists(RES):
        for l in open(RES): j = json.loads(l); res[j['ticker']] = j['result']
    now = datetime.datetime.now(datetime.timezone.utc); need = [t for t, r in last.items() if t not in res and (now - pdt(r['occ'])).total_seconds() > 6 * 3600]; gets = 0
    for i in range(0, len(need), 40):
        j = gj('/trade-api/v2/markets?limit=200&tickers=' + ','.join(need[i:i + 40])); gets += 1
        for m in (j or {}).get('markets', []):
            if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): res[m['ticker']] = m['result']; open(RES, 'a').write(json.dumps(dict(ticker=m['ticker'], result=m['result'], fetched_at=F.now_pt())) + '\n')
    S = []
    for t, r in last.items():
        if t in res and .75 <= r['no_ask'] < .90 and not (0 >= r['no_bid']): S.append(dict(game=r['event'], legdate=pdt(r['occ']).astimezone(datetime.timezone(datetime.timedelta(hours=-8))).strftime('%Y-%m-%d'), ask=r['no_ask'], y=1.0 if res[t] == 'no' else 0.0))
    games = {x['game'] for x in S}; dates = {x['legdate'] for x in S}; trig = len(S) >= 150 and len(games) >= 25 and len(dates) >= 3; lf = os.path.join(FWD, 'LOOK.json')
    row = dict(ts=F.now_pt(), cmd='score', tickers_last_row=len(last), settled=len(res), public_GET=gets, band_n=len(S), games=len(games), dates=len(dates))
    if os.path.exists(lf): row['look'] = 'REFUSED: one-shot look already taken'
    elif not trig: row['look'] = f'REFUSED: look needs >= 150 NO legs ask .75-.90, >= 25 games, >= 3 game dates; have {len(S)}, {len(games)}, {len(dates)}. Counts only.'
    else:
        v = [X.e_leg(x['y'], x['ask']) for x in S]; m, cg = X.boot_mean(v, [x['game'] for x in S]); _, cd = X.boot_mean(v, [x['legdate'] for x in S])
        r = dict(n=len(S), games=len(games), dates=sorted(dates), hit=round(float(np.mean([x['y'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), e_c=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])]); r['verdict'] = 'NO-TD GUARD CONFIRMED (precaution)' if (cg[1] < 0) else 'NO-TD GUARD NOT CONFIRMED'
        json.dump(dict(taken_at=F.now_pt(), result=r), open(lf, 'w'), indent=1); row['look'] = 'TAKEN'; row['result'] = r
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    snap() if c == 'snap' else (score() if c == 'score' else print(__doc__))
