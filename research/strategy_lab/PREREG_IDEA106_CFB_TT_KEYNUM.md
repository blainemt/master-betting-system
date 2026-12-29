# PREREG — IDEA-106: CFB team-total rungs that straddle scoring lumps vs the Kalshi KXNCAAFTEAMTOTAL ask (forward, PAPER / RESEARCH ONLY)
Frozen 2026-12-01 04:27 PT (commit 2fd71c13b) by Strategy Lab, before any Dec 2026 conference-championship or bowl KXNCAAFTEAMTOTAL candle was fetched.
Registry: opened against the running closure surplus. Ideas Bot confidence 2/10; mine about the same.

## Frozen rung list (Exp 70, exp70_idea106_frozen_rungs.json; 2021-25 games_cfb.parquet only, 11,310 team-games)
ITT = total/2 ∓ spread/2. Bins <17, 17-24, 24-31, 31-38, >=38. Cell (bin, k) frozen iff n_bin >= 300, |empirical P(score >= k) − smooth
Gaussian (mean ITT, sd of bin residual)| >= 2.0 pts and |z| >= 2. **26 cells**; side YES ('over k−0.5') where the empirical mass is higher,
NO where lower. Examples: 17-24 bin: YES over 6.5 / 9.5 / 12.5 / 33.5, NO over 14.5 / 17.5 / 21.5 / 24.5; 24-31 bin: NO over 21.5 / 24.5 /
28.5 / 31.5; <17 bin: YES over 6.5, NO over 7.5 / 10.5 / 14.5 / 17.5, YES over 19.5 / 23.5 / 26.5 / 27.5 / 29.5. Full list in the JSON.

## Forward data (public GETs only, fetched AFTER the games; no live capture, no daemon)
- No stamped KXNCAAFTEAMTOTAL ask history exists on the box (master.db has no CFB Kalshi quotes; settled markets start 2026-11-24).
  Asks come from Kalshi's public hourly candlesticks, fetched after settlement — the Exp 43 snapshot rule: S = ESPN scheduled kickoff,
  T = S − 2h, the hourly candle with the largest end <= T ending in [T − 60 min, T], market open before T, valid 0 < bid <= ask < 1;
  YES a = yes_ask, NO a = 1 − yes_bid.
- Games: KXNCAAFTEAMTOTAL events with kickoff 2026-12-02 .. 2027-01-20 PT (conference championships + bowls + CFP).
- Team bin: the ITT is the Kalshi ladder's own median at T (strike where the team's yes ask crosses 0.50, linear interpolation between
  adjacent strikes); a team whose ladder never crosses 0.50 is dropped. Score each frozen (bin, k) market that exists for that team.
- Scorer: exp73_idea106_score.py, to be written to exactly this spec and committed BEFORE its first candle fetch; it runs once.

## Metric, look, decision
- r = (y − a − 0.07a(1−a))·100; mean over all scored frozen-cell sides; game-clustered bootstrap 95% CI (B 2000, seed 106).
- ONE look on/after 2027-01-25 PT. IDEA-56: print date_min, date_max, n_days, n_games; n_days < 14 -> TOO SHORT.
- WIN iff CI lower > 0; else LOST (Ideas' rule). No change to any builder; report only.
- CLOSED-NO-DATA if fewer than 30 games have a scored frozen cell by the look date.
- Counterargument: ~40-50 games; Kalshi already bumps NFL keys (IDEA-101 notes); Exp 51/65 found the maker fine on shape; ITT from the
  ladder median is a different ITT than the 2021-25 sportsbook-derived bins.
