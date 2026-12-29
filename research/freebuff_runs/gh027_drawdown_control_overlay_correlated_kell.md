# GH-027: Path-Dependent Drawdown Controls for Correlated Fractional-Kelly Parlay Portfolios

Research only (derived parquet/CSV/JSONL; odds_hist.db opened read-only URI only).

## 1. Verdict and protocol
- Verdict: **NO EDGE**
- F3 coverage gate: PASS (ET dates=23, model_p ticker-sides=54141; selected F3 legs=6721 on 20 dates)
- EDGE criteria pass=False; deployable-fix criteria pass=False; edge_winners=[]; deploy_winners=[]
- Interpretation: stop-loss/kill-switch/max-hold reduce maxDD and ruin mainly by halting negative-edge trading; net ROI degrades versus no-overlay and stays below -0.15 on the surviving tickets, so no overlay meets deployable-fix criteria. No config has positive OOS fee+RFQ-adjusted net ROI CI.
- Kelly fractions: [0.1, 0.25, 0.5]; overlays: ['no_overlay', 'max_position_cap', 'stop_loss', 'take_profit', 'max_hold', 'kill_switch']; edge uncertainty: 25% model-edge shrink for staking only (p_eff=ask+0.75*(p-ask)).
- Fees: exact ceil taker fee ceil(0.07*q*(1-q)*100)/100; RFQ canonical cost multiplier=1.0235 (harsh all-combo median=1.3688).
- Bootstrap: B=5000 moving circular date-block (block=5) with path-dependent re-simulation; B=5000 game-cluster bootstrap for ticket ROI.

## 2. Inputs, causality and dependence
- Historical legs: `fs_parlay_legs.parquet` real-vig only (NBA `consensus_main` normal p from `f_mean/f_sd`; NCAAB `book_game_contract` `f_p_model`); `translated_main_fair` excluded.
- Folds: F1 test 2024-25 NBA (train 2023-24); F2 test 2025-26 NBA+NCAAB (train 2023-24/2024-25); F3 Dec-2026 real Kalshi diagnostic (train 2023-24..2025-26).
- `odds_hist.db` read-only audit: tables=['events', 'prop_lines', 'ledger', 'runs']; prop_lines rows={'americanfootball_nfl': 144692, 'basketball_nba': 480392, 'icehockey_nhl': 64828}; no outcome table (outcome legs from fs_* panels).
- `fs_nfl_dataset.parquet`/`fs_nhl_dataset.parquet` audited for multi-season coverage: {'exists': True, 'rows': 121778}, {'exists': True, 'rows': 161297}; their `book_contract` rows in fs_parlay_legs lack causal model probabilities (fair only), so candidate legs use NBA/NCAAB causal model p (no fake fair-as-model edge).
- corr_legs auxiliary dependence nba: same_player_cross_stat=0.172012 (pairs=2269), same_game_other=-0.0109712 (pairs=36634)
- corr_legs auxiliary dependence ncaab: same_player_cross_stat=0.254772 (pairs=4336), same_game_other=None (pairs=0)
- corr_legs auxiliary dependence nhl: same_player_cross_stat=-0.862056 (pairs=3), same_game_other=-0.108957 (pairs=45)
- dabble_hedge_legs auxiliary dependence nba: same_player_cross_stat=0.340683 (pairs=18), same_game_other=0.0156039 (pairs=526)
- dabble_hedge_legs auxiliary dependence nfl: same_player_cross_stat=None (pairs=0), same_game_other=-0.0434773 (pairs=46)
- dabble_hedge_legs auxiliary dependence nhl: same_player_cross_stat=0.501619 (pairs=7), same_game_other=0.0708612 (pairs=335)
- Training-only rho F1: NBA: sp=0.169281, sg=-0.00122519, xg=0.00232112
- Training-only rho F2: NBA: sp=0.162204, sg=-0.00351161, xg=0.00117982; NCAAB: sp=0, sg=0.094037, xg=0.000967198
- Training-only rho F3: NBA: sp=0.163543, sg=-0.00367388, xg=0.00120987; NCAAB: sp=0, sg=0.100713, xg=0.000152133

## 3. RFQ fill/fair haircuts and maker adverse selection
- `real_kalshi_combos.jsonl`: n_fill_to_fair=64, all-combo cut median=1.36882, p10=1.0235, p90=3.11147; <=20-leg n=12 median=1.02355
- `rfq_fills.csv`: credible=164, <=10-leg n=10, median cut=1.03532
- Quote-time log ask/mid median=1.02564 (n=2765148); quote-log spread is audited, not double-counted.
- Combined small-ticket cut n=22, median canonical=1.02355, bootstrap draws per replicate from this empirical set.
- Maker adverse-selection bid: n_fill=1260, E[y|fill]=0.526984, E[y|unfill]=0.502578, adverse_pp=2.44065
- Maker adverse-selection bid+1c: n_fill=6686, E[y|fill]=0.502393, E[y|unfill]=0.512262, adverse_pp=-0.986852
- No maker-priced ROI/EDGE claim; maker check is a required diagnostic audit only.

## 4. Out-of-season fold results (point metrics and bootstrap CIs)
### F1 (162 dates, 3209 tickets: 1943 singles + 1266 parlays)

| Fraction | Overlay | E[log W] point | E[log W] CI95 | maxDD point | maxDD CI95 | ruin boot | goal boot | ROI point | ROI CI95 (game) |
|---|---|---:|---|---:|---|---:|---:|---:|---|
| 0.1 | no_overlay | -1.6637 | [-6.948489060600511, 1.0852301534246094] | 0.810563 | [0.5334411659623806, 0.9990437532260219] | 0.0546 | 0.123 | -0.102574 | [-0.19282629208459443, 0.058378515975942215] |
| 0.1 | max_position_cap | -1.6637 | [-6.948489060600511, 1.0852301534246094] | 0.810563 | [0.5334411659623806, 0.9990437532260219] | 0.0546 | 0.123 | -0.102574 | [-0.19370469056516088, 0.05727890795680741] |
| 0.1 | stop_loss | -0.244964 | [-0.30043620071629085, 0.4942878782538712] | 0.217268 | [0.20087178105632722, 0.26580949462563797] | 0 | 0.0312 | -0.237893 | [-0.6067876433176529, 0.32340258026777874] |
| 0.1 | take_profit | -1.6637 | [-6.948489060600511, 0.7175661423899174] | 0.810563 | [0.23080330950203964, 0.9990437532260219] | 0.0546 | 0.0532 | -0.102574 | [-0.18954902834973808, 0.06292278806535859] |
| 0.1 | max_hold | -0.521614 | [-1.4176749065426058, 0.6102540151661521] | 0.53575 | [0.28010918510870625, 0.7583251549576202] | 0 | 0.064 | -0.259355 | [-0.537104345216272, 0.16708238028773584] |
| 0.1 | kill_switch | -0.475837 | [-0.5053473485560389, 0.612531292983202] | 0.378635 | [0.35080171775451646, 0.4041689264104566] | 0 | 0.067 | -0.31442 | [-0.6048794832245212, 0.0739348724651159] |
| 0.25 | no_overlay | -6.01725 | [-7.131709401915987, 0.4612839341482271] | 0.997564 | [0.9133954641743579, 0.9996216966974799] | 0.5402 | 0.2182 | -0.163646 | [-0.19118061616871299, 0.06095981715295884] |
| 0.25 | max_position_cap | -5.09107 | [-7.098619921054326, 0.810364666046337] | 0.993849 | [0.8689389658252554, 0.9995011106334049] | 0.415 | 0.2054 | -0.151074 | [-0.18811045881829372, 0.05836931984305526] |
| 0.25 | stop_loss | -0.333028 | [-0.44648034256138885, 0.672091864234479] | 0.28325 | [0.20120474945650302, 0.37288715694046215] | 0 | 0.0672 | -0.398105 | [-0.7373907308179692, 0.06324703922360658] |
| 0.25 | take_profit | -6.01725 | [-7.124767441776562, 1.1065759104262727] | 0.997564 | [0.43652671221192235, 0.9993394529675232] | 0.4408 | 0.1796 | -0.163646 | [-0.192512068626795, 0.05800908499928898] |
| 0.25 | max_hold | -1.52285 | [-3.793927543323594, 0.8012645008390263] | 0.87609 | [0.5626055427293737, 0.9775552250975262] | 0 | 0.1798 | -0.293868 | [-0.5445037984327672, 0.16075081539832742] |
| 0.25 | kill_switch | -0.45876 | [-0.6402564878535453, 0.7496243198087812] | 0.367933 | [0.35260060017721584, 0.48273953518033746] | 0 | 0.1082 | -0.288341 | [-0.7094144161804884, 0.449919643977691] |
| 0.5 | no_overlay | -7.1908 | [-7.4748161524788035, -6.908840869179495] | 0.999247 | [0.9990110243768046, 0.9999295969376987] | 0.979 | 0.2626 | -0.289239 | [-0.23968061660726742, 0.1670923694929829] |
| 0.5 | max_position_cap | -5.53301 | [-7.102393678597012, 0.27026419033971105] | 0.996046 | [0.8717304443796589, 0.999442794433782] | 0.4462 | 0.1216 | -0.176702 | [-0.19152702151602322, 0.012367637233900648] |
| 0.5 | stop_loss | -0.307002 | [-0.6931471805599453, 1.100483298003337] | 0.264351 | [0.21648222876598153, 0.5] | 0 | 0.143 | -0.269622 | [-0.7715794422321525, 0.27101304780948215] |
| 0.5 | take_profit | -7.1908 | [-7.4484385501456485, 1.2761266283576929] | 0.999247 | [0.6983611649057578, 0.9994871680201839] | 0.6352 | 0.2622 | -0.289239 | [-0.23607552898832793, 0.16890603666878815] |
| 0.5 | max_hold | -3.87616 | [-7.161056433814279, 0.24764394141312795] | 0.992413 | [0.8286270221064307, 0.9992592456858651] | 0.0582 | 0.2468 | -0.309367 | [-0.5283559189222617, 0.15760934417504308] |
| 0.5 | kill_switch | -0.728284 | [-0.964525263430267, 0.9909678634387414] | 0.517263 | [0.35295008609492107, 0.6471410165610512] | 0 | 0.161 | -0.383648 | [-0.7395766022623584, 0.04049776185615761] |

Overlay-vs-no_overlay paired bootstrap differences (point, CI95, p):
- f=0.1 max_position_cap: dLog/date=0 CI=[0.0, 0.0] p=1; maxDDred=-0 CI=[-0.0, 0.0] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0 CI=[0.0, 0.0]
- f=0.1 stop_loss: dLog/date=0.00875763 CI=[-0.006260715317237248, 0.041338531944952246] p=0.176365; maxDDred=0.593296 CI=[0.3072763546838326, 0.7889902748684978] p=0.00039992; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.135319 CI=[-0.6688489976847123, 0.2522361832620925]
- f=0.1 take_profit: dLog/date=0 CI=[-0.0023895317823936784, 0.012015007934194502] p=1; maxDDred=-0 CI=[-0.0, 0.5074359474512093] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0 CI=[0.0, 0.08815406418619808]
- f=0.1 max_hold: dLog/date=0.00704992 CI=[-0.005897168577072992, 0.03481288113043174] p=0.195161; maxDDred=0.274813 CI=[0.07765491100082023, 0.6391868898623629] p=0.0143971; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.156781 CI=[-0.2624584675259535, 0.1318279775888873]
- f=0.1 kill_switch: dLog/date=0.00733249 CI=[-0.005694138798995897, 0.04003393574174675] p=0.188362; maxDDred=0.431928 CI=[0.15857223131717035, 0.6395947329023849] p=0.00479904; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.211846 CI=[-0.47614724200092085, 0.12583979422943647]
- f=0.25 max_position_cap: dLog/date=0.00571717 CI=[-0.0008696299881213776, 0.008858958106730635] p=0.395921; maxDDred=0.00371507 CI=[-0.00011066220808597371, 0.04431462067448194] p=0.333533; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0.0125712 CI=[-0.017944544726154307, 0.047443600564662625]
- f=0.25 stop_loss: dLog/date=0.0350878 CI=[-0.0036482249694459296, 0.04544119747813902] p=0.0635873; maxDDred=0.714314 CI=[0.5999273759898405, 0.7965939471162233] p=0.00039992; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.234459 CI=[-0.8495515957407298, 0.4250938709266518]
- f=0.25 take_profit: dLog/date=0 CI=[0.0, 0.03757333096291222] p=1; maxDDred=-0 CI=[-0.0, 0.5088024614695683] p=1; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0 CI=[0.0, 0.09846407876025044]
- f=0.25 max_hold: dLog/date=0.0277433 CI=[-0.003531065214164759, 0.04133755015613079] p=0.0759848; maxDDred=0.121474 CI=[0.020260446465313216, 0.42839755633600257] p=0.0039992; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.130222 CI=[-0.20564824964240988, 0.08501340499363487]
- f=0.25 kill_switch: dLog/date=0.0343117 CI=[-0.00301239628529333, 0.044770606390187734] p=0.0631874; maxDDred=0.62963 CI=[0.49355443039793256, 0.6454041855354505] p=0.00039992; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.124696 CI=[-0.7342426533441258, 0.2291456844387836]
- f=0.5 max_position_cap: dLog/date=0.0102333 CI=[-0.0005727250347843203, 0.037997961366675874] p=0.203159; maxDDred=0.00320058 CI=[-7.295848621451106e-05, 0.127592888361747] p=0.141572; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0.112537 CI=[-0.07986137771183872, 0.3062863049577631]
- f=0.5 stop_loss: dLog/date=0.0424926 CI=[0.038414378376643334, 0.05067062661123268] p=0.00639872; maxDDred=0.734896 CI=[0.4990937032950689, 0.7830092557540584] p=0.00039992; ruinred=1 CI=[1.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0.0196177 CI=[-0.7950808714564737, 0.41963670978378576]
- f=0.5 take_profit: dLog/date=0 CI=[0.0, 0.04700951602046976] p=1; maxDDred=-0 CI=[-0.0, 0.30098641900758033] p=1; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 1.0]; dROI=0 CI=[-0.013822664686156833, 0.13417021080337274]
- f=0.5 max_hold: dLog/date=0.0204608 CI=[0.0, 0.04440675923661171] p=0.126375; maxDDred=0.00683306 CI=[-0.0, 0.17035437412683138] p=0.117976; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=-0.0201277 CI=[-0.10578480444973022, 0.04509240646393978]
- f=0.5 kill_switch: dLog/date=0.0398921 CI=[0.036784566064495525, 0.05021213588778354] p=0.00639872; maxDDred=0.481983 CI=[0.3522196406253912, 0.6464591809666042] p=0.00039992; ruinred=1 CI=[1.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.0944087 CI=[-0.7950808714564737, 0.32003874842806845]

### F2 (172 dates, 3989 tickets: 2064 singles + 1925 parlays)

| Fraction | Overlay | E[log W] point | E[log W] CI95 | maxDD point | maxDD CI95 | ruin boot | goal boot | ROI point | ROI CI95 (game) |
|---|---|---:|---|---:|---|---:|---:|---:|---|
| 0.1 | no_overlay | -2.13036 | [-6.958153161394438, 0.4744187173881614] | 0.883638 | [0.5802473399082798, 0.9990511462332792] | 0.0708 | 0.0638 | -0.130866 | [-0.20639194630488428, 0.016493443046255805] |
| 0.1 | max_position_cap | -2.13036 | [-6.958153161394438, 0.4744187173881614] | 0.883638 | [0.5802473399082798, 0.9990511462332792] | 0.0708 | 0.0638 | -0.130866 | [-0.2027149264999301, 0.014326133981462355] |
| 0.1 | stop_loss | -0.263143 | [-0.29694089166485754, 0.3393223316806024] | 0.231368 | [0.2008735043586934, 0.26209152844261074] | 0 | 0.0164 | -0.284877 | [-0.6081563828859933, 0.23920189050929405] |
| 0.1 | take_profit | -2.13036 | [-6.958153161394438, 0.515787943241887] | 0.883638 | [0.2700708182708458, 0.9990511462332792] | 0.0708 | 0.0214 | -0.130866 | [-0.20006216825777157, 0.015059207595239947] |
| 0.1 | max_hold | -0.629954 | [-1.4507647261794328, 0.371312164840875] | 0.467384 | [0.26440454125987467, 0.7659164297557518] | 0 | 0.0324 | -0.283734 | [-0.5414062520575225, 0.05507343750852485] |
| 0.1 | kill_switch | -0.448287 | [-0.5037779345769875, 0.37577093282822416] | 0.361279 | [0.35105024015601255, 0.40168630366590696] | 0 | 0.0368 | -0.326002 | [-0.5814966478384063, 0.0079361836896195] |
| 0.25 | no_overlay | -7.02103 | [-7.1213029626306135, -0.7166786719640723] | 0.999107 | [0.9445114106155844, 0.9996141278689764] | 0.6598 | 0.1506 | -0.235695 | [-0.20543696755517243, 0.014704054981135846] |
| 0.25 | max_position_cap | -6.32549 | [-7.112860003730823, -0.25037017559145036] | 0.998319 | [0.9232898831440746, 0.9995751010296905] | 0.5852 | 0.151 | -0.208926 | [-0.1981335846048866, 0.01798013320795681] |
| 0.25 | stop_loss | -0.254247 | [-0.4452076445792952, 0.6506751366984412] | 0.2245 | [0.20272964074780775, 0.3607463476097179] | 0 | 0.0504 | -0.898 | None |
| 0.25 | take_profit | -7.02103 | [-7.115975861025802, 0.6735626525491492] | 0.999107 | [0.4900547879222768, 0.999355288383623] | 0.563 | 0.0974 | -0.235695 | [-0.20305225577584454, 0.01233489541155509] |
| 0.25 | max_hold | -1.7475 | [-3.8834946216702506, 0.44078653936565476] | 0.825791 | [0.5442675170788125, 0.9795657742531302] | 0 | 0.1214 | -0.293899 | [-0.5424064344366356, 0.05423714966645477] |
| 0.25 | kill_switch | -0.500615 | [-0.6217760537667157, 0.5990986195060614] | 0.393842 | [0.35244512168307895, 0.4741804961152979] | 0 | 0.0756 | -0.254551 | [-0.5830478452568131, 0.34642433413940926] |
| 0.5 | no_overlay | -7.15682 | [-7.452077196454976, -6.910978213041982] | 0.99922 | [0.9990104652752076, 0.9998981704188437] | 0.9854 | 0.2042 | -0.333659 | [-0.42362779220083663, 0.007287901053689785] |
| 0.5 | max_position_cap | -6.13318 | [-7.1005766750854695, -0.31828506345623536] | 0.997868 | [0.8974431246543765, 0.9994839239051334] | 0.5524 | 0.1072 | -0.183799 | [-0.18716468815894394, -0.003714780307609871] |
| 0.5 | stop_loss | -0.59602 | [-0.6931471805599453, 0.8748574963095935] | 0.449 | [0.20483850433359252, 0.5] | 0 | 0.0966 | -0.898 | None |
| 0.5 | take_profit | -7.15682 | [-7.421024508172591, 0.4707474879233565] | 0.99922 | [0.7524365405129285, 0.9994759906220229] | 0.6658 | 0.1998 | -0.333659 | [-0.41651946850392346, 0.0035301117589003153] |
| 0.5 | max_hold | -4.15307 | [-7.163161151478856, -0.08394063708923186] | 0.984284 | [0.8166232907413573, 0.9992522425898545] | 0.0636 | 0.1918 | -0.334194 | [-0.5411423296311987, 0.05156404121050512] |
| 0.5 | kill_switch | -0.59602 | [-0.9171321205550014, 0.9675259782728287] | 0.449 | [0.3552678663799972, 0.6056025422935267] | 0 | 0.121 | -0.898 | None |

Overlay-vs-no_overlay paired bootstrap differences (point, CI95, p):
- f=0.1 max_position_cap: dLog/date=0 CI=[0.0, 0.0] p=1; maxDDred=-0 CI=[-0.0, 0.0] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0 CI=[0.0, 0.0]
- f=0.1 stop_loss: dLog/date=0.0108559 CI=[-0.0028397839344107972, 0.03898808486624984] p=0.0923815; maxDDred=0.65227 CI=[0.3557304239684732, 0.7900298990949098] p=0.00039992; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.154011 CI=[-0.5843888279227499, 0.22561097099037067]
- f=0.1 take_profit: dLog/date=0 CI=[0.0, 0.011146026647456697] p=1; maxDDred=-0 CI=[-0.0, 0.4979719143638907] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0 CI=[0.0, 0.07537502153721005]
- f=0.1 max_hold: dLog/date=0.00872328 CI=[-0.002724835495671986, 0.033903324652825896] p=0.0991802; maxDDred=0.416254 CI=[0.16214465784814378, 0.6660677507162394] p=0.00679864; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.152868 CI=[-0.22279843995090348, 0.1293363672278995]
- f=0.1 kill_switch: dLog/date=0.00977949 CI=[-0.0026079692511876257, 0.03775303692789121] p=0.103979; maxDDred=0.522359 CI=[0.20720843801271838, 0.641220921526869] p=0.00359928; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.195136 CI=[-0.40820373554031186, 0.12072550123364258]
- f=0.25 max_position_cap: dLog/date=0.00404382 CI=[-0.0008388179859607108, 0.005855170085037882] p=0.572685; maxDDred=0.000788195 CI=[-0.00012518648793942156, 0.019471083851197658] p=0.555089; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0.026769 CI=[-0.009887604468091504, 0.03408185492343729]
- f=0.25 stop_loss: dLog/date=0.0393417 CI=[0.0034095580156560273, 0.04264561940176405] p=0.0331934; maxDDred=0.774607 CI=[0.6277380752217154, 0.7946704685549786] p=0.00039992; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.662305 CI=[-0.7682689486217208, 0.41527950986384726]
- f=0.25 take_profit: dLog/date=0 CI=[0.0, 0.03491520494254435] p=1; maxDDred=-0 CI=[-0.0, 0.47496238032935895] p=1; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0 CI=[0.0, 0.08422624131173555]
- f=0.25 max_hold: dLog/date=0.03066 CI=[0.0010858749562786057, 0.039666647475224144] p=0.0427914; maxDDred=0.173316 CI=[0.01864307188429244, 0.44576455234946144] p=0.00279944; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.0582039 CI=[-0.1742343996457533, 0.08402060100515267]
- f=0.25 kill_switch: dLog/date=0.0379094 CI=[0.0034179861475770322, 0.04198059502313284] p=0.0387922; maxDDred=0.605265 CI=[0.50676905026578, 0.6462346993339152] p=0.00039992; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.018856 CI=[-0.5888543395465854, 0.2141723225352048]
- f=0.5 max_position_cap: dLog/date=0.00595137 CI=[-0.0005932646710775996, 0.03497350634181343] p=0.254349; maxDDred=0.00135273 CI=[-8.641717002536852e-05, 0.10195027433901414] p=0.181164; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0.14986 CI=[-0.05942032164661597, 0.26605203664334864]
- f=0.5 stop_loss: dLog/date=0.0381442 CI=[0.0365852375268927, 0.04636333867273802] p=0.00679864; maxDDred=0.550221 CI=[0.4992078231471447, 0.79433997234843] p=0.00039992; ruinred=1 CI=[1.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.56434 CI=[-0.6884729944487032, 0.3742083055785751]
- f=0.5 take_profit: dLog/date=0 CI=[0.0, 0.0414248248557423] p=1; maxDDred=-0 CI=[-0.0, 0.24745833465179318] p=1; ruinred=-0 CI=[-0.0, 1.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0 CI=[-0.01633439338187845, 0.12249520974070072]
- f=0.5 max_hold: dLog/date=0.0174637 CI=[0.0, 0.04033845998956437] p=0.133973; maxDDred=0.0149366 CI=[-0.0, 0.1822410503798107] p=0.127574; ruinred=1 CI=[-0.0, 1.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=-0.000535039 CI=[-0.09364943233840285, 0.04030507440538058]
- f=0.5 kill_switch: dLog/date=0.0381442 CI=[0.035260599848224286, 0.046653211057881984] p=0.00679864; maxDDred=0.550221 CI=[0.3935697943785627, 0.644007311649442] p=0.00039992; ruinred=1 CI=[1.0, 1.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.56434 CI=[-0.6871973757538705, 0.28410695839781347]

### F3 (20 dates, 531 tickets: 233 singles + 298 parlays)

| Fraction | Overlay | E[log W] point | E[log W] CI95 | maxDD point | maxDD CI95 | ruin boot | goal boot | ROI point | ROI CI95 (game) |
|---|---|---:|---|---:|---|---:|---:|---:|---|
| 0.1 | no_overlay | 0.350472 | [-1.0695547670333059, 1.0221872675776684] | 0.292539 | [0.111636324380185, 0.6634650397010546] | 0 | 0.1928 | 0.204814 | [-0.16707524799791007, 0.6858859652578537] |
| 0.1 | max_position_cap | 0.351281 | [-1.0687494245498217, 1.0229792505417792] | 0.291966 | [0.11133111074841372, 0.6626585875921424] | 0 | 0.1928 | 0.205322 | [-0.15644252326443664, 0.6657021960278685] |
| 0.1 | stop_loss | -0.122822 | [-0.2802831034518853, 1.0003207526814604] | 0.243944 | [0.111636324380185, 0.2565619302629922] | 0 | 0.1544 | -0.186406 | [-0.6900105547245418, 0.5054032333415988] |
| 0.1 | take_profit | 0.350472 | [-1.0695547670333059, 0.6628378450416265] | 0.292539 | [0.05629771949147899, 0.6634650397010546] | 0 | 0.02 | 0.204814 | [-0.16495791219598518, 0.6850221085352721] |
| 0.1 | max_hold | 0.350472 | [-1.0695547670333059, 1.0221872675776684] | 0.292539 | [0.111636324380185, 0.6634650397010546] | 0 | 0.1928 | 0.204814 | [-0.16562697291552328, 0.680058114711649] |
| 0.1 | kill_switch | 0.350472 | [-0.4828870721008749, 1.0221872675776684] | 0.292539 | [0.111636324380185, 0.39080897234563167] | 0 | 0.1926 | 0.204814 | [-0.15975809286259376, 0.6749814173999306] |
| 0.25 | no_overlay | 0.49808 | [-2.8754407025543776, 2.1076246558604175] | 0.601533 | [0.26737499599424347, 0.9467089869541246] | 0 | 0.5114 | 0.138329 | [-0.16303230344868475, 0.6660394038378128] |
| 0.25 | max_position_cap | 0.543995 | [-2.800149149309119, 2.084783675985443] | 0.55842 | [0.24207878159448462, 0.9420024282241788] | 0 | 0.5122 | 0.15476 | [-0.15359971452620114, 0.6994222284444078] |
| 0.25 | stop_loss | 0.0356728 | [-0.40234272221955236, 1.2997162635324317] | 0.262938 | [0.208301367226832, 0.3423452913073268] | 0 | 0.1664 | 0.0323315 | [-0.6190394931348203, 1.0368593310042356] |
| 0.25 | take_profit | 0.467704 | [-2.8754407025543776, 1.054744511847822] | 0.601533 | [0.11183430078189678, 0.9467089869541246] | 0 | 0.3668 | 0.13644 | [-0.1691478483642688, 0.6931772529557806] |
| 0.25 | max_hold | 0.49808 | [-2.8754407025543776, 2.1076246558604175] | 0.601533 | [0.26737499599424347, 0.9467089869541246] | 0 | 0.5114 | 0.138329 | [-0.15534372078524716, 0.6728720907772723] |
| 0.25 | kill_switch | -0.252009 | [-0.5988404969125468, 1.952228479559856] | 0.447204 | [0.26737499599424347, 0.4785237400258884] | 0 | 0.3052 | -0.161149 | [-0.7136642511021223, 0.6719782722609837] |
| 0.5 | no_overlay | -0.0481187 | [-6.703722047816179, 3.1712632136906787] | 0.908083 | [0.494060766829687, 0.9988389148017747] | 0.0224 | 0.5546 | -0.00796104 | [-0.1627961177296891, 0.6745247396367079] |
| 0.5 | max_position_cap | 0.499395 | [-2.9664892269996557, 1.9561903276159118] | 0.552451 | [0.2481993952884554, 0.9498824968919726] | 0 | 0.4878 | 0.135972 | [-0.15148015757461186, 0.6434215721307491] |
| 0.5 | stop_loss | 0.130034 | [-0.6931471805599446, 1.3156341124960809] | 0.349417 | [0.2064066119574266, 0.49999999999999967] | 0 | 0.2014 | 0.0768173 | [-0.627323716615684, 1.4487126767903373] |
| 0.5 | take_profit | 0.772151 | [-6.702404287634905, 1.7104133911512445] | 0.353921 | [0.18937648697778975, 0.9988366722971541] | 0.0224 | 0.5764 | 0.272695 | [-0.12506037241080403, 0.9383915340602879] |
| 0.5 | max_hold | -0.0481187 | [-6.703722047816179, 3.1712632136906787] | 0.908083 | [0.494060766829687, 0.9988389148017747] | 0.0224 | 0.5546 | -0.00796104 | [-0.15087931146555014, 0.6737813219263528] |
| 0.5 | kill_switch | -0.110528 | [-0.9335302292108022, 1.8607319793322288] | 0.488521 | [0.35304873268972137, 0.6148254071446424] | 0 | 0.2926 | -0.0440179 | [-0.6076357276707118, 1.071832417863781] |

Overlay-vs-no_overlay paired bootstrap differences (point, CI95, p):
- f=0.1 max_position_cap: dLog/date=4.04608e-05 CI=[0.0, 0.00012139071922095965] p=0.620276; maxDDred=0.000572721 CI=[-0.0, 0.0010983409643468165] p=0.887023; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0.000508273 CI=[0.0, 0.0013649808239331132]
- f=0.1 stop_loss: dLog/date=-0.0236647 CI=[-0.03867442922496893, 0.040308025785499156] p=0.943011; maxDDred=0.0485947 CI=[-0.0, 0.4266416717856731] p=0.819836; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.39122 CI=[-0.9274170168983885, 0.12393173393360453]
- f=0.1 take_profit: dLog/date=0 CI=[-0.01973518234464794, 0.01053931578243772] p=1; maxDDred=-0 CI=[-0.0, 0.24578406894015492] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0 CI=[-0.03710841728599398, 0.32660104716262534]
- f=0.1 max_hold: dLog/date=0 CI=[0.0, 0.0] p=1; maxDDred=-0 CI=[-0.0, 0.0] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0 CI=[0.0, 0.0]
- f=0.1 kill_switch: dLog/date=0 CI=[-0.019376302538990472, 0.030510191737038485] p=1; maxDDred=-0 CI=[-0.0, 0.2869867809852918] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0 CI=[-0.41278463730049414, 0.03191120812698508]
- f=0.25 max_position_cap: dLog/date=0.00229576 CI=[-0.002697563660097007, 0.008752942569406928] p=0.30074; maxDDred=0.0431135 CI=[-1.1102230246251565e-16, 0.058949939215588075] p=0.371926; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0.0164304 CI=[-0.014035992844046406, 0.04356504298634976]
- f=0.25 stop_loss: dLog/date=-0.0231204 CI=[-0.09821141244344914, 0.13015263170155422] p=0.780244; maxDDred=0.338595 CI=[-0.0, 0.6853554611551871] p=0.059988; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.105998 CI=[-1.0917956374645719, 0.2733260395608285]
- f=0.25 take_profit: dLog/date=-0.0015188 CI=[-0.05452946011029485, 0.04318095518370463] p=1; maxDDred=-0 CI=[-0.0, 0.4904905405438619] p=0.981804; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.00188903 CI=[-0.03598840187411796, 0.31319786762751195]
- f=0.25 max_hold: dLog/date=0 CI=[0.0, 0.0] p=1; maxDDred=-0 CI=[-0.0, 0.0] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0 CI=[0.0, 0.0]
- f=0.25 kill_switch: dLog/date=-0.0375045 CI=[-0.08666877787255013, 0.11756251769657931] p=0.85023; maxDDred=0.15433 CI=[-0.0, 0.5355571996826726] p=0.383523; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.299478 CI=[-0.9379026142016541, 0.13771660238973263]
- f=0.5 max_position_cap: dLog/date=0.0273757 CI=[-0.06288064434832089, 0.1825557092586237] p=0.524295; maxDDred=0.355633 CI=[0.04896225851819368, 0.3836909350368226] p=0.00039992; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 1.0]; dROI=0.143933 CI=[-0.030397648009741155, 0.25462180566277154]
- f=0.5 stop_loss: dLog/date=0.00890765 CI=[-0.15881185659545946, 0.3124442046150278] p=0.857828; maxDDred=0.558667 CI=[0.1532186284715797, 0.7315107377098312] p=0.0171966; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=0.0847783 CI=[-1.0033805379124114, 0.45005601515047106]
- f=0.5 take_profit: dLog/date=0.0410135 CI=[-0.0772190601664372, 0.15092605450123892] p=1; maxDDred=0.554162 CI=[-0.0, 0.5774599424983887] p=0.678264; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=1 CI=[-1.0, 1.0]; dROI=0.280656 CI=[0.0, 0.3268830004527106]
- f=0.5 max_hold: dLog/date=0 CI=[0.0, 0.0] p=1; maxDDred=-0 CI=[-0.0, 0.0] p=1; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[0.0, 0.0]; dROI=0 CI=[0.0, 0.0]
- f=0.5 kill_switch: dLog/date=-0.00312049 CI=[-0.14843969293525364, 0.3075627966504587] p=0.876225; maxDDred=0.419563 CI=[0.04770812860501065, 0.6141273605827395] p=0.0359928; ruinred=-0 CI=[-0.0, 0.0]; goalDiff=0 CI=[-1.0, 0.0]; dROI=-0.0360568 CI=[-0.9892621456135724, 0.26210913647906936]

## 5. Multiplicity (BH q / Holm p)
- Historical F1+F2 family n=180; F3 diagnostic family n=90.
- HIST F1 f=0.1 max_position_cap d_mean_log_growth_per_date: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 max_position_cap maxdd_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 max_position_cap ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 max_position_cap goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 max_position_cap roi_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 stop_loss d_mean_log_growth_per_date: value=0.00875763 CI=[-0.006260715317237248, 0.041338531944952246] p=0.176365 BHq=0.556941 Holmp=0.0683863
- HIST F1 f=0.1 stop_loss maxdd_reduction: value=0.593296 CI=[0.3072763546838326, 0.7889902748684978] p=0.00039992 BHq=0.00719856 Holmp=0.0719856
- HIST F1 f=0.1 stop_loss ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 stop_loss roi_diff: value=-0.135319 CI=[-0.6688489976847123, 0.2522361832620925] p=0.767846 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 take_profit d_mean_log_growth_per_date: value=0 CI=[-0.0023895317823936784, 0.012015007934194502] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.5074359474512093] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 take_profit ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 take_profit goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 take_profit roi_diff: value=0 CI=[0.0, 0.08815406418619808] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 max_hold d_mean_log_growth_per_date: value=0.00704992 CI=[-0.005897168577072992, 0.03481288113043174] p=0.195161 BHq=0.566596 Holmp=0.0683863
- HIST F1 f=0.1 max_hold maxdd_reduction: value=0.274813 CI=[0.07765491100082023, 0.6391868898623629] p=0.0143971 BHq=0.107978 Holmp=0.0683863
- HIST F1 f=0.1 max_hold ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 max_hold goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 max_hold roi_diff: value=-0.156781 CI=[-0.2624584675259535, 0.1318279775888873] p=0.89902 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 kill_switch d_mean_log_growth_per_date: value=0.00733249 CI=[-0.005694138798995897, 0.04003393574174675] p=0.188362 BHq=0.565087 Holmp=0.0683863
- HIST F1 f=0.1 kill_switch maxdd_reduction: value=0.431928 CI=[0.15857223131717035, 0.6395947329023849] p=0.00479904 BHq=0.0532067 Holmp=0.0683863
- HIST F1 f=0.1 kill_switch ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.1 kill_switch roi_diff: value=-0.211846 CI=[-0.47614724200092085, 0.12583979422943647] p=0.80184 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 max_position_cap d_mean_log_growth_per_date: value=0.00571717 CI=[-0.0008696299881213776, 0.008858958106730635] p=0.395921 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 max_position_cap maxdd_reduction: value=0.00371507 CI=[-0.00011066220808597371, 0.04431462067448194] p=0.333533 BHq=0.89606 Holmp=0.0683863
- HIST F1 f=0.25 max_position_cap ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 max_position_cap goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 max_position_cap roi_diff: value=0.0125712 CI=[-0.017944544726154307, 0.047443600564662625] p=0.589082 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 stop_loss d_mean_log_growth_per_date: value=0.0350878 CI=[-0.0036482249694459296, 0.04544119747813902] p=0.0635873 BHq=0.301203 Holmp=0.0683863
- HIST F1 f=0.25 stop_loss maxdd_reduction: value=0.714314 CI=[0.5999273759898405, 0.7965939471162233] p=0.00039992 BHq=0.00719856 Holmp=0.0715857
- HIST F1 f=0.25 stop_loss ruin_reduction: value=-0 CI=[-0.0, 1.0] p=0.919816 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 stop_loss roi_diff: value=-0.234459 CI=[-0.8495515957407298, 0.4250938709266518] p=0.668666 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 take_profit d_mean_log_growth_per_date: value=0 CI=[0.0, 0.03757333096291222] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.5088024614695683] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 take_profit ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 take_profit goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 take_profit roi_diff: value=0 CI=[0.0, 0.09846407876025044] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 max_hold d_mean_log_growth_per_date: value=0.0277433 CI=[-0.003531065214164759, 0.04133755015613079] p=0.0759848 BHq=0.341932 Holmp=0.0683863
- HIST F1 f=0.25 max_hold maxdd_reduction: value=0.121474 CI=[0.020260446465313216, 0.42839755633600257] p=0.0039992 BHq=0.0532067 Holmp=0.0683863
- HIST F1 f=0.25 max_hold ruin_reduction: value=-0 CI=[-0.0, 1.0] p=0.919816 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 max_hold goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 max_hold roi_diff: value=-0.130222 CI=[-0.20564824964240988, 0.08501340499363487] p=0.953809 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 kill_switch d_mean_log_growth_per_date: value=0.0343117 CI=[-0.00301239628529333, 0.044770606390187734] p=0.0631874 BHq=0.301203 Holmp=0.0683863
- HIST F1 f=0.25 kill_switch maxdd_reduction: value=0.62963 CI=[0.49355443039793256, 0.6454041855354505] p=0.00039992 BHq=0.00719856 Holmp=0.0711858
- HIST F1 f=0.25 kill_switch ruin_reduction: value=-0 CI=[-0.0, 1.0] p=0.919816 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.25 kill_switch roi_diff: value=-0.124696 CI=[-0.7342426533441258, 0.2291456844387836] p=0.757848 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 max_position_cap d_mean_log_growth_per_date: value=0.0102333 CI=[-0.0005727250347843203, 0.037997961366675874] p=0.203159 BHq=0.571386 Holmp=0.0683863
- HIST F1 f=0.5 max_position_cap maxdd_reduction: value=0.00320058 CI=[-7.295848621451106e-05, 0.127592888361747] p=0.141572 BHq=0.480809 Holmp=0.0683863
- HIST F1 f=0.5 max_position_cap ruin_reduction: value=1 CI=[-0.0, 1.0] p=0.934613 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 max_position_cap goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 max_position_cap roi_diff: value=0.112537 CI=[-0.07986137771183872, 0.3062863049577631] p=0.593881 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 stop_loss d_mean_log_growth_per_date: value=0.0424926 CI=[0.038414378376643334, 0.05067062661123268] p=0.00639872 BHq=0.0532067 Holmp=0.0683863
- HIST F1 f=0.5 stop_loss maxdd_reduction: value=0.734896 CI=[0.4990937032950689, 0.7830092557540584] p=0.00039992 BHq=0.00719856 Holmp=0.0707858
- HIST F1 f=0.5 stop_loss ruin_reduction: value=1 CI=[1.0, 1.0] p=0.0423915 BHq=0.226543 Holmp=0.0683863
- HIST F1 f=0.5 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 stop_loss roi_diff: value=0.0196177 CI=[-0.7950808714564737, 0.41963670978378576] p=0.759448 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 take_profit d_mean_log_growth_per_date: value=0 CI=[0.0, 0.04700951602046976] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.30098641900758033] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 take_profit ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 take_profit goal_arrival_diff: value=0 CI=[-1.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 take_profit roi_diff: value=0 CI=[-0.013822664686156833, 0.13417021080337274] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 max_hold d_mean_log_growth_per_date: value=0.0204608 CI=[0.0, 0.04440675923661171] p=0.126375 BHq=0.459268 Holmp=0.0683863
- HIST F1 f=0.5 max_hold maxdd_reduction: value=0.00683306 CI=[-0.0, 0.17035437412683138] p=0.117976 BHq=0.451825 Holmp=0.0683863
- HIST F1 f=0.5 max_hold ruin_reduction: value=1 CI=[-0.0, 1.0] p=0.158768 BHq=0.519605 Holmp=0.0683863
- HIST F1 f=0.5 max_hold goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 max_hold roi_diff: value=-0.0201277 CI=[-0.10578480444973022, 0.04509240646393978] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 kill_switch d_mean_log_growth_per_date: value=0.0398921 CI=[0.036784566064495525, 0.05021213588778354] p=0.00639872 BHq=0.0532067 Holmp=0.0683863
- HIST F1 f=0.5 kill_switch maxdd_reduction: value=0.481983 CI=[0.3522196406253912, 0.6464591809666042] p=0.00039992 BHq=0.00719856 Holmp=0.0703859
- HIST F1 f=0.5 kill_switch ruin_reduction: value=1 CI=[1.0, 1.0] p=0.0423915 BHq=0.226543 Holmp=0.0683863
- HIST F1 f=0.5 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F1 f=0.5 kill_switch roi_diff: value=-0.0944087 CI=[-0.7950808714564737, 0.32003874842806845] p=0.759848 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_position_cap d_mean_log_growth_per_date: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_position_cap maxdd_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_position_cap ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_position_cap goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_position_cap roi_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 stop_loss d_mean_log_growth_per_date: value=0.0108559 CI=[-0.0028397839344107972, 0.03898808486624984] p=0.0923815 BHq=0.395921 Holmp=0.0683863
- HIST F2 f=0.1 stop_loss maxdd_reduction: value=0.65227 CI=[0.3557304239684732, 0.7900298990949098] p=0.00039992 BHq=0.00719856 Holmp=0.069986
- HIST F2 f=0.1 stop_loss ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 stop_loss roi_diff: value=-0.154011 CI=[-0.5843888279227499, 0.22561097099037067] p=0.785043 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 take_profit d_mean_log_growth_per_date: value=0 CI=[0.0, 0.011146026647456697] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.4979719143638907] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 take_profit ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 take_profit goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 take_profit roi_diff: value=0 CI=[0.0, 0.07537502153721005] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_hold d_mean_log_growth_per_date: value=0.00872328 CI=[-0.002724835495671986, 0.033903324652825896] p=0.0991802 BHq=0.405737 Holmp=0.0683863
- HIST F2 f=0.1 max_hold maxdd_reduction: value=0.416254 CI=[0.16214465784814378, 0.6660677507162394] p=0.00679864 BHq=0.0532067 Holmp=0.0683863
- HIST F2 f=0.1 max_hold ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_hold goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 max_hold roi_diff: value=-0.152868 CI=[-0.22279843995090348, 0.1293363672278995] p=0.911818 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 kill_switch d_mean_log_growth_per_date: value=0.00977949 CI=[-0.0026079692511876257, 0.03775303692789121] p=0.103979 BHq=0.406875 Holmp=0.0683863
- HIST F2 f=0.1 kill_switch maxdd_reduction: value=0.522359 CI=[0.20720843801271838, 0.641220921526869] p=0.00359928 BHq=0.0532067 Holmp=0.0683863
- HIST F2 f=0.1 kill_switch ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.1 kill_switch roi_diff: value=-0.195136 CI=[-0.40820373554031186, 0.12072550123364258] p=0.79864 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_position_cap d_mean_log_growth_per_date: value=0.00404382 CI=[-0.0008388179859607108, 0.005855170085037882] p=0.572685 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_position_cap maxdd_reduction: value=0.000788195 CI=[-0.00012518648793942156, 0.019471083851197658] p=0.555089 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_position_cap ruin_reduction: value=1 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_position_cap goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_position_cap roi_diff: value=0.026769 CI=[-0.009887604468091504, 0.03408185492343729] p=0.366727 BHq=0.970747 Holmp=0.0683863
- HIST F2 f=0.25 stop_loss d_mean_log_growth_per_date: value=0.0393417 CI=[0.0034095580156560273, 0.04264561940176405] p=0.0331934 BHq=0.213386 Holmp=0.0683863
- HIST F2 f=0.25 stop_loss maxdd_reduction: value=0.774607 CI=[0.6277380752217154, 0.7946704685549786] p=0.00039992 BHq=0.00719856 Holmp=0.0691862
- HIST F2 f=0.25 stop_loss ruin_reduction: value=1 CI=[-0.0, 1.0] p=0.680664 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 stop_loss roi_diff: value=-0.662305 CI=[-0.7682689486217208, 0.41527950986384726] p=0.784643 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 take_profit d_mean_log_growth_per_date: value=0 CI=[0.0, 0.03491520494254435] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.47496238032935895] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 take_profit ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 take_profit goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 take_profit roi_diff: value=0 CI=[0.0, 0.08422624131173555] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_hold d_mean_log_growth_per_date: value=0.03066 CI=[0.0010858749562786057, 0.039666647475224144] p=0.0427914 BHq=0.226543 Holmp=0.0683863
- HIST F2 f=0.25 max_hold maxdd_reduction: value=0.173316 CI=[0.01864307188429244, 0.44576455234946144] p=0.00279944 BHq=0.045809 Holmp=0.0683863
- HIST F2 f=0.25 max_hold ruin_reduction: value=1 CI=[-0.0, 1.0] p=0.680664 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_hold goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 max_hold roi_diff: value=-0.0582039 CI=[-0.1742343996457533, 0.08402060100515267] p=0.94941 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 kill_switch d_mean_log_growth_per_date: value=0.0379094 CI=[0.0034179861475770322, 0.04198059502313284] p=0.0387922 BHq=0.226543 Holmp=0.0683863
- HIST F2 f=0.25 kill_switch maxdd_reduction: value=0.605265 CI=[0.50676905026578, 0.6462346993339152] p=0.00039992 BHq=0.00719856 Holmp=0.0695861
- HIST F2 f=0.25 kill_switch ruin_reduction: value=1 CI=[-0.0, 1.0] p=0.680664 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.25 kill_switch roi_diff: value=-0.018856 CI=[-0.5888543395465854, 0.2141723225352048] p=0.794641 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 max_position_cap d_mean_log_growth_per_date: value=0.00595137 CI=[-0.0005932646710775996, 0.03497350634181343] p=0.254349 BHq=0.693679 Holmp=0.0683863
- HIST F2 f=0.5 max_position_cap maxdd_reduction: value=0.00135273 CI=[-8.641717002536852e-05, 0.10195027433901414] p=0.181164 BHq=0.562232 Holmp=0.0683863
- HIST F2 f=0.5 max_position_cap ruin_reduction: value=1 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 max_position_cap goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 max_position_cap roi_diff: value=0.14986 CI=[-0.05942032164661597, 0.26605203664334864] p=0.495501 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 stop_loss d_mean_log_growth_per_date: value=0.0381442 CI=[0.0365852375268927, 0.04636333867273802] p=0.00679864 BHq=0.0532067 Holmp=0.0683863
- HIST F2 f=0.5 stop_loss maxdd_reduction: value=0.550221 CI=[0.4992078231471447, 0.79433997234843] p=0.00039992 BHq=0.00719856 Holmp=0.0683863
- HIST F2 f=0.5 stop_loss ruin_reduction: value=1 CI=[1.0, 1.0] p=0.0295941 BHq=0.204882 Holmp=0.0683863
- HIST F2 f=0.5 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 stop_loss roi_diff: value=-0.56434 CI=[-0.6884729944487032, 0.3742083055785751] p=0.740652 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 take_profit d_mean_log_growth_per_date: value=0 CI=[0.0, 0.0414248248557423] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.24745833465179318] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 take_profit ruin_reduction: value=-0 CI=[-0.0, 1.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 take_profit goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 take_profit roi_diff: value=0 CI=[-0.01633439338187845, 0.12249520974070072] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 max_hold d_mean_log_growth_per_date: value=0.0174637 CI=[0.0, 0.04033845998956437] p=0.133973 BHq=0.463753 Holmp=0.0683863
- HIST F2 f=0.5 max_hold maxdd_reduction: value=0.0149366 CI=[-0.0, 0.1822410503798107] p=0.127574 BHq=0.459268 Holmp=0.0683863
- HIST F2 f=0.5 max_hold ruin_reduction: value=1 CI=[-0.0, 1.0] p=0.156769 BHq=0.519605 Holmp=0.0683863
- HIST F2 f=0.5 max_hold goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 max_hold roi_diff: value=-0.000535039 CI=[-0.09364943233840285, 0.04030507440538058] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 kill_switch d_mean_log_growth_per_date: value=0.0381442 CI=[0.035260599848224286, 0.046653211057881984] p=0.00679864 BHq=0.0532067 Holmp=0.0683863
- HIST F2 f=0.5 kill_switch maxdd_reduction: value=0.550221 CI=[0.3935697943785627, 0.644007311649442] p=0.00039992 BHq=0.00719856 Holmp=0.0687862
- HIST F2 f=0.5 kill_switch ruin_reduction: value=1 CI=[1.0, 1.0] p=0.0295941 BHq=0.204882 Holmp=0.0683863
- HIST F2 f=0.5 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0683863
- HIST F2 f=0.5 kill_switch roi_diff: value=-0.56434 CI=[-0.6871973757538705, 0.28410695839781347] p=0.815437 BHq=1 Holmp=0.0683863
- F3 F3 f=0.1 max_position_cap d_mean_log_growth_per_date: value=4.04608e-05 CI=[0.0, 0.00012139071922095965] p=0.620276 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_position_cap maxdd_reduction: value=0.000572721 CI=[-0.0, 0.0010983409643468165] p=0.887023 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_position_cap ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_position_cap goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_position_cap roi_diff: value=0.000508273 CI=[0.0, 0.0013649808239331132] p=0.620276 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 stop_loss d_mean_log_growth_per_date: value=-0.0236647 CI=[-0.03867442922496893, 0.040308025785499156] p=0.943011 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 stop_loss maxdd_reduction: value=0.0485947 CI=[-0.0, 0.4266416717856731] p=0.819836 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 stop_loss ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 stop_loss roi_diff: value=-0.39122 CI=[-0.9274170168983885, 0.12393173393360453] p=0.787842 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 take_profit d_mean_log_growth_per_date: value=0 CI=[-0.01973518234464794, 0.01053931578243772] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.24578406894015492] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 take_profit ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 take_profit goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 take_profit roi_diff: value=0 CI=[-0.03710841728599398, 0.32660104716262534] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_hold d_mean_log_growth_per_date: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_hold maxdd_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_hold ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_hold goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 max_hold roi_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 kill_switch d_mean_log_growth_per_date: value=0 CI=[-0.019376302538990472, 0.030510191737038485] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 kill_switch maxdd_reduction: value=-0 CI=[-0.0, 0.2869867809852918] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 kill_switch ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 kill_switch goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.1 kill_switch roi_diff: value=0 CI=[-0.41278463730049414, 0.03191120812698508] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_position_cap d_mean_log_growth_per_date: value=0.00229576 CI=[-0.002697563660097007, 0.008752942569406928] p=0.30074 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_position_cap maxdd_reduction: value=0.0431135 CI=[-1.1102230246251565e-16, 0.058949939215588075] p=0.371926 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_position_cap ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_position_cap goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_position_cap roi_diff: value=0.0164304 CI=[-0.014035992844046406, 0.04356504298634976] p=0.262348 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 stop_loss d_mean_log_growth_per_date: value=-0.0231204 CI=[-0.09821141244344914, 0.13015263170155422] p=0.780244 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 stop_loss maxdd_reduction: value=0.338595 CI=[-0.0, 0.6853554611551871] p=0.059988 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 stop_loss ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 stop_loss roi_diff: value=-0.105998 CI=[-1.0917956374645719, 0.2733260395608285] p=0.641872 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 take_profit d_mean_log_growth_per_date: value=-0.0015188 CI=[-0.05452946011029485, 0.04318095518370463] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 take_profit maxdd_reduction: value=-0 CI=[-0.0, 0.4904905405438619] p=0.981804 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 take_profit ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 take_profit goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 take_profit roi_diff: value=-0.00188903 CI=[-0.03598840187411796, 0.31319786762751195] p=0.766247 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_hold d_mean_log_growth_per_date: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_hold maxdd_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_hold ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_hold goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 max_hold roi_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 kill_switch d_mean_log_growth_per_date: value=-0.0375045 CI=[-0.08666877787255013, 0.11756251769657931] p=0.85023 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 kill_switch maxdd_reduction: value=0.15433 CI=[-0.0, 0.5355571996826726] p=0.383523 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 kill_switch ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.25 kill_switch roi_diff: value=-0.299478 CI=[-0.9379026142016541, 0.13771660238973263] p=0.591082 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_position_cap d_mean_log_growth_per_date: value=0.0273757 CI=[-0.06288064434832089, 0.1825557092586237] p=0.524295 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_position_cap maxdd_reduction: value=0.355633 CI=[0.04896225851819368, 0.3836909350368226] p=0.00039992 BHq=0.0359928 Holmp=0.0359928
- F3 F3 f=0.5 max_position_cap ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_position_cap goal_arrival_diff: value=0 CI=[-1.0, 1.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_position_cap roi_diff: value=0.143933 CI=[-0.030397648009741155, 0.25462180566277154] p=0.129974 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 stop_loss d_mean_log_growth_per_date: value=0.00890765 CI=[-0.15881185659545946, 0.3124442046150278] p=0.857828 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 stop_loss maxdd_reduction: value=0.558667 CI=[0.1532186284715797, 0.7315107377098312] p=0.0171966 BHq=0.773845 Holmp=0.0359928
- F3 F3 f=0.5 stop_loss ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 stop_loss goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 stop_loss roi_diff: value=0.0847783 CI=[-1.0033805379124114, 0.45005601515047106] p=0.656269 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 take_profit d_mean_log_growth_per_date: value=0.0410135 CI=[-0.0772190601664372, 0.15092605450123892] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 take_profit maxdd_reduction: value=0.554162 CI=[-0.0, 0.5774599424983887] p=0.678264 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 take_profit ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 take_profit goal_arrival_diff: value=1 CI=[-1.0, 1.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 take_profit roi_diff: value=0.280656 CI=[0.0, 0.3268830004527106] p=0.573885 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_hold d_mean_log_growth_per_date: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_hold maxdd_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_hold ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_hold goal_arrival_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 max_hold roi_diff: value=0 CI=[0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 kill_switch d_mean_log_growth_per_date: value=-0.00312049 CI=[-0.14843969293525364, 0.3075627966504587] p=0.876225 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 kill_switch maxdd_reduction: value=0.419563 CI=[0.04770812860501065, 0.6141273605827395] p=0.0359928 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 kill_switch ruin_reduction: value=-0 CI=[-0.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 kill_switch goal_arrival_diff: value=0 CI=[-1.0, 0.0] p=1 BHq=1 Holmp=0.0359928
- F3 F3 f=0.5 kill_switch roi_diff: value=-0.0360568 CI=[-0.9892621456135724, 0.26210913647906936] p=0.705859 BHq=1 Holmp=0.0359928

## 6. Guardrails and method
- real_vig_only_historical: translated_main_fair never used; NBA consensus_main, NCAAB book_game_contract only
- no_test_leakage: dependence, selection, edge uncertainty and Kelly optimizer use training-season covariance and causal model probabilities only; realized test outcomes used only for bankroll evaluation
- no_nov28_29_fitting: F3 selected window and RFQ empirical inputs exclude 2026-11-28/29 blackout where applicable; no fit on those dates
- et_slate_dates: F3 ET slate_date computed from game_start_utc -> America/New_York; historical date kept as supplied ET slate
- f3_coverage_gate: PASS (23 ET dates, 54141 model_p ticker-sides)
- odds_hist_readonly: only data/odds_hist.db opened via sqlite3 URI mode=ro; no writes/checkpoint/vacuum; no other SQLite touched
- real_kalshi_combos_readonly: read only for empirical RFQ haircut distribution; never modified
- no_maker_claim: maker_fill_simulator.py run on shadow_sim.parquet; adverse selection reported; no maker-priced ROI/EDGE claim
- no_synthetic_ask: historical real-vig sources only; no synthetic-ask ROI claim
- no_raw_dumps: only JSON, Markdown, script and MASTER_FINDINGS append retained; no prediction CSV/parquet dumps
- no_live_actions: no bets, RFQs, trading APIs, live endpoints, secrets, recorder/process changes
- no_git_commit_push: no git commit or push performed
- method: Reused GH-020 causal leg loader and Gaussian-copula scenario builder; added singles, correlated uncapped fractional-Kelly base weights, path-dependent overlays, empirical RFQ haircut draws, edge-uncertainty probability shrink, goal-arrival/ruin metrics, B=5000 path-aware date-block bootstrap and game-cluster ROI bootstrap, BH/Holm. No third-party code installed; all code inside research/freebuff_runs/.

## 7. Artifacts
- `gh027_drawdown_control_overlay_correlated_kell.py`
- `gh027_drawdown_control_overlay_correlated_kell.json`
- `gh027_drawdown_control_overlay_correlated_kell.md`
- `MASTER_FINDINGS.md` (5-line verified summary appended; no git commit/push)
