# CLA-150 printed outputs

Outputs of the passes that were printed to the terminal and not redirected to a file. Copied by hand from the terminal on 2026-12-26 PT, so re-run a pass before relying on a digit here. Clustered entries are `[mean, standard error]` or `[mean, standard error, clusters]`.

## Event totals over `tg150.jsonl` (report 4.1)

```
{"n":600,"unk":0,"tot":{"ev_s":26198,"F_s":23687,"evT_s":9273,"p12_s":21952,"ev_m":13818,"D_m":4691,"evT_m":4874,"p12_m":11267,"ev_b":13790,"D_b":7084,"evT_b":4879,"p12_b":10914,"F_m":12409,"D_s":9256,"sh_m":266,"pp_m":2309,"pp_b":1884,"pp_s":4833,"sh_s":871,"F_b":9377,"pp_tb":189,"F_tb":632,"p12_tb":992,"sh_b":138,"evL_s":7972,"evR_m":4925,"evR_s":8953,"ev_tb":1210,"evR_tb":458,"evR_b":5088,"ot_s":1046,"ot_m":713,"ot_b":658,"evL_b":3823,"evL_m":4019,"evL_tb":334,"ot_tb":82,"D_tb":853,"evT_tb":418,"G_s":5,"G_b":9,"G_m":6,"sh_tb":4},"dmin":"2026-09-29","dmax":"2026-12-22"}
```

## Team-game validity over `gf150.jsonl`, both teams with 10 earlier games (report 4.3)

`m0` = shooting team's shrunk shots per game times the defence's shrunk shots allowed per game over the league rate (10 pseudo-games each). `a0` is the same on attempts.

```
{"n":862,"cuts":[0.9806975071919533,1.0259673352552214],"bl":0.2389180758496142,"def_idx_vs_share":{"r":0.163,"slope":0.741,"sdx":0.0132},"def_raw_vs_share":{"r":0.165,"slope":0.496,"sdx":0.0201},"def_idxe_vs_shev":{"r":0.135,"slope":0.17,"sdx":0.0527},"def_idx10_vs_share":{"r":0.136,"slope":0.129,"sdx":0.0636},"off_ofb_vs_share":{"r":0.071,"slope":0.096,"sdx":0.0441},"idx_vs_sog":{"r":-0.201,"slope":-23.422,"sdx":0.0537},"idx_vs_att":{"r":-0.145,"slope":-29.812,"sdx":0.0537},"idx_vs_gl":{"r":-0.059,"slope":-1.953,"sdx":0.0537},"idx_vs_m0resid":{"r":-0.078,"slope":-8.593,"sdx":0.0537},"terc":[{"b":0,"n":287,"idx":0.938,"share":0.2245,"att":[57.8049,0.5153],"sog":[28.8746,0.2922],"mis":[14.6934,0.2503],"gl":[3.338,0.1006],"sog_per_att":0.4995,"sog_minus_m0":[0.8046,0.2743],"att_minus_a0":[0.5635,0.5122],"m0":28.07},{"b":1,"n":287,"idx":1.005,"share":0.2444,"att":[57.5784,0.6289],"sog":[27.9199,0.3541],"mis":[14.4216,0.223],"gl":[3.1638,0.1173],"sog_per_att":0.4849,"sog_minus_m0":[0.0744,0.3438],"att_minus_a0":[-0.2557,0.6071],"m0":27.85},{"b":2,"n":288,"idx":1.056,"share":0.2485,"att":[54.2118,0.5452],"sog":[25.9271,0.3584],"mis":[13.6458,0.2401],"gl":[3.1076,0.1064],"sog_per_att":0.4783,"sog_minus_m0":[-0.3197,0.3613],"att_minus_a0":[-1.6767,0.5237],"m0":26.25}]}
```

## Arena check over `tg150.jsonl`: block share in a team's home games minus its road games, both sides counted (report 4.3)

```
{"teams":32,"sd_diff":0.015679741126172632,"mean_diff":-0.00016114536356639803,"exp_sd_binom":0.013303974111881212,"z_gt2":4,"top":[{"t":"NJD","d":0.031,"z":2.4},{"t":"LAK","d":0.034,"z":2.5},{"t":"VAN","d":0.036,"z":2.7}],"bot":[{"t":"VGK","d":-0.031,"z":-2.3},{"t":"BOS","d":-0.026,"z":-1.9},{"t":"SJS","d":-0.022,"z":-1.7}]}
```

## Index definitions compared over `pl150.jsonl`

```
{"n":12861,"n10":12615,"dmin":"2026-10-21","dmax":"2026-12-21","corr_chk":0.99991851380196}
{"corr_idx_idx68":0.9823131082073148,"max_abs_diff":0.029859999999999998}
```

`corr_chk` is `idx68` against the CLA-068 field `f.rb`.

## Real Kalshi NO legs at an ask of 90c or more, quotes under 5c wide, over `kl150.jsonl` (report 7.2)

```
{"no90_lo_by_date":[["12-03",26,-0.1142],["12-04",28,-0.0986],["12-05",5,-0.132],["12-06",19,-0.1389],["12-07",7,-0.0643],["12-08",13,0.0069],["12-09",6,-0.2517],["12-10",25,0.0296],["12-11",9,0.08],["12-12",32,-0.0791],["12-16",10,-0.012],["12-17",6,0.0667],["12-18",4,0.0675],["12-21",21,-0.0271]],"no90_lo_by_opp":[["BUF",22,0.9545,0.0295],["CBJ",8,0.875,-0.0563],["CHI",21,0.7619,-0.1638],["EDM",3,1,0.07],["FLA",16,0.875,-0.0581],["NJD",10,1,0.08],["NYI",22,0.9091,-0.015],["SEA",15,0.7333,-0.19],["SJS",23,0.8261,-0.0909],["STL",29,0.7931,-0.1372],["VAN",28,0.8929,-0.0229],["WPG",14,1,0.0757]],"no90_gap_by_tercile_oppcluster":[[-0.0568,0.0252,12],[0.0181,0.0186,16],[0.0174,0.0235,13]],"no90_gap_by_tercile_gamecluster":[[-0.0568,0.0288,63],[0.0181,0.017,70],[0.0174,0.0205,55]],"noall_gap_by_tercile_oppcluster":[[-0.0232,0.0232,12],[-0.0032,0.0212,16],[0.0268,0.0261,13]],"no90_dsort_idx_within_sfa":[[26,-0.005,92,0.0085],[26,0.0365,41,0.0483],[159,-0.0806,10,-0.027]],"no90_misses_lo":28,"no90_unique_games_lo":63,"no90_th":[[2,439],[3,158]]}
```

`no90_dsort_idx_within_sfa` rows are shots-allowed terciles low to high: `[low-block legs, their gap vs ask, high-block legs, their gap vs ask]`.

## S1 flag (block tercile low and shots-allowed tercile high) (report 7.3)

Real legs, `kl150.jsonl`:

```
{"no90":{"flag":{"n":159,"ask":0.9233,"hit":0.8428,"gap_game":[-0.0806,0.0343,43],"gap_date":[-0.0806,0.0345,14]},"rest":{"n":438,"ask":0.9253,"hit":0.9429,"gap_game":[0.0176,0.0126,145],"gap_date":[0.0176,0.0108,14]}},"no90_flag_blocks":[{"n":65,"ask":0.9238,"hit":0.7692,"gap_game":[-0.1546,0.0568,17],"gap_date":[-0.1546,0.0416,5]},{"n":61,"ask":0.9215,"hit":0.8525,"gap_game":[-0.069,0.0547,18],"gap_date":[-0.069,0.0586,5]},{"n":33,"ask":0.9258,"hit":0.9697,"gap_game":[0.0439,0.0296,8],"gap_date":[0.0439,0.0253,4]}],"no90_rest_blocks":[[174,0.9483,0.0234],[184,0.9402,0.0168],[80,0.9375,0.0069]],"no_all":{"flag":{"n":509,"ask":0.8265,"hit":0.7741,"gap_game":[-0.0524,0.0289,44],"gap_date":[-0.0524,0.0293,14]},"rest":{"n":1532,"ask":0.8314,"hit":0.8466,"gap_game":[0.0152,0.0134,154],"gap_date":[0.0152,0.0156,14]}},"flag_opps":[["CBJ",7],["CHI",21],["NYI",22],["SEA",15],["SJS",23],["STL",29],["VAN",28],["WPG",14]]}
{"flag_per100":91.34,"rest_per100":101.92,"nf":159,"nr":438}
```

`flag_per100` is the mean of `w / ask` times 100: the return on $100 split evenly across the legs.

Model side, `legs150.jsonl`, walk-forward cuts:

```
{"c":"pts_no_90_97","flag":{"n":1131,"q":0.9439,"hit":0.9381,"gap":[-0.0058,0.0099]},"rest":{"n":4556,"q":0.9444,"hit":0.9425,"gap":[-0.002,0.0044]},"flag_by_block":[[322,0.015],[396,-0.0123],[291,-0.0313],[122,0.0212]]}
{"c":"pts_no_90_97_stars_mu_ge_0.6","flag":{"n":337,"q":0.9453,"hit":0.908,"gap":[-0.0373,0.0192]},"rest":{"n":1311,"q":0.9483,"hit":0.9481,"gap":[-0.0002,0.0064]},"flag_by_block":[[108,0.0104],[108,-0.1023],[78,-0.0637],[43,0.0536]]}
{"c":"sog_no_90_97","flag":{"n":2065,"q":0.9406,"hit":0.9269,"gap":[-0.0137,0.0058]},"rest":{"n":7797,"q":0.9401,"hit":0.9361,"gap":[-0.0039,0.003]},"flag_by_block":[[673,-0.0157],[724,-0.0069],[480,-0.017],[188,-0.0241]]}
```

Stars are player-games with a production points mean of 0.6 or more.
