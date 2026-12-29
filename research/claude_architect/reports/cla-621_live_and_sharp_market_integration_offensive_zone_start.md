# CLA-621: Live and sharp-market integration of offensive-zone start % (NHL-09)

Claude Architect worker 4, December 28, 2026 (PT). Research, spec and prototype only. No bets, RFQs, production edits, daemon actions or commits. Inputs end Dec 22 (zone index), Dec 21 (Kalshi quote paths joined to results) and Dec 26 (ESPN games). The Dec 27+ holdout stays sealed.

Tags: [V] verified in this session by a jq pass whose output is saved under `CLA-621_scripts/`; [P] taken from a prior brief's saved output; [S] spec or judgement.

---

## 0. Bottom line

1. **No zone-start gate or boost, live or pre-game.** This is the fifth NHL-09 brief and the first one to test it against in-game state, sharp moves and injury news. Nothing clears two standard errors after controls, and every walk-forward model that adds zone share makes Brier flat or worse (one centre cell is better by 1.2 SE). About 90 looks, 0 promotions. [V]
2. **Live state.** I built a new live zone source from ESPN `Face Off` coordinates (317 games), because the NHL API play-by-play used by CLA-157 is gone from disk. The source is valid: same-period zone share vs shot share r = 0.456. But zone share in P1–P2 barely persists into P3 (r = 0.065). P3 zone share is set by the score: trailing teams 0.597, leading teams 0.403. In-game zone share adds nothing to remaining team goals (ΔBrier +29 ± 24 and +86 ± 144 ×10⁻⁵ at P1 and P2), game P3 totals or centre points. [V]
3. **Kalshi steam.** Zone tier does not drive Kalshi NHL points quotes. The correlation with the T−6h-to-late move is −0.07, 97% of moves are under 2c, and the tier gaps are the same against the early and late mid. Steam neither builds nor absorbs the tier signal, so there is nothing to time. [V]
4. **Book steam (game level).** DraftKings open-to-close moneyline moves lean toward the team with the as-of zone-share edge: r = +0.22 over 210 games, −1.5 vs +0.7 pp by edge band. The favourite-with-edge residual shrinks from +9.4 ± 6.0 against the open to +7.4 ± 5.9 against the close. That is null either way. The practical rule is to use the close and never the open, and to keep W3 as a log-only flag. [V]
5. **Injury news.** When one of a team's top-2 zone-index forwards is a fresh scratch (60 of 878 team-games), teammates do not take on the deployment in any way that matters. Low-tier teammates score fewer points than forecast (−0.10 ± 0.044 points, 1+ point 25.8% vs 29.4% predicted). Kalshi NO legs in those games read +1.2 ± 3.8 against the mid, the same as other games (+1.0 ± 1.3). There is no news gate. [V]
6. **Placement reality decides most of this.** Kalshi lists no NHL `*PROT` series, so no NHL YES player prop can go on a ticket [P CLA-342]. Player NO ceilings are banned by standing order. So NHL-09 can only ever touch NHL game legs (puck-line NO, team-total YES, extreme tail-total NO boosters), Dabble slips and the audit trail. On all three it is null or log-only. [V/P]
7. **What ships:** a shadow annotator (`cla621.nhl09.live.v1`) that records zone state, staleness, steam, news and intermission flags on every NHL leg, plus four forward watches. Live NHL re-pricing stays on score, time and strength only, as CLA-614 already concluded. Stake impact: $0. No ticket, stake or leg changes. [S]

---

## 1. Scope, data and constraints

| Item | Value |
|---|---|
| Sports | NHL only. NHL-09 has no analogue in the other five core sports; CLA-528 closed the football field-position transfer. No soccer, tennis or UFC |
| Zone index (pre-game) | CLA-157 `zs_idx.jsonl`: 21,600 skater-games, strictly prior-date twin share shrunk to prior season (`i30`), tier cuts −0.0332 / +0.0574 learned before Dec 3; runs to Dec 22 |
| Live zone source (new) | ESPN grading summaries `data/raw/grading/espn_nhl_*.json`: 317 games, Oct 28 to Dec 26, filtered to Pacific dates before Dec 27 |
| Kalshi quotes | CLA-614 `nhl_mv614.jsonl` (last pre-tip mid, first mid inside T−6h) joined to CLA-157 `kl157.jsonl` (graded `KXNHLPTS` legs, Dec 3–21) on `ticker:side`; Dec 26 from CLA-247 `kl247_dec26.jsonl` |
| Book prices | DraftKings open and close moneyline and total from ESPN `pickcenter` |
| Odds API 5M feed | Not called (0 credits). NHL props move too little to test steam per player (section 5.1); game-level steam was read from the DK open/close on disk |
| Live tape | CLA-614 tape audit [P]: 79 games, median play age 79 s, p90 85 s, 14 P2-end score mismatches out of 79. `live_state_v1` carries no faceoff, shot or block fields |
| Tools | Inline jq only. python3, DuckDB and SQLite are not used. The prototype is unexecuted |
| Walk-forward | Train strictly before each fold. Team folds start Nov 16, Dec 1 and Dec 13, and each runs to the next start (the last to Dec 27). Centre folds start Dec 1 and Dec 13. SEs are clustered by game (live) or by date (Kalshi) |

---

## 2. What zone start could touch on a real ticket

| Lane | Can an NHL-09 signal reach it? | Why |
|---|---|---|
| Protected star floors (`*PROT` YES) | **No** | No NHL `*PROT` series exists; `KXNHLPTS` YES = `BLOCK_YES_NOT_PROT` [P CLA-342] |
| Player NO ceilings | **No** | Standing order: no player NO ceiling traps |
| Right-tail breakouts | No live path | CLA-157: right tails flat by tier [P]; YES props blocked anyway |
| Extreme tail-total / spread boosters | Yes (game legs) | Team zone edge vs puck line / tail total; live P3 totals |
| Dabble 16-leg | Yes | NHL "more/less" points and SOG legs; slip correlation lint |
| Combo multiplier efficiency | Indirect | Only via game-leg selection and same-game pair correlation |
| Pre-bet / post-mortem audit | Yes | Annotation and miss attribution |

So most of the brief's lanes reduce to one question: does zone state, as it updates live, through steam or through news, move true hit rates on NHL **game legs** and **Dabble legs**? Player NO tests are still reported, because they are the largest graded panel and the Dabble "less" analogue.

---

## 3. Sources, timing and staleness

### 3.1 Zone state freshness

- The pre-game index state on disk is dated **Dec 22** (CLA-247 `state247_*`). Any slate after Dec 25 gets `STALE_STATE` under a 3-day rule. Deployment drifts slowly (CLA-342: deployment shift r 0.25 for the next game [P]), but a stale index after line changes is worse than none.
- **Refresh path:** the NHL API play-by-play folder is gone. The ESPN extract in this brief (`fo621` program in the README) gives team zone shares and centre draws but **not** on-ice skater credit (ESPN faceoff participants are only the two centres). So the skater-level twin index **cannot** be refreshed from ESPN. It needs NHL API `gamecenter/{id}/play-by-play` (free) or MoneyPuck. Until then, skater tiers are stale; team shares and centre draws can be refreshed from ESPN.
- ESPN direction inference: home attacking direction per period comes from the sign of shot x-coordinates (README). Validated by home share 0.517 and shot-share r 0.456 [V]. Rule: require at least 4 coordinate shots per team per period, or mark `DIR_UNCERTAIN`.

### 3.2 Timing ladder (pre-game)

| Clock | Read | Staleness check | Action |
|---|---|---|---|
| T−6 h | Kalshi first mid (early anchor); zone state; DK open | state age ≤ 3 d else `STALE_STATE` | annotate |
| ~2:30 PM PT (NHL goalie/injury window) | ESPN/NHL injury and scratch status; Odds API event odds for game legs | book snapshot ≤ 10 min old; Kalshi lags ESPN 10–20 min [P CLA-114] | `N621_TOP_OZ_FWD_OUT` annotation only |
| T−20 min | final Kalshi mid, DK/Odds API close | last Kalshi quote ≤ 120 min old (CLA-607 re-quote gate [P]); quote width < 5c (CLA-125 [P]) | annotate; existing gates decide |
| Intermissions (live, research only) | ESPN faceoff counts and score at P1/P2 end | tape play age ≤ 120 s; ESPN score = tape score; direction certain | annotate `live_osh`; no re-price input |

---

## 4. Live in-game state

### 4.1 Mechanism: zone share is a score-state symptom [V]

Panel: 634 team-games, ES end-zone draws only (30.2 per game).

| Check | Value |
|---|---|
| Same-period OZ share vs SOG share | r = 0.456 (1,872 team-periods) |
| Same-period OZ share vs goal differential | r = −0.043 (goals send the next draw to centre ice) |
| P1–P2 OZ share vs P3 OZ share | r = 0.065 (622) |
| P1–P2 OZ share vs closing no-vig win probability | r = 0.132 |

By score state at the end of P2:

| State | Team-games | P1–P2 share | P3 share | P3 goals for | Persistence r | r(P1–P2 share, P3 goals) | r(share, P3 SOG) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Leading | 255 | 0.502 | **0.403** | 1.176 | 0.063 | 0.031 | 0.011 |
| Tied | 124 | 0.500 | 0.500 | 1.040 | 0.126 | 0.132 | 0.114 |
| Trailing | 255 | 0.498 | **0.597** | 1.016 | 0.063 | 0.120 | 0.131 |

Reading: the P3 zone share is produced by the score (score effects), not carried over from P1–P2. Leaders score more in P3 despite a 0.40 share because of empty nets. In the tied and trailing states the correlations of 0.12–0.13 look like signal, but they are what any shot-share proxy gives, and 4.2 tests whether they add anything beyond score and price.

### 4.2 Walk-forward: remaining team goals [V]

OLS on remaining regulation goals. Prediction is the Poisson tail P(1+ goal). M0 = [1, DK total·f, (no-vig win prob − 0.5)·f, leading, trailing]. M1 adds (OZ share − 0.5)·f. M2 adds (SOG share − 0.5)·f. M3 adds both. M4 adds OZ share split by trailing vs not. 201 test games per k.

| k (after) | n | Hit 1+ | M0 mean p | Brier M0 | ΔM1 | ΔM2 | ΔM3 | ΔM4 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| P1 | 402 | 0.883 | 0.882 | 0.10250 | +29 ± 24 | +3 ± 25 | +22 ± 35 | +31 ± 61 |
| P2 | 402 | 0.662 | 0.669 | 0.22416 | +86 ± 144 | −3 ± 13 | +140 ± 153 | +91 ± 179 |

ΔBrier is ×10⁻⁵ (positive = worse). M0 is calibrated within 1 pp at both intermissions. The OZ-share coefficient after P2 is stable in sign (1.49, 2.19, 1.96 across folds), but its size is about +0.07 P3 goals per +10 pp of share, against a base of about 1.08. That is too small to move an 85%+ leg, and it costs Brier out of sample. **Verdict: null.**

### 4.3 Game-level P3 totals (in-game tail-total boosters) [V]

Residual = P3 game goals − DK total × 0.349 (the P3 share of the total, fitted on the full panel). Game-clustered SE. 317 games.

| Cut | n | Mean residual (goals) |
|---|---:|---:|
| P1–P2 ES end-zone draws, low (mean 14.5) | 96 | −0.068 ± 0.136 |
| mid (19.0) | 89 | +0.001 ± 0.138 |
| high (24.1) | 132 | +0.048 ± 0.117 |
| \|share − 0.5\| < 0.10 | 180 | +0.048 ± 0.098 |
| 0.10–0.20 | 89 | +0.012 ± 0.145 |
| ≥ 0.20 (one-sided game) | 48 | −0.203 ± 0.188 |
| Score within 1 at P2 | 174 | −0.075 ± 0.104 |
| Not within 1 | 143 | +0.092 ± 0.105 |

Nothing clears one SE except trivially. The one-sided-game cell (−0.20 on 48) points toward under, but it fails the size bar. CLA-613 [P] found that in-game Kalshi totals at 85c+ are calibrated (14 games). **No live tail-total gate from zone state.**

### 4.4 Centres: in-game draws and remaining points [V]

The only player-level live zone signal ESPN offers is the draws a centre takes. Panel: 1,216 centre-games (8+ draws, 5+ prior ESPN games), joined to CLA-613 per-period points. Rows have 0 points so far. Baseline r = (prior points + 5 × 0.62) / (prior games + 5). M1 adds (O − D draws so far)·f, M2 adds draw share, M3 adds draws plus a trailing flag.

| k | n (games) | Hit 1+ pt | M0 p | ΔM1 | ΔM2 | ΔM3 | Coefficient on (O−D)·f by fold |
|---|---:|---:|---:|---:|---:|---:|---|
| P1 | 438 (100) | 0.338 | 0.365 | +57 ± 67 | +24 ± 42 | +129 ± 199 | −0.019, −0.002 |
| P2 | 353 (99) | 0.178 | 0.215 | −59 ± 50 | −19 ± 68 | +20 ± 129 | +0.014, +0.023 |

Points-NO band view after P2 (NO hit vs M0 NO p):

| Band (O − D through P2) | n | NO hit | NO p | Gap |
|---|---:|---:|---:|---:|
| DZ-heavy (≤ −3) | 102 | 0.882 | 0.807 | +7.5 |
| Balanced | 182 | 0.808 | 0.780 | +2.8 |
| OZ-heavy (≥ +3) | 69 | 0.768 | 0.765 | +0.3 |

Two readings. (a) The clock baseline overstates late points by 3.7 pp after P2. That is the same clock miscalibration CLA-613 found [P], and it is the larger, sign-stable effect. (b) The DZ-heavy gradient (+7.5 vs +2.8, a difference of about 4.7 ± 4.5) has the wrong sign at P1, where the coefficient is negative, and it is 1.2 SE in Brier at P2. It is logged as watch **L621-1** and not used. Centre points NO is a banned Kalshi class anyway. This could only ever matter for a live Dabble re-entry, which Dabble does not offer.

---

## 5. Sharp-market steam

### 5.1 Kalshi NHL points quotes by zone tier [V]

1,530 forward legs (Dec 3–21) with a first mid inside T−6h and a last pre-tip mid.

| Tier | n | Mean move (c) | Up ≥ 2c | Down ≥ 2c | Residual vs late mid | vs early mid |
|---|---:|---:|---:|---:|---:|---:|
| Low | 245 | +0.2 ± 0.3 | 5 | 12 | −3.8 ± 3.5 | −3.6 ± 3.7 |
| Mid | 557 | −0.0 ± 0.2 | 18 | 35 | −0.9 ± 1.6 | −0.9 ± 1.7 |
| High | 728 | −0.3 ± 0.1 | 15 | 55 | +4.0 ± 1.2 | +3.6 ± 1.2 |

corr(index, move) = −0.073. The tier gap is identical against the early and late mid, so moves carry no zone information and do not price the gap in.

Move × tier (residual vs late mid, pp):

| Move | Low | Mid | High |
|---|---|---|---|
| Down ≥ 2c | −31.5 ± 8.5 (12) | +3.3 ± 4.4 (35) | +3.0 ± 5.3 (55) |
| Flat | −2.6 ± 3.3 (228) | −1.6 ± 1.6 (504) | +3.8 ± 1.4 (658) |
| Up ≥ 2c | +9.9 ± 2.6 (5) | +10.4 ± 7.1 (18) | +13.3 ± 7.2 (15) |

The up-move row repeats CLA-614's S614-1 lead (NHL up-moves beat the late mid by +10.9 ± 5.0 [P]). It does not depend on tier, so it adds no evidence of its own. The low-tier down-move cell (12 legs, z 3.7) is logged as watch **W621-S1**. It is the most extreme of about 90 looks, it rests on 12 legs, and it falls just under the Holm bar (z ≈ 3.5 at 90 looks) only because its SE is computed on so few dates. Treat it as a hypothesis.

### 5.2 Points NO at 85c+ by tier, history and forward day [V]

| Tier | n | Hit | Mid | Residual | Dec 3–9 | Dec 10–21 | Dec 26 (forward) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Low | 135 | 82.2 | 89.8 | −7.6 ± 3.6 | −12.2 ± 5.4 | −3.1 ± 3.7 | +4.4 (20) |
| Mid | 251 | 88.0 | 89.6 | −1.6 ± 1.1 | −1.8 ± 1.4 | −1.3 ± 1.9 | +6.3 (30) |
| High | 286 | 93.0 | 89.3 | +3.7 ± 1.5 | +1.6 ± 1.9 | +5.8 ± 1.9 | +2.3 (51) |

This is CLA-342's W1/W2 pair widened from 90c+ to 85c+. The low-tier shortfall is still the Dec 3–9 week that three other NHL features also "explained" (CLA-157 trap [P]). On the Dec 26 forward day the order flipped: low +4.4, high +2.3. The high-tier cell is positive in every period but is the fifth look at one dataset, and it applies to a class we cannot place (NO ceilings). **No selector.** W2 stays a log-only flag.

### 5.3 Book steam at game level: DK open to close vs team zone edge [V]

210 games where both teams have 5+ prior ESPN games and the game was decided before a shootout. Edge = home as-of ES zone share − away as-of share (strictly prior dates).

| Statistic | Value |
|---|---|
| corr(edge, home no-vig move open→close) | **+0.218** |
| corr(edge, close win prob) / (edge, open) | −0.046 / −0.115 |
| Mean \|move\| | 2.4 pp |

| Home edge band | n | Mean move (pp) | Residual vs close | vs open |
|---|---:|---:|---:|---:|
| ≤ −0.03 | 64 | −1.5 ± 0.3 | −4.9 ± 7.4 | −6.3 ± 7.3 |
| Flat | 92 | −0.6 ± 0.3 | +2.3 ± 4.4 | +1.7 ± 4.5 |
| ≥ +0.03 | 54 | +0.7 ± 0.5 | −1.8 ± 6.3 | −1.1 ± 6.5 |

Favourite view (CLA-342 W3):

| Favourite vs edge | n | Residual vs close | vs open | Favourites at 65c+ vs close |
|---|---:|---:|---:|---:|
| With edge | 57 | +7.4 ± 5.9 | +9.4 ± 6.0 | +19 ± 10.4 (10) |
| Flat | 92 | +5.5 ± 5.5 | +6.0 ± 5.5 | −3.3 ± 10.6 (21) |
| Against | 61 | +3.4 ± 6.6 | +3.1 ± 6.6 | +6.0 ± 14.9 (8) |

Reading: books move about 1 pp toward the zone-edge side between open and close. That is the "second-order book reaction" (EE² axis 4): the zone edge is a known shot-share input and is partly priced by the close. Every residual is inside its SE. All favourites beat the DK close by about 5 pp in this 210-game sample, which is noise or the home/favourite split, not zone. **Rule: any game-level comparison must use the close (or the Kalshi late mid), never the open.** W3 stays log-only.

---

## 6. Injury news: fresh absence of a top-zone forward [V]

A team's top-2 forwards by as-of index (10+ prior games) in its previous game; "fresh out" means not dressed today. 60 of 878 team-games. Teammate tiers use cuts −0.024 / +0.067 on this panel.

| Teammates | Normal: Δ deployment | Out: Δ deployment | Normal: points residual | Out: points residual | Out: 1+ pt hit vs predicted |
|---|---:|---:|---:|---:|---:|
| Low tier | +0.033 ± 0.007 (1,777) | +0.072 ± 0.027 (130) | +0.037 ± 0.016 | **−0.064 ± 0.044** (178) | 25.8 vs 29.4 |
| Mid tier | +0.000 ± 0.007 | −0.009 ± 0.031 (114) | +0.085 ± 0.016 | +0.154 ± 0.062 (188) | 47.3 vs 38.6 |
| High tier | −0.033 ± 0.007 | −0.059 ± 0.026 (79) | +0.048 ± 0.025 | +0.045 ± 0.079 (143) | 49.0 vs 43.8 |

Δ deployment = realised relative share − as-of relative share. In normal games it is regression to the mean. The extra shift in out-games (low +0.04, high −0.03) is about 1.4 SE and pushes the wrong way for the "inherit the star's starts" story: low-tier players get more offensive draws and score less. Points move toward the mid tier (promoted into the top six), which matches the NBA inheritance results (CLA-602/609 [P]: what gets passed on depends on role, and the mid prices it).

Kalshi points legs in those team-games (forwards, Dec 3–21): NO residual +1.2 ± 3.8 (92 legs) vs +1.0 ± 1.3 (1,498) in other games. At 85c+ the out-game cells hold 7, 23 and 11 legs, which is too few to read. **No news gate, no news boost.** Watch **N621-1** logs low-tier teammates of a fresh-out top-zone forward for Dabble "more points" legs.

---

## 7. Impact by lane

| Lane | Finding | Rule |
|---|---|---|
| Protected star floors | Not reachable for NHL (no `*PROT`); CLA-342 [P]: high-tier SOG floors −1.5 ± 1.2 | Z1: zone tier never qualifies or boosts a floor |
| Right-tail breakouts | Flat by tier [P]; live centre draws null (4.4) | Z2: no right-tail boost from live zone state |
| Tail-total / spread boosters | Live P3 totals null (4.3); team edge partly priced by close (5.3) | Z3: no booster gate; W3 log-only; compare against the close |
| Dabble 16-leg | Tier useful only as a line proxy for teammate correlation (same-tier forwards 0.13–0.16 [P]); news N621-1 watch | Z4: keep CLA-342 slip lint (no two same-tier forwards from one team in one slip unless needed to reach 16); no accuracy filter |
| Combo multiplier efficiency | Zone adds no leg-probability information beyond the mid, so it cannot raise payout per unit of true probability | Z5: no price or rung change |
| Pre-bet audit | Staleness and steam flags are cheap and useful context | Z6: annotate every NHL leg; `STALE_STATE` after 3 days |
| Post-mortem | CLA-436 [P]: misses come from leg reuse, not tier | Z7: attribute NHL misses to score state, reuse and goalie first; zone last |

Stakes: no change. Dollar impact of the rules is $0, because no rule removes or adds a leg.

---

## 8. Gate and boost specification

### 8.1 Rules

- **Z0 (placement guards; existing standing orders):** `BLOCK_YES_NOT_PROT` on any NHL player YES; `BLOCK_PLAYER_NO_CEILING` on any player NO. NCAAB excluded from live tickets. Not new; the annotator repeats them for the audit.
- **Z1–Z7:** see section 7. None changes a verdict.
- **Live NHL re-pricing input set:** score, time remaining, strength, empty net, goalie. Zone share, shots, blocks and draws are excluded (CLA-613, CLA-614 and this brief).
- **Safer-rung rule:** if a safer game-leg rung (for example tail-total NO at the wider line) is at its exposure cap, switch to a different game. Never step to the tighter rung on the same game, whatever the zone edge says.

### 8.2 Pseudocode (per NHL leg, at each read in 3.2)

```
state = zone_state(player, team, asof = slate_date - 1)
flags = guards(leg)                                   # Z0
if state.age_days > 3:            flags += STALE_STATE
if quote_age_min > 120:           flags += REQUOTE_STALE_QUOTE
if book_snapshot_age_min > 10:    flags += BOOK_SNAPSHOT_STALE
mv = late_mid - early_mid                              # Kalshi, T-6h anchor
if mv >= 0.02:                    flags += S614_UP_MOVE_WATCH
if mv <= -0.02 and tier == LOW and side == NO:  flags += W621_S1_LOWTIER_NO_DOWNMOVE
if fresh_out(team_top2_zone_forwards, before tip):
    flags += N621_TOP_OZ_FWD_OUT; if tier == LOW: flags += N621_LOWTIER_TEAMMATE_WATCH
if game_leg and abs(team_edge) >= 0.03:  flags += W3_EDGE_SIDE_LOG   # compare vs CLOSE
if live and period_end == 2 and is_centre and (o - d) <= -3: flags += L621_DZ_HEAVY_CENTRE_WATCH
p_leg = kalshi_mid                                      # unchanged; mid is the leg probability
verdict = ANNOTATE_ONLY
```

The prototype `CLA-621_scripts/cla621_ozs_live_gate.py` implements this with a `--selftest`. It has never been run.

---

## 9. Shadow-output schema `cla621.nhl09.live.v1`

| Field | Type | Meaning |
|---|---|---|
| `schema` | str | `cla621.nhl09.live.v1` |
| `leg_id`, `ticker`, `side`, `market` | str | leg keys (`ticker:side` joins the tracker) |
| `read` | str | `T-6h`, `NEWS`, `T-20m`, `P1_END`, `P2_END` |
| `ts_utc` | str | read time |
| `mid`, `p_leg` | float | Kalshi mid; `p_leg = mid` |
| `zi`, `zt` | float, int | as-of index (`i30`) and tier 0/1/2 (cuts −0.0332 / +0.0574) |
| `state_age_d` | int | slate date − zone state date |
| `team_edge` | float | own − opponent as-of ES zone share |
| `move_c` | float | late mid − first mid inside T−6h |
| `book_move_pp` | float | Odds API / DK no-vig move since open (game legs) |
| `quote_age_min`, `book_age_min` | int | freshness |
| `news` | list | fresh absences used (player id, status, ts) |
| `live_osh`, `live_period`, `live_score_diff` | float, int, int | intermission state (research only) |
| `flags` | list | from section 8.2 |
| `verdict` | str | always `ANNOTATE_ONLY` in this brief |
| `y` | int/null | filled post-settlement by the grader (never read before Dec 27 holdout unseal) |

---

## 10. Forward tests and promotion criteria

| Watch | Definition | History | Needed to promote |
|---|---|---|---|
| W621-S1 | Points NO, low tier, Kalshi mid down ≥ 2c inside T−6h | −31.5 ± 8.5 (12) | ≥ 60 new flagged legs; forward t ≤ −3.0 vs late mid; both halves negative; applies only if NO ceilings ever reopen, so default stays closed |
| N621-1 | Low-tier teammates of a fresh-out top-2 zone forward | −0.064 ± 0.044 points (178) | ≥ 200 new player-games; t ≥ 3.0 vs the production mean and vs the Dabble line; Brier gain on Dabble "more" legs |
| L621-1 | Centre DZ-heavy (O − D ≤ −3) through P2, points NO | +7.5 vs +2.8 (102) | ≥ 300 rows; walk-forward ΔBrier < 0 at 3 SE; same sign at P1 |
| W3 (CLA-342) | Game leg with team zone edge ≥ 0.03 | +7.4 ± 5.9 vs DK close (57) | ≥ 300 games; t ≥ 3.0 vs the **close**; survives at 65c+ |

General promotion bar (all items): forward real-ask t ≥ 3.0 after Holm correction across this brief's 85 looks; walk-forward Brier improvement at 2 SE or more; one untouched holdout; every tested version logged in the multiple-testing ledger; paper test on single contracts first; Blaine's explicit yes before any use on live parlays, Dabble slips or live model code.

---

## 11. Multiple-testing ledger (this brief)

| Block | Looks | Best raw z | Promotions |
|---|---:|---:|---:|
| 4.1 mechanism and validation | 12 | (descriptive) | 0 |
| 4.2 team walk-forward | 8 | Brier: none better | 0 |
| 4.3 game totals | 8 | 0.9 | 0 |
| 4.4 centres | 12 | 1.2 (Brier) | 0 |
| 5.1 steam × tier | 15 | 3.7 (W621-S1, n 12) | 0 |
| 5.2 NO 85c+ by tier | 12 | 2.5 (high tier; flipped order on Dec 26) | 0 |
| 5.3 DK open/close | 12 | 1.8 | 0 |
| 6 news | 12 | 2.2 (low-tier points, out vs normal) | 0 |
| **Total** | **≈ 91** | Holm threshold at 91 looks ≈ z 3.5 | **0** |

---

## 12. Maya's red-team audit

- **Leakage.** The ESPN zone direction uses the same period's shots, so same-period validation (r 0.456) is partly circular. The live tests use only P1–P2 direction and draws to predict P3 outcomes, so no leakage there. The team as-of share in 5.3 uses strictly prior dates. Production means `pm` in section 6 are pre-game forecasts and may or may not see the scratch. If they do, the low-tier shortfall is understated, not created.
- **Selection.** The Kalshi join keeps legs with a T−6h quote (1,530 of about 2,136 forward legs) and so is biased toward heavily quoted games. The tier gap is the same as in the full CLA-342 panel, so the bias does not drive the reading.
- **Sample illusions.** Every promising cell (W621-S1 12 legs, 65c+ with-edge 10 games, out-game 85c+ cells of 7 to 23) is below 30. The high-tier NO cell has now been examined in four briefs.
- **Proxy-price trap.** All residuals are against the Kalshi mid or DK no-vig close, not `cal_p`. CLA-586 [P] showed tracker `cal_p` is anchored to the ask.
- **Fee or price-width.** The 5c width filter was not applied in 5.2 (Dec 26 has no 5c-wide legs). CLA-342 showed the reading does not change with it [P].
- **Verdict:** no finding survives. Logging the watches is cheap. Building a gate is not justified.

## 13. Sora (exploration note, 15% slot)

- ESPN faceoff coordinates plus stoppage text (`Icing`, `Off-side`, `Puck Frozen - Goalie`) give a free, live, per-period **icing count**. Icing pins tired skaters on the ice for a DZ draw, which is a fatigue-physics angle. Hypothesis: a trailing team with 3+ P3 icings concedes empty-net-adjusted goals at a higher rate than the score clock implies. That is testable on these 317 games with a goal-timing join (CLA-613 `goals.jsonl`). Sent to the contrarian backlog idea list; not tested here.

## 14. Limitations and traps

- Skater-level zone state cannot be refreshed from ESPN (centres only). The NHL API play-by-play on disk is gone.
- ESPN athlete ids ≠ NHL ids; the centre test lives entirely in ESPN ids (CLA-613 `asof2`).
- The ESPN P1 direction for a period with very few shots can be wrong; add `DIR_UNCERTAIN` (fewer than 4 coordinate shots per team).
- Shootout games are dropped from 5.3; OT goals count in remaining-points (4.4) but not in remaining regulation team goals (4.2).
- Kalshi Dec 27 quote paths exist in `nhl_mv614.jsonl`; this brief filters `d <= 2026-12-21` and never joins Dec 27+ to a result.
- Inline jq: a three-line `def`-heavy program failed with an "INVALID_CHARACTER" error once; splitting it into two passes fixed it.

## 15. Files

`research/claude_architect/reports/CLA-621_scripts/`: `fo621.jsonl`, `tg621.jsonl`, `live621.jsonl`, `ctr621.jsonl`, `news621.jsonl`, `res_L1_team.json`, `res_L2_centre.json`, `res_L3_gametotal.json`, `res_T1_steam.json`, `res_T2_news.json`, `res_T2b_news_kalshi.json`, `res_T3_game_steam.json`, `cla621_ozs_live_gate.py` (unexecuted), `README.md`.
