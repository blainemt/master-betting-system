#!/usr/bin/env python3
"""Exp 228 (IDEA-300 band-matched control, V-300a, IDEA-301 forward freeze, V-297b, Scout #240 shadow, forward ledger columns). Spec: exp228_SPEC.md (hash in exp228_SHA256.txt). PAPER, read-only.
Imports exp225_drift_dose.py (leg building, drift, cell, boot_diff, slope_boot, settle) and exp227_idea296_297.py (one_per_game, NBA PDF editions, state_at) UNCHANGED. Never writes exp225/exp227 files.
Reads research/forward_tracker/log.jsonl + results.jsonl read-only; public unauthenticated GET /markets/{ticker} for unsettled tickers via exp225 settle (cache pools/results_public_cache.jsonl). Writes only exp228_* files.
  python3 exp228_band_control.py retro                   Dec 3-8 in-sample: IDEA-300, V-300a, IDEA-301 descriptives (no outcomes), V-297b -> exp228_band_results.json / exp228_band_results.md
  python3 exp228_band_control.py freeze --date D         append-only forward ledgers: exp228_forward/frozen.jsonl (arm, band, 301 columns, NEWS3) and exp228_forward/f240_frozen.jsonl (#240 shadow)
  python3 exp228_band_control.py score                   grades settled forward rows; band-matched FLAT table; one-shot looks for 300 / 301 / 240 when triggers are met
Run order in a cycle: after exp225 freeze and exp227 addendum freeze (so fresh NBA PDFs are cached)."""
import os, sys, json, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp227_idea296_297 as Z
L, M, F = X.L, X.M, X.F
ROOT = X.ROOT; FWD = os.path.join(H, 'exp228_forward'); FROZEN = os.path.join(FWD, 'frozen.jsonl'); F240 = os.path.join(FWD, 'f240_frozen.jsonl')
M_START = 3693; BAND = (0.74, 0.82); BAND2 = (0.75, 0.80); FWD_START = '2026-12-09'; RETRO = X.RETRO
def canon(o): return json.dumps(o, sort_keys=True, separators=(',', ':'), default=float)
def inband(a, b=BAND): return b[0] - 1e-9 <= a <= b[1] + 1e-9
def arm_of(d):
    d = round(d, 6)
    if d <= -4: return 'FADED'
    if d >= 4: return 'STEAMED'
    if -2 < d < 2: return 'FLAT'
    return 'MID'
def mkt_p(ask, bid):
    sp = ask - bid; return (ask + bid) / 2 if sp <= 0.02 + 1e-9 else bid + 0.85 * sp
PICK = {'FADED': lambda x: (x['drift'], x['ticker'], x['side']), 'STEAMED': lambda x: (-x['drift'], x['ticker'], x['side']), 'FLAT': lambda x: (-abs(x['drift']), x['ticker'], x['side'])}
def opg(S, arm): return Z.one_per_game(S, PICK[arm])
# ---------------- V-297b: NEWS3 = NBA official injury-report status changes in the last 3h before tip ----------------
def news3(ticker, tip_iso, late_iso, end='late'):
    seg = M.gk(ticker); d = L.tkdate(ticker)
    if not d or len(seg) < 6: return 'UNC'
    gd = f'{d[5:7]}/{d[8:10]}/{d[:4]}'; away, home = seg[-6:-3], seg[-3:]; tip_et = Z.et_of(tip_iso)
    t0 = tip_et - datetime.timedelta(hours=3); t1 = Z.et_of(late_iso) if end == 'late' else tip_et
    s0 = Z.state_at(gd, f'{away}@{home}', t0); s1 = Z.state_at(gd, f'{away}@{home}', t1); teams = [t for t in s0 if t in s1]
    if not teams: return 'UNC'
    for t in teams:
        for p in set(s0[t]) | set(s1[t]):
            if Z.norm(s0[t].get(p)) != Z.norm(s1[t].get(p)): return 'NEWS'
    return 'NO'
# ---------------- retro ----------------
def items_with_meta(win, ym):
    its = X.to_items(win, ym); lk = {(g['ticker'], g['side']): g for g in win}
    for x in its:
        g = lk[(x['ticker'], x['side'])]; x['tip'] = g['tip']; x['late_iso'] = g['late']['logged']; x['early_ask'] = g['early']['ask']; x['early_bid'] = g['early']['bid']; x['late_bid'] = g['late']['bid']
    return its
def verdict300(fl, diff):
    if not fl.get('n') or diff.get('diff_c') is None: return 'N/A (empty arm)'
    flat_pos = fl['e_ask_c'] > 0 and fl['e_ask_CI95_game_c'][0] > 0; inc0 = diff['CI95_game_c'][0] <= 0 <= diff['CI95_game_c'][1]
    if flat_pos or inc0: return f"PRICE BAND, NOT THE FADE (flat e>0 with CI>0: {flat_pos}; FADED-FLAT CI includes 0: {inc0})"
    return 'FADE SURVIVES the band control (FLAT not >0 with CI>0 and FADED-FLAT CI excludes 0); in-sample, TOO SHORT'
def block300(its, band, tag):
    B = [x for x in its if inband(x['ask'], band)]; out = dict(band=band, n_in_band_all_legs=len(B)); A = {a: [x for x in B if arm_of(x['drift']) == a] for a in ('FADED', 'FLAT', 'STEAMED')}
    O = {a: opg(A[a], a) for a in A}
    for a in A: out[f'{a}_one_per_game'] = Z.C(f'{tag} {a} one per game', O[a]); out[f'{a}_all_legs'] = Z.C(f'{tag} {a} all legs', A[a])
    out['FADED_minus_FLAT_opg'] = Z.D(f'{tag} FADED-FLAT opg', O['FADED'], O['FLAT']); out['STEAMED_minus_FLAT_opg'] = Z.D(f'{tag} STEAMED-FLAT opg', O['STEAMED'], O['FLAT'])
    out['FADED_minus_FLAT_all'] = Z.D(f'{tag} FADED-FLAT all legs', A['FADED'], A['FLAT']); out['STEAMED_minus_FLAT_all'] = Z.D(f'{tag} STEAMED-FLAT all legs', A['STEAMED'], A['FLAT'])
    out['verdict_opg'] = verdict300(out['FLAT_one_per_game'], out['FADED_minus_FLAT_opg']); out['verdict_all_legs'] = verdict300(out['FLAT_all_legs'], out['FADED_minus_FLAT_all'])
    sd = out['STEAMED_minus_FLAT_opg']; out['V300a_verdict_opg'] = 'N/A' if sd.get('diff_c') is None else ('STEAMED differs from FLAT in band (CI excludes 0)' if not (sd['CI95_game_c'][0] <= 0 <= sd['CI95_game_c'][1]) else 'no detectable STEAMED-FLAT difference in band (CI includes 0)')
    out['mean_late_ask_by_arm_opg'] = {a: (round(float(np.mean([x['ask'] for x in O[a]])), 4) if O[a] else None) for a in O}
    return out, B, A, O
def retro():
    t0 = F.now_pt(); Z.REG.n = 0; Z.REG.labels = []; legs, st = X.all_legs(); win = [g for g in legs if RETRO[0] <= g['legdate'] <= RETRO[1]]; ym, nget = X.settle(legs); its = items_with_meta(win, ym)
    out = dict(spec='exp228_SPEC.md', run_at=t0, window=RETRO, tracker_stats=st, n_settled_window_legs_all_asks=len(its), public_GET_needed=nget)
    # code-path reproduction of Exp 227 V-295c (not counted in m)
    P70 = [x for x in its if 0.70 <= x['ask'] < 0.99]; Fd = [x for x in P70 if x['drift'] <= -4]
    out['repro_V295c'] = dict(faded_all=Z.C('repro faded all', Fd, reg=False), faded_opg=Z.C('repro faded opg', Z.one_per_game(Fd, PICK['FADED']), reg=False), expect='Exp 227: faded all n 88 / 37 games e +11.17c; opg n 37 e +13.18c [+3.54,+21.24], ask 77.51, hit 91.89%')
    b300, B, A, O = block300(its, BAND, 'IDEA-300 band .74-.82'); out['IDEA300_primary'] = b300
    # sensitivity: flat picked by smallest |d| (V-295c picks largest |d| in the flat arm)
    Fl = A['FLAT']; fl_small = Z.one_per_game(Fl, lambda x: (abs(x['drift']), x['ticker'], x['side']))
    out['IDEA300_sens_flat_pick_smallest_absd'] = dict(FLAT=Z.C('IDEA-300 sens FLAT opg smallest |d|', fl_small), FADED_minus_FLAT=Z.D('IDEA-300 sens FADED-FLAT (flat smallest |d|)', O['FADED'], fl_small))
    nonf = [x for x in B if arm_of(x['drift']) != 'FADED']; nf_opg = Z.one_per_game(nonf, lambda x: (x['ticker'], x['side']))
    out['IDEA300_nonfaded_control'] = dict(NONFADED_opg=Z.C('IDEA-300 band NON-FADED all arms opg', nf_opg), FADED_minus_NONFADED=Z.D('IDEA-300 FADED-NONFADED opg', O['FADED'], nf_opg))
    b2, _, _, _ = block300(its, BAND2, 'IDEA-300 sens band .75-.80'); out['IDEA300_sens_band_75_80'] = b2
    # IDEA-301 descriptives: NO outcomes touched
    el = [g for g in win if round(100 * (g['early']['ask'] - g['early']['bid'])) >= 3 and round(100 * (g['late']['ask'] - g['late']['bid'])) <= 2]
    xs = np.array([100 * (g['early']['ask'] - g['late_mid']) for g in el]) if el else np.array([])
    out['IDEA301_descriptives_no_outcomes'] = dict(n_legs=len(el), n_games=len({g['game'] for g in el}), date_min=min([g['legdate'] for g in el], default=None), date_max=max([g['legdate'] for g in el], default=None), n_days=len({g['legdate'] for g in el}), flag='TOO SHORT (n_days<14)',
        n_late_ask_ge_070=sum(1 for g in el if 0.70 <= g['late_ask'] < 0.99), X_cents_mean=round(float(xs.mean()), 3) if len(xs) else None, X_cents_quantiles_5_25_50_75_95=[round(float(np.percentile(xs, q)), 2) for q in (5, 25, 50, 75, 95)] if len(xs) else None)
    # V-297b
    nb = [x for x in its if x['sport'] == 'nba' and 0.70 <= x['ask'] < 0.99]; r297 = {}
    for end, nm in (('late', 'primary_window_tip-3h_to_late_quote'), ('tip', 'sens_window_tip-3h_to_tip')):
        for x in nb: x['n3_' + end] = news3(x['ticker'], x['tip'], x['late_iso'], end)
        for arm in ('FADED', 'FLAT'):
            Sg = [x for x in nb if arm_of(x['drift']) == arm]; nw = [x for x in Sg if x['n3_' + end] == 'NEWS']; no = [x for x in Sg if x['n3_' + end] == 'NO']
            r297[f'{nm}|{arm}'] = dict(n_nba_legs=len(Sg), NEWS3=Z.C(f'V-297b {end} nba {arm} NEWS3', nw), NO3=Z.C(f'V-297b {end} nba {arm} NO3', no), n_UNC=sum(1 for x in Sg if x['n3_' + end] == 'UNC'),
                                       NEWS3_minus_NO3=(Z.D(f'V-297b {end} nba {arm} NEWS3-NO3', nw, no) if arm == 'FADED' else None))
    f = r297['primary_window_tip-3h_to_late_quote|FADED']; gN = f['NEWS3'].get('n_games', 0) if f['NEWS3'].get('n') else 0; gO = f['NO3'].get('n_games', 0) if f['NO3'].get('n') else 0
    r297['verdict'] = ('INCONCLUSIVE (rule: either faded cell <10 games) NEWS3 games %d, NO3 games %d' % (gN, gO)) if min(gN, gO) < 10 else 'COVERAGE OK (>=10 games each); read the cells; still TOO SHORT (6 days)'
    out['V297b'] = r297
    out['m_accounting'] = dict(m_start=M_START, retro_cells=Z.REG.n, forward_preregistered_tests=4, forward_tests_list=['IDEA-300 forward FADED-FLAT', 'V-300a forward STEAMED-FLAT', 'IDEA-301 forward slope', 'Scout240 kill rule'], m_new=M_START + Z.REG.n + 4, labels=Z.REG.labels)
    json.dump(out, open(os.path.join(H, 'exp228_band_results.json'), 'w'), indent=1, default=float); write_md(out); print(json.dumps({k: out[k] for k in ('IDEA301_descriptives_no_outcomes', 'm_accounting', 'repro_V295c')}, default=float)[:2500])
def cl(c):
    if not c or not c.get('n'): return 'n=0'
    return f"n {c['n']} games {c['n_games']} date_min {c['date_min']} date_max {c['date_max']} n_days {c['n_days']} {'TOO SHORT' if c['n_days']<14 else ''} hit {c['hit']*100:.1f}% mean late ask {c['late_ask']*100:.1f}c e_ask {c['e_ask_c']:+.2f}c [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}]"
def dl(d):
    if not d: return 'n/a'
    return f"n_a {d.get('n_a')} n_b {d.get('n_b')} games {d.get('games_a')}/{d.get('games_b')} diff {d.get('diff_c')}c {d.get('CI95_game_c')}"
def md300(b, title):
    s = [f'### {title} (band {b["band"][0]:.2f}-{b["band"][1]:.2f}; {b["n_in_band_all_legs"]} settled in-band legs)', '| arm | version | n legs | games | hit | mean late ask c | e after fees c [95% game CI] |', '|---|---|---|---|---|---|---|']
    for a in ('FADED', 'FLAT', 'STEAMED'):
        for v in ('one_per_game', 'all_legs'):
            c = b[f'{a}_{v}']
            s.append(f"| {a} | {v} | {c['n']} | {c.get('n_games')} | {c['hit']*100:.1f}% | {c['late_ask']*100:.1f} | {c['e_ask_c']:+.2f} [{c['e_ask_CI95_game_c'][0]:+.2f}, {c['e_ask_CI95_game_c'][1]:+.2f}] |" if c.get('n') else f'| {a} | {v} | 0 | | | | |')
    s += ['', f"date_min/date_max/n_days (FADED opg): {b['FADED_one_per_game'].get('date_min')} / {b['FADED_one_per_game'].get('date_max')} / {b['FADED_one_per_game'].get('n_days')} -> TOO SHORT (n_days<14)", f"- FADED minus FLAT (opg): {dl(b['FADED_minus_FLAT_opg'])}", f"- FADED minus FLAT (all legs): {dl(b['FADED_minus_FLAT_all'])}",
          f"- STEAMED minus FLAT (opg, V-300a): {dl(b['STEAMED_minus_FLAT_opg'])}", f"- STEAMED minus FLAT (all legs): {dl(b['STEAMED_minus_FLAT_all'])}", f"- **IDEA-300 verdict (opg)**: {b['verdict_opg']}", f"- IDEA-300 verdict (all legs): {b['verdict_all_legs']}", f"- **V-300a verdict (opg)**: {b['V300a_verdict_opg']}"]
    return s
def write_md(o):
    t = [f"# Exp 228 results (run {o['run_at']}): IDEA-300 band control, V-300a, IDEA-301 descriptives, V-297b. In-sample Dec 3-8, TOO SHORT (6 days), leads only", f"Spec exp228_SPEC.md (hash in exp228_SHA256.txt). m: {o['m_accounting']['m_start']} + {o['m_accounting']['retro_cells']} retro cells + {o['m_accounting']['forward_preregistered_tests']} pre-registered forward tests = {o['m_accounting']['m_new']}", '']
    t += ['## Code-path check vs Exp 227 V-295c (not counted in m)', '- faded all legs: ' + cl(o['repro_V295c']['faded_all']), '- faded one per game: ' + cl(o['repro_V295c']['faded_opg']), '- expect: ' + o['repro_V295c']['expect'], '']
    t += ['## IDEA-300 + V-300a (primary)'] + md300(o['IDEA300_primary'], 'Band .74-.82')
    s = o['IDEA300_sens_flat_pick_smallest_absd']; t += ['', '### Sens: FLAT picked by smallest |d|', '- FLAT: ' + cl(s['FLAT']), '- FADED minus FLAT: ' + dl(s['FADED_minus_FLAT'])]
    n = o['IDEA300_nonfaded_control']; t += ['', '### Control: every NON-FADED in-band leg (flat+mid+steamed), one per game', '- NONFADED: ' + cl(n['NONFADED_opg']), '- FADED minus NONFADED: ' + dl(n['FADED_minus_NONFADED'])]
    t += [''] + md300(o['IDEA300_sens_band_75_80'], 'Sens band .75-.80')
    t += ['', '## IDEA-301 descriptives (no outcomes used)', '```', json.dumps(o['IDEA301_descriptives_no_outcomes'], indent=1), '```', '', '## V-297b (NBA only; NEWS3 = status change in NBA official injury report between tip-3h and the late quote; late ask [.70,.99))']
    for k, v in o['V297b'].items():
        if k == 'verdict': t.append(f'- **VERDICT: {v}**'); continue
        t += [f'### {k}', f"n NBA legs {v['n_nba_legs']}, UNC {v['n_UNC']}", '- NEWS3: ' + cl(v['NEWS3']), '- NO3: ' + cl(v['NO3'])]
        if v.get('NEWS3_minus_NO3'): t.append('- NEWS3 minus NO3: ' + dl(v['NEWS3_minus_NO3']))
    open(os.path.join(H, 'exp228_band_results.md'), 'w').write('\n'.join(t) + '\n')
# ---------------- forward ----------------
def load_jsonl_latest(path, keyf):
    d = {}
    if os.path.exists(path):
        for l in open(path):
            if l.strip(): j = json.loads(l); d[keyf(j)] = j
    return d
def near_tip_rows():
    """last tracker row per (ticker, side) with 0 < lead <= 3h (same rule as scout240 and exp225 late quote), carrying cal_p. Read-only."""
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if not l.strip(): continue
        try: r = json.loads(l)
        except Exception: continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or not r.get('tip') or not r.get('logged_at') or r.get('side') not in ('yes', 'no'): continue
        lead = (X.ep(r['tip']) - X.ep(r['logged_at'])) / 3600.0
        if lead <= 0 or lead > 3: continue
        k = (r['ticker'], r['side'])
        if k not in last or lead < last[k][0]: last[k] = (lead, r)
    return last
def freeze(date):
    os.makedirs(FWD, exist_ok=True); now = datetime.datetime.now(F.PT); nowe = now.timestamp(); E, Lt, _ = X.build_legs(); nt = near_tip_rows(); doneA = load_jsonl_latest(FROZEN, lambda j: (j['ticker'], j['side'])); done240 = load_jsonl_latest(F240, lambda j: (j['ticker'], j['side']))
    newA = []; new240 = []
    for k in sorted(E):
        if L.tkdate(k[0]) != date: continue
        e = E[k]; l = Lt.get(k)
        if not (e['bid'] > 0 and e['ask'] - e['bid'] <= X.WMAX + 1e-9) or X.ep(e['tip']) <= nowe: continue
        if l is not None and not (l['bid'] > 0 and l['ask'] - l['bid'] <= X.WMAX + 1e-9): l = None
        prev = doneA.get(k); lkey = None if l is None else l['logged']
        if prev is not None and (prev.get('late') or {}).get('logged') == lkey: continue
        if prev is not None and l is None: continue
        g = X.mk_leg(k, e, l) if l else None; ent = dict(ticker=k[0], side=k[1], game=M.gk(k[0]), legdate=date, tip=e['tip'], sport=e['sport'], market=e['market'], early=X.qpub(e), late=X.qpub(l) if l else None, drift_c=g['drift_c'] if g else None)
        ent['arm'] = arm_of(g['drift_c']) if g else None; ent['in_band_74_82'] = bool(l and inband(l['ask'])); ent['in_band_75_80'] = bool(l and inband(l['ask'], BAND2)); ent['ask_ge_070'] = bool(l and 0.70 <= l['ask'] < 0.99)
        if l:
            sp_e = round(100 * (e['ask'] - e['bid'])); sp_l = round(100 * (l['ask'] - l['bid'])); lm = (l['ask'] + l['bid']) / 2
            ent.update(x301_c=round(100 * (e['ask'] - lm), 4), x301_eligible=bool(sp_e >= 3 and sp_l <= 2), spread_early_c=sp_e, spread_late_c=sp_l, news3_late=news3(k[0], e['tip'], l['logged'], 'late') if e['sport'] == 'nba' else 'N/A')
            nr = nt.get(k); ent['cal_p_late'] = nr[1].get('cal_p') if nr and nr[1].get('logged_at') == l['logged'] else None
        ent.update(frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1); ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); newA.append(ent)
    for k in sorted(nt):
        lead, r = nt[k]
        if L.tkdate(k[0]) != date or X.ep(r['tip']) <= nowe: continue
        a, b = float(r['ask']), float(r['bid']); cp = r.get('cal_p')
        if cp is None or not (a > b and b > 0): continue
        mp = mkt_p(a, b)
        if not (cp >= 0.80 or mp >= 0.65): continue
        prev = done240.get(k)
        if prev is not None and prev['late_logged'] == r['logged_at']: continue
        ent = dict(ticker=k[0], side=k[1], game=M.gk(k[0]), legdate=date, tip=r['tip'], sport=r.get('sport'), market=r.get('market'), late_logged=r['logged_at'], lead_h=round(lead, 3), ask=a, bid=b, mid=round((a + b) / 2, 4), spread_c=round(100 * (a - b)), cal_p=cp,
                   market_p=round(mp, 4), floor_check_p=round(min(cp, mp), 4), model_promoted=bool(cp >= 0.80 and mp < 0.80), mid_070_080=bool(0.70 <= (a + b) / 2 < 0.80), frozen_at=now.isoformat(timespec='seconds'), revision=0 if prev is None else prev['revision'] + 1)
        ent['entry_sha256'] = hashlib.sha256(canon(ent).encode()).hexdigest(); new240.append(ent)
    for path, rows in ((FROZEN, newA), (F240, new240)):
        with open(path, 'a') as fh:
            for r in rows: fh.write(json.dumps(r, default=float) + '\n')
    row = dict(ts=F.now_pt(), cmd='freeze', date=date, n_new_ledgerA=len(newA), n_new_with_late=sum(1 for r in newA if r['late']), n_new_in_band=sum(1 for r in newA if r['in_band_74_82']), arms_in_band={a: sum(1 for r in newA if r['in_band_74_82'] and r['arm'] == a) for a in ('FADED', 'FLAT', 'STEAMED', 'MID')},
               n_new_x301_eligible=sum(1 for r in newA if r.get('x301_eligible')), n_new_f240=len(new240), n_new_model_promoted=sum(1 for r in new240 if r['model_promoted']), A_sha256=hashlib.sha256(open(FROZEN, 'rb').read()).hexdigest() if os.path.exists(FROZEN) else None, f240_sha256=hashlib.sha256(open(F240, 'rb').read()).hexdigest() if os.path.exists(F240) else None)
    open(os.path.join(FWD, 'freeze_log.jsonl'), 'a').write(json.dumps(row) + '\n'); print(json.dumps(row, indent=1))
def score():
    os.makedirs(FWD, exist_ok=True); Z.REG.n = 0; Z.REG.labels = []; now = datetime.datetime.now(F.PT).timestamp(); A = [r for r in load_jsonl_latest(FROZEN, lambda j: (j['ticker'], j['side'])).values() if r['late'] and r['legdate'] >= FWD_START and X.ep(r['tip']) < now]
    B = [r for r in load_jsonl_latest(F240, lambda j: (j['ticker'], j['side'])).values() if r['legdate'] >= FWD_START and X.ep(r['tip']) < now]
    ym, nget = X.settle([dict(ticker=r['ticker'], side=r['side'], tip=r['tip']) for r in A + B]); row = dict(ts=F.now_pt(), cmd='score', n_ledgerA_late_past_tip=len(A), n_f240_past_tip=len(B), public_GET_needed=nget)
    its = []
    for r in A:
        y = ym(r['ticker'], r['side'])
        if y is None: continue
        a = r['late']['ask']; m = (r['late']['ask'] + r['late']['bid']) / 2
        its.append(dict(y=y, ask=a, mid=m, e=X.e_leg(y, a), game=r['game'], legdate=r['legdate'], drift=r['drift_c'], arm=r['arm'], sport=r['sport'], market=r['market'], ticker=r['ticker'], side=r['side'], x301=r.get('x301_c'), x301_ok=r.get('x301_eligible'), news3=r.get('news3_late')))
    row['n_settled_ledgerA'] = len(its)
    # ---- IDEA-300 / V-300a forward (band-matched FLAT column) ----
    if its:
        for x in its: x['bin'] = X.binof(x['drift']) if x['drift'] is not None else None
        b300, Bb, Ab, Ob = block300(its, BAND, 'FWD IDEA-300'); row['IDEA300_fwd'] = b300
        nf = len(Ob['FADED']); nfl = len(Ob['FLAT']); nd = len({x['legdate'] for x in Ab['FADED']}); lf = os.path.join(FWD, 'LOOK_300.json'); trig = nf >= 80 and nfl >= 80 and nd >= 14
        if trig:
            if os.path.exists(lf): row['IDEA300_look'] = 'LOOK ALREADY TAKEN; refuse second look'
            else: row['IDEA300_look'] = 'LOOK TAKEN: ' + b300['verdict_opg'] + ' | V-300a: ' + b300['V300a_verdict_opg']; json.dump(dict(ts=row['ts'], state=b300), open(lf, 'w'), indent=1, default=float)
        else: row['IDEA300_look'] = f'NO LOOK (trigger: >=80 faded in-band games, >=80 flat in-band games, >=14 dates; have {nf}, {nfl}, {nd}); TOO SHORT'
        # ---- IDEA-301 forward slope (one-shot) ----
        S301 = [x for x in its if x['x301_ok'] and 0.70 <= x['ask'] < 0.99]; n3 = len(S301); g3 = len({x['game'] for x in S301}); d3 = len({x['legdate'] for x in S301}); lf = os.path.join(FWD, 'LOOK_301.json'); trig = n3 >= 300 and g3 >= 120 and d3 >= 14
        row['IDEA301_counts'] = dict(n_legs=n3, n_games=g3, n_dates=d3)
        if trig:
            if os.path.exists(lf): row['IDEA301_look'] = 'LOOK ALREADY TAKEN; refuse second look'
            else:
                Z.REG.count('FWD IDEA-301 slope'); xx = np.clip([x['x301'] for x in S301], -10, 10); pt, ci, pneg = X.slope_boot(xx, [100 * x['e'] for x in S301], [x['game'] for x in S301]); sup = ci[0] > 0
                row['IDEA301_look'] = dict(slope_e_c_per_c=round(pt, 4), CI95_game=[round(ci[0], 4), round(ci[1], 4)], supported=bool(sup), rule='supported iff slope CI lower > 0 (higher early-ask-minus-late-mid => higher e)'); json.dump(dict(ts=row['ts'], state=row['IDEA301_look']), open(lf, 'w'), indent=1)
        else: row['IDEA301_look'] = f'NO LOOK (trigger: >=300 settled legs at ask>=.70, >=120 games, >=14 dates; have {n3}, {g3}, {d3}); TOO SHORT. Outcomes not examined.'
        # ---- V-297b forward (NBA, late ask >= .70) ----
        nb = [x for x in its if x['sport'] == 'nba' and 0.70 <= x['ask'] < 0.99 and x['arm'] == 'FADED']; nw = [x for x in nb if x['news3'] == 'NEWS']; no = [x for x in nb if x['news3'] == 'NO']
        row['V297b_fwd_faded_nba'] = dict(NEWS3=Z.C('FWD V-297b NEWS3', nw), NO3=Z.C('FWD V-297b NO3', no), verdict='INCONCLUSIVE if either <10 games' if min(len({x['game'] for x in nw}), len({x['game'] for x in no})) < 10 else 'coverage ok; TOO SHORT until 14 dates')
    # ---- Scout 240 shadow ----
    its2 = []
    for r in B:
        y = ym(r['ticker'], r['side'])
        if y is None: continue
        its2.append(dict(y=y, ask=r['ask'], mid=r['mid'], e=X.e_leg(y, r['ask']), game=r['game'], legdate=r['legdate'], promoted=r['model_promoted'], cal_p=r['cal_p'], market_p=r['market_p'], sport=r['sport'], market=r['market'], ticker=r['ticker'], side=r['side'], spread_c=r['spread_c']))
    row['n_settled_f240'] = len(its2); P = [x for x in its2 if x['promoted']]; row['f240_model_promoted'] = dict(n_all_promoted_legs=len(P))
    if P:
        def hm(S):
            c = X.cell(S); d = [x['y'] - x['mid'] for x in S]; m, ci = X.boot_mean(d, [x['game'] for x in S]); c['hit_minus_mid_pp'] = X.pp(m); c['hit_minus_mid_CI95_game_pp'] = [X.pp(ci[0]), X.pp(ci[1])]; return c
        row['f240_model_promoted'].update(cell=hm(P), n_legs=len(P)); AG = [x for x in its2 if x['cal_p'] >= 0.80 and x['market_p'] >= 0.80]; row['f240_context_both_agree'] = hm(AG) if AG else dict(n=0)
        lf = os.path.join(FWD, 'LOOK_240.json'); trig = len(P) >= 400
        if trig:
            if os.path.exists(lf): row['f240_look'] = 'LOOK ALREADY TAKEN; refuse second look'
            else:
                Z.REG.count('FWD Scout240 kill rule'); c = row['f240_model_promoted']['cell']; kill = c['hit_minus_mid_pp'] >= 0; row['f240_look'] = dict(kill_floor_check_min_rule=bool(kill), rule='kill min(cal_p, market_p) veto iff model-promoted hit >= mean mid at n>=400', hit_minus_mid_pp=c['hit_minus_mid_pp'], CI95=c['hit_minus_mid_CI95_game_pp']); json.dump(dict(ts=row['ts'], state=row['f240_look']), open(lf, 'w'), indent=1)
        else: row['f240_look'] = f'NO LOOK (kill rule needs >=400 settled model-promoted legs after Dec 9; have {len(P)}); TOO SHORT'
    else: row['f240_look'] = 'NO SETTLED MODEL-PROMOTED LEGS YET'
    open(os.path.join(FWD, 'score_log.jsonl'), 'a').write(json.dumps(row, default=float) + '\n'); print(json.dumps(row, indent=1, default=float)[:6000])
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    if c == 'retro': retro()
    elif c == 'freeze': freeze(sys.argv[sys.argv.index('--date') + 1])
    elif c == 'score': score()
    else: print(__doc__)
