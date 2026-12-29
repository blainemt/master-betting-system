"""Render the audit from saved metrics; do not change models or source data."""
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
import gzip,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import numpy as np
from models.sport_priors.validation import metrics
OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[1]

def read(name):return json.loads((OUT/name).read_text())
def f(x):return '—' if x is None else f'{x:.4f}'
def pct(x):return '—' if x is None else f'{x:.1%}'
def ci(x):return '—' if not x else f'[{x[0]:.4f}, {x[1]:.4f}]'
def table(headers,rows):
 return ['| '+' | '.join(headers)+' |','|'+'|'.join('---' for _ in headers)+'|']+['| '+' | '.join(map(str,r))+' |' for r in rows]

def run():
 data={s:read(s+'_results.json') for s in ('nhl','nfl','cfb')}
 graded=read('graded_results.json');replay=read('replay_results.json');current=read('current_comparison.json')
 prices=read('dk_results.json');candidates=read('candidate_summary.json');games=read('game_results.json')
 lines=['# NHL / NFL / CFB model audit — November 2, 2026','',
  f"Generated {datetime.now(ZoneInfo('America/Los_Angeles')).isoformat()}.",'',
  '**Decision: no new model is certified for betting.** The new hierarchical player models improve a documented recent-average baseline, but lose to the current saved v2 models on matched 2025 fixed-line tests. Exact-line graded replay improves NHL and does not improve NFL. No evaluated market establishes a dependable positive return after costs. Zero candidate flags is the correct result of these checks. There is no reliable-win guarantee.','',
  'Implemented an independent research package at `models/sport_priors/`, a read-only `scripts/sport_candidates.py`, frozen 2023-train / 2024-calibration artifacts, all requested available player markets, team-score models, and dated slate exports. Existing production distributions were retained. NBA model code was outside this run’s changes.','',
  '**What the current code actually does.**','',
  '- NHL v1 (`models/nhl.py`) resets to current-season last-10 SOG and a fixed 1.5576 prior with weight 10. Newer `models/v2/nhl/core.py` and `v3_features.py` retain cross-season windows, TOI, PP/ES/SH exposure and position rate shrinkage. They are not all using only six games. However, the daily writer emits only shots and points, assumes positive TOI, uses roster membership rather than a confirmed lineup, and defaults an unknown opposing goalie to a pooled save prior. Training’s explicit starter marker is not itself a timestamped pregame confirmation. Missing split-TOI handling already has a separate repair policy; this run did not change it.',
  '- NFL v1 retains up to 365 days; v2/v3 use prior same-team history, prior snaps, route proxies and opportunity chains. Both the feature builder and daily writer exclude players with fewer than three same-team games, and QBs with prior attempts below the gate. Transfers and rookies can therefore disappear. Current injury/weather context is often explanatory, not in the selected predictor columns. Prior weather or observed final weather is not a forecast known before kickoff. No independent anytime-TD market is in the saved five-market NFL daily model.',
  '- CFB already has a research-only model with role pseudo-games, lagged form, opportunity proxies and a three-appearance eligibility gate. It lacks true snaps, reliable transfer/active/QB-announcement coverage and timestamp-certified historical prop prices. Receiving categories sometimes lack targets and positions are category proxies. Existing CFB game archives explicitly mark historical quote issue time uncertified. The original usable player panel stopped October 24; this run captured 34 completed public ESPN summaries and extends it through October 31. This is captured FBS scoreboard coverage, not a claim of every college game.',
  '- NHL/NFL shared game-model runtime retires the old SBR-trained NHL game artifacts. They were not loaded or re-enabled. New team-score research uses official cached boxscores and nflverse/ESPN histories.','',
  '**Data coverage. Counts below are player-games, including low-volume participants.**','']
 lines+=table(['Sport','Player-games','Games in source panel','Latest played date','Missing measured exposure'],[
  [s.upper(),v['coverage']['player_games'],v['coverage']['games'],v['coverage']['to_date'],v['coverage']['exposure_missing']] for s,v in data.items()])
 lines+=['','Game counts include future schedule entries for football; latest played date comes from usable player outcomes. NFL has 977 historical records without matched snaps; these are marked missing rather than silently treated as zero. CFB exposure is explicitly a team-play proxy, not measured player snaps.','',
  '**New hierarchy and settlement.** For each player, career history before last season shrinks toward a position archetype; last season shrinks toward that career estimate; current-season per-exposure rate shrinks toward last season. Fixed equivalent-game strengths (career, last-season, current-rate prior) are NHL (12,10,6), NFL (6,6,4), CFB (4,4,3). Recent five-game exposure shrinks toward prior-season/career/role exposure. NFL separately projects snap share and team plays. A mover retains individual rate history. A player with no history gets an explicit role prior and is withheld from flags. These are position archetypes, not individually scouted draft/college talent priors.','',
  'NHL exposure is TOI, including an explicitly marked starter population for saves. NFL exposure is offensive snaps; receiving/rushing/TD support includes eligible RB/WR/TE/QB/FB populations as available. Anytime TD is the binary scoring event from rushing, receiving, special-teams, defensive or recovery TD fields, excluding passing TD credit to the quarterback. College exposure uses team plays; boxscore inclusion still creates a conditional-on-participation population. Opponent-position outcome rates receive strong shrinkage. Injury and lineup evidence gates participation; teammate injury effects and weather effects have not been causally validated and do not receive invented probability adjustments.','',
  'Counts use a training-only dispersion model. Yard distributions use signed empirical residuals, retaining negative rushing yards. A positive-slope market CDF transform is fitted only on 2024; it preserves monotonicity across thresholds and over/under/push mass. Kalshi N+ maps to N−0.5, so 2+ means X≥2. Dabble integer lines expose an explicit push/void mass and require entry repricing.','',
  '**Historical evaluation.** Hyperparameters are fixed in source. Distribution estimation uses seasons through 2023; CDF calibration uses 2024; 2025 is held out and 2026 is a subsequent test. Every player/team feature uses strictly earlier dates, with whole-date updates. Thresholds are the documented fixed lines in `data.py`, including NHL SOG 1+ through 4+. No price features enter these independent player models. Baseline below means the explicit recent-average baseline in `core.py`, with its own training residuals/dispersion and no CDF calibration; it is not the current v2 model.','']
 rows=[]
 for sport,dr in data.items():
  for market,r in dr['markets'].items():
   a=r['tests']['2025'];b=r['tests']['2026']
   rows.append([sport.upper(),market,a['after']['n'],f(a['baseline']['logloss']),f(a['after']['logloss']),f(b['baseline']['logloss']),f(b['after']['logloss']),f(b['after']['brier']),pct(b['after']['ece'])])
 lines+=table(['Sport','Market','2025 threshold rows','2025 baseline LL','2025 new LL','2026 baseline LL','2026 new LL','2026 new Brier','2026 ECE'],rows)
 lines+=['','LL and Brier are lower-is-better. Threshold rows multiply player-games by the fixed line count; they are not independent bets. Many football rows are backups or low-volume players. These favorable population scores cannot establish an edge on the actively quoted player subset. Date/game-cluster comparisons, early-season (<7 appearances), separate sides, raw-before-CDF scores and every bucket are in the per-sport results JSON.','',
  '**The stronger comparison: current v2 versus new model, identical 2025 players/outcomes/fixed lines.**','']
 lines+=table(['Sport','Market','Matched threshold rows','Current v2 LL','New LL','Current Brier','New Brier','Current−new LL 95% game-cluster interval'],[
  [r['sport'].upper(),r['market'],r['current']['n'],f(r['current']['logloss']),f(r['candidate']['logloss']),f(r['current']['brier']),f(r['candidate']['brier']),ci(r['paired']['game_cluster_95'])] for r in current])
 lines+=['','The new model loses every available matched current-model comparison. The hierarchy is useful for filling coverage gaps and studying small samples, but is not a justified production replacement. Existing saved v2 holdout probabilities were read, not refitted. CFB saved research predictions use different pseudo-lines; no apples-to-apples CFB v2 superiority is claimed.','',
  '**All graded stores were inventoried, with provenance exclusions.**','',
  f"Inventoried graded/non-null-result entries: `{json.dumps(graded['inventory'],sort_keys=True)}`. Retained {graded['unique_model_rows']} unique model-probability contracts across picks, locked forecasts and lists. Exclusions: `{json.dumps(graded['excluded'],sort_keys=True)}`. Missing/non-model probabilities, copied market probabilities, known blends, post-start/missing timing, pushes and duplicate list versions do not become validation observations. Older records without provenance metadata are classified from their explicit model_prob field; provenance cannot be reconstructed beyond that. Dedupe includes venue; uncertainty must cluster by event because outcomes remain shared.",'',
  'A separate prequential correction of actually issued raw model probabilities uses only grades timestamped before each UTC issue day. It includes burn-in rows with identity correction. These numbers describe issued probabilities, not an issuance of the new model:','']
 lines+=table(['Sport','N','Issued LL','Prequential LL','Issued Brier','Prequential Brier','Issued ECE','Prequential ECE'],[
  [s.upper(),r['before']['n'],f(r['before'].get('logloss')),f(r['after'].get('logloss')),f(r['before'].get('brier')),f(r['after'].get('brier')),pct(r['before'].get('ece')),pct(r['after'].get('ece'))] for s,r in graded['sport_summary'].items()])
 lines+=['',f"The frozen hierarchical policy can replay {replay['n']} of these exact historical prop contracts by player/date/line. Exclusions: `{json.dumps(replay['unmatched'],sort_keys=True)}`. This replay was not issued live; it is an out-of-sample retrospective comparison. It conditions on a matching played boxscore and excludes grade/outcome disagreement.",'']
 lines+=table(['Sport','Market','Side','N','Issued LL','New LL','Issued mean p','New mean p','Hit rate'],[
  [r['sport'].upper(),r['market'],r['side'],r['before']['n'],f(r['before']['logloss']),f(r['after']['logloss']),pct(r['before']['predicted']),pct(r['after']['predicted']),pct(r['after']['observed'])] for r in replay['summary']])
 lines+=['','NFL Under overconfidence remains visible: receptions Unders were about 68.5% predicted versus 56.2% realized on the matched set; the new replay reduces the mean toward 58.6%, but rush-yard and pass-yard comparisons deteriorate. NHL SOG Unders similarly had about 66.0% issued mean probability versus 59.1% realized; the new estimate is about 59.9%. These are sample averages, not proven edges. Complete market × side × probability-bucket tables are in [CALIBRATION.md](research/codex_allsports_2026-11-02/CALIBRATION.md).','',
  '**Recorded prices and costs. These are hypothetical equal-unit paper returns, not fills.** Kalshi uses the recorded ask (or explicitly stored venue-implied ask when old venue_price is American), plus the general taker formula 0.07×C×P×(1−P), conservatively rounded up to a cent for one contract. Series multipliers, fill-level fee receipts and order-book depth are unavailable, so this is an assumption rather than an execution certificate. The July 7 schedule permits centicent rounding; smaller rounding alone cannot certify edge. No settlement fee is added. [Official Kalshi schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf).','',
  'DraftKings uses recorded American odds with vig already in break-even, with no invented extra commission. Forecast best-book prices retain an unknown-book label. Dabble is an entry product: a standard independent two-pick 3× entry has symmetric reference break-even 57.735%; shields, boosts, same-game adjustments and integer voids require the actual entry payout. A Dabble leg does not have a standalone realized ROI.','']
 cal_prices=[p for p in replay['prices'] if p['venue_assumption'].startswith('Kalshi')]
 lines+=table(['Sport','Market','Side','N / games','Hit rate','Mean cost','Mean net $ / $1 contract','95% game-cluster interval','p>cost N','p>cost net $'],[
  [p['sport'].upper(),p['market'],p['side'],f"{p['n']} / {p['games']}",pct(p['hit']),f(p['break_even']),f(p['mean_pnl']),ci(p['game_cluster_95']),p['positive_edge_n'],f(p.get('positive_edge_mean_pnl'))] for p in cal_prices])
 lines+=['',f"DraftKings exact-player/side/line quotes captured no more than 15 minutes before original issue: {prices['n']} matches; exclusions `{json.dumps(prices['exclusions'],sort_keys=True)}`. Price pairing is specific to DraftKings rather than inferred from a best-book field.",'']
 lines+=table(['Sport','Market','Side','N / games','Mean quoted BE','Realized unit return','95% interval','p>cost N','p>cost return'],[
  [p['sport'].upper(),p['market'],p['side'],f"{p['n']} / {p['games']}",pct(p['break_even']),f(p['realized_return']),ci(p['game_cluster_95']),p['positive_edge_n'],f(p.get('positive_edge_return'))] for p in prices['summary']])
 dp=[p for p in replay['prices'] if p['venue_assumption'].startswith('Dabble')]
 lines+=['','Dabble recorded-line replay (standard-entry reference only):','']
 lines+=table(['Sport','Market','Side','N','New mean p','Hit rate','Hit − 57.735% reference'],[
  [p['sport'].upper(),p['market'],p['side'],p['n'],pct(p['predicted']),pct(p['hit']),pct(p['hit']-p['break_even'])] for p in dp])
 lines+=['','Tiny positive samples are not certification. No venue/market/line/bucket combination satisfies a predeclared independent priced-edge certificate with adequate sample size. No synthetic probabilities or missing prices are substituted for recorded asks. NFL anytime TD and NHL saves have no matched own-model issued-price validation here. No model-source graded CFB contracts were available.','',
  '**Game lines.** New ridge score models use lagged hierarchical team scoring/allowance history; residual CDF calibration also ends in 2024. NFL/CFB archived spreads/totals are descriptive closing-line benchmarks with uncertified capture time. NHL uses fixed margin 0 / total 6 in the historical research test, not a posted-market edge test.','']
 grows=[]
 for sport,rs in games['results'].items():
  for market,r in rs.items():
   for season,t in r.get('tests',{}).items():
    grows.append([sport.upper(),market,season,t['after']['n'],f(t['before']['logloss']),f(t['after']['logloss']),f(t['after']['brier'])])
 lines+=table(['Sport','Score target','Season','N (pushes excluded)','Raw LL','Calibrated LL','Brier'],grows)
 lines+=['','These results do not beat a certified market benchmark. NFL/CFB losses around or above 0.693 are not a reason to claim spread/total edge. Uncertified historical line timing and missing forecast-weather archives prevent admission.','',
  '**Readiness and trust.**','']
 lines+=table(['Sport / markets','What the evidence supports','Betting admission'],[
  ['NHL shots, points','Substantial conditional-on-playing calibration evidence; new model weaker than current v2; exact-line NHL replay improves old issued probabilities','Withhold new flags; retain current v2'],
  ['NHL goals, assists','New explicit distributions and historical calibration; very small exact-price/issued evidence','Research only'],
  ['NHL saves','Starter-conditional history and projected TOI; only hundreds of live starter games; requires confirmed goalie','Research only'],
  ['NFL rush/rec/pass yards, receptions','Hierarchical/snap projections exist; no aggregate exact-line improvement; new model weaker than current v2','Research only'],
  ['NFL anytime TD','Explicit scoring-event prior and calibration; returns/recoveries included; no independent quoted validation','Research only'],
  ['CFB player props','Independent holdout improvement versus simple role baseline; snap, current active/QB and price-history gaps','Research only'],
  ['NHL/NFL/CFB spreads/totals','Daily research score distributions; no certified advantage after costs','Research only']])
 lines+=['','The generator tests exact offered line and probability bucket separately in 2025 and 2026: ≥200 observations, ≥30 games, and a game-cluster calibration-error interval wholly inside ±5 percentage points. A separate certificate needs positive net-return lower confidence bound, adequate independent priced evidence, matching policy and timestamp certification. Fresh quotes, known injury status, affirmative participation, confirmed goalies for saves and the opposing goalie for skater scoring, and forecast context for football are additional gates. A nominally calibrated probability alone cannot create a flag.','',
  'NHL public roster refresh attempts returned HTTP 403; cached 2026 season rosters are used with explicit unconfirmed-participation status. No access restriction was bypassed. NFL weekly roster ACT status is not game-day confirmation. A captured NWS Baltimore forecast for Thursday night indicates light rain likely, about 59°F and wind 1–6 mph; it is context, not a validated probability multiplier. Recheck near kickoff. [NWS forecast](https://forecast.weather.gov/MapClick.php?lat=39.278&lon=-76.622). JAC@BAL Thursday November 5 is confirmed by the [NFL schedule](https://www.nfl.com/schedules/2026/by-team/jacksonville-jaguars).','',
  '**Dated research exports.** Recorded offers are Dabble rows where available; most Kalshi N+ rows are hypothetical contracts with ask=null because no recorded player contract was found. An absent offer never gets a synthetic price. Counts below are probability rows, not independent recommendations. Full JSONs remain locally available; gzip versions are included in the commit.','']
 lines+=table(['Sport','PT slate date','Scheduled games','Player probability rows','Recorded offer rows','Game probabilities','Flagged'],[
  [r['sport'].upper(),r['date'],r['games'],r['probabilities'],r['recorded_offers'],r['game_probabilities'],r['flagged']] for r in candidates])
 lines+=['','Run from the repository root:','', '```bash',
  'python3 scripts/sport_candidates.py --sport nhl --date 2026-11-03',
  'python3 scripts/sport_candidates.py --sport nfl --date 2026-11-05',
  'python3 scripts/sport_candidates.py --sport cfb --date 2026-11-07',
  '```','',
  'The generator reads databases in mode=ro, writes only under research/, and has no order-placement or service-control path. Optional `--input offers.json` accepts an array with name, market, venue, side, line (Dabble) or threshold (Kalshi N+), start_utc, captured_at, ask and an exact pid/team/opp/pos for unmatched rookies. A missing proof still abstains. The existing app was not wired to a weaker policy.','',
  '**Validation and reproducibility.** The focused model/settlement tests and existing NHL split-TOI, NFL v4 and CFB regressions pass: 50 tests. Cases cover same-date contamination, carryover priors, snap projection, rookies, negative yards, monotone CDFs, integer pushes, N+ semantics, fees, name collisions and missing proof. See `tests/test_sport_priors.py` and the research results JSONs. Public source bodies have SHA256 receipts; `audit_manifest.json` records this run’s inputs/artifacts and shared-workspace protection audit.','',
  'Reproduce the analysis using `python3 research/codex_allsports_2026-11-02/run.py`. It uses already-captured public sources by default. Heavy feature/OOS intermediates are generated locally and intentionally not committed. Calibration artifacts, validation rows, exact-line graded replay, metric tables and compressed dated exports are committed. `run.py --refresh-public` performs only the explicit public GET capture steps, retaining cached successes and failures.','',
  'This run writes its new package, test, candidate entry point, report and research folder only. It does not push, place bets, restart :8787/recorder, alter NBA model code, or write real-bet or list files. The workspace is shared and operational sources continue to change. The protection audit records concurrent list-file differences without restoring or overwriting them; it is not a claim that the entire running workspace stayed byte-identical.','',
  'To reach betting readiness, the remaining evidence is forward calibration at actual offered lines, fresh lineup/goalie/roster and weather evidence, entry-specific Dabble payouts, and adequate timestamp-certified profitable price samples. Additional model complexity cannot replace that missing evidence.','']
 samples=read('sample_size_summary.json')
 lines+=['**Per-player sample audit for the generated slates.** [SAMPLE_SIZES.csv](research/codex_allsports_2026-11-02/SAMPLE_SIZES.csv) exports each player/market identity, current-season count, last-season count, full retained history count, cold-start status and projected TOI/snaps or college exposure proxy. These are unique player-markets, so players with multiple markets appear more than once.','']
 lines+=table(['Sport','Player-markets','Current season ≤6 games','Last-season history available','No individual history'],[[s.upper(),r['player_markets'],r['current_at_most_six'],r['last_season_available'],r['cold_start']] for s,r in samples.items()])
 lines+=['']
 (ROOT/'REPORT.md').write_text('\n'.join(lines))
 # Dedicated full probability-bucket detail for both historical and graded tests.
 detail=['# Calibration detail','', 'N is threshold observations, not independent games. Empty buckets are retained in JSON.','']
 for sport,dr in data.items():
  for market,r in dr['markets'].items():
   for season,t in r['tests'].items():
    for side in ('over','under'):
     detail += [f'**{sport.upper()} {market} — season {season} — {side}**','']
     detail += table(['Bucket','N','Mean p','Observed'],[[b['bucket'],b['n'],pct(b['predicted']),pct(b['observed'])] for b in t[side]['buckets'] if b['n']])
     detail += ['']
 for r in replay['summary']:
  detail += [f"**Exact-line graded replay: {r['sport'].upper()} {r['market']} {r['side']}**",'']
  for label in ('before','after'):
   detail += [label,'']+table(['Bucket','N','Mean p','Observed'],[[b['bucket'],b['n'],pct(b['predicted']),pct(b['observed'])] for b in r[label]['buckets'] if b['n']])+['']
 (OUT/'CALIBRATION.md').write_text('\n'.join(detail))
 print('wrote REPORT.md and CALIBRATION.md')

if __name__=='__main__':run()
