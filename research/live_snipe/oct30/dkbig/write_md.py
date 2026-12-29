import json
d=json.load(open('dkbig/bet2.json')); b1=d['bet1']; b2=d['R']['props+totals_75_150_K4']
TEAM={'Cade Cunningham':'Pistons','Jalen Brunson':'Knicks','OG Anunoby':'Knicks','Amen Thompson':'Rockets','Darius Garland':'Clippers','Jaden McDaniels':'Timberwolves','Devin Booker':'Suns',
 'Michael Porter Jr.':'Nets','Scottie Barnes':'Raptors','Fred VanVleet':'Rockets','Ayo Dosunmu':'Timberwolves','Aaron Gordon':'Nuggets'}
TT={'DET@BKN':'Pistons/Nets','ORL@TOR':'Magic/Raptors','HOU@DAL':'Rockets/Mavericks','NY@PHI':'Knicks/76ers'}
def word(l):
    if l['stat']=='total' if 'stat' in l else l['player'].endswith(' total'):
        return TT.get(l['game'],l['game'])+' '+l['leg'].replace(' total points','')
    if l['side']=='no':
        s=l['leg'].split('(NO on ')[1].rstrip(')'); return f"No on {s.replace('Threes','threes').replace('Assists','assists')}"
    return f"Yes on {l['leg'].replace('Threes','threes').replace('Rebounds','rebounds')}"
def tab(o):
    r=['| Game | Start | Player / team | DK wording | Model | Price |','|---|---|---|---|---:|---:|']
    for l in o['legs']:
        tot=l['player'].endswith(' total')
        who='Game total' if tot else f"{l['player']} ({TEAM[l['player']]})"
        r.append(f"| {l['game']} | {l['start_pt']} | {who} | {word(l)} | {l['model']*100:.1f}%{' (market)' if tot else ''} | {l['price']*100:.0f}¢ |")
    return '\n'.join(r)
md=f"""# Oct 30 DK Predictions — 2 bigger $5 bets (built ~2:50 PM PT, Blaine [pt441u]; he places them; bot places nothing)

Prices = live Kalshi asks at ~2:50 PM PT, used as the DK Predictions proxy — **confirm the payout in the DK app**. Model = our calibrated prop score (projection blended with book consensus). Hit % treats legs as independent.
Gate: NBA pregame, exp. minutes ≥28, |spread| ≤10.5, |model−book| <15pp, Model ≥ ask−4¢, props: unders only on threes/assists, no points overs; **strict injury gate: anyone listed (Day-To-Day etc.) dropped** → KAT, Andrew Nembhard, Rui Hachimura out. Teams verified on ESPN athlete API 2:49 PM PT. Builder: `dkbig/build_dkbig.py`, `dkbig/bet2.py`.

## Bet 1 — ~20x, $5 pays ~${b1['payout5']:.0f}

{tab(b1)}

Multiplier **{b1['mult']:.1f}x** → $5 pays **~${b1['payout5']:.0f}**. Model hit **{b1['joint_model']*100:.1f}%** (EV at price {b1['ev']*100:+.0f}%). Earliest start **4:30 PM PT**. 7 legs.
Overlap with placed Kalshi combos: {', '.join(b1['overlap_placed'])} (same legs). Zero players shared with Bet 2.

## Bet 2 — ~75x, $5 pays ~${b2['payout5']:.0f} (correlated game-under stacks)

{tab(b2)}

Multiplier **{b2['mult']:.1f}x** → $5 pays **~${b2['payout5']:.0f}**. Model hit **{b2['joint_model']*100:.2f}%** (EV at price {b2['ev']*100:+.0f}%). Earliest start **4:30 PM PT**. 8 legs.
Stacks: Porter Jr. U threes + Pistons/Nets Under; Barnes U threes + Magic/Raptors Under; VanVleet U threes + Rockets/Mavs Under — a slow, low-scoring game helps both legs, so the real hit chance is somewhat above the independent {b2['joint_model']*100:.2f}%.
Game totals: our NBA totals model is **not calibrated** (scoreboard: not evaluated), so totals are priced at market (Model = Kalshi mid, no edge claimed); they're there for payout and correlation.
Overlap with placed Kalshi combos: {', '.join(b2['overlap_placed'])} (Barnes and VanVleet are in most of today's tickets — a hot shooting night from either hurts several bets).

## Notes
- No ~50–100x prop-only 8-leg slip clears the gate with ≤4 shared players; the alternative 50x (props+totals, 7 legs, 2.40%) is in `dkbig/bet2.json`.
- If DK lacks an exact leg: swap in the nearest same-type leg from `dkbig/dkbig_tol0.04.json`; don't add points overs.
"""
open('DK_BIG_2026-10-30.md','w').write(md); print(md)
