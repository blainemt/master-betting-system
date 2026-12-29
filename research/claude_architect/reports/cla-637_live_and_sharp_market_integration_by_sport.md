# CLA-637 — Live and Sharp-Market Integration: "By sport"

**Worker 5, Claude Architect. Written Dec 28, 2026, 06:02–06:40 PT. Research only.** I placed no bets, created no RFQs, edited no production code, restarted nothing, opened no SQLite database and read no result for a game dated Dec 27, 2026 or later. Every new number comes from inline `jq` programs over JSON/JSONL files (Python needed approval in this runner). The programs and outputs are in `CLA-637_scripts/` (see `README.md` there). `CLA-637_scripts/cla637_by_sport_live_gate.py` is an **unexecuted** standard-library prototype. Section 4.1 summarizes 42 earlier live/sharp reports (CLA-591 to 633). I did not re-derive those numbers. CLA-630, 632, 634 and 635 were not on disk.

---

## 0. Bottom line

1. **What the topic is.** "By sport" is the first sub-table heading of GB-145 §2 (`research/discovery/all_sport_booster_universe.md:21`). It counts tight 80–98¢ booster sides per sport. Crossed with "Live and Sharp-Market Integration", the question becomes: **does the right way to use sharp-book steam, injury news, quote staleness and live in-game state differ by sport, and should any of it gate or boost a leg before placement?** I answer with (a) a by-sport synthesis of the 42 earlier live/sharp briefs and (b) four new tests that run the same way in every sport with data: quote age, a game-relative "dropout" flag, Kalshi drift, and book total-line steam.
2. **The last Kalshi mid absorbs steam in every sport we can test.** On 11,488 tracker legs with a fresh last quote and at least 2 hours of quote history, the last pre-tip mid is calibrated in every drift bucket in NBA (|z| ≤ 0.78) and NCAAB (|z| ≤ 1.31). The first quote is off by −5.7 to +4.8 pp (NBA) and −8.5 to +6.2 pp (NCAAB) when the price drifted 3¢ or more. A walk-forward momentum term adds nothing: ΔBrier +0.0001 (NBA) and +0.00004 (NCAAB). Book totals behave the same way: the residual after the DraftKings/Odds API close does not follow the open→close move (NCAAB slope −0.06, t −0.47, 2,233 games; NFL +0.05, t 0.32, 801 games). **Steam is a reason to re-quote, never a probability shift, in all six sports.** The earlier reports agree for NBA, NHL, NFL and MLB (§4.1).
3. **NHL is the one sport where Kalshi drift partly reverses.** Fresh NHL player-points legs are +2.97 pp over their last mid overall (z 2.43, 683 legs). Legs whose mid fell 1–3¢ before puck drop hit +6.21 pp over the last mid (z 3.39, 202 legs, 81 games). Walk-forward, a fitted reversion term (λ ≈ −1.07, which amounts to using the earlier quote) lowers Brier by only 0.00065 (z −1.09, 529 legs, 11 dates). This is the same pocket as S544-2 (NHL points NO 80–85¢ under-priced). It stays **shadow lead S637-2**. NHL has no `*PROT` series, so it matters only for future NHL NO boosters and Dabble "less" picks.
4. **Quote age alone is not the trap; one-sided books are.** Raw, NBA prop legs whose last quote was more than 4 hours before tip hit −4.0 pp under that mid (z −2.07), and NHL −3.4. But with quotes 5¢ wide or tighter, the NBA gap is −0.79 pp (z −0.74) and NHL is +1.5. The whole effect comes from **one-sided books**, where the bid is under 30¢ and the standing anchor falls back to the ask: 155 legs priced at a "93–97¢" anchor hit 34% (NBA, 87 legs), 46% (NHL, 24) and 80% (NCAAB, 44). The game-relative dropout gate I built (G_DROP: the leg stopped being quoted while its game kept updating) looked strong raw: −4.08 pp, z −2.91, 1,401 legs. On tight quotes it falls to −1.18 pp (z −1.33). **Correction for CLA-607/608/611/627:** their "quote older than 2–6 h loses 2–12 pts" gradients were not width-filtered and are probably mostly this trap. MLB's CLA-629 result (>90 min REQUOTE, z 3.7) was not re-checked.
5. **Live in-game rules really do differ by sport** (from §4.1). NBA's halftime re-price is calibrated (within 1 pt at 95%+), except that open threes YES floors at halftime hit only 64% against 85¢. NHL's Poisson re-price at the intermissions is calibrated for points NO, runs hot on SOG, and needs state and quote under 20 s old from 57:00 on (empty net). NFL in-game placed legs lost 11–23 pts against the ask, so NFL in-game stays blocked. NCAAB has no in-game Kalshi tape and its halftime model needs a +5 second-half intercept. MLB's end-of-5 re-price is calibrated. NCAAF has no live/sharp study at all.
6. **Promotions: 0. No new live rule.** The placer already drops one-sided books at order time (`--max-spread` defaults to 0.08 at `research/live_snipe/fast_parlay_placer.py:1065`, checked at line 380), so research anchors, pool builds, pre-bet audits and manual/Dabble paths are the exposed places. The standing rules are unchanged: the mid is the leg probability, `*PROT` YES needs 96¢+, NCAAB stays off live tickets, one booster per game, Protected Picks always on, Dabble exactly 16 legs, live auto-cash-out OFF.

---

## 1. Topic and hypotheses

The auto-replenisher turns each heading of a discovery note into a brief. For GB-145, CLA-544 was "Cross-Sport Transfer: By sport". This brief is the live/sharp sibling. The CLA-591…633 series tested one mechanism at a time (rebounds, PP1, CSW and so on) against steam, news, live state and quote age. This brief asks whether those answers **depend on the sport**, and what per-sport gate card follows.

| Claim | Falsifiable form | KPI |
|---|---|---|
| H1 steam pass-through by sport | After the last Kalshi mid (or book close), the earlier move still predicts the outcome in some sport | residual slope / bucket hit − last mid, game-clustered z; walk-forward ΔBrier z ≤ −3 |
| H2 staleness by sport | A leg whose last quote is old, or that dropped out while its game kept updating, hits below that quote by sport | hit − last mid, game- and date-clustered z, after a width filter |
| H3 live state by sport | In-game re-pricing is calibrated in some sports and not others | taken from §4.1 (no new live test here) |
| H4 integration | A per-sport gate card (timing, staleness, steam alarm, news hold, live tape) can be written as code that only re-quotes, holds or vetoes, never shifts p | shadow schema, promotion criteria |

---

## 2. Data

| Source | Rows used | Sports | Dates | Fields |
|---|---|---|---|---|
| `research/forward_tracker/log.jsonl` → `CLA-637_scripts/rows.jsonl` | 220,855 pre-tip quote rows | NBA props (4 markets), NCAAB ML/spread/total, NHL points | tips Dec 3–26 | ask, bid, logged time, tip, game id, `cal_p` |
| `research/forward_tracker/results.jsonl` → `legs637.jsonl` | 32,356 settled legs (NBA 15,312; NCAAB 14,615; NHL about 2.4k) | same | Dec 3–26 | first/last pre-tip quote, quote count, outcome |
| `CLA-044_scripts/analysis_2027.jsonl` | 2,233 lined NCAAB games with DK open and close total | NCAAB | Nov 1–Dec 26 | `tot_open`, `ou` (close), final `tot` |
| `CLA-594_scripts/nfl_lines_v2.jsonl` | 801 NFL games | NFL | 2024–Dec 2026 | Odds API `tl_o`, `tl_c`, final score |
| `CLA-620_scripts/g620.jsonl` | 317 NHL games | NHL | Nov–Dec 2026 | DK open line string, close total, final |
| Reports CLA-591…633 (42 files) | bottom-line sections | all six (NCAAF absent) | — | as quoted in §4.1 |

The tracker has **no NFL, NCAAF or MLB legs**. The tracker logs a leg only while `max(model_p, cal_p) ≥ 0.70` and the player is not Out/Doubtful (`research/forward_tracker/logger.py:10,83`). So a leg that stops being logged carries information: either its model fell or the player went Out/Doubtful. CLA-114 found the tracker stops quoting a player within 15 min of an Out stamp. That is what G_DROP measures.

Leakage controls: all tips are before Dec 27. "Last quote" means the last row with `logged_at < tip`. The walk-forward arm (T2b) fits λ on strictly earlier PT game dates. Book closes are pre-kick closes as stored by CLA-044/594/620. CLA-605 found one book "close" 5.6 min after tip, but that was for NBA props, which are not used here.

---

## 3. Methods

- **Leg probability.** `mid(a, b) = (a + b)/2 if b ≥ 0.30 else a` (the standing CLA-470 anchor). Scope is 0.80 ≤ last mid ≤ 0.99, plus an 85¢+ sub-cut.
- **Quote age** = tip − last quote time (minutes). **Game lag** = (latest quote time over all of the game's legs) − this leg's last quote time.
- **G_DROP** = age > 90 and game lag > 180 min (NBA/NHL props).
- **Width** = last ask − last bid. "Tight" means width ≤ 5¢. "One-sided" means bid < 0.30, so the anchor equals the ask.
- **Drift** d = last mid − first mid, on legs with age ≤ 90 and quote span ≥ 120 min. Buckets: ≤ −3¢, (−3, −1), [−1, +1], (+1, +3), ≥ +3¢.
- **Walk-forward momentum (T2b).** For each PT date D with ≥ 3 prior dates in the sport: λ_D = Σ_prior (y − m1)·d / Σ_prior d², and p = clip(m1 + λ_D·d, 0.01, 0.995).
- **Book steam (T3).** x = close − open total, r = final − close; OLS slope of r on x with its t. NCAAB tail shares of r ≥ +15 and r ≤ −15.
- **Clustering.** z = mean residual / (sqrt(Σ_g (Σ residual)²)/n), with games g. The T1d gate also reports date clustering.
- **Multiple-testing ledger.** T1 27 + T1b 9 + T1c 20 + T1d 6 + T1e 5 + T1f 19 + T1g 9 + T2 18 + T2b 3 + T3 11 = **127 looks**, family `live_sharp_by_sport`. The Bonferroni 5% two-sided threshold at 127 looks is |z| ≥ 3.54. **No look reaches it.** The largest is the NHL drift bucket at 3.39. The tight 96¢+ dropout cell shows z 5.63, but it is 68/68 hits against a 0.968 mean; a clustered z on all-hit cells is meaningless, and the exact binomial p is 0.968^68 ≈ 0.11.

---

## 4. Results

### 4.1 Synthesis: what the 42 mechanism briefs say, by sport

Condensed from CLA-591…633 (bottom-line sections, read by a sub-agent; numbers as written there).

| Sport | Sharp steam | Injury / news | Live in-game | Quote age / staleness | Surviving shadow leads (none promotable) |
|---|---|---|---|---|---|
| **NBA** (602–611, 624–628) | Last Kalshi mid calibrated (2,563–7,150 legs per brief). 2¢+ Kalshi moves pass 1:1 (607). DraftKings game-line moves do not reach props. Book prop prices lose to the mid (606: 0.1225 vs 0.1217). | Kalshi reprices 10–20 min after an ESPN Out (CLA-114). Vacated rebounds/bench minutes are not inherited but the market acts as if they were (602, 603, 624). Vacated creation goes to creators and is only partly priced (609: +6.7 ± 2.6, WF t 1.54). | Halftime normal re-price calibrated (608: 69.7 vs 69.6; 609: 96.4 vs 96.4). 95%+ rated 98.6, hit 97.6 (607). Open 3PM YES floors at half 64.2% vs 0.853 (605). 2H share 0.475–0.49 helps (610). | 2–6 h −2.0, > 6 h −3.5 (607); > 6 h −5 to −12 (608, 611, 627). **Not width-filtered; see §4.2.** | VAC6 NO (WF t 1.0), VAC4 (2.17), S1_INHERIT (1.54), KAL_DN2 (1.75), LC_NO |
| **NHL** (613–622) | 92–97% of prop moves under 2¢. DK totals absorb crew (620), tempo (626), PP (619). DK move passes r 0.21 (619). | Scratch effects flip out of sample (616: t −2.82). Goalie wait 4+ h after the crew posts (620). | Poisson re-price calibrated for points NO at P1/P2 (617: 91.2 vs 91.2, 1,713). Hot on SOG (613: +3.5 pp). Empty net from 57:00: clock model 74.2 vs 95.4 (622). Tape one goal behind after a goal (619). | Tape age median 79 s, p90 85 s (614). ESPN/NHL SOG disagree 12.7% → HOLD (615). | S619-1 steam-up 9+ tail, S616 DK-up/Kalshi-flat (68.9 vs 79.9, WF t −1.08), S614-1 |
| **NFL** (591–601) | An ITT drop of 2.5+ was a starter change 22/32 times (591). Early (T−40 h→close) moves pass ≈ 1:1; build→close does not (594). A total drop of 1.5+ cut F90 floors to 78.7 vs 93.6 (600, n 47). | The QB change is the only news that matters (594, 597, 600). 85% of ESPN NFL injury stamps post-date kickoff, so they cannot be used in a backtest (594). | Placed in-game legs lose 11–23 pts against the ask (591, 592, 595) → BLOCK. Halftime volume/clock models calibrated (596 z 3.5; 599; 600; 601). | Pinnacle median age 9–10 min at the close (591). Odds API props only at T−96 h and T−1–6 min (593). | BRK_QB_CHANGE (WF t 2.19/1.63), G3 move ≥ 1 (z ≈ 2.7), TOTAL_DN15, low-snap TD veto (z −4.4, needs forward) |
| **NCAAB** (612, 623, 626–628) | Close absorbs pace and possession; leftover null (626, 627). DK absorbs ~24% of whistle (623). | Null. | No in-game Kalshi tape. Halftime model needs +5 H2 intercept (628). NO Over at half 2.7–3 pts overconfident (627). | Early vs last mid within 0.00013 Brier (628). | DK-flat 59.2% (z 3.15), whistle tail (z 2.15). Live-excluded sport. |
| **MLB** (629, 631, 633) | Kalshi K-ladder steam passes fully; the 6 h mid is off 3.6–7.2 (629). Weather is half absorbed and the close leaves nothing (631: leftover t 1.2/1.4). Velocity is absorbed only ~3% (633). | IL returns priced (629). | End-of-5 re-price 94.77 vs 94.81 (631, 20,772). | > 90 min REQUOTE: 97.5 vs 91.2 (629, z 3.7; not width-checked). | S631-1 (z 2.6), velocity decliner (unstable) |
| **NCAAF** | No study. | — | — | — | — |

**Late arrivals.** CLA-630, 632, 634 and 635 landed during this run, so the table above does not include them. CLA-635 (Worker 2, 05:59–06:11 PT) independently finds:
- A walk-forward steam-momentum offset on the T−60 mid is null in NBA, NCAAB and NHL. That agrees with §4.3. Its NHL arm (300 legs, T−60 anchor) is not the S637-2 cell.
- NBA legs placed after tip hit 0.846 against a 0.901 ask (156 legs, date z −1.49).
- The pool's `sharp_age_min` is the cache file's mtime age (`prewarm_pool.py:598`), not the book's update time, and the prop cache may be up to 720 min old.
  - This report's `book_unverified` feature (§6.1) therefore uses the per-market Odds API `book_last_update`, not `sharp_age_min`.

The pattern across sports: **the market price at the moment of placement is the probability everywhere.** What differs by sport is *which event should trigger a re-quote or a hold*:
- NBA: an Out in the game.
- NHL: the goalie confirmation and the tape state.
- NFL/NCAAF: a QB change, detected as an ITT drop.
- MLB: lineup and pitcher confirmation.
- NCAAB: none for live tickets, because the sport is excluded.

### 4.2 Staleness by sport (T1–T1g), and the one-sided-book correction

**T1 — hit − last mid by age of the last pre-tip quote (80–99¢, all widths).** Full table in `res_t1_quote_age.json`.

| Sport | 0–30 min | 30–90 | 90–240 | > 240 min | All legs (Brier at mid) |
|---|---|---|---|---|---|
| NBA | −0.74 (z −0.82, 2,150) | +0.35 (0.71, 4,620) | −0.38 (−0.44, 1,914) | **−4.02 (−2.07, 898)** | −0.45 (z −1.13, 9,582; 0.10416) |
| NCAAB | −1.02 (−0.84, 1,203) | −0.12 (−0.20, 5,038) | +0.53 (0.76, 2,347) | +0.95 (1.16, 1,673) | +0.10 (0.23, 10,261; 0.08083) |
| NHL | +3.79 (0.97, 109) | +2.08 (1.68, 667) | +0.85 (0.59, 519) | −3.40 (−1.36, 254) | +0.89 (0.88, 1,549; 0.10007) |

**T1b/T1d — dropout vs whole-game staleness.** "Dropout" means the leg went stale while its game kept being quoted. Raw, NBA dropouts were −1.99 pp (z −2.19, 2,449 legs) and whole-game-stale NBA legs were +1.52 (363). G_DROP on NBA+NHL props (game lag > 180 min) was −4.08 pp, z −2.91 by game and −2.25 by date, over 1,401 legs, 168 games and 18 dates, with Brier 0.13225 against 0.09947 for the rest. The halves are −5.56 to Dec 14 and −1.75 after. NCAAB dropouts go the other way (+1.62, z 2.42, 1,394), which fits a model that dropped out because it was overconfident (CLA-460) while the market was right.

**T1e–T1g — the width check changes the answer.**

| Cell | Legs | Hit − last mid (pp) | z |
|---|---|---|---|
| G_DROP, all widths | 1,401 | −4.08 | −2.91 |
| G_DROP, width ≤ 5¢ | 1,339 | **−1.18** | −1.33 |
| … NBA / NHL, width ≤ 5¢ | 1,040 / 299 | −1.39 / −0.47 | −1.39 / −0.23 |
| NBA age > 240, width ≤ 5¢ | 859 | **−0.79** | −0.74 |
| NHL age > 240, width ≤ 5¢ | 231 | +1.50 | 0.71 |
| **One-sided book** (bid < 0.30, anchor = ask): NBA | 87 legs, 16 games | hit 34.5% vs 92.9 | −2.75 |
| … NHL | 24, 9 games | 45.8% vs 97.2 | −2.50 |
| … NCAAB | 44, 16 games | 79.6% vs 95.1 | −1.32 |
| Width 5–10¢ (two-sided): NBA / NCAAB | 252 / 1,030 | +1.26 / −0.24 | 0.61 / −0.18 |
| Width > 10¢: NCAAB | 251 | +6.52 | 2.62 |

Reading:
- **Age is not the hazard in any sport once the book is two-sided.** The NBA > 4 h gradient goes from −4.0 to −0.8.
- **The hazard is the one-sided book.** When makers pull their bids (typically because news has landed), the CLA-470 anchor reads a resting 93–99¢ ask as the probability. These legs hit 34–80%. Of the 13 NHL 1+ point YES dropouts (`res_t1d_prop_gate.json`), the 11 with a 97–99¢ anchor all have a bid under 30¢, and 8 of them lost. A one-sided book is the **fastest news signal available on Kalshi**. It should be treated as a veto, not priced.
- At placement, `fast_parlay_placer.py` already drops any leg with spread > 0.08, so a one-sided book cannot reach a live ticket through the placer. The exposure is in research anchors (`cal_p` built on `ask if bid < 0.30`), pool builds, pre-bet snapshot audits, manual placements (CLA-577: the manual path skips the injury check) and Dabble, which has no Kalshi book at all.
- CLA-607/608/611/627's age gradients were measured without a width filter. They should be re-read as "mostly one-sided books" until someone re-runs them with width ≤ 5¢.

### 4.3 Kalshi drift by sport (T2, T2b)

Legs with a fresh last quote (age ≤ 90) and ≥ 120 min of quote history. Hit − first mid (rl0) and hit − last mid (rl1), in pp.

| Sport | d ≤ −3¢ | −3 to −1¢ | flat ±1¢ | +1 to +3¢ | ≥ +3¢ | All: Brier first → last |
|---|---|---|---|---|---|---|
| NBA | rl0 −5.70 / **rl1 −0.97** (252) | −0.75 / +0.80 (867) | −0.25 / −0.26 (1,841) | +1.80 / +0.17 (1,351) | +4.80 / **−0.56** (536) | 0.10236 → **0.10146** (4,847) |
| NCAAB | −8.54 / **+0.47** (924) | −3.83 / −2.16 (660) | −0.03 / −0.09 (1,081) | +1.65 / −0.14 (1,278) | +6.17 / **−0.31** (2,015) | 0.09322 → **0.08997** (5,958) |
| NHL | −0.10 / **+4.44** (137, z 1.63) | +4.49 / **+6.21** (202, z 3.39) | +0.46 / +0.50 (255) | +3.47 / +2.07 (85) | 4 legs | 0.08500 → 0.08578 (683) |

Walk-forward momentum (T2b, prior dates only):

| Sport | Legs / games / dates scored | λ | OOS ΔBrier vs last mid | z |
|---|---|---|---|---|
| NBA | 4,457 / 86 / 14 | ≈ +0.02 | +0.00010 | +2.29 (hurts) |
| NCAAB | 4,649 / 510 / 15 | +0.02 to −0.05 | +0.00004 | +1.06 |
| NHL | 529 / 76 / 11 | ≈ −1.07 | −0.00065 | −1.09 |

- **NBA and NCAAB:** drift passes through fully. Refreshing from the first quote to the last improves Brier by 0.0009 (NBA) and 0.0033 (NCAAB). No momentum term helps. This matches CLA-602/604/607/628.
- **NHL points:** when the NO mid falls (the market starts to fear a point), the earlier price is the better forecast. That is S637-2. It overlaps S544-2 (NHL points NO 80–85¢ +6.3 pp) and CLA-616's "DK up / Kalshi flat" lag lead. It is shadow only, and it applies only to NO ceilings. Player NO ceilings are not allowed on live Kalshi tickets (`fast_parlay_placer.py:369-370`), so its only near-term use is Dabble "less" ranking and future research.

### 4.4 Sharp-book total steam by sport (T3)

| Sport | Games | Open→close slope of (final − close) | t | Notes |
|---|---|---|---|---|
| NCAAB (DK) | 2,233 | −0.058 | −0.47 | Moves of 3+ pts (814 games): +0.006, t 0.05. To Dec 10: −0.154 (t −1.13); after: +0.337 (t 1.15). |
| NFL (Odds API consensus) | 801 (2024–26) | +0.045 | +0.32 | Moves of 2+ (484): +0.056 (t 0.39). 2026 only (229): +0.284 (t 1.18). |
| NHL (DK) | 317 | — | — | The total line moved in only 56 games (17.7%); the move is mostly in the juice. Over rate 52.1%. |

- **Tail mass after steam (NCAAB, the booster-class view):** finals landed 15+ above the close in 18.7% of steam-up-3 games and 18.9% of steam-down-3 games, against 16.2% when the line was flat; 15+ below in 19.2% / 17.4% / 17.4%. A big move adds about 1.5–2.5 pp of tail mass **on both sides** (se ≈ 1.9 pp, not significant). So after big steam, an extreme tail-total NO is slightly less safe whichever way the line moved. It is a variance effect, not a direction effect.
- **NFL level note (not steam):** NFL finals averaged +1.29 pts above the close (SD 12.9, 801 games, t ≈ 2.8); 2026 alone was +1.28 (t ≈ 1.5). This matters for NFL "NO Over extreme" boosters. It is outside the brief's family and gets logged as look 128 of the ledger for a future NFL tail brief, not acted on.

---

## 5. Per-sport live/sharp gate card

All actions are **REQUOTE / HOLD / VETO**; none shifts the leg probability. "Requote" means fetch a fresh Kalshi book and re-run every standing rule on it. Timing is in PT; sources are in brackets. Items marked *unverified* are general knowledge, not measured in this repo.

| Sport | Odds API / sharp feed use | News timing and hold | Staleness gates (pre-bet) | Live in-game | Gate or boost by leg class |
|---|---|---|---|---|---|
| **NBA** | Book snapshot ≤ 10 min old and ≥ 4 books, else `book_unverified` (log only). DK game-line moves → requote props in that game; never shift. | Any Out/Doubtful in the game stamped after our quote → REQUOTE. HOLD 20 min after the stamp (Kalshi lags ESPN 10–20 min, CLA-114). Final build T−30 to T−10 min (last tracker quote median 48 min pre-tip, CLA-602). | VETO one-sided (bid < 0.30) and width > 5¢ in research anchors and audits (placer already ≤ 8¢). Quote ≤ 20 min old at build; age alone is not a veto (§4.2). G_DROP → VETO unless the leg is in the latest pool build. | Halftime normal re-price allowed for research rows. VETO open 3PM YES floors at half (64% vs 85¢). Tape ≤ 60 s, quote ≤ 20 s. | `*PROT` star floors: 96¢+ only; requote after any teammate Out. Right-tail breakouts: no steam boost (VAC leads WF t ≤ 2.17). Tail-total NO boosters: one per game; requote after a big total move. |
| **NHL** | DK total moves rarely change the line (17.7% of games); read the juice. DK up with Kalshi flat → shadow flag S616. | Goalie confirmation required (HOLD until confirmed); goalie wait 4+ h after crews post ~5.5 h pre-start (CLA-620). Dabble: wait for the ~2:30 PM PT goalie/injury report (standing order). | Same width/one-sided vetoes (24 one-sided legs hit 46%). Quote ≤ 20 min. | Poisson pregame-mid re-price at P1/P2 for points NO only. From 57:00: state and quote ≤ 20 s (CLA-622). Freeze 90 s after any goal (tape lags, CLA-619). SOG legs HOLD when ESPN and NHL counts disagree. | No `*PROT` series exists. NO Over 9.5 boosters: goalie, xG and referee filters stay as filters. S637-2 / S544-2 ranking only (Dabble "less"). |
| **NFL** | ITT drop ≥ 2.5 vs open → HOLD (QB change alarm, 22/32). Pinnacle ≤ 20 min old inside T−3 h (CLA-591). Total drop ≥ 1.5 → shadow flag on YES rushing/receiving floors (CLA-600). | HOLD 20 min after any QB stamp. Final build after inactives (~T−90 min, *unverified*). Never backtest on ESPN NFL injury stamps (85% post-kick). | Width/one-sided vetoes. Quote ≤ 20 min. | **In-game Kalshi legs BLOCKED** (−11 to −23 pts vs ask). Halftime models research only. | `*PROT` YES 96¢+ (sub-96 NFL PROT 0.76–0.90 hit, CLA-452). Total/spread NO boosters: one per game, weather filter, NFL level note in §4.4. |
| **NCAAF** | Same as NFL (no NCAAF study; inherit the ITT alarm for QB changes and opt-outs). | Opt-outs/QB news → HOLD 20 min (*unverified* timing). | Width/one-sided vetoes. | BLOCK in-game (no study). | No `*PROT` series. Bowl spread NO caution (10/13, −12.8 pp in CLA-544). Totals/team totals only as independent boosters. |
| **MLB** (2027) | Kalshi K-ladder: use the last pre-game mid (CLA-629). Weather already priced at the close (CLA-631). | Lineup and probable-pitcher confirmation → HOLD until posted (*timing unverified*). | REQUOTE if quote > 90 min old (CLA-629; re-check with width ≤ 5¢ first). Width/one-sided vetoes. | End-of-5 re-price calibrated (research only). | No `*PROT` series today. Run the CLA-544 §5 MLB plan (500 offered legs vs mid) before any MLB leg goes live. |
| **NCAAB** | Research and placebo only. | — | Width vetoes apply to research anchors (44 one-sided legs hit 80% vs 95%). | No tape. | **Off live Kalshi tickets (standing rule).** Keep as the placebo arm for S637-2/S544-1. |

---

## 6. Implementable output

### 6.1 Feature definitions

| Feature | Definition | Threshold |
|---|---|---|
| `p_leg` | mid if bid ≥ 0.30 else ask (unchanged) | — |
| `one_sided` | bid < 0.30 on the leg's side | VETO in research anchors, audits, Dabble cross-checks |
| `width` | ask − bid at the decision quote | > 0.05 → VETO in research; placer keeps its 0.08 |
| `quote_age_s` | decision time − leg's last quote time | > 1,200 s → REQUOTE |
| `game_lag_s` | (latest quote time over the game's legs) − leg's last quote time | > 10,800 s and not in latest pool → VETO (G_DROP) |
| `kalshi_drift` | last mid − first mid over the pre-tip history | NHL NO, −0.03 < d < −0.01 → flag S637-2 |
| `news_after_quote` | ESPN/official stamp for own player, teammates or opposing starters later than `quote_ts` | REQUOTE |
| `news_hold` | decision time − latest such stamp < 1,200 s | HOLD |
| `itt_move` | current team implied total − open (books) | NFL/NCAAF ≤ −2.5 → HOLD |
| `total_move` | current game total − open | NFL/NCAAF ≤ −1.5 → flag S600 on YES yardage/reception floors |
| `book_unverified` | now − max(per-market Odds API `book_last_update`) > 600 s, or < 4 books (NFL: Pinnacle > 1,200 s inside T−3 h). Never use the pool's `sharp_age_min`, which is cache-file age (CLA-635) | log only |
| `tape_age_s`, `live_quote_age_s` | in-game state age and Kalshi quote age | NBA/NFL/NCAAF/MLB 60 / 20 s; NHL 20 / 20 s; NFL in-game always VETO |
| `goalie_confirmed`, `lineup_confirmed` | NHL starting goalie / MLB lineup posted | HOLD until true |

### 6.2 Pseudocode (pre-bet, shadow)

```
for leg in pool(slate):                                   # core-6 only; NCAAB rows research-only
    hard_rules(leg)                                       # *PROT on YES props; PROT YES >= 0.96; no player NO on Kalshi
    if one_sided(leg) or width(leg) > 0.05: VETO          # T1g: 155 legs, 34-80% hit at a 93-97c anchor
    if game_lag(leg) > 3h and leg not in latest_pool: VETO  # switch player/game; never a tighter rung
    if news_hold(leg) or itt_alarm(leg) or goalie/lineup unconfirmed: HOLD
    if quote_age(leg) > 20 min or news_after_quote(leg) or game_lag(leg) > 3h: REQUOTE then re-run all rules
    if leg.in_game: apply sport live row (sec. 5); NFL/NCAAB in-game VETO
    flags = shadow flags (S637-2, S616, S600, book_unverified)      # logged, no effect
    write_shadow(leg, action, reasons, flags, p_leg)                 # live_effect = "none"
after placement: snapshot = shadow row + order fill; post-mortem joins outcome and tags misses with
    {ONE_SIDED, STALE_QUOTE, G_DROP, NEWS_AFTER_QUOTE, ITT_ALARM, LIVE_TAPE_STALE, NONE}
```

Ticket construction stays the same: when a gate vetoes a leg, **switch to a different player or game**. Never drop to a tighter rung on the same player when the safer rung is capped. Re-quote the whole ticket after any swap, because the best maker can leave (GB-145 §3, finding 3). Dabble stays at **exactly 16 legs**: a vetoed leg is replaced, never removed.

### 6.3 Prototype

`CLA-637_scripts/cla637_by_sport_live_gate.py` (unexecuted, standard library only).
- It holds the §5 thresholds in a `CFG` dict per sport and a `gate()` function that returns `(action, reasons, shadow_flags)`.
- A writer emits one `cla637.live_sharp_by_sport.v1` row per leg, and `--score` prints hit − `p_leg` by sport × action/flag/reason with game-clustered z.
- Validation before use: map `legs637.jsonl` to the pool schema and check that the G_DROP cell reproduces `res_t1d_prop_gate.json` (raw) and `res_t1e_prop_gate_tight.json` (width ≤ 5¢).

### 6.4 Shadow-output schema (`cla637.live_sharp_by_sport.v1`)

```json
{
  "schema": "cla637.live_sharp_by_sport.v1",
  "built_at": 1799000000,
  "slate_date": "2027-01-03",
  "ticker": "KXNBAPTSPROT-27JAN03DETCHI-CHIJGIDDEY3-10",
  "side": "yes",
  "sport": "nba",
  "game_key": "27JAN03DETCHI",
  "ask": 0.97, "bid": 0.96, "width": 0.01, "one_sided": false,
  "p_leg": 0.965, "p_leg_source": "mid",
  "quote_age_s": 340, "game_lag_s": 0, "in_latest_pool": true,
  "kalshi_drift": 0.012,
  "news": {"last_stamp_ts": null, "news_after_quote": false, "hold_until_ts": null},
  "book": {"snap_ts": 1798999700, "n_books": 9, "itt_move": -0.5, "total_move": 1.0, "book_unverified": false},
  "live": {"in_game": false, "tape_age_s": null, "live_quote_age_s": null},
  "confirm": {"goalie_confirmed": null, "lineup_confirmed": null},
  "action": "PASS",
  "reasons": [],
  "shadow_flags": [],
  "live_effect": "none",
  "outcome": null,
  "miss_tag": null
}
```

### 6.5 Promotion criteria

Nothing here goes live without Blaine's explicit yes. The research-only hold of Dec 27 applies.

1. **Forward only:** start with the first unsealed slate after Blaine lifts the Dec 27+ seal. Nothing in this report counts toward promotion.
2. **Vetoes (one-sided / width / G_DROP)** are safety rules. To propose them for the research anchors and for audits, they need at least 300 forward vetoed legs over at least 60 games, with vetoed legs hitting ≥ 3 pp under `p_leg` (game-clustered t ≥ 3.0), **and** passed legs not worse than `p_leg` (t > −1). For the placer itself, no change is proposed (`--max-spread 0.08` already covers one-sided books).
3. **Shadow leads (S637-2 NHL drift reversion; S616, S600 flags)** need walk-forward ΔBrier z ≤ −3 against the last mid on at least 1,000 forward legs over at least 25 dates, the same sign in both halves, and an NCAAB placebo that is not significant. Today S637-2 is z −1.09.
4. **Width re-check of earlier briefs:** before any quote-age rule from CLA-607/608/611/627/629 is proposed, re-run it with width ≤ 5¢ and two-sided books only.
5. **Ledger:** record the 127 looks (plus the NFL level note) under family `live_sharp_by_sport`, with S637-2 as the only survivor carried forward.

---

## 7. Impact on winning each leg

| Goal | Effect of this spec |
|---|---|
| Protected star floors (`*PROT` YES, NBA/NFL) | No probability change. Requote after any in-game Out; HOLD 20 min; switch player if the 96¢+ rung disappears or goes one-sided. |
| Right-tail breakouts | No steam boost in any sport. Vacancy/creator leads stay shadow (WF t ≤ 2.19). |
| Independent extreme tail-total/spread boosters | Big book steam adds ~2 pp of tail mass on both sides (NCAAB), so prefer flat-line games when choosing among equal asks. NHL boosters need goalie confirmation. One booster per game. |
| Dabble 16-leg accuracy | Dabble has no Kalshi book. Cross-check each Dabble leg against the matching Kalshi book and drop/replace legs whose Kalshi side is one-sided or whose player has news after the last check. Always end with 16 legs. |
| Combo multiplier efficiency | Requote the full ticket after any swap. Independent legs are still paid 99–101%; a near-certain or one-sided leg can drive away the best maker (GB-145). |
| Pre-bet / post-mortem audit | Add `one_sided`, `width`, `quote_age_s`, `game_lag_s`, `news_after_quote`, `itt_move` and `tape_age_s` to the immutable pre-bet snapshot, and tag each miss with one `miss_tag` (§6.2). Stakes stay as Blaine requests, in dollars; nothing here changes sizing. |

---

## 8. Limitations

- **Tracker coverage.** The tracker covers NBA props, NCAAB lines and NHL points only. NFL, NCAAF and MLB staleness and drift could not be tested here; their rows come from earlier briefs or are inherited.
- **G_DROP is selected.** The logger's own eligibility rules (model ≥ 0.70, not Out/Doubtful) define dropouts. A dropout leg has no later quote, so I cannot show what a fresh quote would have said. CLA-114 says the tracker stops within 15 min of an Out.
- **One-sided books are few:** 155 legs in 41 game-clusters, with large clustered SEs (z −1.3 to −2.75). The effect is huge but the counts are small.
- **NHL drift** rests on 683 legs and 11 walk-forward dates.
- **Book totals** are game-level closes, not 5-minute paths. The Odds API archive has featured lines every 30–60 min and props only at the close (CLA-114), so prop-level sharp-book latency remains unmeasured.
- **§4.1** quotes sub-agent-read summaries of 42 reports and was not re-derived. CLA-630/632/634/635 were not on disk.
- **Not executed:** the Python prototype.

---

## 9. Files

- Report: `research/claude_architect/reports/cla-637_live_and_sharp_market_integration_by_sport.md`
- `research/claude_architect/reports/CLA-637_scripts/`:
  - Notes: `README.md` (programs and field guide).
  - Extracts: `rows.jsonl`, `legs637.jsonl`.
  - Staleness results: `res_t1_quote_age.json`, `res_t1b_dropout_vs_outage.json`, `res_t1c_dropout_splits.json`, `res_t1d_prop_gate.json`, `res_t1e_prop_gate_tight.json`, `res_t1f_width_robustness.json`, `res_t1g_wide_split.json`.
  - Drift results: `res_t2_drift_buckets.json`, `res_t2b_drift_wf.json`.
  - Book steam results: `res_t3_ncaab_total_steam.json`, `res_t3_nfl_total_steam.json`.
  - Prototype: `cla637_by_sport_live_gate.py` (unexecuted).
- Production line numbers refer to `research/live_snipe/fast_parlay_placer.py` as read at 06:10 PT, Dec 28.
