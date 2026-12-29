#!/usr/bin/env python3
"""Exp 153 part B/C = IDEA-184 honest per-rung EV + Blaine 10:51 PM PT head-to-head (few cheap legs vs long chalk stacks).
PAPER / READ-ONLY / OFFLINE.  Declared before computing:
 * Fill curve (after-fee share of posted): book = 550 real fills (exp147_ticket_legs.json): ln PCT = a + b ln posted, night-cluster
   bootstrap B=2000 seed 184; leave-one-night-out range. Receipts = 36 jsonl rows with filled_pct_of_posted (all-in): Ideas fit and
   leave-one-day-out (sessions = placement day) predictions per receipt.
 * Rungs: real 50/100/250/500/750/1000x at Ideas posted 56/137/444/1081/1819/2631 (also the posted my book curve implies).
 * Leg pools (NBA+NHL, Nov 6-27; Nov 28-29 shown nowhere here): CHEAP = k_legs ask .50-.60; CHALK = k_legs ask .85-.90 (k_legs caps at .90)
   UNION exp43 graded sides .90-.99 (no model_p -> assumed to clear every floor <= .85; flagged). Floors on calibrated p (Exp 144 cal):
   none/.70/.75/.80/.85. Leg factor h = sum(y)/sum(ask) ex-fee, game-clustered.
 * Construction: n = ceil(ln posted / ln(1/geo-mean ask)); P(all-hit) at ask = 1/posted; at h=.9841: .9841^n/posted; at measured h: h^n/posted.
   EV per $1 all-in = PCT(posted) x h^n (PCT includes the single combo fee). CI = independent draws of PCT-fit and h bootstraps.
 * Feasibility: per night, distinct players eligible (one leg per player); feasible if >= n. Share of 17-21 nights feasible.
 * Cost cuts (multiplicative on EV, central values only): skip-rise filter (Exp 147: chalk -1.96 -> -1.75c, cheap/mid -2.63 -> -2.53c per leg)
   and pair packing (Exp 153 lifts per pair: chalk NO .80-.90 1.0239; cheap YES .55-.75 1.0883 gross; maker same-player charge from
   RFQ quotes exp(-0.436 x 1) = .647 for an all-pairs ticket, day-boot CI [.430, 1.416]) -> shown gross and net."""
import os, sys, json, math, collections
import numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
rng = np.random.default_rng(184); B = 2000
def ci(v): return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
OUT = collections.OrderedDict()
# ---- fill curve on the book
D = json.load(open(os.path.join(H, 'exp147_ticket_legs.json')))
P = [t for t in D if t['barred'] is False and len(t['legs']) >= 2 and all(L['ask'] for L in t['legs'])]
for t in P: t['lp'] = -sum(math.log(L['ask']) for L in t['legs']); t['y'] = math.log(math.prod(L['ask'] for L in t['legs']) / t['p_fill'])
def fit(ts): x = np.array([t['lp'] for t in ts]); y = np.array([t['y'] for t in ts]); b, a = np.polyfit(x, y, 1); return a, b
a0, b0 = fit(P); g = collections.defaultdict(list)
EDGES = [0, math.log(30), math.log(100), math.log(300), math.log(1000), math.log(3000), 99]
def curve(ts):
    xs, ys = [], []
    for lo, hi in zip(EDGES[:-1], EDGES[1:]):
        s = [t for t in ts if lo <= t['lp'] < hi]
        if len(s) >= 3: xs.append(float(np.mean([t['lp'] for t in s]))); ys.append(float(np.mean([t['y'] for t in s])))
    return np.array(xs), np.array(ys)
def pct_at(cv, lp): return float(math.exp(np.interp(lp, cv[0], cv[1])))  # flat beyond the end bins (no extrapolation)
for t in P: g[t['night']].append(t)
ks = sorted(g); FB = np.array([fit([t for i in rng.integers(0, len(ks), len(ks)) for t in g[ks[i]]]) for _ in range(B)])
lono = np.array([fit([t for t in P if t['night'] != k]) for k in ks])
CV0 = curve(P); CVB = [curve([t for i in rng.integers(0, len(ks), len(ks)) for t in g[ks[i]]]) for _ in range(B)]
RUNGS = {50: 56, 100: 137, 250: 444, 500: 1081, 750: 1819, 1000: 2631}
IDEAS = (0.768, -0.220)
fc = dict(piecewise_points=None, book_fit=dict(a=round(a0, 4), b=round(b0, 4), b_ci=ci(FB[:, 1]), n=len(P), n_days=len(ks)), ideas_receipts_fit=dict(a=IDEAS[0], b=IDEAS[1]),
          ideas_rfq_slope=dict(b=-0.260, ci=[-0.383, -0.146]), rungs={})
for M_, Pp in RUNGS.items():
    lp = math.log(Pp); pct = math.exp(a0 + b0 * lp); bb = np.exp(FB[:, 0] + FB[:, 1] * lp); ll = np.exp(lono[:, 0] + lono[:, 1] * lp)
    pct_i = math.exp(IDEAS[0] + IDEAS[1] * lp)
    P_book = math.exp((math.log(M_) - a0) / (1 + b0))  # posted the book curve needs for real M
    pw = pct_at(CV0, lp); pwb = np.array([pct_at(c, lp) for c in CVB])
    fc['rungs'][M_] = dict(posted_ideas=Pp, PCT_piecewise=round(pw, 4), PCT_piecewise_ci=ci(pwb), real_mult_piecewise=round(Pp * pw, 1), PCT_book=round(pct, 4), PCT_book_ci=ci(bb), PCT_book_LONO_range=[round(float(ll.min()), 4), round(float(ll.max()), 4)],
                           real_mult_book=round(Pp * pct, 1), PCT_ideas=round(pct_i, 4), posted_needed_book_curve=round(P_book, 1))
fc['piecewise_points'] = dict(ln_posted=[round(v, 3) for v in CV0[0]], PCT=[round(math.exp(v), 4) for v in CV0[1]], note='H2H EV uses this piecewise curve (log-linear fit exceeds 1 below ~70x posted, an extrapolation artifact)')
OUT['fill_curve'] = fc
# receipts: Ideas fit, leave-one-day-out per receipt
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl'))]
rc = [r for r in rows if isinstance(r.get('filled_pct_of_posted'), (int, float)) and isinstance(r.get('posted_mult'), (int, float))]
def day(r): return str(r.get('placed_at') or r.get('ts_pt') or r.get('created') or '')[:10] or (r.get('order', {}).get('created_time', '')[:10])
for r in rc: r['_d'] = day(r)
recs = []
for r in rc:
    tr = [x for x in rc if x['_d'] != r['_d']]
    if len(tr) < 5: continue
    b, a = np.polyfit(np.log([x['posted_mult'] for x in tr]), np.log([x['filled_pct_of_posted'] for x in tr]), 1)
    recs.append(dict(tag=r.get('tag'), day=r['_d'], n_legs=r.get('n_legs'), posted=r['posted_mult'], actual=r['filled_pct_of_posted'],
                     pred_lodo=round(math.exp(a + b * math.log(r['posted_mult'])), 4), pred_book=round(math.exp(a0 + b0 * math.log(r['posted_mult'])), 4)))
OUT['receipts_lodo'] = dict(n=len(recs), days=dict(collections.Counter(r['day'] for r in recs)),
                            mae_lodo=round(float(np.mean([abs(r['actual'] - r['pred_lodo']) for r in recs])), 4) if recs else None,
                            mae_book=round(float(np.mean([abs(r['actual'] - r['pred_book']) for r in recs])), 4) if recs else None, rows=recs)
# ---- leg pools
src = open(os.path.join(H, 'exp144_model_floor_75_vs_80.py')).read(); cut = src.index('def gstats'); e = {'__file__': os.path.join(H, 'exp144_model_floor_75_vs_80.py')}
exec(compile(src[:cut], 'e144', 'exec'), e)
K = e['load'](); K = K[(K.league.isin(['nba', 'nhl'])) & (K.day <= '2026-11-27')].copy()
K['seg'] = K.ticker.str.split('-').str[1]; K['cl'] = K.day + '|' + K.seg; K['pl'] = K.seg + '|' + K.ticker.str.split('-').str[2]
G43 = pd.read_csv(os.path.join(H, 'exp43_cache/graded_sides.csv')); G43 = G43[(G43.day <= '2026-11-27') & (G43.a >= 0.90) & (G43.a <= 0.99)].copy()
G43['seg'] = G43.ticker.str.split('-').str[1]; G43['cl'] = G43.day + '|' + G43.seg; G43['pl'] = G43.seg + '|' + G43.ticker.str.split('-').str[2]
G43 = G43.rename(columns={'a': 'ask'})[['day', 'cl', 'pl', 'ask', 'y']]
def pool(kind, floor):
    if kind == 'cheap':
        x = K[(K.ask >= 0.50) & (K.ask <= 0.60)]
        if floor: x = x[x.cal >= floor]
        return x[['day', 'cl', 'pl', 'ask', 'y']]
    x = K[(K.ask >= 0.85) & (K.ask <= 0.90)]
    if floor: x = x[x.cal >= floor]
    return pd.concat([x[['day', 'cl', 'pl', 'ask', 'y']], G43])
def hboot(x):
    s = x.groupby('cl').agg(y=('y', 'sum'), a=('ask', 'sum')); yv, av = s.y.values, s.a.values; n = len(s)
    idx = rng.integers(0, n, (B, n)); return yv.sum() / av.sum(), yv[idx].sum(1) / av[idx].sum(1)
SKIP = {'cheap': 1 + 0.001 / 0.55, 'chalk': 1 + 0.0021 / 0.92}
PAIR = {'cheap': dict(lift=1.0883, side='YES .55-.75 pairs'), 'chalk': dict(lift=1.0239, side='NO .80-.90 pairs')}
MAKER_SP = 0.647
H2H = {}
for floor in (None, 0.70, 0.75, 0.80, 0.85):
    fk = 'none' if floor is None else f'{int(floor * 100)}'
    H2H[fk] = {}
    for kind in ('cheap', 'chalk'):
        x = pool(kind, floor)
        if len(x) < 50: H2H[fk][kind] = dict(n_legs_pool=int(len(x)), note='pool too thin / floor makes shape infeasible'); continue
        h, hb = hboot(x); ga = math.exp(float(np.log(x.ask).mean()))
        elig = x.drop_duplicates(['day', 'pl']).groupby('day').size()
        rowk = dict(pool_legs=int(len(x)), pool_days=int(x.day.nunique()), pool_games=int(x.cl.nunique()), geo_mean_ask=round(ga, 4), h=round(float(h), 4), h_ci=ci(hb),
                    eligible_players_per_night_median=float(elig.median()), share_floor_pass_vs_nofloor=None, rungs={})
        for M_, Pp in RUNGS.items():
            n = math.ceil(math.log(Pp) / math.log(1 / ga)); lp = math.log(Pp)
            pctb = np.array([pct_at(c, lp) for c in CVB]); pct = pct_at(CV0, lp)
            ev = pct * h ** n; evb = rng.permutation(pctb) * hb ** n
            feas = float((elig >= n).mean())
            pairs = n // 2; gross = ev * PAIR[kind]['lift'] ** pairs
            rowk['rungs'][M_] = dict(posted=Pp, legs=n, P_allhit_ask=round(1 / Pp, 6), P_allhit_h09841=round(0.9841 ** n / Pp, 6), P_allhit_measured_h=round(h ** n / Pp, 6),
                                     PCT=round(pct, 4), EV=round(ev, 4), EV_ci=ci(evb), feasible_share_nights=round(feas, 3),
                                     EV_with_skip_filter=round(ev * SKIP[kind] ** n, 4), EV_pairpacked_gross=round(gross, 4),
                                     EV_pairpacked_net_maker_charge=round(gross * MAKER_SP, 4))
        H2H[fk][kind] = rowk
OUT['head_to_head'] = H2H
OUT['notes'] = dict(chalk_pool='k_legs .85-.90 (cal floor applied) + exp43 .90-.99 (no model_p; assumed to clear floors) -- floors only bind on the .85-.90 part',
                    cheap_pool='k_legs .50-.60, cal floor applied; for YES cal is ask-anchored so cheap YES almost never clears .70+',
                    pair_lifts='Exp 153 primary; cheap YES lift is mostly PTS+3PT (1.252/pair); excluding PTS+3PT 1.048',
                    pool_json='Dec 2 pool.json floor feasibility: see Exp 145 + Ideas Bot correction (not recomputed here)')
json.dump(OUT, open(os.path.join(H, 'exp153_rungs_h2h_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT['fill_curve'], indent=0)); print(json.dumps({k: v for k, v in OUT['receipts_lodo'].items() if k != 'rows'}))
for fk, v in H2H.items():
    for kind, r in v.items():
        if 'rungs' not in r: print(fk, kind, r); continue
        print(fk, kind, {k: r[k] for k in r if k != 'rungs'})
        for M_, q in r['rungs'].items(): print('    ', M_, json.dumps(q))
