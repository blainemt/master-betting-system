"""MR-55 exploratory extras 2 (not preregistered): V6 vs V2 paired (isolates the hot-game increment), and Dec 10 leg log loss under variants (descriptive)."""
import os, sys, json, re, pickle, collections
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import varlib as V, analyze as A
here = os.path.dirname(os.path.abspath(__file__))
out = {'note': 'exploratory, not preregistered', 'V6_vs_V2': {}, 'dec10_legs': {}}
PBL = {}; PBPB = {}
for stat in A.STATS:
    d, meta = A.load_d1(stat); gid = d['gid'].astype(str); season = d['season'].astype(str); y = d['y'].astype(int)
    PBL[stat] = A.pb_params(stat, d, np.ones(len(y), bool), with_min=False)
    if stat == 'rebounds': continue
    m25 = season == '2025-26'; PB = A.pb_params(stat, d, season == '2024-25')
    ids, cid = np.unique(gid[m25], return_inverse=True)
    pb = {k: A.norm_pmf(v) for k, v in V.pmf_variants(stat, d['mu'][m25], d['pmf'][m25].astype(float), PB, d['mm10'][m25].astype(float), d['ms10'][m25].astype(float)).items()}
    z2 = np.load(f'/tmp/mr55/d2_{stat}.npz', allow_pickle=True); d2 = {k: z2[k] for k in z2.files}
    ids2, cid2 = np.unique(d2['gid'].astype(str), return_inverse=True)
    pl = {k: A.norm_pmf(v) for k, v in V.pmf_variants(stat, d2['mu'], d2['pmf'].astype(float), PBL[stat]).items()}
    out['V6_vs_V2'][stat] = {}
    for nm, P, yy, c, G in (('PB_hold2526', pb, y[m25], cid, len(ids)), ('PB_live2627', pl, d2['y'].astype(int), cid2, len(ids2))):
        ev = A.build_events(stat, P, yy, c); p0 = ev['V0']
        for sn, mk in (('S1', np.ones(len(p0), bool)), ('S2', (1-p0) >= .8), ('S2b_85_95', ((1-p0) >= .85) & ((1-p0) < .95))):
            cc = c[ev['row'][mk]]
            dd = A.ll(ev['V2'][mk], ev['ge'][mk]) - A.ll(ev['V6'][mk], ev['ge'][mk])
            est, ci, r = A.boot_ratio(cc, G, dd)
            out['V6_vs_V2'][stat][f'{nm}_{sn}'] = dict(d=est, ci=ci, p=A.pval(r), n=int(mk.sum()))
# Dec 10 legs
SN = pickle.load(open('/tmp/mr55/d3_snaps.pkl', 'rb'))['nba_2026-12-10.json']
res3 = json.load(open(os.path.join(here, 'results_d3.json')))
rows = [json.loads(l) for l in open('/workspace/master-betting/data/real_kalshi_combos.jsonl')]
MK = {'KXNBAPTS': ('player_points', 'points'), 'KXNBAREB': ('player_rebounds', 'rebounds'), 'KXNBAAST': ('player_assists', 'assists'), 'KXNBA3PT': ('player_threes', 'threes')}
name_of = {}
for r in rows:
    for l in (r.get('legs') or []):
        if isinstance(l, dict) and l.get('ticker') and l.get('leg'): name_of[l['ticker']] = l['leg']
def norm(s): return re.sub(r'[^a-z ]', '', s.lower().replace('.', '').replace("'", '')).strip()
byname = collections.defaultdict(list)
for key, rec in SN.items(): byname[norm(rec['name'])].append(rec)
legs = {}
for r in rows:
    if r.get('row_type') == 'leg_grades' and r.get('tag') in ['DEC10B', 'GB50', 'GB100', 'GB250', 'GB500', 'GB1000'] and r.get('ref_id', '').startswith('dec10'):
        for l in r['legs']:
            k = (l['market_ticker'], l['side']); cur = legs.get(k)
            if cur is None or (cur['outcome'] == 'unfinalized' and l['outcome'] != 'unfinalized'): legs[k] = l
acc = collections.defaultdict(lambda: collections.defaultdict(list))
for (t, side), l in legs.items():
    m = re.match(r'(KXNBA(?:PTS|REB|AST|3PT))-.*-(\d+)$', t)
    if not m or l['outcome'] not in ('hit', 'miss'): continue
    mk, stat = MK[m.group(1)]; X = int(m.group(2)); recs = byname.get(norm(name_of[t].split(':')[0]), [])
    if len(recs) != 1: continue
    rec = recs[0]; pmf = rec['mk'][mk]['pmf']; K = V.KMAX[stat]; mu = np.array([rec['mk'][mk]['mean']]); P0 = np.zeros((1, K+1)); n = min(len(pmf), K+1); P0[0, :n] = pmf[:n]
    pm = V.pmf_variants(stat, mu, P0.copy(), PBL[stat]); win = 1.0 if l['outcome'] == 'hit' else 0.0
    for v, P in pm.items():
        P = P/P.sum(); ge = float(P[0, X:].sum()); p = ge if side == 'yes' else 1-ge
        acc[v]['ll'].append(float(A.ll(np.array([p]), np.array([win]))[0])); acc[v]['p'].append(p)
    acc['_']['win'].append(win)
for v in acc:
    if v == '_': continue
    out['dec10_legs'][v] = dict(n=len(acc[v]['ll']), mean_ll=float(np.mean(acc[v]['ll'])), mean_p=float(np.mean(acc[v]['p'])), hit_rate=float(np.mean(acc['_']['win'])))
json.dump(out, open(os.path.join(here, 'results_extra2.json'), 'w'), indent=1, default=float)
print(json.dumps(out['dec10_legs'], indent=1))
for st, x in out['V6_vs_V2'].items():
    for k, v in x.items(): print(st, k, '%+.5f [%+.5f,%+.5f] p=%.3f n=%d' % (v['d'], *v['ci'], v['p'], v['n']))
