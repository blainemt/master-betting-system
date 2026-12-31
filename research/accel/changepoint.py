#!/usr/bin/env python3
"""GB-221: change-point detection on unique-leg hit series (ordered by placement time).
Binary segmentation with Bernoulli log-likelihood + BIC penalty; Bayesian single change-point posterior
(uniform prior over split, Beta(1,1) priors); cluster bootstrap by game for CIs."""
import json, re, math, collections
import numpy as np
from pathlib import Path
OUT = Path('/workspace/master-betting/research/accel')
L = json.load(open(OUT/'legs.json'))
rng = np.random.default_rng(221)
GAME = re.compile(r"-(\d\d[A-Z]{3}\d\d(?:\d{4})?[A-Z]+)")
def game(tk):
    m = GAME.search(tk or ''); return m.group(1) if m else tk

def manual(l):
    t = str(l['tag'] or '').lower()
    return any(x in t for x in ('blaine', 'untracked', 'rinser'))

def series(start, bot_only=True, ge85=False):
    seen = {}; order = []
    ls = [l for l in L if l['outcome'] in ('hit', 'miss') and l['slate'] and l['slate'] >= start and l['placed_at']]
    ls.sort(key=lambda l: str(l['placed_at']))
    for l in ls:
        if bot_only and manual(l): continue
        p = l['p_cal'] if isinstance(l['p_cal'], (int, float)) else l['model_p']
        if ge85 and not (isinstance(p, (int, float)) and p >= 0.85): continue
        k = (l['market_ticker'], l['side'])
        if k in seen: continue
        seen[k] = l
    return list(seen.values())

def ll(h, n):
    if n == 0: return 0.0
    p = h/n
    s = 0.0
    if h: s += h*math.log(p)
    if n-h: s += (n-h)*math.log(1-p)
    return s

def best_split(y, minseg=40):
    n = len(y); c = np.concatenate([[0], np.cumsum(y)])
    base = ll(c[n], n); best = (0, None)
    for k in range(minseg, n-minseg):
        g = ll(c[k], k) + ll(c[n]-c[k], n-k) - base
        if g > best[0]: best = (g, k)
    return best

def binseg(y, minseg=40, depth=0, off=0, out=None):
    if out is None: out = []
    n = len(y)
    g, k = best_split(y, minseg)
    # BIC: extra 1 param (split) + 1 mean; penalty ~ log(n) per extra param -> 2*gain > 2*log(n) roughly; use 3*log(n)
    if k is not None and 2*g > 3*math.log(n):
        out.append(off+k)
        binseg(y[:k], minseg, depth+1, off, out)
        binseg(y[k:], minseg, depth+1, off+k, out)
    return sorted(out)

def bayes_cp(y, minseg=40):
    n = len(y); c = np.concatenate([[0], np.cumsum(y)])
    ks = np.arange(minseg, n-minseg)
    def bl(h, m):
        return math.lgamma(h+1)+math.lgamma(m-h+1)-math.lgamma(m+2)
    lw = np.array([bl(c[k], k) + bl(c[n]-c[k], n-k) for k in ks])
    l0 = bl(c[n], n)
    w = np.exp(lw - lw.max()); w /= w.sum()
    # Bayes factor vs no change (approx, uniform prior)
    lbf = (lw.max() + math.log(np.exp(lw-lw.max()).sum()) - math.log(len(ks))) - l0
    cum = np.cumsum(w)
    lo = ks[np.searchsorted(cum, 0.025)]; hi = ks[min(len(ks)-1, np.searchsorted(cum, 0.975))]
    mode = ks[np.argmax(w)]
    return dict(mode=int(mode), ci=[int(lo), int(hi)], log_bf=round(float(lbf), 2), ks=ks, w=w)

def boot_diff(S, k, B=2000):
    games = collections.defaultdict(list)
    for i, l in enumerate(S): games[game(l['market_ticker'])].append(i)
    gl = list(games.values())
    y = np.array([1 if l['outcome']=='hit' else 0 for l in S])
    diffs = []
    for _ in range(B):
        idx = np.concatenate([gl[j] for j in rng.integers(0, len(gl), len(gl))])
        a = idx[idx < k]; b = idx[idx >= k]
        if len(a) and len(b): diffs.append(y[b].mean() - y[a].mean())
    return [round(float(np.percentile(diffs, 2.5)), 4), round(float(np.percentile(diffs, 97.5)), 4)]

def label(S, k):
    l = S[k]; return f"{str(l['placed_at'])[:16]} {l['tag']}"

res = {}
for name, kw in [('all_unique_bot_dec15', dict(start='2026-12-15')),
                 ('ge85_unique_bot_dec15', dict(start='2026-12-15', ge85=True)),
                 ('all_unique_incl_manual_dec15', dict(start='2026-12-15', bot_only=False)),
                 ('all_unique_bot_dec01', dict(start='2026-12-01'))]:
    S = series(**kw)
    y = np.array([1 if l['outcome']=='hit' else 0 for l in S])
    cps = binseg(y)
    bc = bayes_cp(y)
    segs = [0] + cps + [len(y)]
    seginfo = []
    for a, b in zip(segs[:-1], segs[1:]):
        seginfo.append(dict(start=label(S, a), end=label(S, b-1), n=int(b-a), hit=round(float(y[a:b].mean()), 4)))
    r = dict(n=len(y), overall=round(float(y.mean()), 4), binseg=[dict(idx=int(k), at=label(S, k)) for k in cps],
             segments=seginfo,
             bayes_single=dict(at=label(S, bc['mode']), idx=bc['mode'], ci=[label(S, bc['ci'][0]), label(S, bc['ci'][1])], log_bf=bc['log_bf']))
    if cps:
        k = cps[-1]
        r['last_cp_diff_ci_gameboot'] = boot_diff(S, k)
        r['before_last'] = round(float(y[:k].mean()), 4); r['after_last'] = round(float(y[k:].mean()), 4)
        r['n_before'] = int(k); r['n_after'] = int(len(y)-k)
    # top posterior peaks
    w = bc['w']; ks = bc['ks']
    top = np.argsort(-w)[:200]
    peaks = []
    for i in top:
        if all(abs(ks[i]-p) > 60 for p in peaks): peaks.append(int(ks[i]))
        if len(peaks) >= 4: break
    r['posterior_peaks'] = [dict(at=label(S, p), mass=round(float(w[list(ks).index(p)]), 3)) for p in peaks]
    res[name] = r
    print('=====', name, 'n', len(y), 'hit', r['overall'])
    print(' binseg', r['binseg'])
    for s in seginfo: print('   seg', s)
    print(' bayes', r['bayes_single'], 'peaks', r['posterior_peaks'])
    if cps: print(' last cp before/after', r['before_last'], r['after_last'], 'diff CI', r['last_cp_diff_ci_gameboot'], r['n_before'], r['n_after'])
json.dump(res, open(OUT/'changepoints.json', 'w'), indent=1, default=str)
