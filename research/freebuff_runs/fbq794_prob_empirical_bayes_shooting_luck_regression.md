# FBQ-794: Empirical-Bayes regression of shooting luck (shrunk finishing and three-point residuals)

Generated: 2026-12-27T08:56:43Z | Verdict: **INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; available-folds verdict=NO EDGE) | seed=7942026 | B=2000 gid/ET-date clustered bootstrap

Research only. Zero live wiring, zero bets/orders/APIs/secrets; zero SQLite opened (derived parquet/pickle/jsonl only). CoS-064: zero `translated_main_fair` rows in claims; NBA historical main = real-vig `consensus_main`; F3 = real Dec-2026 Kalshi asks/mids joined by ET slate_date (game_start_utc converted to America/New_York); DNP and Nov 28-29 excluded; exact ceil taker fees; taker-only (no maker-ROI claim).

## 1. Objective & Hypothesis / Strongest counterargument first
- **Hypothesis:** A hierarchical empirical-Bayes estimate of shooting skill with shot-type-specific regression rates (2P finishing, 3P, FT) predicts future scoring better than raw recent percentages, and its disagreement with recent box scoring (luck gap = recent actual minus shrunk expectation) identifies over/under-valued points/3PM props.
- **Strongest counterargument:** the market already regresses shooting luck; the residual over the market logit is zero. Any apparent gain is overfitting from extra parameters or selection/price-construction artifacts.
- **Design response:** shot-type EB pseudo-attempts `kappa` estimated by odd/even split-half reliability on training seasons only; strictly prior-game shrunk skills and luck gaps; market-logit offset residual logistic; chronological F1/F2 walk-forward and F3 frozen prior-season fit; dual baseline (real-vig B1_market_close for F1/F2, Kalshi mid for F3); fee-adjusted taker ROI at real ask; game- and date-clustered CIs; global BH/Holm across all score/ROI cells; new candidate-variable tests; descriptive NHL finishing reliability with no substituted market.

## 2. Data & Fixed Split
- **NBA box:** `box_all.pkl` rows=90,951; seasons={'2023-24': 26309, '2024-25': 26231, '2025-26': 26565, '2026-27': 11846}; date 2023-10-24..2026-12-23; 2026-27 DNP rows=1,903.
- **NBA historical F1/F2:** `fs_parlay_legs` price_source=consensus_main (real-vig; fair!=ask; fair_eq_ask_rate=0.000000), after spread<=0.05/exclusions rows=72,035; by_season={'2023-24': 24047, '2024-25': 24580, '2025-26': 23408}; by_market={'pts': 38272, 'tpm': 33763}; by_side={'YES': 36161, 'NO': 35874}; pid_match=1.000; translated_main_fair_rows_used=0; Nov 28-29 excluded.
- **NHL:** `fs_nhl_dataset.parquet` rows=161,297; seasons={'2023-24': 47221, '2024-25': 47225, '2025-26': 47231, '2026-27': 19620}; date 2023-10-10..2026-12-15. **NHL goals prop market absent locally:** absent (only player_points, player_shots_on_goal book_contract); absent (KXNHLPTS points only). Per fail-closed rule the NHL goals arm is **INCONCLUSIVE** (no substitution).
- **F3 global audit:** quote_time_log files=544, pregame rows=3,125,146, unique legs=69,693, ET dates=26 (2026-12-03 00:00:00..2026-12-28 00:00:00); results.jsonl Dec-2026 rows=31,540 over 24 settled dates; full coverage gate (15+ dates, 23k+ legs)=True.
- **F3 NBA scored panel:** paired valid settled quotes=7,181 / 7,181 tickers / 17 ET dates; after box-game match (DNP verified/excluded=0, unmatched box rows=375) featured sides=6,806 over 16 ET dates; pid_match=1.0000; feature_match=1.0000.
- **Fixed split:** F1 train 2023-24 -> test 2024-25; F2 train 2023-24+2024-25 -> test 2025-26; F3 frozen 2023-24..2025-26 fit -> Dec-2026 Kalshi. Fold audit: F1 gid_overlap=0 (train=22892, test=24554); F2 gid_overlap=0 (train=47446, test=23361); F3 gid_overlap=0 (train=70807, test_sides=13612, dates=16).

## 3. Empirical-Bayes shot-type regression rates (split-half reliability, training seasons only)
`r_half` = odd/even-game player-season correlation; `r_xx` = Spearman-Brown; `beta_reg` = slope of even-half on odd-half rate; `kappa` = EB pseudo-attempts = mean_full_attempts*(1-r_xx)/r_xx. Shrunk rate = (prior makes + kappa*p0)/(prior attempts + kappa).

| Fold/train seasons | Shot type | player-seasons | r_half | r_xx | beta_reg | mean full attempts | kappa | league p |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| F1 (2023-24) | fg2 | 464 | 0.382 | 0.553 | 0.380 | 283.5 | 229.3 | 0.5456 |
| F1 (2023-24) | fg3 | 410 | 0.193 | 0.324 | 0.212 | 208.6 | 435.3 | 0.3669 |
| F1 (2023-24) | ft | 395 | 0.541 | 0.702 | 0.573 | 132.8 | 56.3 | 0.7861 |
| F2 (2023-24,2024-25) | fg2 | 941 | 0.381 | 0.552 | 0.388 | 274.2 | 222.4 | 0.5455 |
| F2 (2023-24,2024-25) | fg3 | 847 | 0.236 | 0.382 | 0.252 | 209.3 | 338.7 | 0.3639 |
| F2 (2023-24,2024-25) | ft | 806 | 0.538 | 0.700 | 0.566 | 129.9 | 55.8 | 0.7837 |
| F3 (2023-24,2024-25,2025-26) | fg2 | 1425 | 0.401 | 0.572 | 0.405 | 270.5 | 202.2 | 0.5469 |
| F3 (2023-24,2024-25,2025-26) | fg3 | 1289 | 0.206 | 0.342 | 0.220 | 207.6 | 399.6 | 0.3627 |
| F3 (2023-24,2024-25,2025-26) | ft | 1232 | 0.532 | 0.695 | 0.547 | 131.0 | 57.6 | 0.7837 |

**NHL finishing descriptive (goals per SOG, training seasons only):**
| Fold | player-seasons | r_half | r_xx | beta_reg | kappa | league p |
|---|---:|---:|---:|---:|---:|---:|
| F1 | 731 | 0.375 | 0.546 | 0.391 | 89.3 | 0.1021 |
| F2 | 1445 | 0.381 | 0.552 | 0.386 | 85.3 | 0.1045 |
| F3 | 2174 | 0.381 | 0.552 | 0.381 | 83.5 | 0.1067 |
- Descriptive only: local F1/F2/F3 inputs contain no NHL player_goals prop lines/asks (fs_parlay_legs NHL = player_points/player_shots_on_goal book_contract; F3 quote_time_log has KXNHLPTS only) -> NHL goals market arm INCONCLUSIVE.

## 4. Causal features, residual model and candidate variables
- **Shrunk skill:** `eb_fg2_dev`, `eb_fg3_dev`, `eb_ft_dev` use only strictly prior played games and causal league prior p0 from earlier box dates.
- **Luck gap:** recent last-10 prior-game actual points minus shrunk-expected points from recent shot volume (`luck_gap_pts`); recent actual 3PM minus `rec_fg3a * eb_fg3` (`luck_gap_tpm`). Recent actual minus shrunk expectation per game.
- **Parent raw comparison:** `V_RAW` uses unshrunk recent last-10 shooting-rate deviations (`raw_fg2_dev/raw_fg3_dev/raw_ft_dev`).
- **Primary model `V_EB`:** offset logistic anchored at `logit(p_market_side)`, features = shrunk skill devs + market luck gap, side-signed (+YES/-NO), L2=20; fitted on train seasons per market, evaluated OOS.
- **New candidate variables (all causal, strict walk-forward OOS, global BH/Holm):**
  - `c_shot_diet_shift`: recent 3PA share minus long-run prior 3PA share (scheme/shot-diet geometry)
  - `c_ft_rate_shift`: recent FTA/FGA minus long-run prior FTA/FGA (physicality/free-throw generation)
  - `c_min_trend`: recent 10-game minutes mean minus prior career minutes/game (rotation/coach microstructure)
  - `c_opp_fg2_def`: opponent team prior-10-games allowed FG2% minus causal league FG2% (defensive scheme geometry)
  - `c_b2b`: back-to-back indicator (schedule/fatigue/physicality)

## 5. OOS results vs dual baselines (lower Brier/log-loss is better; delta = model minus baseline)
| Fold | Market | Variant | n | Brier model | Brier base | dBrier | CI_gid | CI_date | dLogLoss | CI_gid | q_BH(Brier,date) |
|---|---|---|---:|---:|---:|---:|---|---|---:|---|---:|
| F1 | pts | V_EB | 12983 | 0.24927 | 0.24906 | 0.000204 | [-0.0003053264748774599, 0.0007176825154266029] | [-0.0002856932744742801, 0.000723314490174961] | 0.000411 | [-0.000568807251578009, 0.0014313211294273017] | 0.7476 |
| F1 | pts | V_EB_SKILL | 12983 | 0.24933 | 0.24906 | 0.000271 | [-0.00015633925628745347, 0.0006930536017617069] | [-0.00014260464417148826, 0.0006718849047207414] | 0.000544 | [-0.0002881558060122745, 0.0013880277834493312] | 0.6452 |
| F1 | pts | V_EB_LUCK | 12983 | 0.24898 | 0.24906 | -0.000086 | [-0.000230220034967581, 5.709621127570556e-05] | [-0.00022100120704574678, 5.52271706864572e-05] | -0.000171 | [-0.0004783129612805703, 0.0001160145217621795] | 0.6452 |
| F1 | pts | V_RAW | 12983 | 0.24902 | 0.24906 | -0.000042 | [-0.00026409792062722563, 0.00018362058112483497] | [-0.00026271640388124423, 0.0001873553834189474] | -0.000084 | [-0.0005336671285563929, 0.0003624989530149125] | 0.8813 |
| F1 | tpm | V_EB | 11571 | 0.23930 | 0.23927 | 0.000033 | [-0.00021216358163466154, 0.00025798022643731236] | [-0.0002052049434355962, 0.00028635002765773677] | 0.000089 | [-0.00042358492093950685, 0.0005964441729736805] | 0.8813 |
| F1 | tpm | V_EB_SKILL | 11571 | 0.23940 | 0.23927 | 0.000130 | [-7.348331434825809e-05, 0.00033202260782231826] | [-6.529527700633611e-05, 0.0003404051777234593] | 0.000290 | [-0.0001554784682071739, 0.0007177271562019719] | 0.6452 |
| F1 | tpm | V_EB_LUCK | 11571 | 0.23920 | 0.23927 | -0.000065 | [-0.00022607728626423807, 0.00010446975927102864] | [-0.00025356027809588123, 0.00012040617606652862] | -0.000128 | [-0.00048639252808457573, 0.00021765234485703473] | 0.7560 |
| F1 | tpm | V_RAW | 11571 | 0.23938 | 0.23927 | 0.000115 | [-0.00019283097155666087, 0.0004360380413034929] | [-0.000198937375060589, 0.000408488079286105] | 0.000237 | [-0.0003854502102846573, 0.0008990120503766037] | 0.7560 |
| F2 | pts | V_EB | 12548 | 0.24969 | 0.24953 | 0.000158 | [-0.0001636053362682917, 0.00047495556591514124] | [-0.0001538854918224324, 0.0004502269508025171] | 0.000317 | [-0.0003555138709395927, 0.0009498277821667134] | 0.7476 |
| F2 | pts | V_EB_SKILL | 12548 | 0.24970 | 0.24953 | 0.000165 | [-6.493607210342453e-05, 0.0003823254646191936] | [-4.824415981168389e-05, 0.0003814560979758392] | 0.000329 | [-0.00013055409067804763, 0.0007802689572233043] | 0.5175 |
| F2 | pts | V_EB_LUCK | 12548 | 0.24959 | 0.24953 | 0.000056 | [-0.00014750333685115344, 0.00025255627712211695] | [-0.0001318230963645789, 0.0002496951789207693] | 0.000113 | [-0.00029064790167995943, 0.0004978082444297223] | 0.8045 |
| F2 | pts | V_RAW | 12548 | 0.24959 | 0.24953 | 0.000055 | [-0.00021728244761181224, 0.0003485175131734621] | [-0.00023398823980422633, 0.00035671233163531044] | 0.000110 | [-0.0004324446291733383, 0.0006765247734308973] | 0.8813 |
| F2 | tpm | V_EB | 10813 | 0.24089 | 0.24080 | 0.000090 | [-0.00016940226118392277, 0.00034989923384390516] | [-0.00017262966216450456, 0.0003380741437502221] | 0.000176 | [-0.0003376726866254154, 0.0007397067107509328] | 0.7560 |
| F2 | tpm | V_EB_SKILL | 10813 | 0.24086 | 0.24080 | 0.000057 | [-0.00010014010859606176, 0.0002047047980465775] | [-9.28122108135751e-05, 0.0002014600633022282] | 0.000117 | [-0.00020522023635400477, 0.00042822253507178627] | 0.7476 |
| F2 | tpm | V_EB_LUCK | 10813 | 0.24088 | 0.24080 | 0.000078 | [-0.0001045515955114636, 0.00027011292293424105] | [-0.00010258476133787563, 0.0002674853765966619] | 0.000151 | [-0.00023637630818106043, 0.0005343250444216087] | 0.7476 |
| F2 | tpm | V_RAW | 10813 | 0.24088 | 0.24080 | 0.000076 | [-0.00011445638385260297, 0.00027225388149836185] | [-0.0001235937081781333, 0.0002697316894854441] | 0.000158 | [-0.00021998176414303098, 0.0005539621405984291] | 0.7476 |
| F3 | pts | V_EB | 6874 | 0.14371 | 0.14365 | 0.000059 | [-0.0002048565146138352, 0.00034399401748686626] | [-0.000254179075077992, 0.000279075425872721] | 0.000173 | [-0.0007068989943765757, 0.0010697643168115904] | 0.8559 |
| F3 | pts | V_EB_SKILL | 6874 | 0.14363 | 0.14365 | -0.000025 | [-0.0002017703959803073, 0.00015225654212109782] | [-0.00015489779148516886, 9.041785016230663e-05] | -0.000161 | [-0.0007163167833929839, 0.0004106351225962795] | 0.8766 |
| F3 | pts | V_EB_LUCK | 6874 | 0.14373 | 0.14365 | 0.000073 | [-8.405174935038769e-05, 0.00023530501433052532] | [-9.960610304193164e-05, 0.00021954389976065747] | 0.000275 | [-0.0002064882951785367, 0.0007451002668452635] | 0.7476 |
| F3 | pts | V_RAW | 6874 | 0.14387 | 0.14365 | 0.000212 | [5.010692063421958e-05, 0.00038973871729547284] | [1.1723152969358855e-05, 0.0004284616702817411] | 0.000634 | [0.0001225000125082337, 0.0011468978713106738] | 0.2970 |
| F3 | tpm | V_EB | 6738 | 0.13401 | 0.13400 | 0.000017 | [-0.00017453755109681548, 0.00019988549953162515] | [-0.00020367482363377077, 0.00018775009008128334] | 0.000079 | [-0.0005384247216080432, 0.0006878709557420997] | 0.8936 |
| F3 | tpm | V_EB_SKILL | 6738 | 0.13393 | 0.13400 | -0.000071 | [-0.00019027204653357645, 4.7925972281620727e-05] | [-0.0002088971039321015, 4.9476987818556e-05] | -0.000223 | [-0.0005998985517236145, 0.00015191023443869835] | 0.7476 |
| F3 | tpm | V_EB_LUCK | 6738 | 0.13409 | 0.13400 | 0.000093 | [-3.204701910668978e-05, 0.00022682191801272466] | [-0.00010924215125551142, 0.00025295551166208257] | 0.000319 | [-6.853862409630902e-05, 0.000726946145489382] | 0.7476 |
| F3 | tpm | V_RAW | 6738 | 0.13399 | 0.13400 | -0.000007 | [-9.503258014891217e-05, 8.816420612478544e-05] | [-9.392368600307131e-05, 9.642959825456476e-05] | -0.000054 | [-0.00033719016657988174, 0.000213121233396816] | 0.9394 |

### Candidate-variable OOS test cells (primary family, all folds/markets)
| Fold | Market | Candidate | n | dBrier | CI_gid | dBrier_p_date | q_BH(Brier,date) |
|---|---|---|---:|---:|---|---:|---:|
| F1 | pts | c_shot_diet_shift | 12983 | -0.000026 | [-0.0004403872551550019, 0.0003869696209880773] | 0.8990 | 0.9336 |
| F1 | pts | c_ft_rate_shift | 12983 | 0.000033 | [-3.5832111129686344e-05, 0.00010421102931288182] | 0.3860 | 0.7476 |
| F1 | pts | c_min_trend | 12983 | -0.000231 | [-0.0004122120038304015, -4.891347792866968e-05] | 0.0100 | 0.1980 |
| F1 | pts | c_opp_fg2_def | 12983 | -0.000009 | [-9.036478741385197e-05, 6.902239184244073e-05] | 0.8160 | 0.8813 |
| F1 | pts | c_b2b | 12983 | -0.000069 | [-0.0002582954962169035, 0.00012285886785182748] | 0.5270 | 0.7588 |
| F1 | tpm | c_shot_diet_shift | 11571 | 0.000045 | [-0.00012279039147683837, 0.000217245247933605] | 0.5340 | 0.7588 |
| F1 | tpm | c_ft_rate_shift | 11571 | 0.000039 | [-0.0003098165723672759, 0.00037890470501048413] | 0.8060 | 0.8813 |
| F1 | tpm | c_min_trend | 11571 | -0.000162 | [-0.00031782465500350605, -1.1103513002299088e-05] | 0.0250 | 0.2700 |
| F1 | tpm | c_opp_fg2_def | 11571 | 0.000014 | [-2.6388388484612635e-05, 5.178279218915211e-05] | 0.4780 | 0.7560 |
| F1 | tpm | c_b2b | 11571 | -0.000246 | [-0.0006082843369330513, 0.00014261012476185454] | 0.2270 | 0.6452 |
| F2 | pts | c_shot_diet_shift | 12548 | 0.000294 | [-2.8773527216134455e-05, 0.0006215236332963304] | 0.0770 | 0.4620 |
| F2 | pts | c_ft_rate_shift | 12548 | 0.000029 | [-8.348617604149653e-06, 6.535791504426648e-05] | 0.1150 | 0.5175 |
| F2 | pts | c_min_trend | 12548 | 0.000549 | [0.00010370483520028774, 0.0009531347693548941] | 0.0200 | 0.2700 |
| F2 | pts | c_opp_fg2_def | 12548 | 0.000117 | [3.235022790906418e-05, 0.00020670423661077879] | 0.0110 | 0.1980 |
| F2 | pts | c_b2b | 12548 | -0.000093 | [-0.00027706817111231876, 9.339792011400682e-05] | 0.3290 | 0.7476 |
| F2 | tpm | c_shot_diet_shift | 10813 | 0.000035 | [-1.5017655360834416e-05, 8.920016848532706e-05] | 0.2270 | 0.6452 |
| F2 | tpm | c_ft_rate_shift | 10813 | 0.000098 | [-0.00012912745371981233, 0.0003501958574835062] | 0.4030 | 0.7476 |
| F2 | tpm | c_min_trend | 10813 | 0.000299 | [-8.098174186466611e-05, 0.0006933609847121819] | 0.1080 | 0.5175 |
| F2 | tpm | c_opp_fg2_def | 10813 | -0.000010 | [-3.322810131416232e-05, 1.328300509167689e-05] | 0.4430 | 0.7476 |
| F2 | tpm | c_b2b | 10813 | -0.000187 | [-0.0005473594822164562, 0.00017884623624015648] | 0.3030 | 0.7476 |
| F3 | pts | c_shot_diet_shift | 6874 | 0.000009 | [-0.0001314745092519554, 0.00014703634828961218] | 0.9640 | 0.9640 |
| F3 | pts | c_ft_rate_shift | 6874 | 0.000011 | [-4.372882743354886e-05, 6.123647254613483e-05] | 0.7640 | 0.8813 |
| F3 | pts | c_min_trend | 6874 | 0.000064 | [-3.8279737427514096e-05, 0.00016747470009167303] | 0.2080 | 0.6452 |
| F3 | pts | c_opp_fg2_def | 6874 | 0.000018 | [-9.68506676357597e-06, 4.6257745742043375e-05] | 0.0430 | 0.3317 |
| F3 | pts | c_b2b | 6874 | -0.000055 | [-0.0002495274471627047, 0.00014171376022914788] | 0.1360 | 0.5649 |
| F3 | tpm | c_shot_diet_shift | 6738 | -0.000009 | [-5.170723400843565e-05, 2.8716966511174033e-05] | 0.6980 | 0.8766 |
| F3 | tpm | c_ft_rate_shift | 6738 | 0.000016 | [-0.00010476223349390245, 0.000142832448461258] | 0.7940 | 0.8813 |
| F3 | tpm | c_min_trend | 6738 | 0.000119 | [-1.7564368485640336e-05, 0.0002599712175788717] | 0.0700 | 0.4620 |
| F3 | tpm | c_opp_fg2_def | 6738 | -0.000011 | [-5.461754701357611e-05, 3.168709843022235e-05] | 0.6910 | 0.8766 |
| F3 | tpm | c_b2b | 6738 | 0.000123 | [-8.500087940322527e-05, 0.0003632151205812454] | 0.0000 | 0.0000 |

## 6. Fee-adjusted taker ROI at real ask (stake, P&L in dollars)
Selection rule: `p_model - ask - fee_ceil(ask) >= 0.02`; fee = ceil(0.07*p*(1-p)*100)/100; ask 0.05-0.95; stake = ask + fee per 1-contract bet.
| Fold | Market | Variant | n bets | dates | mean ask | stake $ | P&L $ | ROI | CI_gid | CI_date | q_BH(ROI,date) |
|---|---|---|---:|---:|---:|---:|---:|---:|---|---|---:|
| F1 | pts | V_EB | 7 | 7 | 0.5266 | 3.83 | -1.83 | -0.4865 | [-1.0, 0.03359427913714624] | [-1.0, 0.033432346161772424] | 1.0000 |
| F1 | pts | V_RAW | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F1 | pts | V_EB_SKILL | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F1 | pts | V_EB_LUCK | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F1 | tpm | V_EB | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F1 | tpm | V_RAW | 8 | 8 | 0.4405 | 3.68 | 0.32 | 0.0908 | [-0.6926112898085504, 0.8671741910488215] | [-0.7308612459380287, 0.8609500126594024] | 1.0000 |
| F1 | tpm | V_EB_SKILL | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F1 | tpm | V_EB_LUCK | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | pts | V_EB | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | pts | V_RAW | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | pts | V_EB_SKILL | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | pts | V_EB_LUCK | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | tpm | V_EB | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | tpm | V_RAW | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | tpm | V_EB_SKILL | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F2 | tpm | V_EB_LUCK | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | pts | V_EB | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | pts | V_RAW | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | pts | V_EB_SKILL | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | pts | V_EB_LUCK | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | tpm | V_EB | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | tpm | V_RAW | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | tpm | V_EB_SKILL | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |
| F3 | tpm | V_EB_LUCK | 0 |  | none | 0.00 | 0.00 | none | None | None | 1.0000 |

## 7. Multiplicity, frozen evaluator, gates and verdict
- Formal tests: score cells=54, ROI cells=54; score pass cells=0, ROI pass cells=0; min BH q (dBrier gid)=0.1350, min BH q (ROI gid)=1.0000.
- Gates: dual_baseline_score_pass=False, roi_gate_pass=False, coverage_gate=True, nhl_goals_market_absent=True, coverage_insufficient=True. Score pass cells: []. ROI pass cells: [].
- Frozen evaluator (primary F3 `V_EB`, p_market=real ask, p_close=Kalshi mid, fee_type=taker): ran=True, n=13612, brier=0.138912, log_loss=0.441811, roi_post_fee=-0.07804, pnl_post_fee=$-1104.04; blind_recompute={'rc': 0, 'result': 'PROMOTE_OK'}.
- **Decision: INCONCLUSIVE** (EDGE=False, DEPLOYABLE_FIX=False; available-folds verdict=NO EDGE). Fail-closed: coverage_insufficient=True because the pre-specified NHL goals prop market inputs are absent for F1/F2/F3 (no substitution); available NBA points/3PM folds do not satisfy the dual-baseline + ROI + global BH/Holm gate. Strongest counterargument remains that the market already regresses shooting luck, so the residual over market logit is zero; our failed significance gates are consistent with that null.

## 8. Limitations & Artifacts/Hygiene
- NHL goals prop market absent locally for F1/F2/F3 (fs_parlay_legs NHL only player_points/player_shots_on_goal; results/quote_time_log have KXNHLPTS points only), -> NHL goals arm INCONCLUSIVE rather than substituted.
- F3 scored panel restricted to Kalshi games matched to box_all 2026-27 rows so DNP scalar settlements are verified and excluded; 16 ET dates remain (>=15 gate).
- Historical NBA alt/synthetic translated_main_fair rows are excluded; real-vig consensus_main only.
- Causal league p0 uses strictly earlier box dates with ex-ante fallback constants on the first dataset date.
- Taker-only; no maker-ROI claim -> maker_fill_simulator not invoked.
- Frozen evaluator p_market=ask (entry price) and p_close=Kalshi mid; own score tables use Kalshi mid/fair baseline separately.
- Artifacts: script `research/freebuff_runs/fbq794_prob_empirical_bayes_shooting_luck_regression.py`, report `fbq794_prob_empirical_bayes_shooting_luck_regression.md`, metrics `fbq794_prob_empirical_bayes_shooting_luck_regression.json`; primary OOS preds removed per disk hygiene=True (verdict != EDGE). No existing git-tracked study report overwritten; no git commit/push; no live wiring/bets/APIs/secrets.
