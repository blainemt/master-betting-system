#!/usr/bin/env python3
"""Exp 225 (IDEA-295): dose-response check on Scout #236 (Kalshi leg price drift vs outcome). Spec: exp225_SPEC_idea295.md (hash in exp225_SHA256.txt). PAPER, read-only.
Reads research/forward_tracker/log.jsonl and results.jsonl read-only; public unauthenticated GET /markets/{ticker} for unsettled tickers (cache pools/results_public_cache.jsonl).
Writes only exp225_* files.
  python3 exp225_drift_dose.py retro                      Dec 3-8 retro -> exp225_results.json / exp225_results.md
  python3 exp225_drift_dose.py freeze --date YYYY-MM-DD   append-only forward rows (early + late quote, drift bin) for legs dated D -> exp225_forward/frozen.jsonl
  python3 exp225_drift_dose.py score                      grade settled frozen rows -> per-bin table, slope, V-295a/b; state row to exp225_forward/score_log.jsonl
"""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp217_lib as L, exp218_lib as M, exp221_forward as F
ROOT = L.ROOT; FWD = os.path.join(H, 'exp225_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl')
BOOT = 2000; SEED = 20261209; WMAX = 0.06; RETRO = ('2026-12-03', '2026-12-08'); FWD_START = '2026-12-09'
BINS = {1: 'd<=-6', 2: '-6<d<=-4', 3: '-4<d<=-2', 4: 'flat -2<d<+2', 5: '+2<=d<+4', 6: '+4<=d<+6', 7: 'd>=+6'}
def ep(s): return datetime.datetime.fromisoformat(s).timestamp()
def iso(x): return datetime.datetime.fromtimestamp(x, F.PT).isoformat(timespec='seconds')
def e_leg(y, a): return y - a - 0.07 * a * (1 - a)
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def binof(d):
    d = round(d, 6)
    if d <= -6: return 1
    if d <= -4: return 2
    if d <= -2: return 3
    if d < 2: return 4
    if d < 4: return 5
    if d < 6: return 6
    return 7
# ---------------- legs from the tracker (rules identical to scout236) ----------------
def build_legs():
    E = {}; Lt = {}; nrows = 0
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if not l.strip(): continue
        try: r = json.loads(l)
        except Exception: continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or not r.get('tip') or not r.get('logged_at') or r.get('side') not in ('yes', 'no'): continue
        lead = (ep(r['tip']) - ep(r['logged_at'])) / 3600.0
        if lead <= 0: continue
        nrows += 1; k = (r['ticker'], r['side'])
        q = dict(lead=lead, ask=float(a), bid=float(b), logged=r['logged_at'], tip=r['tip'], sport=r.get('sport'), market=r.get('market'), inj=r.get('injury', 'NOFIELD'))
        if lead >= 8 and (k not in E or lead > E[k]['lead']): E[k] = q
        if lead <= 3 and (k not in Lt or lead < Lt[k]['lead']): Lt[k] = q
    return E, Lt, nrows
def mk_leg(k, e, l):
    if e is None or l is None: return None
    if not (e['bid'] > 0 and l['bid'] > 0 and e['ask'] - e['bid'] <= WMAX + 1e-9 and l['ask'] - l['bid'] <= WMAX + 1e-9): return None
    em = (e['ask'] + e['bid']) / 2; lm = (l['ask'] + l['bid']) / 2; d = 100 * (lm - em)
    return dict(ticker=k[0], side=k[1], game=M.gk(k[0]), legdate=L.tkdate(k[0]), sport=l['sport'], market=l['market'], tip=l['tip'], early=e, late=l, early_mid=em, late_mid=lm, drift_c=round(d, 6), bin=binof(d), late_ask=l['ask'],
                inj_tag=inj_tag(e['inj'], l['inj']))
def inj_tag(ei, li):
    if ei == 'NOFIELD' or li == 'NOFIELD': return 'no_data'
    ok = lambda s: s is None or s == 'Not listed'
    if (not ok(li)) or (str(ei) != str(li)): return 'tagged'
    return 'untagged'
def all_legs():
    E, Lt, nrows = build_legs(); legs = []
    for k in E:
        g = mk_leg(k, E[k], Lt.get(k))
        if g: legs.append(g)
    return legs, dict(n_rows_used=nrows, n_unique_legs_early=len(E), n_unique_legs_late=len(Lt), n_legs_both_quotes_narrow=len(legs))
# ---------------- stats ----------------
def pp(x): return None if x is None else round(100 * float(x), 2)
def gidx(games):
    ug, gi = np.unique(np.asarray(games), return_inverse=True); return ug, gi
def boot_mean(v, games, seed=SEED):
    v = np.asarray(v, float); ug, gi = gidx(games); G = len(ug); S = np.bincount(gi, weights=v, minlength=G); N = np.bincount(gi, minlength=G).astype(float)
    rng = np.random.default_rng(seed); ii = rng.integers(0, G, (BOOT, G)); n = N[ii].sum(1); bs = S[ii].sum(1) / np.where(n > 0, n, np.nan)
    return float(v.mean()), [float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5))]
def boot_diff(va, ga, vb, gb, seed=SEED):
    ug = sorted(set(ga) | set(gb)); ix = {g: i for i, g in enumerate(ug)}; G = len(ug); Sa = np.zeros(G); Na = np.zeros(G); Sb = np.zeros(G); Nb = np.zeros(G)
    for v, g in zip(va, ga): Sa[ix[g]] += v; Na[ix[g]] += 1
    for v, g in zip(vb, gb): Sb[ix[g]] += v; Nb[ix[g]] += 1
    rng = np.random.default_rng(seed); ii = rng.integers(0, G, (BOOT, G)); na = Na[ii].sum(1); nb = Nb[ii].sum(1); ok = (na > 0) & (nb > 0)
    bs = (Sa[ii].sum(1)[ok] / na[ok]) - (Sb[ii].sum(1)[ok] / nb[ok])
    return float(np.mean(va) - np.mean(vb)), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
def slope_boot(x, y, games, seed=SEED):
    x = np.asarray(x, float); y = np.asarray(y, float); ug, gi = gidx(games); G = len(ug)
    agg = [np.bincount(gi, weights=w, minlength=G) for w in (x, y, x * x, x * y)]; N = np.bincount(gi, minlength=G).astype(float); Sx, Sy, Sxx, Sxy = agg
    def sl(Sx, Sy, Sxx, Sxy, N):
        den = N * Sxx - Sx ** 2; return np.where(np.abs(den) > 1e-12, (N * Sxy - Sx * Sy) / np.where(np.abs(den) > 1e-12, den, 1), np.nan)
    pt = float(sl(Sx.sum(), Sy.sum(), Sxx.sum(), Sxy.sum(), N.sum())); rng = np.random.default_rng(seed); ii = rng.integers(0, G, (BOOT, G))
    bs = sl(Sx[ii].sum(1), Sy[ii].sum(1), Sxx[ii].sum(1), Sxy[ii].sum(1), N[ii].sum(1))
    return pt, [float(np.nanpercentile(bs, 2.5)), float(np.nanpercentile(bs, 97.5))], float(np.nanmean(bs <= 0))
def spearman(xs, ys):
    if len(xs) < 3: return None
    rx = np.argsort(np.argsort(xs)); ry = np.argsort(np.argsort(ys)); return round(float(np.corrcoef(rx, ry)[0, 1]), 3)
def cell(items):
    """items: dicts with y, ask, mid, game, legdate, e (fee-adj at ask)"""
    if not items: return dict(n=0)
    g = [x['game'] for x in items]; d = [x['legdate'] for x in items]; e = [x['e'] for x in items]; em = [x['y'] - x['mid'] for x in items]
    m1, c1 = boot_mean(e, g); m2, c2 = boot_mean(em, g)
    return dict(n=len(items), n_games=len(set(g)), date_min=min(d), date_max=max(d), n_days=len(set(d)), flag='TOO SHORT (n_days<14)' if len(set(d)) < 14 else 'ok',
                hit=round(float(np.mean([x['y'] for x in items])), 4), late_mid=round(float(np.mean([x['mid'] for x in items])), 4), late_ask=round(float(np.mean([x['ask'] for x in items])), 4),
                e_ask_c=pp(m1), e_ask_CI95_game_c=[pp(c1[0]), pp(c1[1])], e_vs_mid_pp=pp(m2), e_vs_mid_CI95_game_pp=[pp(c2[0]), pp(c2[1])])
def to_items(legs, ym):
    out = []
    for g in legs:
        y = ym(g['ticker'], g['side'])
        if y is None: continue
        a = g['late_ask']; out.append(dict(y=y, ask=a, mid=g['late_mid'], e=e_leg(y, a), game=g['game'], legdate=g['legdate'], drift=g['drift_c'], bin=g['bin'], sport=g['sport'], market=g['market'], inj=g['inj_tag'], ticker=g['ticker'], side=g['side']))
    return out
def analysis(items, label=''):
    """full dose-response block on items (already filtered to the late-ask band)."""
    R = dict(label=label, all=cell(items), bins={}); bm = {}
    for b in range(1, 8):
        c = [x for x in items if x['bin'] == b]; R['bins'][f'B{b} {BINS[b]}'] = cell(c)
        if len(c) >= 5: bm[b] = float(np.mean([x['e'] for x in c]))
    pools = {'fade4+ (B1+B2)': [x for x in items if x['bin'] in (1, 2)], 'fade2-4 (B3)': [x for x in items if x['bin'] == 3], 'flat (B4)': [x for x in items if x['bin'] == 4], 'steam4+ (B6+B7)': [x for x in items if x['bin'] in (6, 7)]}
    R['pooled'] = {k: cell(v) for k, v in pools.items()}
    if len(items) >= 20:
        x = np.clip([i['drift'] for i in items], -10, 10); g = [i['game'] for i in items]
        pt, ci, pneg = slope_boot(x, [100 * i['e'] for i in items], g); pt2, ci2, _ = slope_boot(x, [100 * (i['y'] - i['mid']) for i in items], g)
        R['slope_e_ask_c_per_c'] = dict(slope=round(pt, 4), CI95_game=[round(ci[0], 4), round(ci[1], 4)], p_boot_slope_ge0=round(pneg, 4)); R['slope_e_vs_mid_pp_per_c'] = dict(slope=round(pt2, 4), CI95_game=[round(ci2[0], 4), round(ci2[1], 4)])
        R['spearman_bin_order_vs_bin_e'] = spearman(sorted(bm), [bm[b] for b in sorted(bm)])
        eF, e3, e4 = pools['fade4+ (B1+B2)'], pools['fade2-4 (B3)'], pools['flat (B4)']
        pe = lambda p: float(np.mean([x['e'] for x in p])) if p else None; f4, f3, f0 = pe(eF), pe(e3), pe(e4)
        R['ordering'] = dict(e_flat_c=pp(f0), e_fade2_4_c=pp(f3), e_fade4plus_c=pp(f4), holds=(None not in (f0, f3, f4)) and f0 < f3 < f4)
        if e3 and e4:
            dd, dc = boot_diff([x['e'] for x in e3], [x['game'] for x in e3], [x['e'] for x in e4], [x['game'] for x in e4]); R['B3_minus_flat_c'] = dict(diff=pp(dd), CI95_game=[pp(dc[0]), pp(dc[1])], exp156_prior='-0.85c [-2.47, +0.74] (2c fallers vs flat; not like-for-like: different window and price band)')
        if eF and e4:
            dd, dc = boot_diff([x['e'] for x in eF], [x['game'] for x in eF], [x['e'] for x in e4], [x['game'] for x in e4]); R['fade4plus_minus_flat_c'] = dict(diff=pp(dd), CI95_game=[pp(dc[0]), pp(dc[1])])
        s = R['slope_e_ask_c_per_c']; ordr = R['ordering']['holds']
        if s['CI95_game'][1] < 0 and ordr: v = 'PASS'
        elif s['slope'] >= 0 or not ordr: v = 'NOT SUPPORTED'
        else: v = 'INCONCLUSIVE'
        fe = R['pooled']['fade4+ (B1+B2)']; R['verdict_rule'] = v; R['faded_bin_e_gt0_at_ask'] = bool(fe.get('n') and fe['e_ask_c'] > 0 and fe['e_ask_CI95_game_c'][0] > 0)
    return R
def v295a(items, kept_lo=0.80):
    pool = [x for x in items if x['ask'] >= kept_lo]; rem = [x for x in pool if x['drift'] >= 4]; kept = [x for x in pool if x['drift'] < 4]
    out = dict(removed=cell(rem), kept=cell(kept))
    if rem and kept:
        dd, dc = boot_diff([x['e'] for x in rem], [x['game'] for x in rem], [x['e'] for x in kept], [x['game'] for x in kept]); out['removed_minus_kept_c'] = dict(diff=pp(dd), CI95_game=[pp(dc[0]), pp(dc[1])])
        out['supported'] = bool(out['removed']['e_ask_CI95_game_c'][1] < 0 and out['removed']['e_ask_c'] < out['kept']['e_ask_c'])
    return out
# ---------------- results ----------------
def settle(legs, upto=None):
    res, cp = F.results(); now = datetime.datetime.now(F.PT).timestamp()
    need = sorted({g['ticker'] for g in legs if ep(g['tip']) < now} - set(res)); F.settle_public(need, res, cp)
    return (lambda tk, s: None if tk not in res else (1.0 if res[tk] == s else 0.0)), len(need)
def num(x): return None if x is None else x
# ---------------- retro ----------------
def scout236_check(legs, stats, ym):
    """recompute scout236 definition (all settled, no date window) to answer: row overcount? clustering design effect?"""
    its = to_items(legs, ym); rep = dict(unique_legs_with_both_quotes=len(legs), settled=len(its), log_rows_used=stats['n_rows_used'], rows_per_unique_early_leg=round(stats['n_rows_used'] / max(1, stats['n_unique_legs_early']), 2))
    for name, lo, f in (('faded<=-4 ask>=0.70', 0.70, lambda x: x['drift'] <= -4), ('steamed>=+4 ask>=0.70', 0.70, lambda x: x['drift'] >= 4), ('faded<=-4 all asks', 0.0, lambda x: x['drift'] <= -4)):
        v = [x for x in its if f(x) and lo <= x['ask'] < 0.99]
        if len(v) < 5: continue
        d = np.array([x['y'] - x['mid'] for x in v]); se_iid = float(np.sqrt(np.mean([x['y'] for x in v]) * (1 - np.mean([x['y'] for x in v])) / len(v))); m, c = boot_mean(d, [x['game'] for x in v]); se_g = (c[1] - c[0]) / 3.92
        tk = collections.Counter(x['ticker'] for x in v)
        rep[name] = dict(n=len(v), n_games=len(set(x['game'] for x in v)), legs_per_game=round(len(v) / len(set(x['game'] for x in v)), 2), hit_minus_mid_pp=pp(m), se_iid_pp=pp(se_iid), se_game_clustered_pp=pp(se_g), design_effect_se_ratio=round(se_g / se_iid, 2),
                         CI95_game_pp=[pp(c[0]), pp(c[1])], tickers_with_both_sides=sum(1 for t in tk if tk[t] > 1), n_dates=len(set(x['legdate'] for x in v)), date_min=min(x['legdate'] for x in v), date_max=max(x['legdate'] for x in v))
    return rep
def retro():
    legs, stats = all_legs(); win = [g for g in legs if RETRO[0] <= g['legdate'] <= RETRO[1]]; ym, nget = settle(legs)
    out = dict(spec='exp225_SPEC_idea295.md', run_at=F.now_pt(), window=RETRO, tracker_stats=stats, n_legs_in_window_before_settle_filter=len(win), public_GET_needed=nget)
    its = to_items(win, ym); out['n_settled_window_legs_all_asks'] = len(its)
    out['leg_dedupe_check'] = scout236_check(legs, stats, ym)
    P = [x for x in its if 0.70 <= x['ask'] < 0.99]; out['PRIMARY_late_ask_0.70'] = analysis(P, 'late ask [0.70,0.99), Dec 3-8')
    out['context_all_late_asks'] = analysis([x for x in its if x['ask'] < 0.99], 'late ask <0.99 (context)')
    out['early_lead_h_mean_primary'] = round(float(np.mean([g['early']['lead'] for g in win if 0.70 <= g['late_ask'] < 0.99])), 1)
    out['mix_by_bin_sport_market'] = {f'B{b}': dict(collections.Counter(f"{x['sport']}/{x['market']}" for x in P if x['bin'] == b)) for b in range(1, 8)}
    out['injury_split_fade4plus'] = {t: cell([x for x in P if x['bin'] in (1, 2) and x['inj'] == t]) for t in ('tagged', 'untagged', 'no_data')}
    out['injury_split_all_bins_counts'] = {t: sum(1 for x in P if x['inj'] == t) for t in ('tagged', 'untagged', 'no_data')}
    out['injury_split_fade4plus_player_props_only_vs_team'] = {'player_props': cell([x for x in P if x['bin'] in (1, 2) and x['inj'] != 'no_data']), 'team_markets': cell([x for x in P if x['bin'] in (1, 2) and x['inj'] == 'no_data'])}
    out['V295a_veto_steam_ask0.80'] = v295a(P)
    nh = [x for x in P if x['sport'] == 'nhl' and x['market'] == 'player_points']; out['V295b_nhl_points'] = analysis(nh, 'NHL player_points, late ask [0.70,0.99)'); out['V295b_nhl_points']['n_legs'] = len(nh)
    json.dump(out, open(os.path.join(H, 'exp225_results.json'), 'w'), indent=1, default=float); write_md(out); print(json.dumps(out, indent=1, default=float)[:6000])
def row(label, c):
    if not c.get('n'): return f'| {label} | 0 | | | | | | | |'
    return f"| {label} | {c['n']} | {c['n_games']} | {c['hit']*100:.1f}% | {c['late_mid']*100:.1f} | {c['late_ask']*100:.1f} | {c['e_ask_c']:+.2f} [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}] | {c['e_vs_mid_pp']:+.2f} [{c['e_vs_mid_CI95_game_pp'][0]:+.2f}, {c['e_vs_mid_CI95_game_pp'][1]:+.2f}] |"
HDR = '| bin | n | games | hit | late mid c | late ask c | e at ask after fees, c [95% game CI] | e vs mid, pp [95% game CI] |\n|---|---|---|---|---|---|---|---|'
def block_md(R):
    a = R['all']; s = [f"### {R['label']}", f"date_min {a.get('date_min')}, date_max {a.get('date_max')}, n_days {a.get('n_days')}, n {a.get('n')}, n_games {a.get('n_games')} -> {a.get('flag')}", '', HDR]
    for k, c in R['bins'].items(): s.append(row(k, c))
    for k, c in R['pooled'].items(): s.append(row('POOL ' + k, c))
    s.append(row('ALL', a))
    if 'slope_e_ask_c_per_c' in R:
        sl = R['slope_e_ask_c_per_c']; s += ['', f"Slope (OLS e cents per 1c of drift, drift clipped +-10c, game-bootstrap CI): {sl['slope']:+.4f} [{sl['CI95_game'][0]:+.4f}, {sl['CI95_game'][1]:+.4f}]; slope vs mid (pp per c): {R['slope_e_vs_mid_pp_per_c']['slope']:+.4f} [{R['slope_e_vs_mid_pp_per_c']['CI95_game'][0]:+.4f}, {R['slope_e_vs_mid_pp_per_c']['CI95_game'][1]:+.4f}]; Spearman bins {R['spearman_bin_order_vs_bin_e']}",
              f"Ordering flat < fade2-4 < fade4+: {R['ordering']}", f"B3 minus flat (c): {R.get('B3_minus_flat_c')}", f"fade4+ minus flat (c): {R.get('fade4plus_minus_flat_c')}", f"**Verdict rule: {R['verdict_rule']}** (n_days {a.get('n_days')}: TOO SHORT); faded bin e>0 with CI lower>0 at ask: {R['faded_bin_e_gt0_at_ask']}"]
    return '\n'.join(s)
def write_md(o):
    t = [f"# Exp 225 results (IDEA-295, dose-response on Scout #236), run {o['run_at']}", f"Spec exp225_SPEC_idea295.md (hash in exp225_SHA256.txt). Paper only. Window {o['window']}, settled legs only. Barred Nov 28-29: no tracker data exists there.", '',
         f"Tracker: {o['tracker_stats']}; settled window legs (all late asks) {o['n_settled_window_legs_all_asks']}", '', '## #236 dedupe / clustering check (scout236 definition, all settled)', '```', json.dumps(o['leg_dedupe_check'], indent=1), '```', '', '## PRIMARY', block_md(o['PRIMARY_late_ask_0.70']), '',
         '## Injury tag (fade 4c+ legs, late ask >=0.70)', '```', json.dumps(o['injury_split_fade4plus'], indent=1), json.dumps(o['injury_split_fade4plus_player_props_only_vs_team'], indent=1), '```', '', '## V-295a', '```', json.dumps(o['V295a_veto_steam_ask0.80'], indent=1), '```', '', '## V-295b NHL points', block_md(o['V295b_nhl_points']), '', '## Context: all late asks', block_md(o['context_all_late_asks']), '', '## Mix by bin', '```', json.dumps(o['mix_by_bin_sport_market'], indent=1), '```']
    open(os.path.join(H, 'exp225_results.md'), 'w').write('\n'.join(t) + '\n')
# ---------------- forward ----------------
def qpub(q): return dict(logged=q['logged'], lead_h=round(q['lead'], 3), ask=q['ask'], bid=q['bid'], injury=q['inj'])
def load_frozen():
    ents = {}
    if os.path.exists(FROZEN):
        for l in open(FROZEN):
            if l.strip(): j = json.loads(l); ents[(j['ticker'], j['side'])] = j
    return ents
def freeze(date):
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT); nowe = now.timestamp(); E, Lt, _ = build_legs(); done = load_frozen(); new = []; skipped_tipped = 0
    for k in sorted(E):
        if L.tkdate(k[0]) != date: continue
        e = E[k]; l = Lt.get(k)
        if not (e['bid'] > 0 and e['ask'] - e['bid'] <= WMAX + 1e-9): continue
        if ep(e['tip']) <= nowe: skipped_tipped += k not in done; continue
        if l is not None and not (l['bid'] > 0 and l['ask'] - l['bid'] <= WMAX + 1e-9): l = None
        prev = done.get(k); lkey = None if l is None else l['logged']
        if prev is not None and (prev.get('late') or {}).get('logged') == lkey: continue
        if prev is not None and l is None: continue
        g = mk_leg(k, e, l) if l else None
        ent = dict(ticker=k[0], side=k[1], game=M.gk(k[0]), legdate=date, tip=e['tip'], sport=e['sport'], market=e['market'], early=qpub(e), late=qpub(l) if l else None, drift_c=g['drift_c'] if g else None, bin=g['bin'] if g else None, inj_tag=g['inj_tag'] if g else None,
                   ask_ge_070=bool(l and 0.70 <= l['ask'] < 0.99), ask_ge_080=bool(l and 0.80 <= l['ask'] < 0.99), frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new.append(ent)
    with open(FROZEN, 'a') as fh:
        for e in new: fh.write(json.dumps(e, default=float) + '\n')
    row_ = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new_entries=len(new), n_new_with_late=sum(1 for e in new if e['late']), n_new_pooled_fade_ask70=sum(1 for e in new if e['ask_ge_070'] and e['bin'] in (1, 2)), n_tipped_not_frozen=skipped_tipped,
                frozen_file_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row_) + '\n'); print(json.dumps(row_, indent=1))
def score():
    os.makedirs(FWD, exist_ok=True); ents = list(load_frozen().values()); now = datetime.datetime.now(F.PT).timestamp()
    legs = [dict(ticker=e['ticker'], side=e['side'], tip=e['tip']) for e in ents if e['late'] and ep(e['tip']) < now and e['legdate'] >= FWD_START]; ym, nget = settle(legs)
    items = []
    for e in ents:
        if not (e['late'] and e['ask_ge_070'] and e['legdate'] >= FWD_START and ep(e['tip']) < now): continue
        y = ym(e['ticker'], e['side'])
        if y is None: continue
        a = e['late']['ask']; m = (e['late']['ask'] + e['late']['bid']) / 2
        items.append(dict(y=y, ask=a, mid=m, e=e_leg(y, a), game=e['game'], legdate=e['legdate'], drift=e['drift_c'], bin=e['bin'], sport=e['sport'], market=e['market'], inj=e['inj_tag'], ticker=e['ticker'], side=e['side']))
    row_ = dict(ts=F.now_pt(), cmd='score', n_frozen_legs=len(ents), n_frozen_with_late=sum(1 for e in ents if e['late']), n_settled_ask70=len(items), public_GET_needed=nget, frozen_dates=sorted({e['legdate'] for e in ents}))
    if items:
        row_['forward'] = analysis(items, 'forward frozen, late ask [0.70,0.99)'); row_['V295a'] = v295a(items); nh = [x for x in items if x['sport'] == 'nhl' and x['market'] == 'player_points']; row_['V295b_nhl_points'] = analysis(nh, 'forward NHL points') if nh else dict(n=0)
        fa = [x for x in items if x['bin'] in (1, 2)]; row_['injury_split_fade4plus'] = {t: cell([x for x in fa if x['inj'] == t]) for t in ('tagged', 'untagged', 'no_data')}
        nf = len(fa); ng = len({x['game'] for x in fa}); nd = len({x['legdate'] for x in items}); trig = nf >= 300 and ng >= 120 and nd >= 14
        lf = os.path.join(FWD, 'LOOK.json')
        if trig:
            if os.path.exists(lf): row_['verdict'] = 'LOOK ALREADY TAKEN; refuse second look'
            else: json.dump(dict(ts=row_['ts'], state=row_), open(lf, 'w'), indent=1, default=float); row_['verdict'] = 'LOOK TAKEN: ' + row_['forward'].get('verdict_rule', 'n/a')
        else: row_['verdict'] = f'NO LOOK (trigger: >=300 settled pooled-fade legs, >=120 games, >=14 dates; have {nf}, {ng}, {nd}); TOO SHORT'
    else: row_['verdict'] = 'NO SETTLED FORWARD LEGS YET'
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row_, default=float) + '\n'); print(json.dumps(row_, indent=1, default=float)[:5000])
if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else ''
    if cmd == 'retro': retro()
    elif cmd == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif cmd == 'score': score()
    else: print(__doc__)
