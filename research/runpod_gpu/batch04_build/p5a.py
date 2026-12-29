
# ----------------------------------------------------------------------------- stage B
# 10M-trial CUDA Kalshi Floor-Test Grid & portfolio correlation optimizer.
# PRICING CONSISTENCY (fixes Batch 03 bug): a ticket's payout multiple is derived from the
# combined price of its own legs, prod(leg asks), never from an unrelated fixed target.
# A ticket is assigned to target T only if its gross combined multiple 1/prod(asks) lies in
# [T, 1.25*T). Kalshi taker fee 0.07*P*(1-P) on the combined price P, plus fill haircuts.
TARGETS = [50, 100, 250, 500, 1000]
FLOORS = [0.70, 0.75, 0.80, 0.85, 0.90]
DFS = [3.0, 5.0, 8.0, float('inf')]
STRESS = [0.0, -0.02, -0.04, -0.06]
HET = {'homogeneous': 0.0, 'heterogeneous_sd0.04': 0.04}
HAIRCUTS = [1.00, 0.90, 0.80]
TARGET_BAND = 1.25
MAX_LEGS = 90

# Batch 03 empirical residual correlations (ckpt_corr.json)
RHO_EMP = {
    'same_game_dual_props': {'pooled': -0.0019, 'NBA': 0.0018, 'NFL': -0.0074, 'NHL': -0.0125, 'NCAAF': 0.0272},
    'same_game_team_team': {'pooled': 0.1932, 'MLB': 0.3089, 'NCAAB': -0.1989},
    'cross_game_same_slate': {'pooled': 0.0024, 'NBA': 0.0006, 'NFL': -0.003, 'NHL': -0.0163, 'NCAAB': 0.0009, 'NCAAF': 0.0129, 'MLB': 0.0032},
    'cross_sport': {'pooled': -0.0025},
}

REGIMES = {
    'div_props_core':        {'sports': ['NBA', 'NHL', 'NFL'], 'kind': 'player', 'max_per_game': 1, 'desc': 'diversified player props, <=1 leg/game, NBA/NHL/NFL'},
    'props_2pg_core':        {'sports': ['NBA', 'NHL', 'NFL'], 'kind': 'player', 'max_per_game': 2, 'desc': 'player props, <=2 legs/game (same_game_dual_props rho~0)'},
    'props_3pg_core':        {'sports': ['NBA', 'NHL', 'NFL'], 'kind': 'player', 'max_per_game': 3, 'desc': 'player props, <=3 legs/game'},
    'nba_only_div':          {'sports': ['NBA'], 'kind': 'player', 'max_per_game': 1, 'desc': 'NBA props only, <=1 leg/game'},
    'mlb_team_2pg':          {'sports': ['MLB'], 'kind': 'team', 'max_per_game': 2, 'desc': 'MLB team legs, <=2/game (same_game_team_team rho=+0.309)'},
    'ncaab_team_2pg_shadow': {'sports': ['NCAAB'], 'kind': 'team', 'max_per_game': 2, 'desc': 'NCAAB team legs, <=2/game (rho=-0.199) SHADOW-ONLY sport'},
    'mixed_props_team':      {'sports': ['NBA', 'NHL', 'MLB', 'NFL'], 'kind': 'mixed', 'max_per_game': 2, 'desc': 'mixed player props + MLB team legs, <=2 legs/game'},
}

def leg_kind_b(kind, sport):
    if kind == 'mixed':
        return 'team' if sport == 'MLB' else 'player'
    return kind

def pair_rho(si, gi, ki, sj, gj, kj):
    if gi == gj:
        if ki == 'player' and kj == 'player':
            t = 'same_game_dual_props'
        elif ki == 'team' and kj == 'team':
            t = 'same_game_team_team'
        else:
            return 0.0
        d = RHO_EMP[t]
        return d.get(si, d['pooled'])
    if si == sj:
        d = RHO_EMP['cross_game_same_slate']
        return d.get(si, d['pooled'])
    return RHO_EMP['cross_sport']['pooled']

def assign_games(regime, n, rng):
    cfg = REGIMES[regime]
    sports = cfg['sports']; mpg = cfg['max_per_game']
    meta = []
    game = 0; in_game = 0; gsport = None
    for i in range(n):
        if in_game == 0 or in_game >= mpg:
            game += 1; in_game = 0
            gsport = sports[rng.integers(len(sports))]
        in_game += 1
        meta.append((gsport, game, leg_kind_b(cfg['kind'], gsport)))
    return meta

def corr_matrix(meta):
    n = len(meta); C = np.eye(n)
    for i in range(n):
        for j in range(i + 1, n):
            r = pair_rho(*meta[i], *meta[j])
            C[i, j] = C[j, i] = r
    return C

def nearest_pd_chol(C):
    C = np.asarray(C, float)
    w, v = np.linalg.eigh(C)
    w = np.clip(w, 1e-6, None)
    C2 = v @ np.diag(w) @ v.T
    d = np.sqrt(np.diag(C2)); C2 = C2 / np.outer(d, d)
    return np.linalg.cholesky(C2 + 1e-8 * np.eye(len(C)))

class TCdf:
    def __init__(self, df, device):
        import torch
        from scipy.stats import t as tdist
        grid = np.concatenate([-np.geomspace(1e-3, 80, 4000)[::-1], [0.0], np.geomspace(1e-3, 80, 4000)])
        vals = tdist.cdf(grid, df)
        self.x = torch.tensor(grid, dtype=torch.float32, device=device)
        self.y = torch.tensor(vals, dtype=torch.float32, device=device)
    def __call__(self, z):
        import torch
        z = z.clamp(-80, 80)
        idx = torch.searchsorted(self.x, z.contiguous()).clamp(1, len(self.x) - 1)
        x0 = self.x[idx - 1]; x1 = self.x[idx]; y0 = self.y[idx - 1]; y1 = self.y[idx]
        w = (z - x0) / (x1 - x0)
        return y0 + w * (y1 - y0)

def simulate_ticket_wins(C, df, p_legs, trials, device, seed, chunk=500000):
    'Return boolean array [trials]: ticket wins iff all legs hit (Gaussian / Student-t copula).'
    import torch
    n = len(p_legs)
    L = torch.tensor(nearest_pd_chol(C), dtype=torch.float32, device=device)
    p = torch.tensor(np.asarray(p_legs, np.float32), device=device)
    gen = torch.Generator(device=device); gen.manual_seed(seed)
    tcdf = TCdf(df, device) if (df is not None and np.isfinite(df)) else None
    outs = []
    done = 0
    while done < trials:
        b = min(chunk, trials - done)
        z = torch.randn(b, n, generator=gen, device=device)
        x = z @ L.T
        if tcdf is not None:
            w = torch.distributions.Chi2(float(df)).sample((b,), generator=gen).to(device)
            x = x / torch.sqrt(w / df)[:, None]
            u = tcdf(x)
        else:
            u = torch.special.ndtr(x)
        outs.append((u <= p[None, :]).all(dim=1).cpu().numpy())
        done += b
    return np.concatenate(outs, 0)

def build_ticket(floor, target, het_sd, rng):
    'Leg asks >= floor whose combined gross multiple 1/prod(asks) is inside [target, TARGET_BAND*target).'
    if het_sd > 0:
        base = np.clip(floor + het_sd * 0.5 + rng.normal(0, het_sd, MAX_LEGS), floor, 0.985)
    else:
        base = np.full(MAX_LEGS, floor)
    logp = np.cumsum(np.log(base))
    for n in range(2, MAX_LEGS + 1):
        gross = math.exp(-logp[n - 1])
        if gross >= target:
            if gross < TARGET_BAND * target:
                return base[:n].copy(), gross
            return None, gross
    return None, None

def ticket_economics(asks, gross, haircut):
    P = 1.0 / gross
    fee = FEE_K * P * (1 - P)
    cost = P + fee
    payout_mult_net = haircut / cost
    return P, fee, cost, payout_mult_net

def kelly_fraction(pw, M):
    b = M - 1.0
    if b <= 0: return 0.0
    f = (pw * b - (1 - pw)) / b
    return float(max(0.0, f))
