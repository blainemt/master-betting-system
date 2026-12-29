#!/usr/bin/env python3
"""Exp 147 -- STRUCTURAL large-parlay tests (Blaine 10:29 PM PT Dec 2, relayed by Grok Bot). PAPER / READ-ONLY / OFFLINE.
No RFQ, no order, no network. Inputs: exp147_ticket_legs.json (built by exp147_struct_build.py from Exp 130 caches: 694 settled
non-barred combos + 37 barred, real fills), exp43_cache (hourly S-5h..S-2h candles + settlements, Nov 6-30), data/real_kalshi_combos.jsonl,
research/market_scout/large_parlay/rounds_dataset.json (RFQ rounds, show-only: mostly barred Nov 29).
Declared before computing:
 * PCT_i = prod(leg asks at fill) / p_fill, p_fill = all-in (fee-inclusive) cost / max payout  => after-fee PCT (fee not re-applied).
 * leg h = sum(v)/sum(ask) over legs, v = settled value of our side (1/0, or Kalshi fair-price scalar).  Ex-fee leg haircut.
 * EV_hat_i = PCT_i * h_bin^{n_i} (independence; Exp 132 says same-game lift ~1.0-1.2, applied as sensitivity only).
 * Realized: wins, A/E = wins / sum p_fill, return = sum(pnl+stake)/sum(stake) - 1.
 * Clusters: night (ticket tests), game (leg tests). Bootstrap B=2000, seed 147. OOS = chronological halves of nights
   (EARLY / LATE); LATE half = IDEA-56 holdout line printed. Nov 28-29 barred: show-only.
 * LEAD rule: fee-adjusted EV (or r) point > breakeven AND 95% CI excludes breakeven in full sample AND in BOTH halves, n_days >= 14,
   and one-sided bootstrap p < 0.05 / m_struct (Bonferroni over this experiment's structural cells).
"""
import os, json, math, collections, glob, datetime as dt
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '../..'))
rng = np.random.default_rng(147); B = 2000
OUT = collections.OrderedDict(); M = {'n': 0}
def cell(): M['n'] += 1
D = json.load(open(os.path.join(H, 'exp147_ticket_legs.json')))
NB = [t for t in D if t['barred'] is False and t['legs']]
BAR = [t for t in D if t['barred'] and t['legs']]
def gkey(L):
    ev = L.get('event') or L['leg'].rsplit('-', 1)[0]
    p = ev.split('-'); return p[0][:6] + ':' + (p[1] if len(p) > 1 else p[0])
def series(L): return L['leg'].split('-')[0]
nights_all = sorted(set(t['night'] for t in NB)); half = nights_all[len(nights_all) // 2]
def period(n): return 'EARLY' if n < half else 'LATE'
def idea56(ts):
    ns = sorted(set(t['night'] for t in ts)); gs = set(gkey(L) for t in ts for L in t['legs'])
    return dict(date_min=ns[0] if ns else None, date_max=ns[-1] if ns else None, n_days=len(ns), n_games=len(gs), TOO_SHORT=len(ns) < 14)
def cboot(items, keyf, statf):
    """cluster bootstrap: items grouped by keyf; statf(list_of_items) -> float"""
    g = collections.defaultdict(list)
    for it in items: g[keyf(it)].append(it)
    ks = list(g); vals = []
    for _ in range(B):
        pick = rng.integers(0, len(ks), len(ks)); s = []
        for i in pick: s.extend(g[ks[i]])
        try: vals.append(statf(s))
        except ZeroDivisionError: pass
    vals = np.array([v for v in vals if v is not None and np.isfinite(v)])
    return vals
def ci(v): return [round(float(np.percentile(v, 2.5)), 4), round(float(np.percentile(v, 97.5)), 4)]
# ---------------------------------------------------------------- ANGLE 1: PCT vs leg count, EV_hat, realized
P = [t for t in NB if len(t['legs']) >= 2 and all(L['ask'] for L in t['legs']) and all(L['v'] is not None for L in t['legs'])]
for t in P:
    t['n'] = len(t['legs']); t['pa'] = math.prod(L['ask'] for L in t['legs']); t['pct'] = t['pa'] / t['p_fill']
BINS = [(2, 3), (4, 6), (7, 10), (11, 15), (16, 25), (26, 40), (41, 60), (61, 999)]
def binof(n):
    for a, b in BINS:
        if a <= n <= b: return f'{a}-{b}'
def h_of(ts):
    sv = sum(L['v'] for t in ts for L in t['legs']); sa = sum(L['ask'] for t in ts for L in t['legs']); return sv / sa
def ev_hat(ts):
    h = h_of(ts); return float(np.mean([t['pct'] * h ** t['n'] for t in ts]))
def gpct(ts): return float(math.exp(np.mean([math.log(t['pct']) for t in ts])))
def ret(ts): return sum(t['pnl'] + t['stake'] for t in ts) / sum(t['stake'] for t in ts)
A1 = collections.OrderedDict()
for a, b in BINS + [(2, 999)]:
    k = f'{a}-{b}' if b != 999 or a == 61 else 'ALL'
    if k == 'ALL': ts = P
    else: ts = [t for t in P if a <= t['n'] <= b]
    if len(ts) < 5: A1[k] = dict(n_tickets=len(ts), note='n<5, not computable'); continue
    row = dict(n_tickets=len(ts), mean_legs=round(float(np.mean([t['n'] for t in ts])), 1), **idea56(ts))
    row['pct_geo'] = round(gpct(ts), 4); row['pct_geo_ci'] = ci(cboot(ts, lambda t: t['night'], gpct))
    row['share_pct_ge_1'] = round(float(np.mean([t['pct'] >= 1 for t in ts])), 4)
    row['leg_h'] = round(h_of(ts), 4); row['leg_h_ci'] = ci(cboot(ts, lambda t: t['night'], h_of))
    bv = cboot(ts, lambda t: t['night'], ev_hat); cell()
    row['EV_hat'] = round(ev_hat(ts), 4); row['EV_hat_ci'] = ci(bv); row['p_EV_le_1'] = round(float(np.mean(bv <= 1)), 4)
    row['wins'] = sum(t['won'] for t in ts); row['exp_wins_fill'] = round(sum(t['p_fill'] for t in ts), 3)
    row['exp_wins_ask_h'] = round(sum(t['pa'] * row['leg_h'] ** t['n'] for t in ts), 3)
    row['realized_return'] = round(ret(ts) - 1, 4); row['realized_return_ci'] = [round(x - 1, 4) for x in ci(cboot(ts, lambda t: t['night'], ret))]
    for per in ('EARLY', 'LATE'):
        s = [t for t in ts if period(t['night']) == per]
        if len(s) >= 5:
            bb = cboot(s, lambda t: t['night'], ev_hat)
            row[per] = dict(n=len(s), **idea56(s), pct_geo=round(gpct(s), 4), EV_hat=round(ev_hat(s), 4), EV_hat_ci=ci(bb))
        else: row[per] = dict(n=len(s), note='n<5')
    A1[k] = row
# barred show-only
Pb = [t for t in BAR if len(t['legs']) >= 2 and all(L['ask'] for L in t['legs']) and all(L['v'] is not None for L in t['legs'])]
for t in Pb: t['n'] = len(t['legs']); t['pa'] = math.prod(L['ask'] for L in t['legs']); t['pct'] = t['pa'] / t['p_fill']
A1['BARRED_show_only'] = dict(n=len(Pb), **idea56(Pb), pct_geo=round(gpct(Pb), 4) if Pb else None, leg_h=round(h_of(Pb), 4) if Pb else None,
                              wins=sum(t['won'] for t in Pb)) if Pb else dict(n=0)
# PCT ~ n regression (log PCT = a + b n), night-cluster bootstrap; EV(n)=exp(a+bn)*h^n
def fit(ts):
    x = np.array([t['n'] for t in ts], float); y = np.array([math.log(t['pct']) for t in ts]); X = np.c_[np.ones_like(x), x]
    return np.linalg.lstsq(X, y, rcond=None)[0]
cf = fit(P); bcf = []
g = collections.defaultdict(list)
for t in P: g[t['night']].append(t)
ks = list(g)
for _ in range(B):
    s = [t for i in rng.integers(0, len(ks), len(ks)) for t in g[ks[i]]]
    bcf.append((*fit(s), h_of(s)))
bcf = np.array(bcf); hP = h_of(P)
curve = {}
for n in (2, 5, 10, 15, 20, 30, 40, 60):
    ev = math.exp(cf[0] + cf[1] * n) * hP ** n; evb = np.exp(bcf[:, 0] + bcf[:, 1] * n) * bcf[:, 2] ** n
    curve[n] = dict(PCT_fit=round(math.exp(cf[0] + cf[1] * n), 4), EV_per_dollar=round(ev, 4), EV_ci=ci(evb), note='n>' + str(max(t['n'] for t in P)) + ' is extrapolation' if n > 45 else '')
A1['PCT_curve_fit'] = dict(log_pct_intercept=round(float(cf[0]), 4), slope_per_leg=round(float(cf[1]), 5), slope_ci=ci(bcf[:, 1]), h=round(hP, 4), curve=curve,
                           max_legs_in_data=max(t['n'] for t in P))
# split vs one big ticket, at ask .90 legs, same stake $1
sp = {}
for (k, nleg) in ((1, 60), (3, 20), (2, 30), (4, 15)):
    e = curve[nleg]['EV_per_dollar']; mult_each = curve[nleg]['PCT_fit'] / 0.9 ** nleg  # payout per $ on each ticket
    sp[f'{k}x{nleg}'] = dict(EV_per_dollar=e, payout_per_ticket_if_hit=round(mult_each / k, 2), P_any_hit_approx=round(min(1, k * (e / mult_each)), 6))
A1['split_vs_one_big_at_ask_0.90'] = dict(table=sp, rule='At EQUAL target payout every ticket needs the same multiplier, so P(hit) per $ = EV(n)/multiplier: splitting into k tickets each paying the target needs ~k x the multiplier per ticket (more legs, lower EV) -> one ticket is better at equal payout; splitting only raises EV/$ by accepting a smaller payout.')
OUT['angle1_combo_vs_ask_product'] = A1
# leg order / count shopping
D94 = json.load(open(os.path.join(H, 'lpe_rfq_dataset.json')))
sets = collections.defaultdict(list)
for r in D94: sets[frozenset(map(tuple, r['legs']))].append(tuple(map(tuple, r['legs'])))
dup = [v for v in sets.values() if len(v) > 1]; diff_order = [v for v in dup if len(set(v)) > 1]
OUT['angle1_leg_order'] = dict(rfq_rounds=len(D94), identical_leg_sets_requoted=len(dup), of_which_different_order=len(diff_order),
                               verdict='not computable from recorded data' if not diff_order else 'see pairs')
# ---------------------------------------------------------------- ANGLE 2: does the combo price reflect same-game structure?
for t in P:
    gk = collections.Counter(gkey(L) for L in t['legs']); t['sg_frac'] = sum(c for c in gk.values() if c >= 2) / t['n']
    t['log_posted'] = -math.log(t['pa'])
def fit2(ts):
    X = np.array([[1, t['log_posted'], t['n'], t['sg_frac']] for t in ts], float); y = np.array([math.log(t['pct']) for t in ts])
    return np.linalg.lstsq(X, y, rcond=None)[0]
c2 = fit2(P); b2 = []
for _ in range(B):
    s = [t for i in rng.integers(0, len(ks), len(ks)) for t in g[ks[i]]]
    try: b2.append(fit2(s))
    except Exception: pass
b2 = np.array(b2); cell()
sg = [t for t in P if t['sg_frac'] >= 0.5]; cg = [t for t in P if t['sg_frac'] == 0]
A2 = dict(model='log PCT = a + b1 log_posted + b2 n_legs + b3 sg_frac', coef=dict(zip(['a', 'log_posted', 'n_legs', 'sg_frac'], [round(float(x), 4) for x in c2])),
          sg_frac_ci=ci(b2[:, 3]), PCT_ratio_allSG_vs_noSG=round(math.exp(c2[3]), 4), PCT_ratio_ci=[round(math.exp(x), 4) for x in ci(b2[:, 3])],
          n_tickets=len(P), **idea56(P), n_mostly_SG=len(sg), n_no_SG=len(cg),
          leg_h_mostly_SG=round(h_of(sg), 4), leg_h_no_SG=round(h_of(cg), 4),
          wins_mostly_SG=sum(t['won'] for t in sg), exp_fill_mostly_SG=round(sum(t['p_fill'] for t in sg), 3),
          wins_no_SG=sum(t['won'] for t in cg), exp_fill_no_SG=round(sum(t['p_fill'] for t in cg), 3))
for per in ('EARLY', 'LATE'):
    s = [t for t in P if period(t['night']) == per]
    if len(s) > 20:
        cc = fit2(s); A2[per] = dict(n=len(s), **idea56(s), sg_frac_coef=round(float(cc[3]), 4))
# realized all-hit lift for SG clusters inside these tickets (cluster of k>=2 same-game legs): sum(prod v) / sum(prod ask*h)
cl = []
for t in P:
    gk = collections.defaultdict(list)
    for L in t['legs']: gk[gkey(L)].append(L)
    for k_, Ls in gk.items():
        if len(Ls) >= 2: cl.append(dict(night=t['night'], game=k_, k=len(Ls), y=math.prod(L['v'] for L in Ls), e=math.prod(L['ask'] for L in Ls)))
def lift(s, h=hP): return sum(x['y'] for x in s) / sum(x['e'] * h ** x['k'] for x in s)
if cl:
    bl = cboot(cl, lambda x: x['game'], lift); cell()
    A2['sg_cluster_realized_lift'] = dict(n_clusters=len(cl), n_games=len(set(x['game'] for x in cl)), lift_vs_askxh=round(lift(cl), 4), ci=ci(bl),
                                          note='clusters repeat across tickets on the same night (same legs), so effective n is smaller than n_clusters')
MS = json.load(open(os.path.join(R, 'research/market_scout/large_parlay/rounds_dataset.json')))
msg = collections.defaultdict(list)
for r in MS:
    if r.get('pct') and r.get('sg') is not None: msg[('barred' if r['day'] in ('2026-11-28', '2026-11-29') else 'other') + '|' + ('sg>0' if r['sg'] < 1 else 'all_cross')].append(r['pct'])
A2['market_scout_rfq_rounds_show_only'] = {k: dict(n=len(v), median_pct=round(float(np.median(v)), 4)) for k, v in msg.items()}
OUT['angle2_samegame_pricing'] = A2
# ---------------------------------------------------------------- ANGLE 3: price drift S-5h -> S-2h (exp43 cache), chalk and all
C43 = os.path.join(H, 'exp43_cache'); snaps = json.load(open(os.path.join(C43, 'snapshots.json')))['snaps']
series_ = collections.defaultdict(list)
for f in glob.glob(os.path.join(C43, 'cb_*.json')):
    for tk, cs in json.load(open(f)).items(): series_[tk].extend(cs)
res = {}
for f in glob.glob(os.path.join(C43, 'mk_*.json')):
    for m in json.load(open(f)): res[m['ticker']] = m
rows3 = []
def ev_date(et):
    s = et.split('-')[1][:7]; return dt.date(2000 + int(s[:2]), ['JAN','FEB','MAR','APR','MAY','JUN','JUL','AUG','SEP','OCT','NOV','DEC'].index(s[2:5]) + 1, int(s[5:7]))
for tk, sn in snaps.items():
    m = res.get(tk)
    if not m or m.get('status') != 'finalized': continue
    T = sn['T']; cs = {c['ts']: c for c in series_.get(tk, [])}
    early = [c for ts, c in cs.items() if ts <= T - 2 * 3600]
    if not early: continue
    e = max(early, key=lambda c: c['ts']); l = sn['c']
    try: eb, ea, lb, la = (float(e['bid']), float(e['ask']), float(l['bid']), float(l['ask']))
    except Exception: continue
    if not (0 < eb <= ea < 1 and 0 < lb <= la < 1): continue
    if m['result'] in ('yes', 'no'): y = 1.0 if m['result'] == 'yes' else 0.0; binary = True
    elif m.get('settlement_value_dollars') is not None: y = float(m['settlement_value_dollars']); binary = False
    else: continue
    d = ev_date(m['event_ticker']); gm = m['event_ticker'].split('-')[1]
    for side, a_e, a_l, yy in (('yes', ea, la, y), ('no', 1 - eb, 1 - lb, 1 - y)):
        rows3.append(dict(day=str(d), gm=gm, side=side, ser=tk.split('-')[0], ae=a_e, al=a_l, y=yy, binary=binary,
                          re=yy - a_e - 0.07 * a_e * (1 - a_e), rl=yy - a_l - 0.07 * a_l * (1 - a_l)))
A3 = dict(source='exp43_cache hourly candles; early = last candle <= S-4h, late = S-2h (exp43 snapshot); outcome = settlement')
prim = [r for r in rows3 if r['day'] <= '2026-11-27']; barred3 = [r for r in rows3 if r['day'] in ('2026-11-28', '2026-11-29')]
d3 = sorted(set(r['day'] for r in prim)); half3 = d3[len(d3) // 2] if d3 else None
def i56(rs): ds = sorted(set(r['day'] for r in rs)); return dict(date_min=ds[0] if ds else None, date_max=ds[-1] if ds else None, n_days=len(ds), n_games=len(set(r['gm'] for r in rs)), TOO_SHORT=len(ds) < 14)
def mdiff(rs): return 100 * float(np.mean([r['re'] - r['rl'] for r in rs]))
def mdrift(rs): return 100 * float(np.mean([r['al'] - r['ae'] for r in rs]))
for name, filt in (('all_sides_late_ask_.05-.95', lambda r: 0.05 <= r['al'] <= 0.95), ('chalk_late_ask_.85-.99', lambda r: 0.85 <= r['al'] <= 0.99),
                   ('chalk_NO_.85-.99', lambda r: 0.85 <= r['al'] <= 0.99 and r['side'] == 'no'), ('coinflip_.40-.65', lambda r: 0.40 <= r['al'] <= 0.65)):
    rs = [r for r in prim if filt(r)]
    if not rs: continue
    bv = cboot(rs, lambda r: r['gm'], mdiff); cell()
    row = dict(n=len(rs), **i56(rs), drift_cents_late_minus_early=round(mdrift(rs), 3), early_minus_late_r_cents=round(mdiff(rs), 3), ci=ci(bv),
               r_late_cents=round(100 * float(np.mean([r['rl'] for r in rs])), 3), r_early_cents=round(100 * float(np.mean([r['re'] for r in rs])), 3))
    for per, f2 in (('EARLY', lambda r: r['day'] < half3), ('LATE', lambda r: r['day'] >= half3)):
        s = [r for r in rs if f2(r)]; row[per] = dict(n=len(s), **i56(s), early_minus_late=round(mdiff(s), 3), ci=ci(cboot(s, lambda r: r['gm'], mdiff)))
    bs = [r for r in barred3 if filt(r)]; row['BARRED_show_only'] = dict(n=len(bs), early_minus_late=round(mdiff(bs), 3) if bs else None)
    A3[name] = row
# momentum: at late price, do sides whose ask rose >= 2c beat sides whose ask fell >= 2c? (selection rule, chalk .85-.99)
for name, lo, hi in (('momentum_chalk_.85-.99', 0.85, 0.99), ('momentum_.40-.85', 0.40, 0.85)):
    up = [r for r in prim if lo <= r['al'] <= hi and r['al'] - r['ae'] >= 0.02]; dn = [r for r in prim if lo <= r['al'] <= hi and r['al'] - r['ae'] <= -0.02]
    fl = [r for r in prim if lo <= r['al'] <= hi and abs(r['al'] - r['ae']) < 0.02]
    def mr(rs): return 100 * float(np.mean([r['rl'] for r in rs]))
    row = {}
    for k, s in (('rose', up), ('fell', dn), ('flat', fl)):
        if len(s) >= 30: cell(); row[k] = dict(n=len(s), **i56(s), r_late_cents=round(mr(s), 3), ci=ci(cboot(s, lambda r: r['gm'], mr)))
    for per, f2 in (('EARLY', lambda r: r['day'] < half3), ('LATE', lambda r: r['day'] >= half3)):
        for k, s in (('rose', up), ('fell', dn)):
            ss = [r for r in s if f2(r)]
            if len(ss) >= 30: row[f'{k}_{per}'] = dict(n=len(ss), r_late_cents=round(mr(ss), 3), ci=ci(cboot(ss, lambda r: r['gm'], mr)))
    A3[name] = row
A3['combo_repricing_after_leg_moves'] = 'not computable from recorded data: no RFQ round re-quotes the identical leg set after a recorded leg move (see angle1_leg_order), and Exp 131 forward snaps start Dec 2 with no grades yet'
OUT['angle3_drift'] = A3
# ---------------------------------------------------------------- ANGLE 4: in-game legs (quote lag)
lg = []
for t in NB:
    if not t.get('first_fill_ts'): continue
    for L in t['legs']:
        if L['ask'] is None or L['v'] is None or not L.get('exp'): continue
        hrs = (dt.datetime.fromisoformat(L['exp'].replace('Z', '+00:00')).timestamp() - t['first_fill_ts']) / 3600
        lg.append(dict(night=t['night'], game=gkey(L), hrs=hrs, ask=L['ask'], v=L['v'], ticket=t['ticker'], jsonl_in_game=t['jsonl_in_game']))
def hl(s): return sum(x['v'] for x in s) / sum(x['ask'] for x in s)
A4 = dict(proxy='hours from first buy fill to the leg expected_expiration_time (~start + 2.5-3 h for NBA; Exp 130). <=1.5 h => game very likely already started; jsonl in_game flag also shown. Legs deduplicated? no (same leg on several tickets counts each time; game-clustered CI).')
for name, f in (('likely_in_game_hrs<=1.5', lambda x: x['hrs'] <= 1.5), ('borderline_1.5-3', lambda x: 1.5 < x['hrs'] <= 3), ('pregame_>3', lambda x: x['hrs'] > 3), ('jsonl_flag_in_game', lambda x: x['jsonl_in_game'])):
    s = [x for x in lg if f(x)]
    if len(s) < 10: A4[name] = dict(n=len(s), note='too few'); continue
    bv = cboot(s, lambda x: x['game'], hl); cell()
    ns = sorted(set(x['night'] for x in s))
    A4[name] = dict(n_legs=len(s), n_tickets=len(set(x['ticket'] for x in s)), n_games=len(set(x['game'] for x in s)), date_min=ns[0], date_max=ns[-1], n_days=len(ns), TOO_SHORT=len(ns) < 14,
                    leg_h=round(hl(s), 4), ci=ci(bv), mean_ask=round(float(np.mean([x['ask'] for x in s])), 4),
                    p_h_le_1=round(float(np.mean(bv <= 1)), 4))
    for per in ('EARLY', 'LATE'):
        ss = [x for x in s if period(x['night']) == per]
        if len(ss) >= 10: A4[name][per] = dict(n=len(ss), n_days=len(set(x['night'] for x in ss)), leg_h=round(hl(ss), 4), ci=ci(cboot(ss, lambda x: x['game'], hl)))
OUT['angle4_in_game'] = A4
# ---------------------------------------------------------------- ANGLE 5: DNP / scalar settlement
G = [r for r in __import__('csv').DictReader(open(os.path.join(C43, 'graded_sides.csv')))]
for r in G: r['a'] = float(r['a']); r['y'] = float(r['y']); r['binary'] = r['binary'] == 'True'
A5 = collections.OrderedDict(source_k='exp43 graded sides (asks .90-.99 at S-2h, NBA+NHL props, Nov 6-30, scalar = fair-price DNP settlement)')
gp = [r for r in G if r['day'] <= '2026-11-27']
def i56g(rs): ds = sorted(set(r['day'] for r in rs)); return dict(date_min=ds[0], date_max=ds[-1], n_days=len(ds), n_games=len(set(r['gm'] for r in rs)))
A5['overall'] = dict(n=len(gp), **i56g(gp), scalar_share=round(float(np.mean([not r['binary'] for r in gp])), 4))
fam = collections.defaultdict(list)
for r in gp: fam[(r['series'], r['side'])].append(r)
A5['scalar_share_by_family_side'] = {f'{a}|{b}': dict(n=len(v), scalar=sum(not r['binary'] for r in v), share=round(float(np.mean([not r['binary'] for r in v])), 4)) for (a, b), v in sorted(fam.items()) if len(v) >= 50}
sc = [r for r in gp if not r['binary']]; bi = [r for r in gp if r['binary']]
def vr(rs): return float(np.sum([r['y'] for r in rs]) / np.sum([r['a'] for r in rs]))
for name, s in (('scalar_legs', sc), ('binary_legs', bi), ('scalar_NO', [r for r in sc if r['side'] == 'no']), ('scalar_YES', [r for r in sc if r['side'] == 'yes'])):
    if len(s) < 10: A5[name] = dict(n=len(s)); continue
    cell(); bv = cboot(s, lambda r: r['gm'], vr)
    A5[name] = dict(n=len(s), **i56g(s), value_over_ask=round(vr(s), 4), ci=ci(bv), mean_ask=round(float(np.mean([r['a'] for r in s])), 4),
                    mean_value=round(float(np.mean([r['y'] for r in s])), 4))
# what does DNP risk do to a .90+ NO leg's expected value? compare per-$ value: scalar vs binary NO legs
A5['interpretation_inputs'] = dict(scalar_NO_value_over_ask=A5.get('scalar_NO', {}).get('value_over_ask'), binary_NO_value_over_ask=round(vr([r for r in bi if r['side'] == 'no']), 4))
# ticket book legs (all prices, Feb-Nov 2026 real fills)
tl = [dict(night=t['night'], ser=series(L), side=L['side'], ask=L['ask'], v=L['v'], res=L['res'], game=gkey(L)) for t in NB for L in t['legs'] if L['ask'] and L['v'] is not None]
sct = [x for x in tl if x['res'] == 'scalar']
A5['ticket_book_legs'] = dict(n_legs=len(tl), scalar=len(sct), share=round(len(sct) / len(tl), 4),
                              scalar_value_over_ask=round(sum(x['v'] for x in sct) / sum(x['ask'] for x in sct), 4) if sct else None,
                              scalar_by_series=dict(collections.Counter(x['ser'] for x in sct).most_common(10)),
                              tickets_with_scalar_leg=sum(1 for t in NB if any(L['res'] == 'scalar' for L in t['legs'])),
                              combo_settled_scalar=sum(1 for t in NB if t['combo_result'] == 'scalar'))
OUT['angle5_dnp'] = A5
# ---------------------------------------------------------------- ANGLE 6: fee schedule
jr = [json.loads(l) for l in open(os.path.join(R, 'data/real_kalshi_combos.jsonl')) if l.strip()]
nl = {t['ticker']: len(t['legs']) for t in D}
fe = []
for r in jr:
    tk = r.get('market_ticker') or r.get('ticker')
    if r.get('fees') is not None and r.get('cost') and r.get('contracts') and 'event' not in r:
        P_ = r['cost'] / r['contracts']
        fe.append(dict(n=nl.get(tk), P=P_, fee_share=r['fees'] / r['cost'], formula=0.07 * (1 - P_)))
fe = [x for x in fe if 0 < x['P'] < 1]
A6 = dict(n_orders_with_fee=len(fe), mean_fee_share_of_premium=round(float(np.mean([x['fee_share'] for x in fe])), 4),
          mean_formula_0p07_1mP=round(float(np.mean([x['formula'] for x in fe])), 4),
          median_ratio_actual_over_formula=round(float(np.median([x['fee_share'] / x['formula'] for x in fe if x['formula'] > 0])), 4))
byn = collections.defaultdict(list)
for x in fe:
    if x['n']: byn[binof(x['n']) or '1'].append(x)
A6['fee_share_by_legs'] = {k: dict(n=len(v), fee_share=round(float(np.mean([x['fee_share'] for x in v])), 4)) for k, v in sorted(byn.items())}
tab = {}
for a in (0.55, 0.70, 0.80, 0.85, 0.90, 0.93, 0.96):
    row = {}
    for n in (15, 20, 30, 40, 60):
        Pc = a ** n; combo_fee = math.log(1 + 0.07 * (1 - Pc)); perleg_fee = n * math.log(1 + 0.07 * (1 - a)); lm = n * math.log(1 / a)
        row[n] = dict(mult=round(1 / Pc, 1), combo_fee_per_logmult=round(combo_fee / lm, 5), perleg_fee_per_logmult=round(perleg_fee / lm, 5),
                      leg_haircut_per_logmult_h09841=round(n * math.log(1 / 0.9841) / lm, 4))
    tab[a] = row
A6['cost_per_log_multiplier'] = tab
A6['note'] = ('Combo fee is charged once on the combo price P: all-in = P(1+0.07(1-P)), so its cost per unit of log-payout is ln(1+0.07(1-P))/ln(1/P), '
              'which FALLS as the multiplier rises (<=0.07/ln(mult)). Per-leg r tables that subtract 0.07a(1-a) on every leg overstate the fee '
              'cost of a long combo; the binding cost is the ex-fee leg haircut h and the maker PCT, not the fee.')
OUT['angle6_fee'] = A6
OUT['m_struct_cells_this_exp'] = M['n']; OUT['bonferroni_alpha'] = round(0.05 / M['n'], 6)
OUT['periods'] = dict(nights=len(nights_all), first=nights_all[0], last=nights_all[-1], late_half_starts=half, drift_half_starts=half3)
json.dump(OUT, open(os.path.join(H, 'exp147_struct_results.json'), 'w'), indent=1, default=str)
print(json.dumps(OUT, indent=1, default=str))
