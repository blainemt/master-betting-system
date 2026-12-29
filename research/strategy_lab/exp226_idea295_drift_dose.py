"""Exp 226 IDEA-295 drift dose-response (spec exp226_SPEC_idea295.md, hash in exp226_SHA256.txt). PAPER, read-only on tracker files.
Writes exp226_idea295_results.json only."""
import json, os, numpy as np
from datetime import datetime, timezone, timedelta
H = os.path.dirname(os.path.abspath(__file__)); FT = os.path.join(H, '..', 'forward_tracker')
PT = timezone(timedelta(hours=-8)); T = lambda s: datetime.fromisoformat(s.replace('Z', '+00:00'))
res = {}
for l in open(os.path.join(FT, 'results.jsonl')):
    try: r = json.loads(l)
    except Exception: continue
    if r.get('status') in ('finalized', 'settled') and r.get('result') in ('yes', 'no'): res[r['ticker']] = r['result']
E_, L_ = {}, {}
for l in open(os.path.join(FT, 'log.jsonl')):
    try: r = json.loads(l)
    except Exception: continue
    tk = r.get('ticker'); a, b = r.get('ask'), r.get('bid')
    if tk not in res or a is None or b is None or not r.get('tip') or not r.get('logged_at'): continue
    tip = T(r['tip']); lead = (tip - T(r['logged_at'])).total_seconds() / 3600
    if lead <= 0: continue
    k = (tk, r.get('side')); rec = dict(lead=lead, a=a, b=b, sport=r.get('sport'), market=r.get('market'), y=1 if res[tk] == r.get('side') else 0,
        game=r.get('game_id') or r.get('event'), d=tip.astimezone(PT).date().isoformat(), series=tk.split('-')[0])
    if lead >= 8 and (k not in E_ or lead > E_[k]['lead']): E_[k] = rec
    if lead <= 3 and (k not in L_ or lead < L_[k]['lead']): L_[k] = rec
rows = []
for k, e in E_.items():
    l = L_.get(k)
    if not l or e['b'] <= 0 or l['b'] <= 0 or e['a'] - e['b'] > 0.06 + 1e-9 or l['a'] - l['b'] > 0.06 + 1e-9: continue
    if not ('2026-12-03' <= l['d'] <= '2026-12-08'): continue
    dc = round(100 * ((l['a'] + l['b']) / 2 - (e['a'] + e['b']) / 2), 4); a = l['a']
    rows.append(dict(dc=dc, a=a, mid=(l['a'] + l['b']) / 2, y=l['y'], e=l['y'] - a - 0.07 * a * (1 - a), game=l['game'], d=l['d'], sport=l['sport'], market=l['market'], series=l['series']))
def binof(dc):
    if dc <= -6: return 'F6'
    if dc <= -4: return 'F4'
    if dc <= -2: return 'F2'
    if dc < 2: return 'FLAT'
    if dc < 4: return 'S2'
    if dc < 6: return 'S4'
    return 'S6'
CEN = dict(F6=-7, F4=-5, F2=-3, FLAT=0, S2=3, S4=5, S6=7); ORDER = list(CEN)
for r in rows: r['bin'] = binof(r['dc']); r['x'] = CEN[r['bin']]
rng = np.random.default_rng(295); B = 2000
def slope(v):
    x = np.array([r['x'] for r in v], float); y = np.array([r['e'] for r in v], float)
    if len(v) < 3 or x.var() == 0: return None
    return float(((x - x.mean()) * (y - y.mean())).sum() / ((x - x.mean()) ** 2).sum())
def boot(v, stat, key):
    cl = {}
    for r in v: cl.setdefault(r[key], []).append(r)
    ks = list(cl); out = []
    if len(ks) < 2: return None
    for _ in range(B):
        s = [r for kk in rng.choice(len(ks), len(ks)) for r in cl[ks[kk]]]; t = stat(s)
        if t is not None: out.append(t)
    return [round(float(np.percentile(out, 2.5)), 5), round(float(np.percentile(out, 97.5)), 5)] if out else None
mean_e = lambda v: float(np.mean([r['e'] for r in v])) if v else None
def summ(v):
    if not v: return dict(n=0)
    return dict(n=len(v), games=len({r['game'] for r in v}), dates=len({r['d'] for r in v}), mean_drift_c=round(float(np.mean([r['dc'] for r in v])), 2),
        hit=round(float(np.mean([r['y'] for r in v])), 4), late_ask=round(float(np.mean([r['a'] for r in v])), 4), hit_minus_mid_pp=round(100 * float(np.mean([r['y'] - r['mid'] for r in v])), 2),
        e_pp=round(100 * mean_e(v), 2), e_ci_game_pp=[round(100 * c, 2) for c in (boot(v, mean_e, 'game') or [])], e_ci_date_pp=[round(100 * c, 2) for c in (boot(v, mean_e, 'd') or [])])
P = [r for r in rows if 0.70 <= r['a'] < 0.99]
out = dict(n_rows_all_asks=len(rows), n_primary=len(P), bins={b: summ([r for r in P if r['bin'] == b]) for b in ORDER})
sl = slope(P); out['slope_e_per_c'] = dict(est_pp_per_c=round(100 * sl, 4) if sl is not None else None, ci_game=[round(100 * c, 4) for c in (boot(P, slope, 'game') or [])], ci_date=[round(100 * c, 4) for c in (boot(P, slope, 'd') or [])])
h1 = [r for r in P if r['d'] <= '2026-12-05']; h2 = [r for r in P if r['d'] >= '2026-12-06']
out['halves'] = dict(dec3_5=dict(n=len(h1), slope_pp_per_c=round(100 * slope(h1), 4) if slope(h1) is not None else None), dec6_8=dict(n=len(h2), slope_pp_per_c=round(100 * slope(h2), 4) if slope(h2) is not None else None))
fd = [r for r in P if r['dc'] <= -4]; out['faded_le_-4'] = summ(fd)
eF, eF2, eFD = mean_e([r for r in P if r['bin'] == 'FLAT']), mean_e([r for r in P if r['bin'] == 'F2']), mean_e(fd)
ci = out['slope_e_per_c']['ci_game']
crit = dict(slope_neg_ci_upper_lt0=bool(sl is not None and sl < 0 and ci and ci[1] < 0), ordering_flat_le_F2_le_faded=bool(None not in (eF, eF2, eFD) and eF <= eF2 <= eFD),
    halves_both_neg=bool(out['halves']['dec3_5']['slope_pp_per_c'] is not None and out['halves']['dec6_8']['slope_pp_per_c'] is not None and out['halves']['dec3_5']['slope_pp_per_c'] < 0 and out['halves']['dec6_8']['slope_pp_per_c'] < 0))
out['criteria'] = crit; out['verdict_dose_response'] = 'PASS' if all(crit.values()) else 'FAIL'
f = out['faded_le_-4']; out['ticket_use_bar'] = 'MET' if f.get('n') and f['e_pp'] > 0 and f['e_ci_game_pp'] and f['e_ci_game_pp'][0] > 0 and f['e_ci_date_pp'] and f['e_ci_date_pp'][0] > 0 else 'NOT MET (shadow only)'
st = [r for r in rows if 0.80 <= r['a'] < 0.99 and r['dc'] >= 4]; fl80 = [r for r in rows if 0.80 <= r['a'] < 0.99 and r['bin'] == 'FLAT']
out['V295a_steamed_into_80s_removed'] = summ(st); out['V295a_flat_80s_kept'] = summ(fl80)
nh = [r for r in P if r['series'] == 'KXNHLPTS']; out['V295b_nhl_pts'] = dict(bins={b: summ([r for r in nh if r['bin'] == b]) for b in ORDER}, slope_pp_per_c=round(100 * slope(nh), 4) if slope(nh) is not None else None, ci_game=[round(100 * c, 4) for c in (boot(nh, slope, 'game') or [])])
# naive p for Holm (two-sided, normal approx from game bootstrap) recorded descriptively
json.dump(out, open(os.path.join(H, 'exp226_idea295_results.json'), 'w'), indent=1)
print(json.dumps(out, indent=1))
