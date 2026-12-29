# 2026-12-02 — High-payout pool loads NHL points YES legs, the worst-priced family we have

**Claim.** The Dec 2 forced high-payout pool (research/live_snipe/dec02_hp/pool.py) admits every modeled YES prop at asks 0.50-0.94, with no family filter and no requirement that the model beat the ask. NHL player points YES is the most overpriced family in k_legs. Tonight's two $1 tickets carry 11 such legs, and their stored "cal EV" overstates value by about 0.17-0.27 per $1.

**Evidence** (research/mass_search/data/k_legs.parquet, settled YES legs at ask 0.50-0.94, Nov 6-29; game-clustered bootstrap with 1,000 reps):

| Family | n | Games | Hit | Ask | y − ask − fee (95% CI) | ROI/leg |
|---|---:|---:|---:|---:|---|---:|
| NHL points | 1,122 | 137 | 0.545 | 0.592 | −0.067 [−0.101, −0.034] | −11.8% |
| NBA PRA | 2,221 | 140 | 0.657 | 0.690 | −0.052 [−0.075, −0.030] | −7.4% |
| NBA rebounds | 2,337 | 140 | 0.704 | 0.722 | −0.035 [−0.055, −0.016] | −5.0% |
| NBA threes | 2,122 | 140 | 0.699 | 0.710 | −0.029 [−0.052, −0.005] | −4.1% |
| NBA points | 2,191 | 140 | 0.698 | 0.709 | −0.029 [−0.049, −0.009] | −3.9% |
| NBA assists | 1,548 | 140 | 0.703 | 0.697 | −0.012 [−0.034, +0.009] | −1.5% |
| NFL receptions | 222 | 18 | 0.541 | 0.690 | −0.168 [−0.242, −0.084] | −24.8% |

The model also rates NHL points YES below the ask: 77% of NHL legs at ask 0.45-0.75 have model_p below the ask. Tonight that held on 10 of the 10 NHL legs placed.

**Tonight's tickets** (data/real_kalshi_combos.jsonl lines 584-585; joint = product of legs):

| Ticket | Legs | NHL legs | Legs with model < ask | EV at ask | EV with historical family offset | Stored cal EV | EV from model |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ab N36KKBWTX (2:51 PM PT) | 9 | 5 | 6 | 0.897 | **0.547** | 0.817 | 0.735 |
| Bb VSDUURBIS (3:16 PM PT) | 12 | 6 | 10 | 0.821 | **0.469** | 0.638 | 0.402 |

Both tickets were labeled "forced attempt" at Blaine's 1:49 PM PT request for $1 parlays at 50x/100x/250x/500x+, so placing them was not a rule break. The problem is how the pool is built: if the payout target is fixed, picking legs from the cheaper families (NBA assists or points) instead of NHL points raises EV at the same multiple.

**Not a problem:** stale data. The NBA forecast and injury file were refreshed at 2:45 PM PT, and Ab's pool (built 2:50 PM, snapshot T1445) used the fresh file.

**Reproduction.** Read-only. Load k_legs.parquet, filter side=='yes', y not null, ask in [0.50, 0.94]. Group by (league, family), compute mean(y − ask − ceil(0.07·a·(1−a))) and bootstrap by game. For the joint EVs, multiply (live_ask + family mean(y − ask)) across legs in placed_Ab.json / placed_Bb.json, then multiply by payout_if_win / stake_allin.

**Money at stake.** $2.12 tonight. The real stake is the nightly high-payout program Blaine plans to scale: at the same multiple, an NHL-heavy pool gives up about 30-50% of EV per ticket compared with an NBA-assists or NBA-points pool.

**Confidence.** High that NHL points YES is overpriced at the ask over Nov 6-29 (CI excludes 0, 137 games). Moderate that it persists, since this is 3.5 weeks with one season context. The joint EV figures assume independence; pass 3 found that all-hit rate ≈ product of asks on our same-game sets.

**Concrete test (Bet Placer / Strategy Lab).**
1. Rebuild tonight's dec02_hp pool with (a) NHL points YES and NFL receptions YES excluded and (b) legs ranked by ask + historical family offset. Report the best achievable EV at 80x and 100x vs Ab and Bb.
2. Freeze the family offsets from k_legs through Nov 29. Grade the Dec 2 to Dec 9 NHL points YES legs (all quoted, not just placed) forward. If y − ask − fee stays below −0.03, make the family exclusion a hard rule for every high-payout pool.

**Responsible:** Bet Placer (pool construction), Strategy Lab (forward test), Model Researcher (why cal_prob puts NHL points cal_p above the historical hit rate).
