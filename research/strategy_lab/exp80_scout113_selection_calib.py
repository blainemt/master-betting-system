#!/usr/bin/env python3
"""Exp 80 — Scout #113 (scout-2026-12-01-113): selection-on-edge / winner's-curse calibration test.
PAPER ONLY. Read-only on data files. No network.

FROZEN SPEC (written 2026-12-01 ~10:15 PT, before any outcome was read for this experiment)
-------------------------------------------------------------------------------------------
Data: data/paper_trial_2026-11-06_to_2026-12-05/days/<YYYY-MM-DD>/leg_grades_*.json.gz (one file per
graded day; _aborted_* dirs skipped; 2026-11-29 has no leg grades yet). Each row = a candidate leg with
ask, model_p, grade in {win, loss, void}. Voids dropped. Joined to the same day's candidates.json(.gz)
'candidates_included' on (ticker, side) for yes_ask/no_ask/event_id.
  y       = 1 if win else 0
  p_model = model_p (the probability the scanner uses), clipped to [0.001, 0.999]
  ask     = price paid for this side
  p_mkt   = ask / (yes_ask + no_ask) when both asks present and sum > 0 (overround-normalized); else ask.
            clipped to [0.001, 0.999]
  edge    = p_model - ask   (selection variable: what an EV scanner ranks on)
  cluster = game = (date, event_id) ; fallback (date, ticker segment 2)
Split: graded days sorted; first round(0.6 * n_days) days = TRAIN, rest = OOS (chronological).
Terciles: cut points = 1/3 and 2/3 quantiles of TRAIN edge; applied unchanged to OOS.
PRIMARY: OOS mean(y - p_model) in top-edge tercile (T3) and bottom tercile (T1), and T3 - T1, each with a
  game-clustered bootstrap 95% CI (2000 reps, resample OOS games with replacement, seed 80, percentile CI).
SECONDARY: shrink-to-market p_s = p_mkt + k * (p_model - p_mkt), k on grid 0.00..1.50 step 0.01, chosen to
  minimize TRAIN log loss on the TRAIN T3 (selected) legs ("selected-set recalibration"). Evaluated on OOS T3:
  log loss of raw p_model, p_mkt, p_s; differences LL(p_s)-LL(raw) and LL(p_s)-LL(p_mkt) with the same
  bootstrap CI. Brier reported alongside. Also a global variant (k fit on all TRAIN legs, evaluated on all OOS
  legs and on OOS T3) reported as descriptive.
Descriptive: per-tercile means of y, p_model, p_mkt, ask, and y - ask (profit per $1-max contract) TRAIN and OOS.
FROZEN VERDICT RULE:
  LEAD   iff OOS T3 mean(y - p_model) CI upper < 0  AND  OOS T3 LL(p_s) - LL(raw) CI upper < 0.
  KILL   iff neither condition holds.
  INCONCLUSIVE otherwise (exactly one holds). TOO SHORT label added if OOS days < 7 or OOS T3 legs < 150.
  Edge question (reported, not part of verdict): does p_s beat p_mkt OOS (LL diff CI upper < 0)?
Caveat known in advance: both sides of the same ticker often appear as separate candidates (correlated);
game clustering is meant to absorb this; days are only ~19 so the split is short.
"""
import glob, gzip, json, math, os, random, re, hashlib, sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DAYS = os.path.join(ROOT, 'data/paper_trial_2026-11-06_to_2026-12-05/days')
OUT = os.path.join(ROOT, 'research/strategy_lab/exp80_scout113_results.json')
B, SEED = 2000, 80
clip = lambda p: min(0.999, max(0.001, p))


def load_json(path):
    if path.endswith('.gz'):
        return json.load(gzip.open(path))
    return json.load(open(path))


def load():
    rows, src = [], {}
    for d in sorted(os.listdir(DAYS)):
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}', d):
            continue
        lg = sorted(glob.glob(os.path.join(DAYS, d, 'leg_grades_*.json.gz')))
        if not lg:
            continue
        cpath = os.path.join(DAYS, d, 'candidates.json.gz')
        if not os.path.exists(cpath):
            cpath = os.path.join(DAYS, d, 'candidates.json')
        cand = {}
        for c in load_json(cpath).get('candidates_included', []):
            cand[(c['ticker'], c['side'])] = c
        g = load_json(lg[-1])
        n_raw = len(g); n_void = n_join = 0
        for r in g:
            if r.get('grade') not in ('win', 'loss'):
                n_void += 1; continue
            if r.get('model_p') is None or r.get('ask') is None:
                continue
            c = cand.get((r['ticker'], r['side']))
            ask = float(r['ask'])
            pm = ask
            ev = None
            if c:
                n_join += 1
                ya, na = c.get('yes_ask'), c.get('no_ask')
                if ya is not None and na is not None and (ya + na) > 0:
                    pm = ask / (ya + na)
                ev = c.get('event_id')
            seg = r['ticker'].split('-')[1] if '-' in r['ticker'] else r['ticker']
            rows.append(dict(day=d, game=f"{d}|{ev if ev else seg}", y=1 if r['grade'] == 'win' else 0,
                             p=clip(float(r['model_p'])), m=clip(pm), ask=ask, edge=float(r['model_p']) - ask,
                             league=r.get('league'), mtype=r.get('market_type')))
        src[d] = dict(file=os.path.relpath(lg[-1], ROOT), n_raw=n_raw, n_void=n_void, n_joined_cand=n_join)
    return rows, src


def ll(y, p):
    return -(y * math.log(p) + (1 - y) * math.log(1 - p))


def quantile(xs, q):
    s = sorted(xs); i = q * (len(s) - 1); lo = int(math.floor(i)); hi = min(lo + 1, len(s) - 1)
    return s[lo] + (s[hi] - s[lo]) * (i - lo)


def fit_k(rs):
    best = None
    for i in range(151):
        k = i / 100
        L = sum(ll(r['y'], clip(r['m'] + k * (r['p'] - r['m']))) for r in rs) / len(rs)
        if best is None or L < best[1]:
            best = (k, L)
    return best


def boot(rs, stat, rng):
    """game-clustered percentile bootstrap; stat(list_of_rows) -> float"""
    by = defaultdict(list)
    for r in rs:
        by[r['game']].append(r)
    games = list(by)
    point = stat(rs)
    vals = []
    for _ in range(B):
        samp = []
        for _g in range(len(games)):
            samp.extend(by[games[rng.randrange(len(games))]])
        vals.append(stat(samp))
    vals.sort()
    return dict(point=round(point, 5), lo=round(vals[int(0.025 * B)], 5), hi=round(vals[int(0.975 * B) - 1], 5),
                n_legs=len(rs), n_games=len(games))


def mean(xs):
    return sum(xs) / len(xs) if xs else float('nan')


def main():
    me = open(__file__, 'rb').read()
    rows, src = load()
    days = sorted({r['day'] for r in rows})
    ntr = round(0.6 * len(days))
    trd, ood = set(days[:ntr]), set(days[ntr:])
    tr = [r for r in rows if r['day'] in trd]; oo = [r for r in rows if r['day'] in ood]
    c1, c2 = quantile([r['edge'] for r in tr], 1 / 3), quantile([r['edge'] for r in tr], 2 / 3)
    terc = lambda r: 1 if r['edge'] < c1 else (3 if r['edge'] >= c2 else 2)
    for r in rows:
        r['t'] = terc(r)
    rng = random.Random(SEED)
    res = dict(experiment='Exp 80', hypothesis='scout-2026-12-01-113', script_sha256=hashlib.sha256(me).hexdigest(),
               source=src, n_legs=len(rows), n_days=len(days), train_days=sorted(trd), oos_days=sorted(ood),
               n_train=len(tr), n_oos=len(oo), edge_cuts=dict(c1=round(c1, 5), c2=round(c2, 5)))
    desc = {}
    for nm, S in (('train', tr), ('oos', oo)):
        for t in (1, 2, 3):
            ss = [r for r in S if r['t'] == t]
            desc[f'{nm}_T{t}'] = dict(n=len(ss), n_games=len({r['game'] for r in ss}),
                                     mean_y=round(mean([r['y'] for r in ss]), 5),
                                     mean_p_model=round(mean([r['p'] for r in ss]), 5),
                                     mean_p_mkt=round(mean([r['m'] for r in ss]), 5),
                                     mean_ask=round(mean([r['ask'] for r in ss]), 5),
                                     mean_edge=round(mean([r['edge'] for r in ss]), 5),
                                     y_minus_p_model=round(mean([r['y'] - r['p'] for r in ss]), 5),
                                     y_minus_ask=round(mean([r['y'] - r['ask'] for r in ss]), 5))
    res['descriptive'] = desc
    o1 = [r for r in oo if r['t'] == 1]; o3 = [r for r in oo if r['t'] == 3]
    gap = lambda rs: mean([r['y'] - r['p'] for r in rs])
    prim = {}
    prim['oos_T3_y_minus_p_model'] = boot(o3, gap, rng)
    prim['oos_T1_y_minus_p_model'] = boot(o1, gap, rng)
    o13 = [r for r in oo if r['t'] in (1, 3)]
    prim['oos_T3_minus_T1'] = boot(o13, lambda rs: gap([r for r in rs if r['t'] == 3]) - gap([r for r in rs if r['t'] == 1]), rng)
    prim['train_T3_y_minus_p_model'] = boot([r for r in tr if r['t'] == 3], gap, rng)
    prim['train_T1_y_minus_p_model'] = boot([r for r in tr if r['t'] == 1], gap, rng)
    prim['oos_T3_y_minus_ask'] = boot(o3, lambda rs: mean([r['y'] - r['ask'] for r in rs]), rng)
    res['primary'] = prim

    t3 = [r for r in tr if r['t'] == 3]
    k_sel, Ltr = fit_k(t3)
    k_glob, Ltrg = fit_k(tr)
    ps = lambda r, k: clip(r['m'] + k * (r['p'] - r['m']))

    def block(S, k):
        LLraw = lambda rs: mean([ll(r['y'], r['p']) for r in rs])
        LLm = lambda rs: mean([ll(r['y'], r['m']) for r in rs])
        LLs = lambda rs: mean([ll(r['y'], ps(r, k)) for r in rs])
        Br = lambda f: (lambda rs: mean([(r['y'] - f(r)) ** 2 for r in rs]))
        return dict(k=k,
                    ll_raw=round(LLraw(S), 5), ll_mkt=round(LLm(S), 5), ll_shrink=round(LLs(S), 5),
                    brier_raw=round(Br(lambda r: r['p'])(S), 5), brier_mkt=round(Br(lambda r: r['m'])(S), 5),
                    brier_shrink=round(Br(lambda r: ps(r, k))(S), 5),
                    d_ll_shrink_minus_raw=boot(S, lambda rs: LLs(rs) - LLraw(rs), rng),
                    d_ll_shrink_minus_mkt=boot(S, lambda rs: LLs(rs) - LLm(rs), rng),
                    d_ll_raw_minus_mkt=boot(S, lambda rs: LLraw(rs) - LLm(rs), rng),
                    d_brier_shrink_minus_raw=boot(S, lambda rs: Br(lambda r: ps(r, k))(rs) - Br(lambda r: r['p'])(rs), rng))
    sec = dict(k_selected_fit_train_T3=k_sel, train_T3_ll_at_k=round(Ltr, 5), k_global_fit_train_all=k_glob,
               oos_T3_selected_k=block(o3, k_sel), oos_all_global_k=block(oo, k_glob), oos_T3_global_k=block(o3, k_glob))
    res['secondary'] = sec

    c_a = prim['oos_T3_y_minus_p_model']['hi'] < 0
    c_b = sec['oos_T3_selected_k']['d_ll_shrink_minus_raw']['hi'] < 0
    v = 'LEAD' if (c_a and c_b) else ('KILL' if not (c_a or c_b) else 'INCONCLUSIVE')
    short = len(ood) < 7 or len(o3) < 150
    res['verdict'] = dict(cond_shortfall=c_a, cond_shrink_beats_raw=c_b, verdict=v + (' / TOO SHORT' if short else ''),
                          edge_question_shrink_beats_mkt=sec['oos_T3_selected_k']['d_ll_shrink_minus_mkt']['hi'] < 0)
    # per-league OOS T3 descriptive
    pl = {}
    for lg in sorted({r['league'] for r in o3}):
        ss = [r for r in o3 if r['league'] == lg]
        pl[lg] = dict(n=len(ss), y_minus_p_model=round(gap(ss), 5), y_minus_ask=round(mean([r['y'] - r['ask'] for r in ss]), 5))
    res['oos_T3_by_league'] = pl
    json.dump(res, open(OUT, 'w'), indent=1)
    print(json.dumps({k: res[k] for k in ('n_legs', 'n_days', 'n_train', 'n_oos', 'edge_cuts', 'train_days', 'oos_days', 'script_sha256')}, indent=1))
    print(json.dumps(desc, indent=1)); print(json.dumps(prim, indent=1)); print(json.dumps(sec, indent=1))
    print(json.dumps(res['verdict'], indent=1)); print(json.dumps(pl, indent=1))


if __name__ == '__main__':
    main()
