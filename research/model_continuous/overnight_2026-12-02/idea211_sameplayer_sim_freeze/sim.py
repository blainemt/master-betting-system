"""IDEA-211 frozen simulator: joint P for two same-player Kalshi legs from params.json + player_states.parquet (fit through Nov 30 2026)."""
import os, re, json, zlib, numpy as np, pandas as pd
H = os.path.dirname(os.path.abspath(__file__))
PAR = json.load(open(os.path.join(H, 'params.json'))); ST = pd.read_parquet(os.path.join(H, 'player_states.parquet'))
TEAM = {'GS': 'GSW', 'NY': 'NYK', 'SA': 'SAS', 'NO': 'NOP', 'UTAH': 'UTA', 'WSH': 'WAS'}
def _key(name): w = re.sub(r'[^A-Za-z ]', '', name.replace('-', ' ')).upper().split(); return (w[0][0] + ''.join(w[1:])) if len(w) > 1 else w[0]
ST['team_k'] = ST.team_abbr.map(lambda t: TEAM.get(t, t)); ST['nkey'] = ST.athlete_name.map(_key)
BY_TEAM = {(r.team_k, r.nkey): i for i, r in ST.iterrows()}; BY_NAME = {}
for i, r in ST.iterrows(): BY_NAME.setdefault(r.nkey, []).append(i)
def lookup(code):
    """Kalshi player code like 'BOSDWHITE9' -> state row index or None."""
    c = re.sub(r'\d+$', '', code); t, k = c[:3], c[3:]
    if (t, k) in BY_TEAM: return BY_TEAM[(t, k)]
    v = BY_NAME.get(k, [])
    return v[0] if len(v) == 1 else None
FAMSTAT = {'KXNBAPTS': 'pts', 'KXNBA3PT': 'c3', 'KXNBAREB': 'creb', 'KXNBAAST': 'cast'}
def simulate(i, n=20000, seed=0):
    s = ST.loc[i]; rng = np.random.default_rng(seed)
    sd = np.sqrt(s.var_m + PAR['s0_minutes'] ** 2); M = np.clip(rng.normal(s.m_hat, sd, n), 0, 48)
    def gam(v): return np.ones(n) if v <= 0 else rng.gamma(1 / v, v, n)
    G = gam(PAR['v_g']); Z = gam(PAR['v_s']); out = {}
    for k in ('c3', 'c2', 'cft', 'creb', 'cast'):
        lam = s['r_' + k] * M * G * gam(PAR['v_k'][k]) * (Z if k in ('c3', 'c2', 'cft') else 1)
        out[k] = rng.poisson(lam)
    out['pts'] = 3 * out['c3'] + 2 * out['c2'] + out['cft']; return out
def pair_probs(code, leg1, leg2, n=20000):
    """leg = (series, threshold N meaning stat >= N, side 'YES'/'NO'). Returns (p1, p2, p12, lift) or None if player unmatched."""
    i = lookup(code)
    if i is None: return None
    sims = simulate(i, n, seed=zlib.crc32(f'{code}|{leg1}|{leg2}'.encode()))
    def ind(leg):
        x = sims[FAMSTAT[leg[0]]] >= leg[1]; return x if leg[2] == 'YES' else ~x
    a, b = ind(leg1), ind(leg2); p1, p2, p12 = a.mean(), b.mean(), (a & b).mean()
    lift = p12 / (p1 * p2) if p1 > 0 and p2 > 0 else np.nan
    return float(p1), float(p2), float(p12), float(lift)
