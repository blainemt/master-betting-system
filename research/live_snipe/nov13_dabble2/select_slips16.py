#!/usr/bin/env python3
"""Build two 16-leg Nov 13 Dabble slips (BUILD ONLY). Maximize hit probability under
tonight's rules: gap(model-market)<8pt vs Dabble no-vig and Kalshi mid; no Out/Doubtful;
avoid fresh teammate-injury games the Nov 12 21:15 model does not reflect; prefer role
players; market-only legs only if market>=85% (NHL Less 0.5 goals); no shared legs;
spread games; <=3 same-direction legs per game per slip.
Board + ESPN injuries + Kalshi mids refreshed ~3:08 PM PT."""
import json, math, sys
from datetime import datetime
from zoneinfo import ZoneInfo
sys.path.insert(0, '/workspace/master-betting')
import dabble_payouts as dp

PT = ZoneInfo('America/Los_Angeles')
now = datetime.now(PT)
COMBO = {'points_rebounds_assists', 'points_rebounds', 'points_assists', 'rebounds_assists', 'blocks_steals'}
# Explicit picks (player, side, stat, line) — chosen after injury/participation review.
S1_KEYS = [
    # 4:00 PM PT — place immediately
    ('Jaime Jaquez Jr.', 'Less', 'threes', 1.5),
    ('Kelly Oubre Jr.', 'Less', 'threes', 1.5),
    ('Josh Hart', 'Less', 'threes', 1.5),
    # 5:00
    ('Aaron Wiggins', 'Less', 'threes', 2.5),
    ('James Harden', 'Less', 'rebounds', 4.5),
    # 5:30
    ('Darryn Peterson', 'Less', 'threes', 2.5),
    ('Reed Sheppard', 'Less', 'threes', 2.5),
    # 6:00 NHL market-only
    ('Zeev Buium', 'Less', 'goals', 0.5),
    ('Filip Hronek', 'Less', 'goals', 0.5),
    ('Vladislav Gavrikov', 'Less', 'goals', 0.5),
    # 6:30
    ('Yaxel Lendeborg', 'Less', 'threes', 2.5),
    # 7:00 NBA
    ('Darius Acuff Jr.', 'Less', 'threes', 3.5),
    # 7:00 NHL market-only
    ('Rasmus Andersson', 'Less', 'goals', 0.5),
    ('Marc Gatcomb', 'Less', 'goals', 0.5),
    ('Alexander Kerfoot', 'Less', 'goals', 0.5),
    # 7:30
    ('Brook Lopez', 'Less', 'threes', 1.5),
]
S2_KEYS = [
    ('Kyle Kuzma', 'Less', 'threes', 1.5),
    ('Mikal Bridges', 'Less', 'threes', 1.5),
    ('OG Anunoby', 'Less', 'rebounds', 5.5),
    ('Josh Giddey', 'Less', 'threes', 1.5),
    ('Nickeil Alexander-Walker', 'Less', 'rebounds', 3.5),
    ('Jabari Smith Jr.', 'Less', 'threes', 2.5),
    ('Toumani Camara', 'Less', 'rebounds', 4.5),
    ('Scoot Henderson', 'Less', 'threes', 1.5),
    ('Max Strus', 'Less', 'threes', 2.5),
    ('Keaton Wagler', 'Less', 'threes', 1.5),
    ('Max Sasson', 'Less', 'goals', 0.5),
    ('Brendan Gallagher', 'Less', 'goals', 0.5),
    ("Drew O'Connor", 'Less', 'goals', 0.5),
    ('Nic Dowd', 'Less', 'goals', 0.5),
    ('Shea Theodore', 'Less', 'goals', 0.5),
    ('Jack Drury', 'Less', 'goals', 0.5),
]


def amer(d):
    if not d:
        return None
    return round((d - 1) * 100) if d >= 2 else round(-100 / (d - 1))


def mkt_mean(c):
    vals = [v for v in (c.get('dabble_novig_p'), c.get('kalshi_mid_p')) if v is not None]
    return sum(vals) / len(vals) if vals else None


def key(c):
    return (c['player'], c['side'], c['stat'], float(c['line']))


raw = json.load(open('cands.json'))
ix = {}
for c in raw['cands']:
    if c.get('two_sided') and c.get('dabble_novig_p') is not None and c['stat'] not in COMBO:
        ix[key(c)] = c

# Map both sides of a market so we can infer shield/boost
by_market = {}
for c in raw['cands']:
    by_market.setdefault((c['market_id'], c['side']), c)


def enrich(c):
    opp = by_market.get((c['market_id'], 'More' if c['side'] == 'Less' else 'Less'))
    a = amer(c['board_decimal'])
    o = amer(opp['board_decimal']) if opp and opp.get('board_decimal') else None
    t = dp.leg_tier(a, o)
    mm = mkt_mean(c)
    m = c['model_p']
    src = 'market-only' if m is None else 'model+market'
    # blended p used in mixed joint: model where it exists, else market mean
    p_blend = m if m is not None else mm
    gaps = {}
    if m is not None:
        if c['dabble_novig_p'] is not None:
            gaps['vs_dabble'] = round(m - c['dabble_novig_p'], 4)
        if c['kalshi_mid_p'] is not None:
            gaps['vs_kalshi'] = round(m - c['kalshi_mid_p'], 4)
    out = dict(c)
    out.update(
        mkt_mean=None if mm is None else round(mm, 4),
        source=src,
        p_blend=None if p_blend is None else round(p_blend, 4),
        american=a,
        opp_american=o,
        mult_inferred=t['multiplier'],
        mult_status=t['status'],
        mult_confidence=t['confidence'],
        gaps=gaps,
        place_now=c['start_pt'].startswith('4:00'),
    )
    return out


def build(keys, name):
    legs = []
    missing = []
    for k in keys:
        c = ix.get(k)
        if c is None:
            missing.append(k)
            continue
        legs.append(enrich(c))
    if missing:
        raise SystemExit(f'{name} missing legs: {missing}')
    # integrity
    assert len(legs) == 16, (name, len(legs))
    players = [c['player'] for c in legs]
    assert len(players) == len(set(players)), (name, 'duplicate player')
    # same-direction cap
    from collections import Counter, defaultdict
    direc = defaultdict(list)
    for c in legs:
        direc[(c['game'], c['side'])].append(c['player'])
    for (g, side), ps in direc.items():
        if len(ps) > 3:
            raise SystemExit(f'{name} {g} has {len(ps)} {side} legs: {ps}')
    legs = sorted(legs, key=lambda c: (c['start_utc'], c['game'], c['player']))
    model_legs = [c for c in legs if c['model_p'] is not None]
    jm = math.prod(c['model_p'] for c in model_legs)
    jb = math.prod(c['p_blend'] for c in legs)
    jd = math.prod(c['dabble_novig_p'] for c in legs)
    jmean = math.prod(c['mkt_mean'] for c in legs)
    # kalshi-only joint is incomplete; also a kalshi-where-present * dabble-else
    jk_mix = 1.0
    for c in legs:
        jk_mix *= c['kalshi_mid_p'] if c['kalshi_mid_p'] is not None else c['dabble_novig_p']
    mults = [c['mult_inferred'] for c in legs]
    if all(m is not None for m in mults):
        mprod = math.prod(mults)
    else:
        mprod = None
    hedge16 = dp.tables()['hedge'][16][0]  # full-hit 10000x
    inferred_full = None if mprod is None else round(hedge16 * mprod, 2)
    return dict(
        slip_id=f'2026-11-13_slips16_{name}',
        name=name,
        size=16,
        placed_status='NOT placed by assistant — Blaine places if he chooses',
        legs=legs,
        n_model=len(model_legs),
        n_market_only=16 - len(model_legs),
        joint_model_on_model_legs_only=jm,
        joint_blended_independent=jb,  # model where exists, else market mean
        joint_dabble_novig_independent=jd,
        joint_market_mean_independent=jmean,
        joint_kalshi_or_dabble_independent=jk_mix,
        inferred_multiplier_product=mprod,
        payout_table_hedge16=dp.tables()['hedge'][16],
        standard_full_hit_payout=hedge16,
        inferred_full_hit_payout=inferred_full,
    )


A = build(S1_KEYS, 'Slip1')
B = build(S2_KEYS, 'Slip2')

# no shared legs
ka = {(c['player'], c['side'], c['stat'], c['line']) for c in A['legs']}
kb = {(c['player'], c['side'], c['stat'], c['line']) for c in B['legs']}
overlap = ka & kb
if overlap:
    raise SystemExit(f'shared legs: {overlap}')

# sanity: gap and market-only 85
for slip in (A, B):
    for c in slip['legs']:
        if c['injury_flag']:
            raise SystemExit(f"injury flag {c['player']}")
        if c['source'] == 'market-only':
            if c['mkt_mean'] < 0.85:
                raise SystemExit(f"market-only under 85%: {c['player']} {c['mkt_mean']}")
        else:
            if any(g >= 0.08 for g in c['gaps'].values()):
                raise SystemExit(f"gap 8+ {c['player']} {c['gaps']}")
            if c['league'] == 'nba' and (c.get('proj_min') or 0) < 20:
                raise SystemExit(f"low minutes {c['player']} {c['proj_min']}")

out = dict(
    title='Nov 13 Dabble two 16-leg slips — BUILD ONLY, Blaine places',
    date='2026-11-13',
    built_at=now.isoformat(),
    board_fetched_at=raw['board_fetched_at'],
    cands_built_at=raw['built_at'],
    injuries_captured_at_pt='2026-11-13T15:07:59.408160-08:00',
    kalshi_markets_refreshed='2026-11-13 ~3:08 PM PT',
    probability_status=(
        'SPECULATIVE / UNCERTIFIED. cal_blend_v1 live=False; no certified registry rows. '
        'Each slip has 10 model-backed NBA legs and 6 market-only NHL Less 0.5 goals legs. '
        'Joints assume independence (see correlation notes).'
    ),
    rules=[
        'Drop if model is 8+ points above Dabble no-vig or Kalshi mid',
        'No Out or Doubtful players',
        'Avoid games/teammates with fresh absences the Nov 12 9:15 PM PT model does not reflect (MEM@NO; SAC rebound unders after Achiuwa out today; SA legs with Fox/Vassell still Q)',
        'Prefer role players over stars (Dabble often shields the likely side on stars)',
        'Market-only legs only at 85%+ market (NHL Less 0.5 goals); labeled market-only',
        'No shared legs; spread games; <=3 same-direction legs per game per slip',
        'NBA model legs require proj min >= 20',
        'NHL Less 0.5 goals: prefer regulars (avoid Gawdin 1/24, Chmelar 12/24, Schaefer 12/23, Pinchuk 10/23)',
    ],
    exclusions={
        'MEM@NO': 'Fresh NO outs today after the model: Dejounte Murray (out 12:19 PM PT), Trey Murphy III, Yves Missi, Bryce McGowens, Trendon Watford; Mathurin questionable. Edey also out.',
        'SAC rebounds': 'Precious Achiuwa ruled out today 1:20 PM PT — skip SAC rebound unders (e.g. LaVine). Acuff Less 3.5 threes kept (guard, milder usage link).',
        'SA teammates': "Fox and Vassell still questionable; skipped Harper/Champagnie/Castle/Johnson. Lendeborg (GSW) kept.",
        'Davion Mitchell Less 2.5 threes': 'DROPPED — model 67.2% is 11.5 pt above refreshed Dabble no-vig 55.8% (gap rule).',
        'Keyonte George': 'No 2.5-threes line on the refreshed board; remaining Keyonte lines fail the 8pt gap rule.',
        'SGA / VanVleet / LaVine reb': 'Stars and/or Achiuwa-affected; role-player alternatives used instead.',
        'NSH Schaefer Less 0.5 goals': 'Highest NSH market (~91%) but only 12/23 GP — scratch/void risk. Used Kerfoot and Drury (regulars) instead. Marchessault ruled out today 11:39 AM PT may shuffle NSH ice time.',
        'CBB/CFB': 'No 85%+ two-sided market-only college legs on the 3:08 PM PT extra board among unstarted games.',
    },
    flags=[
        '4:00 PM PT games (MIL@ORL, NYK@IND) are on both slips — place immediately. First tip is 4:00 PM PT.',
        'James Harden (Slip 1) is a star; Dabble often applies a shield on the likely side. Included because CLE@MIA otherwise had no gap-legal role-player main line after Davion was dropped.',
        'Mikal Bridges (Slip 2) is a high-usage starter; included because the model/market floor is the highest among remaining NYK@IND legs.',
        'Brook Lopez (Slip 1) model is 7.7 pt above Kalshi (7.0 vs Dabble) — under the 8pt rule but tight.',
        'OG Anunoby (Slip 2) model is 7.7 pt above Kalshi (7.5 vs Dabble) — under the 8pt rule but tight.',
        'Kyle Kuzma (Slip 2) and several other main-line unders will likely show 0.7x shields; NHL Less 0.5 goals often show ~0.5x. Inferred multipliers are UNVERIFIED — a betslip screenshot is the real payout.',
        'NHL lineups unconfirmed; a scratch voids that leg (16-pick hedge table drops to 15-pick 2500x). Depth regulars used; Sasson/Gatcomb/O’Connor are not top-line but have played ~19-20 of 24.',
        'Slip 2 has three VAN Less 0.5 goals (Sasson, Gallagher, O’Connor): same-direction cap is 3, but they are positively correlated.',
        'Aaron Nesmith (IND) is questionable — Oubre Less 1.5 threes is mildly riskier if Nesmith sits (more usage). Norman Powell (CHI) is questionable — mild Giddey threes risk if Powell sits.',
        'Joints assume independence and therefore overstate a same-game stack of Less-goals or Less-threes.',
    ],
    Slip1=A,
    Slip2=B,
)

json.dump(out, open('slips16.json', 'w'), indent=1)
print('wrote slips16.json', now.isoformat())


def pct(x):
    return '—' if x is None else f'{100*x:.1f}%'


def md_slip(S, title):
    lines = []
    lines.append(f"## {title}")
    lines.append('')
    lines.append(
        f"Joint hit chance (independence, speculative): "
        f"**blended {100*S['joint_blended_independent']:.3f}%** "
        f"(model on the {S['n_model']} NBA legs, market mean on the {S['n_market_only']} NHL legs). "
        f"Market-mean joint {100*S['joint_market_mean_independent']:.3f}%. "
        f"Dabble no-vig joint {100*S['joint_dabble_novig_independent']:.3f}%. "
        f"Model-only joint on the {S['n_model']} NBA legs {100*S['joint_model_on_model_legs_only']:.2f}% "
        f"(this is not a 16-leg number)."
    )
    inf = S['inferred_full_hit_payout']
    lines.append(
        f"Payout: standard 16-pick hedge is **10000x** on a full hit (0 misses). "
        f"Inferred board shields, if they multiply, would cut that to about **{inf:.1f}x** "
        f"(product of inferred multipliers {S['inferred_multiplier_product']:.4f}). "
        f"**Those multipliers are unverified** — the app betslip is the real number. "
        f"Partial hedge pays 250x / 20x / 8x / 3x / 1x / 0.5x for 1 through 6 misses."
    )
    lines.append('')
    cur = None
    for c in S['legs']:
        g = f"{c['game']} — {c['start_pt']}"
        if g != cur:
            flag = '  **PLACE NOW**' if c['place_now'] else ''
            lines.append(f"**{g}**{flag}")
            cur = g
        src = 'market-only' if c['source'] == 'market-only' else 'model'
        k = pct(c['kalshi_mid_p']) if c['kalshi_mid_p'] is not None else '—'
        m = pct(c['model_p']) if c['model_p'] is not None else '—'
        d = pct(c['dabble_novig_p'])
        star = ''
        if c['player'] in ('James Harden', 'Mikal Bridges'):
            star = ' · star (shield likely)'
        tight = ''
        if c['gaps'] and max(c['gaps'].values()) >= 0.07:
            tight = f" · gap {max(c['gaps'].values())*100:.1f}pt (under 8, tight)"
        mult = c['mult_inferred']
        mlab = f"{mult}x inferred, unverified" if mult is not None else 'multiplier unknown'
        team = c['team'] or '—'
        lines.append(
            f"- {c['player']} ({team}) {c['side']} {c['line']} {c['stat']} — "
            f"model {m} / Dabble no-vig {d} / Kalshi {k} · {src}{star}{tight} · "
            f"Dabble {c['board_decimal']} ({mlab})"
        )
        if c['place_now']:
            pass
    lines.append('')
    return '\n'.join(lines)


md = []
md.append('# Nov 13 Dabble — two 16-leg slips (BUILD ONLY)')
md.append('')
md.append(f"Built {out['built_at']} · Dabble board {out['board_fetched_at']} · ESPN injuries 3:08 PM PT · Kalshi mids ~3:08 PM PT.")
md.append('**Not placed by the assistant — Blaine places these himself.**')
md.append('')
md.append(out['probability_status'])
md.append('')
md.append('Both slips include 4:00 PM PT legs (MIL@ORL and NYK@IND). **Place immediately.** First tip is 4:00 PM PT.')
md.append('')
md.append(md_slip(A, 'Slip 1'))
md.append(md_slip(B, 'Slip 2'))
md.append('## Correlation and caveats')
md.append('')
md.append('- Joints treat legs as independent. Each slip has 3 Less 0.5 goals in NYR@VAN and 3 in NSH@VGK; those move together with game total and (on Slip 2) with three VAN teammates. Independence slightly overstates the joint hit chance. Slip 1 also has two Less-threes in NYK@IND (Oubre, Hart) and two in UTA@HOU (Peterson, Sheppard, different teams). Slip 2 has two NYK legs (Bridges threes, Anunoby rebounds), two POR legs (Camara rebounds, Scoot threes), and two LAC Less-threes (Strus, Wagler).')
md.append('- Market-only NHL Less 0.5 goals have no model PMF. Blended joint uses the market mean (Dabble no-vig and Kalshi mid, equally weighted when both exist).')
md.append('- Inferred shields are from public two-sided board prices, low confidence. A betslip screenshot is needed for the real multipliers.')
md.append('- NHL lineups are unconfirmed. A scratch voids the leg and the 16-pick hedge table becomes the 15-pick table (2500x full hit).')
md.append('- Recheck IND (Nesmith questionable vs Oubre), CHI (Powell questionable vs Giddey), SAC (Achiuwa already out), NSH (Marchessault already out), and SA (Fox/Vassell still Q; no SA legs used) before later tips.')
md.append('')
md.append('## What was left out, and why')
md.append('')
for k, v in out['exclusions'].items():
    md.append(f'- **{k}:** {v}')
md.append('')

open('slips16.md', 'w').write('\n'.join(md))
print('wrote slips16.md')

# print a compact preview for the parent
for S in (A, B):
    print('\n====', S['name'], 'blended', round(100*S['joint_blended_independent'], 3), '% dabble', round(100*S['joint_dabble_novig_independent'], 3), '% inferred', S['inferred_full_hit_payout'], 'x ====')
    cur = None
    for c in S['legs']:
        if c['game'] != cur:
            print(f"  {c['start_pt']} {c['game']}{'  PLACE NOW' if c['place_now'] else ''}")
            cur = c['game']
        print(f"    {c['player']} ({c['team']}) {c['side']} {c['line']} {c['stat']}  m{pct(c['model_p'])} d{pct(c['dabble_novig_p'])} k{pct(c['kalshi_mid_p'])}  {c['source']}")
