# Analytical marginal tails: research-only companion to R145

`normal_tail.py` calculates strict-greater-than marginal probabilities and stable log probabilities for a bivariate normal home/away score distribution with supplied means and covariance. It covers home margin, total, and home/away team totals. It preserves the shared-score covariance in each projection, validates dimensions, finite inputs, symmetry and positive semidefiniteness within floating-point tolerance, and handles a deterministic equality as NO. For extreme tails ordinary `yes` or `no` can round to 0 or 1; `log_yes` and `log_no` retain information when representable. A singular deterministic impossible event correctly has log probability `-inf`.

```python
from normal_tail import normal_tail
example = normal_tail([110, 100], [[100, 30], [30, 144]], 'home_margin', 5)
```

Example inputs are invented. This is a calculation conditional on a continuous normal distribution, not a team model, trained probability, uncertainty interval, authenticated contract, forecast, independent test or usable market edge. The fit in R145 still needs separately authenticated team inputs and pregame timestamps; its in-sample residual covariance is not calibrated. NBA scores are discrete, continuous normal draws allow impossible negative scores and ties, and venue settlement can have different equality, overtime, cancellation or void rules. **Do not map these strict tails to a contract until its exact semantics are verified.** The utility computes marginals only; it does not calculate same-game joints, fill price, fees, or parlay EV. Exact calculation does not cure model misspecification. Deterministic 0/1 probabilities remain unsuitable for real-world confidence claims.

Requires NumPy and SciPy. Run synthetic tests with `PYTHONDONTWRITEBYTECODE=1 python3 -m unittest -v test_normal_tail` from this folder. No real-season outcomes or prices are read by the module or its tests.
