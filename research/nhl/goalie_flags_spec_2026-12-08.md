# NHL goalie flags — frozen spec (NHL Specialist, frozen Tue Dec 8 2026 3:41 PM PT)
Covers IDEA-2026-12-08-272 (research/ideas/IDEAS.md) and research/matchup_features/HANDOFF_NHL_B2B.md. Code: research/nhl/goalie_flags.py (flags), b2b_goalie_test.py, pp_trend_test.py. Results JSON: b2b_goalie_test_2026-12-08.json, pp_trend_test_2026-12-08.json.

## Source
Free NHL stats REST `api.nhle.com/stats/rest/en/goalie/summary?isGame=true` (regular season, gameTypeId=2), fetched by fetch_goalie_logs.py into research/nhl/goalie_features_cache/ (git-ignored). Seasons 2024-25 (2,764 goalie-game rows), 2025-26 (2,768), 2026-27 through Dec 7 (1,021). No live DB touched.

## Flag definitions (per team-game; every input uses games on dates strictly before the game date)
- **starter**: goalie with gamesStarted=1. Retrospective identity: no historical confirmation timestamps exist, so this assumes the starter was confirmed before the price we bet. Live use must take it from the confirmed-goalie check (DailyFaceoff/NHL), and if unconfirmed the flags fall back to the team's mode starter with g_known=0.
- **g_sv_reg** = (prior saves + 900·L)/(prior shots + 900), L = league SV% over all prior dates (0.900 cold start). Prior history spans all three seasons. **g_q** = g_sv_reg − L (sv% points/100). GSAx is not used: no free per-game xG source was pulled in this slice (MoneyPuck shot files are the next step), so g_q is a shrunk GSAA rate.
- **backup** = starter is not the modal starter of the team's previous 10 games. **start_share** = share of the team's prior starts (last 82 within 200 days) by this goalie; backup_share = start_share < 0.5.
- **g_rest** = days since the goalie's last appearance (30 if none); **g_b2b** = he appeared the previous calendar day.
- **team_b2b** = team played the previous calendar day (same as p3_data.nhl_b2b).
- opp_* = the same flags for the opposing team. For skater props: oppq_s = 100·opp_g_q·sgn (sgn +1 over, −1 under).

## Coverage
| Season | Games | Team-games w/ exactly one starter | Starter-known rate | Backup-start rate | Team B2B rate |
|---|---:|---:|---:|---:|---:|
| 2024-25 | 1,312 | 2,624 | 100% | 39.4% | 15.2% |
| 2025-26 | 1,312 | 2,624 | 100% | 42.7% | 16.4% |
| 2026-27 (to Dec 7) | 485 | 970 | 100% | 43.9% | 13.0% |
On team B2B second nights the backup starts 65.2% of the time (n=954) vs 37.2% otherwise. Dabble NHL rows (Nov 15–Dec 7, research/matchup_features/scratch_calib_nhl_dabble.pkl): 6,673 rows; 6,584 (98.7%) joined to team + both starters.

## Test (walk-forward, identical to p2_core: B1 = logistic recal of logit(model_prob); expanding daily fit, ≥4 earlier days; test Nov 21–Dec 7, 5,330 rows, 127 games; 1,000 game-clustered bootstraps)
Hit − B1 p on overs (pts), 95% CI:
| Slice | n | games | hit | B1 p | bias [CI] |
|---|---:|---:|---:|---:|---|
| B2B overs, all (replicates handoff) | 421 | 29 | 47.3% | 55.6% | −8.3 [−15.6, −1.1] |
| B2B overs, own team backup in net | 303 | 24 | 45.9% | 55.4% | −9.6 [−17.8, −1.7] |
| B2B overs, own team starter | 118 | 11 | 50.8% | 55.8% | −5.0 [−14.3, +3.7] |
| B2B overs, OPP backup in net | 248 | 18 | 50.4% | 55.5% | −5.1 [−13.2, +3.3] |
| B2B overs, OPP starter in net | 173 | 17 | 42.8% | 55.6% | −12.9 [−22.1, −3.2] |
| non-B2B overs, opp backup | 719 | 67 | 55.1% | 54.9% | +0.2 [−3.4, +3.4] |
| non-B2B overs, own backup | 645 | 61 | 53.5% | 55.0% | −1.5 [−5.0, +2.2] |
| B2B overs where opp also B2B | 304 | 15 | 46.7% | 55.6% | −8.9 [−16.9, −1.0] |
| overs vs top-tercile opp goalie | 774 | 72 | 52.6% | 55.1% | −2.6 [−5.7, +0.9] |
| overs vs bottom-tercile opp goalie | 761 | 69 | 55.1% | 54.8% | +0.3 [−3.6, +3.9] |
| B2B unders | 506 | 29 | 60.3% | 60.3% | 0.0 [−3.1, +3.0] |

**Answer: the facing-a-backup mechanism does NOT explain the B2B-over shortfall.** B2B overs against the opponent's *starter* are worse (−12.9) than against a backup (−5.1), and facing a backup off a B2B is fine (+0.2). The own-team-backup slice (−9.6) is mostly the B2B effect itself (own backup starts 65% of B2B nights; non-B2B own backup is only −1.5). 29 games only, so the slices overlap heavily.

Walk-forward terms on top of B1 (Brier 0.23976 / LL 0.67228); Δ vs B1, negative = better:
| Term set | ΔBrier [CI] | ΔLL [CI] |
|---|---|---|
| team B2B × side | +0.00041 [−0.00023, +0.00109] | +0.00087 [−0.00046, +0.00226] |
| opp backup × side | +0.00019 [−0.00033, +0.00067] | +0.00046 [−0.00062, +0.00144] |
| own backup × side | −0.00031 [−0.00071, +0.00008] | −0.00062 [−0.00145, +0.00017] |
| B2B × side + own-backup × over | +0.00027 [−0.00042, +0.00106] | +0.00059 [−0.00085, +0.00221] |
| opp goalie quality (oppq_s) | −0.00015 [−0.00061, +0.00036] | −0.00033 [−0.00131, +0.00074] |
| oppq_s + opp backup × side | +0.00002 [−0.00072, +0.00071] | +0.00007 [−0.00146, +0.00152] |
| all goalie terms | −0.00002 [−0.00076, +0.00073] | −0.00002 [−0.00156, +0.00152] |

## Decision: DON'T PROMOTE (no goalie term clears 0; 7 term sets tested on one 17-night window).
Frozen forward candidates (score on games settling Dec 8 2026 onward only, no refits of the form):
- C-G1 own_backup×side: full-window coefs backup×over −0.1836, backup×under −0.0482 (in the all-goalie fit; icpt 0.1673, logit 0.6605, oppq_s −0.0928, ownq_s −0.0454, opp_backup×over −0.0446, opp_backup×under −0.0329).
- C-PP1 pp_z + oppq_s (see PP section): icpt 0.0870, logit 0.7179, x_pp_z 0.2754, oppq_s −0.0931.
Promotion gate (preregistered): ≥ 300 forward rows, ΔBrier vs B1 CI upper bound < 0, nights won ≥ 60%, and same sign as the frozen coef.

## PP minutes trend (priority 2)
Reused Matchup Engineer's as-of builder (p2_role_nhl.asof on scratch_nhl_toi.csv.gz, 485 games; pp_z = (last-5 PP TOI − season PP TOI)/max(sd,0.5); pp_promo = last-3 PP share − season). Same walk-forward, n=5,405, 127 games, B1 Brier 0.23967 / LL 0.67209:
| Term set | ΔBrier [CI] | ΔLL [CI] | nights won |
|---|---|---|---|
| pp_promo + pp_z (replicates −0.00094) | −0.00094 [−0.00212, +0.00016] | −0.00183 [−0.00428, +0.00044] | 10/16 |
| pp_z only | −0.00081 [−0.00175, +0.00007] | −0.00164 [−0.00357, +0.00019] | 9/16 |
| pp_z split by market | −0.00072 [−0.00171, +0.00021] | −0.00145 [−0.00347, +0.00046] | 8/16 |
| PP1 flag (last-3 PP share ≥ 0.5) | +0.00041 [+0.00004, +0.00078] | +0.00086 [+0.00009, +0.00165] | 5/16 |
| PP1 flag by market | +0.00041 [+0.00002, +0.00084] | +0.00086 [+0.00006, +0.00174] | 6/16 |
| pp_z + oppq_s | −0.00093 [−0.00191, +0.00008] | −0.00189 [−0.00392, +0.00019] | 11/16 |
| pp_promo + pp_z + PP1 + oppq_s | −0.00073 [−0.00187, +0.00042] | −0.00136 [−0.00374, +0.00101] | 10/16 |
Static PP1 membership hurts (the base model already prices it via pp share). The *trend* is the useful part, consistently helpful but CI still includes 0. **Don't promote**; pp_z + oppq_s is the frozen forward candidate C-PP1 above.

## Limitations
- Starter identity is retrospective; Dabble rows may have been captured before confirmation (leaks in the term's favor, which makes the null more convincing).
- One 17-night window, 127 games; multiple tests (14 term sets total) and no correction applied, so treat even the best as a lead.
- Not tested against Kalshi asks; ROI not computed (Dabble is a fixed-payout pick'em, so venue_implied is not an executable price per leg).
- Line slot and linemate quality not built in this slice (Matchup Engineer's F_line, an EV-TOI rank change, already exists in p2_role_nhl.py).
