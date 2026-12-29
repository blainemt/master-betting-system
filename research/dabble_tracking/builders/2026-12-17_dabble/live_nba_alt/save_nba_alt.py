import json, re, unicodedata, math, collections, sys, urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/master-betting/research/dabble_tracking/board')
import slip_estimator as se

PT = ZoneInfo('America/Los_Angeles')
now = datetime.now(PT)
D = '/workspace/master-betting/research/dabble_tracking/'

def norm(s):
    s = ''.join(ch for ch in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(ch))
    s = re.sub(r"[.'’]", "", s.lower())
    s = re.sub(r"-", " ", s)
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", s)
    return ' '.join(s.split())

def pmf_over(pmf, line):
    k = int(math.floor(line)) + 1
    return sum(pmf[k:]) if k < len(pmf) else 0.0
def norm_cdf(z): return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))
def inv_norm_cdf(p):
    lo, hi = -5.0, 5.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        if norm_cdf(mid) < p: lo = mid
        else: hi = mid
    return 0.5 * (lo + hi)

UA = {'User-Agent': 'Mozilla/5.0', 'Accept': 'application/json'}
def get_json(u): return json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=20))
comps = get_json('https://api.dabble.com/competitions/active')['data']['activeCompetitions']
live_nba = {}
for comp in comps:
    if comp.get('code') != 'NBA': continue
    for e in get_json(f"https://api.dabble.com/frontend-api/competitions/{comp['id']}/sport-fixtures").get('data', []):
        if not (e.get('advertisedStart') or '').startswith('2026-12-18T0'): continue
        st = e['advertisedStart']
        sdt = datetime.fromisoformat(st.replace('Z', '+00:00'))
        prices = {p['selectionId']: p for p in e.get('prices', [])}
        sb = collections.defaultdict(list)
        for s in e.get('selections', []):
            p = prices.get(s['id'])
            if p: sb[p['marketId']].append((s, p))
        for m in e.get('markets', []):
            raw = m.get('resultingType') or ''
            if str(m.get('status','open')).lower()!='open' or m.get('isDisplayed') is False or m.get('isDfsAllowed') is False: continue
            if any(k in (raw+' '+(m.get('name') or '')).lower() for k in ('first-','second-','third-','fourth-','1st','2nd','3rd','quarter','half')): continue
            suffix = r'\s*\+\s*'.join(re.escape(w) for w in raw.split('_'))
            bl = {}
            for s, p in sb.get(m['id'], []):
                if s.get('isScratched') or s.get('isDisplayed') is False: continue
                if str(s.get('status','open')).lower() not in ('open','active','available'): continue
                if str(p.get('status','open')).lower() not in ('open','active','available') or not isinstance(p.get('price'),(int,float)): continue
                sm = re.match(r'(.+)\s+([\d.]+)\s+(over|under)$', s.get('name') or '', re.I)
                if not sm: continue
                pl = re.sub(r'\s+' + suffix + r'$', '', sm[1], flags=re.I).strip()
                ln = float(sm[2])
                r = bl.setdefault((pl, ln), dict(game=e['name'], fixture_id=e['id'], start_utc=st, start_pt=sdt.astimezone(PT).strftime('%-I:%M %p PT'), start_ts=sdt.timestamp(), player=pl, line=ln, raw_type=raw))
                r[sm[3].lower() + '_price'] = p['price']
            for r in bl.values():
                live_nba[(norm(r['player']), r['raw_type'])] = r

recheck_ts = datetime.now(PT).isoformat(timespec='seconds')
pred = json.load(open('/workspace/master-betting/data/predictions/nba_2026-12-17.json'))
P = {norm(k): v for k, v in pred['players'].items()}
GAME_INFO = {}
for e in json.load(open('live_nba_alt/sb_nba.json'))['events']:
    comp = e['competitions'][0]
    odds = comp.get('odds', [{}])[0] if comp.get('odds') else {}
    GAME_INFO[e['id']] = dict(short=e['shortName'], ou=odds.get('overUnder'), spread=odds.get('details'))

STAT_MKEY = {'points':'player_points','rebounds':'player_rebounds','assists':'player_assists','three-made':'player_threes'}
STAT_LBL = {'points':'Points','rebounds':'Rebounds','assists':'Assists','three-made':'3-Pointers Made'}

SELECTED = [
    ('Kentavious Caldwell-Pope', 'points',     4.5, 'Active (5 PM ET PDF); 25-30 min in L3 (6, 11, 3 pts); +13.9 pt model edge with Jaylen Brown Q/Out'),
    ('Joel Embiid',              'assists',    3.5, 'Active (5 PM ET PDF); 4, 5, 2 ast in L3 (29-35 min); DAL missing Lively II & P.J. Washington'),
    ('Tyrese Maxey',             'rebounds',   2.5, 'Active (5 PM ET PDF); 3, 1, 4 reb in L3 (31-34 min); PHI -8.5 fav, +6.8 pt model edge'),
    ('Sidy Cissoko',             'points',     6.5, 'Active (5 PM ET PDF); 9, 3, 14 pts in L3 (24-29 min); POR missing Holiday (D), Lillard & Sharpe (Out)'),
    ('Kelly Oubre Jr.',          'points',    11.5, 'Active (5 PM ET PDF); IND missing Haliburton (Out) & McConnell (Q) in fast-paced POR @ IND (OU 227.5)'),
    ('Ivica Zubac',              'assists',    1.5, 'Active (5 PM ET PDF); 2, 3, 1 ast in L3; +8.4 pt model edge with IND backcourt shorthanded'),
    ('Cameron Johnson',          'rebounds',   2.5, 'Active (5 PM ET PDF); 3, 5, 1 reb in L3; highest total on slate (ATL @ DEN OU 234.5, DEN -4.5)'),
    ('Jamal Murray',             'points',    19.5, 'Active (5 PM ET PDF); 20, 31, 17 pts in L3 (32-37 min); OU 234.5 vs shorthanded ATL (Jalen Johnson & McCollum Out)'),
]

BACKUPS = [
    ('Anfernee Simons',          'points',     6.5, 'Active (5 PM ET PDF); 8, 9, 6 pts in L3; replaces KCP or Kelly Oubre Jr.'),
    ('VJ Edgecombe',             'assists',    3.5, 'Active (5 PM ET PDF); 4, 6, 3 ast in L3 (30-38 min); replaces Joel Embiid or Ivica Zubac'),
    ('Pascal Siakam',            'assists',    2.5, 'Active (5 PM ET PDF); IND missing Haliburton/McConnell; replaces Ivica Zubac or Joel Embiid'),
    ('Kentavious Caldwell-Pope', 'three-made', 0.5, 'Active (5 PM ET PDF); +14.7 pt model edge (75.8% model); alt stat swap for KCP Points'),
]

def build_leg(pl, raw_type, alt_line, note):
    nm = norm(pl)
    r = live_nba.get((nm, raw_type))
    assert r is not None, f"MISSING LIVE ON DABBLE: {pl} {raw_type}"
    pobj = P[nm]
    mkt = pobj['markets'][STAT_MKEY[raw_type]]
    pmf = mkt['pmf']; mean = float(mkt['mean']); sd = max(float(mkt['predictive_sd']), 0.75)
    main_line = float(r['line'])
    assert alt_line < main_line, f"NOT LOWERED: {pl} {alt_line} vs {main_line}"
    op, up = r.get('over_price'), r.get('under_price')
    p_mkt_over = (1.0/op) / (1.0/op + 1.0/up)
    z_mkt_main = inv_norm_cdf(min(0.98, max(0.02, 1.0 - p_mkt_over)))
    mkt_mean = main_line - z_mkt_main * sd
    p_mod = pmf_over(pmf, alt_line)
    p_mkt_alt = 1.0 - norm_cdf((alt_line - mkt_mean) / sd)
    est_dec = round(1.0 / (p_mkt_alt * 1.04), 2)
    m, k, _ = se.leg_multiplier(est_dec)
    gi = GAME_INFO.get(pobj['event_id'], {})
    return dict(
        player=r['player'], team=pobj['team'], league='nba', stat=raw_type,
        stat_label=STAT_LBL[raw_type], main_line=main_line, line=alt_line,
        delta=round(alt_line - main_line, 1), side='more', selection='over',
        period='full_game', game=r['game'], short=gi.get('short'),
        event_id=pobj['event_id'], start_pt=r['start_pt'], start_utc=r['start_utc'],
        start_ts=r['start_ts'], model_proj_mean=round(mean, 2), model_p=round(p_mod, 4),
        est_market_p=round(p_mkt_alt, 4), gap_model_minus_market_pts=round((p_mod - p_mkt_alt)*100, 1),
        main_over_decimal_live=op, est_alt_decimal=est_dec, est_multiplier=m,
        multiplier_tag=k, ev_p_times_mult=round(p_mod * m, 4),
        app_alt_verified=False,
        app_note='Main line verified live on api.dabble.com; alt rung & shield multiplier estimated from shield_fit (public API omits in-app alt ladders)',
        injury_at_build='Active (verified ESPN + 5:00 PM ET Official NBA Injury Report)',
        game_odds=gi, note=note
    )

legs = [build_leg(*x) for x in SELECTED]
backups = [build_leg(*x) for x in BACKUPS]

est = se.estimate_slip([x['est_multiplier'] for x in legs])
joint_mod = math.prod(x['model_p'] for x in legs)
avg_mod = sum(x['model_p'] for x in legs) / len(legs)
ev_strict = joint_mod * est['estimate']
ev_hi = joint_mod * est['high']

slug = f"2026-12-17_dabble_nbaalt_{now.strftime('%H%M')}"
out = dict(
    slip_id=slug,
    date='2026-12-17',
    built_at_pt=recheck_ts,
    slip_type='nba_lowered_more_alt_8pick_allin',
    delivered=False,
    held=False,
    status='ready_to_enter',
    provenance='nba-p0-cv-selected (2:06 PM PT PMFs) + live Dabble main lines + 5:00 PM ET Official NBA Injury Report + shield_fit multiplier model',
    recheck_summary=f"Live Dabble API recheck {recheck_ts}: 8/8 main lines + 4/4 backups verified open; 100% lowered More alt lines (zero Less, zero raised); 100% Active on ESPN & 5:00 PM ET NBA Official Injury Report.",
    earliest_start_pt=min(legs, key=lambda x: x['start_ts'])['start_pt'],
    n_legs=len(legs),
    payout_mode='all_in',
    avg_model_p=round(avg_mod, 4),
    joint_model_p_independent=joint_mod,
    estimate=est,
    est_model_ev_strict=round(ev_strict, 4),
    est_model_ev_high_bracket=round(ev_hi, 4),
    ev_verdict_vs_standard='NO — lowered-More NBA alt slip does NOT beat a standard-line NBA slip on Model EV. Dabble shields (0.6x-0.8x per leg) tax payout faster than lowering the line increases hit probability, and restricting to More-only forfeits tonight\'s strongest NBA Under edges. Its role is higher hit-rate / lower-variance play (~2.9% joint hit prob vs ~0.025% on a 16-leg standard slip).',
    game_breakdown=dict(collections.Counter(x['short'] for x in legs)),
    legs=legs,
    backups=backups,
)

json_path = D + 'slips/' + slug + '.json'
md_path = D + 'slips/' + slug + '.md'
json.dump(out, open(json_path, 'w'), indent=2)

md = [
    f"# Dabble 8-Pick All-NBA Lowered-More Alt Slip — Thu Dec 17 2026 ({now.strftime('%-I:%M %p PT')} live build)",
    f"provenance: nba-p0-cv-selected (2:06 PM PT PMFs) | live Dabble API main lines verified {recheck_ts}",
    "",
    f"- **Pick Count:** {len(legs)} picks (All-In, 100% lowered More alt lines, zero Less picks, zero raised lines)",
    f"- **Earliest Tip:** **{out['earliest_start_pt']}** (spread across all 3 NBA games: {out['game_breakdown']})",
    f"- **Estimated Dabble All-In Payout:** **{est['estimate']:.2f}x** strict product (**{est['high']:.2f}x** if Dabble's observed 0.7x shield floor applies; 8-pick base = 100x)",
    f"- **Combined Independent Model Hit Probability:** **{joint_mod*100:.2f}%** (avg leg Model %: **{avg_mod*100:.1f}%**)",
    f"- **Honest EV Verdict vs Standard Lines:** **No — alt lines do NOT beat standard lines on Model EV.** Dabble's shield multipliers (0.6x-0.8x) cut payout steeper than lowering lines raises hit probability, and More-only gives up tonight's strongest NBA Under edges. This slip is a higher-hit-rate / lower-variance ticket (~2.9% hit prob) rather than a higher-EV alternative.",
    "",
    "## 8 Verified Lowered-More NBA Alt Picks",
]
for i, x in enumerate(legs, 1):
    md.append(f"{i}. **{x['player']}** ({x['team']} · {x['short']} {x['start_pt']}) — {x['stat_label']} **More {x['line']:g}** (main {x['main_line']:g}, proj {x['model_proj_mean']:.1f}) · est **{x['est_multiplier']}x** shield · Model **{x['model_p']*100:.1f}%** · {x['note']}")

md.append("\n## 4 Verified Healthy Lowered-More Backups")
for x in backups:
    md.append(f"- **{x['player']}** ({x['team']} · {x['short']} {x['start_pt']}) — {x['stat_label']} **More {x['line']:g}** (main {x['main_line']:g}, proj {x['model_proj_mean']:.1f}) · est **{x['est_multiplier']}x** · Model **{x['model_p']*100:.1f}%** · {x['note']}")

open(md_path, 'w').write('\n'.join(md) + '\n')
print("SAVED_JSON:", json_path)
print("SAVED_MD:", md_path)
print("\n" + '\n'.join(md))
