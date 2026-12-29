#!/usr/bin/env python3
"""Strategy Lab Exp 1: RFQ fill haircut model + fill-adjusted EV for big Kalshi parlays (PAPER research, read-only).
Inputs: research/strategy_lab/rfq_quotes.json (rfq_collect.py), research/strategy_lab/real_legs_graded.json (collect_legs.py),
        paper-trial leg grades (data/paper_trial_.../days/*/leg_grades_*.json.gz).
ratio = quoted multiplier / posted multiplier (posted = 1/prod asks).  EV per $1 staked for a k-leg parlay of legs in an ask band:
   EV = ratio_hat(k, one-per-game, log_posted) / (1+fee) * prod(hit_i/ask_i) - 1,  prod approximated by (hit_band/ask_band)^k
   (independence; same-game correlation ignored, which flatters many-legs-per-game builds).
Output: research/strategy_lab/exp1_results.json
"""
import json, os, glob, gzip, math, collections
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/exp1_results.json')
rng = np.random.default_rng(20261128)

def pct(v, q): return round(float(np.percentile(v, q)), 4)

def load_rfqs():
    R = json.load(open(os.path.join(ROOT, 'research/strategy_lab/rfq_quotes.json')))
    return R

def fees_ratio():
    rs = []
    for f in glob.glob(os.path.join(ROOT, 'data/real_bets/*receipt*.json')):
        try: d = json.load(open(f))
        except Exception: continue
        d = d.get('receipt', d) if isinstance(d, dict) else {}
        if isinstance(d, dict) and d.get('fees') and d.get('stake') and d['stake'] > d['fees']:
            rs.append(d['fees'] / (d['stake'] - d['fees']))
    return rs

def design(rows):
    X = np.array([[1.0, r['legs']['n_legs'], r['legs']['one_per_game'], r['legs']['log_posted']] for r in rows])
    y = np.log(np.array([r['ratio'] for r in rows]))
    return X, y

def ols(X, y):
    b, *_ = np.linalg.lstsq(X, y, rcond=None); return b

def leg_bands():
    """per ask band: hit rate and mean ask, for (a) paper-trial pick-side legs with model>=ask and model>=0.75 style rule,
    (b) real ticket legs.  Night clustered for bootstrap."""
    bands = [(0.70, 0.75), (0.75, 0.80), (0.80, 0.85), (0.85, 0.90), (0.90, 0.95), (0.95, 0.99)]
    paper = []
    for dd in sorted(glob.glob(os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days/2026-*'))):
        fs = sorted(glob.glob(dd + '/leg_grades_*.json.gz'))
        if not fs: continue
        for l in json.load(gzip.open(fs[-1])):
            if l.get('grade') not in ('win', 'loss') or l.get('ask') is None or l.get('model_p') is None: continue
            if l['model_p'] < l['ask']: continue     # builder rule: model at or above ask
            paper.append(dict(night=os.path.basename(dd), ask=l['ask'], y=int(l['grade'] == 'win'), sport=l.get('league')))
    real = [dict(night=r['date'], ask=r['ask'], y=r['hit'], sport=r['sport']) for r in json.load(open(os.path.join(ROOT, 'research/strategy_lab/real_legs_graded.json')))
            if r.get('hit') is not None and r.get('ask') and 0 < r['ask'] < 1]
    return bands, dict(paper=paper, real=real)

def band_stats(rows, bands):
    out = {}
    for lo, hi in bands:
        s = [r for r in rows if lo <= r['ask'] < hi]
        if not s: continue
        out[f'{lo:.2f}-{hi:.2f}'] = dict(n=len(s), nights=len({r['night'] for r in s}), hit=sum(r['y'] for r in s) / len(s), ask=sum(r['ask'] for r in s) / len(s))
    return out

def boot_band(rows, bands, reps):
    nights = sorted({r['night'] for r in rows}); by = collections.defaultdict(list)
    for r in rows: by[r['night']].append(r)
    res = []
    for _ in range(reps):
        s = [x for i in rng.integers(0, len(nights), len(nights)) for x in by[nights[i]]]
        res.append(band_stats(s, bands))
    return res

def main():
    out = {}
    R = load_rfqs()
    out['rfq_all'] = dict(n=len(R), n_with_legs=sum(1 for r in R if r['legs']), n_placed=sum(r['placed'] for r in R),
                          ratio_pcts={q: pct([r['ratio'] for r in R], q) for q in (5, 10, 25, 50, 75, 90, 95)},
                          n_ratio_gt_1p2=sum(1 for r in R if r['ratio'] > 1.2))
    # best quote vs others (maker competition)
    mq = [r for r in R if r['n_quotes'] >= 2]
    out['quotes_per_rfq'] = dict(n_rfqs_with_quote_lists=len(mq), median_n_quotes=float(np.median([r['n_quotes'] for r in mq])) if mq else None,
                                 median_best=pct([r['quotes'][0] for r in mq], 50) if mq else None, median_second=pct([r['quotes'][1] for r in mq], 50) if mq else None)
    M = [r for r in R if r['date'] and r['legs'] and r['legs'].get('log_posted') is not None and 0 < r['ratio'] <= 1.2]
    M.sort(key=lambda r: r['date'] or '')
    out['model_rows'] = len(M)
    # descriptive by leg count / one-per-game
    desc = {}
    for name, f in (('legs<=10', lambda r: r['legs']['n_legs'] <= 10), ('legs11-20', lambda r: 10 < r['legs']['n_legs'] <= 20),
                    ('legs21-35', lambda r: 20 < r['legs']['n_legs'] <= 35), ('legs36+', lambda r: r['legs']['n_legs'] > 35),
                    ('one_per_game', lambda r: r['legs']['one_per_game'] == 1), ('multi_per_game', lambda r: r['legs']['one_per_game'] == 0),
                    ('posted<100x', lambda r: r['legs']['log_posted'] < math.log(100)), ('posted100-1000x', lambda r: math.log(100) <= r['legs']['log_posted'] < math.log(1000)),
                    ('posted>=1000x', lambda r: r['legs']['log_posted'] >= math.log(1000))):
        s = [r['ratio'] for r in M if f(r)]
        if s: desc[name] = dict(n=len(s), median=pct(s, 50), p10=pct(s, 10), p90=pct(s, 90), mean=round(float(np.mean(s)), 4))
    out['ratio_by_group'] = desc
    # one-per-game controlled comparison: within similar leg counts
    X, y = design(M)
    b = ols(X, y)
    dates = sorted({r['date'] for r in M}); idx = {d: [i for i, r in enumerate(M) if r['date'] == d] for d in dates}
    bs = []
    for _ in range(2000):
        s = [i for j in rng.integers(0, len(dates), len(dates)) for i in idx[dates[j]]]
        if len({M[i]['legs']['one_per_game'] for i in s}) < 2: continue
        bs.append(ols(X[s], y[s]))
    bs = np.array(bs)
    names = ['intercept', 'per_leg', 'one_per_game', 'per_log_posted']
    out['ratio_regression_log'] = dict(formula='ln(ratio) = b0 + b1*n_legs + b2*one_per_game + b3*ln(posted_mult)', n=len(M), dates=len(dates),
                                      coef={k: round(float(v), 4) for k, v in zip(names, b)},
                                      ci95_date_cluster={k: [pct(bs[:, i], 2.5), pct(bs[:, i], 97.5)] for i, k in enumerate(names)},
                                      r2=round(float(1 - np.sum((y - X @ b) ** 2) / np.sum((y - y.mean()) ** 2)), 3))
    # chronological check
    cut = dates[int(round(0.7 * len(dates)))]
    tr = [i for i, r in enumerate(M) if r['date'] < cut]; te = [i for i, r in enumerate(M) if r['date'] >= cut]
    btr = ols(X[tr], y[tr])
    pred = np.exp(X[te] @ btr); act = np.exp(y[te]); naive = np.median(np.exp(y[tr]))
    out['ratio_chrono'] = dict(train_dates=f'{dates[0]}..{dates[dates.index(cut)-1]}', test_dates=f'{cut}..{dates[-1]}', n_train=len(tr), n_test=len(te),
                               mae_model=round(float(np.mean(np.abs(pred - act))), 4), mae_naive_median=round(float(np.mean(np.abs(naive - act))), 4),
                               coef_train={k: round(float(v), 4) for k, v in zip(names, btr)})
    fr = fees_ratio(); fee = float(np.median(fr)) if fr else 0.07
    out['fee_over_cost'] = dict(n=len(fr), median=round(fee, 4), p10=pct(fr, 10) if fr else None, p90=pct(fr, 90) if fr else None)
    # EV grid
    bands, pools = leg_bands()
    out['ev'] = {}
    for pname, rows in pools.items():
        bst = band_stats(rows, bands); boots = boot_band(rows, bands, 1000)
        grid = {}
        for bk, st in bst.items():
            r_leg = st['hit'] / st['ask']
            cells = []
            for k in (3, 5, 8, 10, 15, 20, 25, 30, 40, 50, 60):
                lp = -k * math.log(st['ask'])
                for opg in (1, 0):
                    ratio_hat = min(math.exp(b @ np.array([1, k, opg, lp])), 1.0)
                    ev = ratio_hat / (1 + fee) * r_leg ** k - 1
                    # bootstrap: joint over leg-band nights and ratio coefficients
                    evs = []
                    for j in range(len(boots)):
                        sb = boots[j].get(bk)
                        if not sb: continue
                        bb = bs[j % len(bs)]
                        rh = min(math.exp(bb @ np.array([1, k, opg, lp])), 1.0)
                        evs.append(rh / (1 + fee) * (sb['hit'] / sb['ask']) ** k - 1)
                    cells.append(dict(k=k, one_per_game=opg, posted_mult=round(math.exp(lp), 1), ratio_hat=round(ratio_hat, 4),
                                      allin_mult=round(math.exp(lp) * ratio_hat / (1 + fee), 1), p_win_indep=round(st['hit'] ** k, 6),
                                      ev_per_dollar=round(ev, 4), ev_ci95=[pct(evs, 2.5), pct(evs, 97.5)] if evs else None))
            grid[bk] = dict(leg_n=st['n'], nights=st['nights'], hit=round(st['hit'], 4), ask=round(st['ask'], 4), hit_over_ask=round(r_leg, 4), cells=cells)
        out['ev'][pname] = grid
    # realized ticket check: placed RFQs whose legs are all graded
    G = {}
    for r in json.load(open(os.path.join(ROOT, 'research/strategy_lab/real_legs_graded.json'))):
        if r.get('hit') is not None: G[(r['ticker'], r['side'])] = r['hit']
    tk = []
    seen = set()
    for r in R:
        if not (r['placed'] and r['legs'] and r['legs'].get('tickers')): continue
        key = tuple(sorted(map(tuple, r['legs']['tickers'])))
        if key in seen: continue
        hits = [G.get(tuple(t)) for t in r['legs']['tickers']]
        if any(h is None for h in hits): continue
        seen.add(key)
        allin = (math.exp(r['legs']['log_posted']) * r['ratio'] / (1 + fee)) if r['legs'].get('log_posted') else None
        tk.append(dict(date=r['date'], n_legs=len(hits), legs_hit=sum(hits), won=int(all(hits)), allin=allin, ratio=r['ratio'],
                       p_mkt=math.exp(-r['legs']['log_posted']) if r['legs'].get('log_posted') else None))
    out['realized_tickets'] = dict(n=len(tk), wins=sum(t['won'] for t in tk),
                                   expected_wins_at_market_asks=round(sum(t['p_mkt'] for t in tk if t['p_mkt']), 3),
                                   breakeven_wins_at_allin=round(sum(1 / t['allin'] for t in tk if t['allin']), 3),
                                   median_legs=float(np.median([t['n_legs'] for t in tk])) if tk else None,
                                   median_miss=float(np.median([t['n_legs'] - t['legs_hit'] for t in tk])) if tk else None,
                                   lost_by_one=sum(1 for t in tk if t['n_legs'] - t['legs_hit'] == 1),
                                   realized_roi_flat_at_allin=round(sum(t['won'] * t['allin'] - 1 for t in tk if t['allin']) / max(1, sum(1 for t in tk if t['allin'])), 4),
                                   tickets=tk)
    json.dump(out, open(OUT, 'w'), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != 'ev'}, indent=1))
    for pname, g in out['ev'].items():
        print('==', pname)
        for bk, st in g.items():
            best = max(st['cells'], key=lambda c: c['ev_per_dollar'])
            c100 = [c for c in st['cells'] if c['allin_mult'] >= 100 and c['one_per_game'] == 1]
            print(bk, 'n', st['leg_n'], 'hit/ask', st['hit_over_ask'], 'best', best['k'], best['one_per_game'], best['ev_per_dollar'], best['ev_ci95'],
                  '| first>=100x 1pg:', (c100[0]['k'], c100[0]['allin_mult'], c100[0]['ev_per_dollar'], c100[0]['ev_ci95']) if c100 else None)

if __name__ == '__main__':
    main()
