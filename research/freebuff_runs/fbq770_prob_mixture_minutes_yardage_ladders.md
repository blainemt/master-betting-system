# FBQ-770: Explicit mixture distributions for alternate-line ladders

Generated (UTC): 2026-12-27T01:07:54Z  
Study: FBQ-770 | verdict: **NO EDGE** (EDGE=False, DEPLOYABLE_FIX=False)

## 1. Verdict and gate

- Fail-closed gate: EDGE requires NBA two-component minutes mixture to beat market + parent smooth baselines on clustered Brier+log-loss in F1/F2 and F3 (both clusters CI<0, BH/Holm q<=0.05), 0 ladder inversions, F3 coverage gate, and positive post-fee F3 real-ask ROI with both cluster CIs>0 (n>=50).
- EDGE=False; DEPLOYABLE_FIX=False; F3 coverage gate=True
- H1 NBA core (F1/F2 mixture beats market + smooth gauss/NB2 on clustered Brier+log-loss): False (cells passing all baselines 0/6; vs market 0; vs parent gauss/NB2 0)
- H1 NBA F3 score check: False (cells passing 0/3; vs market 0)
- H2 NBA role-pooled dispersion vs no-pool: False (0/9 cells)
- H2 NFL script mixture upper-tail: False (0/6 cells)
- H3 anchored shared mixtures ladder coherence OK: True (mixed inversions=0; ladders=19076; pairs=94542)
- F3 taker real-ask ROI gate: False; passing arms=[]
- Multiplicity: formal tests=352; BH<=0.05=0; Holm<=0.05=0

## 2. Hypotheses and mechanism

- **H1 NBA minutes mixture**: two-component log-ratio Gaussian mixture (shortened vs normal minutes) with logistic state weight; shared mixtures anchored at each ladder's market main rung. Reported per fold and market below.
- **H2 NFL script mixture**: two-component NB2 mixture over early-down/leading vs trailing-script usage states with logistic script weight, evaluated on upper-tail ladders.
- **H2 NBA role pooling**: hierarchical pooling of shot-attempt/stat dispersion by current lineup role for low-prior-game players.
- **H3 anchoring/shared mixture**: all alternate rungs anchored to the same market main line; monotone survival gives 0 inversions by construction.

Ladder coherence:
- HIST_F1: ladders=3452 pairs=10602 inversions={'p_MIX2': 0, 'p_GAUSS': 0, 'p_NB2': 0}
- HIST_F2: ladders=3210 pairs=9918 inversions={'p_MIX2': 0, 'p_GAUSS': 0, 'p_NB2': 0}
- F3_PROPS: ladders=4557 pairs=24888 inversions={'p_MIX2': 0, 'p_GAUSS': 0, 'p_NB2': 0}
- NFL_F1: ladders=4127 pairs=23043 inversions={'p_MIX2': 0, 'p_GAUSS': 0, 'p_NB2': 0}
- NFL_F2: ladders=3730 pairs=26091 inversions={'p_MIX2': 0, 'p_GAUSS': 0, 'p_NB2': 0}

NBA minutes mixture (fold -> short/normal ratio, sd, weight stats):
- F1: r_short=0.5697 r_norm=1.0704 sd_short=0.3000 sd_norm=0.2488 mean_w_short_test=0.0509 n_fit=22678
- F2: r_short=0.6207 r_norm=1.0738 sd_short=0.3000 sd_norm=0.2479 mean_w_short_test=0.0801 n_fit=47580
- all-hist frozen: r_short=0.4965 r_norm=1.0538 n_fit=70929

NFL script mixture params (fold -> market):
- F1/rec_yds: r_lead=0.400 r_trail=1.951 disp=6.648 n_fit=2012
- F1/rec: r_lead=1.119 r_trail=2.200 disp=15.807 n_fit=1887
- F1/rush_yds: r_lead=1.600 r_trail=0.500 disp=7.671 n_fit=927
- F2/rec_yds: r_lead=0.400 r_trail=1.954 disp=6.200 n_fit=4290
- F2/rec: r_lead=1.095 r_trail=2.200 disp=13.638 n_fit=4003
- F2/rush_yds: r_lead=1.600 r_trail=0.500 disp=7.519 n_fit=2024

## 3. OOS results: calibration and score (clustered bootstrap)

Primary cells (all cells with baseline deltas; negative dBrier/dLL = better than baseline):

### HIST_ALT_F1_pts | HIST_ALT | F1 | NBA | pts | scope=ALT | n=2036 dates=161 | hit=0.4936
  model: Brier=0.24929 LL=0.69189 gamma=n/a n_train=None
  - gauss: n=2036 dBrier=0.00098 CIg=[-0.00049,+0.00247] CId=[-0.00041,+0.00242] qBH=1.0000 qHolm=1.0000; dLL=0.00191 CIg=[-0.00107,+0.00496] CId=[-0.00095,+0.00485] qBH=1.0000 qHolm=1.0000
  - market: n=2036 dBrier=0.00047 CIg=[-0.00160,+0.00269] CId=[-0.00154,+0.00235] qBH=1.0000 qHolm=1.0000; dLL=0.00111 CIg=[-0.00316,+0.00569] CId=[-0.00304,+0.00509] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=2036 dBrier=-0.00025 CIg=[-0.00232,+0.00177] CId=[-0.00218,+0.00162] qBH=1.0000 qHolm=1.0000; dLL=-0.00080 CIg=[-0.00500,+0.00328] CId=[-0.00492,+0.00314] qBH=1.0000 qHolm=1.0000
  - nb2: n=2036 dBrier=0.00178 CIg=[+0.00021,+0.00324] CId=[+0.00027,+0.00321] qBH=1.0000 qHolm=1.0000; dLL=0.00371 CIg=[+0.00050,+0.00676] CId=[+0.00061,+0.00666] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=2036 dBrier=0.00203 CIg=[+0.00047,+0.00359] CId=[+0.00053,+0.00352] qBH=1.0000 qHolm=1.0000; dLL=0.00425 CIg=[+0.00105,+0.00749] CId=[+0.00114,+0.00733] qBH=1.0000 qHolm=1.0000

### HIST_UP_F1_pts | HIST_UP_ALT | F1 | NBA | pts | scope=UP_ALT | n=1141 dates=159 | hit=0.4557
  model: Brier=0.24742 LL=0.68796 gamma=n/a n_train=None
  - gauss: n=1141 dBrier=-0.00044 CIg=[-0.00233,+0.00147] CId=[-0.00243,+0.00160] qBH=1.0000 qHolm=1.0000; dLL=-0.00092 CIg=[-0.00473,+0.00297] CId=[-0.00495,+0.00320] qBH=1.0000 qHolm=1.0000
  - market: n=1141 dBrier=-0.00218 CIg=[-0.00457,+0.00012] CId=[-0.00462,+0.00036] qBH=0.6089 qHolm=1.0000; dLL=-0.00439 CIg=[-0.00926,+0.00029] CId=[-0.00937,+0.00071] qBH=0.6089 qHolm=1.0000
  - mix_nopool: n=1141 dBrier=-0.00127 CIg=[-0.00392,+0.00149] CId=[-0.00380,+0.00130] qBH=1.0000 qHolm=1.0000; dLL=-0.00260 CIg=[-0.00796,+0.00301] CId=[-0.00776,+0.00266] qBH=1.0000 qHolm=1.0000
  - nb2: n=1141 dBrier=0.00024 CIg=[-0.00175,+0.00217] CId=[-0.00184,+0.00226] qBH=1.0000 qHolm=1.0000; dLL=0.00048 CIg=[-0.00354,+0.00441] CId=[-0.00372,+0.00460] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=1141 dBrier=0.00063 CIg=[-0.00148,+0.00269] CId=[-0.00148,+0.00278] qBH=1.0000 qHolm=1.0000; dLL=0.00131 CIg=[-0.00296,+0.00548] CId=[-0.00297,+0.00566] qBH=1.0000 qHolm=1.0000

### HIST_ALT_F1_tpm | HIST_ALT | F1 | NBA | tpm | scope=ALT | n=268 dates=131 | hit=0.4254
  model: Brier=0.25371 LL=0.83348 gamma=n/a n_train=None
  - gauss: n=268 dBrier=0.01905 CIg=[+0.00281,+0.03600] CId=[+0.00277,+0.03546] qBH=1.0000 qHolm=1.0000; dLL=0.16976 CIg=[+0.03199,+0.35012] CId=[+0.02670,+0.35543] qBH=1.0000 qHolm=1.0000
  - market: n=268 dBrier=0.02481 CIg=[+0.00854,+0.04411] CId=[+0.00801,+0.04143] qBH=1.0000 qHolm=1.0000; dLL=0.18328 CIg=[+0.04181,+0.36729] CId=[+0.04116,+0.37360] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=268 dBrier=-0.00894 CIg=[-0.02475,+0.00651] CId=[-0.02388,+0.00547] qBH=1.0000 qHolm=1.0000; dLL=0.02184 CIg=[-0.05047,+0.14191] CId=[-0.05033,+0.14438] qBH=1.0000 qHolm=1.0000
  - nb2: n=268 dBrier=0.02342 CIg=[+0.00710,+0.03979] CId=[+0.00702,+0.03990] qBH=1.0000 qHolm=1.0000; dLL=0.18028 CIg=[+0.04021,+0.36321] CId=[+0.03795,+0.37827] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=268 dBrier=0.02530 CIg=[+0.00975,+0.04166] CId=[+0.00936,+0.04131] qBH=1.0000 qHolm=1.0000; dLL=0.18440 CIg=[+0.03734,+0.36913] CId=[+0.04088,+0.36652] qBH=1.0000 qHolm=1.0000

### HIST_ALT_F1_reb | HIST_ALT | F1 | NBA | reb | scope=ALT | n=788 dates=158 | hit=0.4467
  model: Brier=0.24633 LL=0.68704 gamma=n/a n_train=None
  - gauss: n=788 dBrier=0.00830 CIg=[+0.00303,+0.01366] CId=[+0.00311,+0.01312] qBH=1.0000 qHolm=0.1759; dLL=0.01807 CIg=[+0.00666,+0.02965] CId=[+0.00688,+0.02843] qBH=1.0000 qHolm=1.0000
  - market: n=788 dBrier=0.00677 CIg=[+0.00118,+0.01249] CId=[+0.00117,+0.01228] qBH=1.0000 qHolm=1.0000; dLL=0.01491 CIg=[+0.00252,+0.02733] CId=[+0.00272,+0.02721] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=788 dBrier=-0.00306 CIg=[-0.00916,+0.00283] CId=[-0.00949,+0.00346] qBH=1.0000 qHolm=1.0000; dLL=-0.00640 CIg=[-0.01926,+0.00662] CId=[-0.02046,+0.00765] qBH=1.0000 qHolm=1.0000
  - nb2: n=788 dBrier=0.00841 CIg=[+0.00337,+0.01365] CId=[+0.00333,+0.01342] qBH=1.0000 qHolm=1.0000; dLL=0.01838 CIg=[+0.00753,+0.02972] CId=[+0.00727,+0.02949] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=788 dBrier=0.00843 CIg=[+0.00298,+0.01385] CId=[+0.00309,+0.01352] qBH=1.0000 qHolm=1.0000; dLL=0.01838 CIg=[+0.00654,+0.03009] CId=[+0.00690,+0.02952] qBH=1.0000 qHolm=1.0000

### HIST_UP_F1_reb | HIST_UP_ALT | F1 | NBA | reb | scope=UP_ALT | n=476 dates=142 | hit=0.3697
  model: Brier=0.23530 LL=0.66344 gamma=n/a n_train=None
  - gauss: n=476 dBrier=0.00296 CIg=[-0.00356,+0.00939] CId=[-0.00314,+0.00915] qBH=1.0000 qHolm=1.0000; dLL=0.00602 CIg=[-0.00759,+0.01978] CId=[-0.00688,+0.01946] qBH=1.0000 qHolm=1.0000
  - market: n=476 dBrier=-0.00102 CIg=[-0.00758,+0.00599] CId=[-0.00802,+0.00615] qBH=1.0000 qHolm=1.0000; dLL=-0.00214 CIg=[-0.01599,+0.01282] CId=[-0.01704,+0.01338] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=476 dBrier=-0.00686 CIg=[-0.01383,+0.00026] CId=[-0.01492,+0.00093] qBH=0.6089 qHolm=1.0000; dLL=-0.01396 CIg=[-0.02879,+0.00139] CId=[-0.03110,+0.00255] qBH=0.6660 qHolm=1.0000
  - nb2: n=476 dBrier=0.00285 CIg=[-0.00356,+0.00904] CId=[-0.00330,+0.00865] qBH=1.0000 qHolm=1.0000; dLL=0.00593 CIg=[-0.00746,+0.01900] CId=[-0.00732,+0.01832] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=476 dBrier=0.00195 CIg=[-0.00426,+0.00846] CId=[-0.00457,+0.00856] qBH=1.0000 qHolm=1.0000; dLL=0.00402 CIg=[-0.00916,+0.01788] CId=[-0.00996,+0.01798] qBH=1.0000 qHolm=1.0000

### HIST_ALT_F1_ast | HIST_ALT | F1 | NBA | ast | scope=ALT | n=442 dates=147 | hit=0.4593
  model: Brier=0.24974 LL=0.69409 gamma=n/a n_train=None
  - gauss: n=442 dBrier=0.00760 CIg=[-0.00100,+0.01608] CId=[-0.00164,+0.01665] qBH=1.0000 qHolm=1.0000; dLL=0.01688 CIg=[-0.00135,+0.03513] CId=[-0.00273,+0.03632] qBH=1.0000 qHolm=1.0000
  - market: n=442 dBrier=0.00893 CIg=[+0.00079,+0.01774] CId=[-0.00014,+0.01790] qBH=1.0000 qHolm=1.0000; dLL=0.01961 CIg=[+0.00201,+0.03903] CId=[+0.00016,+0.03935] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=442 dBrier=-0.00211 CIg=[-0.01130,+0.00759] CId=[-0.01123,+0.00675] qBH=1.0000 qHolm=1.0000; dLL=-0.00442 CIg=[-0.02386,+0.01592] CId=[-0.02353,+0.01433] qBH=1.0000 qHolm=1.0000
  - nb2: n=442 dBrier=0.00870 CIg=[+0.00023,+0.01750] CId=[-0.00016,+0.01800] qBH=1.0000 qHolm=1.0000; dLL=0.01912 CIg=[+0.00085,+0.03842] CId=[+0.00018,+0.03883] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=442 dBrier=0.00973 CIg=[+0.00109,+0.01798] CId=[+0.00128,+0.01800] qBH=1.0000 qHolm=1.0000; dLL=0.02123 CIg=[+0.00276,+0.03902] CId=[+0.00300,+0.03910] qBH=1.0000 qHolm=1.0000

### HIST_UP_F1_ast | HIST_UP_ALT | F1 | NBA | ast | scope=UP_ALT | n=240 dates=119 | hit=0.3958
  model: Brier=0.24336 LL=0.68027 gamma=n/a n_train=None
  - gauss: n=240 dBrier=0.00676 CIg=[-0.00664,+0.01861] CId=[-0.00535,+0.01912] qBH=1.0000 qHolm=1.0000; dLL=0.01423 CIg=[-0.01425,+0.03950] CId=[-0.01159,+0.04069] qBH=1.0000 qHolm=1.0000
  - market: n=240 dBrier=0.00651 CIg=[-0.00531,+0.01880] CId=[-0.00540,+0.01828] qBH=1.0000 qHolm=1.0000; dLL=0.01375 CIg=[-0.01157,+0.04028] CId=[-0.01230,+0.03908] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=240 dBrier=0.00446 CIg=[-0.00727,+0.01650] CId=[-0.00724,+0.01675] qBH=1.0000 qHolm=1.0000; dLL=0.00995 CIg=[-0.01441,+0.03539] CId=[-0.01447,+0.03557] qBH=1.0000 qHolm=1.0000
  - nb2: n=240 dBrier=0.00586 CIg=[-0.00661,+0.01783] CId=[-0.00590,+0.01873] qBH=1.0000 qHolm=1.0000; dLL=0.01230 CIg=[-0.01453,+0.03817] CId=[-0.01291,+0.04000] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=240 dBrier=0.00635 CIg=[-0.00553,+0.01873] CId=[-0.00456,+0.01755] qBH=1.0000 qHolm=1.0000; dLL=0.01335 CIg=[-0.01196,+0.04016] CId=[-0.01006,+0.03740] qBH=1.0000 qHolm=1.0000

### HIST_ALT_F2_pts | HIST_ALT | F2 | NBA | pts | scope=ALT | n=1732 dates=158 | hit=0.4833
  model: Brier=0.24676 LL=0.68667 gamma=n/a n_train=None
  - gauss: n=1732 dBrier=0.00131 CIg=[-0.00047,+0.00309] CId=[-0.00037,+0.00314] qBH=1.0000 qHolm=1.0000; dLL=0.00284 CIg=[-0.00087,+0.00662] CId=[-0.00073,+0.00677] qBH=1.0000 qHolm=1.0000
  - market: n=1732 dBrier=-0.00070 CIg=[-0.00336,+0.00201] CId=[-0.00339,+0.00197] qBH=1.0000 qHolm=1.0000; dLL=-0.00137 CIg=[-0.00697,+0.00426] CId=[-0.00697,+0.00428] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=1732 dBrier=-0.00022 CIg=[-0.00259,+0.00221] CId=[-0.00271,+0.00225] qBH=1.0000 qHolm=1.0000; dLL=-0.00055 CIg=[-0.00538,+0.00432] CId=[-0.00560,+0.00452] qBH=1.0000 qHolm=1.0000
  - nb2: n=1732 dBrier=0.00129 CIg=[-0.00052,+0.00312] CId=[-0.00062,+0.00312] qBH=1.0000 qHolm=1.0000; dLL=0.00270 CIg=[-0.00110,+0.00672] CId=[-0.00140,+0.00665] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=1732 dBrier=0.00034 CIg=[-0.00171,+0.00225] CId=[-0.00168,+0.00235] qBH=1.0000 qHolm=1.0000; dLL=0.00068 CIg=[-0.00373,+0.00474] CId=[-0.00352,+0.00498] qBH=1.0000 qHolm=1.0000

### HIST_UP_F2_pts | HIST_UP_ALT | F2 | NBA | pts | scope=UP_ALT | n=1008 dates=155 | hit=0.4425
  model: Brier=0.24696 LL=0.68698 gamma=n/a n_train=None
  - gauss: n=1008 dBrier=0.00200 CIg=[-0.00009,+0.00425] CId=[-0.00005,+0.00398] qBH=1.0000 qHolm=1.0000; dLL=0.00408 CIg=[-0.00019,+0.00862] CId=[-0.00011,+0.00811] qBH=1.0000 qHolm=1.0000
  - market: n=1008 dBrier=0.00047 CIg=[-0.00253,+0.00337] CId=[-0.00253,+0.00346] qBH=1.0000 qHolm=1.0000; dLL=0.00088 CIg=[-0.00521,+0.00681] CId=[-0.00522,+0.00699] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=1008 dBrier=0.00120 CIg=[-0.00172,+0.00413] CId=[-0.00182,+0.00424] qBH=1.0000 qHolm=1.0000; dLL=0.00239 CIg=[-0.00356,+0.00835] CId=[-0.00380,+0.00863] qBH=1.0000 qHolm=1.0000
  - nb2: n=1008 dBrier=0.00215 CIg=[-0.00024,+0.00450] CId=[-0.00014,+0.00435] qBH=1.0000 qHolm=1.0000; dLL=0.00436 CIg=[-0.00053,+0.00910] CId=[-0.00031,+0.00885] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=1008 dBrier=0.00111 CIg=[-0.00135,+0.00355] CId=[-0.00131,+0.00355] qBH=1.0000 qHolm=1.0000; dLL=0.00225 CIg=[-0.00281,+0.00729] CId=[-0.00269,+0.00721] qBH=1.0000 qHolm=1.0000

### HIST_ALT_F2_tpm | HIST_ALT | F2 | NBA | tpm | scope=ALT | n=384 dates=144 | hit=0.4375
  model: Brier=0.25031 LL=0.72447 gamma=n/a n_train=None
  - gauss: n=384 dBrier=0.02261 CIg=[+0.00963,+0.03624] CId=[+0.00846,+0.03684] qBH=1.0000 qHolm=0.1759; dLL=0.07644 CIg=[+0.02174,+0.15619] CId=[+0.02126,+0.15321] qBH=1.0000 qHolm=1.0000
  - market: n=384 dBrier=0.02290 CIg=[+0.01058,+0.03582] CId=[+0.01077,+0.03539] qBH=1.0000 qHolm=1.0000; dLL=0.07726 CIg=[+0.02376,+0.15752] CId=[+0.02257,+0.16180] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=384 dBrier=-0.00269 CIg=[-0.01719,+0.01175] CId=[-0.01781,+0.01244] qBH=1.0000 qHolm=1.0000; dLL=-0.09676 CIg=[-0.25462,+0.04456] CId=[-0.24500,+0.03931] qBH=0.9871 qHolm=1.0000
  - nb2: n=384 dBrier=0.02456 CIg=[+0.01136,+0.03826] CId=[+0.01183,+0.03685] qBH=1.0000 qHolm=1.0000; dLL=0.08091 CIg=[+0.02422,+0.16872] CId=[+0.02488,+0.16018] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=384 dBrier=0.02437 CIg=[+0.01131,+0.03725] CId=[+0.01205,+0.03799] qBH=1.0000 qHolm=1.0000; dLL=0.08045 CIg=[+0.02485,+0.15980] CId=[+0.02715,+0.16649] qBH=1.0000 qHolm=1.0000

### HIST_UP_F2_tpm | HIST_UP_ALT | F2 | NBA | tpm | scope=UP_ALT | n=250 dates=120 | hit=0.3360
  model: Brier=0.24309 LL=0.68117 gamma=n/a n_train=None
  - gauss: n=250 dBrier=0.02032 CIg=[+0.00482,+0.03611] CId=[+0.00387,+0.03616] qBH=1.0000 qHolm=1.0000; dLL=0.04358 CIg=[+0.00911,+0.07856] CId=[+0.00735,+0.07849] qBH=1.0000 qHolm=1.0000
  - market: n=250 dBrier=0.02011 CIg=[+0.00510,+0.03514] CId=[+0.00476,+0.03397] qBH=1.0000 qHolm=1.0000; dLL=0.04316 CIg=[+0.00978,+0.07838] CId=[+0.00783,+0.07530] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=250 dBrier=-0.00269 CIg=[-0.01806,+0.01334] CId=[-0.01905,+0.01355] qBH=1.0000 qHolm=1.0000; dLL=-0.00578 CIg=[-0.04003,+0.03019] CId=[-0.04220,+0.03127] qBH=1.0000 qHolm=1.0000
  - nb2: n=250 dBrier=0.02130 CIg=[+0.00763,+0.03618] CId=[+0.00686,+0.03523] qBH=1.0000 qHolm=1.0000; dLL=0.04582 CIg=[+0.01425,+0.07931] CId=[+0.01316,+0.07789] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=250 dBrier=0.02232 CIg=[+0.00699,+0.03663] CId=[+0.00811,+0.03596] qBH=1.0000 qHolm=1.0000; dLL=0.04804 CIg=[+0.01349,+0.08053] CId=[+0.01562,+0.07901] qBH=1.0000 qHolm=1.0000

### HIST_ALT_F2_reb | HIST_ALT | F2 | NBA | reb | scope=ALT | n=708 dates=150 | hit=0.4209
  model: Brier=0.24657 LL=0.68737 gamma=n/a n_train=None
  - gauss: n=708 dBrier=0.00458 CIg=[-0.00152,+0.01114] CId=[-0.00189,+0.01127] qBH=1.0000 qHolm=1.0000; dLL=0.00999 CIg=[-0.00308,+0.02431] CId=[-0.00405,+0.02433] qBH=1.0000 qHolm=1.0000
  - market: n=708 dBrier=0.00475 CIg=[-0.00166,+0.01161] CId=[-0.00193,+0.01137] qBH=1.0000 qHolm=1.0000; dLL=0.01064 CIg=[-0.00334,+0.02533] CId=[-0.00375,+0.02485] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=708 dBrier=0.00271 CIg=[-0.00351,+0.00924] CId=[-0.00360,+0.00901] qBH=1.0000 qHolm=1.0000; dLL=0.00588 CIg=[-0.00723,+0.01959] CId=[-0.00728,+0.01903] qBH=1.0000 qHolm=1.0000
  - nb2: n=708 dBrier=0.00508 CIg=[-0.00129,+0.01125] CId=[-0.00201,+0.01183] qBH=1.0000 qHolm=1.0000; dLL=0.01133 CIg=[-0.00235,+0.02489] CId=[-0.00383,+0.02599] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=708 dBrier=0.00584 CIg=[-0.00035,+0.01223] CId=[-0.00133,+0.01263] qBH=1.0000 qHolm=1.0000; dLL=0.01286 CIg=[-0.00054,+0.02659] CId=[-0.00241,+0.02745] qBH=1.0000 qHolm=1.0000

### HIST_UP_F2_reb | HIST_UP_ALT | F2 | NBA | reb | scope=UP_ALT | n=450 dates=138 | hit=0.3600
  model: Brier=0.23916 LL=0.67121 gamma=n/a n_train=None
  - gauss: n=450 dBrier=0.00436 CIg=[-0.00286,+0.01190] CId=[-0.00311,+0.01195] qBH=1.0000 qHolm=1.0000; dLL=0.00843 CIg=[-0.00680,+0.02449] CId=[-0.00725,+0.02444] qBH=1.0000 qHolm=1.0000
  - market: n=450 dBrier=0.00351 CIg=[-0.00391,+0.01087] CId=[-0.00412,+0.01063] qBH=1.0000 qHolm=1.0000; dLL=0.00694 CIg=[-0.00897,+0.02286] CId=[-0.00934,+0.02214] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=450 dBrier=0.00099 CIg=[-0.00638,+0.00811] CId=[-0.00549,+0.00795] qBH=1.0000 qHolm=1.0000; dLL=0.00171 CIg=[-0.01386,+0.01681] CId=[-0.01202,+0.01590] qBH=1.0000 qHolm=1.0000
  - nb2: n=450 dBrier=0.00391 CIg=[-0.00332,+0.01126] CId=[-0.00388,+0.01134] qBH=1.0000 qHolm=1.0000; dLL=0.00779 CIg=[-0.00721,+0.02337] CId=[-0.00872,+0.02366] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=450 dBrier=0.00502 CIg=[-0.00229,+0.01252] CId=[-0.00234,+0.01225] qBH=1.0000 qHolm=1.0000; dLL=0.01001 CIg=[-0.00552,+0.02586] CId=[-0.00550,+0.02548] qBH=1.0000 qHolm=1.0000

### HIST_ALT_F2_ast | HIST_ALT | F2 | NBA | ast | scope=ALT | n=482 dates=148 | hit=0.4378
  model: Brier=0.25217 LL=0.69927 gamma=n/a n_train=None
  - gauss: n=482 dBrier=0.00337 CIg=[-0.00525,+0.01170] CId=[-0.00471,+0.01164] qBH=1.0000 qHolm=1.0000; dLL=0.00844 CIg=[-0.00988,+0.02672] CId=[-0.00911,+0.02617] qBH=1.0000 qHolm=1.0000
  - market: n=482 dBrier=0.00602 CIg=[-0.00199,+0.01452] CId=[-0.00246,+0.01477] qBH=1.0000 qHolm=1.0000; dLL=0.01383 CIg=[-0.00384,+0.03273] CId=[-0.00474,+0.03311] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=482 dBrier=-0.01172 CIg=[-0.02008,-0.00351] CId=[-0.02007,-0.00345] qBH=0.2879 qHolm=1.0000; dLL=-0.02666 CIg=[-0.04480,-0.00906] CId=[-0.04472,-0.00904] qBH=0.2879 qHolm=1.0000
  - nb2: n=482 dBrier=0.00501 CIg=[-0.00334,+0.01368] CId=[-0.00323,+0.01324] qBH=1.0000 qHolm=1.0000; dLL=0.01185 CIg=[-0.00601,+0.03126] CId=[-0.00599,+0.03005] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=482 dBrier=0.00705 CIg=[-0.00095,+0.01558] CId=[-0.00171,+0.01571] qBH=1.0000 qHolm=1.0000; dLL=0.01601 CIg=[-0.00214,+0.03453] CId=[-0.00302,+0.03504] qBH=1.0000 qHolm=1.0000

### HIST_UP_F2_ast | HIST_UP_ALT | F2 | NBA | ast | scope=UP_ALT | n=327 dates=139 | hit=0.4067
  model: Brier=0.24535 LL=0.68470 gamma=n/a n_train=None
  - gauss: n=327 dBrier=0.00339 CIg=[-0.00597,+0.01308] CId=[-0.00664,+0.01315] qBH=1.0000 qHolm=1.0000; dLL=0.00806 CIg=[-0.01253,+0.02886] CId=[-0.01338,+0.02893] qBH=1.0000 qHolm=1.0000
  - market: n=327 dBrier=0.00377 CIg=[-0.00592,+0.01412] CId=[-0.00641,+0.01357] qBH=1.0000 qHolm=1.0000; dLL=0.00849 CIg=[-0.01275,+0.03129] CId=[-0.01397,+0.02963] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=327 dBrier=-0.00755 CIg=[-0.01765,+0.00290] CId=[-0.01784,+0.00280] qBH=0.9510 qHolm=1.0000; dLL=-0.01620 CIg=[-0.03740,+0.00590] CId=[-0.03796,+0.00595] qBH=0.9510 qHolm=1.0000
  - nb2: n=327 dBrier=0.00432 CIg=[-0.00560,+0.01396] CId=[-0.00526,+0.01366] qBH=1.0000 qHolm=1.0000; dLL=0.00985 CIg=[-0.01144,+0.03053] CId=[-0.01091,+0.03049] qBH=1.0000 qHolm=1.0000
  - nb2_role: n=327 dBrier=0.00582 CIg=[-0.00405,+0.01520] CId=[-0.00340,+0.01539] qBH=1.0000 qHolm=1.0000; dLL=0.01283 CIg=[-0.00847,+0.03282] CId=[-0.00732,+0.03342] qBH=1.0000 qHolm=1.0000

### F3_ALT_pts | F3_ALT | F3 | NBA | pts | scope=ALT | n=2167 dates=17 | hit=0.3609
  model: Brier=0.12558 LL=0.43260 gamma=n/a n_train=None
  - existing: n=2167 dBrier=0.00323 CIg=[-0.00064,+0.00710] CId=[-0.00013,+0.00727] qBH=1.0000 qHolm=1.0000; dLL=0.02621 CIg=[+0.00518,+0.04970] CId=[+0.00899,+0.05169] qBH=1.0000 qHolm=1.0000
  - gauss: n=2167 dBrier=0.00391 CIg=[+0.00075,+0.00684] CId=[+0.00094,+0.00714] qBH=1.0000 qHolm=1.0000; dLL=-0.01205 CIg=[-0.04284,+0.01506] CId=[-0.03427,+0.01870] qBH=1.0000 qHolm=1.0000
  - market: n=2167 dBrier=0.00809 CIg=[+0.00470,+0.01136] CId=[+0.00447,+0.01222] qBH=1.0000 qHolm=1.0000; dLL=0.04205 CIg=[+0.02193,+0.06553] CId=[+0.02406,+0.07068] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=2167 dBrier=0.00407 CIg=[+0.00146,+0.00661] CId=[+0.00175,+0.00643] qBH=1.0000 qHolm=1.0000; dLL=-0.00370 CIg=[-0.01890,+0.00957] CId=[-0.01276,+0.00634] qBH=1.0000 qHolm=1.0000
  - nb2: n=2167 dBrier=0.00266 CIg=[-0.00019,+0.00522] CId=[+0.00006,+0.00554] qBH=1.0000 qHolm=1.0000; dLL=0.02598 CIg=[+0.00791,+0.04903] CId=[+0.00926,+0.05070] qBH=1.0000 qHolm=1.0000

### F3_UP_pts | F3_UP_ALT | F3 | NBA | pts | scope=UP_ALT | n=1458 dates=17 | hit=0.1303
  model: Brier=0.11480 LL=0.38886 gamma=n/a n_train=None
  - existing: n=1458 dBrier=0.00212 CIg=[-0.00151,+0.00548] CId=[-0.00180,+0.00659] qBH=1.0000 qHolm=1.0000; dLL=0.00749 CIg=[-0.00484,+0.01976] CId=[-0.00512,+0.01986] qBH=1.0000 qHolm=1.0000
  - gauss: n=1458 dBrier=0.00130 CIg=[-0.00221,+0.00474] CId=[-0.00224,+0.00468] qBH=1.0000 qHolm=1.0000; dLL=-0.03361 CIg=[-0.06596,-0.00467] CId=[-0.05918,-0.01052] qBH=0.3372 qHolm=1.0000
  - market: n=1458 dBrier=0.00551 CIg=[+0.00217,+0.00845] CId=[+0.00211,+0.00902] qBH=1.0000 qHolm=1.0000; dLL=0.02041 CIg=[+0.00884,+0.03117] CId=[+0.00930,+0.03050] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=1458 dBrier=0.00228 CIg=[-0.00069,+0.00504] CId=[-0.00059,+0.00507] qBH=1.0000 qHolm=1.0000; dLL=-0.00366 CIg=[-0.01730,+0.00838] CId=[-0.01621,+0.00673] qBH=1.0000 qHolm=1.0000
  - nb2: n=1458 dBrier=-0.00033 CIg=[-0.00304,+0.00229] CId=[-0.00265,+0.00239] qBH=1.0000 qHolm=1.0000; dLL=0.00211 CIg=[-0.00627,+0.01067] CId=[-0.00544,+0.00939] qBH=1.0000 qHolm=1.0000

### F3_ALT_tpm | F3_ALT | F3 | NBA | tpm | scope=ALT | n=2295 dates=17 | hit=0.3416
  model: Brier=0.12119 LL=0.51028 gamma=n/a n_train=None
  - existing: n=2295 dBrier=0.00835 CIg=[+0.00477,+0.01178] CId=[+0.00593,+0.01118] qBH=1.0000 qHolm=1.0000; dLL=0.13072 CIg=[+0.07769,+0.19117] CId=[+0.09273,+0.17412] qBH=1.0000 qHolm=1.0000
  - gauss: n=2295 dBrier=0.00508 CIg=[+0.00143,+0.00874] CId=[+0.00132,+0.00888] qBH=1.0000 qHolm=1.0000; dLL=0.03370 CIg=[-0.02327,+0.09704] CId=[-0.02190,+0.09163] qBH=1.0000 qHolm=1.0000
  - market: n=2295 dBrier=0.01073 CIg=[+0.00732,+0.01414] CId=[+0.00795,+0.01367] qBH=1.0000 qHolm=1.0000; dLL=0.13918 CIg=[+0.08538,+0.19792] CId=[+0.09855,+0.18529] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=2295 dBrier=-0.00074 CIg=[-0.00383,+0.00232] CId=[-0.00352,+0.00260] qBH=1.0000 qHolm=1.0000; dLL=0.01923 CIg=[-0.01947,+0.06262] CId=[-0.00344,+0.05107] qBH=1.0000 qHolm=1.0000
  - nb2: n=2295 dBrier=0.00993 CIg=[+0.00631,+0.01339] CId=[+0.00714,+0.01290] qBH=1.0000 qHolm=1.0000; dLL=0.13484 CIg=[+0.08056,+0.19692] CId=[+0.09611,+0.18146] qBH=1.0000 qHolm=1.0000

### F3_UP_tpm | F3_UP_ALT | F3 | NBA | tpm | scope=UP_ALT | n=1611 dates=17 | hit=0.1260
  model: Brier=0.11112 LL=0.40760 gamma=n/a n_train=None
  - existing: n=1611 dBrier=0.00377 CIg=[+0.00023,+0.00739] CId=[+0.00073,+0.00654] qBH=1.0000 qHolm=1.0000; dLL=0.04281 CIg=[+0.01369,+0.07838] CId=[+0.01248,+0.08068] qBH=1.0000 qHolm=1.0000
  - gauss: n=1611 dBrier=0.00139 CIg=[-0.00289,+0.00519] CId=[-0.00330,+0.00525] qBH=1.0000 qHolm=1.0000; dLL=-0.05518 CIg=[-0.10238,-0.01718] CId=[-0.08460,-0.02876] qBH=0.0586 qHolm=1.0000
  - market: n=1611 dBrier=0.00614 CIg=[+0.00272,+0.00963] CId=[+0.00264,+0.00919] qBH=1.0000 qHolm=1.0000; dLL=0.05175 CIg=[+0.02291,+0.09134] CId=[+0.02056,+0.08773] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=1611 dBrier=-0.00282 CIg=[-0.00624,+0.00041] CId=[-0.00604,+0.00051] qBH=0.6660 qHolm=1.0000; dLL=-0.01185 CIg=[-0.02460,-0.00029] CId=[-0.02361,+0.00015] qBH=0.5000 qHolm=1.0000
  - nb2: n=1611 dBrier=0.00644 CIg=[+0.00290,+0.01004] CId=[+0.00281,+0.00947] qBH=1.0000 qHolm=1.0000; dLL=0.05010 CIg=[+0.02189,+0.08581] CId=[+0.02060,+0.08170] qBH=1.0000 qHolm=1.0000

### F3_ALT_reb | F3_ALT | F3 | NBA | reb | scope=ALT | n=2393 dates=17 | hit=0.4283
  model: Brier=0.11125 LL=0.41131 gamma=n/a n_train=None
  - existing: n=2393 dBrier=0.00562 CIg=[+0.00267,+0.00836] CId=[+0.00307,+0.00817] qBH=1.0000 qHolm=1.0000; dLL=0.04787 CIg=[+0.02377,+0.07700] CId=[+0.02568,+0.07334] qBH=1.0000 qHolm=1.0000
  - gauss: n=2393 dBrier=0.00435 CIg=[+0.00184,+0.00680] CId=[+0.00194,+0.00643] qBH=1.0000 qHolm=1.0000; dLL=-0.00142 CIg=[-0.03036,+0.02710] CId=[-0.02958,+0.02421] qBH=1.0000 qHolm=1.0000
  - market: n=2393 dBrier=0.00841 CIg=[+0.00586,+0.01084] CId=[+0.00600,+0.01101] qBH=1.0000 qHolm=1.0000; dLL=0.05660 CIg=[+0.03349,+0.08408] CId=[+0.03519,+0.08109] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=2393 dBrier=0.00192 CIg=[-0.00034,+0.00411] CId=[-0.00063,+0.00435] qBH=1.0000 qHolm=1.0000; dLL=0.00257 CIg=[-0.00584,+0.01048] CId=[-0.00855,+0.01306] qBH=1.0000 qHolm=1.0000
  - nb2: n=2393 dBrier=0.00533 CIg=[+0.00275,+0.00784] CId=[+0.00290,+0.00760] qBH=1.0000 qHolm=1.0000; dLL=0.04763 CIg=[+0.02204,+0.07524] CId=[+0.02277,+0.07221] qBH=1.0000 qHolm=1.0000

### F3_UP_reb | F3_UP_ALT | F3 | NBA | reb | scope=UP_ALT | n=1416 dates=17 | hit=0.1179
  model: Brier=0.10788 LL=0.37809 gamma=n/a n_train=None
  - existing: n=1416 dBrier=0.00367 CIg=[+0.00047,+0.00683] CId=[+0.00048,+0.00688] qBH=1.0000 qHolm=1.0000; dLL=0.01961 CIg=[+0.00131,+0.04170] CId=[+0.00066,+0.04849] qBH=1.0000 qHolm=1.0000
  - gauss: n=1416 dBrier=0.00290 CIg=[-0.00007,+0.00570] CId=[+0.00029,+0.00510] qBH=1.0000 qHolm=1.0000; dLL=-0.01978 CIg=[-0.04763,+0.00362] CId=[-0.05068,-0.00054] qBH=0.7095 qHolm=1.0000
  - market: n=1416 dBrier=0.00573 CIg=[+0.00265,+0.00875] CId=[+0.00241,+0.00868] qBH=1.0000 qHolm=1.0000; dLL=0.02542 CIg=[+0.00756,+0.04749] CId=[+0.00701,+0.04919] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=1416 dBrier=0.00141 CIg=[-0.00095,+0.00375] CId=[-0.00067,+0.00384] qBH=1.0000 qHolm=1.0000; dLL=0.00187 CIg=[-0.00624,+0.00962] CId=[-0.00565,+0.00993] qBH=1.0000 qHolm=1.0000
  - nb2: n=1416 dBrier=0.00292 CIg=[-0.00009,+0.00554] CId=[+0.00011,+0.00556] qBH=1.0000 qHolm=1.0000; dLL=0.01711 CIg=[-0.00036,+0.03910] CId=[+0.00013,+0.03893] qBH=1.0000 qHolm=1.0000

### F3_ALT_ast | F3_ALT | F3 | NBA | ast | scope=ALT | n=1441 dates=17 | hit=0.4164
  model: Brier=0.11044 LL=0.42776 gamma=n/a n_train=None
  - existing: n=1441 dBrier=0.00782 CIg=[+0.00454,+0.01114] CId=[+0.00526,+0.01009] qBH=1.0000 qHolm=1.0000; dLL=0.07681 CIg=[+0.03778,+0.12294] CId=[+0.03563,+0.13513] qBH=1.0000 qHolm=1.0000
  - gauss: n=1441 dBrier=0.00618 CIg=[+0.00314,+0.00898] CId=[+0.00456,+0.00824] qBH=1.0000 qHolm=1.0000; dLL=0.04564 CIg=[+0.00819,+0.08566] CId=[+0.00779,+0.09806] qBH=1.0000 qHolm=1.0000
  - market: n=1441 dBrier=0.01102 CIg=[+0.00832,+0.01361] CId=[+0.00806,+0.01392] qBH=1.0000 qHolm=1.0000; dLL=0.08726 CIg=[+0.05073,+0.13121] CId=[+0.04579,+0.14410] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=1441 dBrier=0.00313 CIg=[+0.00037,+0.00588] CId=[+0.00038,+0.00552] qBH=1.0000 qHolm=1.0000; dLL=-0.00208 CIg=[-0.03438,+0.02630] CId=[-0.03669,+0.02605] qBH=1.0000 qHolm=1.0000
  - nb2: n=1441 dBrier=0.00907 CIg=[+0.00617,+0.01210] CId=[+0.00643,+0.01155] qBH=1.0000 qHolm=1.0000; dLL=0.08229 CIg=[+0.04579,+0.12434] CId=[+0.04237,+0.13616] qBH=1.0000 qHolm=1.0000

### F3_UP_ast | F3_UP_ALT | F3 | NBA | ast | scope=UP_ALT | n=869 dates=17 | hit=0.1139
  model: Brier=0.10489 LL=0.35934 gamma=n/a n_train=None
  - existing: n=869 dBrier=0.00940 CIg=[+0.00508,+0.01369] CId=[+0.00590,+0.01219] qBH=1.0000 qHolm=1.0000; dLL=0.02860 CIg=[+0.01272,+0.04533] CId=[+0.01576,+0.03994] qBH=1.0000 qHolm=1.0000
  - gauss: n=869 dBrier=0.00601 CIg=[+0.00288,+0.00892] CId=[+0.00280,+0.00899] qBH=1.0000 qHolm=1.0000; dLL=-0.00501 CIg=[-0.03390,+0.01993] CId=[-0.02523,+0.01480] qBH=1.0000 qHolm=1.0000
  - market: n=869 dBrier=0.00943 CIg=[+0.00605,+0.01275] CId=[+0.00641,+0.01284] qBH=1.0000 qHolm=1.0000; dLL=0.03163 CIg=[+0.01912,+0.04513] CId=[+0.01823,+0.04733] qBH=1.0000 qHolm=1.0000
  - mix_nopool: n=869 dBrier=0.00314 CIg=[-0.00001,+0.00624] CId=[-0.00002,+0.00634] qBH=1.0000 qHolm=1.0000; dLL=0.00872 CIg=[-0.00402,+0.02057] CId=[-0.00609,+0.02218] qBH=1.0000 qHolm=1.0000
  - nb2: n=869 dBrier=0.00796 CIg=[+0.00431,+0.01178] CId=[+0.00429,+0.01110] qBH=1.0000 qHolm=1.0000; dLL=0.02734 CIg=[+0.01365,+0.04124] CId=[+0.01401,+0.04055] qBH=1.0000 qHolm=1.0000

### NFL_ALT_F1_rec_yds | NFL_ALT | F1 | NFL | rec_yds | scope=ALT | n=4315 dates=49 | hit=0.4820
  model: Brier=0.24623 LL=0.68877 gamma=n/a n_train=None
  - gauss: n=4315 dBrier=0.00086 CIg=[-0.00040,+0.00213] CId=[-0.00020,+0.00192] qBH=1.0000 qHolm=1.0000; dLL=0.00455 CIg=[-0.00103,+0.01278] CId=[-0.00043,+0.01146] qBH=1.0000 qHolm=1.0000
  - market: n=4315 dBrier=0.00133 CIg=[-0.00013,+0.00282] CId=[+0.00029,+0.00248] qBH=1.0000 qHolm=1.0000; dLL=0.00596 CIg=[+0.00042,+0.01390] CId=[+0.00119,+0.01289] qBH=1.0000 qHolm=1.0000
  - nb2: n=4315 dBrier=-0.00356 CIg=[-0.00638,-0.00085] CId=[-0.00622,-0.00086] qBH=0.2879 qHolm=1.0000; dLL=-0.00995 CIg=[-0.01937,+0.00062] CId=[-0.01913,+0.00115] qBH=0.5357 qHolm=1.0000
  - single: n=4315 dBrier=-0.00356 CIg=[-0.00653,-0.00070] CId=[-0.00619,-0.00076] qBH=0.2879 qHolm=1.0000; dLL=-0.00995 CIg=[-0.01996,+0.00032] CId=[-0.01897,+0.00009] qBH=0.5189 qHolm=1.0000

### NFL_UP_F1_rec_yds | NFL_UP_ALT | F1 | NFL | rec_yds | scope=UP_ALT | n=2377 dates=49 | hit=0.4518
  model: Brier=0.24329 LL=0.68060 gamma=n/a n_train=None
  - gauss: n=2377 dBrier=0.00110 CIg=[-0.00096,+0.00317] CId=[-0.00095,+0.00312] qBH=1.0000 qHolm=1.0000; dLL=0.00246 CIg=[-0.00309,+0.00874] CId=[-0.00315,+0.00860] qBH=1.0000 qHolm=1.0000
  - market: n=2377 dBrier=0.00143 CIg=[-0.00081,+0.00347] CId=[-0.00050,+0.00342] qBH=1.0000 qHolm=1.0000; dLL=0.00397 CIg=[-0.00180,+0.00961] CId=[-0.00125,+0.01024] qBH=1.0000 qHolm=1.0000
  - nb2: n=2377 dBrier=-0.00497 CIg=[-0.01006,-0.00009] CId=[-0.00981,+0.00047] qBH=0.5660 qHolm=1.0000; dLL=-0.01943 CIg=[-0.03397,-0.00548] CId=[-0.03270,-0.00502] qBH=0.2879 qHolm=1.0000
  - single: n=2377 dBrier=-0.00497 CIg=[-0.01020,+0.00005] CId=[-0.00984,+0.00036] qBH=0.5357 qHolm=1.0000; dLL=-0.01943 CIg=[-0.03417,-0.00478] CId=[-0.03330,-0.00508] qBH=0.2879 qHolm=1.0000

### NFL_ALT_F1_rec | NFL_ALT | F1 | NFL | rec | scope=ALT | n=1260 dates=49 | hit=0.4151
  model: Brier=0.22813 LL=0.68621 gamma=n/a n_train=None
  - gauss: n=1260 dBrier=0.00765 CIg=[+0.00196,+0.01343] CId=[+0.00293,+0.01242] qBH=1.0000 qHolm=1.0000; dLL=0.05225 CIg=[+0.01655,+0.09471] CId=[+0.01624,+0.10333] qBH=1.0000 qHolm=1.0000
  - market: n=1260 dBrier=0.00953 CIg=[+0.00351,+0.01570] CId=[+0.00452,+0.01500] qBH=1.0000 qHolm=1.0000; dLL=0.05714 CIg=[+0.01885,+0.10273] CId=[+0.01829,+0.11141] qBH=1.0000 qHolm=1.0000
  - nb2: n=1260 dBrier=0.00941 CIg=[+0.00368,+0.01547] CId=[+0.00426,+0.01450] qBH=1.0000 qHolm=1.0000; dLL=0.05711 CIg=[+0.02003,+0.10065] CId=[+0.02075,+0.11184] qBH=1.0000 qHolm=1.0000
  - single: n=1260 dBrier=0.00941 CIg=[+0.00331,+0.01550] CId=[+0.00466,+0.01464] qBH=1.0000 qHolm=1.0000; dLL=0.05711 CIg=[+0.01869,+0.10132] CId=[+0.02085,+0.10924] qBH=1.0000 qHolm=1.0000

### NFL_UP_F1_rec | NFL_UP_ALT | F1 | NFL | rec | scope=UP_ALT | n=891 dates=49 | hit=0.3176
  model: Brier=0.22020 LL=0.63316 gamma=n/a n_train=None
  - gauss: n=891 dBrier=0.00288 CIg=[-0.00342,+0.00925] CId=[-0.00333,+0.00940] qBH=1.0000 qHolm=1.0000; dLL=0.00545 CIg=[-0.00959,+0.02050] CId=[-0.00994,+0.02166] qBH=1.0000 qHolm=1.0000
  - market: n=891 dBrier=0.00454 CIg=[-0.00136,+0.01078] CId=[-0.00111,+0.01008] qBH=1.0000 qHolm=1.0000; dLL=0.01006 CIg=[-0.00366,+0.02487] CId=[-0.00309,+0.02358] qBH=1.0000 qHolm=1.0000
  - nb2: n=891 dBrier=0.00431 CIg=[-0.00173,+0.01012] CId=[-0.00128,+0.00994] qBH=1.0000 qHolm=1.0000; dLL=0.00984 CIg=[-0.00459,+0.02379] CId=[-0.00306,+0.02319] qBH=1.0000 qHolm=1.0000
  - single: n=891 dBrier=0.00431 CIg=[-0.00197,+0.01062] CId=[-0.00134,+0.01009] qBH=1.0000 qHolm=0.1759; dLL=0.00984 CIg=[-0.00432,+0.02469] CId=[-0.00271,+0.02336] qBH=1.0000 qHolm=1.0000

### NFL_ALT_F1_rush_yds | NFL_ALT | F1 | NFL | rush_yds | scope=ALT | n=2106 dates=49 | hit=0.4634
  model: Brier=0.24476 LL=0.68849 gamma=n/a n_train=None
  - gauss: n=2106 dBrier=0.00179 CIg=[-0.00003,+0.00368] CId=[-0.00023,+0.00398] qBH=1.0000 qHolm=1.0000; dLL=0.00943 CIg=[-0.00019,+0.02400] CId=[-0.00131,+0.02594] qBH=1.0000 qHolm=1.0000
  - market: n=2106 dBrier=0.00291 CIg=[+0.00057,+0.00528] CId=[+0.00037,+0.00566] qBH=1.0000 qHolm=1.0000; dLL=0.01245 CIg=[+0.00252,+0.02760] CId=[+0.00136,+0.02878] qBH=1.0000 qHolm=1.0000
  - nb2: n=2106 dBrier=-0.00051 CIg=[-0.00366,+0.00257] CId=[-0.00324,+0.00220] qBH=1.0000 qHolm=1.0000; dLL=0.00184 CIg=[-0.01098,+0.01885] CId=[-0.01011,+0.01732] qBH=1.0000 qHolm=1.0000
  - single: n=2106 dBrier=-0.00051 CIg=[-0.00370,+0.00261] CId=[-0.00323,+0.00224] qBH=1.0000 qHolm=1.0000; dLL=0.00184 CIg=[-0.01037,+0.01788] CId=[-0.00984,+0.01786] qBH=1.0000 qHolm=1.0000

### NFL_UP_F1_rush_yds | NFL_UP_ALT | F1 | NFL | rush_yds | scope=UP_ALT | n=1149 dates=49 | hit=0.4334
  model: Brier=0.23785 LL=0.66830 gamma=n/a n_train=None
  - gauss: n=1149 dBrier=0.00083 CIg=[-0.00177,+0.00353] CId=[-0.00168,+0.00325] qBH=1.0000 qHolm=1.0000; dLL=0.00141 CIg=[-0.00626,+0.00856] CId=[-0.00604,+0.00794] qBH=1.0000 qHolm=1.0000
  - market: n=1149 dBrier=0.00204 CIg=[-0.00088,+0.00508] CId=[-0.00070,+0.00448] qBH=1.0000 qHolm=1.0000; dLL=0.00500 CIg=[-0.00174,+0.01188] CId=[-0.00120,+0.01073] qBH=1.0000 qHolm=1.0000
  - nb2: n=1149 dBrier=-0.00059 CIg=[-0.00605,+0.00464] CId=[-0.00509,+0.00372] qBH=1.0000 qHolm=1.0000; dLL=-0.00698 CIg=[-0.02173,+0.00772] CId=[-0.02011,+0.00504] qBH=1.0000 qHolm=1.0000
  - single: n=1149 dBrier=-0.00059 CIg=[-0.00565,+0.00462] CId=[-0.00514,+0.00416] qBH=1.0000 qHolm=1.0000; dLL=-0.00698 CIg=[-0.02126,+0.00775] CId=[-0.01996,+0.00558] qBH=1.0000 qHolm=1.0000

### NFL_ALT_F2_rec_yds | NFL_ALT | F2 | NFL | rec_yds | scope=ALT | n=5424 dates=48 | hit=0.4705
  model: Brier=0.24878 LL=0.69470 gamma=n/a n_train=None
  - gauss: n=5424 dBrier=0.00030 CIg=[-0.00056,+0.00118] CId=[-0.00061,+0.00115] qBH=1.0000 qHolm=1.0000; dLL=0.00467 CIg=[-0.00105,+0.01302] CId=[-0.00135,+0.01216] qBH=1.0000 qHolm=1.0000
  - market: n=5424 dBrier=-0.00015 CIg=[-0.00109,+0.00087] CId=[-0.00114,+0.00092] qBH=1.0000 qHolm=1.0000; dLL=0.00375 CIg=[-0.00230,+0.01219] CId=[-0.00250,+0.01179] qBH=1.0000 qHolm=1.0000
  - nb2: n=5424 dBrier=-0.00218 CIg=[-0.00412,-0.00022] CId=[-0.00390,-0.00041] qBH=0.3895 qHolm=1.0000; dLL=-0.00157 CIg=[-0.00880,+0.00758] CId=[-0.00890,+0.00720] qBH=1.0000 qHolm=1.0000
  - single: n=5424 dBrier=-0.00218 CIg=[-0.00410,-0.00027] CId=[-0.00403,-0.00054] qBH=0.3518 qHolm=1.0000; dLL=-0.00157 CIg=[-0.00862,+0.00698] CId=[-0.00911,+0.00663] qBH=1.0000 qHolm=1.0000

### NFL_UP_F2_rec_yds | NFL_UP_ALT | F2 | NFL | rec_yds | scope=UP_ALT | n=2653 dates=48 | hit=0.4387
  model: Brier=0.24719 LL=0.68711 gamma=n/a n_train=None
  - gauss: n=2653 dBrier=0.00052 CIg=[-0.00064,+0.00160] CId=[-0.00038,+0.00141] qBH=1.0000 qHolm=1.0000; dLL=0.00072 CIg=[-0.00189,+0.00312] CId=[-0.00126,+0.00268] qBH=1.0000 qHolm=1.0000
  - market: n=2653 dBrier=-0.00080 CIg=[-0.00192,+0.00033] CId=[-0.00151,+0.00000] qBH=0.9542 qHolm=1.0000; dLL=-0.00191 CIg=[-0.00430,+0.00043] CId=[-0.00350,-0.00020] qBH=0.6733 qHolm=1.0000
  - nb2: n=2653 dBrier=-0.00118 CIg=[-0.00423,+0.00188] CId=[-0.00361,+0.00151] qBH=1.0000 qHolm=1.0000; dLL=-0.00487 CIg=[-0.01246,+0.00250] CId=[-0.01160,+0.00170] qBH=0.9871 qHolm=1.0000
  - single: n=2653 dBrier=-0.00118 CIg=[-0.00415,+0.00183] CId=[-0.00385,+0.00145] qBH=1.0000 qHolm=1.0000; dLL=-0.00487 CIg=[-0.01236,+0.00231] CId=[-0.01187,+0.00154] qBH=0.9779 qHolm=1.0000

### NFL_ALT_F2_rec | NFL_ALT | F2 | NFL | rec | scope=ALT | n=617 dates=46 | hit=0.4408
  model: Brier=0.24373 LL=0.69965 gamma=n/a n_train=None
  - gauss: n=617 dBrier=0.00246 CIg=[-0.00572,+0.01061] CId=[-0.00567,+0.01129] qBH=1.0000 qHolm=1.0000; dLL=0.02342 CIg=[-0.01166,+0.07288] CId=[-0.01055,+0.07581] qBH=1.0000 qHolm=1.0000
  - market: n=617 dBrier=0.00907 CIg=[+0.00018,+0.01845] CId=[-0.00119,+0.02045] qBH=1.0000 qHolm=1.0000; dLL=0.03793 CIg=[+0.00135,+0.08992] CId=[-0.00044,+0.09840] qBH=1.0000 qHolm=1.0000
  - nb2: n=617 dBrier=0.00657 CIg=[-0.00221,+0.01569] CId=[-0.00333,+0.01752] qBH=1.0000 qHolm=1.0000; dLL=0.03282 CIg=[-0.00205,+0.08782] CId=[-0.00430,+0.08933] qBH=1.0000 qHolm=1.0000
  - single: n=617 dBrier=0.00657 CIg=[-0.00258,+0.01495] CId=[-0.00300,+0.01735] qBH=1.0000 qHolm=1.0000; dLL=0.03282 CIg=[-0.00203,+0.08316] CId=[-0.00382,+0.09190] qBH=1.0000 qHolm=1.0000

### NFL_UP_F2_rec | NFL_UP_ALT | F2 | NFL | rec | scope=UP_ALT | n=383 dates=39 | hit=0.3708
  model: Brier=0.24033 LL=0.67560 gamma=n/a n_train=None
  - gauss: n=383 dBrier=0.00665 CIg=[-0.00303,+0.01611] CId=[-0.00419,+0.01795] qBH=1.0000 qHolm=1.0000; dLL=0.01538 CIg=[-0.00631,+0.03705] CId=[-0.00952,+0.04025] qBH=1.0000 qHolm=1.0000
  - market: n=383 dBrier=0.01087 CIg=[+0.00029,+0.02175] CId=[-0.00192,+0.02384] qBH=1.0000 qHolm=1.0000; dLL=0.02447 CIg=[+0.00032,+0.04877] CId=[-0.00450,+0.05282] qBH=1.0000 qHolm=1.0000
  - nb2: n=383 dBrier=0.00887 CIg=[-0.00163,+0.01924] CId=[-0.00147,+0.02025] qBH=1.0000 qHolm=1.0000; dLL=0.02043 CIg=[-0.00249,+0.04323] CId=[-0.00229,+0.04506] qBH=1.0000 qHolm=1.0000
  - single: n=383 dBrier=0.00887 CIg=[-0.00086,+0.01954] CId=[-0.00163,+0.02004] qBH=1.0000 qHolm=1.0000; dLL=0.02043 CIg=[-0.00143,+0.04430] CId=[-0.00300,+0.04489] qBH=1.0000 qHolm=1.0000

### NFL_ALT_F2_rush_yds | NFL_ALT | F2 | NFL | rush_yds | scope=ALT | n=2616 dates=48 | hit=0.4904
  model: Brier=0.25021 LL=0.69780 gamma=n/a n_train=None
  - gauss: n=2616 dBrier=0.00073 CIg=[-0.00069,+0.00226] CId=[-0.00066,+0.00219] qBH=1.0000 qHolm=1.0000; dLL=0.00585 CIg=[-0.00147,+0.01739] CId=[-0.00140,+0.01760] qBH=1.0000 qHolm=1.0000
  - market: n=2616 dBrier=0.00035 CIg=[-0.00169,+0.00250] CId=[-0.00175,+0.00267] qBH=1.0000 qHolm=1.0000; dLL=0.00495 CIg=[-0.00344,+0.01824] CId=[-0.00376,+0.01788] qBH=1.0000 qHolm=1.0000
  - nb2: n=2616 dBrier=-0.00192 CIg=[-0.00385,-0.00004] CId=[-0.00345,-0.00033] qBH=0.4398 qHolm=1.0000; dLL=-0.00252 CIg=[-0.01215,+0.00926] CId=[-0.01214,+0.00852] qBH=1.0000 qHolm=1.0000
  - single: n=2616 dBrier=-0.00192 CIg=[-0.00381,-0.00007] CId=[-0.00350,-0.00040] qBH=0.4398 qHolm=1.0000; dLL=-0.00252 CIg=[-0.01251,+0.00990] CId=[-0.01212,+0.00917] qBH=1.0000 qHolm=1.0000

### NFL_UP_F2_rush_yds | NFL_UP_ALT | F2 | NFL | rush_yds | scope=UP_ALT | n=1206 dates=48 | hit=0.4768
  model: Brier=0.24830 LL=0.68956 gamma=n/a n_train=None
  - gauss: n=1206 dBrier=-0.00070 CIg=[-0.00234,+0.00114] CId=[-0.00232,+0.00102] qBH=1.0000 qHolm=1.0000; dLL=-0.00142 CIg=[-0.00523,+0.00303] CId=[-0.00528,+0.00291] qBH=1.0000 qHolm=1.0000
  - market: n=1206 dBrier=-0.00139 CIg=[-0.00410,+0.00127] CId=[-0.00448,+0.00205] qBH=1.0000 qHolm=1.0000; dLL=-0.00291 CIg=[-0.00879,+0.00296] CId=[-0.00988,+0.00510] qBH=1.0000 qHolm=1.0000
  - nb2: n=1206 dBrier=-0.00310 CIg=[-0.00638,-0.00016] CId=[-0.00550,-0.00080] qBH=0.4398 qHolm=1.0000; dLL=-0.01221 CIg=[-0.02688,-0.00163] CId=[-0.02480,-0.00285] qBH=0.2879 qHolm=1.0000
  - single: n=1206 dBrier=-0.00310 CIg=[-0.00630,-0.00010] CId=[-0.00531,-0.00084] qBH=0.4398 qHolm=1.0000; dLL=-0.01221 CIg=[-0.02682,-0.00160] CId=[-0.02538,-0.00286] qBH=0.2879 qHolm=1.0000

### CREATIVE_C1_F1_NBA_ALT | CREATIVE_HIST | F1 | NBA | ALL | scope=ALT | n=3534 dates=161 | hit=0.4737
  model: Brier=0.24941 LL=0.70073 gamma=-0.1236 n_train=6517
  - base_mix: n=3534 dBrier=0.00039 CIg=[-0.00046,+0.00128] CId=[-0.00054,+0.00122] qBH=1.0000 qHolm=1.0000; dLL=-0.00109 CIg=[-0.00410,+0.00165] CId=[-0.00418,+0.00154] qBH=1.0000 qHolm=1.0000

### CREATIVE_C1_F2_NBA_ALT | CREATIVE_HIST | F2 | NBA | ALL | scope=ALT | n=3306 dates=158 | hit=0.4580
  model: Brier=0.24790 LL=0.69232 gamma=0.0136 n_train=10051
  - base_mix: n=3306 dBrier=-0.00002 CIg=[-0.00014,+0.00010] CId=[-0.00014,+0.00011] qBH=1.0000 qHolm=1.0000; dLL=-0.00073 CIg=[-0.00230,+0.00015] CId=[-0.00260,+0.00015] qBH=1.0000 qHolm=1.0000

### CREATIVE_C1_F3_NBA_ALT | CREATIVE_F3 | F3 | NBA | ALL | scope=ALT | n=8296 dates=17 | hit=0.3846
  model: Brier=0.11777 LL=0.43736 gamma=0.0210 n_train=13357
  - base_mix: n=8296 dBrier=0.00017 CIg=[-0.00008,+0.00042] CId=[-0.00020,+0.00050] qBH=1.0000 qHolm=1.0000; dLL=-0.00975 CIg=[-0.01390,-0.00574] CId=[-0.01500,-0.00583] qBH=0.0586 qHolm=1.0000

### CREATIVE_C2_F3_NBA_PBP | CREATIVE_F3 | F3 | NBA | ALL | scope=ALT | n=6753 dates=15 | hit=0.3834
  model: Brier=0.11657 LL=0.43430 gamma=0.0171 n_train=3189
  - base_mix: n=6753 dBrier=-0.00003 CIg=[-0.00010,+0.00003] CId=[-0.00008,+0.00002] qBH=1.0000 qHolm=1.0000; dLL=-0.01138 CIg=[-0.01622,-0.00665] CId=[-0.01623,-0.00773] qBH=0.0586 qHolm=1.0000

### CREATIVE_C2_AUX_2025_26 | CREATIVE_AUX | AUX_2025_26 | NBA | ALL | scope=ALT | n=1233 dates=63 | hit=0.4542
  model: Brier=0.24949 LL=0.70033 gamma=0.0309 n_train=1956
  - base_mix: n=1233 dBrier=0.00001 CIg=[-0.00041,+0.00042] CId=[-0.00038,+0.00040] qBH=1.0000 qHolm=1.0000; dLL=-0.00185 CIg=[-0.00622,+0.00070] CId=[-0.00620,+0.00069] qBH=1.0000 qHolm=1.0000

### CREATIVE_C3_AUX_NFL_PBP | CREATIVE_AUX | AUX_2025_26 | NFL | ALL | scope=ALT | n=2602 dates=18 | hit=0.4831
  model: Brier=0.24912 LL=0.69117 gamma=-0.0004 n_train=4634
  - base_mix: n=2602 dBrier=-0.00000 CIg=[-0.00001,+0.00000] CId=[-0.00001,+0.00000] qBH=1.0000 qHolm=1.0000; dLL=-0.00000 CIg=[-0.00002,+0.00001] CId=[-0.00001,+0.00000] qBH=1.0000 qHolm=1.0000

## 4. ROI arms (exact ceil taker fee; real-vig consensus / real Kalshi asks)

- F3_NBA_1C (F3_ROI/F3/NBA, edge_min=0.01): n=3967 dates=17 stake$=1303.63 P/L$=-85.63 ROI=-0.0657 CIg=[-0.1004,-0.0290] CId=[-0.0996,-0.0233] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.3161 mean_hit=0.3070
- F3_NBA_3C (F3_ROI/F3/NBA, edge_min=0.03): n=3089 dates=17 stake$=1014.08 P/L$=-58.08 ROI=-0.0573 CIg=[-0.0953,-0.0163] CId=[-0.0900,-0.0144] p_cons=0.9985 qBH=1.0000 qHolm=1.0000 mean_ask=0.3155 mean_hit=0.3095
- F3_NBA_5C (F3_ROI/F3/NBA, edge_min=0.05): n=2268 dates=17 stake$=750.30 P/L$=-42.30 ROI=-0.0564 CIg=[-0.1007,-0.0120] CId=[-0.1007,-0.0040] p_cons=0.9910 qBH=1.0000 qHolm=1.0000 mean_ask=0.3178 mean_hit=0.3122
- F3_NBA_ALL (F3_ROI/F3/NBA, edge_min=None): n=8296 dates=17 stake$=3337.54 P/L$=-146.54 ROI=-0.0439 CIg=[-0.0653,-0.0211] CId=[-0.0606,-0.0226] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.3899 mean_hit=0.3846
- HIST_F1_NBA_1C (HIST_ROI/F1/NBA, edge_min=0.01): n=829 dates=155 stake$=457.48 P/L$=-60.48 ROI=-0.1322 CIg=[-0.1935,-0.0720] CId=[-0.1948,-0.0707] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.5318 mean_hit=0.4789
- HIST_F1_NBA_5C (HIST_ROI/F1/NBA, edge_min=0.05): n=376 dates=134 stake$=208.88 P/L$=-35.88 ROI=-0.1718 CIg=[-0.2616,-0.0847] CId=[-0.2564,-0.0851] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.5355 mean_hit=0.4601
- HIST_F1_NBA_ALL (HIST_ROI/F1/NBA, edge_min=None): n=3534 dates=161 stake$=1922.34 P/L$=-248.34 ROI=-0.1292 CIg=[-0.1589,-0.1010] CId=[-0.1585,-0.1002] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.5240 mean_hit=0.4737
- HIST_F2_NBA_1C (HIST_ROI/F2/NBA, edge_min=0.01): n=851 dates=156 stake$=452.51 P/L$=-47.51 ROI=-0.1050 CIg=[-0.1686,-0.0421] CId=[-0.1706,-0.0380] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.5117 mean_hit=0.4759
- HIST_F2_NBA_5C (HIST_ROI/F2/NBA, edge_min=0.05): n=455 dates=139 stake$=238.59 P/L$=-15.59 ROI=-0.0654 CIg=[-0.1512,+0.0157] CId=[-0.1504,+0.0138] p_cons=0.9485 qBH=1.0000 qHolm=1.0000 mean_ask=0.5044 mean_hit=0.4901
- HIST_F2_NBA_ALL (HIST_ROI/F2/NBA, edge_min=None): n=3306 dates=158 stake$=1766.54 P/L$=-252.54 ROI=-0.1430 CIg=[-0.1766,-0.1101] CId=[-0.1753,-0.1110] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.5143 mean_hit=0.4580
- NFL_F1_1C (NFL_ROI/F1/NFL, edge_min=0.01): n=1465 dates=49 stake$=611.56 P/L$=-64.56 ROI=-0.1056 CIg=[-0.1721,-0.0407] CId=[-0.1738,-0.0459] p_cons=0.9995 qBH=1.0000 qHolm=1.0000 mean_ask=0.3974 mean_hit=0.3734
- NFL_F1_ALL (NFL_ROI/F1/NFL, edge_min=None): n=7681 dates=49 stake$=3970.52 P/L$=-391.52 ROI=-0.0986 CIg=[-0.1324,-0.0671] CId=[-0.1413,-0.0612] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.4969 mean_hit=0.4660
- NFL_F2_1C (NFL_ROI/F2/NFL, edge_min=0.01): n=666 dates=47 stake$=353.17 P/L$=-28.17 ROI=-0.0798 CIg=[-0.1610,+0.0074] CId=[-0.1747,+0.0097] p_cons=0.9610 qBH=1.0000 qHolm=1.0000 mean_ask=0.5103 mean_hit=0.4880
- NFL_F2_ALL (NFL_ROI/F2/NFL, edge_min=None): n=8657 dates=48 stake$=4769.49 P/L$=-662.49 ROI=-0.1389 CIg=[-0.1703,-0.1050] CId=[-0.1666,-0.1116] p_cons=1.0000 qBH=1.0000 qHolm=1.0000 mean_ask=0.5309 mean_hit=0.4744

## 5. Creative candidate variables (t2735u, strict WF OOS)

- CREATIVE_C1_F1_NBA_ALT (CREATIVE_HIST/F1/NBA/ALT): n=3534 gamma=-0.1236 dBrier_vs_base=0.00039 CIg=[-0.00046,+0.00128] CId=[-0.00054,+0.00122] qBH=1.0000
- CREATIVE_C1_F2_NBA_ALT (CREATIVE_HIST/F2/NBA/ALT): n=3306 gamma=0.0136 dBrier_vs_base=-0.00002 CIg=[-0.00014,+0.00010] CId=[-0.00014,+0.00011] qBH=1.0000
- CREATIVE_C1_F3_NBA_ALT (CREATIVE_F3/F3/NBA/ALT): n=8296 gamma=0.0210 dBrier_vs_base=0.00017 CIg=[-0.00008,+0.00042] CId=[-0.00020,+0.00050] qBH=1.0000
- CREATIVE_C2_F3_NBA_PBP (CREATIVE_F3/F3/NBA/ALT): n=6753 gamma=0.0171 dBrier_vs_base=-0.00003 CIg=[-0.00010,+0.00003] CId=[-0.00008,+0.00002] qBH=1.0000
- CREATIVE_C2_AUX_2025_26 (CREATIVE_AUX/AUX_2025_26/NBA/ALT): n=1233 gamma=0.0309 dBrier_vs_base=0.00001 CIg=[-0.00041,+0.00042] CId=[-0.00038,+0.00040] qBH=1.0000
- CREATIVE_C3_AUX_NFL_PBP (CREATIVE_AUX/AUX_2025_26/NFL/ALT): n=2602 gamma=-0.0004 dBrier_vs_base=-0.00000 CIg=[-0.00001,+0.00000] CId=[-0.00001,+0.00000] qBH=1.0000
- skipped: []

## 6. Data, coverage and guardrails

- NBA audit: {"base_rows_total": 73943, "base_rows_kept": 72946, "base_rows_spread_dropped": 200, "translated_main_fair_used": 0, "odds_prop_lines_rows": 480392, "odds_events": 1298, "odds_books": 13, "et_differs_from_utc_slice_share": 0.5586537916744235, "consensus_lines": 123547, "consensus_lines_ge2books": 88585, "consensus_lines_kept_ge2books_spread": 87134, "matched_consensus_lines": 82246, "matched_ladders": 5107, "matched_main_line_rows": 66635, "alt_rows_kept": 13357, "alt_ladders_kept": 4266, "alt_by_market": {"ast": 1920, "pts": 6799, "reb": 3218, "tpm": 1420}, "alt_by_season": {"2023-24": 6517, "2024-25": 3534, "2025-26": 3306}}
- NFL audit: {"translated_main_fair_rows_available_banned": 631421, "translated_main_fair_used": 0, "book_contract_yes_rows_total": 41038, "rows_kept": 39967, "rows_spread_dropped": 818, "main_rows": 16297, "alt_rows": 23670, "by_season_market": {"2023-24|rec": 2944, "2023-24|rec_yds": 6355, "2023-24|rush_yds": 2912, "2024-25|rec": 3376, "2024-25|rec_yds": 6593, "2024-25|rush_yds": 3203, "2025-26|rec": 2976, "2025-26|rec_yds": 7824, "2025-26|rush_yds": 3784}, "alt_upper_rows": 13137}
- F3 coverage: {"results_rows": 31540, "results_scalar_rows": 387, "global_quote_yes_legs": 28629, "global_quote_yes_dates": 20, "coverage_gate_global_15dates_23klegs": true, "prop_yes_legs": 13519, "prop_yes_dates": 17, "prop_date_min": "2026-12-03", "prop_date_max": "2026-12-25", "et_recompute_agree_rate": 1.0, "game_date_pt_agree_rate": 1.0, "dnp_out_rows_excluded": 0, "nfl_player_prop_series_in_quote_log": 0, "by_market": {"ast": 2643, "pts": 3602, "reb": 3773, "tpm": 3501}, "by_market_alt": {"ast": 1441, "pts": 2167, "reb": 2393, "tpm": 2295}, "nba_props_yes_legs": 13519, "nba_props_dates": 17, "nba_props_alt_rungs": 8296, "nba_props_ladders": 5223, "coverage_gate_nba_props_15dates": true, "et_note": "slate_date = UTC game_start_utc -> America/New_York; verified vs game_date_pt"}
- PBP metadata: {"nba_rotation": {"games_parsed": 1581, "rows": 31457, "players": 631, "date_min": "2025-10-21", "date_max": "2026-12-25"}, "nfl_trailing": {"rows": 34632, "games": 285, "players": 578, "date_min": "2025-09-04", "date_max": "2026-02-08"}}
- Box role shot-attempt diagnostic: {"C": {"n": 11466, "fga_mean": 7.198412698412699, "fga_sd": 5.391709252371806, "fga_cv2": 0.5610214235228949, "tpa_mean": 1.513518227803942, "tpa_sd": 2.2597254014754315, "tpa_cv2": 2.229133218128963}, "F": {"n": 29945, "fga_mean": 7.9391885122725, "fga_sd": 5.833237394898141, "fga_cv2": 0.5398425024859946, "tpa_mean": 3.194590081816664, "tpa_sd": 2.8058748360931345, "tpa_cv2": 0.7714473835901805}, "G": {"n": 37694, "fga_mean": 8.957208043720486, "fga_sd": 6.217222920099181, "fga_cv2": 0.481778656171983, "tpa_mean": 4.163925293150103, "tpa_sd": 3.2185990546523024, "tpa_cv2": 0.5974862299478495}}
- Guardrails: translated_main_fair never used; real-vig consensus_main / book_contract and real Kalshi asks only; ET slate_date joins; full multi-date F3 coverage gate; exact ceil fee ceil(7*p*(1-p))/100; spread<=0.05; DNP/scalar excluded; Nov 28-29 excluded; no bets/APIs/secrets; SQLite read-only (?mode=ro) for odds_hist.db only.

## 7. Frozen evaluator + blind recompute

- frozen: {"ran": true, "frozen_returncode": 0, "n_preds": 2167, "n": 2167, "brier_model": 0.1255840024881932, "brier_market": 0.11749773880941393, "brier_skill_vs_market": -0.0688205897467995, "log_loss": 0.4326032747723989, "log_loss_market": 0.3905489845982721, "roi_post_fee": -0.020577884097541417, "p_value_roi_post_fee_le0": 0.8662674650698603, "blind": {"returncode": 0, "result": "REPRO_OK_NO_EDGE", "reproduction_ok": true, "stdout_tail": "    \"cluster_col\": \"gid\",\n    \"n_clusters\": 109,\n    \"n_effective_cluster\": 105.85147532853955,\n    \"p_value_roi_post_fee_le0\": 0.8662674650698603,\n    \"dates_unparseable\": 0,\n    \"date_min\": \"2026-12-03 00:00:00+00:00\",\n    \"date_max\": \"2026-12-25 00:00:00+00:00\",\n    \"dropped_rows\": {\n      \"outcome_missing\": 0,\n      \"price_invalid\": 0\n    }\n  },\n  \"harness_version\": \"frozen_evaluator/1.0.1\"\n}\n"}}

## 8. Maker diagnostic (fill-conditional, FBQ-400 shadow_sim)

- maker: {"ran": true, "note": "shadow_sim maker fill-conditional diagnostic only (<15 ET dates): no maker ROI/EDGE claim", "et_dates": 10, "maker_claim_allowed": false, "n_rows": 9989, "ALL_BID": {"point": {"n": 9989, "n_fill": 1260, "fill_rate": 0.12613875262789068, "y_all": 0.5056562218440285, "y_fill": 0.526984126984127, "y_unfilled": 0.5025776148470615, "adverse_vs_all": 0.021327905140098524, "adverse_vs_unfilled": 0.02440651213706546, "mean_ask": 0.5140915006507158, "mean_p_cal": 0.5047916813510652, "n_p_cal": 9362, "p_cal_coverage": 0.9372309540494544, "realized_hit_rate": 0.5056562218440285, "realized_minus_ask": -0.008435278806687358, "tail_bust_rate": 0.4943437781559715, "roi_uncond_ceil": -0.002454857675528264, "roi_fill_ceil": -0.009738565015733835, "roi_fill_ceil_07": -0.022767745448658536, "roi_fill_exact": 0.0031441691972662307, "roi_fill_fee0": 0.009225905491465661, "n_games": 435, "n_dates": 10, "close_price": 0.4969005906497147, "edge_cents_fill": 0.020083536334412296}, "ci_gid": {"n_clusters": 435, "fill_rate": [0.11645187239874757, 0.13633015702559156], "y_fill": [0.4921538901564516, 0.5597523677250631], "y_all": [0.504329692095459, 0.5072365600230511], "adverse_vs_all": [-0.013305772551046457, 0.053855291971621276], "adverse_vs_unfilled": [-0.015132227233181113, 0.06154394809972109], "realized_minus_ask": [-0.008752222358776313, -0.00809332682347678], "tail_bust_rate": [0.49276343997694894, 0.49567030790454103], "roi_fill_ceil": [-0.0604050803488076, 0.03829559968914769], "roi_uncond_ceil": [-0.003101892692713187, -0.0018216470309931443], "p_roi_fill_pos": 0.6503496503496503, "p_rma_two": 0.001998001998001998}, "ci_date": {"n_clusters": 10, "fill_rate": [0.11364149580786059, 0.14471091039438627], "y_fill": [0.5008346897607123, 0.5559816692022103], "y_all": [0.5021985417347778, 0.5097631399698987], "adverse_vs_all": [-0.004933737359114168, 0.05072377812110885], "adverse_vs_unfilled": [-0.005575348478658637, 0.05951542429754006], "realized_minus_ask": [-0.009033891398987054, -0.007884387598629345], "tail_bust_rate": [0.49023686003010125, 0.4978014582652222], "roi_fill_ceil": [-0.048328679490761306, 0.030423116240045227], "roi_uncond_ceil": [-0.00347558418234968, -0.001605294725243567], "p_roi_fill_pos": 0.6653346653346653, "p_rma_two": 0.001998001998001998}}}

## 9. Strongest counterargument and reflection

- The market main-line anchor absorbs most of the location signal; any alternate-rung gain over the smooth density must come from shape (skew/kurtosis/bimodality) that survives both game- and date-clustered CIs and multiplicity. A mixture that only matches the market is not an edge; a shape gain that fails clustered CIs or fee-adjusted real-ask ROI is at most a risk/calibration fix.
- Reflection: {"minutes_mixture": "two-component log-ratio Gaussian mixture (shortened vs normal minutes) with logistic state weight; shared across pts/tpm/reb/ast via stat priors", "nfl_script_mixture": "two-component NB2 mixture over early-down/leading vs trailing-script usage states with logistic script weight", "anchoring": "every rung anchored by location shift to market main-line probability; main rung equals market by construction; 0 inversions by monotonicity"}
- Limitations: NBA historical alternate rungs come from odds_hist 2+ book consensus lines; NBA PBP rotation prior covers only 2025-26 slim + 2026-27 raw feeds; NFL PBP trailing prior covers 2025 play-by-play only; F3 is a single Dec-2026 window (secondary execution check).

## 10. Artifacts

- Script: `research/freebuff_runs/fbq770_prob_mixture_minutes_yardage_ladders.py`
- Metrics: `research/freebuff_runs/fbq770_prob_mixture_minutes_yardage_ladders.json`
- OOS preds CSV is deleted after frozen verification per non-winner disk hygiene (gzipped and kept only for a certified EDGE winner).
- No git commit/push; no live wiring or bets.
