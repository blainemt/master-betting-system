# FBQ-619: Leak-free prior-game NCAAB PBP process aggregates + full Dec-2026 F3 join

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; formal tests=418, score=384, roi=34; B=2000 gid+ET-date clustered).

## Hypothesis & mechanics
Strictly prior-game expanding-window NCAAB team PBP profiles (shift(1) by ET slate_date, empirical-Bayes shrinkage K=5) joined by ET date/team IDs to Nov-2026 Kalshi legs and the full Dec-2026 F3 real-Kalshi panel (quote_time_log + results.jsonl). Residual-over-market-logit (market logit offset) + date-CV Beta calibration tested against BOTH B1_market_close (real Kalshi last-pregame ask) and Kalshi mid OOS.

## Data & coverage
- PBP: rows=768,199; games=1,573; ET dates=27 (2026-11-01..2026-11-27); team-date rows=2,993; teams=613.
- Nov legs: rows=35,262 (excluded Nov 28-29=0), ET dates=27 (2026-11-01..2026-11-27), games=1,157; old-date vs ET mismatches=131 (ET recomputed from UTC). Split: train 2026-11-01..2026-11-14 n=18,081; OOS 2026-11-15..2026-11-27 n=17,181.
- F3 coverage gate=True: quote_time_log NCAAB legs=24,655, ET dates=20 (all-sport legs=65,606); results.jsonl rows=30,802, NCAAB settled tickers=14,701, settled ET dates=21.
- F3 NCAAB panel (quote_time_log + results.jsonl, last pregame snapshot, spread<=0.05, ET date): rows=26,314, games=727, ET dates=19 (2026-12-03..2026-12-23), families={'TOTAL': 13475, 'SPREAD': 11991, 'GAME': 848}, pair map ok=1.0000, team_a mapped=0.9993.
- Guardrail 1: real Kalshi asks only; synthetic translated_main_fair rows used=0 (fs_parlay_legs NCAAB sources=[{'price_source': 'book_game_contract', 'n': 68286}]). slq037 NCAAB Dec rows=25843.0 across 18.0 dates; fair-ask mean=-0.01003289.
- Guardrail 2: ET slate_date from UTC->America/New_York, Nov 28-29 excluded; odds_hist NCAAB events=0 (NCAAB absent; B1 = real Kalshi closing ask).
- Guardrail 3: maker diagnostic only (shadow NCAAB ET dates=10 < 15); no maker ROI/EDGE claim.

## Features (strictly prior, shift(1) by ET slate_date, EB K=5)
- Base6: `prior_1h_pace` (1H PBP events/min), `prior_early_foul_rate` (team fouls first 10 min of 1H), `prior_late_clock_shot_rate` (share of team shots in final 5 min of each half), `prior_lead_volatility` (std of 1H score margin), `prior_oreb_rate` (OREB/(OREB+opp DREB)), `prior_ft_foul_game_rate` ((FTA+fouls)/2 per prior game).
- t2735u creative: 3PA-variance mismatch, press-vs-turnover vulnerability (`steal*opp_tov - opp_steal*tov`), bench-depth foul-resilience (`foul_depth*subs`), late-clock pace interaction, OREB-pressure mismatch, early-foul/FT interaction. Totals use symmetric averages/abs mismatches.
- Models: residual logistic on `logit(p_mid)` offset (L2=0.01) + 5-fold date-CV Beta calibration, fitted per family. Specs: M0_CAL, BASE6, T2735U, FULL.

## Summary metrics (primary FULL model vs baselines)
| split | family | band | n | hit | mean_ask | mean_mid | FULL_brier | ask_brier | mid_brier | FULL_ll | ask_ll | mid_ll |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| NOV | GAME | 35_65 | 424 | 0.5142 | 0.5357 | 0.5305 | 0.251265 | 0.249164 | 0.248932 | 0.697215 | 0.691484 | 0.690997 |
| NOV | GAME | 80_plus | 356 | 0.8933 | 0.9192 | 0.9141 | 0.087230 | 0.085172 | 0.084957 | 0.286917 | 0.278558 | 0.279554 |
| NOV | SPREAD | 35_65 | 1670 | 0.5198 | 0.5264 | 0.5208 | 0.255752 | 0.245448 | 0.245330 | 0.706020 | 0.684018 | 0.683767 |
| NOV | SPREAD | 80_plus | 3701 | 0.8981 | 0.9253 | 0.9110 | 0.090722 | 0.090002 | 0.089417 | 0.326936 | 0.325971 | 0.318644 |
| NOV | TOTAL | 35_65 | 2453 | 0.5626 | 0.5401 | 0.5341 | 0.241704 | 0.240155 | 0.240444 | 0.676401 | 0.673229 | 0.673823 |
| NOV | TOTAL | 80_plus | 4487 | 0.8859 | 0.8996 | 0.8845 | 0.100313 | 0.099364 | 0.099336 | 0.351612 | 0.349202 | 0.347509 |
| F3 | GAME | 35_65 | 170 | 0.4824 | 0.4892 | 0.4838 | 0.247319 | 0.248496 | 0.248451 | 0.687724 | 0.690081 | 0.689984 |
| F3 | GAME | 80_plus | 235 | 0.9149 | 0.9209 | 0.9158 | 0.073181 | 0.072140 | 0.072097 | 0.248553 | 0.247778 | 0.249177 |
| F3 | SPREAD | 35_65 | 1336 | 0.4835 | 0.4942 | 0.4873 | 0.242499 | 0.242092 | 0.241919 | 0.677974 | 0.677158 | 0.676789 |
| F3 | SPREAD | 80_plus | 4344 | 0.9233 | 0.9305 | 0.9204 | 0.067702 | 0.067558 | 0.067499 | 0.248242 | 0.246842 | 0.247026 |
| F3 | TOTAL | 35_65 | 1152 | 0.4766 | 0.4880 | 0.4808 | 0.239762 | 0.238370 | 0.238101 | 0.672540 | 0.669628 | 0.669052 |
| F3 | TOTAL | 80_plus | 4771 | 0.8872 | 0.9002 | 0.8883 | 0.098322 | 0.098382 | 0.098214 | 0.343557 | 0.345713 | 0.343132 |

## Score tests (clustered 95% CI, BH q)
- Formal score tests=384; pass BH q<=0.05 (cell-level)=7; HOLM=0.
- Dual-baseline cells with any pass:
  - {'split': 'NOV_OOS', 'family': 'GAME', 'band': '80_plus', 'spec': 'M0_CAL', 'metric': 'logloss', 'pass_bh': True, 'pass_holm': False, 'points': {'B1_market_close|gid': -0.006079494186872316, 'B1_market_close|date': -0.006079494186872316, 'Kalshi_mid|gid': -0.007075284781193789, 'Kalshi_mid|date': -0.007075284781193789}}
- Key cell points (FULL, per cluster):
  - NOV_OOS GAME 35_65 vs B1_market_close brier: delta=0.002102, CI=[-0.010177249143866297, 0.014847101817376472], q_bh=0.9938819559045418, n=424
  - NOV_OOS GAME 35_65 vs B1_market_close logloss: delta=0.005731, CI=[-0.01872060680158643, 0.03185182928790762], q_bh=0.9938819559045418, n=424
  - NOV_OOS GAME 35_65 vs Kalshi_mid brier: delta=0.002333, CI=[-0.00980382905384132, 0.014256179335275615], q_bh=0.9938819559045418, n=424
  - NOV_OOS GAME 35_65 vs Kalshi_mid logloss: delta=0.006218, CI=[-0.01857127069246402, 0.034091913874585385], q_bh=0.9938819559045418, n=424
  - NOV_OOS GAME 80_plus vs B1_market_close brier: delta=0.002058, CI=[-0.0050993133904249826, 0.008882992642995585], q_bh=0.9934144039091565, n=356
  - NOV_OOS GAME 80_plus vs B1_market_close logloss: delta=0.008359, CI=[-0.01456852277365952, 0.030722004426098817], q_bh=0.976753632316262, n=356
  - NOV_OOS GAME 80_plus vs Kalshi_mid brier: delta=0.002274, CI=[-0.004970858842696016, 0.009180073509398957], q_bh=0.9934144039091565, n=356
  - NOV_OOS GAME 80_plus vs Kalshi_mid logloss: delta=0.007363, CI=[-0.01518146038213267, 0.029427089633463716], q_bh=0.976753632316262, n=356
  - NOV_OOS SPREAD 35_65 vs B1_market_close brier: delta=0.010304, CI=[0.003429593262886266, 0.017876080722649446], q_bh=0.027396137996575483, n=1670
  - NOV_OOS SPREAD 35_65 vs B1_market_close logloss: delta=0.022001, CI=[0.007785022485245033, 0.0375716122104665], q_bh=0.02198900549725137, n=1670
  - NOV_OOS SPREAD 35_65 vs Kalshi_mid brier: delta=0.010422, CI=[0.0035011733682544675, 0.017564341722647547], q_bh=0.036863920980686124, n=1670
  - NOV_OOS SPREAD 35_65 vs Kalshi_mid logloss: delta=0.022253, CI=[0.007882491276608446, 0.03764886483143456], q_bh=0.017407962685324005, n=1670
  - NOV_OOS SPREAD 80_plus vs B1_market_close brier: delta=0.000720, CI=[-0.0002689684896635598, 0.001709578631630934], q_bh=0.50197289414994, n=3701
  - NOV_OOS SPREAD 80_plus vs B1_market_close logloss: delta=0.000966, CI=[-0.005548248529643612, 0.006825046471309135], q_bh=0.9938819559045418, n=3701
  - NOV_OOS SPREAD 80_plus vs Kalshi_mid brier: delta=0.001306, CI=[0.00034838914952135813, 0.0023009363887806474], q_bh=0.05081243162202682, n=3701
  - NOV_OOS SPREAD 80_plus vs Kalshi_mid logloss: delta=0.008292, CI=[0.002678802018757918, 0.01404142227244433], q_bh=0.027396137996575483, n=3701
  - NOV_OOS TOTAL 35_65 vs B1_market_close brier: delta=0.001548, CI=[-0.0002787608515456746, 0.0033752658832951463], q_bh=0.3655672163918041, n=2453
  - NOV_OOS TOTAL 35_65 vs B1_market_close logloss: delta=0.003172, CI=[-0.0006042056775257393, 0.007078106621640621], q_bh=0.384807596201899, n=2453
  - NOV_OOS TOTAL 35_65 vs Kalshi_mid brier: delta=0.001260, CI=[-0.0006155766358649119, 0.0032021817174286856], q_bh=0.5521854457386691, n=2453
  - NOV_OOS TOTAL 35_65 vs Kalshi_mid logloss: delta=0.002578, CI=[-0.0012070969114824932, 0.006578239612236204], q_bh=0.5918707313010162, n=2453
  - NOV_OOS TOTAL 80_plus vs B1_market_close brier: delta=0.000949, CI=[0.00027909439488954817, 0.0016229259151980108], q_bh=0.036863920980686124, n=4487
  - NOV_OOS TOTAL 80_plus vs B1_market_close logloss: delta=0.002410, CI=[-0.001992627626716831, 0.006338673761246651], q_bh=0.6928585396742621, n=4487
  - NOV_OOS TOTAL 80_plus vs Kalshi_mid brier: delta=0.000977, CI=[0.0005030300553946532, 0.001467243358548777], q_bh=0.011291651471561517, n=4487
  - NOV_OOS TOTAL 80_plus vs Kalshi_mid logloss: delta=0.004103, CI=[0.0018704480658433545, 0.0065947472604771795], q_bh=0.011291651471561517, n=4487
  - F3 GAME 35_65 vs B1_market_close brier: delta=-0.001178, CI=[-0.010356716358420483, 0.008283990210661571], q_bh=0.9938819559045418, n=170
  - F3 GAME 35_65 vs B1_market_close logloss: delta=-0.002357, CI=[-0.020823975037862825, 0.016801784225446974], q_bh=0.9938819559045418, n=170
  - F3 GAME 35_65 vs Kalshi_mid brier: delta=-0.001133, CI=[-0.010530869834482584, 0.00799661468154765], q_bh=0.9938819559045418, n=170
  - F3 GAME 35_65 vs Kalshi_mid logloss: delta=-0.002260, CI=[-0.02213164915637503, 0.015992212207168024], q_bh=0.9938819559045418, n=170
  - F3 GAME 80_plus vs B1_market_close brier: delta=0.001040, CI=[-0.002361705375860748, 0.004462556389389559], q_bh=0.976753632316262, n=235
  - F3 GAME 80_plus vs B1_market_close logloss: delta=0.000775, CI=[-0.013870260385235193, 0.014254605521724589], q_bh=0.9938819559045418, n=235
  - F3 GAME 80_plus vs Kalshi_mid brier: delta=0.001084, CI=[-0.0021087428986345472, 0.004114448048169113], q_bh=0.976753632316262, n=235
  - F3 GAME 80_plus vs Kalshi_mid logloss: delta=-0.000624, CI=[-0.014260846837136628, 0.013949077987585169], q_bh=0.9938819559045418, n=235
  - F3 SPREAD 35_65 vs B1_market_close brier: delta=0.000407, CI=[-0.003960388653778873, 0.0045986926837837845], q_bh=0.9938819559045418, n=1336
  - F3 SPREAD 35_65 vs B1_market_close logloss: delta=0.000816, CI=[-0.00798500595142133, 0.009433400967838077], q_bh=0.9938819559045418, n=1336
  - F3 SPREAD 35_65 vs Kalshi_mid brier: delta=0.000580, CI=[-0.003676313301952382, 0.0047966785385332895], q_bh=0.9938819559045418, n=1336
  - F3 SPREAD 35_65 vs Kalshi_mid logloss: delta=0.001185, CI=[-0.007350778120819781, 0.009688369532679944], q_bh=0.9938819559045418, n=1336
  - F3 SPREAD 80_plus vs B1_market_close brier: delta=0.000144, CI=[-0.0003893815132065149, 0.000676229819933882], q_bh=0.9938819559045418, n=4344
  - F3 SPREAD 80_plus vs B1_market_close logloss: delta=0.001400, CI=[-0.002287242168032257, 0.004680015301059765], q_bh=0.9597903750827289, n=4344
  - F3 SPREAD 80_plus vs Kalshi_mid brier: delta=0.000202, CI=[-0.000293116849372694, 0.0006594312171019274], q_bh=0.8986009788401889, n=4344
  - F3 SPREAD 80_plus vs Kalshi_mid logloss: delta=0.001216, CI=[-0.0010526436027907882, 0.003585695648919414], q_bh=0.8159214510391863, n=4344
  - F3 TOTAL 35_65 vs B1_market_close brier: delta=0.001392, CI=[0.0007886984201104265, 0.002000452325223865], q_bh=0.011291651471561517, n=1152
  - F3 TOTAL 35_65 vs B1_market_close logloss: delta=0.002912, CI=[0.0015670225316103204, 0.004181404665257555], q_bh=0.011291651471561517, n=1152
  - F3 TOTAL 35_65 vs Kalshi_mid brier: delta=0.001662, CI=[0.0009935554048013588, 0.002353666922001302], q_bh=0.011291651471561517, n=1152
  - F3 TOTAL 35_65 vs Kalshi_mid logloss: delta=0.003488, CI=[0.00208687576928662, 0.004915470472655404], q_bh=0.011291651471561517, n=1152
  - F3 TOTAL 80_plus vs B1_market_close brier: delta=-0.000060, CI=[-0.0006044604892544833, 0.000509153865840079], q_bh=0.9938819559045418, n=4771
  - F3 TOTAL 80_plus vs B1_market_close logloss: delta=-0.002156, CI=[-0.006341643524078428, 0.0015650474217330306], q_bh=0.7880490892278411, n=4771
  - F3 TOTAL 80_plus vs Kalshi_mid brier: delta=0.000108, CI=[-0.00026647185663771286, 0.0004786462267774656], q_bh=0.9938819559045418, n=4771
  - F3 TOTAL 80_plus vs Kalshi_mid logloss: delta=0.000424, CI=[-0.0012796658675411725, 0.002106091147587596], q_bh=0.9938819559045418, n=4771

## F3 taker ROI (real Kalshi asks, edge=p_model-ask-exact_ceil_fee>0)
- GAME 35_65 BASE6: n_sel=31, mean_edge=0.0258, ROI gid=-0.0990990990990991 CI=[-0.4640327399768654, 0.2643028906894853], ROI date=-0.0990990990990991 CI=[-0.4139270771069934, 0.22592920163924496]
- GAME 35_65 T2735U: n_sel=20, mean_edge=0.0156, ROI gid=0.05263157894736844 CI=[-0.46531175332802366, 0.5952604905167683], ROI date=0.05263157894736844 CI=[-0.4397954986190281, 0.5007808157748467]
- GAME 35_65 FULL: n_sel=37, mean_edge=0.0313, ROI gid=-0.07749077490774912 CI=[-0.3723439405930767, 0.22630998054352766], ROI date=-0.07749077490774912 CI=[-0.45619308700457756, 0.26093997425096727]
- GAME 80_plus BASE6: n_sel=70, mean_edge=0.0155, ROI gid=0.0337910816232063 CI=[-0.023878235537432634, 0.078634824133381], ROI date=0.0337910816232063 CI=[-0.012320457886396413, 0.075678503243338]
- GAME 80_plus T2735U: n_sel=26, mean_edge=0.0069, ROI gid=0.022494887525562383 CI=[-0.06504065040650404, 0.07660455486542445], ROI date=0.022494887525562383 CI=[-0.04153354632587857, 0.07792084495623507]
- GAME 80_plus FULL: n_sel=64, mean_edge=0.0179, ROI gid=0.014884979702300419 CI=[-0.052453468697123515, 0.0714928497730746], ROI date=0.014884979702300419 CI=[-0.051135093155516634, 0.0640094851547802]
- SPREAD 35_65 BASE6: n_sel=293, mean_edge=0.0204, ROI gid=-0.004653567735263724 CI=[-0.146759330656139, 0.12390513908464665], ROI date=-0.004653567735263724 CI=[-0.15666714030226522, 0.12884608957187801]
- SPREAD 35_65 T2735U: n_sel=220, mean_edge=0.0182, ROI gid=0.027368421052631542 CI=[-0.1354768976170403, 0.19805404427272305], ROI date=0.027368421052631542 CI=[-0.12066945341693587, 0.16804501503710984]
- SPREAD 35_65 FULL: n_sel=413, mean_edge=0.0289, ROI gid=-0.09245084108722557 CI=[-0.21929230015632734, 0.031112199044823787], ROI date=-0.09245084108722557 CI=[-0.2255185144362954, 0.060720445036915004]
- SPREAD 80_plus BASE6: n_sel=208, mean_edge=0.0078, ROI gid=-0.020909392631928307 CI=[-0.08429517296823781, 0.03674703884283373], ROI date=-0.020909392631928307 CI=[-0.08670459989825201, 0.04551174416700882]
- SPREAD 80_plus T2735U: n_sel=157, mean_edge=0.0075, ROI gid=-0.07746375750475912 CI=[-0.166411402862047, 0.002880153973619793], ROI date=-0.07746375750475912 CI=[-0.20195871669826382, 0.04046134460380491]
- SPREAD 80_plus FULL: n_sel=271, mean_edge=0.0106, ROI gid=-0.05760047331276676 CI=[-0.1185848165602616, -0.0010840126324840008], ROI date=-0.05760047331276676 CI=[-0.10284312607078125, -0.00919736106216723]
- TOTAL 35_65 BASE6: n_sel=246, mean_edge=0.0115, ROI gid=-0.031040987823700922 CI=[-0.12402269896347709, 0.06593393643142918], ROI date=-0.031040987823700922 CI=[-0.11699913362784625, 0.056860567524697446]
- TOTAL 35_65 T2735U: n_sel=422, mean_edge=0.0200, ROI gid=-0.06303631893872631 CI=[-0.0935905363052244, -0.03067228813145572], ROI date=-0.06303631893872631 CI=[-0.09085464265547714, -0.032066668748353594]
- TOTAL 35_65 FULL: n_sel=353, mean_edge=0.0197, ROI gid=-0.08931500650489281 CI=[-0.13491441711270252, -0.04417309811816404], ROI date=-0.08931500650489281 CI=[-0.12645189634989734, -0.0526679830984241]
- TOTAL 80_plus T2735U: n_sel=193, mean_edge=0.0076, ROI gid=-0.013393924898349672 CI=[-0.08893815780489737, 0.052237930286734034], ROI date=-0.013393924898349672 CI=[-0.06162115841949774, 0.048180441539195804]
- TOTAL 80_plus FULL: n_sel=158, mean_edge=0.0082, ROI gid=0.053549371503305965 CI=[-0.0033016544579813826, 0.10327480136009128], ROI date=0.053549371503305965 CI=[-0.003845775475408215, 0.09517531306404964]

## Maker diagnostic (Guardrail 3; diagnostic only)
- shadow_sim NCAAB rows=3889, ET dates=10 (<15 -> diagnostic-only), matched=3889, arms=12.

## Frozen evaluator / blind recompute
- frozen_evaluator rows=26314, variant=F3_FULL_all_legs_taker, metrics={"n": 26314, "brier": 0.12023344, "brier_model": 0.12023344, "brier_market": 0.11891155, "brier_skill_vs_market": -0.01111662, "log_loss": 0.38839629, "ece_10bin": 0.01076863, "roi_pre_fee": -0.07205791, "roi_post_fee": -0.10746131, "hit_rate": 0.49806187, "p_value_roi_post_fee_le0": 1.0}
- blind_recompute={"result": "REPRO_OK_NO_EDGE", "reproduction_ok": true, "promotion_edge": "FAIL", "brier_skill_vs_market": -0.011116622325139769, "tol": 0.01, "n_recomputed": 26314, "split": {"status": "CLEAN", "checks": ["dates parseable (2026-12-03 .. 2026-12-23)"]}, "comparisons": [{"claim_path": "n", "metric": "n", "claimed_raw": 26314, "claimed": 26314.0, "units": "count", "recomputed": 26314, "diff": 0.0, "status": "MATCH"}, {"claim_path": "brier", "metric": "brier", "claimed_raw": 0.12023344, "claimed": 0.12023344, "units": "fraction", "recomputed": 0.12023343992299382, "diff": -7.700617921102548e-11, "status": "MATCH"}, {"claim_path": "log_loss", "metric": "log_loss", "claimed_raw": 0.38839629, "claimed": 0.38839629, "units": "fraction", "recomputed": 0.3883962933704201, "diff": 3.3704201096718123e-09, "status": "MATCH"}, {"claim_path": "roi_post_fee", "metric": "roi_post_fee", "claimed_raw": -0.10746131, "claimed": -0.10746131, "units": "fraction", "recomputed": -0.10746130993298768, "diff": 6.701232624362063e-11, "status": "MATCH"}], "blocks": [], "notes": ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], "edge_notes": ["brier_skill_vs_market -0.01111662 <= 0: claims reproduce but the model does not beat the market price on Brier; not promotable"], "recomputed": {"harness_version": "frozen_evaluator/1.0.0", "n": 26314, "columns_used": {"date": "date", "outcome": "outcome", "p_market": "p_market", "p_model": "p_model", "split": "split", "group": "gid"}, "hit_rate": 0.49806186820703807, "hit_rate_wilson95": [0.49202141727657356, 0.5041028849326483], "prob_source": "p_model", "n_prob": 26314, "brier": 0.12023343992299382, "log_loss": 0.3883962933704201, "ece_10bin": 0.010768632843807087, "brier_model": 0.12023343992299382, "brier_market": 0.11891154518507258, "brier_skill_vs_market": -0.011116622325139769, "log_loss_market": 0.38514087344494885, "stake": "flat_$1", "liquidity_default": "taker", "fee_series_default": "standard", "n_priced": 26314, "fees_total_usd": 1043.77, "capital_pre_fee_usd": 26314.0, "pnl_pre_fee_usd": -1896.131801045391, "pnl_post_fee_usd": -2939.9018010453924, "roi_pre_fee": -0.07205790837749453, "roi_post_fee": -0.10746130993298768, "roi_one_contract_pre_fee": -0.019950945202201486, "roi_one_contract_post_fee": -0.045563318637367956, "roi_post_fee_boot95_row": [-0.12960291394832107, -0.08298536876778426], "p_value_roi_post_fee_le0_row": 1.0, "roi_post_fee_boot95_cluster": [-0.13997545138042777, -0.07410660938277502], "cluster_col": "gid", "n_clusters": 727, "n_effective_cluster": 653.5853271765519, "p_value_roi_post_fee_le0": 1.0, "dates_unparseable": 0, "date_min": "2026-12-03 00:00:00+00:00", "date_max": "2026-12-23 00:00:00+00:00", "dropped_rows": {"outcome_missing": 0, "price_invalid": 0}}, "harness_version": "frozen_evaluator/1.0.0"}

## Verdict & limits
No spec/family/band beat BOTH B1_market_close and Kalshi mid on both clusters with BH q<=0.05 on both NOV OOS and F3. Positive post-fee F3 taker ROI cells (n>=20): 0. No PBP process feature set is deployable.
- Limits: NCAAB is absent from odds_hist.db, so B1_market_close is the real Kalshi last-pregame ask; Nov PBP prior profiles rely on low game counts early (EB shrinkage); Dec F3 uses Nov-only prior profiles (no Dec PBP); F3 panel cells may include complementary legs within a game, handled by gid clustering.

## Artifacts & reproducibility
- Script: `research/freebuff_runs/fbq619_ncaab_pregame_pbp_f3.py`; JSON: `research/freebuff_runs/fbq619_ncaab_pregame_pbp_f3.json`; MD: `research/freebuff_runs/fbq619_ncaab_pregame_pbp_f3.md`; preds: `research/freebuff_runs/fbq619_ncaab_pregame_pbp_f3_preds.parquet`.
- All UTC timestamps converted to America/New_York ET before joins; Nov 28-29 excluded; real Kalshi asks only; no SQLite writes; no live processes/APIs/bets/secrets; temp frozen-evaluator files deleted.
