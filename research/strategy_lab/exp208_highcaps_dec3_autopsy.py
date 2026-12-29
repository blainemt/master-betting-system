"""Exp 208: cap>=.97/.98, NBA-only cap>=.90 and Dec 3 shared-leg autopsy. Spec exp208_SPEC_exploratory.md. Paper only, read-only."""
import sys, json, collections, datetime
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parents[1]))
src = open(HERE / 'exp207_filters.py').read().split('# ---------------- T')[0]
ns = {'__file__': str(HERE / 'exp207_filters.py'), '__name__': 'exp207_lib'}; exec(compile(src, 'exp207_lib', 'exec'), ns)
T, stat, perday, pick, holm_bh, tipday = ns['T'], ns['stat'], ns['perday'], ns['pick'], ns['holm_bh'], ns['tipday']
B, SEED, RSEED = ns['B'], ns['SEED'], ns['RSEED']
import exp197_lib as L197
rep, G, nl = T.build('report_2026-12-08.json'); assert len(G) == 7280
base = [r for r in G if not r['seed'] and r.get('cal_p') is not None and r.get('ask') is not None and r['cal_p'] >= .80 and r.get('spread') is not None]
for r in base: r['day'] = tipday(r); r['cap'] = min(r['cal_p'], r['ask']); r['fee_'] = r.get('fee') or 0.0
V = {'D97': lambda r: r['cap'] >= .97, 'D98': lambda r: r['cap'] >= .98, 'NBA-D90': lambda r: r['sport'] == 'nba' and r['cap'] >= .90}
SL = {'TRAIN_Dec3_5': lambda d: '2026-12-03' <= d <= '2026-12-05', 'OOS_Dec6_7': lambda d: '2026-12-06' <= d <= '2026-12-07', 'ALL': lambda d: True}
res = dict(spec='exp208_SPEC_exploratory.md', run_at=datetime.datetime.now().isoformat(timespec='seconds'), B=B, seed=SEED); out = {}
for nm, f in V.items():
    one = pick([r for r in base if f(r)], lambda r: (r['sport'], r['game_id'], r['market'], str(r.get('player')), str(r.get('team')), r['side']), RSEED); o = {}
    for sn, sf in SL.items():
        s = [r for r in one if sf(r['day'])]
        if len(s) < 5: o[sn] = dict(n_legs=len(s), sports=dict(collections.Counter(r['sport'] for r in s))); continue
        st = stat(np.array([r['gkey'] for r in s]), np.array([r['ask'] for r in s]), np.array([r['fee_'] for r in s]), np.array([r['y'] for r in s], float), np.random.default_rng(SEED)); ds = sorted({r['day'] for r in s})
        st['IDEA56'] = dict(n_legs=len(s), n_games=st['n_games'], n_days=len(ds), date_min=ds[0], date_max=ds[-1]); st['legs_per_day'] = perday([r['day'] for r in s]); st['sports'] = dict(collections.Counter(r['sport'] for r in s))
        st['flags'] = 'TOO SHORT (n_days<14)' + ('; ' + st['flags'] if st['flags'] else '') + ('; CANNOT BUILD A 40-LEG TICKET (median legs/day < 40)' if st['legs_per_day']['median'] < 40 else '')
        o[sn] = st
    out[nm] = o
res['part1_variants'] = out
e207 = json.load(open(HERE / 'exp207_filters_results.json'))
for sn in SL:
    ps = {k: v['p'] for k, v in e207['T_multiple_testing'][sn].items()}; 
    for k in V:
        if 'p_u_le_0' in out[k].get(sn, {}): ps[k] = out[k][sn]['p_u_le_0']
    res.setdefault('multiple_testing_18_variants', {})[sn] = holm_bh(ps)
# ------- Part 2
df, aud, unm, nrg = L197.load(); d3 = df[df.legdate == '2026-12-03'].copy()
trk = {r['leg']: r for r in G}
d3['leg'] = d3.ticker + ':' + d3.side; d3['spread'] = d3.leg.map(lambda k: trk[k]['spread'] if k in trk else np.nan); d3['gap8'] = d3.leg.map(lambda k: bool(trk[k].get('gap8')) if k in trk else np.nan)
d3['sport'] = d3.ticker.map(lambda t: 'nba' if t.startswith('KXNBA') else ('nhl' if t.startswith('KXNHL') else ('ncaab' if 'NCAAMB' in t else 'other')))
d3['cap'] = np.minimum(d3.cal.astype(float), d3.ask.astype(float))
def keep(row, name):
    known = True
    for p in name.split('+'):
        if p == 'base': continue
        if p == 'A': v = None if row.spread != row.spread else row.spread <= 0.02
        elif p == 'B': v = None if row.gap8 != row.gap8 else (not row.gap8)
        elif p == 'NBA-D90': v = None if row.cap != row.cap else (row.sport == 'nba' and row.cap >= .90)
        else: v = None if row.cap != row.cap else row.cap >= int(p[1:]) / 100
        if v is None: known = False
        elif not v: return 'dropped'
    return 'kept' if known else 'unknown'
names = ['base', 'A', 'B', 'D85', 'D90', 'D95', 'D97', 'D98', 'NBA-D90', 'A+B', 'A+D85', 'A+D90', 'A+D95', 'A+D97', 'B+D85', 'B+D90', 'B+D95', 'B+D97', 'A+B+D85', 'A+B+D90', 'A+B+D95']
shared = {('KXNHLPTS-26DEC03WSHEDM-EDMCMCDAVID97-3', 'no'): 'McDavid PTS 3+ NO', ('KXNHLPTS-26DEC03CHINSH-NSHROREILLY90-2', 'no'): "O'Reilly PTS 2+ NO", ('KXNBAPTS-26DEC03UTAPOR-PORSCISSOKO91-5', 'yes'): 'Cissoko PTS 5+ YES', ('KXNBAREB-26DEC03CLECHI-CHIPWILLIAMS44-2', 'yes'): 'P. Williams REB 2+ YES', ('KXNBAREB-26DEC03CLECHI-CHIIOKORO35-2', 'yes'): 'Okoro REB 2+ YES', ('KXNBAAST-26DEC03UTAPOR-UTAKGEORGE3-4', 'yes'): 'K. George AST 4+ YES'}
shr = {}
for k, lab in shared.items():
    s = d3[(d3.ticker == k[0]) & (d3.side == k[1])]
    if len(s) == 0: shr[lab] = 'not found'; continue
    r = s.iloc[0]
    t = trk.get(r.leg)
    shr[lab] = dict(tickets=int(s.ref.nunique()), all_missed=bool((s.y == 0).all()), ask=None if r.ask != r.ask else round(float(r.ask), 4), cal=None if r.cal != r.cal else round(float(r.cal), 4), cap=None if r.cap != r.cap else round(float(r.cap), 4), spread=None if r.spread != r.spread else round(float(r.spread), 4), gap8=None if r.gap8 != r.gap8 else bool(r.gap8), tracker_row=bool(t),
                    removed_by={nm: keep(r, nm) for nm in names})
res['part2_shared_legs'] = shr; res['part2_book_split_c'] = 'NOT APPLICABLE on 2026-27 legs (no book-split data)'
tn = d3.groupby('ref').y.min(); res['part2_dec3_tickets'] = int(d3.ref.nunique()); res['part2_dec3_tickets_won'] = int((tn == 1).sum())
tbl = {}
for nm in names:
    k = d3.apply(lambda r: keep(r, nm), axis=1); g = d3.assign(k=k)
    def tstat(gg):
        rem = gg[gg.k != 'dropped']; return pd.Series({'kept': int(len(rem)), 'allhit': 1 if (len(rem) > 0 and bool((rem.y == 1).all())) else 0})
    per = g.groupby('ref').apply(tstat)
    miss = g[g.y == 0]; hit = g[g.y == 1]
    tbl[nm] = dict(tickets_saved=int(per.allhit.sum()), tickets=int(len(per)), median_kept_legs=float(per.kept.median()), tickets_with_zero_kept=int((per.kept == 0).sum()),
                   missed_legs_removed=int((miss.k == 'dropped').sum()), missed_legs=int(len(miss)), misses_unknown=int((miss.k == 'unknown').sum()), hitting_legs_removed=int((hit.k == 'dropped').sum()), hitting_legs=int(len(hit)), hits_unknown=int((hit.k == 'unknown').sum()), shared6_removed=sum(1 for v in shr.values() if isinstance(v, dict) and v['removed_by'][nm] == 'dropped'), shared6_unknown=sum(1 for v in shr.values() if isinstance(v, dict) and v['removed_by'][nm] == 'unknown'))
res['part2_filter_table'] = tbl
# shared-leg only variant: drop the 6 shared legs
ks = set(shared); g = d3.assign(sh=[(t, s) in ks for t, s in zip(d3.ticker, d3.side)])
per = g.groupby('ref').apply(lambda gg: bool(len(gg[~gg.sh]) > 0 and (gg[~gg.sh].y == 1).all()))
res['part2_drop_shared6_only'] = dict(tickets_saved=int(per.sum()), tickets=int(len(per)), tickets_carrying_any_shared=int(g.groupby('ref').sh.any().sum()))
json.dump(res, open(HERE / 'exp208_results.json', 'w'), indent=1, default=str); print('ok')
