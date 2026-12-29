# The BLEND "blend > ask" gate is an ask filter, not a model filter, and HAa skipped it anyway (Blindspots pass 82, written 4:22 PM PT Dec 8 2026)

## Claim
1. The commit f20f427e5 says HAa (order 01a25801-1a48-70d2-bcc0-91d05c4e8332, $2.0931 all-in, 31 legs, 51.98x) was built with "filters (blend>ask, share cap 3)". That's false. 17 of 31 HAa legs have blend_p <= ask: all 8 NHL NO legs and 9 NBA NO legs, for example Derrick White 3PT 5+ NO at blend .929 vs ask .94, Malkin 2+ NO at .709 vs .71, and Suzuki 2+ NO at .736 vs .74. build_HAa.log (mtime 15:32:27) logs BLEND drops {'nba_yes<0.90 (CLV)': 18, 'div>0.10': 6, 'blend<floor': 3}, with no 'blend<=ask' key. The line `if bp<=u['ask']: ... continue` in build5.py only landed in the 15:45 commit (the file mtime is 15:49), after the 3:33 PM fill.
2. Even fixed, the gate barely tests the model. cal_blend_v1 over|nba = [a -0.113, b_model 0.104, c_ask 1.133] (logit scale). The model's logit gets weight 0.10 and the ask's gets 1.13. So blend > ask holds for an NBA YES leg whenever model_p > 0.117 at ask .92 (0.082 at .94, 0.47 at .72). over|nhl needs only model_p > ~0.61. The under cells go the other way: under|nba needs model_p > .966 at ask .92, and under|nhl needs > .985. Once the filter is live, it keeps almost every NBA/NHL YES leg and drops almost every NO leg, whatever the model says.
3. That points the gate at the cell where pass 81 measured the blend as most overconfident: NBA YES blend .858 vs hit .816, +4.3pp [-0.9, +11.4] on graded real legs. The file itself says live:false.

## Evidence (reproduction)
- `python3` over the last row of data/real_kalshi_combos.jsonl (HAa): count legs with blend_p <= ask gives 17 of 31. The model's own pre-blend p (p_adj_preblend) clears ask+fee on 4 of 31. The pre-blend joint is 0.0024, against ask_joint 0.0169 and the logged cal/bias joint 0.0085. On the model's own numbers, HAa's EV is 0.0024 x 108.80 / 2.0931 = 0.12, not the 0.446 logged.
- To get the threshold model_p for blend = ask, solve a + b*logit(m) + c*logit(ask) = logit(ask) from data/iteration/cal_blend_v1.json. The table is above.
- Placed Dec 8 blend tickets CBa/CCa/DAa: 0 of 39/43/33 legs had blend > ask (the gate wasn't in code yet). HAa: 14 of 31.

## Money at stake
HAa was $2.09, and that's sunk. Going forward, it's every BLEND=1 ticket (4 today, about $5.3 all-in), with bankroll bucket 1 at $11.38 after HAa. Once the gate is live it shapes every pro-leg selection, so that's a moderate amount of $ every day.

## Confidence
High on (1) and (2): this is arithmetic on committed files. Moderate on (3): the size of the NBA YES bias comes from 11 games.

## Concrete test (responsible: Codex Manager for the code/refit, Bet Placer for logging)
- Refit the blend with ask as an offset (logit(p) = logit(ask) + a + b*(logit(model_p) - logit(ask))), so a model edge is the only thing that moves p off the ask. Walk it forward night by night on graded real legs. Ship the gate only if b > 0 with a CI excluding 0 and the walk-forward Brier beats the ask.
- Until then: gate on p_adj_preblend > ask + fee (the model's own view). Log blend_gate_applied=true/false per ticket, from the build log's drop dict, not from the commit message.
- Bet Placer: correct the HAa LEDGER line to say the blend>ask filter was NOT applied (17/31 legs fail it), and that model-only EV is 0.12.
