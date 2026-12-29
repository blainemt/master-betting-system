import sys
sys.dont_write_bytecode=True
import json,sqlite3,math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).parent;sys.path.insert(0,str(ROOT))
from models.harness import norm_name
from engine.injury_gate import load

def build(contracts,now):
 gate=load(now);c=sqlite3.connect('file:'+str(ROOT/'data/snapshots.db')+'?mode=ro',uri=True);c.row_factory=sqlite3.Row
 fresh=json.loads((OUT/'raw/kalshi_fresh_quotes.json').read_text()) if (OUT/'raw/kalshi_fresh_quotes.json').exists() else {};rs=[]
 for r in contracts:
  if not r.get('rankable') or r['league']!='nba' or r['stat']!='points' or r['side']!='under' or r.get('book_method')!='median exact-line paired sportsbook no-vig' or r.get('book_no_vig') is None or not 0<r.get('gap',9)<.15 or not gate.annotate(r).get('injury_soft_ok'):continue
  q=c.execute('select * from kalshi_ladder_snapshot where event_id=? and player_norm=? and line=? order by fetched_at desc,id desc limit 1',(r['event_id'],norm_name(r['player']),r['line'])).fetchone()
  if not q:continue
  q=dict(q);v=fresh.get(q['ticker'])
  if v and v.get('status')==200 and v.get('market_status') not in ('active','open'):continue
  ask=v.get('no_ask') if v and v.get('market_status') in ('active','open') else q['no_ask']
  if not ask or not 0<ask<1:continue
  r=dict(r,ticker=q['ticker'],proxy_side='NO',proxy_ask=ask,proxy_fetched_at=v['fetched_at'] if v else q['fetched_at'],calibrated_edge=r['calibrated']-r['book_no_vig']);rs.append(r)
 c.close();rs.sort(key=lambda r:r['calibrated_edge'],reverse=True);legs=[];games=set()
 for r in rs:
  if r['game'] in games:continue
  legs.append(r);games.add(r['game'])
  if len(legs)==2:break
 if len(legs)<2:return dict(id='DK_REGULAR',status='PASS — fewer than two exact-price main-line candidates',legs=[],stake=0),'**PASS — $0.** Fewer than two distinct-game regular point-Less contracts have an exact Kalshi price proxy.\n'
 p=math.prod(r['calibrated'] for r in legs);cost=math.prod(r['proxy_ask'] for r in legs);m=1/cost
 evidence=json.loads((OUT/'raw/regular_type_edge_diagnostic.json').read_text())['under|points']
 result=dict(id='DK_REGULAR',status='paper candidate only — held-up OOS edge requirement not sufficiently established',legs=legs,independent_model_score_hit=p,proxy_joint_price=cost,proxy_gross_multiplier=m,gross_payout_at_hypothetical_3=3*m,ev_per_dollar=p*m-1,stake=0,illustrative_stake_if_gate_clears=3,evidence=evidence,reason='Pooled historical modest-gap NBA points Less beats retained NV, but Oct29 is slightly negative; current calibration not newly OOS-validated for this selected cohort. Corrected regular-line structure interpreted as allowing scores <85; no near-lock claim. DK offers and exact main-line designation unconfirmed.')
 md='''**Paper candidate only; suggested stake $0.** The corrected regular-line request prioritizes calibrated edge rather than near-lock hit probability, so these legs may score below 85%. This ticket is shown for review and pricing, but does not clear the strict requirement for an edge demonstrated to hold up in the selected OOS cohort. Do not fund it merely because its Model-scored proxy EV is positive.

| Player | Game / start PT | Pick | Raw Model | Calibrated score | Exact paired book NV | Cal−NV pp | Kalshi NO ask |
|---|---|---|---:|---:|---:|---:|---:|
'''
 for r in legs:md+=f"| {r['player']} | {r['game']} / {r['start_pt']} | Less {r['line']:g} points | {r['model']:.2%} | {r['calibrated']:.2%} | {r['book_no_vig']:.2%} | {100*r['calibrated_edge']:+.2f} | {r['proxy_ask']:.2%} |\n"
 md+=f'''
Two players, two separate games. Exact half-point lines match the Kalshi NO-of-floor contracts; no nearest-strike substitution. Main-line status uses the current Dabble board and paired sportsbook line as a proxy and remains unconfirmed for DK. These were the two highest calibrated-minus-exact-book edges within NBA points Less with raw gap (0,15pp), a distinct game per leg and an exact Kalshi ask proxy.

Independent calibrated joint Model score **{p:.2%}**. Proxy joint cost **{cost:.5f}**, gross multiplier **{m:.4f}x** (American **{100*(m-1):+.0f}**). A hypothetical $3 stake would return **${3*m:.2f}** gross if both hit, expected gross **${3*p*m:.2f}**, modeled EV **${3*(p*m-1):+.2f}** ({p*m-1:+.2%} per dollar), before fees. Actual stake remains **$0**. Public price captures: {', '.join(r['proxy_fetched_at'] for r in legs)}. This product of standalone asks is not a posted DK/Kalshi combo quote.

Evidence boundary: fixed NBA points Less, raw Model−retained book NV (0,15pp), archived pregame saved forecasts: **n={evidence['n']} contracts/{evidence['games']} games**, realized hit minus NV **{evidence['edge_realized_vs_nv']:+.2%}**, 5,000 whole-game bootstrap 95% CI **[{evidence['game_ci95'][0]:+.2%}, {evidence['game_ci95'][1]:+.2%}]**. The newest Oct29 subset (8 contracts) is **−0.88pp** vs NV. Historical NV may interpolate across strikes; these are four reused dates, not a fresh validation or actual-price ROI. This fixed diagnostic is fully reported across all ten NBA side/stat types in `raw/regular_type_edge_diagnostic.json`; no calibrator was fitted. It supports investigation of the type but does not certify the current ranked pair's calibrated edge. The stronger phrase “edge held up out of sample” is therefore not asserted. Keep its contemplated $3 in reserve unless the final combo/moreless evidence specifically clears the cohort.
'''
 return result,md
