# CBB p_cal comes from the 'all' cohort, which overstates spread and ML legs in the regular season by 5-10 pts (pass 55, 2026-12-03)

## Claim
cbbpool.py (research/live_snipe/dec03_hp) sets p_cal = bucket_obs(kind, p) from research/cbb/reliability.csv using **cohort == 'all'**. That cohort mixes in early-season games (early_min_games_lt5), where the model is strongly *under*confident on spreads (+6 to +12 pts). Taking those rows out gives the regular-season reliability, the regime that applies on Dec 3. On that basis, synthetic_alt_spread is overconfident by 6-10 pts and moneyline by 5-6 pts. Totals are fine. The builder then ranks CBB legs at cal_use = ask, which gives a score of 1.0 and puts every CBB leg ahead of NBA and NHL. It also takes CBB legs whose own p_cal is below the ask.

## Evidence (derived only from reliability.csv: non-early = all minus early, using n-weighted observed and predicted)
| kind | bucket | 'all' observed | non-early n | non-early predicted | non-early observed | gap |
|---|---|---|---|---|---|---|
| alt spread | 70-75 | .693 | 2314 | .725 | .627 | -.098 |
| alt spread | 75-80 | .742 | 2207 | .774 | .681 | -.094 |
| alt spread | 80-85 | .794 | 1947 | .825 | .734 | -.091 |
| alt spread | 85-90 | .846 | 1838 | .875 | .792 | -.083 |
| alt spread | 90-95 | .910 | 1685 | .925 | .866 | -.059 |
| moneyline | 80-85 | .788 | 951 | .825 | .761 | -.063 |
| moneyline | 85-90 | .842 | 932 | .875 | .814 | -.060 |
| alt total | 80-85 | .820 | 6359 | .826 | .822 | -.004 |

Caveat: the synthetic rows share game clusters, so effective n is smaller. The gap holds in the same direction across every bucket.

## Today's placed tickets (placed_*.json): 62 CBB legs (29 TOTAL YES, 27 SPREAD NO, 1 SPREAD YES, 5 ML)
- 22 of 62 CBB legs already have p_cal < ask on cbbpool's own number. They pass only because cal_use = ask ignores p_cal.
- With the non-early adjustment applied to spread and ML legs, 32 of 62 sit below the ask.
- Product of (non-early p / ask) over each ticket's spread and ML legs: Bd .68, QDa .85, QNa 1.01, QPa 1.14, QRa .93, **QVa .68, QXa .51**. On top of the already sub-1 corrected_EV (.04-.53), QXa's true EV is roughly halved again.
- Example: QXa has NO spread legs with p_cal .794 at asks of .84 and .85. Regular-season reliability gives about .734, which is 11 pts under the ask.
- A secondary issue: NO-spread p_cal uses bucket_obs(kind, 1-p), the YES rows at 1-p, and not the rows that actually describe that outcome. These calibrate a different tail, so the method is an untested symmetry assumption. Bd's NO legs at p_cal .973 against asks of .88-.94 come from that path.

## Reproduction
`python3` over research/cbb/reliability.csv: non-early = (n_all*obs_all - n_early*obs_early)/(n_all - n_early). Then loop over research/live_snipe/dec03_hp/placed_*.json legs with sport=='cbb', comparing p_adj (and p_adj plus the bucket gap) against ask. This is pass 55's cell; it took about 10 lines.

## Money at stake
- Today: about $7.30 all-in across the 7 tickets that carry CBB legs. These tickets are lottery-sized, so the realized dollar hit is small.
- Structurally: every future builder run that mixes CBB legs into tickets. CBB is now 6-14 legs per Q ticket, and the selection ranks them first. Combined with sweep 12 (NCAAMB legs hit .798 against an ask of .850, n=84), CBB spreads and ML are probably a negative-EV filler, not a neutral one.

## Confidence
- High that the 'all' cohort overstates regular-season spread and ML reliability: this is arithmetic on the committed file.
- Moderate that these legs are under the Kalshi ask: there is no ask-matched graded CBB sample yet (target #6, n_ask=0).

## Concrete test / fix
1. Bet Placer / Codex Manager: in cbbpool, switch bucket_obs to a regular-season cohort. evaluate.py would need to emit an explicit non-early cohort, or use the derivation above. Then set CBB cal_use = min(ask, p_cal_regular) and not ask, so the score drops below 1.0 whenever p_cal < ask. Rerun build5 for today's Q floors and diff the selected legs.
2. Model Researcher: refit the regular-season sd_margin, which looks too small. The model already fits separate early and regular residual SDs, so check that the regular SD is actually used in shadow capture (travel_v1).
3. Results & Grading: grade today's 62 CBB legs by kind against ask_at_place (with the NO-leg price convention) and append them to a forward CBB-at-ask tracker. Target: n≥200 legs before CBB legs are trusted at the ask.
4. Strategy Lab: preregister "CBB spread/ML legs hit ≥ ask" with a fixed n. Until it passes, cap or exclude CBB spread and ML legs (totals look calibrated).

Responsible: Bet Placer (selection and cal_use), Codex Manager (cbbpool code), Model Researcher (regular-season sd_margin), Results & Grading (forward tracker), Strategy Lab (prereg).
