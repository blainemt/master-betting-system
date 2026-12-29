import sys
sys.dont_write_bytecode=True
import json,math,sqlite3,shutil
from pathlib import Path
from datetime import datetime,timezone
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent;sys.path.insert(0,str(ROOT));PT=ZoneInfo('America/Los_Angeles')
from engine.injury_gate import load
from models.harness import norm_name

def dump(n,x):(OUT/n).write_text(json.dumps(x,indent=2,default=str,allow_nan=False)+'\n')
def pct(x):return 'unavailable' if x is None else f'{x:.2%}'
def main():
 now=datetime.now(timezone.utc);stamp=now.astimezone(PT).strftime('%-I:%M %p PT');gate=load(now)
 flex=json.loads((OUT/'prizepicks_flex.json').read_text())
 src=ROOT/'research/loop_runs/preview_2026-10-30/preview.json';preview=json.loads(src.read_text());dump('raw/kalshi_preview_used.json',preview)
 rows=preview['rows'];rejections=[];pool=[]
 for r in rows:
  r=gate.annotate(r);why=[]
  if not r.get('accepted'):why.append('source not admitted')
  if not r.get('injury_soft_ok'):why.append('injury gate')
  if datetime.fromisoformat(r['start_utc'])<=now:why.append('not pregame')
  if r['league']!='nba':why.append('no supported NHL floor from preview')
  if r['stat']=='assists':why.append('NBA assist floors: historical warning; conservative exclusion')
  if r['model']<.9:why.append('prefer >=90 for near-lock proposal')
  if (r.get('emin') or 0)<28:why.append('expected minutes <28; conservative role screen')
  if r.get('spread') is not None and abs(r['spread'])>10.5:why.append('large-spread game; conservative risk screen')
  if r.get('flags'):why.append('source risk flags retained in rejection audit')
  if why:rejections.append(dict(id=r['id'],player=r['player'],leg=r['leg'],reasons=why));continue
  # Refresh price from local independent public request if available, never into Model.
  qpath=OUT/'raw/kalshi_fresh_quotes.json';fresh=json.loads(qpath.read_text()) if qpath.exists() else {}
  q=fresh.get(r['ticker'])
  if q and q.get('status')==200 and (q.get('market_status') not in ('active','open') or not q.get('yes_ask')):
   rejections.append(dict(id=r['id'],player=r['player'],reasons=['fresh public market closed or no positive ask']));continue
  if q and q.get('yes_ask') is not None:
   r=dict(r,yes_ask=q['yes_ask'],yes_bid=q.get('yes_bid'),fetched_at=q['fetched_at'],price_source='fresh public Kalshi market GET')
  r['calibrated']=r['model'];r['calibration_method']='existing daily_plan floor_cal/book_floor live score; no new fit'
  r['book_no_vig']=None;r['book_comparison']=r.get('book_nb');r['book_comparison_type']='Book-NB modeled probability extrapolated from paired sportsbook main-line anchor; NOT exact floor no-vig'
  r['price_source']=r.get('price_source','public recorder Kalshi ask; source preview');pool.append(r)
 pool.sort(key=lambda x:x['model'],reverse=True);legs=[];games=set();ppnames={norm_name(v['player']) for v in flex['standard']['legs']}
 for r in pool:
  if r['game'] in games or norm_name(r['player']) in ppnames:continue
  legs.append(r);games.add(r['game'])
  if len(legs)==2:break
 assert len(legs)==2
 hit=math.prod(r['calibrated'] for r in legs);cost=math.prod(r['yes_ask'] for r in legs);mult=1/cost;stake=3
 alt=dict(id='DK_ALT',status='conditional paper proposal; no confirmed DK offer',legs=legs,independent_model_score_hit=hit,proxy_joint_price=cost,proxy_gross_multiplier=mult,proxy_american_odds=100*(mult-1) if mult>=2 else -100/(mult-1),gross_payout_at_3=3*mult,expected_gross_at_3=3*hit*mult,ev_per_dollar=hit*mult-1,conditional_stake=3,recommended_stake_at_current_proxy=0 if cost>=hit else 3,strict_break_even_joint_price=hit,fee_assumption='zero fees; actual combined DK quote required; product of Kalshi asks is a proxy, not executable combo quote')
 contracts=json.loads((OUT/'raw/moreless_contracts_used.json').read_text());regular_candidates=[r for r in contracts if r.get('rankable') and r['league']=='nba' and r['model']>=.85];dump('raw/regular_raw85_screen.json',regular_candidates)
 from regular_candidate import build as regular_build
 regular,regular_md=regular_build(contracts,now)
 # Diagnostic top lines with exact independent book comparison, explicit non-eligibility.
 diagnostics=sorted([r for r in contracts if r.get('rankable') and r['league']=='nba' and r.get('book_method')=='median exact-line paired sportsbook no-vig' and r.get('book_no_vig') is not None and r.get('gap',0)<.15 and r.get('history_type_evidence',{}).get('assessment')!='overrated'],key=lambda r:r['calibrated']-r['book_no_vig'],reverse=True)[:6]
 reports=[]
 for job in ['combo_rules_2026-10-30','moreless_2026-10-30','edge_r7_2026-10-30']:
  for name in ['STATUS.md','RESULTS.md']:
   p=ROOT/'research/loop_runs'/job/name
   if p.exists():
    target=OUT/'raw'/f'{job}_{name}';target.write_bytes(p.read_bytes());reports.append(dict(job=job,file=name,source=str(p.relative_to(ROOT)),copied_at=now.isoformat()))
 state=dict(generated_at=now.isoformat(),slate_date_pt='2026-10-30',status='PARTIAL: lines/prices need app confirmation; regular parlay fails eligibility',proposals_only=True,bankrolls=dict(PrizePicks=24.84,DraftKingsPredictions=79.10),prizepicks=flex,draftkings=dict(alt=alt,regular=regular,conditional_total=3,conditional_reserve=76.10,maximum_test_budget_if_both_clear=6,current_recommended_total=alt['recommended_stake_at_current_proxy'],diagnostic_nonqualifying_main_lines=diagnostics),parallel_reports_read=reports,rejections=rejections)
 dump('slips.json',state)
 lines=f'''# Slips for Blaine — October 30, 2026

**PARTIAL — first full draft {stamp}. Proposals only; nothing placed.** PrizePicks lines require in-app confirmation (public API 403); DK Predictions prices/availability require in-app confirmation. Kalshi prices below are public proxy asks, never inputs to OUR Model. The regular-line DK ticket is paper-only with a $0 stake because selected-cohort edge is not certified.

## PrizePicks first: one protected six-pick Flex

Read **[PRIZEPICKS_FLEX.md](PRIZEPICKS_FLEX.md)** for the ready-to-read lineup, standard versus hypothetical Goblin comparison, P(6), P(5), P(4), and promo EV. Conditional stake **$20** from **$24.84**, reserve **$4.84**. This is the explicit protected-promo exception to normal 5–10% test sizing and the earlier 35% cap. Confirm all six posted PP lines, the $25 cap, balance funding, opt-in and protection slider. Without confirmed protection use a $2 test or pass; never submit both versions. Published minimum is $1, subject to account/contest limits.

Standard six (Dabble fallback; confirm PP):
'''
 for r in flex['standard']['legs']:
  lines+=f"- {r['player']}, {r['game']} at {r['start_pt']}: {'More' if r['side']=='over' else 'Less'} {r['line']:g} {r['stat']}; raw Model {r['model']:.2%}, calibrated {r['calibrated']:.2%}.\n"
 lines+=f'''
The six games are distinct. Calibrated independent P(6/6) **{flex['standard']['score']['p6']:.2%}**, exactly 5 **{flex['standard']['score']['p5']:.2%}**, exactly 4 **{flex['standard']['score']['p4']:.2%}**. Standard tiers 25x / 2x / 0.4x produce $500 / $40 / $8 gross at $20. Model-scored expected cash **${flex['standard']['score']['gross_cash_at_stake']:.2f}**, plus noncash protection valued separately in the Flex file. These scores are conditional model estimates with calibration/line-transfer uncertainty, not validated returns.

## DraftKings Predictions (1): soft ALT-LINE parlay

**Two legs, two games; conditional $3 model-test allocation. At current proxy prices, recommend $0 and wait for a better combined quote.** This retains the $3 allocation only if the in-app combined price passes break-even after fees. Do not add legs to chase a multiplier.

| Player | Game / start PT | Pick | Live calibrated Model score | Raw incumbent | Exact book NV | Book-NB comparator | Kalshi YES ask | Quote captured |
|---|---|---|---:|---:|---:|---:|---:|---|
'''
 for r in legs:
  lines+=f"| {r['player']} | {r['game']} / {r['start_pt']} | {r['strike']} | {r['model']:.2%} | {r['model_raw']:.2%} | unavailable | {pct(r.get('book_nb'))} | {r['yes_ask']:.2%} | {r['fetched_at']} |\n"
 lines+=f'''
Live floor Model is the existing `daily_plan` floor calibration, with the independent sportsbook Book-NB blend where the preview supplies it. The raw incumbent column is retained for transparency. **Book-NB is an extrapolated comparison at a floor, not an exact-strike posted no-vig probability.** Its main-line anchor and provenance are in JSON. No Kalshi/DK quote feeds the Model calculation.

Independent calibrated-leg product: **{hit:.2%}**. Two separate games and distinct players; no player is repeated in the proposed standard PP lineup. The Goblin scenario is an alternative, and may overlap these players; do not fund it as an additional entry. Floor calibration is not a certified joint forecast; saved-model and reconstructed-history panels have version/provenance limits. Product is conditional independence, without a fitted correlation adjustment.

Kalshi proxy joint cost **{cost:.5f} per $1 payout**, gross multiplier **{mult:.4f}x** (American approx **{alt['proxy_american_odds']:.0f}**). **This is the product of standalone asks, not an executable Kalshi or DK parlay quote.** At $3: gross win payout **${3*mult:.2f}**, net win profit **${3*(mult-1):.2f}**, modeled expected gross **${3*hit*mult:.2f}**, EV **${3*(hit*mult-1):+.2f}** ({hit*mult-1:+.2%} per dollar), before any fees. Thus no positive-EV claim at this proxy price.

A $1-settlement combo must cost **less than {hit:.5f}**, or offer a gross multiplier **greater than {1/hit:.4f}x**, to pass modeled break-even before fees. Example entry-price ceiling 0.87 is illustrative only and must be compared against the refreshed Model. Include actual DK fees and rounding before allocating the conditional $3. DK's posted combo payout and eligibility must be confirmed in-app; public webpage access did not yield a verified unauthenticated quote endpoint, and JS asset requests were denied. No login, order, RFQ, or authenticated call was made.

## DraftKings Predictions (2): REGULAR-LINE parlay

{regular_md}

Lower-score diagnostic lines with the largest calibrated-minus-exact-book gap (not eligible slips, not confirmed DK lines):

| Player | Game / start PT | Direction / Dabble line | Raw Model | Calibrated | Book NV | Cal−NV pp |
|---|---|---|---:|---:|---:|---:|
'''
 for r in diagnostics:
  lines+=f"| {r['player']} | {r['game']} / {r['start_pt']} | {'More' if r['side']=='over' else 'Less'} {r['line']:g} {r['stat']} | {r['model']:.2%} | {r['calibrated']:.2%} | {r['book_no_vig']:.2%} | {(r['calibrated']-r['book_no_vig'])*100:+.2f} |\n"
 lines+='''
These are offered Dabble strikes with exact sportsbook comparisons, not authenticated DK main-line offers. No nearest Kalshi strike is used as an exact main-line price. A positive calibrated-minus-book number alone does not establish out-of-sample edge.

## Bankroll and exclusions

- **PrizePicks $24.84:** one conditional protected $20 Flex, $4.84 reserve; otherwise $2 test/$22.84 reserve or pass. No extra Power or Goblin entry.
- **DK Predictions $79.10:** conditional $3 for ALT only if the actual combined price beats modeled break-even after fees; $0 REGULAR, **$76.10 reserve if the conditional ALT is taken**, $79.10 if passing both. This is below the requested ~$4–8 test range because no valid regular ticket and no favorable proxy quote are available. Do not increase stakes to fill a budget.
- Omit NHL alt spreads, NHL 1+ point floors, NBA alt spreads, NBA assist floors and NHL 2.5 SOG Less from funded proposals. Do not stack NHL NOT-over-total with no-goal. No supported NHL/game-line candidates are present in today's near-lock preview. This conservative use of warnings is not a claim that every exclusion is newly statistically proven.
- Model−book gaps ≥15pp are not treated as free edge. Do not replace injury-gated omissions or change a line without repricing that exact contract. No same-player duplication within any entry; six games for PP, two for ALT. No cross-game independence guarantee is claimed.

## Evidence, quote status, and refresh

Final combo audit **NOT_PROMOTED**: no held-out combo selector was established. Saved NBA rebound floors ≥85% won 80/88 (90.91%) vs mean Model 92.92%; the 93–97 band won 32/35 (91.43%) vs Model 94.69%. These are relevant cautions for ALT, not a new individual-leg correction. The broader saved 90–93 band won 32/38 (84.21%); the saved 93–97 band won 117/125 (93.60%). Current-blend replay and historical Book-NB surrogate panels are different forecasts and are not substituted for live Model calibration. No earlier-qualified same-game correlation family exists. Thus retain one leg per game, no player repetition, no NHL NOT-over/no-goal stack, no promotion and no validated-joint-hit claim. See [combo STATUS](../combo_rules_2026-10-30/STATUS.md) and [RESULTS](../combo_rules_2026-10-30/RESULTS.md).

The More/Less final audit **NOT_PROMOTABLE** reinforces the NHL SOG 2.5 Less exclusion: raw ≥85% at that strike hit 8/14 (57.14%), inconsistent with an 85% claim. All NHL SOG Less raw ≥85% hit 13/21 (61.90%) vs mean Model 89.5%. Dabble high raw-score cells and Kalshi high-under-strike cells cannot be interchanged. Read [More/Less RESULTS](../moreless_2026-10-30/RESULTS.md). R7 status is **SURVIVOR_NOT_GO**: its NHL points finding does not supply a qualified regular-line leg or authorize a live change; it is excluded from ticket selection.

Current More/Less audit: saved Dabble NBA under rebounds n=496, hit 56.65% vs mean Model 61.81%, residual CI below zero; NHL unders n=640, hit 59.06% vs Model 66.04%, residual CI below zero. Broad NBA under-PRA evidence is not a verified selected-ticket edge. Calibrated % uses current existing parameters prospectively, no new fitting. High raw Model is not an established near-lock rate.

Parallel reports are copied read-only to raw/ when present; `slips.json.parallel_reports_read` records exactly which existed. Final reports have been read; their absence of a qualified combo selector is applied by retaining paper-only regular status and no validated-joint claims. Later revisions will be copied at refresh. Sources remain separately labeled rather than pooling saved Models, retrospective reconstruction, and Book-NB surrogate history.

Freshness: timestamps above are capture times in UTC; current report time is at top. The public recorder runs independently and is untouched. No app or recorder restart. Final public quotes, injury checks and parallel outputs are scheduled for ~12:00 PM PT, with a 12:25 PM PT worker cutoff before the 12:30 hard stop. `refresh_state.json` reports actual completion; a scheduled refresh is not a completed refresh.

Payout/minimum/promo sources: [official PrizePicks payouts](https://www.prizepicks.com/help-center/payouts), [official Player Picks](https://www.prizepicks.com/help-center/player-picks), [official Flex Friday](https://www.prizepicks.com/promos/flex-friday). All individual details-screen payouts and account promo terms must be confirmed. The Flex deliverable was written before the full draft; both were available by 9:16 AM PT, before their deadlines. Audit trail: `slips.json`, `prizepicks_flex.json`, public fetch metadata and copied source reports under `raw/`. No changes to live code, lists, plans, CHANGELOG or NEGATIVE_RESULTS; no commits.
'''
 (OUT/'SLIPS.md').write_text(lines)
 (OUT/'STATUS.md').write_text(f'PARTIAL — full draft {stamp}; PrizePicks standard lines are Dabble fallback, Goblins hypothetical, DK prices/availability need in-app confirmation. REGULAR is a two-leg paper candidate with a $0 stake; edge eligibility unresolved.\n\nPRIZEPICKS_FLEX.md written first before deadline. SLIPS.md and slips.json present. No entries/orders/logins/authenticated calls. Noon refresh tracked in refresh_state.json.\n')
 print(json.dumps(dict(at=stamp,alt_legs=[r['leg'] for r in legs],hit=hit,proxy_cost=cost,ev=alt['ev_per_dollar'],regular=regular['status'],reports=reports),indent=2))
if __name__=='__main__':main()
