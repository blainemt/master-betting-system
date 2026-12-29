# Exp 317 — IDEA-380 + V-380a + V-381a
- **Spec SHA-256:** 50fe93bf35b3b0285243d5228c1f999aabb99f6b7cdcc170e3f048740fc24be1
- **FanDuel IS power de-vig alpha:** 1.03 (n_IS=669, n_OOS=387). **DK matched game totals OOS:** n=0 (DK has 0 player-prop/milestone ladders in shadow_quotes.db; BetMGM absent).

## Formal Family (16 cells, B=2,000 clustered 95% CIs, BH + Holm)
| Cell | Label | n | Days | Primary ROI / Diff | Primary 95% CI | Date 95% CI | Alt Fee | p | BH q | Holm p |
|---|---|---:|---:|---:|---|---|---:|---:|---:|---:|
| R01 | IDEA-380 FD all NBA props edge>=+3c NO Taker | 163 | 3 | -21.43% | [-46.83%, +12.63%] | [-33.94%, +2.55%] | -19.77% | 0.221 | 0.51567 | 1.0 |
| R02 | IDEA-380 FD all NBA props edge>=+5c NO Taker | 50 | 3 | -47.87% | [-79.45%, -11.29%] | [-70.13%, -17.08%] | -46.95% | 0.005 | 0.03514 | 0.07 |
| R03 | IDEA-380 FD KXNBAPTS edge>=+3c NO Taker | 63 | 3 | +0.65% | [-41.48%, +59.83%] | [-12.40%, +60.59%] | +2.75% | 0.996 | 0.996 | 1.0 |
| R04 | IDEA-380 FD KXNBAPTS edge>=+5c NO Taker | 18 | 3 | -37.92% | [-79.21%, -6.37%] | [-61.39%, -13.19%] | -37.10% | 0.02 | 0.09333 | 0.24 |
| R05 | IDEA-380 FD all NBA props edge>=+3c NO Maker bid+1c | 134 (78%) | 4 | -28.11% | [-56.88%, +3.77%] | [-48.48%, -4.16%] | -25.24% | 0.074 | 0.2072 | 0.74 |
| R06 | IDEA-380 FD KXNBAPTS edge>=+3c NO Maker bid+1c | 42 (84%) | 4 | -10.49% | [-50.37%, +33.41%] | [-35.99%, +12.69%] | -7.83% | 0.616 | 0.97067 | 1.0 |
| R07 | IDEA-380 YES Veto diff (>=+3c vs <+3c) FD all NBA props (all asks) | 163/224 | 3 | +2.58% | [-40.13%, +35.02%] | [-6.37%, +20.24%] | +0.50% | 0.882 | 0.996 | 1.0 |
| R08 | IDEA-380 YES Veto diff (>=+3c vs <+3c) FD all NBA props (yes_ask>=0.80) | 86/32 | 3 | +3.26% | [-16.95%, +17.59%] | [-2.85%, +6.09%] | +3.17% | 0.716 | 0.996 | 1.0 |
| R09 | IDEA-380 YES Veto diff (>=+3c vs <+3c) FD KXNBAPTS (all asks) | 63/68 | 3 | -6.79% | [-59.75%, +50.73%] | [-57.52%, +30.65%] | -8.63% | 0.816 | 0.996 | 1.0 |
| R10 | IDEA-380 YES Veto diff (>=+3c vs <+3c) FD KXNBAPTS (yes_ask>=0.80) | 31/7 | 2 | -19.96% | [-38.45%, -5.74%] | [-21.95%, -17.06%] | -19.84% | 0.00502 | 0.03514 | 0.07 |
| R11 | V-380a DK NBA/NHL game totals edge>=+3c NO Taker | 0 | 0 | n/a | n/a | n/a | n/a | None | None | None |
| R12 | V-380a DK NBA/NHL game totals YES Veto diff (>=+3c vs <+3c) | 0/0 | 0 | n/a | n/a | n/a | n/a | None | None | None |
| R13 | V-381a 2-wave maker rollover 50-92c H3-filtered vs unfiltered (exact maker) | 4982/5336 | 11 | +3.02% | [-3.52%, +9.82%] | [-3.52%, +9.82%] | +2.97% | 0.377 | 0.754 | 1.0 |
| R14 | V-381a 2-wave maker rollover 80-92c H3-filtered vs unfiltered (exact maker) | 4454/5195 | 11 | +5.00% | [+0.28%, +10.04%] | [+0.28%, +10.04%] | +4.91% | 0.041 | 0.1435 | 0.451 |
| R15 | V-381a 2-wave maker rollover 50-92c H3-filtered vs 0 (exact maker) | 4982 | 11 | -0.10% | [-8.30%, +7.11%] | [-8.30%, +7.11%] | -1.90% | 0.975 | 0.996 | 1.0 |
| R16 | V-381a 2-wave maker rollover 80-92c H3-filtered vs 0 (exact maker) | 4454 | 11 | +1.28% | [-3.61%, +6.14%] | [-3.61%, +6.14%] | -0.56% | 0.624 | 0.97067 | 1.0 |
