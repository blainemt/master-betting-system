#!/usr/bin/env python3
"""Exp 243: Scout #217 NFL receptions floors by yds/rec ratio on 2026 Kalshi near-tip ladders. Spec exp243_SPEC_scout217_nfl_rec_ypr.md (hash exp243_SHA256.txt).
PAPER, read-only. Writes only exp243_scout217_nfl_rec_ypr_results.json/.md.
  python3 exp243_scout217_nfl_rec_ypr.py score"""
import os, sys, json, datetime, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__))
SNAP = os.path.join(H, 'exp229_data', 'neartip_snapshots.json')
RES = [os.path.join(H, 'exp229_data', 'event_results.jsonl'), os.path.join(H, 'exp230_data', 'event_results_extra.jsonl')]
PUB = os.path.join(H, 'pools', 'results_public_cache.jsonl')
PT = datetime.timezone(datetime.timedelta(hours=-8)); M_START = None; SEED = 243; B = 2000
def e_leg(y, a): return y - a - 0.07 * a * (1 - a)
def load_results():
    res = {}
    for p in RES:
        if not os.path.exists(p): continue
        for l in open(p):
            if not l.strip(): continue
            j = json.loads(l)
            for t, m in (j.get('markets') or {}).items():
                if m.get('status') in ('finalized', 'settled') and m.get('result') in ('yes', 'no'): res[t] = m['result']
                elif m.get('result') == 'scalar': res.setdefault(t, 'scalar')
    if os.path.exists(PUB):
        for l in open(PUB):
            try: t = json.loads(l); res.setdefault(t['ticker'], t['result'])
            except Exception: pass
    return res
def median_from_ladder(pts):
    pts = sorted(pts); r = [p[0] for p in pts]; m = [p[1] for p in pts]
    for i in range(1, len(m)): m[i] = min(m[i], m[i - 1])
    for i in range(1, len(m)):
        if m[i - 1] >= 0.5 > m[i]:
            return r[i - 1] + (m[i - 1] - 0.5) / (m[i - 1] - m[i]) * (r[i] - r[i - 1])
    return None
def boot(groups_vals, seed=SEED, alpha=(2.5, 97.5, 5, 95)):
    """groups_vals: dict game -> list of values. returns mean and percentiles of cluster bootstrap mean."""
    G = list(groups_vals); S = np.array([sum(groups_vals[g]) for g in G]); N = np.array([len(groups_vals[g]) for g in G], float)
    rng = np.random.default_rng(seed); ii = rng.integers(0, len(G), (B, len(G))); bs = S[ii].sum(1) / N[ii].sum(1)
    return float(S.sum() / N.sum()), [float(np.percentile(bs, a)) for a in alpha]
def boot_gap(A, Bv, key, seed=SEED):
    """LOW minus HIGH, resampling clusters jointly (cluster = key)."""
    cl = sorted({x[key] for x in A} | {x[key] for x in Bv}); ix = {c: i for i, c in enumerate(cl)}; K = len(cl)
    Sa, Na, Sb, Nb = np.zeros(K), np.zeros(K), np.zeros(K), np.zeros(K)
    for x in A: Sa[ix[x[key]]] += x['hm']; Na[ix[x[key]]] += 1
    for x in Bv: Sb[ix[x[key]]] += x['hm']; Nb[ix[x[key]]] += 1
    rng = np.random.default_rng(seed); ii = rng.integers(0, K, (B, K))
    bs = Sa[ii].sum(1) / np.where(Na[ii].sum(1) > 0, Na[ii].sum(1), np.nan) - Sb[ii].sum(1) / np.where(Nb[ii].sum(1) > 0, Nb[ii].sum(1), np.nan)
    pt = Sa.sum() / Na.sum() - Sb.sum() / Nb.sum()
    return float(pt), [float(np.nanpercentile(bs, a)) for a in (2.5, 97.5, 5, 95)]
def pp(x): return round(100 * x, 2)
def cell(S, label, what='hm'):
    if not S: return dict(label=label, n=0)
    gv = collections.defaultdict(list)
    for x in S: gv[x['game']].append(x[what])
    m, ci = boot(gv); dd = sorted({x['legdate'] for x in S})
    return dict(label=label, metric='hit_minus_mid_pp' if what == 'hm' else 'e_at_ask_after_fees_c', n=len(S), n_games=len(gv), n_days=len(dd), date_min=dd[0], date_max=dd[-1], flag='TOO SHORT (n_days<14)' if len(dd) < 14 else 'ok',
                hit=round(float(np.mean([x['y'] for x in S])), 4), mid=round(float(np.mean([x['mid'] for x in S])), 4), ask=round(float(np.mean([x['ask'] for x in S])), 4),
                mean_ypr=round(float(np.mean([x['ypr'] for x in S])), 2), mean_rec_med=round(float(np.mean([x['rec_med'] for x in S])), 2),
                value=pp(m), CI95_game=[pp(ci[0]), pp(ci[1])], CI90_game=[pp(ci[2]), pp(ci[3])])
def gap(A, Bv, label):
    if not A or not Bv: return dict(label=label, n=0)
    g, ci = boot_gap(A, Bv, 'game'); _, cd = boot_gap(A, Bv, 'legdate')
    return dict(label=label, n_low=len(A), n_high=len(Bv), gap_pp=pp(g), CI95_game=[pp(ci[0]), pp(ci[1])], CI90_game=[pp(ci[2]), pp(ci[3])], CI95_date=[pp(cd[0]), pp(cd[1])])
def score():
    d = json.load(open(SNAP))['legs']; res = load_results(); c = collections.Counter()
    lad = collections.defaultdict(lambda: collections.defaultdict(list)); legs = []
    for l in d:
        if l['series'] not in ('KXNFLREC', 'KXNFLRECYDS'): continue
        p = l['ticker'].split('-')
        if len(p) != 4: c['bad_ticker'] += 1; continue
        try: rung = int(p[3])
        except ValueError: c['bad_rung'] += 1; continue
        yb, ya = l.get('yes_bid'), l.get('yes_ask')
        if yb is None or ya is None or not (0 < float(yb) < float(ya) < 1): c['no_two_sided_quote'] += 1; continue
        mid = (float(yb) + float(ya)) / 2; pg = (p[1], p[2]); lad[pg][l['series']].append((rung, mid))
        if l['series'] == 'KXNFLREC': legs.append(dict(ticker=l['ticker'], pg=pg, game=p[1], rung=rung, mid=mid, ask=float(ya), bid=float(yb), start_utc=l['start_utc']))
    info = {}
    for pg, s in lad.items():
        if 'KXNFLREC' not in s or 'KXNFLRECYDS' not in s: c['pg_missing_a_ladder'] += 1; continue
        rm, ym = median_from_ladder(s['KXNFLREC']), median_from_ladder(s['KXNFLRECYDS'])
        if rm is None or ym is None or rm <= 0: c['pg_no_straddle'] += 1; continue
        info[pg] = dict(rec_med=rm, yds_med=ym, ypr=ym / rm)
    c['pg_with_ypr'] = len(info)
    # terciles: rec_med terciles pooled, then ypr terciles within each
    pgs = sorted(info); rq = np.quantile([info[k]['rec_med'] for k in pgs], [1 / 3, 2 / 3])
    for k in pgs: info[k]['rec_t'] = int(np.searchsorted(rq, info[k]['rec_med'], side='right'))
    cuts = {}
    for t in range(3):
        v = [info[k]['ypr'] for k in pgs if info[k]['rec_t'] == t]; cuts[t] = [float(x) for x in np.quantile(v, [1 / 3, 2 / 3])]
    for k in pgs: info[k]['ypr_t'] = ['LOW', 'MID', 'HIGH'][int(np.searchsorted(cuts[info[k]['rec_t']], info[k]['ypr'], side='right'))]
    S = []
    for x in legs:
        if x['pg'] not in info: continue
        if not (0.80 - 1e-9 <= x['mid'] <= 0.95 + 1e-9): continue
        r = res.get(x['ticker'])
        if r not in ('yes', 'no'): c['inband_no_yes_no_result'] += 1; continue
        x['y'] = 1.0 if r == 'yes' else 0.0; x['hm'] = x['y'] - x['mid']; x['e'] = e_leg(x['y'], x['ask'])
        x['legdate'] = datetime.datetime.fromisoformat(x['start_utc'].replace('Z', '+00:00')).astimezone(PT).strftime('%Y-%m-%d'); x.update(info[x['pg']]); S.append(x)
    c['inband_settled_all_rungs'] = len(S)
    best = {}
    for x in S:
        if x['pg'] not in best or x['rung'] > best[x['pg']]['rung']: best[x['pg']] = x
    P = list(best.values()); c['primary_floors_one_per_player_game'] = len(P)
    out = dict(spec='exp243_SPEC_scout217_nfl_rec_ypr.md', run_at=datetime.datetime.now(PT).isoformat(timespec='seconds'), counts=dict(c), rec_med_tercile_cuts=[float(x) for x in rq], ypr_cuts_by_rec_tercile=cuts)
    T = {t: [x for x in P if x['ypr_t'] == t] for t in ('LOW', 'MID', 'HIGH')}; TS = {t: [x for x in S if x['ypr_t'] == t] for t in ('LOW', 'MID', 'HIGH')}
    prim = {f'{t}_hm': cell(T[t], f'PRIMARY {t} ypr hit-minus-mid') for t in T}
    prim['GAP_LOW_minus_HIGH'] = gap(T['LOW'], T['HIGH'], 'PRIMARY LOW minus HIGH hit-minus-mid')
    for t in T: prim[f'{t}_e'] = cell(T[t], f'PRIMARY {t} ypr e at ask after fees', 'e')
    sens = {f'{t}_hm': cell(TS[t], f'SENS all in-band rungs {t}') for t in ('LOW', 'HIGH')}; sens['GAP'] = gap(TS['LOW'], TS['HIGH'], 'SENS LOW minus HIGH')
    by_rec = {}
    for rt in range(3):
        A = [x for x in T['LOW'] if x['rec_t'] == rt]; Bv = [x for x in T['HIGH'] if x['rec_t'] == rt]; by_rec[f'rec_tercile_{rt}'] = gap(A, Bv, f'descriptive gap within rec tercile {rt}')
    out.update(primary=prim, sensitivity=sens, descriptive_by_rec_tercile_not_counted=by_rec, all_primary_desc=cell(P, 'descriptive all primary floors (not counted)'))
    g = prim['GAP_LOW_minus_HIGH']; nmin = min(len(T['LOW']), len(T['HIGH']))
    if g.get('gap_pp') is None: v = 'NO DATA'
    elif g['gap_pp'] >= -0.3: v = 'KILLED'
    elif g['gap_pp'] <= -1.0 and g['CI90_game'][1] < 0: v = 'KEEP-CANDIDATE' if nmin >= 600 else 'SUPPORTED-UNDERPOWERED'
    else: v = 'INCONCLUSIVE'
    out['verdict'] = dict(rule='KILL if gap >= -0.3pp; KEEP-CANDIDATE if gap <= -1.0pp, 90% game CI upper < 0 and n>=600 per tercile; SUPPORTED-UNDERPOWERED if same but n<600; else INCONCLUSIVE', verdict=v, gap_pp=g.get('gap_pp'), n_min_tercile=nmin)
    out['m_cells'] = 10
    json.dump(out, open(os.path.join(H, 'exp243_scout217_nfl_rec_ypr_results.json'), 'w'), indent=1, default=float)
    L = [f"# Exp 243 results ({out['run_at']}): Scout #217 NFL receptions floors by yds/rec ratio, Kalshi near-tip ladders 2026", f"counts {json.dumps(out['counts'])}", f"rec_med tercile cuts {[round(x,2) for x in rq]}; ypr cuts {json.dumps({k:[round(a,2) for a in v] for k,v in cuts.items()})}", '']
    for blk in (prim, sens, by_rec, {'all': out['all_primary_desc']}):
        for k, v in blk.items(): L.append(f"- {k}: {json.dumps(v)}")
    L += ['', f"VERDICT {json.dumps(out['verdict'])}"]
    open(os.path.join(H, 'exp243_scout217_nfl_rec_ypr_results.md'), 'w').write('\n'.join(L) + '\n'); print('\n'.join(L))
if __name__ == '__main__':
    if len(sys.argv) > 1 and sys.argv[1] == 'score': score()
    else: print(__doc__)
