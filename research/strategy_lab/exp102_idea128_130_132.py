#!/usr/bin/env python3
"""Exp 102: IDEA-132 fee-amortization gate, IDEA-128 NBA late-lead recompute (next-minute ask, Nov 28-30 excluded), IDEA-130 quote-count regression. PAPER / READ-ONLY, cached data only."""
import os, sys, json, math, collections, random, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
from lpe_common import holdout_line
import exp40_scout86_tail as X
OUT = {}
# =============== IDEA-132 gate ===============
e94 = json.load(open(os.path.join(H, 'exp94_rfq_quotes_results.json')))
def pct_bucket(b):
    xs = [e94[f'C_pct_by_leg_count|{w}|{b}'] for w in ('train_nov06_20', 'holdout_nov21_dec01')]
    n = sum(x['n'] for x in xs); return round(sum(x['median_pct'] * x['n'] for x in xs) / n, 3), n
PCT = {b: pct_bucket(b) for b in ('<=10', '11-25', '26-39', '40+')}   # n-weighted mean of the two ex-barred windows' medians (rounds, not independent)
OUT['IDEA132_PCT_by_legbucket_exbarred'] = {b: dict(pct=v[0], n_rfq=v[1]) for b, v in PCT.items()}
def bucket(n): return '<=10' if n <= 10 else '11-25' if n <= 25 else '26-39' if n <= 39 else '40+'
def gate(h_lo, ask, n, label, M=100, markup=None):
    mk = markup if markup is not None else 1 / PCT[bucket(n)][0]
    need = (1.07 * mk) ** (1 / n); need_nomark = 1.07 ** (1 / n)
    return dict(pool=label, n_legs=n, posted_multiple_at_this_n=round(ask ** -n, 1), markup_used=round(mk, 3), required_h_lower=round(need, 4), required_if_markup_1=round(need_nomark, 4), pool_h_lower=round(h_lo, 4), passes=bool(h_lo >= need), passes_even_if_markup_1=bool(h_lo >= need_nomark))
POOLS = {}
# IDEA-97: CBB GAME .93-.995, Exp 95 (hit - ask)/ask from hma CI; dev 2025-26 and holdout 2026-27
e95 = json.load(open(os.path.join(H, 'exp95_cbb_favorites_results.json')))
for nm, k in (('IDEA-97 CBB GAME .93-.995 DEV 2025-26 (t6)', 't6|dev_cbb_2025_26|CBB_GAME|ask0.93-0.995'), ('IDEA-97 CBB GAME .93-.995 HOLDOUT 2026-27 Nov2-27 (t6)', 't6|holdout_cbb_2026_27|CBB_GAME|ask0.93-0.995'), ('IDEA-97 CBB GAME .93-.995 HOLDOUT (last candle)', 'last|holdout_cbb_2026_27|CBB_GAME|ask0.93-0.995')):
    v = e95[k]; POOLS[nm] = dict(ask=v['ask'], h=round(v['hit'] / v['ask'], 4), h_lo=1 + v['hma_ci95'][0] / v['ask'], h_hi=1 + v['hma_ci95'][1] / v['ask'], n=v['n'], n_games=v['n_games'], date_min=v['date_min'], date_max=v['date_max'], n_days=v['n_days'])
# IDEA-129 NHL cells from exp99 (Nov 6-27) with and without Bonferroni
e99 = json.load(open(os.path.join(H, 'exp99_idea127_129_results.json')))
for c in e99['IDEA129_cells']['cells']:
    if c['league'] == 'nhl' and c['band'] in ('0.35-0.50', '0.65-0.80'):
        POOLS[f"IDEA-129 NHL {c['band']} (unadjusted 95%)"] = dict(ask=c['mean_ask'], h=c['h'], h_lo=c['h_ci95'][0], h_hi=c['h_ci95'][1], n=c['n'], n_games=c['n_games'], date_min='2026-11-06', date_max='2026-11-27', n_days=21)
        POOLS[f"IDEA-129 NHL {c['band']} (Bonferroni-22 95%)"] = dict(ask=c['mean_ask'], h=c['h'], h_lo=c['bonf_ci95'][0], h_hi=c['bonf_ci95'][1], n=c['n'], n_games=c['n_games'], date_min='2026-11-06', date_max='2026-11-27', n_days=21)
# P5: NFL NO-side legs at ask >= .85 in OUR placed legs (real_legs_graded; selected legs, in-sample, one row per ticker)
G = json.load(open(os.path.join(H, 'real_legs_graded.json')))
sel = {}
for x in G:
    if x['sport'] == 'nfl' and x['side'] == 'no' and x.get('ask') and x['ask'] >= 0.85 and x.get('hit') in (0, 1): sel.setdefault(x['ticker'], x)
rows = list(sel.values()); ask = np.array([r['ask'] for r in rows]); hit = np.array([r['hit'] for r in rows]); gm = np.array([r['ticker'].split('-')[1] for r in rows])
ug = np.unique(gm); rng = np.random.default_rng(132); inv = np.searchsorted(ug, gm); Sy = np.bincount(inv, hit); Sa = np.bincount(inv, ask); idx = rng.integers(0, len(ug), (2000, len(ug)))
hb = Sy[idx].sum(1) / Sa[idx].sum(1)
hl = holdout_line([r['date'] for r in rows], list(gm), '')
POOLS['P5 NFL NO >=.85, OUR placed legs (selected, in-sample)'] = dict(ask=round(float(ask.mean()), 4), h=round(float(hit.sum() / ask.sum()), 4), h_lo=float(np.percentile(hb, 2.5)), h_hi=float(np.percentile(hb, 97.5)), n=len(rows), n_games=len(ug), date_min=hl['date_min'], date_max=hl['date_max'], n_days=hl['n_days'], losses=int(len(rows) - hit.sum()))
tab = []
for nm, p in POOLS.items():
    for n in (5, 10, 14, 25, 40):
        g = gate(p['h_lo'], p['ask'], n, nm); g['pool_h'] = p['h']; g['pool_h_ci95'] = [round(p['h_lo'], 4), round(p['h_hi'], 4)]; g['IDEA56'] = dict(date_min=p['date_min'], date_max=p['date_max'], n_days=p['n_days'], n_games=p['n_games'], too_short=bool(p['n_days'] < 14)); tab.append(g)
OUT['IDEA132_pools'] = {nm: {k: (round(v, 4) if isinstance(v, float) else v) for k, v in p.items()} for nm, p in POOLS.items()}
OUT['IDEA132_gate_table'] = tab
OUT['IDEA132_any_pass'] = [g for g in tab if g['passes']]
OUT['IDEA132_any_pass_even_markup_1'] = [(g['pool'], g['n_legs']) for g in tab if g['passes_even_if_markup_1']]
# =============== IDEA-128 NBA late lead, theta .97, next-minute ask ===============
def first_cross2(cs, S, th):
    for i, c in enumerate(cs):
        if c['ts'] < S + 300 or c['bid'] is None or c['ask'] is None: continue
        b, a = float(c['bid']), float(c['ask'])
        if b <= 0 or a >= 1 or a < b or a - b > 0.05: continue
        m = (a + b) / 2
        lead = 'home' if m >= th - 1e-9 else ('away' if m <= 1 - th + 1e-9 else None)
        if not lead: continue
        # next valid minute (ts > crossing ts, within 3 min)
        for c2 in cs[i + 1:]:
            if c2['ts'] > c['ts'] + 180: break
            if c2['bid'] is None or c2['ask'] is None: continue
            b2, a2 = float(c2['bid']), float(c2['ask'])
            if b2 <= 0 or a2 >= 1 or a2 < b2: continue
            p_next = a2 if lead == 'home' else 1 - b2
            return dict(lead=lead, q=(1 - m) if lead == 'home' else m, p_lead=(a if lead == 'home' else 1 - b), p_next=p_next, ts=c['ts'], spread_next=a2 - b2)
        return dict(lead=lead, q=(1 - m) if lead == 'home' else m, p_lead=(a if lead == 'home' else 1 - b), p_next=None, ts=c['ts'])
    return None
base = [b for b in X.universe() if b['lg'] == 'NBA']
rowsN = []; nonext = 0
for b in base:
    if b['gd'] > '2026-11-27': continue          # Nov 28-29 barred (universe ends Nov 29)
    x = first_cross2(X.ingame(b), b['S'], 0.97)
    if not x: continue
    won = (b['y'] == 1) if x['lead'] == 'home' else (b['y'] == 0); L = 0 if won else 1
    if x['p_next'] is None: nonext += 1; continue
    f = lambda p: 0.07 * p * (1 - p)
    rowsN.append(dict(gd=b['gd'], L=L, q=x['q'], p_cross=x['p_lead'], p_next=x['p_next'], follow_same=(1 - L) - x['p_lead'] - f(x['p_lead']), follow_next=(1 - L) - x['p_next'] - f(x['p_next']), h_next=(1 - L) / x['p_next'], min_after=(x['ts'] - b['S']) / 60))
def boot(rs, key, B=2000, seed=128):
    by = collections.defaultdict(list)
    for r in rs: by[r['gd']].append(r[key])
    days = list(by); rg = random.Random(seed); ms = []
    for _ in range(B):
        xs = [v for d in (rg.choice(days) for _ in days) for v in by[d]]; ms.append(sum(xs) / len(xs))
    ms.sort(); return [round(100 * sum(r[key] for r in rs) / len(rs), 3), round(100 * ms[int(.025 * B)], 3), round(100 * ms[int(.975 * B) - 1], 3)]
def cell(rs):
    if not rs: return dict(n=0)
    n = len(rs); loss = sum(r['L'] for r in rs); ds = [r['gd'] for r in rs]
    return dict(n=n, losses=loss, mean_ask_next=round(sum(r['p_next'] for r in rs) / n, 4), implied_loss_pts=round(100 * sum(r['q'] for r in rs) / n, 3), exact_upper95_loss_rate_pts=round(100 * (1 - 0.025 ** (1 / n)) if loss == 0 else float('nan'), 2),
                FOLLOW_same_minute_c=boot(rs, 'follow_same'), FOLLOW_next_minute_c=boot(rs, 'follow_next'), h_next_hit_over_ask=boot(rs, 'h_next'), **{k: v for k, v in holdout_line(ds, None, '').items() if k not in ('label', 'n_games')})
OUT['IDEA128_NBA_theta_0.97_exBarred'] = dict(universe_nba_games_to_nov27=sum(1 for b in base if b['gd'] <= '2026-11-27'), dropped_no_valid_next_minute=nonext, TRAIN_oct01_nov14=cell([r for r in rowsN if r['gd'] <= '2026-11-14']), HOLDOUT_nov15_nov27=cell([r for r in rowsN if r['gd'] >= '2026-11-15']), ALL_to_nov27=cell(rowsN))
OUT['IDEA128_note'] = 'Exp 40 original (theta .97, NBA, to Nov 29, crossing-minute ask): n=253, 0 losses, FOLLOW +1.58c [1.53,1.63] (day-cluster CI collapses when there are 0 losses: all variation is price). Key unanswered: in-game legs cannot be put into a pregame MVE ticket (the parlay market must exist before the game), so this is a single-leg in-game scalp, not a parlay edge.'
# =============== IDEA-130 quote count regression ===============
D = json.load(open(os.path.join(H, 'lpe_rfq_dataset.json'))); MS = json.load(open(os.path.join(H, '..', 'market_scout/large_parlay/rounds_dataset.json')))
ids = {r['rfq'] for r in D}
R = []
for r in D:
    if len(r['ratios']) >= 2 and max(r['ratios']) > 0: R.append(dict(day=r['date'], y=math.log(max(r['ratios'])), nq=len(r['ratios']), nl=r.get('n_legs') or len(r['legs']), posted=r['posted'], src='lpe'))
R2 = R + [dict(day=r['day'], y=math.log(r['pct']), nq=r['nq'], nl=r['n'], posted=r['posted'], src='ms') for r in MS if r['nq'] >= 2 and r['rfq'] not in ids and r['pct'] > 0]
def ols(rs, fe=True):
    days = sorted({r['day'] for r in rs}); X_ = []
    for r in rs:
        row = [1.0, math.log(r['nq']), r['nl']] + ([1.0 if r['day'] == d else 0.0 for d in days[1:]] if fe else []); X_.append(row)
    Xm = np.array(X_); y = np.array([r['y'] for r in rs]); b = np.linalg.lstsq(Xm, y, rcond=None)[0]; return b[1], b[2]
def run(rs, fe, B=2000, seed=130):
    if len({r['day'] for r in rs}) < 3 or len(rs) < 15: return dict(n=len(rs), skipped=True)
    est = ols(rs, fe); by = collections.defaultdict(list)
    for r in rs: by[r['day']].append(r)
    days = list(by); rg = random.Random(seed); bs = []
    for _ in range(B):
        s = [r for d in (rg.choice(days) for _ in days) for r in by[d]]
        try: bs.append(ols(s, fe)[0])
        except Exception: pass
    lo, hi = np.percentile(bs, [2.5, 97.5])
    return dict(n=len(rs), n_days=len(days), beta_ln_nq=round(float(est[0]), 3), beta_ln_nq_ci95_day_cluster=[round(float(lo), 3), round(float(hi), 3)], beta_nlegs=round(float(est[1]), 4), **{k: v for k, v in holdout_line([r['day'] for r in rs], None, '').items() if k not in ('label', 'n_games', 'n_days')})
bar = lambda r: r['day'] in ('2026-11-28', '2026-11-29')
OUT['IDEA130_regression'] = dict(
    n_rounds_with_2plus_quotes_lpe=sum(1 for r in R), n_with_marketscout_added=len(R2), note_vs_IDEA='Ideas Bot cited 191; I can find 121 (lpe_rfq_dataset, ratios>=2) + 14 extra Market Scout rounds = 135. 191 NOT reproduced.',
    quotes_count_distribution=dict(collections.Counter(min(r['nq'], 10) for r in R)),
    lpe_ex_barred_dayFE=run([r for r in R if not bar(r)], True), lpe_ex_barred_noFE=run([r for r in R if not bar(r)], False), lpe_with_barred_dayFE=run(R, True),
    union_ex_barred_dayFE=run([r for r in R2 if not bar(r)], True), barred_only_nov28_29=run([r for r in R if bar(r)], False))
json.dump(OUT, open(os.path.join(H, 'exp102_idea128_130_132_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: OUT[k] for k in ('IDEA132_PCT_by_legbucket_exbarred', 'IDEA132_pools')}, indent=0)[:3500])
print(json.dumps(OUT['IDEA132_any_pass']), json.dumps(OUT['IDEA132_any_pass_even_markup_1']))
print(json.dumps(OUT['IDEA128_NBA_theta_0.97_exBarred'], indent=0)[:3000]); print(json.dumps(OUT['IDEA130_regression'], indent=0)[:3500])
