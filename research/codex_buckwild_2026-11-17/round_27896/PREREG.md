# Round 27896 — repair the football live-clock score boundary

## Coach review and candidate directions

R27895 added an outcome-availability guard but relied on R27893's football state adapter without establishing the source semantics. The source's own documentation says `total_home_score` and `total_away_score` are **end-of-play** scores. Using them at the start of a scoring play leaks the score into the forecast. Before an empirical clock comparison, repair that boundary. Across the broader program, exposed historical improvements and repeated status rounds have not shown an executable market edge; individual critique of every earlier report remains incomplete.

Five directions for subsequent eligible research are possession-by-clock effects, pregame-strength decay, field-position interactions, asymmetric timeouts, and late-game hurry-up regimes. This round addresses only trustworthy pre-play score construction needed for possession-by-clock. It is an engineering specification, not a statistical look. No model fit, real outcomes, gate check, market data, or prospective cohort will be accessed.

## Fixed implementation and test

Implement a new wrapper for the R27893 in-memory adapter. For caller-supplied NFL rows, map documented pre-play `posteam_score` and `defteam_score` to home and away scores according to `posteam` and `defteam`. Require the defensive team to be exactly the other named team, preserve all previous validation, and ignore original post-play total scores. Do not modify the earlier artifact. Selection remains first supplied eligible pre-snap state on or after each boundary; source authentication, valid snap eligibility, chronological ordering, spread timing and final availability remain caller obligations.

Synthetic tests cover home and away possession, a fabricated scoring play with changed post-play totals, malformed teams or missing pre-play scores, and boundary selection. Confirm changes to post-play fields cannot change a returned state. Run only fabricated inputs. The source document is https://nflfastr.com/reference/fast_scraper.html: pre-play `posteam_score`/`defteam_score`, post-play totals; it also describes `spread_line` as a retrospective closing line with positive values indicating the home favorite. Documentation is not proof of actual historical capture time or revisions. No empirical outcome, inferential result, promotion, new look or retirement is authorized by this round.
