#!/usr/bin/env python3
"""FBQ-753: ceiling-aware ladders and round-robins (research only).

Read-only inputs. Writes only to research/freebuff_runs/fbq753_* outputs.
Guardrails: no translated_main_fair rows, real-vig consensus_main only (NBA),
exact ceil taker fees, spread proxy <= 0.05, DNP excluded (base min>0),
strict season walk-forward (F1: 23-24 -> 24-25, F2: 23-24+24-25 -> 25-26),
F3 = Dec-2026 real Kalshi quote_time_log joined to results.jsonl on ET slate dates.
No maker-ROI claims (shadow_quotes.db is empty; maker sim not run).
"""
import json, math, os, subprocess, sys
import numpy as np
import pandas as pd
from zoneinfo import ZoneInfo

ROOT = '/workspace/master-betting'
OUT = f'{ROOT}/research/freebuff_runs'
LEGS = f'{OUT}/fs_parlay_legs.parquet'
BASE = f'{OUT}/fs_nba_base.parquet'
QLOG = f'{ROOT}/research/model_continuous/quote_time_log/log'
RES = f'{ROOT}/research/forward_tracker/results.jsonl'
PRED_OUT = f'{OUT}/fbq753_strat_ceiling_aware_ladder_round_robin_preds.csv'
JSON_OUT = f'{OUT}/fbq753_strat_ceiling_aware_ladder_round_robin.json'
B = 400
RNG = np.random.default_rng(753)
EPS = 1e-4


def guard_not_tracked(path):
    r = subprocess.run(['git', '-C', ROOT, 'ls-files', '--error-unmatch', path],
                       capture_output=True, text=True)
    if r.returncode == 0:
        sys.exit(f'REFUSE: {path} is git-tracked; no overwrite')


def fee(p):
    """Exact Kalshi taker fee per contract, dollars. p in [0,1]."""
    return np.ceil(7.0 * p * (1.0 - p)) / 100.0


def sig(x):
    return 1.0 / (1.0 + np.exp(-x))


def logit(p):
    p = np.clip(p, EPS, 1 - EPS)
    return np.log(p / (1 - p))


def fit_offset_logit(X, y, off, l2=1.0, iters=50):
    """Logistic regression with offset (Newton-Raphson), intercept in X[:,0] unpenalised."""
    beta = np.zeros(X.shape[1])
    pen = np.full(X.shape[1], l2)
    pen[0] = 0.0
    for _ in range(iters):
        p = sig(off + X @ beta)
        g = X.T @ (y - p) - pen * beta
        w = p * (1 - p)
        H = (X * w[:, None]).T @ X + np.diag(pen) + 1e-9 * np.eye(X.shape[1])
        step = np.linalg.solve(H, g)
        beta += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return beta


def boot_cluster_mean(diff, groups, B=B):
    """Cluster bootstrap CI and two-sided p for the mean of diff over clusters."""
    diff = np.asarray(diff, float)
    codes, inv = np.unique(groups, return_inverse=True)
    G = len(codes)
    s = np.bincount(inv, weights=diff, minlength=G)
    c = np.bincount(inv, minlength=G).astype(float)
    est = s.sum() / c.sum()
    idx = RNG.integers(0, G, (B, G))
    bm = s[idx].sum(1) / c[idx].sum(1)
    lo, hi = np.percentile(bm, [2.5, 97.5])
    p = 2 * min((bm <= 0).mean(), (bm >= 0).mean())
    return float(est), float(lo), float(hi), float(min(1.0, p)), int(G)


def bh(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    o = np.argsort(p)
    q = np.empty(n)
    run = 1.0
    for rank in range(n, 0, -1):
        i = o[rank - 1]
        run = min(run, p[i] * n / rank)
        q[i] = run
    return q


def holm(pvals):
    p = np.asarray(pvals, float)
    n = len(p)
    o = np.argsort(p)
    h = np.empty(n)
    run = 0.0
    for rank, i in enumerate(o):
        run = max(run, (n - rank) * p[i])
        h[i] = min(1.0, run)
    return h


# ---------------------------------------------------------------- historical NBA
def load_hist():
    cols = ['sport', 'season', 'date', 'gid', 'entity', 'market', 'side', 'line', 'ask', 'fair',
            'hit', 'price_source', 'actual', 'f_mean', 'f_sd', 'f_min_mean', 'f_min_sd', 'f_pct_min20']
    d = pd.read_parquet(LEGS, columns=cols)
    n0 = len(d)
    d = d[(d.sport == 'NBA') & (d.price_source == 'consensus_main')].copy()
    n_consensus = len(d)
    b = pd.read_parquet(BASE, columns=['gid', 'player', 'stat', 'line', 'min'])
    b = b.rename(columns={'player': 'entity', 'stat': 'market'})
    d = d.merge(b, on=['gid', 'entity', 'market', 'line'], how='left', validate='m:1')
    dnp = d['min'].isna() | (d['min'] <= 0)
    d = d[~dnp]
    n_dnp = int(dnp.sum())
    d = d[d.f_mean.notna() & d.f_sd.notna() & d.f_min_sd.notna() & d.f_min_mean.notna()]
    d = d[(d.ask > 0.02) & (d.ask < 0.98) & ((d.ask - d.fair).abs() <= 0.05)]
    d = d.reset_index(drop=True)
    d['is_no'] = (d.side == 'NO').astype(float)
    d['ask'] = d.ask.astype(float)
    d['p_mkt'] = d.fair.astype(float).clip(EPS, 1 - EPS)
    d['y'] = d.hit.astype(float)
    d['line'] = d.line.astype(float)
    sd = np.maximum(d.f_sd.values, 0.5)
    ceil95 = d.f_mean.values + 1.645 * d.f_sd.values
    ceil_z = (ceil95 - d.line.values) / sd            # standardized 95th-pct ceiling margin
    d['ceil_reach'] = (ceil95 >= d.line.values).astype(int)
    d['ceil_z'] = ceil_z
    # soft ceiling features (side-oriented): NO legs penalised when ceiling reaches the line;
    # YES legs penalised when ceiling falls short of the line (cannot-reach risk)
    d['x_ceil_no'] = d.is_no * np.maximum(0.0, ceil_z)
    d['x_ceil_yes'] = (1 - d.is_no) * np.maximum(0.0, -ceil_z)
    d['x_minstab'] = d.f_min_sd / np.maximum(d.f_min_mean, 1.0)      # opportunity-luck proxy (new)
    d['x_pct20'] = d.f_pct_min20.astype(float)
    d['eff'] = d.ask + fee(d.ask.values)
    # cross-check fair pairs Y+N = 1
    meta = dict(rows_legs_all=int(n0), rows_consensus_nba=int(n_consensus),
                rows_dnp_excluded=n_dnp, rows_after_filters=int(len(d)))
    return d, meta


def base_X(d):
    return np.column_stack([np.ones(len(d)), d.is_no, d.x_minstab, d.x_pct20])


def soft_X(d):
    return np.column_stack([base_X(d), d.x_ceil_no, d.x_ceil_yes])


def standardize(X, ref):
    mu = ref[:, 1:].mean(0)
    sd = ref[:, 1:].std(0) + 1e-9
    Z = X.copy()
    Z[:, 1:] = (X[:, 1:] - mu) / sd
    return Z


def fit_predict(train, test, kind):
    if kind == 'parent':
        Xtr, Xte = base_X(train), base_X(test)
    else:
        Xtr, Xte = soft_X(train), soft_X(test)
    Xtr_s = standardize(Xtr, Xtr)
    Xte_s = standardize(Xte, Xtr)
    beta = fit_offset_logit(Xtr_s, train.y.values, logit(train.p_mkt.values))
    p_te = sig(logit(test.p_mkt.values) + Xte_s @ beta)
    return p_te, beta


def scores(p, y):
    p = np.clip(p, EPS, 1 - EPS)
    brier = (p - y) ** 2
    ll = -(y * np.log(p) + (1 - y) * np.log(1 - p))
    return brier, ll


def ladder_pool(test, score_col, mask, max_n=25, max_per_game=1):
    """Per date, greedily pick legs by score. max_per_game=1: cross-game legs only (strict arm).
    max_per_game=3: up to 3 distinct-player legs per game (correlated; product-of-asks price is an
    approximation and is flagged). One leg per player-game always."""
    pools = {}
    sub = test[mask].copy()
    sub['score'] = sub[score_col] - sub.eff
    for dte, g in sub.groupby('date', sort=True):
        g = g.sort_values('score', ascending=False)
        per_game = {}
        seen_player = set()
        picks = []
        for r in g.itertuples(index=False):
            if (r.gid, r.entity) in seen_player:
                continue
            if per_game.get(r.gid, 0) >= max_per_game:
                continue
            seen_player.add((r.gid, r.entity))
            per_game[r.gid] = per_game.get(r.gid, 0) + 1
            picks.append((r.eff, r.y, r.gid, r.score))
            if len(picks) >= max_n:
                break
        pools[dte] = picks
    return pools


def ticket_net(effs, hit_all):
    """$1 stake on one combo: payout 1/prod(eff) if all legs hit."""
    prod = float(np.prod(effs))
    return (hit_all / prod) - 1.0


def run_ladders(pools, Ns=(10, 15, 20, 25)):
    out = {}
    for N in Ns:
        nets, dates_used = [], []
        for dte, picks in pools.items():
            if len(picks) < N:
                continue
            top = picks[:N]
            effs = np.array([x[0] for x in top])
            hits = np.array([x[1] for x in top])
            nets.append(ticket_net(effs, float(hits.all())))
            dates_used.append(dte)
        nets = np.array(nets)
        out[N] = dict(n_tickets=int(len(nets)), roi=float(nets.mean()) if len(nets) else None,
                      hit_rate=float(np.mean(nets > -1)) if len(nets) else None,
                      dates=dates_used, nets=nets)
    return out


def round_robin_vs_mega(pools, pool_n=6):
    rr_net, mega_net, one_fail_rr, one_fail_mega, one_fail_days = [], [], [], [], 0
    for dte, picks in pools.items():
        if len(picks) < pool_n:
            continue
        top = picks[:pool_n]
        effs = np.array([x[0] for x in top])
        hits = np.array([x[1] for x in top])
        stake_rr = 1.0 / pool_n
        rr = 0.0
        for k in range(pool_n):
            m = np.ones(pool_n, bool)
            m[k] = False
            rr += stake_rr * ticket_net(effs[m], float(hits[m].all()))
        rr_net.append(rr)
        mega_net.append(ticket_net(effs, float(hits.all())))
        if (hits == 0).sum() == 1:
            one_fail_days += 1
            one_fail_rr.append(rr)
            one_fail_mega.append(mega_net[-1])
    rr_net, mega_net = np.array(rr_net), np.array(mega_net)
    return dict(n_days=int(len(rr_net)), rr_roi=float(rr_net.mean()) if len(rr_net) else None,
                mega_roi=float(mega_net.mean()) if len(mega_net) else None,
                one_fail_days=one_fail_days,
                one_fail_rr_mean=float(np.mean(one_fail_rr)) if one_fail_rr else None,
                one_fail_mega_mean=float(np.mean(one_fail_mega)) if one_fail_mega else None,
                rr_nets=rr_net, mega_nets=mega_net)


def staged_vs_fixed(nets_by_date):
    """Descriptive: fixed $1 per day vs staged stake = 1 + max(0, cum_profit) (winnings only)."""
    ds = sorted(nets_by_date)
    fixed_cum, staged_cum, fixed_path, staged_path = 0.0, 0.0, [], []
    fixed_stake_sum, staged_stake_sum = 0.0, 0.0
    for d in ds:
        n = nets_by_date[d]
        fixed_cum += n
        fixed_stake_sum += 1.0
        stake = 1.0 + max(0.0, staged_cum)
        staged_cum += stake * n
        staged_stake_sum += stake
        fixed_path.append(fixed_cum)
        staged_path.append(staged_cum)
    fp, sp = np.array(fixed_path), np.array(staged_path)
    def mdd(path):
        peak = np.maximum.accumulate(np.concatenate([[0.0], path]))[1:]
        return float(np.max(peak - path)) if len(path) else 0.0
    return dict(n_days=len(ds),
                fixed_profit=float(fp[-1]) if len(fp) else 0.0,
                fixed_stake=fixed_stake_sum, fixed_max_dd=mdd(fp),
                staged_profit=float(sp[-1]) if len(sp) else 0.0,
                staged_stake=staged_stake_sum, staged_max_dd=mdd(sp))


def historical(d):
    folds = [dict(name='F1', train=['2023-24'], test='2024-25'),
             dict(name='F2', train=['2023-24', '2024-25'], test='2025-26')]
    res = dict(folds={}, tests=[], preds=[])
    pvals_index = []
    for f in folds:
        tr = d[d.season.isin(f['train'])].reset_index(drop=True)
        te = d[d.season == f['test']].reset_index(drop=True)
        assert len(set(tr.gid) & set(te.gid)) == 0, 'gid overlap'
        p_par, b_par = fit_predict(tr, te, 'parent')
        p_soft, b_soft = fit_predict(tr, te, 'soft')
        p_mkt = te.p_mkt.values
        y = te.y.values
        bm, lm = scores(p_mkt, y)
        bp, lp = scores(p_par, y)
        bs, ls = scores(p_soft, y)
        fold_out = dict(n_train=int(len(tr)), n_test=int(len(te)),
                        n_test_dates=int(te.date.nunique()), n_test_games=int(te.gid.nunique()),
                        beta_parent=[float(x) for x in b_par], beta_soft=[float(x) for x in b_soft],
                        brier=dict(market=float(bm.mean()), parent=float(bp.mean()), soft=float(bs.mean())),
                        logloss=dict(market=float(lm.mean()), parent=float(lp.mean()), soft=float(ls.mean())),
                        comparisons={})
        gids, dates = te.gid.astype(str).values, te.date.astype(str).values
        for cname, a, b_, la, lb in [('soft_vs_market', bs, bm, ls, lm),
                                      ('soft_vs_parent', bs, bp, ls, lp),
                                      ('parent_vs_market', bp, bm, lp, lm)]:
            for metric, da, db in [('brier', a, b_), ('logloss', la, lb)]:
                diff = da - db
                for clus, grp in [('gid', pd.factorize(gids)[0]), ('date', pd.factorize(dates)[0])]:
                    est, lo, hi, p, G = boot_cluster_mean(diff, grp)
                    key = f"{f['name']}|{cname}|{metric}|{clus}"
                    res['tests'].append(dict(key=key, est=est, lo=lo, hi=hi, p=p, G=G))
                fold_out['comparisons'][f"{cname}|{metric}"] = dict(
                    est=float(diff.mean()))
        # ladder arms on test fold (real asks, fees, one leg per game)
        eligible_all = np.ones(len(te), bool)
        veto = (te.is_no.values == 1) & (te.ceil_reach.values == 1)
        arms = {
            'market_rank': (te.p_mkt.values, eligible_all),
            'parent_rank': (p_par, eligible_all),
            'hard_veto_parent': (p_par, ~veto),
            'soft_penalty': (p_soft, eligible_all),
        }
        fold_out['ladders'] = {}
        fold_out['round_robin'] = {}
        fold_out['staged'] = {}
        for an0, (pp, m) in arms.items():
          for mpg in (1, 3):
            an = f"{an0}|mpg{mpg}"
            te2 = te.copy()
            te2['score_p'] = pp
            pools = ladder_pool(te2, 'score_p', m, max_per_game=mpg)
            lad = run_ladders(pools)
            fold_out['ladders'][an] = {N: {k: v for k, v in r.items() if k not in ('nets', 'dates')} for N, r in lad.items()}
            for N, r in lad.items():
                if r['n_tickets'] and r['n_tickets'] >= 5:
                    fold_out.setdefault('ladder_nets', {}).setdefault(an, {})[N] = [float(x) for x in r['nets']]
                    res['tests'].append(dict(key=f"{f['name']}|ladder_{an}_N{N}|roi|date",
                                             **dict(zip(['est', 'lo', 'hi', 'p', 'G'],
                                                        boot_cluster_mean(r['nets'], pd.factorize(np.array(r['dates']))[0])))))
            if an0 in ('soft_penalty', 'hard_veto_parent'):
                rr = round_robin_vs_mega(pools)
                fold_out['round_robin'][an] = {k: v for k, v in rr.items() if not k.endswith('nets')}
                if rr['n_days'] >= 5:
                    res['tests'].append(dict(key=f"{f['name']}|RR6_vs_mega6_{an}|roi|date",
                                             **dict(zip(['est', 'lo', 'hi', 'p', 'G'],
                                                        boot_cluster_mean(rr['rr_nets'] - rr['mega_nets'],
                                                                          np.arange(len(rr['rr_nets'])))))))
                nets_by_date = {}
                for dte, picks in pools.items():
                    if len(picks) >= 10:
                        effs = np.array([x[0] for x in picks[:10]])
                        hits = np.array([x[1] for x in picks[:10]])
                        nets_by_date[dte] = ticket_net(effs, float(hits.all()))
                fold_out['staged'][an] = staged_vs_fixed(nets_by_date)
        res['folds'][f['name']] = fold_out
        # OOS predictions for export
        pr = pd.DataFrame(dict(p_model=p_soft, p_market=p_mkt, outcome=y.astype(int),
                               date=te.date.astype(str).values, gid=te.gid.astype(str).values,
                               fold=f['name'], side=te.side.values, p_parent=p_par))
        res['preds'].append(pr)
    res['preds'] = pd.concat(res['preds'], ignore_index=True)
    return res


# ---------------------------------------------------------------- F3 real Kalshi
PROP_SERIES = {'KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT'}


def load_f3():
    frames = []
    for f in sorted(os.listdir(QLOG)):
        if not f.startswith('snap_') or not f.endswith('.parquet'):
            continue
        x = pd.read_parquet(os.path.join(QLOG, f), columns=[
            'snapshot_ts_utc', 'series', 'ticker', 'game_start_utc', 'side', 'bid', 'ask', 'mid',
            'model_p', 'pregame', 'ask_valid', 'line'])
        frames.append(x)
    q = pd.concat(frames, ignore_index=True)
    n_raw = len(q)
    q = q[q.series.isin(PROP_SERIES) & (q.pregame == True) & (q.ask_valid == True)].copy()
    q['side'] = q.side.str.lower()
    q = q[q.side.isin(['yes', 'no'])]
    q = q[(q.ask > 0.02) & (q.ask < 0.98) & (q.bid >= 0) & ((q.ask - q.bid) <= 0.05)]
    q['snap'] = pd.to_datetime(q.snapshot_ts_utc, utc=True)
    q['gst'] = pd.to_datetime(q.game_start_utc, utc=True)
    q = q[q.snap < q.gst]                              # pregame only (decision before tip)
    q = q.sort_values('snap').groupby(['ticker', 'side'], as_index=False).tail(1)
    q['date_et'] = q.gst.dt.tz_convert(ZoneInfo('America/New_York')).dt.strftime('%Y-%m-%d')
    res = {}
    with open(RES) as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            r = json.loads(line)
            if r.get('status') == 'finalized' and r.get('result') in ('yes', 'no'):
                res[r['ticker']] = r['result']
    q['result'] = q.ticker.map(res)
    q = q[q.result.notna()].copy()
    q['y'] = (q.side == q.result).astype(float)
    q['eff'] = q.ask + fee(q.ask.values)
    q['p_mkt'] = q.mid.clip(EPS, 1 - EPS)
    q['p_model'] = q.model_p.clip(EPS, 1 - EPS)
    q = q[q.model_p.notna() & q.mid.notna()]
    q['gid'] = q.ticker.str.rsplit('-', n=1).str[0]
    meta = dict(raw_quote_rows=int(n_raw), pregame_valid_rows_with_result=int(len(q)),
                dates=int(q.date_et.nunique()), date_min=str(q.date_et.min()),
                date_max=str(q.date_et.max()), legs=int(len(q)),
                games=int(q.gid.nunique()))
    return q, meta


def f3_eval(q):
    out = {}
    bm, lm = scores(q.p_mkt.values, q.y.values)
    bmod, lmod = scores(q.p_model.values, q.y.values)
    dd = bmod - bm
    gid_codes = pd.factorize(q.gid.values)[0]
    date_codes = pd.factorize(q.date_et.values)[0]
    out['brier_model'] = float(bmod.mean())
    out['brier_mid'] = float(bm.mean())
    out['ll_model'] = float(lmod.mean())
    out['ll_mid'] = float(lm.mean())
    out['dbrier_model_minus_mid'] = boot_cluster_mean(dd, gid_codes)[:4]
    out['dbrier_model_minus_mid_date'] = boot_cluster_mean(dd, date_codes)[:4]
    # execution-only diagnostic: flat taker ask on every eligible leg (no selection, no edge claim)
    net = (q.y.values - q.eff.values) / q.eff.values
    out['flat_taker_roi_all'] = float(net.mean())
    out['flat_taker_ci_date'] = boot_cluster_mean(net, date_codes)[:4]
    out['flat_taker_ci_gid'] = boot_cluster_mean(net, gid_codes)[:4]
    return out


def archived_benchmark():
    """Archived real-RFQ combo file (read-only). Settled rows carry only ticker/won/revenue (no
    ticket id, contracts, cost, fees or placement time), so combo-level ROI cannot be rebuilt.
    Reports counts only; archived-RFQ ROI benchmark is INCONCLUSIVE."""
    n_settled, n_lines, n_mode_combo = 0, 0, 0
    with open(f'{ROOT}/data/real_kalshi_combos.jsonl') as fh:
        for line in fh:
            n_lines += 1
            r = json.loads(line)
            if r.get('won') in (True, False) and r.get('row_type') is None:
                n_settled += 1
            if r.get('mode') == 'combo':
                n_mode_combo += 1
    return dict(n_lines=n_lines, n_settled_rows=n_settled, n_mode_combo_rows=n_mode_combo,
                roi='UNAVAILABLE: settled rows lack ticket id/cost/fees/placement time',
                status='INCONCLUSIVE_BENCHMARK')


def main():
    for p in [PRED_OUT, JSON_OUT]:
        guard_not_tracked(p)
    d, meta = load_hist()
    print('hist meta', json.dumps(meta))
    H = historical(d)
    tests = pd.DataFrame(H['tests'])
    tests['q_bh'] = bh(tests.p.values)
    tests['q_holm'] = holm(tests.p.values)
    q3, meta3 = load_f3()
    print('f3 meta', json.dumps(meta3))
    F3 = f3_eval(q3)
    ARCH = archived_benchmark()
    print('archived', json.dumps(ARCH))
    gate = dict(dates_ge_15=meta3['dates'] >= 15, legs_ge_23k=meta3['legs'] >= 23000)
    preds = H['preds']
    preds[['p_model', 'p_market', 'outcome', 'date', 'gid', 'fold', 'side']].to_csv(PRED_OUT, index=False, float_format='%.6f')
    # JSON: strip numpy arrays
    folds_json = {}
    for k, v in H['folds'].items():
        vv = dict(v)
        vv.pop('ladder_nets', None)
        folds_json[k] = vv
    out = dict(task='FBQ-753', hist_meta=meta, f3_meta=meta3, f3_coverage_gate=gate,
               folds=folds_json, f3=F3, archived_rfq_benchmark=ARCH,
               tests=H['tests'],
               tests_qBH=tests[['key', 'est', 'lo', 'hi', 'p', 'q_bh', 'q_holm', 'G']].to_dict('records'),
               maker_claim=False, maker_note='shadow_quotes.db is 0 bytes; no maker ROI claim')
    with open(JSON_OUT, 'w') as fh:
        json.dump(out, fh, indent=1, default=lambda o: float(o) if isinstance(o, (np.floating,)) else (int(o) if isinstance(o, np.integer) else str(o)))
    # compact console summary
    print(json.dumps({k: folds_json[k] for k in folds_json}, default=str)[:6000])
    print('F3', json.dumps(F3, default=str))
    print('gate', gate)
    print(tests[['key', 'est', 'lo', 'hi', 'p', 'q_bh']].to_string(max_rows=200))


if __name__ == '__main__':
    main()
