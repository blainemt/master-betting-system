# CLA-109 — NBA Rebound and Assist Ceiling Risk Model After the Vučević 12-Rebound NO Busts

Claude Architect, Worker 6 · written 2026-12-26 (PT) · research, spec and prototype only. No database, daemon, production file, order, RFQ, commit or push was touched. Scope is NBA (one of the six core sports); nothing here concerns soccer, tennis, UFC or any other sport.

Evidence labels: **[V]** computed in this session from local files; **[R]** taken from an earlier report or repo note; **[U]** unverified. "Points" means percentage points. "NO ceiling leg" means a NO on "player reaches N+ rebounds / assists". "Ask" is the last NO ask before tip.

## 1. Decision

**No opportunity-based veto is promoted.** The opportunity model works, and its flags mark real risk against a naive projection. But the Kalshi ask already contains that risk: on 2,307 real rebounds and assists NO legs, flagged legs hit at or above their ask. A veto built on these flags would have removed good legs.

1. **What the model shows in box scores (28 walk-forward test dates, 3,360 player-games).** Replacing the last-20 average with *per-minute rate × ceiling minutes* improves the rebound ceiling ladder (log loss −0.0026 ± 0.0010). Against the last-20 ladder, NO legs on players with a recent minutes jump miss 3.1 ± 1.3 points more than predicted; with two or more frontcourt teammates' worth of rebounds out they miss 8.4 ± 2.1 points more (§4.4).
2. **Rebound chances, opponent miss rate and pace add nothing.** The expected rebound pool has weight −0.02 and changes log loss by +0.00001 ± 0.00005; the closing total by +0.00009 ± 0.00009. The structural "chances × share" model is no better than the box rate (§4.1). The expected pool varies by only 4% game to game, and tail games are minutes events: +7.5 minutes over the player's average, with no difference in the expected pool (§4.3). This repeats CLA-067's rejection with a different construction.
3. **Against real asks the flags fail as vetoes.** Rebounds NO legs carrying any of {stale production minutes, heavy vacancy, team minutes shortfall} hit 88.6% against an 82.9% ask (+5.7 ± 2.0, 201 legs); unflagged legs ran −1.2 ± 1.6. For assists the flagged legs sit exactly on their ask (§5.2). The market has already moved these prices, and in this sample moved them too far.
4. **What actually failed on Dec 26** (§2, §6):
   - The two legs were ordinary risks at their price. Vučević 12+ NO was offered at 0.89 and Carter Jr. 12+ NO at 0.86; the ladder puts them at 0.70–0.82 and 0.71–0.83. Both players finished on exactly 12.
   - The production model was blind. It projected Vučević for 18.6 minutes after games of 33, 31 and 26, applied a vacancy adjustment of 0.0 with four Orlando rotation players listed Out, and returned 0.934. Its available players summed to 227.8 of 240 minutes.
   - The tickets were long and concentrated: 35 and 34 legs, 22 and 21 of them rebound legs, mean leg ask 0.89, logged joint probability 2.05%. The Carter leg sat on ten tickets ($49.78 staked).
5. **Three changes are proposed; two need the owner.**

| ID | Rule | Status | Basis |
|---|---|---|---|
| H1 | For any NO ceiling leg, the probability used in a threshold is `min(model_p, cal_p, ask)` | Implement (probability honesty; no leg is lost at current settings) | Where raw `model_p` exceeded the ask by 3+ points, legs hit the ask, not the model: −6.5 ± 2.4 points (rebounds, 115 legs), −9.8 ± 4.2 (assists, 107) (§5.4) |
| H2 | Assists NO legs need ask ≥ 0.92 and used probability ≥ 0.92, mirroring BP-87 rule 3 | **Owner decision** | Assists NO is the one ceiling family BP-87 leaves open. Hit rate by ask band: 74.6% below 0.85, 87.6% at 0.85–0.92, 94.2% at 0.92+ (§5.5) |
| P2 | When production's inputs are inconsistent (flags S1–S3), replace `model_p` with the ladder for any model-probability test | Shadow | Fixes the Dec 26 blindness. Not yet shown to select better legs (§7.2) |
| S1–S8 | Opportunity and role flags, fixed thresholds | Shadow log only | §7.3. Only the assist-creator flag points in the veto direction (−5.5 ± 3.2) |

6. **Safer alternatives are defined by price band and role, not by the flags** (§8): assists NO at the 4+ and 6+ rungs on non-creators (93.6% hit, 436 legs); rebounds NO on guards at 0.92+ (95.7%, 282 legs, currently unplaceable under BP-87); and the clean class of §8.1, which hit 98.6% and 99.4% in box scores but is priced near 0.98. When a leg is at its exposure cap the builder moves to a different player and never to a tighter rung on the same player.

Rebounds NO legs below 16+ are already refused by BP-87 rule 3 (`preplacement_gate.py:3561`, working tree of 4,060 lines) [V]. That rule landed about 75 minutes after these two tickets were placed [R]. Nothing in this report asks to relax it.

## 2. The Dec 26 tickets [V]

Source: `data/real_kalshi_combos.jsonl`, placement and settlement rows.

| | `D26_80_50X` | `D26_85_50X` |
|---|---|---|
| Order | `01a2b459-…` | `01a2b45a-…` |
| Placed (PT) | 1:55 PM | 1:56 PM |
| Legs | 35 (22 rebounds, 3 assists, 4 points, 4 threes, 2 NHL points) | 34 (21 rebounds, 3 assists, 4, 4, 2) |
| Stake | $4.98 | $4.98 |
| Potential payout | $245.09 | $245.09 |
| Logged joint probability | 2.05% | 2.05% |
| Protected Picks field | false | false |
| Missed legs | Vučević 12+ rebounds NO (final 12); Carter Jr. 12+ rebounds NO (final 12) | the same two |
| Result | −$4.98 | −$4.98 |

Combined loss $9.95; combined potential payout $490.18. Every other leg on both tickets won.

| Leg | Ask | Production `model_p` | Production `cal_p` | Production minutes | Production mean ± SD | Production P(12+) |
|---|---:|---:|---:|---:|---:|---:|
| Vučević 12+ rebounds NO | 0.89 | 0.934 | 0.896 | 18.6 | 6.32 ± 3.24 | 6.6% |
| Carter Jr. 12+ rebounds NO | 0.86 | 0.864 | 0.860 | 30.7 | 7.78 ± 3.60 | 13.6% |

Production fields are from `data/predictions/nba_2026-12-26_1345.json` (built 1:45 PM PT).

**Wider exposure.** Ten Dec 26 tickets carried the Carter leg: $49.78 staked, $5,144.13 of combined potential payout. Two of them also carried Vučević. BP-87 rule 2 (one ticket per NO leg per slate) now prevents that repetition [R].

**What production knew and did not use.**

- Orlando's forecast listed Franz Wagner (34.5 projected minutes), Paolo Banchero (33.1), Goga Bitadze (23.5) and Jonathan Isaac (12.0) as Out, plus three deep-bench players.
- `vacated_adj` was 0.0 for both centres. The only vacancy notes on their rows concern three *Toronto* players listed Questionable.
- The eleven available Orlando players were projected for 227.8 minutes in total, 12.2 short of a regulation game.
- Vučević's log: 4–18 minutes off the bench through Dec 16; then 33 minutes and 11 rebounds as a starter on Dec 18, 31 and 9 on Dec 19, 26 and 7 on Dec 21. His Dec 23 game (8 rebounds [R]) is not on disk.

**Ticket shape.** The first ticket held 27 NO legs and 8 YES player props (four rebound floors, four threes); the second 27 and 7. Mean leg ask was 0.892 and 0.889, and 18 legs on each ticket were priced under 0.90.

**Compliance note.** Both tickets logged `protected_picks: false`, and none of their 8 and 7 YES player props was on a `*PROT` ticker. The logged `protection_note` says standard markets only were used because three CoS rules denied `*PROT` YES legs, "approved by CoS and Main Grok Bot at 10:53 AM PT Dec 26". That conflicts with the standing rule for this brief (Protected Picks on every Kalshi parlay, `*PROT` on every YES player prop). It did not cause these two losses, since both misses were NO legs, but it should be reconciled by the owner.

## 3. Data and method

### 3.1 Sources [V]

| Source | Use | Coverage |
|---|---|---|
| `reports/CLA-067_scripts/pg.jsonl` | Box lines with offensive / defensive rebounds, makes, attempts | 344 games, 2026-10-20 to 2026-12-25 (about 75% of games played [R]) |
| `reports/CLA-082_scripts/pg82.jsonl` | Prior-20 windows, closing spread and total, teammate vacancy | 3,965 player-games with 8+ earlier games, 35 slate dates |
| `reports/CLA-053_scripts/nba_panel_box.jsonl` | Real Kalshi legs: last pre-tip ask, production `mp` and `cp`, projected minutes, result | 2,210 rebounds NO and 1,670 assists NO legs, Dec 3–25 |
| `reports/CLA-053_scripts/fc_rows.jsonl`, `CLA-058_scripts/fcj.jsonl` | Production forecast snapshots: status and projected minutes | 214 team-games, 17 dates |
| `data/_guardian_paid_feeds/cleaning_the_glass/2026-12-26/` | Same-date cross-check only | One snapshot, 30 teams |
| `data/real_kalshi_combos.jsonl`, `data/predictions/nba_2026-12-26_1345.json` | The Dec 26 tickets | — |

True tracking data (rebound chances, potential assists) is not on disk [R: CLA-067 §2.1]. Neither paid feed carries those fields [R: CLA-093]. The model therefore uses a box-score twin of rebound chances (§9).

### 3.2 Why the vendor snapshot is not a feature

The Cleaning the Glass files are a single snapshot dated Dec 26. Joining it to earlier games would leak results. It was used once, to check the box-score twins against the vendor on the same date [V]:

| Team rate | Pearson r, 30 teams |
|---|---:|
| Offensive rebound % | 0.966 |
| Opponent offensive rebound % | 0.868 |
| Effective FG% | 0.879 |
| Opponent effective FG% | 0.914 |

The vendor's offensive-rebound rate runs about 3 points above the box rate (it counts team rebounds and drops garbage time), so levels differ while ranks agree. Team spread is small: 2.7 points of ORB% and 1.4 points of eFG% (1 SD).

### 3.3 Walk-forward design

- 35 slate dates are split into five chronological blocks of seven. Block 0 trains only. Blocks 1–4 (28 dates, Nov 11–Dec 25) are each scored by weights fit on all earlier blocks. A fifth fit on everything supplies the prototype weights and is never scored.
- Population: player-games with last-20 mean minutes ≥ 5, so low-minute promotions such as Vučević are inside the sample.
- Rungs: rebounds 4–16 and assists 4–14 in steps of 2, kept when the rung lies 2 to 9 above the player's last-20 mean. That yields 11,683 rebound rows (base rate 6.7%) and 11,802 assist rows (3.9%).
- Every feature uses games before the prediction date. One exception is flagged in §14: teammate absences come from who actually sat, which is slightly more than a pre-tip injury report knows.
- Standard errors are clustered on slate date. Roughly 60 cells are reported, so a single cell at 2 SE is not a finding.
- All computation is inline `jq` (Python and DuckDB were refused in this session). The Python prototype was written and not executed.

### 3.4 Model arms

Each arm is a four-term logistic "shape ladder" on a mean μ: `logit P(X ≥ k) = w · [1, z, z², ln(μ+1) − c]`, `z = (k − 0.5 − μ) / sqrt(μ + 1)`.

| Arm | Mean μ | Extra terms |
|---|---|---|
| `p0` | Last-20 mean | — |
| `p1` | Per-36 rate × ceiling minutes, where ceiling minutes = max(last-3 mean, last-20 mean) | Centre flag (rebounds), guard flag (assists) |
| `p1p` | as `p1` | + expected pool (rebound chances; teammate makes) |
| `p1t` | as `p1` | + closing total |
| `p1v` | as `p1` | + teammate vacancy |
| `p1a` | as `p1` | + pool, total, vacancy, promotion, blowout |
| `p2` | Rebound-chance mean: on-floor chances × the player's defensive and offensive rebound share (assists: on-floor teammate makes × assist share) | Position flag |

## 4. Results in box scores [V]

### 4.1 Arms

**Rebounds** — 11,683 rung rows, 3,360 player-games, 381 players.

| Arm | Brier | Log loss | Δ log loss vs `p1` | Δ log loss vs `p0` |
|---|---:|---:|---:|---:|
| `p0` last-20 mean | 0.05776 | 0.20940 | +0.00259 ± 0.00103 | — |
| `p1` rate × ceiling minutes | 0.05731 | 0.20681 | — | **−0.00259 ± 0.00103** |
| `p1p` + rebound pool | 0.05731 | 0.20681 | +0.00001 ± 0.00005 | −0.00259 ± 0.00102 |
| `p1t` + closing total | 0.05731 | 0.20690 | +0.00009 ± 0.00009 | −0.00250 ± 0.00105 |
| `p1v` + vacancy | 0.05729 | 0.20621 | −0.00060 ± 0.00129 | −0.00319 ± 0.00154 |
| `p1a` all context | 0.05735 | 0.20644 | −0.00036 ± 0.00135 | −0.00296 ± 0.00158 |
| `p2` rebound-chance mean | 0.05735 | 0.20724 | +0.00044 ± 0.00036 | −0.00216 ± 0.00109 |

**Assists** — 11,802 rung rows, 3,361 player-games.

| Arm | Brier | Log loss | Δ log loss vs `p0` |
|---|---:|---:|---:|
| `p0` last-20 mean | 0.03448 | 0.13090 | — |
| `p1` rate × ceiling minutes | 0.03446 | 0.13051 | −0.00039 ± 0.00073 |
| `p1p` + teammate-make pool | 0.03448 | 0.13057 | −0.00033 ± 0.00074 |
| `p1t` + closing total | 0.03447 | 0.13042 | −0.00048 ± 0.00083 |
| `p1v` + vacancy | 0.03443 | 0.13005 | −0.00084 ± 0.00150 |
| `p2` assist-pool mean | 0.03438 | 0.13062 | −0.00028 ± 0.00094 |

Reading:

- **Ceiling minutes are the one feature that helps, and only for rebounds** (z = −2.5). The gain is concentrated in the last two blocks: −0.0006, −0.0000, −0.0029, −0.0057 by block.
- **The pool and the total do nothing** for either stat. Fitted pool weights are −0.02 (rebounds) and −0.04 to +0.09 (assists) per unit.
- **Vacancy has the largest fitted weight and no stable out-of-fold gain.** The rebound weight is +0.29 to +0.51 per six vacated frontcourt rebounds, yet the block-by-block change in log loss is −0.0037, −0.0007, +0.0027, −0.0005. For assists the sign flips each block (−0.0033, +0.0057, −0.0043, +0.0009).
- **For assists nothing beats the last-20 ladder.**

### 4.2 Calibration and hit rates

NO probability buckets, out of fold. "Gap" is hit rate minus predicted.

| NO probability | Rebounds `p1`: n | predicted | hit | gap | Assists `p0`: n | predicted | hit | gap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| below 0.70 | 127 | 63.1% | 70.9% | +7.7 ± 3.6 | 0 | — | — | — |
| 0.70–0.80 | 543 | 76.4% | 77.0% | +0.6 ± 2.3 | 139 | 78.2% | 74.8% | −3.4 ± 3.6 |
| 0.80–0.85 | 990 | 82.8% | 81.7% | −1.0 ± 1.2 | 624 | 82.8% | 81.6% | −1.3 ± 1.6 |
| 0.85–0.90 | 1,341 | 87.7% | 87.0% | −0.7 ± 0.9 | 947 | 87.6% | 88.1% | +0.5 ± 1.1 |
| 0.90–0.95 | 2,097 | 92.8% | 92.4% | −0.4 ± 0.6 | 1,619 | 92.7% | 92.5% | −0.3 ± 0.7 |
| 0.95–0.98 | 2,566 | 96.7% | 96.8% | +0.1 ± 0.3 | 1,856 | 96.7% | 97.4% | +0.6 ± 0.3 |
| 0.98+ | 4,019 | 99.1% | 99.4% | +0.3 ± 0.2 | 6,617 | 99.5% | 99.6% | +0.1 ± 0.1 |

Both ladders are calibrated from 0.80 up. The rebound ladder over-corrects in its most pessimistic bucket.

Hit rate of NO legs at or above a model threshold:

| Threshold | Rebounds `p1`: n | hit | Assists `p0`: n | hit |
|---|---:|---:|---:|---:|
| ≥ 0.85 | 10,023 | 95.6% | 11,039 | 97.2% |
| ≥ 0.90 | 8,682 | 97.0% | 10,092 | 98.0% |
| ≥ 0.95 | 6,585 | 98.4% | 8,473 | 99.1% |
| ≥ 0.98 | 4,019 | 99.4% | 6,617 | 99.6% |

These are synthetic rungs, not priced legs. Most of the 0.95+ rows are rungs Kalshi does not list or prices at 0.98–0.99.

### 4.3 What a tail game is made of

Player-games split by whether the stat finished 5+ rebounds (4+ assists) above the player's last-20 mean:

| | Rebound tail (162) | Other (3,766) | Assist tail (126) | Other (3,802) |
|---|---:|---:|---:|---:|
| Minutes minus last-20 mean | **+7.5** | +0.3 | **+5.0** | +0.5 |
| Minutes minus ceiling minutes | +5.0 | −1.4 | +2.8 | −1.2 |
| *Expected* pool vs league (rebounds; makes) | −0.0 | +0.1 | +0.7 | +0.0 |
| *Realized* pool minus expected | +1.4 | −1.7 | +1.8 | −0.2 |
| Vacated frontcourt rebounds / assists | 4.7 | 3.3 | 4.4 | 3.6 |
| Promoted to starter tonight | 15% | 6% | 7% | 6% |
| Overtime | 6% | 3% | 3% | 4% |

- A rebound tail game is a minutes event. The player logs 7.5 more minutes than his average, and 5 more than his recent ceiling.
- The pool matters only after the fact: tail games see about 3 more available rebounds than other games, but the pre-game expectation is identical. Expected total rebound pool: mean 87.8, SD 3.7. Realized: SD 8.4.
- The expected pool runs 1.6 rebounds high on average (87.8 against 86.2 realized). The ladders absorb a constant offset, so this does not affect the arm comparison.

### 4.4 Flags against the naive ladder

NO legs with `p0` ≤ 0.25, i.e. legs a last-20 model would call 75%+. "Miss vs `p0`" is hit rate minus what the last-20 ladder predicted.

| Flag (pre-game) | Rebounds: n | NO hit | `p0` said | Miss vs `p0` | Assists: n | NO hit | `p0` said | Miss vs `p0` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 11,683 | 93.3% | 93.6% | −0.3 ± 0.3 | 11,799 | 96.1% | 96.1% | 0.0 ± 0.2 |
| Ceiling minutes ≥ 6 over mean | 894 | 90.9% | 94.0% | **−3.1 ± 1.3** | 864 | 95.7% | 96.8% | −1.1 ± 0.9 |
| Ceiling minutes 3–6 over mean | 1,949 | 91.9% | 93.6% | −1.7 ± 0.7 | 1,991 | 95.7% | 96.3% | −0.6 ± 0.4 |
| Vacancy ≥ 1 unit | 2,935 | 91.7% | 93.7% | −2.0 ± 0.8 | 5,129 | 95.1% | 96.2% | **−1.1 ± 0.3** |
| Vacancy ≥ 2 units | 447 | 85.5% | 93.8% | **−8.4 ± 2.1** | 1,527 | 94.4% | 96.4% | −2.0 ± 0.8 |
| Centre and vacancy ≥ 1 (assists: guard) | 401 | 85.0% | 92.6% | **−7.5 ± 2.3** | 2,408 | 94.3% | 95.6% | −1.3 ± 0.6 |
| Started last game, start share ≤ 0.3 | 650 | 91.7% | 94.1% | −2.4 ± 1.1 | 653 | 96.0% | 96.7% | −0.7 ± 0.8 |
| Expected pool high (+1 unit) | 1,250 | 93.1% | 93.7% | −0.6 ± 0.9 | 1,681 | 95.2% | 95.8% | −0.6 ± 0.4 |
| Closing total ≥ 235 | 818 | 93.5% | 93.7% | −0.1 ± 1.0 | 828 | 95.2% | 95.8% | −0.7 ± 0.8 |
| Any of minutes ≥ 6, vacancy ≥ 1, promotion | 3,781 | 91.9% | 93.8% | −1.9 ± 0.7 | 5,736 | 95.2% | 96.2% | −1.0 ± 0.3 |
| None of those | 7,902 | 94.0% | 93.5% | +0.5 ± 0.3 | 6,063 | 96.9% | 95.9% | +1.0 ± 0.2 |
| Clean class (§8.1) | 1,329 | **98.6%** | 98.0% | +0.7 ± 0.4 | 1,245 | **99.4%** | 99.0% | +0.4 ± 0.3 |

One vacancy unit is 6 frontcourt rebounds (rebounds) or 4 assists (assists) of absent rotation teammates.

So the flags are real. A projection that ignores a role change or a gutted frontcourt is overconfident by 2 to 8 points on rebound ceilings. That is precisely the fault in the production number for Vučević. The `p1v` arm is calibrated inside the worst cell (vacancy ≥ 2: predicted 87.1%, hit 85.5%).

### 4.5 Two bigs from one team

The Dec 26 tickets lost on two Orlando centres in the same game. For every team-game with two or more forwards or centres in the sample, I took each player's tightest ceiling rung and counted joint busts.

| Pairs | P(first busts) | P(second busts) | Both, observed | Both, if independent |
|---|---:|---:|---:|---:|
| All (3,741) | 17.4% | 17.3% | 2.9% | 3.0% |
| Vacancy ≥ 1 (850) | 24.7% | 23.3% | 5.3% | 5.8% |
| Vacancy < 1 (2,891) | 15.3% | 15.5% | 2.1% | 2.4% |

Teammates' rebound ceilings are not positively dependent; they compete for the same boards. The double bust was two separate one-in-six events. The data do not support a "one big per team" correlation rule. What vacancy does is raise both marginals together (24% against 15%).

### 4.6 Minutes budget and stale minutes

Production projections are not normalised to a 240-minute team total: the non-Out players on a team sum to 276 minutes on average (14.8 players). A shortfall is therefore rare and informative. Realized minus projected minutes, last pre-tip forecast, 1,881 player-games on 17 dates:

| Team shortfall (240 − available projected minutes) | Team-games | Players (projection ≥ 10): n | Realized − projected | Share +8 or more | Bench bigs: n | Realized − projected | Share +8 or more |
|---|---:|---:|---:|---:|---:|---:|---:|
| below 4 | 188 | 1,603 | −0.3 | 5% | 498 | −0.0 | 9% |
| 4 to 10 | 6 | 47 | +3.7 | 21% | 16 | +5.2 | 31% |
| 10 to 18 | 3 | 24 | +1.9 | 8% | 9 | +2.8 | 22% |
| 18 or more | 17 | 121 | +2.9 | 20% | 43 | +4.4 | 30% |

| Last-3 minutes above the projection by | n | Realized − projected | Share +8 or more |
|---|---:|---:|---:|
| under 4 | 1,659 | −0.1 | 6% |
| 4 to 8 | 143 | +1.2 | 13% |
| 8 or more | 28 | +2.8 | 25% |

Both signals predict minutes overshoot. Orlando on Dec 26 was in the "10 to 18" row (shortfall 12.2), and Vučević's last three games were 11.4 minutes above his projection.

## 5. Real Kalshi legs [V]

2,307 NO legs joined to an out-of-fold row: 1,339 rebounds and 968 assists, 15 slate dates, Dec 3–25. A leg joins when its game is on disk, the player has 8+ earlier games and the rung is 2 to 9 above his last-20 mean (59% of the panel).

### 5.1 Overall

| | Rebounds NO | Assists NO |
|---|---:|---:|
| Legs | 1,339 | 968 |
| Hit rate | 86.0% | 86.6% |
| Mean ask | 86.2% | 88.1% |
| Hit − ask | −0.2 ± 1.3 | −1.5 ± 1.1 |
| Brier: ask | 0.114 | 0.109 |
| Brier: production `cp` | 0.113 | 0.109 |
| Brier: production raw `mp` | 0.115 | 0.111 |
| Brier: `p0` ladder | 0.118 | 0.113 |
| Brier: `p1` ladder | 0.117 | 0.113 |
| Brier: `p1v` ladder | 0.119 | 0.114 |

No ladder beats the ask. Inside the 0.85+ band the gap is wider for rebounds (ask 0.078, `p1v` 0.083) and small for assists (0.079 against 0.081).

### 5.2 The flags against the ask

"Stale minutes" = ceiling minutes at least 6 above the production projection. "Budget" = team shortfall ≥ 4.

| Flag | Rebounds: n | hit | ask | hit − ask | Assists: n | hit | ask | hit − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Stale minutes ≥ 6 | 41 | 90.2% | 83.3% | +6.9 ± 4.2 | 20 | 100% | 90.7% | +9.4 ± 1.4 |
| Ceiling minutes ≥ 6 over own mean | 139 | 84.2% | 84.9% | −0.7 ± 4.4 | 89 | 86.5% | 87.1% | −0.6 ± 2.8 |
| Vacancy ≥ 1 | 319 | 86.2% | 84.6% | +1.6 ± 2.5 | 430 | 85.3% | 86.3% | −0.9 ± 1.7 |
| Vacancy ≥ 2 | 44 | 86.4% | 81.5% | +4.9 ± 2.8 | 147 | 83.7% | 84.5% | −0.9 ± 3.4 |
| Budget shortfall ≥ 4 | 160 | 86.3% | 82.2% | +4.1 ± 2.6 | 112 | 84.8% | 85.8% | −1.0 ± 2.9 |
| Promotion | 84 | 83.3% | 86.2% | −2.8 ± 4.2 | 50 | 86.0% | 89.3% | −3.3 ± 4.5 |
| Expected pool high | 97 | 86.6% | 84.4% | +2.2 ± 2.5 | 145 | 85.5% | 86.9% | −1.4 ± 3.4 |
| Closing total ≥ 235 | 74 | 83.8% | 87.8% | −4.0 ± 2.4 | 63 | 88.9% | 86.9% | +2.0 ± 5.2 |
| **Any of stale ≥ 6, vacancy ≥ 2, budget ≥ 4** | 201 | 88.6% | 82.9% | **+5.7 ± 2.0** | 216 | 85.6% | 85.6% | 0.0 ± 2.4 |
| None of those | 1,138 | 85.6% | 86.8% | −1.2 ± 1.6 | 752 | 86.8% | 88.8% | −1.9 ± 1.2 |

Inside the 0.85–0.92 ask band, with the wider flag set (stale ≥ 6, vacancy ≥ 1, budget ≥ 4, promotion): flagged rebounds legs hit 93.4% against 88.3% (+5.1 ± 1.5, 151 legs); unflagged legs hit 86.0% against 87.9% (−2.0 ± 1.5, 292). Assists: 90.1% against 88.4% flagged (151), 85.3% against 88.0% unflagged (163).

Reading:

- The asks on flagged legs are lower (82.9% against 86.8%), so the market sees the same role changes.
- Flagged legs then hit above that lower ask. In no row do flagged legs miss their ask by 2 SE.
- This is the same result CLA-082 and CLA-058 reached with different flag definitions [R]. It is now the result for a third construction.
- I do not read the +5.7 as an edge. It is one season, 12 dates, and one of about 60 cells. It is evidence *against* a veto, which is all that is claimed.

### 5.3 The ladder against the ask

| Ladder NO probability vs ask | Rebounds: n | hit | ask | ladder | hit − ask | Assists: n | hit | ask | ladder | hit − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 5+ points below ("overpriced") | 262 | 87.4% | 89.2% | 80.1% | −1.8 ± 2.5 | 243 | 88.1% | 90.3% | 81.2% | −2.3 ± 1.4 |
| 3–5 below | 158 | 90.5% | 90.1% | 86.2% | +0.4 ± 2.5 | 121 | 93.4% | 92.0% | 88.1% | +1.4 ± 1.8 |
| within 3 | 533 | 90.4% | 88.5% | 88.3% | +1.9 ± 1.7 | 394 | 88.8% | 89.9% | 89.7% | −1.1 ± 2.1 |
| 3+ above ("underpriced") | 386 | 77.2% | 79.5% | 87.4% | −2.3 ± 2.2 | 210 | 76.7% | 79.7% | 87.5% | −3.0 ± 3.0 |

- Where the ladder is *more* confident than the ask, the ask is right and the ladder is wrong by 10 points. Never use the ladder to argue a leg is safer than its price.
- Where the ladder is *less* confident, the truth sits near the ask (−1.8 and −2.3), not near the ladder (−7 points away).
- CLA-093 reported −5.3 ± 2.1 for its overpriced cell on the same 1,339 rebounds legs [R]. With vacancy in the ladder that cell shrinks to −1.8 ± 2.5. Among legs with ask ≥ 0.90 and ladder below 0.85 it reverses: 97.1% hit against a 92.2% ask (+4.9 ± 1.7, 70 legs). The overpriced cell is arm-dependent; it stays in shadow.

### 5.4 Production raw `model_p`

| Cell | Stat | n | hit | ask | `mp` | hit − `mp` | hit − ask |
|---|---|---:|---:|---:|---:|---:|---:|
| `mp` ≥ ask + 0.03, flagged | Rebounds | 115 | 77.4% | 74.8% | 83.9% | **−6.5 ± 2.4** | +2.6 ± 2.2 |
| `mp` ≥ ask + 0.03, unflagged | Rebounds | 94 | 76.6% | 76.6% | 82.8% | −6.2 ± 6.4 | 0.0 ± 6.2 |
| `mp` ≥ ask + 0.03, flagged | Assists | 107 | 75.7% | 76.0% | 85.5% | **−9.8 ± 4.2** | −0.3 ± 3.8 |
| `mp` below ask + 0.03 | Rebounds | 1,130 | 87.7% | 88.2% | 84.5% | +3.2 | −0.5 |
| `mp` below ask + 0.03 | Assists | 846 | 87.8% | 89.8% | 86.0% | +1.8 | −2.0 |

(The last two rows pool the flagged and unflagged cells; no clustered error was computed for the pooled rows.)

When the raw model is 3+ points more confident than the price, the price is right. The flag adds nothing to that statement for rebounds: flagged and unflagged cells miss the model by the same 6 points. The Vučević leg was such a leg (0.934 against 0.89). This is the support for rule H1.

Across the whole joined sample the raw model is *under*-confident in the lock band (hit − `mp` is +2 to +6 points at ask ≥ 0.92), so H1 only ever lowers a probability in the cells where the model overshoots.

### 5.5 Where NO ceiling legs are actually reliable

By ask band:

| Ask band | Rebounds: n | hit | ask | hit − ask | Assists: n | hit | ask | hit − ask |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| below 0.85 | 483 | 76.8% | 77.1% | −0.3 ± 2.8 | 272 | 74.6% | 77.6% | −3.0 ± 3.0 |
| 0.85–0.92 | 443 | 88.5% | 88.0% | +0.4 ± 1.0 | 314 | 87.6% | 88.2% | −0.7 ± 1.8 |
| 0.92 and up | 413 | 94.2% | 95.0% | −0.8 ± 1.5 | 382 | 94.2% | 95.4% | −1.1 ± 0.9 |
| 0.95 and up | 227 | 95.6% | 96.6% | −1.0 ± 1.1 | 237 | 96.2% | 96.8% | −0.6 ± 1.5 |

By role and rung:

| Cell | n | hit | ask | hit − ask |
|---|---:|---:|---:|---:|
| Rebounds, guards, ask ≥ 0.92 | 282 | 95.7% | 95.2% | +0.5 ± 1.2 |
| Rebounds, forwards and centres, ask ≥ 0.92 | 131 | 90.8% | 94.4% | −3.6 ± 3.9 |
| Rebounds, rung 10+, ask ≥ 0.85 | 187 | 89.8% | 88.5% | +1.3 ± 2.4 |
| Assists, rungs 4+ and 6+, ask ≥ 0.85 | 436 | 93.6% | 92.8% | +0.8 ± 1.3 |
| Assists, rung 8+, ask ≥ 0.85 | 173 | 89.0% | 91.9% | −2.9 ± 2.3 |
| Assists, rung 10+ and up, ask ≥ 0.85 | 87 | 83.9% | 89.4% | **−5.5 ± 3.2** |
| Assists, player's last-20 mean ≥ 6, ask ≥ 0.85 | 71 | 84.5% | 89.4% | −4.9 ± 2.5 |
| Assists, player's last-20 mean < 6, ask ≥ 0.85 | 625 | 92.0% | 92.5% | −0.5 ± 1.0 |
| Assists, guards, ask ≥ 0.92 | 174 | 94.8% | 95.1% | −0.3 ± 1.0 |
| Assists, forwards, ask ≥ 0.92 | 141 | 95.0% | 95.4% | −0.4 ± 1.9 |
| Assists, centres, ask ≥ 0.92 | 67 | 91.0% | 96.0% | −5.0 ± 3.7 |

- The price band sets the hit rate. Nothing else in this report moves a leg's true probability by as much as moving from the 0.85–0.92 band to 0.92+.
- The only cells leaning in the veto direction are assists ceilings on primary creators (rung 10+ or a last-20 mean of 6+) and on centres. Neither clears 2 SE by much, and they overlap. They are logged as shadow flags S5 and S6.

## 6. The Dec 26 legs under the ladder [V]

Features through each player's last game on disk (Dec 21). All-data weights.

| | Vučević | Carter Jr. |
|---|---:|---:|
| Last-20 mean rebounds | 4.10 | 8.85 |
| Rebounds per 36 | 10.77 | 10.26 |
| Last-20 mean minutes | 13.7 | 31.1 |
| Last-3 minutes | 30.0 (33, 31, 26) | 27.3 (21, 35, 26) |
| Ceiling minutes | 30.0 | 31.1 |
| Ladder mean (rate × ceiling minutes) | 8.98 | 8.85 |
| 12+ games in window | 0 of 20 | 1 of 20 |
| P(12+), `p0` | 1.0% | 16.4% |
| P(12+), `p1` | **17.9%** | 17.1% |
| P(12+), `p1` at production's 18.6 minutes | 3.4% | — |
| P(12+), `p1v`, vacancy 0 / 2 / 3 units | 15.5% / 24.7% / 30.5% | 14.9% / 23.8% / 29.5% |
| P(14+), `p1` | 8.6% | 8.2% |
| P(16+), `p1` | 3.8% | 3.5% |
| Ask on the 12+ NO | 0.89 | 0.86 |
| Production `model_p` | 0.934 | 0.864 |

- Orlando's vacancy that night was at least 1.7 units from Wagner (6.8 rebounds a game, out since Dec 16) and Bitadze (5.9, out since Dec 21) alone. Banchero and Isaac were newly Out; their own means were not computed here, so the vacancy lies between 1.7 and the cap of 3.
- Ladder NO probability: Vučević 0.70–0.82, Carter Jr. 0.71–0.83.
- Joint chance of both reaching 12, treating them as independent (§4.5): about 3% on `p1`, 5–9% on `p1v`.
- Production's 6.6% for Vučević is what any model returns at 18.6 minutes (the ladder gives 3.4% there). The minutes were wrong, not the rebound model.
- The opponent was a modest help: Toronto's effective FG% is 51.9% against a league 53.9% (Cleaning the Glass, Dec 26), about two extra missed shots a game. That moves a centre's expected rebounds by 2–3%. Doubling his minutes moves it by 100%.
- Would the ladder have been right to refuse? On history, not clearly. Legs it marks 5+ points overpriced hit within 2 points of their ask (§5.3). The honest statement is that this leg was an 11–18% bust risk on the price and on `p1` (up to 30% if the vacancy term is taken at face value), on a ticket where 18 legs were priced under 0.90.

## 7. Rules

### 7.1 H1 — cap the probability at the price (implement)

```
p_used = min(model_p, cal_p, side_ask)        # NO ceiling legs: KXNBAREB, KXNBAAST (and *PROT twins)
```

- Applies wherever a NO ceiling leg is tested against a floor or enters a joint probability.
- Production's `cal_p` already tracks the ask (within 3 points on 1,331 of 1,339 legs [R]), so this formalises current behaviour and closes the one gap: a rule keyed on raw `model_p` alone.
- Under BP-87 rule 3, which needs ask ≥ 0.92 and `model_p` ≥ 0.92, H1 refuses no additional leg. Its value is for assists and for any future rung-relative rule.

### 7.2 H2 and P2 — proposals

**H2, assists NO floor (owner decision).** `KXNBAAST` NO legs pass only with side ask ≥ 0.92 and `p_used` ≥ 0.92.

- This is a hit-probability rule, not a pricing claim. Assists NO legs sit 1 to 3 points under their ask in every band; the 0.92+ band hits 94.2%, the 0.85–0.92 band 87.6%.
- Cost: 39% of joined assists NO legs clear the floor (382 of 968). The Dec 26 tickets carried assists NO legs at 0.90–0.93; about half would be refused.
- On a 35-leg ticket, swapping one 87.6% leg for a 94.2% leg multiplies the ticket's chance of surviving by 1.075 and its payout by about 0.92. Leg supply and multiple fall; survival rises. That matches the standing priority on true hit probability.

**P2, model-blind substitution (shadow).** When any of S1, S2 at level 2, or S3 fires, production's `model_p` for that player is treated as unreliable. Any rule that needs a model probability independent of the price uses the ladder `q = 1 − p1v` instead, and refuses when `q` is under its floor.

- Dec 26: S1 (30.0 − 18.6 = 11.4 ≥ 6), S2 and S3 (shortfall 12.2) all fire for Vučević; `q` is 0.70–0.82; refused under any floor of 0.85 or more.
- Evidence it selects better legs: none yet. Rebounds legs with ask ≥ 0.90 and `q` < 0.85 hit 97.1% (70 legs). Assists legs in the same cell hit 88.7% against a 91.9% ask (−3.2 ± 4.2, 62 legs). It is a consistency control. It ships as a logged verdict.

### 7.3 Shadow flags (log only, thresholds fixed today)

| Flag | Definition | Box-score evidence (vs naive ladder) | Real-leg evidence (hit − ask) |
|---|---|---|---|
| S1 `CEIL_STALE_MIN` | ceiling minutes − production projected minutes ≥ 6 | −3.1 ± 1.3 (rebounds, own-mean version) | +6.9 ± 4.2 (41); assists +9.4 ± 1.4 (20) |
| S2 `CEIL_VAC1` / `CEIL_VAC2` | vacancy ≥ 1 / ≥ 2 units | −2.0 ± 0.8 / −8.4 ± 2.1; assists −1.1 ± 0.3 / −2.0 ± 0.8 | +1.6 ± 2.5 / +4.9 ± 2.8; assists −0.9 / −0.9 |
| S3 `CEIL_BUDGET` | 240 − Σ projected minutes of non-Out teammates ≥ 4 | bench bigs +4 to +5 minutes over projection | +4.1 ± 2.6 (160); assists −1.0 ± 2.9 (112) |
| S4 `CEIL_PROMO` | started last game and start share ≤ 0.3 | −2.4 ± 1.1 | −2.8 ± 4.2 (84); assists −3.3 ± 4.5 (50) |
| S5 `AST_CREATOR` | assists NO at rung ≥ 10, or last-20 mean assists ≥ 6 | — | −5.5 ± 3.2 (87); −4.9 ± 2.5 (71) |
| S6 `AST_C` | assists NO on a centre | — | −5.0 ± 3.7 (67, ask ≥ 0.92) |
| S7 `REB_FC` | rebounds NO on a forward or centre | centre + vacancy −7.5 ± 2.3 | −3.6 ± 3.9 (131, ask ≥ 0.92) |
| S8 `LADDER_OVER5` | `q` ≤ ask − 0.05 | — | −1.8 ± 2.5 (262); assists −2.3 ± 1.4 (243) |
| `MP_OVER_ASK` | `model_p` − ask ≥ 0.03 | — | truth = ask (§5.4); handled by H1 |

The veto the brief asked for is S1 ∨ S2 ∨ S3 ∨ S4 on a NO ceiling leg ("elevated opportunity"). Its definition is fixed and implementable. **It is not switched on**, because §5.2 shows the legs it would remove hit their ask or better.

### 7.4 Rejected

| Idea | Why |
|---|---|
| Rebound-chance pool, opponent miss rate | Weight ≈ 0; Δ log loss +0.00001 ± 0.00005; expected pool SD 4%; no real-leg effect (+2.2 ± 2.5) |
| Pace / closing total | Δ log loss +0.00009 ± 0.00009 (rebounds), −0.00009 ± 0.0004 (assists); real legs −4.0 ± 2.4 and +2.0 ± 5.2, opposite signs |
| Teammate-make pool for assists | Weight −0.04 to +0.09; Δ log loss +0.00007 ± 0.00012 |
| "One big per team" correlation cap | Joint busts 2.9% against 3.0% under independence |
| Using the ladder to upgrade a leg above its ask | Ladder wrong by 10 points in that direction |
| Cleaning the Glass or Basketball Index fields as historical features | Single snapshot; leak |

## 8. Safer alternatives

### 8.1 Classes, ranked by realized NO hit rate

| Class | Definition | Hit rate | Sample | Placeable today? |
|---|---|---:|---|---|
| Clean ceiling | No S1–S4 at half thresholds (ceiling minutes within 3 of own mean and within 4 of projection, vacancy < 0.5, no promotion, no budget shortfall), cushion `z ≥ 2` on the ladder mean, last-10 minutes SD < 5 | 98.6% rebounds, 99.4% assists | 1,329 and 1,245 box rungs; 14 real legs, all hit, mean ask 0.98 | Assists yes; rebounds only at 16+ |
| Guard rebounds, ask ≥ 0.92 | Position G | 95.7% | 282 real legs, 15 dates | **No** (BP-87 rule 3 needs rung 16+) |
| Assists, non-creator, low rung | Rung 4+ or 6+, last-20 mean < 6, ask ≥ 0.85 | 93.6% | 436 real legs | Yes (0.92+ only under H2) |
| Assists, guards and forwards, ask ≥ 0.92 | — | 94.9% | 315 real legs | Yes |
| Rebounds, any, ask ≥ 0.92 | — | 94.2% | 413 real legs | Only at 16+ |

Avoid as replacements: assists ceilings on primary creators (S5) and on centres (S6); rebounds ceilings on forwards and centres in the lock band (S7); any leg whose raw `model_p` exceeds its ask by 3+ points.

The clean class pays about 2% a leg. It is a survival tool for long tickets, not a multiplier source.

### 8.2 Switching rule

```
on refuse(leg) or exposure_cap_reached(leg):       # cap = MAX_TICKETS_PER_NO_LEG_SLATE (1)
    never propose another rung on leg.player        # no tighter rung, no looser rung
    candidates = NO ceiling legs on OTHER players not already on this ticket
    keep ask >= 0.92 and p_used >= 0.92
    drop S5, S6, S7 and MP_OVER_ASK
    rank by min(p_used, q_ladder) descending, then ask descending
    take the first; if none, shorten the ticket by one leg
```

"If none, shorten the ticket" applies to Kalshi combos. A Dabble slip is always exactly 16 legs, so there the builder takes the best remaining candidate from any of the six core sports instead of shortening.

### 8.3 Illustration: Dec 25, lock-band legs in the panel [V]

| Leg | Ask | Ladder NO | Flags | Final |
|---|---:|---:|---|---|
| Yaxel Lendeborg 12+ rebounds NO | 0.93 | 0.950 | none | 7 |
| Stephen Curry 8+ rebounds NO | 0.96 | 0.935 | none | 3 |
| Shai Gilgeous-Alexander 8+ rebounds NO | 0.94 | 0.905 | none | 4 |
| Brandin Podziemski 8+ assists NO | 0.94 | 0.941 | none | 3 |
| Gui Santos 6+ assists NO | 0.96 | 0.949 | none | 3 |
| Charles Bassey 4+ assists NO | 0.95 | 0.901 | none | 0 |
| Kris Dunn 6+ rebounds NO | 0.92 | 0.778 | vacancy 2 | 1 |
| Jamal Murray 8+ rebounds NO | 0.93 | 0.852 | vacancy 2 | 3 |
| Ayo Dosunmu 8+ rebounds NO | 0.92 | 0.856 | vacancy 2, budget | 7 |
| Jaden McDaniels 8+ assists NO | 0.93 | 0.848 | vacancy 2.4, budget | 3 |
| Rudy Gobert 6+ assists NO | 0.97 | 0.907 | vacancy 2.4, budget, centre | 5 |

All eleven hit, flagged and clean alike (23 lock-band legs that day). One slate proves nothing; it shows what the log rows look like and that flagged legs are not obviously worse.

## 9. Feature definitions

All from games strictly before the slate date. Window = the player's previous 20 games played (minimum 8).

| Feature | Definition |
|---|---|
| `mu0` | Window mean of the stat |
| `r36` | Window stat total ÷ window minutes × 36 |
| `pmin`, `l3` | Window mean minutes; mean of the last 3 |
| `mhi` (ceiling minutes) | `max(l3, pmin)` |
| `mur` | `r36 × mhi / 36` |
| `pos_flag` | 1 for ESPN position C (rebounds) or G (assists) |
| `vac` | Rebounds: Σ over absent F/C teammates with baseline minutes ≥ 15 of (last-20 mean rebounds × freshness) ÷ 6, clipped 0–3. Assists: Σ over all absent teammates of mean assists × freshness ÷ 4. Freshness = 1 − min(games missed, 20) / 20 |
| `promo` | Started the previous game and window start share ≤ 0.3 |
| `stale_gap` | `mhi −` production `projected_minutes` |
| `budget_gap` | 240 − Σ production `projected_minutes` over teammates whose status is not Out or Suspension, last pre-tip forecast, one row per player |
| Rebound chances (twin) | Team-game defensive chances `dch` = own defensive rebounds + opponent offensive rebounds; offensive chances `och` = own offensive + opponent defensive. On-floor chances for a player = `min × 5 / team minutes × chances` |
| Rebound shares | `DRB% = (Σ dreb + 0.14 × 30) / (Σ on-floor dch + 30)`; `ORB% = (Σ oreb + 0.06 × 30) / (Σ on-floor och + 30)` |
| Expected pool | `dch_tonight = team as-of mean dch + opponent as-of mean och − league as-of mean`; `och` symmetric. Both teams need 5+ earlier games |
| `much` (rejected arm) | `(mhi / 48) × (DRB% × dch_tonight + ORB% × och_tonight)` |
| Assist share and pool (rejected arm) | `AST% = (Σ ast + 3) / (Σ on-floor team makes − Σ own makes + 20)`; pool = team as-of mean makes + opponent as-of mean makes allowed − league mean |
| `poolx`, `totx`, `blow` (rejected) | (expected total pool − 2 × league) ÷ 4; (closing total − 225) ÷ 10; max(\|spread\| − 6, 0) ÷ 5 |
| Ladder | `P(X ≥ k) = sigmoid(w · [1, z, z², ln(μ+1) − c, pos_flag, vac])`, `z = (k − 0.5 − μ) / sqrt(μ + 1)`, `c` = 1.8 rebounds, 1.5 assists |

All-data weights, order `[1, z, z², ln(μ+1) − c, pos_flag, vac]`:

| Stat | Arm | Weights |
|---|---|---|
| Rebounds | `p0` (μ = `mu0`) | −0.315, −1.312, −0.007, −0.414 |
| Rebounds | `p1` (μ = `mur`) | −0.736, −1.168, −0.065, −0.602, 0.485 |
| Rebounds | `p1v` | −0.951, −1.113, −0.080, −0.569, 0.483, 0.290 |
| Assists | `p0` | −0.211, −1.439, −0.034, −0.041 |
| Assists | `p1` | −0.536, −1.272, −0.091, −0.029, 0.027 |
| Assists | `p1v` | −0.929, −1.195, −0.110, 0.033, 0.013, 0.349 |

## 10. Pseudocode and prototype

Prototype: `research/claude_architect/reports/CLA-109_scripts/cla109_ceiling_risk.py` (standard library only; **not executed**; `--selftest` checks the four Vučević values in §6 and the shadow verdict).

```
for leg in candidate NO ceiling legs (rebounds, assists):
    f = features(stat, last-20 stat window, last-20 minutes window, position,
                 vacancy from tonight's Out list, started_last, start_share)
    if f is None: log "no_features"; continue            # fewer than 8 earlier games

    q        = 1 - p_reach(stat, rung, f, "p1v")          # ladder NO probability
    p_used   = min(model_p, cal_p, ask)                   # H1
    flags    = S1..S8, MP_OVER_ASK                        # fixed thresholds, section 7.3
    blind    = S1 or S2-level-2 or S3

    verdict  = WOULD_PASS
    if ask < 0.92 or p_used < 0.92:        verdict = WOULD_REFUSE("below_floor")          # H2 for assists
    if blind and q < 0.92:                 verdict = WOULD_REFUSE("model_blind_ladder")   # P2
    write shadow row (section 11)

    # live behaviour today is unchanged: BP-87 decides rebounds; assists pass as before
```

Integration points, for a later ticket and not edited here: the vacancy and minutes inputs are already in `data/predictions/nba_*.json` (`injury_status`, `projected_minutes`); the last-20 windows come from the box files the forecast already reads. The shadow writer should run after the forecast build and before ticket assembly, reading the same candidate list the builder sees.

## 11. Shadow-output schema

One JSONL row per candidate NO ceiling leg per build, appended to `research/claude_architect/shadow/cla109_ceiling_risk_YYYY-MM-DD.jsonl` (new directory; nothing reads it).

| Field | Type | Meaning |
|---|---|---|
| `schema` | string | `cla109.ceiling_risk.v1` |
| `logged_at`, `slate_date` | string | ISO time (PT) of the build; slate date |
| `ticker`, `player`, `team`, `stat`, `rung`, `side` | — | Leg identity; `side` is always `no` |
| `ask`, `bid` | number | NO side, at build time |
| `model_p`, `cal_p` | number | Production values as read |
| `prod_minutes`, `team_avail_minutes` | number | Production projection; Σ over non-Out teammates |
| `mu0`, `r36`, `pmin`, `l3`, `mhi`, `mur`, `vac`, `promo`, `pos_flag` | number | §9 |
| `q0`, `q1`, `q_ladder` | number | NO probability under `p0`, `p1`, `p1v` |
| `p_used` | number | `min(model_p, cal_p, ask)` |
| `flags` | string[] | Any of `CEIL_STALE_MIN`, `CEIL_VAC1`, `CEIL_VAC2`, `CEIL_BUDGET`, `CEIL_PROMO`, `AST_CREATOR`, `AST_C`, `REB_FC`, `LADDER_OVER5`, `MP_OVER_ASK` |
| `model_blind` | bool | S1 or `CEIL_VAC2` or S3 |
| `shadow_action`, `reasons` | string, string[] | `WOULD_PASS` / `WOULD_REFUSE` and why |
| `placed` | bool | Whether the live builder used the leg |
| `result`, `final_stat`, `final_minutes` | filled at grading | `hit` / `miss` / `void`; box values |

Grading joins on `ticker`. A row is frozen once written; corrections append a new row with the same `ticker` and a later `logged_at`.

## 12. Promotion criteria

Dec 3–25 is the discovery sample. Only legs logged after Dec 26 count.

| Item | Promote to live when all hold | Retire when |
|---|---|---|
| S1–S4 as a veto (elevated opportunity) | (1) ≥ 600 flagged real legs on ≥ 30 slate dates; (2) hit − ask ≤ −3.0 points with the date-clustered upper 95% bound below 0; (3) same sign in the 0.85–0.92 and 0.92+ bands; (4) unflagged legs in the same bands at hit − ask ≥ −1.0; (5) no single date supplies over 20% of flagged misses | After 600 flagged legs, hit − ask ≥ 0 |
| S5 `AST_CREATOR`, S6 `AST_C` | (1) ≥ 250 flagged legs on ≥ 30 dates at ask ≥ 0.85; (2) hit − ask ≤ −4.0 with the upper 95% bound below 0; (3) holds with S5 and S6 scored on non-overlapping legs | After 250 legs, hit − ask ≥ −1.0 |
| S7 `REB_FC` | Informational while BP-87 rule 3 stands; input to any owner review of the 16+ rung | — |
| S8 `LADDER_OVER5` | As S1–S4, and the effect must hold under both the CLA-093 arm and `p1v` | After 600 legs, hit − ask ≥ −1.0 under either arm |
| P2 model-blind substitution | (1) ≥ 300 blind legs; (2) ladder calibration on them within 3 points (\|hit − q\| ≤ 3.0); (3) refused legs hit no better than passed legs in the same ask band | Refused legs out-hit passed legs by 2+ points after 300 |
| H2 assists floor | Owner decision. Monitor after adoption: assists NO at ask ≥ 0.92 should hit about 94%. If the first 300 graded legs hit below 91.5% (2 binomial SE under 94.2%), raise the floor to 0.94 | — |
| Ladder as a replacement for production `model_p` on ceilings | Brier at or below production `cp` on ≥ 1,500 forward real legs. Today it loses (0.119 against 0.113 rebounds; 0.114 against 0.109 assists) | — |

Sizing note: at a 0.89 hit rate the binomial SE on 600 legs is 1.3 points; the date-clustered errors in §5 run 1.0 to 1.5 times the binomial value, so 600 legs resolve a 3-point gap at roughly 1.6–2.3 SE. With about 13 flagged rebounds legs and 14 flagged assists legs per slate date in the panel, that is 40–50 slate dates.

Shadow logging stakes $0 and changes no ticket.

## 13. Standing rules

- **Six core sports.** NBA only here. No other sport is used or recommended.
- **Protected Picks.** Every Kalshi parlay keeps Protected Picks enabled, and `*PROT` stays mandatory on every YES player prop. Nothing here changes that. NO ceiling legs are not YES props; BP-87 treats `*PROT` twins as the same series [V]. The two Dec 26 tickets logged `protected_picks: false` and carried 8 and 7 unprotected YES player props under a same-day approval note (§2); the owner should reconcile that note with the standing rule.
- **Dabble.** Slips are always exactly 16 legs. The switching rule replaces a leg and never shortens a Dabble slip (§8.2). The ladder was not tested on Dabble lines; for Dabble "Less" rebound and assist legs the flags are logged only.
- **Exposure caps.** A capped leg is replaced by a different player, never by a tighter rung on the same player (§8.2).
- **Objective.** Rules are judged on hit rate and calibration. H2 lowers the multiple to raise survival. No rule here is justified by quote EV.
- **Dollars.** Tickets $4.98 each; $9.95 lost on the two; $49.78 exposed to the Carter leg across ten tickets.

## 14. Limitations

- One season. 35 slate dates in box scores, 15 with real legs, 344 of about 457 games on disk. Slate dates jump from Nov 17 to Dec 1.
- About 60 cells were inspected. Individual cells near 2 SE are not findings; the report's conclusions rest on the direction of whole tables.
- Teammate absences are taken from who actually sat, not from the pre-tip injury report. A late scratch is therefore known to the model and unknown to a real pre-tip build. This favours the vacancy feature, which still showed no stable out-of-fold gain.
- Rebound chances are a box-score twin. True tracked chances, contested rebounds and potential assists were not available and remain untested.
- The ask is the last pre-tip quote from the tracker, not a fill price inside a combo.
- 41% of panel legs did not join (game not on disk, fewer than 8 earlier games, or rung outside the modelled range). Low rungs on high-mean players are the main exclusion.
- The Dec 23 and Dec 26 Orlando box scores are not on disk; §6 uses features through Dec 21 and the settlement rows for the finals.
- Closing totals come from ESPN's pick-centre field and were not audited against a book [R].
- The production budget shortfall was positive on only 26 team-games; its rows in §4.6 are small.
- The Python prototype has never run. Every number in this report came from inline `jq`.
- The gate was read at 4,060 lines in the working tree; other agents edit it during the day [R].

## 15. Files

| Path | Content |
|---|---|
| `research/claude_architect/reports/CLA-109_scripts/f109.jsonl` | 3,965 player-games with rebound-chance and assist-pool features |
| `…/oof109.jsonl` | Fold weights and 23,485 out-of-fold rung rows, seven arms, both stats |
| `…/budget.jsonl` | 214 team-game minutes budgets from production forecasts |
| `…/legs109.jsonl` | 2,307 real NO legs joined to model rows and budgets |
| `…/cla109_ceiling_risk.py` | Prototype (not executed) |
| `…/README.md` | The `jq` programs and field guide |
