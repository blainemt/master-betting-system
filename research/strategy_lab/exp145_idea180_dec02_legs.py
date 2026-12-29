#!/usr/bin/env python3
"""Exp 145 part 3 (IDEA-180 update): Dec 2 forced tickets, observed legs missed vs expected.  PAPER / OFFLINE: reads the placed_*.json receipts, exp143_idea178_results.json (expected misses / win probs) and
exp145_dec02_leg_results_snapshot.json (a copy of exp144_data/dec02_leg_results.json: 371 Dec 2 market results from public GET /trade-api/v2/markets, fetched 2026-12-02 22:08:59 PST by another run; not re-fetched here).
Leg hit = market result == the leg's side.  A 'scalar' result (DNP, Market Scout H14) is neither hit nor miss: listed, counted as miss in a sensitivity row.
Exp 132: marginals are untouched by correlation, so expected misses are identical; correlation changes (i) all-hit probability (ratio c' 1.053/1.092/1.120/1.181 by 15-17/18-24/25-34/35-50 legs) and (ii) variance of misses (D = 1.029 all tickets, 1.469 for >=15 legs)."""
import os, sys, json, math, collections, zlib, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); HP = os.path.join(H, '..', 'live_snipe', 'dec02_hp')
D = json.load(open(os.path.join(H, 'exp145_dec02_leg_results_snapshot.json')))['markets']
R3 = json.load(open(os.path.join(H, 'exp143_idea178_results.json')))['tickets']; TAGS = {t['label']: t for t in R3}
def lift(n): return 1.053 if n <= 17 else 1.092 if n <= 24 else 1.120 if n <= 34 else 1.181
def ask_of(l):
    for k in ('ask', 'ask_at_place', 'live_ask'):
        if l.get(k) not in (None, ''): return float(l[k])
def sport_of(l):
    s = (l.get('sport') or '').lower()
    if s: return s
    t = l.get('ticker') or ''; return 'nba' if t.startswith('KXNBA') else 'nhl' if t.startswith('KXNHL') else 'nfl' if t.startswith('KXNFL') else 'cbb' if 'CBB' in t or 'NCAA' in t else 'other'
rows = []; uniq = {}
for lab, t in TAGS.items():
    d = json.load(open(os.path.join(HP, f"placed_{t['tag']}.json"))); legs = d['legs']; hit = miss = scal = 0; hn = mn = 0; em_all = 0.0; mlist = []; sc_list = []
    for l in legs:
        tk = l.get('ticker') or l.get('t'); a = ask_of(l); side = l.get('side', 'yes'); res = D[tk]['result']; sp = sport_of(l)
        h = None if res == 'scalar' else (res == side)
        em_all += 1 - a
        if h is None: scal += 1; sc_list.append(tk)
        elif h: hit += 1
        else: miss += 1; mlist.append(f"{l.get('leg') or tk} {side} {l.get('line') or ''} @{a:.2f} ({sp})")
        if sp in ('nba', 'nhl') and h is not None:
            if h: hn += 1
            else: mn += 1
        uniq.setdefault(tk, dict(ticker=tk, ask=a, side=side, h=h, sport=sp, game=l.get('game') or tk.rsplit('-', 2)[0], cal_use=l.get('cal_use'), model_p=l.get('model_p'), tickets=0))['tickets'] += 1
    n = len(legs); rec = dict(label=lab, n_legs=n, hit=hit, miss=miss, scalar=scal, scalar_tickers=sc_list, nba_nhl_miss=mn, nba_nhl_hit=hn, exp_miss_all_ask=em_all, missed=mlist, p_all_hit_ask=1.0, lift=lift(n))
    e = t['placed']  # Exp 143 placed-leg EV block: joint = all-hit prob (NBA/NHL props mapped; CBB legs at ask), exp_miss over the same legs
    rec['exp_miss_nbanhl'] = e['exp_miss']; rec['p_win'] = e['joint']; rec['p_win_corr_ask'] = e['joint']['ask'] * lift(n); rec['p_win_corr_grid'] = e['joint']['grid'] * lift(n)
    rows.append(rec)
S = dict(tickets=rows, n_tickets=len(rows), stake_note='batch stake $18.95 per parent; all 18 settled NO (CCa C3NKZCER7 and LLa MXN4FWPPZ settled at 8:32 / 8:38 PM PT per LEDGER)')
tot = lambda k: sum(r[k] for r in rows)
S['totals'] = dict(legs=tot('n_legs'), observed_misses_all=tot('miss'), observed_hits=tot('hit'), scalar=tot('scalar'), observed_misses_nbanhl=tot('nba_nhl_miss'), expected_misses_all_ask=tot('exp_miss_all_ask'),
                   expected_misses_nbanhl={k: sum(r['exp_miss_nbanhl'][k] for r in rows) for k in ('ask', 'exp43', 'grid', 'gridfee')},
                   mean_observed_misses_per_ticket=tot('miss') / len(rows), mean_expected_misses_per_ticket_ask=tot('exp_miss_all_ask') / len(rows))
# p all 18 lose
S['p_all_lose'] = {k: float(np.prod([1 - r['p_win'][k] for r in rows])) for k in ('ask', 'exp43', 'grid', 'gridfee')}; S['p_all_lose']['ask_with_exp132_lift'] = float(np.prod([1 - r['p_win_corr_ask'] for r in rows])); S['p_all_lose']['grid_with_exp132_lift'] = float(np.prod([1 - r['p_win_corr_grid'] for r in rows]))
S['expected_wins'] = {k: float(sum(r['p_win'][k] for r in rows)) for k in ('ask', 'exp43', 'grid', 'gridfee')}; S['expected_wins']['ask_with_exp132_lift'] = float(sum(r['p_win_corr_ask'] for r in rows))
# per-ticket variance and z (ticket-level, shared legs double-counted: shown, not relied on)
# unique legs (a leg on 5 tickets counted once)
U = list(uniq.values()); res = [u for u in U if u['h'] is not None]; a = np.array([u['ask'] for u in res]); h = np.array([float(u['h']) for u in res]); e_m = float((1 - a).sum()); o_m = float((1 - h).sum()); v = float((a * (1 - a)).sum())
fee = 0.07 * a * (1 - a); r_leg = (h - a - fee) * 100
games = collections.defaultdict(list)
for u in res: games[u['game']].append(u)
S['unique_legs'] = dict(n=len(res), scalar=len(U) - len(res), observed_misses=o_m, expected_misses_at_ask=e_m, variance_indep=v, z_indep=(o_m - e_m) / math.sqrt(v), hit_rate=float(h.mean()), mean_ask=float(a.mean()), r_per_1=float(r_leg.mean()),
                        n_games=len(games), observed_minus_expected=o_m - e_m, per_leg_miss_excess_pts=float(100 * (o_m - e_m) / len(res)))
for Dname, Dv in (('D_all51', 1.029), ('D_ge15', 1.469)): S['unique_legs']['z_' + Dname] = (o_m - e_m) / math.sqrt(v * Dv)
# game-clustered CI of hit - ask (cents/leg) on unique legs, Dec 2 only
gs = np.array([sum((float(u['h']) - u['ask'] - 0.07 * u['ask'] * (1 - u['ask'])) * 100 for u in g) for g in games.values()]); gn = np.array([len(g) for g in games.values()], float)
k = np.random.default_rng(zlib.crc32(b'E145|dec02')).integers(0, len(gs), (2000, len(gs))); b = gs[k].sum(1) / gn[k].sum(1)
S['unique_legs']['r_ci'] = [float(np.percentile(b, 2.5)), float(np.percentile(b, 97.5))]; S['unique_legs']['TOO_SHORT_days'] = 1
def sub(name, f):
    x = [u for u in res if f(u)]
    if len(x) < 10: return dict(n=len(x))
    aa = np.array([u['ask'] for u in x]); hh = np.array([float(u['h']) for u in x]); gg = collections.defaultdict(list)
    for u in x: gg[u['game']].append((hh[x.index(u)] - aa[x.index(u)] - 0.07 * aa[x.index(u)] * (1 - aa[x.index(u)])) * 100)
    s = np.array([sum(v) for v in gg.values()]); n = np.array([len(v) for v in gg.values()], float); kk = np.random.default_rng(zlib.crc32(name.encode())).integers(0, len(s), (2000, len(s))); bb = s[kk].sum(1) / n[kk].sum(1)
    return dict(n=len(x), n_games=len(gg), mean_ask=float(aa.mean()), hit=float(hh.mean()), r=float(s.sum() / n.sum()), r_ci=[float(np.percentile(bb, 2.5)), float(np.percentile(bb, 97.5))])
band = lambda u: '0.55-0.70' if .55 <= u['ask'] < .70 else '0.70-0.85' if .70 <= u['ask'] < .85 else '0.85-0.99' if .85 <= u['ask'] < .99 else 'other'
S['unique_by_band'] = {b_: sub('E145|d2|' + b_, lambda u, b_=b_: band(u) == b_) for b_ in ('0.55-0.70', '0.70-0.85', '0.85-0.99', 'other')}
S['unique_by_sport'] = {sp: sub('E145|d2|' + sp, lambda u, sp=sp: u['sport'] == sp) for sp in ('nba', 'nhl', 'cbb')}
S['unique_floor_cal80_band_70_85'] = {nm: sub('E145|d2f|' + nm, lambda u, nm=nm: band(u) == '0.70-0.85' and u['cal_use'] is not None and ((u['cal_use'] >= .8) == (nm == 'pass'))) for nm in ('pass', 'fail')}
json.dump(S, open(os.path.join(H, 'exp145_idea180_results.json'), 'w'), indent=1, default=str); print('done')
