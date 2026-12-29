#!/usr/bin/env python3
"""Build graded-leg datasets for the BLEND offset refit. Read-only on repo files (no DB access, no network).
D1 real: legs of graded_complete real Kalshi combos (data/real_kalshi_combos.jsonl accept_fill + missed_legs_final_regrade).
D2 tracker: research/forward_tracker log.jsonl last pre-tip snapshot joined to cached results.jsonl (all logged candidate legs, not just bets).
"""
import json, re, csv, collections
from pathlib import Path
ROOT = Path('/workspace/master-betting'); OUT = Path(__file__).resolve().parent
MON = {m: i + 1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}

def parse_ticker(t):
    ev = t.split('-')[1]
    m = re.match(r'(\d\d)([A-Z]{3})(\d\d)', ev)
    date = f'20{m.group(1)}-{MON[m.group(2)]:02d}-{int(m.group(3)):02d}' if m else None
    return ev, date

def sport_of(t, l=None):
    if l and l.get('sport'): return l['sport']
    s = t.split('-')[0]
    for k, v in (('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNFL', 'nfl'), ('KXNCAAMB', 'ncaab'), ('KXNCAAF', 'cfb'), ('KXMLB', 'mlb')):
        if s.startswith(k): return v
    return 'other'

def build_real():
    rows = [json.loads(l) for l in open(ROOT / 'data/real_kalshi_combos.jsonl')]
    af = [r for r in rows if r.get('event') in ('accept_fill', 'accept_fill_reconstructed')]
    rg = [r for r in rows if r.get('event') == 'missed_legs_final_regrade' and r.get('graded_complete')]
    best = {}
    for r in rg:  # latest graded_complete row per MVE ticker
        k = r['ticker']
        if k not in best or r.get('graded_at', '') > best[k].get('graded_at', ''): best[k] = r
    out = {}; stats = collections.Counter()
    for a in sorted(af, key=lambda r: r.get('ts_pt', '')):
        g = best.get(a.get('ticker') or a.get('mve'))
        if not g: stats['tickets_ungraded'] += 1; continue
        stats['tickets_graded'] += 1
        missed = {(m['ticker'], m['side']) for m in g.get('missed_legs_final', [])}
        void = {(m['ticker'], m.get('side')) for m in g.get('voided_legs', [])}
        for l in a['legs']:
            key = (l['ticker'], l['side'])
            if key in void or any(v[0] == l['ticker'] for v in void): stats['void'] += 1; continue
            if key in out: stats['dup_leg_dropped'] += 1; continue
            ask = l.get('ask') if l.get('ask') is not None else l.get('live_ask')
            pre = l.get('p_adj_preblend')
            if pre is None and l.get('blend_p') is None:  # blend not applied -> p_adj is the pre-blend calibrated p
                pre = l.get('p_adj')
            if pre is None and l.get('blend_p') is None and l.get('p_adj') is None: pre = l.get('cal_p')
            ev, date = parse_ticker(l['ticker'])
            if ask is None or l.get('model_p') is None: stats['no_ask_or_model'] += 1; continue
            out[key] = dict(ticker=l['ticker'], side=l['side'], sport=sport_of(l['ticker'], l), game=ev, date=date, ask=ask,
                            model_p=l['model_p'], p_pre=pre, fee=l.get('fee'), y=0 if key in missed else 1, order_tag=a.get('tag'), blend_p_logged=l.get('blend_p'))
    return list(out.values()), stats

def build_tracker():
    res = {}
    for l in open(ROOT / 'research/forward_tracker/results.jsonl'):
        r = json.loads(l); res[r['ticker']] = r['result']
    last = {}
    for l in open(ROOT / 'research/forward_tracker/log.jsonl'):
        r = json.loads(l)
        if r['logged_at'] >= r['tip']: continue
        k = r['leg']
        if k not in last or r['logged_at'] >= last[k]['logged_at']: last[k] = r
    out = []
    for k, r in last.items():
        if r['ticker'] not in res or r.get('model_p') is None or r.get('ask') is None: continue
        ev, date = parse_ticker(r['ticker'])
        out.append(dict(ticker=r['ticker'], side=r['side'], sport=r['sport'], game=r.get('game_id') or ev, date=date, ask=r['ask'], model_p=r['model_p'],
                        p_pre=r.get('cal_p'), fee=r.get('fee'), y=int(res[r['ticker']] == r['side']), market=r['market'], src=r.get('src')))
    return out

if __name__ == '__main__':
    d1, st = build_real(); d2 = build_tracker()
    for name, d in (('legs_real.csv', d1), ('legs_tracker.csv', d2)):
        with open(OUT / name, 'w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(d[0].keys())); w.writeheader(); w.writerows(d)
    print('real', len(d1), dict(st)); print('tracker', len(d2))
    for name, d in (('real', d1), ('tracker', d2)):
        c = collections.Counter((x['sport'], x['side'], x['date']) for x in d)
        print(name, sorted(c.items()))
