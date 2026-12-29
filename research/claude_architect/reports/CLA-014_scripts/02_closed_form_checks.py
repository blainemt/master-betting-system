#!/usr/bin/env python3
"""CLA-014 script 02: recompute the hand-derived reference values in the report (Appendix B).
NOT EXECUTED in the authoring session (no interpreter was permitted). Pure stdlib; no data files, no network.
Run:  python3 research/claude_architect/reports/CLA-014_scripts/02_closed_form_checks.py
Each line prints  name | computed | report value | tolerance | OK/CHECK.
"""
import math

ROWS = []


def chk(name, got, want, tol):
    ROWS.append((name, got, want, tol, 'OK' if abs(got - want) <= tol else 'CHECK'))


def phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def pois_sf(k, lam):  # P(X >= k)
    return 1.0 - sum(math.exp(-lam) * lam ** j / math.factorial(j) for j in range(k))


# ---- pooled realised ladders, 2024-2026 (backtests/k_outs_results_raw_v2.json, base_rate fields) ----
K = {2: (0.9161, 0.9207, 0.9060), 3: (0.8163, 0.8107, 0.7999), 4: (0.6796, 0.6734, 0.6584), 5: (0.5241, 0.5168, 0.4949),
     6: (0.3780, 0.3605, 0.3495), 7: (0.2419, 0.2307, 0.2276), 8: (0.1452, 0.1437, 0.1320), 9: (0.0779, 0.0781, 0.0800),
     10: (0.0378, 0.0404, 0.0387)}
O = {10: (0.9082, 0.9082, 0.8785), 11: (0.8924, 0.8916, 0.8629), 12: (0.8685, 0.8716, 0.8386), 13: (0.7981, 0.7975, 0.7623),
     14: (0.7557, 0.7570, 0.7203), 15: (0.7063, 0.7053, 0.6738), 16: (0.5168, 0.5044, 0.4846), 17: (0.4638, 0.4449, 0.4228),
     18: (0.4019, 0.3833, 0.3609), 19: (0.1818, 0.1625, 0.1545), 20: (0.1527, 0.1381, 0.1296), 21: (0.1282, 0.1143, 0.1063)}
N = (4944, 4954, 4938)
pool = lambda t: sum(n * x for n, x in zip(N, t)) / sum(N)
Kp = {k: pool(v) for k, v in K.items()}
Op = {k: pool(v) for k, v in O.items()}
chk('pooled P(K>=2)', Kp[2], 0.9143, 0.002); chk('pooled P(K>=3)', Kp[3], 0.8090, 0.002); chk('pooled P(K>=5)', Kp[5], 0.5119, 0.002)
for k, w in ((12, 0.8596), (15, 0.6951), (16, 0.5019), (18, 0.3820), (19, 0.1663)):
    chk(f'pooled P(outs>={k})', Op[k], w, 0.002)
atoms = (Op[12] - Op[13]) + (Op[15] - Op[16]) + (Op[18] - Op[19])
chk('P(outs=12)+P(15)+P(18)', atoms, 0.4825, 0.003)
mid = sum(Op[a] - Op[a + 1] for a in (13, 14, 16, 17, 19, 20))
chk('share of 12..20 exits at inning boundary', atoms / (atoms + mid), 0.65, 0.01)

# moments of K (assumed: P(K>=1)=0.98; tail 11+: .018,.008,.003,.001) -- assumptions flagged in the report
surv = {1: 0.98, **Kp, 11: 0.018, 12: 0.008, 13: 0.003, 14: 0.001}
mK = sum(surv.values()); vK = sum((2 * k - 1) * p for k, p in surv.items()) - mK ** 2
chk('mean K', mK, 4.77, 0.03); chk('var K', vK, 6.2, 0.15); chk('SD K', math.sqrt(vK), 2.49, 0.03)
for k, w in ((2, 0.951), (3, 0.855), (5, 0.518), (8, 0.111), (10, 0.024)):
    chk(f'Poisson(4.77) P(K>={k})', pois_sf(k, 4.77), w, 0.002)

# moments of outs (assumed lower ladder 1..9 and tail 22..27, as stated in the report)
low = dict(zip(range(1, 10), (0.998, 0.995, 0.99, 0.975, 0.97, 0.96, 0.95, 0.94, 0.93)))
hi = dict(zip(range(22, 28), (0.030, 0.024, 0.018, 0.004, 0.003, 0.002)))
so = {**low, **Op, **hi}
mO = sum(so.values()); vO = sum((2 * k - 1) * p for k, p in so.items()) - mO ** 2
chk('mean outs', mO, 15.4, 0.2); chk('SD outs', math.sqrt(vO), 4.4, 0.15)
for k, w in ((10, 0.910), (12, 0.812), (15, 0.581), (16, 0.491), (18, 0.317), (19, 0.240)):
    chk(f'Normal(15.4,4.4) P(outs>={k})', phi((15.4 - (k - 0.5)) / 4.4), w, 0.005)


# ---- strikeouts given exposure ----
def p_k_le1(bf, k):
    return (1 - k) ** bf + bf * k * (1 - k) ** (bf - 1)


chk('P(K<=1 | BF=22,k=.28)', p_k_le1(22, 0.28), 0.0069, 0.0005); chk('P(K<=1 | BF=8,k=.28)', p_k_le1(8, 0.28), 0.2969, 0.001)
chk('P(K<=1 | BF=18,k=.215)', p_k_le1(18, 0.215), 0.0760, 0.001); chk('P(K<=1 | BF=22,k=.215)', p_k_le1(22, 0.215), 0.0342, 0.001)
chk('P(K<=1 | BF=8,k=.215)', p_k_le1(8, 0.215), 0.460, 0.002)
fail = 0.95 * p_k_le1(22, 0.28) + 0.05 * p_k_le1(8, 0.28)
chk('ace over-1.5 failure with 5% early exit', fail, 0.021, 0.001); chk('share of failure from early exit', 0.05 * p_k_le1(8, 0.28) / fail, 0.69, 0.02)

# ---- plate appearances by lineup slot: T ~ Normal(38.06, 4.3), continuity-corrected ----
MU, SD = 38.06, 4.3
REPO = {1: 4.65, 2: 4.55, 3: 4.45, 4: 4.35, 5: 4.25, 6: 4.13, 7: 4.01, 8: 3.90, 9: 3.77}  # features/asof_common.py:5


def pa_pmf(slot):
    ge = {m: phi((MU - (9 * (m - 1) + slot - 0.5)) / SD) for m in (4, 5, 6, 7)}
    return {3: 1 - ge[4], 4: ge[4] - ge[5], 5: ge[5] - ge[6], 6: ge[6] - ge[7], 7: ge[7]}


def p_ge1(slot, r):
    return 1 - sum(p * (1 - r) ** n for n, p in pa_pmf(slot).items())


for s in range(1, 10):
    e = sum(n * p for n, p in pa_pmf(s).items())
    chk(f'E[PA] slot {s} vs repo constant', e, REPO[s], 0.035)
for s, w in ((1, 0.642), (5, 0.285), (9, 0.067)):
    pm = pa_pmf(s); chk(f'P(PA>=5) slot {s}', pm[5] + pm[6] + pm[7], w, 0.005)
for s, w in ((1, 0.684), (2, 0.675), (5, 0.647), (7, 0.627), (9, 0.607)):
    chk(f'P(1+ hit) h=.22 slot {s}', p_ge1(s, 0.22), w, 0.003)
chk('P(1+ hit) h=.295 slot 1', p_ge1(1, 0.295), 0.80, 0.005)
for q, w in ((0.015, 0.065), (0.0225, 0.096), (0.030, 0.127), (0.0375, 0.156), (0.060, 0.240)):
    chk(f'P(HR>=1) slot 3 q={q}', p_ge1(3, q), w, 0.003)

# ---- structural correlation priors (inputs as listed in report section 6.2) ----
sdK, sdO, kp = 2.49, 4.4, 4.77 / 15.4
sdRsp, sdRbp, sdRt = 2.3, 1.8, 3.05
c_o_rsp, c_o_rbp, c_o_h = -0.50, -0.25, -0.15
sdH, varH, varTB, sdTB, varHR, sdHR = 0.876, 0.767, 2.88, 1.70, 0.122, 0.35
cov_o_rt = c_o_rsp * sdO * sdRsp + c_o_rbp * sdO * sdRbp
chk('Corr(K, outs) thinning', kp * sdO / sdK, 0.55, 0.02)
chk('Corr(outs, opp team total)', cov_o_rt / (sdO * sdRt), -0.52, 0.02)
chk('Corr(K, opp team total)', kp * cov_o_rt / (sdK * sdRt), -0.29, 0.02)
chk('Corr(K, game total)', kp * cov_o_rt / (sdK * sdRt * math.sqrt(2)), -0.20, 0.02)
cov_o_hi = c_o_h * sdO * 2.3 / 9
chk('Corr(K, opp batter hits) hook-aware', kp * cov_o_hi / (sdK * sdH), -0.024, 0.004)
chk('Corr(K, opp batter hits) fixed-BF bound', -2.4 * 0.22 * 0.215 / (sdK * sdH), -0.052, 0.004)
chk('Corr(outs, opp batter hits)', cov_o_hi / (sdO * sdH), -0.044, 0.004)
chk('Corr(batter hits, own team total)', 0.67 * varH * (1 + 8 * 0.04) / (sdH * sdRt), 0.25, 0.02)
chk('Corr(batter HR, own team total)', (1.40 * varHR + 0.03) / (sdHR * sdRt), 0.19, 0.02)
chk('Corr(batter hits, game total)', 0.67 * varH * 1.32 / (sdH * sdRt * math.sqrt(2)), 0.18, 0.02)

# ---- certification sample sizes ----
for p, w in ((0.80, 1537), (0.85, 1225), (0.90, 864)):
    chk(f'Wilson n at p={p}', p * (1 - p) * (1.96 / 0.02) ** 2, w, 2)

if __name__ == '__main__':
    bad = 0
    for name, got, want, tol, flag in ROWS:
        bad += flag != 'OK'
        print(f'{name:<46} | {got:10.4f} | {want:10.4f} | {tol:7.4f} | {flag}')
    print(f'\n{len(ROWS)} checks, {bad} outside tolerance')
