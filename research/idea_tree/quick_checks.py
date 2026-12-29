#!/usr/bin/env python3
"""Quick checks for idea-tree nodes on already-graded Kalshi combo legs.
Reads only data/real_kalshi_combos.jsonl (leg_grades rows). No DBs, no network, no paid API.
Writes checks/quick_checks.json and checks/QUICK_CHECKS.md."""
import json, collections, re, math, os
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
SRC = os.path.join(ROOT, 'data', 'real_kalshi_combos.jsonl')

rows = [json.loads(l) for l in open(SRC) if l.strip()]
lg = [r for r in rows if r.get('row_type') == 'leg_grades' and not r.get('is_correction')]
legs, tick = {}, collections.defaultdict(set)
for r in lg:
    for l in r['legs']:
        k = (l['market_ticker'], l['side']); legs[k] = l; tick[k].add(r.get('tag'))

def thr(t):
    m = re.search(r'-(\d+(?:\.\d+)?)$', t); return float(m.group(1)) if m else None
def game(t):
    p = t.split('-'); return p[1] if len(p) > 1 else None
def num(x):
    try: return float(x)
    except Exception: return None

L = []
for k, l in legs.items():
    if l.get('outcome') not in ('hit', 'miss'): continue
    d = dict(l); d['thr'] = thr(l['market_ticker']); d['game'] = game(l['market_ticker'])
    d['val'] = num(l.get('expiration_value')); d['hit'] = l['outcome'] == 'hit'
    d['tags'] = sorted(t for t in tick[k] if t)
    L.append(d)

def summ(xs):
    n = len(xs); h = sum(x['hit'] for x in xs)
    a = [x['side_ask'] for x in xs if x.get('side_ask') is not None]
    out = {'n': n, 'hits': h, 'hit_rate': round(h / n, 4) if n else None, 'n_with_ask': len(a)}
    if a:
        xa = [x for x in xs if x.get('side_ask') is not None]
        out['hit_rate_with_ask'] = round(sum(x['hit'] for x in xa) / len(xa), 4)
        out['mean_ask'] = round(sum(a) / len(a), 4)
        out['hit_minus_ask'] = round(out['hit_rate_with_ask'] - out['mean_ask'], 4)
    return out

res = {'source': 'data/real_kalshi_combos.jsonl leg_grades rows', 'n_leg_grade_rows': len(lg),
       'n_distinct_graded_legs': len(L), 'checks': {}}

# C1: Blaine-style build: all-NO points legs (NBA points NO, NHL points NO) vs the losing-ticket types
def bucket_thr(s, t):
    if t is None: return None
    if s == 'KXNBAPTS': return 'NBA pts NO 20+' if t >= 20 else ('NBA pts NO 10-19' if t >= 10 else 'NBA pts NO <10')
    if s == 'KXNHLPTS': return 'NHL pts NO 3+' if t >= 3 else ('NHL pts NO 2+' if t == 2 else 'NHL pts NO 1+')
    return None
c1 = collections.defaultdict(list)
for d in L:
    if d['side'] != 'no': continue
    b = bucket_thr(d['series'], d['thr'])
    if b: c1[b].append(d)
    if d['series'] == 'KXNHLAST': c1['NHL assists NO %s+' % (int(d['thr']) if d['thr'] else '?')].append(d)
    if d['series'] == 'KXNHLGOAL': c1['NHL goals NO %s+' % (int(d['thr']) if d['thr'] else '?')].append(d)
    if d['side'] == 'no' and d['series'] in ('KXNBAREB', 'KXNBAAST'): c1['NBA reb/ast NO'].append(d)
res['checks']['C1_blaine_style_points_NO_vs_other_NO'] = {k: summ(v) for k, v in sorted(c1.items())}

# C1b: high-ask subset (>= 0.85), the legs a ticket actually uses
c1b = {}
for k, v in sorted(c1.items()):
    c1b[k] = summ([x for x in v if x.get('side_ask') is not None and x['side_ask'] >= 0.85])
res['checks']['C1b_same_ask_ge_0.85'] = c1b

# C2: YES low lines (the Dec 14 style) by series
c2 = collections.defaultdict(list)
for d in L:
    if d['side'] == 'yes' and d['series'] in ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNHLPTS', 'KXNHLAST'):
        c2[d['series'] + ' YES'].append(d)
res['checks']['C2_yes_legs_by_series'] = {k: summ(v) for k, v in sorted(c2.items())}

# C3: NO misses landing exactly on the line (V-106a): NO on X+ loses if value >= X; "on the line" = value == X
PLAYER = ('KXNBAPTS', 'KXNBAREB', 'KXNBAAST', 'KXNBA3PT', 'KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL')
c3 = {}
for grp, cond in [('all NO player props', lambda d: True),
                  ('NBA assists/rebounds NO', lambda d: d['series'] in ('KXNBAAST', 'KXNBAREB')),
                  ('NBA points NO', lambda d: d['series'] == 'KXNBAPTS'),
                  ('NHL points/assists/goals NO', lambda d: d['series'] in ('KXNHLPTS', 'KXNHLAST', 'KXNHLGOAL'))]:
    xs = [d for d in L if d['side'] == 'no' and d['series'] in PLAYER and cond(d) and d['val'] is not None and d['thr'] is not None]
    miss = [d for d in xs if not d['hit']]
    on = [d for d in miss if d['val'] == d['thr']]
    one_over = [d for d in miss if d['val'] == d['thr'] + 1]
    # how often does the stat land exactly on X among all legs (base rate of the boundary)
    land_on = [d for d in xs if d['val'] == d['thr']]
    c3[grp] = {'n': len(xs), 'misses': len(miss), 'misses_exactly_on_line': len(on),
               'share_of_misses_on_line': round(len(on) / len(miss), 3) if miss else None,
               'misses_one_over': len(one_over),
               'all_legs_landing_exactly_on_line': len(land_on)}
# counterfactual: if each NO leg had been one rung safer (NO on (X+1)+), how many on-line misses become hits
res['checks']['C3_no_misses_on_the_line'] = c3

# C4: same-game clustering of NO player-prop misses (H24 style): dispersion ratio
byg = collections.defaultdict(list)
for d in L:
    if d['side'] == 'no' and d['series'] in PLAYER and d.get('side_ask') is not None:
        byg[(d['series'][:5], d['game'])].append(d)
obs = exp = 0.0; ng = 0; multi = 0
for g, xs in byg.items():
    if len(xs) < 2: continue
    ng += 1
    m = sum(not x['hit'] for x in xs); mu = sum(1 - x['side_ask'] for x in xs)
    var = sum(x['side_ask'] * (1 - x['side_ask']) for x in xs)
    obs += (m - mu) ** 2; exp += var
    multi += m >= 2
res['checks']['C4_same_game_NO_miss_clustering'] = {
    'games_with_2plus_NO_player_legs': ng, 'dispersion_ratio': round(obs / exp, 3) if exp else None,
    'games_with_2plus_misses': multi,
    'note': 'dispersion = sum (misses - ask-expected)^2 / sum ask variance; 1.0 = independent'}
c4s = {}
for sp in ('KXNBA', 'KXNHL'):
    o = e = 0.0; n = 0
    for (s, g), xs in byg.items():
        if s != sp or len(xs) < 2: continue
        n += 1; m = sum(not x['hit'] for x in xs); mu = sum(1 - x['side_ask'] for x in xs)
        o += (m - mu) ** 2; e += sum(x['side_ask'] * (1 - x['side_ask']) for x in xs)
    c4s[sp] = {'games': n, 'dispersion_ratio': round(o / e, 3) if e else None}
res['checks']['C4_same_game_NO_miss_clustering']['by_sport'] = c4s

# C5: games per ticket vs ticket outcome (settled combos)
sett = {}
for r in rows:
    if r.get('row_type') == 'leg_grades' and r.get('ticket_won') is not None and r.get('graded_complete'):
        sett[r.get('settlement_ref_id')] = r
c5 = collections.defaultdict(lambda: [0, 0])
for r in sett.values():
    gs = {game(l['market_ticker']) for l in r['legs']}
    b = '1-3 games' if len(gs) <= 3 else ('4-6 games' if len(gs) <= 6 else ('7-10 games' if len(gs) <= 10 else '11+ games'))
    c5[b][0] += 1; c5[b][1] += bool(r.get('ticket_won'))
res['checks']['C5_tickets_by_games_spanned'] = {k: {'tickets': v[0], 'won': v[1]} for k, v in sorted(c5.items())}
res['checks']['C5_tickets_by_games_spanned']['_settled_tickets'] = len(sett)

# C6: leg reuse across tickets on the same night: reused legs miss more?
c6 = {'reused_3plus_tickets': [0, 0], 'reused_2_tickets': [0, 0], 'single_ticket': [0, 0]}
for d in L:
    k = 'reused_3plus_tickets' if len(d['tags']) >= 3 else ('reused_2_tickets' if len(d['tags']) == 2 else 'single_ticket')
    c6[k][0] += 1; c6[k][1] += d['hit']
res['checks']['C6_leg_reuse'] = {k: {'n': v[0], 'hit_rate': round(v[1] / v[0], 4) if v[0] else None} for k, v in c6.items()}


# C3b: one-rung-safer counterfactual. NO on X+ hits if value < X; NO on (X+1)+ hits if value < X+1.
# Price of the safer rung is unknown for most legs, so this is a hit-rate gain only, not an EV result.
c3b = collections.defaultdict(lambda: [0, 0, 0])
for d in L:
    if d['side'] != 'no' or d['series'] not in PLAYER or d['val'] is None or d['thr'] is None: continue
    for g in ('all', d['series']):
        c = c3b[g]; c[0] += 1; c[1] += d['val'] < d['thr']; c[2] += d['val'] < d['thr'] + 1
res['checks']['C3b_one_rung_safer_NO'] = {g: {'n': c[0], 'hit_rate_NO_X': round(c[1] / c[0], 4),
    'hit_rate_NO_Xplus1': round(c[2] / c[0], 4), 'gain_pp': round(100 * (c[2] - c[1]) / c[0], 2)} for g, c in sorted(c3b.items())}

# C7: settled Kalshi tickets by payout-implied chance (stake / contracts)
S = {}
for r in rows:
    if r.get('event') == 'settlement': S[r['ref_id']] = r
c7 = collections.defaultdict(lambda: [0, 0, 0.0]); wins = []
for r in S.values():
    c, st = r.get('contracts'), r.get('stake')
    combo = str(r.get('ticker', '')).startswith('KXMVE')
    if not c or not st:
        c7['no price'][0] += 1; continue
    imp = st / c
    k = ('single-market ' if not combo else '') + ('<0.5%' if imp < .005 else '0.5-1%' if imp < .01 else '1-2%' if imp < .02 else '2-5%' if imp < .05 else '5-10%' if imp < .10 else '10-25%' if imp < .25 else '25%+')
    c7[k][0] += 1; c7[k][1] += bool(r.get('won')); c7[k][2] += imp
    if r.get('won'): wins.append({'ref': r['ref_id'], 'combo': combo, 'implied': round(imp, 3), 'multiple': round(c / st, 1)})
res['checks']['C7_settled_tickets_by_implied'] = {k: {'n': v[0], 'won': v[1], 'expected_wins_at_price': round(v[2], 2)} for k, v in sorted(c7.items())}
res['checks']['C7_settled_tickets_by_implied']['_wins'] = wins
res['checks']['C7_settled_tickets_by_implied']['_settlements'] = len(S)


# C8: IDEA-356 leg cushion. NO points legs: cushion = line threshold - player's season average points
# before the leg's game date, from the OT736F study's cached ESPN box logs (research/live_tracker/ot736f_study/hist_logs.pkl).
import pickle, unicodedata, datetime
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z]', '', s)
MON = {m: i + 1 for i, m in enumerate(['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'])}
def gdate(g):
    m = re.match(r'(\d\d)([A-Z]{3})(\d\d)', g or '')
    return datetime.date(2000 + int(m.group(1)), MON[m.group(2)], int(m.group(3))) if m else None
names = {}
for r in rows:
    for k in ('legs', 'missed_legs'):
        if isinstance(r.get(k), list):
            for l in r[k]:
                if isinstance(l, dict) and l.get('leg'):
                    names.setdefault(l.get('ticker') or l.get('market_ticker'), str(l['leg']).split(':')[0].strip())
try:
    for line in open(os.path.join(ROOT, 'research', 'loss_autopsy', 'legs_all.jsonl')):
        d = json.loads(line)
        if d.get('player'): names.setdefault(d['ticker'], d['player'])
except FileNotFoundError:
    pass
nba_logs, nhl_logs = pickle.load(open(os.path.join(ROOT, 'research', 'live_tracker', 'ot736f_study', 'hist_logs.pkl'), 'rb'))
nhl_by_name = collections.defaultdict(list)
for (nm, ab), g in nhl_logs.items(): nhl_by_name[nm].append((ab, g))
def pdate(s):
    try: return datetime.datetime.fromisoformat(str(s).replace('Z', '+00:00')).date()
    except Exception: return None
cush = []
cover = collections.Counter()
for d in L:
    if d['side'] != 'no' or d['series'] not in ('KXNBAPTS', 'KXNHLPTS') or d['thr'] is None: continue
    cover['no_pts'] += 1
    nm = names.get(d['market_ticker'])
    if not nm: continue
    cover['named'] += 1
    gd = gdate(d['game'])
    if d['series'] == 'KXNBAPTS':
        g = nba_logs.get(norm(nm))
    else:
        cands = nhl_by_name.get(norm(nm), [])
        team = d['market_ticker'].split('-')[2][:3]
        g = None
        for ab, gg in cands:
            if ab == team: g = gg
        if g is None and len(cands) == 1: g = cands[0][1]
    if not g or not gd: continue
    prior = [v[1] for v in g.values() if pdate(v[0]) and pdate(v[0]) < gd and v[1] is not None]
    if len(prior) < 5: continue
    cover['with_avg'] += 1
    avg = sum(prior) / len(prior)
    cush.append((d, d['thr'] - avg, avg))
c8 = {}
for s in ('KXNBAPTS', 'KXNHLPTS', 'both'):
    xs = [(d, c) for d, c, a in cush if s == 'both' or d['series'] == s]
    if len(xs) < 9: continue
    xs.sort(key=lambda x: x[1])
    k = len(xs) // 3
    parts = {'low_cushion': xs[:k], 'mid_cushion': xs[k:2 * k], 'high_cushion': xs[2 * k:]}
    c8[s] = {}
    for p, ys in parts.items():
        o = summ([d for d, c in ys]); o['cushion_range'] = [round(ys[0][1], 1), round(ys[-1][1], 1)]
        c8[s][p] = o
c8['_coverage'] = dict(cover)
c8['_note'] = 'cushion = X of "X+" minus season-to-date average points before the game (>=5 prior games). Terciles within series.'
res['checks']['C8_leg_cushion_IDEA356'] = c8


# C7b: dedupe settlements by ticker and separate full combo wins from scalar (partial) settles.
Sd = {}
for r in rows:
    if r.get('event') == 'settlement': Sd.setdefault(r.get('ticker'), r)
c7b = collections.defaultdict(lambda: [0, 0, 0, 0.0])
for t, r in Sd.items():
    if not str(t).startswith('KXMVE'): continue
    c, st = r.get('contracts'), r.get('stake')
    full = r.get('result') == 'yes' and bool(r.get('won'))
    scal = r.get('result') == 'scalar'
    if not c or not st: k = 'no price'
    else:
        imp = st / c
        k = '<0.5%' if imp < .005 else '0.5-1%' if imp < .01 else '1-2%' if imp < .02 else '2-5%' if imp < .05 else '5-10%' if imp < .10 else '10-25%' if imp < .25 else '25%+'
    v = c7b[k]; v[0] += 1; v[1] += full; v[2] += scal
    if c and st: v[3] += st / c
tot = [sum(v[i] for v in c7b.values()) for i in range(3)]
under10 = [sum(v[i] for k, v in c7b.items() if k in ('<0.5%', '0.5-1%', '1-2%', '2-5%', '5-10%')) for i in range(3)]
res['checks']['C7b_unique_settled_combos_by_implied'] = {k: {'n': v[0], 'full_wins': v[1], 'scalar': v[2], 'expected_full_wins_at_price': round(v[3], 2)} for k, v in sorted(c7b.items())}
res['checks']['C7b_unique_settled_combos_by_implied']['_total'] = {'combos': tot[0], 'full_wins': tot[1], 'scalar': tot[2]}
res['checks']['C7b_unique_settled_combos_by_implied']['_under_10pct'] = {'combos': under10[0], 'full_wins': under10[1], 'scalar': under10[2]}
res['checks']['C7b_unique_settled_combos_by_implied']['_note'] = 'Win-count discrepancy: 5 full combo wins (result yes) + 1 scalar partial settle (payout $4.41 of $4.91 max) = 6 if scalar counted as a win.'

os.makedirs(os.path.join(HERE, 'checks'), exist_ok=True)
json.dump(res, open(os.path.join(HERE, 'checks', 'quick_checks.json'), 'w'), indent=1)
print(json.dumps(res, indent=1))
