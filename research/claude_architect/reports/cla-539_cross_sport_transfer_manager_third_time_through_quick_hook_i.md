# CLA-539: Cross-sport transfer of the manager third-time-through quick-hook index (catalog MLB-04)

**Worker:** Claude Architect, worker 3, December 28, 2026, Pacific Time
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. Research only: no bets, no RFQs, no production edits, no SQLite.
**Holdout:** nothing dated December 27, 2026 or later was used. NHL data ends Dec 22, NBA and NCAAB end Dec 26, NFL is cut at 2026 week 15, and NCAAF rows dated Dec 27 (UTC) are dropped.
**Method:** this runner blocks Python, so every test ran as inline `jq` over sibling extracts. All programs are in `CLA-539_scripts/README.md`.

---

## 0. Verdict

**No sport's coach-level hook tendency gives a promotable leg signal. 27 looks were tested and none was promoted. MLB-04 stays retired, and the cross-sport family is closed for pre-game selection.**

The manager quick-hook idea has two parts:

1. A coach removes a key player early, before the game state alone would force it.
2. That coach-level tendency persists, so it can be forecast before the game.

Part 1 is real in every sport, and the removal is costly for floors when it happens. Part 2 fails everywhere it can be measured. The team-level tendency is either binomial noise (NHL, NFL, NBA) or is absorbed by the spread and the team's own baseline (NCAAB).

| Sport | Analog | Removal real? | Team trait persists? | Leg effect beyond price/baseline | Status |
|---|---|---|---|---|---|
| MLB | Starter pulled before or early in the third time through | Yes. 2026 starts under 10 outs were 12.2%. Short starts are 27% of 85c+ K-floor misses. | No. Team G0 split-half r was 0.26 (CLA-447). With as-of labels, the lead dies (CLA-496). | Priced against the Kalshi mid. The ticket veto lost (2 tickets rescued, 11 broken). | **Retired** (5 earlier briefs) |
| NHL | Coach pulls the starting goalie (performance hook) | Yes. 4.2% of starts, 13.4% of "trouble" starts. Pulled starters cause 27–39% of 85%+ saves-floor misses. | **No.** Split-half r was −0.18, +0.18 and +0.03. YoY r was 0.33 and −0.02. The between-team SD equals binomial noise. | Null. Saves-floor gaps by hook tercile were −3.1 / −7.2 / +2.2 (wrong sign, not monotone). Tail totals were flat. | Closed |
| NFL | QB rested in a blowout win or benched in a blowout loss | Yes. Hook rate 13% in wins by 17+, 20% in losses by 17+, 3% in close games. | **No.** YoY r was 0.58, 0.16 and −0.16 on 10–12 teams, with about 2 blowouts per team-season. | Mirror: winning-side rest does not hurt yards floors (hooked favourites hit 92–100%). Losing-side benching does (46% hit on 60%-of-mean floors), but the spread already carries that risk. | Closed. Audit tag only. |
| NBA | Coach pulls starters in blowouts (garbage-time hook) | Yes. Starters play 203 s of Q4 in 20+ blowouts against 465 s in close games. | **No.** Split-half r was 0.05 (12 teams). CLA-117: the coach pull ratio adds nothing once the margin is known. | Null (CLA-117). Pre-game garbage history does not beat the spread. | Closed |
| NCAAB | Coach rests starters in blowouts | Yes. Starters average 24.2 min in 20+ blowouts against 27.6 in games within 10. | Weak. Split-half r was 0.20 on 59 teams. | In-sample, z 1.33 (minutes) and z 1.74 (30-minute proxy) after spread and baseline controls. **Walk-forward Brier was null** (0.1756 → 0.1753, dz −0.13, 253 test games). | Closed. NCAAB is also excluded from live tickets. |
| NCAAF | Starter QB pulled in a blowout, or benched when trailing | Yes. The top passer's share falls to 0.89 in wins by 28+, and to 0.89 at 17–27 in losses. | Not measurable. About 4.4 games per team on disk. | Not testable. Mechanism sizing only. | Spec only |

**The one implementable deliverable** is an audit tag, not a selection rule: `cla539.hook.v1`. It classifies each early removal as a performance hook (losing side) or a rest hook (winning side) for pre-bet lint and post-mortems (§7). It changes no live pick.

---

## 1. What the MLB idea is and why transfer is the right question

MLB-04 in `research/discovery/niche_micro_stats_catalog.md:100` is defined as the share of starts in which the manager removes the starter before or early in the third time through the order, after controlling for pitch count, score, baserunners and opener usage. In our formats it touches three kinds of legs:

- strikeout and outs floors (the 90%+ Protected YES lane),
- NO ceilings, which are banned on live tickets,
- Dabble pitcher props.

Five earlier MLB briefs settled the MLB case:

- CLA-031, CLA-070 and CLA-168 were design and walk-forward briefs. The team hook bundle improved outs log loss by only 0.0009–0.0013, and it was null against the Kalshi mid (Brier 0.2488 against 0.2406).
- CLA-447: the team index fails G0 (split-half r 0.26), and pitcher leash is priced.
- CLA-496: full-season team labels were look-ahead. As-of labels kill the long-leash lead, and the ticket-level veto lost 2 rescued against 11 broken.

So the open question was whether the same structure transfers to other sports. That structure is a decision-maker's removal tendency that persists beyond the game state, and a removal event that breaks floors.

**General hypothesis H539.** In each sport, a coach-level as-of index of early removal, conditional on game state, (a) persists across independent halves of the season with r ≥ 0.4, and (b) moves the hit probability of tonight's floor legs by at least 2 pp beyond the spread and the player's own baseline, walk-forward.

Both (a) and (b) are needed. (a) without (b) is a mechanism that is already priced. (b) without (a) is noise.

---

## 2. Data used (no new scraping; all sibling extracts)

| Sport | Source | Rows | Window |
|---|---|---|---|
| NHL | `CLA-110_scripts/tg.jsonl` (starter TOI, GA, SA, goalies used) + `CLA-509_scripts/nhl_g.jsonl` (as-of shot features) | 6,448 team-games | 2024-10-04 to 2026-12-22 |
| NFL | `CLA-517_scripts/nfl_asof.jsonl` (QB snap share, exit flag, as-of yards) + `CLA-073_scripts/nfl.jsonl` (score, closing spread) | 1,133 QB starts | 2023 to 2026 week 15 |
| NBA | `CLA-117_scripts/stints.jsonl` (starter Q4 seconds, final margin) | 688 team-games | Oct 20 to Dec 26, 2026 |
| NCAAB | `CLA-509_scripts/ncaab_pg.jsonl` (starter minutes) + `CLA-061_scripts/feat.jsonl` (DraftKings close, margin) | 4,091 team-games (40-min) | Nov 3 to Dec 26, 2026 |
| NCAAF | `data/raw/cfb/summary/*[0-9].json` (passing box) | 626 team-games | Oct 27 to Dec 26, 2026 |
| MLB | Cited from CLA-447/CLA-496 (`f447.jsonl`, `f496_wf.jsonl`) | 4,423 / 3,556 starts | 2026 |

**Missing data:**

- There is no coach or manager table for any sport, so "coach" means team-season. Mid-season coaching changes are not separated.
- NHL has no period-by-period goalie exit times on disk, only starter TOI.
- NFL removal is inferred from snap share.
- There are no Kalshi saves markets (CLA-509), so NHL saves legs exist only on Dabble.

---

## 3. NHL: the goalie quick hook (closest analog)

### 3.1 Definitions (exact)

- **Performance pull `pp`:** two goalies used, starter TOI < 3,300 s, and starter GA ≥ 3. An empty-net pull for an extra attacker keeps the starter's TOI above 3,300 s in almost all games: 14 games used two goalies with the starter above 3,300 s, and those are not counted.
- **Injury-type pull `inj`:** same as `pp` but GA < 3. There were 71 such starts (1.1%), excluded from the index.
- **Trouble start `tr`:** `pp`, or the starter conceded ≥ 4.
- **As-of team index:** `qh = (prior pulls + 10·lg) / (prior trouble starts + 10)`, where `lg` is the expanding league pull share among trouble starts. Prior games are same-season only.

### 3.2 League facts

| Quantity | Value |
|---|---|
| Starts | 6,448 |
| Performance pulls | 271 (4.2%) |
| Trouble starts | 2,016 (31.3%) |
| P(pulled \| trouble) | 13.4% |
| P(pulled \| starter stayed or pulled at GA 4 / 5 / 6 / 7) | 8.5% / 14.0% / 9.7% / 19.0% |

Coaches mostly leave the starter in. 739 starters stayed in after conceding 5 or more. "Quick hook" in the NHL is rare and noisy by construction.

### 3.3 Persistence (G0)

| Test | r | Teams | Mean trouble starts per team |
|---|---|---|---|
| Split-half (game-id parity), 2024-25 | −0.18 | 32 | 24.5 |
| Split-half, 2025-26 | +0.18 | 32 | 25.9 |
| Split-half, 2026-27 to Dec 22 | +0.03 | 32 | 12.6 |
| Year over year, 2024 → 2025 | +0.33 | 32 | — |
| Year over year, 2025 → 2026 YTD | −0.02 | 32 | — |

Binomial check:

- 2024: the observed between-team SD of the full-season pull rate is 0.071. Pure binomial noise at p = 0.134 with 24.5 trials gives 0.069, so the true between-team SD is about √(0.0714² − 0.0688²) ≈ **1.9 pp**.
- 2025: the observed SD (0.065) is below binomial noise (0.067), so the true SD is about 0.

**The team goalie-hook trait is indistinguishable from coin-flipping.**

### 3.4 Does the as-of index predict tonight? (teams with 20+ prior games, n = 4,528)

| Tercile | Mean `qh` | Pull rate per start | P(pull \| trouble) | Team GA \| trouble | Team GA ≥ 6 | Game total ≥ 10 | Total ≥ 9 | Starter saves ≥ 20 |
|---|---|---|---|---|---|---|---|---|
| Long leash | 0.081 | 4.05% | 13.9% (438) | 4.72 | 5.2% | 6.9% | 16.8% | 75.0% |
| Mid | 0.127 | 4.63% | 15.2% (462) | 4.84 | 6.7% | 6.7% | 17.1% | 75.8% |
| Quick | 0.189 | 4.24% | 12.7% (505) | 4.76 | 6.6% | 8.3% | 18.3% | 77.6% |

- Tonight's pull probability is flat across terciles. Quick-hook teams are no more likely to pull.
- The 10+ total gap of quick minus long is +1.4 pp, about z 1.5 (team rows, so games count twice). It has the wrong sign for the "long leash lets disasters run" story, and it is not significant.

### 3.5 Saves floors at 85%+ (CLA-509 shot-volume model) by hook tercile

The model is the CLA-509 P8 normal-approximation saves model, using rungs 20/23/26/29/32 saves and 2025+ starts.

| Tercile | Legs | Hit | Model p | Gap | Share pulled | Misses from a pull |
|---|---|---|---|---|---|---|
| Long leash | 150 | 84.7% | 87.8% | −3.1 | 6.0% | 39% |
| Mid | 150 | 80.0% | 87.2% | −7.2 | 6.7% | 27% |
| Quick | 150 | 90.7% | 88.4% | +2.2 | 6.7% | 36% |

The pulled share is the same in every tercile. The gaps are not monotone, and the quick-hook tercile does *better*, which is the wrong sign for a veto. The rungs on one goalie-game are correlated, so the effective n is about 90 per tercile. **Null.**

The real NHL floor risk is the pull itself, which is 6–7% of starts and about a third of misses, and it cannot be forecast from team history. This matches CLA-509's finding that the exit tail is the floor risk.

### 3.6 Effect bound

The true between-team SD of 0–1.9 pp in P(pull | trouble), times a 31% trouble share, gives at most about 0.6 pp of pull probability per start per SD. A pull costs about 0.7 of a saves-floor leg, so the leg effect is at most about **0.4 pp per SD**. Reaching t = 3 would need roughly (3·0.34/0.004)² ≈ **65,000 flagged legs**. That will never be reachable.

---

## 4. NFL: QB rest (winning side) and benching (losing side)

### 4.1 Definitions

- A starter is a QB with as-of mean snap share ≥ 0.80 (all 1,133 rows qualify).
- **Hook `hk`:** snap share < 0.85 and no injury-exit flag (`ex` false).
- Blowout buckets use the team-perspective final margin `mg`: won by 17+, close (−16 to +16), lost by 17+.
- Synthetic floors: passing yards ≥ 60% (or 80%) of the QB's as-of mean.

### 4.2 Mechanism by side (the mirror axis)

| Bucket | Starts | Hook rate | Mean snap share | 60% floor hit | 60% floor hit if hooked (n) | 80% floor hit |
|---|---|---|---|---|---|---|
| Won by 17+ | 185 | 13.0% | 0.915 | 93.0% | 91.7% (24) | 73.0% |
| Close | 810 | 3.0% | 0.965 | 89.0% | 58.3% (24) | 73.7% |
| Lost by 17+ | 121 | 19.8% | 0.871 | 72.7% | 45.8% (24) | 45.5% |

Favourites of 7+ points (n 197): 37.6% won by 17+, and 21.6% of those blowout wins had a hook. **Hooked favourites hit the 60% floor 20 of 20 times.** They were removed after they had already passed for the yardage.

**Mirror lesson (EE² axis 3):**

- A *rest hook* on the winning side caps ceilings. It does not break floors.
- A *performance hook* on the losing side breaks floors (46% hit). The losing-side blowout itself already cuts floors to 73%, and the spread forecasts that state.

This is the same split as in MLB, where an early hook usually follows a bad start, and in the NHL, where pulls follow goals against.

### 4.3 Persistence

The team hook share in blowouts (17+ won or 21+ lost), year over year, using teams with 2+ blowouts in both seasons:

| Pair | Teams | r |
|---|---|---|
| 2023 → 2024 | 11 | 0.58 |
| 2024 → 2025 | 10 | 0.16 |
| 2025 → 2026 | 12 | −0.16 |

There are about 2 blowouts per team-season, and coaching staffs change between seasons. **No usable team trait exists.** The NFL sample can never support a coach index on QB legs: estimating one coach's hook rate to ±3.5 pp (one SE at p ≈ 0.15) would need about 100 blowouts, which is roughly 50 seasons.

---

## 5. NBA: starters pulled in blowouts

- Starters averaged **203 s** of fourth-quarter floor time in games decided by 20+, against **465 s** in games decided by under 10 (688 team-games).
- Team blowout-minus-close Q4 seconds, split-half by game-id parity: **r 0.05** (only 12 teams had 2+ blowouts and 2+ close games in each half). The mean gap was −232 s and the SD across teams was 75 s.
- CLA-117 (cited, not re-run) found:
  - the coach pull ratio does not predict starters' Q4 minutes once the margin after three quarters is known;
  - team garbage history does not predict tonight's garbage time beyond the spread;
  - the "team trailed in garbage time in 25%+ of games" flag was −4.4 vs ask, but fell to z −0.7 under continuous controls.

The NBA analog is closed. The value is in the live game state (the live garbage flag fires late in 88 of 130 games, per CLA-117). There is none pre-game.

---

## 6. NCAAB: coaches resting starters

### 6.1 Mechanism (4,091 team-games, 40-minute games)

| Absolute closing spread | Team-games | Share ending 20+ | Mean starter minutes |
|---|---|---|---|
| 0–5 | 1,322 | 9.8% | 27.3 |
| 5–10 | 920 | 16.6% | 27.1 |
| 10–15 | 548 | 28.6% | 26.2 |
| 15–20 | 361 | 41.3% | 25.4 |
| 20+ | 940 | 75.0% | 24.5 |

Starters average 24.2 minutes in 20+ blowouts, 26.9 at 10–19 and 27.6 within 10. **The spread already carries most of the minutes loss.**

### 6.2 Persistence

The team's (blowout − close) starter minutes, split-half by game-id parity, for 59 teams with 2+ blowouts and 2+ close games in each half: **r 0.20**. The mean gap was −3.5 min and the between-team SD was 1.9 min.

### 6.3 As-of index, done right (shared-baseline trap)

The first pass measured tonight's deviation against the same close-game baseline that defined the index. That gave quick −3.6 vs long −0.9 min (z −7.2). The two quantities share the baseline's noise, so that gradient is partly mechanical.

The corrected pass (P8) builds the index from close games with an even game id, and measures the deviation against close games with an odd id. Games with spread 12+, n 314:

| Tercile | n | Index (min) | Abs spread | Starter min − independent baseline (SE) | Blowout share | Top starter ≥ 30 min | As-of rate of that |
|---|---|---|---|---|---|---|---|
| Quick | 104 | −6.28 | 25.3 | −2.98 (0.44) | 69% | 57.7% | 74.3% |
| Mid | 105 | −3.65 | 24.2 | −2.18 (0.39) | 66% | 63.8% | 78.1% |
| Long | 105 | −0.91 | 21.9 | −1.53 (0.34) | 55% | 80.0% | 85.5% |

The quick-hook teams also play in bigger spreads (25.3 vs 21.9).

OLS with team-clustered sandwich errors (157 clusters, n 314, spread 12+):

| Model | Coefficient on index | SE | z |
|---|---|---|---|
| `sm ~ 1 + abs spread + base2 + idx` | +0.127 min per index minute | 0.095 | 1.33 |
| `1[top starter ≥ 30] ~ 1 + abs spread + r30 + idx` | +0.0187 per index minute | 0.0108 | 1.74 |

The controls carry the signal: spread z −2.5 / −4.6, and baseline z +3.6 / +3.1.

**Walk-forward:** a linear-probability model of "top starter ≥ 30 min" on spread 8+ games, trained before Dec 13 (n 221) and tested Dec 13–26 (n 253, base rate 72.3%):

| Arm | Brier |
|---|---|
| Base `[1, abs spread, r30]` | 0.17559 |
| + hook index | 0.17530 |
| Paired difference | −0.0003, **z −0.13** |

**Null out of sample.** The trained coefficient is stable (0.018 trained vs 0.0187 full), but it is too small to matter against the team's own 30-minute rate and the spread.

NCAAB is also excluded from live Kalshi tickets by standing order. Any residual value would apply only to Dabble.

---

## 7. NCAAF: mechanism sizing only

Top passer's share of team pass attempts, 626 team-games (143 teams, about 4.4 games each; two Dec 27 UTC rows dropped):

| Margin bucket | Winning side: share (n), share < 0.8 | Losing side: share (n), share < 0.8 |
|---|---|---|
| 0–7 | 0.968 (115), 5.2% | 0.954 (115), 8.7% |
| 8–16 | 0.960 (72), 8.3% | 0.919 (72), 15.3% |
| 17–27 | 0.957 (73), 8.2% | 0.886 (73), 21.9% |
| 28+ | 0.894 (53), 15.1% | 0.877 (53), 30.2% |

In college, the **losing side's QB loses more share than the winning side's**, except in true routs. That is the performance hook again, the same mirror as in the NFL.

There are too few games per team to estimate any coach trait. Only 63 teams have 2+ blowouts in the window, and none have enough for a split-half. NCAAF is spec only. During bowls, opt-outs and interim coaches dominate removal (CLA-531).

---

## 8. MLB: the original (cited; 2026 is spent)

These results are not re-run, per CLA-447 and CLA-496 ("do not spend more 2026 data on it"):

| Fact | Source |
|---|---|
| Starts under 10 outs: 9.2% (2024, 2025), 12.2% (2026) | CLA-168 |
| Team hook bundle: outs log loss −0.0009 to −0.0013; Kalshi outs Brier 0.2488 vs mid 0.2406 | CLA-168 |
| 90c+ K floors: 29% of misses from starts with 18 or fewer batters faced; pitcher leash priced | CLA-447 |
| Team index G0 split-half r 0.26 | CLA-447 |
| As-of labels kill the long-leash NO-ceiling lead (Brier z +0.54 / −0.73); ticket veto 2 rescued / 11 broken | CLA-496 |
| Short-start rate persists (26% vs 11%, z ≈ 10), but K floors vs mid +1.0 ± 1.4 | CLA-517 |
| Pitch-count SD flags short starts, but K floors at 85c+ run +1.4 (priced) | CLA-532 |

Across MLB and the five sports tested here, the pattern is the same: **the removal event is predictable mostly from the player's own state and the game script, both of which the market prices, and not from the decision-maker.**

---

## 9. Why it fails everywhere

1. **Removal is triggered by the game, not chosen by the coach.** NHL pulls follow goals against. NFL and NCAAF losing-side hooks follow bad play. NBA and NCAAB rest follows the margin. MLB hooks follow pitch count and runs. The coach's discretionary share is small: the NHL between-team SD is 0–1.9 pp, and the NBA Q4 rest gap SD is 75 s.
2. **The trigger is either priced (the spread) or unforecastable (the bad start).** A coach index can only shift the discretionary share, so the leg-level bound is under 1 pp in the NHL, NFL and NBA.
3. **Removals on the winning side do not hurt floors.** The yardage, points or strikeouts are already banked when a starter is rested in a blowout win (NFL hooked favourites 20/20). Only ceilings, which are banned as NO legs, and right-tail breakouts are capped.
4. **Sample size per coach is tiny.** Blowouts per team-season: NFL about 2, NHL trouble starts about 25, NCAAB blowouts about 4 in the window. This is the same small-sample trap that killed the MLB team G0.

---

## 10. Effect on each leg type (brief priorities)

| Leg type | Effect of a hook index | Action |
|---|---|---|
| Protected `*PROT` YES star floors (NBA/NFL/NHL/MLB) | None beyond spread and own baseline. Winning-side rest does not break floors. Losing-side benching does, but it is driven by the spread. | No rule. Keep the existing spread-aware floor model. |
| Right-tail breakouts (YES ceilings) | Winning-side rest caps them (NBA 4.4 min less Q4 in 20+ blowouts; NFL 80% floor hit 73%). This is already in the spread. | No rule. Do not stack right-tail YES legs on heavy favourites (existing practice). |
| Extreme tail-total boosters (NHL NO Over 9.5, etc.) | NHL hook terciles: 10+ totals 6.9 / 6.7 / 8.3% (z ≈ 1.5, wrong direction for a long-leash story). | No filter. Keep the goalie, xG and referee filters. |
| Dabble 16-leg accuracy | NHL saves props: pulls cause about a third of 85%+ misses but cannot be forecast. NCAAB minutes: walk-forward null. | No rule. Prefer saves floors on rungs with more cushion (existing CLA-509 advice). |
| Combo multiplier efficiency | No change. | — |
| Pre-bet and post-mortem audit | **Useful.** Tag removal type to tell priced script risk from bad luck. | Adopt `cla539.hook.v1` as a shadow tag (§11). |

---

## 11. Implementable output: the `cla539.hook.v1` audit tag (shadow only)

This tag classifies realised removals after the game, and flags pre-game exposure for the audit. It changes no pick. It needs Blaine's yes before it enters any live lint.

### 11.1 Exact removal classes (per player-game, post-game)

| Sport | `REST_HOOK` (winning side) | `PERF_HOOK` (losing side or bad play) | `INJ_EXIT` | Removal definition |
|---|---|---|---|---|
| NHL goalie | n/a | starter TOI < 3,300 s, 2 goalies used, starter GA ≥ 3 | same, GA < 3 | starter TOI < 3,300 s and a second goalie used |
| NFL QB | snap share < 0.85, team margin ≥ +17, no exit flag | snap share < 0.85, margin ≤ −1, no exit flag | exit flag | snap share < 0.85 |
| NCAAF QB | top-passer share < 0.80, margin ≥ +17 | share < 0.80, margin ≤ −1 | n/a (no flag on disk) | share < 0.80 |
| NBA / NCAAB starter | minutes < (as-of mean − 6) and abs final margin ≥ 20, team ahead | same, team behind | minutes < as-of mean − 12 and abs margin < 15 | as listed |
| MLB SP | n/a | batters faced ≤ 18 and (runs ≥ 4 or pitches ≥ 85) | batters faced ≤ 18 and pitches < 60 and runs ≤ 2 | batters faced ≤ 18 |

### 11.2 Shadow output schema (one JSON line per graded leg)

```json
{
  "tag": "cla539.hook.v1",
  "slate_date": "2027-04-01",
  "sport": "NHL",
  "event_id": "2027020123",
  "ticker": "KX...",
  "side": "yes",
  "player_id": "8480045",
  "leg_class": "saves_floor|yards_floor|points_floor|k_floor|tail_total",
  "pre": {
    "abs_spread": 1.5,
    "team_hook_index": 0.127,
    "team_hook_n": 24,
    "hook_tercile": "mid",
    "pre_ts_utc": "2027-04-01T22:00:00Z"
  },
  "post": {
    "removed": true,
    "class": "PERF_HOOK|REST_HOOK|INJ_EXIT|NONE",
    "final_margin_team": -4,
    "leg_hit": false
  },
  "version": 1
}
```

The `pre.*` fields must be computed from data stamped before `pre_ts_utc`. `post.*` is filled at grading. The writer goes to `research/live_tracker/shadow/cla539_hook.jsonl` (append only; research path).

### 11.3 Prototype (Python, not executed in this runner)

```python
# cla539_hook_tag.py  (shadow-only; not wired to any placer)
def removal_class(sport, row):
    if sport == "NHL":
        if row["ng"] >= 2 and row["st_toi"] < 3300:
            return "PERF_HOOK" if row["st_ga"] >= 3 else "INJ_EXIT"
        return "NONE"
    if sport in ("NFL",):
        if row["exit_flag"]:
            return "INJ_EXIT"
        if row["snap_share"] < 0.85:
            if row["margin"] >= 17:
                return "REST_HOOK"
            if row["margin"] <= -1:
                return "PERF_HOOK"
        return "NONE"
    if sport == "NCAAF":
        if row["pass_share"] < 0.80:
            return "REST_HOOK" if row["margin"] >= 17 else ("PERF_HOOK" if row["margin"] <= -1 else "NONE")
        return "NONE"
    if sport in ("NBA", "NCAAB"):
        short = row["minutes"] < row["asof_min_mean"] - 6
        if short and abs(row["margin"]) >= 20:
            return "REST_HOOK" if row["margin"] > 0 else "PERF_HOOK"
        if row["minutes"] < row["asof_min_mean"] - 12 and abs(row["margin"]) < 15:
            return "INJ_EXIT"
        return "NONE"
    if sport == "MLB":
        if row["bf"] <= 18:
            if row["pitches"] < 60 and row["runs"] <= 2:
                return "INJ_EXIT"
            if row["runs"] >= 4 or row["pitches"] >= 85:
                return "PERF_HOOK"
        return "NONE"
    raise ValueError(sport)

def team_hook_index(prior_rows, league_rate, k=10):
    """As-of shrunk pull share among trouble starts (NHL form); prior_rows strictly before pre_ts."""
    tr = sum(r["trouble"] for r in prior_rows)
    pp = sum(r["perf_pull"] for r in prior_rows)
    return (pp + k * league_rate) / (tr + k), tr
```

### 11.4 Post-mortem use

- For each missed floor leg, record `post.class`. A `PERF_HOOK` on a leg whose `pre.abs_spread` put it on the dog side is priced script risk. A `PERF_HOOK` on a favourite is unforecastable variance. An `INJ_EXIT` is variance.
- These shares replace guessing in the loss autopsy. Do not turn them into vetoes without §12: CLA-496 showed a leg-level veto can break more tickets than it saves.

---

## 12. Test plan and promotion criteria (for any future revival)

Every gate is required. Any failure kills the revival.

| Gate | Test | Pass threshold |
|---|---|---|
| G0 persistence | Split-half (game-id parity) team or coach index, within season, in two seasons | r ≥ 0.40 in both, with between-team SD ≥ 2× binomial SD |
| G1 incremental | Team-clustered OLS/logit of the removal event on the index plus spread plus the player's own leash or minutes baseline | z ≥ 3.0 |
| G2 leg level | Walk-forward (expanding monthly folds) leg Brier against the **Kalshi mid** (not a synthetic floor) on real 85c+ legs | paired dz ≤ −3.0, and hit-minus-mid ≥ 2 pp in each fold |
| G3 ticket level | Replay inside the top-4 mid pool per slate, logging replacements (the CLA-496 rule) | rescued ≥ 2× broken, t ≥ 3.0 |
| G4 forward | Untouched holdout season (NHL/NBA/NCAAB 2027-28, NFL 2027, MLB 2027) | same sign, t ≥ 3.0 forward |
| G5 ledger | Log every tested version in the multiple-testing ledger. This brief adds 27 looks. | Bonferroni-adjusted p < 0.05 |

**Revival triggers** (anything else: do not queue):

- A real coach or manager table with mid-season changes appears, for NFL, NBA or NHL.
- Shift-level NHL exit times appear on disk (this would allow a pull hazard by period and score).
- The NCAAB index passes G0 in 2027-28 with r ≥ 0.4.

**Next steps by sport** (2027 data only):

- **NHL:** a period-level pull hazard model by score, shots against and goalie. A goalie-specific hook (some goalies are pulled more) is distinct from the coach hook and is untested here. Promote only through G0–G4 on Dabble saves props.
- **NFL:** none. Sample sizes per coach cannot pass G0.
- **NBA:** none pre-game. A live-state rest flag belongs to the live-tracker lane (CLA-117), not to pre-game selection.
- **NCAAB:** re-run P8–P10 on 2027-28 at season end. Dabble only, because NCAAB legs stay off live Kalshi tickets.
- **NCAAF:** none until two or more seasons of per-team passing boxes exist.
- **MLB:** the 2027 gates in CLA-447 §10 and CLA-496 §13 still apply.

---

## 13. Multiple-testing ledger entry

| Sport | Looks | Best |z| | Promoted |
|---|---|---|---|
| NHL | 12 (5 persistence correlations, 6 tercile outcomes, 1 saves-floor gap set) | about 1.5 (10+ totals, wrong direction) | 0 |
| NFL | 7 (3 YoY, 3 side cells, 1 favourite cell) | n/a (descriptive) | 0 |
| NCAAB | 6 (split-half, a shared-baseline tercile that was retracted, independent tercile, 2 OLS, walk-forward Brier) | 1.74 in-sample; walk-forward 0.13 | 0 |
| NBA | 1 (split-half) | — | 0 |
| NCAAF | 1 (descriptive) | — | 0 |
| **Total** | **27** | — | **0** |

---

## 14. EE² expansion notes

- **Horizontal:** every period and format was checked through the floor-leg lens. 1H and 1Q legs are untouched by removal: blowout rest falls in the second half, and NHL performance pulls presumably cluster in periods 2–3 (no period-level exit times are on disk to check this). That makes early-period player legs slightly *safer* in heavy-spread games, but they are priced by the same spread. This is not tested and is a note only.
- **Vertical:** data (no coach tables) → simulation (removal hazard) → calibration (spread absorbs it) → RFQ (no impact) → cash-out (live state, locked off) → audit (tag adopted in shadow).
- **Mirror:** rest hooks cap ceilings, and performance hooks break floors. The trailing side's backups gain volume in the NFL and NCAAF. A "backup QB yards" YES floor in a projected blowout is a mirror leg worth one future look if Kalshi lists backups (it rarely does).
- **Second-order:** books shade heavy-favourite star overs for rest risk already. The NBA and NCAAB spread gradients reproduce that. There is no sign they under-shade it.
- **Automation:** the `cla539.hook.v1` writer can append to the loss-autopsy pipeline nightly with zero Grok usage once Blaine approves it.

---

## Appendix A: NCAAB OLS helper (inline jq, team-clustered sandwich)

```
def inv: length as $n | (. as $A | [range(0;$n) | . as $i | $A[$i] + [range(0;$n) | if . == $i then 1 else 0 end]]) | reduce range(0;$n) as $c (.; . as $M | ($M[$c][$c]) as $p | ($M[$c] | map(./$p)) as $pr | [range(0;$n) | . as $r | if $r == $c then $pr else ($M[$r][$c]) as $f | [range(0;2*$n) | $M[$r][.] - $f*$pr[.]] end]) | map(.[$n:]);
def mm($A; $B): [range(0;$A|length) as $i | [range(0;$B[0]|length) as $j | [range(0;$B|length) | $A[$i][.]*$B[.][$j]] | add]];
def ols($X; $y; $cl): ($X[0]|length) as $k | [range(0;$k) as $a | [range(0;$k) as $b | [range(0;$X|length) | $X[.][$a]*$X[.][$b]] | add]] as $XtX | ($XtX|inv) as $Ai | [range(0;$k) as $a | [range(0;$X|length) | $X[.][$a]*$y[.]] | add] as $Xty | [range(0;$k) as $a | [range(0;$k) | $Ai[$a][.]*$Xty[.]] | add] as $b | [range(0;$X|length) as $i | $y[$i] - ([range(0;$k) | $X[$i][.]*$b[.]]|add)] as $e | ([range(0;$X|length) | {c:$cl[.], s:(. as $i | [range(0;$k) | $X[$i][.]*$e[$i]])}] | group_by(.c) | map(reduce .[] as $u ([range(0;$k)|0]; [range(0;$k) as $j | .[$j] + $u.s[$j]]))) as $S | [range(0;$k) as $a | [range(0;$k) as $bb | [$S[] | .[$a]*.[$bb]] | add]] as $meat | mm(mm($Ai; $meat); $Ai) as $V | {b:$b, se:[range(0;$k) | $V[.][.] | sqrt], z:[range(0;$k) | $b[.]/($V[.][.]|sqrt)], n:($X|length), clusters:($S|length)};
```
(Shown on several lines for reading. It ran as one line.)

## Appendix B: caveats

- "Coach" means team-season everywhere. No staff tables are on disk.
- NHL: pulls at GA ≥ 3 can include injuries. The 71 low-GA pulls were excluded as injury-type, but some injury pulls at GA ≥ 3 remain.
- NFL: `nfl_asof` covers QB starts that have 4+ prior games, about half of all starts. Blowout classes use the final margin, which is post-game. That is correct for the mechanism tables but cannot be used pre-game.
- NCAAB: rows are team-games, so both sides of a game appear. Clustering by team handles the repeated index, but not the within-game pairing.
- Synthetic floors (NFL 60%/80% of mean, NCAAB 30-minute top starter) are proxies, not Kalshi legs. No result here was graded against the Kalshi mid, because the coach trait failed G0 or walk-forward first.
