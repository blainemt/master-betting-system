#!/usr/bin/env python3
"""Monte Carlo bankroll-growth sims for Blaine's Kalshi account ($12.73 start, Nov 22 2026).
PAPER ONLY. No network, no DB, no orders. Inputs are the measured JSONs in this folder
(edges_measured.json, depth_measured.json, haircut_measured.json) plus LABELED assumptions (see ASSUMPTIONS).
Run: python3 sim_growth.py [--paths 100000] -> sim_results.json, sim_results.md
"""
import json, math, os, sys, datetime as dt
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
E = json.load(open(os.path.join(HERE, 'edges_measured.json')))
D = json.load(open(os.path.join(HERE, 'depth_measured.json')))
H = json.load(open(os.path.join(HERE, 'haircut_measured.json')))['fit']['log_ratio = a + b*log(posted)']
PATHS = int(sys.argv[sys.argv.index('--paths') + 1]) if '--paths' in sys.argv else 100_000
START = 12.73
THRESH = [100, 1_000, 10_000, 100_000, 1_000_000]
RUIN = 1.00                       # ASSUMPTION: below $1 we can't place a min combo / meaningful single -> "ruined"
FEE = lambda p: 0.07 * p * (1 - p)

# ---------------- measured inputs ----------------
A15 = E['nfl_NO_15_60']['avg_ask']                     # 0.388
C15 = A15 + FEE(A15)                                   # cost/contract incl taker fee
EDGE15_PT, EDGE15_SE = E['nfl_NO_15_60']['hit_minus_cost_pp'] / 100, E['nfl_NO_15_60']['se_pp'] / 100     # +2.87pp, 2.04pp
EDGE15_HOLD, EDGE15_HOLD_SE = E['nfl_NO_15_60_hold']['hit_minus_cost_pp'] / 100, E['nfl_NO_15_60_hold']['se_pp'] / 100  # +1.85, 2.35
GAME_SD = EDGE15_SE * math.sqrt(E['nfl_NO_15_60']['games'])      # per-game SD of mean(hit-cost) ~12.7pp (cluster)
RHO_GAME = 0.056                                       # within-game correlation implied by design effect (see GROWTH_PLAN.md)
TAU = math.sqrt(RHO_GAME * (A15 + EDGE15_PT) * (1 - A15 - EDGE15_PT))  # game-level shock SD on hit prob (~11.7pp)
DEPTH15_USD = D['nfl_NO_15_60']['usd_median']          # $232 top-of-book NO depth per rung (median)
ADEEP = 0.938                                          # avg NO ask on 0.90-0.98 rungs (NO_COMBO_SCALEUP)
R_DEEP_PT, R_DEEP_SE, R_DEEP_OPT = 0.9966, 0.0088, 1.0117   # per-leg hit/ask (n=1,922), SE from LCB90, receptions subgroup
def haircut(M):                                        # fitted from 27 real RFQ fills; capped at 0.98 (best small-ticket fills)
    return np.minimum(0.98, np.exp(H['a'] + H['b'] * np.log(M)))

# ---------------- calendar (ASSUMPTION: approx NFL schedule, games/week) ----------------
def nfl_calendar():
    wk = []
    d0 = dt.date(2026, 11, 26)
    for i, g in enumerate([16, 15, 16, 16, 16, 16]): wk.append((d0 + dt.timedelta(7 * i), g))
    for d, g in [((2027, 1, 9), 6), ((2027, 1, 16), 4), ((2027, 1, 24), 2), ((2027, 2, 7), 1)]: wk.append((dt.date(*d), g))
    for yr, start in ((2027, dt.date(2027, 9, 9)), (2028, dt.date(2028, 9, 7))):
        for i in range(18): wk.append((start + dt.timedelta(7 * i), 15))
        pl = start + dt.timedelta(7 * 18 + 2)
        for j, g in enumerate([6, 4, 2, 0, 1]):
            if g: wk.append((pl + dt.timedelta(7 * j), g))
    return wk
def yearround_calendar(games=50):
    d0 = dt.date(2026, 11, 26); return [(d0 + dt.timedelta(7 * i), games) for i in range(115)]
NFL = nfl_calendar()

# ---------------- core simulator ----------------
CHUNK = 20_000
def run(cfg, seed=20261122):
    cal = cfg.get('calendar', NFL)
    parts = [run_chunk(cfg, seed + i, min(CHUNK, PATHS - i * CHUNK)) for i in range(math.ceil(PATHS / CHUNK))]
    B = np.concatenate([p[0] for p in parts]); alive = np.concatenate([p[1] for p in parts])
    hit_wk = {t: np.concatenate([p[2][t] for p in parts]) for t in THRESH}
    wk_B = {d: np.concatenate([p[3][d] for p in parts]) for d in parts[0][3]}
    return summarize(cfg, cal, B, alive, hit_wk, wk_B)

def run_chunk(cfg, seed, N):
    rng = np.random.default_rng(seed)
    cal = cfg.get('calendar', NFL)
    B = np.full(N, START)
    alive = np.ones(N, bool)
    hit_wk = {t: np.full(N, -1) for t in THRESH}
    # truth draw per path
    truth = cfg['truth']
    if truth == 'E0':        e15 = np.full(N, -FEE(A15)); rdeep = np.full(N, 1.0)       # market fair at the ask: you pay fee/spread only
    elif truth == 'MEAS':    e15 = rng.normal(EDGE15_PT, EDGE15_SE, N); rdeep = rng.normal(R_DEEP_PT, R_DEEP_SE, N)
    elif truth == 'HOLD':    e15 = rng.normal(EDGE15_HOLD, EDGE15_HOLD_SE, N); rdeep = rng.normal(R_DEEP_PT, R_DEEP_SE, N)
    elif truth == 'OPT':     e15 = np.full(N, EDGE15_PT + EDGE15_SE); rdeep = np.full(N, R_DEEP_OPT)
    else: raise ValueError(truth)
    p15 = C15 + e15
    # forward-evidence tracker for gated policy (all band rungs observed each week, game-clustered noise)
    fw_sum = np.zeros(N); fw_g = np.zeros(N)
    depth_mult = cfg.get('depth_mult', 1.0)
    combo_cap = cfg.get('combo_cap', 250.0)            # ASSUMPTION: max $ stake per RFQ combo ticket
    wk_B = {}
    ds_ = [d for d, g in cal if g]; SNAP = {max([d for d in ds_ if d <= c] or [ds_[0]]) for c in (dt.date(2026,12,6), dt.date(2027,2,28), dt.date(2028,2,29))}
    for w, (date, G) in enumerate(cal):
        if G == 0: continue
        Bstart = B.copy(); pnl = np.zeros(N)
        # ---- observe forward evidence (independent of whether we bet) ----
        y = e15 + rng.normal(0, GAME_SD / math.sqrt(G), N)
        fw_sum += y * G; fw_g += G
        fw_mean = fw_sum / fw_g; fw_se = GAME_SD / np.sqrt(fw_g)
        # ---- singles NO 15-60c ----
        s = cfg.get('singles')
        if s:
            m = s.get('per_game', 2)
            if s.get('policy') == 'gated':
                lcb = fw_mean - 1.2816 * fw_se
                unlocked = (fw_g >= s.get('gate_games', 40)) & (lcb > 0)
                e_hat = np.where(unlocked, fw_mean * fw_mean**2 / (fw_mean**2 + fw_se**2), 0.0)
                fstar = np.clip(e_hat / (1 - C15), 0, None) * s.get('kelly', 0.25)
                stage2 = unlocked & (Bstart >= 1000) & (fw_g >= 100)
                m_arr = np.where(stage2, s.get('per_game_s2', 4), m)
                q = np.floor(fstar * Bstart / C15)
                q = np.where(unlocked & (q < 1) & (fstar > 0) & (C15 <= 0.05 * Bstart), 1, q)   # min order: 1 contract if <=5% of bankroll
                s0 = s.get('stage0_legs', 4)
                q = np.where(unlocked, q, np.where(Bstart >= C15 / 0.05, 1, 0) if s0 else 0)   # stage 0: 1 contract on <=s0 legs
                nmax = np.where(unlocked, m_arr * G, np.minimum(s.get('stage0_legs', 4), m * G))
                maker_on = stage2 & s.get('maker_s2', True)
            else:
                if s.get('sizing') == 'kelly':
                    eb = EDGE15_PT
                    if s.get('unc_adj', True): eb = eb * eb**2 / (eb**2 + EDGE15_SE**2)
                    f = s['kelly'] * eb / (1 - C15)
                else: f = s['ff']
                q = np.floor(f * Bstart / C15)
                q = np.where((q < 1) & (C15 <= 0.05 * Bstart), 1, q)      # min order: 1 contract if <=5% of bankroll
                nmax = np.full(N, m * G); maker_on = np.full(N, bool(s.get('maker')))
            qcap = math.floor(DEPTH15_USD * depth_mult / A15)               # top-of-book depth cap (contracts per rung)
            q = np.minimum(q, qcap)
            exp_cap = s.get('exp_cap', 0.6)
            n_act = np.minimum(nmax, np.floor(exp_cap * Bstart / np.maximum(q * C15, 1e-9)))
            n_act = np.where(q > 0, n_act, 0)
            NB = int(np.max(nmax))
            if NB > 0 and n_act.max() > 0:
                gid = np.arange(NB) // max(1, int(np.max(m_arr)) if s.get('policy') == 'gated' else m)
                gid = np.minimum(gid, G - 1)
                z = rng.normal(0, TAU, (N, G))
                pb = np.clip(p15[:, None] + z[:, gid], 0.01, 0.99)
                maker_gain = s.get('maker_gain', 0.02); fill = s.get('maker_fill', 0.5)
                # maker: only a fraction of orders fill; filled contracts earn +maker_gain (lit ~2pp, ASSUMPTION it transfers)
                filled = np.where(maker_on[:, None], rng.random((N, NB)) < fill, True)
                pb = pb + np.where(maker_on[:, None], maker_gain, 0.0)
                hits = rng.random((N, NB)) < pb
                act = (np.arange(NB)[None, :] < n_act[:, None]) & filled
                cost = q * C15 * act.sum(1)
                pay = q * (hits & act).sum(1)
                pnl += pay - cost
        # ---- combos (deep-NO legs) ----
        for c in cfg.get('combos', []):
            k = c['k']; n_t = c.get('tickets', 1)
            if G < c.get('min_games', math.ceil(k / 2)): continue
            M = ADEEP ** -k; Rh = float(haircut(M)) * c.get('extra_haircut', 1.0); net = M * Rh
            pwin = np.clip((ADEEP * rdeep) ** k * c.get('corr_lift', 1.0), 0, 1)
            if c.get('sizing') == 'kelly':
                pb_ = (ADEEP * c['believed_r']) ** k; b = net - 1
                f = max(0.0, (pb_ * b - (1 - pb_)) / b) * c['kelly']
                stake = f * Bstart
            elif c.get('sizing') == 'fixed_usd':
                stake = np.full(N, c['usd'])
            else:
                stake = c['ff'] * Bstart
            stake = np.where((stake > 0) & (stake < 1.0), np.where(1.0 <= c.get('min_ok_frac', 0.20) * Bstart, 1.0, 0.0), stake)
            stake = np.minimum(stake, combo_cap)
            stake = np.where(stake * n_t > Bstart + pnl.clip(max=0), 0, stake)
            for _ in range(n_t):
                win = rng.random(N) < pwin
                pnl += np.where(win, stake * (net - 1), -stake)
        B = np.where(alive, Bstart + pnl, B)
        B = np.maximum(B, 0)
        alive &= B >= RUIN
        for t in THRESH:
            newly = (hit_wk[t] < 0) & (B >= t); hit_wk[t][newly] = w
        if date in SNAP: wk_B[date] = B.copy()
    return B, alive, hit_wk, wk_B

def summarize(cfg, cal, B, alive, hit_wk, wk_B):
    dates = [d for d, g in cal if g]
    def pct(x): return {'p10': round(float(np.percentile(x, 10)), 2), 'median': round(float(np.median(x)), 2), 'p90': round(float(np.percentile(x, 90)), 2)}
    out = {'name': cfg['name'], 'truth': cfg['truth'], 'final': pct(B), 'ruin': round(float((~alive).mean()), 4)}
    for label, cut in (('2wk', dt.date(2026, 12, 6)), ('feb2027', dt.date(2027, 2, 28)), ('feb2028', dt.date(2028, 2, 29))):
        ds = [d for d in dates if d <= cut]
        if ds and ds[-1] in wk_B: out[label] = pct(wk_B[ds[-1]])
    out['p_reach'] = {}; out['median_date_reached'] = {}
    for t in THRESH:
        hw = hit_wk[t]; out['p_reach'][str(t)] = round(float((hw >= 0).mean()), 5)
        if (hw >= 0).any():
            mw = int(np.median(hw[hw >= 0])); out['median_date_reached'][str(t)] = str(cal[mw][0])
    return out

# ---------------- configurations ----------------
def configs():
    C = []
    truths = ['E0', 'MEAS', 'HOLD', 'OPT']
    for tr in truths:
        # singles: taker, kelly fractions with edge-uncertainty adjustment, and fixed fraction
        for kf in (0.1, 0.25, 0.5):
            C.append({'name': f'S-NO15-60 taker Kelly{kf}', 'truth': tr, 'singles': {'sizing': 'kelly', 'kelly': kf}})
        C.append({'name': 'S-NO15-60 taker FULL Kelly no-unc-adj (upper bound, reckless)', 'truth': tr, 'singles': {'sizing': 'kelly', 'kelly': 1.0, 'unc_adj': False, 'exp_cap': 0.9}})
        C.append({'name': 'S-NO15-60 taker Kelly0.5 no-unc-adj', 'truth': tr, 'singles': {'sizing': 'kelly', 'kelly': 0.5, 'unc_adj': False}})
        for ff in (0.01, 0.02):
            C.append({'name': f'S-NO15-60 taker fixed {int(ff*100)}%/bet', 'truth': tr, 'singles': {'sizing': 'ff', 'ff': ff}})
        C.append({'name': 'S-NO15-60 MAKER(fill50%,+2pp) Kelly0.25', 'truth': tr, 'singles': {'sizing': 'kelly', 'kelly': 0.25, 'maker': True}})
        C.append({'name': 'S-NO15-60 taker Kelly0.25 depth x5', 'truth': tr, 'singles': {'sizing': 'kelly', 'kelly': 0.25}, 'depth_mult': 5})
        C.append({'name': 'S-NO15-60 taker Kelly0.25 6/game depth x5', 'truth': tr, 'singles': {'sizing': 'kelly', 'kelly': 0.25, 'per_game': 6, 'exp_cap': 0.8}, 'depth_mult': 5})
        # combos of deep-NO legs
        for k, lab in ((10, '~1.9x'), (22, '~4x'), (36, '~10x')):
            for ff in (0.02, 0.05, 0.10):
                C.append({'name': f'C-deepNO {k}leg {lab} fixed {int(ff*100)}%', 'truth': tr, 'combos': [{'k': k, 'ff': ff, 'tickets': 2 if k == 10 else 1, 'min_games': 10 if k == 10 else (11 if k == 22 else 12)}]})
            C.append({'name': f'C-deepNO {k}leg {lab} Kelly0.25 believing OPT r', 'truth': tr, 'combos': [{'k': k, 'sizing': 'kelly', 'kelly': 0.25, 'believed_r': R_DEEP_OPT, 'tickets': 2 if k == 10 else 1, 'min_games': 10 if k == 10 else (11 if k == 22 else 12)}]})
        C.append({'name': 'C-deepNO 22leg ~4x fixed 5% + same-game 12% extra haircut', 'truth': tr, 'combos': [{'k': 22, 'ff': 0.05, 'extra_haircut': 0.88, 'min_games': 11}]})
        # barbell: singles Kelly0.25 + 1%/wk longshot ~50x combo
        C.append({'name': 'BARBELL singles K0.25 + 1%/wk 61-leg ~50x', 'truth': tr, 'singles': {'sizing': 'kelly', 'kelly': 0.25},
                  'combos': [{'k': 61, 'ff': 0.01, 'min_games': 13, 'min_ok_frac': 0.02}]})
        C.append({'name': 'BARBELL 4x combo 5% + 1%/wk ~50x', 'truth': tr, 'combos': [{'k': 22, 'ff': 0.05, 'min_games': 11}, {'k': 61, 'ff': 0.01, 'min_games': 13, 'min_ok_frac': 0.02}]})
        # current practice: per NFL week 3 x ~4x + 3 x ~550x tickets at $1.45 each (NFL r)
        C.append({'name': 'CURRENT PRACTICE (NFL wk: 3x~4x + 3x~550x @$1.45)', 'truth': tr,
                  'combos': [{'k': 22, 'sizing': 'fixed_usd', 'usd': 1.45, 'tickets': 3, 'min_games': 11, 'min_ok_frac': 1.0},
                             {'k': 70, 'sizing': 'fixed_usd', 'usd': 1.45, 'tickets': 3, 'min_games': 13, 'min_ok_frac': 1.0}]})
        # RECOMMENDED gated policy
        C.append({'name': 'GATED PLAN (stage0 1-contract probes -> fwd-LCB gate -> K0.25 -> maker+4/game at $1k)', 'truth': tr,
                  'singles': {'policy': 'gated', 'kelly': 0.25, 'per_game': 2, 'per_game_s2': 4, 'exp_cap': 0.3}})
        C.append({'name': 'GATED PLAN, depth x5', 'truth': tr, 'depth_mult': 5,
                  'singles': {'policy': 'gated', 'kelly': 0.25, 'per_game': 2, 'per_game_s2': 4, 'exp_cap': 0.3}})
    # HYPOTHETICAL: same NFL-sized edge found year-round across sports, ~50 games/week, NFL-like depth (NOT measured; NBA/NHL measured NEGATIVE)
    for tr in ('MEAS', 'OPT'):
        C.append({'name': 'HYPOTHETICAL year-round 50 games/wk, GATED, depth x5', 'truth': tr, 'calendar': yearround_calendar(), 'depth_mult': 5,
                  'singles': {'policy': 'gated', 'kelly': 0.25, 'per_game': 2, 'per_game_s2': 4, 'exp_cap': 0.3}})
        C.append({'name': 'HYPOTHETICAL year-round 50 games/wk, GATED, depth x20 (~$4.6k/rung)', 'truth': tr, 'calendar': yearround_calendar(), 'depth_mult': 20,
                  'singles': {'policy': 'gated', 'kelly': 0.25, 'per_game': 2, 'per_game_s2': 4, 'exp_cap': 0.3}})
    return C

if __name__ == '__main__':
    res = []
    for cfg in configs():
        r = run(cfg); res.append(r)
        print(f"{r['truth']:5} {r['name'][:62]:62} med {r['final']['median']:>12} p10 {r['final']['p10']:>10} p90 {r['final']['p90']:>12} "
              f"P100 {r['p_reach']['100']:.3f} P1k {r['p_reach']['1000']:.3f} P10k {r['p_reach']['10000']:.4f} P1M {r['p_reach']['1000000']:.5f} ruin {r['ruin']:.3f}", flush=True)
    meta = {'paths': PATHS, 'start': START, 'seed': 20261122, 'C15': C15, 'A15': A15, 'EDGE15_PT': EDGE15_PT, 'EDGE15_SE': EDGE15_SE,
            'GAME_SD': GAME_SD, 'TAU': TAU, 'DEPTH15_USD': DEPTH15_USD, 'haircut_fit': H,
            'calendar_weeks': len([1 for d, g in NFL if g]), 'horizon_end': str(NFL[-1][0])}
    json.dump({'meta': meta, 'results': res}, open(os.path.join(HERE, 'sim_results.json'), 'w'), indent=1)
    L = [f"# Sim results ({PATHS:,} paths/config, start ${START}, horizon {meta['horizon_end']}, {meta['calendar_weeks']} NFL betting weeks unless HYPOTHETICAL)", '',
         'Truth: E0 = market fair at the ask (we only pay fees); MEAS = per-path edge drawn from our measured estimate +/- SE; HOLD = Nov13+ holdout estimate +/- SE; OPT = point + 1 SE fixed.', '',
         '| truth | strategy | 2wk median | Feb-2027 p10/med/p90 | horizon p10 / median / p90 | P($100) | P($1k) | P($10k) | P($100k) | P($1M) | median date $100 / $1k | ruin (<$1) |', '|' + '---|' * 12]
    for r in res:
        f = r['final']; fb = r.get('feb2027', {}); md = r['median_date_reached']
        L.append(f"| {r['truth']} | {r['name']} | {r.get('2wk', {}).get('median', '')} | {fb.get('p10','')}/{fb.get('median','')}/{fb.get('p90','')} | {f['p10']} / {f['median']} / {f['p90']} | "
                 f"{r['p_reach']['100']:.3f} | {r['p_reach']['1000']:.3f} | {r['p_reach']['10000']:.4f} | {r['p_reach']['100000']:.5f} | {r['p_reach']['1000000']:.5f} | {md.get('100','-')} / {md.get('1000','-')} | {r['ruin']:.3f} |")
    open(os.path.join(HERE, 'sim_results.md'), 'w').write('\n'.join(L) + '\n')
