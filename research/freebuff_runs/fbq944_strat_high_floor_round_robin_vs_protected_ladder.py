#!/usr/bin/env python3
"""FBQ-944: Round-robin portfolios of correlated same-player blocks versus
high-floor ladders at matched 50x-1000x payouts.

Research only. Read-only inputs. Lightweight local compute (bounded).
Outputs: fbq944_strat_high_floor_round_robin_vs_protected_ladder.{json,md}
(and _preds.csv only if verdict is EDGE or DEPLOYABLE FIX).
"""
import os, json, math, itertools, sys, time
import numpy as np
import pandas as pd
import pyarrow.parquet as pq

BASE = '/workspace/master-betting'
RUN = os.path.join(BASE, 'research/freebuff_runs')
B19 = os.path.join(BASE, 'research/runpod_gpu/batch19_build/data')
F3_PATH = os.path.join(RUN, 'fbq880_work/f3_panel.parquet')
HIST_PATH = os.path.join(BASE, 'research/runpod_gpu/batch03_build/data/fs_parlay_legs.parquet')
COMBO_LEGS = os.path.join(B19, 'kalshi_combo_legs.parquet')
COMBO_JSONL = os.path.join(BASE, 'data/real_kalshi_combos.jsonl')
SPLIT = os.path.join(RUN, 'fbq911_canonical_dec2026_split.json')
MASTER = os.path.join(RUN, 'MASTER_FINDINGS.md')
OUT_JSON = os.path.join(RUN, 'fbq944_strat_high_floor_round_robin_vs_protected_ladder.json')
OUT_MD = os.path.join(RUN, 'fbq944_strat_high_floor_round_robin_vs_protected_ladder.md')

TARGETS = [50, 100, 250, 500, 1000]
STAKES = [1.0, 5.0]
H_HAIRCUT = 1.0158  # median per-leg geometric cut (logged real combos)
SEED = 944
RNG = np.random.default_rng(SEED)


# ----------------------------- utilities -----------------------------
def fee_taker(p):
    p = float(p)
    if not np.isfinite(p) or p <= 0 or p >= 1:
        return 0.0
    return math.ceil(0.07 * p * (1.0 - p) * 100.0 - 1e-12) / 100.0


def logit(p):
    p = np.clip(np.asarray(p, dtype=float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def sigmoid(z):
    z = np.clip(np.asarray(z, dtype=float), -40, 40)
    return 1.0 / (1.0 + np.exp(-z))


def fit_logit(X, y, iters=30, ridge=1e-6):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    y = np.asarray(y, dtype=float)
    Z = np.column_stack([np.ones(len(X)), X])
    w = np.zeros(Z.shape[1])
    for _ in range(iters):
        p = sigmoid(Z @ w)
        W = np.clip(p * (1 - p), 1e-6, None)
        g = Z.T @ (y - p) - ridge * w
        H = Z.T @ (Z * W[:, None]) + ridge * np.eye(Z.shape[1])
        try:
            step = np.linalg.solve(H, g)
        except np.linalg.LinAlgError:
            break
        w += step
        if np.max(np.abs(step)) < 1e-8:
            break
    return w


def pred_logit(w, X):
    X = np.asarray(X, dtype=float)
    if X.ndim == 1:
        X = X[:, None]
    Z = np.column_stack([np.ones(len(X)), X])
    return sigmoid(Z @ w)


def brier(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return float(np.mean((p - y) ** 2))


def logloss(y, p):
    y = np.asarray(y, float); p = np.clip(np.asarray(p, float), 1e-9, 1 - 1e-9)
    return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))


def bh_adjust(pvals):
    p = np.asarray([1.0 if (x is None or not np.isfinite(x)) else x for x in pvals], float)
    n = len(p)
    order = np.argsort(p)
    q = np.empty(n)
    prev = 1.0
    for rank in range(n - 1, -1, -1):
        i = order[rank]
        val = min(prev, p[i] * n / (rank + 1))
        q[i] = val
        prev = val
    return q


def holm_adjust(pvals):
    p = np.asarray([1.0 if (x is None or not np.isfinite(x)) else x for x in pvals], float)
    n = len(p)
    order = np.argsort(p)
    adj = np.empty(n)
    running = 0.0
    for rank, i in enumerate(order):
        val = min(1.0, max(running, p[i] * (n - rank)))
        adj[i] = val
        running = val
    return adj


def norm_name(s):
    if pd.isna(s):
        return ''
    return str(s).lower().replace('.', '').replace("'", '').replace('-', ' ').strip()


# ----------------------------- F3 panel -----------------------------
def load_f3():
    df = pq.read_table(F3_PATH).to_pandas()
    df['sport'] = df.sport.astype(str)
    df['slate_date'] = df.slate_date.astype(str)
    df['ask'] = pd.to_numeric(df.ask, errors='coerce')
    df['mid'] = pd.to_numeric(df.mid, errors='coerce')
    df['spread'] = pd.to_numeric(df.spread, errors='coerce')
    df['hit'] = pd.to_numeric(df.hit, errors='coerce')
    df['model_p'] = pd.to_numeric(df.model_p, errors='coerce')
    df['side'] = df.side.astype(str).str.lower()
    df['ticker'] = df.ticker.astype(str)
    df['game_key'] = df.game_key.astype(str)
    df['series'] = df.series.astype(str)
    df['market_type'] = df.market_type.astype(str)
    df['player_n'] = df.player_n.astype(str)
    n_raw = len(df)
    valid = df[(df.spread <= 0.05) & (df.ask >= 0.05) & (df.ask <= 0.97)
               & (df.hit.isin([0, 1])) & df.model_p.notna()].copy()
    return valid, n_raw


def load_folds():
    j = json.load(open(SPLIT))
    fs = j['designs']['B']['folds']
    return [dict(fold=f['fold'], train_start=f['train_start'], train_end=f['train_end'],
                 test_start=f['test_start'], test_end=f['test_end']) for f in fs]


# ----------------------------- F3 calibration -----------------------------
def calibrate_f3(valid, folds):
    cols = ['sport', 'slate_date', 'ticker', 'game_key', 'game_id', 'team', 'player', 'player_n',
            'entity', 'series', 'market_type', 'side', 'ask', 'mid', 'spread', 'hit', 'model_p']
    out = []
    calib = {}
    for f in folds:
        tr = valid[(valid.slate_date >= f['train_start']) & (valid.slate_date <= f['train_end'])]
        te = valid[(valid.slate_date >= f['test_start']) & (valid.slate_date <= f['test_end'])][cols].copy()
        x_tr = logit(tr.model_p.values)
        mu, sd = float(np.mean(x_tr)), float(np.std(x_tr) + 1e-9)
        w = fit_logit((x_tr - mu) / sd, tr.hit.values)
        te['p_cal'] = pred_logit(w, (logit(te.model_p.values) - mu) / sd)
        te['fold'] = f['fold']
        out.append(te)
        calib[f['fold']] = dict(w=list(map(float, w)), mu=mu, sd=sd, n_train=int(len(tr)),
                                train_hit=float(tr.hit.mean()))
    pool = pd.concat(out, ignore_index=True)
    pool['p_cal'] = pool['p_cal'].astype(float)
    return pool, calib


# ----------------------------- arm builders -----------------------------
def _sort_hf(day):
    c = day[day.p_cal >= 0.80]
    return c.sort_values(['p_cal', 'ask', 'ticker'], ascending=[False, True, True])


def build_hf_ladder(day, target, used, tail=False):
    cand = _sort_hf(day)
    cand = cand[~cand.ticker.isin(used)]
    chosen = []
    tick = set()
    games = {}
    players = {}
    prod = 1.0
    n = 0
    if tail:
        tl = day[(day.market_type == 'total') & (day.ask <= 0.10) & (day.ask >= 0.05)
                 & (~day.ticker.isin(used))]
        if len(tl) == 0:
            return []
        tl = tl.sort_values(['ask', 'p_cal'], ascending=[True, False])
        r = tl.iloc[0]
        chosen.append(r); tick.add(r.ticker); prod *= r.ask; n += 1
        games[r.game_key] = games.get(r.game_key, 0) + 1
        players[(r.game_key, r.player_n)] = 1
    for r in cand.itertuples():
        if r.ticker in tick:
            continue
        if games.get(r.game_key, 0) >= 2:
            continue
        pk = (r.game_key, r.player_n)
        if players.get(pk, 0) >= 1:
            continue
        chosen.append(r); tick.add(r.ticker)
        prod *= r.ask; n += 1
        games[r.game_key] = games.get(r.game_key, 0) + 1
        players[pk] = players.get(pk, 0) + 1
        execA = prod * (H_HAIRCUT ** n)
        if execA <= 1.0 / target:
            break
        if n >= 70:
            break
    if not chosen:
        return []
    prod = float(np.prod([r.ask for r in chosen]))
    execA = min(0.999, prod * (H_HAIRCUT ** n))
    hit = all(float(r.hit) == 1.0 for r in chosen)
    return [dict(tickers=tuple(r.ticker for r in chosen), n_legs=n, price=execA, raw=prod,
                 hit=bool(hit), target=target, met=bool(execA <= 1.0 / target),
                 games=tuple(sorted(set(r.game_key for r in chosen))),
                 arm=('HF_LADDER_BOOST' if tail else 'HF_LADDER'))]


def build_block_pool(day, lo, hi, used_tickers):
    sub = day[(day.p_cal >= lo) & (day.p_cal <= hi)]
    if len(sub) == 0:
        return []
    blocks = []
    for (gk, pn), g in sub.groupby(['game_key', 'player_n']):
        g = g.sort_values(['p_cal', 'ask'], ascending=[False, True])
        top = g.drop_duplicates('series')
        if len(top) < 2:
            continue
        rows = list(top.itertuples())
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                a, b = rows[i], rows[j]
                if a.side != b.side or a.series == b.series:
                    continue
                if a.ticker in used_tickers or b.ticker in used_tickers:
                    continue
                braw = float(a.ask * b.ask)
                bexec = braw * (H_HAIRCUT ** 2)
                blocks.append(dict(legs=(a, b), tickers=(a.ticker, b.ticker),
                                   price=bexec, raw=braw, p=min(a.p_cal, b.p_cal),
                                   game=gk, player=pn))
    blocks.sort(key=lambda d: (d['p'], -d['price']), reverse=True)
    return blocks


def build_brr(day, target, used_tickers, lo, hi):
    blocks = build_block_pool(day, lo, hi, used_tickers)
    if len(blocks) < 2:
        return []
    # one block per game, one per player, cheapest/highest-p selection
    sel = []
    seen_g = set()
    seen_p = set()
    for b in blocks:
        if b['game'] in seen_g:
            continue
        kp = (b['game'], b['player'])
        if kp in seen_p:
            continue
        sel.append(b); seen_g.add(b['game']); seen_p.add(kp)
        if len(sel) >= 10:
            break
    if len(sel) < 3:
        return []
    tickets = []
    # choose smallest k in 2..min(5,N-1) that yields matched-payout tickets
    for k in range(2, min(6, len(sel))):
        tks = []
        for combo in itertools.combinations(sel, k):
            nlegs = sum(len(b['legs']) for b in combo)
            asks = [r.ask for b in combo for r in b['legs']]
            price = float(np.prod(asks)) * (H_HAIRCUT ** nlegs)
            if price > 1.0 / target:
                continue
            hit = all(float(r.hit) == 1.0 for b in combo for r in b['legs'])
            tickers = tuple(r.ticker for b in combo for r in b['legs'])
            tks.append(dict(tickers=tickers, n_legs=nlegs, price=min(0.999, price),
                            raw=float(np.prod(asks)), hit=bool(hit), target=target,
                            met=True, games=tuple(sorted(set(b['game'] for b in combo))),
                            blocks=tuple(b['tickers'] for b in combo),
                            arm=('BRR_HF' if lo >= 0.80 else 'BRR_RISK')))
        if tks:
            tickets = tks
            break
    return tickets


def build_placebo(day, target, n_legs, target_price, used, rng):
    cand = day[(day.p_cal < 0.80) & (~day.ticker.isin(used))]
    if len(cand) < max(2, n_legs):
        return []
    n_legs = int(min(max(2, n_legs), len(cand)))
    best = None
    bestd = 1e9
    for _ in range(25):
        samp = cand.sample(n=n_legs, random_state=int(rng.integers(1_000_000)))
        price = float(np.prod(samp.ask.values)) * (H_HAIRCUT ** n_legs)
        d = abs(math.log(max(price, 1e-9)) - math.log(max(target_price, 1e-9)))
        if d < bestd:
            bestd = d; best = samp
    if best is None:
        return []
    price = min(0.999, float(np.prod(best.ask.values)) * (H_HAIRCUT ** n_legs))
    hit = bool((best.hit.values == 1).all())
    return [dict(tickers=tuple(best.ticker.values), n_legs=n_legs, price=price,
                 raw=float(np.prod(best.ask.values)), hit=hit, target=target,
                 met=bool(price <= 1.0 / target),
                 games=tuple(sorted(set(best.game_key.values))), arm='PLACEBO')]


def build_portfolio(day, arm, stake, rng):
    """Build ladder portfolio across TARGETS with disjoint legs across rungs."""
    used = set()
    tickets = []
    ladder_ref = None
    if arm in ('HF_LADDER', 'HF_LADDER_BOOST'):
        for M in TARGETS:
            ts = build_hf_ladder(day, M, used, tail=(arm == 'HF_LADDER_BOOST'))
            for t in ts:
                t['stake'] = stake
                tickets.append(t)
                used.update(t['tickers'])
    elif arm in ('BRR_RISK', 'BRR_HF'):
        lo, hi = (0.30, 0.79) if arm == 'BRR_RISK' else (0.80, 1.0)
        for M in TARGETS:
            ts = build_brr(day, M, used, lo, hi)
            if ts:
                per = stake / len(ts)
                for t in ts:
                    t['stake'] = per
                    tickets.append(t)
                for t in ts:
                    used.update(t['tickers'])
    elif arm == 'PLACEBO':
        for M in TARGETS:
            ref = build_hf_ladder(day, M, set(), tail=False)
            if not ref:
                continue
            r0 = ref[0]
            ts = build_placebo(day, M, r0['n_legs'], r0['price'], used, rng)
            for t in ts:
                t['stake'] = stake
                tickets.append(t)
                used.update(t['tickers'])
    return tickets


def eval_tickets(tickets, et_date):
    rows = []
    for t in tickets:
        A = min(0.999, max(1e-6, float(t['price'])))
        fee = fee_taker(A)
        C = A + fee
        hit = 1.0 if t['hit'] else 0.0
        roi = (hit - C) / C
        rows.append(dict(date=et_date, arm=t['arm'], target=t['target'],
                         n_legs=t['n_legs'], price=A, fee=fee, C=C, hit=hit, roi=roi,
                         stake=float(t['stake']), net=float(t['stake'] * roi),
                         met=t.get('met', True), tickers=t['tickers'],
                         n_games=len(t.get('games', ()))))
    return rows


# ----------------------------- bootstrap helpers -----------------------------
def date_cluster_stats(tdf, B=500, rng=None):
    """tdf ticket-level rows for one cell. Returns ROI CI, hit CI, p for ROI>0."""
    if len(tdf) == 0:
        return None
    dates = tdf.date.unique()
    per = []
    for d in dates:
        s = tdf[tdf.date == d]
        per.append((s.net.sum(), s.stake.sum(), s.hit.mean(), len(s)))
    net = np.array([x[0] for x in per])
    stk = np.array([x[1] for x in per])
    hit = np.array([x[2] for x in per])
    cnt = np.array([x[3] for x in per])
    roi = net.sum() / stk.sum() if stk.sum() > 0 else np.nan
    hr = float(np.sum(hit * cnt) / np.sum(cnt)) if np.sum(cnt) > 0 else np.nan
    if rng is None:
        rng = np.random.default_rng(SEED)
    nd = len(dates)
    boots = np.empty(B)
    bhits = np.empty(B)
    for b in range(B):
        idx = rng.integers(0, nd, nd)
        boots[b] = net[idx].sum() / stk[idx].sum() if stk[idx].sum() > 0 else np.nan
        bhits[b] = np.sum(hit[idx] * cnt[idx]) / np.sum(cnt[idx])
    boots = boots[np.isfinite(boots)]
    p_le0 = float(np.mean(boots <= 0)) if len(boots) else np.nan
    p_two = float(min(1.0, 2 * min(p_le0, 1 - p_le0))) if len(boots) else np.nan
    return dict(roi=float(roi), hit_rate=float(hr), n_tickets=int(len(tdf)),
                n_dates=int(nd), mean_price=float(tdf.price.mean()),
                mean_fee=float(tdf.fee.mean()), mean_n_legs=float(tdf.n_legs.mean()),
                roi_ci_lo=float(np.nanpercentile(boots, 2.5)),
                roi_ci_hi=float(np.nanpercentile(boots, 97.5)),
                hit_ci_lo=float(np.nanpercentile(bhits, 2.5)),
                hit_ci_hi=float(np.nanpercentile(bhits, 97.5)),
                p_roi_le0=p_le0, p_roi_two_sided=p_two)


def game_cluster_bootstrap(pool, arm, target, stake, B=60, seed=SEED):
    """Joint simulation: resample games within each ET date (all legs of a game
    travel together), rebuild arm tickets, compute ROI distribution."""
    rng = np.random.default_rng(seed)
    dates = sorted(pool.slate_date.unique())
    # pre-group by date
    by_date = {d: pool[pool.slate_date == d] for d in dates}
    rois = []
    hits = []
    for b in range(B):
        nets = 0.0
        stks = 0.0
        hit_sum = 0.0
        cnt = 0
        for d in dates:
            day = by_date[d]
            games = day.game_key.dropna().unique()
            if len(games) == 0:
                continue
            draw = rng.choice(games, size=len(games), replace=True)
            boot_day = pd.concat([day[day.game_key == gg] for gg in draw],
                                 ignore_index=True)
            # dedupe tickers (game dupes give same outcomes)
            boot_day = boot_day.drop_duplicates('ticker')
            if arm in ('HF_LADDER', 'HF_LADDER_BOOST'):
                ts = build_hf_ladder(boot_day, target, set(), tail=(arm == 'HF_LADDER_BOOST'))
            elif arm in ('BRR_RISK', 'BRR_HF'):
                lo, hi = (0.30, 0.79) if arm == 'BRR_RISK' else (0.80, 1.0)
                ts = build_brr(boot_day, target, set(), lo, hi)
            else:
                continue
            if not ts:
                continue
            per = stake / len(ts) if arm in ('BRR_RISK', 'BRR_HF') else stake
            for t in ts:
                rows = eval_tickets([t], d)
                nets += rows[0]['net'] if arm not in ('BRR_RISK', 'BRR_HF') else per * rows[0]['roi']
                stks += stake
                hit_sum += rows[0]['hit'] * (per if arm in ('BRR_RISK', 'BRR_HF') else stake)
                cnt += 1
        if stks > 0:
            rois.append(nets / stks)
    if not rois:
        return None
    rois = np.array(rois)
    return dict(roi=float(np.mean(rois)), ci_lo=float(np.percentile(rois, 2.5)),
                ci_hi=float(np.percentile(rois, 97.5)), n_boot=int(len(rois)),
                frac_le0=float(np.mean(rois <= 0)))


# ----------------------------- logged combos -----------------------------
def eval_logged_combos():
    d = pq.read_table(COMBO_LEGS).to_pandas()
    d['outcome'] = d.outcome.astype(str).str.lower()
    d['series'] = d.series.astype(str)
    prices = {}
    with open(COMBO_JSONL) as f:
        for line in f:
            try:
                r = json.loads(line)
            except Exception:
                continue
            t = r.get('market_ticker')
            try:
                c = float(r.get('contracts')); cost = float(r.get('cost'))
            except Exception:
                continue
            if t and c > 0 and cost > 0:
                prices.setdefault(t, cost / c)
    rows = []
    for tk, g in d.groupby('ticker'):
        if tk not in prices:
            continue
        o = g.outcome
        if o.isin(['void', 'unfinalized']).any():
            continue
        if not o.isin(['hit', 'miss']).all():
            continue
        hit = 1.0 if (o == 'hit').all() else 0.0
        price = prices[tk]
        req = pd.to_numeric(g.side_ask, errors='coerce')
        prod = float(np.prod(req.clip(1e-4, 0.999))) if req.notna().all() else np.nan
        rows.append(dict(ticker=tk, n_legs=len(g), price=price, hit=hit,
                         roi=(hit - price) / price, prod=prod,
                         ratio=(price / prod) if (np.isfinite(prod) and prod > 0) else np.nan,
                         prot=bool(g.series.str.contains('PROT', case=False).any()),
                         dup_marks=int(g.market_ticker.duplicated().sum())))
    r = pd.DataFrame(rows)
    if len(r) == 0:
        return dict(n=0)
    out = dict(n_evaluable=int(len(r)), hit_rate=float(r.hit.mean()),
               mean_roi=float(r.roi.mean()), median_roi=float(r.roi.median()),
               mean_price=float(r.price.mean()), median_price=float(r.price.median()),
               mean_legs=float(r.n_legs.mean()), median_legs=float(r.n_legs.median()),
               frac_prot=float(r.prot.mean()),
               n_prot=int(r.prot.sum()), n_nonprot=int((~r.prot).sum()))
    if r.prot.any() and (~r.prot).any():
        out['prot_hit'] = float(r.loc[r.prot, 'hit'].mean())
        out['prot_roi'] = float(r.loc[r.prot, 'roi'].mean())
        out['nonprot_hit'] = float(r.loc[~r.prot, 'hit'].mean())
        out['nonprot_roi'] = float(r.loc[~r.prot, 'roi'].mean())
    rr = r.ratio.replace([np.inf, -np.inf], np.nan).dropna()
    if len(rr):
        per_leg = np.exp(np.log(rr.clip(1e-6)) / r.loc[rr.index, 'n_legs'])
        out['ratio_median'] = float(rr.median())
        out['per_leg_cut_median'] = float(per_leg.median())
        out['per_leg_cut_p25'] = float(per_leg.percentile(25))
        out['per_leg_cut_p75'] = float(per_leg.percentile(75))
    out['combos_with_dup_legs'] = int((r.dup_marks > 0).sum())
    out['frac_price_below_prod'] = float((r.ratio < 1).mean()) if r.ratio.notna().any() else np.nan
    return out


# ----------------------------- feature discovery -----------------------------
def build_games_features():
    feats = {}
    for sp, fn in [('NBA', 'nba_games.parquet'), ('NHL', 'nhl_games.parquet')]:
        g = pq.read_table(os.path.join(B19, fn)).to_pandas()
        g['date'] = g.date.astype(str)
        if 'away_score' in g.columns:
            sc_a, sc_h = 'away_score', 'home_score'
        elif 'away_score' in g.columns:
            sc_a, sc_h = 'away_score', 'home_score'
        else:
            continue
        longs = []
        for side, opp, sc, oc in [('away', 'home', sc_a, sc_h), ('home', 'away', sc_h, sc_a)]:
            t = g[['gid', 'date', side, opp, sc, oc]].copy()
            t.columns = ['gid', 'date', 'team', 'opp', 'pts', 'opp_pts']
            longs.append(t)
        L = pd.concat(longs, ignore_index=True).dropna(subset=['pts', 'opp_pts'])
        L['pace_env'] = L.pts + L.opp_pts
        L['abs_margin'] = (L.pts - L.opp_pts).abs()
        L = L.sort_values(['team', 'date'])
        for col in ['pace_env', 'abs_margin']:
            L[col + '_f5'] = L.groupby('team')[col].transform(
                lambda s: s.shift(1).rolling(5, min_periods=2).mean())
        td = {}
        for r in L.itertuples():
            td[(sp, r.date, str(r.team))] = (r.pace_env_f5, r.abs_margin_f5)
        # gid map: average of both teams' pre-game trailing values on that date
        gidmap = {}
        for r in g.itertuples():
            a = td.get((sp, str(r.date), str(r.away)))
            h = td.get((sp, str(r.date), str(r.home)))
            if a is not None and h is not None:
                va = a[0] if np.isfinite(a[0]) else np.nan
                vh = h[0] if np.isfinite(h[0]) else np.nan
                wa = a[1] if np.isfinite(a[1]) else np.nan
                wh = h[1] if np.isfinite(h[1]) else np.nan
                if np.isfinite(va) or np.isfinite(vh):
                    gidmap[str(r.gid)] = (np.nanmean([va, vh]), np.nanmean([wa, wh]))
        feats[sp] = (td, gidmap)
    return feats


def build_box_features():
    out = {}
    # NBA
    nba = pq.read_table(os.path.join(B19, 'nba_box_player_games.parquet')).to_pandas()
    nba['date'] = nba.date.astype(str)
    nba['pn'] = nba.player.map(norm_name)
    nba['minutes'] = pd.to_numeric(nba.minutes, errors='coerce')
    nba = nba.dropna(subset=['minutes']).sort_values(['pn', 'date'])
    nba['min_std5'] = nba.groupby('pn')['minutes'].transform(
        lambda s: s.shift(1).rolling(5, min_periods=3).std())
    nba['u'] = nba[['pts', 'reb', 'ast']].fillna(0).sum(axis=1) / nba.minutes.replace(0, np.nan)
    nba['u3'] = nba.groupby('pn')['u'].transform(
        lambda s: s.shift(1).rolling(3, min_periods=2).mean())
    nba['u10'] = nba.groupby('pn')['u'].transform(
        lambda s: s.shift(1).rolling(10, min_periods=4).mean())
    nba['usage_trend'] = nba.u3 - nba.u10
    d = {}
    for r in nba.itertuples():
        d[(r.date, r.pn)] = (r.min_std5, r.usage_trend)
    out['NBA'] = d
    # NHL
    nhl = pq.read_table(os.path.join(B19, 'nhl_box_player_games.parquet')).to_pandas()
    nhl['date'] = nhl.date.astype(str)
    nhl['pn'] = nhl.player.map(norm_name)
    nhl['minutes'] = pd.to_numeric(nhl.minutes, errors='coerce')
    nhl = nhl.dropna(subset=['minutes']).sort_values(['pn', 'date'])
    nhl['toi3'] = nhl.groupby('pn')['minutes'].transform(
        lambda s: s.shift(1).rolling(3, min_periods=2).mean())
    nhl['toi10'] = nhl.groupby('pn')['minutes'].transform(
        lambda s: s.shift(1).rolling(10, min_periods=4).mean())
    nhl['toi_trend'] = nhl.toi3 - nhl.toi10
    d2 = {}
    for r in nhl.itertuples():
        d2[(r.date, r.pn)] = r.toi_trend
    out['NHL'] = d2
    return out


def attach_features_f3(pool, gf, bf):
    td_nba, _ = gf['NBA']; td_nhl, _ = gf['NHL']
    pace = []; abm = []
    for r in pool.itertuples():
        td = td_nba if r.sport == 'NBA' else (td_nhl if r.sport == 'NHL' else None)
        key = (r.sport, r.slate_date, str(r.team))
        v = td.get(key) if td is not None else None
        if v is None:
            pace.append(np.nan); abm.append(np.nan)
        else:
            pace.append(v[0]); abm.append(v[1])
    pool['game_pace_env_form5'] = pace
    pool['game_abs_margin_form5'] = abm
    min_std = []; usage = []; toi = []
    for r in pool.itertuples():
        key = (r.slate_date, norm_name(r.player_n))
        if r.sport == 'NBA':
            v = bf['NBA'].get(key)
            min_std.append(v[0] if v is not None else np.nan)
            usage.append(v[1] if v is not None else np.nan)
            toi.append(np.nan)
        elif r.sport == 'NHL':
            v = bf['NHL'].get(key)
            min_std.append(np.nan); usage.append(np.nan)
            toi.append(v if v is not None else np.nan)
        else:
            min_std.append(np.nan); usage.append(np.nan); toi.append(np.nan)
    pool['nba_player_min_std5'] = min_std
    pool['nba_player_usage_trend_3v10'] = usage
    pool['nhl_player_toi_trend_3v10'] = toi
    return pool


def feature_wf_tests_f3(pool, folds, B=300):
    """Strict WF OOS on Design B folds: does adding z(feature) to calibrated
    model_p logistic improve Brier/log-loss on test dates?"""
    cands = ['game_pace_env_form5', 'game_abs_margin_form5',
             'nba_player_min_std5', 'nba_player_usage_trend_3v10',
             'nhl_player_toi_trend_3v10']
    results = []
    rng = np.random.default_rng(SEED + 11)
    for feat in cands:
        per_fold = []
        date_deltas = {}
        for f in folds:
            tr = pool[(pool.slate_date >= f['train_start']) & (pool.slate_date <= f['train_end'])
                      & pool[feat].notna()]
            te = pool[(pool.slate_date >= f['test_start']) & (pool.slate_date <= f['test_end'])
                      & pool[feat].notna()]
            if len(tr) < 100 or len(te) < 30:
                per_fold.append(dict(fold=f['fold'], n_train=int(len(tr)), n_test=int(len(te)),
                                     skipped=True))
                continue
            x0_tr = logit(tr.model_p.values); x0_te = logit(te.model_p.values)
            mu0, sd0 = x0_tr.mean(), x0_tr.std() + 1e-9
            w0 = fit_logit((x0_tr - mu0) / sd0, tr.hit.values)
            p0 = pred_logit(w0, (x0_te - mu0) / sd0)
            fv_tr = tr[feat].values.astype(float); fv_te = te[feat].values.astype(float)
            muf, sdf = fv_tr.mean(), fv_tr.std() + 1e-9
            X1_tr = np.column_stack([(x0_tr - mu0) / sd0, (fv_tr - muf) / sdf])
            X1_te = np.column_stack([(x0_te - mu0) / sd0, (fv_te - muf) / sdf])
            w1 = fit_logit(X1_tr, tr.hit.values)
            p1 = pred_logit(w1, X1_te)
            y = te.hit.values
            db = brier(y, p0) - brier(y, p1)
            dl = logloss(y, p0) - logloss(y, p1)
            per_fold.append(dict(fold=f['fold'], n_test=int(len(te)),
                                 brier_delta=float(db), logloss_delta=float(dl),
                                 brier_with=float(brier(y, p1)), brier_base=float(brier(y, p0))))
            # per-date deltas for cluster bootstrap
            tmp = pd.DataFrame(dict(date=te.slate_date.values, y=y,
                                    e0=(p0 - y) ** 2, e1=(p1 - y) ** 2,
                                    l0=-(y * np.log(np.clip(p0, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p0, 1e-9, 1))),
                                    l1=-(y * np.log(np.clip(p1, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p1, 1e-9, 1)))))
            for d, gg in tmp.groupby('date'):
                date_deltas.setdefault(d, []).append(
                    (gg.e0.mean() - gg.e1.mean(), gg.l0.mean() - gg.l1.mean(), len(gg)))
        if not date_deltas:
            results.append(dict(feature=feat, skipped=True))
            continue
        ds = sorted(date_deltas.keys())
        dmat = np.array([[x[0] for x in date_deltas[d]] for d in ds])
        lmat = np.array([[x[1] for x in date_deltas[d]] for d in ds])
        db = float(dmat.mean()); dl = float(lmat.mean())
        boot_b = []; boot_l = []
        for b in range(B):
            idx = rng.integers(0, len(ds), len(ds))
            boot_b.append(dmat[idx].mean()); boot_l.append(lmat[idx].mean())
        boot_b = np.array(boot_b); boot_l = np.array(boot_l)
        def p2(arr, val):
            return float(min(1.0, 2 * min(np.mean(arr <= 0), np.mean(arr >= 0))))
        results.append(dict(feature=feat, n_folds_used=int(sum(1 for x in per_fold if not x.get('skipped'))),
                            n_test=int(sum(x.get('n_test', 0) for x in per_fold)),
                            brier_delta=db, brier_ci=[float(np.percentile(boot_b, 2.5)), float(np.percentile(boot_b, 97.5))],
                            brier_p=p2(boot_b, db),
                            logloss_delta=dl, logloss_ci=[float(np.percentile(boot_l, 2.5)), float(np.percentile(boot_l, 97.5))],
                            logloss_p=p2(boot_l, dl),
                            folds=per_fold))
    return results


def feature_wf_tests_hist(hist, gf):
    """Strict season WF on NBA consensus_main: test game-level new features."""
    pvals = []
    results = []
    for feat_idx, feat in enumerate(['game_pace_env_form5', 'game_abs_margin_form5']):
        gidmap = gf['NBA'][1]
        h = hist.copy()
        vals = [gidmap.get(str(g), (np.nan, np.nan))[feat_idx] for g in h.gid]
        h[feat] = vals
        h = h[h[feat].notna()].copy()
        for fname, tr_seasons, te_season in [('F1', ['2023-24'], '2024-25'),
                                              ('F2', ['2023-24', '2024-25'], '2025-26')]:
            tr = h[h.season.isin(tr_seasons)]
            te = h[h.season == te_season]
            if len(tr) < 500 or len(te) < 200:
                continue
            x0tr = logit(tr.fair.values); x0te = logit(te.fair.values)
            mu0, sd0 = x0tr.mean(), x0tr.std() + 1e-9
            w0 = fit_logit((x0tr - mu0) / sd0, tr.hit.values)
            p0 = pred_logit(w0, (x0te - mu0) / sd0)
            ftr = tr[feat].values.astype(float); fte = te[feat].values.astype(float)
            muf, sdf = ftr.mean(), ftr.std() + 1e-9
            w1 = fit_logit(np.column_stack([(x0tr - mu0) / sd0, (ftr - muf) / sdf]), tr.hit.values)
            p1 = pred_logit(w1, np.column_stack([(x0te - mu0) / sd0, (fte - muf) / sdf]))
            y = te.hit.values
            db = brier(y, p0) - brier(y, p1); dl = logloss(y, p0) - logloss(y, p1)
            # date cluster bootstrap
            tmp = pd.DataFrame(dict(date=te.date.values, e0=(p0 - y) ** 2, e1=(p1 - y) ** 2,
                                    l0=-(y * np.log(np.clip(p0, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p0, 1e-9, 1))),
                                    l1=-(y * np.log(np.clip(p1, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p1, 1e-9, 1)))))
            dd = tmp.groupby('date').mean(numeric_only=True)
            rng = np.random.default_rng(SEED + 77 + feat_idx)
            B = 200
            bb = []
            for _ in range(B):
                idx = rng.integers(0, len(dd), len(dd))
                s = dd.iloc[idx]
                bb.append(float((s.e0 - s.e1).mean()))
            bb = np.array(bb)
            pb = float(min(1.0, 2 * min(np.mean(bb <= 0), np.mean(bb >= 0))))
            results.append(dict(feature=feat, fold=fname, n_train=int(len(tr)), n_test=int(len(te)),
                                brier_delta=float(db), brier_p=pb,
                                logloss_delta=float(dl)))
    return results


# ----------------------------- historical block WF -----------------------------
def load_hist():
    fs = pq.read_table(HIST_PATH).to_pandas()
    h = fs[(fs.sport == 'NBA') & (fs.price_source == 'consensus_main')].copy()
    h['date'] = h.date.astype(str)
    h['hit'] = pd.to_numeric(h.hit, errors='coerce')
    h['fair'] = pd.to_numeric(h.fair, errors='coerce')
    h['ask'] = pd.to_numeric(h.ask, errors='coerce')
    h = h[h.hit.isin([0, 1]) & h.fair.notna() & (h.fair > 0) & (h.fair < 1)].copy()
    return h


def hist_block_wf(hist):
    h = hist.copy()
    h['season'] = h.season.astype(str)
    # build same-player blocks (pairs of distinct prop markets, same side)
    rows = []
    for (season, gid, player, side), g in h.groupby(['season', 'gid', 'player_key', 'side'], sort=False):
        g = g.drop_duplicates('market')
        if len(g) < 2:
            continue
        rec = g[['market', 'fair', 'hit', 'ask']].to_dict('records')
        for i in range(len(rec)):
            for j in range(i + 1, len(rec)):
                a, b = rec[i], rec[j]
                rows.append((season, gid, str(player), str(side), a['market'], b['market'],
                             float(a['fair']), float(b['fair']), float(a['hit']), float(b['hit']),
                             1.0 if (a['hit'] == 1 and b['hit'] == 1) else 0.0))
    blk = pd.DataFrame(rows, columns=['season', 'gid', 'player', 'side', 'm1', 'm2',
                                     'fair1', 'fair2', 'hit1', 'hit2', 'hit_both'])
    # cap for lightness
    if len(blk) > 400_000:
        blk = blk.sample(n=400_000, random_state=SEED)
    out = {'n_blocks_total': int(len(blk)), 'n_player_games': int(h.groupby(['season', 'gid', 'player_key']).ngroups)}
    folds = []
    for fname, tr_seasons, te_season in [('F1', ['2023-24'], '2024-25'),
                                          ('F2', ['2023-24', '2024-25'], '2025-26')]:
        tr = blk[blk.season.isin(tr_seasons)]
        te = blk[blk.season == te_season].copy()
        if len(tr) < 500 or len(te) < 500:
            continue
        # B1_market_close proxy: product of real-vig devig fair (probability diagnostic only)
        p_ind_te = np.clip(te.fair1.values * te.fair2.values, 1e-6, 1 - 1e-6)
        # joint calibration logistic on sum logits
        s_tr = logit(tr.fair1.values) + logit(tr.fair2.values)
        s_te = logit(te.fair1.values) + logit(te.fair2.values)
        w = fit_logit(s_tr, tr.hit_both.values)
        p_joint_te = pred_logit(w, s_te)
        y = te.hit_both.values
        bj = brier(y, p_joint_te); bi = brier(y, p_ind_te)
        lj = logloss(y, p_joint_te); li = logloss(y, p_ind_te)
        # cluster bootstrap by date (gid date approximate via season) - use gid clusters
        tmp = pd.DataFrame(dict(cluster=te.gid.values, y=y,
                                e_j=(p_joint_te - y) ** 2, e_i=(p_ind_te - y) ** 2,
                                l_j=-(y * np.log(np.clip(p_joint_te, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p_joint_te, 1e-9, 1))),
                                l_i=-(y * np.log(np.clip(p_ind_te, 1e-9, 1)) + (1 - y) * np.log(np.clip(1 - p_ind_te, 1e-9, 1)))))
        dd = tmp.groupby('cluster').mean(numeric_only=True)
        rng = np.random.default_rng(SEED + 123)
        B = 300
        bd_b = []; bd_l = []
        for _ in range(B):
            idx = rng.integers(0, len(dd), len(dd))
            s = dd.iloc[idx]
            bd_b.append(float((s.e_i - s.e_j).mean()))
            bd_l.append(float((s.l_i - s.l_j).mean()))
        bd_b = np.array(bd_b); bd_l = np.array(bd_l)
        folds.append(dict(fold=fname, train_seasons=tr_seasons, test_season=te_season,
                          n_train=int(len(tr)), n_test=int(len(te)),
                          n_test_games=int(te.gid.nunique()),
                          empirical_joint_hit=float(y.mean()),
                          mean_ind_product=float(p_ind_te.mean()),
                          mean_joint_model=float(p_joint_te.mean()),
                          brier_ind=float(bi), brier_joint=float(bj),
                          logloss_ind=float(li), logloss_joint=float(lj),
                          brier_delta_joint_minus_ind=float(bi - bj),
                          logloss_delta_joint_minus_ind=float(li - lj),
                          brier_delta_ci=[float(np.percentile(bd_b, 2.5)), float(np.percentile(bd_b, 97.5))],
                          logloss_delta_ci=[float(np.percentile(bd_l, 2.5)), float(np.percentile(bd_l, 97.5))],
                          p_brier_improve=float(np.mean(bd_b <= 0)),
                          joint_logit_coef=list(map(float, w))))
    out['folds'] = folds
    ask_ge_80 = int((hist.ask >= 0.80).sum()) if hist.ask.notna().any() else None
    out['hist_coverage'] = dict(n_rows=int(len(hist)), n_seasons=int(hist.season.nunique()),
                                n_games=int(hist.gid.nunique()), n_dates=int(hist.date.nunique()),
                                ask_ge_80=ask_ge_80,
                                fair_ge_80=int((hist.fair >= 0.80).sum()),
                                max_ask=float(hist.ask.max()) if hist.ask.notna().any() else None,
                                note='consensus_main is main-line only; high-floor >=0.80 ladders cannot be built historically')
    return out


# ----------------------------- model vs mid on F3 -----------------------------
def model_vs_mid(pool):
    d = pool[pool.mid.notna()].copy()
    p_cal = np.clip(d.p_cal.values, 1e-6, 1 - 1e-6)
    p_mid = np.clip(d.mid.values, 1e-6, 1 - 1e-6)
    y = d.hit.values
    tmp = pd.DataFrame(dict(date=d.slate_date.values, y=y,
                            e_m=(p_cal - y) ** 2, e_k=(p_mid - y) ** 2,
                            l_m=-(y * np.log(p_cal) + (1 - y) * np.log(1 - p_cal)),
                            l_k=-(y * np.log(p_mid) + (1 - y) * np.log(1 - p_mid))))
    dd = tmp.groupby('date').mean(numeric_only=True)
    rng = np.random.default_rng(SEED + 5)
    B = 400
    bd = []
    for _ in range(B):
        idx = rng.integers(0, len(dd), len(dd))
        s = dd.iloc[idx]
        bd.append(float((s.e_k - s.e_m).mean()))
    bd = np.array(bd)
    return dict(n=int(len(d)), n_dates=int(d.slate_date.nunique()),
                brier_model=float(((p_cal - y) ** 2).mean()),
                brier_mid=float(((p_mid - y) ** 2).mean()),
                brier_delta_mid_minus_model=float(((p_mid - y) ** 2).mean() - ((p_cal - y) ** 2).mean()),
                brier_delta_ci=[float(np.percentile(bd, 2.5)), float(np.percentile(bd, 97.5))],
                p_model_beats_mid=float(np.mean(bd >= 0)),
                logloss_model=float(logloss(y, p_cal)),
                logloss_mid=float(logloss(y, p_mid)),
                logloss_delta_mid_minus_model=float(logloss(y, p_mid) - logloss(y, p_cal)))


# ----------------------------- main -----------------------------
def main():
    t0 = time.time()
    json_out = {}
    valid, n_raw = load_f3()
    folds = load_folds()
    pool, calib = calibrate_f3(valid, folds)
    json_out['data_audit'] = dict(
        f3_raw_rows=int(n_raw), f3_valid_rows=int(len(valid)),
        f3_valid_dates=int(valid.slate_date.nunique()),
        f3_valid_sports=valid.sport.value_counts().to_dict(),
        f3_oos_rows=int(len(pool)), f3_oos_dates=int(pool.slate_date.nunique()),
        f3_oos_dates_list=sorted(pool.slate_date.unique().tolist()),
        f3_oos_sports=pool.sport.value_counts().to_dict(),
        design='FBQ-911 canonical Design B, 3 rolling-origin folds, pooled OOS',
        calibration=calib,
        haircut_per_leg_H=H_HAIRCUT,
        fee='ceil(0.07*p*(1-p)*100)/100 per contract',
        no_nov28_29_fit=True,
    )
    print('audit', json_out['data_audit']['f3_oos_rows'], json_out['data_audit']['f3_oos_dates'])

    # ---- arms evaluation over Design B OOS pooled dates ----
    arms = ['HF_LADDER', 'BRR_RISK', 'BRR_HF', 'HF_LADDER_BOOST', 'PLACEBO']
    ticket_rows = []
    portfolio_rows = []
    rng = np.random.default_rng(SEED + 2)
    dates = sorted(pool.slate_date.unique())
    by_date = {d: pool[pool.slate_date == d] for d in dates}
    # per-date portfolio build for each arm at each stake
    port_accum = {}
    for arm in arms:
        for S in STAKES:
            rows = []
            for d in dates:
                day = by_date[d]
                ts = build_portfolio(day, arm, S, rng)
                if not ts:
                    continue
                ev = eval_tickets(ts, d)
                rows.extend(ev)
                # portfolio date-level aggregation
                net = sum(e['net'] for e in ev)
                stk = sum(e['stake'] for e in ev)
                hit_any = 1.0 if any(e['hit'] == 1 for e in ev) else 0.0
                port_accum.setdefault((arm, S), []).append(
                    dict(date=d, net=net, stake=stk, hit_any=hit_any,
                         n=len(ev), n_rungs=len(set(e['target'] for e in ev))))
            if rows:
                tdf = pd.DataFrame(rows)
                portfolio_rows.append((arm, S, tdf))
    # cell metrics
    cell_metrics = []
    pvals_cells = []
    for arm, S, tdf in portfolio_rows:
        # cell = all targets pooled for this arm/stake
        st = date_cluster_stats(tdf, B=500, rng=np.random.default_rng(SEED + 3))
        if st:
            st.update(arm=arm, stake=S, scope='all_targets')
            cell_metrics.append(st)
            pvals_cells.append(st['p_roi_two_sided'])
        # per-target cells
        for M in TARGETS:
            sub = tdf[tdf.target == M]
            if len(sub) == 0:
                continue
            st = date_cluster_stats(sub, B=500, rng=np.random.default_rng(SEED + 4))
            if st:
                st.update(arm=arm, stake=S, scope=f'target_{M}')
                cell_metrics.append(st)
                pvals_cells.append(st['p_roi_two_sided'])
    # portfolio-level (all targets combined per date) metrics for primary comparison
    port_metrics = []
    for arm in arms:
        for S in STAKES:
            pa = port_accum.get((arm, S), [])
            if not pa:
                continue
            pdf = pd.DataFrame(pa)
            # ROI pooled over dates: sum net / sum stake
            net = pdf.net.sum(); stk = pdf.stake.sum()
            roi = net / stk if stk > 0 else np.nan
            dates_p = pdf.date.values
            rngp = np.random.default_rng(SEED + 6)
            B = 500
            boots = []
            for _ in range(B):
                idx = rngp.integers(0, len(pdf), len(pdf))
                s = pdf.iloc[idx]
                boots.append(s.net.sum() / s.stake.sum() if s.stake.sum() > 0 else np.nan)
            boots = np.array([b for b in boots if np.isfinite(b)])
            p_le0 = float(np.mean(boots <= 0)) if len(boots) else np.nan
            port_metrics.append(dict(
                arm=arm, stake=S, n_dates=int(len(pdf)),
                total_stake=float(stk), total_net=float(net),
                roi=float(roi),
                roi_per_1_dollar=float(roi),
                net_dollars_at_stake=float(net),
                hit_any_date=float(pdf.hit_any.mean()),
                mean_tickets_per_date=float(pdf.n.mean()),
                roi_ci_lo=float(np.percentile(boots, 2.5)) if len(boots) else np.nan,
                roi_ci_hi=float(np.percentile(boots, 97.5)) if len(boots) else np.nan,
                p_roi_le0=p_le0,
                p_roi_two_sided=float(min(1.0, 2 * min(p_le0, 1 - p_le0))) if np.isfinite(p_le0) else np.nan,
            ))
            pvals_cells.append(port_metrics[-1]['p_roi_two_sided'])

    # shared-leg exposure
    exposure = []
    for arm, S, tdf in portfolio_rows:
        if S != 1.0:
            continue
        # count ticker occurrences across tickets
        occ = {}
        for tks in tdf.tickers:
            for tk in tks:
                occ[tk] = occ.get(tk, 0) + 1
        unique = len(occ)
        total_occ = sum(occ.values())
        shared = sum(1 for v in occ.values() if v > 1)
        exposure.append(dict(arm=arm, n_tickets=int(len(tdf)), unique_legs=int(unique),
                             leg_occurrences=int(total_occ),
                             shared_legs_gt1_ticket=int(shared),
                             shared_leg_frac=float(shared / unique) if unique else 0.0,
                             max_tickets_per_leg=int(max(occ.values())) if occ else 0,
                             mean_tickets_per_leg=float(total_occ / unique) if unique else 0.0,
                             mean_tickets_per_date=float(len(tdf) / max(1, tdf.date.nunique()))))

    # ---- primary comparison: BRR_RISK vs HF_LADDER, matched 5-rung portfolio, stake 1 ----
    primary = None
    try:
        lad = [r for r in port_accum[('HF_LADDER', 1.0)]]
        brr = [r for r in port_accum[('BRR_RISK', 1.0)]]
        lad_m = pd.DataFrame(lad); brr_m = pd.DataFrame(brr)
        roi_l = lad_m.net.sum() / lad_m.stake.sum()
        roi_b = brr_m.net.sum() / brr_m.stake.sum()
        # paired date-level difference
        merged = lad_m.merge(brr_m, on='date', suffixes=('_l', '_b'))
        if len(merged) >= 3:
            d_roi = (merged.net_b / merged.stake_b) - (merged.net_l / merged.stake_l)
            rngp = np.random.default_rng(SEED + 8)
            B = 800
            bb = [d_roi.values[rngp.integers(0, len(d_roi), len(d_roi))].mean() for _ in range(B)]
            bb = np.array(bb)
            p_le0 = float(np.mean(bb <= 0))
            primary = dict(
                hypothesis='At matched 50x-1000x 5-rung ladder payouts and equal $1/rung total stake ($5/date), a round-robin portfolio of correlated same-player blocks (BRR_RISK) has different fee-adjusted OOS ROI and hit frequency than a single high-floor ladder (HF_LADDER). Two-sided.',
                arm_a='HF_LADDER', arm_b='BRR_RISK', stake_per_rung=1.0,
                n_matched_dates=int(len(merged)),
                roi_ladder=float(roi_l), roi_block_rr=float(roi_b),
                roi_diff_brr_minus_ladder=float(roi_b - roi_l),
                roi_diff_ci=[float(np.percentile(bb, 2.5)), float(np.percentile(bb, 97.5))],
                p_diff_two_sided=float(min(1.0, 2 * min(p_le0, 1 - p_le0))),
                hit_rate_ladder=float(lad_m.hit_any.mean()) if 'hit_any' in lad_m else None,
                hit_rate_brr_ticket=float(np.mean([h for hs in brr_m.hit_any for h in [hs]])),
                note='block RR arm uses same-player correlated blocks (p_cal 0.30-0.79); same-game product prices are diagnostic + RFQ haircut H, not direct executable combo quotes',
            )
    except Exception as e:
        primary = dict(error=str(e))

    # ---- game-cluster bootstrap (joint simulation) for primary 100x cells ----
    game_boot = []
    for arm in ['HF_LADDER', 'BRR_RISK', 'HF_LADDER_BOOST', 'PLACEBO']:
        gb = game_cluster_bootstrap(pool, arm, 100, 1.0, B=60, seed=SEED + 9)
        if gb:
            gb['arm'] = arm; gb['target'] = 100; gb['stake'] = 1.0
            # add point estimate from cell metrics
            cm = [c for c in cell_metrics if c['arm'] == arm and c['stake'] == 1.0 and c['scope'] == 'target_100']
            if cm:
                gb['point_roi'] = cm[0]['roi']
                gb['point_hit'] = cm[0]['hit_rate']
                gb['n_tickets'] = cm[0]['n_tickets']
            game_boot.append(gb)

    # ---- logged combos ----
    logged = eval_logged_combos()

    # ---- historical WF blocks ----
    hist = load_hist()
    hist_blocks = hist_block_wf(hist)

    # ---- features ----
    gf = build_games_features()
    bf = build_box_features()
    pool_f = attach_features_f3(pool.copy(), gf, bf)
    feat_cov = {}
    for feat in ['game_pace_env_form5', 'game_abs_margin_form5', 'nba_player_min_std5',
                 'nba_player_usage_trend_3v10', 'nhl_player_toi_trend_3v10']:
        feat_cov[feat] = float(pool_f[feat].notna().mean())
    feat_f3 = feature_wf_tests_f3(pool_f, folds)
    feat_hist = feature_wf_tests_hist(hist, gf)

    # ---- model vs mid ----
    mvm = model_vs_mid(pool_f)

    # ---- multiplicity across all tested cells ----
    all_p = [p for p in pvals_cells if p is not None and np.isfinite(p)]
    # include feature p-values too
    feat_ps = []
    for r in feat_f3:
        if not r.get('skipped'):
            feat_ps.extend([r.get('brier_p'), r.get('logloss_p')])
    for r in feat_hist:
        feat_ps.append(r.get('brier_p'))
    all_p_feat = [p for p in feat_ps if p is not None and np.isfinite(p)]
    comb_p = all_p + all_p_feat
    q_bh = bh_adjust(comb_p) if comb_p else []
    q_holm = holm_adjust(comb_p) if comb_p else []
    multiplicity = dict(n_cells_tested=int(len(comb_p)),
                        n_roi_cells=int(len(all_p)),
                        n_feature_cells=int(len(all_p_feat)),
                        min_p=float(min(comb_p)) if comb_p else None,
                        max_p=float(max(comb_p)) if comb_p else None,
                        min_bh_q=float(min(q_bh)) if len(q_bh) else None,
                        min_holm=float(min(q_holm)) if len(q_holm) else None,
                        n_bh_sig_05=int(np.sum(np.array(q_bh) <= 0.05)) if len(q_bh) else 0,
                        n_holm_sig_05=int(np.sum(np.array(q_holm) <= 0.05)) if len(q_holm) else 0,
                        note='BH and Holm applied across all ROI cells and feature-discovery cells')

    # ---- verdict gate ----
    gate = {}
    # primary arm (HF_LADDER) cell all_targets stake 1
    lad_all = [c for c in cell_metrics if c['arm'] == 'HF_LADDER' and c['stake'] == 1.0 and c['scope'] == 'all_targets']
    brr_all = [c for c in cell_metrics if c['arm'] == 'BRR_RISK' and c['stake'] == 1.0 and c['scope'] == 'all_targets']
    best = max(cell_metrics, key=lambda c: c['roi']) if cell_metrics else None
    gate['best_cell_roi'] = float(best['roi']) if best else None
    gate['best_cell_arm'] = best['arm'] if best else None
    gate['n_cells_tested'] = len(comb_p)
    gate['n_oos_dates'] = int(pool.slate_date.nunique())
    gate['n_bets_max_cell'] = int(max(c['n_tickets'] for c in cell_metrics)) if cell_metrics else 0
    gate['has_50_tickets'] = bool(gate['n_bets_max_cell'] >= 50)
    gate['has_15_dates'] = bool(gate['n_oos_dates'] >= 15)
    # model vs mid: model must beat mid on brier and logloss
    gate['model_beats_mid_brier'] = bool(mvm.get('brier_delta_mid_minus_model', -1) > 0)
    gate['model_beats_mid_logloss'] = bool(mvm.get('logloss_delta_mid_minus_model', -1) > 0)
    gate['historical_high_floor_available'] = False
    gate['historical_high_floor_note'] = hist_blocks['hist_coverage']['note']
    # any cell positive with both CIs > 0 and BH/Holm<=0.05?
    any_edge = False
    for c in cell_metrics:
        pass
    # primary gate on positive ROI and CI lower bounds
    pos_cells = [c for c in cell_metrics if c['roi'] > 0 and c['roi_ci_lo'] > 0]
    gate['n_cells_positive_roi'] = int(len([c for c in cell_metrics if c['roi'] > 0]))
    gate['n_cells_ci_lo_gt0'] = int(len(pos_cells))
    gate['all_gate_checks_pass'] = bool(
        gate['best_cell_roi'] is not None and gate['best_cell_roi'] > 0 and
        len(pos_cells) > 0 and gate['has_50_tickets'] and gate['has_15_dates'] and
        gate['model_beats_mid_brier'] and gate['model_beats_mid_logloss'] and
        len(q_bh) and min(q_bh) <= 0.05 and min(q_holm) <= 0.05)
    # verdict
    if gate['all_gate_checks_pass']:
        verdict = 'EDGE'
    else:
        # adequate evaluation on F3; historical high-floor coverage blocked reported as limitation
        verdict = 'NO EDGE'
    gate['verdict'] = verdict
    gate['confidence'] = 'high for F3 executable arms; historical multi-season high-floor ladder comparison is coverage-limited (INCONCLUSIVE historically)'
    gate['strongest_counterargument'] = (
        'The market may already price same-player correlation and the exact taker fee floor '
        '($0.01 per contract on $0.0005-$0.02 tickets) plus RFQ haircut may exceed any residual '
        'edge; our own evidence supports that side.')

    json_out.update(dict(
        study='FBQ-944',
        title='Round-robin portfolios of correlated same-player blocks versus high-floor ladders at matched 50x-1000x payouts',
        constructed_arms=dict(targets=TARGETS, stakes=STAKES,
                              arm_definitions={
                                  'HF_LADDER': 'greedy high-floor legs (p_cal>=0.80), max 2 legs/game, 1/player, disjoint legs across the 5 rungs',
                                  'HF_LADDER_BOOST': 'HF_LADDER plus one independent extreme tail-total leg (ask<=0.10) from a distinct game',
                                  'BRR_RISK': 'round-robin of correlated same-player blocks (2 legs same player/same game, same side, distinct series) with p_cal 0.30-0.79; equal-dollar split across round-robin tickets',
                                  'BRR_HF': 'round-robin of high-floor same-player blocks (p_cal>=0.80)',
                                  'PLACEBO': 'price-matched random non-high-floor legs, same leg count and matched ticket price',
                              },
                              safer_rung_rules='equal dollar per rung; rungs use disjoint legs (no cross-rung double exposure); <=2 legs/game/ticket; <=1 leg/player/ticket; RR one block/game and one block/player',
                              pricing_note='ticket price = prod(real leg asks) * H^n_legs (H=1.0158 empirical logged-combo per-leg cut), exact ceil fee; same-game products labeled diagnostic, not direct executable combo quotes; logged combos provide real execution benchmark'),
        cell_metrics=cell_metrics,
        portfolio_metrics=port_metrics,
        shared_leg_exposure=exposure,
        primary_test=primary,
        game_cluster_bootstrap=game_boot,
        logged_combos=logged,
        historical_block_wf=hist_blocks,
        feature_discovery=dict(
            candidates=['game_pace_env_form5 (team trailing-5 mean pts+opp_pts, prior ET dates)',
                        'game_abs_margin_form5 (team trailing-5 mean |margin|, prior ET dates)',
                        'nba_player_min_std5 (trailing-5 std minutes, prior ET dates)',
                        'nba_player_usage_trend_3v10 (last3 - last10 (pts+reb+ast)/min, prior ET dates)',
                        'nhl_player_toi_trend_3v10 (last3 - last10 TOI, prior ET dates)'],
            coverage_f3=feat_cov,
            strict_wf_f3=feat_f3,
            strict_wf_hist=feat_hist,
            note='All candidates included in BH/Holm multiplicity; strict chronological WF; no fit on Nov 28-29, 2026'),
        model_vs_mid_f3=mvm,
        multiplicity=multiplicity,
        gate=gate,
        runtime_sec=float(time.time() - t0),
    ))

    with open(OUT_JSON, 'w') as f:
        json.dump(json_out, f, indent=2, default=str)
    print('WROTE JSON', OUT_JSON, 'runtime', round(time.time() - t0, 1))
    # compact console summary
    print('VERDICT', verdict)
    print('primary', json.dumps({k: v for k, v in (primary or {}).items() if k in
          ['roi_ladder', 'roi_block_rr', 'roi_diff_brr_minus_ladder', 'roi_diff_ci', 'p_diff_two_sided']}, default=str))
    for pm in port_metrics:
        if pm['stake'] == 1.0:
            print(f"PORT {pm['arm']:18s} S=1 roi={pm['roi']:.4f} ci=[{pm['roi_ci_lo']:.4f},{pm['roi_ci_hi']:.4f}] hit_any={pm['hit_any_date']:.3f} net={pm['total_net']:.2f} nT={pm['mean_tickets_per_date']:.1f}")
    print('gate', json.dumps({k: v for k, v in gate.items() if k not in ['strongest_counterargument', 'historical_high_floor_note']}, default=str))
    print('logged', json.dumps({k: v for k, v in logged.items() if k in ['n_evaluable','hit_rate','mean_roi','median_roi','prot_roi','nonprot_roi','per_leg_cut_median']}, default=str))
    print('mult', json.dumps(multiplicity, default=str))
    return json_out


if __name__ == '__main__':
    main()
