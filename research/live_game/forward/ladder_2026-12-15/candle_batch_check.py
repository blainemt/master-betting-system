#!/usr/bin/env python3
"""Score the Dec 12-13 ladder games twice with unchanged frozen clock_emp_v1 code: (1) stored ladder batches (view A),
(2) the same batch timestamps priced from public Kalshi 1-min candlesticks (last candle close with end_period_ts <= batch_ts,
i.e. no look-ahead). Checks whether candlestick prices can stand in for the missing snapshots.db ladder rows. Paper only."""
import sys, json, gzip, collections
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate_forward_ladder_multi_v1 as ev
cm = ev.cm
JL = ev.JL; CD = HERE / 'kalshi_hist/candles'
new = ['401910090','401910091','401910092','401910093','401910094','401910095','401910096','401910098','401910099','401910100','401910101','401910102']
games = {}
for d in ('2026-12-12', '2026-12-13'):
    for l in open(ev.CAP / f'{d}.jsonl'):
        r = json.loads(l)
        if r['league'] == 'nba' and r['event_id'] in new: games.setdefault(r['event_id'], []).append(r)
G = {}; gm = {}
for eid, rs in games.items():
    rs.sort(key=lambda r: r['fetched_at']); fin = [r for r in rs if r.get('is_final')]; last = (fin or rs)[-1]
    s = cm.load_summary(eid); g = ev.Game(eid, s)
    assert g.scores == (last['home_score'], last['away_score']), eid
    G[eid] = g
    gm[eid] = dict(event_id=eid, short=last['short'], home_abbr=last['home_abbr'], away_abbr=last['away_abbr'], start_utc=last['start_utc'])
batches = {}
for d in ('2026-12-12', '2026-12-13'):
    for l in open(JL / f'batches_{d}.jsonl'):
        b = json.loads(l)
        if b['league'] == 'nba' and b['event_id'] in new: batches[b['batch_id']] = b
meta = {}
def fl(x):
    try: return float(x)
    except (TypeError, ValueError): return None
cb = {}; miss = collections.Counter()
for bid, b in batches.items():
    bt = cm.parse_iso(b['batch_ts']).timestamp()
    rungs = []
    for r in b['rungs']:
        p = CD / f"{r['ticker']}.json"
        cs = json.loads(p.read_text()) if p.exists() else []
        prev = [c for c in cs if c['end_period_ts'] <= bt]
        if not prev: miss['no_prior_candle'] += 1; continue
        c = max(prev, key=lambda c: c['end_period_ts'])
        ya = fl(c.get('yes_ask', {}).get('close_dollars')); yb = fl(c.get('yes_bid', {}).get('close_dollars'))
        if ya is None or yb is None: miss['candle_missing_quote'] += 1; continue
        rungs.append(dict(r, yes_ask=ya, yes_bid=yb, no_ask=round(1 - yb, 4), no_bid=round(1 - ya, 4), candle_age_s=bt - c['end_period_ts']))
    cb[bid] = dict(b, rungs=rungs)
va, ska = ev.build_rows(gm, G, batches, [])
vc, skc = ev.build_rows(gm, G, cb, [])
out = {'miss': dict(miss), 'skips_stored': dict(ska), 'skips_candle': dict(skc)}
for name, v in (('stored_batches', va), ('candle_priced_same_batches', vc)):
    out[name] = ev.sliceset(v['A_batch_aligned'])
(HERE / 'candle_batch_check.json').write_text(json.dumps(out, indent=1, default=str))
def f(s):
    if not s.get('rows'): return '0 rows'
    ci = lambda k: f"[{s[k][0]:+.4f},{s[k][1]:+.4f}]" if k in s else 'na'
    return (f"n={s['rows']} g={s['games']} hit={s['hit_rate_all']:.3f} mp={s['mean_model']:.3f} ask={s['mean_ask']:.3f} "
            f"dB={s['brier_model_minus_ask']:+.4f} {ci('brier_diff_ci90')} dLL={s['logloss_model_minus_ask']:+.4f} {ci('logloss_diff_ci90')}")
print(out['miss'], out['skips_stored'], out['skips_candle'])
for name in ('stored_batches', 'candle_priced_same_batches'):
    print('==', name)
    for k in ('headline_excl_degenerate', 'SPREAD_excl_degenerate', 'TOTAL_excl_degenerate', 'ask_ge_0.75_excl_degenerate'):
        print('  ', k, f(out[name][k]))
