#!/usr/bin/env python3
"""Exp 293 (IDEA-336 NBA prop YES gap >= 6pp forward positive filter, Exp 286 definition; V-336a CBB spread YES gap >= 6pp). Spec exp293_SPEC_idea336.md (hash exp293_SHA256.txt). PAPER, TEST ONLY; read-only on tracker, snapshots.db (ro), exp279_forward/frozen.jsonl.
Repo root (run settle_status prewarm first; V-336a reads the Exp 279 ledger, so run after exp278_veto.py freeze):
  python3 research/strategy_lab/exp293_idea336.py insample   IN-SAMPLE descriptive (Exp 286 flagged legs by ask band; V-336a Dec 1-9) -> exp293_results.json
  python3 research/strategy_lab/exp293_idea336.py freeze     NBA prop YES tracker legs, game date >= Dec 10 and < today -> exp293_forward/frozen.jsonl (write-once per ticker/side)
  python3 research/strategy_lab/exp293_idea336.py score      P1 + V-336a; one look each -> exp293_forward/LOOK_<cell>.json"""
import os, sys, json, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np
from scipy.special import ndtr
import exp278_veto as V
import exp286_v333a as E286
M, X, E65, F = V.M, V.X, V.E65, V.F; ROOT = E65.ROOT; PT = E65.PT; FW = os.path.join(H, 'exp293_forward'); FWD0 = '2026-12-10'; G6 = 0.06
def resall():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, voids
def tracker(lo, hi):
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if '"nba"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'nba' or r.get('market') not in E286.SER or not r.get('tip') or not r.get('logged_at') or (r.get('side') or '').lower() != 'yes': continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or a <= b or not (0.70 <= a <= 0.97) or not (0.03 < (a + b) / 2 < 0.97) or r.get('model_p') is None: continue
        lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        d = datetime.datetime.fromisoformat(r['tip'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d')
        if not (lo <= d <= hi): continue
        k = (r['ticker'], 'yes')
        if k not in last or lead < last[k]['lead']: last[k] = dict(ticker=r['ticker'], side='yes', lead=lead, ask=float(a), bid=float(b), model_p=float(r['model_p']), cal_p=None if r.get('cal_p') is None else float(r['cal_p']), mkt=r['market'], event=r['event'], player=r['ticker'].rsplit('-', 1)[0], game=r['event'], legdate=d)
    return list(last.values())
def attach(rows):
    L = E286.ladders({r['event'] for r in rows}); fits = {}; xmap = {}; out = []; cov = collections.Counter()
    for key, q in L.items():
        f = E286.fit(q, 1.5 if 'KXNBA3PT' in key[0] else 5.0)
        if f: fits[key] = f; xmap[key] = {tk: v[2] for tk, v in q.items()}
    for r in rows:
        key = (r['event'], r['player']); f = fits.get(key)
        if not f or r['ticker'] not in xmap[key]: cov['no_ladder_fit_' + r['mkt']] += 1; continue
        pl = float(1 - ndtr((xmap[key][r['ticker']] - f['mu']) / f['sd'])); out.append(dict(r, p_ladder=pl, gap=r['model_p'] - pl, fit_rmse=f['rmse'])); cov['ok'] += 1
    return out, cov
def desc(S):
    c = M.mean_cell(S)
    if len(S) >= 3:
        for k in ('model_p', 'p_ladder'):
            if all(k in x for x in S): m, ci = X.boot_mean([x['y'] - x[k] for x in S], [x['game'] for x in S]); c[f'hit_minus_{k}_pp'] = X.pp(m); c[f'CI_hit_minus_{k}'] = [X.pp(ci[0]), X.pp(ci[1])]
    return c
def fr(L, label):
    Fl = [x for x in L if x['gap'] >= G6]; R_ = [x for x in L if x['gap'] < G6]
    o = dict(label=label, FLAGGED_minus_REST=dict(M.diff_cell(Fl, R_), n_flagged=len(Fl), n_rest=len(R_)), FLAGGED=desc(Fl), REST=desc(R_))
    o['FLAGGED_by_ask_desc'] = {nm: desc([x for x in Fl if lo <= x['ask'] < hi]) for nm, lo, hi in (('lt_.80', 0, .80), ('.80-.85', .80, .85), ('ge_.85', .85, 1.01))}
    if Fl and 'mkt' in Fl[0]: o['FLAGGED_by_market_desc'] = {mk: desc([x for x in Fl if x['mkt'] == mk]) for mk in sorted({x['mkt'] for x in Fl})}
    return o
def v336a_rows(rows):
    return [dict(r, side='yes') for r in rows if r.get('mkt') == 'SPREAD' and (r.get('side') or '').lower() == 'yes' and r.get('gap') is not None]
def insample():
    res, voids = resall(); out = dict(run_at=F.now_pt(), label='IN-SAMPLE; P1 = Exp 286 population (Dec 3-9, bin chosen after seeing it); V-336a Dec 1-9 (Scout #272 saw it). Descriptive only, TOO SHORT.')
    rows = tracker('2026-12-03', '2026-12-09'); A, cov = attach(rows); trk = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): trk[r['ticker']] = r['result']
    S, un = V.settle_tracker(A, trk, res, voids, 'exp293'); out['coverage_P1'] = dict(cov, rows=len(rows), settled=len(S), unsettled=un); out['P1_NBA_YES'] = fr(S, 'in-sample Exp 286 population')
    ev = V.fit_events({k: v for k, v in json.load(open(os.path.join(H, 'exp281_data', 'extract_since_dec1.json'))).items() if v['date'] <= '2026-12-09'}); r279, _ = V.tracker_rows('2026-12-01', '2026-12-09'); A2, _ = V.attach(r279, ev)
    S2, un2 = V.settle_tracker(v336a_rows(A2), trk, res, voids, 'exp293s'); out['V336a_CBB_SPREAD_YES'] = fr(S2, 'in-sample V-336a'); out['V336a_unsettled'] = un2; out['m_cells'] = 2
    json.dump(out, open(os.path.join(H, 'exp293_results.json'), 'w'), indent=1, default=float); print('ok')
def freeze():
    os.makedirs(FW, exist_ok=True); today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); fp = os.path.join(FW, 'frozen.jsonl'); have = set()
    if os.path.exists(fp): have = {(json.loads(l)['ticker'], json.loads(l)['side']) for l in open(fp) if l.strip()}
    rows = [r for r in tracker(FWD0, '9999') if r['legdate'] < today and (r['ticker'], r['side']) not in have]; n = 0; cov = {}
    if rows:
        A, cov = attach(rows)
        with open(fp, 'a') as fh:
            for x in A: fh.write(json.dumps(dict(x, frozen_at=F.now_pt())) + '\n'); n += 1
    log = dict(ts=F.now_pt(), cmd='freeze', new_legs=n, cov=dict(cov), total_frozen=len(have) + n); open(os.path.join(FW, 'freeze_log.jsonl'), 'a').write(json.dumps(log) + '\n'); print(json.dumps(log))
def score():
    os.makedirs(FW, exist_ok=True); out = dict(ts=F.now_pt()); today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); res, voids = resall(); trk = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): trk[r['ticker']] = r['result']
    out['gates'] = {}
    for key, fp, need in (('P1', os.path.join(FW, 'frozen.jsonl'), 100), ('V336a', os.path.join(H, 'exp279_forward', 'frozen.jsonl'), 100)):
        rows = [json.loads(l) for l in open(fp) if l.strip()] if os.path.exists(fp) else []
        rows = [r for r in rows if FWD0 <= r['legdate'] < today]
        if key == 'V336a': rows = v336a_rows(rows)
        if not rows: out[key] = dict(note='no frozen legs yet'); continue
        S, un = V.settle_tracker(rows, trk, res, voids, 'exp293_fwd'); c = fr(S, key); c['unsettled'] = un; out[key] = c
        Fl = [x for x in S if x['gap'] >= G6]; nd = len({x['legdate'] for x in Fl}); g = dict(n_dates=nd, n_flagged=len(Fl), gate_met=bool(nd >= 14 and len(Fl) >= need)); lf = os.path.join(FW, f'LOOK_{key}.json'); d = c['FLAGGED_minus_REST']
        if g['gate_met'] and not os.path.exists(lf) and d.get('CI95_game'):
            g['verdict'] = 'KEEP' if d['CI95_game'][0] > 0 else ('KILL' if d['diff_c'] <= 0 else 'INCONCLUSIVE'); json.dump(dict(gate=g, cell=c, ts=out['ts']), open(lf, 'w'), indent=1, default=float)
        out['gates'][key] = g
    open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:2000])
if __name__ == '__main__': dict(insample=insample, freeze=freeze, score=score)[sys.argv[1]]()
