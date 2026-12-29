#!/usr/bin/env python3
"""Grade frozen clock_emp_v1 on NBA SPREAD/TOTAL ladders priced from public Kalshi 1-min candlesticks, on a fixed
5-minute wall-clock grid (tip+0, +5, ... min) while the game is in progress. Price at grid time T = last candle close with
end_period_ts <= T (no look-ahead; quote age recorded). Model/scoring code = unchanged evaluate_forward_ladder_multi_v1
(itself a multi-date copy of evaluate_forward_ladder_v1, verified identical on Dec 10). Paper only.
Usage: candle_grid_grade.py"""
import sys, json, gzip, collections
from pathlib import Path
from datetime import datetime, timezone
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import evaluate_forward_ladder_multi_v1 as ev
cm = ev.cm
H = HERE / 'kalshi_hist'; CD = H / 'candles'
GAMES = {  # espn id: kalshi event suffix
 '401909456': '26DEC11SASBOS', '401910090': '26DEC12MILMEM', '401910091': '26DEC12CHAWAS', '401910092': '26DEC12ORLPHI',
 '401910093': '26DEC12GSWCLE', '401910094': '26DEC12NYKMIA', '401910095': '26DEC12MINPHX', '401910096': '26DEC12DENUTA',
 '401910097': '26DEC12ATLPOR', '401910098': '26DEC13BOSBKN', '401910099': '26DEC13TOROKC', '401910100': '26DEC13DETIND',
 '401910101': '26DEC13HOUCHI', '401910102': '26DEC13LACSAS', '401910103': '26DEC13NOPSAC', '401910104': '26DEC14TORCHA',
 '401910105': '26DEC14BKNDET', '401910106': '26DEC14PHIORL', '401910107': '26DEC14WASBOS', '401910108': '26DEC14MIACHI',
 '401910109': '26DEC14MILDAL', '401910110': '26DEC14GSWMEM', '401910111': '26DEC14NYKHOU', '401910112': '26DEC14ATLPHX',
 '401910113': '26DEC14MINUTA', '401910114': '26DEC14NOPLAL', '401910115': '26DEC15SASCLE', '401910116': '26DEC15DENPOR'}
STORED = {'401910090','401910091','401910092','401910093','401910094','401910095','401910096','401910098','401910099','401910100','401910101','401910102'}
STEP = 300
def fl(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def iso(t): return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
gm, G, batches, cover = {}, {}, {}, {}
for eid, suf in GAMES.items():
    s = cm.load_summary(eid)
    comp = s['header']['competitions'][0]
    assert comp['status']['type']['completed'], eid
    teams = {x['homeAway']: x['team']['abbreviation'] for x in comp['competitors']}
    g = ev.Game(eid, s); G[eid] = g
    start = cm.parse_iso(comp['date']).timestamp(); last = g.t[-1]
    gm[eid] = dict(event_id=eid, short=f"{teams['away']} @ {teams['home']}", home_abbr=teams['home'], away_abbr=teams['away'],
                   start_utc=comp['date'], final_home_away=g.scores, stored_ladder=eid in STORED)
    cov = collections.Counter()
    grid = [start + k * STEP for k in range(0, 80) if start + k * STEP <= last]
    for mk in ('SPREAD', 'TOTAL'):
        ke = f'KXNBA{mk}-{suf}'
        mf = H / 'markets' / f'{ke}.json'
        if not mf.exists(): cov[f'{mk}_no_market_file'] += 1; continue
        d = json.loads(mf.read_text()); ms = d.get('markets') or d['event'].get('markets')
        cs_by = {}
        for m in ms:
            p = CD / f"{m['ticker']}.json"
            cs_by[m['ticker']] = (m, json.loads(p.read_text()) if p.exists() else [])
        for T in grid:
            rungs = []
            for tk, (m, cs) in cs_by.items():
                prev = [c for c in cs if c['end_period_ts'] <= T]
                if not prev: cov['rung_no_prior_candle'] += 1; continue
                c = max(prev, key=lambda c: c['end_period_ts'])
                ya = fl(c.get('yes_ask', {}).get('close_dollars')); yb = fl(c.get('yes_bid', {}).get('close_dollars'))
                if ya is None or yb is None: cov['candle_missing_quote'] += 1; continue
                fs = float(m['floor_strike'])
                rungs.append({'ticker': tk, 'floor_strike': fs, 'line': fs if mk == 'TOTAL' else -fs, 'yes_ask': ya, 'yes_bid': yb,
                              'no_ask': round(1 - yb, 4), 'no_bid': round(1 - ya, 4), 'last': None, 'candle_age_s': T - c['end_period_ts']})
            if rungs:
                bid = f'{ke}|{iso(T)}'
                batches[bid] = dict(batch_id=bid, league='nba', event_id=eid, market=mk, kalshi_event=ke, batch_ts=iso(T), rungs=rungs)
                cov[f'{mk}_grid_points_with_prices'] += 1
    cov['grid_points'] = len(grid)
    cover[eid] = dict(cov)
views, skips = ev.build_rows(gm, G, batches, [])
rows = views['A_batch_aligned']
ages = [r['candle_age_s'] for b in batches.values() for r in b['rungs']]
out = {'note': 'candle-priced 5-min grid; substitute price source for games lacking stored ladder rows; validated on Dec 12-13 stored-ladder games',
       'grid_step_s': STEP, 'coverage': cover, 'skips': dict(skips), 'games': gm,
       'candle_age_s': {'n': len(ages), 'share_zero': sum(1 for a in ages if a == 0) / max(1, len(ages)), 'max': max(ages) if ages else None}}
groups = {'all_candle_games': set(GAMES), 'stored_ladder_games_only': STORED, 'new_candle_only_games': set(GAMES) - STORED}
out['results'] = {}
for name, ids in groups.items():
    sub = [r for r in rows if r['event_id'] in ids]
    out['results'][name] = {'S2_both_sides': ev.sliceset(sub), 'S1_yes_only': ev.sliceset([r for r in sub if r['side'] == 'YES'])}
(HERE / 'candle_grid_metrics.json').write_text(json.dumps(out, indent=1, default=str))
with gzip.open(HERE / 'candle_grid_rows.jsonl.gz', 'wt') as f:
    for r in rows: f.write(json.dumps(r) + '\n')
def f(s):
    if not s.get('rows'): return '0 rows'
    pr = s['paper_rule']; ci = lambda k: f"[{s[k][0]:+.4f},{s[k][1]:+.4f}]" if k in s else 'na'
    return (f"n={s['rows']} g={s['games']} hit={s['hit_rate_all']:.3f} mp={s['mean_model']:.3f} ask={s['mean_ask']:.3f} "
            f"dB={s['brier_model_minus_ask']:+.4f} {ci('brier_diff_ci90')} dLL={s['logloss_model_minus_ask']:+.4f} {ci('logloss_diff_ci90')} | rule picks={pr['picks']} PL={pr.get('pl_per_1_contract_before_fees')}")
print('skips', dict(skips), 'candle_age', out['candle_age_s'])
for eid, c in cover.items(): print(eid, gm[eid]['short'], dict(c), 'rows', sum(1 for r in rows if r['event_id'] == eid))
for name in groups:
    print('=====', name)
    for k, s in out['results'][name]['S2_both_sides'].items(): print('  ', k, f(s))
