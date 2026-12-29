"""Nov 13 OOS: Kalshi-settled grading of (1) the 5 real tickets' legs and (2) the ticket-rule pool and broader
two-sided universe from the 15:53 PT pregame capture (scored.json + markets_raw.json). No refits.
Game-cluster bootstrap (seed 14, 4000 reps)."""
import json, collections, math, random
SRC = '/workspace/master-betting/research/live_snipe/nov13_oneoff'
S = json.load(open('settlements.json')); RES = S['markets']
placed = json.load(open(f'{SRC}/placed.json'))
scored = json.load(open(f'{SRC}/scored.json'))
MR = {m['ticker']: m for m in json.load(open(f'{SRC}/markets_raw.json'))}
pool = json.load(open(f'{SRC}/pool.json'))
out = {}
def hit(ticker, side):
    r = RES.get(ticker, {}).get('result')
    if r not in ('yes', 'no'): return None
    return int(r == side)
# ---------- 1. real tickets
SC = {r['ticker']: r for r in scored}
tick = {}
for t in ['T50', 'T100', 'T250', 'T500', 'T1000']:
    P = placed[t]; rows = []
    for l in P['legs']:
        h = hit(l['ticker'], l['side']); s = SC.get(l['ticker'], {})
        rows.append(dict(leg=l['leg'], game=l['game'], ticker=l['ticker'], side=l['side'], ask=l['market_ask'], p=l['model_p'],
                         hit=h, market=s.get('market'), kind=s.get('kind'), player=s.get('player'), proj_min=s.get('proj_min')))
    g = [r for r in rows if r['hit'] is not None]
    miss = [r for r in g if r['hit'] == 0]
    tick[t] = dict(n_legs=len(rows), graded=len(g), void=len(rows) - len(g), misses=len(miss), hits=sum(r['hit'] for r in g),
                   exp_misses_ask=round(sum(1 - r['ask'] for r in g), 2), exp_misses_model=round(sum(1 - r['p'] for r in g), 2),
                   combo_result=S['combos'][t]['result'], stake=P['stake'], payout=P['payout_if_win'], mult=P['mult_all_in'],
                   missed=[{k: r[k] for k in ('game', 'leg', 'ask', 'p', 'market', 'proj_min')} for r in miss],
                   per_game_misses=dict(collections.Counter(r['game'] for r in miss)),
                   games=sorted(set(r['game'] for r in rows)))
out['tickets'] = tick
# ---------- 2. universe (two-sided) from scored + markets_raw
U = []
for r in scored:
    if r.get('p') is None or r.get('status') != 'active': continue
    m = MR.get(r['ticker'])
    if not m: continue
    yb = float(m.get('yes_bid_dollars') or 0); ya = float(m.get('yes_ask_dollars') or 0)
    raw = r.get('raw_p', r['p'])
    for side in ('yes', 'no'):
        if side == 'yes': p, ask, bid = r['p'], ya, yb
        else: p = min(1 - raw, 1 - r['p']); ask = 1 - yb if yb > 0 else 0; bid = 1 - ya if ya > 0 else 0
        if not (0.6 <= ask <= 0.97) or p < 0.6 or ask - bid > 0.06: continue
        h = hit(r['ticker'], side)
        if h is None: continue
        U.append(dict(ticker=r['ticker'], game=r['game'], sport=r['sport'], kind=r['kind'], market=r['market'], side=side,
                      p=p, ask=ask, mid=(ask + bid) / 2, gap=p - ask, hit=h, proj_min=r.get('proj_min'),
                      hard=bool(set(r.get('rej', [])) & {'injury', 'minutes', 'push', 'inactive', 'stale_game_line', 'stale_team_total'})))
random.seed(14)
games = sorted(set(u['game'] for u in U))
def boot(rows, f, B=4000):
    byg = collections.defaultdict(list)
    for r in rows: byg[r['game']].append(r)
    G = list(byg); vals = []
    for _ in range(B):
        samp = [x for g in (random.choice(G) for _ in G) for x in byg[g]]
        if samp: vals.append(f(samp))
    vals.sort(); return [round(vals[int(.025 * len(vals))], 4), round(vals[int(.975 * len(vals)) - 1], 4)]
def ll(rows, key):
    e = 1e-6; return -sum(r['hit'] * math.log(max(e, min(1 - e, r[key]))) + (1 - r['hit']) * math.log(max(e, 1 - min(1 - e, r[key]))) for r in rows) / len(rows)
def summ(rows):
    if not rows: return {'n': 0}
    n = len(rows); hr = sum(r['hit'] for r in rows) / n
    return dict(n=n, games=len(set(r['game'] for r in rows)), hit=round(hr, 4), mean_ask=round(sum(r['ask'] for r in rows) / n, 4),
                mean_p=round(sum(r['p'] for r in rows) / n, 4),
                hit_minus_ask=round(hr - sum(r['ask'] for r in rows) / n, 4),
                hit_minus_ask_ci=boot(rows, lambda s: sum(r['hit'] - r['ask'] for r in s) / len(s)),
                hit_minus_p=round(hr - sum(r['p'] for r in rows) / n, 4),
                hit_minus_p_ci=boot(rows, lambda s: sum(r['hit'] - r['p'] for r in s) / len(s)),
                ll_model=round(ll(rows, 'p'), 4), ll_mid=round(ll(rows, 'mid'), 4),
                ll_model_minus_mid_ci=boot(rows, lambda s: ll(s, 'p') - ll(s, 'mid')))
# rule-eligible (mirror pool13: both >=.75, gap<.08, game gap<=.05, no PRA/ML, no hard rej)
rule = [u for u in U if u['p'] >= .75 and u['ask'] >= .75 and u['gap'] < .08 and not (u['kind'] == 'GAME' and u['gap'] > .05)
        and u['market'] not in ('ML', 'player_points_rebounds_assists') and not u['hard']]
out['universe_n'] = len(U)
out['rule_eligible'] = summ(rule)
out['rule_by_kind'] = {k: summ([u for u in rule if u['kind'] == k]) for k in ('GAME', 'PROP')}
out['rule_by_market'] = {k: summ([u for u in rule if u['market'] == k]) for k in sorted(set(u['market'] for u in rule))}
out['rule_by_side'] = {k: summ([u for u in rule if u['side'] == k]) for k in ('yes', 'no')}
out['rule_by_sport'] = {k: summ([u for u in rule if u['sport'] == k]) for k in ('nba', 'nhl')}
out['rule_ask_ge85'] = summ([u for u in rule if u['ask'] >= .85]); out['rule_ask_lt85'] = summ([u for u in rule if u['ask'] < .85])
# gap-8 rule test: legs both >=.75 with model-ask>=.08 (the dropped set), props and game lines
dropped = [u for u in U if u['p'] >= .75 and u['ask'] >= .75 and u['gap'] >= .08 and not u['hard']]
out['gap8_dropped'] = summ(dropped)
out['gap8_dropped_by_kind'] = {k: summ([u for u in dropped if u['kind'] == k]) for k in ('GAME', 'PROP')}
bigpos = [u for u in U if u['p'] >= .70 and u['gap'] >= .10 and not u['hard']]
out['bigpos_gap10_p70'] = summ(bigpos)
# H_role on Kalshi-settled NBA props in rule set
nbaprop = [u for u in rule if u['sport'] == 'nba' and u['kind'] == 'PROP' and u['proj_min'] is not None]
out['role_lt24'] = summ([u for u in nbaprop if u['proj_min'] < 24]); out['starter_ge24'] = summ([u for u in nbaprop if u['proj_min'] >= 24])
# pool.json actually used by builders
PU = []
for c in pool:
    h = hit(c['ticker'], c['side'])
    if h is None: continue
    PU.append(dict(game=c['game'], p=c['p'], ask=c['ask_now'], mid=c['ask_now'] - c.get('spread', 0) / 2, hit=h, kind=c['kind'], market=c['market'], side=c['side']))
out['builder_pool'] = summ(PU)
out['builder_pool_by_kind'] = {k: summ([u for u in PU if u['kind'] == k]) for k in ('GAME', 'PROP')}
json.dump(out, open('analysis.json', 'w'), indent=1)
for t, v in tick.items(): print(t, {k: v[k] for k in ('n_legs', 'graded', 'misses', 'exp_misses_ask', 'exp_misses_model', 'combo_result', 'per_game_misses')})
for k in ('rule_eligible', 'rule_by_kind', 'rule_by_side', 'rule_by_sport', 'rule_ask_ge85', 'rule_ask_lt85', 'gap8_dropped', 'gap8_dropped_by_kind', 'bigpos_gap10_p70', 'role_lt24', 'starter_ge24', 'builder_pool', 'builder_pool_by_kind', 'rule_by_market'):
    print(k, json.dumps(out[k]))
