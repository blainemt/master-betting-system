# FBQ-601: NCAAB possession-dominance mismatch (elite OREB% vs poor DREB%) -> low-variance floor & Alt-Spread YES 35-70c

**Verdict: NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False; formal tests=384, BH q<=0.05=27, Holm q<=0.05=0; B=2000 gid+ET-date clustered).

## Hypothesis & mechanics
Elite offensive-rebounding teams facing poor defensive-rebounding opponents generate extra possessions, raising their floor and reducing right-tail upset risk. We test whether a strictly causal pre-tip possession-dominance mismatch predicts cover probability for alt-spread YES rungs in the 35-70c band beyond the closing-line-centered Student-t baseline and Kalshi mid.

## Guardrails & data
- Historical NCAAB real-vig audit: `fs_parlay_legs` NCAAB price sources = {'book_game_contract': 68286}; `translated_main_fair` rows = 0 (banned; never used).
- F3 coverage gate = True: quote_time_log unique legs=65,591, ET dates=24 (2026-12-03 00:00:00..2026-12-26 00:00:00); results.jsonl rows=30,802, settled ET dates=23.
- Historical ET dates align with `game_day` (0 mismatches); Nov 28-29 excluded; F3 spread panel rows=12128, mapped games=645, ET dates=17. Real Kalshi asks only; spread<=0.05; exact ceil taker fee; DNP/unsettled excluded.
- Dominance audit: team-box rows=55,602, games=27,801, league OREB%=0.289, league DREB%=0.711; final thresholds q75 OREB%=0.3343, q25 DREB%=0.6832.

## Features & model families
- Strictly prior-date rolling 10-game team features: `oreb_pct`, `dreb_pct`, volumes, trends; focal mismatch `dom_pp = (focal_oreb_pct - league_oreb) + (league_dreb - opp_dreb_pct)`. `dom_pp >= +0.10` = +10pp above-normal mismatch; `elite_poor` = focal OREB% >= train q75 AND opp DREB% <= train q25.
- Official specs: `DOM_SCALE_T` (5), `DOM_LOC_T` (7), `DOM_FULL_T` (7), `DOM_RESID_LOGIT` (7; residual logistic offset over `logit(B1_MARKET_CLOSE_T)`).
- Baselines: `B1_MARKET_CLOSE_T` (closing-line-centered Student-t, train-fold scale/df) for F1/F2; real Kalshi mid and B1 for F3 scoring. Historical Kalshi mid does not exist for NCAAB; reported as unavailable.

## Historical OOS F1/F2 (alt-spread team-perspective grid)
| fold | spec | band | metric | cluster | n | base_loss | model_loss | delta | CI | q_BH | pass |
|---|---|---|---|---|---|---|---|---|---|---|---|
| F1 | DOM_SCALE_T | alt_all | brier | gid | 181824 | 0.15962 | 0.15960 | -0.00002 | [-6.0068557957111775e-05, 1.2073240401093026e-05] | 0.8339533936735336 |  |
| F1 | DOM_SCALE_T | alt_all | brier | date | 181824 | 0.15962 | 0.15960 | -0.00002 | [-6.701683461782122e-05, 1.6206977532172616e-05] | 0.895552223888056 |  |
| F1 | DOM_SCALE_T | alt_35_70 | brier | gid | 34092 | 0.23916 | 0.23916 | +0.00000 | [-2.619415225222528e-05, 2.6539491696445557e-05] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70 | brier | date | 34092 | 0.23916 | 0.23916 | +0.00000 | [-2.8290484473336708e-05, 2.932913752780383e-05] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70_dom10 | brier | gid | 2757 | 0.23745 | 0.23740 | -0.00005 | [-0.0002237038152792838, 0.00010768282950375955] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70_dom10 | brier | date | 2757 | 0.23745 | 0.23740 | -0.00005 | [-0.00022055110939427154, 0.00012035445000077543] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70_elite_poor | brier | gid | 3180 | 0.24074 | 0.24067 | -0.00007 | [-0.0001987438898010314, 5.147372077446261e-05] | 0.895552223888056 |  |
| F1 | DOM_SCALE_T | alt_35_70_elite_poor | brier | date | 3180 | 0.24074 | 0.24067 | -0.00007 | [-0.00020598639139143097, 6.443849620824846e-05] | 0.9211394302848575 |  |
| F1 | DOM_SCALE_T | alt_all | logloss | gid | 181824 | 0.49057 | 0.49045 | -0.00012 | [-0.00025933263980998215, 2.094958033847923e-05] | 0.6678260869565217 |  |
| F1 | DOM_SCALE_T | alt_all | logloss | date | 181824 | 0.49057 | 0.49045 | -0.00012 | [-0.0002817278602167967, 3.954464411758482e-05] | 0.7617114519663245 |  |
| F1 | DOM_SCALE_T | alt_35_70 | logloss | gid | 34092 | 0.67124 | 0.67124 | +0.00000 | [-4.813024196433459e-05, 5.921524298355522e-05] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70 | logloss | date | 34092 | 0.67124 | 0.67124 | +0.00000 | [-6.343379923559916e-05, 6.690357014395591e-05] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70_dom10 | logloss | gid | 2757 | 0.66772 | 0.66761 | -0.00011 | [-0.00046108364855169465, 0.0002295404532375827] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70_dom10 | logloss | date | 2757 | 0.66772 | 0.66761 | -0.00011 | [-0.0004557686441963986, 0.0002701270431258109] | 1.0 |  |
| F1 | DOM_SCALE_T | alt_35_70_elite_poor | logloss | gid | 3180 | 0.67447 | 0.67431 | -0.00016 | [-0.00042812095276473943, 0.00010920277981080636] | 0.895552223888056 |  |
| F1 | DOM_SCALE_T | alt_35_70_elite_poor | logloss | date | 3180 | 0.67447 | 0.67431 | -0.00016 | [-0.00046621812146162533, 0.00012977036382292646] | 0.895552223888056 |  |
| F1 | DOM_LOC_T | alt_all | brier | gid | 181824 | 0.15962 | 0.15965 | +0.00003 | [-0.00010871546558829988, 0.00015142817460389295] | 1.0 |  |
| F1 | DOM_LOC_T | alt_all | brier | date | 181824 | 0.15962 | 0.15965 | +0.00003 | [-7.55909992396439e-05, 0.0001378496435330712] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70 | brier | gid | 34092 | 0.23916 | 0.23923 | +0.00006 | [-0.00019890621444503277, 0.00032706009506795454] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70 | brier | date | 34092 | 0.23916 | 0.23923 | +0.00006 | [-0.0001637717864783761, 0.0002890053693162525] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70_dom10 | brier | gid | 2757 | 0.23745 | 0.23785 | +0.00040 | [-0.0010551876002030058, 0.0019404873298524085] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70_dom10 | brier | date | 2757 | 0.23745 | 0.23785 | +0.00040 | [-0.0009477908181404107, 0.0017284290014222491] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70_elite_poor | brier | gid | 3180 | 0.24074 | 0.24153 | +0.00079 | [-0.00018120522055417013, 0.0018088923175303803] | 0.7304734729409489 |  |
| F1 | DOM_LOC_T | alt_35_70_elite_poor | brier | date | 3180 | 0.24074 | 0.24153 | +0.00079 | [-0.00011050249194180178, 0.0017023353050398195] | 0.6636681659170415 |  |
| F1 | DOM_LOC_T | alt_all | logloss | gid | 181824 | 0.49057 | 0.49065 | +0.00008 | [-0.0002742460118028456, 0.00046288476466986247] | 1.0 |  |
| F1 | DOM_LOC_T | alt_all | logloss | date | 181824 | 0.49057 | 0.49065 | +0.00008 | [-0.00022021201206005596, 0.0003696969375864241] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70 | logloss | gid | 34092 | 0.67124 | 0.67137 | +0.00014 | [-0.00042037289222673983, 0.0007101921913280922] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70 | logloss | date | 34092 | 0.67124 | 0.67137 | +0.00014 | [-0.0003783845198463398, 0.0006203707206941335] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70_dom10 | logloss | gid | 2757 | 0.66772 | 0.66853 | +0.00081 | [-0.0023557140905870444, 0.004002640321240928] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70_dom10 | logloss | date | 2757 | 0.66772 | 0.66853 | +0.00081 | [-0.0021549585249379635, 0.003700586216066667] | 1.0 |  |
| F1 | DOM_LOC_T | alt_35_70_elite_poor | logloss | gid | 3180 | 0.67447 | 0.67615 | +0.00167 | [-0.0005123630670742607, 0.0038049573029434723] | 0.767616191904048 |  |
| F1 | DOM_LOC_T | alt_35_70_elite_poor | logloss | date | 3180 | 0.67447 | 0.67615 | +0.00167 | [-0.00025030430605907714, 0.003522622799534123] | 0.6998853514419261 |  |
| F1 | DOM_FULL_T | alt_all | brier | gid | 181824 | 0.15962 | 0.15965 | +0.00003 | [-0.00010229231680116712, 0.00016108709334788058] | 1.0 |  |
| F1 | DOM_FULL_T | alt_all | brier | date | 181824 | 0.15962 | 0.15965 | +0.00003 | [-8.324017835860692e-05, 0.00013718691517880155] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70 | brier | gid | 34092 | 0.23916 | 0.23924 | +0.00008 | [-0.00018274055860485937, 0.00035180270112489416] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70 | brier | date | 34092 | 0.23916 | 0.23924 | +0.00008 | [-0.00016110691615032195, 0.00032144549305392615] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70_dom10 | brier | gid | 2757 | 0.23745 | 0.23778 | +0.00033 | [-0.0012113965684820178, 0.0018434588498247762] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70_dom10 | brier | date | 2757 | 0.23745 | 0.23778 | +0.00033 | [-0.0010341540955779334, 0.0016215906959761435] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70_elite_poor | brier | gid | 3180 | 0.24074 | 0.24145 | +0.00071 | [-0.0002739666363640918, 0.001695596221275519] | 0.8091089590339966 |  |
| F1 | DOM_FULL_T | alt_35_70_elite_poor | brier | date | 3180 | 0.24074 | 0.24145 | +0.00071 | [-0.00017536224633566, 0.0015913804582217911] | 0.7371552319078556 |  |
| F1 | DOM_FULL_T | alt_all | logloss | gid | 181824 | 0.49057 | 0.49062 | +0.00005 | [-0.0003363915030467954, 0.0004603067912554764] | 1.0 |  |
| F1 | DOM_FULL_T | alt_all | logloss | date | 181824 | 0.49057 | 0.49062 | +0.00005 | [-0.00030123597092780686, 0.0003685463585911805] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70 | logloss | gid | 34092 | 0.67124 | 0.67142 | +0.00018 | [-0.0003841109813888791, 0.0007171151186473713] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70 | logloss | date | 34092 | 0.67124 | 0.67142 | +0.00018 | [-0.00031716962901240814, 0.0006965172663404159] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70_dom10 | logloss | gid | 2757 | 0.66772 | 0.66838 | +0.00066 | [-0.002642987723773574, 0.004052543717788541] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70_dom10 | logloss | date | 2757 | 0.66772 | 0.66838 | +0.00066 | [-0.002025091040294778, 0.0036121426293716902] | 1.0 |  |
| F1 | DOM_FULL_T | alt_35_70_elite_poor | logloss | gid | 3180 | 0.67447 | 0.67597 | +0.00150 | [-0.0005590311632193515, 0.0035550360741469444] | 0.794644931055599 |  |
| F1 | DOM_FULL_T | alt_35_70_elite_poor | logloss | date | 3180 | 0.67447 | 0.67597 | +0.00150 | [-0.0003867684471556987, 0.003348064942059184] | 0.7285848601123167 |  |
| F1 | DOM_RESID_LOGIT | alt_all | brier | gid | 181824 | 0.15962 | 0.15969 | +0.00007 | [-6.142768403031201e-05, 0.00019697259797325843] | 0.9211394302848575 |  |
| F1 | DOM_RESID_LOGIT | alt_all | brier | date | 181824 | 0.15962 | 0.15969 | +0.00007 | [-3.57516853845311e-05, 0.00016911297657248685] | 0.8872982863407006 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70 | brier | gid | 34092 | 0.23916 | 0.23926 | +0.00010 | [-0.00016975668482674698, 0.00035305050650409983] | 1.0 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70 | brier | date | 34092 | 0.23916 | 0.23926 | +0.00010 | [-0.00013326344715265063, 0.00032245118486983284] | 1.0 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70_dom10 | brier | gid | 2757 | 0.23745 | 0.23784 | +0.00039 | [-0.0009329029519616173, 0.0016722281109928974] | 1.0 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70_dom10 | brier | date | 2757 | 0.23745 | 0.23784 | +0.00039 | [-0.0007524229062098782, 0.0015730361356534124] | 1.0 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70_elite_poor | brier | gid | 3180 | 0.24074 | 0.24149 | +0.00075 | [-0.00022551201426304846, 0.0017177544881232696] | 0.767616191904048 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70_elite_poor | brier | date | 3180 | 0.24074 | 0.24149 | +0.00075 | [-8.208730782587224e-05, 0.0015638514432733412] | 0.6636681659170415 |  |
| F1 | DOM_RESID_LOGIT | alt_all | logloss | gid | 181824 | 0.49057 | 0.49078 | +0.00020 | [-0.00015628330259920013, 0.0005870334639668705] | 0.895552223888056 |  |
| F1 | DOM_RESID_LOGIT | alt_all | logloss | date | 181824 | 0.49057 | 0.49078 | +0.00020 | [-9.684723880580962e-05, 0.0004957838229901872] | 0.8339533936735336 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70 | logloss | gid | 34092 | 0.67124 | 0.67145 | +0.00021 | [-0.0003446542770228679, 0.0007688453490252654] | 1.0 |  |
| F1 | DOM_RESID_LOGIT | alt_35_70 | logloss | date | 34092 | 0.67124 | 0.67145 | +0.00021 | [-0.00029651623744939286, 0.0007135303642282064] | 0.9989898667687434 |  |

(Showing 60 of 128 hist test rows; full list in JSON.)

## F3 real Kalshi scoring (alt-spread YES, ET slate_date)
| spec | baseline | band | metric | cluster | n | base_loss | model_loss | delta | CI | q_BH |
|---|---|---|---|---|---|---|---|---|---|---|
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70 | brier | date | 273 | 0.24710 | 0.24718 | +0.00009 | [-0.0014839605711111715, 0.0016881970000807822] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70 | brier | gid | 273 | 0.24710 | 0.24718 | +0.00009 | [-0.0017481195998909577, 0.0019032288543980053] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70 | brier | date | 273 | 0.24710 | 0.24701 | -0.00009 | [-0.0017845684715070542, 0.0015216290008063735] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70 | brier | gid | 273 | 0.24710 | 0.24701 | -0.00009 | [-0.0019244052909937219, 0.001725635808802653] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70 | brier | date | 273 | 0.24710 | 0.24683 | -0.00027 | [-0.0017425736394314458, 0.0012747270040178928] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70 | brier | gid | 273 | 0.24710 | 0.24683 | -0.00027 | [-0.001783940264671918, 0.0013594875810266152] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70 | brier | date | 273 | 0.24710 | 0.24727 | +0.00018 | [-0.0003157346937201282, 0.0007455654818768395] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70 | brier | gid | 273 | 0.24710 | 0.24727 | +0.00018 | [-0.00028252375421284796, 0.0006750421157109762] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70 | logloss | date | 273 | 0.68880 | 0.68901 | +0.00021 | [-0.003104480273136023, 0.003794004403912223] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70 | logloss | gid | 273 | 0.68880 | 0.68901 | +0.00021 | [-0.0035304464855402434, 0.004164380733092342] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70 | logloss | date | 273 | 0.68880 | 0.68865 | -0.00015 | [-0.0035833353769861957, 0.0033105193714684784] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70 | logloss | gid | 273 | 0.68880 | 0.68865 | -0.00015 | [-0.0041078527664516135, 0.0037377119486916833] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70 | logloss | date | 273 | 0.68880 | 0.68824 | -0.00056 | [-0.0037784640447388255, 0.0025982114122237066] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70 | logloss | gid | 273 | 0.68880 | 0.68824 | -0.00056 | [-0.004019936831756971, 0.002607142247345155] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70 | logloss | date | 273 | 0.68880 | 0.68917 | +0.00037 | [-0.0008404401302950334, 0.0017061026326244991] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70 | logloss | gid | 273 | 0.68880 | 0.68917 | +0.00037 | [-0.0006248666158523605, 0.0014863031462972643] | 1.0 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70 | brier | date | 273 | 0.24494 | 0.24718 | +0.00225 | [-0.002990144552983436, 0.009109429392588134] | 1.0 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70 | brier | gid | 273 | 0.24494 | 0.24718 | +0.00225 | [-0.0032097567657761493, 0.008069997509900801] | 1.0 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70 | brier | date | 273 | 0.24494 | 0.24701 | +0.00207 | [-0.0033854657927080718, 0.008923640374081162] | 1.0 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70 | brier | gid | 273 | 0.24494 | 0.24701 | +0.00207 | [-0.0035890508319864293, 0.008081696755078499] | 1.0 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70 | brier | date | 273 | 0.24494 | 0.24683 | +0.00189 | [-0.003172525111239933, 0.008328383931432627] | 1.0 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70 | brier | gid | 273 | 0.24494 | 0.24683 | +0.00189 | [-0.003545911439945504, 0.007542968233702542] | 1.0 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70 | brier | date | 273 | 0.24494 | 0.24727 | +0.00234 | [-0.0032979124000550365, 0.008497713753480716] | 1.0 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70 | brier | gid | 273 | 0.24494 | 0.24727 | +0.00234 | [-0.003047509959965412, 0.007859992826246715] | 1.0 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70 | logloss | date | 273 | 0.68366 | 0.68901 | +0.00536 | [-0.005256838782193282, 0.021014767924227958] | 1.0 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70 | logloss | gid | 273 | 0.68366 | 0.68901 | +0.00536 | [-0.007946925019984187, 0.018732864976631836] | 1.0 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70 | logloss | date | 273 | 0.68366 | 0.68865 | +0.00499 | [-0.006776828703099138, 0.019772614912861523] | 1.0 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70 | logloss | gid | 273 | 0.68366 | 0.68865 | +0.00499 | [-0.007398038524537552, 0.01803601764190247] | 1.0 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70 | logloss | date | 273 | 0.68366 | 0.68824 | +0.00458 | [-0.006646805693916601, 0.019204176114835488] | 1.0 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70 | logloss | gid | 273 | 0.68366 | 0.68824 | +0.00458 | [-0.007919605976218314, 0.01664072909843483] | 1.0 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70 | logloss | date | 273 | 0.68366 | 0.68917 | +0.00551 | [-0.0063599171001424955, 0.020469250765023712] | 0.9989898667687434 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70 | logloss | gid | 273 | 0.68366 | 0.68917 | +0.00551 | [-0.0060267268129151185, 0.017574883064302996] | 0.9989898667687434 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | date | 77 | 0.24497 | 0.24604 | +0.00107 | [-0.0022124495619844572, 0.005026770254478921] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | gid | 77 | 0.24497 | 0.24604 | +0.00107 | [-0.004601144062516817, 0.006824633761920725] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | date | 77 | 0.24497 | 0.24584 | +0.00087 | [-0.002271998300044588, 0.004790097457801346] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | gid | 77 | 0.24497 | 0.24584 | +0.00087 | [-0.004431453168616104, 0.006187786020683038] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | date | 77 | 0.24497 | 0.24508 | +0.00011 | [-0.0027749792701390564, 0.003707580543647992] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | gid | 77 | 0.24497 | 0.24508 | +0.00011 | [-0.004623405839390444, 0.004745853552792322] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | date | 77 | 0.24497 | 0.24519 | +0.00022 | [-0.001127783064238015, 0.001756756747601524] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | brier | gid | 77 | 0.24497 | 0.24519 | +0.00022 | [-0.0009624969543540146, 0.0015867881489580475] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | date | 77 | 0.68531 | 0.68773 | +0.00242 | [-0.004629881887299698, 0.011022420318589021] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | gid | 77 | 0.68531 | 0.68773 | +0.00242 | [-0.009963496815272633, 0.013239107595762701] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | date | 77 | 0.68531 | 0.68733 | +0.00202 | [-0.005111471666358983, 0.01122081383696958] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | gid | 77 | 0.68531 | 0.68733 | +0.00202 | [-0.010030268268254407, 0.013773127077493886] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | date | 77 | 0.68531 | 0.68562 | +0.00030 | [-0.006120088928165948, 0.008427741879025761] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | gid | 77 | 0.68531 | 0.68562 | +0.00030 | [-0.00992617547379009, 0.010551418572350972] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | date | 77 | 0.68531 | 0.68579 | +0.00048 | [-0.0024923920595051477, 0.00399229247886781] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_dom10 | logloss | gid | 77 | 0.68531 | 0.68579 | +0.00048 | [-0.002156077065976225, 0.0035787154679143263] | 1.0 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70_dom10 | brier | date | 77 | 0.23858 | 0.24604 | +0.00746 | [-0.005004998953536359, 0.023523689363297955] | 0.895552223888056 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70_dom10 | brier | gid | 77 | 0.23858 | 0.24604 | +0.00746 | [-0.005090274883571462, 0.02012255468167592] | 0.895552223888056 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70_dom10 | brier | date | 77 | 0.23858 | 0.24584 | +0.00726 | [-0.004829839402887386, 0.02393466027149068] | 0.895552223888056 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70_dom10 | brier | gid | 77 | 0.23858 | 0.24584 | +0.00726 | [-0.004693203356561055, 0.02015705241822667] | 0.895552223888056 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70_dom10 | brier | date | 77 | 0.23858 | 0.24508 | +0.00650 | [-0.005457801900040287, 0.022743567046203447] | 0.9451990422699099 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70_dom10 | brier | gid | 77 | 0.23858 | 0.24508 | +0.00650 | [-0.005968590639289909, 0.018931590941269488] | 0.9333515060651492 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70_dom10 | brier | date | 77 | 0.23858 | 0.24519 | +0.00661 | [-0.004039995106376597, 0.02090535578795637] | 0.9211394302848575 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70_dom10 | brier | gid | 77 | 0.23858 | 0.24519 | +0.00661 | [-0.005071900430397678, 0.01776589025449523] | 0.895552223888056 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70_dom10 | logloss | date | 77 | 0.67058 | 0.68773 | +0.01715 | [-0.010115511559009888, 0.05162634878050363] | 0.895552223888056 |
| DOM_FULL_T | KALSHI_MID_YES | alt_35_70_dom10 | logloss | gid | 77 | 0.67058 | 0.68773 | +0.01715 | [-0.010028380717943389, 0.046957837659242115] | 0.895552223888056 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70_dom10 | logloss | date | 77 | 0.67058 | 0.68733 | +0.01675 | [-0.00915653219395931, 0.05362456133755386] | 0.895552223888056 |
| DOM_LOC_T | KALSHI_MID_YES | alt_35_70_dom10 | logloss | gid | 77 | 0.67058 | 0.68733 | +0.01675 | [-0.010241913925717414, 0.04580254904964851] | 0.895552223888056 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70_dom10 | logloss | date | 77 | 0.67058 | 0.68562 | +0.01503 | [-0.012138089027767435, 0.050662167287490026] | 0.9333515060651492 |
| DOM_RESID_LOGIT | KALSHI_MID_YES | alt_35_70_dom10 | logloss | gid | 77 | 0.67058 | 0.68562 | +0.01503 | [-0.010897107610035985, 0.040981755024943896] | 0.9044521217652044 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70_dom10 | logloss | date | 77 | 0.67058 | 0.68579 | +0.01521 | [-0.010047874354579869, 0.04680738577175326] | 0.895552223888056 |
| DOM_SCALE_T | KALSHI_MID_YES | alt_35_70_dom10 | logloss | gid | 77 | 0.67058 | 0.68579 | +0.01521 | [-0.009618517935168634, 0.039577997629262944] | 0.895552223888056 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | date | 60 | 0.23293 | 0.23364 | +0.00070 | [-0.0035176434665979985, 0.005013665425424586] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | gid | 60 | 0.23293 | 0.23364 | +0.00070 | [-0.003204468592164681, 0.004696222304890748] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | date | 60 | 0.23293 | 0.23415 | +0.00121 | [-0.0033904182501917845, 0.006554866402496575] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | gid | 60 | 0.23293 | 0.23415 | +0.00121 | [-0.0029646738560477268, 0.0052650113785869] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | date | 60 | 0.23293 | 0.23337 | +0.00044 | [-0.0028638227134120957, 0.004056669055990503] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | gid | 60 | 0.23293 | 0.23337 | +0.00044 | [-0.002726608941821546, 0.003455311764620601] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | date | 60 | 0.23293 | 0.23246 | -0.00047 | [-0.0019484925922087645, 0.000601478496453582] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | brier | gid | 60 | 0.23293 | 0.23246 | -0.00047 | [-0.0013695949677173078, 0.00045577427795753605] | 0.9333515060651492 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | date | 60 | 0.66143 | 0.66303 | +0.00160 | [-0.007424858310694046, 0.010885453779540573] | 1.0 |
| DOM_FULL_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | gid | 60 | 0.66143 | 0.66303 | +0.00160 | [-0.007004525721823074, 0.009775061423189785] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | date | 60 | 0.66143 | 0.66433 | +0.00290 | [-0.00836436406022809, 0.014270577973007305] | 1.0 |
| DOM_LOC_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | gid | 60 | 0.66143 | 0.66433 | +0.00290 | [-0.007057172503435303, 0.012324114165626785] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | date | 60 | 0.66143 | 0.66252 | +0.00109 | [-0.006288360038362734, 0.009099933618097512] | 1.0 |
| DOM_RESID_LOGIT | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | gid | 60 | 0.66143 | 0.66252 | +0.00109 | [-0.005729419350985358, 0.008006430985620813] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | date | 60 | 0.66143 | 0.66026 | -0.00118 | [-0.004538739712631517, 0.0013931639366683494] | 1.0 |
| DOM_SCALE_T | B1_MARKET_CLOSE_T | alt_35_70_elite_poor | logloss | gid | 60 | 0.66143 | 0.66026 | -0.00118 | [-0.003243656391932029, 0.0010157790001340964] | 0.9666277972125049 |

(Showing 80 of 128 F3 scoring rows; full list in JSON.)

## F3 real-ask taker ROI arms (YES, alt-spread 35-70c, exact ceil fee)
| spec | arm | n | games | dates | avg_ask | hit | net_ROI | CI_gid | CI_date | status |
|---|---|---|---|---|---|---|---|---|---|---|
| DOM_SCALE_T | TRIG_DOM10 | 77 | 54 | 16 | 0.526 | 0.494 | -0.0957 | [-0.36059190595441637, 0.154961271353666] | [-0.30266207922091176, 0.11337038897960884] | ok |
| DOM_SCALE_T | TRIG_ELITEPOOR | 60 | 40 | 14 | 0.531 | 0.450 | -0.1833 | [-0.4358759263582266, 0.09157215341368086] | [-0.5401729153262292, 0.16814921945679007] | ok |
| DOM_SCALE_T | ALL_EV0 | 61 | 49 | 15 | 0.537 | 0.443 | -0.2052 | [-0.4606109774852992, 0.06708393957958413] | [-0.3891852048830745, 0.006348295966193645] | ok |
| DOM_SCALE_T | DOM10_EV0 | 15 | 11 | 10 | 0.555 | 0.333 | -0.4200 |  |  | skipped_n<20 |
| DOM_SCALE_T | ELITEPOOR_EV0 | 18 | 12 | 9 | 0.579 | 0.556 | -0.0732 |  |  | skipped_n<20 |
| DOM_SCALE_T | ALL_EV02 | 28 | 20 | 13 | 0.584 | 0.393 | -0.3495 | [-0.6991711928535033, 0.028817730695664893] | [-0.7805573385794253, 0.01183855552195388] | ok |
| DOM_LOC_T | TRIG_DOM10 | 77 | 54 | 16 | 0.526 | 0.494 | -0.0957 | [-0.35951540442291324, 0.15186119092898015] | [-0.309822564030293, 0.11246035100258957] | ok |
| DOM_LOC_T | TRIG_ELITEPOOR | 60 | 40 | 14 | 0.531 | 0.450 | -0.1833 | [-0.44991394043862987, 0.08475890158980413] | [-0.5384191787021727, 0.1408655960997341] | ok |
| DOM_LOC_T | ALL_EV0 | 71 | 56 | 16 | 0.548 | 0.493 | -0.1317 | [-0.3603146108286615, 0.11775148261319646] | [-0.285725370222577, 0.009890409602984599] | ok |
| DOM_LOC_T | DOM10_EV0 | 24 | 19 | 12 | 0.575 | 0.417 | -0.2997 | [-0.6525964325160626, 0.12547789921984637] | [-0.642234219269103, 0.05793780407846017] | ok |
| DOM_LOC_T | ELITEPOOR_EV0 | 26 | 17 | 11 | 0.594 | 0.577 | -0.0607 | [-0.4404263567103194, 0.38718534194095555] | [-0.6573053883782287, 0.42377146586783954] | ok |
| DOM_LOC_T | ALL_EV02 | 38 | 29 | 15 | 0.567 | 0.395 | -0.3274 | [-0.6406241523838891, -0.0004754232045016295] | [-0.6216248163056675, -0.02091466815393233] | ok |
| DOM_FULL_T | TRIG_DOM10 | 77 | 54 | 16 | 0.526 | 0.494 | -0.0957 | [-0.3547027393508056, 0.1642064945571187] | [-0.3197278911564626, 0.11111111111111109] | ok |
| DOM_FULL_T | TRIG_ELITEPOOR | 60 | 40 | 14 | 0.531 | 0.450 | -0.1833 | [-0.44944291866361574, 0.07914882668763767] | [-0.5376784866608589, 0.16851815432600326] | ok |
| DOM_FULL_T | ALL_EV0 | 69 | 54 | 16 | 0.551 | 0.478 | -0.1631 | [-0.40015745501546185, 0.07090476403527803] | [-0.34775615972218865, 0.02160232882196768] | ok |
| DOM_FULL_T | DOM10_EV0 | 24 | 18 | 12 | 0.581 | 0.417 | -0.3070 | [-0.6942221949066365, 0.10268792262381703] | [-0.7177639157444359, 0.09824739019369884] | ok |
| DOM_FULL_T | ELITEPOOR_EV0 | 25 | 17 | 11 | 0.594 | 0.560 | -0.0879 | [-0.45802308083176985, 0.360639761522586] | [-0.6459110398705411, 0.3950527935109432] | ok |
| DOM_FULL_T | ALL_EV02 | 39 | 30 | 15 | 0.568 | 0.436 | -0.2583 | [-0.5730327180811062, 0.07439186311596535] | [-0.5220408852139276, 0.011282116340924055] | ok |
| DOM_RESID_LOGIT | TRIG_DOM10 | 77 | 54 | 16 | 0.526 | 0.494 | -0.0957 | [-0.35638984951142233, 0.17981019981339633] | [-0.3084842075689282, 0.11614010682681436] | ok |
| DOM_RESID_LOGIT | TRIG_ELITEPOOR | 60 | 40 | 14 | 0.531 | 0.450 | -0.1833 | [-0.4524631467725304, 0.08768121292023724] | [-0.5253252853752263, 0.17287272595491754] | ok |
| DOM_RESID_LOGIT | ALL_EV0 | 68 | 54 | 16 | 0.550 | 0.456 | -0.2000 | [-0.42171546915390556, 0.04661494459736371] | [-0.3825428956343231, -0.026674349648452483] | ok |
| DOM_RESID_LOGIT | DOM10_EV0 | 22 | 17 | 12 | 0.578 | 0.364 | -0.3916 | [-0.7614930204889117, 0.0256629597946962] | [-0.7483796799946444, 0.01673567712998346] | ok |
| DOM_RESID_LOGIT | ELITEPOOR_EV0 | 24 | 16 | 11 | 0.591 | 0.542 | -0.1138 | [-0.5382889529232051, 0.34184480141664536] | [-0.6313786834650996, 0.40995114570566066] | ok |
| DOM_RESID_LOGIT | ALL_EV02 | 35 | 27 | 14 | 0.577 | 0.429 | -0.2826 | [-0.5974172064922217, 0.06292522217733529] | [-0.599066804178588, 0.016139363260257653] | ok |

## Maker fill-conditional diagnostic
- shadow spread rows=1743, matched arms=14, AS tests=28, dates=['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-21'].
- maker_fill_simulator.standardize_shadow_cache + cell_stats on fbq404_work/shadow_sim.parquet; strict min ask <= L at bid and bid+1c; shadow cache has 10 ET dates (<15) so maker/AS arms are auxiliary diagnostics only.

## Verification
- frozen_evaluator: variant=F3_DOM_RESID_LOGIT|ALL_EV0_taker, n=68, metrics={'n': 68, 'brier': 0.2617659946518772, 'brier_model': 0.2617659946518772, 'brier_market': 0.25026323529411765, 'brier_skill_vs_market': -0.045962641473251686, 'log_loss': 0.7215815059236611, 'ece_10bin': 0.13934677729945127, 'roi_pre_fee': -0.17493674179956073, 'roi_post_fee': -0.20385551926167342, 'hit_rate': 0.45588235294117646, 'p_value_roi_post_fee_le0': 0.9490254872563718}.
- blind_recompute: {'result': 'PROMOTE_OK', 'tol': 0.01, 'n_recomputed': 68, 'split': {'status': 'CLEAN', 'checks': ['dates parseable (2026-12-03 .. 2026-12-23)']}, 'comparisons': [{'claim_path': 'n', 'metric': 'n', 'claimed_raw': 68, 'claimed': 68.0, 'units': 'count', 'recomputed': 68, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'brier', 'metric': 'brier', 'claimed_raw': 0.2617659946518772, 'claimed': 0.2617659946518772, 'units': 'fraction', 'recomputed': 0.2617659946518772, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'log_loss', 'metric': 'log_loss', 'claimed_raw': 0.7215815059236611, 'claimed': 0.7215815059236611, 'units': 'fraction', 'recomputed': 0.7215815059236611, 'diff': 0.0, 'status': 'MATCH'}, {'claim_path': 'roi_post_fee', 'metric': 'roi_post_fee', 'claimed_raw': -0.20385551926167342, 'claimed': -0.20385551926167342, 'units': 'fraction', 'recomputed': -0.20385551926167342, 'diff': 0.0, 'status': 'MATCH'}], 'blocks': [], 'notes': ["split column 'split' has no recognizable train/test labels (labels seen: f3)"], 'recomputed': {'harness_version': 'frozen_evaluator/1.0.0', 'n': 68, 'columns_used': {'date': 'date', 'outcome': 'outcome', 'p_market': 'p_market', 'p_model': 'p_model', 'split': 'split', 'group': 'gid'}, 'hit_rate': 0.45588235294117646, 'hit_rate_wilson95': [0.34304882927391533, 0.5734339357131498], 'prob_source': 'p_model', 'n_prob': 68, 'brier': 0.2617659946518772, 'log_loss': 0.7215815059236611, 'ece_10bin': 0.13934677729945127, 'brier_model': 0.2617659946518772, 'brier_market': 0.25026323529411765, 'brier_skill_vs_market': -0.045962641473251686, 'log_loss_market': 0.6951527900709554, 'stake': 'flat_$1', 'liquidity_default': 'taker', 'fee_series_default': 'standard', 'n_priced': 68, 'fees_total_usd': 2.4699999999999993, 'capital_pre_fee_usd': 68.0, 'pnl_pre_fee_usd': -11.89569844237013, 'pnl_post_fee_usd': -14.365698442370128, 'roi_pre_fee': -0.17493674179956073, 'roi_post_fee': -0.20385551926167342, 'roi_one_contract_pre_fee': -0.1709013105108318, 'roi_one_contract_post_fee': -0.19999999999999998, 'roi_post_fee_boot95_row': [-0.4052558337067111, 0.012415858963256981], 'p_value_roi_post_fee_le0_row': 0.9660339660339661, 'roi_post_fee_boot95_cluster': [-0.4178094316766961, 0.033232720770125866], 'cluster_col': 'gid', 'n_clusters': 54, 'n_effective_cluster': 47.183673469387756, 'p_value_roi_post_fee_le0': 0.951048951048951, 'dates_unparseable': 0, 'date_min': '2026-12-03 00:00:00+00:00', 'date_max': '2026-12-23 00:00:00+00:00', 'dropped_rows': {'outcome_missing': 0, 'price_invalid': 0}}, 'harness_version': 'frozen_evaluator/1.0.0'}.

## Gates
```json
{
  "EDGE": false,
  "DEPLOYABLE_FIX": false,
  "hist_pass_F1": false,
  "hist_pass_F2": false,
  "hist_pass_matched": false,
  "n_hist_pass_tests": 0,
  "matched_hist_specs": [],
  "f3_score_pass_both": false,
  "f3_score_pass_b1": false,
  "f3_score_pass_mid": false,
  "f3_score_pass_both_keys": [],
  "adverse_sel_reduction_pass": false,
  "n_as_pass": 0,
  "f3_roi_pass_both": false,
  "n_f3_roi_pass_both": 0,
  "f3_roi_pass_aux": [],
  "f3_roi_pass_both_examples": [],
  "maker_min_fill": 20,
  "note": "EDGE = matched F1&F2 OOS Brier/logloss improvement vs B1_MARKET_CLOSE_T (BH q<=0.05, both gid and ET-date clusters) AND positive net-of-fee real-ask taker ROI on F3 across 15+ ET dates (gid & date cluster CIs >0, BH q<=0.05). DEPLOYABLE_FIX = matched F1&F2 hist improvement AND (F3 score beats BOTH B1 and Kalshi mid at q<=0.05 OR AS reduction at q<=0.05). Historical NCAAB Kalshi mid unavailable; F1/F2 gate vs closing-line B1 only."
}
```

## Why it missed / next hypothesis
- No matched F1&F2 OOS Brier/logloss improvement over B1_MARKET_CLOSE_T at BH q<=0.05 and/or no positive real-ask F3 ROI on 15+ ET dates; see gates/tests.
- Next: Test play-by-play second-chance points and offensive-rebound sequencing conditional on in-game shooting variance, using only pre-tip rolling team rates with a separate 15+ ET-date F3 real-ask alt-spread panel.

## Limitations
- Historical F1/F2 evaluate a synthetic closing-line-centered alt-spread rung grid (no historical NCAAB Kalshi mid exists); the baseline is B1_MARKET_CLOSE_T. F3 alt-spread rungs are mapped via ET date/token/team fuzzy matching with outcome-agreement filtering; real Kalshi asks have spread<=0.05. The shadow maker cache covers only 10 ET dates (<15), so maker/AS tests are auxiliary diagnostics and cannot satisfy the 15+ ET-date F3 gate. F3 alt-spread YES 35-70c has 273 rows over 17 ET dates (dom10=77, elite_poor=60), so trigger-band F3 tests and ROI arms are low-power. Rolling box-score priors do not observe in-game rebounding sequencing or opponent injury/rotation changes.

## Artifacts
- Script: `/workspace/master-betting/research/freebuff_runs/fbq601_ncaab_oreb_mismatch_possession_dominance_alt_spread.py`
- JSON: `/workspace/master-betting/research/freebuff_runs/fbq601_ncaab_oreb_mismatch_possession_dominance_alt_spread.json`
- MD: `/workspace/master-betting/research/freebuff_runs/fbq601_ncaab_oreb_mismatch_possession_dominance_alt_spread.md`
- Runtime: 80.7s
