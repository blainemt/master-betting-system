# CLA-524 — Cross-sport transfer: pregame projected PP1 unit changes

**Worker:** Claude Architect, worker 5 · **Written:** 2026-12-28, 00:34–01:15 PT · **Catalog row:** NHL-05 (`research/discovery/niche_micro_stats_catalog.md:75`), neighbour NHL-04 (`:74`).
**Scope:** research only. No bets, RFQs, production edits, daemon actions, commits or SQLite access. Outcomes used through **2026-12-25 PT** (the last box score in the NBA extract). Every Kalshi leg row was filtered with `dt < "2026-12-27"`; the Dec 27+ holdout was not opened.
**Tools:** every number below comes from inline `jq` over JSON/JSONL/CSV files already on disk. Program outputs are saved in `research/claude_architect/reports/CLA-524_scripts/` (README lists each file). The Python in §8 is a port I wrote by hand and **did not run**.

Personas used: **Devon** built the analog features and panels. **Maya** red-teamed them (§3.1.5, §3.1.6). **Sora** wrote the exploration notes (§9).

---

## 0. Verdict

| Sport | Analog of "projected PP1 unit change" | When it is known | Does the role change carry into the next game? | Effect on leg hit rate vs price | Verdict |
|---|---|---|---|---|---|
| **NHL** (home) | Projected PP1 five vs last game's (DailyFaceoff) | Night before to morning skate | Page names 85.4% of the realised unit; last game names 81–83% (CLA-153, CLA-243) | Priced. Six earlier briefs (CLA-152/153/242/243/338/432): class offsets lose to the ask walk-forward, vetoes do no better than random drops | **Retired as a selector** (CLA-432). Not re-tested |
| **NBA** | Starting five vs last game's starters (promotion, demotion, vacancy) | Projected in the morning; official about 30 min before tip | Last game's start repeats 93.4%. A **new** starter from last game starts again only **57.9%** | Class offsets lose to the ask walk-forward (+0.52 × 10⁻³ Brier on 8,153 test legs). One cell is negative in both halves: **YES legs at 85c+ on players promoted last game hit 73.8% vs an 89.8c ask** (61 legs, 30 players, z −2.8 game-clustered). Below the multiple-testing bar | **Reject as a selector.** Two zero-dollar shadow flags (§7) |
| **NFL** | Depth-chart / snap-share role change (RB1, WR3, TE1) | Depth chart midweek; inactives 90 min before kickoff | A +25-point snap jump keeps **64%** of the gain the next week (262 cases, 2024–25) | Not tested against prices: no graded NFL Kalshi player-leg panel with snap joins on this box | Persistence only. Design in §6 |
| **NCAAB** | Starting five change (ESPN box `starter`) | Pre-tip only, often not published | Not measured here | Not tested. NCAAB is excluded from live tickets | Design only, lowest priority |
| **NCAAF** | Depth-chart change, especially QB | Midweek depth chart; QB news moves books | Not measured here | Not tested. Books move one for one on news (CLA-113 steam pass-through) | Design only |
| **MLB** | Batting-order slot change (top-of-order promotion → more plate appearances) | Lineup cards 3–4 h before first pitch | Not measurable: `research/mlb_specialist/data/box_*` are empty on this box (CLA-518) | The specialist model already uses slot and expected PA | Design only; offseason |

**Bottom line for winning legs.** The idea transfers in mechanism: a role change moves minutes, snaps or power-play time in every sport, and the move partly carries into the next game. It does not transfer as an edge. In the one non-NHL sport where it could be tested against prices (NBA), the Kalshi ask already prices the starting-lineup change, and class offsets make Brier worse out of sample. **No promotion is proposed.** Nothing changes for Protected star floors, tail-total boosters, Dabble 16-leg slips or combo construction today.

Two things are worth keeping, both shadow only:
1. **`E_PROMO_YES` shadow veto:** a YES floor at 85c+ on an NBA player who started last game but at most once in the four games before it. It is −16.0 pp vs the ask in both halves of December, but on 61 legs and 30 games. It needs forward confirmation (§10).
2. **`VAC_BENCH_NO` shadow tag:** NBA bench players' NO ceilings at 85c+ on nights a regular starter is missing ran −4.6 ± 2.5 pp (213 legs, both halves negative). This matches the existing "scratch lifts teammate floors" finding, so it adds little new. It is the NBA mirror of NHL's PP1 vacancy, which did nothing to NHL legs.

**Multiple testing:** this brief made about 60 looks (class × side × price cells, drills, walk-forward variants, the vacancy table and the NFL persistence table). The Holm threshold at α 0.05 is about |z| 3.35. The on-topic maximum is |z| 2.8 (the `E_PROMO_YES` cell). The only cell above 3.35 is off-topic (stable-night bench YES floors, +7.4 ± 2.1, z 3.5; §3.1.6) and is reported as a lead, not a result.

---

## 1. Mechanism and why it should (or shouldn't) transfer

NHL-05 claims that a pregame change to a team's first power-play unit (a player promoted onto PP1, demoted off it, or a vacancy filled) is a role change that the market prices late. A promotion should raise points and shots floors and right tails; a demotion should make ceilings safer.

The common structure across sports is **a discrete, pregame-announced change to a player's role slot that changes his expected opportunity**:

| Sport | Role slot | Opportunity it controls | Announced | Leg types touched |
|---|---|---|---|---|
| NHL | PP1 five | 5-on-4 seconds (about 60% of team PP time) | DailyFaceoff lines, morning skate | Points 1+/2+, SOG floors, PP-point tails |
| NBA | Starting five (and closing group) | Minutes (+6.7 per promotion here), usage | Projected AM; official ~30 min pre-tip | Points/rebounds/assists/threes floors and ceilings |
| NFL | Depth-chart rank (RB1, slot WR, TE1) | Snap share, routes, carries | Depth chart Tue–Thu; inactives 90 min pre-kick | Rush/receiving yards floors, receptions, anytime TD |
| NCAAB | Starting five | Minutes | Rarely before tip | As NBA (excluded from live tickets) |
| NCAAF | Depth chart, QB1 | Snaps; QB change moves the team total | Midweek, often vague | Team totals/spreads, QB/RB yards |
| MLB | Batting-order slot | Plate appearances (roughly 0.1 PA per slot per game; general baseball knowledge, not verified on this box) | Lineup cards 3–4 h before first pitch | Hits/TB floors, RBI/runs, team totals |

**Why it might not transfer (stated before testing).** Three of the six announcements (NBA starters, NFL inactives, MLB lineups) are public and arrive hours or minutes before the event. Kalshi player ladders anchor to sportsbook props (CLA-284), and books reprice on lineup news within minutes (CLA-113: steam passes through one for one; CLA-114: Kalshi lags ESPN by 10–20 minutes). Any edge would have to live either in that 10–20 minute window or in the **early-placement** case, where the bettor uses last game's role and the market uses the same information.

**Mirror (EE² axis 3).** The NHL vacancy question ("a PP1 slot opens; who gains?") maps to the NBA "regular starter missing tonight" case. The gainer is the teammate who absorbs the minutes, so the mirror test is on **teammates' ceilings**, not the absent player's floor (§3.1.4).

**Second-order book reaction (axis 4).** Books shortcut role changes by moving the player's line by a fixed amount and leaving the ladder shape alone. If anything is mispriced, it should be the **variance** of a changed player's outcome (a new starter can play 22 or 36 minutes), which shows up as both floors and ceilings missing more often than the price says. §3.1.3 finds exactly that sign pattern on small samples.

---

## 2. Data used (all read-only, all before Dec 27)

| Sport | Source | Rows | Notes |
|---|---|---|---|
| NBA box | `CLA-067_scripts/pg.jsonl` (ESPN summaries: per-player `s` starter flag, minutes, points, rebounds, assists, threes) | 344 games, Oct 20 – Dec 25; 7,578 player-games with minutes > 0 | 344 of about 457 games played; missing games make "last game" stale, so the clean sample needs the previous game within 4 days |
| NBA as-of table | built here → `CLA-524_scripts/nba_asof524.jsonl` | 7,578 | Per player-game: `s` tonight, `sl` started team's previous game, `pl` played it, `b5` starts in the team's previous 5 games, `a5` appearances in them, `m5`/`p5` minutes/points means, `nch` tonight's starters not in last game's five, `dg` days since previous team game |
| NBA legs | `CLA-504_scripts/nba_legs_rank504.jsonl` (priced Kalshi legs: ask, bid, `cp` = mid-anchored production probability, `hit`) joined on ESPN game id + player name → `CLA-524_scripts/nba_legs524.jsonl` | 10,330 of 10,685 legs (96.7%), Dec 3–25 | The 355 unjoined legs have no player name in the source file (not DNPs). All YES tickers are plain `KXNBA*` series; none are `*PROT`. CLA-303 found that the PROT mid equals the standard mid, so leg-level hit rates carry over |
| NBA vacancy | built here → `CLA-524_scripts/nba_vac524.jsonl` | team-games with ≥ 5 earlier team games | `vac` = players with ≥ 4 starts in the previous 5 team games who did not play tonight |
| NFL | `data/raw/nfl_v2/snap_counts_2024.csv`, `snap_counts_2025.csv` (regular season, RB/WR/TE) | 4,772 player-weeks with 4 consecutive earlier team weeks | Historical seasons only; no 2026 rows used |
| NHL | earlier briefs only (CLA-153, 243, 338, 432) | — | Not recomputed |
| NBA projected lineups | `data/raw/lineups/rotowire/<day>/nba.html.gz` (19 capture days, Nov 24 – Dec 26) | 1 page decoded (Dec 3) | Decoded with the CLA-243 od + jq inflater (§11). The page holds only **3 games** of starter cards, captured 7:17 PM PT (run `finished_at`), after most tips. Not usable as a pregame record without a per-game capture guard; not used in any statistic |

**Definitions used in every table** (all computed from games before tonight except where marked *lock*):

- Clean sample (`ok`): the team has 5 earlier games in the file, the previous one was ≤ 4 days ago, and the player appeared in ≥ 3 of those 5.
- *Lock* classes use tonight's official starters (known about 30 minutes before tip): `L_PROMO` = starts tonight with ≤ 1 start in the previous 5; `L_DEMO` = does not start tonight with ≥ 4 starts in the previous 5; `L_STARTER`, `L_BENCH` = the rest.
- *Early* classes use only finished games (the information an early ticket has): `E_PROMO` = started last game and ≤ 2 starts in the previous 5 (so last game was new); `E_DEMO` = played last game off the bench with ≥ 4 starts in the previous 5; `E_STARTER`, `E_BENCH` = the rest.
- Residual = hit − ask in percentage points. SE is clustered by date unless marked "game-clustered".

---

## 3. Results by sport

### 3.1 NBA

#### 3.1.1 How often roles change and how much they matter (box only)

Clean sample; output `res_nba_box.json`.

| Quantity | Value |
|---|---|
| Team-games with ≥ 1 starter change vs last game | 256 of 495 (51.7%); mean 0.69 changed slots |
| Started last game → starts tonight | 2,083 of 2,230 (**93.4%**) |
| Regular starter (≥ 4 of last 5) → starts tonight | 1,864 of 1,924 (96.9%) |
| New starter last game (`E_PROMO`) → starts again tonight | 135 of 233 (**57.9%**) |
| Demoted last game (`E_DEMO`) → starts again tonight | 4 of 29 |

| Class | n | Minutes vs 5-game mean | Points vs 5-game mean |
|---|---|---|---|
| `L_PROMO` (promoted at lineup lock) | 236 | **+6.71 ± 0.46** | **+2.66 ± 0.39** |
| `L_DEMO` (demoted at lineup lock) | 60 | −3.92 ± 0.79 | −1.55 ± 0.64 |
| `E_PROMO` (promoted last game) | 233 | +2.39 ± 0.47 | +0.90 ± 0.40 |
| `E_DEMO` (demoted last game) | 29 | −2.92 ± 1.12 | −0.97 ± 0.96 |
| Stable starter | 1,864 | −0.08 ± 0.12 | −0.03 ± 0.17 |

So the NBA analog is real and larger than the NHL one. A lineup-lock promotion is worth about 7 minutes and 2.7 points. A promotion seen only in last game is worth a third of that, because 42% of those players go back to the bench.

#### 3.1.2 Lineup-lock classes vs the ask

`res_nba_class.json`, all Kalshi NBA legs Dec 3–25. h1 = Dec 3–14, h2 = Dec 15–25.

| Class / side | Price band | n | Hit | Ask | Hit − ask | SE | Hit − cp | h1 | h2 |
|---|---|---|---|---|---|---|---|---|---|
| `L_PROMO` / NO | all | 197 | 73.6 | 78.6 | −5.0 | 4.5 | −5.7 | −7.2 | −3.0 |
| `L_PROMO` / YES | all | 101 | 80.2 | 82.5 | −2.3 | 4.9 | −1.1 | +6.0 | −11.2 |
| `L_PROMO` / NO | 85c+ | 84 | 83.3 | 90.2 | −6.8 | 6.0 | −6.8 | −3.3 | −10.0 |
| `L_PROMO` / YES | 85c+ | 39 | 79.5 | 90.7 | −11.2 | 6.3 | −9.9 | −3.2 | −22.6 |
| `L_DEMO` / NO | all | 53 | 86.8 | 85.8 | +0.9 | 5.4 | +1.7 | +0.9 | — |
| `L_DEMO` / YES | all | 19 | 63.2 | 78.4 | −15.3 | 9.5 | −15.3 | — | — |
| `L_STARTER` / NO | 85c+ | 2,174 | 90.6 | 91.1 | −0.5 | 0.6 | 0.0 | −1.7 | +0.7 |
| `L_STARTER` / YES | 85c+ | 1,148 | 90.1 | 90.1 | −0.1 | 0.7 | +0.5 | +0.1 | −0.2 |
| `L_BENCH` / NO | 85c+ | 833 | 90.5 | 91.9 | −1.4 | 1.1 | −0.9 | −2.3 | −0.3 |
| `L_BENCH` / YES | 85c+ | 166 | 88.6 | 89.9 | −1.3 | 4.1 | −0.3 | −3.3 | +1.2 |
| `UNK` (not clean) / NO | 85c+ | 466 | 89.1 | 91.6 | −2.6 | 2.3 | −1.7 | −3.1 | −1.0 |

`L_DEMO` had no legs after Dec 14, so its h2 is empty.

Reading: players promoted at lineup lock miss on **both** sides more than the price says (NO ceilings −5.0, YES floors −2.3 overall). That is the variance story in §1, not a directional edge, and no cell clears |z| 2. The YES 85c+ cell flips between halves (−3.2 / −22.6).

#### 3.1.3 Early (last-game) classes vs the ask

These are the classes an early ticket can use.

| Class / side | Price band | n | Hit | Ask | Hit − ask | SE | Hit − cp | h1 | h2 |
|---|---|---|---|---|---|---|---|---|---|
| `E_PROMO` / NO | all | 328 | 85.1 | 84.1 | +1.0 | 1.7 | +1.2 | +0.2 | +1.9 |
| `E_PROMO` / YES | all | 163 | 76.1 | 81.3 | −5.2 | 3.9 | −4.6 | −7.1 | −2.8 |
| `E_PROMO` / NO | 85c+ | 179 | 91.6 | 91.6 | +0.1 | 2.0 | +0.5 | +1.1 | −1.0 |
| **`E_PROMO` / YES** | **85c+** | **61** | **73.8** | **89.8** | **−16.0** | **6.3** | **−15.1** | **−15.5** | **−16.9** |
| `E_DEMO` / NO | all | 26 | 80.8 | 86.1 | −5.3 | — | −4.7 | −5.3 | — |
| `E_STARTER` / NO | 85c+ | 2,054 | 90.6 | 91.1 | −0.6 | 0.5 | −0.1 | −1.6 | +0.5 |
| `E_STARTER` / YES | 85c+ | 1,064 | 90.9 | 90.1 | +0.8 | 0.8 | +1.3 | +1.1 | +0.4 |
| `E_BENCH` / NO | 85c+ | 873 | 89.7 | 91.6 | −1.9 | 1.1 | −1.5 | −3.0 | −0.6 |
| `E_BENCH` / YES | 85c+ | 230 | 87.8 | 90.1 | −2.3 | 2.8 | −1.3 | −2.3 | −2.3 |

`E_DEMO` cells have one date cluster, so no SE.

#### 3.1.4 Mirror: a regular starter is missing tonight (the PP1-vacancy analog)

`vac` > 0 means a player with ≥ 4 of the last 5 starts did not play. Legs at 85c+, game-clustered SE.

| Night / side / tonight's role | n | Hit | Ask | Hit − ask | SE | h1 | h2 |
|---|---|---|---|---|---|---|---|
| Vacancy / NO / bench | 213 | 86.9 | 91.5 | **−4.6** | 2.5 | −6.2 | −3.6 |
| Vacancy / YES / bench | 66 | 77.3 | 91.5 | −14.2 | 7.4 | −22.2 | −7.6 |
| Vacancy / NO / starter | 628 | 90.6 | 90.8 | −0.2 | 1.3 | −1.0 | +0.3 |
| Vacancy / YES / starter | 386 | 88.9 | 90.5 | −1.6 | 1.7 | −1.9 | −1.4 |
| No vacancy / NO / bench | 650 | 91.8 | 92.1 | −0.2 | 1.4 | −1.2 | +1.3 |
| No vacancy / YES / bench | 106 | 96.2 | 88.8 | **+7.4** | 2.1 | +6.3 | +9.5 |
| No vacancy / NO / starter | 1,630 | 90.2 | 91.1 | −1.0 | 0.9 | −2.0 | +0.3 |
| No vacancy / YES / starter | 801 | 90.1 | 90.0 | +0.1 | 1.0 | +0.6 | −0.4 |

On vacancy nights, bench players' outcomes spread out. Their NO ceilings miss 4.6 pp more than priced (both halves), and their YES floors miss too (noisy). Starters' legs are unaffected. This is consistent with the existing "scratch lifts teammate floors" note (source-status sub-index) and with CLA-330's creator-out teammate leads. In NHL, the same vacancy did nothing stable (CLA-153: sign flips by half).

#### 3.1.5 Maya's audit of the `E_PROMO` YES 85c+ cell

| Check | Result | Reading |
|---|---|---|
| Concentration | 61 legs, 30 players, 30 games, 12 dates. Most legs on one player: Collin Gillespie, 8 (3 misses) | Not one player |
| Game-clustered SE | 5.8 (player-clustered 5.0) → z −2.8 | Below the Holm bar (3.35) |
| Mechanism | Players who went **back to the bench** tonight hit 80% (10 legs); those who **started again** hit 73% (51) | **Wrong for the role-reversion story.** If the miss came from losing the starting job, the bench group should miss more. The misses are not explained by the role change |
| Market mix | Rebounds 71% vs 90c (31 legs); assists 60% vs 92c (10); threes 85% vs 89c (13); points 86% vs 87c (7) | Rebounds and assists carry it; points is at the ask |
| Price quality | 5 of 61 quotes wider than 5c | Not a width artifact |
| Join selection | The 355 unjoined legs lack a name in the source file; no DNP filtering by the join | No look-ahead from the join |
| Placebo | `E_BENCH` YES 85c+: −2.3 ± 2.8; all YES 85c+ (side-only offset): see §3.1.7 | The flagged cell is 6× the placebo |
| Walk-forward | Flag-only offset improves Brier by 0.13 × 10⁻³ on 4,060 legs (placebo +0.05, side-only +0.10, both worse) | Small, real-direction, not decisive |

Verdict: a plausible variance effect (a new starter's rebound and assist share is unsettled), not the PP1-style role lag the brief hypothesised. Shadow only.

#### 3.1.6 Off-topic lead found on the way

Stable-night bench players' YES floors at 85c+ hit **96.2% vs an 88.8c ask** (106 legs, 41 players, 54 games, +7.4 ± 2.1, z 3.5, both halves +6.3 / +9.5). All rungs are low (rebounds 2+/4+, points 5+, threes 1+, assists 2+). The likely reading is that the ask carries a playing-time discount that stable rotations don't need. It clears the Holm bar barely, the brief was not designed to find it, and live YES props must be `*PROT` (where CLA-276/296 found that under-96c Protected legs fail). **Logged for Maya as a separate hypothesis** (§9), not acted on.

#### 3.1.7 Walk-forward Brier (class offset added to the ask)

Before each date, each cell's residual is learned from earlier dates only, shrunk by n/(n+50), added to the ask and clipped to [0.01, 0.99]. Test dates Dec 8–25. ΔBrier is in units of 10⁻³; negative is better. Output `res_nba_wf.json`.

| Variant | Test legs | Ask Brier | ΔBrier ×10⁻³ |
|---|---|---|---|
| Early classes × side (all prices) | 8,153 | 0.13620 | **+0.52** |
| Lock classes × side (all prices) | 8,153 | 0.13620 | **+0.56** |
| Early classes × side (85c+) | 4,060 | 0.08837 | +0.22 |
| Lock classes × side (85c+) | 4,060 | 0.08837 | +0.34 |
| `E_PROMO` YES flag only (85c+) | 4,060 | 0.08837 | −0.13 |
| Placebo: `E_BENCH` YES flag (85c+) | 4,060 | 0.08837 | +0.05 |
| Placebo: side only (85c+) | 4,060 | 0.08837 | +0.10 |

The class system loses to the ask, as it did in NHL (CLA-243: 0.14509 vs 0.14484; CLA-338: 0.1382 vs 0.1372; CLA-432: 0.12775 vs 0.12722).

### 3.2 NHL (home sport; summary of earlier briefs, not recomputed)

- **Carry:** last game's PP1 names 83% of tonight's; the pregame DailyFaceoff page names 85.4% (+0.21 ± 0.07 slots, 248 team-games). A fresh vacancy happens in 8% of team-games (CLA-153, CLA-243).
- **Price:** promoted NO legs 81.8% vs 81.8c (55 legs); demoted NO 78.4% vs 85.2c did not repeat. On placed tickets every class sits within 2.6 pp of its ask (1,597 ticket-legs; CLA-432).
- **Tickets:** topic vetoes rescue 1–3 of 145 losing tickets; random drops of the same size rescue 1.75 (CLA-432). Same-unit points legs are dependent (phi 0.18), which is a **construction** rule, not a selection edge (CLA-338).
- Compared with NBA: the NHL role change is smaller (PP1 is about 2–4 minutes a night versus about 7 NBA minutes), the market prices both, and in both sports the changed player's variance, not his mean, is what the price gets slightly wrong.

### 3.3 NFL: snap-share role changes persist partly

Regular season 2024–25, RB/WR/TE, players with four consecutive earlier team weeks. Promotion = last week's offence snap share ≥ 3-week base + 0.25. Output `res_nfl_snap.json`.

| Class | n | 3-week base | Last week | This week |
|---|---|---|---|---|
| Promoted last week | 262 | 0.320 | 0.676 | 0.543 |
| Demoted last week | 178 | 0.639 | 0.284 | 0.439 |
| Stable | 4,332 | — | — | mean abs. error 0.112 (base) vs 0.115 (last week) |

- Promoted players keep **64%** of the gain (carry share 0.637); 168 of 262 (64%) are still ≥ 15 points above base. For them last week predicts better than the base (mean abs. error 0.192 vs 0.256).
- Demotions revert by about half (0.284 → 0.439); many are in-game injuries.
- Compared with NHL (83% unit carry) and NBA (58% re-start for new starters), NFL promotions sit in between.

No price test: this box has no graded NFL Kalshi player-leg panel joined to snaps (CLA-499 and CLA-518 used NFL stand-ins only). Books publish depth charts and move NFL props on role news, so the prior is that the change is priced. Test plan in §6.

### 3.4 NCAAB, NCAAF, MLB (design only)

- **NCAAB:** ESPN summaries (`data/cbb/summaries/*.json`) carry the box `starter` flag, so the NBA as-of table can be rebuilt with the same jq. NCAAB legs are excluded from live tickets, NCAAB player props are thin on Kalshi, and there is no pregame lineup source. Lowest priority.
- **NCAAF:** the material change is QB1. It moves team totals and spreads, books reprice within minutes (CLA-113), and the change is public by kickoff. `data/raw/cfb/summary` gives passing attempts by player, so a "QB1 changed from last game" label is buildable; the price test needs a closing-line join.
- **MLB:** lineup slot is the cleanest analog (a discrete slot that controls plate appearances, announced hours early). The MLB specialist already uses slot and expected PA (`batter_features.py:89-90`, per CLA-518). Box files are empty on this box and it is the offseason. Test at the next season start (§6).

---

## 4. Impact on each production lane

| Lane | Effect of this brief | Action |
|---|---|---|
| Protected star floors (*PROT YES) | Stars are `L_STARTER`/`E_STARTER`: 90.1–90.9% vs a 90.1c ask, no class effect | None |
| Right-tail breakouts | Lineup-lock promotions add +2.7 points and the NO ceilings on them miss 5–7 pp more than priced (noisy). Vacancy nights spread bench players' outcomes | Existing rule already covers it ("scratch lifts teammate", no player NO ceiling traps). Shadow tag only |
| Independent tail-total boosters | Not tested at team level in NBA; NHL vacancy did nothing to totals (CLA-153, CLA-338) | None |
| Dabble 16-leg accuracy | `E_PROMO` YES floors at 85c+ hit 73.8%; one such leg costs a 16-leg slip far more than its share. Shadow evidence only | Shadow flag `E_PROMO_YES`; no rule change without Blaine's sign-off |
| Combo multiplier efficiency | No class beats the ask; replacing a leg by class costs multiplier without accuracy | None |
| Pre-bet audit and post-mortem | A cheap, reproducible role-change tag on every NBA leg | Add `nba.rolechg.v1` tags to shadow logs (§7) |

---

## 5. Exact feature definitions

All inputs come from finished games before the slate date, except `s_lock`, which is the official starting five and is only valid if the leg is priced after it is published.

| Field | Definition |
|---|---|
| `prev5` | The team's five most recent finished games before tonight, newest last |
| `dg` | Days between the previous team game and tonight; `ok_gap = dg ≤ 4` and all five `prev5` games present |
| `b5` | Number of `prev5` games the player started |
| `a5` | Number of `prev5` games the player appeared in (minutes > 0); `ok_app = a5 ≥ 3` |
| `sl` | Player started the newest `prev5` game |
| `pl` | Player appeared in the newest `prev5` game |
| `E_PROMO` | `ok_gap and ok_app and sl and b5 ≤ 2` |
| `E_DEMO` | `ok_gap and ok_app and not sl and pl and b5 ≥ 4` |
| `s_lock` | Player is in tonight's official starting five (lock-time only) |
| `L_PROMO` / `L_DEMO` | `s_lock and b5 ≤ 1` / `not s_lock and b5 ≥ 4` |
| `vac` | Count of players with ≥ 4 starts in `prev5` who are listed OUT tonight (pregame injury report); in the backtest, "did not play" stands in for OUT, so the backtest version is optimistic |
| `role` | `starter` if `s_lock` (or, before lock, if `b5 ≥ 3`), else `bench` |
| NFL `snap_jump` | Last week's offence snap share − mean of the three weeks before it; promotion if ≥ +0.25, demotion if ≤ −0.25 |
| NHL | As CLA-243 `chg` (unchanged) |

Thresholds were fixed before the price tables were run, except the 85c band, which is the house band.

---

## 6. Test plan per sport (pre-registered for any rerun)

| Sport | Hypothesis | Sample needed | Pass rule |
|---|---|---|---|
| NBA `E_PROMO_YES` | YES legs at ask ≥ 0.85 on `E_PROMO` players hit below the ask | ≥ 150 forward legs from Dec 27 onward (about 4–6 weeks at the current rate of roughly 3 a slate), scored only after Blaine opens the holdout | Forward residual ≤ −5 pp with game-clustered t ≤ −3.0, **and** misses not concentrated in one market (each market's residual ≤ 0) |
| NBA `VAC_BENCH_NO` | Bench players' NO legs at 85c+ on vacancy nights hit below the ask, using the pregame OUT list, not "did not play" | ≥ 300 forward legs | Residual ≤ −3 pp, t ≤ −3.0, and better than the existing scratch rule alone |
| NBA lineup-lock classes | Any class offset beats the ask walk-forward | Full forward panel | ΔBrier ≤ −0.5 × 10⁻³ with a date-block bootstrap 95% interval below 0 |
| NFL snap-jump | `snap_jump` promotion predicts YES receiving/rushing floors above the ask | Graded NFL Kalshi player legs joined to snap counts (build the join first; 2026 weeks 1–15 only, week 16 = Dec 24–28 is holdout) | Residual ≥ +3 pp, t ≥ 3.0 |
| NCAAF | QB1 change from last game predicts team-total misses vs close | 2026 season games through week 15 | t ≥ 3.0 on the total residual vs no-vig close |
| MLB | Slot moved up ≥ 2 places predicts hits/TB 1+ floor above the ask | First 6 weeks of 2027 | t ≥ 3.0; offseason now |
| NCAAB | Starter change as NBA | Season to date | Run only if NCAAB returns to live tickets |

Every rerun counts each variant in the multiple-testing ledger and keeps Backtest 05 first.

---

## 7. Shadow output schema (zero-dollar)

Stage name `cla524.nba.rolechg.v1`. One JSON row per Kalshi NBA leg considered by the pool:

```json
{
  "stage": "cla524.nba.rolechg.v1",
  "asof_utc": "2026-12-29T18:05:00Z",
  "slate_date": "2026-12-29",
  "event_id": "401910xxx",
  "ticker": "KXNBAREB-26DEC29XXXYYY-XXXPLAYER-4",
  "side": "yes",
  "ask": 0.90, "bid": 0.88, "cp": 0.895,
  "player": "Name", "team": "XXX",
  "prev_game_id": "401910yyy", "dg": 2,
  "b5": 1, "a5": 5, "sl": true, "pl": true,
  "s_lock": null,
  "vac": 0, "vac_names": [],
  "cls_early": "E_PROMO", "cls_lock": null,
  "flags": ["E_PROMO_YES"],
  "would_veto": true,
  "replacement_ticker": null,
  "outcome": null, "graded_at": null
}
```

Rules: `s_lock` stays `null` until the official lineup is published, and `cls_lock` is written in a second row with a later `asof_utc`, never by overwriting. `would_veto` is informational; no consumer may read it. `outcome` is filled by the post-mortem pass only after settlement.

Post-mortem tag (on graded tickets): `rolechg_miss = true` when a missed NBA leg's player had `cls_early ∈ {E_PROMO, E_DEMO}` or `cls_lock ∈ {L_PROMO, L_DEMO}`, or `vac > 0` and `role = bench`. This lets later reviews count how many misses the channel explains before anyone proposes a veto.

---

## 8. Prototype (Python; written by hand, **not executed**)

```python
"""cla524_rolechg_shadow.py — NBA starter-change shadow tagger (research only).

Reads finished-game box rows and candidate legs; writes shadow rows.
Never places orders, never reads SQLite, never touches production files.
"""
import json, sys
from collections import defaultdict
from datetime import date

def load_jsonl(path):
    with open(path) as fh:
        return [json.loads(line) for line in fh if line.strip()]

def build_history(box_rows, slate_date):
    """box_rows: {g, d, t, id, n, s, min}; keep games strictly before slate_date."""
    by_team = defaultdict(lambda: defaultdict(list))
    for r in box_rows:
        if r["d"] < slate_date and r["min"] > 0:
            by_team[r["t"]][(r["d"], r["g"])].append(r)
    return {t: [games[k] for k in sorted(games)] for t, games in by_team.items()}

def player_state(hist_team, player_name, slate_date):
    prev5 = hist_team[-5:]
    if len(prev5) < 5:
        return None
    last = prev5[-1]
    dg = (date.fromisoformat(slate_date) - date.fromisoformat(last[0]["d"])).days
    def started(game): return any(p["n"] == player_name and p["s"] for p in game)
    def played(game): return any(p["n"] == player_name for p in game)
    b5 = sum(started(g) for g in prev5)
    a5 = sum(played(g) for g in prev5)
    sl, pl = started(last), played(last)
    ok = dg <= 4 and a5 >= 3
    if not ok:
        cls = "UNK"
    elif sl and b5 <= 2:
        cls = "E_PROMO"
    elif (not sl) and pl and b5 >= 4:
        cls = "E_DEMO"
    elif sl:
        cls = "E_STARTER"
    else:
        cls = "E_BENCH"
    regulars = defaultdict(int)
    for g in prev5:
        for p in g:
            if p["s"]:
                regulars[p["n"]] += 1
    return {"prev_game_id": last[0]["g"], "dg": dg, "b5": b5, "a5": a5,
            "sl": sl, "pl": pl, "cls_early": cls,
            "regulars": sorted(n for n, k in regulars.items() if k >= 4)}

def shadow_rows(legs, history, slate_date, out_list, asof_utc):
    """legs: {ticker, side, ask, bid, cp, player, team, event_id};
    out_list: {team: [names listed OUT on the pregame report]}."""
    for leg in legs:
        hist = history.get(leg["team"])
        st = player_state(hist, leg["player"], slate_date) if hist else None
        if st is None:
            continue
        out = set(out_list.get(leg["team"], []))
        vac_names = [n for n in st.pop("regulars") if n in out and n != leg["player"]]
        flags = []
        if st["cls_early"] == "E_PROMO" and leg["side"] == "yes" and leg["ask"] >= 0.85:
            flags.append("E_PROMO_YES")
        role = "starter" if st["b5"] >= 3 else "bench"
        if vac_names and role == "bench" and leg["side"] == "no" and leg["ask"] >= 0.85:
            flags.append("VAC_BENCH_NO")
        yield {"stage": "cla524.nba.rolechg.v1", "asof_utc": asof_utc,
               "slate_date": slate_date, "event_id": leg["event_id"],
               "ticker": leg["ticker"], "side": leg["side"], "ask": leg["ask"],
               "bid": leg.get("bid"), "cp": leg.get("cp"), "player": leg["player"],
               "team": leg["team"], **st, "s_lock": None, "vac": len(vac_names),
               "vac_names": vac_names, "cls_lock": None, "flags": flags,
               "would_veto": bool(flags), "replacement_ticker": None,
               "outcome": None, "graded_at": None}

def selftest():
    g = lambda gid, d, names_started, names_bench: (
        [{"g": gid, "d": d, "t": "AAA", "n": n, "s": True, "min": 30} for n in names_started] +
        [{"g": gid, "d": d, "t": "AAA", "n": n, "s": False, "min": 15} for n in names_bench])
    five = ["A", "B", "C", "D", "E"]
    rows = []
    for i in range(4):
        rows += g(f"g{i}", f"2026-12-0{i + 1}", five, ["F"])
    rows += g("g4", "2026-12-05", ["A", "B", "C", "D", "F"], ["E"])
    hist = build_history(rows, "2026-12-06")
    st = player_state(hist["AAA"], "F", "2026-12-06")
    assert st["cls_early"] == "E_PROMO" and st["b5"] == 1, st
    st_e = player_state(hist["AAA"], "E", "2026-12-06")
    assert st_e["cls_early"] == "E_DEMO", st_e
    leg = {"ticker": "T", "side": "yes", "ask": 0.9, "player": "F", "team": "AAA", "event_id": "x"}
    out = list(shadow_rows([leg], hist, "2026-12-06", {}, "2026-12-06T18:00:00Z"))
    assert out[0]["flags"] == ["E_PROMO_YES"], out
    print("selftest ok")

if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
```

The backtest numbers in §3 come from the jq programs, not from this port; it must pass `--selftest` and reproduce the 61-leg `E_PROMO_YES` cell on `nba_legs524.jsonl` before anyone uses it.

---

## 9. Exploration and contrarian notes (Sora → Maya)

- **Variance, not mean.** In both NHL and NBA, role changes are priced in the mean but changed players miss on **both** sides more than the price says. A testable version: for each changed player, compare the ladder's implied SD (from adjacent rungs) with the realised SD. Hypothesis for Maya: `implied_sd / realised_sd < 0.85` for `L_PROMO` and vacancy-night bench players.
- **Stable-night bench floors (§3.1.6).** +7.4 pp on 106 low-rung YES legs, z 3.5. Maya should test whether it is a playing-time discount (does it vanish when restricted to players with `a5 = 5` and minutes SD < 4?), and whether it survives on `*PROT` quotes, which is the only form live tickets may use.
- **Rotowire capture timing.** The archived Rotowire NBA page holds 3 games per capture at 7 PM PT. If the capture job ran at 2 PM PT it would record projected lineups for the whole slate before the market's lineup-lock repricing. That would make the 10–20 minute Kalshi lag (CLA-114) testable for NBA lineups. Proposal only; it needs a capture change outside this brief's scope.
- **Dead end:** the NBA analog of NHL "promoted last game = rising-role lag" does not hold. `E_PROMO` NO legs sit at the ask (+0.1 at 85c+), so the market does not under-react to the new role.

---

## 10. Promotion criteria (standing rules plus this brief's)

Nothing here may reach live parlays, Dabble slips or live model code until Blaine has seen it and said yes. For either shadow flag to be proposed:

1. Forward t ≥ 3.0 (game-clustered) on legs from dates the research team has not seen, after the Dec 27+ holdout is opened by Blaine, with Backtest 05 run first.
2. Walk-forward ΔBrier ≤ −0.3 × 10⁻³ against the ask on the full NBA panel, with the flag's own placebo (same side and price band, different class) at or above 0.
3. The mechanism check passes: for `E_PROMO_YES`, the players who start again must miss at least as often as those who don't, and the effect must be negative in each market with ≥ 10 legs.
4. Every variant counted in the multiple-testing ledger (this brief: about 60 looks).
5. Paper-tested on single contracts first, then on `*PROT` quotes only for YES props, and with the "switch player, not tighter rung" rule applied when a flagged leg is replaced.
6. One untouched holdout window kept.

---

## 11. Reproducibility

Files in `research/claude_architect/reports/CLA-524_scripts/`:

| File | Built from | Content |
|---|---|---|
| `nba_asof524.jsonl` | `CLA-067_scripts/pg.jsonl` | 7,578 NBA player-games with as-of starter fields (§2) |
| `nba_legs524.jsonl` | the above + `CLA-504_scripts/nba_legs_rank504.jsonl` | 10,330 Kalshi legs with `cL`, `cE`, `ok` |
| `nba_vac524.jsonl` | `nba_asof524.jsonl` | Team-game vacancy counts |
| `res_nba_box.json` | `nba_asof524.jsonl` | §3.1.1 |
| `res_nba_class.json` | `nba_legs524.jsonl` | §3.1.2–3.1.3 |
| `res_nba_wf.json` | `nba_legs524.jsonl` | §3.1.7 |
| `res_nfl_snap.json` | `data/raw/nfl_v2/snap_counts_2024.csv`, `_2025.csv` | §3.3 |
| `rw/rw_2026-12-03.html` | `data/raw/lineups/rotowire/2026-12-03/nba.html.gz` | Inflated page (CLA-243 `inflate_gz.jq` with the final `__NEXT_DATA__` step replaced by `$o[:-1] \| implode`) |

The §3.1.4 vacancy table and §3.1.5 drill were printed to the terminal, not saved; both are one `cat nba_vac524.jsonl nba_legs524.jsonl | jq -s` pass described in the scripts README.

Caveats: the NBA box covers 344 of about 457 games, so "last game" is sometimes two games back (the `dg ≤ 4` guard reduces this but does not remove it). `cp` is the production probability as stored in the CLA-504 panel. No leg after Dec 25 is in any number here.
