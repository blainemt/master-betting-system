# CLA-043: Odds API historical NHL — closing lines, totals and skater/goalie prop calibration

- **Author:** Claude Architect (Worker 5), 2026-12-26 PT. Research and specification only.
- **Labels:** **[M]** measured in this run with `jq` on JSON files; **[V]** read from an existing repo file; **[C]** hand arithmetic on [M]/[V] inputs; **[H]** design or hypothesis; **[U]** unverified.

## 0. Read this first

**The NHL parquet was not queried.** The files are zstd-compressed, and the runner refused `python3`, `duckdb` and `zstd`. Only `jq`, `grep`, `cat` and `od` ran. So the open→close and sharp-consensus work on moneyline, puck line and totals is **not measured** here; §7 gives the tables to run once a query tool is allowed.

What was measured instead, all with outcomes attached:

| Source | Sample | Used for |
|---|---|---|
| `research/forward_tracker/log.jsonl` + `results.jsonl` | 2,069 graded Kalshi NHL points NO legs, 10,028 pre-drop quotes, 99 games, Dec 3–21 | Hit rate vs price by threshold, price band and hours before puck drop (§2) |
| `data/raw/nhl_box/*.json` | 482 games, Oct 16–Dec 22, 17,316 skater-games | Overtime, empty net, totals, team totals, 2+ points, back-to-backs (§3, §4) |
| `research/nhl/near_tip/*.json` | 67 goalie-sides, 37 games, 5 slates | When confirmations arrive (§4) |
| `_probes/probes/nhl_event.json` | One game at close (DAL@WPG, Dec 20), 8 books | Book hold, which lines exist (§5) |

### Findings

1. **For skater 2+ points NO, goalie confirmation is not the reason to wait. The spread is.** Hit minus ask is flat across lead time (within ±1.4 pp, SE about 1.6, §2.3). What changes is the ask: the same 964 legs cost 86.0c at the first quote and 82.7c inside two hours of puck drop [M].
2. **An early ask of 0.95+ on a 2+ NO leg is not a near-lock.** Those legs hit 90.5% against a 97.4c ask (−6.9 pp, 95% CI −10.4 to −3.4, n = 338, mean spread 13.2c). By the last quote only 63 legs were still at 0.95+, and they hit 95.2% against 95.9c [M].
3. **At the last pre-drop quote, 2+ NO is priced fairly overall:** 84.8% hit vs 84.2c ask (+0.6 pp, CI −1.9 to +3.1), −0.3c per contract after fee [M].
4. **3+ NO and 1+ NO are worse than 2+ NO at every timing.** 3+ NO hit 86.8% against a 90.4c last ask (−3.6 pp, CI −8.5 to +1.3) [M].
5. **Totals land on odd numbers 69.5% of the time** (335 of 482) [M]. Overtime forces an odd total (108 games), and the one book ladder read prices the same shape (§5). Rungs just above an odd number are worth much less than rungs just above an even one.
6. **Empty-net and overtime goals cause over a third of far-rung team-total busts:** 34 of 93 busts of team Under 5.5 and 83 of 218 busts of team Under 4.5 [M].
7. **Second nights of a back-to-back change starter 94.6% of the time** (123 of 130), and those confirmations arrive late: 4 of 5 came 71–152 minutes before the drop [M]. Treat the switch as known; do not wait for the tweet.
8. **The dataset cannot price most 2+ NO legs directly.** Books quote a 1.5 points line for one skater in the probe game, at about 65%. No `player_points_alternate` market was pulled for NHL [V] (§5).

Nothing here is an edge claim. One cell (2+ NO at a last ask of 0.80–0.85, +6.3 pp) clears its interval; it is one of fifteen cells and is listed as a forward hypothesis only (§2.2).

---

## 1. What is on disk for NHL [V]

From `manifest.json` (14:30 PT), `harvest.log` and `harvest_historical_odds.py`:

| Pull | Window | Events | Rows | Books | Markets |
|---|---|---:|---:|---|---|
| `event_odds/kind=close` | Dec 15–26 | 65 | 58,013 | US region | points, goals, assists, SOG, SOG alternates, alt spreads, alt totals |
| `event_odds/kind=open` | same | 65 | 8,267 | US region | points, SOG, alt spreads, alt totals |
| `game_snapshots` | same | 65 | n/a (85 files) | US + EU | moneyline, spread, total |
| Phase 2 (2024-25 onward) | — | 0 | 0 | — | Not started for NHL; the harvester was on NFL |

Consequences for the brief:

- **Twelve days, 65 games.** A moneyline calibration test on 65 games resolves about ±12 pp. Movement and dispersion can be described; calibration cannot be tested until Phase 2 lands.
- **Outcomes exist locally for only part of the window.** Box scores stop at Dec 22.
- **Snapshot cadence is T-24h and close**, with extra roles where games overlap. Goalie confirmations cluster 5–8.5 hours before the drop (§4.1), between the two snapshots. The parquet can show whether the whole open→close move differs on backup nights. It cannot time the reaction.

---

## 2. Skater points NO on Kalshi: realised hit rate vs price [M]

Method: every graded `KXNHLPTS` leg, joined to its result by ticker. "First" is the earliest pre-drop quote for a leg, "last" the latest (55% of last quotes fall inside the final hour). Standard errors are clustered by game (sandwich, normal approximation; no bootstrap was possible). EV is hit − ask − logged fee, in cents per contract. The tracker logs legs that pass its own filters, so this is a selected set, not the full board.

### 2.1 By threshold

| Leg | n | Games | Hit | First ask | Hit − first ask | Last ask | Hit − last ask | EV at last |
|---|---:|---:|---:|---:|---|---:|---|---:|
| 1+ NO | 274 | 89 | 67.5% | 71.9c | −4.4 pp (SE 3.2) | 70.2c | −2.7 pp (SE 3.2) | −4.1c |
| **2+ NO** | 1,553 | 99 | 84.8% | 87.2c | −2.4 pp (SE 1.3) | 84.2c | **+0.6 pp (SE 1.3)** | −0.3c |
| 3+ NO | 242 | 90 | 86.8% | 93.4c | −6.6 pp (SE 2.6) | 90.4c | −3.6 pp (SE 2.5) | −4.2c |

3+ markets are listed only for stars, which is why 3+ NO hits 86.8% when the league-wide rate of fewer than three points is 98.0% (§3.3).

### 2.2 2+ NO by price band

| Ask band | First quote: n | Hit | Ask | Hit − ask | Spread | Last quote: n | Hit | Ask | Hit − ask |
|---|---:|---:|---:|---|---:|---:|---:|---:|---|
| under 0.80 | 279 | 68.8% | 73.5c | −4.7 (SE 3.5) | 3.0c | 371 | 70.6% | 73.1c | −2.5 (SE 3.0) |
| 0.80–0.85 | 243 | 84.0% | 82.0c | +1.9 (SE 2.7) | 3.7c | 331 | 88.5% | 82.2c | **+6.3 (SE 2.0)** |
| 0.85–0.90 | 362 | 87.8% | 87.0c | +0.8 (SE 2.0) | 3.9c | 404 | 86.4% | 87.0c | −0.6 (SE 2.0) |
| 0.90–0.95 | 331 | 89.7% | 92.0c | −2.3 (SE 1.9) | 4.5c | 384 | 91.9% | 91.9c | +0.1 (SE 1.5) |
| 0.95+ | 338 | 90.5% | 97.4c | **−6.9 (SE 1.8)** | 13.2c | 63 | 95.2% | 95.9c | −0.6 (SE 2.7) |

- The early 0.95+ band is a stale-ask artifact. Its mean spread is 13.2c, and only 63 legs were priced at 0.95+ by the last quote against 338 at the first.
- The 0.80–0.85 last-quote cell is +6.3 pp, about 3.1 SE. It hits more often than the band above it, which a real effect would not do. Bonferroni over 15 cells leaves p near 0.03 [C]. **Hypothesis only**; preregister it forward (§8).
- Below 0.80 the leg loses at both timings.

### 2.3 By hours before puck drop (every quote is a row)

| Lead | 2+ NO quotes | Games | Hit | Ask | Hit − ask | Spread | EV |
|---|---:|---:|---:|---:|---|---:|---:|
| 9h+ | 1,498 | 74 | 86.2% | 85.6c | +0.6 (SE 1.6) | 5.1c | −0.3c |
| 6–9h | 2,081 | 79 | 84.5% | 84.5c | +0.1 (SE 1.7) | 2.8c | −0.8c |
| 3–6h | 1,897 | 90 | 83.4% | 84.4c | −1.1 (SE 1.6) | 2.6c | −1.9c |
| 1–3h | 1,414 | 97 | 85.1% | 83.8c | +1.4 (SE 1.5) | 2.1c | +0.4c |
| under 1h | 844 | 98 | 84.4% | 84.1c | +0.2 (SE 1.7) | 2.0c | −0.7c |

No bucket differs from zero. Quotes at 9h+ are before most confirmations (median 7.5 hours, §4.1), so there is no visible calibration penalty for pricing a 2+ NO leg before the starter is known. That agrees with CLA-013's estimate that a starter-to-backup swap moves this leg about 0.45 pp.

### 2.4 Same legs, early vs late

964 NO legs (79 games) had a first quote at 6h+ and a last quote inside 2h.

| | First quote | Last quote |
|---|---:|---:|
| Mean ask | 86.0c | 82.7c |
| Mean spread | 6.2c | 1.7c |
| Hit − ask | −2.7 pp (SE 1.6) | +0.6 pp (SE 1.5) |

- Mean ask change −3.3c; mean mid change −1.1c; mean absolute mid move 2.2c.
- **540 legs (56%) got at least 2c cheaper. 35 legs (3.6%) got at least 2c dearer.** The other 389 moved less than 2c.
- The 540 that cheapened started at 88.7c with an 8.9c spread and hit 84.4%: −4.3 pp at the early ask, +1.5 pp at the late one.

Taking an early ask pays the spread, about 3c, for information worth about 0.5 pp.

---

## 3. Overtime and empty net: effects on totals and skater points [M]

482 games from box scores. Overtime is flagged when either team's goalie time exceeds 60:00 in a one-goal game. Empty-net goals are a team's score minus the goals charged to the opposing goalies, less the shootout credit. "Clean" removes empty-net goals and the overtime or shootout winner. Seven overtime games carry an unexplained residual goal and were left as classified. Play-by-play was not used.

### 3.1 Game totals

- Mean total 6.37; clean total 5.76. Overtime games 108 (22.4%), of which 30 shootouts. Games with an empty-net goal 170 (35.3%), 184 goals.
- **Distribution:** 3 goals 41 games, 4: 37, **5: 100**, 6: 52, **7: 109**, 8: 38, 9: 51, 10: 8, 11: 22. Odd totals are 69.5% of games. I did not cross-check this against play-by-play, and it is higher than I expected; verify before building on it.

| Line | Over rate | Clean over rate | Overs created by an empty-net goal alone | Overs created by the overtime goal alone |
|---|---:|---:|---:|---:|
| 5.5 | 60.0% (289) | 51.9% (250) | 35 games (7.3%) | 0 |
| 6.5 | 49.2% (237) | 33.0% (159) | 41 (8.5%) | 41 (8.5%) |
| 7.5 | 26.6% (128) | 21.0% (101) | 25 (5.2%) | 0 |

Overtime can only flip a line that sits just above an even number (6.5, 8.5), because regulation ended tied. Unconditional base rates for far rungs: Over 2.5 96.9%, Over 3.5 88.4%, Under 8.5 81.3%, Under 9.5 91.9% [C from the distribution].

### 3.2 Team totals

| Leg | Hit | Busts | Busts caused only by an empty-net or overtime goal |
|---|---:|---:|---:|
| Team Under 3.5 | 59.9% | 387 | 90 (23%) |
| Team Under 4.5 | 77.4% | 218 | 83 (38%) |
| **Team Under 5.5** | **90.4%** | 93 | 34 (37%) |

n = 964 team-games. Without those goals team Under 5.5 would hit 93.9%. A Poisson team-total model that omits the empty-net state overstates this leg by about 3.5 pp, the same fault CLA-030 §6.3 specifies a fix for.

### 3.3 Skater 2+ points

- All skaters: 9.1% (1,568 of 17,316). Forwards 10.6%, defencemen 6.0%. Three or more: 2.0%.
- By game result: **winners in regulation 14.9%, losers in regulation 3.5%**, overtime games 8.5%.
- Winners whose team scored an empty-net goal: 16.0% (n = 3,042). Winners without one: 14.0% (n = 3,798). The +2.0 pp gap has an unclustered SE of 0.9 [C] and is confounded with game script.

By ice time actually played (a same-game value, so descriptive only; a feature must use projected ice time):

| Ice time | Forwards 2+ | n | Defence 2+ | n |
|---|---:|---:|---:|---:|
| under 12 min | 1.8% | 2,548 | 0.6% | 347 |
| 12–15 | 6.3% | 2,914 | 1.4% | 694 |
| 15–18 | 12.6% | 3,170 | 3.8% | 1,094 |
| 18–21 | 19.4% | 2,026 | 4.2% | 1,638 |
| 21+ | 24.3% | 820 | 11.0% | 2,065 |

Reading for parlays: an average skater's 2+ NO is about 96.5% if his team loses in regulation and about 85% if it wins. A 10-point change in win probability therefore moves the leg about 1.15 pp [C]. Two 2+ NO legs on the same team fail together when that team wins big.

---

## 4. Goalies: confirmation timing and back-to-backs

### 4.1 When confirmations arrive [M]

Sidecar files for Dec 17, 18, 21, 22 and 26. Times are the source's news timestamp.

- At the sidecar's last pre-drop check, **48 of 67 goalie-sides were Confirmed and 19 were still Likely** (28%).
- Confirmed lead times: median 449 minutes (7.5 hours). 37 of 48 (77%) fell 5.1–8.5 hours before the drop. Seven (15%) came 61–163 minutes before. Four were posted the day before.
- Two goalie-sides flipped starter; two of 37 games had a late flip.
- Back-to-back sides: six. Five confirmed, at 71, 104, 126, 152 and 1,830 minutes.

### 4.2 Second night of a back-to-back [M]

| Team-games | n | Goals against | Goals for | Win rate | Own skaters 2+ | Opposing skaters 2+ |
|---|---:|---:|---:|---:|---:|---:|
| Rested | 802 | 3.18 | 3.25 | 51.5% | 9.2% | 9.0% |
| Second night, different starter | 123 | 3.22 | 2.79 | 41.5% | 8.6% | 9.2% |
| Second night, same starter | 7 | 4.71 | 3.00 | 1 of 7 | 5.6% | 15.9% |

- Goals against barely move (+0.04). The fatigue shows in **goals for (−0.46)**. Home and road are not separated, and second nights skew to the road.
- Own-skater 2+ rate is 0.6 pp lower on a second night (unclustered SE about 0.64 [C]); opposing skaters are unchanged. Neither is a result.
- Seven same-starter games are too few to read.

### 4.3 Earlier tests of goalie identity on 2+ NO [V]

From `oos_goalie_b2b_2026-12-24/results.json` and `oos_goalie_ptsno_2026-12-17/results.json` (model-probability bias, band 0.80–0.97):

| Contrast | Discovery | Holdout | Forward |
|---|---|---|---|
| Facing a backup vs a starter | −0.18 pp [−2.13, +1.53] | +1.12 [−1.89, +4.34] | +1.13 [−4.49, +7.47] |
| Facing a weak-quality vs strong-quality goalie | **−2.76 [−5.23, −0.35]** | −2.34 [−6.62, +2.10] | −3.69 [−11.73, +4.87] |
| Own team on a back-to-back | +1.98 [−0.68, +4.37] | +1.18 (CI spans 0) | — |

"Backup" carries nothing. Goalie *quality* has the same sign in all three windows, about −2.5 pp, significant only in discovery. That is the one goalie fact that could justify waiting on a skater leg.

---

## 5. What the book data contains: one game at close [M][C]

Dallas at Winnipeg, snapshot 2026-12-20 22:00:36Z, ten minutes before the drop.

- **Hold on two-sided pairs:** points 6.9% (62 pairs, range 6.3–8.0), assists 7.1%, SOG 6.9%, goals 6.7%, alt totals 6.2% (3.1–8.4). Points by book: BetOnline 6.4%, BetMGM 6.9%, DraftKings 7.2%, Caesars 7.2%.
- **Points lines:** 16 players at 0.5 (58 pairs), one at 1.5 (Robertson, four books, no-vig Under 63.9–67.1%). Circa posted one puck-line pair and no props. Pinnacle is absent from event odds (`regions=us`).
- **Cross-book spread** of the no-vig Under 0.5 for one player: 0.5 to 3.2 pp.

So a Kalshi 2+ NO at 85–95c on a depth skater has **no direct book price** in this dataset. It has to be derived from the 0.5 line. Under Poisson, with p0 the no-vig Under 0.5: μ = −ln p0 and P(fewer than 2) = p0 · (1 − ln p0) [C]:

| Player | No-vig P(0 points) | Derived 2+ NO |
|---|---:|---:|
| Johnston | 36.4% | 73.2% |
| Hintz | 41.5% | 78.0% |
| Vilardi | 49.2% | 84.1% |
| Benn | 53.0% | 86.7% |
| Harley | 59.8% | 90.6% |
| Mercer | 65.3% | 93.1% |
| Lowry | 70.0% | 95.0% |

Sensitivity is μ pp per pp of p0, so a 1.5 pp book disagreement moves a 93% leg about 0.6 pp. Robertson's quoted 1.5 line implies μ ≈ 1.23, consistent with the method. The Poisson step is untested on prices; CLA-013 §4.2 found the served Poisson points model within 1 pp at 80–99% on its holdout.

**Alt totals, FanDuel no-vig Under:** 3.5 17.7%, 4.5 26.9%, 5.5 49.0%, 6.5 59.7%, 7.5 78.1%, 8.5 84.7%, 9.5 92.9%. The implied chance of exactly 5 is 22 pp, exactly 6 is 11 pp, exactly 7 is 18 pp, exactly 8 is 7 pp. The book prices the odd-number spikes of §3.1. An independent-Poisson model would not.

---

## 6. When a leg can go in before goalie confirmation

Goalie-news sizes used below: a starter-to-backup swap is about 0.07–0.10 goals against and 2–3 pp of win rate (CLA-013 §3 [V]). A 0.1-goal shift moves a rung by roughly 0.1 × P(landing exactly on the adjacent number) [C], using the frequencies in §3.

| Leg | Goalie-news size | Before confirmation? | Condition |
|---|---|---|---|
| Skater 2+ NO, last-two-hour ask 0.80–0.95 | about 0.45 pp | **Yes, by resting bid only** | Bid at or below the expected late ask. Never lift an ask with a spread over 4c. Never lift an early ask of 0.95+ (§2.2) |
| Skater 2+ NO, opposing starter candidates differ in quality tier | about 2.5 pp (§4.3) | **Wait** | Or price as the probability-weighted mix |
| Skater 3+ NO, 1+ NO | n/a | No at any time | Negative at both timings (§2.1) |
| Game total, far rungs (Over 2.5/3.5, Under 8.5/9.5) | 0.5–1.1 pp | Yes | Prefer rungs just above an even number for Unders only after checking the odd-total shape |
| Game total within one goal of the main line | 1.5–2.2 pp | **Wait** | Exceeds the fee |
| Team Under 5.5, team facing the unconfirmed goalie | about 1.3 pp | Marginal; wait if either candidate is weak tier | Price must already include the empty-net state (§3.2) |
| Team Under 3.5 / 4.5, team facing the unconfirmed goalie | 1.8–2.2 pp | **Wait** | |
| Team total on the team whose *own* goalie is unconfirmed | about 0 | Yes | Own goalie does not change own scoring |
| Moneyline, puck line | 2–3 pp | **Wait** | Favourite +1.5 loses 22.6% of its busts to an empty-net goal alone (CoS-051 [V]) |
| Any leg on a second-night team | — | Do not wait for the tweet | Assume the other goalie starts (94.6%); confirmations come 1–2.5 hours out |

"Wait" means until the status is Confirmed or 90 minutes before the drop, whichever is first. 28% of goalie-sides were never marked Confirmed (§4.1), so an indefinite wait is not a rule.

---

## 7. Feature specifications [H]

All use rows with `snapshot_ts < commence_time` or tracker rows with `logged_at < tip`.

| Feature | Definition | Source | Status |
|---|---|---|---|
| `kalshi_spread` | ask − bid on the leg's side | tracker log | Measurable now |
| `stale_ask_flag` | ask ≥ 0.95 and spread ≥ 0.08, or lead ≥ 9h and spread ≥ 0.05 | tracker log | §2.2 supports it |
| `late_ask_expect` | first ask − 0.033, floored at mid | tracker log | Constant from §2.4; refit by threshold |
| `p0_book`, `n_books` | median across books of no-vig Under 0.5 points; count | `event_odds` close/open | Needs parquet |
| `pts2_no_book` | `p0_book · (1 − ln p0_book)`; the quoted 1.5 line where one exists | same | Needs parquet |
| `pts2_gap` | `pts2_no_book − kalshi_ask` | both | Needs parquet and a time-matched quote |
| `p_team_win` | Pinnacle no-vig moneyline for the skater's team | `game_snapshots` | Needs parquet |
| `pts2_no_winadj` | base rate mixed by `p_team_win` (§3.3: 85% win, 96.5% loss, scaled to the player) | derived | Needs parquet |
| `odd_total_mass` | no-vig P(total = k) from adjacent alt rungs, k = 5, 6, 7 | `alternate_totals` | Needs parquet |
| `ot_flip_rung` | 1 if the line is k + 0.5 with k even | line only | Now |
| `eng_bust_share` | share of historical busts for the rung caused by empty-net or overtime goals (§3.2) | box scores | Now |
| `b2b_night2`, `pi_other_goalie` | second night flag; 0.95 on second nights, else fitted from start share | schedule, box scores | Now |
| `goalie_conf_state`, `conf_lead_min` | Confirmed / Likely; minutes from news timestamp to drop | near-tip sidecar | Forward only; Dec 17 onward |
| `opp_goalie_tier_gap` | 1 if candidate starters fall in different quality tiers | `goalie_features_cache` | Not inspected here |
| `ml_move_open_close`, `tot_move_open_close` | Pinnacle no-vig change, T-24h to close | `game_snapshots` | Needs parquet |

### 7.1 Tables to run on the parquet (not run)

| Table | Content | Sample today |
|---|---|---|
| G1 | Overround by book and market at open and close; gap to Pinnacle | 65 games |
| G2 | Open→close change in no-vig moneyline, puck-line price and total, by book; share of games where the total moved 0.5 | 65 |
| G3 | G2 split by back-to-back night and by sidecar status (Confirmed / Likely / flip) | about 37 with sidecar |
| P1 | `p0_book` dispersion and open→close change by player; `pts2_no_book` vs time-matched Kalshi ask | 65 |
| P2 | Hit vs `pts2_no_book` by band, three de-vig maps | about 50 games with box scores |
| T1 | `odd_total_mass` by book vs realised frequencies | 65 |

Sketch for G2, untested:

```sql
WITH q AS (
  SELECT event_id, bookmaker, snapshot_ts, commence_time, outcome, home_team,
         CASE WHEN price < 0 THEN -price / (-price + 100) ELSE 100 / (price + 100) END AS raw
  FROM read_parquet('data/odds_api_historical/game_snapshots/sport=nhl/*.parquet')
  WHERE market = 'h2h' AND snapshot_ts < commence_time
), nv AS (
  SELECT event_id, bookmaker, snapshot_ts,
         max(raw) FILTER (WHERE outcome = home_team) / sum(raw) AS p_home
  FROM q GROUP BY ALL HAVING count(*) = 2
)
SELECT event_id, bookmaker,
       arg_min(p_home, snapshot_ts) AS p_open, arg_max(p_home, snapshot_ts) AS p_close
FROM nv GROUP BY ALL;
```

**Power [C]:** at 65 games a moneyline calibration slope has a half-width near ±0.5 and a band hit rate near ±12 pp. G2 and G3 are descriptive until NHL Phase 2 (two full seasons plus this one to Dec 14) is on disk.

---

## 8. Actions

| # | Action | Why |
|---|---|---|
| 1 | Allow `python3`/`duckdb` in the parallel runner, then re-queue §7.1 | Third brief on this dataset with no parquet query (CLA-008, CLA-041, this one) |
| 2 | Add `player_points_alternate` and Pinnacle to the NHL event pulls before Phase 3 | Without them the 2+ line exists for about one skater a game (§5) |
| 3 | Add `stale_ask_flag` to the shadow log for NHL NO legs | §2.2: −6.9 pp on 338 legs |
| 4 | Preregister forward: (a) 2+ NO at last ask 0.80–0.85; (b) resting-bid entry beats early-ask entry by 3c or more; (c) weak-tier goalie gap of −2.5 pp | Each is one sample or one window |
| 5 | Verify the odd-total share against play-by-play | 69.5% is the surprise of this run |
| 6 | Add a T-8h and T-90m NHL game snapshot on sidecar slates | Brackets the two confirmation clusters (§4.1) |

Items 1–3 and 6 need the owner's approval; this report changed nothing.

---

## 9. Known weaknesses

- No parquet row was read. Moneyline, puck-line and total movement and sharp-book calibration are unmeasured.
- Tracker legs are a filtered set, 19 slate days, one season. Standard errors are game-clustered normal approximations, not bootstraps. Band tables were cut after seeing the data.
- Overtime, shootout and empty-net flags are inferred from goalie ice time and goals charged, not from play-by-play. Seven overtime games did not reconcile.
- Back-to-back and result splits do not control for home/road or team strength. Ice-time splits use realised ice time.
- §5 is one game. The Poisson conversion from the 0.5 line is unvalidated on prices.
- Goalie-news effect sizes in §6 are taken from CLA-013, not re-estimated.
- Sidecar confirmation times are the source's news timestamps on five slates.

**Reproduce:** tracker tables: `grep -h KXNHL log.jsonl results.jsonl | jq -s` grouping by ticker, first and last pre-drop row per leg. Box tables: `cat data/raw/nhl_box/*.json | jq` extracting scores, goalie ice time, goals charged and skater points. No script file was saved; no SQLite file was opened; no production code, daemon or git state was touched. The only file written is this report.
