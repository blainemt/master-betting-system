#!/usr/bin/env python3
"""Strategy Lab Exp 19b (IDEA-2026-11-29-42): fill-time ask_joint backfill. PAPER / RESEARCH ONLY.
Read-only on data/real_kalshi_combos.jsonl and data/real_bets/*_legs.json. Public, unauthenticated Kalshi GET /milestones
(game starts) cached in exp19b_cache/ (not committed). No orders.

Rules (frozen before computing ratios):
- Backfill ask_joint ONLY when every leg in the legs_file carries a placement-like ask: entry_ask, live_ask, ask, yes_ask or ask_drafted.
  Field priority when several exist: entry_ask (named as the entry price) > live_ask > ask > yes_ask > ask_drafted (a draft-time price).
  Values > 1 are treated as cents (/100). In these files `yes_ask` is the ask of the leg's chosen side (e.g. C2 NHL no-goal NO legs
  carry yes_ask 0.85-0.86, and the stored prod_ask equals their product); this is an assumption recorded per ticket.
- NOT used: ask_now (not shown to be fill-time), market_ask-only files, stored prod_ask without leg asks. These are counted.
- payout_implied_p (pip) is defined as T1-T4 store it: stake / max_payout, where stake includes fees (checked on rows that store pip).
  yes_price is the pre-fee contract price; if missing it is derived as cost / contracts (checked on rows that store both).
- Ratios: pip / ask_joint (all-in), yes_price / ask_joint (pre-fee; Exp 6's markup definition), and Exp 19's
  (stake/max_payout)/ask_joint, which is pip/ask_joint by construction.
- Game key = ticker segment 2 (event date+teams code). Same-game share = legs in the modal game / legs.
- Time to first kickoff (TTK) = earliest leg start (milestone start_date; fallback start_utc in the legs file) - placed_at.
  In-game if the row flags in-game legs or TTK < 0.
- Exp 6 comparison: yes_price/ask_joint vs Exp 6 median markup for the same leg-count bucket (exp6_results.json)."""
import json, os, math, time, collections, urllib.request, datetime as dt
import numpy as np
SL = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(SL))
CD = os.path.join(SL, 'exp19b_cache'); os.makedirs(CD, exist_ok=True); HC = os.path.join(CD, 'milestones.json')
cache = json.load(open(HC)) if os.path.exists(HC) else {}
API = 'https://api.elections.kalshi.com/trade-api/v2'
PL = ['entry_ask', 'live_ask', 'ask', 'yes_ask', 'ask_drafted']
R = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
E6 = json.load(open(os.path.join(SL, 'exp6_results.json')))['median_markup_by_bucket']
E19 = json.load(open(os.path.join(SL, 'exp19_idea42_results.json')))
E12 = json.load(open(os.path.join(SL, 'exp12_idea33_results.json')))['taker_baseline']
def legs(lf):
    L = json.load(open(os.path.join(ROOT, lf)))
    if isinstance(L, dict): L = L.get('legs') or L.get('selected') or list(L.values())[0]
    return L
def tkr(l): return l.get('ticker') or l.get('kalshi_ticker') or ''
def get(u):
    if u in cache: return cache[u]
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': 'strategy-lab-readonly'}), timeout=30) as r: d = json.load(r)
    except Exception as e: d = {'_err': str(e)}
    cache[u] = d; time.sleep(0.15); return d
def start_of(l):
    t = tkr(l); ev = '-'.join(t.split('-')[:2])
    d = get(f'{API}/milestones?limit=5&related_event_ticker={ev}')
    ms = [m for m in (d.get('milestones') or []) if m.get('start_date')]
    if ms: return dt.datetime.fromisoformat(ms[0]['start_date'].replace('Z', '+00:00')), 'milestone'
    if l.get('start_utc'): return dt.datetime.fromisoformat(str(l['start_utc']).replace('Z', '+00:00')), 'legs_file_start_utc'
    return None, 'none'
def bucket6(n): return '2-4' if n <= 4 else '5-7' if n <= 7 else '8-12' if n <= 12 else '13-20' if n <= 20 else '21-40' if n <= 40 else '41+'
cov = collections.Counter(); rows = []; excluded = collections.Counter()
cov['rows_total'] = len(R); cov['stored_ask_joint'] = sum(1 for r in R if r.get('ask_joint')); cov['stored_prod_ask'] = sum(1 for r in R if r.get('prod_ask'))
cov['stored_both'] = sum(1 for r in R if r.get('ask_joint') and r.get('prod_ask'))
for i, r in enumerate(R):
    lf = r.get('legs_file')
    if not lf: cov['no_legs_file'] += 1; continue
    cov['legs_file'] += 1; L = legs(lf)
    avail = [f for f in PL if all(isinstance(l, dict) and l.get(f) is not None for l in L)]
    if not avail:
        k = 'market_ask_only' if all('market_ask' in l for l in L) else 'ask_now_only' if all('ask_now' in l for l in L) else 'no_ask_field'
        cov[k] += 1; excluded[k] += 1; continue
    cov['placement_like_every_leg'] += 1
    f = avail[0]; nz = lambda x: float(x) / 100 if float(x) > 1 else float(x)
    aj = math.prod(nz(l[f]) for l in L); alt = {g: math.prod(nz(l[g]) for l in L) for g in avail[1:]}
    stored = r.get('ask_joint') or r.get('prod_ask')
    yp = r.get('yes_price'); yp_src = 'stored'
    if yp is None and r.get('cost') and r.get('contracts'): yp = r['cost'] / r['contracts']; yp_src = 'derived cost/contracts'
    pip_calc = r['stake'] / r['max_payout']; pip = r.get('payout_implied_p') or pip_calc
    starts = [start_of(l) for l in L]; st = [s for s, _ in starts if s]
    placed = dt.datetime.fromisoformat(r['placed_at'])
    ttk = (min(st) - placed).total_seconds() / 3600 if st else None
    g = collections.Counter(tkr(l).split('-')[1] if '-' in tkr(l) else str(l.get('game')) for l in L)
    ingame = bool(r.get('in_game') or r.get('in_game_legs')) or (ttk is not None and ttk < 0)
    n = len(L)
    rows.append(dict(i=i, id=r.get('id'), placed_at=r['placed_at'], night=r['placed_at'][:10], n_legs=n, bucket=bucket6(n), field=f, alt_fields=list(alt),
                     sides=sorted({str(l.get('side')) for l in L}), ask_joint_filltime=aj, alt_products=alt, stored_joint=stored,
                     stored_vs_filltime_rel=(stored / aj - 1) if stored else None, yes_price=yp, yes_price_src=yp_src,
                     pip=pip, pip_stored=r.get('payout_implied_p'), pip_calc=pip_calc, r_pip=pip / aj, r_yp=yp / aj if yp else None, r_exp19=pip_calc / aj,
                     exp19_stored_ratio=(pip_calc / stored) if stored else None, ingame=ingame, ttk_h=ttk,
                     n_starts_resolved=len(st), start_sources=dict(collections.Counter(s for _, s in starts)), n_games=len(g), same_game_share=max(g.values()) / n,
                     multiplier_allin=1 / pip, construction=r.get('construction'), exp6_median=E6[bucket6(n)]['median'], exp6_n=E6[bucket6(n)]['n']))
json.dump(cache, open(HC, 'w'))
for t in rows:
    t['r_yp_over_exp6'] = t['r_yp'] / t['exp6_median'] if t['r_yp'] else None
def q(v):
    v = np.array([x for x in v if x is not None], float)
    if not len(v): return dict(n=0)
    return dict(n=int(len(v)), median=round(float(np.median(v)), 4), p25=round(float(np.percentile(v, 25)), 4), p75=round(float(np.percentile(v, 75)), 4), min=round(float(v.min()), 4), max=round(float(v.max()), 4))
def boot_med_night(T, key, B=4000, seed=1910):
    nights = sorted({t['night'] for t in T}); by = {n: [t[key] for t in T if t['night'] == n and t[key] is not None] for n in nights}
    if len(nights) < 3: return None
    rng = np.random.default_rng(seed); m = []
    for _ in range(B):
        s = [x for n in rng.choice(nights, len(nights)) for x in by[n]]
        m.append(np.median(s))
    m = np.sort(m); return [round(float(m[int(.025 * B)]), 4), round(float(m[int(.975 * B)]), 4)]
P = [t for t in rows if not t['ingame']]; G = [t for t in rows if t['ingame']]
res = dict(exp='Exp 19b', idea='IDEA-2026-11-29-42', paper_only=True, rules=__doc__, coverage=dict(cov), excluded_counts=dict(excluded),
           n_backfilled=len(rows), n_pregame=len(P), n_ingame=len(G), n_nights=len({t['night'] for t in rows}),
           pip_definition_check=[dict(id=t['id'], pip_stored=t['pip_stored'], stake_over_max_payout=round(t['pip_calc'], 6)) for t in rows if t['pip_stored']],
           yes_price_derivation_check=[dict(i=t['i'], yes_price=t['yes_price'], src=t['yes_price_src']) for t in rows if t['yes_price_src'] != 'stored'],
           stored_joint_vs_filltime=dict(n_with_stored=sum(1 for t in rows if t['stored_joint']), n_match_1e6=sum(1 for t in rows if t['stored_joint'] and abs(t['stored_vs_filltime_rel']) < 1e-6),
                                         diffs=[dict(id=t['id'], rel=round(t['stored_vs_filltime_rel'], 6)) for t in rows if t['stored_joint'] and abs(t['stored_vs_filltime_rel']) >= 1e-6],
                                         no_stored=[t['id'] for t in rows if not t['stored_joint']]),
           exp12_taker_baseline=dict(pnl_pts=round(100 * E12['pnl_per_contract'], 2), ci_pts=[round(100 * x, 2) for x in E12['ci_game']], n=E12['n']),
           exp19_reference=dict(n_with_ratio=E19['n_with_ratio'], n_pregame=E19['n_pregame'], pregame_median=E19['pregame_all']['median'], ci=E19['pregame_all']['median_ci']))
for lab, T in (('pregame', P), ('ingame', G), ('all', rows)):
    res[f'overall_{lab}'] = dict(r_pip=q([t['r_pip'] for t in T]), r_yp=q([t['r_yp'] for t in T]), r_exp19=q([t['r_exp19'] for t in T]),
                                 r_yp_over_exp6=q([t['r_yp_over_exp6'] for t in T]))
res['overall_pregame']['night_boot_median_ci'] = dict(r_pip=boot_med_night(P, 'r_pip'), r_yp=boot_med_night(P, 'r_yp'), r_yp_over_exp6=boot_med_night(P, 'r_yp_over_exp6'))
res['exp19_63_median_on_filltime_pregame'] = dict(exp19_63row_median=E19['pregame_all']['median'], filltime_pregame_median_r_exp19=res['overall_pregame']['r_exp19'].get('median'),
                                                  filltime_ci=res['overall_pregame']['night_boot_median_ci']['r_pip'], n=len(P))
def brk(T, keyf, order):
    out = {}
    for b in order:
        S = [t for t in T if keyf(t) == b]
        if S: out[b] = dict(r_pip=q([t['r_pip'] for t in S]), r_yp=q([t['r_yp'] for t in S]), r_yp_over_exp6=q([t['r_yp_over_exp6'] for t in S]), nights=len({t['night'] for t in S}))
    return out
ORD6 = ['2-4', '5-7', '8-12', '13-20', '21-40', '41+']
sg = lambda t: '1/game(<=0.2)' if t['same_game_share'] <= 0.2 else '0.2-0.5' if t['same_game_share'] < 0.5 else '>=0.5'
tk = lambda t: 'in-game' if t['ingame'] else ('unknown' if t['ttk_h'] is None else '<2h' if t['ttk_h'] < 2 else '2-6h' if t['ttk_h'] < 6 else '>=6h')
for lab, T in (('pregame', P), ('ingame', G)):
    res[f'by_lag_bucket_{lab}'] = brk(T, lambda t: t['bucket'], ORD6)
    res[f'by_same_game_share_{lab}'] = brk(T, sg, ['1/game(<=0.2)', '0.2-0.5', '>=0.5'])
res['by_ttk'] = brk(rows, tk, ['in-game', '<2h', '2-6h', '>=6h', 'unknown'])
res['T1_T4'] = [dict(id=t['id'], construction=t['construction'], n_legs=t['n_legs'], n_games=t['n_games'], same_game_share=round(t['same_game_share'], 3), ttk_h=round(t['ttk_h'], 2),
                     pip_over_aj=round(t['r_pip'], 4), aj_over_pip=round(1 / t['r_pip'], 3), yp_over_aj=round(t['r_yp'], 4), exp6_21_40_median=t['exp6_median'],
                     yp_over_aj_div_exp6=round(t['r_yp_over_exp6'], 3)) for t in rows if t['construction']]
res['tickets'] = [dict({k: (round(v, 6) if isinstance(v, float) else v) for k, v in t.items() if k not in ('alt_products',)},
                       alt_products={k: round(v, 6) for k, v in t['alt_products'].items()}) for t in sorted(rows, key=lambda t: t['placed_at'])]
# rank correlation lag count vs r_yp, pregame
if len(P) > 5:
    a = np.array([[t['n_legs'], t['r_yp']] for t in P], float); rk = lambda x: np.argsort(np.argsort(x))
    res['spearman_nlegs_vs_r_yp_pregame'] = round(float(np.corrcoef(rk(a[:, 0]), rk(a[:, 1]))[0, 1]), 3)
    b = np.array([[t['same_game_share'], t['r_yp_over_exp6']] for t in P], float)
    res['spearman_sameshare_vs_resid_pregame'] = round(float(np.corrcoef(rk(b[:, 0]), rk(b[:, 1]))[0, 1]), 3)
json.dump(res, open(os.path.join(SL, 'exp19b_idea42_results.json'), 'w'), indent=1, default=str)
for k, v in res.items():
    if k not in ('rules', 'tickets'): print(k, v)
for t in res['tickets']: print(t['i'], t['id'][:38], t['night'], t['n_legs'], t['field'], 'ig' if t['ingame'] else 'pg', 'ttk', t['ttk_h'] and round(t['ttk_h'], 1), 'g', t['n_games'], round(t['same_game_share'], 2), 'mult', round(t['multiplier_allin'], 1), 'r_pip', round(t['r_pip'], 3), 'r_yp', t['r_yp'] and round(t['r_yp'], 3), 'e6', t['exp6_median'], 'res', t['r_yp_over_exp6'] and round(t['r_yp_over_exp6'], 3), t['start_sources'])
