# Round 504 — Scout #365 NHL player-points NO legs vs opposing backup goalie, Dec 3–16, 2026 PT settled forward-tracker increment (exposed)

The strongest counterargument is decisive for interpretation: this is an exposed diagnostic on already-settled real-Kalshi legs, not held-out OOS. Every leg tipped Dec 3–16, 2026, before this preregistration; Scout #365 was logged Dec 16; and the forward-tracker family has been examined repeatedly on other dates and cuts by rounds 494/496/498/500/502/503. About 800 of these Dec 3–10 ticker-sides also sit in Scout #351's exploratory near-certain-leg sample (a different question; same outcomes). The backup label is a cached proxy (`opp_backup` in `research/nhl/goalie_features_cache/team_goalie_flags.pkl`), and its agreement with `opp_start_share < 0.35` on December rows is imperfect. With only 47 backup games / 318 NO sides, the sample is below Scout's 60-game adoption bar. Confidence is **high** in the counts, arithmetic, and near-zero intervals; confidence in any general claim about backup-goalie pricing is **low**.

## What was tried

No OPEN `## CURRENT` item was scoreable this round: CURRENT 9 waits on the unioned historical-tier ledger, CURRENT 10 waits on live-clock capture, CURRENT 13 is under CURRENT 16's no-new-final gate, CURRENT 4/8/14/P1/P3–P5/P6 are BLOCKED or locked, CURRENT 15 is BLOCKED, CURRENT 19 is DONE, and P2 is DONE for paper replay with production enable BLOCKED. P1 was not picked. Round 504 had no partial work to finish, and rounds 500–503 are complete.

Queue priority 5: an OPEN scout hypothesis scoreable on already-settled real-Kalshi legs. I picked **Scout #365** (`scout-2026-12-16-365`, in `research/scout/FINDINGS.md` #365; script `research/web_scout/scout365_nhl_backup_goalie_props.py`). In its 2023–2026 bookmaker-close sample, NHL player-points overs hit 0.428 vs no-vig 0.478 against an opposing backup goalie (y−mkt −0.050, game-clustered SE 0.019, n=1,215) vs −0.019 against starters. Its Kalshi test/kill: "Adopt only if Kalshi NO legs vs backups beat mid by >=1.5 pp (se <=1.0, >=60 games)."

Cohort (frozen in [PREREG.md](PREREG.md)): `research/forward_tracker/log.jsonl` and `results.jsonl` rows (`sport=nhl`, `market=player_points`, settled yes/no, `0 < lead <= 3h`, `ask−bid <= 0.06`, `0 < ask < 1`, smallest positive lead per `(ticker, side)`), tip US/Pacific date 2026-12-03 through 2026-12-16, excluding every ticker-side already scored in rounds 494/496/498/500/502/503. Opponent-goalie flags joined from the cached `team_goalie_flags.pkl` by PT date/team (team codes mapped: LAK↔LA, SJS↔SJ, NJD↔NJ, TBL↔TB). Result: **970 settled real-Kalshi ticker-sides in 83 games** across 11 PT dates (Dec 3–13, Dec 16): NO side with `ask >= 0.70` facing an opposing backup = **318 sides in 47 games**; facing a starter = **485 sides in 63 games**. Overlap with prior-round scored ticker-sides = **0**.

Execution note: the first scoring run dropped 140 legs because forward-tracker team codes (LAK/SJS/NJD/TBL) did not match the ESPN-style `teams` string (LA/SJ/NJ/TB). I added the alias map, removed the two erroneous round-504 rows that first run had appended to the look ledger, and re-scored. [verification.json](verification.json) independently recomputes the final saved rows and contrasts and passes.

## Results (exposed, real Kalshi quotes vs settlement)

Registered look 1 — NO side (`ask >= 0.70`) vs opposing backup, mean `y − mid`:

- **+0.006478** (+0.65 pp), n=**318** in **47 games**; 95% game-cluster bootstrap CI **[−0.051086, +0.057184]**; game-clustered SE **0.026723**; raw p 0.825, Holm p **1.000**.
- Scout's adoption bar is **not met**: +0.65 pp is below +1.5 pp, SE 2.67 pp is above 1.0 pp, and 47 games is below 60.
- Descriptive: hit **82.08%**, mean ask **82.32%**, mean mid **81.43%**, mean `cal_p` **83.37%**; hit−ask −0.25 pp, hit−ask−fee **−1.23 pp**, hit−cal −1.30 pp; Brier ask 0.143876, mid 0.143867, cal 0.144330; log loss ask 0.460186, mid 0.458910, cal 0.461834.

Registered look 2 — backup minus starter in mean `y − mid` (NO side, `ask >= 0.70`):

- **−0.003048** (−0.30 pp), n=803 (318 backup / 485 starter), 47 / 63 games; 95% CI **[−0.079679, +0.067271]**; raw p 0.932, Holm p **1.000**.
- Starter arm descriptive: hit **83.92%**, mean ask **83.79%**, mean mid **82.96%**, hit−ask +0.13 pp, hit−ask−fee **−0.78 pp**, hit−mid **+0.95 pp**.

All 970 eligible legs (descriptive): hit **79.48%**, mean ask **80.37%**, mean mid **79.54%**, mean `cal_p` **81.49%**; hit−ask **−0.89 pp**, hit−ask−fee **−1.93 pp**, hit−cal **−2.01 pp**; Brier ask 0.152690, mid 0.152685, cal 0.153776; log loss ask 0.476926, mid 0.476608, cal 0.479556. By backup-arm ask band (descriptive): 0.70–0.80 n=128 hit−mid +3.36 pp; 0.80–0.90 n=109 −0.33 pp; 0.90–0.95 and 0.95+ smaller (see result JSON). On the `opp_start_share < 0.35` proxy subset, the backup arm's mean `y − mid` is +2.11 pp (descriptive only).

## What this means

- No new factor coefficient fitted; **0 newly scored prospective real-Kalshi comparisons**, **0 qualifying November 29 held-out OOS comparisons**, **exposed_n = 970** (318 + 485 + 167 others).
- The Kalshi NO legs vs backups do **not** replicate Scout #365's directional claim strongly enough to adopt anything: the point estimate is +0.65 pp over mid, far below the +1.5 pp bar, with a wide interval crossing zero and fewer than 60 games. The backup-minus-starter contrast is essentially zero (−0.30 pp, CI ±~7 pp). Point estimates on both arms are slightly positive vs the mid, but the NO legs lag the ask after fee (backup −1.23 pp, starter −0.78 pp) — consistent with normal favourite shading, not a backup-goalie edge.
- **Nothing was promoted; production, blends, floors and models are unchanged.**

## Assigned checks this date

- Reliability refresh already written this date: `research/model_continuous/reliability_2026-11-29/2026-12-18_REFRESH.md` (round 503); not repeated.
- Frozen live-clock paper test: still WAITING at 0 eligible snapshots in 0 games and 0 timed asks; source scan not repeated.
- November 29 holdout: 0 qualifying held-out OOS; round 450 CBB capture not opened or re-scored.
- No Firecrawl use, no bets/orders/RFQs, no live-DB writes, no production changes.

## Next step

Do not re-score this cohort. Reopen #365 only on a prospectively frozen cohort with confirmed starting-goalie feeds (Daily Faceoff or equivalent, not the cached start-share proxy) and at least 60 backup games; the adoption bar stays +1.5 pp over mid, SE ≤ 1.0 pp, ≥ 60 games. The current Dec 3–16 forward-tracker near-tip high-ask legs are now effectively exhausted for fresh cuts, so new scout work should use a new settled archive or a new date increment.

Files: [PREREG.md](PREREG.md), [preflight_look_capacity.py](preflight_look_capacity.py), [score_scout365_backup_goalie.py](score_scout365_backup_goalie.py), [scout365_backup_goalie_result.json](scout365_backup_goalie_result.json), [look_preflight.json](look_preflight.json), [verify_round504.py](verify_round504.py), [verification.json](verification.json).

VERDICT_SUMMARY: PARTIAL with 0 new factor coefficients fitted, 970 newly scored exposed real-Kalshi comparisons in the Dec 3–16, 2026 PT NHL player-points Scout #365 backup-goalie check (83 games; NO ask>=0.70 vs backup n=318/47 games hit−mid +0.006478 [−0.051086, +0.057184], Holm p 1.000, scout bar not met; backup minus starter −0.003048 [−0.079679, +0.067271], Holm p 1.000), 0 newly scored prospective real-Kalshi comparisons, 0 qualifying November 29 held-out OOS comparisons, 0 new clock snapshots audited in 0 games, 0 timed live-ask comparisons, 0 unpriced prospective clock scores, and 0 models or policies promoted; confidence: high
