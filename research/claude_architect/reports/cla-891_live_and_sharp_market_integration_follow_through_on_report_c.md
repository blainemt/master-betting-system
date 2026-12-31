# CLA-891: Live and sharp-market integration of the teammate-Out / absence family (follow-through on CLA-791, pass 3)

**Run:** 2026-12-30, Worker 7. **Type:** research, spec and prototype. Nothing here is live.

**What I did not do:** edit production code, place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, touch a daemon, commit, or push.

**Holdout:** every graded row is on a game dated Dec 26, 2026 or earlier. The two new game extracts filter the ESPN game date before writing anything (`date < 2026-12-27T08:00Z`). NCAAB absences end Dec 23, the stamped NCAAB book captures end Dec 15, and the NBA extract ends Dec 25. The pool files read for §5.4 and §8 (builds from Dec 26 19:19 to Dec 29 23:53 PT) hold **quotes and status stamps only**; no outcome for a game on or after Dec 27 was opened.

**Tooling:** `python3` needed approval in this runner, so every number comes from inline jq. `CLA-891_scripts/absence_live_891.py` mirrors the programs and was **not executed**.

**Evidence tags:** [M] measured here · [R] from a named earlier report · [P] proposed, not tested.

## Executive summary

CLA-791 closed the absence family on calibration grounds and CLA-841 closed it on placed tickets. Neither asked the live question: **is an absence already in the sharp line and in the Kalshi quote at the moment we would place, and does any timing or staleness check turn it into a gate or a boost?** This pass answers that with four new data sources: DraftKings open and close totals joined to the NCAAB leg panel, stamped DraftKings captures from 40 to 5 minutes before tip, a Kalshi-ladder implied total at the last quote, and a 296-game NBA game table with as-of absences.

**Verdict: 0 promotions. Absence flags stay log-only in the live layer. The live layer should re-read prices and own-player status; it should never tilt, veto or boost a leg because a teammate or opponent is out.**

1. **NBA books absorb big absences; NCAAB books barely move** [M].
   - NBA, 121 games with a 30+ mpg regular out: the total moved −0.99 points from open to close (t −3.50), and the final total landed +1.30 points from the close (t 0.83). The close is unbiased.
   - NCAAB, 72 such games: the total moved −0.07 (t −0.23) against +0.48 in no-absence games, and the final total landed −2.19 from the close (t −1.31).
2. **One lead appeared and then failed its as-of test** [M]. H891-1: NCAAB big absence **and** a flat book (close within 1 point of open).
   - With the close-based flag: +11.5 pp toward the under on 170 legs in 31 games (t 3.04); final total −6.34 points from the close (t −2.28). Walk-forward Brier 0.10947 → 0.10367 (t 2.07), log loss better.
   - The close is not known when we quote. With an **as-of** flag (Kalshi-ladder implied total at the last quote against the DraftKings open), the walk-forward gain is gone: Brier 0.12008 → 0.11994 (t 0.05), **log loss worse** (0.4073 → 0.4389), and the 95c+ bucket is harmed.
   - With stamped book lines 35 minutes before tip (Dec 4–14 only), flat against moved is −8.5 against −2.4 points, a contrast of t −1.34.
   - The effect sits in nine deep unders on Dec 5–12. From Dec 15 the flagged games land +0.67 points from the close (12 games).
   - **NBA does not replicate it**: 39 big-absence flat-book games land +0.24 points from the close (t 0.09).
3. **Kalshi quotes do not drift on absences** [M]. NCAAB near-the-money total legs move +0.2c toward the under between first and last quote in big-absence games (t 0.40). NHL points NO mids drift −0.5c with a top teammate out and −0.4c without. The residual at the first quote equals the residual at the last quote in every class.
4. **Kalshi lags the sharp book by a fixed amount that has nothing to do with absences** [M]. At the last tracker quote (median 88 minutes before tip) the Kalshi ladder has taken 81% of the eventual open-to-close book move (79.5% in big-absence games). When the book ends 2+ points lower, Kalshi sits +0.69 to +0.84 points above the close in every absence class.
5. **The own-player status stamp on pool rows is too old for a news check** [M]. Across 215 pool builds, 31.5% of *PROT YES rows carry a fetch stamp, all on Dec 29. Its age at build has a median of 150 minutes and reaches 1,411; 8 of 63 stamped builds are within 30 minutes. ESPN snapshots on disk are a median 120 minutes apart. Production's `leg_policy_v2` already vetoes Out through Day-To-Day and requires a stamp no older than 6 hours; 41 of the 63 stamped builds pass that rule with a stamp more than 30 minutes old, and the age check is skipped for a leg with no model probability.
6. **An executed shadow stage** (`cla891.absence_live.v1`) ran on the latest pool: 242 legs → 135 blocked by the NCAAB live bar, 57 *PROT floors held for a stale or missing own-status stamp, 6 boosters held for no sharp stamp, 44 passed with absence fields logged.

This pass adds 12 ledger rows (142 looks). The family is at about 453 looks, so Holm needs p < 0.00011 (|z| ≳ 3.9). The best leg cell is t 3.04, post hoc and on a look-ahead flag.

The live leg rules for Kalshi 100x–1000x (Protected Picks on, *PROT YES at 96c+) and Dabble 16 are unchanged.

---

## 1. What this pass adds

| Question | CLA-791 / CLA-841 | CLA-891 |
|---|---|---|
| Is the absence in the sharp line? | Not tested | Open-to-close total move and final-total residual by absence class, NCAAB (696 games) and NBA (296 games) |
| Absence × steam | Not tested | 3×3 grid (absence class × book move), leg level and game level; one lead (H891-1) taken through walk-forward |
| As-of information | Oracle absence; mid at last quote | As-of book flag built two ways: Kalshi-ladder implied total at the last quote, and stamped DraftKings captures 35 minutes before tip |
| Timing | Not tested | When books move (open → T−35 → T−5), Kalshi quote drift from first to last quote, Kalshi-to-close lag |
| Feed staleness | CLA-708 [R]: ESPN detection lag median 128 min | Snapshot cadence to Dec 30; own-status stamp age across 215 pool builds |
| Other sports | NHL TOI absences (legs, tail totals) | NHL quote path; NBA game-level replication with rebuilt as-of absences |
| Output | Shadow fields for post-mortems | An ordered live layer with thresholds, an executed jq stage on a real pool, and a shadow schema |

## 2. Data and definitions

**Absence (oracle, realised).** A *regular* played in at least 3 of his team's last 5 prior games and averaged at least 25 minutes in those appearances. A regular is *absent* if he logs no minutes in this game. Classes use the largest absent regular across both teams: **big** (30+ mpg), **small** (25–30), **none**. NCAAB uses CLA-752's `ncaab_abs.jsonl`; the NBA version is rebuilt here from ESPN box minutes with the same rule. This is the same oracle bound as CLA-752 and CLA-791: a null bounds any feed, a positive does not transfer to one.

**Book move.** `bm` = DraftKings close total − open total from the ESPN summary. No game moved exactly 1.5 points, so the buckets are **flat** (|bm| ≤ 1), **down** (≤ −2), **up** (≥ +2).

**Panels.**

| Panel | Rows | Window | Source |
|---|---:|---|---|
| NCAAB total legs × book × absence (`j891.jsonl`) | 7,228 legs, 696 games (72 big, 106 small, 518 none) | Dec 3–23 | CLA-643 `nc643.jsonl` (Kalshi first / hold / last mid, DK open and close, final total) joined to CLA-752 absences. The absence join matches CLA-752's leg file on 696 of 696 games |
| Kalshi implied total (`imp891.jsonl`) | 642 of 696 games at the last quote | Dec 3–23 | Per game, P(over) by rung from clean last mids (width ≤ 5c); linear interpolation to the rung where P(over) = 0.5 |
| Stamped book captures (`cap891.jsonl`) | 393 events, median 8 captures each | Dec 4–15 | `data/_guardian_close_capture/ncaab/*.jsonl`: DraftKings total and open with `fetched_at` and minutes to tip |
| NBA games × absence (`nba_abs891.jsonl`) | 296 games (121 big, 62 small, 113 none) | Oct 26–Dec 25 | `data/raw/nba_v2/summary/*.json`: box minutes, DK open and close total, final score |
| NHL points legs with first quote (`nhl891.jsonl`) | 1,451 legs | Dec 3–26 | CLA-791 `nhl_legs791.jsonl` joined to CLA-645 first-quote bid and ask |
| Pool builds | 215 builds, 35,496 *PROT YES rows | Dec 26 19:19 – Dec 29 23:53 PT | `data/prewarm_pool/pool_2026*.json`, quotes and status stamps only |

**Leg scoring.** Clean mid = (ask + bid)/2 with width ≤ 5c, at 85c or higher. Directional residual e = (hit − mid) × dir, with dir = +1 for NO (under) and −1 for YES (over), so a positive value means the game went under the market. Standard errors are clustered by game with a G/(G − 1) correction.

**Walk-forward.** The CLA-791 protocol, unchanged: sort tracker dates, first 3 are warm-up; for each later date estimate the flagged residual on earlier dates only, offset = clamp(r·G/(G + 30), ±5c), p′ = clip(mid + offset·dir, 0.50, 0.995). Report Brier, log loss, and a paired game-clustered t on the per-leg Brier change (positive = the tilt helped).

## 3. Does sharp steam absorb the absence? [M]

Game level, one row per game. "Residual" = final total − line.

| Sport | Class | Games | Open → close move (SE) | t | Mean \|move\| | Final − close (SE) | t | Under at close |
|---|---|---:|---|---:|---:|---|---:|---:|
| NBA | Big | 121 | **−0.99 (0.28)** | **−3.50** | 2.63 | +1.30 (1.57) | 0.83 | 57 of 121 |
| NBA | Small | 62 | −0.23 (0.30) | −0.75 | 1.74 | +1.03 (2.32) | 0.45 | 30 of 62 |
| NBA | None | 113 | −0.22 (0.35) | −0.63 | 2.38 | −2.05 (1.59) | −1.29 | 62 of 113 |
| NCAAB | Big | 72 | −0.07 (0.30) | −0.23 | 2.01 | −2.19 (1.67) | −1.31 | 42 of 72 |
| NCAAB | Small | 106 | +0.36 (0.26) | 1.36 | 2.25 | +3.36 (1.61) | 2.08 | 45 of 106 |
| NCAAB | None | 518 | +0.48 (0.10) | 4.64 | 1.88 | −0.50 (0.74) | −0.68 | 266 of 518 |

- **NBA.** The book takes about a point off the total when a 30+ mpg regular sits, and the close then shows no bias. This is the sharp line doing the work that the teammate-Out rules tried to do. It agrees with CLA-654 and CLA-708 [R]: teammate-Out news is priced at every timing.
- **NCAAB.** The book moves 0.55 points less upward in big-absence games than in no-absence games (t −1.74), and the residual toward the under is −2.19 points (t −1.31). This is the game-level twin of S752-1's +4.9 pp leg residual, with the same weak significance and the same non-monotone dose: small absences go **over** by 3.36 points (t 2.08).
- NCAAB books show an upward drift of about half a point from open to close across the whole slate. That is a property of the season's totals market, not of absences.

## 4. H891-1: big absence with a flat book

**Hypothesis (Devon).** If the book has not moved, the absence is not priced, so the under should win. The mirror says a down-move means it is priced and the edge is gone.

### 4.1 The cell [M]

Leg level, clean last mid at 85c+, directional residual in pp:

| | Book down (≤ −2) | Book flat (\|move\| ≤ 1) | Book up (≥ +2) |
|---|---|---|---|
| **Big** | −2.6 (112 legs, 18 games, t −0.42) | **+11.5 (170 legs, 31 games, t 3.04)** | +1.4 (104, 19; near all-hit) |
| **Small** | +4.6 (145, 24, t 1.02) | +2.5 (182, 37, t 1.21) | **−11.3 (226, 37, t −2.53)** |
| **None** | −0.6 (536, 93, t −0.26) | +1.1 (1,299, 246, t 0.85) | +1.8 (861, 158, t 1.19) |

Game level, final total − close in points:

| | Book down | Book flat | Book up |
|---|---|---|---|
| **Big** | −0.70 (20 games, t −0.22) | **−6.34 (31 games, t −2.28; 22 under)** | +2.50 (21, t 1.10) |
| **Small** | −0.73 (26, t −0.25) | −0.86 (39, t −0.39) | **+9.96 (41, t 3.52; 31 over)** |
| **None** | +1.43 (97, t 0.77) | −0.62 (251, t −0.60) | −1.41 (170, t −1.13) |

### 4.2 Sensitivity [M]

| Cut (big absence, leg level) | Legs | Games | Misses | Residual pp (SE) | t |
|---|---:|---:|---:|---|---:|
| Book move exactly 0 | 49 | 10 | 12 | +22.8 (10.7) | 2.13 |
| \|move\| ≤ 1 (H891-1) | 170 | 31 | 22 | +11.5 (3.8) | 3.04 |
| Move ≥ −1 ("not down") | 274 | 50 | 22 | +7.7 (2.4) | 3.19 |
| \|move\| ≥ 2 | 216 | 37 | 12 | −0.7 (3.2) | −0.21 |
| H891-1, Dec 3–14 | 100 | 19 | 20 | +17.1 (6.3) | 2.73 |
| H891-1, Dec 15–23 | 70 | 12 | 2 | +3.6 (1.7) | near all-hit |
| H891-1, NO (under) legs | 83 | 30 | 1 | +7.7 | near all-hit |
| H891-1, YES (over) legs | 87 | 31 | 21 | +15.2 (7.1) | 2.14 |
| H891-1 at the hold quote instead of the last | 162 | 31 | 19 | +10.5 (3.8) | 2.75 |

- The 21 YES misses fall in **10 games** (1, 1, 1, 2, 2, 2, 2, 3, 3, 4 per game). The YES floors went 34 of 53 in Dec 3–14 against a 90.7 mid, then 32 of 34 in Dec 15–23.
- Game level by half: Dec 3–14, 19 games, −10.76 points (t −3.09, 15 under). Dec 15–23, 12 games, **+0.67** (t 0.17, 7 under).
- The flagged games in date order show the cluster: nine games between Dec 5 and Dec 12 finished 13.5 to 34.5 points under the close. After Dec 15 the residuals are +8.5, +16.5, +16.5, +18.5, −19.5, −0.5, −2.5, −18.5, −9.5, +13.5, −10.5, −4.5.

### 4.3 Walk-forward with the close-based flag [M]

Offsets estimated on earlier dates ran 2.0c on Dec 6 and sat at the 5c cap from Dec 10.

| Set | n | Games | Hit | Mid | p′ | Brier mid → p′ | dB t | Log loss mid → p′ |
|---|---:|---:|---:|---:|---:|---|---:|---|
| **Flagged (big, flat)** | **148** | **26** | 87.2 | 91.2 | 91.1 | **0.10947 → 0.10367** | **2.07** | **0.3682 → 0.3348** |
| Flagged, NO | 72 | 25 | 98.6 | 91.2 | 95.1 | 0.01904 → 0.01503 | 2.69 | 0.1192 → 0.0856 |
| Flagged, YES | 76 | 26 | 76.3 | 91.2 | 87.3 | 0.19514 → 0.18764 | 1.39 | 0.6041 → 0.5709 |
| Flagged, Dec 6–14 | 78 | 14 | 78.2 | 91.2 | 91.0 | 0.18132 → 0.17131 | 2.03 | 0.5686 → 0.5140 |
| Flagged, Dec 16–23 | 70 | 12 | 97.1 | 91.2 | 91.2 | 0.02940 → 0.02830 | 0.66 | 0.1449 → 0.1351 |
| Flagged, 85–90c | 45 | 21 | 80.0 | 87.2 | 87.7 | 0.16229 → 0.15272 | 1.69 | 0.5082 → 0.4667 |
| Flagged, 90–95c | 79 | 26 | 87.3 | 91.9 | 91.7 | 0.11217 → 0.10618 | 1.70 | 0.3887 → 0.3468 |
| Flagged, 95c+ | 24 | 13 | 100 | 96.2 | 95.4 | 0.00152 → 0.00343 | **−2.76** | 0.0383 → 0.0481 |
| "Not down" variant | 252 | 45 | 92.5 | 90.9 | 90.9 | 0.06847 → 0.06550 | 1.78 | 0.2576 → 0.2381 |
| All test legs | 2,781 | 511 | 91.0 | 90.9 | 90.9 | 0.08065 → 0.08034 | 1.95 | 0.2936 → 0.2918 |

Unlike S752-1, this tilt improves both Brier and log loss. It still misses the bar: t 2.07 against 3.0, a harmed 95c+ bucket, and a second half at t 0.66.

### 4.4 The flag made as-of [M]

The close is published after we quote. Two as-of versions:

**(a) Kalshi-ladder implied total at the last quote** (median 88 minutes before tip). It lands within 1 point of the eventual close on 75.2% of games; its mean absolute distance is 0.72 points from the close and 1.69 from the open. Flag = big absence and |implied − open| < 1.5. The two flags agree on 80.5% of 642 games (53 flat only at the close, 72 flat only as-of).

| Set | n | Games | Hit | Mid | Brier mid → p′ | dB t | Log loss mid → p′ |
|---|---:|---:|---:|---:|---|---:|---|
| **Flagged, as-of** | **158** | **26** | 86.1 | 91.2 | **0.12008 → 0.11994** | **0.05** | **0.4073 → 0.4389** |
| NO | 78 | 25 | 92.3 | 91.2 | 0.07301 → 0.07528 | −0.46 | 0.2885 → 0.3631 |
| YES | 80 | 26 | 80.0 | 91.3 | 0.16598 → 0.16349 | 0.97 | 0.5231 → 0.5127 |
| Dec 6–14 | 83 | 14 | 75.9 | 91.4 | 0.20304 → 0.20369 | −0.12 | 0.6464 → 0.7104 |
| Dec 16–23 | 75 | 12 | 97.3 | 91.1 | 0.02828 → 0.02726 | 1.06 | 0.1427 → 0.1383 |
| 95c+ | 31 | 14 | 90.3 | 96.4 | 0.09014 → 0.09793 | −1.14 | 0.3410 → 0.5517 |

Game level with the as-of flag: 33 games, −5.21 points from the Kalshi implied total (t −1.86); Dec 3–14 −6.94 (t −1.74), Dec 15–23 −2.19 (t −0.67).

The NO side shows what changed. With the close flag the under legs went 71 of 72. With the as-of flag they went 72 of 78. Knowing the close removes games where the line moved in the last hour and a half, and those are the games that break under legs.

**(b) Stamped DraftKings line 35 minutes before tip** (Dec 4–14, 376 games, 31 big). The capture's open matches the summary's on 376 of 376 games, and the last capture (median 5 minutes before tip) is within 1 point of the summary close on 373.

| Big-absence games, Dec 4–14 | Games | Final − line (SE) | t | Under |
|---|---:|---|---:|---:|
| All, line at T−35 | 31 | −5.95 (2.53) | −2.36 | — |
| Flat at T−35 | 18 | −8.50 (4.04) | −2.11 | 13 |
| Moved at T−35 | 13 | −2.42 (2.07) | −1.17 | 8 |
| Flat at the close (same window) | 15 | −11.10 (3.88) | −2.86 | 12 |

Flat against moved at T−35 is a contrast of −6.08 points (SE 4.54, t −1.34). In this window every big-absence game leans under, so the flat-book condition adds little beyond the period.

### 4.5 Replication [M]

| Test | Sample | Result |
|---|---|---|
| **NBA**, big absence, flat book | 39 games | **+0.24 points** from the close (t 0.09), 17 under. Oct–Nov −1.18 (25 games), Dec +2.79 (14) |
| NBA, big, book down | 55 games | +3.32 (t 1.35) |
| NBA, two or more big regulars out, flat book | 11 games | −4.41 (t −1.00) |
| Placed NCAAB total contracts (CLA-841 panel) in flagged games | 20 contracts, 8 games, 2 misses | Not evaluable |
| NCAAB season before Dec 3 | — | Blocked: the ESPN summary folder now holds 343 files (it held 2,757 on Dec 26) and the CLA-044 season table was removed from disk. 9 lined games survive |

### 4.6 Maya's read

- **Look-ahead.** The headline cell conditions on the close. Made as-of, the walk-forward t falls from 2.07 to 0.05 and log loss turns worse.
- **One cluster.** Nine games in eight days carry it. The second half is +0.67 points at game level.
- **Look-elsewhere.** The 3×3 grid has a second cell of equal size with no mechanism: small absence with an up-move, +9.96 points (t 3.52). The chance that the largest of nine null cells reaches |t| 2.28 is about one in five.
- **The all-hit trap.** Cells with one or two misses (the NO side, the second half) print small standard errors and large t values. Read them as counts.
- **No cross-sport support.** NBA, where the mechanism should be cleanest, shows nothing.
- **Power.** The game-level SD is 15.5 points. A real −6.3 point effect needs about 54 flagged games for t 3; a −3 point effect needs about 240.
- **Decision.** Reject promotion. Keep H891-1a (the as-of version) as a log-only shadow field so the forward sample builds itself.

## 5. Timing and staleness

### 5.1 When books move [M]

Stamped DraftKings captures, Dec 4–14:

| Class | Games | Open → T−35 (SE) | T−35 → T−5 (SE) | Mean \|late move\| | Late move ≥ 1 point |
|---|---:|---|---|---:|---:|
| Big | 31 | −0.29 (0.34) | −0.06 (0.16) | 0.52 | 41.9% |
| Small | 45 | +0.62 (0.38) | +0.02 (0.09) | 0.29 | 24.4% |
| None | 300 | +0.32 (0.12) | +0.12 (0.03) | 0.31 | 27.7% |

Big-absence games see more late movement (13 of 31 against 27.7%, z about 1.5), with no direction on average. The residual is the same at T−35 (−5.95) and at T−5 (−5.89), so waiting for the late line does not recover anything.

### 5.2 Kalshi against the sharp close [M]

| Class | Games | Kalshi implied − close (SE) | When book ended 2+ lower | When book ended 2+ higher | Off by 2+ points |
|---|---:|---|---|---|---:|
| Big | 67 | +0.24 (0.11) | +0.84 (17 games, t 3.51) | −0.43 (19, t −2.50) | 6.0% |
| Small | 95 | +0.27 (0.10) | +0.77 (23, t 4.13) | −0.40 (36, t −2.66) | 3.2% |
| None | 480 | +0.08 (0.04) | +0.69 (91, t 7.93) | −0.50 (155, t −7.20) | 3.3% |

- Pass-through of the open-to-close book move into the Kalshi ladder at the last quote: **0.813** over 341 moved games, **0.795** over 36 big-absence moved games.
- The shortfall is the same in every absence class. It is the part of the book move that arrives after the last quote. A re-read of the bid and ask closes it; an absence rule does not.
- This agrees with the standing result that steam passes through to the mid one for one once the quote is refreshed [R CLA-113, CLA-643].

### 5.3 Kalshi quote path by absence [M]

Drift from first to last quote in cents. NCAAB: near-the-money total legs (first mid 15–85c), clean at both ends, at least 60 minutes apart, signed toward the under. NHL: points NO legs with a first mid of 50c or more, clean at both ends, at least 60 minutes apart, change in the NO mid.

| Sport | Class | Legs | Games | Drift, c (SE) | t |
|---|---|---:|---:|---|---:|
| NCAAB | Big | 48 | 17 | +0.2 (0.5) | 0.40 |
| NCAAB | Small | 74 | 34 | +0.3 (0.7) | 0.42 |
| NCAAB | None | 337 | 164 | −0.2 (0.2) | −1.04 |
| NHL | Top teammate out | 208 | 31 | −0.5 (0.2) | −2.92 |
| NHL | No top teammate out | 580 | 67 | −0.4 (0.1) | −4.76 |
| NHL | Top opponent out | 257 | 34 | −0.4 (0.1) | −2.81 |
| NHL | No top opponent out | 531 | 64 | −0.5 (0.1) | −4.84 |

Residual against the mid at each quote, 85c+:

| Cell | First quote | Hold quote | Last quote |
|---|---|---|---|
| NCAAB big (directional) | +3.0 (70 legs, 28 games) | +4.7 (378, 68; t 2.04) | +4.7 (386, 68; t 1.87) |
| NCAAB small | −6.0 (90, 34) | −2.6 (532, 97) | −2.6 (553, 98) |
| NCAAB none | +1.3 (296, 129) | +0.8 (2,506, 485) | +1.0 (2,696, 497) |
| NHL NO, top teammate out | +1.2 (77, 28) | — | +0.2 (71, 27) |
| NHL NO, top opponent out | −6.1 (104, 32; t −1.74) | — | −7.0 (104, 32; t −1.78) |
| NHL NO, neither | +3.1 (164, 34) | — | +1.8 (153, 34) |

- NHL points NO mids fall about half a cent between the first quote (8.6 hours out on average) and the last (140 minutes out), with or without an absence.
- No class shows a residual that shrinks as the quote gets later. There is no "stale quote after news" edge to harvest, and no extra staleness risk in absence games.

### 5.4 Injury feed cadence and the pool's own-status stamp [M]

**ESPN NBA injury snapshots on disk** (`data/raw/nba_v2/injuries/`, file-name stamps, Dec 14–30): 65 timed snapshots on 16 days. Median gap 120 minutes, 90th percentile 22 hours, longest 32.75 hours, 21 gaps over 6 hours. Inside the 2:30–6:20 PM PT window the median gap is 59 minutes. Snapshots resumed after the Dec 27 4:45 PM stop that CLA-808 recorded; the newest is Dec 30 12:22 AM.

**Own-status stamp on pool rows** (215 builds):

| Measure | Value |
|---|---|
| *PROT YES rows | 35,496 |
| Rows with `injury_fetched_at` | 11,187 (31.5%), all on Dec 29 (63 builds) |
| Stamp age at build, stamped builds | min 5, median 150, 90th percentile 1,323, max 1,411 minutes |
| Stamped builds with age ≤ 30 / ≤ 60 minutes / over 6 hours | 8 / 15 / 14 of 63 |
| Status values on the 31,897 rows that carry one | Not listed 26,924 · Active 3,217 · Day-To-Day 1,240 · Questionable 192 · null 324 |
| Game-line rows with an injury stamp | 0 of 185 in the latest build (0 of 8,972 in CLA-880 [R]) |

- The last build of Dec 29 (11:53 PM PT) stamped 56 of 57 *PROT floors with a fetch from 12:22 AM that morning, although five later snapshots were on disk by file name.
- 1,432 rows (4.5% of those with a status) were offered while the leg's own player was Day-To-Day or Questionable.
- With Kalshi lagging ESPN by 10–20 minutes [R CLA-114] and our detection lag at a median 128 minutes [R CLA-708], no archive-based news rule can fire in time. An own-status check needs a fetch at submit.

**What production already does** (`research/live_snipe/leg_policy_v2.py` lines 324–335 and `leg_policy_v2.json`, working-tree state at 3:27 AM PT Dec 30, read only):

| Production rule | Value | Measured against it |
|---|---|---|
| `veto_injury_status` | out, doubtful, questionable, day-to-day, gtd, injured reserve, suspended | Covers A1 and A3 below |
| `max_injury_age_h` (NBA props) | 6 hours | 14 of 63 stamped builds exceed it; **41 pass with a stamp over 30 minutes old**; 8 are within 30 minutes. Two players ruled Out passed it on Dec 29 [R CLA-871] |
| Age check when the leg has no model probability | Skipped (the loop breaks at line 327–328) | A fail-open path for model-less props |
| `max_sharp_age_min` (non-college game lines) | 60 minutes | Against a 5-minute feed |
| `injury_feed_sports` | NBA only | NHL, NFL, NCAAF and MLB props have no status stamp |

## 6. Live in-game state

- **No new in-play test was possible for this family.** NHL boxscores on disk carry no period scores, the NCAAB summaries with half scores were pruned, and in-play NHL quotes exist only for Dec 9–13 [R CLA-622].
- **What stands** [R]: live legs hit about 85% whatever the ask (live/sharp index); in-play legs on long tickets fill at 0.20 efficiency against 0.53 pregame (CLA-884); the score-path gap only refines the width block (CLA-837).
- **Rule.** An absence flag never grants in-play permission and never changes an in-play price. The one live-state check this family needs is on the leg's own player: a *PROT YES floor placed after tip requires the player to have entered the game on the live feed [P].

## 7. The live absence layer (`absence_live_v1`) [P]

The layer sits after pool build and before the placer's audit. It can only hold, re-quote or drop; it cannot add a leg or change p.

### 7.1 Inputs per leg at submit time T

| Input | Source | Freshness rule |
|---|---|---|
| Kalshi bid, ask, `quote_ts` | Pool row or GET | Re-read if `T − quote_ts` > 15 min. *PROT asks move more than 1c on 2.1% of rows per 15-minute step [R CLA-881] |
| Verified start | `sharp_commence_utc` or `game_tip_utc` | Fail closed if neither [R CLA-881] |
| Own-player status and `status_ts` | ESPN injuries fetch at submit; NHL lineup and goalie confirmation after about 2:30 PM PT | `T − status_ts` ≤ 20 min, inside the 10–20 minute Kalshi news lag |
| Team absence events | Same fetch: player, status, `first_seen_ts`, prior mpg or TOI rank | Logged only |
| Sharp line, open and as-of | The Odds API 5M feed: total and spread with `asof_ts`, book count | `T − asof_ts` ≤ 10 min (two feed cycles). From a pool row: (T − build time) + `sharp_age_min` [R CLA-883] |

### 7.2 Rules, in order

| # | Rule | Action | Basis |
|---|---|---|---|
| A0 | Sport outside the core 6; NCAAB on a live ticket; YES player prop that is not *PROT | BLOCK | Standing orders |
| A1 | Own player Out, Doubtful, Suspended or Inactive on a stamp ≤ 20 min old | DROP the leg; pick a different player | Already vetoed in production (§5.4). Self-absent legs are not scoreable (11 in CLA-791); a protected leg voids and shrinks the payout [R CLA-808] |
| A2 | *PROT YES floor with no own-status stamp, or a stamp older than 20 min, **whether or not the leg has a model probability** | HOLD and refetch (fail closed) | **New.** Tightens production's 6 hours to 20 minutes with one fetch at submit and closes the model-less skip. Same direction as CLA-871's R1/R2 [R] |
| A3 | Own player Questionable or Day-To-Day | HOLD until resolved | Already vetoed in production; kept. 4.5% of rows with a status. No graded test [P] |
| A4 | Any status change on either team with `first_seen_ts` > `quote_ts` | REQUOTE: re-read bid and ask, p = new mid | **New.** §5.2–5.3; G12 is re-quote only [R CLA-708] |
| A5 | Sharp total moved 2+ points, or spread 1.5+, since `quote_ts`; or sharp stamp older than 10 min on a booster | REQUOTE / HOLD | **New.** Tightens production's 60 minutes. §5.2: Kalshi trails moved games by about 0.7 points |
| A6 | Teammate or opponent absence flags, including `book_flat_asof` | LOG ONLY. p stays at the mid. No veto, no boost | §3–5; CLA-791; CLA-841's S841-0 |
| A7 | In-play leg | Defer to the in-play rules; for a *PROT floor require the player to have entered | §6 |

If a held *PROT floor's safer rung is at its exposure cap, the replacement is a different player, never a tighter rung on the same one.

### 7.3 Pseudocode

```
def absence_live_v1(leg, T, status, sharp, events):
    if leg.sport not in CORE6 or (leg.sport == "NCAAB" and LIVE):   return BLOCK
    if leg.is_player_yes and not leg.series.endswith("PROT"):       return BLOCK
    if leg.phase != "pregame":                                      return DEFER_INPLAY
    if leg.start_verified is None:                                  return HOLD_START
    if leg.is_player_leg:
        if status is None or T - status.ts > 20*60:                 return HOLD_OWN_STATUS
        if status.value in {"Out","Doubtful","Suspended","Inactive"}: return DROP_SELF_OUT
        if status.value in {"Questionable","Day-To-Day"}:           return HOLD_OWN_QUESTIONABLE   # production already vetoes
    if any(e.first_seen_ts > leg.quote_ts for e in events):         return REQUOTE_NEWS
    if sharp is None or T - sharp.asof_ts > 10*60:                  return HOLD_SHARP_STALE if leg.is_booster else PASS
    if abs(sharp.total_now - sharp.total_at_quote) >= 2.0:          return REQUOTE_STEAM
    if abs(sharp.spread_now - sharp.spread_at_quote) >= 1.5:        return REQUOTE_STEAM
    if T - leg.quote_ts > 15*60:                                    return REQUOTE_AGE
    log(abs_own_top, abs_opp_top, ncaab_big_abs, book_flat_asof)    # never changes p
    return PASS          # p_shadow = mid
```

## 8. Executed shadow stage on the latest pool [M]

The jq stage (`CLA-891_scripts/absence_live_v1.jq`, run inline) scored the Dec 29 11:53 PM PT pool: 242 legs (NBA 81, NCAAB 135, NCAAF 10, NHL 16), quotes only. It implements A0 to A3, the pregame and verified-start checks, and the sharp-stamp half of A5, which are the parts the pool's fields support. A1 and A3 did not fire because every own-status stamp failed the 20-minute age check first. `prod_decision` is `UNCHANGED` on every row.

| Decision | Rows | Detail |
|---|---:|---|
| `BLOCK_NCAAB_LIVE_BAR` | 135 | 84 spread NO, 41 tail-total NO, 10 moneyline YES |
| `HOLD_OWN_STATUS_STALE` | 56 | *PROT YES floors, all NBA; stamp 1,411 minutes old; games 976–1,096 minutes away |
| `HOLD_OWN_STATUS_REFETCH` | 1 | *PROT YES floor with no stamp |
| `HOLD_NO_SHARP_STAMP` | 6 | 3 spread NO, 2 team-total YES, 1 team-total NO |
| `PASS_ABS_LOG_ONLY` | 44 | 20 spread NO, 12 team-total YES, 11 team-total NO, 1 moneyline YES |

- 54 of the 57 *PROT floors are under 96c (`F_PROT_LT96`), so the standing 96c rule already removes them; 3 are at 96c+.
- 43 rows are wider than 4c (`F_WIDTH_GT4`).
- Every row carries `F_ABS_NOT_STAMPED`: the pool has no team-absence field, so A4 and A6 cannot be evaluated from the pool alone.
- The pool's `sharp_age_min` is 0.0 on all 154 stamped rows because this was a fetching build; 88 rows have no sharp stamp. At placement the sharp age is (now − build time) + `sharp_age_min` [R CLA-883]. The pool carries a sharp probability, not the sharp total at quote time, so the steam half of A5 needs the 5M-feed line added to the row.
- Production's 6-hour rule rejects the same 56 stamped floors on this build (stamp 23.5 hours old). The two layers differ on the 41 builds where the stamp is between 30 minutes and 6 hours old.

## 9. Shadow-output schema [P]

Schema `cla891.absence_live.v1`, one row per leg per pass, appended to `research/leg_rules_shadow/<slate_date>.jsonl` beside the CLA-752 and CLA-791 fields.

| Field | Type | Definition |
|---|---|---|
| `build_pt`, `ticker`, `side`, `sport`, `leg_type` | string | Pool identity |
| `ask`, `bid`, `mid`, `width_c` | number | Quote at the pass |
| `lead_min` | int | Verified start − pass time |
| `own_status`, `own_status_age_min` | string, int | Leg player's status and stamp age; null for game lines |
| `sharp_total_open`, `sharp_total_asof`, `sharp_asof_age_min`, `sharp_books` | number | From the 5M feed; null until wired |
| `book_flat_asof` | bool | \|`sharp_total_asof` − `sharp_total_open`\| ≤ 1 (H891-1a) |
| `abs_own_top`, `abs_opp_top` | int | Stamped count of top regulars out (NBA 30+ mpg; NHL top-6 F / top-4 D; NCAAB 30+ mpg) |
| `abs_source` | enum | `stamped_feed`, `oracle_box` (filled at grading), `not_stamped` |
| `news_after_quote` | bool | Any status event first seen after `quote_ts` |
| `flags` | array | `F_PROT_LT96`, `F_WIDTH_GT4`, `F_ABS_NOT_STAMPED`, `F_SHARP_STALE`, `H891_1A` |
| `decision` | enum | `BLOCK_*`, `DROP_SELF_OUT`, `HOLD_OWN_STATUS_REFETCH`, `HOLD_OWN_STATUS_STALE`, `HOLD_OWN_QUESTIONABLE`, `HOLD_NO_SHARP_STAMP`, `HOLD_SHARP_STALE`, `REQUOTE_NEWS`, `REQUOTE_STEAM`, `REQUOTE_AGE`, `DEFER_INPLAY_RULES`, `PASS_ABS_LOG_ONLY` |
| `p_shadow` | number | Always the mid |
| `prod_decision` | const | `UNCHANGED` |

**Daily job (zero Grok).** Grade the legs; fill the oracle absence fields; append one walk-forward row per flag (date, n, games, Brier mid against p′, log loss); alert only when a flag reaches paired dB t 3.0 with a log-loss gain.

## 10. Impact by format

| Format / leg type | Effect of this pass | Dollar view |
|---|---|---|
| Kalshi *PROT YES star floors | No absence rule. The gain is operational: a fresh own-status read at submit (A1–A3). A protected leg that voids at 0.90 cuts a 100x payout to about 90x | About $25 of a $250 payout on a $2.50 ticket, per voided leg [P] |
| Right-tail breakouts | None. A teammate being out does not move breakout legs against the mid [R CLA-602, CLA-708]; the NBA book prices the absence into the total (§3) | $0 |
| Tail-total and spread boosters | No absence veto or add. A5 re-quotes after a 2+ point sharp move; Kalshi trails such games by about 0.7 points until re-read | Avoids quoting into a stale ladder; no hit-rate claim |
| NCAAB under boosters | Barred live. H891-1 fails as-of (§4.4) | $0 |
| Dabble 16 | No change. Absence flags are logged per leg; the slip stays at exactly 16 legs | $0 |
| Combo multiplier efficiency | A re-read before submit costs seconds. Holds on stale own-status would have stopped 57 of 57 *PROT rows in the last build until a refetch | Throughput cost only if the status fetch is not wired |
| Pre-bet audit | Add `own_status_age_min`, `sharp_asof_age_min`, `news_after_quote` | Logging |
| Post-mortem | Add `book_flat_asof` and the oracle absence fields so H891-1a grows a forward sample | Logging |

## 11. Promotion criteria

An absence feature, including H891-1a, moves from shadow to a research booster model only if **all** hold:

1. **Stamped inputs.** The absence is visible on a feed at `quote_ts`, and the book condition uses a 5M-feed line stamped no more than 10 minutes before the quote. No closing lines, no oracle box.
2. **Forward evidence.** At least 60 flagged forward games after Dec 26, paired game-clustered Brier t ≥ 3.0, **and** log loss improves.
3. **No harmful bucket.** No mid bucket (85–90, 90–95, 95+) at dB t ≤ −1. H891-1 fails this today at 95c+.
4. **Both halves of the forward window share the sign.**
5. **Cross-sport support.** The same definition is not contradicted in a second sport with at least 30 flagged games. NBA contradicts H891-1 today.
6. **Ledger and approval.** Holm across the family (about 453 looks), one untouched holdout, Blaine's sign-off; NCAAB also needs the live bar lifted.

A1 and A3 are already in production's veto list. A2, A4 and A5 are operational holds, not model changes; they tighten existing production thresholds and need Blaine's approval before any production change. Their evidence is the timing in §5, not a graded hit-rate gain: no test here shows that a fresher stamp raises leg hit rate.

## 12. Multiple-testing ledger

`CLA-891_scripts/multiple_testing_ledger.jsonl`: 12 rows, 142 looks, 0 promoted.

| Id | Test | Looks | Best |
|---|---|---:|---|
| L891-01 | NCAAB game-level book move and residual by class | 6 | small over, t 2.08 |
| L891-02 | NCAAB leg residual at first / hold / last quote by class | 9 | big at hold, t 2.04 |
| L891-03 | NCAAB Kalshi drift by class and window | 9 | null |
| L891-04 | Leg-level 3×3, class × book move | 9 | big × flat, t 3.04 |
| L891-05 | H891-1 sensitivity cuts | 10 | not-down, t 3.19 |
| L891-06 | Game-level 3×3 and halves | 11 | small × up, t 3.52 |
| L891-07 | Walk-forward, close-based flag and variant | 11 | dB t 2.07 |
| L891-08 | As-of flag (Kalshi ladder): game level and walk-forward | 16 | dB t 0.05 |
| L891-09 | Placed NCAAB total contracts | 5 | not evaluable |
| L891-10 | NHL drift and first / last residual | 10 | null |
| L891-11 | Stamped captures: timing and T−35 flag | 24 | flat at T−35, t −2.11 |
| L891-12 | NBA replication | 22 | book move, t −3.50 (descriptive) |

## 13. Limits

- **Oracle absence** throughout. The nulls bound a feed; H891-1's positive cells would shrink further on stamped absences.
- **NCAAB window is Dec 3–23**, 72 big-absence games. The season table that would have added November was removed from disk during the retention sweep, so the planned disjoint replication could not run.
- **The Kalshi-ladder implied total is a proxy** for an as-of sharp line. The real 5M feed parquet is not readable in this runner. The stamped captures cover Dec 4–15 and start about 40 minutes before tip.
- **NBA absences are rebuilt from box minutes**, not from the injury report, and the NBA test is game-level only (no Kalshi total legs joined).
- **§5.4 reads file-name stamps** for snapshot cadence; the pool audit covers Dec 26–29 and the stamp exists only on Dec 29 builds.
- **A3 is untested.** Outcomes for the builds that carry status values are sealed.
- **Statistics come from jq only.** The Python prototype was not run.
- **Check values.** The big-class leg residual at the last quote is +4.7 pp on 386 legs in 68 games, against +4.9 on 352 legs in 60 games in CLA-791 (which drops three warm-up dates). The NHL top-opponent cell is −7.0 here against −4.7 in CLA-791; this subset requires a first quote at least an hour before the last.

## 14. Files

All under `research/claude_architect/reports/`:

| Path | What |
|---|---|
| `cla-891_live_and_sharp_market_integration_follow_through_on_report_c.md` | This report |
| `CLA-891_scripts/README.md` | Inputs, program shapes, traps |
| `CLA-891_scripts/j891.jsonl` | 7,228 NCAAB total legs × book open/close × absence class |
| `CLA-891_scripts/imp891.jsonl` | 696 games with Kalshi implied totals at first / hold / last quote |
| `CLA-891_scripts/cap891.jsonl` | 393 NCAAB events with stamped DraftKings captures |
| `CLA-891_scripts/wf891.jsonl` | 2,781 walk-forward test legs with offsets and adjusted p |
| `CLA-891_scripts/nba_g891.jsonl`, `nba_abs891.jsonl` | 344 NBA games with minutes and DK totals; 296 with as-of absences |
| `CLA-891_scripts/nhl891.jsonl` | 1,451 NHL points legs with first-quote mids |
| `CLA-891_scripts/g891.jsonl` | 227 surviving NCAAB November game rows (not used in any result) |
| `CLA-891_scripts/shadow_cla891_pool_20261229_2353.jsonl` | 242 shadow rows from the executed stage |
| `CLA-891_scripts/absence_live_v1.jq` | The stage body as run |
| `CLA-891_scripts/absence_live_891.py` | Prototype (not executed) |
| `CLA-891_scripts/multiple_testing_ledger.jsonl` | 12 rows, 142 looks, 0 promoted |
