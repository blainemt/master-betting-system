# Nov 10 minutes-forecast error + late-Out mechanism check (23:12 PT, paper only, promotion=false)
Players in the frozen panel (sha e8ddbcd9) with pregame projected_minutes; ESPN actual minutes. 82 players who played (Hart/Herro/Markkanen absent from boxes → excluded).
- Minutes MAE (n 60 with recent3): projected 4.04, recent3 4.62, 50/50 4.23 → projected minutes is best; moving toward recent3 does not help (matches round_32).
- Signed bias actual−projected: −1.53 min overall (−1.94 on non-late-Out teams, −0.26 on NY/MIA/UTAH). Teammates of late Outs were NOT systematically under-projected in minutes.
- But on prop outcomes (1,367 over lines): NY/MIA/UTAH model mean p 0.366 vs market 0.400 vs hit 0.393 → the model under-priced overs for teammates of late Outs while the market priced them right. Other teams: model 0.404, market 0.408, hit 0.359 (both too high, one slate).
Reading: the late-Out gain from deferring to market comes from usage/production redistribution the model ignores (the forecast flags "Questionable X (no adjustment)" and the vacated adjustment was 0 because the morning file listed them as Questionable), not from minutes error. Missing factor = refresh vacated-usage adjustment when a Questionable player turns Out near tip.
Next (pre-stated for Nov 11): on rows for teammates of players who go Questionable→Out after the forecast timestamp, test model vs market vs model+vacated-usage refresh (fixed rule from the existing vacated_adj code, no fitting); success = rule LL < model LL on those rows across ≥2 dates.

## CORRECTION (2026-11-11 00:05 PT)
Herro plays for MIL, not MIA. The declared late-Out sensitivity should have excluded NY/MIL/UTAH, not NY/MIA/UTAH. Corrected numbers are in ../lateout_retro/REPORT.md. Qualitative minutes-gap conclusion stands; the "50/50 best off late-Out games" claim does not (market ≈ form C ≈ 50/50 there).
