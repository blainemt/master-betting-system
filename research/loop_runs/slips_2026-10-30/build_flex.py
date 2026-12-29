import sys
sys.dont_write_bytecode=True
from pathlib import Path
import json,math,hashlib
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent;sys.path.insert(0,str(ROOT))
from models.v2.runtime import p_over,players
from models.harness import norm_name
from engine.cal_blend import cal_prob
from engine.injury_gate import load
PT=ZoneInfo('America/Los_Angeles')
def dump(n,x):(OUT/n).write_text(json.dumps(x,indent=2,default=str,allow_nan=False)+'\n')
def pb(ps):
 a=[1.]
 for p in ps:
  b=[0.]*(len(a)+1)
  for k,v in enumerate(a):b[k]+=v*(1-p);b[k+1]+=v*p
  a=b
 return a
def score(legs,tiers):
 a=pb([v['calibrated'] for v in legs]);gross=sum(a[k]*v for k,v in tiers.items());bonus=sum(a[k]*max(0,1-tiers.get(k,0)) for k in range(7))
 return dict(success_count_probabilities=a,p6=a[6],p5=a[5],p4=a[4],gross_cash_per_dollar=gross,cash_ev_per_dollar=gross-1,bonus_face_per_dollar=bonus,promo_ev_by_bonus_value={str(v):gross+v*bonus-1 for v in (0,.5,1)},tiers=tiers,stake=20,gross_cash_at_stake=gross*20,bonus_face_at_stake=bonus*20)
def table(legs):
 s='| Player | Game / start PT | Pick | Raw Model | Calibrated score | Book no-vig |\n|---|---|---|---:|---:|---:|\n'
 for r in legs:
  nv=r.get('book_no_vig');s+=f"| {r['player']} | {r['game']} / {r['start_pt']} | {'More' if r['side']=='over' else 'Less'} {r['line']:g} {r['stat']} | {r['model']:.2%} | {r['calibrated']:.2%} | {nv:.2%}"+(' †' if nv is not None and r.get('book_method')!='median exact-line paired sportsbook no-vig' else '')+' |\n' if nv is not None else f"| {r['player']} | {r['game']} / {r['start_pt']} | {'More' if r['side']=='over' else 'Less'} {r['line']:g} {r['stat']} | {r['model']:.2%} | {r['calibrated']:.2%} | unavailable |\n"
 return s

def main():
 now=datetime.now(timezone.utc);gate=load(now=now)
 source=OUT/'raw/current_contracts.json'
 if not source.exists():
  refresh=ROOT/'research/loop_runs/moreless_2026-10-30/preview_contracts_refresh_1145.json'
  source=refresh if refresh.exists() else ROOT/'research/loop_runs/moreless_2026-10-30/preview_contracts_initial.json'
 candidates=json.loads(source.read_text());dump('raw/moreless_contracts_used.json',candidates)
 valid=[]
 for r in candidates:
  if not r.get('rankable') or r['league']!='nba' or datetime.fromisoformat(r['start_utc'])<=now:continue
  r=gate.annotate(r)
  if not r['injury_soft_ok']:continue
  if r.get('history_type_evidence',{}).get('assessment') in ('overrated','inconsistent_with_85'):continue
  if r.get('gap') is not None and r['gap']>=.15:continue
  valid.append(r)
 valid.sort(key=lambda v:v['calibrated'],reverse=True);legs=[];games=set();names=set()
 for r in valid:
  if r['game'] in games or norm_name(r['player']) in names:continue
  legs.append(r);games.add(r['game']);names.add(norm_name(r['player']))
  if len(legs)==6:break
 assert len(legs)==6
 # Hypothetical easier More lines only: modeled floors, NEVER asserted as posted Goblins.
 prev=json.loads((ROOT/'research/loop_runs/preview_2026-10-30/preview.json').read_text());gs=[]
 for r in prev['rows']:
  if not r.get('accepted') or r.get('stat')=='assists':continue
  if not gate.annotate(r).get('injury_soft_ok'):continue
  line=r['k']-.5;p=p_over('nba','2026-10-30',r['player'],'player_'+r['stat'],line)
  if p is None:continue
  gs.append(dict(player=r['player'],league='nba',game=r['game'],event_id=r['event_id'],start_pt=r['start_pt'],start_utc=r['start_utc'],stat=r['stat'],line=line,side='over',model=p,calibrated=cal_prob(p,None,'over','nba'),book_no_vig=None,availability='hypothetical Goblin target; not publicly confirmed',source_floor_id=r['id'],injury=gate.fields(r)))
 gs.sort(key=lambda r:r['calibrated'],reverse=True);glegs=[];games=set();names=set()
 for r in gs:
  if r['game'] in games or norm_name(r['player']) in names:continue
  glegs.append(r);games.add(r['game']);names.add(norm_name(r['player']))
  if len(glegs)==6:break
 s=score(legs,{6:25,5:2,4:.4});g=score(glegs,{6:5,5:1.5,4:.25});g['m6_match_standard_cash_given_m5_1_5_m4_0_25']=(s['gross_cash_per_dollar']-1.5*g['p5']-.25*g['p4'])/g['p6']
 examples=[]
 for name,line in [('Tyrese Maxey',23.5),('Scottie Barnes',21.5)]:
  r=next(v for v in candidates if v['player']==name and v['stat']=='points' and v['line']==line and v['side']=='under');examples.append(r)
 result=dict(generated_at=now.isoformat(),state='conditional proposals; standard Dabble fallback; Goblins hypothetical',standard=dict(legs=legs,score=s),goblin_scenario=dict(legs=glegs,score=g),app_seen_examples=examples,bankroll=24.84,conditional_stake=20,reserve=4.84,calibration='existing engine.cal_blend; exact independent book NV if provided by moreless, otherwise model-only Platt; hypothetical Goblins model-only Platt; not a newly validated joint forecast',assumption='independent games conditional on modeled probabilities; no DNP/tie/reboot cases; bonus net-loss refund as user described, noncash')
 dump('prizepicks_flex.json',result)
 stamp=now.astimezone(PT).strftime('%-I:%M %p PT')
 text=f'''# PrizePicks Flex Friday — October 30, 2026

PARTIAL — prepared {stamp}. **No entries placed.** Standard lineup below uses actual Dabble lines because both PrizePicks public NBA/NHL projection requests returned HTTP 403. Confirm all six exact player/stat/line/direction combinations and that each is an unmarked standard projection in PrizePicks; these are not confirmed PrizePicks offers. No public Goblin board or reduced payout was available.

**Proposed choice: ONE $20 standard six-pick Flex, only if all lines and the $25 Protected Play are confirmed in-app.** Leave $4.84 of the $24.84 balance. This promo exception overrides the normal $1.25–$2.50 test budget and 35% entry cap. Do not also enter the alternative below. Without the confirmed protection, keep to a $2 test or pass. Use balance funds, opt in, and apply the Protected Play; account-specific maximum and expiry must match Blaine's offer. The supplied 11:59 PM ET expiry is **8:59 PM PT**; players lock at their own earlier start.

## A. Standard lines only — conditional Dabble fallback

{table(legs)}
These are the six highest calibrated-score eligible NBA picks with **one per game**, excluding historically overrated types and raw Model−book gaps ≥15pp. NBA-first selection is intentional; NHL 2.5 SOG Less and NHL point floors are omitted. The final More/Less audit does not validate these scores as established hit rates, and the combo audit establishes no qualified same-game selector; keeping six different games avoids those stacks. All six pass the current strict `engine.injury_gate` soft gate (fresh whole-league sweep, no unresolved injury tag, including Questionable). No recorded tag is not explicit confirmation of availability. Highest per-game ranking can displace a higher-scoring second pick from the same game. Recheck status and line before submission.

Raw Model comes from the saved daily distribution evaluated at this exact strike, via `models.v2.runtime.p_over` / `probabilities`; **Kalshi/DK prices never enter Model**. Calibrated score is existing `engine.cal_blend.cal_prob`, using independent sportsbook no-vig when present and model-only Platt otherwise. It is a prospective score, not proof that these individual probabilities are correct. Missing book odds remain unavailable; Dabble payout multipliers are not sportsbook probabilities. Book and line timestamps are retained in JSON; calculate their age against the preparation time, and refresh before entry. No new calibration was fitted.

Independent-game Poisson-binomial calculation: **P(6/6) {s['p6']:.2%}; P(exactly 5/6) {s['p5']:.2%}; P(exactly 4/6) {s['p4']:.2%}.** Raw probability products are not substituted for calibrated legs. Six distinct games remove within-game stacks, but shared model error remains; this is not an empirically validated joint hit rate.

At the published standard Flex tiers **25x / 2x / 0.4x**, a $20 entry returns **$500 / $40 / $8** for 6/5/4 correct; 0–3 correct returns $0. These are gross payouts, including returned entry funds. Expected cash payout **${s['gross_cash_at_stake']:.2f}**, or **{s['gross_cash_per_dollar']:.3f} per $1**; cash-only EV **{s['cash_ev_per_dollar']:+.3f} per <redacted>**.

Under Blaine's specified net-loss protection, 4/6 also earns $12 bonus face value; 0–3 earns $20 bonus face value. Expected refund face value is **${s['bonus_face_at_stake']:.2f}**. This is noncash credit, not a cash refund. Let v be the realizable cash value per bonus dollar: promo EV per <redacted> = **{s['cash_ev_per_dollar']:.3f} + {s['bonus_face_per_dollar']:.3f}v**; at v=0 / 0.5 / 1, **{s['promo_ev_by_bonus_value']['0']:+.3f} / {s['promo_ev_by_bonus_value']['0.5']:+.3f} / {s['promo_ev_by_bonus_value']['1']:+.3f}**. The v=1 case is a face-value ceiling, not guaranteed cash. Confirm that partial net losses qualify for the account's bonus refund.

## B. Easier More/Goblin version — hypothetical, availability unconfirmed

{table(glegs)}
**These are exact-line modeling targets, not observed Goblin offers.** They use floor strikes from today's Kalshi preview only to identify plausible easier lines; no Kalshi price enters these probabilities. If PrizePicks does not offer precisely these half-point lines, this six-pick scenario is unavailable and must be repriced. No Demon is included. Model-only Platt is an extrapolation to softer lines, not Goblin-specific validation.

P(6/6) **{g['p6']:.2%}**, P(exactly 5/6) **{g['p5']:.2%}**, P(exactly 4/6) **{g['p4']:.2%}**. Illustrative reduced tiers only: **5x / 1.5x / 0.25x**, assuming no other payout or protection change. These are sensitivity assumptions, not public offers. At $20: $100 / $30 / $5 gross payouts; expected cash **${g['gross_cash_at_stake']:.2f}** ({g['gross_cash_per_dollar']:.3f} per $1), cash EV **{g['cash_ev_per_dollar']:+.3f} per <redacted>**, expected bonus face **${g['bonus_face_at_stake']:.2f}**; promo EV at v=0 / 0.5 / 1 is **{g['promo_ev_by_bonus_value']['0']:+.3f} / {g['promo_ev_by_bonus_value']['0.5']:+.3f} / {g['promo_ev_by_bonus_value']['1']:+.3f} per $1**.

For actual reduced tiers m6,m5,m4, expected cash per $1 = **{g['p6']:.5f}m6 + {g['p5']:.5f}m5 + {g['p4']:.5f}m4**. Holding m5=1.5 and m4=0.25, m6 must exceed **{g['m6_match_standard_cash_given_m5_1_5_m4_0_25']:.2f}x** to beat A's modeled cash expectation. Recompute promo comparison with actual bonus eligibility and all three tiers. A higher hit chance alone does not justify a lower payout. **Prefer A until actual offers make B demonstrably better.** The two versions are alternatives, never two suggested entries. These hypothetical Goblin legs retain minutes and blowout risk: Queta has low projected minutes in a large-spread game, and other role limits are retained in source previews; easier statistical thresholds do not remove playing-time risk.

## Blaine's three app lines

- **Tyrese Maxey 23.5 points**: current Dabble line matches the reported app strike; raw More {1-examples[0]['model']:.2%}, raw Less {examples[0]['model']:.2%}; calibrated Less {examples[0]['calibrated']:.2%}. Not a top-six score.
- **Scottie Barnes 21.5 points**: current Dabble board and daily model identify Scottie at this strike; raw Less {examples[1]['model']:.2%}, calibrated Less {examples[1]['calibrated']:.2%}. Harrison Barnes has no saved NBA distribution today. The ambiguous app identity remains unverified; do not substitute the players.
- **Trae Young 12.5 rebounds + assists**: no saved joint rebounds+assists distribution. Exact-line Model unavailable; do not add marginal probabilities or invent independence to price this combination. Omitted.

## Payouts and public sources

[PrizePicks official payouts](https://www.prizepicks.com/help-center/payouts) publishes standard Power 2/3/4/5/6 = **3x/6x/10x/20x/37.5x**. Flex: 2 picks 2/2=2x,1/2=0.5x; 3 picks 3/3=3x,2/3=1x; 4 picks 4/4=6x,3/4=1.5x; 5 picks 5/5=10x,4/5=2x,3/5=0.4x; 6 picks 6/6=25x,5/6=2x,4/6=0.4x. **Confirm all tiers in-app.** Power 6 would return $750 at $20 if all hit, but does not receive Flex Friday protection and is not recommended here.

[Official Player Picks rules](https://www.prizepicks.com/help-center/player-picks) state **$1 minimum**, subject to the displayed contest/account rules; Goblins reduce payouts. [Official Flex Friday page](https://www.prizepicks.com/promos/flex-friday) currently explicitly includes Demons/Goblins and requires opt-in plus the protected slider. Nevertheless, **Blaine must confirm Goblins are allowed in this specific $25 offer**; general marketing does not authenticate his account terms. The $25 maximum and expiry come from Blaine, not an authenticated lookup. DNP/reboot/tie reversion can change payouts; calculations above assume six binary settled picks.

Audit inputs: `raw/prizepicks_*_initial.meta.json` (403), copied `raw/moreless_contracts_used.json`, `prizepicks_flex.json`; original parallel-job outputs read only. Refresh state is recorded separately in `refresh_state.json`; see preparation time above.
'''
 (OUT/'PRIZEPICKS_FLEX.md').write_text(text)
 (OUT/'STATUS.md').write_text(f'PARTIAL — PrizePicks Flex draft written {stamp}; standard lines are Dabble fallback, all PP lines/Goblin tiers/DK prices need in-app confirmation.\n\nNo orders, logins or authenticated calls. DK drafts and noon refresh are tracked in SLIPS.md and refresh_state.json.\n')
 print(json.dumps(dict(standard=[(r['player'],r['side'],r['line'],r['stat']) for r in legs],standard_score=s,goblin_score=g),indent=2))
if __name__=='__main__':main()
