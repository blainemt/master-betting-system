"""Produce the human comparison last; do not alter published chosen inputs."""
import sys
sys.dont_write_bytecode=True
from collections import Counter
from datetime import datetime,timezone
import hashlib
import json
import math
from pathlib import Path
from zoneinfo import ZoneInfo
from sources import ROOT,BASE,DEST,save

def read(p):return json.loads(Path(p).read_text())
def dt(x):return datetime.fromisoformat(x.replace('Z','+00:00'))
def main():
    docs={t:read(DEST/f'chosen_B{t}.json') for t in (100,250,500)}
    summary=read(BASE/'ticket_summary.json');verification=read(BASE/'verification.json')
    for s in summary['tickets']:
        t=s['target'];d=docs[t];s['posted_multiplier']=1/d['prod_ask'];s['multiplier_at_70pct_quote']=.7/d['prod_ask']
        s['sha256']=hashlib.sha256((DEST/f'chosen_B{t}.json').read_bytes()).hexdigest()
        assert s['sha256']==next(v['sha256'] for v in verification['tickets'] if v['target']==t)
    save(BASE/'ticket_summary.json',summary)
    cands=read(DEST/'cands_eligible.json');x=read(DEST/'exclusion_summary.json');near=read(BASE/'near_miss_summary.json');soft=read(BASE/'soft_prop_comparison.json')
    alllegs={r['ticker']:r for d in docs.values() for r in d['legs']}
    # Preserve the final executable-price refreshes recorded by the other runner.
    for i,r in enumerate(cands):
        if r['ticker'] in alllegs:
            chosen=alllegs[r['ticker']]
            cands[i]=dict(r,price=chosen['price'],ask_now=chosen['ask_now'],edge=chosen['p']-chosen['price'])
    save(DEST/'cands_eligible.json',cands)
    by=x['scored_by_cohort'];elig=x['eligible_by_cohort'];pt=ZoneInfo('America/Los_Angeles')
    lines=['# Nov 5 best-mix model comparison',
      '', 'Three speculative ticket files for Blaine [t842u]. **Maximum $1.50 each, $4.50 total extra authorization.** Suggested MIN_MULT values are **100 / 250 / 500**. The builder made authenticated market/collection GETs only: no RFQ, combo creation, order or accept calls.',
      '', '**No calibrated joint hit chance is available.** The megaparlay pool remains empty and all game-line certification cells remain uncertified. Leg p is an existing model estimate for YES, never an ask. These files do not assert that the probabilities are calibrated for this selected population.',
      '', '## Published tickets', '', '| File | Legs / games | Posted | 70% quote arithmetic | MIN_MULT | Max stake | Lowest model p |',
      '|---|---:|---:|---:|---:|---:|---:|']
    for s in summary['tickets']:
        t=s['target'];lines.append(f'| [chosen_B{t}.json](../live_snipe/nov5/best_mix/chosen_B{t}.json) | {s["legs"]} / {s["physical_games"]} | {s["posted_multiplier"]:.2f}x | {s["multiplier_at_70pct_quote"]:.2f}x | {t} | $1.50 | {s["minimum_leg_model_p"]:.2%} |')
    lines+=['', 'Posted multipliers use the selected executable YES asks. The 70% column is arithmetic, not an observed maker quote. Every target clears its requested posted floor and its 70% scenario. Chosen JSON uses exactly the existing `prod_ask` + `legs` root shape; stake limits live in this manifest and must be respected by any separate placement process.',
      '', '**Concurrency exception:** B100 was published at about 4:21 PM PT and a separate active runner consumed and filled it before the expanded college audit finished. Its consumed inputs were restored and preserved; [concurrency_receipt.json](concurrency_receipt.json) links the source hash. The lower-cost expanded-pool B100 alternative is retained only as [a diagnostic comparator](B100_expanded_pool_comparator.json), not a new order or replacement. Therefore the delivered B100 is the original valid NBA/NFL comparison ticket, **not claimed optimal over the later expanded college pool**. B250 and B500 use the final expanded pool. The separate runner also refreshed some selected prices; the table reflects those published input files. Read-only inspection subsequently confirmed that the separate runner consumed matching B250/B500 inputs too; all three local external logs report FILLED. Its scripts and logs are excluded from this commit.',
      '', f'Independent probability/market validation completed at **{dt(verification["verified_at"]).astimezone(pt).strftime("%I:%M:%S %p PT")}**. Earliest selected start is Nov 5 **5:00 PM PT**, so the 25-minute selection buffer expires at **4:35 PM PT**. An expired selection needs a new review; consumed tickets are never rebuilt by this script.',
      '', '## COMPARISON', '', f'One eligible pool contains **{len(cands)}** active, model-scored markets. Players and game lines enter the same optimization, with no sport quotas and one leg per physical game. Eligible asks are 0.55–0.97, ask ≤ model p, p ≥ the existing 0.60 Kalshi floor, displayed size ≥ 1, and model/ask gap ≤ 15 percentage points. Larger gaps trigger abstention under Blaine’s market-disagreement rule.',
      '', '| Sport / family | Exact YES rungs scored | Eligible |', '|---|---:|---:|']
    for sport,families in [('nba',['player_points','player_rebounds','player_assists','player_threes','player_points_rebounds_assists','ML','SPREAD','TOTAL','TEAM_TOTAL']),('nfl',['player_pass_yds','player_rush_yds','player_reception_yds','player_receptions','ML','SPREAD','TOTAL','TEAM_TOTAL']),('nhl',['player_points','ML','SPREAD','TOTAL']),('cbb',['ML','SPREAD','TOTAL']),('cfb',['ML','SPREAD','TOTAL','TEAM_TOTAL'])]:
        for family in families:
            cohort=sport+'|'+family;lines.append(f'| {sport.upper()} · {family} | {by.get(cohort,0)} | {elig.get(cohort,0)} |')
    lines+=['', '**NBA:** 416 PTS/REB/AST/3PT rungs plus 77 PRA rungs were scored against 204 game-line rungs. No NBA prop passed all gates; NBA game lines were selected only after this comparison. **NFL:** 2,272 player-prop rungs were scored against 1,106 game-line rungs across TNF, Sunday and Monday. Sunday/Monday use fresh executions of the existing NFL daily forecast recipe, not TNF forecasts reused on other dates. That produced 518 Sunday and 43 Monday forecast distributions while staying below 0.8 GiB observed RSS.',
      '', 'Frozen `props50_nba` / `props50_nfl` seeds had zero available Dabble rows; their absence was not used to exclude Kalshi props. The broader live collection supplied the full supported prop ladder. The existing alt50/spec scorer supplied model and schedule provenance, with every chosen market reverified live.',
      '', '### NBA soft props considered', '', '| Team / player | YES rung | Model p | Live ask | Exclusion |', '|---|---|---:|---:|---|']
    for r in soft:
        if r['sport']=='nba':lines.append(f'| {r["team"]} · {r["player"]} | {r["leg"]} | {r["model_p"]:.2%} | {r["yes_ask"]:.2f} | {", ".join(r["reasons"])} |')
    lines+=['', 'These include the easy star rungs Blaine requested. The model-only Platt transform shrinks the raw production tails; substituting the 0.93–0.95 ask for model p would reverse the comparison incorrectly. For example, Booker 15+ PTS and 2+ AST fail ask ≤ p. Draymond 1+ 3PT has positive quoted edge but fails the existing 60% model floor. Other NBA rows fail stable minutes, depth-starter status or the same ask/model check. Exclusion counts overlap because a rung can fail multiple gates.',
      '', '### NFL props considered', '', '| Team / player | YES rung | Model p | Ask | Decision |', '|---|---|---:|---:|---|']
    seen=set()
    candidates=[r for r in near if r['sport']=='nfl' and r['eligible']]
    for r in sorted(candidates,key=lambda r:(r['market'],-r['edge'])):
        if r['ticker'] in seen:continue
        seen.add(r['ticker']);tags=[f'B{t}' for t,d in docs.items() if r['ticker'] in {a['ticker'] for a in d['legs']}]
        reason='Selected '+', '.join(tags) if tags else 'Eligible; game-line / other-rung combination ranked better at target'
        lines.append(f'| {r["team"]} · {r["player"]} | {r["leg"]} | {r["p"]:.2%} | {r["price"]:.2f} | {reason} |')
    for r in soft:
        if r['sport']=='nfl':lines.append(f'| {r["team"]} · {r["player"]} | {r["leg"]} | {r["model_p"]:.2%} | {r["yes_ask"]:.2f} | {", ".join(r["reasons"])} |')
    lines+=['', 'All 567 NFL receptions rungs were scored, then excluded because the existing selected model marks that family `unconfirmed`; many also fail snaps or value. Positive apparent edges such as Braelon Allen’s soft rushing rungs lose on recent snap-role evidence. Questionable/OUT players and low or missing recent snap/target/carry evidence are excluded explicitly. Missing snap coverage is a data limitation, not proof that a player has a poor real-world role.',
      '', 'The TNF Lawrence 225+ passing candidate was eligible at model 63.10% / ask 0.56. Baltimore over 7.5 team points won that game slot at model 93.82% / ask 0.80. Goff passing and Johnston receiving enter the preserved B100; Goff passing also enters B500, and Hall rushing enters all three. Thus the final result is not restricted to NHL props plus NBA/NFL totals.',
      '', '### Remaining sports and exclusions', '', 'CBB ML/spread/total and CFB ML/spread/total/team total were scored with existing models in the same pool. CBB uses the lower of existing rebuild raw/calibrated probabilities and the retained round-4 estimate when supported. This deflates rather than inflates the existing forecasts. CFB uses the existing joint score model and the lower raw/historical-CDF mass. No certified-file changes or ad hoc probability replacements were made.',
      '', 'All 4 PM NHL games were excluded. VAN@WPG was also excluded because the live ESPN state already said `in`, despite its displayed future start time; the state check takes precedence. ANA@EDM and NSH@COL remained pregame; only the NSH Roman Josi points rung passed the complete model/value/role comparison. UTSA@FAU failed the remaining-time or schedule-mapping checks. Unsupported WBB, half/quarter markets, touchdowns, other prop families, protected duplicates, and contracts lacking an exact date-specific distribution are counted outside the supported exact-model pool. No market-only probabilities fill those gaps.',
      '', '[exclusion_summary.json](../live_snipe/nov5/best_mix/exclusion_summary.json) records counts by cohort/reason, including unmatched player models and started markets. [near_miss_summary.json](near_miss_summary.json) retains six named comparisons per prop family, and [college_comparison.json](college_comparison.json) records college counts and top rejected examples. No full market dump or compressed bulk capture is retained.',
      '', '## Teams and chosen legs', '', '| PT start | Matchup | Team / player or market | YES condition | Ask | Model p | Tickets |', '|---|---|---|---|---:|---:|---|']
    for r in sorted(alllegs.values(),key=lambda r:(r['start_utc'],r['game'],r['ticker'])):
        tags=', '.join(f'B{t}' for t,d in docs.items() if r['ticker'] in {a['ticker'] for a in d['legs']})
        label=r['team']+' · '+r['player'];start=dt(r['start_utc']).astimezone(pt).strftime('%b %d %I:%M %p')
        lines.append(f'| {start} | {r["sport"].upper()} · {r["game"]} | {label} | {r["leg"]} | {r["price"]:.2f} | {r["p"]:.2%} | {tags} |')
    exposure=Counter(r['ticker'] for d in docs.values() for r in d['legs']);games={(r['sport'],r['event_id']) for r in alllegs.values()}
    common=set.intersection(*[{r['ticker'] for r in d['legs']} for d in docs.values()])
    lines+=['', f'The portfolio spans **{len(games)} physical games**, with **{len(common)} exact legs shared by all three**. Tickets are independently optimized; stronger alternative rungs can replace a lower-target rung, so strict nesting is not forced. A shared-leg miss affects every ticket containing it. The additive negative-log(p) objective is only a marginal ranking cost at the payout constraint; it is not reported as a calibrated product or joint chance.',
      '', '## Model provenance and validation', '', 'NBA/NHL props use the existing daily production count distribution at the exact strike, followed by the existing model-only Platt coefficients. NFL yardage uses the existing exported quantiles, with the same existing Platt map. The NFL wrapper redirects writes to this task only and uses current captured public schedules/injuries; it does not retrain, change the selected family, write shared predictions, or apply a new injury bump.',
      '', 'NBA/NHL/NFL game lines reuse the Nov 5 official-history team-score forecasts and unchanged recovery artifact. The exact empirical residual support is enumerated, with min(raw YES mass, historical calibrated mass); market prices do not enter p. CBB uses its existing mean/covariance and historical CDF map with strictly earlier panel features; it remains speculative. Current player availability is checked separately. Team-score models do not fully represent every current roster change.',
      '', 'Roles: fresh ESPN depth charts plus stable projected NBA minutes / recent NFL workload; NHL uses the published Nov 5 power-play role plus fresh injury checks. These sources establish an advertised role, not an official final active lineup several days in advance. Rechecking availability near game day remains necessary.',
      '', '[verification.json](verification.json) passes: exact JSON shape, independently recomputed selected p, fresh market status/strike/ask/size, 25-minute buffer, existing leg floor, one leg/game and all multiplier targets. [selected_prop_model_receipt.json](selected_prop_model_receipt.json), [model_hashes.json](model_hashes.json), [cbb_rebuild_panel_receipt.json](cbb_rebuild_panel_receipt.json) and [selected_market_receipt.json](selected_market_receipt.json) preserve small reproducible evidence. Four selected 97%+ team-total estimates also received 100,000 empirical-residual draw consistency checks; this does not certify the tails and does not change their probabilities.',
      '', 'Source receipts: [ESPN NBA schedule](https://site.api.espn.com/apis/site/v2/sports/basketball/nba/scoreboard?dates=20261105&limit=1000), [ESPN NFL schedule](https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=20261108&limit=1000), [ESPN injury reports](https://site.api.espn.com/apis/site/v2/sports/football/nfl/injuries?limit=1000), and [RotoWire NHL roles](https://www.rotowire.com/hockey/nhl-lineups.php). Capture times and team-specific depth URLs are in [public_evidence.json](public_evidence.json).',
      '', 'This run did not alter frozen lists, existing real-bet data, certification files, :8787 or the recorder. Other active runs performed their own authorized actions; their outputs are not included in this builder’s local commit. No push was performed.']
    # Explicit owned paths: never include the launch prompt/log or other runs' go_*.
    owned=[p for p in BASE.iterdir() if p.is_file() and p.name not in ('PROMPT.md','codex.log')]
    owned += [DEST/name for name in ('cands_eligible.json','exclusion_summary.json','chosen_B100.json','chosen_B250.json','chosen_B500.json')]
    owned += [BASE/'REPORT.md',BASE/'commit_manifest.json']
    save(BASE/'commit_manifest.json',sorted({str(p.relative_to(ROOT)) for p in owned}))
    (BASE/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print('Report ready; owned files',len(set(owned)),'candidate bytes',(DEST/'cands_eligible.json').stat().st_size,flush=True)

if __name__=='__main__':main()
