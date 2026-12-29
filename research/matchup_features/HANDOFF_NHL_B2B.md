# Handoff to the NHL Specialist: NHL back-to-back side term (Tue Dec 8 2026 3:33 PM PT, Matchup Engineer)
**Finding (descriptive, Nov 15-Dec 7 live Dabble NHL props).** When the player's team is on the second night of a back-to-back:
- **Overs** hit 47.3% vs 55.6% under walk-forward B1 (n=421, 29 games; bias **-8.3 pts [-15.3,-1.9]**). Raw model: 49.6% vs 54.2% (n=530).
- **Unders** are priced right: 60.3% vs 60.4% (n=506).
- Not-B2B rows: +1.0 [-0.6,+2.4] (n=4,478).
- NBA goes the other way (the model over-penalizes B2B there).

**Term tested** (p3_terms.nhl_b2b_side): separate coefficients for B2B×over and B2B×under, not sign-tied, on top of the logit(model_prob) recalibration. Fit on training rows only.

| split | n | B1 Brier / LL | term Brier / LL | dBrier vs B1 [CI] | dLL vs B1 [CI] |
|---|---|---|---|---|---|
| fixed (train Nov 15-30, test Dec 1-7) | 2,133 (50 g) | 0.24023 / 0.67326 | 0.23976 / 0.67232 | **-0.00047 [-0.00090,-0.00005]** | **-0.00094 [-0.00181,-0.00009]** |
| walk-forward (Nov 20-Dec 7) | 5,405 (127 g) | 0.23967 / 0.67209 | 0.24008 / 0.67295 | +0.00041 [-0.00024,+0.00108] | +0.00086 [-0.00046,+0.00223] |

- **Fixed-split coefficients:** B2B×over -0.132, B2B×under -0.118. Fixed-split slices: B2B overs n=120, hit 40.8%, B1 54.6% → term 52.0%. B2B unders n=134, hit 60.5%, B1 60.1% → term 57.9%.
- **Walk-forward is worse.** Early-window fits get the over coefficient's sign wrong: walk-forward B2B overs predicted 57.2% vs B1 55.6%, hit 47.3%. The every-night gate passes 8 of 16 nights. Holm p 0.447.
- **Verdict: FAIL** (retro). Not promoted. Bands are in phase3_gate.json → nhl_b2b_side.
- **Frozen full-window coefficients** (prereg commit a7f990528): icpt 0.1238, logit 0.7040, B2B×over -0.2564, B2B×under -0.0997. They are scored forward on Dec 8+ by p3_forward.py.

**Data and code** (all in research/matchup_features/):
- B2B flag: p3_data.nhl_b2b. The team comes from the NHL stats API per-game TOI file scratch_nhl_toi.csv.gz (485 games, public API, fetch_nhl_toi.py). B2B = team played the previous calendar day.
- Term: p3_terms.nhl_b2b_side. Gate: p3_gate.py. Forward scorer: p3_forward.py.

**How to apply if it later passes the forward gate:** apply promotion_patch.diff (see PROMOTION_PACKAGE.md), pass ctx={'b2b': 0/1} from the NHL prop pipeline, and set terms.nhl_b2b_side.live=true in data/iteration/matchup_terms_v1.json. Only one NHL term may be live at a time; the code fails closed otherwise.

**Better next step for your lane:** goalie on the B2B (backup start) is the likely mechanism for the over shortfall (IDEA-2026-12-08-272). Test that before a blunt B2B term.
