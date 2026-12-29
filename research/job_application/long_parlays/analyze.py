"""Long-parlay (30+ leg) statistics from real placed Kalshi combo tickets.

Inputs (read-only):
  raw/portfolio_pull.json, raw/portfolio_hist_pull.json  -- GET /portfolio/fills, /portfolio/settlements, /historical/fills
  raw/combo_markets.json                                 -- GET /markets/{combo}  (mve_selected_legs, result)
  raw/leg_markets.json                                   -- GET /markets/{leg}    (leg result)
  /workspace/master-betting/data/real_kalshi_combos.jsonl (ledger; leg_grades rows give side_ask + model_p at placement)
  /workspace/master-betting/data/real_bets/*              (ledger receipts; used for ledger membership)
Output: results.json, tickets.csv, legs.csv
"""
import json, re, os, glob, collections, math, random, csv
from datetime import datetime, timezone, timedelta
HERE = os.path.dirname(os.path.abspath(__file__)); MB = '/workspace/master-betting'
J = lambda p: json.load(open(os.path.join(HERE, p)))
PT = timezone(timedelta(hours=-8))  # all dates Oct 21-Dec 10; PDT ended Nov 1 -> handle below
def to_pt(iso):
    dt = datetime.fromisoformat(iso.replace('Z', '+00:00'))
    off = -7 if dt < datetime(2026, 11, 1, 9, tzinfo=timezone.utc) and dt > datetime(2026, 3, 8, 10, tzinfo=timezone.utc) else -8
    return dt.astimezone(timezone(timedelta(hours=off)))

port, hist = J('raw/portfolio_pull.json'), J('raw/portfolio_hist_pull.json')
cm, lm = J('raw/combo_markets.json'), J('raw/leg_markets.json')
ledger_txt = open(f'{MB}/data/real_kalshi_combos.jsonl').read()
rb_txt = ''.join(open(f, errors='ignore').read() for f in glob.glob(f'{MB}/data/real_bets/*'))
rb_names = ' '.join(os.listdir(f'{MB}/data/real_bets'))
ledger_rows = [json.loads(l) for l in ledger_txt.splitlines() if l.strip()]
grades = {r['ticker']: r for r in ledger_rows if r.get('row_type') == 'leg_grades'}

# ---- tickets = distinct YES-buy orders on combo markets with >=30 legs
seen, orders = set(), collections.defaultdict(list)
for f in port['fills'] + hist['hist_fills']:
    if f['fill_id'] in seen or f['action'] != 'buy' or f['side'] != 'yes' or not f['ticker'].startswith('KXMVE'): continue
    seen.add(f['fill_id']); orders[f['order_id']].append(f)
sells = collections.defaultdict(float)
for f in {x['fill_id']: x for x in port['fills'] + hist['hist_fills']}.values():
    if f['action'] == 'sell' and f['ticker'].startswith('KXMVE'): sells[f['ticker']] += float(f['count_fp'])
settle = {s['ticker']: s for s in port['settlements']}

def in_ledger(t):
    suf = t.split('-')[-1]
    return t in ledger_txt or t in rb_txt or suf in rb_names or suf in ledger_txt

def sport_of(series):
    for p, s in [('KXNCAAMB', 'NCAAM basketball'), ('KXNCAAWB', 'NCAAW basketball'), ('KXNCAAF', 'NCAA football'),
                 ('KXNBA', 'NBA'), ('KXNHL', 'NHL'), ('KXNFL', 'NFL'), ('KXMLB', 'MLB'), ('KXMARMAD', 'NCAAM basketball')]:
        if series.startswith(p): return s
    return 'other'

def game_key(leg_ticker, ev):
    parts = (ev or leg_ticker).split('-')
    series = parts[0]; g = parts[1] if len(parts) > 1 else leg_ticker
    return sport_of(series) + ':' + g

tickets, excluded_nonledger = [], []
for oid, fs in orders.items():
    t = fs[0]['ticker']; m = cm[t]['market']; legs = m.get('mve_selected_legs') or []
    if len(legs) < 30: continue
    placed = to_pt(min(f['created_time'] for f in fs))
    contracts = sum(float(f['count_fp']) for f in fs)
    cost = sum(float(f['count_fp']) * float(f['yes_price_dollars']) for f in fs)
    fee = sum(float(f['fee_cost']) for f in fs)
    rec = dict(order_id=oid, combo=t, n_legs=len(legs), placed_pt=placed.isoformat(timespec='seconds'), day=placed.date().isoformat(),
               contracts=round(contracts, 2), cost_ex_fee=round(cost, 4), fees=round(fee, 4), stake_allin=round(cost + fee, 4),
               combo_status=m.get('status'), combo_result=m.get('result') or None, sold_early=sells.get(t, 0) > 0)
    if not in_ledger(t): excluded_nonledger.append(rec); continue
    settled = rec['combo_result'] in ('yes', 'no') and rec['combo_status'] in ('finalized', 'settled', 'determined')
    rec['settled'] = settled
    rec['returned'] = (contracts if rec['combo_result'] == 'yes' else 0.0) if settled else None
    g = grades.get(t); gl = {(l['market_ticker'], l['side']): l for l in (g['legs'] if g else [])}
    L = []
    for l in legs:
        mk = lm.get(l['market_ticker'], {}); res = mk.get('result')
        if mk.get('status') in ('finalized', 'settled') and res in ('yes', 'no'): out = 'hit' if res == l['side'] else 'miss'
        elif mk.get('status') in ('finalized', 'settled'): out = 'void/other:' + str(res)
        else: out = 'unsettled'
        gg = gl.get((l['market_ticker'], l['side']), {})
        alt = (gg.get('placement_p_alt') or {}).get('hit_prob') if isinstance(gg.get('placement_p_alt'), dict) else None
        L.append(dict(leg=l['market_ticker'], side=l['side'], event=l.get('event_ticker'), game=game_key(l['market_ticker'], l.get('event_ticker')),
                      sport=sport_of(l['market_ticker'].split('-')[0]), outcome=out, ledger_outcome=gg.get('outcome'),
                      ask=gg.get('side_ask'), model_p=gg.get('model_p'), p_cal=gg.get('p_cal'), alt_hit_prob=alt,
                      title=mk.get('title'), sub=mk.get('yes_sub_title') if l['side'] == 'yes' else mk.get('no_sub_title')))
    rec['legs'] = L
    rec['n_miss'] = sum(x['outcome'] == 'miss' for x in L); rec['n_hit'] = sum(x['outcome'] == 'hit' for x in L)
    rec['n_unknown'] = len(L) - rec['n_miss'] - rec['n_hit']
    tickets.append(rec)

def bucket(n): return '30-39' if n < 40 else '40-49' if n < 50 else '50-59' if n < 60 else '60+'
R = {'conventions': {}, 'counts': {}}
R['conventions'] = dict(
    ticket='one Kalshi YES buy order (order_id) on a combo (KXMVE*) market whose API mve_selected_legs has >=30 legs, and whose combo ticker is recorded in data/real_kalshi_combos.jsonl or data/real_bets/. Repeat buys of the same combo = separate tickets for money; leg stats are reported both per ticket and per distinct combo.',
    stake='all-in: sum(contracts x fill price) + Kalshi fill fees, from API fills',
    returned='$1 x contracts if combo settled YES; $0 if NO (no 30+ ticket was sold early; checked)',
    leg_result='API leg market result vs leg side; anything not yes/no or not finalized = unknown',
    ask='side_ask recorded at build/placement in leg_grades rows (the ask of the leg side used to build; includes the bid/ask spread i.e. vig; not the RFQ combo fill price)',
    model='model_p recorded at placement in leg_grades rows (coverage reported)')

# ---- Part 1 money by bucket (all tickets incl unsettled for staked; returned/PL on settled)
P1 = {}
for b in ['30-39', '40-49', '50-59', '60+']:
    T = [t for t in tickets if bucket(t['n_legs']) == b]; S = [t for t in T if t['settled']]
    P1[b] = dict(tickets=len(T), distinct_combos=len({t['combo'] for t in T}), first_day=min((t['day'] for t in T), default=None),
                 last_day=max((t['day'] for t in T), default=None), staked_allin_all=round(sum(t['stake_allin'] for t in T), 2),
                 fees_all=round(sum(t['fees'] for t in T), 2), settled=len(S), unsettled=len(T) - len(S),
                 staked_allin_settled=round(sum(t['stake_allin'] for t in S), 2), returned_settled=round(sum(t['returned'] for t in S), 2),
                 net_pl_settled=round(sum(t['returned'] - t['stake_allin'] for t in S), 2), wins=sum(t['combo_result'] == 'yes' for t in S),
                 unsettled_staked=round(sum(t['stake_allin'] for t in T if not t['settled']), 2),
                 unsettled_max_payout=round(sum(t['contracts'] for t in T if not t['settled']), 2))
tot = {k: round(sum(v[k] for v in P1.values()), 2) for k in ['tickets', 'staked_allin_all', 'fees_all', 'settled', 'unsettled', 'staked_allin_settled', 'returned_settled', 'net_pl_settled', 'wins', 'unsettled_staked', 'unsettled_max_payout']}
tot['distinct_combos'] = len({t['combo'] for t in tickets}); tot['first_day'] = min(t['day'] for t in tickets); tot['last_day'] = max(t['day'] for t in tickets)
P1['all_30plus'] = tot; R['part1'] = P1
R['excluded_not_in_ledger'] = [{k: v for k, v in t.items() if k != 'legs'} for t in excluded_nonledger]

# settlement cross-check vs API settlements (per combo)
chk = []
byc = collections.defaultdict(list)
for t in tickets: byc[t['combo']].append(t)
for c, T in byc.items():
    s = settle.get(c)
    if not s or not all(t['settled'] for t in T): continue
    chk.append(dict(combo=c, api_revenue=s['revenue'] / 100, our_returned=sum(t['returned'] for t in T),
                    api_cost=float(s['yes_total_cost_dollars']), our_cost=round(sum(t['cost_ex_fee'] for t in T), 4),
                    api_fee=float(s['fee_cost']), our_fee=round(sum(t['fees'] for t in T), 4)))
R['settlement_crosscheck'] = dict(n_combos_checked=len(chk), revenue_mismatch=[c for c in chk if abs(c['api_revenue'] - c['our_returned']) > 0.01],
                                  cost_mismatch=[c for c in chk if abs(c['api_cost'] - c['our_cost']) > 0.02],
                                  n_combos_no_api_settlement_record=sum(1 for c, T in byc.items() if all(t['settled'] for t in T) and c not in settle))
# ledger outcome agreement
agree = collections.Counter()
for t in tickets:
    for l in t['legs']:
        if l['ledger_outcome'] in ('hit', 'miss') and l['outcome'] in ('hit', 'miss'): agree[l['ledger_outcome'] == l['outcome']] += 1
R['leg_result_crosscheck_vs_ledger_grades'] = {'agree': agree[True], 'disagree': agree[False]}

# ---- Part 2
S = [t for t in tickets if t['settled']]
R['part2'] = {}
per = []
for t in sorted(S, key=lambda x: x['placed_pt']):
    per.append(dict(day=t['day'], placed_pt=t['placed_pt'], combo=t['combo'], order_id=t['order_id'], n_legs=t['n_legs'], n_miss=t['n_miss'],
                    n_unknown=t['n_unknown'], result=t['combo_result'], stake=t['stake_allin'], contracts=t['contracts'],
                    missed_legs=[f"{l['leg']} [{l['side']}] {l['sub'] or ''}".strip() for l in t['legs'] if l['outcome'] == 'miss'],
                    unknown_legs=[f"{l['leg']} [{l['side']}] {l['outcome']}" for l in t['legs'] if l['outcome'] not in ('hit', 'miss')]))
R['part2']['per_ticket'] = per
def dist(T):
    c = collections.Counter(min(t['n_miss'], 5) for t in T)
    return {('5+' if k == 5 else str(k)): c.get(k, 0) for k in range(6)}
R['part2']['miss_distribution_tickets'] = dist(S)
uc = {}
for t in S: uc.setdefault(t['combo'], t)
R['part2']['miss_distribution_distinct_combos'] = dist(uc.values())
R['part2']['avg_miss_per_ticket'] = round(sum(t['n_miss'] for t in S) / len(S), 3)
R['part2']['median_miss_per_ticket'] = sorted(t['n_miss'] for t in S)[len(S) // 2]
R['part2']['avg_miss_per_distinct_combo'] = round(sum(t['n_miss'] for t in uc.values()) / len(uc), 3)
R['part2']['n_settled_tickets'] = len(S); R['part2']['n_distinct_settled_combos'] = len(uc)
R['part2']['n_excluded_unsettled_tickets'] = len(tickets) - len(S)
R['part2']['tickets_with_unknown_legs'] = sum(t['n_unknown'] > 0 for t in S); R['part2']['unknown_leg_instances'] = sum(t['n_unknown'] for t in S)
R['part2']['by_bucket_avg_miss'] = {b: dict(n=len(T), avg_miss=round(sum(t['n_miss'] for t in T) / len(T), 2), avg_legs=round(sum(t['n_legs'] for t in T) / len(T), 1))
                                    for b in ['30-39', '40-49', '50-59', '60+'] for T in [[t for t in S if bucket(t['n_legs']) == b]] if T}

# ---- Part 3 expected vs actual
def exp_block(T, key):
    full = [t for t in T if all(l[key] is not None for l in t['legs'] if l['outcome'] in ('hit', 'miss'))]
    li = [l for t in T for l in t['legs'] if l['outcome'] in ('hit', 'miss')]
    cov = [l for l in li if l[key] is not None]
    out = dict(leg_instances_known=len(li), leg_instances_with_p=len(cov), coverage=round(len(cov) / len(li), 4) if li else None,
               tickets_fully_covered=len(full))
    if cov:
        out['covered_expected_misses'] = round(sum(1 - l[key] for l in cov), 2); out['covered_actual_misses'] = sum(l['outcome'] == 'miss' for l in cov)
        out['covered_mean_p'] = round(sum(l[key] for l in cov) / len(cov), 4); out['covered_hit_rate'] = round(sum(l['outcome'] == 'hit' for l in cov) / len(cov), 4)
    if full:
        out['full_tickets_expected_misses_per_ticket'] = round(sum(1 - l[key] for t in full for l in t['legs'] if l['outcome'] in ('hit', 'miss')) / len(full), 3)
        out['full_tickets_actual_misses_per_ticket'] = round(sum(t['n_miss'] for t in full) / len(full), 3)
    return out, cov
R['part3'] = {}
for key in ['ask', 'model_p', 'p_cal', 'alt_hit_prob']:
    R['part3'][key], _ = exp_block(S, key)

# significance. (a) distinct legs exact Poisson-binomial (b) ticket-instance simulation honoring shared legs (c) game-cluster bootstrap
def distinct(T, key):
    D = {}
    for t in T:
        for l in t['legs']:
            if l['outcome'] in ('hit', 'miss') and l[key] is not None:
                D.setdefault((l['leg'], l['side']), dict(ps=[], out=l['outcome'], game=l['game'], sport=l['sport'], day=t['day']))['ps'].append(l[key])
    for v in D.values(): v['p'] = sum(v['ps']) / len(v['ps'])
    return D
def poibin_pmf(ps):
    pmf = [1.0]
    for p in ps:
        q = 1 - p; new = [0.0] * (len(pmf) + 1)
        for k, a in enumerate(pmf): new[k] += a * p; new[k + 1] += a * q   # k = misses
        pmf = new
    return pmf
def sig(T, key, nsim=20000, seed=7):
    D = distinct(T, key); ps = [v['p'] for v in D.values()]; obs = sum(v['out'] == 'miss' for v in D.values())
    pmf = poibin_pmf(ps); E = sum(1 - p for p in ps); V = sum(p * (1 - p) for p in ps)
    p_low = sum(pmf[:obs + 1]); p_high = sum(pmf[obs:])
    out = dict(distinct_legs=len(D), expected_misses=round(E, 2), actual_misses=obs, sd=round(math.sqrt(V), 2),
               z=round((obs - E) / math.sqrt(V), 2), p_fewer_or_equal=round(p_low, 5), p_more_or_equal=round(p_high, 5),
               p_two_sided=round(min(1, 2 * min(p_low, p_high)), 5),
               hit_rate=round(1 - obs / len(D), 4), mean_p=round(sum(ps) / len(ps), 4))
    # cluster bootstrap by game of (hit_rate - mean_p)
    G = collections.defaultdict(list)
    for v in D.values(): G[v['game']].append(v)
    gk = list(G); rnd = random.Random(seed); diffs = []
    for _ in range(4000):
        h = n = sp = 0
        for g in (rnd.choice(gk) for _ in gk):
            for v in G[g]: n += 1; h += v['out'] == 'hit'; sp += v['p']
        diffs.append((h - sp) / n)
    diffs.sort(); out['games'] = len(gk)
    out['edge_pp'] = round(100 * (out['hit_rate'] - out['mean_p']), 2)
    out['edge_pp_95ci_game_cluster_bootstrap'] = [round(100 * diffs[int(.025 * len(diffs))], 2), round(100 * diffs[int(.975 * len(diffs))], 2)]
    # ticket-instance simulation: each distinct leg drawn once per sim, shared by every ticket containing it
    inst = [(t, [(l['leg'], l['side']) for l in t['legs'] if l['outcome'] in ('hit', 'miss') and l[key] is not None]) for t in T]
    keys = list(D); idx = {k: i for i, k in enumerate(keys)}; pv = [D[k]['p'] for k in keys]
    obs_inst = sum(1 for t, ks in inst for k in ks if D[k]['out'] == 'miss')
    exp_inst = sum(1 - D[k]['p'] for t, ks in inst for k in ks)
    rnd = random.Random(seed + 1); sims = []
    for _ in range(nsim):
        miss = [rnd.random() > p for p in pv]
        sims.append(sum(miss[idx[k]] for t, ks in inst for k in ks))
    sims.sort()
    out['ticket_instance'] = dict(leg_instances=sum(len(ks) for _, ks in inst), expected_misses=round(exp_inst, 2), actual_misses=obs_inst,
                                  sim_95_range=[sims[int(.025 * nsim)], sims[int(.975 * nsim)]],
                                  p_sim_fewer_or_equal=round(sum(s <= obs_inst for s in sims) / nsim, 5),
                                  p_sim_more_or_equal=round(sum(s >= obs_inst for s in sims) / nsim, 5))
    return out
R['part3']['significance_ask'] = sig(S, 'ask')
R['part3']['significance_model_p'] = sig(S, 'model_p')

# ---- Part 4 leg accuracy (instances and distinct) overall / by day / by sport
def acc(T, filt=lambda l: True):
    li = [l for t in T for l in t['legs'] if l['outcome'] in ('hit', 'miss') and filt(l)]
    D = {}
    for t in T:
        for l in t['legs']:
            if l['outcome'] in ('hit', 'miss') and filt(l): D.setdefault((l['leg'], l['side']), []).append(l)
    def s(L):
        if not L: return None
        a = [l['ask'] for l in L if l['ask'] is not None]; m = [l['model_p'] for l in L if l['model_p'] is not None]
        return dict(n=len(L), hits=sum(l['outcome'] == 'hit' for l in L), hit_rate=round(sum(l['outcome'] == 'hit' for l in L) / len(L), 4),
                    n_ask=len(a), avg_ask=round(sum(a) / len(a), 4) if a else 'unknown',
                    hit_rate_on_ask_legs=round(sum(l['outcome'] == 'hit' for l in L if l['ask'] is not None) / len(a), 4) if a else 'unknown',
                    n_model=len(m), avg_model=round(sum(m) / len(m), 4) if m else 'unknown',
                    hit_rate_on_model_legs=round(sum(l['outcome'] == 'hit' for l in L if l['model_p'] is not None) / len(m), 4) if m else 'unknown')
    return dict(instances=s(li), distinct=s([v[0] | {'ask': (sum(x['ask'] for x in v if x['ask'] is not None) / max(1, sum(x['ask'] is not None for x in v))) if any(x['ask'] is not None for x in v) else None,
                                                     'model_p': (sum(x['model_p'] for x in v if x['model_p'] is not None) / max(1, sum(x['model_p'] is not None for x in v))) if any(x['model_p'] is not None for x in v) else None} for v in D.values()]))
R['part4'] = dict(overall=acc(S), by_day={d: acc([t for t in S if t['day'] == d]) for d in sorted({t['day'] for t in S})},
                  by_sport={sp: acc(S, lambda l, sp=sp: l['sport'] == sp) for sp in sorted({l['sport'] for t in S for l in t['legs']})})
R['part4']['by_day_significance_ask'] = {}
for d in sorted({t['day'] for t in S}):
    try: R['part4']['by_day_significance_ask'][d] = {k: v for k, v in sig([t for t in S if t['day'] == d], 'ask', nsim=2000).items() if k != 'ticket_instance'}
    except Exception as e: R['part4']['by_day_significance_ask'][d] = 'unknown (no priced legs)'
R['part4']['by_sport_significance_ask'] = {}
for sp in sorted({l['sport'] for t in S for l in t['legs']}):
    T2 = [dict(t, legs=[l for l in t['legs'] if l['sport'] == sp]) for t in S]
    try: R['part4']['by_sport_significance_ask'][sp] = {k: v for k, v in sig(T2, 'ask', nsim=2000).items() if k != 'ticket_instance'}
    except Exception: R['part4']['by_sport_significance_ask'][sp] = 'unknown (no priced legs)'
# Dec 8 check: no-model legs, distinct, 30+ tickets only
d8 = [t for t in S if t['day'] == '2026-12-08']
R['part4']['dec8_check'] = dict(all_legs=acc(d8), no_model_legs=acc(d8, lambda l: l['model_p'] is None), with_model_legs=acc(d8, lambda l: l['model_p'] is not None),
                                tickets=[(t['order_id'][:8], t['n_legs'], t['n_miss']) for t in d8])

# ---- Part 5 near misses & same-game misses
nm = [t for t in S if t['n_miss'] == 1]
R['part5'] = dict(n_tickets_missed_by_1=len(nm), n_distinct_combos_missed_by_1=len({t['combo'] for t in nm}),
                  would_have_paid_total=round(sum(t['contracts'] for t in nm), 2),
                  detail=[dict(day=t['day'], order_id=t['order_id'], combo=t['combo'], n_legs=t['n_legs'], stake=t['stake_allin'],
                               would_have_paid=t['contracts'], missed=[f"{l['leg']} [{l['side']}] {l['sub'] or ''}" for l in t['legs'] if l['outcome'] == 'miss'])
                          for t in nm],
                  missed_by_2=dict(n=sum(t['n_miss'] == 2 for t in S), would_have_paid_total=round(sum(t['contracts'] for t in S if t['n_miss'] == 2), 2)))
sg = []; tot_miss = tot_multi = 0
for t in S:
    c = collections.Counter(l['game'] for l in t['legs'] if l['outcome'] == 'miss')
    multi = sum(v for v in c.values() if v > 1); tot_miss += sum(c.values()); tot_multi += multi
    sg.append(dict(order_id=t['order_id'][:8], day=t['day'], n_miss=sum(c.values()), games_with_miss=len(c), misses_in_multi_miss_games=multi,
                   multi_miss_games={g: v for g, v in c.items() if v > 1}))
R['part5']['same_game'] = dict(total_missed_leg_instances=tot_miss, missed_instances_in_games_with_2plus_misses_on_same_ticket=tot_multi,
                              share=round(tot_multi / tot_miss, 3) if tot_miss else None,
                              tickets_with_any_multi_miss_game=sum(x['misses_in_multi_miss_games'] > 0 for x in sg), per_ticket=sg)
# distinct-combo version
tm = tmm = 0
for t in uc.values():
    c = collections.Counter(l['game'] for l in t['legs'] if l['outcome'] == 'miss'); tm += sum(c.values()); tmm += sum(v for v in c.values() if v > 1)
R['part5']['same_game_distinct_combos'] = dict(missed=tm, in_multi_miss_games=tmm, share=round(tmm / tm, 3) if tm else None)
R['unsettled_tickets'] = [{k: v for k, v in t.items() if k != 'legs'} for t in tickets if not t['settled']]

both = [l for t in S for l in t['legs'] if l['outcome'] in ('hit', 'miss') and l['ask'] is not None and l['model_p'] is not None]
R['part3']['legs_with_both_ask_and_model'] = dict(n=len(both), hit_rate=round(sum(l['outcome'] == 'hit' for l in both) / len(both), 4),
    avg_ask=round(sum(l['ask'] for l in both) / len(both), 4), avg_model=round(sum(l['model_p'] for l in both) / len(both), 4),
    share_model_above_ask=round(sum(l['model_p'] > l['ask'] for l in both) / len(both), 4))
R['part3']['significance_ask_on_model_covered_legs'] = sig([dict(t, legs=[l if l['model_p'] is not None else dict(l, ask=None) for l in t['legs']]) for t in S], 'ask')
json.dump(R, open(os.path.join(HERE, 'results.json'), 'w'), indent=1, default=str)
with open(os.path.join(HERE, 'tickets.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['day', 'placed_pt', 'order_id', 'combo', 'n_legs', 'bucket', 'settled', 'result', 'n_hit', 'n_miss', 'n_unknown', 'contracts', 'stake_allin', 'fees', 'returned'])
    for t in sorted(tickets, key=lambda x: x['placed_pt']):
        w.writerow([t['day'], t['placed_pt'], t['order_id'], t['combo'], t['n_legs'], bucket(t['n_legs']), t['settled'], t['combo_result'], t['n_hit'], t['n_miss'], t['n_unknown'], t['contracts'], t['stake_allin'], t['fees'], t['returned']])
with open(os.path.join(HERE, 'legs.csv'), 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['day', 'order_id', 'combo', 'leg', 'side', 'sport', 'game', 'outcome', 'ledger_outcome', 'ask', 'model_p', 'p_cal', 'desc'])
    for t in sorted(tickets, key=lambda x: x['placed_pt']):
        for l in t['legs']: w.writerow([t['day'], t['order_id'], t['combo'], l['leg'], l['side'], l['sport'], l['game'], l['outcome'], l['ledger_outcome'], l['ask'], l['model_p'], l['p_cal'], l['sub']])
print(json.dumps({k: R[k] for k in ['part1']}, indent=1))
