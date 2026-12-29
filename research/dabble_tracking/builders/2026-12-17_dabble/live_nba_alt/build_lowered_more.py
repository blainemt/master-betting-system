import json, re, unicodedata, math, collections, sys
import numpy as np
from scipy.optimize import milp, LinearConstraint, Bounds
sys.path.insert(0, '/workspace/master-betting/research/dabble_tracking/board')
import slip_estimator as se

def norm(s):
    s = ''.join(ch for ch in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(ch))
    s = re.sub(r"[.'’]", "", s.lower())
    s = re.sub(r"-", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return ' '.join(s.split())

# 1. 5:00 PM ET Official NBA Injury Report exclusions
txt = open('live_nba_alt/nba_inj_0500.txt').read()
nba_pdf_excl = {}
in_1217 = False
for ln in txt.splitlines():
    if '12/17/2026' in ln: in_1217 = True
    elif '12/18/2026' in ln: in_1217 = False
    if not in_1217: continue
    m = re.search(r'([A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*,\s*[A-Z][a-zA-Z\'\-\.]*(?:\s+[A-Z][a-zA-Z\'\-\.]*)*)\s+(Out|Doubtful|Questionable|Probable)\b', ln)
    if m:
        raw_name = m.group(1).strip()
        for tw in ('Mavericks','76ers','Blazers','Pacers','Hawks','Nuggets'):
            if tw in raw_name: raw_name = raw_name.split(tw, 1)[1].strip()
        parts = [p.strip() for p in raw_name.split(',', 1)]
        if len(parts) == 2:
            nba_pdf_excl[norm(f"{parts[1]} {parts[0]}")] = m.group(2)

# 2. ESPN NBA injuries, rosters, scoreboards
INJ = {}
for t in json.load(open('live_nba_alt/inj_nba.json')).get('injuries', []):
    for i in t.get('injuries', []):
        nm = norm((i.get('athlete') or {}).get('displayName'))
        st = i.get('status')
        if nm and st and st != 'Active':
            INJ[nm] = st

ROS_TEAM = {}
ROS_BAD = {}
for a in json.load(open('live_nba_alt/rosters.json'))['nba']:
    nm = norm(a['name'])
    ROS_TEAM[nm] = a['team']
    if a.get('status') != 'Active' or any(st != 'Active' for st, _ in a.get('inj', [])):
        ROS_BAD[nm] = (a.get('status'), a.get('inj'))

GAME_INFO = {}
for e in json.load(open('live_nba_alt/sb_nba.json'))['events']:
    comp = e['competitions'][0]
    odds = comp.get('odds', [{}])[0] if comp.get('odds') else {}
    GAME_INFO[e['id']] = dict(short=e['shortName'], ou=odds.get('overUnder'), spread=odds.get('details'), state=e['status']['type']['state'])

# 3. Fresh 2:06 PM PT NBA model predictions (exact empirical PMFs)
pred = json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-17.json'))
P = {norm(k): v for k, v in pred['players'].items()}

# Lowered alt steps ONLY (strictly below main line)
STAT_MAP = {
    'points':     ('player_points',   [-1, -2, -3, -4, -5]),
    'rebounds':   ('player_rebounds', [-1, -2]),
    'assists':    ('player_assists',  [-1, -2]),
    'three-made': ('player_threes',   [-1]),
}

def pmf_over(pmf, line):
    k = int(math.floor(line)) + 1
    return sum(pmf[k:]) if k < len(pmf) else 0.0

def pmf_under(pmf, line):
    k = int(math.floor(line)) + 1
    return sum(pmf[:k]) if k <= len(pmf) else 1.0

def norm_cdf(z): return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
def inv_norm_cdf(p):
    lo, hi = -5.0, 5.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid) < p: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

rows = [r for r in json.load(open('live_nba_alt/nba_rows.json')) if r['start_utc'].startswith('2026-12-18T0')]

cands_more_alt = []
cands_main_more = []
cands_main_all = []

for r in rows:
    if r['raw_type'] not in STAT_MAP: continue
    mkey, steps = STAT_MAP[r['raw_type']]
    nm = norm(r['player'])
    if nm in nba_pdf_excl or nm in INJ or nm in ROS_BAD: continue
    pobj = P.get(nm)
    if not pobj: continue
    if pobj.get('injury_effective_status') not in ('Not listed', 'Available', None): continue
    if pobj.get('cold_start'): continue
    mkt = pobj.get('markets', {}).get(mkey)
    if not mkt or not mkt.get('pmf'): continue
    pmf = mkt['pmf']
    mean = float(mkt['mean'])
    sd = max(float(mkt['predictive_sd']), 0.75)
    team = pobj['team']
    rt = ROS_TEAM.get(nm)
    if rt and rt != team: continue
    ev_id = pobj['event_id']
    gi = GAME_INFO.get(ev_id, {})
    if gi.get('state') != 'pre': continue

    main_line = float(r['line'])
    op = r.get('over_price')
    up = r.get('under_price')
    if not op or not up: continue
    p_mkt_over = (1.0/op) / (1.0/op + 1.0/up)
    p_mkt_under = 1.0 - p_mkt_over

    z_mkt_main = inv_norm_cdf(min(0.98, max(0.02, p_mkt_under)))
    mkt_mean = main_line - z_mkt_main * sd

    # Main lines (for EV benchmark)
    for side in ('over', 'under'):
        p_mod = pmf_over(pmf, main_line) if side == 'over' else pmf_under(pmf, main_line)
        dec = op if side == 'over' else up
        m, k, _ = se.leg_multiplier(dec)
        item = dict(
            player=r['player'], team=team, game=r['game'], short=gi.get('short'),
            start_pt=r['start_pt'], start_ts=r['start_ts'], stat=r['raw_type'],
            main_line=main_line, alt_line=main_line, delta=0, side=side,
            p_mod=p_mod, p_mkt=p_mkt_over if side=='over' else p_mkt_under,
            est_dec=dec, est_mult=m, mult_kind=k, mean=mean, sd=sd,
            ev=p_mod * m, ev_id=ev_id, ou=gi.get('ou'), spread=gi.get('spread')
        )
        cands_main_all.append(item)
        if side == 'over': cands_main_more.append(item)

    # Lowered MORE alt lines ONLY (alt_line < main_line, alt_line >= 0.5)
    main_p_over = pmf_over(pmf, main_line)
    main_m_over = se.leg_multiplier(op)[0]
    for delta in steps:
        alt_line = main_line + delta
        if alt_line < 0.5: continue
        # For points, keep realistic alt floors (>= 4.5 so we don't suggest "0.5 points" which Dabble won't offer)
        if r['raw_type'] == 'points' and alt_line < 4.5: continue
        p_mod = pmf_over(pmf, alt_line)
        if p_mod < 0.60: continue
        p_mkt_u = norm_cdf((alt_line - mkt_mean) / sd)
        p_mkt = 1.0 - p_mkt_u
        # Keep realistic Dabble alt range (market prob 53%..80% -> est_mult 0.6x..0.8x, meaningful payouts!)
        if p_mkt > 0.80 or p_mkt < 0.52: continue
        est_dec = round(1.0 / (p_mkt * 1.04), 2)
        m, k, _ = se.leg_multiplier(est_dec)
        if m < 0.6: continue
        cands_more_alt.append(dict(
            player=r['player'], team=team, game=r['game'], short=gi.get('short'),
            start_pt=r['start_pt'], start_ts=r['start_ts'], stat=r['raw_type'],
            main_line=main_line, alt_line=alt_line, delta=delta, side='over',
            p_mod=p_mod, p_mkt=p_mkt, est_dec=est_dec, est_mult=m, mult_kind=k,
            mean=mean, sd=sd, main_p=main_p_over, main_m=main_m_over,
            ev=p_mod * m, main_ev=main_p_over * main_m_over,
            ev_gain=p_mod * m - main_p_over * main_m_over,
            ev_id=ev_id, ou=gi.get('ou'), spread=gi.get('spread'),
            edge_pts=round((p_mod - p_mkt) * 100, 1)
        ))

print(f"Lowered-More alt candidates (est_mult >= 0.6x, model >= 60%): {len(cands_more_alt)} across {len(set(c['player'] for c in cands_more_alt))} unique healthy players")

best_by_pl = {}
for c in cands_more_alt:
    if c['player'] not in best_by_pl or c['ev'] > best_by_pl[c['player']]['ev']:
        best_by_pl[c['player']] = c

top = sorted(best_by_pl.values(), key=lambda x: -x['ev'])
print("\n=== TOP 25 UNIQUE-PLAYER LOWERED-MORE NBA ALT CANDIDATES (est_mult >= 0.6x) ===")
for i, c in enumerate(top[:25], 1):
    print(f"{i:2d}. {c['player']:<22} ({c['team']} {c['short']:<9}) {c['stat']:<10} More {c['alt_line']:<4g} (main {c['main_line']:<4g}, proj {c['mean']:.1f}) | Mod={c['p_mod']*100:.1f}% Mkt~{c['p_mkt']*100:.1f}% (edge {c['edge_pts']:+.1f}) | est_m={c['est_mult']}x | EV={c['ev']:.4f} (vs main {c['main_ev']:.4f})")

def solve_nba(pool, n, min_mult=0.0):
    P0 = [c for c in pool if c['est_mult'] >= min_mult]
    N = len(P0)
    if N < n: return None
    A, lo, hi = [], [], []
    def add(ix, l, h):
        if not ix: return
        row = np.zeros(N); row[ix] = 1
        A.append(row); lo.append(l); hi.append(h)
    add(list(range(N)), n, n)
    for fn in (lambda c: c['player'], lambda c: (c['team'], c['stat'])):
        g = collections.defaultdict(list)
        for i, c in enumerate(P0): g[fn(c)].append(i)
        for ix in g.values(): add(ix, 0, 1)
    # spread across all 3 games
    g = collections.defaultdict(list)
    for i, c in enumerate(P0): g[c['short']].append(i)
    for ix in g.values(): add(ix, 1, max(4, (n + 2) // 2))
    cost = -np.array([math.log(max(c['p_mod'], 1e-4)) + math.log(c['est_mult']) for c in P0])
    res = milp(cost, constraints=LinearConstraint(np.array(A), lo, hi), integrality=np.ones(N), bounds=Bounds(0, 1), options=dict(time_limit=30))
    return None if res.x is None else [P0[i] for i in range(N) if res.x[i] > 0.5]

print("\n=== HEAD-TO-HEAD MODEL EV: LOWERED-MORE ALT vs STANDARD MAIN (NBA) ===")
for n in (6, 8, 10, 12):
    la = solve_nba(cands_more_alt, n, min_mult=0.6)
    la7 = solve_nba(cands_more_alt, n, min_mult=0.7)
    lmm = solve_nba(cands_main_more, n, min_mult=0.0)
    lma = solve_nba(cands_main_all, n, min_mult=0.0)
    for tag, L in [('ALT_MORE(>=0.6x)', la), ('ALT_MORE(>=0.7x)', la7), ('MAIN_MORE       ', lmm), ('MAIN_ALL(M+L)   ', lma)]:
        if not L: continue
        est = se.estimate_slip([x['est_mult'] for x in L])
        jp = math.prod(x['p_mod'] for x in L)
        avg_p = sum(x['p_mod'] for x in L) / len(L)
        print(f"  {n:2d}-pick {tag}: avg_mod={avg_p*100:.1f}% | joint_mod={jp*100:.3f}% | est_pay={est['estimate']:.2f}x (hi {est['high']:.2f}x) | Model_EV={jp*est['estimate']*100:.1f}% (hi {jp*est['high']*100:.1f}%) | games={dict(collections.Counter(x['short'] for x in L))}")
