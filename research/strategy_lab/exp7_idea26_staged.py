#!/usr/bin/env python3
"""Strategy Lab Exp 7 (IDEA-26): staged rolling parlay, PAPER REPLAY ONLY. No orders, no RFQs.
Input: exp7_cache/exp7_legs.json (built by exp7_collect.py from public GETs) + exp6_results.json markup buckets.
Long-combo comparison = the ACCEPTED fill price (yes_price) of each placed ticket, i.e. the maker quote we took.
Never posted_mult, never 1/prod(asks). Both sides are compared NET of the Kalshi taker fee 0.07*C*P*(1-P).
Output: exp7_idea26_results.json"""
import json, os, math, statistics, collections, random, datetime as dt
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SL = os.path.join(ROOT, 'research/strategy_lab')
tix = json.load(open(os.path.join(SL, 'exp7_cache/exp7_legs.json')))
E6 = json.load(open(os.path.join(SL, 'exp6_results.json')))['median_markup_by_bucket']
f = lambda s: dt.datetime.fromisoformat(s.replace('Z', '+00:00'))
# sport median settle lag (h) from settled legs in this sample, used only for not-yet-settled legs
lag = collections.defaultdict(list)
for t in tix:
    for l in t['legs']:
        if l['settlement_ts'] and l['game_start']: lag[l['sport']].append((f(l['settlement_ts']) - f(l['game_start'])).total_seconds() / 3600)
LAGMED = {s: statistics.median(v) for s, v in lag.items()}
ACT_BUFFER_MIN = 5  # minutes needed to see the settle and place the next stage
def settle_of(l):
    if l['settlement_ts']: return f(l['settlement_ts']), 'actual'
    return f(l['game_start']) + dt.timedelta(hours=LAGMED.get(l['sport'], 3.5)), 'est_median_lag'

def bucket_markup(n, m_short):
    if n == 1: return 1.0
    if n <= 4: return m_short
    for k, (lo, hi) in {'5-7': (5, 7), '8-12': (8, 12), '13-20': (13, 20), '21-40': (21, 40), '41+': (41, 10**6)}.items():
        if lo <= n <= hi: return E6[k]['median']

def net_mult_exact(P):  # $ payout per $ spent incl. fee, fractional contracts
    return 1.0 / (P * (1 + 0.07 * (1 - P)))

def stage_cent(bank, P):  # fee rounded UP to the cent per order (Kalshi schedule for ordinary markets; NOT observed on our combos)
    C = bank / (P * (1 + 0.07 * (1 - P)))
    for _ in range(60):
        fee = math.ceil(0.07 * C * P * (1 - P) * 100 - 1e-9) / 100
        if C * P + fee <= bank + 1e-12: break
        C *= 0.999
    return C  # payout if hit

def chain(groups, m_short, fee_mode='exact', stake=1.0):
    bank = stake
    for g in groups:
        P = min(math.prod(l['ask'] for l in g) * bucket_markup(len(g), m_short), 0.999)
        bank = bank * net_mult_exact(P) if fee_mode == 'exact' else stage_cent(bank, P)
    return bank / stake

def exact_windows(legs):  # finest: distinct game start times
    d = collections.defaultdict(list)
    for l in legs: d[l['game_start']].append(l)
    return [d[k] for k in sorted(d)]

def feasible_stages(legs):  # greedy: new stage only when the next game starts after the current stage has settled (+buffer)
    games = collections.defaultdict(list)
    for l in legs: games[(l['game_start'], l['game_id'])].append(l)
    stages, cur, cur_settle, slacks = [], [], None, []
    for k in sorted(games):
        st = f(k[0])
        if cur and st >= cur_settle + dt.timedelta(minutes=ACT_BUFFER_MIN):
            slacks.append((st - cur_settle).total_seconds() / 60); stages.append(cur); cur, cur_settle = [], None
        cur += games[k]
        s = max(settle_of(l)[0] for l in games[k])
        cur_settle = s if cur_settle is None else max(cur_settle, s)
    if cur: stages.append(cur)
    return stages, slacks

def boot_median(x, groups, B=4000, seed=7):
    rng = random.Random(seed); G = collections.defaultdict(list)
    for v, g in zip(x, groups): G[g].append(v)
    keys = list(G); meds = []
    for _ in range(B):
        s = [v for k in (rng.choice(keys) for _ in keys) for v in G[k]]
        meds.append(statistics.median(s))
    meds.sort(); return [round(meds[int(.025 * B)], 3), round(meds[int(.975 * B)], 3)]

out = dict(paper_only=True, idea='IDEA-26 (ideas.jsonl IDEA-2026-11-28-26)', exp='Exp 7',
           long_quote_definition='accepted fill yes_price of the placed ticket (maker quote we took); net multiple = 1/(P*(1+0.07*(1-P))). quoted_mult only exists on 4 Nov 29 tickets and equals 1/yes_price there.',
           fee_model='0.07*C*P*(1-P); verified on 91 placement rows (82 within $0.0001, median ratio 1.0005, no cent rounding on combos)',
           settle_lag_median_h_by_sport={k: round(v, 2) for k, v in LAGMED.items()}, markup_buckets_exp6=E6)
excl = collections.Counter(); T = []
for t in tix:
    if t['dup_of']: excl['duplicate legs file (add-on order)'] += 1; continue
    if t['in_game']: excl['placed in-game'] += 1; continue
    if not t['yes_price']: excl['no yes_price'] += 1; continue
    if any(l['ask'] is None or not (0 < l['ask'] < 1) for l in t['legs']): excl['missing ask on >=1 leg'] += 1; continue
    T.append(t)
out['n_candidate_rows'] = len(tix); out['excluded'] = dict(excl); out['n_tickets'] = len(T)
out['ask_sources_in_sample'] = dict(collections.Counter(l['ask_src'] for t in T for l in t['legs']))
rows = []
for t in T:
    L = t['legs']; P_long = t['yes_price']; long_net = net_mult_exact(P_long)
    W = exact_windows(L); S, slacks = feasible_stages(L)
    # exact-window infeasibility: window i settles after window i+1's first start
    infeas = 0
    for a, b in zip(W, W[1:]):
        if max(settle_of(l)[0] for l in a) + dt.timedelta(minutes=ACT_BUFFER_MIN) > f(b[0]['game_start']): infeas += 1
    r = dict(id=t['id'], date=(t['placed_at'] or '')[:10], n_legs=len(L), n_games=len({l['game_id'] for l in L}),
             yes_price=P_long, long_gross=round(1 / P_long, 2), long_net=round(long_net, 2), row_multiplier=t['multiplier'], quoted_mult=t['quoted_mult'],
             prod_ask=math.prod(l['ask'] for l in L), n_windows_exact=len(W), max_window_legs=max(len(w) for w in W),
             window_sizes=[len(w) for w in W], n_stages_feasible=len(S), stage_sizes_feasible=[len(s) for s in S],
             boundaries_infeasible_exact=infeas, feasible_slack_min=[round(x) for x in slacks],
             any_est_settle=any(settle_of(l)[1] != 'actual' for l in L))
    r['implied_long_markup'] = round(P_long / r['prod_ask'], 3)  # accepted price / product of asks = markup
    for m in (1.000, 1.011, 1.044):
        r[f'exact_m{m}'] = chain(W, m) / long_net
        r[f'feasible_m{m}'] = chain(S, m) / long_net
        r[f'exact_m{m}_cent'] = chain(W, m, 'cent', stake=1.0) / long_net
        r[f'feasible_m{m}_cent'] = chain(S, m, 'cent', stake=1.0) / long_net
    r['singles_ideal'] = chain([[l] for l in sorted(L, key=lambda l: l['game_start'])], 1.0) / long_net
    r['singles_ideal_cent'] = chain([[l] for l in sorted(L, key=lambda l: l['game_start'])], 1.0, 'cent', 1.0) / long_net
    r['singles_feasible_for_ticket'] = all(len(s) == 1 for s in S)
    r['ok_3x4_exact'] = len(W) >= 3 and max(len(w) for w in W) <= 4
    r['ok_3x4_feasible'] = len(S) >= 3 and max(len(s) for s in S) <= 4
    rows.append(r)
out['rows'] = rows
dates = [r['date'] for r in rows]
summ = {}
for k in [k for k in rows[0] if k.startswith(('exact_m', 'feasible_m', 'singles_ideal'))]:
    x = [r[k] for r in rows]
    summ[k] = dict(median_ratio_vs_long_net=round(statistics.median(x), 3), date_cluster_ci95=boot_median(x, dates),
                   frac_ratio_ge_1_5=round(sum(v >= 1.5 for v in x) / len(x), 3), frac_ratio_gt_1=round(sum(v > 1 for v in x) / len(x), 3))
out['summary_ratio_staged_over_long'] = summ
def subsumm(pred, label):
    sub = [r for r in rows if pred(r)]
    if not sub: return {label: dict(n=0)}
    d = dict(n=len(sub))
    for k in ('exact_m1.0', 'exact_m1.011', 'exact_m1.044', 'feasible_m1.0', 'feasible_m1.011', 'feasible_m1.044', 'feasible_m1.011_cent', 'singles_ideal'):
        x = [r[k] for r in sub]
        d[k] = dict(median=round(statistics.median(x), 3), ci95=boot_median(x, [r['date'] for r in sub]) if len(set(r['date'] for r in sub)) > 1 else None)
    return {label: d}
out['subsets'] = {}
out['subsets'].update(subsumm(lambda r: r['n_stages_feasible'] >= 2, 'feasible_stages_ge2'))
out['subsets'].update(subsumm(lambda r: r['n_stages_feasible'] >= 3, 'feasible_stages_ge3'))
out['subsets'].update(subsumm(lambda r: r['ok_3x4_exact'], 'exact_windows_ge3_all_le4 (idea as written, ignores settle lag)'))
n = len(rows)
out['kill_checks'] = dict(
    n=n,
    ok_3_windows_le4_exact=sum(r['ok_3x4_exact'] for r in rows),
    ok_3_stages_le4_feasible=sum(r['ok_3x4_feasible'] for r in rows),
    tickets_with_a_window_gt4_exact=sum(r['max_window_legs'] > 4 for r in rows),
    median_max_window_legs_exact=statistics.median(r['max_window_legs'] for r in rows),
    median_n_windows_exact=statistics.median(r['n_windows_exact'] for r in rows),
    median_n_stages_feasible=statistics.median(r['n_stages_feasible'] for r in rows),
    dist_n_stages_feasible=dict(sorted(collections.Counter(r['n_stages_feasible'] for r in rows).items())),
    median_max_stage_legs_feasible=statistics.median(max(r['stage_sizes_feasible']) for r in rows),
    dist_max_stage_legs_feasible=dict(sorted(collections.Counter(max(r['stage_sizes_feasible']) for r in rows).items())),
    exact_window_boundaries=sum(r['n_windows_exact'] - 1 for r in rows),
    exact_window_boundaries_unsettled_before_next_start=sum(r['boundaries_infeasible_exact'] for r in rows),
    tickets_where_singles_chain_is_feasible=sum(r['singles_feasible_for_ticket'] for r in rows),
    tickets_using_estimated_settle=sum(r['any_est_settle'] for r in rows),
    implied_long_markup_median=round(statistics.median(r['implied_long_markup'] for r in rows), 3))
out['nov29_T1_T4'] = [{k: r[k] for k in ('id', 'n_legs', 'yes_price', 'quoted_mult', 'long_net', 'implied_long_markup', 'window_sizes', 'stage_sizes_feasible', 'feasible_slack_min', 'exact_m1.011', 'feasible_m1.011', 'feasible_m1.011_cent', 'singles_ideal')} for r in rows if 'NFL1000x' in (r['id'] or '')]
json.dump(out, open(os.path.join(SL, 'exp7_idea26_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: out[k] for k in ('n_tickets', 'excluded', 'ask_sources_in_sample', 'kill_checks', 'summary_ratio_staged_over_long', 'settle_lag_median_h_by_sport')}, indent=1))
print(json.dumps(out['subsets'], indent=1)); print(json.dumps(out['nov29_T1_T4'], indent=0))
