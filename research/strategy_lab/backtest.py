#!/usr/bin/env python3
"""Strategy Lab v1: offline PAPER-MONEY parlay-rule backtest.  Read-only on repo data.
No network, no Kalshi calls, no DB writes.  Run from repo root:
    python3 research/strategy_lab/backtest.py
Writes research/strategy_lab/results.json (and prints a summary).

Data (all already graded in-repo from Kalshi public settlement):
  A) data/real_kalshi_combos.jsonl             -> combo-level census (tiny graded sample)
  B) research/rules_eval_2026-11-12/history_legs.json   (legs of real Kalshi combos, Oct 21-Nov 5)
     research/rules_eval_2026-11-12/legs_graded_final.json (legs of real combos, Nov 10-12)
     Each leg: our model prob p for the side held, Kalshi ask for that side, hit 0/1.
Paper parlays are SYNTHETIC: built from the unique graded legs of each night under each rule,
priced at product(asks) * markup (+ Kalshi-style fee), settled on the real leg outcomes.
"""
import json, math, random, itertools, collections, statistics, sys, os
random.seed(20261128)
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'research/strategy_lab/results.json')
BANK0 = 12.73
MAX_PER_DAY = 10          # paper parlays per night per rule
MARKUP_PRIMARY = 1.00     # parlay price = prod(ask) * markup ; sensitivity run at 1.30
MARKUP_SENS = 1.30
FEE_RATE = 0.07           # fee/contract = 0.07*c*(1-c)  (assumption, Kalshi-style)
EPS = 1e-4

# ---------------------------------------------------------------- A) combo census
def combo_census():
    rows = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
    plc = [r for r in rows if r.get('event') != 'settlement' and r.get('placed_at')]
    stl = [r for r in rows if r.get('event') == 'settlement']
    by_id = {r.get('id'): r for r in plc if r.get('id')}
    by_tk = {r.get('market_ticker'): r for r in plc if r.get('market_ticker')}
    matched, unmatched = [], []
    for s in stl:
        p = by_id.get(s.get('ref_id')) or by_tk.get(s.get('ticker'))
        (matched if p else unmatched).append((s, p))
    pl_dates = sorted(r['placed_at'][:10] for r in plc)
    sizes = [r['size'] for r in plc if r.get('size')]
    comb_settled = [s for s, p in matched + unmatched if 'MVE' in (s.get('ticker') or '')]
    return dict(
        total_rows=len(rows), placement_rows=len(plc), settlement_rows=len(stl),
        placed_date_min=pl_dates[0], placed_date_max=pl_dates[-1],
        settlement_rows_won=sum(1 for s in stl if s.get('won')),
        settlement_rows_lost=sum(1 for s in stl if s.get('won') is False),
        settled_combo_tickets=len(comb_settled),
        settled_combo_wins=sum(1 for s in comb_settled if s.get('won')),
        settled_stake_total=round(sum(s.get('stake', 0) or 0 for s in stl), 4),
        settled_revenue_total=round(sum(s.get('revenue', 0) or 0 for s in stl), 4),
        placement_rows_with_joint_model=sum(1 for r in plc if r.get('joint_model') is not None),
        placement_rows_with_size=len(sizes),
        median_legs=statistics.median(sizes) if sizes else None,
        settlements_matched_to_placement=len(matched), settlements_unmatched=len(unmatched),
        placed_stake_total=round(sum(r.get('stake', 0) or 0 for r in plc), 2),
        mean_joint_model_of_placed=(statistics.mean([r['joint_model'] for r in plc if r.get('joint_model') is not None]) if any(r.get('joint_model') is not None for r in plc) else None),
        expected_wins_by_joint_model_on_settled=round(sum((p or {}).get('joint_model') or 0 for s, p in matched), 6),
    )

# ---------------------------------------------------------------- B) leg pool
def game_of(ticker):
    parts = ticker.split('-')
    return parts[1] if len(parts) > 1 else ticker

def player_of(ticker):
    parts = ticker.split('-')
    return parts[2] if len(parts) > 3 else None   # prop tickers: SER-GAME-PLAYERKEY-thr

def load_pool():
    legs = {}
    h = json.load(open(os.path.join(ROOT, 'research/rules_eval_2026-11-12/history_legs.json')))['legs']
    f = json.load(open(os.path.join(ROOT, 'research/rules_eval_2026-11-12/legs_graded_final.json')))['legs']
    for src, L in (('history', h), ('final', f)):
        for l in L:
            if l.get('hit') is None or l.get('p') is None or l.get('ask') is None:
                continue
            k = ('2026-' + l['date'], l['ticker'], l['side'])
            if k in legs: continue
            legs[k] = dict(date=k[0], ticker=l['ticker'], side=l['side'], p=float(l['p']), ask=float(l['ask']),
                           hit=int(l['hit']), game=game_of(l['ticker']), player=player_of(l['ticker']), src=src)
    pool = sorted(legs.values(), key=lambda x: (x['date'], x['ticker']))
    return pool

def split_dates(pool, frac=0.70):
    cnt = collections.Counter(l['date'] for l in pool)
    dates = sorted(cnt); tot = sum(cnt.values()); acc = 0; train = []
    for d in dates:
        if acc / tot >= frac: break
        train.append(d); acc += cnt[d]
    return train, [d for d in dates if d not in train]

# ---------------------------------------------------------------- scoring
def brier(ps, ys): return sum((p - y) ** 2 for p, y in zip(ps, ys)) / len(ps) if ps else None
def logloss(ps, ys):
    if not ps: return None
    return -sum(y * math.log(min(max(p, EPS), 1 - EPS)) + (1 - y) * math.log(min(max(1 - p, EPS), 1 - EPS)) for p, y in zip(ps, ys)) / len(ps)

# ---------------------------------------------------------------- parlay building
def adj_p(l, w): return (1 - w) * l['p'] + w * l['ask']

def build_parlays(legs_by_date, k, thr, gmax, w, markup):
    """Greedy: per night, sort eligible legs by adjusted p desc; make disjoint parlays of k legs,
    <=gmax legs per game, one leg per player.  Keep best MAX_PER_DAY parlays by joint adj p."""
    out = []
    for d, L in legs_by_date.items():
        el = sorted([l for l in L if adj_p(l, w) >= thr], key=lambda l: (-adj_p(l, w), l['ticker']))
        used = set(); day = []
        while True:
            cur, gc, pl = [], collections.Counter(), set()
            for i, l in enumerate(el):
                if i in used: continue
                if gc[l['game']] >= gmax: continue
                if l['player'] and l['player'] in pl: continue
                cur.append(i); gc[l['game']] += 1
                if l['player']: pl.add(l['player'])
                if len(cur) == k: break
            if len(cur) < k: break
            used.update(cur); day.append([el[i] for i in cur])
        for legs in day[:MAX_PER_DAY]:
            pj = math.prod(adj_p(l, w) for l in legs)
            pj_raw = math.prod(l['p'] for l in legs)
            c = min(math.prod(l['ask'] for l in legs) * markup, 0.999)
            cost = c + FEE_RATE * c * (1 - c)           # per $1-payout contract
            out.append(dict(date=d, k=k, pj=pj, pj_raw=pj_raw, c=c, cost=cost, win=int(all(l['hit'] for l in legs)),
                            games=len({l['game'] for l in legs}), ticks=[l['ticker'] for l in legs]))
    return out

def simulate(parlays, staking, frac=None, bank0=BANK0):
    """staking: 'flat' ($1 on every parlay), 'flat_edge' ($1 only if adj joint p > cost), 'kelly' (frac Kelly, edge only).
    Kelly sized on start-of-night bankroll, scaled so a night never stakes more than start bankroll."""
    bank = bank0; peak = bank0; mdd_abs = 0.0; mdd_pct = 0.0
    n = wins = 0; staked = pnl_tot = 0.0; recs = []
    for d in sorted({p['date'] for p in parlays}):
        day = [p for p in parlays if p['date'] == d]
        st = []
        for p in day:
            if staking == 'flat': s = 1.0
            elif staking == 'flat_edge': s = 1.0 if p['pj'] > p['cost'] else 0.0
            else:
                edge = (p['pj'] - p['cost']) / (1 - p['cost'])
                s = frac * edge * bank if edge > 0 else 0.0
            st.append(s)
        tot = sum(st)
        if staking == 'kelly' and tot > bank and tot > 0: st = [s * bank / tot for s in st]
        day_pnl = 0.0
        for p, s in zip(day, st):
            if s <= 0: continue
            contracts = s / p['cost']
            pnl = contracts * 1.0 - s if p['win'] else -s
            day_pnl += pnl; n += 1; wins += p['win']; staked += s; pnl_tot += pnl
            recs.append(dict(date=d, stake=s, pnl=pnl, win=p['win'], pj=p['pj'], cost=p['cost']))
        bank = max(bank + day_pnl, 0.0)
        peak = max(peak, bank)
        mdd_abs = max(mdd_abs, peak - bank); mdd_pct = max(mdd_pct, (peak - bank) / peak if peak > 0 else 0)
    return dict(n=n, wins=wins, hit=(wins / n if n else None), staked=round(staked, 4), pnl=round(pnl_tot, 4),
                roi=(pnl_tot / staked if staked > 0 else None), max_dd_abs=round(mdd_abs, 4), max_dd_pct=round(mdd_pct, 4),
                end_bank=round(bank, 4), recs=recs)

def boot_roi(recs, reps=2000, by_date=True):
    """95% bootstrap interval for ROI (sum pnl / sum stake). by_date=True resamples nights (cluster)."""
    if not recs: return None
    if by_date:
        g = collections.defaultdict(list)
        for r in recs: g[r['date']].append(r)
        units = list(g.values())
    else:
        units = [[r] for r in recs]
    vals = []
    for _ in range(reps):
        s = [random.choice(units) for _ in units]
        st = sum(r['stake'] for u in s for r in u)
        if st > 0: vals.append(sum(r['pnl'] for u in s for r in u) / st)
    vals.sort()
    return [round(vals[int(0.025 * len(vals))], 4), round(vals[int(0.975 * len(vals)) - 1], 4)]

def wilson(w, n, z=1.96):
    if n == 0: return None
    ph = w / n; d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d; h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]

def spearman(a, b):
    def rk(x):
        o = sorted(range(len(x)), key=lambda i: x[i]); r = [0] * len(x); i = 0
        while i < len(o):
            j = i
            while j + 1 < len(o) and x[o[j + 1]] == x[o[i]]: j += 1
            for t in range(i, j + 1): r[o[t]] = (i + j) / 2
            i = j + 1
        return r
    ra, rb = rk(a), rk(b)
    ma, mb = statistics.mean(ra), statistics.mean(rb)
    num = sum((x - ma) * (y - mb) for x, y in zip(ra, rb))
    den = math.sqrt(sum((x - ma) ** 2 for x in ra) * sum((y - mb) ** 2 for y in rb))
    return num / den if den else None

def strip(res): return {k: v for k, v in res.items() if k != 'recs'}

# ---------------------------------------------------------------- main
def main():
    out = {}
    out['combo_census'] = combo_census()
    pool = load_pool()
    train_d, test_d = split_dates(pool)
    by_date = collections.defaultdict(list)
    for l in pool: by_date[l['date']].append(l)
    tr_by = {d: by_date[d] for d in train_d}; te_by = {d: by_date[d] for d in test_d}
    trl = [l for d in train_d for l in by_date[d]]; tel = [l for d in test_d for l in by_date[d]]
    out['pool'] = dict(unique_legs=len(pool), dates=sorted(by_date), train_dates=train_d, test_dates=test_d,
                       train_legs=len(trl), test_legs=len(tel),
                       by_src=dict(collections.Counter(l['src'] for l in pool)),
                       sides=dict(collections.Counter(l['side'] for l in pool)))
    # leg-level probability quality
    leg_q = {}
    for name, L in (('train', trl), ('test', tel)):
        ys = [l['hit'] for l in L]
        leg_q[name] = dict(n=len(L), hit_rate=round(sum(ys) / len(ys), 4), wilson95=wilson(sum(ys), len(ys)),
                           mean_model_p=round(statistics.mean(l['p'] for l in L), 4), mean_ask=round(statistics.mean(l['ask'] for l in L), 4),
                           brier_model=round(brier([l['p'] for l in L], ys), 5), logloss_model=round(logloss([l['p'] for l in L], ys), 5),
                           brier_ask=round(brier([l['ask'] for l in L], ys), 5), logloss_ask=round(logloss([l['ask'] for l in L], ys), 5))
        for w in (0.5,):
            ps = [adj_p(l, w) for l in L]
            leg_q[name][f'brier_shrink_w{w}'] = round(brier(ps, ys), 5); leg_q[name][f'logloss_shrink_w{w}'] = round(logloss(ps, ys), 5)
    out['leg_quality'] = leg_q

    # grid
    Ks = [2, 3, 4, 5]; THR = [0.70, 0.75, 0.80, 0.85]; GM = [1, 2, 99]; WS = [0.0, 0.5, 1.0]
    STK = [('flat', None), ('flat_edge', None), ('kelly', 0.10), ('kelly', 0.25)]
    grid = []
    for k, thr, gm, w in itertools.product(Ks, THR, GM, WS):
        ptr = build_parlays(tr_by, k, thr, gm, w, MARKUP_PRIMARY)
        pte = build_parlays(te_by, k, thr, gm, w, MARKUP_PRIMARY)
        for sname, fr in STK:
            a = simulate(ptr, sname, fr); b = simulate(pte, sname, fr)
            grid.append(dict(k=k, thr=thr, gmax=gm, w=w, staking=sname, frac=fr, n_cand_train=len(ptr), n_cand_test=len(pte),
                             train=strip(a), test=strip(b)))
    out['n_rules'] = len(grid)

    # persistence across rules (flat staking): does train ROI predict test ROI?
    for sname, fr in STK:
        rs = [g for g in grid if g['staking'] == sname and g['frac'] == fr and g['train']['n'] >= 10 and g['test']['n'] >= 5]
        if len(rs) > 5:
            out.setdefault('persistence', {})[f'{sname}_{fr}'] = dict(
                n_rules=len(rs), spearman_train_vs_test_roi=round(spearman([g['train']['roi'] for g in rs], [g['test']['roi'] for g in rs]), 3),
                share_train_roi_pos=round(sum(g['train']['roi'] > 0 for g in rs) / len(rs), 3),
                share_test_roi_pos=round(sum(g['test']['roi'] > 0 for g in rs) / len(rs), 3),
                median_test_roi=round(statistics.median(g['test']['roi'] for g in rs), 4))

    # selection rule: best TRAIN ROI per staking scheme, min 20 train bets / 10 test bets  (honest OOS)
    sel = {}
    for sname, fr in STK:
        rs = [g for g in grid if g['staking'] == sname and g['frac'] == fr and g['train']['n'] >= 20 and g['test']['n'] >= 10]
        if not rs: continue
        best = max(rs, key=lambda g: g['train']['roi']); sel[f'{sname}_{fr}'] = best
    out['selected_by_train_roi'] = {}
    for key, g in sel.items():
        ptr = build_parlays(tr_by, g['k'], g['thr'], g['gmax'], g['w'], MARKUP_PRIMARY)
        pte = build_parlays(te_by, g['k'], g['thr'], g['gmax'], g['w'], MARKUP_PRIMARY)
        a = simulate(ptr, g['staking'], g['frac']); b = simulate(pte, g['staking'], g['frac'])
        pte_s = build_parlays(te_by, g['k'], g['thr'], g['gmax'], g['w'], MARKUP_SENS)
        b_s = simulate(pte_s, g['staking'], g['frac'])
        def pq(ps):
            return dict(parlays=len(ps), brier_joint_adj=round(brier([p['pj'] for p in ps], [p['win'] for p in ps]), 5) if ps else None,
                        logloss_joint_adj=round(logloss([p['pj'] for p in ps], [p['win'] for p in ps]), 5) if ps else None,
                        brier_joint_market=round(brier([min(p['c'], 0.999) for p in ps], [p['win'] for p in ps]), 5) if ps else None,
                        logloss_joint_market=round(logloss([p['c'] for p in ps], [p['win'] for p in ps]), 5) if ps else None,
                        mean_joint_adj=round(statistics.mean(p['pj'] for p in ps), 4) if ps else None,
                        mean_joint_raw_model=round(statistics.mean(p['pj_raw'] for p in ps), 4) if ps else None,
                        mean_price=round(statistics.mean(p['c'] for p in ps), 4) if ps else None,
                        realized_win_rate=round(statistics.mean(p['win'] for p in ps), 4) if ps else None)
        out['selected_by_train_roi'][key] = dict(
            rule=dict(k=g['k'], min_leg_p=g['thr'], max_legs_per_game=g['gmax'], shrink_w=g['w'], staking=g['staking'], kelly_frac=g['frac']),
            train=strip(a) | dict(roi_ci_nights=boot_roi(a['recs']), roi_ci_parlays=boot_roi(a['recs'], by_date=False), hit_wilson=wilson(a['wins'], a['n']), quality=pq(ptr)),
            test=strip(b) | dict(roi_ci_nights=boot_roi(b['recs']), roi_ci_parlays=boot_roi(b['recs'], by_date=False), hit_wilson=wilson(b['wins'], b['n']), quality=pq(pte)),
            test_markup_1p30=strip(b_s) | dict(roi_ci_parlays=boot_roi(b_s['recs'], by_date=False)))
    # best OOS rules (selection-biased; descriptive only)
    top = sorted([g for g in grid if g['test']['n'] >= 10 and g['train']['n'] >= 10 and g['staking'] == 'flat'], key=lambda g: -g['test']['roi'])[:5]
    def _ci(g):
        r = simulate(build_parlays(te_by, g['k'], g['thr'], g['gmax'], g['w'], MARKUP_PRIMARY), 'flat')
        r2 = simulate(build_parlays(te_by, g['k'], g['thr'], g['gmax'], g['w'], MARKUP_SENS), 'flat')
        return dict(test_roi_ci_parlays=boot_roi(r['recs'], by_date=False), test_roi_ci_nights=boot_roi(r['recs']),
                    test_hit_wilson=wilson(r['wins'], r['n']), test_roi_at_markup_1p30=round(r2['roi'], 4))
    out['top5_test_roi_flat_SELECTION_BIASED'] = [dict(k=g['k'], thr=g['thr'], gmax=g['gmax'], w=g['w'], train=strip(g['train']), test=strip(g['test']), **_ci(g)) for g in top]
    # baselines: unselected means
    fl = [g for g in grid if g['staking'] == 'flat' and g['test']['n'] >= 10]
    out['baseline_all_flat_rules'] = dict(n_rules=len(fl), mean_test_roi=round(statistics.mean(g['test']['roi'] for g in fl), 4),
                                         frac_rules_test_roi_pos=round(sum(g['test']['roi'] > 0 for g in fl) / len(fl), 3))
    # sensitivity: whole grid at markup 1.30, flat
    fl13 = []
    for k, thr, gm, w in itertools.product(Ks, THR, GM, WS):
        b = simulate(build_parlays(te_by, k, thr, gm, w, MARKUP_SENS), 'flat')
        if b['n'] >= 10: fl13.append(b['roi'])
    out['grid_flat_markup_1p30_test'] = dict(n_rules=len(fl13), mean_roi=round(statistics.mean(fl13), 4), max_roi=round(max(fl13), 4), frac_pos=round(sum(r > 0 for r in fl13) / len(fl13), 3))

    # Monte Carlo extrapolation using train-selected flat_edge/kelly rule's OOS parlay outcomes
    out['monte_carlo'] = monte_carlo(sel, te_by)
    json.dump(out, open(OUT, 'w'), indent=1, default=str)
    print(json.dumps({k: v for k, v in out.items() if k not in ('top5_test_roi_flat_SELECTION_BIASED',)}, indent=1, default=str)[:12000])

def monte_carlo(sel, te_by, days=30, paths=5000):
    res = {}
    for key in ('kelly_0.1', 'kelly_0.25'):
        g = sel.get(key)
        if not g: continue
        pte = build_parlays(te_by, g['k'], g['thr'], g['gmax'], g['w'], MARKUP_PRIMARY)
        byd = collections.defaultdict(list)
        for p in pte: byd[p['date']].append(p)
        nights = list(byd.values())
        if not nights: continue
        fin = []
        for _ in range(paths):
            bank = BANK0
            for _ in range(days):
                day = random.choice(nights)
                st = []
                for p in day:
                    e = (p['pj'] - p['cost']) / (1 - p['cost'])
                    st.append(g['frac'] * e * bank if e > 0 else 0.0)
                tot = sum(st)
                if tot > bank and tot > 0: st = [s * bank / tot for s in st]
                bank += sum((s / p['cost'] - s) if p['win'] else -s for p, s in zip(day, st))
                bank = max(bank, 0.0)
            fin.append(bank)
        fin.sort()
        q = lambda x: round(fin[int(x * len(fin)) - 1], 2)
        res[key] = dict(rule=dict(k=g['k'], thr=g['thr'], gmax=g['gmax'], w=g['w']), nights_pool=len(nights), days=days, paths=paths,
                        p05=q(0.05), p25=q(0.25), median=q(0.5), p75=q(0.75), p95=q(0.95), mean=round(statistics.mean(fin), 2),
                        p_below_6=round(sum(f < 6.365 for f in fin) / len(fin), 3), p_above_2x=round(sum(f > 2 * BANK0 for f in fin) / len(fin), 3),
                        note='EXTRAPOLATION: bootstrap of the test-split nights only; assumes OOS nights are representative.')
    return res

if __name__ == '__main__':
    main()
