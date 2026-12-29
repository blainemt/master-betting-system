#!/usr/bin/env python3
"""Exp 85 = IDEA-120: ticket-level MKTCAL product vs devigged-ask product vs stored model_joint. DESCRIPTIVE, no prereg.
PAPER / READ-ONLY, no network. Named 85 because exp84_scout126_* already took 84.

Declared before computing:
 - Frozen MKTCAL from Exp 83, NO refit: q = BetaCDF(m; alpha=1.074585270543078, beta=1.0621377661062896), params fit on train 2026-11-06..11-20.
   Exp 83 OOS included Nov 28; those train params do not. Tickets on 2026-11-28/29 are shown separately and never used to pick a verdict.
 - Tickets = Exp 67: distinct (market ticker, side); last settlement wins; cash-outs (closed_early) excluded. Night = Exp 67 placement PT date.
 - Sources (read-only): research/model_continuous/round_225/paired.jsonl (per-leg ask + model p + hit); exp73_idea107_legs.json joined by ticket
   (adds tickets not in the 225 file; candle ask); research/risk/typed_tickets.json model_joint; exp67_idea104_tickets.json settlement.
 - Coverage is printed first: n tickets with per-leg asks, with stored model_joint, with settlement; Ideas Bot noted only 2 with model_joint and
   settlement dollars — we recount rather than assume that. If model_joint coverage is too thin, compare ask-product vs MKTCAL on all covered
   tickets and label the model_joint arm TOO THIN.
 - Leg probability m: Exp 83 used m = ask/(yes_ask+no_ask). These ticket legs files / Exp 73 candles store only the traded-side ask, so a two-sided
   multiplicative devig is impossible. m = clip(ask, 1e-6, 1-1e-6). The 'devigged-ask product' here is therefore the RAW ASK PRODUCT. Stated in
   the output. Paired.jsonl ask_field includes ask_now / market_ask (fields Exp 19b does not use); those are used as stored and counted.
 - Joints (independence product of legs, dropping duplicate_in_ticket rows and legs without an ask):
     (1) ASK    = prod m
     (2) MKTCAL = prod BetaCDF(m; frozen alpha, beta)
     (3) MODEL  = stored model_joint (not recomputed), only when present
 - Metrics: ticket log loss LL = -(y log q + (1-y) log(1-q)), y = 1 if the ticket won; expected wins = sum q; actual wins = sum y.
   Ticket-clustered percentile bootstrap B 2000 seed 85 on mean LL and on LL diffs (MKTCAL-ASK, MKTCAL-MODEL, ASK-MODEL; negative = first better)
   and on (expected - actual) wins. By n_legs: <=5 / 6-15 / 16+.
 - IDEA-56: date_min, date_max, n_days, n_games on every cell; n_days < 14 -> TOO SHORT.
 - Win (descriptive only; no standing-order or builder change): MKTCAL beats MODEL (LL-diff CI excludes 0) AND beats ASK. A tie with ASK
   keeps the current standing-order basis (ask / fill-implied joint).
"""
import os, json, math, collections
import numpy as np
from scipy.stats import beta as Beta
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
ALPHA, BETA = 1.074585270543078, 1.0621377661062896  # Exp 83 frozen MKTCAL, train 11-06..11-20
EPS, QEPS = 1e-6, 1e-15
BAR = ('2026-11-28', '2026-11-29')
clipm = lambda x: float(np.clip(x, EPS, 1 - EPS))
mktcal = lambda m: float(np.clip(Beta.cdf(clipm(m), ALPHA, BETA), EPS, 1 - EPS))
def ll_one(y, q):
    q = min(max(float(q), QEPS), 1 - QEPS)
    return -(y * math.log(q) + (1 - y) * math.log(1 - q))
def nlk(n): return '<=5' if n <= 5 else ('6-15' if n <= 15 else '16+')

T67 = {t['ticker']: t for t in json.load(open(os.path.join(H, 'exp67_idea104_tickets.json')))}
TT = {x['ticker']: x for x in json.load(open(os.path.join(R, 'research/risk/typed_tickets.json')))}
P225 = [json.loads(l) for l in open(os.path.join(R, 'research/model_continuous/round_225/paired.jsonl')) if l.strip()]
L73 = json.load(open(os.path.join(H, 'exp73_idea107_legs.json')))

# --- build ticket records ---
by225 = collections.defaultdict(list)
for r in P225: by225[r['ticket']].append(r)
ask_fields = collections.Counter(r['ask_field'] for r in P225)

def rec_225(ticker, legs):
    e = T67.get(ticker) or {}; tt = TT.get(ticker) or {}
    use = [r for r in legs if not r.get('duplicate_in_ticket') and r.get('ask') is not None]
    if not use or e.get('status') != 'settled' or e.get('won') is None: return None
    ms = [clipm(r['ask']) for r in use]
    return dict(ticker=ticker, src='round_225', night=e['night'], barred=e['night'] in BAR, won=int(bool(e['won'])),
                p_fill=e.get('p_fill'), n_legs=len(use), games=sorted({r['game'] for r in use}),
                ask_fields=dict(collections.Counter(r['ask_field'] for r in use)),
                q_ask=float(np.prod(ms)), q_mktcal=float(np.prod([mktcal(m) for m in ms])),
                q_model=tt.get('model_joint') if tt.get('model_joint') not in (None, '') else None,
                model_p_prod=float(np.prod([clipm(r['p']) for r in use if r.get('p') is not None])) if all(r.get('p') is not None for r in use) else None)

tix = [rec_225(t, v) for t, v in by225.items()]
tix = [t for t in tix if t]
have225 = {t['ticker'] for t in tix}

# Exp 73 extras: complete priced binary tickets not already in 225
by73 = collections.defaultdict(list)
for r in L73:
    if r['ticket'] not in have225: by73[r['ticket']].append(r)
extra = []
for t, legs in by73.items():
    e = T67.get(t) or {}; tt = TT.get(t) or {}
    use = [r for r in legs if r.get('a') is not None and r.get('y') is not None]
    if not use or e.get('status') != 'settled' or e.get('won') is None: continue
    # require every listed leg priced (no silent drop that would inflate the product)
    if any(r.get('a') is None or r.get('y') is None for r in legs): continue
    ms = [clipm(r['a']) for r in use]
    extra.append(dict(ticker=t, src='exp73', night=e['night'], barred=e['night'] in BAR, won=int(bool(e['won'])),
                      p_fill=e.get('p_fill'), n_legs=len(use), games=sorted({r['game'] for r in use}),
                      ask_fields={'exp73_candle': len(use)},
                      q_ask=float(np.prod(ms)), q_mktcal=float(np.prod([mktcal(m) for m in ms])),
                      q_model=tt.get('model_joint') if tt.get('model_joint') not in (None, '') else None,
                      model_p_prod=None))

def cov(rows, label):
    s = [t for t in rows]; nb = [t for t in s if not t['barred']]; br = [t for t in s if t['barred']]
    def sub(x):
        nights = sorted({t['night'] for t in x}); games = {g for t in x for g in t['games']}
        return dict(n_tickets=len(x), n_with_asks=len(x), n_with_model_joint=sum(t['q_model'] is not None for t in x),
                    n_with_settlement=len(x), n_wins=sum(t['won'] for t in x),
                    n_days=len(nights), date_min=nights[0] if nights else None, date_max=nights[-1] if nights else None,
                    n_games=len(games), TOO_SHORT_IDEA56=len(nights) < 14,
                    nights=nights, n_legs_dist=dict(collections.Counter(nlk(t['n_legs']) for t in x)),
                    src=dict(collections.Counter(t['src'] for t in x)))
    return dict(label=label, all=sub(s), excl_barred=sub(nb), barred_shown_only=sub(br))

COVERAGE = dict(
    note='Two-sided yes_ask+no_ask is not on these legs, so the ask product is the RAW ask product (not Exp 83 multiplicative devig). Paired.jsonl ask_field mix is reported. Ideas Bot mentioned 2 tickets with model_joint and settlement dollars; this is a recount from typed_tickets + Exp 67 settlements.',
    paired_jsonl_legs=len(P225), paired_jsonl_tickets=len(by225), ask_fields=dict(ask_fields),
    two_sided_devig_available=0,
    round_225=cov(tix, 'round_225 settled, cash-outs already absent'),
    exp73_extras_complete=cov(extra, 'Exp 73 tickets not in round 225, every leg priced+binary'),
    combined_225_plus_exp73=cov(tix + extra, 'union'))

def cell(x, need_model=False):
    if need_model: x = [t for t in x if t['q_model'] is not None]
    if not x: return dict(n=0)
    nights = sorted({t['night'] for t in x}); games = {g for t in x for g in t['games']}
    y = np.array([t['won'] for t in x], float)
    Q = dict(ASK=np.array([t['q_ask'] for t in x], float), MKTCAL=np.array([t['q_mktcal'] for t in x], float))
    if need_model or all(t['q_model'] is not None for t in x):
        Q['MODEL'] = np.array([t['q_model'] for t in x], float)
    L = {k: np.array([ll_one(yi, qi) for yi, qi in zip(y, q)]) for k, q in Q.items()}
    rng = np.random.default_rng(85); n = len(x); idx = rng.integers(0, n, (2000, n))
    def mean_ci(v):
        s = v[idx].mean(1); lo, hi = np.percentile(s, [2.5, 97.5])
        return dict(point=round(float(v.mean()), 6), ci=[round(float(lo), 6), round(float(hi), 6)], width=round(float(hi - lo), 6))
    def sum_ci(v):
        s = v[idx].sum(1); lo, hi = np.percentile(s, [2.5, 97.5])
        return dict(point=round(float(v.sum()), 4), ci=[round(float(lo), 4), round(float(hi), 4)])
    methods = {}
    for k, q in Q.items():
        methods[k] = dict(mean_ll=mean_ci(L[k]), expected_wins=sum_ci(q), mean_q=round(float(q.mean()), 6))
    diffs = {}
    pairs = [('MKTCAL', 'ASK')]
    if 'MODEL' in Q: pairs += [('MKTCAL', 'MODEL'), ('ASK', 'MODEL')]
    for a, b in pairs:
        diffs[f'LL_{a}-{b}'] = mean_ci(L[a] - L[b])
    act = int(y.sum()); exp_minus_act = {k: dict(point=round(float(Q[k].sum() - act), 4),
                                                ci=[round(float(z), 4) for z in np.percentile(Q[k][idx].sum(1) - y[idx].sum(1), [2.5, 97.5])])
                                          for k in Q}
    out = dict(n_tickets=len(x), n_wins=act, n_days=len(nights), date_min=nights[0], date_max=nights[-1], n_games=len(games),
               TOO_SHORT_IDEA56=len(nights) < 14, methods=methods, ll_diffs=diffs,
               actual_wins=act, expected_minus_actual=exp_minus_act,
               fill_implied_expected=round(sum(t['p_fill'] or 0 for t in x), 4))
    if 'MODEL' in Q and 'MKTCAL' in Q:
        d1, d2 = diffs['LL_MKTCAL-MODEL'], diffs['LL_MKTCAL-ASK']
        beats_model = d1['ci'][1] < 0 or d1['ci'][0] > 0  # CI excludes 0
        # "beats" means MKTCAL better, so CI upper < 0
        beats_model = d1['ci'][1] < 0
        beats_ask = d2['ci'][1] < 0
        tie_ask = not beats_ask and not (d2['ci'][0] > 0)
        out['WIN_mktcal_beats_model_and_ask'] = bool(beats_model and beats_ask)
        out['mktcal_beats_model'] = bool(beats_model)
        out['mktcal_beats_ask'] = bool(beats_ask)
        out['tie_with_ask_keep_standing_order_basis'] = bool(tie_ask and not (beats_model and beats_ask))
    else:
        d2 = diffs['LL_MKTCAL-ASK']
        out['mktcal_beats_ask'] = bool(d2['ci'][1] < 0)
        out['model_joint_TOO_THIN'] = True
        out['tie_with_ask_keep_standing_order_basis'] = bool(not (d2['ci'][1] < 0) and not (d2['ci'][0] > 0))
    return out

def block(rows):
    nb = [t for t in rows if not t['barred']]; br = [t for t in rows if t['barred']]
    def cuts(x):
        o = dict(all=cell(x), all_with_model_joint=cell(x, need_model=True),
                 by_n_legs={k: cell([t for t in x if nlk(t['n_legs']) == k]) for k in ('<=5', '6-15', '16+')},
                 by_n_legs_with_model_joint={k: cell([t for t in x if nlk(t['n_legs']) == k], need_model=True) for k in ('<=5', '6-15', '16+')})
        return o
    return dict(excl_barred=cuts(nb), barred_shown_only=cuts(br))

OUT = dict(experiment='Exp 85', idea='IDEA-120', frozen_mktcal=dict(alpha=ALPHA, beta=BETA, train='2026-11-06..2026-11-20', note='no refit; Exp 83 OOS included Nov 28, train did not'),
           ask_is_raw_single_sided=True, coverage=COVERAGE,
           round_225_only=block(tix), combined_225_plus_exp73=block(tix + extra))
# verdict from primary: 225 excl barred, tickets with model_joint if coverage ok
prim = OUT['round_225_only']['excl_barred']['all_with_model_joint']
cov_nb = COVERAGE['round_225']['excl_barred']
thin = cov_nb['n_with_model_joint'] < 10
OUT['verdict'] = dict(
    primary='round_225 settled excl Nov 28-29, stored model_joint arm' + (' (TOO THIN; fall back to ask vs MKTCAL on all covered)' if thin else ''),
    model_joint_TOO_THIN=thin,
    TOO_SHORT_IDEA56=prim.get('TOO_SHORT_IDEA56', True),
    WIN=False if thin else prim.get('WIN_mktcal_beats_model_and_ask'),
    details=prim if not thin else OUT['round_225_only']['excl_barred']['all'],
    standing_order='unchanged; descriptive only')
json.dump(OUT, open(os.path.join(H, 'exp85_idea120_results.json'), 'w'), indent=1, default=str)

def show(lab, c):
    print('==', lab, {k: c.get(k) for k in ('n_tickets','n_wins','n_days','date_min','date_max','n_games','TOO_SHORT_IDEA56','actual_wins','fill_implied_expected','WIN_mktcal_beats_model_and_ask','mktcal_beats_model','mktcal_beats_ask','tie_with_ask_keep_standing_order_basis','model_joint_TOO_THIN')})
    print('  methods', {k: v for k, v in (c.get('methods') or {}).items()})
    print('  diffs', c.get('ll_diffs'))
    print('  E-A', c.get('expected_minus_actual'))

print('COVERAGE 225', json.dumps(COVERAGE['round_225'], indent=1))
print('COVERAGE exp73 extras', json.dumps(COVERAGE['exp73_extras_complete'], indent=1))
print('COVERAGE combined', json.dumps(COVERAGE['combined_225_plus_exp73'], indent=1))
show('225 excl model', OUT['round_225_only']['excl_barred']['all_with_model_joint'])
show('225 excl all (ask vs mktcal)', OUT['round_225_only']['excl_barred']['all'])
for k, c in OUT['round_225_only']['excl_barred']['by_n_legs_with_model_joint'].items():
    show(f'225 excl {k} model', c)
show('225 barred model', OUT['round_225_only']['barred_shown_only']['all_with_model_joint'])
show('combined excl all', OUT['combined_225_plus_exp73']['excl_barred']['all'])
show('combined excl model', OUT['combined_225_plus_exp73']['excl_barred']['all_with_model_joint'])
print('VERDICT', json.dumps(OUT['verdict'], indent=1, default=str)[:2000])
