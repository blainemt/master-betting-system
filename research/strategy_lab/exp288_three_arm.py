#!/usr/bin/env python3
"""Exp 288 (Scout #274 three-arm CBB total mean shadow). Spec exp288_SPEC_scout274_three_arm.md (hash exp288_SHA256.txt). PAPER; read-only on forecasts/tracker/data/cbb.
Repo root:
  python3 research/strategy_lab/exp288_three_arm.py insample   tip dates Dec 3-9 (labelled IN-SAMPLE) -> exp288_results.json
  python3 research/strategy_lab/exp288_three_arm.py freeze     finished games, tip >= Dec 10, close present -> exp288_forward/frozen.jsonl (write-once per leg)
  python3 research/strategy_lab/exp288_three_arm.py score      cells on frozen legs; one look at >= 14 dates AND >= 1,000 legs AND >= 150 games -> exp288_forward/LOOK.json"""
import os, sys, json, math, datetime, collections, warnings
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.path.insert(0, os.path.join(H, '..', 'bugs')); sys.dont_write_bytecode = True; warnings.filterwarnings('ignore')
import numpy as np, pandas as pd
import exp278_veto as V
M, X, E65, F = V.M, V.X, V.E65, V.F; ROOT = E65.ROOT; PT = E65.PT; FW = os.path.join(H, 'exp288_forward'); FWD0 = '2026-12-10'; SEED = 20261209; W = 0.2
Phi = lambda z: 0.5 * (1 + math.erf(z / math.sqrt(2)))
def forecasts():
    latest = {}
    for l in open(os.path.join(ROOT, 'research', 'cbb_track_2026-11-30', 'shadow', 'forecasts.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('record_type') != 'forecast' or r.get('dry_run') or r.get('mean_total') is None or r.get('sd_total') is None: continue
        if r.get('observed_at', '') > r.get('start_utc', 'z'): continue
        k = str(r['game_id'])
        if k not in latest or r['run_id'] > latest[k]['run_id']: latest[k] = r
    return latest
def closes():
    c = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'closing_lines.parquet')).dropna(subset=['total']).sort_values('priority').drop_duplicates('game_id'); c['game_id'] = c.game_id.astype(str); return dict(zip(c.game_id, c.total.astype(float)))
def finals():
    g = pd.read_parquet(os.path.join(ROOT, 'data', 'cbb', 'games.parquet'), columns=['game_id', 'final']); return set(g[g.final == True].game_id.astype(str))
def tracker_total(lo, hi):
    res = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
        try: r = json.loads(l)
        except Exception: continue
        if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
    last = {}
    for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'log.jsonl')):
        if '"ncaab"' not in l or '"total"' not in l: continue
        try: r = json.loads(l)
        except Exception: continue
        if r.get('sport') != 'ncaab' or r.get('market') != 'total' or not r.get('tip') or not r.get('logged_at') or r.get('threshold') is None: continue
        a, b = r.get('ask'), r.get('bid')
        if a is None or b is None or a <= b or not (0.70 <= a <= 0.97) or not (0.03 < (a + b) / 2 < 0.97) or r.get('model_p') is None: continue
        lead = (X.ep(r['tip'].replace('Z', '+00:00')) - X.ep(r['logged_at'].replace('Z', '+00:00'))) / 3600
        if lead <= 0 or lead > 3: continue
        d = datetime.datetime.fromisoformat(r['tip'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d')
        if not (lo <= d <= hi): continue
        k = (r['ticker'], r['side'].lower())
        if k not in last or lead < last[k]['lead']: last[k] = dict(ticker=r['ticker'], side=r['side'].lower(), lead=lead, ask=float(a), bid=float(b), model_p_tracker=float(r['model_p']), X=float(r['threshold']), game_id=str(r['game_id']), game=str(r['game_id']), legdate=d)
    return list(last.values()), res
def arms(rows, fc, cl, cov, need_final=None):
    out = []
    for r in rows:
        f = fc.get(r['game_id']); c = cl.get(r['game_id'])
        if f is None: cov['no_forecast'] += 1; continue
        if c is None: cov['no_close'] += 1; continue
        if need_final is not None and r['game_id'] not in need_final: cov['game_not_final'] += 1; continue
        sd = float(f['sd_total']); mm = float(f['mean_total']); sh = c + W * (mm - c); pv = lambda m: 1 - Phi((r['X'] - m) / sd)
        P = {k: (pv(m) if r['side'] == 'yes' else 1 - pv(m)) for k, m in (('model', mm), ('close', c), ('shrunk', sh))}
        out.append(dict(r, sd=sd, mean_model=mm, close=c, p_model=P['model'], p_close=P['close'], p_shrunk=P['shrunk'])); cov['ok'] += 1
    return out
def ll(y, p): p = min(max(p, 1e-4), 1 - 1e-4); return -(y * math.log(p) + (1 - y) * math.log(1 - p))
def rk():
    import settle_status as SS
    res, voids = SS.load_known(); r2, _ = E65.results()
    for k, v in r2.items(): res.setdefault(k, v)
    return res, voids
def cells(rows, trk, res, voids):
    S, un = V.settle_tracker(rows, trk, res, voids, 'exp288')
    for x in S:
        x['ll_m'] = ll(x['y'], x['p_model']); x['ll_c'] = ll(x['y'], x['p_close']); x['ll_s'] = ll(x['y'], x['p_shrunk'])
    def cell(L, a, b, label):
        if len(L) < 5: return dict(label=label, n=len(L), note='too few')
        for x in L: x['_d'] = x[a] - x[b]
        m, ci = X.boot_mean([x['_d'] for x in L], [x['game'] for x in L]); dd = sorted({x['legdate'] for x in L})
        return dict(label=label, n=len(L), n_games=len({x['game'] for x in L}), date_min=dd[0], date_max=dd[-1], n_days=len(dd), flag='ok' if len(dd) >= 14 else 'TOO SHORT', mean_ll_diff=round(float(m), 5), CI95_game=[round(float(ci[0]), 5), round(float(ci[1]), 5)])
    Y = [x for x in S if x['side'] == 'yes']; N = [x for x in S if x['side'] == 'no']
    out = dict(unsettled=un, settled=len(S)); out['D1_PRIMARY_LLmodel_minus_LLclose'] = cell(S, 'll_m', 'll_c', 'positive = close better'); out['D2_LLmodel_minus_LLshrunk'] = cell(S, 'll_m', 'll_s', 'positive = shrunk better'); out['D3_LLshrunk_minus_LLclose'] = cell(S, 'll_s', 'll_c', 'positive = close better')
    out['D1_YES_over'] = cell(Y, 'll_m', 'll_c', 'D1 YES (over legs)'); out['D1_NO_under'] = cell(N, 'll_m', 'll_c', 'D1 NO (under legs)'); out['cells'] = 5
    desc = {}
    for nm, L in (('YES_over', Y), ('NO_under', N)):
        if len(L) < 5: continue
        d = dict(n=len(L), games=len({x['game'] for x in L}), hit=round(float(np.mean([x['y'] for x in L])), 4), mean_ask=round(float(np.mean([x['ask'] for x in L])), 4))
        for k in ('model', 'close', 'shrunk'):
            L2 = [dict(x, _r=x['y'] - x['p_' + k]) for x in L]; m, ci = X.boot_mean([x['_r'] for x in L2], [x['game'] for x in L2]); d['hit_minus_p_' + k + '_pp'] = round(100 * float(m), 2); d['CI_' + k] = [round(100 * float(ci[0]), 2), round(100 * float(ci[1]), 2)]; d['mean_p_' + k] = round(float(np.mean([x['p_' + k] for x in L])), 4)
        desc[nm] = d
    out['descriptive_side_split'] = desc; out['mean_model_minus_close_pts'] = round(float(np.mean([x['mean_model'] - x['close'] for x in S])), 3) if S else None
    out['mean_LL'] = dict(model=round(float(np.mean([x['ll_m'] for x in S])), 5), close=round(float(np.mean([x['ll_c'] for x in S])), 5), shrunk=round(float(np.mean([x['ll_s'] for x in S])), 5)) if S else None
    return out, S
def insample():
    rows, trk = tracker_total('2026-12-03', '2026-12-09'); cov = collections.Counter(); R = arms(rows, forecasts(), closes(), cov); res, voids = rk(); o, S = cells(R, trk, res, voids)
    o = dict(run_at=F.now_pt(), label='IN-SAMPLE tip dates Dec 3-9, TOO SHORT, not independent of Scout #274/#271/#273', coverage=dict(cov, tracker_total_legs=len(rows)), **o)
    json.dump(o, open(os.path.join(H, 'exp288_results.json'), 'w'), indent=1, default=float); print(json.dumps(o, default=float)[:300])
def freeze():
    os.makedirs(FW, exist_ok=True); fp = os.path.join(FW, 'frozen.jsonl'); have = set()
    if os.path.exists(fp): have = {(json.loads(l)['ticker'], json.loads(l)['side']) for l in open(fp) if l.strip()}
    today = datetime.datetime.now(PT).strftime('%Y-%m-%d'); rows, _ = tracker_total(FWD0, '9999'); rows = [r for r in rows if (r['ticker'], r['side']) not in have]; cov = collections.Counter(); R = arms(rows, forecasts(), closes(), cov, need_final=finals()); n = 0
    with open(fp, 'a') as fh:
        for x in R: fh.write(json.dumps(dict(x, frozen_at=F.now_pt())) + '\n'); n += 1
    log = dict(ts=F.now_pt(), cmd='freeze', new_legs=n, cov=dict(cov), total_frozen=len(have) + n); open(os.path.join(FW, 'freeze_log.jsonl'), 'a').write(json.dumps(log) + '\n'); print(json.dumps(log))
def score():
    os.makedirs(FW, exist_ok=True); fp = os.path.join(FW, 'frozen.jsonl'); out = dict(ts=F.now_pt())
    if not os.path.exists(fp) or os.path.getsize(fp) == 0: out['note'] = 'no frozen legs yet'
    else:
        rows = [json.loads(l) for l in open(fp) if l.strip()]; trk = {}
        for l in open(os.path.join(ROOT, 'research', 'forward_tracker', 'results.jsonl')):
            try: r = json.loads(l)
            except Exception: continue
            if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): trk[r['ticker']] = r['result']
        res, voids = rk(); o, S = cells(rows, trk, res, voids); nd = len({x['legdate'] for x in S}); ng = len({x['game'] for x in S}); o['gate'] = dict(n_dates=nd, n_legs=len(S), n_games=ng, gate_met=bool(nd >= 14 and len(S) >= 1000 and ng >= 150)); out.update(o); lf = os.path.join(FW, 'LOOK.json')
        if o['gate']['gate_met'] and not os.path.exists(lf):
            d1 = o['D1_PRIMARY_LLmodel_minus_LLclose']; out['verdict'] = 'KILL close-anchor' if d1['mean_ll_diff'] <= -0.001 else ('SUPPORT close-anchor' if d1['mean_ll_diff'] > 0 and d1['CI95_game'][0] > 0 else 'INCONCLUSIVE'); json.dump(out, open(lf, 'w'), indent=1, default=float)
    open(os.path.join(FW, 'score_log.jsonl'), 'a').write(json.dumps(out, default=float) + '\n'); print(json.dumps(out, default=float)[:1800])
if __name__ == '__main__': dict(insample=insample, freeze=freeze, score=score)[sys.argv[1]]()
