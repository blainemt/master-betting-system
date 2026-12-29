# Vacated usage results

**Runtime override from real closes: NBA PRA is research-only; zero live vacated adjustment.**

PROXY ASSUMPTION: a rotation player absent/DNP/inactive in a box score is treated as known pre-game; most outs are announced pregame. This includes unannounced scratches and noninjury absences, so live edge confidence is unknown.
Rotation: prior 5 appearances average >=15 NBA minutes / .30 NFL offensive snap share / 10 NHL TOI minutes, appeared in >=3 of last 5 team games; latest appearance within 90 days. Transfers and inactive roster membership are imperfectly observed. Current remaining-player statistics never enter features. Prior position and starter rate only. Date-batched updates.
EB: teammate on/off residual splits with 20 pseudo-game shrinkage toward position-overlap workload priors. Shares are relative to prior eligible rotation workload. Learned: ridge penalty 100 on prior shares/workloads, allocated volume, overlap, prior starter rate, count and EB estimate. No absence => zero adjustment. Intercepts and own-workload controls can correct generic model bias; this is predictive association, not a causal teammate effect.
Current saved production family refitted in expanding lab folds, plus train-only refit of currently promoted role correction. Identical rows before/after (including nonrotation rows with zero candidate adjustment). NBA/NHL discovery 2024 season and confirmation 2025; NFL discovery 2021–24 and confirmation 2025. Family selection previously saw discovery data.
SYNTHETIC lines: floor prior 10 appearance mean + .5; NFL uses the existing lab recent-average line. Native train-fit probability distributions. This original synthetic stage used no historical odds; real closing proxies are evaluated separately below. Hit rate all decisions; -110 break-even 52.38095% (approximately 52.4%).
BH q=.10 uses one-sided paired log-loss t tests on equal-weight game-date clusters and includes both methods/all markets AND the prior signal lab family. Discovery must improve MAE/RMSE/log loss/Brier; later confirmation MAE/log loss/Brier/ECE. 500 deterministic game-date cluster bootstrap replicates; percentile 95% CIs. Full pools discovery and confirmation descriptively; selection uses discovery only.
NHL PP TOI is available in cached complete_stats where populated; missing PP TOI is zero, not proven no power-play role. NFL weekly stats omit some zero-touch active players: inferred absence may be participation censoring. Confidence in proxy effects low; live betting profitability unknown.
Runtime selected: none. Selection uses lower discovery log loss among methods passing both gates. Other markets receive zero adjustment. Native distribution export follows the adjusted mean. Snapshot statuses are latest per normalized name/team and mapped to roster IDs; Out/Doubtful absent, Questionable flagged only. Missing or >12h statuses fail closed. Frozen base family/cutoff must match. Rerun with python3 -m models.lab.vacated; intermediate fold predictions and method results are checkpointed under data/vacated_*; delete those checkpoints to perform a fresh study.

| Market / method | N | MAE before → after | LL before → after | Brier before → after | ECE before → after | Hit before → after | q | Verdict |
|---|---:|---|---|---|---|---|---:|---|
| nba/player_points eb | 52069 | 4.62288 → 4.60843 | 0.67714 → 0.67306 | 0.24211 → 0.24015 | 0.01196 → 0.01102 | 0.57168 → 0.58010 | 1.16e-17 | rejected; low |
| nba/player_rebounds eb | 52069 | 1.90894 → 1.90834 | 0.66628 → 0.66459 | 0.23685 → 0.23605 | 0.00613 → 0.00994 | 0.59404 → 0.59698 | 8.456e-09 | rejected; low |
| nba/player_assists eb | 52069 | 1.34656 → 1.34599 | 0.65869 → 0.65677 | 0.23328 → 0.23237 | 0.01024 → 0.01369 | 0.60466 → 0.60754 | 1.736e-08 | rejected; low |
| nba/player_threes eb | 52069 | 0.91419 → 0.91439 | 0.60417 → 0.60242 | 0.20930 → 0.20863 | 0.01689 → 0.02046 | 0.66395 → 0.66466 | 1.448e-12 | rejected; low |
| nba/player_points_rebounds_assists eb | 52069 | 6.21993 → 6.18218 | 0.68932 → 0.68421 | 0.24737 → 0.24503 | 0.04894 → 0.04135 | 0.56218 → 0.56899 | 8.779e-16 | research-only; real-close subset gate failed; low |
| nba/player_points learned | 52069 | 4.62288 → 4.60337 | 0.67714 → 0.67175 | 0.24211 → 0.23951 | 0.01196 → 0.01493 | 0.57168 → 0.58280 | 8.915e-16 | rejected; low |
| nba/player_rebounds learned | 52069 | 1.90894 → 1.90915 | 0.66628 → 0.66403 | 0.23685 → 0.23579 | 0.00613 → 0.01344 | 0.59404 → 0.59709 | 1.439e-06 | rejected; low |
| nba/player_assists learned | 52069 | 1.34656 → 1.34653 | 0.65869 → 0.65651 | 0.23328 → 0.23213 | 0.01024 → 0.01847 | 0.60466 → 0.60887 | 2.185e-05 | rejected; low |
| nba/player_threes learned | 52069 | 0.91419 → 0.91509 | 0.60417 → 0.60221 | 0.20930 → 0.20846 | 0.01689 → 0.02344 | 0.66395 → 0.66710 | 8.561e-06 | rejected; low |
| nba/player_points_rebounds_assists learned | 52069 | 6.21993 → 6.15076 | 0.68932 → 0.68179 | 0.24737 → 0.24387 | 0.04894 → 0.03910 | 0.56218 → 0.57389 | 1.689e-16 | research-only; real-close subset gate failed; low |
| nfl/player_receptions eb | 16650 | 1.38430 → 1.38924 | 0.68500 → 0.68417 | 0.23210 → 0.23172 | 0.01360 → 0.01940 | 0.61526 → 0.61706 | 0.1219 | rejected; low |
| nfl/player_reception_yds eb | 16650 | 19.78350 → 19.78982 | 0.66646 → 0.66621 | 0.23675 → 0.23664 | 0.03506 → 0.03448 | 0.59796 → 0.59748 | 0.002795 | rejected; low |
| nfl/player_rush_yds eb | 6938 | 20.40091 → 20.41651 | 0.67052 → 0.66878 | 0.23882 → 0.23805 | 0.04947 → 0.04992 | 0.58922 → 0.59109 | 0.001594 | rejected; low |
| nfl/player_receptions learned | 16650 | 1.38430 → 1.39095 | 0.68500 → 0.68441 | 0.23210 → 0.23180 | 0.01360 → 0.02194 | 0.61526 → 0.61838 | 0.09628 | rejected; low |
| nfl/player_reception_yds learned | 16650 | 19.78350 → 19.79980 | 0.66646 → 0.66656 | 0.23675 → 0.23678 | 0.03506 → 0.03787 | 0.59796 → 0.59742 | 0.01179 | rejected; low |
| nfl/player_rush_yds learned | 6938 | 20.40091 → 20.34723 | 0.67052 → 0.66688 | 0.23882 → 0.23707 | 0.04947 → 0.05184 | 0.58922 → 0.59383 | 0.01511 | rejected; low |
| nhl/player_shots_on_goal eb | 94454 | 1.01760 → 1.01765 | 0.64540 → 0.64540 | 0.22703 → 0.22703 | 0.00307 → 0.00321 | 0.62731 → 0.62734 | 1 | rejected; low |
| nhl/player_shots_on_goal learned | 94454 | 1.01760 → 1.01779 | 0.64540 → 0.64536 | 0.22703 → 0.22701 | 0.00307 → 0.00354 | 0.62731 → 0.62756 | 1 | rejected; low |

## Top-2 prior usage / targets / TOI teammate absent

| Market / method | N | Residual before → after | MAE lift [95% CI] | LL lift [95% CI] | Hit [95% CI] vs 52.4% |
|---|---:|---|---|---|---|
| nba/player_points eb | 7814 | 1.4883 → 0.7896 | 0.09376 [0.06872279179927149, 0.11921151222666733] | 0.02054 [0.017804351604976412, 0.023562819120228142] | 57.256% [0.5620117302063968, 0.5844501498221658] |
| nba/player_rebounds eb | 7814 | 0.3099 → 0.1304 | 0.00413 [-0.0023921688723700842, 0.010950434444590863] | 0.00725 [0.005302553706468689, 0.009108524286441188] | 58.856% [0.5782005185059542, 0.5986476717859698] |
| nba/player_assists eb | 7814 | 0.3325 → 0.1824 | 0.01022 [0.004697755674524523, 0.01676108156697207] | 0.01087 [0.008654483502170976, 0.013324920467117352] | 58.984% [0.5804431565115179, 0.5999103494558322] |
| nba/player_threes eb | 7814 | 0.1128 → 0.0448 | -0.00167 [-0.0042748218967429575, 0.0011383433924989882] | 0.00551 [0.0038858556007366806, 0.007249062941298313] | 63.642% [0.6252349429672737, 0.6472916657663267] |
| nba/player_points_rebounds_assists eb | 7814 | 2.1103 → 0.9571 | 0.19728 [0.1569809709775371, 0.24024452372154173] | 0.02471 [0.02105429339050173, 0.028670703877349005] | 58.446% [0.5743909887176382, 0.5948611570129912] |
| nba/player_points learned | 7814 | 1.4883 → 0.0110 | 0.08192 [0.04307399829349835, 0.12260847351815031] | 0.02840 [0.023674897268374743, 0.03305210686060067] | 58.677% [0.575896145114244, 0.5981937388245658] |
| nba/player_rebounds learned | 7814 | 0.3099 → -0.0172 | -0.00653 [-0.01636856737130845, 0.0029419511181483426] | 0.00960 [0.006607811063425625, 0.012638643906987825] | 59.406% [0.5841460412275934, 0.6045590255366109] |
| nba/player_assists learned | 7814 | 0.3325 → -0.0162 | -0.00457 [-0.014776859176241863, 0.00605734395958969] | 0.01171 [0.006902296723215482, 0.016806004012575024] | 59.393% [0.583357808363278, 0.6021763453757374] |
| nba/player_threes learned | 7814 | 0.1128 → -0.0333 | -0.01296 [-0.017500945789895597, -0.008524279216687866] | 0.00334 [0.0002465055557542288, 0.006429173781986523] | 64.141% [0.6295771528422658, 0.6523957266485155] |
| nba/player_points_rebounds_assists learned | 7814 | 2.1103 → 0.2056 | 0.23021 [0.17135113448545375, 0.29391652984556565] | 0.03100 [0.02626300063778697, 0.036499950167161774] | 59.867% [0.5892724642154852, 0.6095422861970353] |
| nfl/player_receptions eb | 2012 | 0.3285 → 0.1726 | -0.00410 [-0.013329346398506647, 0.004369266617120085] | 0.00658 [0.0033124712727105507, 0.00983428196113501] | 59.145% [0.5709057725987966, 0.6122863983563982] |
| nfl/player_reception_yds eb | 2012 | 2.6016 → 2.2246 | -0.03215 [-0.06838010647206587, 0.0005344151394267691] | 0.00104 [0.00034365770009434397, 0.0016916011719143415] | 55.567% [0.5354209202791147, 0.5764679487746323] |
| nfl/player_rush_yds eb | 658 | 2.5157 → 0.4807 | -0.13722 [-0.36373921503348244, 0.07730499495003416] | 0.00586 [0.0011825746379413781, 0.01064729697929668] | 56.687% [0.528618109887078, 0.6095175794600136] |
| nfl/player_receptions learned | 2012 | 0.3285 → 0.0700 | -0.01118 [-0.02544229239629176, 0.0036197254669883697] | 0.00952 [0.003370922730518098, 0.015807329861650336] | 59.940% [0.5807771940009161, 0.6209747430075566] |
| nfl/player_reception_yds learned | 2012 | 2.6016 → 1.1131 | -0.20222 [-0.32292288693990145, -0.07405287330168557] | 0.00186 [-0.0014672517916051538, 0.005917682968349436] | 55.616% [0.5361998739583373, 0.5757011821364753] |
| nfl/player_rush_yds learned | 658 | 2.5157 → -0.0458 | -0.14220 [-0.5384385985393632, 0.2749127209789375] | 0.00681 [-0.005501631700326325, 0.020379121666603783] | 57.143% [0.5343974175035868, 0.6132742366312262] |
| nhl/player_shots_on_goal eb | 5126 | 0.0602 → 0.0581 | -0.00016 [-0.0003057514732267637, 4.802972914533238e-06] | 0.00007 [-2.717065813285511e-05, 0.00018787459018372468] | 62.037% [0.6069094486803106, 0.6357075117200743] |
| nhl/player_shots_on_goal learned | 5126 | 0.0602 → 0.0430 | -0.00124 [-0.0021810227700339805, -0.0003557129827588505] | 0.00056 [5.63963508882215e-05, 0.0010794928786981297] | 62.115% [0.6073350041771094, 0.637093663489515] |

## Later confirmation gates

| Market / method | N | MAE before → after | LL before → after | Brier before → after | ECE before → after | Runtime selected |
|---|---:|---|---|---|---|---|
| nba/player_points eb | 26224 | 4.618959 → 4.608787 | 0.676793 → 0.673109 | 0.241967 → 0.240197 | 0.012610 → 0.014155 | False |
| nba/player_rebounds eb | 26224 | 1.895375 → 1.895130 | 0.665471 → 0.664004 | 0.236472 → 0.235776 | 0.009344 → 0.013374 | False |
| nba/player_assists eb | 26224 | 1.350695 → 1.350219 | 0.661305 → 0.659717 | 0.234485 → 0.233731 | 0.016207 → 0.020656 | False |
| nba/player_threes eb | 26224 | 0.912155 → 0.912611 | 0.606245 → 0.604602 | 0.210140 → 0.209512 | 0.022250 → 0.025417 | False |
| nba/player_points_rebounds_assists eb | 26224 | 6.221428 → 6.183018 | 0.691182 → 0.685950 | 0.248244 → 0.245871 | 0.048438 → 0.047336 | False |
| nba/player_points learned | 26224 | 4.618959 → 4.605905 | 0.676793 → 0.672061 | 0.241967 → 0.239680 | 0.012610 → 0.017361 | False |
| nba/player_rebounds learned | 26224 | 1.895375 → 1.896273 | 0.665471 → 0.663594 | 0.236472 → 0.235574 | 0.009344 → 0.017005 | False |
| nba/player_assists learned | 26224 | 1.350695 → 1.350671 | 0.661305 → 0.659703 | 0.234485 → 0.233510 | 0.016207 → 0.025095 | False |
| nba/player_threes learned | 26224 | 0.912155 → 0.913377 | 0.606245 → 0.604594 | 0.210140 → 0.209390 | 0.022250 → 0.027855 | False |
| nba/player_points_rebounds_assists learned | 26224 | 6.221428 → 6.152541 | 0.691182 → 0.683402 | 0.248244 → 0.244677 | 0.048438 → 0.046277 | False |
| nfl/player_receptions eb | 3437 | 1.322963 → 1.328774 | 0.666355 → 0.666173 | 0.225724 → 0.225674 | 0.027022 → 0.037767 | False |
| nfl/player_reception_yds eb | 3437 | 19.043923 → 19.053784 | 0.661237 → 0.660972 | 0.234206 → 0.234088 | 0.044851 → 0.045902 | False |
| nfl/player_rush_yds eb | 1447 | 19.726546 → 19.794011 | 0.662592 → 0.660228 | 0.235083 → 0.234006 | 0.046058 → 0.045050 | False |
| nfl/player_receptions learned | 3437 | 1.322963 → 1.331809 | 0.666355 → 0.666213 | 0.225724 → 0.225724 | 0.027022 → 0.040511 | False |
| nfl/player_reception_yds learned | 3437 | 19.043923 → 19.074348 | 0.661237 → 0.660820 | 0.234206 → 0.234040 | 0.044851 → 0.046577 | False |
| nfl/player_rush_yds learned | 1447 | 19.726546 → 19.617867 | 0.662592 → 0.656305 | 0.235083 → 0.232220 | 0.046058 → 0.049962 | False |
| nhl/player_shots_on_goal eb | 47230 | 1.011997 → 1.012054 | 0.644894 → 0.644891 | 0.226832 → 0.226829 | 0.006672 → 0.006683 | False |
| nhl/player_shots_on_goal learned | 47230 | 1.011997 → 1.012070 | 0.644894 → 0.644788 | 0.226832 → 0.226783 | 0.006672 → 0.006153 | False |

All full-sample and subset residual/hit/lift confidence intervals and discovery/confirmation metrics are in the JSON. Rejected markets have no runtime artifact and receive zero adjustment.

## Vs real closing lines

NHL points quotes exist but the original vacated study has no NHL points adjustment; no NHL points candidate is tested or wired here.

REAL pregame closing proxies read only from data/odds_hist.db; no network/API calls. odds_hist.eval.contracts reuses outcomes, alias/event matching, latest valid per-book captures, devig and outcome-independent modal strike selection. Captures must precede recorded start by >=5 minutes. These are captured closing proxies, not guaranteed final executable closes.

One modal contract per player/game/market, not one observation per book. Pushes are excluded by contracts before scoring; an unplayed/DNP outcome is not an under. OOS overlap is restricted to the original vacated lab folds, not newly expanded seasons. Conditional discrete probabilities use odds_hist.models.probability (no-push conditioning); continuous yardage retains the production no-atom approximation. Outcome IDs/values must agree with the prior feature panel.

Production and adjustments reuse the exact cached train-only base folds and train-only ridge correction recipe. Both EB and learned candidates are scored, without fitting to real-line outcomes. Pooled discovery+confirmation is descriptive; later confirmation is also shown. Historical family/feature selection was previously examined; this is not blind prospective evidence.

Model side means over when conditional P(over)>=.5, otherwise under, on every matched nonpush contract, without an edge threshold. Hit rate compares to 52.38095% (-110; approximately 52.4%). Priced ROI is flat one-unit profit at the selected contract book (DraftKings, else alphabetically first); fair/devigged ROI pays 1 / consensus no-vig probability for the selected side, a non-executable vig-free diagnostic. These are distinct from selecting the side by model-minus-market edge.

NBA PRA PROXY: sum latest valid P+R+A closing lines for the same event/player/book, requiring all three components and consistent start/home/away. Pass summed quotes through the same modal/matching helper. No actual PRA over/under prices or market probability exist: -110 assumed both ways; priced ROI here is ASSUMED -110 ROI. Fair ROI and market no-vig log loss/Brier are unavailable. Neutral proxy P(over)=.5 is labeled separately; it is not a real PRA market benchmark. Summed component medians need not be the median of PRA.

2000 deterministic date-cluster bootstrap replicates, pooled-contract weighted means, percentile 95% CIs. Tests use one-sided t tests on equal-weight date mean log-loss lift, adjusted priced and fair ROI >0, and adjusted LL versus market (or neutral proxy). BH q=.10 includes every method/market, pooled/discovery/confirmation, full/top-2 subset, all endpoints (incremental LL, priced ROI, market/neutral LL, and fair ROI where real prices exist), plus prior signal-lab and vacated hypotheses. Correlated repeated diagnostics are counted; no new single-market runtime wiring bypasses existing gates.

PRA retention criterion fixed before this diagnostic: both pooled and later-confirmation top-2-out subsets require positive lower-95%-CI assumed -110 ROI, positive lower-95%-CI production-to-adjustment log-loss lift, and ROI BH q<=.10. Failure demotes all PRA vacated runtime use; EB cannot substitute. Absence is still the original box-score known-pregame PROXY ASSUMPTION, not a verified historical injury announcement. Live-profit confidence unknown.

Runtime decision: PRA top-2-out proxy subset does not establish positive -110 ROI and incremental log-loss lift in both pooled and later confirmation date-clustered evidence; research only.

### Full overlap

| Market / method | N | Hit production → adjusted | Adjusted hit 95% CI | ROI priced production → adjusted | Adjusted priced ROI 95% CI | Fair ROI production → adjusted | LL production → adjusted / market | Brier production → adjusted / market | q priced ROI / fair ROI / vs-market LL |
|---|---:|---|---|---|---|---|---|---|---|
| nba/player_points eb | 13328 | 0.51200 → 0.51261 | 0.5049–0.5203 | -0.04423 → -0.04321 | -0.0578–-0.0285 | 0.01689 → 0.01810 | 0.72052 → 0.71555 / 0.6915647897292304 | 0.26129 → 0.25932 / 0.24920923333887007 | 1 / 0.051153438467091444 / 1.0 |
| nba/player_points learned | 13328 | 0.51200 → 0.51268 | 0.5050–0.5203 | -0.04423 → -0.04313 | -0.0574–-0.0290 | 0.01689 → 0.01814 | 0.72052 → 0.71436 / 0.6915647897292304 | 0.26129 → 0.25888 / 0.24920923333887007 | 1 / 0.06784459649305462 / 1.0 |
| nba/player_rebounds eb | 13090 | 0.53942 → 0.53789 | 0.5290–0.5466 | -0.02768 → -0.03118 | -0.0469–-0.0154 | 0.03478 → 0.03122 | 0.70484 → 0.70262 / 0.6858274527905573 | 0.25411 → 0.25323 / 0.246359312513505 | 1 / 0.0021115422516848623 / 1.0 |
| nba/player_rebounds learned | 13090 | 0.53942 → 0.53560 | 0.5274–0.5440 | -0.02768 → -0.03560 | -0.0506–-0.0202 | 0.03478 → 0.02670 | 0.70484 → 0.70207 / 0.6858274527905573 | 0.25411 → 0.25304 / 0.246359312513505 | 1 / 0.008340216843862111 / 1.0 |
| nba/player_assists eb | 12391 | 0.54717 → 0.54677 | 0.5388–0.5550 | -0.03932 → -0.04117 | -0.0552–-0.0265 | 0.02430 → 0.02265 | 0.70136 → 0.69884 / 0.6826718588919284 | 0.25228 → 0.25135 / 0.2448013864870818 | 1 / 0.07389888094635148 / 1.0 |
| nba/player_assists learned | 12391 | 0.54717 → 0.54741 | 0.5390–0.5561 | -0.03932 → -0.04079 | -0.0555–-0.0251 | 0.02430 → 0.02291 | 0.70136 → 0.69793 / 0.6826718588919284 | 0.25228 → 0.25101 / 0.2448013864870818 | 1 / 0.05737502122658186 / 1.0 |
| nba/player_threes eb | 11797 | 0.56904 → 0.56743 | 0.5589–0.5762 | -0.04393 → -0.04868 | -0.0633–-0.0336 | 0.01780 → 0.01289 | 0.68643 → 0.68509 / 0.6705508748814617 | 0.24607 → 0.24549 / 0.23901416333235084 | 1 / 0.18456592394751328 / 1.0 |
| nba/player_threes learned | 11797 | 0.56904 → 0.56938 | 0.5609–0.5782 | -0.04393 → -0.04668 | -0.0616–-0.0314 | 0.01780 → 0.01500 | 0.68643 → 0.68417 / 0.6705508748814617 | 0.24607 → 0.24510 / 0.23901416333235084 | 1 / 0.11534161565094346 / 1.0 |
| nba/player_points_rebounds_assists eb (PRA proxy; -110 assumed) | 12242 | 0.49698 → 0.49755 | 0.4886–0.5062 | -0.05122 → -0.05013 | -0.0673–-0.0337 | unknown | 0.74568 → 0.73904 / unknown | 0.27142 → 0.26879 / unknown | 1 / unavailable / unavailable |
| nba/player_points_rebounds_assists learned (PRA proxy; -110 assumed) | 12242 | 0.49698 → 0.50114 | 0.4920–0.5103 | -0.05122 → -0.04327 | -0.0608–-0.0258 | unknown | 0.74568 → 0.73560 / unknown | 0.27142 → 0.26742 / unknown | 1 / unavailable / unavailable |
| nfl/player_receptions eb | 4397 | 0.53400 → 0.53446 | 0.5191–0.5493 | -0.04205 → -0.04166 | -0.0698–-0.0143 | 0.01848 → 0.01892 | 0.77413 → 0.77202 / 0.6797863070493079 | 0.25863 → 0.25778 / 0.24337831963332524 | 1 / 0.8713083788756817 / 1.0 |
| nfl/player_receptions learned | 4397 | 0.53400 → 0.53491 | 0.5202–0.5488 | -0.04205 → -0.04107 | -0.0682–-0.0147 | 0.01848 → 0.01951 | 0.77413 → 0.77091 / 0.6797863070493079 | 0.25863 → 0.25734 / 0.24337831963332524 | 1 / 0.9844628455809695 / 1.0 |
| nfl/player_reception_yds eb | 4614 | 0.51257 → 0.51170 | 0.4979–0.5261 | -0.03815 → -0.03972 | -0.0658–-0.0124 | 0.02590 → 0.02421 | 0.71999 → 0.71945 / 0.692711729759942 | 0.26185 → 0.26161 / 0.2497871333826751 | 1 / 1.0 / 1.0 |
| nfl/player_reception_yds learned | 4614 | 0.51257 → 0.51474 | 0.5004–0.5294 | -0.03815 → -0.03402 | -0.0610–-0.0061 | 0.02590 → 0.03026 | 0.71999 → 0.71878 / 0.692711729759942 | 0.26185 → 0.26130 / 0.2497871333826751 | 1 / 1.0 / 1.0 |
| nfl/player_rush_yds eb | 1805 | 0.51856 → 0.51967 | 0.4974–0.5407 | -0.02709 → -0.02491 | -0.0663–0.0150 | 0.03810 → 0.04031 | 0.73946 → 0.73701 / 0.6922762214328674 | 0.26757 → 0.26654 / 0.2495711279307528 | 1 / 0.6903950068399429 / 1.0 |
| nfl/player_rush_yds learned | 1805 | 0.51856 → 0.51911 | 0.4973–0.5401 | -0.02709 → -0.02601 | -0.0670–0.0128 | 0.03810 → 0.03917 | 0.73946 → 0.73441 / 0.6922762214328674 | 0.26757 → 0.26601 / 0.2495711279307528 | 1 / 0.8250201718124074 / 1.0 |
| nhl/player_shots_on_goal eb | 2777 | 0.55672 → 0.55636 | 0.5386–0.5745 | -0.03572 → -0.03650 | -0.0683–-0.0038 | 0.02495 → 0.02418 | 0.68708 → 0.68706 / 0.6850919022487449 | 0.24691 → 0.24690 / 0.24598069883043297 | 1 / 0.2699424723699792 / 1.0 |
| nhl/player_shots_on_goal learned | 2777 | 0.55672 → 0.55816 | 0.5404–0.5761 | -0.03572 → -0.03363 | -0.0657–-0.0015 | 0.02495 → 0.02724 | 0.68708 → 0.68697 / 0.6850919022487449 | 0.24691 → 0.24686 / 0.24598069883043297 | 1 / 0.20927858274033737 / 1.0 |
### Top-2 teammate out overlap

| Market / method | N | Hit production → adjusted | Adjusted hit 95% CI | ROI priced production → adjusted | Adjusted priced ROI 95% CI | Fair ROI production → adjusted | LL production → adjusted / market | Brier production → adjusted / market | q priced ROI / fair ROI / vs-market LL |
|---|---:|---|---|---|---|---|---|---|---|
| nba/player_points eb | 2331 | 0.50794 → 0.51223 | 0.4924–0.5325 | -0.05068 → -0.04305 | -0.0808–-0.0060 | 0.00916 → 0.01736 | 0.74374 → 0.72359 / 0.6909026650437641 | 0.27079 → 0.26328 / 0.24887583026721818 | 1 / 0.8800570716553958 / 1.0 |
| nba/player_points learned | 2331 | 0.50794 → 0.51437 | 0.4942–0.5352 | -0.05068 → -0.04004 | -0.0780–-0.0012 | 0.00916 → 0.02082 | 0.74374 → 0.71417 / 0.6909026650437641 | 0.27079 → 0.25955 / 0.24887583026721818 | 1 / 0.579508064216128 / 1.0 |
| nba/player_rebounds eb | 2276 | 0.53559 → 0.53120 | 0.5115–0.5500 | -0.02749 → -0.03778 | -0.0737–-0.0044 | 0.03481 → 0.02424 | 0.71578 → 0.70733 / 0.6889922055451935 | 0.25921 → 0.25593 / 0.24793989457659196 | 1 / 0.6903950068399429 / 1.0 |
| nba/player_rebounds learned | 2276 | 0.53559 → 0.51801 | 0.4977–0.5383 | -0.02749 → -0.06379 | -0.1011–-0.0271 | 0.03481 → -0.00308 | 0.71578 → 0.70668 / 0.6889922055451935 | 0.25921 → 0.25598 / 0.24793989457659196 | 1 / 1.0 / 1.0 |
| nba/player_assists eb | 2158 | 0.53892 → 0.54217 | 0.5222–0.5613 | -0.04067 → -0.03985 | -0.0751–-0.0058 | 0.02214 → 0.02364 | 0.71982 → 0.70878 / 0.6833857474233096 | 0.25999 → 0.25606 / 0.2451532414254576 | 1 / 0.1519146060330661 / 1.0 |
| nba/player_assists learned | 2158 | 0.53892 → 0.53244 | 0.5132–0.5531 | -0.04067 → -0.06120 | -0.0944–-0.0253 | 0.02214 → 0.00068 | 0.71982 → 0.70561 / 0.6833857474233096 | 0.25999 → 0.25510 / 0.2451532414254576 | 1 / 0.6500998343661758 / 1.0 |
| nba/player_threes eb | 2051 | 0.57825 → 0.58020 | 0.5587–0.6011 | -0.01131 → -0.01404 | -0.0504–0.0217 | 0.05334 → 0.05074 | 0.68880 → 0.68326 / 0.6706345926461889 | 0.24670 → 0.24434 / 0.23901394123884942 | 1 / 0.013402721026709554 / 1.0 |
| nba/player_threes learned | 2051 | 0.57825 → 0.57874 | 0.5561–0.6007 | -0.01131 → -0.02224 | -0.0610–0.0157 | 0.05334 → 0.04167 | 0.68880 → 0.68207 / 0.6706345926461889 | 0.24670 → 0.24381 / 0.23901394123884942 | 1 / 0.169869323025085 / 1.0 |
| nba/player_points_rebounds_assists eb (PRA proxy; -110 assumed) | 2119 | 0.48797 → 0.48797 | 0.4676–0.5081 | -0.06843 → -0.06843 | -0.1073–-0.0301 | unknown | 0.76822 → 0.74368 / unknown | 0.28136 → 0.27229 / unknown | 1 / unavailable / unavailable |
| nba/player_points_rebounds_assists learned (PRA proxy; -110 assumed) | 2119 | 0.48797 → 0.49033 | 0.4687–0.5129 | -0.06843 → -0.06392 | -0.1053–-0.0208 | unknown | 0.76822 → 0.73126 / unknown | 0.28136 → 0.26741 / unknown | 1 / unavailable / unavailable |
| nfl/player_receptions eb | 613 | 0.53344 → 0.53181 | 0.4934–0.5691 | -0.03564 → -0.04036 | -0.1098–0.0273 | 0.02846 → 0.02341 | 0.72565 → 0.71574 / 0.6829319434947652 | 0.26369 → 0.25966 / 0.24497402532203946 | 1 / 0.5671642969098896 / 1.0 |
| nfl/player_receptions learned | 613 | 0.53344 → 0.51713 | 0.4717–0.5619 | -0.03564 → -0.07841 | -0.1612–0.0022 | 0.02846 → -0.01759 | 0.72565 → 0.70831 / 0.6829319434947652 | 0.26369 → 0.25675 / 0.24497402532203946 | 1 / 0.8800570716553958 / 1.0 |
| nfl/player_reception_yds eb | 642 | 0.48910 → 0.48754 | 0.4520–0.5225 | -0.08388 → -0.08690 | -0.1541–-0.0205 | -0.02255 → -0.02575 | 0.73309 → 0.73122 / 0.6916118527286439 | 0.26837 → 0.26752 / 0.24923271548638015 | 1 / 1.0 / 1.0 |
| nfl/player_reception_yds learned | 642 | 0.48910 → 0.50467 | 0.4655–0.5434 | -0.08388 → -0.05479 | -0.1292–0.0184 | -0.02255 → 0.00820 | 0.73309 → 0.72618 / 0.6916118527286439 | 0.26837 → 0.26524 / 0.24923271548638015 | 1 / 0.9917563361330034 / 1.0 |
| nfl/player_rush_yds eb | 231 | 0.44156 → 0.44589 | 0.3843–0.5046 | -0.17090 → -0.16309 | -0.2788–-0.0511 | -0.11475 → -0.10639 | 0.78275 → 0.77521 / 0.6916317171376314 | 0.28827 → 0.28480 / 0.24924201478127453 | 1 / 1.0 / 1.0 |
| nfl/player_rush_yds learned | 231 | 0.44156 → 0.45022 | 0.3867–0.5109 | -0.17090 → -0.15415 | -0.2740–-0.0394 | -0.11475 → -0.09794 | 0.78275 → 0.77356 / 0.6916317171376314 | 0.28827 → 0.28557 / 0.24924201478127453 | 1 / 1.0 / 1.0 |
| nhl/player_shots_on_goal eb | 158 | 0.58228 → 0.58861 | 0.5069–0.6605 | -0.00823 → 0.00337 | -0.1408–0.1304 | 0.05443 → 0.06682 | 0.66825 → 0.66794 / 0.6710547964997028 | 0.23771 → 0.23756 / 0.23911056623706456 | 1 / 0.6976052560343762 / 0.9906551902619966 |
| nhl/player_shots_on_goal learned | 158 | 0.58228 → 0.60127 | 0.5241–0.6724 | -0.00823 → 0.02906 | -0.1044–0.1528 | 0.05443 → 0.09413 | 0.66825 → 0.66573 / 0.6710547964997028 | 0.23771 → 0.23654 / 0.23911056623706456 | 0.9918 / 0.4919443057642556 / 0.8800570716553958 |

All -110 ROIs, before/after CIs, paired lift CIs, benchmark CIs, discovery/confirmation tables and coverage/push exclusions are in the JSON `real_closing_lines` section. Market-versus-adjustment comparisons use the same contracts. Evidence that the market prices absence is assessed by whether adjusted no-vig LL and priced ROI beat that benchmark, not by synthetic hit rate alone.

Real-close FDR survivors (still subject to existing gates; no new wiring): none.

FDR-surviving vig-free ROI diagnostics (non-executable; do not imply positive actual-price ROI or better market LL): nba/player_points eb, nba/player_points learned, nba/player_rebounds eb, nba/player_rebounds learned, nba/player_assists eb, nba/player_assists learned, nba/player_threes eb. Sample-specific q-values and CIs are in the JSON.

On every full-overlap single-market candidate, adjusted log loss remains worse than the market no-vig benchmark. Incremental improvement over production therefore does not establish an unpriced absence edge; these results are consistent with absence information already being reflected in the close, without proving causal pricing efficiency.
