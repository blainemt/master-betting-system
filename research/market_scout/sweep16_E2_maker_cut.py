"""Sweep 16 / Edge Scout E2: RFQ maker cut vs product of side-specific leg asks. Prereg: prereg_2026-12-08_sweep16_E2_maker_cut.md
Reads snapshots of research/bankroll_scaling/safe_leg_requote_log.jsonl and data/real_kalshi_combos.jsonl (paths via argv)."""
import json, math, random, sys, re, statistics as st
from datetime import datetime, timezone
import numpy as np
REQ = sys.argv[1] if len(sys.argv) > 1 else '/workspace/master-betting/research/bankroll_scaling/safe_leg_requote_log.jsonl'
COMBOS = sys.argv[2] if len(sys.argv) > 2 else '/workspace/master-betting/data/real_kalshi_combos.jsonl'
FT = '/workspace/master-betting/research/forward_tracker/log.jsonl'
OUT = '/workspace/master-betting/research/market_scout/sweep16_E2_results.json'
SEED = 20261208
rows = [json.loads(l) for l in open(REQ)]
SRC = {'dec01_hp_forced', 'dec01_today_forced', 'dec02_hp_forced', 'dec03_hp', 'dec04_hp'}
def split_of(ts):
    d = ts[:10]
    if d >= '2026-12-05': return 'OOS'
    if d in ('2026-12-03', '2026-12-04'): return 'IS'
    if d in ('2026-12-01', '2026-12-02'): return 'prior'
    return None
def pt(s):
    return datetime.fromisoformat(s.replace('Z', '+00:00'))
# ---- tip map
tip_ev, tip_game = {}, {}
def gkey(t):
    p = t.split('-'); return p[1] if len(p) > 1 else None
def add_tip(t, tip):
    if not t or not tip: return
    try:
        d = pt(str(tip))
        if d.tzinfo is None: return
    except Exception: return
    ev = t.rsplit('-', 1)[0]; tip_ev.setdefault(ev, tip); g = gkey(t)
    if g: tip_game.setdefault(g, tip)
for l in open(FT):
    try: r = json.loads(l)
    except Exception: continue
    if r.get('logged_at', '') < '2026-11-30': continue
    add_tip(r.get('ticker'), r.get('tip'))
for r in rows:
    for g in r.get('legs') or []:
        if isinstance(g, dict): add_tip(g.get('ticker') or g.get('t'), g.get('tip') or g.get('kickoff'))
for l in open(COMBOS):
    r = json.loads(l)
    for g in r.get('legs') or []:
        if isinstance(g, dict): add_tip(g.get('ticker') or g.get('t'), g.get('tip') or g.get('kickoff'))
def tip_of(t):
    ev = t.rsplit('-', 1)[0]
    s = tip_ev.get(ev) or tip_game.get(gkey(t))
    return pt(s) if s else None
# ---- leg features
PROP = re.compile(r'(PTS|REB|AST|3PT|GOAL|SOG|SAVES|PRA|BLK|STL|TD|YDS|REC|HIT|HR|KS|FIRST|ANYTD)')
GAMEL = re.compile(r'(GAME|SPREAD|TOTAL|TEAMTOTAL|1H|2H|PERIOD|MONEY)')
def leg_ask(g):
    for k in ('ask', 'side_ask', 'live_ask'):
        if g.get(k) is not None and k != 'ask_at_place': return float(g[k])
    if g.get('side_bid') is not None: return None
    return None
def leg_bid(g):
    for k in ('bid', 'side_bid', 'live_bid'):
        if g.get(k) is not None: return float(g[k])
    return None
def sport_of(g, t):
    s = g.get('sport')
    if s: return {'ncaab': 'cbb'}.get(s, s)
    if 'NCAAMB' in t: return 'cbb'
    if t.startswith('KXNHL'): return 'nhl'
    if t.startswith('KXNBA'): return 'nba'
    if t.startswith('KXNFL'): return 'nfl'
    return 'other'
def is_prop(t):
    series = t.split('-')[0]
    if series.startswith('KXNHLPTS') or series.startswith('KXNHLGOAL'): return True
    if GAMEL.search(series): return False
    return bool(PROP.search(series))
def feats(legs):
    L = []
    for g in legs:
        t = g.get('ticker') or g.get('t'); a = leg_ask(g); b = leg_bid(g)
        L.append(dict(t=t, side=g.get('side'), ask=a, bid=b, sport=sport_of(g, t), prop=is_prop(t), game=(sport_of(g, t), gkey(t))))
    if any(x['ask'] is None for x in L): return None
    askprod = math.prod(x['ask'] for x in L)
    mids = [((x['bid'] + x['ask']) / 2) if (x['bid'] is not None and 0 < x['bid'] <= x['ask']) else x['ask'] for x in L]
    midprod = math.prod(mids)
    gc = {}
    for x in L: gc[x['game']] = gc.get(x['game'], 0) + 1
    n = len(L); sp = {}
    for x in L: sp[x['sport']] = sp.get(x['sport'], 0) + 1
    dom = max(sp, key=sp.get)
    tips = [tip_of(x['t']) for x in L]; tips = [t for t in tips if t]
    return dict(n_legs=n, askprod=askprod, midprod=midprod, same_game=sum(gc[x['game']] >= 2 for x in L) / n,
                prop=sum(x['prop'] for x in L) / n, no=sum(x['side'] == 'no' for x in L) / n,
                sport_mix=dom if sp[dom] / n >= 0.8 else 'mixed', sport_shares={k: v / n for k, v in sp.items()},
                tip=min(tips) if tips else None, tip_cov=len(tips) / n)
# ---- rounds: legs (rfq_variant / accept_fill) and quotes
variants = {}  # key -> list of (ts, row)
for r in rows:
    s = r.get('source')
    if s in SRC or (s or '').startswith('dec0') and s >= 'dec05':
        pass
    else:
        continue
    if r.get('event') in ('rfq_variant', 'accept_fill', 'accept_fill_reconstructed') and r.get('legs') and r.get('posted_mult') and all(isinstance(g, dict) for g in r['legs']):
        variants.setdefault((s, r['tag']), []).append((r['ts_pt'], r))
quotes = {}
for r in rows:
    s = r.get('source')
    if not (s in SRC or ((s or '').startswith('dec') and s[:5] >= 'dec05')): continue
    ev = r.get('event')
    if ev in ('accept_fill', 'accept_fill_reconstructed'):
        pct = r.get('pct_of_posted_quote') or r.get('pct_of_posted')
        if pct:
            cq = r.get('chosen_quote') or {}
            qt = cq.get('created_ts') or r.get('ts_rfq') or r['ts_pt']
            quotes.setdefault((s, r['tag']), []).append(dict(pct=float(pct), qt=pt(qt), ts=r['ts_pt'], filled=True, tc=r.get('tc'),
                                                              fee=r.get('fee'), contracts=r.get('contracts'), fill_p=r.get('fill_yes_price'),
                                                              order_id=r.get('order_id'), ticker=r.get('ticker') or r.get('mve')))
    elif ev == 'quotes' and r.get('pct_of_posted'):
        quotes.setdefault((s, r['tag']), []).append(dict(pct=float(r['pct_of_posted']), qt=pt(r['ts_pt']), ts=r['ts_pt'], filled=False))
    elif ev == 'skip' and isinstance(r.get('best'), list):
        for b in r['best']:
            if b.get('pct') is None: continue
            q = pt(r['ts_pt']); age = b.get('age') or 0
            quotes.setdefault((s, b['tag']), []).append(dict(pct=float(b['pct']), qt=datetime.fromtimestamp(q.timestamp() - age, tz=timezone.utc), ts=r['ts_pt'], filled=False))
def fee_pc(P, tc):
    C = (tc / 10000.0) / P if tc else 1.0 / P
    tot = math.ceil(round(0.07 * C * P * (1 - P) * 10000, 6)) / 10000
    return tot / C
R = []
for k, qs in quotes.items():
    if k not in variants: continue
    best = max(qs, key=lambda q: q['pct'])
    # leg set: latest variant at or before quote ts row
    vs = sorted(variants[k], key=lambda x: x[0]); v = [x for x in vs if x[0] <= best['ts']] or vs; vrow = v[-1][1]
    f = feats(vrow['legs'])
    if f is None: continue
    posted = float(vrow['posted_mult'])
    P = 1.0 / (posted * best['pct'])
    fpc = (float(best['fee']) / float(best['contracts'])) if best.get('filled') and best.get('fee') and best.get('contracts') else fee_pc(P, vrow.get('tc'))
    mts = (f['tip'] - best['qt']).total_seconds() / 60 if f['tip'] else None
    R.append(dict(key=list(k), cluster=k[0] + '|' + re.sub(r'[a-z0-9]+$', '', k[1]), split=split_of(best['ts']), quote_ts=best['ts'],
                  posted=posted, chk_posted=1 / f['askprod'], pct=best['pct'], q=posted * best['pct'], P=P, fee_pc=fpc,
                  cut=(P + fpc) / f['askprod'], cut_gross=P / f['askprod'], cut_mid=(P + fpc) / f['midprod'], mins_to_start=mts,
                  filled=best['filled'], n_quotes_logged=len(qs), order_id=best.get('order_id'), mve=best.get('ticker'), **{x: f[x] for x in f if x not in ('tip',)}))
# ---- helpers
def cboot(S, fn, reps=2000, seed=SEED):
    cl = {}
    for d in S: cl.setdefault(d['cluster'], []).append(d)
    keys = list(cl); rnd = random.Random(seed); v = []
    for _ in range(reps):
        s = [d for kk in (rnd.choice(keys) for _ in keys) for d in cl[kk]]
        try: v.append(fn(s))
        except Exception: pass
    v.sort(); return [round(v[int(.025 * len(v))], 3), round(v[int(.975 * len(v)) - 1], 3)] if v else None
med = lambda S: st.median([d['cut'] for d in S])
def summ(S):
    if not S: return dict(n=0)
    o = dict(n=len(S), n_clusters=len({d['cluster'] for d in S}), median_cut=round(med(S), 3), median_cut_gross=round(st.median([d['cut_gross'] for d in S]), 3),
             median_cut_mid=round(st.median([d['cut_mid'] for d in S]), 3), median_ev_at_ask=round(1 / med(S) - 1, 3),
             dates=sorted({d['quote_ts'][:10] for d in S}))
    o['ci_cut'] = cboot(S, med) if len(S) >= 3 else None
    o['verdict_eligible'] = len(S) >= 8
    return o
def mbin(m):
    if m is None: return 'unknown'
    return '<60' if m < 60 else '60-180' if m < 180 else '180-480' if m < 480 else '>=480'
def lbin(n): return '1-9' if n < 10 else '10-19' if n < 20 else '20-34' if n < 35 else '35+'
def sgbin(x): return '0' if x == 0 else '(0,0.3]' if x <= 0.3 else '>0.3'
def tri(x): return '<0.25' if x < 0.25 else '0.25-0.75' if x <= 0.75 else '>0.75'
STRATA = dict(mins_to_start=lambda d: mbin(d['mins_to_start']), leg_count=lambda d: lbin(d['n_legs']), sport_mix=lambda d: d['sport_mix'],
              same_game_share=lambda d: sgbin(d['same_game']), prop_share=lambda d: tri(d['prop']), no_share=lambda d: tri(d['no']))
out = dict(read=dict(req=REQ, combos=COMBOS, n_rounds=len(R), n_quote_keys=len(quotes), n_variant_keys=len(variants),
                     posted_check_max_abs_rel_err=max(abs(d['posted'] / d['chk_posted'] - 1) for d in R),
                     tip_cov_median=st.median([d['tip_cov'] for d in R]), no_tip=sum(d['mins_to_start'] is None for d in R)))
for sp in ('IS', 'OOS', 'prior'):
    S = [d for d in R if d['split'] == sp]
    o = dict(all=summ(S))
    for nm, fn in STRATA.items():
        b = {}
        for d in S: b.setdefault(fn(d), []).append(d)
        o[nm] = {kk: summ(v) for kk, v in sorted(b.items())}
    o['filled_only'] = summ([d for d in S if d['filled']]); o['unfilled_only'] = summ([d for d in S if not d['filled']])
    out[sp] = o
# ---- regression on IS+OOS pooled, with split dummy; and IS alone
def design(S):
    X, y = [], []
    for d in S:
        m = mbin(d['mins_to_start'])
        X.append([1, math.log(d['n_legs']), m == '<60', m == '60-180', m == '>=480', m == 'unknown', d['same_game'], d['prop'], d['no'],
                  d['sport_shares'].get('nhl', 0), d['sport_shares'].get('nba', 0), d['split'] == 'OOS'])
        y.append(math.log(d['cut']))
    return np.array(X, float), np.array(y)
NAMES = ['const', 'log_n_legs', 'mts_<60', 'mts_60-180', 'mts_>=480', 'mts_unknown', 'same_game_share', 'prop_share', 'no_share', 'nhl_share', 'nba_share', 'OOS']
def fit(S):
    X, y = design(S); keep = [j for j in range(X.shape[1]) if X[:, j].std() > 0 or j == 0]
    b = np.linalg.lstsq(X[:, keep], y, rcond=None)[0]; full = [None] * X.shape[1]
    for j, c in zip(keep, b): full[j] = float(c)
    return full
def regress(S):
    b0 = fit(S); cl = {}
    for d in S: cl.setdefault(d['cluster'], []).append(d)
    keys = list(cl); rnd = random.Random(SEED); B = []
    for _ in range(2000):
        s = [d for kk in (rnd.choice(keys) for _ in keys) for d in cl[kk]]; B.append(fit(s))
    res = {}
    for j, nm in enumerate(NAMES):
        if b0[j] is None: continue
        v = sorted(x[j] for x in B if x[j] is not None)
        res[nm] = dict(coef=round(b0[j], 4), ci=[round(v[int(.025 * len(v))], 4), round(v[int(.975 * len(v)) - 1], 4)])
    # permutation null for log_n_legs slope: shuffle q across rounds
    rnd = random.Random(SEED + 1); qs = [d['q'] for d in S]; nulls = []
    for _ in range(2000):
        rnd.shuffle(qs); S2 = []
        for d, q in zip(S, qs):
            P = 1 / q; d2 = dict(d); d2['cut'] = (P + fee_pc(P, 10600)) / d['askprod']; S2.append(d2)
        nulls.append(fit(S2)[1])
    nulls.sort(); res['log_n_legs_perm_null'] = dict(median=round(nulls[1000], 4), band95=[round(nulls[50], 4), round(nulls[1949], 4)])
    return dict(n=len(S), n_clusters=len(keys), coefs=res)
reg_S = [d for d in R if d['split'] in ('IS', 'OOS')]
out['regression_IS_OOS'] = regress(reg_S)
out['regression_IS_only'] = regress([d for d in R if d['split'] == 'IS'])
# simple pooled Spearman-free check: median cut vs n_legs with permutation null (median by leg bin when q shuffled)
# ---- realized: filled tickets with settlement
comb = [json.loads(l) for l in open(COMBOS)]
won = {}
for r in comb:
    if r.get('event') == 'settlement' and r.get('ticker'): won[r['ticker']] = bool(r.get('won'))
for r in comb:
    if r.get('event') == 'missed_legs_final_regrade' and r.get('graded_complete') and r.get('ticker'): won.setdefault(r['ticker'], bool(r.get('won')))
def pb_tail(ps, k):  # P(X >= k) poisson-binomial
    dist = [1.0]
    for p in ps:
        nd = [0.0] * (len(dist) + 1)
        for i, v in enumerate(dist): nd[i] += v * (1 - p); nd[i + 1] += v * p
        dist = nd
    return sum(dist[k:])
real = {}
for sp in ('IS', 'OOS', 'prior'):
    F = [d for d in R if d['split'] == sp and d['filled'] and d['mve'] in won]
    k = sum(won[d['mve']] for d in F)
    real[sp] = dict(n_settled=len(F), n_filled=sum(1 for d in R if d['split'] == sp and d['filled']), wins=k,
                    exp_wins_at_askprod=round(sum(d['askprod'] for d in F), 4), exp_wins_at_maker_price=round(sum(d['P'] + d['fee_pc'] for d in F), 4),
                    p_ge_k_at_askprod=round(pb_tail([d['askprod'] for d in F], k), 4) if F else None,
                    staked_payout_ratio_median=round(st.median([1 / d['cut'] for d in F]), 3) if F else None)
out['realized'] = real
out['rounds'] = [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in d.items() if k != 'sport_shares'} for d in R]
json.dump(out, open(OUT, 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in out.items() if k != 'rounds'}, indent=1, default=str))
