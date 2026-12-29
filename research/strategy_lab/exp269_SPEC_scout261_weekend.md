# Exp 269 spec — Scout #261 CBB weekend totals (exploratory, hash-locked 4:00 PM PT Dec 9 2026; no formal prereg)
Claimed via claim_exp.py (owner routine-2026-12-09-1558). Paper, read-only, no network.

Claim (scout-2026-12-09-261): Sat/Sun CBB games finish ~0.35-0.5 pts more over the close than Mon-Fri; under total+10 cushions hold ~1.5pp less on weekends. Proposed rule: +0.4 pts to CBB total mean on Sat/Sun.

Data: data/cbb/closing_lines.parquet (scout's exact dedup: dropna total/home_spread, sort priority, first per game) x data/cbb/games.parquet final; tip ET; day type Sat/Sun vs Mon-Fri by ET date; tip hour >= 9 ET (scout filter).
Part A (book level). tr = final total - close total.
 A1 per season (2024, 2025, 2026, 2027): weekend minus weekday mean tr, game bootstrap 95% CI (B=4000, seed 269) and date-cluster bootstrap CI.
 A2 same contrast adjusted for tip-hour bin (scout's 5 bins) and month by OLS (tr ~ wknd + C(hourbin) + C(month) + C(season)), date-cluster bootstrap CI for the wknd coefficient, pooled and per season.
 A3 under+10 hold gap (weekend minus weekday, pp) per season, date-cluster CI.
 Chronological OOS slice = season 2027 (Nov-Dec 2026), the newest data; seasons 2024-2025 = scout train.
Part B (Kalshi legs). KXNCAAMBTOTAL legs via exp253 loaders unchanged: tracker slice_T (legdates Dec 3-9) plus recorder slice_R2 restricted to legdates Dec 1-2 (no overlap), last quote <=6h pre-tip, ask .70-.97, exclusion set as exp253. Weekend = legdate (PT) Sat/Sun (Dec 5, 6). e at ask = y - a - 0.07a(1-a). Weekend minus weekday e per side (over=yes, under=no), game bootstrap CI; also one-leg-per-game (exp253 opg).
Kill rules (scout's, locked): KILL if pooled tip-hour/month-adjusted book gap < +0.2 pts, OR season-2027 gap point <= 0, OR (Part B, only binding if >=150 games) weekend-minus-weekday under-leg hit-ask > -0.5pp. PASS (shadow-worthy) only if A2 pooled CI lower > 0 AND season 2027 point > 0 AND all four seasons share sign. Otherwise INCONCLUSIVE. Part B with 2 weekend dates is descriptive only (TOO SHORT).
Cells counted toward m: every reported contrast (count printed by the script).
