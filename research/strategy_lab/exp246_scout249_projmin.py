#!/usr/bin/env python3
"""Exp 246: Scout #249 proj_min >= 34 NBA YES back-check. Spec exp246_SPEC_scout249_projmin.md (hash exp246_SHA256.txt). PAPER, read-only.
  python3 exp246_scout249_projmin.py extract | score"""
import os, sys, json, re, sqlite3, hashlib, datetime, collections
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); sys.dont_write_bytecode = True
import numpy as np
import exp225_drift_dose as X
import exp239_nba_threes_tails as A9
import exp240_nba_yes_lean as E
ROOT = os.path.abspath(os.path.join(H, '..', '..')); PRED = os.path.join(ROOT, 'data', 'predictions'); D = os.path.join(H, 'exp246_data'); MAP = os.path.join(D, 'ticker_player.json'); PT = A9.PT
BINS = [('[0,24)', 0, 24), ('[24,30)', 24, 30), ('[30,34)', 30, 34), ('[34,inf)', 34, 1e9)]
class Reg: n = 0
def norm(s): return re.sub(r'[^a-z]', '', (s or '').lower())
def extract():
    os.makedirs(D, exist_ok=True); c = sqlite3.connect(A9.DB, uri=True, timeout=60)
    q = "select ticker, max(player), max(player_norm), max(event_id) from kalshi_ladder_snapshot where league='nba' and series in ('KXNBAPTS','KXNBAREB','KXNBAAST','KXNBA3PT') and start_utc >= '2026-10-21' and start_utc < '2026-12-03T00:00' group by ticker"
    m = {t: [p, pn, ev] for t, p, pn, ev in c.execute(q)}; json.dump(m, open(MAP, 'w'))
    h = hashlib.sha256(open(MAP, 'rb').read()).hexdigest(); open(os.path.join(D, 'HASHES.txt'), 'w').write(f"{h}  exp246_data/ticker_player.json  {os.path.getsize(MAP)} bytes\n"); print('tickers', len(m), h)
def preds():
    P = {}
    for d0 in range(0, 45):
        d = (datetime.date(2026, 10, 21) + datetime.timedelta(days=d0)).isoformat(); f = os.path.join(PRED, f'nba_{d}.json')
        if not os.path.exists(f): continue
        j = json.load(open(f)); byev = {}; byname = collections.defaultdict(list)
        for k, v in (j.get('players') or {}).items():
            pm = v.get('projected_minutes')
            if pm is None: continue
            nm = norm(v.get('display') or k); byev[(str(v.get('event_id')), nm)] = float(pm); byname[nm].append(float(pm))
        P[d] = dict(generated=j.get('generated'), byev=byev, byname=byname)
    return P
def legs():
    res, scal = A9.load_results(); U, d = E.universe(E.NBA, E.STATS); S, miss = E.settle(U, res); lead = {r['ticker']: r['lead_h'] for r in d['legs']}; mp = json.load(open(MAP)); P = preds(); c = collections.Counter(); out = []
    for x in S:
        x['lead_h'] = lead.get(x['ticker']); pf = P.get(x['legdate'])
        if pf is None: c['no_prediction_file_for_date'] += 1; continue
        if not pf['generated'] or X.ep(pf['generated'].replace('Z', '+00:00')) >= A9.T(x['start_utc']): c['prediction_generated_after_start'] += 1; continue
        m = mp.get(x['ticker'])
        if not m: c['no_player_map'] += 1; continue
        nm = norm(m[0]) or norm(m[1]); pm = pf['byev'].get((str(m[2]), nm))
        if pm is None:
            cand = pf['byname'].get(nm, [])
            if len(cand) == 1: pm = cand[0]; c['joined_by_name_only'] += 1
        if pm is None: c['unjoined_player'] += 1; continue
        x['proj_min'] = pm; out.append(x)
    c['settled_universe'] = len(S); c['joined'] = len(out); return out, dict(c)
def cl(S, label, f):
    Reg.n += 1
    if not S: return dict(label=label, n=0)
    g = [x['game'] for x in S]; dd = [x['legdate'] for x in S]; v = [f(x) for x in S]; m, cg = X.boot_mean(v, g); _, cd = X.boot_mean(v, dd)
    return dict(label=label, n=len(S), n_games=len(set(g)), date_min=min(dd), date_max=max(dd), n_days=len(set(dd)), flag='TOO SHORT (n_days<14)' if len(set(dd)) < 14 else 'ok', hit=round(float(np.mean([x['y'] for x in S])), 4), mid=round(float(np.mean([x['mid'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4), mean_proj_min=round(float(np.mean([x['proj_min'] for x in S])), 2), value=X.pp(m), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
def contrast(A, B, label, f):
    Reg.n += 1
    if not A or not B: return dict(label=label, n_a=len(A), n_b=len(B))
    d, cg = X.boot_diff([f(x) for x in A], [x['game'] for x in A], [f(x) for x in B], [x['game'] for x in B]); _, cd = X.boot_diff([f(x) for x in A], [x['legdate'] for x in A], [f(x) for x in B], [x['legdate'] for x in B])
    dd = sorted({x['legdate'] for x in A + B})
    return dict(label=label, n_a=len(A), n_b=len(B), n_games=len({x['game'] for x in A + B}), date_min=dd[0], date_max=dd[-1], n_days=len(dd), diff=X.pp(d), CI95_game=[X.pp(cg[0]), X.pp(cg[1])], CI95_date=[X.pp(cd[0]), X.pp(cd[1])])
def score():
    Reg.n = 0; S, cnt = legs(); hm = lambda x: x['y'] - x['mid']; ee = lambda x: x['e']; out = dict(spec='exp246_SPEC_scout249_projmin.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), counts=cnt)
    out['bins_hit_minus_mid_pp'] = {nm: cl([x for x in S if lo <= x['proj_min'] < hi], f'proj_min {nm} hit-mid', hm) for nm, lo, hi in BINS}
    A = [x for x in S if x['proj_min'] >= 34]; B = [x for x in S if x['proj_min'] < 34]
    out['e_at_ask_c'] = {'34+': cl(A, '34+ e at ask', ee), 'rest': cl(B, 'rest e at ask', ee)}
    out['PRIMARY_34plus_minus_rest_hit_minus_mid_pp'] = contrast(A, B, '34+ minus rest hit-mid', hm); out['contrast_e_c'] = contrast(A, B, '34+ minus rest e at ask', ee)
    sc = []
    for th in (32, 34, 36):
        for ld in (3, 6):
            for st in ('all4', 'pts_reb_ast'):
                W = [x for x in S if x['lead_h'] is not None and x['lead_h'] <= ld and (st == 'all4' or E.STATS[x['series']] != 'threes')]
                r = contrast([x for x in W if x['proj_min'] >= th], [x for x in W if x['proj_min'] < th], f'spec th{th} lead<={ld}h {st}', hm); r.update(th=th, lead=ld, stats=st); sc.append(r)
    p = out['PRIMARY_34plus_minus_rest_hit_minus_mid_pp']; sgn = 1 if (p.get('diff') or 0) > 0 else -1
    same = sum(1 for r in sc if r.get('diff') is not None and r['diff'] * sgn > 0); clear = sum(1 for r in sc if r.get('diff') is not None and ((sgn > 0 and r['CI95_game'][0] > 0) or (sgn < 0 and r['CI95_game'][1] < 0)))
    out['spec_curve'] = dict(specs=sc, n_specs=len(sc), share_same_sign=round(same / len(sc), 3), share_CI_clear=round(clear / len(sc), 3), freeze_worthy=bool(same / len(sc) >= 0.75 and clear / len(sc) >= 0.25))
    if p.get('diff') is None: v = 'NO DATA'
    elif p['diff'] <= 0: v = 'KILLED'
    elif p['CI95_game'][0] > 0 and p['CI95_date'][0] > 0: v = 'SUPPORTED'
    else: v = 'INCONCLUSIVE'
    out['verdict'] = dict(primary=v, freeze_forward_shadow=bool(v == 'SUPPORTED' and out['spec_curve']['freeze_worthy'])); out['m'] = dict(cells=Reg.n)
    json.dump(out, open(os.path.join(H, 'exp246_scout249_projmin_results.json'), 'w'), indent=1, default=float)
    t = [f"# Exp 246 ({out['run_at']}) scout249 proj_min back-check; cells {Reg.n}", f"counts {cnt}", f"VERDICT {out['verdict']}", '']
    for k in ('bins_hit_minus_mid_pp', 'e_at_ask_c'):
        for nm, r in out[k].items(): t.append(f"- {k} {nm}: {json.dumps(r)}")
    t += [f"- PRIMARY: {json.dumps(p)}", f"- e contrast: {json.dumps(out['contrast_e_c'])}", f"- spec curve: same-sign {out['spec_curve']['share_same_sign']}, CI-clear {out['spec_curve']['share_CI_clear']}, freeze-worthy {out['spec_curve']['freeze_worthy']}"]
    t += [f"  - th{r['th']} <= {r['lead']}h {r['stats']}: n {r.get('n_a')}/{r.get('n_b')} diff {r.get('diff')} game {r.get('CI95_game')} date {r.get('CI95_date')}" for r in sc]
    open(os.path.join(H, 'exp246_scout249_projmin_results.md'), 'w').write('\n'.join(t) + '\n'); print('\n'.join(t))
if __name__ == '__main__':
    c = sys.argv[1] if len(sys.argv) > 1 else ''
    {'extract': extract, 'score': score}.get(c, lambda: print(__doc__))()
