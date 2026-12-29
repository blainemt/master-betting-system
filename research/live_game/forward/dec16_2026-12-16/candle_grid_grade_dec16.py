#!/usr/bin/env python3
"""Grade frozen clock_emp_v1 on the 13 Dec 16 2026 NBA games priced from public Kalshi 1-min candlesticks on the fixed
5-minute wall-clock grid from tip (same method as ladder_2026-12-15/candle_grid_grade.py), and combine with the prior
74-game forward sample. SPREAD/TOTAL: identical construction to candle_grid_grade.py. ML (KXNBAGAME): new slice input,
same grid / as-of rule; each of the two team tickers is a rung, both sides (YES = team wins, NO = 1 - yes_bid).
ESPN summaries are read from espn_summary/ (downloaded by this lane; data/raw untouched).
Model/scoring = unchanged evaluate_forward_ladder_multi_v1 (build_rows, sliceset, summarize) + clock_model. No refit. Paper only."""
import sys, json, gzip, collections
from pathlib import Path
from datetime import datetime, timezone
HERE = Path(__file__).resolve().parent
L15 = HERE.parent / 'ladder_2026-12-15'
sys.path.insert(0, str(L15))
import evaluate_forward_ladder_multi_v1 as ev
cm = ev.cm
H = HERE / 'kalshi_hist'; CD = H / 'candles'; MK = H / 'markets'; SUM = HERE / 'espn_summary'
GAMES = {'401910117': 'WASBOS', '401910118': 'LACCHA', '401910119': 'PHXDET', '401910120': 'GSWIND', '401910121': 'CLEORL',
         '401910122': 'DALBKN', '401910123': 'SASTOR', '401910124': 'UTACHI', '401910125': 'MIAMEM', '401910126': 'NYKNOP',
         '401910127': 'SACOKC', '401910128': 'MILHOU', '401910129': 'LALMIN'}
STEP = 300
def load_mk(mf):
    """market list json, plain or gzipped"""
    if mf.exists(): return json.loads(mf.read_text())
    return json.loads(gzip.open(str(mf) + '.gz', 'rt').read())
def fl(x):
    try: return float(x)
    except (TypeError, ValueError): return None
def iso(t): return datetime.fromtimestamp(t, timezone.utc).isoformat(timespec='seconds').replace('+00:00', 'Z')
gm, G, batches, cover, ml_checks = {}, {}, {}, {}, {}
for eid, suf in GAMES.items():
    s = json.loads(gzip.open(SUM / f'{eid}.json.gz', 'rt').read())
    comp = s['header']['competitions'][0]
    assert comp['status']['type']['completed'], eid
    teams = {x['homeAway']: x['team']['abbreviation'] for x in comp['competitors']}
    g = ev.Game(eid, s); G[eid] = g
    start = cm.parse_iso(comp['date']).timestamp(); last = g.t[-1]
    gm[eid] = dict(event_id=eid, short=f"{teams['away']} @ {teams['home']}", home_abbr=teams['home'], away_abbr=teams['away'],
                   start_utc=comp['date'], final_home_away=g.scores, plays=len(g.plays), last_play=iso(last),
                   price_source='public Kalshi 1-min candles, 5-min grid')
    cov = collections.Counter()
    grid = [start + k * STEP for k in range(0, 80) if start + k * STEP <= last]
    for mk in ('SPREAD', 'TOTAL'):
        ke = f'KXNBA{mk}-26DEC16{suf}'
        mf = MK / f'{ke}.json'
        if not mf.exists() and not (MK / f'{ke}.json.gz').exists(): cov[f'{mk}_no_market_file'] += 1; continue
        d = load_mk(mf); ms = d.get('markets') or d['event'].get('markets')
        cs_by = {}
        for m in ms:
            p = CD / f"{m['ticker']}.json"
            cs_by[m['ticker']] = (m, json.loads(p.read_text()) if p.exists() else [])
            if not p.exists(): cov[f'{mk}_missing_candle_file'] += 1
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
rows_st = views['A_batch_aligned']

# ---------------- ML rows (KXNBAGAME), same grid and as-of rule, same emit conventions
ml_rows = []; ml_skips = collections.Counter(); ml_batches = {}
for eid, suf in GAMES.items():
    ke = f'KXNBAGAME-26DEC16{suf}'; mf = MK / f'{ke}.json'
    if not mf.exists() and not Path(str(mf) + '.gz').exists(): ml_skips['no_market_file'] += 1; continue
    d = load_mk(mf); ms = d.get('markets') or d['event'].get('markets')
    hk, ak = ev.kcode(gm[eid]['home_abbr']), ev.kcode(gm[eid]['away_abbr'])
    start = cm.parse_iso(gm[eid]['start_utc']).timestamp(); last = G[eid].t[-1]
    grid = [start + k * STEP for k in range(0, 80) if start + k * STEP <= last]
    hs, as_ = G[eid].scores
    chk = {}
    for m in ms:
        team = m['ticker'].rsplit('-', 1)[1]
        sel = 'home' if team == hk else 'away' if team == ak else None
        if sel is None: ml_skips['team_not_in_game'] += 1; continue
        # verify Kalshi settlement vs ESPN final
        won = (hs > as_) if sel == 'home' else (as_ > hs)
        chk[team] = dict(sel=sel, kalshi_result=m.get('result'), espn_won=won, agree=(m.get('result') == 'yes') == won)
        p = CD / f"{m['ticker']}.json"; cs = json.loads(p.read_text()) if p.exists() else []
        for T in grid:
            prev = [c for c in cs if c['end_period_ts'] <= T]
            if not prev: ml_skips['no_prior_candle'] += 1; continue
            c = max(prev, key=lambda c: c['end_period_ts'])
            ya = fl(c.get('yes_ask', {}).get('close_dollars')); yb = fl(c.get('yes_bid', {}).get('close_dollars'))
            if ya is None or yb is None: ml_skips['candle_missing_quote'] += 1; continue
            st = G[eid].state(iso(T))
            if st is None: ml_skips['no_aligned_play'] += 1; continue
            mp = cm.predict(ev.TRAIN, st['sec_rem'], st['in_ot'], st['margin'], st['total'], 'ML', sel, None)
            y = cm.grade_quote(sel, 'ML', None, hs, as_)
            if mp is None or y is None: ml_skips['ungradable_or_unmodeled'] += 1; continue
            na = round(1 - yb, 4)
            base = dict(event_id=eid, market='ML', selection=sel, line=None, ticker=m['ticker'], ts=iso(T), age_s=0.0,
                        batch_id=f'{ke}|{iso(T)}', period=st['period'], sec_rem=st['sec_rem'], tbin=cm.time_bin(st['sec_rem'], st['in_ot']),
                        play_wallclock=st['wallclock'], candle_age_s=T - c['end_period_ts'])
            if 0 < ya <= 1: ml_rows.append(dict(base, side='YES', model=mp, ask=ya, y=y))
            if 0 < na <= 1: ml_rows.append(dict(base, side='NO', model=1 - mp, ask=na, y=1 - y))
    ml_checks[eid] = chk
ages = [r['candle_age_s'] for b in batches.values() for r in b['rungs']]

# ---------------- prior 74-game forward sample (reconstructed exactly as morning combined_forward_2026-12-16.json)
prior_meta = json.loads((L15 / 'combined_forward_2026-12-16.json').read_text())
mast = [json.loads(l) for l in gzip.open(HERE.parent / '2026-12-09/v1_forward_rows.jsonl.gz', 'rt')]
mast = [dict(event_id=r['event_id'], market=r['market'], selection=r['selection'], line=r['line'], ts=r['timestamp'], model=r['model'],
             ask=r['ask'], y=r['result'], tbin=cm.time_bin(r['sec_rem'], r['in_ot']), side='master', src='master') for r in mast]
stored = [dict(json.loads(l), src='stored_ladder') for l in gzip.open(L15 / 'cum_through_2026-12-13/ladder_rows_A_batch_aligned.jsonl.gz', 'rt')]
cand = [dict(json.loads(l), src='candle_grid') for l in gzip.open(L15 / 'candle_grid_rows.jsonl.gz', 'rt')]
co = set(prior_meta['games']['candle_only'])
prior = mast + stored + [r for r in cand if r['event_id'] in co]
prior_games = {r['event_id'] for r in prior}

new_st = rows_st
new_all = rows_st + ml_rows
comb_st = prior + rows_st                  # same market mix as morning headline (ML only from master 34)
comb_all = prior + rows_st + ml_rows

def with_ml(ss, rows):
    nd = [r for r in rows if ev.LO_DEG < r['ask'] < ev.HI_DEG]
    ss['ML_excl_degenerate'] = ev.summarize([r for r in nd if r['market'] == 'ML'])
    return ss

out = {'note': 'Dec 16 2026 NBA slate: 13 games priced from public Kalshi 1-min candles on the 5-min grid (SPREAD/TOTAL same method as morning; ML new). '
               'Frozen clock_emp_v1, unchanged code, S2 both sides, headline excl. degenerate asks (<=0.01 or >=0.99). 90% game-clustered bootstrap. Paper only.',
       'grid_step_s': STEP, 'coverage': cover, 'skips': dict(skips), 'ml_skips': dict(ml_skips), 'ml_settlement_check': ml_checks, 'games': gm,
       'candle_age_s': {'n': len(ages), 'share_zero': sum(1 for a in ages if a == 0) / max(1, len(ages)), 'max': max(ages) if ages else None},
       'prior_games_n': len(prior_games), 'prior_games': sorted(prior_games),
       'overlap_prior_and_new': sorted(prior_games & set(GAMES))}
res = {}
res['prior_74_reconstructed'] = with_ml(ev.sliceset(prior), prior)
res['new_dec16_spread_total'] = with_ml(ev.sliceset(new_st), new_st)
res['new_dec16_incl_ml'] = with_ml(ev.sliceset(new_all), new_all)
res['combined_87_spread_total_plus_prior_ml'] = with_ml(ev.sliceset(comb_st), comb_st)
res['combined_87_incl_dec16_ml'] = with_ml(ev.sliceset(comb_all), comb_all)
res['ml_dec16_candle_only'] = with_ml(ev.sliceset(ml_rows), ml_rows)
res['ml_prior_master_plus_dec16_candle'] = with_ml(ev.sliceset([r for r in prior if r['market'] == 'ML'] + ml_rows), [r for r in prior if r['market'] == 'ML'] + ml_rows)
res['new_dec16_S1_yes_only_spread_total'] = ev.sliceset([r for r in new_st if r['side'] == 'YES'])
out['results'] = res
# reproduction check of morning numbers
mh = prior_meta['combined_74']['headline_excl_degenerate']; rh = res['prior_74_reconstructed']['headline_excl_degenerate']
out['prior_74_reproduction'] = {'morning_rows': mh['rows'], 'recon_rows': rh['rows'], 'morning_dB': mh['brier_model_minus_ask'], 'recon_dB': rh['brier_model_minus_ask'],
                                'morning_dLL': mh['logloss_model_minus_ask'], 'recon_dLL': rh['logloss_model_minus_ask'], 'morning_games': mh['games'], 'recon_games': rh['games']}
(HERE / 'dec16_metrics.json').write_text(json.dumps(out, indent=1, default=str))
with gzip.open(HERE / 'dec16_rows_spread_total.jsonl.gz', 'wt') as f:
    for r in rows_st: f.write(json.dumps(r) + '\n')
with gzip.open(HERE / 'dec16_rows_ml.jsonl.gz', 'wt') as f:
    for r in ml_rows: f.write(json.dumps(r) + '\n')

def f(s):
    if not s.get('rows'): return '0 rows'
    pr = s['paper_rule']; ci = lambda k: f"[{s[k][0]:+.4f},{s[k][1]:+.4f}]" if k in s else 'na'
    plc = f"[{pr['pl_ci90'][0]:+.4f},{pr['pl_ci90'][1]:+.4f}]" if 'pl_ci90' in pr else 'na'
    pl = pr.get('pl_per_1_contract_before_fees')
    return (f"n={s['rows']} g={s['games']} hit={s['hit_rate_all']:.3f} mp={s['mean_model']:.3f} ask={s['mean_ask']:.3f} "
            f"dB={s['brier_model_minus_ask']:+.4f} {ci('brier_diff_ci90')} dLL={s['logloss_model_minus_ask']:+.4f} {ci('logloss_diff_ci90')} | rule picks={pr['picks']} "
            f"PL={pl if pl is None else f'{pl:+.4f}'} {plc}")
print('reproduction', out['prior_74_reproduction'])
print('skips', dict(skips), 'ml_skips', dict(ml_skips), 'candle_age', out['candle_age_s'])
for eid, c in cover.items(): print(eid, gm[eid]['short'], dict(c), 'rows', sum(1 for r in rows_st if r['event_id'] == eid), 'ml rows', sum(1 for r in ml_rows if r['event_id'] == eid), ml_checks.get(eid))
for name, ss in res.items():
    print('=====', name)
    for k, s in ss.items(): print('  ', k, f(s))
