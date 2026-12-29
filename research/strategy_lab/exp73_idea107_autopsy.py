#!/usr/bin/env python3
"""Exp 73 = IDEA-107 5-50x autopsy (DESCRIPTIVE, builds on Exp 67). PAPER / READ-ONLY.
Network: public unauthenticated Kalshi GETs only (/markets/{t} or /historical/markets/{t} for mve_selected_legs + leg results; 1-min candles via
/series/{s}/markets/{t}/candlesticks or /historical/markets/{t}/candlesticks), paced, 429 backoff, finalized objects cached in exp73_cache/.
Declared before computing:
 - Tickets: Exp 67 settled tickets (exp67_idea104_tickets.json) in bands <5x and 5-50x (1/p_fill). Barred nights 2026-11-28/29 shown separately.
 - Legs: combos -> mve_selected_legs; single markets -> the market itself is the one leg. Fill time: window = earliest jsonl order-row placed_at
   for the ticker; historical = earliest buy fill created_time (research/risk/raw_historical/hist_fills.json).
 - Leg ask a = last valid 1-min candle in the 30 min before the fill (YES: yes_ask close; NO: 1 - yes_bid close) = Market Scout / Exp 72 rule.
   Legs without a candle ask or with a non-binary result are counted and left out of r.
 - r = (y - a - 0.07a(1-a))*100 per leg; game-clustered bootstrap B 2000 seed 107, game = sport|ticker segment 2 (non-sports: event ticker).
 - Cuts: ticket band (<5x vs 5-50x); leg ask band (<0.50, 0.50-0.70, 0.70-0.85, 0.85-0.93, >=0.93); type (GAME-LINE if series suffix in Exp 66's set,
   PLAYER-PROP if a sports series otherwise, OTHER for non-sports); n_legs of the ticket (1, 2-3, 4-6, 7+). Signal (hit - ask, pp) separate from r.
 - Ticket level: realized wins vs (i) sum p_fill, (ii) sum prod(leg ask), (iii) sum prod(leg hit rate of its type x ask-band cell, estimated on
   all non-barred legs of both bands), for tickets whose legs are all priced. If (iii) ~ wins, the legs explain it; if (iii) >> wins, the
   combination (correlation / luck) does.
 - Multiplicity (the band was flagged after looking at 4 payout bands in Exp 67; Ideas says 5): P0 = P(0 wins in 5-50x) under p_fill;
   simulate all 703 non-barred Exp 67 tickets under (a) fair p_fill and (b) book-wide scaled p_fill x 0.532 (Exp 67 overall A/E), 20000 sims,
   seed 1070: probability that the smallest per-band Poisson-binomial lower-tail p-value is <= the observed 5-50x one (both under the same null;
   fixed 07:00 PT before reading: first run compared the scaled-null sims to the fair-null observed p).
"""
import os, json, time, ast, math, urllib.request, urllib.error, collections, datetime as dt
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..')); C = os.path.join(H, 'exp73_cache'); os.makedirs(C, exist_ok=True)
BASE = 'https://api.elections.kalshi.com/trade-api/v2'; PT = dt.timezone(dt.timedelta(hours=-8)); BAR = ('2026-11-28', '2026-11-29')
def get(path, final=lambda d: True):
    fp = os.path.join(C, path.strip('/').replace('/', '_').replace('?', '_').replace('&', '_').replace('=', '')[:200] + '.json')
    if os.path.exists(fp): return json.load(open(fp))
    for a in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(BASE + path, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=20) as r:
                d = json.load(r); time.sleep(0.2)
                if final(d): json.dump(d, open(fp, 'w'))
                return d
        except urllib.error.HTTPError as e:
            if e.code == 404: return {}
            time.sleep(2 * (a + 1))
        except Exception: time.sleep(1 + a)
    return {}
fin = lambda d: (d.get('market') or {}).get('status') in ('finalized', 'settled')
def market(t): return get('/markets/' + t, fin).get('market') or get('/historical/markets/' + t, fin).get('market') or {}
def ask(t, side, ts):
    q = f'?start_ts={ts - 1800}&end_ts={ts}&period_interval=1'
    c = get(f"/series/{t.split('-')[0]}/markets/{t}/candlesticks" + q).get('candlesticks') or get(f'/historical/markets/{t}/candlesticks' + q).get('candlesticks') or []
    for cd in reversed(c):
        ya, yb = cd.get('yes_ask') or {}, cd.get('yes_bid') or {}; v = (ya if side == 'yes' else yb); v = v.get('close_dollars', v.get('close'))
        if v is None: continue
        v = float(v); v = v / 100 if v > 1 else v
        if 0 < v < 1: return v if side == 'yes' else 1 - v
    return None
def parse(v):
    if isinstance(v, (list, dict)): return v
    try: return json.loads(v)
    except Exception: return ast.literal_eval(v or '[]')
GL = {'GAME', 'SPREAD', 'TOTAL', 'TEAMTOTAL', '1H', '1HSPREAD', '1HTOTAL', '2H', '2HSPREAD', '2HTOTAL', 'ML'}
LG = ('KXNCAAMB', 'KXNCAAWB', 'KXNCAAF', 'KXNBA', 'KXWNBA', 'KXNHL', 'KXNFL', 'KXMLB', 'KXWC', 'KXEPL', 'KXUCL', 'KXMLS', 'KXUFC', 'KXATP', 'KXWTA', 'KXPGA', 'KXLALIGA', 'KXSERIEA', 'KXBUNDESLIGA', 'KXLIGUE1')
def ltype(t):
    s = t.split('-')[0]
    for lg in LG:
        if s.startswith(lg): return 'GAME-LINE' if s[len(lg):] in GL else 'PLAYER-PROP'
    return 'OTHER'
def game(t):
    s = t.split('-')[0]
    return f"{s}|{t.split('-')[1]}" if ltype(t) != 'OTHER' and t.count('-') else '-'.join(t.split('-')[:2])
def gkey(t):
    lg = next((l for l in LG if t.startswith(l)), None); return f"{lg}|{t.split('-')[1]}" if lg and t.count('-') else '-'.join(t.split('-')[:2])
abandk = lambda a: '<0.50' if a < .5 else ('0.50-0.70' if a < .7 else ('0.70-0.85' if a < .85 else ('0.85-0.93' if a < .93 else '>=0.93')))
nlk = lambda n: '1' if n == 1 else ('2-3' if n <= 3 else ('4-6' if n <= 6 else '7+'))
T = json.load(open(os.path.join(H, 'exp67_idea104_tickets.json')))
rows = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
first = {}
for c in rows:
    if 'event' in c: continue
    t = c.get('market_ticker') or c.get('ticker') or c.get('market'); pa = c.get('placed_at') or c.get('placed_pt')
    if t and pa:
        p = dt.datetime.fromisoformat(str(pa).replace('Z', '+00:00'))
        if t not in first or p < first[t]: first[t] = p
for f in json.load(open(os.path.join(R, 'research/risk/raw_historical/hist_fills.json'))):
    if f['action'] != 'buy': continue
    p = dt.datetime.fromisoformat(f['created_time'].replace('Z', '+00:00')); t = f['market_ticker']
    if t not in first or p < first[t]: first[t] = p
TK = [t for t in T if t['status'] == 'settled' and t.get('band') in ('<5x', '5-50x')]
legs, tick = [], []
for x in TK:
    t = x['ticker']; m = market(t); ts = int(first[t].timestamp()) if t in first else None
    L = [(l['market_ticker'], l.get('side', 'yes')) for l in parse(m.get('mve_selected_legs'))] if t.startswith('KXMVE') else [(t, x.get('side', 'yes'))]
    rec = []
    for lt, s in L:
        lm = market(lt) if lt != t else m; a = ask(lt, s, ts) if ts else None; res = lm.get('result')
        rec.append(dict(ticket=t, band=x['band'], barred=x['night'] in BAR, night=x['night'], tier=x['tier'], n_legs=len(L), leg=lt, side=s, result=res,
                        y=None if res not in ('yes', 'no') else float(res == s), a=a, type=ltype(lt), game=gkey(lt)))
    legs += rec
    tick.append(dict(ticker=t, band=x['band'], barred=x['night'] in BAR, night=x['night'], tier=x['tier'], won=bool(x['won']), p_fill=x['p_fill'], n_legs=len(L),
                     legs_found=bool(L), all_priced=bool(L) and all(r['a'] is not None and r['y'] is not None for r in rec),
                     legs_all_hit=bool(L) and all(r['y'] == 1 for r in rec), prod_ask=float(np.prod([r['a'] for r in rec])) if L and all(r['a'] for r in rec) else None))
for r in legs:
    if r['a'] is not None and r['y'] is not None: r['r'] = (r['y'] - r['a'] - 0.07 * r['a'] * (1 - r['a'])) * 100; r['aband'] = abandk(r['a'])
P = [r for r in legs if 'r' in r]
def cell(x, seed=107):
    if not x: return dict(n=0)
    g = collections.defaultdict(list)
    for r in x: g[r['game']].append(r['r'])
    G = list(g.values()); rng = np.random.default_rng(seed); s = np.array([sum(v) for v in G]); n = np.array([len(v) for v in G]); k = rng.integers(0, len(G), (2000, len(G)))
    v = s[k].sum(1) / n[k].sum(1); days = sorted({r['night'] for r in x})
    return dict(n=len(x), n_games=len(G), n_tickets=len({r['ticket'] for r in x}), date_min=days[0], date_max=days[-1], n_days=len(days), TOO_SHORT_IDEA56=len(days) < 14,
                hit=round(float(np.mean([r['y'] for r in x])), 4), mean_ask=round(float(np.mean([r['a'] for r in x])), 4),
                signal_hit_minus_ask_pp=round(float(np.mean([r['y'] - r['a'] for r in x]) * 100), 2), r_after_fee=round(float(np.mean([r['r'] for r in x])), 2),
                ci95=[round(float(q), 2) for q in np.percentile(v, [2.5, 97.5])])
NB = [r for r in P if not r['barred']]
def cuts(x):
    return dict(all=cell(x), by_ask_band={b: cell([r for r in x if r['aband'] == b]) for b in ('<0.50', '0.50-0.70', '0.70-0.85', '0.85-0.93', '>=0.93')},
                by_type={k: cell([r for r in x if r['type'] == k]) for k in ('PLAYER-PROP', 'GAME-LINE', 'OTHER')},
                by_n_legs={k: cell([r for r in x if nlk(r['n_legs']) == k]) for k in ('1', '2-3', '4-6', '7+')})
OUT = dict(coverage=dict(tickets=len(tick), by_band=dict(collections.Counter(t['band'] for t in tick)), legs_found_tickets=sum(t['legs_found'] for t in tick),
                         legs=len(legs), legs_priced_binary=len(P), legs_no_ask=sum(r['a'] is None for r in legs), legs_nonbinary=sum(r['y'] is None for r in legs)),
           legs_5_50x=cuts([r for r in NB if r['band'] == '5-50x']), legs_under5x=cuts([r for r in NB if r['band'] == '<5x']),
           legs_barred_shown_only={b: cell([r for r in P if r['barred'] and r['band'] == b]) for b in ('<5x', '5-50x')})
hr = collections.defaultdict(list)
for r in NB: hr[(r['type'], r['aband'])].append(r['y'])
hr = {k: float(np.mean(v)) for k, v in hr.items()}
def tlevel(x):
    q = [t for t in x if t['all_priced']]; ph = []
    for t in q:
        rr = [r for r in legs if r['ticket'] == t['ticker']]; ph.append(float(np.prod([hr[(r['type'], r['aband'])] for r in rr])))
    nts = sorted({t['night'] for t in x})
    return dict(n=len(x), nights=len(nts), date_min=nts[0] if nts else None, date_max=nts[-1] if nts else None, wins=sum(t['won'] for t in x),
                sum_p_fill=round(sum(t['p_fill'] for t in x), 2), n_all_priced=len(q), wins_all_priced=sum(t['won'] for t in q),
                sum_p_fill_all_priced=round(sum(t['p_fill'] for t in q), 2), sum_prod_ask=round(sum(t['prod_ask'] for t in q), 2),
                sum_prod_cell_hit_rate=round(sum(ph), 2), legs_all_hit_check=sum(t['legs_all_hit'] for t in q),
                mean_n_legs=round(float(np.mean([t['n_legs'] for t in x])), 2) if x else None, n_legs_dist=dict(collections.Counter(nlk(t['n_legs']) for t in x)))
OUT['ticket_level'] = {b: tlevel([t for t in tick if t['band'] == b and not t['barred']]) for b in ('<5x', '5-50x')}
OUT['cell_hit_rates_used'] = {f'{k[0]}|{k[1]}': round(v, 4) for k, v in sorted(hr.items())}
# multiplicity
base = [t for t in T if t['status'] == 'settled' and t.get('p_fill') and t.get('won') is not None and t.get('band') and t['night'] not in BAR]
B4 = ('<5x', '5-50x', '50-300x', '300x+'); idx = {b: np.array([i for i, t in enumerate(base) if t['band'] == b]) for b in B4}; p = np.array([t['p_fill'] for t in base])
def lowtail(p_b, k, rng, n=4000):  # P(wins <= k) under Poisson-binomial p_b, by simulation (exact when k == 0)
    if k == 0: return float(np.prod(1 - p_b))
    return float(np.mean((rng.random((n, len(p_b))) < p_b).sum(1) <= k))
obs = {b: sum(base[i]['won'] for i in idx[b]) for b in B4}; rng = np.random.default_rng(1070)
pobs = {b: lowtail(p[idx[b]], obs[b], rng) for b in B4}
def mult(scale, sims=20000):
    q = p * scale; W = rng.random((sims, len(p))) < q; mins = np.ones(sims)
    for b in B4:
        wb = W[:, idx[b]].sum(1); pb = q[idx[b]]
        # lower-tail p for each sim's count; cache by count
        cache = {k: lowtail(pb, k, rng) for k in np.unique(wb)}; mins = np.minimum(mins, np.vectorize(cache.get)(wb))
    ref = lowtail(q[idx['5-50x']], obs['5-50x'], rng)  # observed 5-50x lower-tail p under the SAME null
    return round(float(np.mean(mins <= ref + 1e-12)), 4)
OUT['multiplicity'] = dict(bands=B4, observed_wins=obs, expected={b: round(float(p[idx[b]].sum()), 2) for b in B4}, lower_tail_p_each_band={b: round(v, 4) for b, v in pobs.items()},
                           P0_5_50x_fair=round(float(np.prod(1 - p[idx['5-50x']])), 4), P0_5_50x_scaled_0532=round(float(np.prod(1 - .532 * p[idx['5-50x']])), 4),
                           P_min_of_4_bands_le_observed_fair=mult(1.0), P_min_of_4_bands_le_observed_scaled_0532=mult(.532),
                           note='5-band version: Ideas Bot says 5 bands; Exp 67 had 4. Sidak for 5 bands on the fair-null p: ' + str(round(1 - (1 - pobs['5-50x']) ** 5, 4)))
json.dump(OUT, open(os.path.join(H, 'exp73_idea107_results.json'), 'w'), indent=1, default=str)
json.dump(legs, open(os.path.join(H, 'exp73_idea107_legs.json'), 'w'), indent=0, default=str)
print(json.dumps(OUT, indent=1, default=str))
