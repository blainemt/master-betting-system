#!/usr/bin/env python3
"""Exp 131 FROZEN forward-grade script: NHL player-points YES legs, quoted Dec 2 - Dec 9 2026 (game dates 26DEC02..26DEC09 in the ticker).  PAPER FLAG ONLY - never feeds construction.
PUBLIC UNAUTHENTICATED GETs ONLY to https://api.elections.kalshi.com/trade-api/v2/markets.  No keys, no orders, no RFQs, no DB, no daemon: every mode runs once and exits.
Modes:  snap    GET open KXNHLPTS markets; append every market with 0 < hours_to_occurrence <= 16 (YES ask/bid/size, no price filter) to <out>/snap_<PT date>.jsonl.gz
        grade   GET each snapped ticker whose occurrence is >6h past; append result (yes/no) to <out>/graded.jsonl (voids/unsettled kept out and counted)
        report  THE ONE LOOK.  Run once, after all Dec 2-9 games are graded (earliest Dec 10 2026 06:00 PT).  Prints and writes <out>/report.json.
Frozen rules (see exp131_nhl_points_yes_forward_spec.md): quoted leg = last snapshot of a ticker with hours_to_occurrence >= 3.25 (start = occurrence - 3h, so >= 15 min before start);
  primary set = YES ask in [0.50, 0.94]; secondary set = every ask (descriptive); r = y - ask - 0.07*ask*(1-ask); cluster = event_ticker (one game); bootstrap B=10000 seed 20261202;
  FLAG iff mean(r) < -0.03 AND upper 95% game-clustered CI bound < 0.  IDEA-56 line printed; n_days < 14 => TOO SHORT (always true for this 8-day window: a FLAG is a paper flag, not a verdict).
Run:  python3 exp131_nhl_points_yes_forward.py snap|grade|report [--out DIR]"""
import os, sys, json, gzip, time, argparse, urllib.request, urllib.error, collections, re
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
import numpy as np
BASE = 'https://api.elections.kalshi.com/trade-api/v2'; PT = ZoneInfo('America/Los_Angeles'); HERE = os.path.dirname(os.path.abspath(__file__))
SERIES = 'KXNHLPTS'; MAXH = 16.0; MIN_H_TO_OCC = 3.25; LO, HI = 0.50, 0.94; B = 10000; SEED = 20261202; THRESH = -0.03
DATES = {f'26DEC0{d}' for d in range(2, 10)}
def get(path):
    for k in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'User-Agent': 'exp131-nhl-pts-forward/1 (read-only research)'}), timeout=30) as r: return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429: time.sleep(2 + 2 * k); continue
            if e.code == 404: return None
            raise
        except Exception: time.sleep(1 + k)
    return None
def now(): return datetime.now(timezone.utc)
def pdt(s): return datetime.fromisoformat(s.replace('Z', '+00:00'))
def readgz(p):
    if not os.path.exists(p): return []
    with gzip.open(p, 'rt') as f: return [json.loads(l) for l in f if l.strip()]
def snap_files(out): return sorted(os.path.join(out, f) for f in os.listdir(out) if f.startswith('snap_') and f.endswith('.jsonl.gz')) if os.path.isdir(out) else []
def gdate(ticker): m = re.match(r'KXNHLPTS-(\d\d[A-Z]{3}\d\d)', ticker); return m.group(1) if m else None
def do_snap(out):
    os.makedirs(out, exist_ok=True); t0 = now(); rows = []; cur = ''; calls = 0
    while True:
        j = get(f'/markets?series_ticker={SERIES}&status=open&limit=1000' + (f'&cursor={cur}' if cur else '')); calls += 1; time.sleep(0.15)
        if not j: break
        for m in j.get('markets', []):
            try: occ = pdt(m['occurrence_datetime'])
            except Exception: continue
            hrs = (occ - t0).total_seconds() / 3600
            if not (0 < hrs <= MAXH): continue
            rows.append(dict(fetch_ts=t0.isoformat(), ticker=m['ticker'], event=m['event_ticker'], yes_ask=float(m.get('yes_ask_dollars') or 0), yes_bid=float(m.get('yes_bid_dollars') or 0),
                             ask_size=float(m.get('yes_ask_size_fp') or 0), occ=m['occurrence_datetime'], hours_to_occ=round(hrs, 3), strike=m.get('floor_strike')))
        cur = j.get('cursor') or ''
        if not cur: break
    if rows:
        with gzip.open(os.path.join(out, f"snap_{datetime.now(PT).strftime('%Y-%m-%d')}.jsonl.gz"), 'at') as f:
            for r in rows: f.write(json.dumps(r) + '\n')
    print(json.dumps(dict(mode='snap', calls=calls, rows=len(rows), tickers=len({r['ticker'] for r in rows}), ts=t0.isoformat())))
def do_grade(out):
    gp = os.path.join(out, 'graded.jsonl'); done = set()
    if os.path.exists(gp):
        for l in open(gp):
            if l.strip(): done.add(json.loads(l)['ticker'])
    todo = {}
    for f in snap_files(out):
        for r in readgz(f):
            if r['ticker'] not in done and r['ticker'] not in todo and (now() - pdt(r['occ'])).total_seconds() > 6 * 3600: todo[r['ticker']] = r['occ']
    n = pend = 0
    with open(gp, 'a') as fo:
        for t in sorted(todo):
            j = get(f'/markets/{t}'); time.sleep(0.12); m = (j or {}).get('market')
            if not m or m.get('result') not in ('yes', 'no'): pend += 1; continue
            fo.write(json.dumps(dict(ticker=t, result=m['result'], settle_value=m.get('settlement_value_dollars'), occ=todo[t], graded_ts=now().isoformat())) + '\n'); n += 1
    print(json.dumps(dict(mode='grade', graded_new=n, still_unsettled_or_void=pend, to_check=len(todo))))
def boot(vals, clusters, B=B, seed=SEED):
    rng = np.random.default_rng(seed); u = {c: i for i, c in enumerate(sorted(set(clusters)))}; idx = np.array([u[c] for c in clusters])
    s = np.bincount(idx, weights=vals, minlength=len(u)); n = np.bincount(idx, minlength=len(u)).astype(float)
    pick = rng.integers(0, len(u), (B, len(u))); bm = s[pick].sum(1) / n[pick].sum(1)
    return float(s.sum() / n.sum()), [float(x) for x in np.percentile(bm, [2.5, 97.5])]
def holdout(days, games):
    d = sorted(set(days)); return dict(date_min=d[0] if d else None, date_max=d[-1] if d else None, n_days=len(d), n_games=len(set(games)), too_short=len(d) < 14)
def do_report(out):
    gr = {}
    gp = os.path.join(out, 'graded.jsonl')
    if os.path.exists(gp):
        for l in open(gp):
            if l.strip(): x = json.loads(l); gr[x['ticker']] = 1 if x['result'] == 'yes' else 0
    last = {}
    for f in snap_files(out):
        for r in readgz(f):
            if gdate(r['ticker']) not in DATES or r['hours_to_occ'] < MIN_H_TO_OCC or not (0 < r['yes_ask'] < 1): continue
            if r['ticker'] not in last or r['fetch_ts'] > last[r['ticker']]['fetch_ts']: last[r['ticker']] = r
    rows = [dict(ticker=t, event=r['event'], ask=r['yes_ask'], y=gr[t], day=gdate(t)) for t, r in last.items() if t in gr]
    res = dict(window='game dates 26DEC02..26DEC09', quoted_tickers=len(last), graded=len(rows), quoted_not_graded_or_void=len(last) - len(rows), generated=now().isoformat())
    for lab, lo, hi in (('primary_ask_050_094', LO, HI), ('secondary_all_asks', 0.0, 1.0)):
        S = [r for r in rows if lo <= r['ask'] <= hi]
        if len(S) < 20: res[lab] = dict(n=len(S), note='too few legs'); continue
        r_ = np.array([x['y'] - x['ask'] - 0.07 * x['ask'] * (1 - x['ask']) for x in S]); m, ci = boot(r_, [x['event'] for x in S])
        verdict = 'FLAG' if (m < THRESH and ci[1] < 0) else ('LEANS-NEGATIVE-NOT-FLAGGED' if m < THRESH else 'NO FLAG')
        res[lab] = dict(n=len(S), mean_ask=round(float(np.mean([x['ask'] for x in S])), 4), hit=round(float(np.mean([x['y'] for x in S])), 4), mean_r=round(m, 4), ci95_game_cluster=[round(c, 4) for c in ci], rule=f'mean_r < {THRESH} AND CI upper < 0', verdict=verdict,
                        idea56=holdout([x['day'] for x in S], [x['event'] for x in S]))
        if lab.startswith('primary'): res[lab]['verdict_label'] = verdict + (' (TOO SHORT: n_days<14, paper flag only)' if res[lab]['idea56']['too_short'] else '')
    print(json.dumps(res, indent=1)); json.dump(res, open(os.path.join(out, 'report.json'), 'w'), indent=1)
if __name__ == '__main__':
    ap = argparse.ArgumentParser(); ap.add_argument('mode', choices=['snap', 'grade', 'report']); ap.add_argument('--out', default=os.path.join(HERE, 'exp131_nhl_points_yes_forward_data')); a = ap.parse_args()
    {'snap': do_snap, 'grade': do_grade, 'report': do_report}[a.mode](a.out)
