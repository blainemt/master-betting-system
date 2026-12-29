#!/usr/bin/env python3
"""Exp 91 = IDEA-124: Dubins-Savage bold-play simulation for forced $1 parlays under a per-leg haircut.
SIMULATION ONLY, PAPER, no builder / standing-order change. Exploratory / unregistered (registry still 8 open; no honest closure).
Nov 28-29 outcomes are not used to pick a shape. The Market Scout shrink arm uses Nov 29 RFQ pairs and is a labeled low-confidence sensitivity only — not a selection input.

Declared before running:
 - This creates no edge. Every ticket is -EV under the Exp 87 haircut. The question is only which shape maximizes P(reach a goal) before the $3 unbet floor. If a real edge appeared later, the answer would be Kelly (and Kelly is $0 on EV<1).
 - Bankroll: do not hardcode $6.34. Read the latest verified Risk & Bankroll figure. Primary start = true bankroll (cash + mark) from research/risk/RISK_REPORT.md (6:06 PM PT Dec 1 live re-pull). Also report current cash (below the $3 floor, cannot bet). Grid starts are labeled sensitivities, including the stale $6.34 cash figure Ideas Bot used.
 - $1 tickets, $3 floor: a path may place k tickets on a night only if bankroll - k*1 >= 3. If the full shape does not fit, place as many $1 tickets as fit (0 if bankroll < 4).
 - Shapes: (a) 3 tickets/night at 1.5x; (b) 1x at 10x; (c) 1x at 50x and at 100x; (d) 1x at 250x and at 500x.
 - Two construction families, because n_legs for a given multiple depends on the ask level:
     CHALK (in-sample for Exp 87): typical ask 0.93, n = round(log(M)/log(1/0.93)), matching tonight's T1a/T2a/T3a (6 legs ~1.5x).
     MIDASK (extrapolation): typical ask 0.60, n = round(log(M)/log(1/0.60)), matching tonight's H tickets (8 legs ~62x, 12 legs ~107x, 11 legs ~311x). Exp 87 measured 0.87-0.99 sides; applying that relative haircut to ~0.60 asks is an extrapolation and is labeled as such.
 - Ticket win p = (1/M) * h**n, with M the all-in multiple (win returns M dollars on a $1 stake). h = hit/mean_ask from Exp 87, and h(r) = (mean_ask + fee + r/100)/mean_ask at the fee-adj r CI endpoints. Primary cell = 0.87-0.99 ALL pool (r -1.92 [-2.38, -1.46]); also KXNBAPTS and KXNBAREB. Exp 85 check arm: h=1 (fill-implied joint, no extra hit-rate haircut; a fair game).
 - Market Scout sensitivity (LOW CONFIDENCE, n=52 pairs, 4 RFQ rounds, CI unstable, not used to pick a shape): multiply p by (1+m) with m = -0.144 (median) and -0.189 (mean), i.e. makers pay ~14-19% less multiple than added-leg asks imply (research/market_scout/sweep5_h3b_findings_2026-12-01.md).
 - Horizon: 3650 slates (10 years of daily slates, an upper bound). Also report 365-slate (1 year) first-passage. One slate per night. Median slates to the $3 floor (censored at horizon).
 - Monte Carlo: N=200,000 paths, seed 124. Report P and sqrt(P(1-P)/N). Win = one shape has P(reach $100) >= 2x shape (a) at every endpoint of the pool haircut CI (lo, hat, hi), within one family. Do not use Nov 28-29 or the scout arm to pick.
"""
import os, json, math, datetime as dt
import numpy as np

H = os.path.dirname(os.path.abspath(__file__))
SEED, NPATH, HORIZON, SNAP = 124, 200_000, 3650, 365
STAKE, FLOOR, GOAL100, GOAL1000 = 1.0, 3.0, 100.0, 1000.0
A_CHALK, A_MID = 0.93, 0.60

def n_legs(M, a):
    return max(1, int(round(math.log(M) / math.log(1.0 / a))))

def h_from(mean_ask, r):
    fee = 0.07 * mean_ask * (1.0 - mean_ask)
    return (mean_ask + fee + r / 100.0) / mean_ask

# Exp 87 freeze-window cells (Nov 6-27, 0.87-0.99). Not Nov 28-29.
CELLS = {
    'pool': dict(mean_ask=0.933, r=-1.92, ci=(-2.38, -1.46), hit=0.9181, n_days=21, n_games=311, date_min='2026-11-06', date_max='2026-11-27'),
    'KXNBAPTS': dict(mean_ask=0.916, r=-1.39, ci=(-2.61, -0.21), hit=0.9074, n_days=21, n_games=158, date_min='2026-11-06', date_max='2026-11-27'),
    'KXNBAREB': dict(mean_ask=0.9249, r=-1.14, ci=(-1.99, -0.25), hit=0.9183, n_days=21, n_games=158, date_min='2026-11-06', date_max='2026-11-27'),
}
for c in CELLS.values():
    c['fee'] = 0.07 * c['mean_ask'] * (1 - c['mean_ask'])
    c['h_hat'] = h_from(c['mean_ask'], c['r'])
    c['h_lo'] = h_from(c['mean_ask'], c['ci'][0])  # more negative r -> smaller h
    c['h_hi'] = h_from(c['mean_ask'], c['ci'][1])

# Verified bankroll, RISK_REPORT.md 2026-12-01 6:06 PM PT live re-pull (GET only).
BANKROLL = dict(
    source='research/risk/RISK_REPORT.md',
    asof_pt='2026-12-01 6:06 PM PT (America/Los_Angeles); live re-pull 6:05:57 PM PT',
    cash=0.1763,
    open_mark=6.79,
    open_all_in_cost=7.1385,
    true_bankroll_cash_plus_mark=6.9663,
    true_bankroll_cash_plus_allin=7.3148,
    n_open_tickets=7,
    note=('Cash <redacted> is below the <redacted> floor, so no new $1 ticket can be placed until a settlement or deposit. '
          'Primary sim start is true bankroll cash+mark $6.9663, treated as if the book were flattened at the mark '
          '(money is actually locked in 7 open tickets). $6.34 was earlier cash (pre-H tickets / older snapshot) and is a labeled stale figure, not the current verified cash.'),
)
PRIMARY_START = BANKROLL['true_bankroll_cash_plus_mark']
GRID = [
    ('cash_now_below_floor', 0.1763, 'verified cash 6:06 PM PT; cannot bet'),
    ('true_bankroll_mark_PRIMARY', 6.9663, 'verified cash+mark 6:06 PM PT; primary'),
    ('true_bankroll_allin', 7.3148, 'verified cash + all-in cost 6:06 PM PT'),
    ('stale_cash_6.34_IDEAS', 6.34, 'stale cash figure in the IDEA-124 writeup; not current'),
    ('min_one_ticket', 4.00, 'minimum to place one $1 ticket and stay at the $3 floor'),
]

SHAPES = [
    # name, k_tickets, M, family
    ('a_3x1.5', 3, 1.5, 'both'),  # n depends on family
    ('b_1x10', 1, 10.0, 'both'),
    ('c_1x50', 1, 50.0, 'both'),
    ('c_1x100', 1, 100.0, 'both'),
    ('d_1x250', 1, 250.0, 'both'),
    ('d_1x500', 1, 500.0, 'both'),
]

def p_win(M, n, h, scout_m=0.0):
    # fill-implied p = 1/M, times per-leg relative haircut, times optional scout shrink on the quote.
    return max(0.0, min(1.0, (1.0 / M) * (h ** n) * (1.0 + scout_m)))

def simulate(start, k, M, n, h, scout_m=0.0, seed=SEED, npath=NPATH, horizon=HORIZON):
    """Vectorized nightly sim. RNG only on still-active paths."""
    p = p_win(M, n, h, scout_m)
    ev = p * M - 1.0
    rng = np.random.default_rng(seed)
    B = np.full(npath, float(start), dtype=np.float64)
    hit100 = np.zeros(npath, dtype=bool)
    hit1000 = np.zeros(npath, dtype=bool)
    hit100_365 = np.zeros(npath, dtype=bool)
    hit1000_365 = np.zeros(npath, dtype=bool)
    ruin_t = np.full(npath, horizon + 1, dtype=np.int32)
    active_idx = np.arange(npath)
    if start < FLOOR + STAKE:
        return dict(p=p, ev=ev, n=n, M=M, k=k, h=h, scout_m=scout_m, start=start,
                    P100=0.0, P1000=0.0, P100_365=0.0, P1000_365=0.0,
                    se100=0.0, se1000=0.0, se100_365=0.0, se1000_365=0.0,
                    median_slates_to_floor=0, P_ruin_365=1.0, P_ruin_horizon=1.0,
                    npath=npath, horizon=horizon, can_bet=False)
    for t in range(1, horizon + 1):
        if active_idx.size == 0:
            break
        Bb = B[active_idx]
        afford = np.floor((Bb - FLOOR) / STAKE).astype(np.int32)
        k_eff = np.clip(afford, 0, k)
        play = k_eff > 0
        if not play.any():
            ruin_t[active_idx] = np.where(ruin_t[active_idx] == horizon + 1, (t - 1 if t > 1 else 0), ruin_t[active_idx])
            active_idx = active_idx[:0]
            break
        # stop busted paths first
        if (~play).any():
            dead = active_idx[~play]
            newly = ruin_t[dead] == horizon + 1
            ruin_t[dead[newly]] = t - 1 if t > 1 else 0
        idx = active_idx[play]
        ke = k_eff[play]
        # binomial(ke, p) only for playing paths
        if k == 1:
            wins = (rng.random(idx.size) < p).astype(np.int32)
        else:
            wins = rng.binomial(ke, p)
        B[idx] = np.maximum(B[idx] + wins * M - ke * STAKE, 0.0)
        Bb2 = B[idx]
        new100 = (~hit100[idx]) & (Bb2 >= GOAL100)
        new1000 = (~hit1000[idx]) & (Bb2 >= GOAL1000)
        hit100[idx[new100]] = True
        hit1000[idx[new1000]] = True
        if t <= SNAP:
            hit100_365[idx[new100]] = True
            hit1000_365[idx[new1000]] = True
        still = Bb2 >= FLOOR + STAKE
        dead2 = idx[~still]
        if dead2.size:
            newly = ruin_t[dead2] == horizon + 1
            ruin_t[dead2[newly]] = t
        active_idx = idx[still]
    P100 = float(hit100.mean()); P1000 = float(hit1000.mean())
    P100s = float(hit100_365.mean()); P1000s = float(hit1000_365.mean())
    def se(p): return float(math.sqrt(p * (1 - p) / npath))
    # median time to floor among all paths (horizon+1 = never)
    med = int(np.median(ruin_t))
    return dict(p=p, ev=ev, n=n, M=M, k=k, h=h, scout_m=scout_m, start=start,
                P100=P100, P1000=P1000, P100_365=P100s, P1000_365=P1000s,
                se100=se(P100), se1000=se(P1000), se100_365=se(P100s), se1000_365=se(P1000s),
                median_slates_to_floor=med if med <= horizon else None,
                P_ruin_365=float((ruin_t <= SNAP).mean()),
                P_ruin_horizon=float((ruin_t <= horizon).mean()),
                npath=npath, horizon=horizon, can_bet=True)

def translation_table():
    rows = []
    for fam, a in (('CHALK', A_CHALK), ('MIDASK', A_MID)):
        for M in (1.5, 10, 50, 100, 250, 500):
            n = n_legs(M, a)
            rows.append(dict(family=fam, typical_ask=a, M=M, n_legs=n,
                             ask_product=round(a ** n, 8), implied_mult_if_fill_equals_askprod=round(1.0 / (a ** n), 2)))
    # observed Dec 1 tickets (descriptive, not a selected shape)
    rows.append(dict(family='OBSERVED_DEC1', typical_ask=None, M=1.49, n_legs=6, note='T1a all-in 1.49x, 6 legs, chalk-ish'))
    rows.append(dict(family='OBSERVED_DEC1', typical_ask=None, M=62.17, n_legs=8, note='H50, mid asks ~0.51-0.59'))
    rows.append(dict(family='OBSERVED_DEC1', typical_ask=None, M=107.29, n_legs=12, note='H100, mid asks ~0.64-0.68'))
    rows.append(dict(family='OBSERVED_DEC1', typical_ask=None, M=310.76, n_legs=11, note='H250b, mid asks ~0.51-0.65'))
    return rows

def run_suite(starts, scout_ms, cells_to_use):
    out = []
    for start_name, start, start_note in starts:
        for fam, a in (('CHALK', A_CHALK), ('MIDASK', A_MID)):
            for sname, k, M, _ in SHAPES:
                n = n_legs(M, a)
                # skip 1.5x midask with n=1 (not a real construction); still run it but label
                for cell_name, cell in cells_to_use.items():
                    for hkey, h in (('h_lo', cell['h_lo']), ('h_hat', cell['h_hat']), ('h_hi', cell['h_hi'])):
                        for sm in scout_ms:
                            r = simulate(start, k, M, n, h, scout_m=sm)
                            r.update(shape=sname, family=fam, typical_ask=a, cell=cell_name, h_key=hkey,
                                     start_name=start_name, start_note=start_note,
                                     IDEA56=dict(date_min=cell['date_min'], date_max=cell['date_max'],
                                                 n_days=cell['n_days'], n_games=cell['n_games'], TOO_SHORT=False))
                            out.append(r)
                # Exp 85 fill-implied check (h=1) at this start/family/shape, no scout
                r = simulate(start, k, M, n, 1.0, scout_m=0.0)
                r.update(shape=sname, family=fam, typical_ask=a, cell='exp85_fill_implied_h1', h_key='h1',
                         start_name=start_name, start_note=start_note, IDEA56=None)
                out.append(r)
    return out

def win_test(rows, start_name, family, cell_name, scout_m=0.0):
    """Does any shape have P100 >= 2x shape a at every pool CI endpoint? Selection uses pool only, scout_m=0."""
    def get(shape, hkey):
        xs = [r for r in rows if r['start_name']==start_name and r['family']==family and r['cell']==cell_name
              and r['shape']==shape and r['h_key']==hkey and r['scout_m']==scout_m]
        return xs[0] if xs else None
    keys = ('h_lo', 'h_hat', 'h_hi')
    a_ps = {hk: get('a_3x1.5', hk) for hk in keys}
    if any(v is None for v in a_ps.values()):
        return dict(applicable=False)
    report = []
    winner = None
    for sname, k, M, _ in SHAPES:
        if sname == 'a_3x1.5':
            continue
        ratios = []
        ok = True
        detail = {}
        for hk in keys:
            b = get(sname, hk); a = a_ps[hk]
            ratio = (None if a['P100'] == 0 else b['P100'] / a['P100'])
            ratios.append(ratio)
            detail[hk] = dict(P100_shape=b['P100'], P100_a=a['P100'], ratio=ratio,
                              se_shape=b['se100'], se_a=a['se100'])
            if ratio is None or ratio < 2.0:
                ok = False
        report.append(dict(shape=sname, M=M, n=n_legs(M, A_CHALK if family=='CHALK' else A_MID),
                           ratios=ratios, meets_2x_across_CI=ok, detail=detail))
        if ok and winner is None:
            winner = sname
    return dict(applicable=True, start_name=start_name, family=family, cell=cell_name, scout_m=scout_m,
                winner=winner, shapes=report,
                note='Win if a non-(a) shape has P(reach $100) >= 2x shape (a) at h_lo, h_hat, and h_hi. No edge is created.')

def compact(r):
    keep = ('shape','family','typical_ask','cell','h_key','h','scout_m','start_name','start','n','M','k','p','ev',
            'P100','se100','P1000','se1000','P100_365','se100_365','P1000_365','se1000_365',
            'median_slates_to_floor','P_ruin_365','P_ruin_horizon','can_bet')
    return {k: (round(r[k], 8) if isinstance(r[k], float) else r[k]) for k in keep}

def main():
    trans = translation_table()
    # Primary suite: primary start + cash (trivial) + stale 6.34, pool+PTS+REB, scout 0 only first (selection).
    # Then scout arms and extra starts on a reduced set to keep runtime reasonable.
    # Runtime estimate: 2 families * 6 shapes * 3 cells * 3 h * 1 start * 200k * ~few hundred nights (early ruin) is fine.
    # Full grid would be large; we run:
    #  (1) PRIMARY start, all families, all cells, all h, scout=0, plus h=1 check
    #  (2) other grid starts, pool only, hat+lo+hi, scout=0, both families (for robustness of the ranking)
    #  (3) scout sensitivity: PRIMARY start, pool only, hat+lo+hi, both families, m in {-0.144,-0.189}
    starts_primary = [g for g in GRID if g[0] == 'true_bankroll_mark_PRIMARY']
    starts_rest = [g for g in GRID if g[0] != 'true_bankroll_mark_PRIMARY']
    print('running primary suite...', flush=True)
    rows = run_suite(starts_primary, scout_ms=[0.0], cells_to_use=CELLS)
    print('  primary rows', len(rows), flush=True)
    print('running start-grid (pool only)...', flush=True)
    rows += run_suite(starts_rest, scout_ms=[0.0], cells_to_use={'pool': CELLS['pool']})
    print('  after grid', len(rows), flush=True)
    print('running scout sensitivity (pool only, primary start)...', flush=True)
    rows += run_suite(starts_primary, scout_ms=[-0.144, -0.189], cells_to_use={'pool': CELLS['pool']})
    print('  total rows', len(rows), flush=True)

    tests = []
    for fam in ('CHALK', 'MIDASK'):
        tests.append(win_test(rows, 'true_bankroll_mark_PRIMARY', fam, 'pool', 0.0))
        # also report but not select on PTS/REB
        for cell in ('KXNBAPTS', 'KXNBAREB'):
            tests.append(win_test(rows, 'true_bankroll_mark_PRIMARY', fam, cell, 0.0))

    # Pull a readable table for the primary start, pool, scout=0
    def table(start_name, family, cell, scout_m):
        tab = []
        for sname, k, M, _ in SHAPES:
            rec = {'shape': sname, 'M': M, 'k': k}
            for hk in ('h_lo', 'h_hat', 'h_hi', 'h1'):
                cellk = 'exp85_fill_implied_h1' if hk == 'h1' else cell
                hkey = hk
                xs = [r for r in rows if r['start_name']==start_name and r['family']==family
                      and r['cell']==cellk and r['shape']==sname and r['h_key']==hkey and abs(r['scout_m']-scout_m)<1e-12]
                if xs:
                    r = xs[0]
                    rec[hk] = dict(n=r['n'], h=r['h'], p=r['p'], ev=r['ev'],
                                   P100=r['P100'], se100=r['se100'], P1000=r['P1000'], se1000=r['se1000'],
                                   P100_365=r['P100_365'], P1000_365=r['P1000_365'],
                                   median_slates_to_floor=r['median_slates_to_floor'],
                                   P_ruin_365=r['P_ruin_365'])
            tab.append(rec)
        return tab

    tables = {
        'PRIMARY_CHALK_pool_scout0': table('true_bankroll_mark_PRIMARY', 'CHALK', 'pool', 0.0),
        'PRIMARY_MIDASK_pool_scout0': table('true_bankroll_mark_PRIMARY', 'MIDASK', 'pool', 0.0),
        'PRIMARY_CHALK_PTS_scout0': table('true_bankroll_mark_PRIMARY', 'CHALK', 'KXNBAPTS', 0.0),
        'PRIMARY_CHALK_REB_scout0': table('true_bankroll_mark_PRIMARY', 'CHALK', 'KXNBAREB', 0.0),
        'PRIMARY_CHALK_pool_scout_median': table('true_bankroll_mark_PRIMARY', 'CHALK', 'pool', -0.144),
        'PRIMARY_MIDASK_pool_scout_median': table('true_bankroll_mark_PRIMARY', 'MIDASK', 'pool', -0.144),
    }

    # Print the main table
    def show(name, tab):
        print('\n====', name)
        for rec in tab:
            hat = rec.get('h_hat') or {}
            lo = rec.get('h_lo') or {}
            hi = rec.get('h_hi') or {}
            print(f"  {rec['shape']:10} M={rec['M']:<6} n={hat.get('n')}  "
                  f"P100 hat {hat.get('P100'):.5f}±{hat.get('se100'):.5f}  "
                  f"lo {lo.get('P100'):.5f}  hi {hi.get('P100'):.5f}  "
                  f"P1000 hat {hat.get('P1000'):.5f}  ev {hat.get('ev'):.3f}  "
                  f"med_ruin {hat.get('median_slates_to_floor')}  p_ticket {hat.get('p'):.5g}")

    for name, tab in tables.items():
        if 'scout_median' in name or 'PTS' in name or 'REB' in name:
            continue
        show(name, tab)
    print('\nWIN TESTS (pool, primary, scout=0):')
    for t in tests:
        if t.get('cell')=='pool' and t.get('scout_m')==0 and t.get('start_name')=='true_bankroll_mark_PRIMARY':
            print(' ', t['family'], 'winner=', t.get('winner'))
            for s in t['shapes']:
                print('   ', s['shape'], '2x?' , s['meets_2x_across_CI'], 'ratios', s['ratios'])

    out = dict(
        experiment='Exp 91', idea='IDEA-124',
        asof_pt=dt.datetime.now().astimezone().isoformat(timespec='seconds'),
        no_edge='This creates no edge. Tickets are -EV under the Exp 87 haircut. If a real edge appeared, the answer would be Kelly (Kelly is $0 on EV<1).',
        bankroll=BANKROLL, primary_start=PRIMARY_START, grid=GRID,
        mc=dict(npath=NPATH, seed=SEED, horizon_slates=HORIZON, snapshot_slates=SNAP,
                stake=STAKE, floor=FLOOR, goals=[GOAL100, GOAL1000]),
        haircuts=CELLS,
        translation=trans,
        win_tests=tests,
        tables=tables,
        rows=[compact(r) for r in rows],
        scout=dict(confidence='low', n_pairs=52, n_rounds=4, median_m=-0.144, mean_m=-0.189,
                   source='research/market_scout/sweep5_h3b_findings_2026-12-01.md',
                   used_for_selection=False,
                   note='Nov 29 RFQ sessions; CI unstable (rounds<15). Sensitivity only.'),
        construction_note=('CHALK n(M) uses ask 0.93, in-sample for Exp 87. MIDASK n(M) uses ask 0.60 to match Dec 1 H tickets; '
                           'the Exp 87 relative haircut on mid asks is an extrapolation. Nov 28-29 were not used to pick a shape.'),
    )
    path = os.path.join(H, 'exp91_idea124_results.json')
    json.dump(out, open(path, 'w'), indent=1)
    print('wrote', path)

if __name__ == '__main__':
    main()
