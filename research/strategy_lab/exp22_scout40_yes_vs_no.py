#!/usr/bin/env python3
"""Strategy Lab Exp 22 (Cycle 14, 2026-11-29 ~4 PM PST): scout #40 (scout-2026-11-29-40, Becker SSRN 7217640)
"YES contracts underperform equal-cost NO on Kalshi (optimism tax, concentrated at longshots)".

PAPER / RESEARCH ONLY. Read-only on data/paper_trial_2026-11-06_to_2026-12-05/days/*/leg_grades_*.json.gz
(frozen ~11 AM pregame ask per side, settled result). No network, no orders.
The maker-vs-taker half of #40 is NOT testable (no maker fills / maker flag on disk) -> parked.

PREREGISTERED SPEC (written before any result was computed this cycle):
- Rows: every graded side (yes AND no), grade in {win,loss}, 0.02 <= ask <= 0.98, dedup (ticker, side), latest grades file per night.
- Per-side excess x = y - ask - fee, fee = 0.07*a*(1-a) per contract (same as Exp 4). Units: points (x*100).
- Fixed split: TRAIN nights 2026-11-06..2026-11-22, TEST nights 2026-11-23..2026-11-28.
- Cost buckets: [.02,.10) [.10,.20) [.20,.30) [.30,.50) [.50,.70) [.70,.90) [.90,.98].
- A (primary, cost-matched): D = sum_b w_b*(mean_x(NO,b) - mean_x(YES,b)), w_b = share of all TEST sides in bucket b
  (buckets need >=1 YES and >=1 NO). Positive D = NO beats YES at equal cost.
- A_long (sub-claim): same D restricted to cost < .30.
- B (paired within ticker, cleanest optimism test): tickers with both sides graded; YES mid m = (askY + 1 - askN)/2;
  stat = mean(y_yes - m). Negative = YES overpriced relative to mid. Also by mid bucket < .30.
- CIs: 95% percentile bootstrap, 4000 reps, seed 22, clustered by GAME (ticker field 2) and separately by NIGHT.
- PASS bars (all required) for "NO beats YES" (A):
    (1) D_test > 0 with BOTH game- and night-clustered CI lower bound > 0;
    (2) D_train > 0 (same sign in train).
  Sub-claim A_long pass: same two bars on cost < .30.
  ACTIONABLE (changes construction) only if additionally the NO side's own test excess (cost-matched pool of NO sides)
  has game-CI lower bound > 0, i.e. NO is an edge, not merely "less bad than YES".
- KILL: D_test game-CI upper < 0, OR D_train and D_test opposite sign with test CI covering 0.
  Otherwise: NOT CONFIRMED (inconclusive).
- Descriptive only (no verdicts): by league x market_type, and by direction.
"""
import json, gzip, glob, os, random, collections
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/exp22_scout40_results.json')
TRAIN_END = '2026-11-22'; TEST_END = '2026-11-28'
BUCKETS = [(.02, .10), (.10, .20), (.20, .30), (.30, .50), (.50, .70), (.70, .90), (.90, .981)]
REPS = 4000

def fee(a): return 0.07 * a * (1 - a)
def bkt(a):
    for lo, hi in BUCKETS:
        if lo <= a < hi: return f'{lo:.2f}-{min(hi,.98):.2f}'

def load():
    rows = []
    for dd in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*'))):
        night = os.path.basename(dd)
        if night > TEST_END: continue
        fs = sorted(glob.glob(dd + '/leg_grades_*.json.gz'))
        if not fs: continue
        seen = set()
        for l in json.load(gzip.open(fs[-1])):
            if l.get('grade') not in ('win', 'loss'): continue
            a = l.get('ask')
            if a is None: continue
            k = (l['ticker'], l.get('side'))
            if k in seen: continue
            seen.add(k)
            parts = l['ticker'].split('-')
            game = parts[1] if len(parts) > 1 else l['ticker']
            rows.append(dict(night=night, ticker=l['ticker'], side=l.get('side'), league=l.get('league'),
                             mtype=l.get('market_type'), market=l.get('market'), direction=l.get('direction'),
                             game=game, a=float(a), y=int(l['grade'] == 'win')))
    return rows

def x(r): return r['y'] - r['a'] - fee(r['a'])

def D_stat(rs, lo=0.0, hi=1.0):
    rs = [r for r in rs if lo <= r['a'] < hi and 0.02 <= r['a'] <= 0.98]
    by = collections.defaultdict(lambda: {'yes': [], 'no': []})
    for r in rs: by[bkt(r['a'])][r['side']].append(x(r))
    ok = {b: v for b, v in by.items() if v['yes'] and v['no']}
    tot = sum(len(v['yes']) + len(v['no']) for v in ok.values())
    if not tot: return None
    return 100 * sum((len(v['yes']) + len(v['no'])) / tot * (np.mean(v['no']) - np.mean(v['yes'])) for v in ok.values())

def side_stat(side, lo=0.0, hi=1.0):
    def f(rs):
        v = [x(r) for r in rs if r['side'] == side and lo <= r['a'] < hi and 0.02 <= r['a'] <= 0.98]
        return 100 * float(np.mean(v)) if v else None
    return f

def boot(rs, stat, key, seed=22):
    """Cluster bootstrap. Stats here are functions of per-(cell) sums and counts, so we aggregate per cluster
    and resample cluster weights (multinomial) -- numerically identical to resampling clusters with replacement."""
    rng = np.random.default_rng(seed)
    cl = sorted({r[key] for r in rs}); ci = {c: i for i, c in enumerate(cl)}
    cells = sorted({stat.cell(r) for r in rs if stat.cell(r) is not None}, key=str); ce = {c: j for j, c in enumerate(cells)}
    S = np.zeros((len(cl), len(cells))); N = np.zeros((len(cl), len(cells)))
    for r in rs:
        c = stat.cell(r)
        if c is None: continue
        S[ci[r[key]], ce[c]] += stat.val(r); N[ci[r[key]], ce[c]] += 1
    W = rng.multinomial(len(cl), [1 / len(cl)] * len(cl), size=REPS)
    SS, NN = W @ S, W @ N
    vals = [stat.agg(dict(zip(cells, SS[i])), dict(zip(cells, NN[i]))) for i in range(REPS)]
    vals = sorted(v for v in vals if v is not None)
    return [round(vals[int(.025 * len(vals))], 3), round(vals[int(.975 * len(vals)) - 1], 3)]

class Stat:
    def __init__(self, cell, val, agg): self.cell, self.val, self.agg = cell, val, agg
    def __call__(self, rs):
        S, N = collections.defaultdict(float), collections.defaultdict(float)
        for r in rs:
            c = self.cell(r)
            if c is None: continue
            S[c] += self.val(r); N[c] += 1
        return self.agg(S, N)

def make_D(lo=0.0, hi=1.0):
    def cell(r):
        if lo <= r['a'] < hi and 0.02 <= r['a'] <= 0.98: return (bkt(r['a']), r['side'])
    def agg(S, N):
        bs = {c[0] for c in N}
        ok = [b for b in bs if N.get((b, 'yes'), 0) > 0 and N.get((b, 'no'), 0) > 0]
        tot = sum(N[(b, 'yes')] + N[(b, 'no')] for b in ok)
        if not tot: return None
        return 100 * sum((N[(b, 'yes')] + N[(b, 'no')]) / tot * (S[(b, 'no')] / N[(b, 'no')] - S[(b, 'yes')] / N[(b, 'yes')]) for b in ok)
    return Stat(cell, x, agg)

def make_side(side, lo=0.0, hi=1.0):
    def cell(r):
        if r['side'] == side and lo <= r['a'] < hi and 0.02 <= r['a'] <= 0.98: return 'k'
    def agg(S, N): return 100 * S['k'] / N['k'] if N.get('k', 0) else None
    return Stat(cell, x, agg)

def make_P(lo=0.0, hi=1.01):
    def cell(p):
        if lo <= p['m'] < hi: return 'k'
    def agg(S, N): return 100 * S['k'] / N['k'] if N.get('k', 0) else None
    return Stat(cell, lambda p: p['y'] - p['m'], agg)

def summarize(rs, stat):
    v = stat(rs)
    return dict(est=None if v is None else round(v, 3), n=len(rs),
                ci_game=boot(rs, stat, 'game'), ci_night=boot(rs, stat, 'night'))

def paired(rows):
    by = collections.defaultdict(dict)
    for r in rows: by[(r['night'], r['ticker'])][r['side']] = r
    out = []
    for (night, t), d in by.items():
        if 'yes' in d and 'no' in d:
            ry, rn = d['yes'], d['no']
            if ry['y'] + rn['y'] != 1: continue  # inconsistent grade; skip
            m = (ry['a'] + 1 - rn['a']) / 2
            out.append(dict(night=night, game=ry['game'], ticker=t, league=ry['league'], mtype=ry['mtype'],
                            m=m, y=ry['y'], spread=ry['a'] + rn['a'] - 1))
    return out

def pstat(lo=0.0, hi=1.01):
    def f(ps):
        v = [p['y'] - p['m'] for p in ps if lo <= p['m'] < hi]
        return 100 * float(np.mean(v)) if v else None
    return f

def verdict(train, test):
    lo_g, hi_g = test['ci_game']; lo_n, hi_n = test['ci_night']
    if test['est'] is not None and test['est'] > 0 and lo_g > 0 and lo_n > 0 and train['est'] > 0: return 'PASS'
    if hi_g < 0 or ((train['est'] > 0) != (test['est'] > 0) and lo_g <= 0 <= hi_g): return 'KILL'
    return 'NOT CONFIRMED'

def main():
    rows = load()
    tr = [r for r in rows if r['night'] <= TRAIN_END]; te = [r for r in rows if TRAIN_END < r['night'] <= TEST_END]
    res = dict(n_rows=len(rows), n_train=len(tr), n_test=len(te),
               train_nights=sorted({r['night'] for r in tr}), test_nights=sorted({r['night'] for r in te}),
               side_counts_test=collections.Counter(r['side'] for r in te if 0.02 <= r['a'] <= 0.98))
    res['A'] = {s: summarize(d, make_D()) for s, d in (('train', tr), ('test', te))}
    res['A']['verdict'] = verdict(res['A']['train'], res['A']['test'])
    fl = make_D(0.0, 0.30)
    res['A_long'] = {s: summarize(d, fl) for s, d in (('train', tr), ('test', te))}
    res['A_long']['verdict'] = verdict(res['A_long']['train'], res['A_long']['test'])
    res['side_excess_test'] = {s: summarize(te, make_side(s)) for s in ('yes', 'no')}
    res['side_excess_test_long'] = {s: summarize(te, make_side(s, 0, .30)) for s in ('yes', 'no')}
    res['side_excess_train'] = {s: {'est': round(make_side(s)(tr), 3)} for s in ('yes', 'no')}
    # buckets table
    tab = {}
    for nm, d in (('train', tr), ('test', te)):
        for lo, hi in BUCKETS:
            for s in ('yes', 'no'):
                v = [x(r) for r in d if r['side'] == s and lo <= r['a'] < hi]
                tab[f'{nm}|{bkt(lo)}|{s}'] = dict(n=len(v), excess_pts=round(100 * float(np.mean(v)), 3) if v else None)
    res['bucket_table'] = tab
    # B paired
    ptr, pte = paired(tr), paired(te)
    res['B'] = {s: summarize(d, make_P()) for s, d in (('train', ptr), ('test', pte))}
    res['B_long'] = {s: summarize(d, make_P(0, .30)) for s, d in (('train', ptr), ('test', pte))}
    res['B_long']['n_test_long'] = sum(1 for p in pte if p['m'] < .30)
    res['B_spread_mean_test'] = round(float(np.mean([p['spread'] for p in pte])), 4) if pte else None
    # descriptive
    desc = {}
    for lg in sorted({r['league'] for r in rows}):
        for mt in sorted({str(r['mtype']) for r in rows}):
            d = [r for r in te if r['league'] == lg and str(r['mtype']) == mt]
            if len(d) >= 200: desc[f'test|{lg}|{mt}'] = summarize(d, make_D())
    res['desc_by_league_mtype'] = desc
    json.dump(res, open(OUT, 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in res.items() if k != 'bucket_table'}, indent=1, default=str))

if __name__ == '__main__':
    main()
