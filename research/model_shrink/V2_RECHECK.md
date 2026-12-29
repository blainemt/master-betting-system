# v2 recheck across all available graded nights

Current already v1; no duplicate demotion performed.

Game-date leg counts: {"2026-10-21": 2115, "2026-10-22": 1247}

all_graded: n=3362; v1 LL=0.66018110; v2 LL=0.65900378; {'pass': True, 'diff': -0.0011773176831040152, 'ci95': [-0.0022499971952951543, -0.0001383771240567534], 'games': 28, 'dates': 2, 'reason': 'mean diff -0.00118, 95% upper -0.00014, 28 games, 2 slate date(s)'}

post_v2_eval: n=1245; v1 LL=0.64644043; v2 LL=0.64547881; {'pass': False, 'diff': -0.0009616199056463117, 'ci95': [-0.0025229806936572056, 0.0005857051968737022], 'games': 15, 'dates': 1, 'reason': 'mean diff -0.00096, 95% upper +0.00059, 15 games, 1 slate date(s)'}

All-graded includes original fit/eval observations and is descriptive. Post-v2-eval is the independent temporal check. Same deduplication, market inversion and game-cluster bootstrap as shrink replay. v2 is not promoted by this script.
