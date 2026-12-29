"""Exp 31 = scout #70 PARLAY-ACTIVE-LEG-CRITERION (Long arXiv 2603.26620) scored READ-ONLY on the IDEA-2026-11-28-01 design.
Cycle 20, Nov 30 2026. PAPER ONLY. No RFQs, no network. Log: research/bankroll_scaling/safe_leg_requote_log.jsonl (read-only).
IDEA-01 design (from research/ideas/IDEAS.md, not re-tuned): U_i = ln(Q_variant/Q_base) + ln(a_i) for variant = base + exactly one
 added leg S_i; also U_i - (a_i - p_i) (overpriced added leg counts against); noise N = ln(Q_base2/Q_base1) for identical leg sets.
 Safe leg = a_i >= 0.90. Success bar: mean U > 0 with night-cluster CI excluding 0 AND U above the noise band, on >= 40 variant
 quotes over >= 10 nights; kill if mean U <= 0 after 40.
Long criterion (descriptive mapping only, not Long's model): 'active' iff p_i * m_i > 1 with m_i = Q_variant/Q_base.
Pairs are matched within the same log source (same session). Every (base record, variant record) pair counts once; the same quote
record can appear in several pairs, so pairs are NOT independent. Quotes are best open quote multiples (1/yes price), which are
tick-quantized at small yes prices (0.0010 -> 1000x, 0.0009 -> 1111x), so a one-tick move is ~0.1 in log units.
"""
import os, json, math, collections
import numpy as np
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.join(H, '..', '..')
LOG = os.path.join(R, 'research/bankroll_scaling/safe_leg_requote_log.jsonl')
L = [json.loads(l) for l in open(LOG)]
recs = []
for i, r in enumerate(L):
    for s in (r['sets'] if isinstance(r.get('sets'), list) else [r]):
        if 'legs' not in s or not s.get('quoted_mult'): continue
        keys = []; asks = {}; ps = {}
        for l in s['legs']:
            if isinstance(l, str): t, sd = l, ''
            elif isinstance(l, dict):
                t = l.get('ticker'); sd = str(l.get('side', '')).lower()
                for k in ('live_ask', 'ask', 'entry_ask'):
                    if l.get(k) is not None: asks[t] = float(l[k]); break
                for k in ('model_p', 'paper_model_p'):
                    if l.get(k) is not None: ps[t] = float(l[k]); break
            else: t, sd = l[0], str(l[1]).lower()
            keys.append((t, sd))
        for t, a in (s.get('asks') or {}).items(): asks[t] = float(a)
        for t, p in (s.get('model_p') or {}).items() if isinstance(s.get('model_p'), dict) else []: ps[t] = float(p)
        night = str(r.get('ts_pt') or s.get('ts_rfq') or '')[:10]
        recs.append(dict(i=i, src=r.get('source'), night=night, tag=s.get('tag'), legs=frozenset(keys), q=float(s['quoted_mult']), asks=asks, ps=ps))
pairs = []; noise = []
for a in recs:
    for b in recs:
        if a is b or a['src'] != b['src']: continue
        if a['legs'] < b['legs'] and len(b['legs'] - a['legs']) == 1:
            (t, sd), = tuple(b['legs'] - a['legs']); ai = b['asks'].get(t); pi = b['ps'].get(t)
            m = b['q'] / a['q']
            pairs.append(dict(src=a['src'], night=a['night'], base=a['tag'], var=b['tag'], added=t, side=sd, a=ai, p=pi, m=round(m, 4),
                              U=None if ai is None else round(math.log(m) + math.log(ai), 4),
                              U_adj=None if (ai is None or pi is None) else round(math.log(m) + math.log(ai) - (ai - pi), 4),
                              active=None if pi is None else bool(pi * m > 1)))
        if a['legs'] == b['legs'] and a['i'] < b['i']: noise.append(dict(src=a['src'], night=a['night'], N=round(math.log(b['q'] / a['q']), 4)))
def sm(v):
    v = [x for x in v if x is not None]
    if not v: return dict(n=0)
    return dict(n=len(v), mean=round(float(np.mean(v)), 4), median=round(float(np.median(v)), 4), sd=round(float(np.std(v)), 4),
                p05=round(float(np.percentile(v, 5)), 4), p95=round(float(np.percentile(v, 95)), 4))
safe = [p for p in pairs if p['a'] is not None and p['a'] >= 0.90]
OUT = dict(log_lines=len(L), quote_records=len(recs), pairs_all=len(pairs), pairs_with_ask=sum(p['a'] is not None for p in pairs),
           nights=sorted(set(p['night'] for p in pairs)), unique_added_legs=len(set(p['added'] for p in pairs)),
           U_all=sm([p['U'] for p in pairs]), U_adj_all=sm([p['U_adj'] for p in pairs]), m_all=sm([p['m'] for p in pairs]),
           safe_pairs=len(safe), U_safe=sm([p['U'] for p in safe]), U_adj_safe=sm([p['U_adj'] for p in safe]),
           added_ask=sm([p['a'] for p in pairs]), noise=sm([n['N'] for n in noise]), noise_abs_ge_0_09=sum(abs(n['N']) >= 0.09 for n in noise),
           active_share=dict(n=sum(p['active'] is not None for p in pairs), active=sum(bool(p['active']) for p in pairs)),
           by_source=dict(collections.Counter(p['src'] for p in pairs)), pairs=pairs, noise_pairs=noise)
OUT['idea01_bar'] = dict(needs='>=40 variant quotes, >=10 nights, added ask >= 0.90', have=dict(safe_pairs=len(safe), nights=len(OUT['nights'])),
                         verdict='NOT TESTABLE on IDEA-01 bar' if (len(safe) < 40 or len(OUT['nights']) < 10) else 'TESTABLE')
json.dump(OUT, open(os.path.join(H, 'exp31_scout70_results.json'), 'w'), indent=1, default=str)
print(json.dumps({k: v for k, v in OUT.items() if k not in ('pairs', 'noise_pairs')}, indent=1, default=str))
