# live_gauss_nba_tt_v1 — preregistration note

- **Rule id:** `live_gauss_nba_tt_v1`
- **Design prereg:** `research/live_game/PREREG_live_gauss_v1.md` (committed Dec 9 2026 ~1:10 AM PT). No change to the design.
- **Scope:** NBA `TEAMTOTAL` only (`KXNBATEAMTOTAL`). Regulation = 4 × 12 min (2,880 s); each OT = 5 min (300 s). Does **not** touch `clock_emp_v1`.
- **Cutoff:** games whose last play wallclock is strictly before `2026-12-23T08:00:00Z` (2026-12-23 00:00:00 PT; last full PT day = **2026-12-22 PT**).
- **Training source:** `data/raw/nba_v2/summary/*.json` (ESPN NBA play-by-play, read-only). Completed games only; require >= 50 plays, wallclock present, >= 4 periods, and last PBP score equal to official final score (matching `live_gauss_ncaab_v1`). Score corrections (drops at the same clock) are kept, reading the score after the last play at/before the snapshot clock.
- **Model (fixed before fitting):**
  - Pooled remaining points per team over remaining seconds `t` in the current segment: `R_home ~ N((r + h) t, a t)`, `R_away ~ N((r - h) t, a t)`, residual correlation `rho = corr(e_home, e_away)`.
  - Least squares through the origin for `r`, `h`, and `a` (squared residuals on `t`), one snapshot per game per game-minute (regulation `t = 2880..60`, each OT `t = 300..60`).
  - End-of-segment tie (`D in (-0.5, 0.5)`) goes to OT from the same family with `t = 300 s`, geometric truncation at `MAX_OT = 4`. Under equal team variances, `T` and `D` are independent Gaussians so conditioned on a tie `H = A = T/2`.
  - `TEAMTOTAL`: `P(final points of side > N - 0.5)` where `side in ("home", "away")`, raw `p in [0, 1]` (no clipping inside the model).
- **Validation (dev only, never promotion):** chronological holdout of the last ~15% of usable games by end time, evaluated using parameters fitted **only** on the earlier ~85% dev-train games. Reports Brier, log loss, mean(`p - y`), calibration bins, and regulation vs OT / time buckets against constant dev-train baseline hit rates.
- **Prohibitions:** Zero Kalshi prices or asks read; zero `live_p` legs graded; zero DB writes; zero edits under `research/live_game/`. Paper only.
- **Known limitation (inherited from Gaussian v1 spec):** no pregame team strength / pace / opponent defense terms, no fouls/bonus/garbage-time modeling, continuous normal (no discrete lattice correction beyond `±0.5` strikes), equal home/away variance rate, and home offset applies to listed home team even at neutral sites.
