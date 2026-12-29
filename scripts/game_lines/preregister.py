"""Writes definitions only; does not read game_results or calculate any statistic."""
import csv,json,pathlib,hashlib
P=pathlib.Path('research/edge_lab');tests=[]
def add(family,sport,rule,market,pick,eligibility='actual closing prices + pregame features'):
 tests.append({'id':f'G{len(tests)+1:03d}','family':family,'sport':sport,'rule':rule,'market':market,'pick':pick,'eligibility':eligibility})
for s in ['NBA','NHL','NFL']:
 for rule in (['home b2b and away >=2 days rest','away b2b and home >=2 days rest','away crosses >=2 timezones eastward after <=2 days'] if s!='NFL' else ['home <=5 days rest and away >=6','away <=5 days rest and home >=6','one team >=12 days rest and opponent <=8']):
  for m,p in [('spread','better-rested team; eastward-travel rule pick home'),('total','under'),('total','over')]:add('rest/travel',s,rule,m,p)
for rule in ['home backup; away primary','away backup; home primary']:
 for m,p in [('spread','fade backup team'),('total','over')]:add('backup goalies','NHL',rule,m,p,'pregame verified starters + prior-season primary + actual close')
for p in ['over','under']:add('backup goalies','NHL','both backups','total',p,'pregame verified starters + prior-season primary + actual close')
for s in ['NFL','NBA']:
 for rank in ['top quartile','bottom quartile']:
  for p in ['over','under']:add('referee',s,f'crew chief prior-season shrunk scoring residual {rank}','total',p,'historical pregame crew assignment; earlier-season fit; actual prices')
for s in ['NBA','NFL','NHL']:
 for cut in [0.75,1.5]:
  for p in ['over','under']:add('pace mismatch',s,f'absolute prior-season standardized team pace difference >= {cut}','total',p)
for s in ['NBA','NFL','NHL']:
 for n in ([2,4] if s=='NFL' else [5,10]):
  add('early staleness',s,f'both teams within first {n} regular-season games; prior-rating spread gap >= sport threshold','spread','team favored more by frozen prior ratings')
  add('early staleness',s,f'both teams within first {n} regular-season games; prior-rating total gap >= sport threshold','total','over if prior-rating total higher, under otherwise')
for k in [3,7]:
 for d in [-0.5,0,0.5]:
  for p in ['favorite','underdog']:add('NFL spread key','NFL',f'absolute home spread = {k+d:g} (key {k}, offset {d:+g})','spread',p)
for k in [41,44,47]:
 for p in ['over','under']:add('NFL total key','NFL',f'total exactly {k}','total',p)
for rule,p in [('outdoors and wind >=15 mph','under'),('outdoors and wind >=20 mph','under'),('outdoors and temperature <=32 F','under'),('outdoors and temperature <=20 F','under'),('visiting dome-home team outdoors <=32 F','under'),('outdoors and wind >=15 mph','over')]:add('weather','NFL',rule,'total',p,'pregame weather observations/forecasts; actual close; final reported weather is retrospective diagnostic only')
for s in ['NBA','NFL','NHL']:
 for m in ['spread','total']:
  for level in ['moderate','large']:
   for p in ['follow','fade']:add('line moves',s,f'{level} open-to-close {m} move at same source','spread' if m=='spread' else 'total',p+' move at closing quote')
for s in ['NBA','NFL','NHL']:
 for bucket in ['[1.01,1.50)','[1.50,2.00)','[2.00,3.00)','[3.00,10.00]']:
  for venue in ['home','away']:add('favorite-longshot',s,f'{venue} decimal moneyline in {bucket}','moneyline',venue)
for s in ['NBA','NFL','NHL']:
 for rule,p in [('home underdog','home'),('road favorite','away')]:add('home dog/road favorite',s,rule,'spread',p)
for rule,p in [('total exactly 5.5','over'),('total exactly 6.5','under')]:add('empty net threshold','NHL',rule,'total',p)
for p in ['home','under']:add('altitude second night','NBA','away b2b at DEN or UTA','spread' if p=='home' else 'total',p)
for p in ['over','under']:add('division rematch','NFL','same-division teams; second scheduled meeting this season','total',p)
for p in ['home','under']:add('east early tip','NBA','away travels >=2 timezones east; venue-local tip before 15:00','spread' if p=='home' else 'total',p)
for half,p in [('1H','under'),('2H','over')]:
 add('bench side','NBA',f'{half} bench-side profile predicts requested direction','h1_total' if half=='1H' else 'h2_total',p,'verified bench mapping + orientation observed before decision + genuine historical half lines; currently untestable')
 add('bench proxy','NBA',f'{half} arena-orientation allocation; half proxy = full-game total / 2','h1_total' if half=='1H' else 'h2_total',p,'proxy + assumed price; report only; never survivor; 1H pregame orientation unavailable')
for s in ['NBA','NFL','NHL']:
 for model in ['offset XGBoost','offset logistic','residual ridge']:
  for edge in [0.03,0.05]:add('market anchored model',s,f'{model}; abs(p_model-p_market) >= {edge:.2f}','moneyline','side with largest positive probability edge; home tie-break')
assert len(tests)==173,len(tests)
(P/'game_tests.json').write_text(json.dumps(tests,indent=2)+'\n')
with (P/'game_tests.csv').open('w') as f:
 w=csv.DictWriter(f,fieldnames=tests[0]);w.writeheader();w.writerows(tests)
text='''# Game lines round 1: frozen preregistration

Status: PHASE 1, awaiting orchestrator commit. No outcome-versus-line calculation may run until this file AND game_tests.json are committed. The orchestrator records the commit ID; this worker cannot write .git. No testing runner is supplied or executed. Data ingestion may store scores; it must not calculate covers, hits, profit, ROI, model metrics, or any result versus a line before that commit.

## Scope, prior exposure, and timing

173 fixed tests, G001–G173, exhaustively listed below and in game_tests.json/CSV. No extra thresholds, arena-specific tests, seasons, feature variants, or discretionary subgroups may be added to this round. Missing/ineligible tests remain in the family with p=1; never silently shrink the denominator. NBA/NHL seasons use starting year; NFL uses nflverse season. Regular season only, using independently verified game type; unknown type is excluded. Use all available verified earlier seasons, with at least three earlier seasons before the first test season. Latest source season is partial where the coverage report says so. NFL/NBA/NHL in-season games after the acquisition cutoff are excluded.

Read research/bench_side/PROTOCOL.md and RESULTS.md as required background. Those earlier scoring analyses and their 2022–23/2023–24 results are already exposed; they are not fresh evidence for this round. No old p-values enter this family. Bench-profile variants are exploratory extensions with explicit prior exposure; bench proxy rows are never eligible survivors. Physical left/right is not a verified bench label. Exposed seasons must be disclosed in future reports, and a survivor must independently satisfy the 2025+ condition. No current outcome-based statistics were computed in Phase 1.

All fits, ranks, roster/goalie primary classifications, imputations, standardization, encodings, calibration and hyperparameter choices use seasons STRICTLY before test season, expanding walk-forward. No within-test-season outcome updates, no random train/test split. Same-season schedule facts (rest, scheduled game count, travel, start time, rematch) may be used only if known before the decision. Injury, starting goalie, referee and weather features need historical pregame timestamps. Retrospective actual starters/final weather can be analyzed only as labeled report-only diagnostics, never survivors. A field found retrospectively does not establish pregame availability.

Primary inference pools all eligible walk-forward test seasons. Report season-by-season and the entirely separate start-season >=2025 subset (NBA/NHL 2025–26 onward, NFL 2025 onward), with N and data cutoff. Also show calendar-date >=2025 descriptively to remove ambiguity, without extra hypothesis tests. Do not tune on either subset. If no 2025+ bets, survival condition fails; no substitution of 2024–25 season. Report partial 2026 seasons separately.

## Quotes, prices, bets and settlement

Primary metric: flat one-unit-risk net ROI at the source's actual closing price, profit / all units staked, including pushed stakes in denominator. American price a returns a/100 net on a win if positive, otherwise 100/abs(a); loss -1, push 0. Use actual source settlement: full-game markets include OT/shootout only where the source's convention is documented; ambiguous convention is excluded from primary. NFL tie moneylines void only if documented, otherwise exclude ties. Half markets must document OT inclusion for 2H; do not infer from regulation scoring. Never substitute final score for missing half score.

Only explicit source close labels or independently validated last pre-start quote qualify as close. nflfastR NEWS explicitly defines the Lee Sharpe/nflverse spread_line and total_line as closing (source cited there as Pro-Football-Reference); completed-game spread/total rows therefore have is_close=1, documented_close. Quote timestamps and book identity are not supplied; disclose this limitation. Scheduled/unplayed rows are not close. nflverse moneyline closing timing remains unspecified, has is_close=0, and is excluded from primary until documented. Mirrors explicitly labeled close can be used with their provenance caveat, provided sign, event identity, regular-season type and settlement are validated independently of betting outcomes. Lines with is_open=1 are for movement features, not assumed to be close. A late/future event's API close object is not accepted as close before game completion. Do not promote current odds, postgame refreshes, 2H snapshots, stale lines, or synthetic team totals into full-game closes.

No odds shopping. For each game/market take the median observed closing line among eligible nonduplicate books; if the median is not offered, choose the closest actually posted line, tie by smaller absolute line then source/book lexical order. At that line choose the median actual offered side price (lower median if even), retaining the real quote pair and source. A sole source is its own consensus. Mirror/rehost copies of the same feed are one source; prefer original nflverse over mirror ONLY when closing status is independently validated, otherwise verified explicit-close mirror, then cache. Price selection never uses outcomes. Need both sides at the same quote for market no-vig probabilities. Record prices independently per side; partial-price rows can support a side only if its own actual price exists, but cannot supply no-vig anchors without both. No-vig = implied side probability / sum of two implied probabilities.

Missing spread/total/half prices are labeled **price_assumed -110** only in report-only analyses. Do not overwrite NULL prices or call assumed prices actual. These tests get p=1 for this round and cannot survive. Mixed actual/assumed rows are never pooled into a primary actual-price test. NHL single totals juice of unknown side stays quarantined. Full-game-total/2 half proxies stay proxy/non-survivable even if a price is printed nearby.

One wager maximum per game WITHIN each test. When two sides qualify choose largest probability edge for models, otherwise home; for equally eligible totals choose the registered direction. Do not combine all 173 strategies into an unregistered portfolio. Across tests shared games remain clustered for resampling. N is number of distinct games/bets, not quotes. Missing predictors/lines/results are exclusions with counts and reasons reported before results; no outcome-driven cleaning. Duplicate identity ambiguities and team-name/date mismatches are quarantined. Mirrored half fields currently show parsing failures; no historical half-line claim until independently decoded from raw originals without reference to results.

## Inference and survivor rule

Cluster = game, one retained wager per game per test. Use 9,999 bootstrap draws; seed **20261021**, numpy Generator(PCG64). Sort eligible games by event_key and tests by ID; use SeedSequence(20261021).spawn(173) streams, one per registered ID so exclusions do not shift streams. Resample game clusters with replacement, preserving all rows belonging to each selected game, recompute profit/units-staked. Primary one-sided H0 ROI<=0 versus ROI>0 uses a null-centered bootstrap: center game net returns by their observed mean; p=(1 + count(null bootstrap mean >= observed ROI))/10000. Record percentile 95% CI from uncentered draws. No normal approximation replaces bootstrap. Outcomes and uncertainty only after commit.

Exactly ONE Benjamini–Hochberg pass at q=0.10 on the 173 one-sided actual-closing-price ROI tests; unavailable, proxy, assumed-price, in-sample-only and fewer than 30 bets get p=1. Sort tied p-values by ID; adjusted q is monotone reverse cumulative minimum of 173*p/rank, capped at 1. No per-sport/per-season/per-model/2025-only FDR pass. Predictive log loss/Brier differences and all contextual splits are descriptive; no extra significance tests. A **survivor** requires q<=0.10 AND separately reported 2025+ actual-price ROI>0 AND total OOS N>=300 AND genuine actual closing prices and pregame features, no proxies. Also report 2025+ N explicitly; missing 2025+ fails. Survival is statistical screening, not a causal claim or an authorization to wager. No results-dependent changes to this protocol.

## Frozen feature definitions

Rest is elapsed calendar dates since each team's immediately preceding scheduled regular-season game, checked against a complete schedule; b2b =1 day. NFL short week <=5, ordinary >=6; bye >=12. Do not turn incomplete-cache gaps into byes. Timezone travel uses previous venue to current venue, IANA timezone offsets on game date (DST-aware), east positive; exclude neutral/missing venue cases for travel tests. No distance imputation. Start time is actual scheduled venue-local time known before start. Altitude set is DEN/UTA; no expanding city search. Divisional rematch means second scheduled same-division meeting, no use of first meeting's result.

Backup = starter not equal to team's most-started goalie in the preceding full season (ties smaller player ID), minimum 20 prior starts and starter on current roster before game. Both actual starts and timestamped pregame confirmation required for primary. NHL total 5.5/6.5 rules are threshold hypotheses motivated by empty-net scoring; no use of realized empty-net goals as a pregame predictor.

Referee crew score residual is prior-season game total minus source closing total; shrink mean residual toward 0 with 20-game weight (n/(n+20)), require >=10 prior games. Use chief/head referee only to avoid overlapping multiple-crew tests. Quartiles across prior-season eligible chiefs; deterministic ID tie breaks. Need prior actual crew assignment and verified prior market line; currently NBA historical crews unavailable. Prior residual calculations start only after commit.

Pace: NBA possessions/48 estimated as FGA+0.44*FTA-ORB+TOV, average both teams; NFL offensive snaps/60 regulation minutes; NHL shots on goal/60 regulation minutes. Overtime excluded where possible, otherwise no pace feature. Prior-season means standardized within sport-season across teams; mismatch absolute z difference >=0.75 or >=1.5. NHL shots are explicitly a pace proxy, not possessions. Prior pace requires >=20 NBA/NHL games or >=8 NFL games; new franchises absent => missing, not league-average fill for rule tests.

Early-season ratings use prior-season regular-season per-game margin and combined game total, shrunk to league mean with 20 NBA/NHL or 8 NFL games. Predicted home margin = home prior margin - away prior margin + fixed HFA (NBA 2, NFL 2, NHL 0.15); predicted total = average of teams' prior mean game totals. Gap thresholds: spread NBA 3, NFL 2, NHL 0.5; total NBA 5, NFL 4, NHL 0.5. For side use team whose predicted margin advantage exceeds market implied margin; total follow sign of prediction minus line. Both teams must satisfy first-N count. All ratings computed solely from earlier seasons.

Line-move magnitude moderate/large thresholds: NBA spread 1/2 points, total 2/4; NFL spread 1/2, total 2/4; NHL puck line 0.5/1, total 0.5/1. Moderate means >=first threshold AND <second; large >=second. For home handicap s, follow if s_close<s_open by backing home, otherwise away; fade opposite. For total follow upward=over/downward=under, fade opposite. Need matching source/book open and close at same full-game market with valid chronology; no comparing unrelated consensus sources. 3/7 key tests use exactly the registered handicap magnitude; 41/44/47 use exact total. Teaser-adjacent is motivation only; no unobserved teaser prices or assumed teaser payouts.

Bench: fit arena x first-half orientation total allocation with 20-game shrinkage on earlier seasons, preserving full-game expected total, from the earlier bench study's exploratory definition. Require at least 10 games per orientation per arena in earlier seasons. Trigger only if predicted half expectation is <=half line-2 points for 1H under, >=half line+2 for 2H over. 1H requires independently recorded pregame orientation; 2H requires observed halftime orientation and contemporaneous half line. Current archive half fields are quarantined; proxy line = full-game total/2 (regulation/OT mismatch disclosed), fixed -110 assumed, report only. Bench labels/arena coordinate stability remain unverified; proxy results cannot establish the bench mechanism or betting profitability. No arena-specific tests beyond the four pooled IDs.

## Frozen market-anchored model experiment

Outcome: home full-game moneyline win, ties excluded; use matching actual two-sided closing quote and documented settlement. Features identical for all three models: no-vig home-market logit; absolute/signed home handicap and total if available; home/away schedule rest and b2b; days since previous cached game only after schedule completeness validated; signed travel timezone; pregame wind/temp/roof; division flag; month; early-season schedule count; prior-season margin/pace/total ratings; prior-season referee residual; prior primary-goalie/confirmed backup flags. No scores, winners, current-season team form, realized OT, closing-result residuals, or postgame goalie/weather information. Prior-season feature construction is re-fit per fold. Encode sport separately by fitting separate models. Numeric missing values: earlier-season median plus missingness flag; categorical missing UNKNOWN; one-hot using earlier-season categories only. Standardize numeric predictors from earlier-season training moments. Sport-inapplicable features held at missing. Unavailable pregame provenance is missing for EVERY model, never backfilled postgame. Minimal market-only p_market baseline has no fitted parameters.

Market anchored XGBoost: p=sigmoid(logit(p_market)+f(X)); binary logistic loss with base_margin=market logit at train/validation/test, no duplicate intercept from base_score. max_depth=2, eta=0.03, n_estimators cap 500, min_child_weight=20, subsample=1, colsample_bytree=1, reg_lambda=10, reg_alpha=0, gamma=0, objective=binary:logistic, eval_metric=logloss, tree_method=hist, n_jobs=1, seed=20261021. Latest strictly-earlier season is inner validation, all older seasons train; early stopping patience=30. At least two fit seasons plus one validation season, >=300 training and >=100 validation games, otherwise untestable. Select best_iteration+1 exclusively by inner validation, then refit all earlier seasons with that fixed tree count. No grid search or changing features.

Offset logistic baseline: identical features, market logit fixed coefficient 1 offset, optimize binary log loss plus L2 penalty 0.5*sum(beta^2) with unpenalized intercept, deterministic LBFGS max_iter=2000 tol=1e-8. Residual ridge baseline: identical features regress (y-p_market) with ridge alpha=10, intercept unpenalized, p=clip(p_market+prediction,0.001,0.999). No tuning. Both fit all strictly-earlier seasons. Market baseline = p_market directly. Each model freezes for entire test season.

Report out-of-season mean log loss (probabilities clipped [1e-6,1-1e-6]) and Brier versus market-only, plus per-season and 2025+ descriptive differences. ROI rules use fixed |p_model-p_market| thresholds 0.03 and 0.05, bet side with positive edge; if no edge skip. Three models x two thresholds x three sports =18 registered ROI tests INCLUDED in the single BH family. No ROI test for a market-only model without a betting rule. No threshold chosen by observed profitability. Same events/features for predictive comparison; show coverage lost to absent actual prices. Model/implementation/library versions must be recorded when executed after commit.

## Registry

Eligibility in the table is additional to all general gates above. No table row grants permission to bypass missing-price, pregame availability or close verification requirements.

| ID | Family | Sport | Fixed trigger | Market | Wager | Extra eligibility |
|---|---|---|---|---|---|---|
'''
for t in tests:text+='| '+' | '.join(str(t[k]).replace('|','\\|') for k in ['id','family','sport','rule','market','pick','eligibility'])+' |\n'
text+='\nRegistry SHA256 (game_tests.json): `'+hashlib.sha256((P/'game_tests.json').read_bytes()).hexdigest()+'`. Freeze requires orchestrator commit; file hash alone is not a commit.\n'
(P/'HYPOTHESES_GAMES.md').write_text(text)
print('Wrote frozen definitions for',len(tests),'tests; no data/statistics read.')
