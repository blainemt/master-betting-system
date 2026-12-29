"""Paper-only walk-forward evaluation for the Dec 16 2026 preregistration
(research/nba_specialist/2026-12-16_blowout_and_teammate_mixture_prereg.md).

Run: python3 research/nba_specialist/blowout_mixture/evaluate.py
Writes results.json next to this file. Reads no database.
"""
import json, math, collections, itertools, sys
from datetime import datetime, timezone
import numpy as np
import common

SEED, B = 20261216, 2000
HOLDOUT = {'2026-12-12', '2026-12-13'}
BANDS = [(0.85, 0.875), (0.875, 0.90), (0.90, 0.925), (0.925, 0.95)]
QSTAT = {'Questionable': 0.50, 'Day-To-Day': 0.70, 'Doubtful': 0.20, 'Game Time Decision': 0.60}
PRIOR_N = 10.0
OUTISH = {'Out', 'Suspension', 'Suspended', 'Inactive'}


def ts(s):
    return datetime.fromisoformat(str(s).replace('Z', '+00:00')).astimezone(timezone.utc)


def status(row):
    return row.get('injury_status') or row.get('injury_effective_status') or 'Not listed'


def eff_out(row):
    return (row.get('injury_effective_status') or status(row)) in OUTISH or status(row) in OUTISH


# ---------- play-rate history (walk-forward) ----------
def play_history():
    rows = []; skipped = collections.Counter()
    for p in sorted(common.PRED.glob('nba_2026-1[12]-[0-9][0-9].json')):
        day = p.stem[4:]
        if not ('2026-11-01' <= day <= '2026-12-13'):
            continue
        for r in json.load(open(p))['players'].values():
            s = status(r)
            if s not in QSTAT:
                continue
            fb, tip = r.get('forecast_built_at'), r.get('game_tip_utc')
            if fb and tip and ts(fb) >= ts(tip):
                skipped['built_after_tip'] += 1; continue
            st, box = common.box_lines(r.get('event_id'))
            if st != 'STATUS_FINAL':
                skipped['no_final_box'] += 1; continue
            b = box.get(str(r.get('athlete_id')))
            played = bool(b and b.get('min', 0) > 0)
            rows.append(dict(date=day, status=s, played=played, in_box=b is not None))
    return rows, skipped


def play_rate(hist, s, day, fixed=None):
    if fixed is not None:
        return fixed
    prior = QSTAT[s]
    h = [r['played'] for r in hist if r['status'] == s and r['date'] < day]
    return (prior * PRIOR_N + sum(h)) / (PRIOR_N + len(h))


# ---------- leg assembly ----------
def assemble():
    legs = common.load_legs(); idx = common.pred_index()
    out = []; excl = collections.Counter()
    for d in legs:
        path = idx.get(d['model_generated'])
        if not path:
            excl['no_pred_file'] += 1; continue
        P = common.load_pred(path)['players']
        t = common.parse_ticker(d['ticker'])
        m = common.find_player(P, d['game_id'], t['who'])
        if not m:
            excl['no_player_match'] += 1; continue
        key, row = m
        mk = row['markets'].get(t['market'])
        if not mk or not mk.get('pmf'):
            excl['no_pmf'] += 1; continue
        st, box = common.box_lines(d['game_id'])
        if st is None:
            excl['no_summary'] += 1; continue
        if st != 'STATUS_FINAL':
            excl['game_not_final'] += 1; continue
        b = box.get(str(row.get('athlete_id')))
        if b is None:
            excl['player_not_in_box'] += 1; continue
        if b.get('min', 0) <= 0:
            excl['player_dnp'] += 1; continue
        val = b[common.STAT_KEY[t['market']]]
        no_hit = val < t['strike']
        y = int(no_hit if d['side'] == 'no' else not no_hit)
        team = row.get('team')
        mates = {k: r for k, r in P.items() if r.get('team') == team and str(r.get('event_id')) == str(d['game_id'])}
        # blowout proxy starter: top 5 projected minutes among non-out
        act = sorted([(r.get('projected_minutes') or 0, k) for k, r in mates.items() if not eff_out(r)], reverse=True)
        top5 = {k for _, k in act[:5]}
        tipd = d['tip'][:10]
        spread_ok = row.get('blowout_prob') is not None and row.get('blowout_asof') and ts(row['blowout_asof']) < ts(d['tip'])
        # Q/DTD material teammates
        q = []
        mu_team = {k: (r['markets'].get(t['market']) or {}).get('mean') for k, r in mates.items()
                   if not eff_out(r) and (r.get('projected_minutes') or 0) > 0}
        for k, r in mates.items():
            if k == key or status(r) not in QSTAT or (r.get('projected_minutes') or 0) < 15:
                continue
            mu_j = mu_team.get(k)
            if mu_j is None:
                continue
            denom = sum(v for kk, v in mu_team.items() if kk != k and v)
            q.append(dict(name=k, status=status(r), pmin=r.get('projected_minutes'), share=mu_j / denom if denom else 0))
        q = sorted(q, key=lambda x: -x['pmin'])[:3]
        out.append(dict(ticker=d['ticker'], side=d['side'], game=str(d['game_id']), date=tipd, market=t['market'],
                        strike=t['strike'], y=y, pmf=mk['pmf'], logged_model_p=d['model_p'], cal_p=d.get('cal_p'), ask=d.get('ask'),
                        pmin=row.get('projected_minutes'), starter_explicit=row.get('pregame_starter'),
                        starter_proxy=key in top5, p15=row.get('blowout_prob') if spread_ok else None,
                        spread=row.get('blowout_spread') if spread_ok else None, qmates=q, own_status=status(row)))
    return out, excl


def prob(leg, scale=1.0):
    pn = common.p_no(leg['pmf'], leg['strike'], scale)
    return pn if leg['side'] == 'no' else 1 - pn


def blowout_scale(leg, L, G):
    m, p = leg['pmin'], leg['p15']
    if not m or m <= 0 or p is None:
        return 1.0
    adj = min(48., max(0., m + (-L if leg['starter_proxy'] else G) * p))
    return adj / m


def mixture_p(leg, hist, rho, fixed=None):
    q = leg['qmates']
    if not q:
        return prob(leg)
    tot = 0.0
    for combo in itertools.product([True, False], repeat=len(q)):
        w = 1.0; s = 1.0
        for plays, mate in zip(combo, q):
            r = play_rate(hist, mate['status'], leg['date'], fixed)
            w *= r if plays else 1 - r
            if not plays:
                s *= 1 + rho * mate['share']
        tot += w * prob(leg, s)
    return tot


# ---------- metrics ----------
def ll(p, y):
    p = np.clip(p, 1e-4, 1 - 1e-4)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def evaluate(rows, pb_key, pa_key, rng_seed=SEED):
    if not rows:
        return dict(n=0)
    games = sorted({r['game'] for r in rows}); gi = {g: i for i, g in enumerate(games)}
    G = len(games)
    y = np.array([r['y'] for r in rows], float); pb = np.array([r[pb_key] for r in rows]); pa = np.array([r[pa_key] for r in rows])
    g = np.array([gi[r['game']] for r in rows])
    comps = dict(n=np.ones_like(y), y=y, pb=pb, pa=pa, llb=ll(pb, y), lla=ll(pa, y), brb=(pb - y) ** 2, bra=(pa - y) ** 2)
    sums = {k: np.bincount(g, v, minlength=G) for k, v in comps.items()}
    def stat(w):
        S = {k: (v * w).sum() for k, v in sums.items()}
        n = S['n']
        return dict(ll_base=S['llb'] / n, ll_adj=S['lla'] / n, d_ll=(S['lla'] - S['llb']) / n,
                    brier_base=S['brb'] / n, brier_adj=S['bra'] / n, d_brier=(S['bra'] - S['brb']) / n,
                    hit=S['y'] / n, mean_p_base=S['pb'] / n, mean_p_adj=S['pa'] / n,
                    gap_base=(S['y'] - S['pb']) / n, gap_adj=(S['y'] - S['pa']) / n)
    point = stat(np.ones(G))
    rng = np.random.default_rng(rng_seed); boots = collections.defaultdict(list)
    for _ in range(B):
        w = np.bincount(rng.integers(0, G, G), minlength=G).astype(float)
        if (sums['n'] * w).sum() == 0:
            continue
        for k, v in stat(w).items():
            boots[k].append(v)
    ci = {k: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] for k, v in boots.items()}
    return dict(n=len(rows), games=G, dates=len({r['date'] for r in rows}), point={k: float(v) for k, v in point.items()}, ci=ci)


def bands(rows, pb_key, pa_key):
    out = {}
    for lo, hi in BANDS:
        sub = [r for r in rows if lo <= r['p_base'] < hi]
        out[f'{lo*100:g}-{hi*100:g}'] = evaluate(sub, pb_key, pa_key)
    return out


def main():
    legs, excl = assemble()
    hist, hskip = play_history()
    for r in legs:
        r['p_base'] = prob(r)
        r['p_blowA'] = prob(r, blowout_scale(r, 6, 3))
        r['p_blowB'] = prob(r, blowout_scale(r, 8, 4))
        r['p_mix'] = mixture_p(r, hist, 0.5)
        r['p_mix_r25'] = mixture_p(r, hist, 0.25)
        r['p_mix_r100'] = mixture_p(r, hist, 1.0)
        for f in (0.3, 0.5, 0.7):
            r[f'p_mix_q{int(f*100)}'] = mixture_p(r, hist, 0.5, f)
    recompute_err = max(abs(r['p_base'] - r['logged_model_p']) for r in legs)
    prim = [r for r in legs if r['side'] == 'no' and 0.85 <= r['p_base'] < 0.95]
    ho = lambda rows: [r for r in rows if r['date'] in HOLDOUT]
    res = dict(n_legs_scored=len(legs), exclusions=dict(excl), recompute_max_abs_err=recompute_err,
               dates=sorted({r['date'] for r in legs}), games=len({r['game'] for r in legs}),
               primary_n=len(prim), primary_games=len({r['game'] for r in prim}),
               holdout_primary_n=len(ho(prim)), holdout_primary_games=len({r['game'] for r in ho(prim)}))
    # --- Test 1 ---
    formal = [r for r in legs if r['starter_explicit'] is not None and r['p15'] is not None]
    t1 = dict(formal_eligible_rows=len(formal), with_pregame_spread=sum(r['p15'] is not None for r in legs),
              without_spread=sum(r['p15'] is None for r in legs),
              p15_dist=dict(zip(['min', 'median', 'max'], np.percentile([r['p15'] for r in legs if r['p15'] is not None], [0, 50, 100]).tolist())),
              changed_legs_A=sum(abs(r['p_blowA'] - r['p_base']) > 1e-9 for r in legs))
    for v in ('A', 'B'):
        k = 'p_blow' + v
        t1[v] = dict(primary_all=evaluate(prim, 'p_base', k), primary_holdout=evaluate(ho(prim), 'p_base', k),
                     all_legs=evaluate(legs, 'p_base', k), all_legs_holdout=evaluate(ho(legs), 'p_base', k),
                     primary_bands=bands(prim, 'p_base', k),
                     spread_buckets={name: evaluate([r for r in prim if r['spread'] is not None and f(abs(r['spread']))], 'p_base', k)
                                     for name, f in [('lt5', lambda s: s < 5), ('5to9.5', lambda s: 5 <= s < 10), ('ge10', lambda s: s >= 10)]},
                     spread_buckets_all_legs={name: evaluate([r for r in legs if r['spread'] is not None and f(abs(r['spread']))], 'p_base', k)
                                     for name, f in [('lt5', lambda s: s < 5), ('5to9.5', lambda s: 5 <= s < 10), ('ge10', lambda s: s >= 10)]})
    res['test1'] = t1
    # --- Test 2 ---
    qsub = [r for r in prim if r['qmates']]
    hc = collections.Counter((h['status'], h['played']) for h in hist)
    t2 = dict(history_rows=len(hist), history_skipped=dict(hskip),
              history_by_status={s: dict(n=hc[(s, True)] + hc[(s, False)], played=hc[(s, True)]) for s in QSTAT},
              history_dates=[min(h['date'] for h in hist), max(h['date'] for h in hist)] if hist else None,
              primary_with_q=len(qsub), primary_with_q_games=len({r['game'] for r in qsub}),
              primary_with_q_holdout=len(ho(qsub)), primary_with_q_holdout_games=len({r['game'] for r in ho(qsub)}),
              qmate_status_counts=dict(collections.Counter(m['status'] for r in qsub for m in r['qmates'])),
              leg_play_rate_used={d: {s: play_rate(hist, s, d) for s in QSTAT} for d in res['dates']})
    for k in ['p_mix', 'p_mix_r25', 'p_mix_r100', 'p_mix_q30', 'p_mix_q50', 'p_mix_q70']:
        t2[k] = dict(primary_all=evaluate(prim, 'p_base', k), primary_q=evaluate(qsub, 'p_base', k),
                     primary_q_holdout=evaluate(ho(qsub), 'p_base', k), primary_holdout=evaluate(ho(prim), 'p_base', k),
                     all_legs=evaluate(legs, 'p_base', k))
        if k == 'p_mix':
            t2[k]['primary_bands'] = bands(prim, 'p_base', k)
            t2[k]['primary_q_bands'] = bands(qsub, 'p_base', k)
    res['test2'] = t2
    # context: baseline vs market on primary
    res['primary_context'] = dict(mean_cal_p=float(np.mean([r['cal_p'] for r in prim if r['cal_p'] is not None])),
                                  mean_ask=float(np.mean([r['ask'] for r in prim if r['ask'] is not None])))
    res['per_date_primary'] = {d: dict(n=sum(r['date'] == d for r in prim), games=len({r['game'] for r in prim if r['date'] == d}),
                                       with_q=sum(r['date'] == d for r in qsub)) for d in res['dates']}
    json.dump(res, open(common.HERE / 'results.json', 'w'), indent=1, default=float)
    print(json.dumps({k: res[k] for k in ['n_legs_scored', 'exclusions', 'recompute_max_abs_err', 'dates', 'games', 'primary_n', 'primary_games', 'holdout_primary_n', 'holdout_primary_games']}, default=float))


if __name__ == '__main__':
    main()
