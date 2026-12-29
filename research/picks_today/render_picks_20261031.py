import json, sys, math
from collections import defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]; sys.path.insert(0, str(ROOT))
from engine import leg_floor
PT = timezone(timedelta(hours=-7))
D = json.load(open(ROOT / 'research/picks_today/pool_2026-10-31.json'))
AB = {'jazz':'UTA','utah':'UTA','portland':'POR','trail blazers':'POR','milwaukee':'MIL','bucks':'MIL','spurs':'SA','san antonio':'SA','st. louis':'STL','cleveland':'CLE','nop':'NO','pelicans':'NO','tampa':'TB','ottawa':'OTT','atlanta':'ATL','memphis':'MEM','islanders':'NYI','boston':'BOS','houston':'HOU','minnesota':'MIN','dallas':'DAL','buffalo':'BUF','nashville':'NSH','san jose':'SJ','sjs':'SJ','detroit':'DET','montreal':'MTL','sacramento':'SAC','oklahoma':'OKC','edmonton':'EDM','chicago':'CHI','philadelphia':'PHI','charlotte':'CHA','los angeles kings':'LA','pittsburgh':'PIT','columbus':'CBJ','colorado':'COL','col':'COL','hou':'HOU','sac':'SAC','mil':'MIL','por':'POR'}
def ab(t):
    tl = (t or '').lower()
    for k, v in AB.items():
        if tl == k or tl.startswith(k) or k in tl and len(k) > 3: return v
    return t or '?'
STAT = {'points':'Pts','rebounds':'Reb','assists':'Ast','threes':'3PM','shots_on_goal':'SOG','goals':'Goals','pra':'PRA','blocked_shots':'Blk','saves':'Saves','power_play_points':'PPP','goals_assists':'Pts'}
rows = D['rows']
for r in rows:
    r['team'] = ab(r['team']); r['game_name'] = r['game_name'].replace('UTAH', 'UTA')
    st = r['market'].removeprefix('PROP:player_'); r['stat'] = st
    r['model_pct'] = min(r['honest_prob'], r['cal_p'], r['model_prob'])   # conservative
    r['slip_p'] = r['model_pct'] - (.10 if r['league']=='nba' and r['selection']=='under' and r['model_pct'] >= .85 else 0)
    if r['venue'] == 'Kalshi':
        r['pick'] = f"YES {r['strike']}"; r['where'] = f"Kalshi {r['venue_price']*100:.0f}¢ / DK Pred (same N+, verify)"
    else:
        r['pick'] = f"{'Less' if r['selection']=='under' else 'More'} {r['line']:g} {STAT.get(st, st)}"
        r['where'] = f"Dabble (book no-vig {r['market_nv']*100:.0f}%)"
    r['team'] = {'Scoot Henderson':'POR','Zion Williamson':'NO'}.get(r['player'], r['team'] or '?')
pc = lambda v: f"{v*100:.0f}%"
gen = datetime.fromisoformat(D['generated_at']).astimezone(PT)
L = [f"# All picks — Sat Oct 31, 2026 (generated {gen:%-I:%M %p} PT, paper only, nothing placed)", '',
     "Model % = most conservative of model / calibrated / graded-history %. Slip % = Model % with NBA Less at 85%+ cut 10 pts. "
     "Injuries refreshed 8:03 AM PT (Out/Doubtful/Questionable/GTD dropped). Dabble legs verified on Dabble's live board. "
     "Kalshi quotes 8:22 AM PT; reprice before betting. No moneylines/spreads (no validated game model). NFL/CFB: none eligible.", '']
games = defaultdict(list)
for r in rows: games[(r['start_utc'], r['game_name'], r['league'])].append(r)
for (s, g, lg), rs in sorted(games.items()):
    L += [f"## {lg.upper()} {g} — {datetime.fromisoformat(s).astimezone(PT):%-I:%M %p} PT", '', '| Player | Team | Pick | Model % | Slip % | Venue / price |', '|---|---|---|---:|---:|---|']
    for r in sorted(rs, key=lambda r: -r['slip_p']):
        if r['model_pct'] < .55: continue
        L.append(f"| {r['player']} | {r['team']} | {r['pick']} | {pc(r['model_pct'])} | {pc(r['slip_p'])} | {r['where']} |")
    L.append('')
# top 20: one per player, max 3/game
def pick_set(cands, n, per_game=3, extra=None):
    out, pl, pg = [], set(), defaultdict(int)
    for r in sorted(cands, key=lambda r: -r['slip_p']):
        if r['player'] in pl or pg[r['game_name']] >= per_game: continue
        if extra and not extra(r, out): continue
        out.append(r); pl.add(r['player']); pg[r['game_name']] += 1
        if len(out) >= n: break
    return out
top = pick_set(rows, 20)
L += ['## Top 20 (ranked by Slip %)', '', '| # | Player | Team | Game (PT) | Pick | Model % | Slip % | Venue |', '|---:|---|---|---|---|---:|---:|---|']
for i, r in enumerate(top, 1): L.append(f"| {i} | {r['player']} | {r['team']} | {r['game_name']} {r['start_pt'].replace(' PT','')} | {r['pick']} | {pc(r['model_pct'])} | {pc(r['slip_p'])} | {r['where']} |")
L.append('')
def joint(ls): return math.prod(r['slip_p'] for r in ls)
def pbin(ps):
    dist = [1.0]
    for p in ps:
        nd = [0.0]*(len(dist)+1)
        for k, v in enumerate(dist): nd[k] += v*(1-p); nd[k+1] += v*p
        dist = nd
    return dist
# Dabble 16 hedge
LAD = {10:.3, 11:.7, 12:2.1, 13:5.6, 14:14, 15:175, 16:7000}
def dab_ok(r, out):
    if r['stat'] in ('points', 'pra') and r['league'] == 'nba':
        return not any(o['team'] == r['team'] and o['stat'] in ('points','pra') and o['league']=='nba' for o in out)
    return True
dab = pick_set([r for r in rows if r['venue']=='Dabble'], 16, per_game=4, extra=dab_ok)
dist = pbin([r['slip_p'] for r in dab]); ev = sum(dist[k]*LAD.get(k, 0) for k in range(len(dist)))
viol = leg_floor.check_slip([dict(model_prob=r['slip_p'], entry_mode='hedge', multiplier=1.0) for r in dab], 'dabble')
L += ['## Slip A — Dabble 16-pick Hedge (main lines)', '', f"**Honest read: no Dabble main-line leg today reaches 70%; the best is ~66%.** Average leg {sum(r['slip_p'] for r in dab)/len(dab)*100:.0f}%. "
      f"Chance of 15+/16 = {(dist[15]+dist[16])*100:.2f}%, 14+ = {sum(dist[14:])*100:.1f}%, 12+ = {sum(dist[12:])*100:.0f}%, 10+ (any return) = {sum(dist[10:])*100:.0f}%. "
      f"Expected return ≈ {ev:.2f}x stake at 1.0x per-pick multipliers (verify 0.9/1.1x tags in the app). Leg-floor guard: {'PASS' if not viol else f'{len(viol)} legs below floor'}. "
      "Nearly all of that expected return is the 7000x 16/16 tier (~0.06% chance), and same-team NHL Less legs (BOS, DAL, EDM/NYI) are correlated, so treat it as a lottery ticket: small stake or skip. This is not an 85%+ slip. Note the 10 AM NHL games have no 85%+ legs at all; the strong legs start with POR@UTA at 12 PM.", '', '| # | Player | Team | Game | Pick | Slip % |', '|---:|---|---|---|---|---:|']
for i, r in enumerate(dab, 1): L.append(f"| {i} | {r['player']} | {r['team']} | {r['game_name']} {r['start_pt'].replace(' PT','')} | {r['pick']} | {pc(r['slip_p'])} |")
L.append('')
# DK 8 & Kalshi combo from Kalshi N+ legs; prefer legs with ask < 97 (more payout) only as tiebreak
kal = [r for r in rows if r['venue']=='Kalshi' and r['slip_p'] >= .85]
dk = pick_set(kal, 8, per_game=2)
price = lambda ls: 1/math.prod(r['venue_price'] for r in ls)
v1 = leg_floor.check_slip([dict(model_prob=r['slip_p']) for r in dk], 'dk')
L += ['## Slip B — DK Predictions 8-leg (YES on N+)', '', f"All legs 85%+ (max 2 per game, one per player). Joint hit ≈ {joint(dk)*100:.0f}% (independence). "
      f"Price proxy from Kalshi asks ≈ {price(dk):.2f}x total return (DK's quote may differ; check in app). Leg-floor guard: {'PASS' if not v1 else v1}.", '',
      '| # | Player | Team | Game | Pick | Model % | Kalshi ask |', '|---:|---|---|---|---|---:|---:|']
for i, r in enumerate(dk, 1): L.append(f"| {i} | {r['player']} | {r['team']} | {r['game_name']} {r['start_pt'].replace(' PT','')} | {r['pick']} | {pc(r['slip_p'])} | {r['venue_price']*100:.0f}¢ |")
L.append('')
kc = pick_set(kal, 12, per_game=2)
v2 = leg_floor.check_slip([dict(model_prob=r['slip_p']) for r in kc], 'kalshi')
L += ['## Slip C — Kalshi combo (12 legs, all 85%+)', '', f"Joint hit ≈ {joint(kc)*100:.0f}% (independence; same-game legs correlate). Price ≈ {price(kc):.2f}x before Kalshi's combo haircut "
      f"(real quote typically lower; refuse if < 80% of this). Leg-floor guard: {'PASS' if not v2 else v2}. "
      "What the strong legs support: about 1.4–2x on 8–12 legs. A 100x+ payout would need ~60% legs and lands under 1% of the time.", '',
      '| # | Player | Team | Game | Pick | Model % | Ask |', '|---:|---|---|---|---|---:|---:|']
for i, r in enumerate(kc, 1): L.append(f"| {i} | {r['player']} | {r['team']} | {r['game_name']} {r['start_pt'].replace(' PT','')} | {r['pick']} | {pc(r['slip_p'])} | {r['venue_price']*100:.0f}¢ |")
L.append('')
ex = D['excluded'].get('off_board', [])
if ex: L += ['Dropped (not on Dabble board at this line): ' + '; '.join(f"{e['player']} {e['selection']} {e['line']}" for e in ex), '']
out = ROOT / f"data/lists/picks_today_2026-10-31_{gen:%H%M}.md"
assert not out.exists()
out.write_text('\n'.join(L) + '\n'); print(out)
