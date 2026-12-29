# Course: Beating (or Not Beating) Prediction Markets — a Kalshi sports playbook

Derived from [PLAYBOOK.md](PLAYBOOK.md) v1 (Nov 24 2026). Each lecture is built on claims with our own evidence; the status is shown so students see what is proven, refuted, and still open. 8 lectures × 75 min + a lab.

| # | Lecture | Core claims | Key evidence (ours) | Lab / exercise |
|---|---|---|---|---|
| 1 | The price is the forecast | C1.1, C1.2, C2.4 | NBA props OOS: YES hit 41.9% vs mid 41.8%; model blend weight −0.003 (CI −0.126..+0.148); paper trial 47,306 legs ≈ −3.2¢/contract | Compute fee 0.07·P·(1−P) and half-spread on a real ladder; show the taker's expected loss |
| 2 | Where edges could live: rarity, makers, timing | C1.3, C1.6, C1.8, C2.5, C7.3 (all OPEN) | NFL props YES residual −2.48 pts vs NBA −0.00; CLV slope +0.051 but moves 1.5¢ < 4.5¢ half-spread | Design a maker paper-fill test with adverse-selection measurement |
| 3 | Why models fail where you use them | C2.1, C2.2, C2.3 | 90%+ model legs: 94.1% predicted, 80.2% hit, ask 80.3%; big-gap legs 82.8% model vs 69.9% hit vs 67.2% market, 4/4 dates | Reproduce the winner's curse with a simulated noisy model and a selection filter |
| 4 | Leakage and the timestamp problem | C2.6, C7.4 | 29 "pre-tip" media picks, 0 with our receipt ≥30 min before tip; 10/10 lanes NEEDS_FORWARD_DATA | Build a receipt-gated feature table; find the leak in a backfilled dataset |
| 5 | Parlays: arithmetic, correlation, the RFQ haircut | C1.7, C3.1, C3.3, C3.7, C3.5, C3.8; open C3.2, C3.4, C3.6 | Haircut 98%/77%/50%/43% at 4x/10x/50x/90x; 197 real combos $2,861 → $37; NBA same-game rho 0.008 | Derive break-even per-leg edge = haircut^(−1/n); price a 4-leg and an 8-leg ticket |
| 6 | Narratives, the public, and human factors | C4.1–C4.4, C4.8, C5.1, C5.2 (refuted/confirmed); open C4.6, C4.7, C5.3–C5.5 | Public-team spread YES +21.5% → −57.8%; b2b spread +20.6% → −11.1%; usage adjustment p=0.47; NFL home ML −3.3/−6.6/−4.2% across eras | Write a two-sided prereg for one folk factor; test it on exposed vs fresh data |
| 7 | Trend decay and history | C4.9 (OPEN), C4.5 | NFL mid-priced dogs +4.0% → +6.5% → −5.4% (2021–25); Blaine 9/12 vs 8.23 expected (p=0.44) | Grade your own picks against expected wins at entry prices |
| 8 | Bankroll, variance and the small account | C6.1, C6.2, C6.3; open C6.4 | 140 configs × 100k paths: 0 reach $1M; NFL 15–60¢ NO depth $232 median; 2,000x+ posts filled at 12–26% | Monte Carlo a $12 bankroll with and without a verified +2.9 pp edge |
| 9 (lab) | Running a research program that doesn't fool itself | C7.1, C7.2, C7.4 | 67,317 tests/pass, 0 survivors; 1/177 discovery p<0.05 vs ~9 expected; 8/24 discovery winners survived validation | Run a BH/holdout pipeline on a synthetic market with a planted small edge; measure power |

Final project: each student adds one original, falsifiable claim with a preregistered test to the playbook inbox and runs it on fresh data.
