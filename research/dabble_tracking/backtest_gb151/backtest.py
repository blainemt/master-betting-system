#!/usr/bin/env python3
"""Backtest Dabble 16-leg selection on saved historical boards (builders/*/cands.json*).

Research only. Never places a bet. Grades legs from public ESPN box scores.

Selectors compared on each board (NBA + NHL candidates only; NFL props off under CoS-028):
  actual            the slip actually saved for that slate (final delivered/held slip)
  v20               build_dabble16_v2 v2.0 gates + optimizer (git ab1bc5bbd copy)
  v21               upgraded builder (probability-first, disagreement exemption, fill floor, payout repair)
  v21_rare          v2.1 gates, but rare-event Less (DD/TD Less) ranked ahead of other legs, payout repair off
"""
import sys, os, json, glob, gzip, math, collections, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__))
DT = os.path.dirname(HERE)
sys.path.insert(0, DT)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(DT, 'board'))
import grade_lib as g
import slip_estimator as se

def load_mod(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m

v20 = load_mod('v20', '/tmp/gb151_bt/build_dabble16_v2.v20.py')
v21 = load_mod('v21', os.path.join(DT, 'build_dabble16_v2.py'))

BOARDS = {
    '2026-11-18': 'builders/2026-11-18_allsport16/cands.json.gz',
    '2026-11-19': 'builders/2026-11-19_allsport16/cands.json.gz',
    '2026-11-22': 'builders/2026-11-22_allsport16/cands.json',
    '2026-12-02': 'builders/2026-12-02_dabble16/cands.json',
    '2026-12-03': 'builders/2026-12-03_dabble16/cands.json',
    '2026-12-04': 'builders/2026-12-04_dabble16/cands.json',
    '2026-12-07': 'builders/2026-12-07_dabble/cands.json',
    '2026-12-08': 'builders/2026-12-08_dabble/cands.json',
    '2026-12-10': 'builders/2026-12-10_dabble/cands.json',
    '2026-12-11': 'builders/2026-12-11_dabble_1100/cands.json',
    '2026-12-16': 'builders/2026-12-16_dabble/cands.json',
}

ACTUAL = {
    '2026-11-18': ['2026-11-18_allsport16_best_1104'],
    '2026-11-19': ['2026-11-19_allsport16_best_1100'],
    '2026-11-22': ['2026-11-22_allsport16_best_1059'],
    '2026-12-02': ['2026-12-02_dabble16_1055'],
    '2026-12-03': ['2026-12-03_dabble16_1453_v6'],
    '2026-12-04': ['2026-12-04_dabble16_1058'],
    '2026-12-07': ['2026-12-07_dabbleA_1547', '2026-12-07_dabbleB_1547'],
    '2026-12-08': ['2026-12-08_dabbleA_1530', '2026-12-08_dabbleB_1530'],
    '2026-12-10': ['2026-12-10_dabble16_1530_thompson'],
    '2026-12-11': ['2026-12-11_dabble16_1059'],
    '2026-12-16': ['2026-12-16_dabble16_1531'],
}

cal = json.load(open('/workspace/master-betting/data/iteration/cal_blend_v1.json'))

def board_candidates(path, mod):
    op = gzip.open if path.endswith('.gz') else open
    raw = json.load(op(os.path.join(DT, path), 'rt'))
    out = []
    for x in raw:
        lg = x['league']
        if lg not in ('nba', 'nhl'):
            continue
        if x.get('novig') is None or x.get('dabble_decimal') is None:
            continue
        side = 'less' if x['side'] in ('under', 'less') else 'more'
        sel = 'under' if side == 'less' else 'over'
        m, kind, conf = se.leg_multiplier(float(x['dabble_decimal']))
        mp = x.get('model_p')
        nv = float(x['novig'])
        cb = None
        key = f'{sel}|{lg}'
        if mp is not None and key in cal.get('blend', {}):
            a, b_, c = cal['blend'][key]
            cb = mod.sig(a + b_ * mod.lgt(mp) + c * mod.lgt(nv))
        y = dict(player=x['player'], team=x['team'], league=lg, stat=x['stat'], side=side, line=float(x['line']),
                 est_multiplier=m, model_p=mp, market_fair_p=nv, dabble_novig_p=nv, sharp_p=None,
                 anchor_source='dabble_novig', espn_event=str(x.get('espn_event')), short=x.get('short') or '',
                 game=x.get('game'), start_ts=x.get('start_ts') or 0, dabble_raw_type=x.get('raw_type'),
                 injury=x.get('injury'), book_disagreement=None, cal_blend_v1_uncapped=cb)
        if mp is None and lg == 'nba' and x['stat'] in ('double_double', 'triple_double'):
            # saved boards carry no model_p for DD/TD; the live builder uses the Nov 25 independence proxy.
            # Backtest proxy: market no-vig (gap 0), so model gates neither help nor hurt these legs.
            mp = nv
            y['model_p'] = nv
            y['model_proxy'] = 'market_novig_stand_in'
        y['p_est'] = mod.compute_p_est(mp, nv, cb) if mp is not None else None
        out.append(y)
    return out

def eligible(cands, mod, date):
    entries = mod.load_not_offered()
    ok = []
    for x in cands:
        if x['model_p'] is None and mod is v20:
            continue
        xx = dict(x)
        if xx['model_p'] is None:
            # v2.1 backtest: unmodeled legs (e.g. DD proxy missing) cannot pass model gates; skip like v2.0
            continue
        if xx['stat'] in ('double_double', 'triple_double') and xx['side'] == 'more':
            continue
        inj = str(xx.get('injury') or '').lower()
        if inj and inj not in ('not listed', 'active', 'none', 'available', 'healthy', 'probable', 'not on espn injury report'):
            continue
        no = mod.not_offered(xx, entries, date)
        if no:
            continue
        if mod.apply_probability_gates(xx):
            continue
        ok.append(xx)
    return ok

def v21_pool(ok):
    above = [x for x in ok if x['market_fair_p'] >= v21.PROB_FLOOR - 1e-12]
    if len({v21.norm(x['player']) for x in above}) >= 16:
        return above
    fill = [x for x in ok if x['market_fair_p'] >= v21.FILL_MIN - 1e-12]
    if len({v21.norm(x['player']) for x in fill}) >= 16:
        return fill
    return ok

def v20_pool(ok):
    above = [x for x in ok if x['market_fair_p'] >= v20.PROB_FLOOR - 1e-12]
    if len({v20.norm(x['player']) for x in above}) >= 16:
        return above
    return ok

def rare_first(pool):
    """Greedy: rare-event Less legs by market prob, then other legs by market prob, then payout repair
    that only swaps non-rare legs and never lowers probability."""
    rare = sorted([x for x in pool if x['stat'] in ('double_double', 'triple_double') and x['side'] == 'less'],
                  key=lambda x: -x['market_fair_p'])
    rest = sorted([x for x in pool if not (x['stat'] in ('double_double', 'triple_double') and x['side'] == 'less')],
                  key=lambda x: -x['market_fair_p'])
    sel = []
    for x in rare + rest:
        if len(sel) >= 16:
            break
        if not v21.constraint_violations(sel + [x], require_n=None):
            sel.append(x)
    if len(sel) < 16:
        return None
    return sel

def grade_legs(legs):
    res = []
    for x in legs:
        r, v = g.grade(x['league'], x['espn_event'], x['player'], x['stat'], x['side'], x['line'])
        res.append(r)
    return res

def summarize(legs, results):
    wins = sum(r == 'win' for r in results)
    settled = sum(r in ('win', 'loss') for r in results)
    ps = [x['market_fair_p'] for x in legs]
    dist = v21.hit_distribution(ps)
    return dict(legs=len(legs), wins=wins, settled=settled, avg_market=sum(ps) / len(ps),
                expected_hits=sum(ps), p_ge_15=sum(dist[15:]), p_ge_14=sum(dist[14:]),
                ge80=sum(p >= 0.8 for p in ps), ge70=sum(p >= 0.7 for p in ps),
                rare=sum(1 for x in legs if x['stat'] in ('double_double', 'triple_double') and x['side'] == 'less'),
                payout=se.estimate_slip([x['est_multiplier'] for x in legs])['estimate'],
                payout_high=se.estimate_slip([x['est_multiplier'] for x in legs])['high'])

def main():
    slip_rows = json.load(open('/tmp/gb151_bt/slip_legs.json'))
    results = collections.defaultdict(list)
    detail = {}
    for date, path in BOARDS.items():
        detail[date] = {}
        # actual
        for sid in ACTUAL.get(date, []):
            L = [o for o in slip_rows if o['slip'] == sid]
            wins = sum(o['result'] == 'win' for o in L)
            mk = [o['market_novig'] for o in L if o['market_novig'] is not None]
            results['actual'].append(dict(date=date, slip=sid, wins=wins, avg_market=(sum(mk) / len(mk)) if mk else None,
                                          rare=sum(1 for o in L if o['stat'] in ('double_double', 'triple_double') and o['side'] == 'less'),
                                          nhl_assists_less=sum(1 for o in L if o['league'] == 'nhl' and o['stat'] == 'assists' and o['side'] == 'less')))
        for name, mod in (('v20', v20), ('v21', v21)):
            cands = board_candidates(path, mod)
            ok = eligible(cands, mod, date)
            pool = v20_pool(ok) if mod is v20 else v21_pool(ok)
            legs, info = mod.optimize(pool, log=lambda *a: None) if len({mod.norm(x['player']) for x in pool}) >= 16 else (None, {})
            if legs is None:
                results[name].append(dict(date=date, no_slip=info.get('reason'), pool=len(pool)))
                continue
            s = summarize(legs, grade_legs(legs))
            s['date'] = date
            s['legs_detail'] = [(x['player'], x['league'], x['stat'], x['side'], x['line'], round(x['market_fair_p'], 3), x['est_multiplier']) for x in legs]
            results[name].append(s)
            if name == 'v21':
                rl = rare_first(pool)
                if rl is None:
                    results['v21_rare'].append(dict(date=date, no_slip='rare-first could not fill 16'))
                else:
                    s2 = summarize(rl, grade_legs(rl))
                    s2['date'] = date
                    s2['legs_detail'] = [(x['player'], x['league'], x['stat'], x['side'], x['line'], round(x['market_fair_p'], 3), x['est_multiplier']) for x in rl]
                    results['v21_rare'].append(s2)
    json.dump(results, open('/tmp/gb151_bt/backtest_results.json', 'w'), indent=1, default=str)
    for name in ('actual', 'v20', 'v21', 'v21_rare'):
        print('=====', name)
        for r in results[name]:
            if 'no_slip' in r:
                print(f"  {r['date']} NO SLIP: {r['no_slip']}")
            elif name == 'actual':
                am = 'n/a' if r['avg_market'] is None else f"{r['avg_market']:.3f}"
                print(f"  {r['date']} {r['slip']:40s} {r['wins']:2d}/16 avg_market {am} rareDD {r['rare']} nhl_ast_less {r['nhl_assists_less']}")
            else:
                print(f"  {r['date']} {r['wins']:2d}/16 (settled {r['settled']}) avg_market {r['avg_market']:.3f} exp {r['expected_hits']:.2f} "
                      f">=80 {r['ge80']} >=70 {r['ge70']} rareDD {r['rare']} payout {r['payout']:.2f}x (high {r['payout_high']:.1f}x) P>=15 {r['p_ge_15']:.4f} P>=14 {r['p_ge_14']:.4f}")
        rs = [r for r in results[name] if 'no_slip' not in r]
        if rs:
            print(f"  MEAN wins {sum(r['wins'] for r in rs) / len(rs):.2f}  avg_market {sum(r['avg_market'] for r in rs if r['avg_market'] is not None) / max(1, sum(r['avg_market'] is not None for r in rs)):.3f}  n={len(rs)}")

if __name__ == '__main__':
    main()
