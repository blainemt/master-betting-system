#!/usr/bin/env python3
"""Exp 291 (IDEA-335 CBB total OVER veto, mean_total >= close + 3; V-335a CBB spread YES model margin vs close). Spec exp291_SPEC_idea335.md (hash exp291_SHA256.txt). PAPER; read-only on exp288/exp279 ledgers, tracker, forecasts, data/cbb.
Repo root (run settle_status prewarm first):
  python3 research/strategy_lab/exp291_idea335.py insample   IN-SAMPLE Dec 3-9 descriptive -> exp291_results.json
  python3 research/strategy_lab/exp291_idea335.py freeze     V-335a spread YES legs, tip >= Dec 10, game final, close present -> exp291_forward/spread_frozen.jsonl (write-once)
  python3 research/strategy_lab/exp291_idea335.py score      P1 (reads exp288_forward/frozen.jsonl read-only) + control + V-335a; one look per cell -> exp291_forward/LOOK_<cell>.json"""
import os, sys, json, math, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
import exp278_veto as V
import exp288_three_arm as E288
M, X, E65, F = V.M, V.X, V.E65, V.F; ROOT = E65.ROOT; PT = E65.PT; FW = os.path.join(H, 'exp291_forward'); FWD0 = '2026-12-10'; T = 3.0
Phi = E288.Phi
def trk_res():
    res = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
    return res
def resall():
    res, voids = E288.rk(); return res, voids
def split(L):
    K = [x for x in L if x['gap'] < T]; Vt = [x for x in L if x['gap'] >= T]; return K, Vt
def desc(S, pkeys):
    c = M.mean_cell(S)
    if len(S) >= 3:
        c['mean_gap_pts'] = round(float(np.mean([x['gap'] for x in S])), 3)
        for k in pkeys:
            m, ci = X.boot_mean([x['y'] - x[k] for x in S], [x['game'] for x in S]); c[f'hit_minus_{k}_pp'] = X.pp(m); c[f'CI_hit_minus_{k}'] = [X.pp(ci[0]), X.pp(ci[1])]
    return c
def kv(L, pkeys, label):
    K, Vt = split(L); d = M.diff_cell(K, Vt); o = dict(label=label, KEPT_minus_VETOED=dict(d, n_kept=len(K), n_vetoed=len(Vt)), VETOED=desc(Vt, pkeys), KEPT=desc(K, pkeys))
    o['buckets_desc'] = {nm: desc([x for x in L if lo <= x['gap'] < hi], pkeys) for nm, lo, hi in (('lt0', -99, 0), ('0to3', 0, 3), ('3to5', 3, 5), ('ge5', 5, 99))}
    return o
def phi(f1, f2):
    f1 = np.array(f1, bool); f2 = np.array(f2, bool); a = int((f1 & f2).sum()); b = int((f1 & ~f2).sum()); c = int((~f1 & f2).sum()); d = int((~f1 & ~f2).sum())
    return dict(n=len(f1), both=a, only_335=b, only_other=c, neither=d, phi=round((a * d - b * c) / math.sqrt(max(1, (a + b) * (c + d) * (a + c) * (b + d))), 3), jaccard=round(a / max(1, a + b + c), 3), P_other_given_335=round(a / max(1, a + b), 3), P_335_given_other=round(a / max(1, a + c), 3))
def overlap(L, g333):
    o = dict(vs_305=phi([x['gap'] >= T for x in L], [x['model_p_tracker'] - x['ask'] >= 0.03 - 1e-9 for x in L]))
    if len(L) > 2: o['vs_305']['corr_gap_vs_model_minus_ask'] = round(float(np.corrcoef([x['gap'] for x in L], [x['model_p_tracker'] - x['ask'] for x in L])[0, 1]), 3)
    J = [x for x in L if (x['ticker'], x['side']) in g333]; o['vs_333'] = dict(phi([x['gap'] >= T for x in J], [g333[(x['ticker'], x['side'])] >= 0.03 - 1e-9 for x in J]), legs_without_exp279_row=len(L) - len(J))
    return o
# ---------- V-335a spread ----------
def closes_spread():
    c = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet')).dropna(subset=['home_spread']).sort_values('priority').drop_duplicates('game_id'); c['game_id'] = c.game_id.astype(str); return dict(zip(c.game_id, c.home_spread.astype(float)))
def spread_rows(lo, hi):
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if '"ncaab"' not in l or '"spread"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or r.get('market') != 'spread' or not r.get('tip') or not r.get('logged_at') or r.get('threshold') is None or (r.get('side') or '').lower() != 'yes': continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or a <= b or not (0.70 <= a <= 0.97) or not (0.03 < (a + b) / 2 < 0.97) or r.get('model_p') is None: continue
        lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        d = datetime.datetime.fromisoformat(r['tip'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d')
        if not (lo <= d <= hi): continue
        k = (r['ticker'], 'yes')
        if k not in last or lead < last[k]['lead']: last[k] = dict(ticker=r['ticker'], side='yes', lead=lead, ask=float(a), bid=float(b), model_p_tracker=float(r['model_p']), X=float(r['threshold']), game_id=str(r['game_id']), game=str(r['game_id']), legdate=d)
    return list(last.values())
def spread_arm(rows, fc, cl, cov, need_final=None):
    out = []
    for r in rows:
        f = fc.get(r['game_id']); c = cl.get(r['game_id'])
        if f is None or f.get('mean_margin') is None or f.get('sd_margin') is None: cov['no_forecast'] += 1; continue
        if c is None: cov['no_close'] += 1; continue
        if need_final is not None and r['game_id'] not in need_final: cov['game_not_final'] += 1; continue
        mm, sd = float(f['mean_margin']), float(f['sd_margin']); ph = 1 - Phi((r['X'] - mm) / sd); pa = 1 - Phi((r['X'] + mm) / sd)
        dh, da = abs(ph - r['model_p_tracker']), abs(pa - r['model_p_tracker'])
        if min(dh, da) >= 0.05: cov['orientation_unresolved'] += 1; continue
        home = dh <= da; mt = mm if home else -mm; ct = -c if home else c
        out.append(dict(r, home=home, m_team=mt, close_team=ct, gap=mt - ct, p_model=ph if home else pa, p_close=1 - Phi((r['X'] - ct) / sd), sd=sd)); cov['ok'] += 1
    return out
def g333_map(rows):
    return {(r['ticker'], (r['side'] or '').lower()): r['gap'] for r in rows if r.get('gap') is not None}
def insample():
    res, voids = resall(); trk = trk_res(); out = dict(run_at=F.now_pt(), label='IN-SAMPLE tip dates Dec 3-9 (7 dates), TOO SHORT; NOT independent of Scout #274/#271/#273 or Exp 288; threshold 3.0 fixed by Ideas, not tuned')
    rows, _ = E288.tracker_total('2026-12-03', '2026-12-09'); cov = collections.Counter(); R = E288.arms(rows, E288.forecasts(), E288.closes(), cov)
    for x in R: x['gap'] = x['mean_model'] - x['close']
    S, un = V.settle_tracker(R, trk, res, voids, 'exp291'); out['coverage_total'] = dict(cov, settled=len(S), unsettled=un)
    O = [x for x in S if x['side'] == 'yes']; U = [x for x in S if x['side'] == 'no']
    out['P1_OVER'] = kv(O, ('p_model', 'p_close'), 'OVER legs: KEPT(gap<3) minus VETOED(gap>=3)'); out['C2_UNDER_control'] = kv(U, ('p_model', 'p_close'), 'UNDER legs control')
    out['P1_OVER_drop_Dec4_Dec8'] = kv([x for x in O if x['legdate'] not in ('2026-12-04', '2026-12-08')], ('p_model', 'p_close'), 'caveat 2: Dec 4 and Dec 8 dropped')
    out['P1_OVER_by_date_vetoed'] = {d: desc([x for x in O if x['legdate'] == d and x['gap'] >= T], ('p_model',)) for d in sorted({x['legdate'] for x in O})}
    ev = json.load(open(os.path.join(H, 'exp281_data', 'extract_since_dec1.json'))); ev = V.fit_events({k: v for k, v in ev.items() if v['date'] <= '2026-12-09'})
    r279, _ = V.tracker_rows('2026-12-03', '2026-12-09'); A, _ = V.attach(r279, ev); out['overlap_OVER'] = overlap(O, g333_map(A))
    sr = spread_rows('2026-12-03', '2026-12-09'); cv = collections.Counter(); SR = spread_arm(sr, E288.forecasts(), closes_spread(), cv); SS_, un2 = V.settle_tracker(SR, trk, res, voids, 'exp291s')
    out['coverage_spread'] = dict(cv, rows=len(sr), settled=len(SS_), unsettled=un2); out['C3_V335a_SPREAD_YES'] = kv(SS_, ('p_model', 'p_close'), 'V-335a spread YES: KEPT(gap<3) minus VETOED(gap>=3)')
    for x in SS_: x['model_p_tracker'] = x['model_p_tracker']
    out['overlap_V335a'] = overlap(SS_, g333_map(A)); out['m_cells'] = 3
    json.dump(out, open(os.path.join(H, 'exp291_results.json'), 'w'), indent=1, default=float); print(json.dumps(out, default=float, indent=1)[:9000])
def freeze():
    os.makedirs(FW, exist_ok=True); fp = os.path.join(FW, 'spread_frozen.jsonl'); have = set()
    if os.path.exists(fp): have = {(json.loads(l)['ticker'], json.loads(l)['side']) for l in open(fp) if l.strip()}
    rows = [r for r in spread_rows(FWD0, '9999') if (r['ticker'], r['side']) not in have]; cov = collections.Counter(); R = spread_arm(rows, E288.forecasts(), closes_spread(), cov, need_final=E288.finals()); n = 0
    with open(fp, 'a') as fh:
        for x in R: fh.write(json.dumps(dict(x, frozen_at=F.now_pt())) + '\n'); n += 1
    log = dict(ts=F.now_pt(), cmd='freeze', new_legs=n, cov=dict(cov), total_frozen=len(have) + n); open(os.path.join(FW, 'freeze_log.jsonl'), 'a').write(json.dumps(log) + '\n'); print(json.dumps(log))
def look(out, key, cell, nd, nv, need_d=14, need_v=150):
    g = dict(n_dates=nd, n_vetoed=nv, gate_met=bool(nd >= need_d and nv >= need_v)); lf = os.path.join(FW, f'LOOK_{key}.json'); d = cell['KEPT_minus_VETOED']
    if g['gate_met'] and not os.path.exists(lf) and d.get('CI95_game'):
        g['verdict'] = 'KEEP' if d['CI95_game'][0] > 0 else ('KILL' if d['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(dict(gate=g, cell=cell, ts=out['ts']), open(lf, 'w'), indent=1, default=float)
    out.setdefault('gates', {})[key] = g
def score():
    os.makedirs(FW, exist_ok=True); out = dict(ts=F.now_pt()); res, voids = resall(); trk = trk_res(); today = datetime.datetime.now(PT).strftime('%Y-%m-%d')
    fp = os.path.join(H, 'exp288_forward', 'frozen.jsonl')
    rows = [json.loads(l) for l in open(fp) if l.strip()] if os.path.exists(fp) else []
    rows = [dict(r, gap=r['mean_model'] - r['close']) for r in rows if FWD0 <= r['legdate'] < today]
    if rows:
        S, un = V.settle_tracker(rows, trk, res, voids, 'exp291_fwd'); O = [x for x in S if x['side'] == 'yes']; U = [x for x in S if x['side'] == 'no']; out['unsettled_total'] = un
        out['P1_OVER'] = kv(O, ('p_model', 'p_close'), 'forward OVER'); out['C2_UNDER_control'] = kv(U, ('p_model', 'p_close'), 'forward UNDER control')
        f279 = os.path.join(H, 'exp279_forward', 'frozen.jsonl'); g333 = g333_map([json.loads(l) for l in open(f279) if l.strip()]) if os.path.exists(f279) else {}
        out['overlap_OVER'] = overlap(O, g333); look(out, 'P1', out['P1_OVER'], len({x['legdate'] for x in O}), len([x for x in O if x['gap'] >= T]))
    else: out['P1_note'] = 'no Exp 288 frozen legs with tip >= Dec 10 before today yet'
    fs = os.path.join(FW, 'spread_frozen.jsonl'); sr = [json.loads(l) for l in open(fs) if l.strip()] if os.path.exists(fs) else []; sr = [r for r in sr if r['legdate'] < today]
    if sr:
        S2, un2 = V.settle_tracker(sr, trk, res, voids, 'exp291s_fwd'); out['unsettled_spread'] = un2; out['C3_V335a_SPREAD_YES'] = kv(S2, ('p_model', 'p_close'), 'forward V-335a'); look(out, 'V335a', out['C3_V335a_SPREAD_YES'], len({x['legdate'] for x in S2}), len([x for x in S2 if x['gap'] >= T]))
    else: out['V335a_note'] = 'no frozen spread legs yet'
    open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:2500])
if __name__ == '__main__': dict(insample=insample, freeze=freeze, score=score)[sys.argv[1]]()
