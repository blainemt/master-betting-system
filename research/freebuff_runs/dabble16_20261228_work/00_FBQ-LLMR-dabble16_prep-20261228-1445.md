# **DRAFT** — Dabble 16-leg prep, 2026-12-28 (1445 PT)

**Status: DRAFT ONLY. No slip, order, RFQ, or message was created. Stake committed: $0.00. Nothing goes live without Blaine's explicit yes. Blaine places Dabble slips himself.**

Run context: 2026-12-28 ~3:05–3:15 PM PT, before the 4:00 PM PT first tips. Read-only research only. No SQLite database was opened (including `data/nhl_goalie_pretip.sqlite3`, `data/master.db`, `data/snapshots.db`). No live process, port 8787, recorder, API, or credential file was touched. No git commit or push. All scratch files are in `research/freebuff_runs/dabble16_20261228_work/`.

---

## 0. Bottom line (read this before the table)

1. **This is a board-led draft, not a certified edge slip.** Today's top-list builds have **zero certified model probabilities**: the calibration registry rejected every eligible model leg (all100: 40 NBA + 50 NHL + 10 NFL; props50: 24 NBA + 30 NHL + 6 NFL; reason `registry_expired_or_evaluation_not_started` / `no_operational_certificate_for_exact_selected_policy_scope`). Every Dabble row used below is **market-only no-vig consensus**, not our model. No ROI/EDGE claim is made.
2. **Standing-order conflict:** 9 of the 16 drafted legs are NHL goals/assists Less (blocked by the Nov 25 NHL goals Less order and the Dec 3 NHL assists Less 0.5 order), 2 are NFL props (off under CoS-028), and all 16 are `NO_MODEL_P` market-only rows. Under current Dabble Picks standing rules, **no valid 16-leg slip exists from the derived files available to this run**. Section 4 gives a compliant-market fallback that fails the 0.70 probability floor and several v2.1 constraints; the practical recommendation is **NO-SLIP unless Blaine explicitly waives the standing orders**.
3. **Visible-board limitation:** the derived markdown lists expose Dabble pick'em rows for only **6 games** (NHL DET@BUF, EDM@WSH, NSH@FLA; NBA NOP@TOR, CLE@BOS; NFL NYG@DET) because the lists truncate at 50/100 market-sides. The slate has more games (NBA: GSW@PHX, MIN@DEN, CHI@ATL; NHL: VGK@MIN, SJ@WPG, TB@CAR, LA@VAN; NCAAF bowls; NCAAB; MLB has no games). The complete list snapshot lives in `master.db.list_snapshots`, which was not opened. **This is therefore not a proven global maximum joint probability.**
4. **Goalie/injury results (derived capture, 2:40–2:41 PM PT):** all drafted DET@BUF and EDM@WSH skater legs have at least one goalie side clear except **WSH Logan Thompson is "Likely" (not Confirmed)**; **NSH Juuse Saros is Unconfirmed**, so the Aaron Ekblad leg is flagged and optionally dropped. DET@BUF both goalies Confirmed (Postava, Ellis). Injury DTD players excluded: Zion Williamson, Jiri Kulich, Matt Roy, Derrick White.
5. **Joint probability (16 legs, independent approximation): 0.41% all-16**; P(15 or 16) 3.24%; P(14 or 16) 12.19%; expected hits 11.51/16; average leg 71.95%. Same-game positive correlation (same-direction goals/assists unders) likely raises all-16 somewhat vs independence, but this remains a lottery ticket. All-time Dabble final 16-leg slips: 1 of 61 hit 16/16, average 10.82 hits (autopsy 2026-12-26).

---

## 1. Draft 16 legs (board-led, highest joint probability from visible rows)

Selection rules used: Dabble pick'em rows visible in derived files; one leg per player; max 4 legs per game; all available 6 games represented; no opposing sides of the same line; DTD players excluded. Probabilities are **market no-vig consensus** at the shown capture time (2:31–2:35 PM PT Dec 28). Model probability: **none certified today** (`NO_MODEL_P`).

Draft slip stake: **$0.00** (not placed). Payout must be read from the Dabble betslip; do not assume the standard 16-pick table for shield-adjusted picks.

| # | Sport | Game (start PT) | Player / market | Line | Side | Hit-probability basis (market no-vig) | Risk notes / flags |
|---:|---|---|---|---:|---|---:|---|
| 1 | NHL | Detroit Red Wings @ Buffalo Sabres (4:00 PM) | **Konsta Helenius — Goals** | 0.5 | **Under** | 85.3% | DET/BUF goalies confirmed (Postava/Ellis). Market-only. **NHL goals Less standing order (Nov 25) — blocked unless waived.** Part of 4-leg same-game goals-under cluster; 1 goal flips it. |
| 2 | NHL | Detroit Red Wings @ Buffalo Sabres (4:00 PM) | **J.T. Compher — Goals** | 0.5 | **Under** | 84.9% | Same as #1; DET forward, correlated with #3/#4. Market-only. Goals Less standing order. No injury flag. |
| 3 | NHL | Detroit Red Wings @ Buffalo Sabres (4:00 PM) | **Michael Brandsegg-Nygård — Goals** | 0.5 | **Under** | 83.9% | Same as #1. Goals Less standing order. Correlated with #1/#2/#4. |
| 4 | NHL | Detroit Red Wings @ Buffalo Sabres (4:00 PM) | **Andrew Copp — Goals** | 0.5 | **Under** | 83.5% | Same as #1. Goals Less standing order. Correlated with #1–#3. |
| 5 | NHL | Edmonton Oilers @ Washington Capitals (4:00 PM) | **Ryan Nugent-Hopkins — Goals** | 0.5 | **Under** | 82.5% | **Flag: WSH goalie Logan Thompson is "Likely", not Confirmed** (EDM Jarry Confirmed). EDM skater faces Thompson. Market-only. Goals Less standing order. |
| 6 | NHL | Edmonton Oilers @ Washington Capitals (4:00 PM) | **Alex Ovechkin — Goals** | 0.5 | **Under** | 82.0% | WSH skater faces EDM Jarry (Confirmed); own goalie Thompson "Likely" — flag. Market-only. Goals Less standing order. |
| 7 | NHL | Edmonton Oilers @ Washington Capitals (4:00 PM) | **Dylan Strome — Goals** | 0.5 | **Under** | 81.4% | Same goalie flag as #5–#6. Market-only. Goals Less standing order. |
| 8 | NHL | Edmonton Oilers @ Washington Capitals (4:00 PM) | **Pierre-Luc Dubois — Goals** | 0.5 | **Under** | 79.6% | Same goalie flag as #5–#6. Market-only. Goals Less standing order. |
| 9 | NHL | Nashville Predators @ Florida Panthers (4:00 PM) | **Aaron Ekblad — Assists** | 0.5 | **Under** | 75.0% | **Flag: NSH goalie Juuse Saros is Unconfirmed**; FLA Schmid Confirmed. FLA skater faces Saros. Market-only. **NHL assists Less 0.5 standing order (Dec 3) — blocked unless waived.** Only 1 visible qualified NSH@FLA row; drop this game if strict confirmed-goalie rule. |
| 10 | NBA | New Orleans Pelicans @ Toronto Raptors (4:30 PM) | **Immanuel Quickley — Rebounds + Assists** | 11.5 | **Under** | 59.2% | Market-only; no injury flag. Near coinflip. 3 TOR legs in this game (#10–#12); correlated with #11. |
| 11 | NBA | New Orleans Pelicans @ Toronto Raptors (4:30 PM) | **Collin Murray-Boyles — Rebounds + Assists** | 9.5 | **Under** | 58.3% | Market-only; no injury flag. Near coinflip. Same-game correlation with #10. |
| 12 | NBA | New Orleans Pelicans @ Toronto Raptors (4:30 PM) | **RJ Barrett — Rebounds + Assists** | 9.5 | **Over** | 54.5% | Market-only; no injury flag. **Weakest tier; near coinflip.** Opposite direction to #10/#11 helps balance correlation. |
| 13 | NBA | Cleveland Cavaliers @ Boston Celtics (5:00 PM) | **Jarrett Allen — Blocks** | 0.5 | **Over** | 63.7% | Market-only; no injury flag. Blocks are volatile; 0 blocks flips it. Only 2 CLE@BOS legs. |
| 14 | NBA | Cleveland Cavaliers @ Boston Celtics (5:00 PM) | **Payton Pritchard — Points + Assists** | 19.5 | **Under** | 54.5% | Market-only; no injury flag. **Weakest tier; near coinflip.** |
| 15 | NFL | New York Giants @ Detroit Lions (5:15 PM) | **Jared Goff — Passing TDs** | 2.5 | **Under** | 62.8% | Market-only. **NFL props off under CoS-028 — blocked unless waived.** NFL legs −6.4 pp hit-ask over 7d (already-written calibration report). Correlated with #16 (same game, both QB unders). |
| 16 | NFL | New York Giants @ Detroit Lions (5:15 PM) | **J.J. McCarthy — Passing TDs** | 1.5 | **Under** | 60.1% | Market-only. **NFL props off under CoS-028 — blocked unless waived.** Same-game correlation with #15. No injury flag (listed Active Dec 21). |

**Diversification:** 4 DET@BUF + 4 EDM@WSH + 1 NSH@FLA + 3 NOP@TOR + 2 CLE@BOS + 2 NYG@DET = 16; max 4 per game; 16 unique players. Side mix: 14 Under / 2 Over — this **violates the v2.1 side cap (<=10)** because the Under legs are not all >=75% market no-vig.

---

## 2. Joint probability and payout sanity (independence illustration only)

- All-16 hit probability (independent): **0.411%**.
- P(>=15 of 16): **3.24%**. P(>=14 of 16): **12.19%**.
- Expected hits: **11.51 / 16**. Average leg probability: **71.95%**.
- Same-game same-direction outcomes are positively correlated (a low-scoring DET@BUF or EDM@WSH game helps multiple legs; a multi-goal game hurts several at once). That correlation raises P(all 16) above the independence figure but increases variance. No correlation-adjusted joint estimate is claimed here.
- Dabble 16-pick **Hedge** table in `data/dabble_payouts.json` (standard picks; not necessarily applicable to shielded/adjusted picks): 0 misses 10000x, 1 miss 250x, 2 misses 20x, 3 misses 8x, 4 misses 3x, 5 misses 1x, 6 misses 0.5x. With an expected ~4.5 misses, most outcomes land near the 1x–3x tiers; deep-shield picks can also collapse the all-16 multiplier below the stake (Dec 8/Dec 10 cases in the autopsy). **Read the actual Dabble betslip multiplier before any stake; no EV or ROI claim is made.**

---

## 3. NHL goalie / injury check (derived files, captured 2:40–2:41 PM PT Dec 28)

Source: `research/live_snipe/dec28_inj/df_goalies.html` (DailyFaceoff `__NEXT_DATA__`), `inj_slate.txt` / `inj_*.json` (2:40–2:41 PM PT). `scripts/nhl_goalie_pretip.py` writes to SQLite `data/nhl_goalie_pretip.sqlite3`; that DB was **not opened** under the no-SQLite rule, so this derived HTML/JSON capture is the goalie basis.

| NHL game | Away goalie | Status | Home goalie | Status | Use in draft |
|---|---|---|---|---|---|
| Detroit Red Wings @ Buffalo Sabres | Michal Postava | **Confirmed** | Colten Ellis | **Confirmed** | Clear; legs #1–#4 |
| Edmonton Oilers @ Washington Capitals | Tristan Jarry | **Confirmed** | Logan Thompson | **Likely (not Confirmed)** | Flag all EDM@WSH legs #5–#8 |
| Nashville Predators @ Florida Panthers | Juuse Saros | **Unconfirmed** | Akira Schmid | **Confirmed** | Flag Ekblad #9; optional drop |
| Vegas Golden Knights @ Minnesota Wild | Carter Hart | Confirmed | Filip Gustavsson | Confirmed | No visible Dabble rows |
| San Jose Sharks @ Winnipeg Jets | Alex Nedeljkovic | Confirmed | Stuart Skinner | Confirmed | No visible Dabble rows |
| Tampa Bay Lightning @ Carolina Hurricanes | Andrei Vasilevskiy | **Unconfirmed** | Pyotr Kochetkov | Confirmed | No visible Dabble rows |
| Los Angeles Kings @ Vancouver Canucks | Anton Forsberg | **Likely (not Confirmed)** | Kevin Lankinen | Confirmed | No visible Dabble rows |

Page header at capture: **10 of 14 confirmed**. Unconfirmed/Likely goalies: Vasilevskiy (TB), Saros (NSH), Thompson (WSH), Forsberg (LAK).

Injury/DNP flags in the list rows: **excluded** Jiri Kulich (Goals Under 0.5, Day-To-Day), Zion Williamson (Steals Under 1.5 / P+A Over 24.5, Day-To-Day), Matt Roy (Assists Under 0.5, Day-To-Day), Derrick White (Points+Rebounds Over 18.5, Day-To-Day). Selected 16 players have no injury flag in the derived injury capture. NFL selected players (Goff, McCarthy) are listed Active (Dec 21 reports); no current game-status flag in the derived file.

---

## 4. Standing-order conflict and compliant-market fallback (not a valid slip)

Current Dabble Picks standing rules (`research/dabble_tracking/CHECKLIST.md`, v2.1; `ALL_TIME_AUTOPSY_2026-12-26.md`; `build_dabble16_v2.py`):

- **NHL goals Less stays excluded** (Nov 25 standing order; do not quietly reintroduce). Blocks #1–#8.
- **NHL assists Less 0.5 stays excluded** (Dec 3; app did not offer Less). Blocks #9.
- **NFL props stay off** (CoS-028). Blocks #15–#16.
- **Drop all `NO_MODEL_P` / market-only legs.** Today all 16 are market-only; the calibration registry rejected every model leg.
- **Probability floor** `market_fair_p >= 0.70`; if short, fill from >=65% then lower and flag `BELOW_PROB_FLOOR`. Main draft has 9 legs at >=70% (the blocked NHL ones) and 7 legs at 54.5–63.7%.
- **<=4 legs/game; side cap <=10 unless every majority-side leg >=75%; <=2 NBA Less per game.** Main draft complies on max 4/game and 2 NBA Less in NOP@TOR, but violates the side cap (14 Under).

If the standing orders are enforced, the best allowed-market 16 visible rows are all NBA combos/blocks/steals and NHL More/saves, with **no leg at 70%+**. I list them only to show why a compliant slip is not viable; **do not place this fallback**:

| # | Sport | Game | Player / market | Side & line | Market no-vig |
|---:|---|---|---|---|---:|
| F1 | NBA | NOP @ TOR | Immanuel Quickley — Rebounds + Assists | Under 11.5 | 59.2% |
| F2 | NBA | NOP @ TOR | Collin Murray-Boyles — Rebounds + Assists | Under 9.5 | 58.3% |
| F3 | NBA | NOP @ TOR | RJ Barrett — Rebounds + Assists | Over 9.5 | 54.5% |
| F4 | NBA | NOP @ TOR | Jamal Shead — Rebounds + Assists | Over 6.5 | 53.4% |
| F5 | NBA | NOP @ TOR | Jeremiah Fears — Rebounds + Assists | Over 8.5 | 53.4% |
| F6 | NBA | CLE @ BOS | Jarrett Allen — Blocks | Over 0.5 | 63.7% |
| F7 | NBA | CLE @ BOS | James Harden — Points + Rebounds | Over 21.5 | 54.5% |
| F8 | NBA | CLE @ BOS | Payton Pritchard — Points + Assists | Under 19.5 | 54.5% |
| F9 | NBA | CLE @ BOS | Paul George — Points + Rebounds | Under 24.5 | 54.5% |
| F10 | NBA | CLE @ BOS | Evan Mobley — Points + Assists | Over 18.5 | 52.2% |
| F11 | NHL | EDM @ WSH | Connor McDavid — Assists | Over 0.5 | 62.4% |
| F12 | NHL | EDM @ WSH | Leon Draisaitl — Assists | Over 0.5 | 55.4% |
| F13 | NHL | EDM @ WSH | Tristan Jarry — Saves | Under 24.5 | 51.1% |
| F14 | NHL | DET @ BUF | Rasmus Dahlin — Assists | Over 0.5 | 55.8% |
| F15 | NHL | DET @ BUF | Michal Postava — Saves | Over 22.5 | 51.7% |
| F16 | NHL | NSH @ FLA | Aleksander Barkov — Assists | Over 0.5 | 50.8% |

Fallback diagnostics: independent all-16 **0.0075%**; average leg 55.3%; 5 legs in NOP@TOR and 5 in CLE@BOS (violates max 4/game); 11 Over / 5 Under (violates side cap); **every leg below the 0.70 floor (`BELOW_PROB_FLOOR`)**; all market-only (`NO_MODEL_P`); goalie flags still apply to EDM@WSH/NSH@FLA. Therefore: **NO-SLIP under current rules** unless Blaine explicitly waives the Nov 25 / Dec 3 / CoS-028 / NO_MODEL_P rules or a fresh full board with certified model probabilities arrives before tip.

---

## 5. Alternates by game

| Game | Alternates (market no-vig; same capture) | Notes |
|---|---|---|
| DET @ BUF | Jiri Kulich Goals Under 0.5 80.2% — **exclude (Day-To-Day)**; Rasmus Dahlin Goals Under 0.5 79.1%; Marco Kasper Assists Under 0.5 78.9%; Olen Zellweger Assists Under 0.5 78.8%; Emmitt Finnie Goals Under 0.5 75.0% | Kasper/Zellweger assists Less are also blocked by Dec 3 order; **Zellweger is listed under DET@BUF but is not a DET/BUF skater — verify name/team mapping on Dabble.** Next allowed-market alternate: Rasmus Dahlin Assists Over 0.5 55.8%. |
| EDM @ WSH | Ilya Protas Goals Under 0.5 79.3%; Vasily Podkolzin Goals Under 0.5 79.1%; Tom Wilson Goals Under 0.5 78.6%; Cole Hutson 77.5%; Ryan Leonard 74.5%; Connor McDavid Assists Over 0.5 62.4%; Leon Draisaitl Assists Over 0.5 55.4%; Tristan Jarry Saves Under/Over 24.5 51.1% | Goals Less blocked; More/assists and saves allowed only with goalie flag. If strict confirmed-goalie, replace RNH with a WSH skater or drop EDM@WSH. |
| NSH @ FLA | Aleksander Barkov Assists Over 0.5 50.8% | Only other visible NSH@FLA row. Saros Unconfirmed; if strict, drop this game entirely. |
| NOP @ TOR | Collin Murray-Boyles Steals Over 1.5 55.8% (same player as #11 — do not double; replace #11 if used); Michael Porter Jr. Rebounds + Assists Under 8.5 54.5%; Jamal Shead Points + Assists Under 12.5 53.4%; Ja'Kobe Walter Points + Rebounds Under 15.5 53.4%; Jeremiah Fears Rebounds + Assists Over 8.5 53.4%; Jalen Green Points + Assists Over 17.5 52.2% | Zion Williamson Steals Under 1.5 63.2% — **exclude (Day-To-Day)**. Keep <=2 NBA Less legs in this game; currently #10/#11 are the 2 Less legs. |
| CLE @ BOS | James Harden Points + Rebounds Over 21.5 54.5%; Paul George Points + Rebounds Under 24.5 54.5%; Mitchell Robinson Points + Rebounds Under 12.5 53.4%; Evan Mobley Points + Assists Over 18.5 52.2% | Derrick White Points + Rebounds Over 18.5 52.2% — **exclude (Day-To-Day)**. |
| NYG @ DET | Tyrone Tracy Jr. Receptions Under 1.5 55.6%; Jahmyr Gibbs Receptions Under 4.5 55.2%; Cam Skattebo Receptions Under 1.5 52.3% | All NFL props blocked by CoS-028; keep only if waived. |

---

## 6. Near-miss lines and inverse side (same line, opposite side)

| # | Drafted leg | Inverse side (no-vig) | Near-miss condition |
|---:|---|---:|---|
| 1 | Helenius Goals Under 0.5 | Over 0.5 = 14.7% | 1 goal misses by 1; inverse is a 14.7% longshot, not a close alternate |
| 2 | Compher Goals Under 0.5 | Over 0.5 = 15.1% | 1 goal; inverse 15.1% |
| 3 | Brandsegg-Nygård Goals Under 0.5 | Over 0.5 = 16.1% | 1 goal; inverse 16.1% |
| 4 | Copp Goals Under 0.5 | Over 0.5 = 16.5% | 1 goal; inverse 16.5% |
| 5 | Nugent-Hopkins Goals Under 0.5 | Over 0.5 = 17.5% | 1 goal; inverse 17.5% |
| 6 | Ovechkin Goals Under 0.5 | Over 0.5 = 18.0% | 1 goal; inverse 18.0% |
| 7 | Strome Goals Under 0.5 | Over 0.5 = 18.6% | 1 goal; inverse 18.6% |
| 8 | Dubois Goals Under 0.5 | Over 0.5 = 20.4% | 1 goal; inverse 20.4% |
| 9 | Ekblad Assists Under 0.5 | Over 0.5 = 25.0% | 1 assist; inverse 25.0% |
| 10 | Quickley Rebounds+Assists Under 11.5 | Over 11.5 = 40.8% | 12+ R+A misses by 1; **near-coinflip** |
| 11 | Murray-Boyles Rebounds+Assists Under 9.5 | Over 9.5 = 41.7% | 10+ R+A misses by 1; **near-coinflip** |
| 12 | Barrett Rebounds+Assists Over 9.5 | Under 9.5 = 45.5% | 9 or fewer misses by 1; **near-coinflip** |
| 13 | Allen Blocks Over 0.5 | Under 0.5 = 36.3% | 0 blocks; inverse 36.3% |
| 14 | Pritchard Points+Assists Under 19.5 | Over 19.5 = 45.5% | 20+ P+A misses by 1; **near-coinflip** |
| 15 | Goff Passing TDs Under 2.5 | Over 2.5 = 37.2% | 3 pass TDs; inverse 37.2% |
| 16 | McCarthy Passing TDs Under 1.5 | Over 1.5 = 39.9% | 2 pass TDs; inverse 39.9% |

Near-miss watch: legs #10–#16 at 54.5–63.7% are the closest to coinflips. If one barely hits, the inverse side would have easily hit; those are the first swap candidates. The same-game goals/assists unders (#1–#9) fail on a single event, not on a near-miss line; their inverse sides are longshots (14.7–25.0%), so do not treat the inverse as a "safe" alternate.

---

## 7. False-positive flags and data-quality notes

- **No certified model probability today.** The calibration registry rejected all model legs (`registry_expired_or_evaluation_not_started`; `no_operational_certificate_for_exact_selected_policy_scope`). Treat every probability in this report as **market-implied no-vig**, not our model. No edge, ROI, or EDGE=True claim.
- **Market no-vig is not a positive edge.** Already-written reports: forward tracker 2026-12-28 shows all graded legs hit-ask **-0.9 pp** (SEED-MIX), and price band 0.95+ is **REAL negative** (-2.5 pp, 95% CI [-3.3, -1.7]); calibration 2026-12-28 shows 7d NFL **-6.4 pp** and 30d **-6.1 pp**. High-probability legs can still lose money versus price.
- **Truncated visible board / missing games.** Only 6 games' Dabble pick'em rows appear in the derived markdown files; the full board includes more NBA/NHL games and NCAAF bowls. Full rows are in `master.db.list_snapshots` (not opened). A truly maximum joint-probability 16-leg set would need the full board before tip; today's draft is the best from the visible subset only.
- **Possible name/team mapping errors in derived lists:** Olen Zellweger appears under DET@BUF, Shane Wright under NSH@FLA, Alex Tuch under EDM@WSH. Do not copy those rows to a slip without checking the Dabble app mapping. This looks like a derived-list join issue, not a proven player move.
- **Standing-order conflicts:** NHL goals Less (Nov 25) and NHL assists Less 0.5 (Dec 3) are excluded by standing order; NFL props are off (CoS-028); all market-only legs fail the `NO_MODEL_P` provenance filter. The main draft is a research illustration of the highest-probability visible board, not a rule-compliant deliverable.
- **NHL goalie flags:** Logan Thompson (WSH) Likely; Juuse Saros (NSH) Unconfirmed. If either remains unconfirmed at slip time, drop #9 (and consider dropping EDM@WSH legs or replacing RNH with a confirmed-goalie replacement). No confirmed-goalie issue in DET@BUF.
- **Concentration risk:** 4 legs in one DET@BUF game and 4 in one EDM@WSH game, all same-direction goals unders, are positively correlated. Positive correlation raises all-16 probability vs independence but means one high-scoring game can kill multiple legs at once. NBA/NFL legs #10–#16 are near coinflips and lower the all-16 estimate sharply.
- **No MLB/NCAAB/NCAAF legs drafted:** MLB has no games (list empty); NCAAF/NCAAB have no Dabble pick'em rows in the derived lists, and the standing Dabble scope is NBA+NHL only. Kalshi protected legs exist for NCAAF but are not Dabble lines and are not used here.
- **Reference-input availability:** `research/dabble16_daily` contains only Nov 10–12 scripts/JSON (stale for Dec 28; not used for selection). `research/strategy_lab/LEG_SELECTION_LEADERBOARD.md` (Dec 26) has **0 WINNERS**. `research/forward_tracker/report_2026-12-28.*` is the written grading report used above. `scripts/nhl_goalie_pretip.py` targets a SQLite DB that was not opened; the derived DailyFaceoff capture in `research/live_snipe/dec28_inj/df_goalies.html` was used instead.
- **No live action:** no slip/order/RFQ placed or modified, no external message sent, no production model touched, no git commit/push. **DRAFT only; do not place without Blaine's explicit yes.**

---

## 8. Suggested next steps (before first tip ~4:00 PM PT)

1. Blaine decides whether to **waive** the Nov 25 NHL goals Less order, Dec 3 NHL assists Less 0.5 order, and/or CoS-028 NFL props order. Without a waiver, log **NO-SLIP** (no rule-compliant 16 exists from these files).
2. If waived, re-pull the **full Dabble board** (including VGK@MIN, SJ@WPG, TB@CAR, LA@VAN, GSW@PHX, MIN@DEN, CHI@ATL) and re-run the probability-first selection; the script/data for this report can be re-run from `research/freebuff_runs/dabble16_20261228_work/`.
3. Re-check goalies at ~3:30 PM PT: WSH Thompson, NSH Saros; drop/replace affected legs if still unconfirmed.
4. Read the actual Dabble betslip multiplier for shield-adjusted 16-pick payout before any dollar stake; do not assume 10,000x. Stake remains **$0.00** in this DRAFT.
