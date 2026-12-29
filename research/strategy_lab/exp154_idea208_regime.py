#!/usr/bin/env python3
"""Exp 154 part A = IDEA-208 maker-tax regime check (Ideas Bot run 57) + V-208a sport-mix residual.
PAPER / READ-ONLY / OFFLINE. Declared before computing:
 * Data: BOOK = 550 non-barred real fills with every leg ask (exp147_ticket_legs.json; PCT = prod(asks)/all-in fill price, y = ln PCT, lp = ln posted = -sum ln ask).
   RECEIPTS = 36 rows of data/real_kalshi_combos.jsonl with filled_pct_of_posted (all-in), posted = posted_mult. Receipts that are also in the book (same MVE ticker) are dropped from RECEIPTS.
 * Regime flag: SPEC A = day >= 2026-11-29 (the user's "post-Nov-28" flag; includes the 13 BARRED Nov 29 receipts, so SHOW-ONLY);
   SPEC B (the one I would act on) = day >= 2026-11-30 with the Nov 29 rows REMOVED (barred days never enter a fit).
 * Models on y = ln PCT: M1 a + b lp + c flag; M2 adds c1 flag*(lp - ln 1081); M3 = M1 on posted >= 1000 (real ~500x+).
 * Inference: stratified day-cluster bootstrap (resample days within pre / post strata), B = 2000, seed 208; row bootstrap and HC OLS shown as sensitivity because the post stratum has only 3-4 days.
 * Frozen curves for the caveat: book log-linear a=1.3599 b=-0.3173 (Exp 153); piecewise points from Exp 153."""
import os, json, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
rng = np.random.default_rng(208); B = 2000
A0, B0 = 1.3599, -0.3173
PW_X = [2.278, 4.074, 5.195, 6.405, 7.384, 9.091]; PW_Y = [.8752, .8236, .7793, .6545, .3554, .0635]
def pw(lp): return float(math.exp(np.interp(lp, PW_X, np.log(PW_Y))))
def ll(lp): return min(1.0, math.exp(A0 + B0 * lp))
D = json.load(open(os.path.join(H, 'exp147_ticket_legs.json')))
book = []
for t in D:
    if t['barred'] is False and len(t['legs']) >= 2 and all(L['ask'] for L in t['legs']):
        lp = -sum(math.log(L['ask']) for L in t['legs']); y = math.log(math.prod(L['ask'] for L in t['legs']) / t['p_fill'])
        book.append(dict(src='book', day=t['night'], lp=lp, y=y, ticker=t['ticker'], posted=math.exp(lp)))
btk = {b['ticker'] for b in book}
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl'))]
rc = [r for r in rows if isinstance(r.get('filled_pct_of_posted'), (int, float)) and isinstance(r.get('posted_mult'), (int, float))]
def sport_of(l):
    t = l.get('ticker') if isinstance(l, dict) else (l[0] if isinstance(l, (list, tuple)) else str(l))
    t = str(t).upper()
    for p, n in (('KXNBA', 'nba'), ('KXNHL', 'nhl'), ('KXNCAAMB', 'ncaamb'), ('KXNCAAB', 'ncaamb'), ('KXNCAAF', 'ncaaf'), ('KXNFL', 'nfl')):
        if t.startswith(p): return n
    return 'other'
def day(r): return str(r.get('ts_pt') or r.get('placed_at') or '')[:10]
rec = []; dropped = 0
for r in rc:
    if r.get('ticker') in btk: dropped += 1; continue
    sp = collections.Counter(sport_of(l) for l in (r.get('legs') or []))
    rec.append(dict(src='receipt', day=day(r), lp=math.log(r['posted_mult']), y=math.log(r['filled_pct_of_posted']), ticker=r.get('ticker'), posted=r['posted_mult'], tag=r.get('tag'), actual=r['filled_pct_of_posted'],
                    n_legs=r.get('n_legs'), mix={k: v for k, v in sp.items()}))
def fitd(X, y):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None); return beta
def design(rs, flagf, inter=False):
    f = np.array([flagf(r['day']) for r in rs], float); lp = np.array([r['lp'] for r in rs]); cols = [np.ones(len(rs)), lp, f]
    if inter: cols.append(f * (lp - math.log(1081)))
    return np.column_stack(cols), np.array([r['y'] for r in rs]), f
def strat_boot(rs, flagf, fn):
    g = collections.defaultdict(list)
    for r in rs: g[(flagf(r['day']), r['day'])].append(r)
    pre = [k for k in g if not k[0]]; post = [k for k in g if k[0]]; out = []
    for _ in range(B):
        ks = [pre[i] for i in rng.integers(0, len(pre), len(pre))] + [post[i] for i in rng.integers(0, len(post), len(post))]
        out.append(fn([r for k in ks for r in g[k]]))
    return np.array(out)
def ci(v): return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
def run(name, rs, flagf):
    X, y, f = design(rs, flagf); b = fitd(X, y); n_post = int(f.sum())
    out = dict(n=len(rs), n_post=n_post, post_days=sorted({r['day'] for r in rs if flagf(r['day'])}), n_days=len({r['day'] for r in rs}),
               date_min=min(r['day'] for r in rs), date_max=max(r['day'] for r in rs), b_lp=round(float(b[1]), 4), c_flag=round(float(b[2]), 4), c_ratio=round(math.exp(b[2]), 3))
    bs = strat_boot(rs, flagf, lambda s: fitd(*design(s, flagf)[:2])[2]); out['c_flag_ci_daycluster'] = ci(bs); out['c_ratio_ci'] = [round(math.exp(v), 3) for v in out['c_flag_ci_daycluster']]
    rowb = []
    for _ in range(B):
        s = [rs[i] for i in rng.integers(0, len(rs), len(rs))]
        if sum(flagf(r['day']) for r in s) == 0: continue
        rowb.append(fitd(*design(s, flagf)[:2])[2])
    out['c_flag_ci_rowboot'] = ci(rowb)
    res = y - X @ b; XtXi = np.linalg.inv(X.T @ X); hc = XtXi @ (X.T * res ** 2) @ X @ XtXi; se = math.sqrt(hc[2, 2])
    out['c_flag_ci_HC0'] = [round(float(b[2] - 1.96 * se), 4), round(float(b[2] + 1.96 * se), 4)]
    # M2 interaction: flag effect at 500x/750x/1000x posted
    X2, y2, f2 = design(rs, flagf, True); b2 = fitd(X2, y2)
    def eff(bb, P): return bb[2] + bb[3] * (math.log(P) - math.log(1081))
    eff_pt = {P: round(float(eff(b2, P)), 4) for P in (1081, 1819, 2631)}
    bs2 = strat_boot(rs, flagf, lambda s: (lambda bb: [eff(bb, P) for P in (1081, 1819, 2631)])(fitd(*design(s, flagf, True)[:2])))
    out['M2_flag_effect_ln'] = {str(P): dict(point=eff_pt[P], ci=ci(bs2[:, i]), ratio=round(math.exp(eff_pt[P]), 3), ratio_ci=[round(math.exp(v), 3) for v in ci(bs2[:, i])]) for i, P in enumerate((1081, 1819, 2631))}
    hi = [r for r in rs if r['posted'] >= 1000]; Xh, yh, fh = design(hi, flagf)
    if fh.sum() >= 2 and (1 - fh).sum() >= 10:
        bh = fitd(Xh, yh); bsh = strat_boot(hi, flagf, lambda s: fitd(*design(s, flagf)[:2])[2])
        out['M3_posted_ge_1000'] = dict(n=len(hi), n_post=int(fh.sum()), post_days=sorted({r['day'] for r in hi if flagf(r['day'])}), c_flag=round(float(bh[2]), 4), c_flag_ci=ci(bsh), ratio=round(math.exp(bh[2]), 3), ratio_ci=[round(math.exp(v), 3) for v in ci(bsh)])
    else: out['M3_posted_ge_1000'] = dict(n=len(hi), n_post=int(fh.sum()), note='too few')
    out['name'] = name; return out
OUT = collections.OrderedDict()
OUT['data'] = dict(n_book=len(book), n_receipt_rows=len(rc), receipts_dropped_as_in_book=dropped, receipts_used=len(rec), receipts_by_day=dict(collections.Counter(r['day'] for r in rec)),
                   book_nights=len({b['day'] for b in book}), book_date_min=min(b['day'] for b in book), book_date_max=max(b['day'] for b in book),
                   book_rows_on_or_after_Nov30=sum(b['day'] >= '2026-11-30' for b in book), book_posted_ge_1000=sum(b['posted'] >= 1000 for b in book), receipts_posted_ge_1000=sum(r['posted'] >= 1000 for r in rec),
                   receipts_posted_ge_1000_by_day=dict(collections.Counter(r['day'] for r in rec if r['posted'] >= 1000)))
allr = book + rec
OUT['specA_flag_ge_Nov29_SHOW_ONLY_includes_barred'] = run('A', allr, lambda d: d >= '2026-11-29')
rb = [r for r in allr if r['day'] != '2026-11-29']
OUT['specB_flag_ge_Nov30_barred_removed'] = run('B', rb, lambda d: d >= '2026-11-30')
# the user's four caveat tickets and the six >=1000 post-Nov-29 receipts vs book curves
cav = []
for r in rec:
    if r['posted'] >= 1000:
        cav.append(dict(tag=r['tag'], day=r['day'], n_legs=r['n_legs'], posted=round(r['posted'], 1), actual=round(r['actual'], 4), book_loglinear=round(ll(r['lp']), 4), book_piecewise=round(pw(r['lp']), 4),
                        above_loglinear=bool(r['actual'] > ll(r['lp'])), above_piecewise=bool(r['actual'] > pw(r['lp'])), resid_ln_vs_loglinear=round(r['y'] - math.log(ll(r['lp'])), 3)))
OUT['receipts_posted_ge_1000_vs_book_curves'] = cav
big = [c for c in cav if c['day'] >= '2026-12-02']
OUT['dec2_posted_ge_1000_summary'] = dict(n=len(big), above_loglinear=sum(c['above_loglinear'] for c in big), above_piecewise=sum(c['above_piecewise'] for c in big),
                                          mean_ln_resid_loglinear=round(float(np.mean([c['resid_ln_vs_loglinear'] for c in big])), 3) if big else None)
# all receipts ex-Nov29: above / below log-linear
rx = [r for r in rec if r['day'] != '2026-11-29']
OUT['receipts_ex_barred_vs_book_curves'] = dict(n=len(rx), days=dict(collections.Counter(r['day'] for r in rx)), above_loglinear=sum(r['actual'] > ll(r['lp']) for r in rx), above_piecewise=sum(r['actual'] > pw(r['lp']) for r in rx),
                                                 mean_resid_ln_loglinear=round(float(np.mean([r['y'] - math.log(ll(r['lp'])) for r in rx])), 3), mean_resid_ln_piecewise=round(float(np.mean([r['y'] - math.log(pw(r['lp'])) for r in rx])), 3))
# V-208a sport mix residual (receipts ex-barred, residual vs book log-linear); row bootstrap (few days)
sports = ['nba', 'nhl', 'ncaamb', 'nfl']
def share(r, s): n = sum(r['mix'].values()); return r['mix'].get(s, 0) / n if n else 0.0
mixrows = [r for r in rx if r['mix']]
cnt = {s: float(np.mean([share(r, s) for r in mixrows])) for s in sports}
def mixfit(rs):
    Xs = np.column_stack([np.ones(len(rs))] + [[share(r, s) for r in rs] for s in ('nhl', 'ncaamb', 'nfl')] + [[r['lp'] for r in rs]]); ys = np.array([r['y'] for r in rs]); return fitd(Xs, ys)
if len(mixrows) >= 12:
    bm = mixfit(mixrows); bsm = np.array([mixfit([mixrows[i] for i in rng.integers(0, len(mixrows), len(mixrows))]) for _ in range(B)])
    OUT['V208a_sport_mix'] = dict(n=len(mixrows), days=dict(collections.Counter(r['day'] for r in mixrows)), mean_leg_share=cnt, note='ln actual PCT on NHL/CBB/NFL leg share (NBA base) + ln posted; receipts ex-barred; ROW bootstrap (only 3 days)',
                                  coef_nhl_share=[round(float(bm[1]), 3), ci(bsm[:, 1])], coef_ncaamb_share=[round(float(bm[2]), 3), ci(bsm[:, 2])], coef_nfl_share=[round(float(bm[3]), 3), ci(bsm[:, 3])], coef_lnposted=[round(float(bm[4]), 3), ci(bsm[:, 4])])
json.dump(OUT, open(os.path.join(H, 'exp154_idea208_results.json'), 'w'), indent=1)
print(json.dumps(OUT, indent=1)[:9000])
