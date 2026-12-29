# NBA as-of injury model extension — unscored research code

This extends the price-free team-rating, opponent-adjusted form, rest, back-to-back and scheduled-travel model family from rounds 1462–1464 with home/away injury-report coverage and counts by status. It is **not fitted, validated, promoted, or ready for ticket pricing**. No actual games, injuries, prices, or outcomes were read by this build; its four tests use synthetic fixtures. The historical winner sample is CLOSED after three looks, and this code must not be evaluated on it. A separate permitted sample and preregistered, registered look are necessary before any outcome scoring; respect all seals and the close-as-many-as-you-open rule.

The caller must supply pregame feature rows and explicit game, report, and player identities. Both the report publication time and the actual receipt time must be at or before each decision, which itself must precede tip. The latest report per team and game must have verified completeness; otherwise injury counts are missing, not zero. Every report's entries must have independently verified stable player IDs and unambiguous statuses. The caller must preserve the provenance of those verifications and the times: a date printed on a PDF is not evidence that the file was actually received by the decision time. The existing archive documents imperfect PDF name parsing and does not by itself establish historical receipt times. It must not be silently treated as a verified feed.

`walk_forward` fits a standardized logistic regression on strictly earlier local slate dates whose final timestamps precede the earliest prediction on the target date. It does not itself establish that supplied rating, form, rest or travel inputs were known at prediction time; this remains the caller's responsibility. Injuries are unweighted status counts, not player-impact estimates. No odds or market prices are features. Predicted probabilities need an independently registered evaluation before any claim.

The required matched de-vigged NBA game-moneyline closing comparison is unavailable from `data/odds_hist.db`: rounds 1462–1464 inventoried NBA player-prop markets but no game-moneyline prices. There is also no paired Kalshi ask, fee or fill in this build. Neither book comparison nor paper ROI can be inferred from player props.

Verify synthetic leakage guards with:

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1 python3 -m pytest -q -p no:cacheprovider research/codex_manager/builds/2026-12-04_nba_asof_injury/test_model.py
```
