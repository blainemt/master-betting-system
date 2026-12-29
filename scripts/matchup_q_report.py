"""Final Q artifacts, all candidate outcomes, append-only failure receipts."""
from pathlib import Path
import json,datetime,hashlib
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'research/loop_runs/matchup_2026-10-30'

def pct(x):return 'NA' if x is None else f'{100*x:.2f}%'
def gain(g):return f'{g["gain"]:+.6f} [{g["lo"]:+.6f}, {g["hi"]:+.6f}]'
def tiertext(v):return ', '.join(f'{tier}:n{r["n"]}/{pct(r["hit"])}(p{pct(r["mean"])})' for tier,r in v.items())
def ece(v):return '; '.join(f'{s} {pct(v[s]["before"]["ece"])}→{pct(v[s]["after"]["ece"])}' for s in ['More','Less'])
def tiers(v):return '<br>'.join(f'{s}: '+tiertext(v[s]['tiers']['before'])+' → '+tiertext(v[s]['tiers']['after']) for s in ['More','Less'])

def main():
    results={}
    for fn in ['Q_RESULTS.json','Q_PBP_RESULTS.json','Q_SPECIFIC_RESULTS.json','Q_WEATHER_RESULTS.json']:
        for k,v in json.loads((OUT/fn).read_text()).items():
            if 'brier_gain' in v:results[k]=v
    groups=sorted({k.split('/')[1] for k in results});real=[(k,v) for k,v in results.items() if k.endswith('/real_market')]
    (OUT/'Q_ALL_RESULTS.json').write_text(json.dumps(results,indent=2))
    # Complete reliability, tier and selector tables are machine-readable and repeated below.
    summary=['# Q CFB: no promotion','',f'Built and tested {len(groups)} candidate families across passing, rushing and receiving yards ({len(groups)*3} market/family builds). {len(results)} cohort/comparator reports include both seasons and real-strike diagnostics; these are overlapping experiments, not independent extra observations. No new CFB prop model or selector was admitted. All MATCHUP_Q_<family> flags default OFF; no shared hook, live process, injury gate or leg-floor policy was changed.','',
    'The audit has 124 rows across basic, advanced and super-advanced inputs. Newly acquired public ESPN-processed PBP covers 2023–2026; fixed two-day lead GFS forecasts add outdoor context. Player rate×exposure, pregame runner archetype defense, result-based Elo×role, both-team pace, competitive game-clock tempo, rush/pass efficiency and success, sacks/explosives, parsed depth/direction, raw-event havoc, red-zone opportunity and historical QB passing-removal proxies are now testable. Proxies do not establish charted coverage, routes, on/off snaps, confirmed availability or coaching intent.','',
    'The real rushing cohort is the existing retrospective 165 contracts/32 games/3 PT dates (Sep17–19); weather narrows it to 112/23/2. No candidate passes BOTH Brier and log-loss confidence bounds against market. No real market row is even 60%+, so all three requested high-probability tiers have n=0 on that comparator. These data cannot validate 85%+ legs. Real passing/receiving posted-line cohorts remain unavailable.','',
    'Useful-but-unpromoted findings and tail warnings are listed below. Positive pseudo-line intervals compare to the retained C selected research recipe, not a certified current live incumbent. Initial fixed-prior diagnostics were preserved; final results replace those assumptions with empirical strictly earlier league pooling and unchanged cold-start hyperpriors. Earlier holds were already exposed by prior work; no fresh blind holdout is claimed. Real-line features are frozen to the earlier Monday snapshot, strictly before every retained quote; game-date-only initial diagnostics are superseded. All CIs are nominal exploratory 5,000-draw paired whole-game intervals, unadjusted for multiple comparisons.','',
    '## Real posted rushing increments over market','',
    '| Item | n rows/games/PT dates | Brier gain95%CI | LL gain95%CI | ECE More/Less before→after | Hit by tier before→after (n/hit/mean p) | Decision |','|---|---|---|---|---|---|---|']
    for k,v in real:summary.append('| '+' | '.join([k,f'{v["n"]}/{v["games"]}/{v["dates"]}',gain(v['brier_gain']),gain(v['ll_gain']),ece(v),tiers(v),'FAIL both-loss gate; OFF'])+' |')
    summary += ['', '## Useful research-only results and selection checks','', '| Item | n/games/dates | Brier gain95%CI | LL gain95%CI | More top20 hit before→after / gain CI | Less top20 hit before→after / gain CI | Decision |','|---|---|---|---|---|---|---|']
    useful=[(k,v) for k,v in results.items() if k.endswith('2026/pseudo') and v['loss_pass']]
    for k,v in useful:
        ts=[]
        for side in ['More','Less']:
            z=v[side]['top20'];ts.append(f'{pct(z["before"])}→{pct(z["after"])} [{pct(z["gain_ci"][0])},{pct(z["gain_ci"][1])}]')
        summary.append('| '+' | '.join([k,f'{v["n"]}/{v["games"]}/{v["dates"]}',gain(v['brier_gain']),gain(v['ll_gain']),*ts,'Unpromoted: pseudo comparator / parity / selection'])+' |')
    summary += ['', '## All chronological OOS cohorts and both sides by tier','', 'Tier syntax is n / realized hit (mean forecast); before and after cohorts are re-binned independently. Pseudo lines are floor(prior mean)+0.5, participation-conditioned, so high/low probabilities can reflect backup role and prior-line mismatch. Top20 uses unique retained contracts per PT date with game-cluster ratio intervals; multiple strikes of the same player are not an executable multi-leg selector. Current shared-list eligible pools are unavailable. Real_GLM rows compare market-plus-fixed-small-feature-offset against the old research GLM; large gains there are chiefly market anchoring, not newly discovered incremental edge.','',
    '| Item | n rows/games/PT dates | Brier gain95%CI | LL gain95%CI | ECE More/Less before→after | Hit by tier before→after (n/hit/mean p) | Decision |','|---|---|---|---|---|---|---|']
    for k,v in results.items():summary.append('| '+' | '.join([k,f'{v["n"]}/{v["games"]}/{v["dates"]}',gain(v['brier_gain']),gain(v['ll_gain']),ece(v),tiers(v),'OFF; research comparator' if '/pseudo' in k else 'OFF; real diagnostic'])+' |')
    warning=results['player_rush_yds/PBP_ALL/2026/pseudo']['More']['tiers']
    before=warning['before']['85+'];after=warning['after']['85+']
    summary.insert(8,f'CFB research rushing More has the same kind of high-tail warning the owner identified elsewhere: the old 85%+ tier has n={before["n"]}, mean forecast {pct(before["mean"])}, and actual hit {pct(before["hit"])}. The final play-by-play bundle re-bins that tier to n={after["n"]}, mean {pct(after["mean"])}, hit {pct(after["hit"])}. This is pseudo-line, participation-conditioned evidence; it neither establishes an 85% true hit rate nor authorizes those legs.')
    summary += ['', '## Methods, validation and limits','',
    'Features are emitted before updating any outcome from that PT date. Rate priors pool earlier league data (42-day decay) with explicit cold-start assumptions; team/player rates shrink toward that pool. Weekly residual ridge uses earlier Monday cutoff, alpha 100, StandardScaler fit on train only,180-day recency weights and ±0.5 logit correction cap. Actual-market diagnostic applies a fixed 0.1 correction scale; no real-sample weight was optimized. Primary fits use minimum 200 earlier rows; both sides reuse the same outcomes and game clusters. Forecast availability is fixed-lead valid minus48h, checked before real quote and target PT date; observed weather is never a fallback.','',
    'All new feature families are offline builds; setting a flag does not bypass admission or create a live hook. Loss confidence bounds must both improve against the current live incumbent, selector top-N lower bounds cannot be negative, and as-of serving parity must be demonstrated. Neither pseudo gains nor 20 tier hits can waive those requirements. No feature was promoted, no LIVE_FROM change was needed, no existing list was regenerated, and no orders/bets/authenticated venue calls/paid API calls occurred.','',
    'Mutation tests change same-day/future player outcomes and scores; they prove historical feature isolation for box, PBP and specific-role builds. Other tests cover future fitting rejection, priors/decay, empirical league pooling, raw play exclusions, forecast eligibility, home-spread sign and OFF defaults. Q_LEAKAGE.json, Q_PBP_COVERAGE.json, Q_SPECIFIC_COVERAGE.json, Q_WEATHER_COVERAGE.json and forecast/prediction rows retain cutoffs and coverage. Shuffled-label and feature-ablation diagnostics are in Q_SANITY.json. Source correction/publication history remains uncertified.','',
    'Data that remains incomplete: confirmed pregame QB/injury/depth/snap/route archive; full dated transfer/coaching records; true travel/time-zone and venue-specific acclimation; crew issuance; real high-tail ladders and current-issued forecast/native-ID bridge. A result-based Elo is not SP+ or FPI. Parsed directions/air yards are sparse; passing-removal is not snap-confirmed pulling; city-grid weather/elevation are proxies. Collection budget and source links: Q_DATA_GAPS.md.','',
    '## Test receipts','',
    '- Start: 1803 passed,1 skipped, 58 subtests (112.92s).',
    '- Own: '+(OUT/'Q_TESTS_OWN.log').read_text().strip().splitlines()[-1],
    '- Final full suite: '+(OUT/'Q_TESTS_END.log').read_text().strip().splitlines()[-1],
    '- Required full-suite tests may regenerate shared iteration reports; this wave did not manually restore or edit those reports. Concurrent preexisting working-tree changes were retained; none attributed to this wave without evidence.',
    '', 'No shared hook is requested. Q_SHARED_HOOK.diff is empty intentionally. No commit/push. Finished before 01:30 PT Oct31; incomplete data work is explicitly listed above.']
    (OUT/'Q_SUMMARY.md').write_text('\n'.join(summary)+'\n')
    # Emit one append per shared file; markers make rerunning this report idempotent.
    marker='2026-10-30 — CFB matchup Wave Q final empirical-prior audit'
    negative=[marker+f': NO PROMOTION; {len(groups)} families ×3 yard markets; {len(real)} real-market candidate cohorts; all fail joint loss gates; initial fixed-prior exploratory diagnostics superseded.']
    for k,v in real:
        negative.append(f'{marker} / {k}: n/games/PTdates={v["n"]}/{v["games"]}/{v["dates"]}; Brier gain {gain(v["brier_gain"])}; LL gain {gain(v["ll_gain"])}; ECE {ece(v)}. NO PROMOTION, flag OFF; no current live CFB comparator, no real85%+ cohort.')
    for path,text in [(ROOT/'research/NEGATIVE_RESULTS.md','\n'.join(negative)),(ROOT/'data/iteration/CHANGELOG.md',marker+f': NO PROMOTION.124-row audit; {len(groups)} granular candidate families ×3 yard markets; public2023–26 PBP and fixed48h forecast caches; all real-market joint gates fail (165/32/3;weather112/23/2). Strict PT-date weekly fits,5000 game bootstrap, both-side tiers/deciles/top20,14 own tests. All MATCHUP_Q_* default OFF; incumbent/list/guard unchanged. Full numbers research/loop_runs/matchup_2026-10-30/Q_SUMMARY.md.')]:
        if marker not in path.read_text():
            with path.open('a') as f:f.write('\n'+text+'\n')
    owned=[p for p in OUT.glob('Q_*') if p.is_file()]
    owned+=list((ROOT/'engine/matchup').glob('cfb_*.py'))+list((ROOT/'scripts').glob('matchup_q_*.py'))+[ROOT/'tests/test_matchup_q_granular.py',ROOT/'research/NEGATIVE_RESULTS.md',ROOT/'data/iteration/CHANGELOG.md']
    owned+=list((ROOT/'data/raw/matchup_q').rglob('*'));owned=[p for p in owned if p.is_file()]
    (OUT/'Q_FILES_CHANGED.txt').write_text('\n'.join(sorted(set(str(p.relative_to(ROOT)) for p in owned)|{'research/loop_runs/matchup_2026-10-30/Q_FILES_CHANGED.txt'}))+'\n')
    print(f'Q CFB: 124 audit rows; {len(groups)} candidate families ×3 markets; all real-market gates failed; no promotion. All flags OFF. Own tests in Q_TESTS_OWN.log; full suite Q_TESTS_END.log. Missing prospective 85%+ lines, served forecasts and lineup/news archives. Reports: research/loop_runs/matchup_2026-10-30/Q_SUMMARY.md')
if __name__=='__main__':main()
