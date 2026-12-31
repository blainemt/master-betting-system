# **DRAFT** — Dabble 16-leg prep, 2026-12-30 (1445 PT job; actual run ~4:50–5:10 PM PT)

**Status: DRAFT ONLY. No slip, order, RFQ, or external message was created. Stake committed: $0.00. Nothing goes live without Blaine's explicit yes. Blaine places Dabble slips himself.**

Run context: this failover job was due at 1445 PT but ran at about 4:50–5:10 PM PT. All source reads were read-only. **No SQLite database was opened** (not `data/master.db`, `data/snapshots.db`, `data/pm.db`, `data/odds_hist.db`, `data/nhl_goalie_pretip.sqlite3`, or any `-wal`/`-shm` file). No live process, port 8787, recorder, trading API, or credential file was touched. No git commit or push. Target report path did not exist and was not git-tracked before this write. Scratch files are only in `research/freebuff_runs/dabble16_20261230_work/`.

**Timing warning (read first):** by the time this report was written (~5:10 PM PT), the 4:00 PM PT games were live/final, the 4:30 PM PT games were live/final, and BOS @ CHI (5:00 PM PT tip) had started. The 16-leg draft below is therefore a record of the best board build from derived files, not a live-usable slip. The only unstarted NBA games left are NY @ UTAH (6:00), PHI @ PHX (6:00), and HOU @ GS (7:00); the two later NHL games (SEA @ VAN 6:30, TOR @ LA 7:00) each have an unconfirmed goalie. With a 4-leg-per-game cap and confirmed-goalie rule, **no live 16-leg slip exists from these derived files at write time**. Practical recommendation for any live attempt: **NO-SLIP** unless Blaine explicitly waives rules and verifies a fresh full board.

---

## 0. Bottom line

1. **This is a board-and-model draft, not a certified edge slip.** The 3:52–3:57 PM PT list builds have **zero certified model probabilities**: the calibration registry rejected every eligible leg (all100/props50/unders list builds; reasons `registry_expired_or_evaluation_not_started` / `no_operational_certificate_for_exact_selected_policy_scope`). No ROI or EDGE claim is made. Do not treat any number here as a certified model edge.
2. **Board freshness limit:** the fresh 3:52–3:57 PM PT derived lists show Dabble pick'em rows for only 4 games (BUF @ FLA, EDM @ BOS, NO @ DET, WSH @ TOR) because each list truncates at 60 market-sides; all four were live/final by run end. Later-game legs come from (a) the **10:56 AM PT held v2.1 slip file** `research/dabble_tracking/slips/2026-12-30_dabble16_1056.json` (sharp Odds API consensus for 7 drafted legs) and (b) **model PMF files** `data/predictions/nba_2026-12-30.json` generated 4:45 PM PT (9 drafted legs, no market price). The full board lives in `master.db`, which was **not opened**.
3. **NHL goalie/injury check (latest derived files, ESPN 4:07 PM PT + near-tip sidecar 4:38 PM PT):** **SEA @ VAN** has VAN Leevi Merilainen **Confirmed** but SEA Joey Daccord **Expected** (unconfirmed); **TOR @ LA** has LA Anton Forsberg **Confirmed** but TOR Sergei Bobrovsky **Expected** (unconfirmed). Both later NHL games fail the confirmed-goalie rule. The only unstarted NHL draft leg from the held slip (Brock Boeser points More 0.5, 65.1% sharp) is **flagged and dropped**. No NHL legs are in the main draft.
4. **Draft mix:** 16 NBA legs across the four 5:00–7:00 PM PT games, 4 legs per game, 1 leg/player, 1 leg/team/stat, 3 DD/TD Less per game, <=2 other NBA Less per game, 2 NBA threes More 0.5 (at cap). **7 legs are sharp-market anchored** (stale 10:56 AM PT prices); **9 legs are model-only** (uncalibrated raw model PMFs or the checklist's independence proxy for DD/TD Less). No certified model probability exists for any leg.
5. **Joint probability (independence approximation, sharp market anchors for 7 legs, raw model for 9): all-16 18.79%**; P(>=15) 52.88%; P(>=14) 80.78%; P(>=13) 94.40%; expected hits **14.45/16**; average leg **90.34%**. If the 9 model-only legs are haircut by 8 pp (checklist note: raw model >=70% ran ~8 pp hot), average leg **85.84%**, all-16 **8.50%**. Same-game/DD-TD correlation likely raises all-16 somewhat vs independence, but this is model-dependent, not market-validated.
6. **Measured progress toward the 75%+ main-line target (already-written grading reports only):** all-time final 16-leg slips are **1 of 61 at 16/16**, average **10.82 hits/16** and **662/971 = 68.2%** leg hit (`ALL_TIME_AUTOPSY_2026-12-26.md`). Nov 28–Dec 25 unique final legs hit **247/380 = 65.0%**. The target is not yet met. This draft's headline 90.3% is a board/model estimate, not a measured hit rate.

---

## 1. Draft 16 legs (DRAFT ONLY; current at ~4:50–5:10 PM PT; BOS@CHI has since tipped)

Selection rules used: latest derived files only; unstarted NBA games at build time; 4 legs per game; 1 leg/player; 1 leg/team/stat; DD/TD Less capped at 3 per game; <=2 other NBA Less per game; <=2 NBA threes More 0.5; exclude Q/O/D/DTD/Out/scratched; NBA + NHL scope only; confirmed-goalie NHL only (no NHL legs pass); probability first; market anchor used where available. "Less" = Under, "More" = Over. "Inverse side" is the same line, opposite side (100% minus the listed probability). Payout multiplier and app availability are not verified.

| # | Sport | Game (start PT) | Player — market | Line | Side | Hit-probability basis | Prob | Risk notes / flags | Inverse side (implied) |
|---:|---|---|---|---:|---|---|---:|---|---|
| 1 | NBA | NY @ UTAH (6:00) | **Jalen Brunson — double-double** | 0.5 | **Less** | Sharp Odds API consensus (10:56 AM PT held-slip board) | 81.7% | Price ~6h stale; no certified model probability; NY DD | Double-double Yes/Over 0.5 (18.3%) |
| 2 | NBA | NY @ UTAH (6:00) | **Lauri Markkanen — double-double** | 0.5 | **Less** | Sharp Odds API consensus (10:56 AM PT board) | 79.3% | Price ~6h stale; model proxy 89.5% is 10.2 pp above market — disagreement flag | Double-double Yes/Over 0.5 (20.7%) |
| 3 | NBA | NY @ UTAH (6:00) | **Landry Shamet — 3-pointers** | 0.5 | **More** | Model PMF 4:45 PM PT (uncalibrated; no market price) | 89.3% | Model-only; app offer unverified; official Available; 3PT More small-n cap leg 1 of 2 | 3-pointers Less 0.5 (10.7%) |
| 4 | NBA | NY @ UTAH (6:00) | **Josh Hart — triple-double** | 0.5 | **Less** | Model independence proxy over pts/reb/ast PMFs 4:45 PM PT (uncalibrated) | 99.4% | Model-only; 99%+ looks overconfident; app offer unverified | Triple-double Yes/Over 0.5 (0.6%) |
| 5 | NBA | PHI @ PHX (6:00) | **VJ Edgecombe — double-double** | 0.5 | **Less** | Sharp Odds API consensus (10:56 AM PT board) | 89.5% | Price ~6h stale; model proxy 95.0% above market | Double-double Yes/Over 0.5 (10.5%) |
| 6 | NBA | PHI @ PHX (6:00) | **Khaman Maluach — 3-pointers** | 0.5 | **Less** | Sharp Odds API consensus (10:56 AM PT board) | 86.8% | Price ~6h stale; chronic-leak market but sharp >=75% passes gate; all-time NBA threes Less only 60.0% (78/130) | 3-pointers More 0.5 (13.2%) |
| 7 | NBA | PHI @ PHX (6:00) | **Miles Bridges — double-double** | 0.5 | **Less** | Sharp Odds API consensus (10:56 AM PT board) | 85.5% | Price ~6h stale; model proxy 89.1% | Double-double Yes/Over 0.5 (14.5%) |
| 8 | NBA | PHI @ PHX (6:00) | **Tyrese Maxey — triple-double** | 0.5 | **Less** | Model independence proxy over pts/reb/ast PMFs 4:45 PM PT (uncalibrated) | 99.9% | Model-only; 99%+ looks overconfident; app offer unverified | Triple-double Yes/Over 0.5 (0.1%) |
| 9 | NBA | HOU @ GS (7:00) | **Jabari Smith Jr. — double-double** | 0.5 | **Less** | Sharp Odds API consensus (10:56 AM PT board) | 86.6% | Price ~6h stale; model proxy 93.5% | Double-double Yes/Over 0.5 (13.4%) |
| 10 | NBA | HOU @ GS (7:00) | **Yaxel Lendeborg — double-double** | 0.5 | **Less** | Sharp Odds API consensus (10:56 AM PT board) | 80.1% | Price ~6h stale; official 4:00 PM report not listed | Double-double Yes/Over 0.5 (19.9%) |
| 11 | NBA | HOU @ GS (7:00) | **Amen Thompson — triple-double** | 0.5 | **Less** | Model independence proxy over pts/reb/ast PMFs 4:45 PM PT (uncalibrated) | 99.9% | Model-only; 99%+ looks overconfident; app offer unverified | Triple-double Yes/Over 0.5 (0.1%) |
| 12 | NBA | HOU @ GS (7:00) | **Brandin Podziemski — 3-pointers** | 0.5 | **More** | Model PMF 4:45 PM PT (uncalibrated; no market price) | 91.7% | Model-only; app offer unverified; 3PT More small-n cap leg 2 of 2 | 3-pointers Less 0.5 (8.3%) |
| 13 | NBA | BOS @ CHI (5:00 — **tipped**) | **Paul George — double-double** | 0.5 | **Less** | Model independence proxy over pts/reb/ast PMFs 4:45 PM PT (uncalibrated) | 93.9% | Model-only; app offer unverified; prediction file lists team BOS — verify | Double-double Yes/Over 0.5 (6.1%) |
| 14 | NBA | BOS @ CHI (5:00 — **tipped**) | **Matas Buzelis — double-double** | 0.5 | **Less** | Model independence proxy over pts/reb/ast PMFs 4:45 PM PT (uncalibrated) | 94.6% | Model-only; app offer unverified | Double-double Yes/Over 0.5 (5.4%) |
| 15 | NBA | BOS @ CHI (5:00 — **tipped**) | **Nic Claxton — triple-double** | 0.5 | **Less** | Model independence proxy over pts/reb/ast PMFs 4:45 PM PT (uncalibrated) | 99.99% | Model-only; 99%+ looks overconfident; official Available; app offer unverified | Triple-double Yes/Over 0.5 (<0.1%) |
| 16 | NBA | BOS @ CHI (5:00 — **tipped**) | **Mitchell Robinson — 3-pointers** | 0.5 | **Less** | Model PMF 4:45 PM PT (uncalibrated; no market price) | 87.1% | Model-only; NBA threes Less chronic-leak without sharp >=75% — fails gate; app offer unverified | 3-pointers More 0.5 (12.9%) |

Draft slip stake: **$0.00** (not placed). Do not assume standard or shield-adjusted payout; read the actual Dabble betslip multiplier. **BOS @ CHI legs #13–#16 are already started at write time and must not be used on a live slip.**

---

## 2. Joint probability and payout sanity (independence illustration only)

- Expected legs hit: **14.45 / 16** (raw); **13.73 / 16** after an 8 pp haircut on the 9 model-only legs.
- Average leg probability: **90.34% raw**; **85.84% haircut**.
- P(16/16) independence: **18.79% raw**; **8.50% haircut**.
- P(>=15): **52.88% raw**; P(>=14): **80.78% raw**; P(>=13): **94.40% raw**.
- Same-game correlation: 3 DD/TD Less legs per game are positively correlated (one slow/low-usage game can sweep several). The 3PT More legs are only weakly related to the DD/TD legs. Treat independence tails as a guide, not a forecast.
- Payout: **not computed** — 9 legs have no market price or multiplier in derived files, and shield multipliers are non-standard. Held-slip legs on the 10:56 board were mostly 0.5x multipliers; expect low all-16 payout even at high hit probability. Flag `PAYOUT_UNKNOWN` / read the app betslip.
- No ROI, EV, or EDGE claim is made. This draft is a hit-probability construction only.

---

## 3. NHL goalie / injury check and NBA injury check (latest derived files)

### 3.1 NHL goalies (derived files only; no SQLite opened)

Sources: `research/availability/2026-12-30.md` (LATEST block as of 4:24 PM PT; ESPN snapshots 4:07 PM PT) and `research/nhl/near_tip/nhl_near_tip_2026-12-30.{md,json}` generated 4:38 PM PT. DFO source in the near-tip sidecar was **None**; the latest goalie lines came from the availability/ESPN capture.

| Game (PT) | Away goalie | Home goalie | Verdict |
|---|---|---|---|
| WSH @ NYI (1:00, final) | Logan Thompson CONFIRMED | Ilya Sorokin CONFIRMED | Game final; not in draft |
| BUF @ FLA (4:00, live/final) | Ukko-Pekka Luukkonen CONFIRMED | Jacob Markstrom CONFIRMED | Game live/final; not in draft |
| EDM @ BOS (4:30, live/final) | Devon Levi CONFIRMED (ESPN 4:07; earlier LIKELY) | Michael DiPietro CONFIRMED | Game live/final; not in draft |
| **SEA @ VAN (6:30)** | **Joey Daccord EXPECTED (unconfirmed)** | Leevi Merilainen CONFIRMED | **Flag/drop all SEA @ VAN skater legs** |
| **TOR @ LA (7:00)** | **Sergei Bobrovsky EXPECTED (unconfirmed)** | Anton Forsberg CONFIRMED | **Flag/drop all TOR @ LA skater legs** |

- The only unstarted NHL leg on the 10:56 held-slip board was **Brock Boeser (VAN) points More 0.5, sharp 65.1%**. It is **dropped** because SEA goalie Joey Daccord is Expected (not confirmed) and SEA is on a back-to-back (B2B teams on slate: SEA, TOR). It is listed as a flagged alternate only.
- Near-tip sidecar player verdicts: DROP 20 / DEMOTE 1 / KEEP 213 (of 234). DROP list includes Elias Lindholm, Hampus Lindholm, Nikita Zadorov, Will Borgen (BOS); Jack Quinn, Josh Norris, Matt Grzelcyk, Mattias Samuelsson, Noah Ostlund (BUF); Filip Hallander, Shakir Mukhamadullin, Trent Frederic, Zach Hyman (EDM); Jonah Gadjovich (FLA); Alexander Romanov, Anthony Duclair, Bo Horvat, Kyle Palmieri, Mitchell Chaffee (NYI); Boone Jenner (WSH). DEMOTE: Jordan Kyrou (WSH, Day-To-Day). None of these is in the draft.
- Earlier live games BUF @ FLA and EDM @ BOS both had confirmed goalies, but they were already live/final at run time and are excluded by the unstarted-games rule.

### 3.2 NBA injury check

Sources: official NBA 07:00 PM ET (4:00 PM PT) injury report check recorded in `research/availability/2026-12-30.md` (4:10–4:24 PM PT pass), ESPN snapshots 4:07 PM PT, and `data/predictions/nba_2026-12-30.json` generated 4:45 PM PT (`injuries_asof 2026-12-31T00:45:06Z`).

- **All 16 drafted players are `Not listed` in the 4:45 PM predictions file; none is Q/O/D/DTD/Out in the latest official/availability checks.** Projected minutes: Brunson 36.5, Markkanen 32.7, Shamet 29.3, Hart 33.1, Edgecombe 34.4, Maluach 21.8, Bridges 31.5, Maxey 34.7, Jabari Smith 29.2, Lendeborg 32.7, Amen Thompson 31.9, Podziemski 33.8, Paul George 30.9, Buzelis 27.7, Claxton 23.5, Robinson 19.8 — all clear the 12-minute floor.
- **Excluded ATS/flagged:**
  - **Alperen Sengun (HOU) triple-double Less 0.5, sharp 86.6%** — **Questionable** on official 7:00 PM ET report and Day-To-Day in predictions; **dropped** from the held-slip leg set. Do not use.
  - Jaxson Hayes (NY@UTAH) Questionable; Tari Eason (HOU) Questionable; Jimmy Butler III (GS) Questionable; Will Richard (GS) Day-To-Day; Tyler Nickel (NY) Day-To-Day; Kevin Durant (HOU) Out (rest); Fred VanVleet (HOU) Out; Stephen Curry, Anthony Davis, De'Anthony Melton, Gary Payton II (GS) Out; Joel Embiid, Ariel Hukporti, LeBron James (PHI) Out; Dillon Brooks, Koa Peat, Mark Williams (PHX) Out; Miles McBride, Mohamed Diawara (NY) Out; Jalen Smith (CHI) Out; Devin Carter (BOS) Out.
  - Official 4:07 PM PT availability notes also list CHI Tobe Awaka, Jaylin Sellers, Dailyn Swain **Out**; the 4:45 predictions file still shows them `Not listed` (source mismatch). None is drafted. **Nic Claxton is official Available** (was Probable earlier).
- **Role/offer flags:** 9 legs are model-only and not confirmed on a fresh Dabble board. The 10:56 held-slip board was built with an earlier injury report (1:45 PM ET PDF) and before the Sengun downgrade; every leg needs an app-side recheck.

---

## 4. Standing rules, provenance, and validation compliance

Current Dabble Picks standing rules (`research/dabble_tracking/CHECKLIST.md` v2.0/v2.1; `ALL_TIME_AUTOPSY_2026-12-26.md`; `build_dabble16_v2.py`):

**What the draft satisfies (by construction on displayed probabilities):**
- Exactly 16 legs; 4 legs/game in each of 4 games; 1 leg/player; max 1 leg per team per stat (NY: Brunson DD + Shamet 3PT + Hart TD; UTAH: Markkanen DD; PHI: Edgecombe DD + Maxey TD; PHX: Maluach 3PT + Bridges DD; HOU: Jabari DD + Amen TD; GS: Lendeborg DD + Podziemski 3PT; BOS: George DD + Robinson 3PT; CHI: Buzelis DD + Claxton TD).
- DD/TD Less capped at 3 per game (3 each in all 4 games); other NBA Less per game: PHI@PHX 1 (Maluach), BOS@CHI 1 (Robinson), NY@UTAH 0, HOU@GS 0.
- <=2 NBA threes More 0.5: 2 (Shamet, Podziemski) — at cap.
- Side cap <=10 lifted only if every majority-side leg >=75%: 14 Less / 2 More; every Less leg is >=79.3% on its displayed basis, so the side-cap exception is met on displayed numbers.
- No NHL goals Less or NHL assists Less 0.5 (no NHL legs); no NFL props; NBA only.
- No Q/O/D/DTD players selected; projected minutes all >=12; all players have observed history in the predictions file.
- Probability floor 0.70 on displayed numbers: all 16 >=79.3% on displayed numbers (no `BELOW_PROB_FLOOR` flag on displayed numbers).
- `research/strategy_lab/LEG_SELECTION_LEADERBOARD.md` last run 2026-12-26: **0 WINNERS** (18 LEAD, 515 DEAD, 2,302 open; paper only).

**What still fails or is unverified (must be read before use):**
- **Provenance:** 0 certified model probabilities. 7 legs have sharp market prices from the 10:56 board, but the calibration registry rejected all model legs today. 9 legs are **model-only** (uncalibrated raw PMF or DD/TD independence proxy) with no market price. Under the strict `NO_MODEL_P` / provenance filter this draft is **not placeable** without a fresh certified board or an explicit waiver.
- **Chronic leak gate:** NBA threes Less needs verified sharp `sharp_p >= 0.75`, not model or Dabble-only. #6 Maluach (sharp 86.8%) passes; **#16 Mitchell Robinson (model-only 87.1%) fails** the sharp gate. No other threes Less legs are used.
- **Model-above-market cap:** #2 Markkanen model proxy 89.5% vs sharp market 79.3% (+10.2 pp), #9 Jabari 93.5% vs 86.6% (+6.9 pp), #11? no market. v2.1's 7 pp model-above-market cap applies only when `market_fair_p < 0.75`; Markkanen/Jabari markets are >=0.75, so the strict cap is not triggered, but the disagreement is flagged.
- **Stale market anchors:** 7 sharp prices are from 10:56 AM PT (~6 hours old at run time); lines may have moved or closed.
- **App-offer unverified:** 9 model-only legs may not be offered by Dabble at these exact lines; `app_not_offered.json` was not refreshed for today. Verify every leg in the app.
- **Payout floor unknown:** multipliers and shield rules are not in the derived files; likely low all-16 payout if 0.5x legs dominate. Read the actual betslip before any stake.
- **Late-run validity:** BOS@CHI (5:00 PM PT) had already tipped at write time. For a live slip, the only remaining NBA games are NY@UTAH, PHI@PHX, HOU@GS (max 12 legs under 4/game); the later NHL games have unconfirmed goalies. **No live 16-leg slip is valid now.**
- **Validation guardrails (CoS-064):** No synthetic-ask ROI claim (no `fs_parlay_legs` rows used); no ET box-score date join was needed; no maker-priced ROI/EDGE claim was made, so the FBQ-400 adverse-selection simulator is not applicable; all local Python was lightweight parsing/JSON/PMF arithmetic (<512 MB).

---

## 5. Alternates by game

| Game (start PT) | Alternates (basis / prob) | Notes |
|---|---|---|
| NY @ UTAH (6:00) | **Josh Hart DD Less 0.5 — sharp 80.9%** (10:56 board; conflicts with Brunson NY DD — swap for #1 if preferred); Jose Alvarado 3PT More 0.5 — sharp/Dabble 65.2%; Jaren Jackson Jr. 3PT More 0.5 — sharp 65.9% (both at/below 70% floor and 3PT More cap); Andre Drummond 3PT Less 0.5 — model 87.9% (12.1 min); James Wiseman 3PT Less 0.5 — model 88.8% (11.1 min); Mikal Bridges 3PT More 0.5 — model 86.6% | Model alternates are chronic-leak `threes Less` or 3PT More; all need app verification. Keep max 1 NY DD. |
| PHI @ PHX (6:00) | Adem Bona 3PT Less 0.5 — model 86.0% (15.1 min; chronic-leak model-only); Duop Reath 3PT Less 0.5 — model 90.0% (4.0 min, deep bench); Tacko Fall 3PT Less 0.5 — model 92.4% (6.4 min); Anfernee Simons 3PT More 0.5 — model 84.6%; Tyrese Maxey 3PT More 0.5 — model 83.5% | No additional sharp-market leg beyond the three used. Deep-bench offers are risky; verify app. |
| HOU @ GS (7:00) | Amen Thompson DD Less 0.5 — sharp 79.1% (backup; conflicts with Jabari HOU DD — swap for #9); Oscar Tshiebwe 3PT Less 0.5 — model 90.5% (6.2 min); Clint Capela 3PT Less 0.5 — model 87.9% (11.0 min); Steven Adams 3PT Less 0.5 — model 89.5% (12.4 min); Reed Sheppard 3PT More 0.5 — model 78.2% | **Alperen Sengun triple-double Less 0.5 (sharp 86.6%) — EXCLUDE: Questionable official 4:00 PM PT report / Day-To-Day.** |
| BOS @ CHI (5:00 — tipped) | Isaac Okoro 3PT More 0.5 — sharp 64.6% (market-confirmed; 3PT More cap would require dropping Shamet or Podziemski); Derrick White DD Less 0.5 — model 93.0%; Payton Pritchard DD Less 0.5 — model 96.5%; Jayson Tatum 3PT More 0.5 — model 93.1%; Buddy Hield 3PT More 0.5 — model 91.1%; Norman Powell DD Less 0.5 — model 99.0%; Nic Claxton 3PT Less 0.5 — model 79.2% | Game already tipped; alternates for record only. |
| **SEA @ VAN (6:30) — GOALIE UNCONFIRMED; DO NOT USE** | Brock Boeser points More 0.5 — sharp 65.1% (10:56 board); no other unstarted NHL row in derived files | SEA Joey Daccord Expected; VAN Merilainen Confirmed; SEA B2B. **Dropped.** |
| **TOR @ LA (7:00) — GOALIE UNCONFIRMED; DO NOT USE** | No unstarted price row in derived files | TOR Bobrovsky Expected; LA Forsberg Confirmed. **No leg drafted.** |

---

## 6. Near-miss lines and inverse side

- Every row above lists the same line, opposite side, with implied probability = 100% minus the drafted-side probability. If a drafted line barely hits (e.g., a player finishes one stat short of a double-double), the inverse side on that same line would have been the easy side; these are the near-miss risks to watch on the slip.
- Recent already-written grading examples:
  - Dec 28 held slip `2026-12-28_dabble16_1521` graded **14/16**; both misses were **NBA threes More 0.5** legs (Allen Graves 0 actual threes, Jeremiah Fears 0 actual threes). The inverse **3-pointers Less 0.5** would have hit both. Source: `research/dabble_tracking/slips/2026-12-28_dabble16_1521.md` final grade.
  - STATUS.md (Dec 30 10:58 AM PT) records paper grades: Dec 17 1523 **11/16**, Dec 25 main_1131 **9/16**, Dec 26 1506 A/B/C **10, 8, 10/16**, Dec 28 1521 **14/16**; no Dec 29 slip. No Dec 30 slip placed.
  - All-time autopsy: 61 settled final slips, only **6 reached 15 or 16**; 44 hit 12 or fewer. The near-miss inverse perspective does not make a 16-leg slip safe — one miss changes the ticket outcome.
- Within this draft, the closest near-miss candidates are the 3PT More 0.5 legs (#3 Shamet, #12 Podziemski; inverse 10.7%/8.3% Less) and the market-lowest DD Less legs (#2 Markkanen 20.7% inverse, #10 Lendeborg 19.9% inverse). Those four carry the highest single-leg miss risk.

---

## 7. Risks, flags, false-positive concerns, and limitations

- **False-positive flag — model-only 99%+ legs:** #4 Hart TD Less 99.4%, #8 Maxey TD Less 99.9%, #11 Amen TD Less 99.9%, #15 Claxton TD Less 99.99% are from a raw independence proxy over model PMFs, not a market or calibrated probability. Near-100% looks like false precision; market price likely lower. Do not trust these as near-certain without a sharp price.
- **False-positive flag — NBA threes Less chronic leak:** all-time final-leg hit rate for NBA threes Less is **78/130 = 60.0%** (`ALL_TIME_AUTOPSY_2026-12-26.md`). #6 Maluach has a real sharp 86.8% (passes gate), but #16 Robinson is model-only 87.1% and fails the sharp-consensus gate. Treat both as fragile.
- **False-positive flag — 3PT More small-n cap:** #3 Shamet 89.3% and #12 Podziemski 91.7% are model-only; all-time NBA threes More 0.5 is **22/35 = 62.9%**; checklist caps this leg type at 2 (at cap).
- **False-positive flag — DD/TD cluster:** 12 of 16 legs are DD/TD Less (3 per game each); the checklist says treat DD/TD Less as correlated. The all-16 independence number (18.79%) is not a joint distribution estimate.
- **Board limitation:** the fresh derived lists (`data/lists/*_2026-12-30*.md`, generated 3:52–3:59 PM PT) expose only 4 games because of the 60-market-side truncation; all four were live/final by write time. The complete `master.db.list_snapshots` was not opened. Later-game prices come from the 10:56 AM PT held-slip file only. **This is not a proven global maximum joint probability.**
- **Stale anchor prices:** 7 sharp-market legs are ~6 hours old; line movement, injury news, or steam not reflected. The held slip itself was a paper/held slip never delivered or placed and used an earlier injury PDF.
- **Team/roster source oddities:** the 4:45 PM predictions file assigns Paul George to BOS and lists LeBron James on PHI (Out); selected players match the predictions file but must be checked against the live app roster/game mapping before any use.
- **No certified model:** all list files report calibration registry rejection; no certified selected-policy probability exists for any leg. No ROI/EDGE/EV claim.
- **Reference-input status:** `research/dabble16_daily` contains only Nov 10–12 build scripts/JSON (stale; not used). `research/strategy_lab/LEG_SELECTION_LEADERBOARD.md` 0 WINNERS. `research/forward_tracker/report_2026-12-30.md` (10:12 AM PT) used only as already-written grading context: all graded 37,827 legs hit 83.3% vs mean ask 84.1% (−0.9 pp, edge none, SEED-MIX). `scripts/nhl_goalie_pretip.py` DB was not opened; derived DFO/availability files were used. No SQLite DB, credential file, live process, port 8787, recorder, or production model was touched. No external message. No git commit/push.
- **Scratch/output files (only under `research/freebuff_runs/dabble16_20261230_work/`):** `parse_dabble_20261230.py` (lightweight list parser), `dabble_rows_2026-12-30.json` (120 rows from the four list files, all starting before 4:30 PM PT), `selection_2026-12-30.json` (draft legs). No raw prediction dumps created; no existing study report overwritten. Deliverable report copied to `research/ops/llm_routine_dispatcher/reports/00_FBQ-LLMR-dabble16_prep-20261230-1445.md` after confirming the target was not git-tracked and did not exist.

---

## 8. Suggested next steps (only if Blaine wants a live attempt)

1. **Accept the late-run reality:** BOS@CHI has tipped; the live-valid NBA pool is only NY@UTAH, PHI@PHX, HOU@GS. With max 4 legs/game, 12 legs is the ceiling, and no NHL game has confirmed both goalies (SEA Daccord Expected; TOR Bobrovsky Expected). Under current rules, log **NO-SLIP** for Dec 30 live play.
2. If Blaine explicitly waives the NO_MODEL_P / 8pp / chronic-leak / app-offer rules for a record draft, verify all 16 lines on the Dabble app (especially 9 model-only legs and the 99%+ triple-double Less legs), check the actual betslip multipliers, and re-price from a fresh full board. Do not copy stale 10:56 prices.
3. If a 12-leg live core is wanted for discretionary use, the best remaining unstarted legs are #1, #2, #3, #4 (NY@UTAH), #5–#8 (PHI@PHX), and #9–#12 (HOU@GS); all still require the flags above. Keep max 3 DD/TD Less per game and 3PT More cap at 2.
4. Recheck goalies near 6:15 PM PT: **SEA @ VAN Daccord**, **TOR @ LA Bobrovsky**. If either confirms, the corresponding NHL skater market could be re-evaluated from a fresh board.
5. Recheck **Alperen Sengun** (Questionable) before any HOU leg use; he is excluded here. Recheck official NBA injury report for late scratches before any live entry.
