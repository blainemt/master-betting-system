# CLA-604: Live and sharp-market integration for potential assists and assist-to-pass % (NBA-03)

Claude Architect worker 5, written 2026-12-28 between 04:45 and 05:20 PT. This is a research, spec and prototype brief only. I placed no bet, sent no RFQ, edited no production file and opened no SQLite database. Inputs end on 2026-12-26 at the latest; nothing from the sealed Dec 27+ holdout was read. Every number came from an inline `jq` program; the exact programs are in `CLA-604_scripts/README.md`.

This is the sixth NBA-03 brief. The earlier five were CLA-140 (twin), CLA-230 (prototype), CLA-325 (leg rules), CLA-419 (post-mortem) and CLA-511 (cross-sport). All five found that potential-assist and assist-to-pass data add nothing beyond the Kalshi mid. This brief asks a different question: how assists legs should react to three things.

- **Steam:** Kalshi quote moves and sportsbook line moves between selection and placement.
- **Injury news:** status changes for teammates and opponents.
- **Live game state:** the score and box at halftime.

Labels: **[M]** measured here, **[C]** carried from a cited earlier brief, **[S]** spec or judgement, not measured.

---

## 0. Verdict

| Question | Answer | Key evidence |
|---|---|---|
| Is the Kalshi assists quote at selection still right at placement? | No, when it moved 2c or more. Use the latest mid, not the selection mid | Legs whose mid fell 2c+ hit 3.5 pts below the first mid (± 2.4) and 0.4 above the last (± 2.5). Legs whose mid rose 2c+: +3.7 ± 2.0 against the first, +0.4 ± 2.0 against the last. 2,304 legs, 104 games [M] |
| Do sportsbook game-line moves add anything after the last Kalshi quote? | Not measurably. One shadow tag | YES floors (mid 0.80+) whose team's implied total fell 1.5+ pts hit −4.3 ± 3.5 against the last mid, against −2.1 ± 2.0 when it was flat (z ≈ −1.2). NO legs show no pattern [M] |
| Does injury news change assists hit rates beyond the re-quoted mid? | No. Kalshi moves assists mids about 1c after a 20+ minute teammate is ruled Out, and realised hits do not follow that move | Teammate-Out YES legs −2.8 ± 3.2 against the last mid, NO legs +1.1 ± 2.4 [M]. One opponent-side cell, NO legs +3.6 ± 1.6 (z 2.3), survives as a shadow lead only |
| Does quote age at tip matter? | No gradient | Last quote 15–60 min before tip −1.2 ± 0.9; 60–180 min +0.3 ± 2.1; 180+ min −0.7 ± 2.1 [M] |
| Does live halftime data (H1 assists, H1 potential-assist volume, conversion luck) improve the rest-of-game assists forecast? | No. Second-half assists follow the pregame rate. H1 data gets weight 0 | Weights picked on Oct–Nov train data: H1 assist pace 0, luck-adjusted pace 0, potential-assist volume 0.2. The volume arm lost on December test data (Brier 0.06768 vs 0.06744; 7,813 rung-legs, 134 games). H1 and H2 residuals correlate at 0.06 [M] |
| What is the biggest live trap? | Projecting first-half pace forward | A model that projects H1 assist pace over the remaining minutes scores Brier 0.0940, against 0.0674 for prior rate × half the usual minutes [M] |
| Can any live assists leg be promoted? | No | No in-game Kalshi prop quotes are readable, so no live price check is possible. Every live leg stays UNMODELED under `research/live_game/LIVE_LEG_STATUS.md` [C] |
| Stake change | **$0** | Nothing passes Holm across the 75 looks in §8; the strongest cell is z 2.3 [M] |

**What goes forward:** two hard rules and four shadow tags.

- **Hard rule 1, REQUOTE:** the probability of an assists leg is its mid at placement, re-read within 120 s of order submission. If that mid differs from the selection mid by 2c or more, re-run the floor checks: a `*PROT` YES leg needs a 0.96+ mid, and if the 0.96 rung is capped, switch to another player rather than tightening the rung.
- **Hard rule 2, NEWS-HOLD:** do not place an assists leg on a team, or against a team, whose 20+ minute player changed status less than 20 minutes ago. Kalshi re-prices teammates 10–20 minutes after the ESPN stamp [C: CLA-114]. Re-quote after the hold, or switch players.
- **Shadow tags (stake $0):**
  - `PA_ITT_DROP`
  - `PA_ROLE_SHOCK`
  - `PA_OPP_ABSENCE_NO`
  - `PA_LIVE_PACE_GAP` (a live veto)

None of these is a rule change in live code. Blaine has to approve any promotion (§10).

---

## 1. Sources, joins and seals

| Input | Rows used | Window | Notes |
|---|---:|---|---|
| `CLA-090_scripts/legs_fl.jsonl` → `CLA-604_scripts/ast_fl.jsonl` | 2,304 NBA assists legs, 104 games | Dec 3–25 | First, previous and last pregame Kalshi quote (spread ≤ 5c), all mids. Result from tracker `results.jsonl`. Median first quote 9.8 h before tip [M] |
| `CLA-113_scripts/games_nba.jsonl` | 1,856 legs joined | Dec 3–25 | ESPN DraftKings open and close total and home spread. The close is about 5 minutes before tip [C: CLA-113] |
| `CLA-114_scripts/rx.jsonl` → `ast_rx.jsonl` + `ast_res.jsonl` | 1,908 event-leg rows with result, 980 unique legs | Nov 25–Dec 26 | ESPN status event × Kalshi leg. `m0` = last mid before the ESPN stamp, `mL` = last pregame mid |
| `CLA-114_scripts/placed.jsonl` | 383 placed assists ticket-legs, 11 days | Dec 1–21 | Placement lead time, events after placement, ask, result |
| `CLA-140_scripts/ev140.jsonl` → `CLA-604_scripts/ph604.jsonl` | 7,578 player-games, 344 games | Oct 20–Dec 25 | New per-half split: on-floor seconds, teammate on-floor shots by type, assists, halftime margin |
| `CLA-604_scripts/f604.jsonl` | 3,965 player-games with 8+ prior games; 2,555 rotation rows (`mn20 ≥ 20`, H1 minutes ≥ 4) | Nov 4–Dec 25 | Strictly prior 20-game window; same-day rows never see each other |

**Seals and guards.**
- Every feature in `f604` uses only earlier Pacific dates.
- Halftime weights and dispersion were chosen on the train window (dates before Nov 18: 979 rows, 4,849 rung-legs) and scored only on the test window (Dec 1–25: 1,576 rows, 7,813 rung-legs). The ESPN archive has no summaries for Nov 18–30, so the split sits on that gap [C: CLA-230].
- All odds are Kalshi mids except in §5.2, where placed legs carry the ask. The mid is the calibrated leg probability [C: CLA-097, CLA-274].

**Unavailable sources.**
- The Odds API prop parquet (`data/odds_api_historical/event_odds/sport=nba/kind=open|close|close_alts`) is zstd parquet, which this runner cannot read. Its props are captured only at the close anyway, so sportsbook prop steam cannot be backtested even with Python [C: CLA-114].
- No in-game Kalshi prop quotes are readable [C: CLA-075].
- True NBA tracking potential assists and passes made are still not on disk [C: CLA-140].

---

## 2. Pregame steam on the Kalshi assists quote itself

Each leg's move is its last pregame mid minus its first mid. Errors are clustered by Kalshi event (game).

| Set | Move | n | games | first mid | last mid | hit | hit − first | ± | hit − last | ± | Brier first | Brier last |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | all | 2,304 | 104 | 0.837 | 0.837 | 0.842 | +0.006 | 0.007 | +0.005 | 0.007 | 0.1271 | 0.1265 |
| All | fell 2c+ | 300 | 87 | 0.812 | 0.773 | 0.777 | **−0.035** | 0.024 | +0.004 | 0.025 | 0.1639 | 0.1631 |
| All | flat | 1,643 | 104 | 0.851 | 0.852 | 0.858 | +0.006 | 0.008 | +0.006 | 0.008 | 0.1172 | 0.1170 |
| All | rose 2c+ | 361 | 97 | 0.791 | 0.824 | 0.828 | **+0.037** | 0.020 | +0.004 | 0.020 | 0.1416 | 0.1395 |
| YES, first mid 0.80+ | all | 506 | 104 | 0.888 | 0.888 | 0.874 | −0.015 | 0.015 | −0.015 | 0.015 | 0.1083 | 0.1079 |
| YES, first mid 0.80+ | fell 2c+ | 51 | 40 | 0.880 | 0.853 | 0.863 | −0.017 | 0.052 | +0.010 | 0.052 | 0.1203 | 0.1196 |
| YES, first mid 0.80+ | rose 2c+ | 40 | 32 | 0.861 | 0.895 | 0.925 | +0.064 | 0.043 | +0.031 | 0.043 | 0.0756 | 0.0729 |
| YES, first mid 0.90+ | fell 2c+ | 18 | 16 | 0.924 | 0.901 | 0.833 | −0.090 | 0.090 | −0.067 | 0.090 | 0.1478 | 0.1436 |
| NO, first mid 0.80+ | all | 1,060 | 104 | 0.891 | 0.891 | 0.884 | −0.007 | 0.010 | −0.007 | 0.010 | 0.0992 | 0.0989 |
| NO, first mid 0.80+ | fell 2c+ | 115 | 54 | 0.882 | 0.841 | 0.826 | −0.056 | 0.033 | −0.015 | 0.034 | 0.1415 | 0.1399 |
| NO, first mid 0.90+ | all | 481 | 102 | 0.938 | 0.936 | 0.940 | +0.002 | 0.010 | +0.003 | 0.011 | 0.0566 | 0.0567 |

**Reading [M]:**
- Assists quote moves pass through about one for one. A leg whose mid moved 2c+ carried the move as a probability error at the first quote, and none at the last.
- This matches CLA-113 for game lines and CLA-090 for Kalshi props. It is the mechanism behind **Hard rule 1, REQUOTE**.
- 29% of assists legs (661 of 2,304) moved 2c or more between a first quote about 10 h before tip and the last pregame quote.
- The Brier gain from first to last is small overall (0.1271 → 0.1265) because most legs are flat. On the movers it is 0.0008 (fell) and 0.0021 (rose).
- In the 0.90+ YES cells that matter for `*PROT` floors, 18 legs fell and 5 rose: far too few to test separately. The REQUOTE rule rests on the pooled pass-through, not on those cells.

---

## 3. Sportsbook game-line moves

Implied team total (ITT) for the player's team:
- Home: (total − home spread) / 2.
- Away: (total + home spread) / 2.

The move is ESPN DraftKings close minus open. 1,856 of 2,304 legs joined; the rest had no ESPN open/close or a non-6-letter event code. Errors are clustered by game, against the **last** Kalshi mid.

| Set | Condition | n | games | last mid | hit | hit − last | ± |
|---|---|---:|---:|---:|---:|---:|---:|
| YES, mid 0.80+ | ITT fell 1.5+ | 109 | 31 | 0.896 | 0.853 | −0.043 | 0.035 |
| YES, mid 0.80+ | ITT flat | 201 | 58 | 0.887 | 0.866 | −0.021 | 0.020 |
| YES, mid 0.80+ | ITT rose 1.5+ | 90 | 28 | 0.882 | 0.878 | −0.004 | 0.036 |
| YES, mid 0.80+ | spread moved 2+ | 128 | 27 | 0.887 | 0.844 | −0.043 | 0.034 |
| YES, mid 0.80+ | spread moved < 2 | 272 | 57 | 0.889 | 0.875 | −0.014 | 0.018 |
| YES, mid 0.80+ | close spread 10+ | 56 | 13 | 0.887 | 0.857 | −0.030 | 0.037 |
| NO, mid 0.80+ | ITT fell 1.5+ | 244 | 33 | 0.887 | 0.873 | −0.014 | 0.022 |
| NO, mid 0.80+ | ITT flat | 411 | 59 | 0.893 | 0.883 | −0.010 | 0.016 |
| NO, mid 0.80+ | ITT rose 1.5+ | 209 | 28 | 0.897 | 0.880 | −0.016 | 0.026 |
| NO, mid 0.80+ | spread moved 2+ | 264 | 27 | 0.893 | 0.871 | −0.022 | 0.018 |
| NO, mid 0.80+ | close spread 10+ | 126 | 13 | 0.894 | 0.889 | −0.005 | 0.030 |

**Reading [M]:**
- YES floors show a monotone ITT gradient (−4.3, −2.1, −0.4) with overlapping errors. The fell-vs-flat contrast is about −2.2 ± 4.0, which is null.
- A spread move of 2+ is the same games seen another way.
- The mechanism matches CLA-593's NFL ST3 finding (ITT drop ≥ 1.5 hurts YES floors) and CLA-591's reading that steam is an identity or role alarm, not a probability shift.
- It is logged as shadow tag `PA_ITT_DROP`, stake $0.
- CLA-113 already found that game-line moves do not predict pooled NBA prop legs (+0.1 ± 0.9 pp, 1,539 legs) [C].
- Closing spread 10+ (blowout risk) is priced: −3.0 ± 3.7 YES, −0.5 ± 3.0 NO.

---

## 4. Injury news

`m0` is the last Kalshi mid before the ESPN status stamp; `mL` is the last pregame mid. `rel` is the leg player's relation to the player whose status changed. Errors are clustered by game. Rows repeat legs across events, so cells overlap.

| Event class | Relation | Side | n | games | m0 | mL | hit | hit − m0 | ± | hit − mL | ± | mean move |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| OUT | team | yes | 186 | 35 | 0.832 | 0.839 | 0.817 | −0.015 | 0.025 | −0.022 | 0.026 | +0.007 |
| OUT | team | no | 353 | 35 | 0.838 | 0.833 | 0.841 | +0.004 | 0.020 | +0.008 | 0.020 | −0.004 |
| OUT, player 20+ min | team | yes | 118 | 29 | 0.833 | 0.842 | 0.814 | −0.020 | 0.032 | −0.028 | 0.032 | +0.009 |
| OUT, player 20+ min | team | no | 231 | 29 | 0.837 | 0.829 | 0.840 | +0.002 | 0.024 | +0.011 | 0.024 | −0.008 |
| OUT, 20+ min, m0 ≥ 0.80 | team | yes | 80 | 28 | 0.886 | 0.895 | 0.875 | −0.011 | 0.044 | −0.020 | 0.043 | +0.008 |
| OUT, 20+ min, m0 ≥ 0.80 | team | no | 161 | 29 | 0.889 | 0.882 | 0.857 | −0.032 | 0.021 | −0.025 | 0.021 | −0.007 |
| OUT | opp | yes | 174 | 32 | 0.839 | 0.840 | 0.839 | −0.000 | 0.026 | −0.001 | 0.027 | +0.001 |
| OUT | opp | no | 338 | 35 | 0.842 | 0.846 | 0.882 | +0.040 | 0.015 | **+0.036** | 0.016 | +0.004 |
| DTD | opp | no | 96 | 13 | 0.837 | 0.845 | 0.885 | +0.048 | 0.028 | +0.041 | 0.028 | +0.007 |
| CLR (cleared) | opp | no | 169 | 25 | 0.832 | 0.835 | 0.882 | +0.050 | 0.027 | +0.047 | 0.027 | +0.003 |
| DTD | team | yes | 58 | 13 | 0.830 | 0.841 | 0.862 | +0.033 | 0.038 | +0.022 | 0.037 | +0.011 |
| CLR | team | no | 181 | 24 | 0.855 | 0.860 | 0.834 | −0.020 | 0.030 | −0.026 | 0.030 | +0.005 |

Price-matched baseline from `ast_fl` (all assists legs, against the last mid): NO all prices +0.004 ± 0.010, NO under 0.80 +0.027 ± 0.022, YES all +0.008 ± 0.013 [M].

**Reading [M]:**
1. **Teammates.** When a 20+ minute teammate is ruled Out, Kalshi nudges assists YES mids up about 0.9c and NO mids down about 0.8c. The market expects the passer to pick up creation. The realised hit rate does not follow: YES −2.8 ± 3.2 and NO +1.1 ± 2.4 against the re-quoted mid.
   - That is no evidence the move was too small.
   - In the 0.80+ region both sides ran under the mid (YES −2.0 ± 4.3, NO −2.5 ± 2.1). If anything this points to a wider outcome distribution after a role change, not a shifted one.
   - Logged as shadow tag `PA_ROLE_SHOCK`. It also motivates the NEWS-HOLD rule: Kalshi finishes re-pricing 10–20 minutes after the ESPN stamp, and our archive sees the stamp a median 21 minutes late [C: CLA-114].
2. **Opponents.** NO assists legs hit 3.6 to 4.7 pts above the mid whenever the opponent had any status event (Out, Day-To-Day or cleared). The pooled NO baseline is +0.4 ± 1.0, so the Out contrast is about +3.2 ± 1.8 (z ≈ 1.8).
   - The three event classes share games and largely share legs, so this is one finding, not three.
   - One plausible mechanism: a weakened opponent leads to a lopsided game and fewer starter minutes. But "cleared" events show it as strongly as "Out", which argues for a slate or selection artefact.
   - Shadow lead `PA_OPP_ABSENCE_NO` only. NO ceilings are not used on Kalshi tickets anyway ("No player NO ceiling traps").
3. Pre-news and last mid have the same Brier on these legs, overall and in every cell (largest gap 0.0015). This agrees with CLA-114: re-quote after news, do not shift probabilities.

---

## 5. Staleness and placement timing

### 5.1 Age of the last Kalshi quote at tip (mid 0.80+)

| Last quote before tip | n | games | last mid | hit | hit − last | ± | Brier first | Brier last |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| < 15 min | 5 | 1 | 0.913 | 1.000 | +0.087 | – | 0.0089 | 0.0094 |
| 15–60 min | 1,061 | 104 | 0.889 | 0.878 | −0.012 | 0.009 | 0.1058 | 0.1054 |
| 60–180 min | 294 | 88 | 0.895 | 0.898 | +0.003 | 0.021 | 0.0877 | 0.0875 |
| 180+ min | 217 | 71 | 0.892 | 0.885 | −0.007 | 0.021 | 0.0978 | 0.0975 |

There is no age gradient. The tracker's last pregame quote usually lands 15–60 minutes before tip [M]. The REQUOTE rule targets quotes that moved, not quotes that are old.

### 5.2 Placed assists ticket-legs (ask-based, clustered by day)

| Set | n | days | ask | hit | hit − ask | ± |
|---|---:|---:|---:|---:|---:|---:|
| All | 383 | 11 | 0.840 | 0.794 | −0.046 | 0.041 |
| NO side | 222 | 9 | 0.876 | 0.838 | −0.038 | 0.030 |
| YES side | 161 | 10 | 0.790 | 0.733 | −0.057 | 0.075 |
| Placed < 60 min before tip | 145 | 9 | 0.856 | 0.834 | −0.021 | 0.030 |
| Placed 60–180 min | 147 | 9 | 0.799 | 0.776 | −0.024 | 0.069 |
| Placed 180+ min | 91 | 7 | 0.880 | 0.758 | −0.122 | 0.052 |
| Teammate event after placement | 11 | 2 | 0.825 | 0.636 | −0.188 | 0.217 |
| No teammate event after | 372 | 11 | 0.840 | 0.798 | −0.042 | 0.037 |

**The "placed early" cell is one slate [M].** On Dec 12, 47 early legs hit 32 against 41.7 expected, while that day's 27 later legs hit 24 against 24.0 expected.

On the other days that have both early and late legs, the early legs were not worse:

| Day | Early legs: hit vs expected | Late legs: hit vs expected |
|---|---|---|
| Dec 3 | 15 vs 16.05 | 7 vs 15.45 |
| Dec 10 | 10 vs 9.9 | 18 vs 17.95 |
| Dec 21 | 5 vs 5.41 | 41 vs 38.67 |

This agrees with the standing finding that early placement is safe [C: CLA-182 series]. Only 11 ticket-legs saw a teammate event after placement, too few to read. The overall −4.6 vs ask is about half the spread plus three weak slates:

| Day | Legs | Hit | Expected |
|---|---:|---:|---:|
| Dec 3 | 38 | 22 | 31.5 |
| Dec 12 | 74 | 56 | 65.7 |
| Dec 17 | 14 | 6 | 10.1 |

Dec 2, the largest slate, ran above its asks: 76 of 95 hit against 70.0 expected.

---

## 6. Live in-game state: halftime assists

**Setup.** For each rotation player-game (prior-20 mean minutes `mn20` ≥ 20, H1 minutes ≥ 4) and each Kalshi assists rung k ∈ {2, 4, …, 14} still open at halftime (k > H1 assists, k ≤ H1 assists + 10), the target is final assists ≥ k.

The arms forecast second-half assists as λ2 = rate × (mn20 / 2) × B(|H1 margin|), with P = P(Poisson(λ2) ≥ k − a1).
- **A0, prior only:** rate = m20 / mn20, the prior assists per minute.
- **A1, H1 pace blend:** rate = (1 − w)·A0 + w·(a1 / H1 minutes).
- **A2, luck-adjusted H1 pace:** as A1, with a1 scaled by (expected teammate makes + 1) / (actual teammate makes + 1). Expected makes use on-floor teammate attempts at league FG% by shot type. This is the live "conversion luck" correction.
- **A3, live potential-assist volume:** rate = (1 − w)·A0 + w·(sh20 × expected teammate makes in H1 / H1 minutes). This is the conversion-neutral potential-assist twin.
- **B(|margin|)**, fitted on train as realised H2 minutes over mn20 / 2: 1.049 when the margin is under 10, 0.93 at 10–17, 0.766 at 18+.

### 6.1 Arms (w chosen on train, scored on December test)

| Leg set (by A0 probability) | n | hit | mean A0 p | Brier A0 | A1 (w=0) | A2 (w=0) | A3 (w=0.2) |
|---|---:|---:|---:|---:|---:|---:|---:|
| All open rung-legs | 7,813 | 0.162 | 0.160 | **0.06744** | 0.06744 | 0.06744 | 0.06768 |
| YES side, p 0.70–0.99 | 602 | 0.834 | 0.842 | **0.13208** | 0.13208 | 0.13208 | 0.13275 |
| YES side, p 0.85–0.99 | 286 | 0.902 | 0.916 | **0.08758** | 0.08758 | 0.08758 | 0.08798 |
| NO side, p 0.01–0.30 | 2,299 | 0.110 | 0.101 | **0.0912** | 0.0912 | 0.0912 | 0.0915 |

The train data gives the first-half assist count no weight, with or without the conversion correction. The potential-assist volume arm earned w = 0.2 on train and lost in every test cell. Across the 1,576 December test rows, the H1 residual (a1 minus prior rate × H1 minutes) correlates **0.059** with the H2 residual [M]. In the live window, as before the game, the passer's own rate is what carries forward. Teammates' first-half shooting adds nothing.

### 6.2 Dispersion and calibration

Negative-binomial size κ was chosen on train:

| κ | 3 | 5 | 8 | 12 | 20 | 50 | 1000 (≈ Poisson) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Train Brier | 0.07106 | 0.07072 | **0.07066** | 0.07068 | 0.07073 | 0.07081 | 0.07088 |
| Test Brier | 0.06865 | 0.06793 | 0.06763 | 0.06751 | 0.06745 | 0.06743 | 0.06744 |

κ = 8 wins on train and loses slightly on test. Second-half variance over mean is 1.12 on test. Use Poisson, or κ ≥ 20 [M].

Test calibration (NB κ = 8, game-clustered errors):

| p bin | n | games | mean p | hit | hit − p | ± |
|---|---:|---:|---:|---:|---:|---:|
| 0.00–0.05 | 4,573 | 134 | 0.007 | 0.006 | −0.001 | 0.001 |
| 0.05–0.10 | 587 | 133 | 0.073 | 0.072 | −0.001 | 0.011 |
| 0.10–0.15 | 347 | 126 | 0.124 | 0.121 | −0.003 | 0.018 |
| 0.15–0.20 | 254 | 118 | 0.173 | 0.154 | −0.020 | 0.024 |
| 0.20–0.25 | 240 | 118 | 0.225 | 0.221 | −0.004 | 0.029 |
| 0.25–0.30 | 207 | 107 | 0.274 | 0.271 | −0.003 | 0.031 |
| 0.70–0.75 | 97 | 66 | 0.724 | 0.753 | +0.029 | 0.041 |
| 0.75–0.80 | 121 | 81 | 0.776 | 0.826 | +0.050 | 0.035 |
| 0.80–0.85 | 107 | 71 | 0.826 | 0.869 | +0.044 | 0.032 |
| 0.85–0.90 | 84 | 66 | 0.873 | 0.881 | +0.008 | 0.034 |
| 0.90–0.95 | 91 | 70 | 0.926 | 0.934 | +0.008 | 0.025 |
| 0.95–1.00 | 31 | 27 | 0.966 | 0.968 | +0.002 | 0.031 |

The right-tail ("breakout") side, p 0.05–0.30, is calibrated within 2 pts. The 0.85+ floors are calibrated. No live cell reaches 99%, matching CLA-124's finding that no live YES player floor reaches 99% [C]. A live assists floor can never be a cushion leg.

### 6.3 Halftime margin factor and the pace trap (test only)

| Set | n | games | hit | Brier with B | B ≡ 1 | Minute-budget arm | Naive H1 pace | mean p with B | mean p, B ≡ 1 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| All | 7,813 | 134 | 0.162 | 0.06744 | 0.06745 | 0.07189 | **0.09398** | 0.160 | 0.162 |
| Margin 18+ | 974 | 17 | 0.151 | 0.06793 | **0.06688** | 0.06795 | 0.09251 | 0.121 | 0.160 |
| Margin 10–17 | 1,738 | 30 | 0.154 | 0.07375 | 0.07422 | 0.07870 | 0.09847 | 0.153 | 0.164 |
| Margin < 10 | 5,101 | 87 | 0.167 | 0.06519 | 0.06526 | 0.07032 | 0.09273 | 0.169 | 0.161 |
| YES, p with B ≥ 0.85 | 297 | 125 | 0.906 | 0.08434 | 0.08452 | 0.08983 | 0.12657 | 0.918 | 0.917 |

The arms in this table:
- **Minute-budget arm:** prior rate × (mn20 − H1 minutes).
- **Naive H1 pace:** (a1 / H1 minutes) × (mn20 − H1 minutes).

**Reading [M]:**
- **Pace trap.** Projecting H1 pace forward costs 0.027 Brier, 39% worse, in every margin cell. Any live quote or model that reprices assists from the first half alone is wrong in a way the prior rate is not. This is the basis for the live veto `PA_LIVE_PACE_GAP` (§7.4). It cannot be priced against Kalshi yet: no in-game prop quotes are readable.
- **Minute budget.** "Minutes already used" is not a budget. Players with heavy first halves keep their second-half minutes, so the forecast should use mn20 / 2, not mn20 − H1 minutes.
- **Blowout factor.** The 18+ margin factor fitted on train (0.766) over-cuts on test, where the realised ratio was 0.888. It costs Brier in that cell, which has only 17 games. Keep B ≡ 1 until a 30+ game refit says otherwise. For the record, the test cells' minute ratios were 1.053, 0.985 and 0.888.

---

## 7. What this means for each leg family

### 7.1 Protected star floors (`*PROT` YES)
- The `*PROT` YES 96c rule stays the gate. Assists floors priced 0.96+ were 23 of 23 in CLA-325 [C].
- New here: the 0.96 test is applied to the **placement-time mid**, re-read within 120 s. 13% of assists legs fall 2c+ before tip, and a leg that fell from 0.97 to 0.95 is no longer eligible.
- When the 0.96+ rung for a player is at its exposure cap, or slips under 0.96 after a re-quote, switch to a different player. Never drop to a tighter rung on the same player; a tighter rung costs 10–17 pts [C: CLA-306, CLA-325].
- `PA_ITT_DROP` (team ITT down 1.5+ from open) and `PA_ROLE_SHOCK` (20+ minute teammate status change since selection) are written to the shadow feed. Stake is unchanged ($0 delta).

### 7.2 Right-tail breakouts
- High assists rungs are not 85%+ legs, and NO ceilings are not placed on Kalshi under the standing "No player NO ceiling traps" rule.
- In the live window, the halftime model's 5–30% tail is calibrated within 2 pts (§6.2). It is usable as a research fair value for live breakout pricing once in-game prop quotes are captured.
- No pregame breakout boost follows from steam or news: teammate-Out did not lift YES hit rates (−2.8 ± 3.2 against the re-quoted mid).

### 7.3 Independent extreme tail-total and spread boosters
- Assists data does not move game totals against the close [C: CLA-140], so this topic gives boosters no signal.
- The one interaction is exposure: a booster on a game where `PA_ITT_DROP` fires shares the line-move information with any assists floor on that team. Record both in the exposure ledger; do not stack them as independent evidence.

### 7.4 Live legs
- Every live assists leg stays UNMODELED [C: `LIVE_LEG_STATUS.md`].
- Proposed shadow veto `PA_LIVE_PACE_GAP`: at halftime, compute p_live (A0, Poisson, B ≡ 1). If a live YES assists ask is 3c or more above p_live, the market is extrapolating first-half pace. Log a veto; never a boost.
- Live state checks before computing p_live:
  - tape `last_play_age_s` ≤ 90;
  - `score_mismatch_sb_vs_pbp` false;
  - score and clock consistent with the previous poll (CLA-124's stale-score trap).

### 7.5 Dabble 16-leg slips
- Slips stay at exactly 16 legs. Assists unders on Dabble were close to coin flips (64 graded, 59.4% vs 63.8% model) [C: CLA-419].
- Under this brief, an assists leg enters a 16-leg slip only if all three hold:
  - its board price was re-read within 15 minutes of slip finalisation;
  - no `PA_ROLE_SHOCK` on its team since selection;
  - on NBA slates, the official injury report edition after 2:30 PM PT has been seen.
- Otherwise fill the slot with a different player or stat, keeping the count at 16.

### 7.6 Combo multiplier efficiency
- Re-quoting changes the leg probability, not the multiplier. The gain is in ticket-level probability accuracy: on a ticket with three assists legs, each with a 29% chance of a 2c+ move, the selection-time product misstates the ticket probability by several percent about half the time [S].
- No multiplier lift is claimed.

### 7.7 Pre-bet and post-mortem audits
The pre-bet snapshot should carry, per assists leg:
- `mid_select`, `mid_place`, `t_quote_place`;
- the ESPN status events for both rosters between selection and placement;
- the ITT open and current values with `market_last_update`.

The post-mortem then splits misses into:
1. moved after selection (REQUOTE would have flagged it);
2. news after placement;
3. role shock;
4. ordinary variance.

CLA-419 found December assists legs cost almost no tickets (0 of 70 fill-recorded tickets), so expect class 4 to dominate [C].

---

## 8. Multiple-testing ledger (this brief)

| Family | Looks scored | Strongest cell | z |
|---|---:|---|---:|
| Kalshi quote-move buckets (§2) | 15 | Fell 2c+: hit − first −3.5 ± 2.4 (the mechanism; against the last quote +0.4) | 1.5 |
| Game-line moves (§3) | 14 | YES, ITT fell 1.5+: −4.3 ± 3.5 | −1.2 |
| Injury news (§4) | 16 | Opponent OUT, NO: +3.6 ± 1.6 (against the price-matched baseline, about +3.2 ± 1.8) | 2.3 (≈1.8) |
| Quote age (§5.1) | 4 | 15–60 min: −1.2 ± 0.9 | −1.3 |
| Placed legs (§5.2) | 10 | Placed 180+ min: −12.2 ± 5.2 (one slate) | −2.3 |
| Halftime arms, dispersion, margin and pace (§6) | 16 test-set comparisons (24 train fits not counted) | Naive pace loses by 0.027 Brier (a trap, not an edge) | – |
| **Total** | **75** | | |

At 75 looks, a Holm pass at α = 0.05 needs |z| ≈ 3.4. Nothing passes. Append all 75 to the shared multiple-testing ledger under `CLA-604`.

**Maya's red-team notes:**
1. The §4 rows reuse legs across events (1,908 rows, 980 legs), so cell errors are too small. Treat the opponent-side NO cell as about half its printed z.
2. The halftime train window is 13 days (Nov 4–17) because of the Nov 18–30 archive hole. The w = 0 result is still decisive because the test agreed: the w = 0.2 arm lost.
3. `tx1` uses whole-season FG% constants, a small look-ahead. It could only help arm A3, which lost anyway.
4. §5.2 mixes the ask (placed legs) with mids (everything else). The ask overstates by about half the spread [C: CLA-097].
5. There is no in-game prop price, so every live claim here is about the model, not about edge against the market.

---

## 9. Implementation spec

### 9.1 Feature definitions (exact)

| Feature | Definition | Source | Freshness check |
|---|---|---|---|
| `mid_select` | (yes_bid + yes_ask) / 2 at selection, on the leg's side | Kalshi GET market | quote spread ≤ 0.05 |
| `mid_place` | Same, re-read immediately before order submission | Kalshi GET market | quote age ≤ 120 s; spread ≤ 0.05 |
| `dmid` | `mid_place − mid_select` | – | – |
| `itt_open`, `itt_now` | Team ITT = (total ∓ home spread) / 2 from Odds API featured lines (`h2h,spreads,totals`), consensus of Pinnacle + DraftKings + FanDuel (Pinnacle alone if the others are missing); open = first snapshot of the event day | Odds API featured, 3 credits per call per sport [C: CLA-090] | `market_last_update` ≤ 20 min, else `itt_now = null` |
| `ditt` | `itt_now − itt_open` | – | – |
| `role_events` | ESPN status changes (Out / Doubtful / Questionable / Day-To-Day / cleared) since selection for players with prior-10 minutes ≥ 20 on either roster, with ESPN stamp `d` | ESPN injuries + official NBA report editions | snapshot age ≤ 20 min |
| `news_age_min` | (now − latest `d` among `role_events`) / 60 | – | – |
| `m20`, `mn20` | Mean assists and minutes over the player's last 20 games on dates strictly before tonight (8+ games required) | box scores | – |
| `a1`, `h1_min`, `mg1` | Assists, minutes on floor and team margin at halftime | live tape `live_state_v1` + live box | `last_play_age_s` ≤ 90; mismatch flag false; consistent with previous poll |
| `p_live(k)` | P(Poisson(λ2) ≥ k − a1), λ2 = (m20 / mn20) × (mn20 / 2) | – | – |

### 9.2 Gate actions and timing

| Time (PT) | Action |
|---|---|
| T−6 h to T−90 min | Selection on the latest Kalshi mids. Store `mid_select`, `itt_open` and the roster status snapshot |
| From 2:30 PM PT on NBA slates | Read the official injury report edition; recompute `role_events` |
| Placement window (any time pregame; early is fine per §5.2) | **REQUOTE:** re-read every assists leg; if \|dmid\| ≥ 0.02, re-run floor checks at `mid_place` (`*PROT` YES needs ≥ 0.96; at the exposure cap, switch player). **NEWS-HOLD:** if `news_age_min` < 20 for a 20+ minute player on either roster, hold the leg until 20 minutes have passed, then re-quote; or switch player |
| At submission | Write the pre-bet snapshot with all §9.1 fields and shadow tags. The placer's own GET-only dry run remains the audit path; never `--skip-audit` |
| Halftime (shadow) | Compute `p_live` for open rungs; log `PA_LIVE_PACE_GAP` if any live assists ask ≥ `p_live` + 0.03 |
| T+1 day | Post-mortem class (§7.7) per graded assists leg |

**Shadow tags (stake $0, ranking unchanged):**
- `PA_ITT_DROP`: `ditt` ≤ −1.5 on a YES assists leg.
- `PA_ROLE_SHOCK`: any 20+ minute teammate role event since selection.
- `PA_OPP_ABSENCE_NO`: any opponent role event on a NO assists leg; research only, since NO ceilings are not placed.
- `PA_LIVE_PACE_GAP`: the live veto above.

### 9.3 Prototype (Python, **not executed**: this runner refuses `python3`)

```python
"""CLA-604 NBA-03 live/sharp assists gate prototype. Shadow only; never places orders."""
from __future__ import annotations
import math, json, time
from dataclasses import dataclass, asdict, field

SCHEMA = "cla604.nba03.live.v1"
REQUOTE_MOVE = 0.02        # |mid_place - mid_select| that forces floor re-check
PROT_MIN_MID = 0.96        # standing *PROT YES floor
MAX_QUOTE_AGE_S = 120
MAX_SPREAD = 0.05
NEWS_HOLD_MIN = 20         # Kalshi finishes re-pricing teammates 10-20 min after ESPN stamp
ITT_DROP = -1.5
LIVE_GAP = 0.03
MAX_LINE_AGE_MIN = 20
MAX_TAPE_PLAY_AGE_S = 90

@dataclass
class Leg:
    ticker: str
    side: str                 # "yes" | "no"
    player_id: str
    team: str
    opp: str
    rung: int
    is_prot: bool
    mid_select: float
    t_select: float

@dataclass
class Quote:
    bid: float
    ask: float
    t: float
    @property
    def mid(self) -> float: return (self.bid + self.ask) / 2
    @property
    def spread(self) -> float: return self.ask - self.bid

def itt(total: float, home_spread: float, is_home: bool) -> float:
    return (total - home_spread) / 2 if is_home else (total + home_spread) / 2

def poisson_ge(lam: float, n: int) -> float:
    if n <= 0:
        return 1.0
    term, s = math.exp(-lam), 0.0
    for i in range(n):
        s += term
        term *= lam / (i + 1)
    return max(0.0, 1.0 - s)

def p_live(m20: float, mn20: float, a1: int, rung: int) -> float:
    """Halftime P(final >= rung). Prior rate x half the usual minutes; H1 pace gets weight 0 (CLA-604 6.1)."""
    lam2 = (m20 / mn20) * (mn20 / 2.0) if mn20 > 0 else 0.0
    return poisson_ge(lam2, rung - a1)

@dataclass
class GateRow:
    schema: str
    ticker: str
    side: str
    action: str               # PASS | REQUOTE_FAIL | HOLD | STALE_QUOTE | SWITCH_PLAYER
    mid_select: float
    mid_place: float | None
    dmid: float | None
    quote_age_s: float | None
    ditt: float | None
    news_age_min: float | None
    tags: list = field(default_factory=list)
    stake_delta_usd: float = 0.0

def pregame_gate(leg: Leg, q: Quote, now: float, ditt: float | None,
                 role_events: list[dict], line_age_min: float | None) -> GateRow:
    tags, action = [], "PASS"
    age = now - q.t
    mid = q.mid               # bid/ask must already be on the leg's own side
    if age > MAX_QUOTE_AGE_S or q.spread > MAX_SPREAD:
        action = "STALE_QUOTE"
    dmid = mid - leg.mid_select
    if action == "PASS" and abs(dmid) >= REQUOTE_MOVE:
        if leg.side == "yes" and leg.is_prot and mid < PROT_MIN_MID:
            action = "SWITCH_PLAYER"   # never a tighter rung on the same player
    big = [e for e in role_events if e.get("prior10_min", 0) >= 20]
    news_age = min(((now - e["stamp"]) / 60 for e in big), default=None)
    if news_age is not None and news_age < NEWS_HOLD_MIN and action == "PASS":
        action = "HOLD"
    if any(e["team"] == leg.team for e in big):
        tags.append("PA_ROLE_SHOCK")
    if leg.side == "no" and any(e["team"] == leg.opp for e in role_events):
        tags.append("PA_OPP_ABSENCE_NO")
    if line_age_min is not None and line_age_min > MAX_LINE_AGE_MIN:
        ditt = None
    if ditt is not None and ditt <= ITT_DROP and leg.side == "yes":
        tags.append("PA_ITT_DROP")
    return GateRow(SCHEMA, leg.ticker, leg.side, action, leg.mid_select, mid, dmid,
                   age, ditt, news_age, tags)

def live_veto(m20, mn20, a1, rung, live_ask, tape: dict) -> dict:
    ok = (tape.get("last_play_age_s", 1e9) <= MAX_TAPE_PLAY_AGE_S
          and not tape.get("score_mismatch_sb_vs_pbp", True)
          and tape.get("consistent_with_prev_poll", False))
    if not ok:
        return {"schema": SCHEMA, "live": True, "action": "STATE_STALE", "tags": []}
    p = p_live(m20, mn20, a1, rung)
    tags = ["PA_LIVE_PACE_GAP"] if live_ask - p >= LIVE_GAP else []
    return {"schema": SCHEMA, "live": True, "p_live": round(p, 4), "ask": live_ask,
            "action": "VETO_SHADOW" if tags else "UNMODELED", "tags": tags,
            "stake_delta_usd": 0.0}
```

Note: `Quote` must carry the bid and ask on the leg's own side, as the tracker does; for a NO leg that means 1 − yes_ask and 1 − yes_bid. Golden values from this report, for a test file:
- `poisson_ge(2.0, 2)` = 0.5940.
- `p_live(m20=8, mn20=34, a1=3, rung=4)` = P(Poisson(4.0) ≥ 1) = 0.9817.
- `p_live(8, 34, 1, 6)` = P(Poisson(4.0) ≥ 5) = 0.3712.

### 9.4 Shadow output schema `cla604.nba03.live.v1`

One JSON line per assists leg per gate evaluation, written to `research/claude_architect/reports/CLA-604_scripts/shadow_<date>.jsonl` (research path only):

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla604.nba03.live.v1` |
| `slate_date`, `ticker`, `side`, `rung`, `player_id`, `team`, `opp` | – | Ticker as quoted; map `*PROT` tickers with `sub("PROT-"; "-")` for tracker joins |
| `is_prot` | bool | |
| `t_select`, `mid_select` | float | |
| `t_place`, `mid_place`, `quote_age_s`, `spread_place` | float | |
| `dmid` | float | |
| `itt_open`, `itt_now`, `ditt`, `line_age_min`, `line_books` | float / list | |
| `role_events` | list | `{player, team, prior10_min, from, to, stamp}` |
| `news_age_min` | float or null | |
| `action` | str | PASS / REQUOTE_FAIL / HOLD / STALE_QUOTE / SWITCH_PLAYER / UNMODELED / VETO_SHADOW / STATE_STALE |
| `tags` | list | Four shadow tags |
| `live` | bool | Halftime rows |
| `a1`, `h1_min`, `mg1`, `p_live`, `live_ask` | – | Live rows only |
| `stake_delta_usd` | float | Always 0.0 until promotion |
| `result`, `graded_at`, `pm_class` | – | Filled by the post-mortem pass |

---

## 10. Promotion criteria

| Item | Status | To promote |
|---|---|---|
| REQUOTE at placement (mid within 120 s; floor re-check on \|dmid\| ≥ 0.02) | Ready as an audit rule. It only enforces existing rules (mid is leg p; `*PROT` 96c; switch player) on fresher data | Blaine's yes. No t-stat needed, since it adds no new probability claim, but add it to the ledger |
| NEWS-HOLD 20 min | Ready as an audit rule; mechanism from CLA-114 | Blaine's yes |
| `PA_ITT_DROP` | Shadow | Forward 30+ NBA slates, 150+ tagged YES legs at mid 0.80+, hit − mid contrast with forward t ≥ 3.0, game-clustered, on data after Dec 27 that this brief never saw; walk-forward haircut must improve Brier |
| `PA_ROLE_SHOCK` | Shadow | Same bar, separately for YES and NO; also test a variance reading (both sides under mid) |
| `PA_OPP_ABSENCE_NO` | Research only (NO ceilings not placed) | Same bar; it can only ever become a Dabble-under filter |
| `PA_LIVE_PACE_GAP` | Shadow, blocked on data | First capture in-game Kalshi assists quotes (30+ games, 150+ first-observation legs per `LIVE_LEG_STATUS.md`); then require hit-rate shortfall on flagged legs with forward t ≥ 3.0 against the live mid |
| Halftime `p_live` model | Research fair value | Refit monthly. Keep B ≡ 1 and Poisson unless a 30+ game refit improves Brier |

Keep one untouched holdout (the sealed Dec 27+ slates) for the final check of anything promoted.

---

## 11. Cross-sport (EE² horizontal) and inverse checks

- **NHL** assists props exist on Kalshi (KXNHLPTS covers points; assists are a component). CLA-511 found NHL A1/A2 shares partly skill and team shooting luck noise (split-half r 0.16) [C]. The live analogue is the second intermission: use prior rate × remaining TOI share; do not use first-two-period points pace. Untested here.
- **NFL, NCAAF, MLB:** no assists market; the role-shock and ITT-drop mechanisms are already covered by CLA-591, CLA-593 and CLA-598 [C].
- **NCAAB:** excluded from live Kalshi tickets by standing order.
- **Mirror:** the inverse of teammate-Out-lifts-passer is opponent-Out-lowers-minutes. That is the `PA_OPP_ABSENCE_NO` cell (§4), the only cell above z 2.
- **Second-order market reaction:** Kalshi makers already move assists mids about 1c within 10–20 minutes of news. Our capture lags by about 21 minutes, so there is no latency edge to chase. The value is in not placing stale quotes.
- **Self-compounding:** the shadow writer in §9.4 can be appended to the daily post-mortem pass without touching live code. That decision belongs to Blaine.

---

## 12. Reproduction

All programs, file guides and traps are in `research/claude_architect/reports/CLA-604_scripts/README.md`. Extracts: `ast_fl.jsonl`, `ast_res.jsonl`, `ast_rx.jsonl`, `ph604.jsonl`, `f604.jsonl`. The prototype in §9.3 was never executed; the jq goldens in the README are the reference.
