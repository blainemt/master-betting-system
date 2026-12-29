"""Shared helpers for experiment_batch_2026-12-02 (paper only, read-only on k_legs.parquet)."""
import os, sys, json, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__)); R = os.path.abspath(os.path.join(H, '..'))
sys.path.insert(0, os.path.join(R, 'model_continuous'))
KLEGS = os.path.join(R, 'mass_search/data/k_legs.parquet')
TRAIN = ('2026-11-06', '2026-11-20'); CHECK = ('2026-11-21', '2026-11-27'); BARRED = ('2026-11-28', '2026-11-29')
FIT_FAMILY_EXCLUDED_NOTE = 'excluded: NFL (closed NFL sample), saturated raw p (>=0.999/<=0.001), model_p>0.9 (closed player-prop tail family)'

def load():
    K = pd.read_parquet(KLEGS)
    K = K[K.league.isin(['nba', 'nhl'])]
    K = K[~((K.model_p_raw >= 0.999) | (K.model_p_raw <= 0.001))]
    K = K[~(K.model_p > 0.9)].copy()
    K['fee'] = 0.07 * K.ask * (1 - K.ask)
    K['r'] = K.y - K.ask - K.fee          # after-fee return over ask (per contract, $1 payout)
    K['win'] = np.where(K.day <= TRAIN[1], 'train', np.where(K.day <= CHECK[1], 'check', 'barred'))
    K['fam'] = K.league + '|' + K.family
    # ladder position within (game, player, family, side)
    g = K.groupby(['game', 'player', 'family', 'side']).threshold
    mn, mx = g.transform('min'), g.transform('max')
    K['lpos'] = np.where(mx > mn, (K.threshold - mn) / (mx - mn).replace(0, np.nan), 0.5)
    K['lter'] = pd.cut(K.lpos, [-.01, 1/3 + 1e-9, 2/3 - 1e-9, 1.01], labels=['low', 'mid', 'high']).astype(str)
    return K

def boot(S, col='r', B=3000, seed=0, cluster='game'):
    """Mean of col with cluster bootstrap CI (cluster = game by default). Returns dict."""
    if len(S) == 0: return None
    rng = np.random.default_rng(seed)
    g = S.groupby(cluster)[col].agg(['sum', 'size']); s, n = g['sum'].values, g['size'].values
    idx = rng.integers(0, len(g), (B, len(g))); bm = s[idx].sum(1) / n[idx].sum(1); m = s.sum() / n.sum()
    lo, hi = np.percentile(bm, [2.5, 97.5])
    p = max(2 * min(float((bm >= 0).mean()), float((bm <= 0).mean())), 1 / B)
    return dict(n=int(len(S)), clusters=int(len(g)), days=int(S.day.nunique()) if 'day' in S else None, mean=float(m), lo=float(lo), hi=float(hi), p=p,
                hit=float(S.y.mean()) if 'y' in S else None, ask=float(S.ask.mean()) if 'ask' in S else None)

def boot_diff(A, Bn, col='r', B=3000, seed=0, cluster='game'):
    """mean(A.col)-mean(B.col), clusters resampled separately within each arm (arms may share games)."""
    if len(A) == 0 or len(Bn) == 0: return None
    rng = np.random.default_rng(seed)
    def arm(S):
        g = S.groupby(cluster)[col].agg(['sum', 'size']); return g['sum'].values, g['size'].values
    (sa, na), (sb, nb) = arm(A), arm(Bn)
    # shared games: resample the union of games jointly so shared-game dependence is kept
    gs = sorted(set(A[cluster]) | set(Bn[cluster])); pos = {k: i for i, k in enumerate(gs)}
    ga = A.groupby(cluster)[col].agg(['sum', 'size']); gb = Bn.groupby(cluster)[col].agg(['sum', 'size'])
    SA = np.zeros(len(gs)); NA = np.zeros(len(gs)); SB = np.zeros(len(gs)); NB = np.zeros(len(gs))
    for k, row in ga.iterrows(): SA[pos[k]] = row['sum']; NA[pos[k]] = row['size']
    for k, row in gb.iterrows(): SB[pos[k]] = row['sum']; NB[pos[k]] = row['size']
    idx = rng.integers(0, len(gs), (B, len(gs)))
    ma = SA[idx].sum(1) / np.maximum(NA[idx].sum(1), 1); mb = SB[idx].sum(1) / np.maximum(NB[idx].sum(1), 1); d = ma - mb
    est = SA.sum() / NA.sum() - SB.sum() / NB.sum(); lo, hi = np.percentile(d, [2.5, 97.5])
    p = max(2 * min(float((d >= 0).mean()), float((d <= 0).mean())), 1 / B)
    return dict(nA=int(len(A)), nB=int(len(Bn)), est=float(est), lo=float(lo), hi=float(hi), p=p)

def holm(ps):
    o = sorted(range(len(ps)), key=lambda i: ps[i]); out = [0] * len(ps); run = 0.
    for k, i in enumerate(o):
        run = max(run, min(1., (len(ps) - k) * ps[i])); out[i] = run
    return out

def ledger(sample_id, rnd, variant, effect, lo, hi, n):
    """Append one look to the shared ledger (idempotent). CI must strictly contain the estimate."""
    from look_ledger import register_look
    if effect is None or not (lo < effect < hi):
        return register_look(sample_id, rnd, variant, None, None, n)
    return register_look(sample_id, rnd, variant, effect, [lo, hi], n)

def rnd(x, k=4):
    return None if x is None else round(float(x), k)

def dump(path, obj):
    with open(path, 'w') as f: json.dump(obj, f, indent=1, default=lambda o: float(o) if isinstance(o, (np.floating, np.integer)) else str(o))
