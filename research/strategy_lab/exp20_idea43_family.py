#!/usr/bin/env python3
"""Strategy Lab Exp 20 (IDEA-2026-11-29-43): construction-family floor map. PAPER / RESEARCH ONLY.
Read-only: data/real_kalshi_combos.jsonl, data/real_bets/*legs*.json, research/strategy_lab/{rfq_quotes,c1_rfq_quotes}.json,
research/bankroll_scaling/safe_leg_requote_log.jsonl, exp6/exp19b results. NO network calls (no Kalshi GETs). No orders.

FAMILY RULE (frozen in code before any yes_price / floor was looked at; only leg series + side + leg ask are used):
 leg class: series = ticker.split('-')[0] (ticker | kalshi_ticker | market_ticker | 'ticker' item of list-form legs).
   game line  if series ends with GAME, SPREAD, TOTAL (incl TEAMTOTAL), 1H
   player prop if series ends with PTS, REB, AST, 3PT, PRA, 2DPROT, RECYDS, RSHYDS, PASSYDS, REC, TD, GOAL
   else other.
 leg side: side field lower-cased; else 'yes '/'no ' prefix of title; else unknown.
 leg tag-ask (for the mid-ask test only, NOT a fill-time claim): first of entry_ask, live_ask, ask, yes_ask, ask_drafted,
   ask_now, market_ask, yes_ask_cents/100 (values >1 -> /100).
 ticket decision tree (P = prop share, G = game-line share, Y/N = YES/NO share of all legs):
   0. no leg list -> 'unknown_no_legs'
   1. P>=0.8 and Y>=0.8 -> 'YES_midask_props' if median tag-ask in [0.35, 0.90], else 'mixed_other' (reason recorded)
   2. P>=0.8 and N>=0.8 -> 'NO_props_ladders'
   3. G>=0.8            -> 'game_lines'
   4. else              -> 'mixed_other' with the mix (prop-YES/prop-NO/GL-YES/GL-NO/other/unknown counts) recorded.
FILL-TIME RULE: identical to exp19b_idea42_filltime.py (placement-like ask on every leg: entry_ask > live_ask > ask > yes_ask >
 ask_drafted; ask_now / market_ask / stored prod_ask are NOT fill-time). yes_price pre-fee (derived cost/contracts if missing,
 flagged); pip = stake/max_payout (fees incl.); all-in multiple = max_payout/stake.
TICKETS: a combos row is a placed ticket if it has placed_at and is not order_status/status 'resting'. Rows without id/placed_at
 are later grading rows (same stake/max_payout) and are not double counted.
QUOTES are a separate sample, never pooled with fills. RFQ JSON: ratio = quoted mult / posted (posted = 1/prod(asks));
 quote yes_price = 1/(posted*ratio) (pre-fee). Exp 6 filter: date present, 0<ratio<=1.2. Suspected tag-join rows (T400 class):
 |legs.log_posted - ln(posted)| > 0.05, or n_legs_field != legs.n_legs. safe_leg_requote_log: quoted_mult pre-fee is a QUOTE;
 placed rows (placed True / fill_yes_price) are reported separately."""
import json, os, math, collections, datetime as dt, re
import numpy as np
SL = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(os.path.dirname(SL))
PL = ['entry_ask', 'live_ask', 'ask', 'yes_ask', 'ask_drafted']; TAGASK = PL + ['ask_now', 'market_ask']
GL_SUF = ('GAME', 'SPREAD', 'TOTAL', '1H'); PROP_SUF = ('PTS', 'REB', 'AST', '3PT', 'PRA', '2DPROT', 'RECYDS', 'RSHYDS', 'PASSYDS', 'REC', 'TD', 'GOAL')
SPORTS = ['KXNCAAMB', 'KXNCAAF', 'KXNBA', 'KXNFL', 'KXNHL']
FAMS = ['YES_midask_props', 'NO_props_ladders', 'game_lines', 'mixed_other', 'unknown_no_legs']
E6 = json.load(open(os.path.join(SL, 'exp6_results.json')))['median_markup_by_bucket']
E19B = {t['i']: t for t in json.load(open(os.path.join(SL, 'exp19b_idea42_results.json')))['tickets']}
E12 = json.load(open(os.path.join(SL, 'exp12_idea33_results.json')))['taker_baseline']
def bucket6(n): return '2-4' if n <= 4 else '5-7' if n <= 7 else '8-12' if n <= 12 else '13-20' if n <= 20 else '21-40' if n <= 40 else '41+'
nz = lambda x: float(x) / 100 if float(x) > 1 else float(x)
def tkr(l): return (l.get('ticker') or l.get('kalshi_ticker') or l.get('market_ticker') or '') if isinstance(l, dict) else (l[0] if isinstance(l, (list, tuple)) else str(l))
def series(t): return t.split('-')[0]
def lclass(s):
    if s.endswith(GL_SUF): return 'GL'
    if s.endswith(PROP_SUF): return 'prop'
    return 'other'
def sport(s): return next((x[2:] for x in SPORTS if s.startswith(x)), 'other')
def side(l):
    if isinstance(l, (list, tuple)) and len(l) > 1: return str(l[1]).lower()
    if not isinstance(l, dict): return 'unknown'
    s = l.get('side')
    if s: return str(s).lower()
    t = str(l.get('title') or '').lower()
    return 'no' if t.startswith('no ') else 'yes' if t.startswith('yes ') else 'unknown'
def tagask(l):
    if not isinstance(l, dict): return None
    for f in TAGASK:
        if l.get(f) is not None:
            try: return nz(l[f])
            except Exception: pass
    if l.get('yes_ask_cents') is not None: return float(l['yes_ask_cents']) / 100
    return None
def game(t): return t.split('-')[1] if t.count('-') >= 1 else None
def features(L, asks=None):
    """Family + confounders from a leg list (dicts or [ticker, side])."""
    if not L: return dict(family='unknown_no_legs', reason='no leg list')
    T = [tkr(l) for l in L]; S = [series(t) for t in T]; C = [lclass(s) for s in S]; SD = [side(l) for l in L]
    A = asks if asks is not None else [tagask(l) for l in L]
    n = len(L); P = C.count('prop') / n; G = C.count('GL') / n; Y = SD.count('yes') / n; N = SD.count('no') / n
    av = [a for a in A if a is not None]; med = float(np.median(av)) if av else None
    gk = collections.Counter(game(t) or (l.get('game') if isinstance(l, dict) else None) for t, l in zip(T, L))
    mix = collections.Counter(f'{c}-{s.upper() if s in ("yes", "no") else s}' for c, s in zip(C, SD))
    if P >= .8 and Y >= .8:
        if med is not None and .35 <= med <= .90: fam, why = 'YES_midask_props', 'P>=.8,Y>=.8,median ask in [.35,.90]'
        else: fam, why = 'mixed_other', f'YES props but median tag-ask {med} outside [.35,.90] or unknown'
    elif P >= .8 and N >= .8: fam, why = 'NO_props_ladders', 'P>=.8,N>=.8'
    elif G >= .8: fam, why = 'game_lines', 'G>=.8'
    else: fam, why = 'mixed_other', 'no class/side >=0.8'
    return dict(family=fam, reason=why, n_legs=n, prop_share=round(P, 3), gl_share=round(G, 3), yes_share=round(Y, 3), no_share=round(N, 3),
                mix=dict(mix), sports=dict(collections.Counter(sport(s) for s in S)), series=dict(collections.Counter(S)),
                n_asks=len(av), mean_ask=round(float(np.mean(av)), 4) if av else None, median_ask=round(med, 4) if med is not None else None,
                min_ask=min(av) if av else None, max_ask=max(av) if av else None,
                n_games=len(gk), max_per_game=max(gk.values()), same_game_share=round(max(gk.values()) / n, 3))
def legs_file(lf):
    L = json.load(open(os.path.join(ROOT, lf)))
    if isinstance(L, dict): L = L.get('legs') or L.get('selected') or list(L.values())[0]
    return L
TIPRE = re.compile(r'(\w{3}) (\w{3}) (\d+) (\d+):(\d+) (AM|PM) PT')
def tip_dt(l, year):
    m = TIPRE.search(str(l.get('tip_pt') or l.get('tip') or '')) if isinstance(l, dict) else None
    if not m: return None
    h = int(m[4]) % 12 + (12 if m[6] == 'PM' else 0)
    return dt.datetime.strptime(f'{year} {m[2]} {m[3]} {h}:{m[5]}', '%Y %b %d %H:%M').replace(tzinfo=dt.timezone(dt.timedelta(hours=-8)))
# ---------------- fills ----------------
R = [json.loads(l) for l in open(os.path.join(ROOT, 'data/real_kalshi_combos.jsonl'))]
cov = collections.Counter(rows_total=len(R))
for k, f in [('has_yes_price', 'yes_price'), ('has_ask_joint', 'ask_joint'), ('has_prod_ask', 'prod_ask'), ('has_legs_file', 'legs_file'), ('has_quoted_mult', 'quoted_mult'),
             ('has_posted_mult', 'posted_mult'), ('has_filled_pct_of_posted', 'filled_pct_of_posted'), ('has_fill_pct_of_posted', 'fill_pct_of_posted'), ('has_id', 'id'), ('has_placed_at', 'placed_at')]:
    cov[k] = sum(1 for r in R if r.get(f) is not None)
cov['won_true'] = sum(1 for r in R if r.get('won') is True); cov['won_false'] = sum(1 for r in R if r.get('won') is False); cov['won_none'] = sum(1 for r in R if r.get('won') is None)
cov['won_bool_rows_without_id'] = sum(1 for r in R if r.get('won') in (True, False) and not r.get('id'))
cov['resting'] = sum(1 for r in R if (r.get('order_status') or r.get('status')) == 'resting')
T = []
for i, r in enumerate(R):
    if not r.get('placed_at') or (r.get('order_status') or r.get('status')) == 'resting': continue
    L = None
    if r.get('legs_file'): L = legs_file(r['legs_file'])
    elif isinstance(r.get('legs'), list) and r['legs']: L = r['legs']
    t = dict(i=i, id=r.get('id'), night=r['placed_at'][:10], placed_at=r['placed_at'], legs_src='legs_file' if r.get('legs_file') else ('row legs' if L else None),
             construction=r.get('construction'), stake=r.get('stake'), max_payout=r.get('max_payout'))
    t.update(features(L) if L else dict(family='unknown_no_legs', reason='no leg list', n_legs=r.get('size')))
    yp = r.get('yes_price'); t['yp_src'] = 'stored' if yp is not None else None
    if yp is None and r.get('cost') and r.get('contracts'): yp = r['cost'] / r['contracts']; t['yp_src'] = 'derived cost/contracts'
    t['yes_price'] = yp
    t['allin_mult'] = r['max_payout'] / r['stake'] if r.get('stake') and r.get('max_payout') else None
    t['pip'] = r['stake'] / r['max_payout'] if t['allin_mult'] else None; t['pip_stored'] = r.get('payout_implied_p')
    t['posted_mult'] = r.get('posted_mult'); t['quoted_mult'] = r.get('quoted_mult'); t['prod_ask_stored'] = r.get('prod_ask'); t['ask_joint_stored'] = r.get('ask_joint')
    t['fill_pct_stored'] = r.get('filled_pct_of_posted', r.get('fill_pct_of_posted'))
    t['filltime'] = False
    if L and all(isinstance(l, dict) for l in L):
        avail = [f for f in PL if all(l.get(f) is not None for l in L)]
        if avail:
            f = avail[0]; aj = math.prod(nz(l[f]) for l in L); st = r.get('ask_joint') or r.get('prod_ask')
            t.update(filltime=True, field=f, ask_joint_ft=aj, stored_joint=st, stored_vs_ft_rel=(st / aj - 1) if st else None,
                     fill_asks=dict(min=min(nz(l[f]) for l in L), max=max(nz(l[f]) for l in L)))
            fa = features(L, [nz(l[f]) for l in L]); t['family_with_filltime_asks'] = fa['family']
    # in-game: row flag; Exp 19b classification for rows it covered; else earliest tip in legs vs placed_at
    ig = bool(r.get('in_game') or r.get('in_game_legs')); src = 'row flag' if ig else None
    if i in E19B: ig, src = bool(E19B[i]['ingame']), 'exp19b'
    elif L and not ig:
        tips = [x for x in (tip_dt(l, int(t['night'][:4])) for l in L) if x]
        if tips:
            ttk = (min(tips) - dt.datetime.fromisoformat(r['placed_at'])).total_seconds() / 3600; t['ttk_h'] = round(ttk, 3); ig = ttk < 0; src = 'legs tip_pt'
        else: src = src or ('row in_game flag' if 'in_game' in r else 'unknown')
    t['ingame'] = ig; t['ingame_src'] = src
    if t.get('n_legs'):
        b = bucket6(t['n_legs']); t['bucket'] = b; t['exp6_median'] = E6[b]['median']
    if t['filltime'] and yp:
        t['r_yp'] = yp / t['ask_joint_ft']; t['r_pip'] = t['pip'] / t['ask_joint_ft']; t['resid_exp6'] = t['r_yp'] / t['exp6_median']
    elif yp and t.get('prod_ask_stored'):
        t['r_yp_vs_stored_prod_ask_NOT_FILLTIME'] = yp / t['prod_ask_stored']
    T.append(t)
cov['placed_tickets'] = len(T); cov['placed_with_yes_price'] = sum(1 for t in T if t['yes_price']); cov['yes_price_derived'] = sum(1 for t in T if t['yp_src'] == 'derived cost/contracts')
cov['filltime_tickets'] = sum(1 for t in T if t['filltime'])
FT = [t for t in T if t['filltime'] and t['yes_price']]; NF = [t for t in T if not t['filltime'] and t['yes_price']]
def q(v):
    v = np.array([x for x in v if x is not None], float)
    if not len(v): return dict(n=0)
    return dict(n=int(len(v)), median=round(float(np.median(v)), 4), min=round(float(v.min()), 6), max=round(float(v.max()), 6))
def rk(x): return np.argsort(np.argsort(x))
def spear(a, b):
    if len(a) < 5: return None
    return round(float(np.corrcoef(rk(np.array(a, float)), rk(np.array(b, float)))[0, 1]), 3)
def fam_table(S, filltime):
    out = {}
    for fam in FAMS:
        X = [t for t in S if t['family'] == fam]
        if not X: continue
        lo = min(X, key=lambda t: t['yes_price']); hi = max(X, key=lambda t: t['allin_mult'] or 0)
        d = dict(n=len(X), nights=len({t['night'] for t in X}), pregame=sum(1 for t in X if not t['ingame']), ingame=sum(1 for t in X if t['ingame']),
                 lowest_yes_price=dict(value=lo['yes_price'], id=lo['id'], n_legs=lo.get('n_legs'), src=lo['yp_src']),
                 highest_allin_mult=dict(value=round(hi['allin_mult'], 2), id=hi['id'], n_legs=hi.get('n_legs')),
                 yes_price=q([t['yes_price'] for t in X]), allin_mult=q([t['allin_mult'] for t in X]),
                 lag_bucket_mix=dict(collections.Counter(t.get('bucket') for t in X)), n_legs=q([t.get('n_legs') for t in X]),
                 yes_share=q([t.get('yes_share') for t in X]), same_game_share=q([t.get('same_game_share') for t in X]), n_games=q([t.get('n_games') for t in X]),
                 median_leg_ask=q([t.get('median_ask') for t in X]), sports=dict(collections.Counter('+'.join(sorted(t.get('sports', {}))) for t in X)),
                 ids=[t['id'] for t in X])
        if filltime:
            d.update(r_yp=q([t['r_yp'] for t in X]), r_pip=q([t['r_pip'] for t in X]), resid_exp6=q([t['resid_exp6'] for t in X]),
                     spearman_yp_vs_askjoint=spear([t['ask_joint_ft'] for t in X], [t['yes_price'] for t in X]),
                     spearman_ryp_vs_nlegs=spear([t['n_legs'] for t in X], [t['r_yp'] for t in X]))
        else:
            d['r_yp_vs_stored_prod_ask_NOT_FILLTIME'] = q([t.get('r_yp_vs_stored_prod_ask_NOT_FILLTIME') for t in X])
        out[fam] = d
    return out
res = dict(exp='Exp 20', idea='IDEA-2026-11-29-43', paper_only=True, rules=__doc__, coverage=dict(cov),
           exp12_taker_baseline=dict(pnl_pts=round(100 * E12['pnl_per_contract'], 2), ci_pts=[round(100 * x, 2) for x in E12['ci_game']], n=E12['n']))
res['family_counts_all_placed'] = dict(collections.Counter(t['family'] for t in T))
res['family_reasons'] = dict(collections.Counter((t['family'], t['reason']) for t in T).items().__iter__()) if False else {f'{a} | {b}': c for (a, b), c in collections.Counter((t['family'], t['reason']) for t in T).items()}
res['family_counts_filltime'] = dict(collections.Counter(t['family'] for t in FT)); res['family_counts_not_filltime_with_yp'] = dict(collections.Counter(t['family'] for t in NF))
res['family_tag_changes_if_filltime_asks_used'] = [dict(id=t['id'], tag=t['family'], with_filltime_asks=t['family_with_filltime_asks']) for t in FT if t['family'] != t['family_with_filltime_asks']]
res['stored_vs_filltime'] = dict(n_with_stored=sum(1 for t in FT if t['stored_joint']), n_match_1e6=sum(1 for t in FT if t['stored_joint'] and abs(t['stored_vs_ft_rel']) < 1e-6),
                                 diffs=[dict(id=t['id'], rel=round(t['stored_vs_ft_rel'], 6)) for t in FT if t['stored_joint'] and abs(t['stored_vs_ft_rel']) >= 1e-6],
                                 no_stored=[t['id'] for t in FT if not t['stored_joint']])
res['per_family_filltime'] = fam_table(FT, True); res['per_family_filltime_pregame'] = fam_table([t for t in FT if not t['ingame']], True)
res['per_family_NOT_filltime_stored_yp'] = fam_table(NF, False)
# success metric: >=15 tickets in both YES_midask_props and game_lines (fill-time)
nf = res['family_counts_filltime']; res['ideas_success_metric'] = dict(rule='per-category floor CI non-overlap, >=15 tickets each (player-prop vs game-line)',
    n_yes_props=nf.get('YES_midask_props', 0), n_no_props=nf.get('NO_props_ladders', 0), n_game_lines=nf.get('game_lines', 0),
    met=bool(nf.get('YES_midask_props', 0) >= 15 and nf.get('game_lines', 0) >= 15))
# verified NBA T1-T5 and NFL T1-T4
V = []
for t in T:
    if not t['id'] or not re.search(r'nov29_(NBA750x|NFL1000x)_T\d', t['id']): continue
    r = R[t['i']]
    V.append(dict(id=t['id'], construction=t['construction'], n_legs=t['n_legs'], size_field=r.get('size'), n_games=t['n_games'], max_per_game=t['max_per_game'],
                  same_game_share=t['same_game_share'], yes_share=t['yes_share'], no_share=t['no_share'], fill_asks=t.get('fill_asks'), field=t.get('field'),
                  posted_stored=r.get('posted_mult'), one_over_aj=round(1 / t['ask_joint_ft'], 2), quoted_stored=r.get('quoted_mult'), one_over_yp=round(1 / t['yes_price'], 2),
                  allin=round(t['allin_mult'], 2), yes_price=t['yes_price'], stake=r['stake'], max_payout=r['max_payout'], cost_plus_fees=round((r.get('cost') or 0) + (r.get('fees') or 0), 4),
                  aj_stored=r.get('ask_joint'), aj_filltime=t['ask_joint_ft'], aj_rel=t['stored_vs_ft_rel'], pip_stored=r.get('payout_implied_p'), pip_calc=round(t['pip'], 6),
                  filled_pct_stored=r.get('filled_pct_of_posted'), quoted_over_posted=round(r['quoted_mult'] / r['posted_mult'], 4) if r.get('quoted_mult') else None,
                  r_pip=round(t['r_pip'], 4), r_yp=round(t['r_yp'], 4), bucket=t['bucket'], exp6_median=t['exp6_median'], resid_exp6=round(t['resid_exp6'], 3),
                  ingame=t['ingame'], ingame_src=t['ingame_src'], ttk_h=t.get('ttk_h'), family=t['family'], sports=t['sports']))
res['nov29_verified'] = V
# NBA2DPROT / NBAPRA
res['nov27_nba_other'] = [dict(id=t['id'], family=t['family'], reason=t['reason'], n_legs=t['n_legs'], mix=t['mix'], median_ask=t['median_ask'], yes_price=t['yes_price'],
                               allin=round(t['allin_mult'], 2), posted_mult=t['posted_mult'], prod_ask=t['prod_ask_stored'],
                               one_over_prod_ask=round(1 / t['prod_ask_stored'], 2) if t['prod_ask_stored'] else None, fill_pct_stored=t['fill_pct_stored'],
                               yp_over_prod_ask_NOT_FILLTIME=round(t['yes_price'] / t['prod_ask_stored'], 4) if t['prod_ask_stored'] else None, filltime=t['filltime'])
                          for t in T if t['id'] and ('NBA2DPROT' in t['id'] or 'NBAPRA' in t['id'])]
# lag count vs family on fill-time pregame (does lag count still explain r_yp within family?)
P = [t for t in FT if not t['ingame']]
res['within_family_lagcount'] = {fam: dict(n=len(X), spearman_nlegs_vs_r_yp=spear([t['n_legs'] for t in X], [t['r_yp'] for t in X]),
                                           resid_exp6=q([t['resid_exp6'] for t in X])) for fam in FAMS for X in [[t for t in P if t['family'] == fam]] if X}
res['pregame_filltime_all_spearman_nlegs_vs_r_yp'] = spear([t['n_legs'] for t in P], [t['r_yp'] for t in P])
res['pregame_filltime_excl_nba750x_spearman'] = spear([t['n_legs'] for t in P if 'NBA750x' not in (t['id'] or '')], [t['r_yp'] for t in P if 'NBA750x' not in (t['id'] or '')])
# lookup (fills): all-in multiple reached
TG = [200, 450, 500, 750, 1000, 1500]
def lookup(S, key):
    out = {}
    for g in TG:
        X = [t for t in S if (t.get(key) or 0) >= g]; d = {}
        for fam in FAMS:
            Y = [t for t in X if t['family'] == fam]
            if Y: d[fam] = dict(n=len(Y), n_filltime=sum(1 for t in Y if t.get('filltime')), nights=len({t['night'] for t in Y}),
                                tickets=[f"{t['id']} ({round(t[key])}x, {t.get('n_legs')}L, {'FT' if t.get('filltime') else ('not-FT' if 'filltime' in t else 'quote')}{(' ' + str(t.get('tag')) + ' ' + str(t.get('date') or t.get('night'))) if 'filltime' not in t else ''})" for t in sorted(Y, key=lambda t: -t[key])])
        out[f'>={g}x'] = d
    return out
res['lookup_fills_allin'] = lookup([t for t in T if t['allin_mult']], 'allin_mult')
# ---------------- quotes ----------------
QA = json.load(open(os.path.join(SL, 'rfq_quotes.json'))); QC = json.load(open(os.path.join(SL, 'c1_rfq_quotes.json')))
ia, ic = {x['rfq']: x for x in QA}, {x['rfq']: x for x in QC}
res['rfq_files_diff'] = dict(n_rfq_quotes=len(QA), n_c1=len(QC), unique_rfq_ids=[len(ia), len(ic)], only_in_c1=sorted(set(ic) - set(ia)), only_in_rfq_quotes=sorted(set(ia) - set(ic)),
                             common_differing=[k for k in set(ia) & set(ic) if json.dumps(ia[k], sort_keys=True) != json.dumps(ic[k], sort_keys=True)],
                             only_in_c1_rows=[dict(rfq=ic[k]['rfq'], tag=ic[k]['tag'], date=ic[k]['date'], posted=ic[k]['posted'], ratio=ic[k]['ratio'], files=ic[k]['files']) for k in sorted(set(ic) - set(ia))])
def quote_rows(Q, label):
    out = []
    for x in Q:
        L = x.get('legs') or {}
        if not (x.get('date') and L and L.get('log_posted') is not None and x.get('ratio') and 0 < x['ratio'] <= 1.2): continue
        f = features([list(tk) for tk in L.get('tickers', [])], asks=[L.get('mean_ask')] * len(L.get('tickers', []))) if L.get('tickers') else dict(family='unknown_no_legs')
        posted = x['posted'] if x.get('posted') else math.exp(L['log_posted']); psrc = 'posted' if x.get('posted') else 'exp(legs.log_posted)'
        susp = (x.get('posted') and abs(L['log_posted'] - math.log(x['posted'])) > 0.05) or (x.get('n_legs_field') is not None and x['n_legs_field'] != L.get('n_legs'))
        susp = bool(susp); qm = posted * x['ratio']
        out.append(dict(rfq=x['rfq'], tag=x['tag'], date=x['date'], night=x['date'], placed=x['placed'], n_legs=L.get('n_legs'), posted=posted, posted_src=psrc, ratio=x['ratio'],
                        quote_mult=qm, quote_yp=1 / qm, markup=1 / x['ratio'], suspect_tagjoin=susp, family=f['family'], yes_share=f.get('yes_share'),
                        same_game_share=f.get('same_game_share'), n_tickers=len(L.get('tickers', [])), mean_ask=L.get('mean_ask'), id=x['rfq'], allin_mult=qm))
    return out
QR = quote_rows(QC, 'c1')
res['quotes_c1_exp6_filter'] = dict(n=len(QR), n_posted_from_log_posted=sum(1 for x in QR if x['posted_src'] != 'posted'), n_suspect_tagjoin=sum(1 for x in QR if x['suspect_tagjoin']),
    suspect_rows=[dict(rfq=x['rfq'], tag=x['tag'], date=x['date'], n_legs=x['n_legs'], n_tickers=x['n_tickers'], posted=round(x['posted'], 2)) for x in QR if x['suspect_tagjoin']],
    note='family uses ticket-level mean_ask for the mid-ask test (no per-leg asks in this file)')
def qfam(S):
    out = {}
    for fam in FAMS:
        X = [x for x in S if x['family'] == fam]
        if X: out[fam] = dict(n=len(X), dates=len({x['date'] for x in X}), lowest_quote_yp=round(min(x['quote_yp'] for x in X), 6), highest_quote_mult=round(max(x['quote_mult'] for x in X), 1),
                              markup=q([x['markup'] for x in X]), quote_mult=q([x['quote_mult'] for x in X]), n_legs=q([x['n_legs'] for x in X]),
                              spearman_quote_yp_vs_askjoint=spear([1 / x['posted'] for x in X], [x['quote_yp'] for x in X]))
    return out
res['quotes_c1_per_family_all'] = qfam(QR); res['quotes_c1_per_family_excl_suspect'] = qfam([x for x in QR if not x['suspect_tagjoin']])
res['lookup_quotes_c1_premfee_all'] = lookup(QR, 'quote_mult'); res['lookup_quotes_c1_premfee_excl_suspect'] = lookup([x for x in QR if not x['suspect_tagjoin']], 'quote_mult')
# safe_leg requote log
SLQ = [json.loads(l) for l in open(os.path.join(ROOT, 'research/bankroll_scaling/safe_leg_requote_log.jsonl'))]
def flat_legs(L):
    if isinstance(L, dict): L = list(L.values())
    return [l if isinstance(l, dict) else {'ticker': l} for l in (L or [])]
SQ = []
for j, x in enumerate(SLQ):
    items = [x] if x.get('quoted_mult') is not None else []
    if isinstance(x.get('sets'), list): items += [dict(s, ts_pt=x['ts_pt'], source=x['source'], _set=True) for s in x['sets'] if s.get('quoted_mult') is not None]
    elif isinstance(x.get('sets'), dict): items += [dict(s, ts_pt=x['ts_pt'], source=x['source'], _set=True) for s in x['sets'].values() if isinstance(s, dict) and s.get('quoted_mult') is not None]
    for s in items:
        L = flat_legs(s.get('legs'))
        if s.get('_set') and L and 'asks' in s: L = [dict(ticker=l['ticker'], ask=s['asks'].get(l['ticker'])) for l in L]
        f = features(L) if L and all(tkr(l) for l in L) else dict(family='unknown_no_legs')
        placed = bool(s.get('placed') is True or s.get('fill_yes_price') is not None) and not s.get('_set')
        SQ.append(dict(line=j, id=f"{s.get('source')}|{s.get('tag')}", tag=s.get('tag'), ts=s['ts_pt'], night=s['ts_pt'][:10], placed=placed, family=f['family'], n_legs=f.get('n_legs') or s.get('n_legs'),
                       quoted_mult=s['quoted_mult'], allin_mult_est=s.get('allin_mult') or s.get('allin_mult_est'), filled_allin=s.get('filled_allin_mult'), fill_yes_price=s.get('fill_yes_price'),
                       posted_mult=s.get('posted_mult'), ask_joint=s.get('ask_joint'), yes_share=f.get('yes_share'), same_game_share=f.get('same_game_share')))
QO = [x for x in SQ if not x['placed']]; QP = [x for x in SQ if x['placed']]
res['safe_leg_log'] = dict(lines=len(SLQ), quote_items=len(SQ), quote_only=len(QO), placed_items=len(QP),
    quote_only_by_family={fam: dict(n=len(X), nights=len({x['night'] for x in X}), max_quoted_mult=round(max(x['quoted_mult'] for x in X), 1),
                                    quoted_mult=q([x['quoted_mult'] for x in X]), n_legs=q([x['n_legs'] for x in X]),
                                    spearman_quote_yp_vs_askjoint=spear([x['ask_joint'] or 1 / x['posted_mult'] for x in X if x['posted_mult']], [1 / x['quoted_mult'] for x in X if x['posted_mult']]),
                                    posted_mult=q([x['posted_mult'] for x in X]), sources=dict(collections.Counter(x['id'].split('|')[0] for x in X)),
                                    by_posted_tercile=(lambda Z: {f'posted {round(Z[a]["posted_mult"])}-{round(Z[b - 1]["posted_mult"])}': q([z['quoted_mult'] for z in Z[a:b]]) for a, b in [(0, len(Z) // 3), (len(Z) // 3, 2 * len(Z) // 3), (2 * len(Z) // 3, len(Z))] if b > a})(sorted([x for x in X if x['posted_mult']], key=lambda x: x['posted_mult'])),
                                    markup_posted_over_quoted=q([x['posted_mult'] / x['quoted_mult'] for x in X if x['posted_mult'] and x['quoted_mult']]))
                          for fam in FAMS for X in [[x for x in QO if x['family'] == fam]] if X},
    placed=[dict(line=x['line'], tag=x['tag'], ts=x['ts'], family=x['family'], n_legs=x['n_legs'], posted=x['posted_mult'], quoted=x['quoted_mult'], filled_allin=x['filled_allin'], fill_yes_price=x['fill_yes_price']) for x in QP])
res['lookup_safe_leg_quote_only_premfee'] = lookup([dict(x, allin_mult=x['quoted_mult']) for x in QO], 'quoted_mult')
res['tickets'] = [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in t.items() if k not in ('series',)} for t in T]
json.dump(res, open(os.path.join(SL, 'exp20_idea43_results.json'), 'w'), indent=1, default=str)
for k in ['coverage', 'family_counts_all_placed', 'family_reasons', 'family_counts_filltime', 'family_counts_not_filltime_with_yp', 'family_tag_changes_if_filltime_asks_used', 'stored_vs_filltime', 'ideas_success_metric',
          'within_family_lagcount', 'pregame_filltime_all_spearman_nlegs_vs_r_yp', 'pregame_filltime_excl_nba750x_spearman', 'nov27_nba_other', 'rfq_files_diff', 'quotes_c1_exp6_filter']:
    print(k, json.dumps(res[k], default=str)[:2500])
