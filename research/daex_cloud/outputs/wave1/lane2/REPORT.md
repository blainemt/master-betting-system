# Lane 2 — Combo multiplier and weakest-leg analysis

## Findings

- Under the stated full-payout insurance assumption, protecting `k` legs adds the probability of exactly one miss among those legs while all other legs win. With independent legs of common probability `p`, the added survival probability is `k × p^(N-1) × (1-p)`.
- Illustratively, for five legs at `p=0.80`, protecting two raises survival from `0.32768` to `0.49152` under independence. With a positive shared-factor correlation of `rho=0.10` among the four-leg same-game group, the corresponding probabilities are `0.37309` and `0.50476`. Correlation raises the all-win probability here, but it does not make independent-leg products a reliable substitute for a fitted joint model.
- At a fixed all-correct fair gross multiplier, that example's expected gross return rises by `0.50` per unit stake with independence and `0.35294` under the shared-factor case. These are hypothetical values of free insurance at an unchanged quote, not demonstrated product EV. If the insured quote is repriced to its own fair multiple, expected gross return is `1.00` and net EV is `-2%` with the illustrative 2% stake fee.
- On the synthetic weakest-leg example, removing the lowest-ranked leg raises modeled survival from `0.31683` to `0.44004`; replacing it with a hypothetical `p=0.82` leg raises survival to `0.36084`. The all-correct fair gross multiple falls from `3.1562` to `2.2725` and `2.7713`, respectively.
- The brief's one-wave median fill/fair ratio of `0.405` is below its stated `0.60` eligibility floor. If that ratio is a direct payout-multiple haircut, applying the minimum eligible `0.60` haircut to a fair-priced combo still gives `-42%` net EV after the illustrative 2% fee. Passing the floor alone therefore does not establish positive value.

## Method

### CLA-122 — one-miss protection

For `N` legs, let `K` be the protected set, with `k=|K|`. A ticket qualifies if every unprotected leg wins and no more than one protected leg loses. The assumed contract pays the full quoted gross multiple on either an all-win or one-protected-miss outcome; it pays zero otherwise. Gross multiples include returned stake.

For independent, equal-probability legs:

```text
P0 = p^N
P1 = p^N + k × p^(N-1) × (1-p)
R0 = 1/P0                         # fair all-correct gross multiple
change in expected gross return = R0 × (P1-P0)
net EV at the unchanged R0 quote = R0 × P1 - 1 - fee
R1 = 1/P1                         # fair insured gross multiple
net EV at the repriced R1 quote = -fee
```

For an unequal independent-leg vector, the added probability is the sum, over each protected leg `j`, of `(1-p_j)` times the product of the other `N-1` leg probabilities.

Positive same-game dependence is modeled with a beta-binomial shared success-rate factor: for the correlated group, `theta ~ Beta(alpha,beta)` and legs are conditionally independent given `theta`. Parameters are chosen so `E[theta]=p` and the within-group Bernoulli correlation is `rho=1/(alpha+beta+1)`. For a group of `g` legs, all-win probability is `E[theta^g] × p^(N-g)`. The protected one-miss probability is calculated by summing, for each protected leg, the joint probability that it alone misses while all remaining legs win. The script uses exact beta moments, not Monte Carlo sampling.

`lane2_combo_insurance_sensitivity.csv` covers `N=2..10`, per-leg probabilities `0.75/0.80/0.85/0.90`, zero and `0.10` within-group correlation, and zero through three protected legs. In correlated rows, up to four legs form the shared-factor group and protected legs are placed in that group. The table reports survival, the fair all-correct multiple, expected payout at that unchanged quote, and EV at a 2% stake fee, plus the fair insured multiple and its fee-adjusted EV.

### CLA-123 — weakest-leg score and RFQ haircut

The score is a ranking heuristic from zero (least fragile) to one (most fragile); it is not a probability of failure:

```text
W = .30 × (1-p_model)
  + .25 × (1-p_sharp)
  + .20 × clip((p_sharp-p_model)/.10, 0, 1)
  + .15 × clip(SE/.05, 0, 1)
  + .10 × clip((p_sharp-p_live)/.10, 0, 1)
```

`p_model` is the latest calibrated model probability, `p_sharp` is a contemporaneous sharp no-vig probability, `p_live` is a calibrated live probability when available, and `SE` is model probability uncertainty. A negative model-minus-market gap and an adverse live-vs-sharp gap increase weakness. If no valid live probability is available, the live component is omitted and the other weights are renormalized. The score's weights and scales are proposed starting assumptions; they require prospective validation.

The weakest-leg script uses five expressly synthetic legs. It compares their model and sharp independent-product survival with (a) removing the highest-score leg and (b) replacing it with a hypothetical `p_model=p_sharp=p_live=0.82` leg. A fair gross multiple is `1 / model survival`. For illustration only, the script treats fill/fair as a direct multiplier haircut `h`, so the displayed post-haircut gross multiple is `h / survival`, and net EV at a correctly repriced fair quote is `h - 1 - fee`. It includes `h=0.405` (the single-wave figure in the brief), `0.60` (the eligibility floor), and `0.80` (illustrative). At `h=0.405`, the fill fails the stated floor.

## Assumptions and caveats

- Full payout is assumed after one protected miss; the brief does not supply contract settlement rules, partial payouts, multipliers, or fee terms. If a missed leg instead earns only a fraction `s` of the normal payout, its incremental expected payout must be multiplied by `s`.
- Equal `p` and `rho=0.10` are sensitivity inputs, not estimates. The shared-factor model imposes exchangeable, positive dependence and is not fitted to same-game data.
- The 2% fee is illustrative. The fill/fair haircut interpretation is also hypothetical: confirm whether the quoted ratio discounts a payout multiple, measures execution price, or represents another quantity before using the EV calculation.
- The observed `0.405` is only the one Dec 26 wave reported in the brief. It is not evidence of a stable fill distribution or an estimate for other dates or sports.
- Synthetic model/sharp/live inputs, the replacement probability, score weights, and probabilities in the tables are not observed sports results. No external data or databases were accessed; this is research only and does not place bets.

## Verified vs. hypothesized

**Verified from the supplied brief:** the core-sports-only/research-only constraints; the stated one-wave median fill/fair value (`~0.405`); and the stated minimum fill/fair floor (`0.60`).

**Verified computationally:** the scripts reproduce the equations and sensitivity outputs; seven focused unit tests pass, including independent limiting cases, shared-factor behavior, ranking, removal/replacement, and the fill-floor comparison.

**Not verified:** contractual insurance settlement and pricing, fees, fill-ratio meaning or representativeness, empirical calibration, model-market/live signal quality, and same-game dependence. There is no performance claim.

## Recommended next steps

1. Confirm written payout/insurance rules, fees, fill-ratio definition, and whether protection is charged for or changes the quote. Recompute EV using actual contract cashflows rather than the illustrative haircut.
2. Before evaluating the score or protection rule, preregister its inputs, weights, missing-live handling, eligibility floor, quote timestamp, payout rules, fee treatment, and primary/secondary metrics. Use a chronological development/calibration split and leave a later date-blocked holdout untouched; do not retune on it.
3. On that holdout, evaluate leg probability quality with Brier score, log loss, and calibration; evaluate combo outcomes and the remove/replace counterfactual using only contemporaneous executable quotes and recorded settlement cashflows. Use paired bootstrap intervals clustered by date/game. Report net EV per unit after all fees as the primary economic metric and claim positive value only if its 95% interval's lower bound is above zero. Without adequate time-stamped quote and settlement records, mark the result untestable rather than infer it from the single fill wave.

