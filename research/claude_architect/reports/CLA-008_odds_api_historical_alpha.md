# CLA-008: Odds API historical dataset — sharp-book dispersion, steam and calibration study

- **Author:** Claude Architect (Worker 2), 2026-12-26 PT.
- **Dataset state when read:** harvester running, Phase 2 on NBA 2025-26 (manifest 12:41 PT, file counts about 12:52 PT).

## 0. Read this first

**No parquet query was executed in this run.** The parallel runner started this session without a Bash allow-list, so every `python3`, `jq` and `sed s///` call was refused; only read-only text commands (`cat`, `ls`, `rg`, `head`, `sed -n`) ran. The brief's four questions therefore get three kinds of answer here, and each number is labelled:

| Label | Meaning |
|---|---|
| **[V]** | Read directly in this run from a file (source code, logs, manifest, raw probe JSON, prior reports) |
| **[C]** | Computed by hand here from [V] inputs; arithmetic shown or reproducible |
| **[E]** | Projection from [V] unit costs with stated assumptions |
| **[H]** | Hypothesis or design, not evidence |
| **[U]** | Outside fact from memory, not verified |

What the report does deliver:

1. **A verified audit of what the dataset can and cannot answer.** As harvested it holds no Kalshi rows, no Pinnacle quotes in any prop or alternate ladder, no outcomes, and no T-60 snapshot outside football in Phase 2 (§2). Three of the brief's four questions cannot be answered from it without the joins and pulls in §5–§6.
2. **A small hand-computed sample** from the raw probe responses: one snapshot, 7 pregame NBA games, 12 books (§3). It is an illustration with n = 7, not an estimate.
3. **Six analysis scripts**, written but **untested**, that produce every table the brief asks for once someone can run Python (§7). They live in `research/claude_architect/reports/CLA-008_scripts/` because the write guard allows no other location.
4. **A credit plan** built from the harvester's own measured costs (§6). Two findings are time-critical:
   - Phase 2 is under-budgeted by roughly 2×. At current settings the 1.0M cap is reached part-way through NCAAB, so NCAAF and MLB history are never pulled [E].
   - Phase 3 (prop ladders) has not started and is set to pull `regions=us`, which excludes Pinnacle. Changing one parameter before it starts adds Pinnacle at no extra cost; doing it afterwards costs up to about 0.6M credits [E].

**Runner fix needed [V]:** `research/claude_architect/run_claude_parallel.py` builds its `claude -p` command with `--permission-mode acceptEdits` only. `run_claude_architect.py:201-206` passes `--allowedTools "…,Bash(python3 *),…"`; the parallel runner does not, so any brief that needs DuckDB will fail the same way. Re-queue the execution half of this brief (C8-01 in §7) after that is fixed, or hand the scripts to Freebuff.

---

## 1. Prior evidence that sets expectations [V]

From `research/freebuff_runs/MASTER_FINDINGS.md`, `research/forward_tracker/report_2026-12-26.md` and CLA-006 §1. Every prior sharp-gap, steam and CLV study in the repo ended NO EDGE; the cells below are the ones this dataset could change.

| Study | Result | Why the new dataset matters |
|---|---|---|
| FBQ-068 (`MASTER_FINDINGS.md:594-597`) | Main-line props: hit_over − no-vig = −1.57 pp [−2.04, −1.11], n = 87,400. "Sharp" fair (BetOnline, Bovada) −1.64 pp. Sharp-minus-retail +0.07 pp | "Sharp" there meant BetOnline and Bovada. No Pinnacle or Circa existed in `odds_hist.db` (`:1737`) |
| GH-013 (`:1752-1756`) | Per-book de-vig ECE 0.005 on main lines. **80–98% per-book support was n = 119** "because odds_hist lacks far alt-line coverage" | One NBA season of `close_alts` is 987,427 rows over 1,331 games (harvest log). The thin cell becomes the best-powered one |
| FBQ-697 (`:5225-5229`) | NBA alt-ladder YES 80–95c, n = 83,314, 1,272 games: only a heavy-juice shade beat the de-vigged close (dBrier +0.00043 / +0.00034); nothing passed against real Kalshi asks | Suggests books over-price the favourite side of deep rungs. §5 tests this with clustered CIs |
| FBQ-274 (`:2180-2185`) | Only 46 event gaps ≤ 60 min in `odds_hist.db`; "6h/12h/18h grid cannot resolve 15–90 min lag" | Featured snapshots are on a 5-minute grid; follow-up F1 (§6.4) buys the dense path |
| FBQ-297 (`:2291-2295`) | Early (>12h) NBA CLV +2.6c / +3.3c over placebo, BH q = 0.084, not stable across folds | Open → close exists for all Phase 2 games, but "open" is T-24h only |
| FBQ-115 (`:878-881`) | Book-ladder NB2 loses to de-vigged fair at far rungs; book-ladder shape transferred to Kalshi is worse at far rungs | Do not expect book ladders to out-predict Kalshi at far rungs by default |

**Our baseline forecasts against Kalshi, 80–95% region [V]** (`report_2026-12-26.md`, 31,249 graded legs, 955 games, seed-mixed, game-clustered CIs):

| Slice | n | Hit | Mean model p | Mean ask | Hit − ask | Hit − model |
|---|---:|---:|---:|---:|---|---|
| Price band 0.80–0.85 | 4,182 | 0.811 | 0.805 | 0.821 | −1.0 pp [−2.3, +0.2] | +0.6 pp [−0.6, +1.8] |
| Price band 0.85–0.90 | 5,441 | 0.862 | 0.846 | 0.871 | −0.9 pp [−1.8, −0.0] | +1.6 pp [+0.6, +2.5] |
| Price band 0.90–0.95 | 6,489 | 0.913 | 0.890 | 0.920 | −0.8 pp [−1.6, +0.0] | +2.2 pp [+1.4, +3.0] |
| Model band 0.80–0.85 | 4,853 | 0.824 | 0.825 | 0.828 | −0.4 pp [−1.5, +0.7] | −0.1 pp [−1.3, +1.0] |
| Model band 0.85–0.90 | 5,873 | 0.870 | 0.875 | 0.875 | −0.5 pp [−1.4, +0.4] | −0.5 pp [−1.5, +0.4] |
| Model band 0.90–0.95 | 6,519 | 0.909 | 0.925 | 0.922 | −1.3 pp [−2.1, −0.5] | −1.6 pp [−2.5, −0.8] |

Two readings. The Kalshi ask over-prices 80–95c legs by about 0.8–1.0 pp before the fee. Our model is over-confident where *it* says 0.90–0.95 (−1.6 pp) and under-confident where the *price* says 0.85–0.95 (+1.6 to +2.2 pp); those are the same regression effect seen from two sides, not two edges. **A book-derived fair value earns a place only if it is calibrated to better than about ±1 pp in this band.** §5.2 shows the dataset can measure that.

---

## 2. Dataset audit

### 2.1 Inventory [V]

Sources: `data/odds_api_historical/manifest.json` (12:41 PT), `research/odds_api_backfill/harvest.log`, directory listings.

| Phase / sport | Events | Featured calls | Snapshot files | Close files | Open files | Credits |
|---|---:|---:|---:|---:|---:|---:|
| P1 NBA (Dec 15–26) | 78 | 118 | 96 | 78 | 78 | 19,780 |
| P1 NFL | 20 | 39 | 37 | 20 | 20 | 6,010 |
| P1 NHL | 65 | 127 | 85 | 65 | 65 | 14,640 |
| P1 NCAAB | 373 | 256 | 165 | 373 | – | 25,314 |
| P1 NCAAF | 22 | 65 | 64 | 22 | – | 5,028 |
| P2 NBA 2024-25 | 1,331 | 1,805 | 1,464 | 1,331 (`close_alts`) | – | 135,220 |
| P2 NBA 2025-26 | 1,327 found | in progress | | | | |
| MLB, Phase 3 | not started | | | | | |

- Rows reported by the manifest: Phase 1 2,962,696; Phase 2 so far 3,185,143. The brief's "2.37M" is already out of date.
- Credits: 205,992 spent by the harvester, **4,793,385 remaining** at 12:41 PT. Ceiling 2.4M, floor 1.5M.
- Row density [C]: NBA close props + ladders 354,586 rows / 78 events = 4,546 per event. NBA 2024-25 `close_alts` 987,427 / 1,331 = 742 per event.

### 2.2 Schema [V] (`harvest_historical_odds.py:342-343, 423-425`)

- `game_snapshots`: `sport, phase, snapshot_ts, requested_date, event_id, commence_time, home_team, away_team, bookmaker, book_last_update, market, market_last_update, outcome, description, point, price`. Markets `h2h, spreads, totals` (plus `h2h_lay` from exchanges). American odds. All timestamps are ISO strings.
- `event_odds`: same plus `kind` and `player`; one file per (event, kind), one snapshot each.
- `targets`: `sport, event_id, commence_time, role, requested_date, snapshot_ts`.

### 2.3 Thirteen structural facts that constrain the analysis

| # | Fact | Evidence | Consequence |
|---|---|---|---|
| S1 | **No Kalshi rows.** Featured pulls use `regions=us,eu`; the probe lists 35 book keys, none of them Kalshi, Polymarket, Novig or ProphetX | `:535`; `_probes/probe_nba_game.json` [V] | Every Kalshi comparison needs an external join (§4.3, script q05) |
| S2 | **No Pinnacle in props or alternate ladders.** Event odds are pulled with `regions=us`; all four event probes show 8–10 US books and no Pinnacle | `:395`; `probe_nba_event.json`, `nfl_event.json`, `nhl_event.json`, `mlb_event.json` [V] | "Pinnacle vs soft on alt ladders" is unanswerable as harvested. Fix in §6.2 |
| S3 | **Circa, BetOnline and LowVig are present.** Circa appears in 7 of 9 events in the featured probe and in NBA, NFL and NHL event odds; it posts NBA props by T-2h | same probes [V] | Clears CLA-006 issue B3 for Circa. BookMaker is absent |
| S4 | **"open" is a fixed lag**, T-24h (T-96h football), not the first posted line | `:287-292` | Label it `T-24h`. Do not call results "opener CLV" |
| S5 | **Opening props walk forward** (T-24h, then 12, 8, 6, 3, 1h) until a player market appears, so `kind=open` mixes lead times. In the three probes for one NBA game: 5 books had props at T-12h, 8 at T-6h, 9 at T-2h | `:386-390`; `probes/open_*.json` [V] | Always condition on the row's own `snapshot_ts`, never on the kind name |
| S6 | **No T-60 role in Phase 2 outside football** | `:512` | Open → T-60 → close exists only for NFL/NCAAF seasons and the Dec 15–26 window |
| S7 | **"close" is 1–6 minutes before scheduled tip.** The API returns the last 5-minute snapshot at or before T-60s; snapshots land at :00:36, :05:36, … | file names such as `snap_20261220T230536Z` [V] | Fine as a close. Stated so nobody reads it as T-0 |
| S8 | **Snapshots include in-play games.** The 22:55Z probe carries Toronto–Houston (tip 20:42Z) with live prices; Pinnacle Phoenix −1007 vs DraftKings −416 in a game then in progress | `probe_nba_game.json` [V] | Filter `snapshot_ts < commence_time` on the row. All scripts do |
| S9 | **`commence_time` is revised by the API** (20:42:00Z above, not a scheduled time) | same [V] | Role targets use the discovery-time value. q01 table 7 measures the drift |
| S10 | **Each book's quote has its own age.** In the probe, DraftKings' `last_update` was 138 s before the snapshot, Circa's 25 s, Pinnacle's 7–26 s | same [V] | Apparent Pinnacle "leads" of a few minutes can be feed latency. Lead-lag under about 10 minutes is not identified |
| S11 | **No outcomes in the dataset** | schema | Calibration needs a results file (§5.3) |
| S12 | **About one featured call in five returns a snapshot already on disk.** NBA 2024-25: 1,805 calls, 1,464 files, 341 duplicates = 20,460 credits. Phase 1: 158 of 605 calls (26%) = 9,480 credits | harvest log vs `ls` counts [V][C] | Requests one minute apart (a 7:10 tip's close and an 8:10 tip's T-60) hit the same 5-minute snapshot. Fix in §6.2 |
| S13 | **Ladder depth is book-dependent.** DraftKings' NBA alternate-total ladder in the probe runs 207.5 to 251.5 and tops out at −1040 (91.2% with vig) | `probe_nba_event.json` [V] | The 90–95% band may be thin at some books; q02 table B3 counts it |

---

## 3. Question 1: pricing dispersion

### 3.1 What can be answered

| Comparison | Status |
|---|---|
| Pinnacle vs US books, moneyline / spread / total, at T-24h, T-60 (where it exists) and close | **Answerable now**: q02 Part A |
| Cross-book dispersion on alternate spread/total ladders (US books plus Circa, BetOnline) | **Answerable now**: q02 Part B |
| Pinnacle vs US books on alternate ladders and props | **Not answerable** (S2) until the pull in §6.2 |
| Any book vs Kalshi | **Not in the dataset** (S1). q05 joins the Dec 15–26 window to the forward tracker |

### 3.2 Hand-computed sample: one snapshot, 7 pregame NBA games [V][C]

Snapshot `2026-12-20T22:55:36Z` from `_probes/probe_nba_game.json`. Proportional de-vig of the moneyline, probability of the listed team. **n = 7 games at one instant. Nothing here generalises; it shows what the tables in q02 will look like and catches method errors.**

| Game (min to tip) | Team | Pinnacle | DraftKings | Circa | DK − Pin | Circa − Pin |
|---|---|---:|---:|---:|---:|---:|
| CLE–UTA (14) | CLE | 0.7287 | 0.7256 | 0.7117 | −0.31 pp | −1.70 pp |
| MIA–SAC (14) | MIA | 0.8536 | 0.8523 | 0.8623 | −0.13 | +0.87 |
| ATL–OKC (74) | ATL | 0.4976 | 0.4967 | 0.5108 | −0.09 | +1.32 |
| NOP–SAS (74) | SAS | 0.7782 | 0.7816 | 0.7827 | +0.34 | +0.45 |
| BOS–DET (134) | BOS | 0.7517 | 0.7556 | 0.7612 | +0.39 | +0.95 |
| MIL–GSW (134) | GSW | 0.5973 | 0.5918 | 0.6040 | −0.55 | +0.67 |
| LAC–IND (254) | IND | 0.6315 | 0.6234 | 0.6211 | −0.81 | −1.04 |
| **Mean absolute gap** | | | | | **0.37 pp** | **1.00 pp** |

Mean moneyline overround in the same 7 games [C]: Pinnacle 2.49%, Circa 3.63%, DraftKings 4.13%.

Lines against Pinnacle [V]:

- **Totals.** DraftKings was 0.5 higher than Pinnacle in 4 of 7 games and never lower (237.5 vs 237.0, 233.5 vs 233.0, 225.5 vs 225.0 twice). Circa differed by 0.5 in 3 of 7, in both directions. Pinnacle posts whole and half numbers; DraftKings posted only halves here. Whether retail totals sit systematically above Pinnacle is hypothesis **H-T1 [H]**; q02 table A4 tests it.
- **Spreads.** Leaving aside the pick'em game (next paragraph), DraftKings was identical to Pinnacle or 0.5 away in all six; Circa in five of six, a full point off on CLE (−7.5 vs −8.5).

All 12 major books on the one near-pick'em game (ATL–OKC, T-74m) [C]: no-vig P(ATL) ran from 0.4925 (BetRivers) to 0.5108 (Circa) for eleven books, a 1.8 pp range. BetMGM stood alone at 0.5368 (ATL −130 against a market near −105), **3.9 pp above Pinnacle**, with its spread price off in the same direction.

**What the sample says about method, which does generalise:**

1. **Raw line gaps mislead near pick'em.** DraftKings showed ATL −1.5 and Pinnacle ATL +1.0, a nominal 2.5-point disagreement, while their moneyline no-vig prices agreed to 0.09 pp. A "≥ 1.0 point" trigger would have fired on nothing. Compare books on no-vig probability restated at a common number (q02 `dp_equiv`, and table A5 isolates |line| ≤ 1.5).
2. **Economically relevant gaps are rare and book-specific.** Against the roughly 2.7 pp hurdle in CLA-006 §5.3, one quote in this snapshot qualified (BetMGM on one game). q02 table A2 reports the share of quotes ≥ 2 pp and ≥ 3 pp from Pinnacle by book; table A3 repeats it on quotes under 120 s old, because a stale feed row looks exactly like a soft line (S10).
3. **A half-point of total is small at the rungs we trade.** DraftKings' own ladder for ATL–OKC moves 1.38 pp of raw implied probability per point between its 80% and 91% rungs (−404 at 215.5 to −1040 at 207.5, 8 points for 11.07 pp) [C]. That matches the 1.3 pp per point CLA-006 §5.3 derived from an assumed σ = 18, the first data check of that table. The 0.5-point retail-vs-Pinnacle total gap seen above is therefore worth about 0.7 pp at an 85% rung, a quarter of the hurdle.

### 3.3 Tables q02 will produce (pre-declared)

- A1 overround by book, sport, market at close. A2 gap to Pinnacle by sport × role × market × book: mean, mean absolute, p90, share ≥ 2 pp and ≥ 3 pp, share with a different line. A3 same on fresh quotes. A4 signed total-line gap. A5 pick'em spreads.
- B1 ladder rungs by favourite-side band (0.75–0.80 … 0.95+): count, books per rung, overround, cross-book SD, p90 range, share with range ≥ 3 pp. B2 leave-one-out bias per book in 0.80–0.95 (which books price the favourite side high). B3 ladder depth per book. B4 pp per point by band. B5 ladder price at Pinnacle's closing number against Pinnacle's own no-vig price.
- C1 main-prop dispersion at the same player-line. C2 Circa and BetOnline minus retail. C3 raw range on alternate prop ladders (vig in, since many are one-sided; q01 table 14 measures how many).

---

## 4. Question 2: open → T-60 → close movement, and Kalshi lag

### 4.1 What the dataset supports

- **Pinnacle and every listed book, T-24h → close** for all Phase 2 games; **T-60 as well** for football and Dec 15–26.
- **A denser free path than the three roles.** Each bulk call returns every listed game, so a game also appears in snapshots requested for other games that day. On 2026-12-20 the NBA folder holds 11 snapshots (00:05 … 03:05, then 19:05, 19:35, 20:05, 20:35, 21:05, 22:05, 23:05 UTC) [V]. A 03:10Z tip is therefore observed at about T-8h, T-7.5h, T-7h, T-6.5h, T-6h, T-5h, T-4h as well as its own roles. q03 table M4 uses all of them; M4b counts how many each game gets.
- **Nothing on Kalshi** (S1), and nothing finer than 5 minutes.

### 4.2 One observed case, for orientation only [V][C]

ATL–OKC total, 2026-12-20. At T-74m Pinnacle held 229.5 with the Under shaded (Over +101 / Under −113, no-vig Over 48.4%); DraftKings held 229.5 at 49.7%; Circa, Bovada and Fanatics were already at 229.0. In the T-10m event probe DraftKings' alternate ladder lists Over 229.5 at −102 and has no 228.5 rung between 227.5 (−123) and 229.5, which is how a main line of 228.5 appears. So DraftKings' number fell about one point in the hour after Pinnacle's price was already leaning that way. One game; the main line at T-10m is inferred from the ladder gap, not read.

### 4.3 Estimators (q03)

| Table | Estimator | Reads as |
|---|---|---|
| M1 | Pinnacle absolute move T-24h → close in pp at the closing number, and in line points; share ≥ 2 pp, ≥ 5 pp, ≥ 1 point | How often a move is large enough to matter at a rung |
| M2 | Share of the full move complete by T-60; correlation of early and late moves | Continuation vs reversal |
| M3 | Through-origin regression of each book's later move on its gap to Pinnacle at the earlier time (`beta_soft`), and of Pinnacle's later move on the same gap (`beta_pin`); event-clustered bootstrap; permutation placebo | Pinnacle leads a book if `beta_soft` is well above `beta_pin` |
| M4 | Pinnacle absolute pp per hour by time-to-tip bucket, all snapshots | Where repricing concentrates |
| M5 | Same-book, same-rung ladder move from the open ladder to the close ladder (Dec 15–26, US books) with share above the 2.7 pp hurdle | Whether alt rungs move enough to trade at all |

Pre-declared reading of M3: "Pinnacle leads book B" requires `beta_soft − beta_pin` with a 95% interval above zero in both the T-24h → close and (where available) T-60 → close windows, on quotes under 120 s old, with the placebo near zero.

### 4.4 Where Kalshi lags sharp repricing: not answerable yet

This is the one untested cell CLA-006 §1.1 identified, and this dataset does not fill it. Three things are missing:

1. **A sharp path dense enough to time a move.** Three roles per game cannot date a move to better than an hour. Follow-up F1 (§6.4) buys every 5-minute snapshot from T-3h to tip for Dec 2–26.
2. **A Kalshi path on the same clock.** The repo's Kalshi quote log is on a 30-minute cadence (`research/model_continuous/quote_time_log/README.md`); 1-minute candlesticks must be pulled from Kalshi after the fact (CLA-006 §5.5, retention unverified [U]).
3. **A sharp price at the Kalshi rung at the earlier time.** Ladders exist only at close, later than any pregame Kalshi quote. Follow-up F2 adds ladders at T-180 and T-60.

What q05 can do today, for Dec 15–26, is level comparison, not lag: Kalshi mid and ask against book no-vig at the same rung (K2), and the only look-ahead-free cut available, Pinnacle's T-60 moneyline against Kalshi quotes logged after that snapshot (K3). The kill test and its gates stay exactly as CLA-006 §5.6 wrote them; this report supplies the pull that feeds it.

---

## 5. Question 3: calibration of book no-vig prices on 80–95% rungs

### 5.1 State of evidence

No calibration number for the new dataset exists yet: no query ran and the dataset has no outcomes. The best prior is FBQ-697 (favourite side of deep NBA rungs slightly over-priced by the de-vigged close) on a source with thin far-rung coverage, plus the tracker table in §1.

### 5.2 Power [C]

Rungs within a game are strongly dependent, so the unit is the game. For a rung near 0.85, SE = √(0.85 × 0.15 / games):

| Sample | Games | 95% half-width |
|---|---:|---:|
| NBA 2024-25 only (on disk now) | 1,331 | ±1.9 pp |
| NBA, three seasons | about 3,050 | ±1.3 pp |
| NCAAB, two seasons, if ladders are posted for most games | about 11,000 | ±0.7 pp |

Spread and total ladders, and both tails, add some independent information, so realised intervals should be somewhat tighter. **NBA alone cannot resolve a 1 pp miscalibration; NCAAB can.** That is a second reason the Phase 2 cap must not cut NCAAB short (§6.1).

### 5.3 Design (q04)

- **Outcomes:** a results file built by Freebuff from read-only exports (not from a live database). `data/cbb/closing_coverage.json` shows NCAAB finals exist for 6,243 / 6,292 / 6,300 / 2,757 games across seasons 2024–2027 [V]. The join is by normalised team names and US slate date, and **aborts below 95% match** per sport.
- **Primary endpoint (pre-registered):** hit − no-vig on favourite-side rungs in [0.80, 0.95), consensus of ≥ 2 books, proportional de-vig, 2,000-draw event-clustered bootstrap, seed 20261226.
- **Secondary:** bands 0.80–0.85, 0.85–0.90, 0.90–0.95; power de-vig; one rung per game-market-side nearest 0.875 (so deep ladders do not dominate); each book alone; Pinnacle vs retail Brier on closing moneylines; re-estimated σ per sport to replace the assumed values in CLA-006 §5.3.
- **Against our baseline and Kalshi:** q05 K4 scores book no-vig, Kalshi mid and `model_p` on the same settled legs with Kalshi mid in [0.80, 0.95), with paired Brier differences. This covers Dec 15–26 only, about 12 dates, so under CLA-006 §8 it is labelled TOO SHORT whatever it shows.

### 5.4 Decision rule

| Outcome of the primary endpoint | Action |
|---|---|
| |hit − no-vig| ≤ 1 pp with the interval inside ±1.5 pp, in two seasons | Book-ladder consensus qualifies as a `sharp_derived` price source (CLA-006 §5.8) for display and gating. Still no edge claim |
| Favourite side over-priced by > 1 pp, interval excluding 0, both seasons | Fit a shrinkage map on season 1, test on season 2; use the mapped price. This would confirm FBQ-697's shade |
| Unstable sign across seasons or sports | Do not use ladder prices as a fair value; fall back to Pinnacle main line plus our own dispersion model |

A calibrated book price is a measuring stick. It becomes money only if Kalshi asks sit more than fee plus half-spread away from it at the time of the quote, which is the Phase 0 test, not this one.

---

## 6. Question 4: credits

### 6.1 Phase 2 will hit its cap early [V][E]

Measured unit costs from the manifest:

| Item | Measured |
|---|---|
| Featured bulk call (`h2h,spreads,totals`, `us,eu`) | 60 credits |
| NBA 2024-25 season, T-24h + close + alt ladders | 135,220 credits = 101.6 per game |
| Close props + ladders per game | NBA 100, NFL 120, NHL 69, NCAAF 50, NCAAB 27 |
| Opening props per game | NBA 62, NFL 62, NHL 38 |
| Phase 1 all-in per game | NBA 254, NFL 301, NHL 225, NCAAF 229, NCAAB 68 |

Projection of Phase 2 at current settings [E]. Calls per game come from Phase 1 ratios scaled to two roles (three for football); game counts are approximate; treat each row as ±30%.

| Sport (harvest order) | Seasons | Projected credits | Cumulative |
|---|---|---:|---:|
| NBA | 2024-25, 2025-26, 2026-27 to Dec 14 | 311K | 311K |
| NFL | 2.75 seasons | 93K | 404K |
| NHL | 2 + part | 327K | 731K |
| NCAAB | 2 + part | 617K | **cap reached about 270K in** |
| NCAAF | 3 | 216K | not pulled |
| MLB | 3 | 693K | not pulled |
| **Total** | | **about 2.26M** | cap 1.00M |

Phase 3 (close props + ladders; NBA, NFL, NHL current and prior season, MLB 2026) projects to about 0.60M against its 1.15M cap [E]. So the harvester as configured ends near 1.67M spent with about 3.3M of this month's credits unused and half of Phase 2's intended history missing.

### 6.2 Two harvester changes, in order of urgency

Both are edits to `research/odds_api_backfill/harvest_historical_odds.py`, which is owner or OpenCode work, not mine. The harvester is live; apply at a sport boundary and let the checkpoint resume.

**Change A — name the books instead of the regions.** The repo's own notes record that ten named bookmakers bill as one region (`research/FREE_ODDS_SOURCES.md:264`, with Pinnacle named alongside US books at `:289`).

| Call | Now | Proposed | Effect |
|---|---|---|---|
| Event odds (props, alt ladders) `:395` | `regions=us` | `bookmakers=pinnacle,circasports,betonlineag,draftkings,fanduel,betmgm,williamhill_us,betrivers,fanatics,bovada` | **Same cost, adds Pinnacle** to every ladder and prop pull. Drops BetUS and MyBookie (seen in the MLB probe) and any other US-region book outside the ten |
| Featured `:302-304` | `regions=us,eu` (60) | the same ten books, or swap one for `lowvig` (30) | **Halves featured cost.** Drops about 25 European retail books that no study here uses |

Phase 3 has not started. If Change A lands first, Pinnacle ladders for two seasons cost nothing extra. If not, a Pinnacle-only supplement later costs up to about 605K (every Phase 3 game again, 10 credits per market Pinnacle returns) [E]. Whether the historical endpoints bill named books the same way as the live ones, and which prop and alternate markets Pinnacle returns historically, are both **[U]**; probe F0 below settles each for under 150 credits.

**Change B — stop paying twice for one snapshot (S12).** Before a featured call, reuse any stored response whose `[timestamp, next_timestamp)` interval contains the requested time. Both fields are in every response (seen in the probes) but `next_timestamp` is not stored today. Saving: 19% of featured calls on the NBA season measured, 26% in Phase 1 [V][C].

Combined effect on the remaining (non-NBA) Phase 2 [E]: featured share about 1.52M falls to about 0.62M (× 0.5 × 0.81), ladders unchanged at about 0.43M, so all of Phase 2 lands near **1.35M instead of 2.26M**. Raise the Phase 2 cap from 1.0M to 1.4M; with Phase 3 near 0.6M the total stays about 2.0M, inside the existing 2.4M ceiling, and every sport completes.

### 6.3 Budget left for follow-ups [E]

About 5.0M − 2.0M = **3.0M** after a completed harvest. Whether unused credits roll past the billing date is [U]; if they do not, everything below should be queued this cycle.

### 6.4 Ranked follow-up pulls

Costs assume Change A (30 per featured call). Double the featured figures if it is not made.

| Rank | Pull | Why | Credits [E] |
|---|---|---|---:|
| F0 | **Four probes.** (a) featured historical call with ten named books: does the cost header read 30? (b) event odds with `bookmakers=pinnacle`, all NBA prop and alt markets, one Dec game: which come back? (c) one featured call naming `kalshi,polymarket,novig,prophetx`: are exchange and prediction-market books served, and historically? (d) repeat (b) for NHL, NFL, NCAAB | Decides Changes A and F6 for almost nothing | < 500 |
| F1 | **Dense sharp path where Kalshi quotes exist:** every 5-minute featured snapshot from first tip − 3h to last tip, Dec 2–26, NBA + NHL + NCAAB daily and NFL game days. About 324 calls a day plus about 800 NFL calls | The only input that can test minute-scale Kalshi lag (CLA-006 §5.6). NCAAB carries the trigger count: about 1,900 of the roughly 2,300 games | 267K |
| F2 | **Ladders and props with Pinnacle at T-180, T-60, T-30** for the same dates (NBA, NHL, NFL; NCAAB alt lines at T-60 only) | Gives a sharp price at the Kalshi rung *before* the Kalshi quote, removing the look-ahead that limits q05 | 152K |
| F3 | **T-60 role for NBA, NHL, NCAAB, MLB** in Phase 2 seasons. After Change B most T-60 times coincide with another game's close snapshot | Completes T-24h → T-60 → close for every sport | ≤ 100K |
| F4 | **30-minute grid, T-3h to tip**, 2025-26 and 2026-27, NBA + NHL + NCAAB | Steam signatures at a resolution FBQ-274 said was missing, over a full season | 320K |
| F5 | Extend F1 back to 2026-10-28, the start of the real-ask panel | More dates for the lag test. Only worth it if Kalshi 1-minute candles are still retrievable for those dates [U] | 250K |
| F6 | Add exchange books to F1 if probe (c) succeeds | A Kalshi series on the *same* snapshot clock would remove the clock-alignment problem entirely | 267K |

Tier A (F0–F2) is about **420K** and is the recommendation. Tier B (F3, F4) adds 420K. Tier C (F5, F6) adds about 520K and depends on probes. All three tiers total about 1.36M, leaving about 1.6M unallocated for the live 60-second capture pilot in CLA-006 (about 0.72M a month).

Expected size of the F1 test [H]: CLA-006 §5.6 needs ≥ 200 triggers over ≥ 60 games and ≥ 14 dates. With about 2,300 games in the window, that requires roughly one game in eleven to show a Pinnacle move worth ≥ 2.7 pp at an 85% rung inside T-3h. q03 table M1 (share of games with a ≥ 1-point or ≥ 2 pp move T-60 → close) estimates that rate from data already on disk. **Run q03 before buying F1; if the rate is under about 5%, F1 cannot reach power and F4 is the better purchase.**

---

## 7. Scripts and task cards

All in `research/claude_architect/reports/CLA-008_scripts/`. In-memory DuckDB over parquet and JSONL; no database file is opened (the harvester's `checkpoint.sqlite` included); nothing is written. **None has been executed. Expect small fixes on first run; `show()` prints a failed query and continues.**

| Script | Produces | Inputs beyond the dataset |
|---|---|---|
| `q00_env.py` | Library versions, file counts, schemas | – |
| `cla008_common.py` | Views `gs, tg, ev, eo`; tables `feat, fr, lad`; de-vig, cluster bootstrap | – |
| `q01_inventory_qa.py` | 14 gate tables: coverage, role lags, in-play rows, tip drift, quote age, duplicate calls, one-sided ladders | – |
| `q02_dispersion.py` | §3.3 tables A1–A5, B1–B5, C1–C3 | – |
| `q03_movement.py` | §4.3 tables M1–M5 | – |
| `q04_calibration.py` | §5.3 tables S, C1–C5 | `--results` file (schema in the docstring), optional `--teammap` |
| `q05_kalshi_join.py` | K0 mapping, K1 rung coverage, K2 Kalshi − book, K3 clean T-60 moneyline, K4 calibration, K5 diagnostic | `research/forward_tracker/log.jsonl`, `results.jsonl` |

Run order: `python3 research/claude_architect/reports/CLA-008_scripts/q01_inventory_qa.py`, then q02, q03, q05, and q04 once a results file exists.

Task cards (IDs provisional; the queue owner assigns FBQ numbers):

| ID | Tier | Task | Acceptance | Stop rule |
|---|---|---|---|---|
| C8-01 | Freebuff | Run q00–q03, fix first-run errors, save outputs as markdown beside the scripts | q01 gates pass: zero close snapshots after tip; Pinnacle present for ≥ 95% of close roles; in-play rows filtered; table 9 shows about 341 duplicate calls for NBA season 2024 | Any gate fails: report and stop before q02 |
| C8-02 | Owner / OpenCode | Probes F0, then Changes A and B in the harvester at a sport boundary; raise Phase 2 cap to 1.4M | Cost header reads 30 on a featured call; a Phase 3 file contains `pinnacle` rows; no key in any log | Probe (a) reads 60: keep regions for featured, still apply A to event odds if (b) returns markets |
| C8-03 | Freebuff | Build the results file (NBA, NCAAB first) from read-only exports; run q04 | ≥ 95% event match per sport; primary endpoint reported with event-clustered interval for two seasons separately | Match < 95%: fix names, never loosen the join |
| C8-04 | Freebuff | Run q05 for Dec 15–26 | ≥ 95% Kalshi events mapped per sport; K2–K5 carry the look-ahead label; result labelled TOO SHORT | Mapping < 95%: add aliases only |
| C8-05 | Owner | Buy Tier A (F1, F2) after C8-01 reports M1 | M1 trigger rate ≥ 5% of games | Rate < 5%: buy F4 instead |
| C8-06 | Freebuff | Phase 0 lag study on F1 + F2 + Kalshi candles, per CLA-006 §5.6, PREREG first | CLA-006 gates unchanged | CLA-006 kill rule |

Multiplicity: q02 and q03 are descriptive and gate nothing. q04 has one primary endpoint. q05 gates nothing. Anything that looks like an edge in a secondary table is a hypothesis for a new pre-registered test, not a finding.

---

## 8. Known weaknesses of this report

- **No parquet was read.** Everything quantitative about the dataset itself comes from the harvest log, manifest and directory listings. The dispersion numbers come from one snapshot in the probe files, computed by hand; an arithmetic slip is possible and q02 will supersede them.
- **The scripts are untested.** Likely trouble spots: type unification across marker files in `event_odds`, ICU time-zone casts in q05, NCAAB name matching (expected to need an alias table), and the assumption that alternate prop ladders are mostly one-sided.
- **The Phase 2 projection** rests on Phase 1 call ratios from a 12-day December window and rough game counts. The direction (cap binds before NCAAF and MLB) is robust to ±30%; the exact point is not.
- **Unverified [U]:** historical billing of named bookmakers; Pinnacle's historical prop and alternate coverage; whether the API serves Kalshi or other exchange books at all; credit rollover; Kalshi 1-minute candle retention. Web access was not used; the earlier architect runner disallowed it and I treated that as still in force.
- **Linear restatement at a common line** (`dp_equiv`) uses main-line slopes from assumed σ. It is adequate within a point or two of the main number and wrong at key numbers in football. q04 re-estimates σ; a margin PMF (CLA-002 §4.7) should replace the linear form for NFL and NCAAF.
- **Not done:** no production file, database, daemon or git state was touched. The only files written are this report and the scripts directory beside it.
