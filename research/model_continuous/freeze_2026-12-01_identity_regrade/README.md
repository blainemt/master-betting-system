# Dec 1 CBB freeze: identity-rejected priced games regraded (paper, read-only)

Rule: RULE.md (written before outcomes of these games were printed). Script: regrade.py (reuses frozen round_246 grade(); model p, asks, freeze.csv untouched). Output: output.txt, regrade_out.json.

Result (priced games, one row per game):
- Original grader: n=31, model-minus-ask Brier -0.0113, log loss -0.0216.
- Recovered by ticker-code identity: 8 games, model-minus-ask Brier +0.0184, log loss +0.0503 (ask better).
- Combined n=39: Brier -0.0052, log loss -0.0068. Game-level bootstrap CI for Brier difference printed in output.txt; it includes zero.
- Strict variant (frozen grade() with no rule-text relaxation) recovers 7 games; see output.txt.
- Unpriced identity rejections (8) stay excluded: no ticker to verify.
Reproduces Blindspots Bot's figures (0.1503 vs 0.1319, n=39). Not a promotion or certification; 39 games is far below the CURRENT 13 sample. Dec 1 only; round_300's 3 identity failures among not_final retries not touched.

## Extension (3:35 AM PT Dec 2): two market-team rejections
401929177 (UT Arlington @ Colorado St, ask 0.90, model 0.735) and 401917553 (Norfolk St @ Seattle U, ask 0.98, model 0.983) were dropped as market_team_unverified. Same ticker-code rule as RULE.md (codes pass), unchanged frozen grade() otherwise; both grade as `priced` strictly with fresh public ESPN/Kalshi GETs. Rule was fixed before these two outcomes were printed. Script regrade2.py, output output2.txt.
Result: these 2 alone model-minus-ask Brier +0.0300, log loss +0.0996 (ask better). Combined n=41: Brier -0.0035, log loss -0.0016. Still a tiny single-day sample; no promotion.
