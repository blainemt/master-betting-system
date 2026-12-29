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

# 1. Load 5:00 PM ET Official NBA Injury Report exclusions (Out, Doubtful, Questionable, Probable)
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

# 2. Load ESPN NBA injuries & rosters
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

# 3. Load fresh 2:06 PM PT NBA model predictions (exact PMFs!)
pred = json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-17.json'))
P = {norm(k): v for k, v in pred['players'].items()}
print(f"Loaded NBA predictions: {len(P)} players, generated {pred['generated']}")

# Map Dabble raw_type -> model market key & typical Dabble NBA alt steps
STAT_MAP = {
    'points': ('player_points', [-5, -4, -3, -2, 2, 3, 4, 5]),
    'rebounds': ('player_rebounds', [-2, -1, 1, 2]),
    'assists': ('player_assists', [-2, -1, 1, 2]),
    'three-made': ('player_threes', [-1, 1, 2]),
}

def pmf_over(pmf, line):
    k = int(math.floor(line)) + 1
    return sum(pmf[k:]) if k < len(pmf) else 0.0

def pmf_under(pmf, line):
    k = int(math.floor(line)) + 1
    return sum(pmf[:k]) if k <= len(pmf) else 1.0

def norm_cdf(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))

def inv_norm_cdf(p):
    # binary search
    lo, hi = -5.0, 5.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid) < p: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

# 4. Load live Dabble NBA rows for TODAY ONLY (2026-12-18T00:00Z .. 05:00Z = Dec 17 evening PT)
rows = [r for r in json.load(open('live_nba_alt/nba_rows.json')) if r['start_utc'].startswith('2026-12-18T0')]
print(f"Tonight's live Dabble NBA rows: {len(rows)} across games: {sorted(set(r['game'] for r in rows))}")

# Role/teammate-out risky unders
RISKY_UNDERS = {
    ('andrew nembhard', 'assists'),   # Haliburton Out + McConnell Q -> PG ball-handling spike
    ('deni avdija', 'points'),        # Holiday D, Lillard Out, Sharpe Out -> usage spike
    ('deni avdija', 'assists'),
    ('tyrese maxey', 'points'),       # Jaylen Brown Q/Out -> PHI usage spike
    ('tyrese maxey', 'assists'),
}

cands_alt = []
cands_main = []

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

    # Implied market mean (using model sd around main line)
    z_mkt_main = inv_norm_cdf(min(0.98, max(0.02, p_mkt_under)))
    mkt_mean = main_line - z_mkt_main * sd

    # Record main line candidates (both sides)
    for side in ('over', 'under'):
        if side == 'under' and (nm, r['raw_type']) in RISKY_UNDERS: continue
        p_mod = pmf_over(pmf, main_line) if side == 'over' else pmf_under(pmf, main_line)
        dec = op if side == 'over' else up
        m, k, _ = se.leg_multiplier(dec)
        cands_main.append(dict(
            player=r['player'], team=team, game=r['game'], short=gi.get('short'),
            start_pt=r['start_pt'], start_ts=r['start_ts'], stat=r['raw_type'],
            main_line=main_line, alt_line=main_line, delta=0, side=side,
            p_mod=p_mod, p_mkt=p_mkt_over if side=='over' else p_mkt_under,
            est_dec=dec, est_mult=m, mult_kind=k, mean=mean, sd=sd,
            ev=p_mod * m, ev_id=ev_id, ou=gi.get('ou'), spread=gi.get('spread')
        ))

    # Record alt-line candidates (safer & harder rungs where alt_line >= 0.5)
    for delta in steps:
        alt_line = main_line + delta
        if alt_line < 0.5: continue
        # Safer More = delta < 0; Safer Less = delta > 0
        for side in ('over', 'under'):
            if side == 'over' and delta > 0: continue   # focus on safer alts (delta < 0 for More, delta > 0 for Less)
            if side == 'under' and delta < 0: continue
            if side == 'under' and (nm, r['raw_type']) in RISKY_UNDERS: continue
            p_mod = pmf_over(pmf, alt_line) if side == 'over' else pmf_under(pmf, alt_line)
            if p_mod < 0.65: continue  # alt slip should target high-confidence legs (>=65% model)
            # Estimate market fair prob at alt_line (using implied mkt_mean & model sd)
            p_mkt_u = norm_cdf((alt_line - mkt_mean) / sd)
            p_mkt = (1.0 - p_mkt_u) if side == 'over' else p_mkt_u
            # Skip ultra-lopsided alts that Dabble hides in-app (>86% market implied -> usually hidden or 0.5x floor)
            if p_mkt > 0.85 or p_mkt < 0.52: continue
            # Market decimal with ~8% vig (matching Dabble public feed ~1.08 overround)
            est_dec = round(1.0 / (p_mkt * 1.04), 2)
            m, k, _ = se.leg_multiplier(est_dec)
            # Compare against main-line EV for same player/stat/side
            main_p = pmf_over(pmf, main_line) if side == 'over' else pmf_under(pmf, main_line)
            main_m = se.leg_multiplier(op if side=='over' else up)[0]
            cands_alt.append(dict(
                player=r['player'], team=team, game=r['game'], short=gi.get('short'),
                start_pt=r['start_pt'], start_ts=r['start_ts'], stat=r['raw_type'],
                main_line=main_line, alt_line=alt_line, delta=delta, side=side,
                p_mod=p_mod, p_mkt=p_mkt, est_dec=est_dec, est_mult=m, mult_kind=k,
                mean=mean, sd=sd, ev=p_mod * m, main_ev=main_p * main_m,
                ev_gain=p_mod * m - main_p * main_m,
                ev_id=ev_id, ou=gi.get('ou'), spread=gi.get('spread')
            ))

print(f"Clean main candidates: {len(cands_main)} | Clean safer-alt candidates (model>=65%, mkt 52-85%): {len(cands_alt)}")

# Best single alt per player
best_by_player = {}
for c in cands_alt:
    if c['player'] not in best_by_player or c['ev'] > best_by_player[c['player']]['ev']:
        best_by_player[c['player']] = c

top_alt = sorted(best_by_player.values(), key=lambda x: -x['ev'])
print("\n=== TOP 25 UNIQUE-PLAYER NBA SAFER-ALT CANDIDATES (BY MODEL_P * EST_MULT) ===")
for i, c in enumerate(top_alt[:25], 1):
    sd = 'More' if c['side']=='over' else 'Less'
    print(f"{i:2d}. {c['player']:<20} ({c['team']} {c['short']:<9}) {c['stat']:<10} {sd:<4} {c['alt_line']:<4g} (main {c['main_line']:g}, proj {c['mean']:.1f}) | Mod={c['p_mod']*100:.1f}% Mkt~{c['p_mkt']*100:.1f}% | est_m={c['est_mult']}x | EV={c['ev']:.4f} (vs main {c['main_ev']:.4f}, d={c['ev_gain']:+.4f})")

# Also compare best 8, 10, 12-leg All-In slips: ALT vs STANDARD MAIN on exact same NBA pool!
def solve_nba(pool, n):
    # 1 leg per player, spread across games (max ceil(n/2) per game)
    N = len(pool)
    A, lo, hi = [], [], []
    def add(ix, l, h):
        if not ix: return
        row = np.zeros(N); row[ix] = 1
        A.append(row); lo.append(l); hi.append(h)
    add(list(range(N)), n, n)
    for fn in (lambda c: c['player'], lambda c: (c['team'], c['stat'])):
        g = collections.defaultdict(list)
        for i, c in enumerate(pool): g[fn(c)].append(i)
        for ix in g.values(): add(ix, 0, 1)
    # cap per game to spread across all 3 games
    g = collections.defaultdict(list)
    for i, c in enumerate(pool): g[c['short']].append(i)
    for ix in g.values(): add(ix, 0, max(4, (n + 2) // 2))
    cost = -np.array([math.log(max(c['p_mod'], 1e-4)) + math.log(c['est_mult']) for c in pool])
    res = milp(cost, constraints=LinearConstraint(np.array(A), lo, hi), integrality=np.ones(N), bounds=Bounds(0, 1), options=dict(time_limit=30))
    return None if res.x is None else [pool[i] for i in range(N) if res.x[i] > 0.5]

print("\n=== HEAD-TO-HEAD MODEL EV: NBA ALT-LINE SLIP vs NBA STANDARD-LINE SLIP ===")
for n in (8, 10, 12):
    la = solve_nba(cands_alt, n)
    lm = solve_nba(cands_main, n)
    for tag, L in [('ALT ', la), ('MAIN', lm)]:
        if not L: continue
        est = se.estimate_slip([x['est_mult'] for x in L])
        jp = math.prod(x['p_mod'] for x in L)
        ev_low = jp * est['estimate']
        ev_hi = jp * est['high']
        avg_p = sum(x['p_mod'] for x in L) / len(L)
        print(f"  {n:2d}-pick {tag}: avg_mod={avg_p*100:.1f}% | joint_mod={jp*100:.3f}% | est_pay={est['estimate']:.2f}x (high {est['high']:.2f}x) | Model_EV={ev_low*100:.1f}% (high {ev_hi*100:.1f}%) | games={dict(collections.Counter(x['short'] for x in L))}")
PY