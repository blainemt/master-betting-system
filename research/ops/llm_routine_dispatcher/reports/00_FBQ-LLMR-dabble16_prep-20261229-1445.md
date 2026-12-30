# **DRAFT** — Dabble 16-leg prep, 2026-12-29 (1445 PT)

**Status: DRAFT ONLY. No slip, order, RFQ, or external message was created. Stake committed: $0.00. Nothing goes live without Blaine's explicit yes. Blaine places Dabble slips himself.**

Run context: 2026-12-29 ~2:45–2:55 PM PT, before the 4:00 PM PT first tips. Read-only research only. **No SQLite database was opened** (not `data/master.db`, `data/snapshots.db`, `data/pm.db`, `data/odds_hist.db`, `data/nhl_goalie_pretip.sqlite3`, or any `-wal`/`-shm` file). No live process, port 8787, recorder, API, or credential file was touched. No git commit or push. Target report path did not exist and was not git-tracked before this write. Scratch files are only in `research/freebuff_runs/dabble16_20261229_work/`.

Reference-input status: `research/strategy_lab/LEG_SELECTION_LEADERBOARD.md` (last run 2026-12-26) has **0 WINNERS** (18 LEAD, 515 DEAD, 2,302 open; paper only). `research/dabble16_daily` contains only Nov 10–12 build scripts/JSON (stale; not used). `scripts/nhl_goalie_pretip.py` writes to SQLite `data/nhl_goalie_pretip.sqlite3`, which was **not opened**; the latest derived DFO/ESPN goalie and injury captures on disk were used instead (`research/nhl/near_tip/nhl_near_tip_2026-12-29.{json,md}` generated 2:36 PM PT, and `research/availability/2026-12-29.md` + `research/availability/snapshots/2026-12-29/*_1450PT.json` updated 2:50–2:51 PM PT). `research/forward_tracker/report_2026-12-29.md` (written 10:13 AM PT) is used only as an already-written grading report, not as new fit data.

---

## 0. Bottom line (read this before the table)

1. **This is a board-led draft, not a certified edge slip.** Today's list builds again have **zero certified model probabilities**: the calibration registry rejected every eligible model leg (all100 NHL: 100; all100 NBA: 90; props50 NHL: 50; props50 NBA: 50; unders: 86; reasons `registry_expired_or_evaluation_not_started` / `no_operational_certificate_for_exact_selected_policy_scope`). Every Dabble row used below is **market-only no-vig consensus** (`NO_MODEL_P`), not our model. No ROI or EDGE claim is made.
2. **Standing-order conflict:** of the 16 drafted legs, **8 are NHL goals/assists Less** (4 goals Less in CBJ@MTL blocked by the Nov 25 NHL goals Less order; 4 assists Less 0.5 in DAL@OTT blocked by the Dec 3 order), **3 are NBA assists Less in a chronic-leak market with market_fair < 0.75** (Santi Aldama, Day'Ron Sharpe, Pascal Siakam), and **all 16 are `NO_MODEL_P` market-only rows**. The side cap is also violated (15 Under / 1 Over; majority-side Under legs are not all ≥75%). Under current Dabble Picks standing rules (CHECKLIST v2.1), **no valid 16-leg slip exists from the derived files available to this run**. Section 4 gives an allowed-market fallback that fails the 0.70 floor and still fails provenance; the practical recommendation is **NO-SLIP unless Blaine explicitly waives the standing orders**.
3. **Visible-board limitation:** the fresh derived markdown lists expose Dabble pick'em rows for only **3 of 11 NHL games** (CAR@PIT, CBJ@MTL, DAL@OTT) and **3 NBA games** (CHI@ATL, LAC@IND, ORL@CHA) because the lists truncate at 60 market-sides (props50 NHL shows 60 of 307; props50 NBA shows 60 of 242). The derived 2:11 PM PT unders list adds **86 NBA Unders rows across 8 games** (all NBA games except MIL@OKC). MIL@OKC has only stale 5:48 AM PT `gap_scan` rows in the 7:54 AM PT pick-log snapshot. Fresh rows are therefore missing for 8 NHL games (NSH@TBL, DET@NYR, VGK@CHI, SJS@CGY, STL@COL, NJD@UTA, PHI@SEA, TOR@ANA) and no fresh MIL@OKC row is used. The complete list snapshot lives in `master.db.list_snapshots`, which was **not opened**. **This is therefore not a proven global maximum joint probability.**
4. **NHL goalie/injury results (latest derived files, 2:36–2:50 PM PT):** **CBJ@MTL** DFO says Jet Greaves **CONFIRMED** / Jakub Dobes **CONFIRMED**, but the availability/ESPN probable-starter capture still says Jacob Fowler Expected — **source conflict; flagged, recheck before slip**. **DAL@OTT** DFO and ESPN both confirm Jake Oettinger / Linus Ullmark. **CAR@PIT** DFO says Brandon Bussi **LIKELY** (not Confirmed) and Sergei Murashov **CONFIRMED**, while ESPN's probable list says Bussi/Silovs Expected — conflict; **all CAR@PIT legs are dropped from the main draft** and listed only as flagged alternates. **NSH@TBL** Juuse Saros **UNCONFIRMED**; **DET@NYR** Daniil Tarasov **UNCONFIRMED**. Later games (5:00–7:00 PM PT) had no DFO goalie posted at capture. B2B teams on slate: CAR, DET, NSH, SJS, TBL, VGK (none of the selected NHL teams). All 8 selected NHL players are **KEEP** in the near-tip sidecar with no injury/DROP/DEMOTE flag.
5. **Joint probability (16 legs, independence approximation): 0.252% all-16**; P(≥15) 2.13%; P(≥14) 8.60%; P(≥13) 22.36%; expected hits 11.10/16; average leg **69.35%**. Same-game positive correlation (4 same-direction goals unders in CBJ@MTL; 4 assists unders in DAL@OTT) likely raises all-16 above independence, but one high-scoring or high-assist game can kill several legs at once. All-time Dabble final 16-leg slips: **1 of 61 hit 16/16**, average **10.82 hits** (autopsy 2026-12-26); recent Nov 28–Dec 25 unique final-leg hit rate 65.0%.

---

## 1. Draft 16 legs (board-led, confirmed-goalie NHL only, diversified across games)

Selection rules used: Dabble pick'em rows visible in derived files; **both NHL goalies must be Confirmed** (CAR@PIT dropped); one leg per player; max 4 legs per game; no opposing sides of the same line; all games unstarted; NBA + NHL only; exclude Questionable/Out/Day-To-Day/GTD/Scratched (Probable flagged and excluded). Probabilities are **market no-vig consensus** at the shown capture time. Model probability: **none certified today** (`NO_MODEL_P`).

Draft slip stake: **$0.00** (not placed). Payout is unknown for several rows ("non-standard Dabble multiplier — payout unknown" flag); read the actual Dabble betslip multiplier. Do not assume the standard 16-pick table for shield-adjusted picks.

| # | Sport | Game (start PT) | Player — market | Line | Side | Hit-probability basis (market-only) | Risk notes / flags | Inverse side (no-vig) / near-miss |
|---:|---|---|---|---:|---|---:|---|---|
| 1 | NHL | Columbus Blue Jackets @ Montreal Canadiens (4:00 PM) | **Luca Del Bel Belluz — Goals** | 0.5 | **Under** | 82.0% no-vig consensus (list, 2:12 PM PT) | DFO Greaves/Dobes **CONFIRMED**, but ESPN/availability still lists Fowler Expected — **source conflict; recheck**. **NHL goals Less standing order (Nov 25)**. Market-only `NO_MODEL_P`. | Over 0.5 = 18.0%; 1 goal misses by 1 |
| 2 | NHL | Columbus Blue Jackets @ Montreal Canadiens (4:00 PM) | **Valeri Nichushkin — Goals** | 0.5 | **Under** | 81.4% no-vig consensus (list, 2:12 PM PT) | Same goalie source-conflict flag and goals Less standing order. `NO_MODEL_P`. | Over 0.5 = 18.6%; 1 goal |
| 3 | NHL | Columbus Blue Jackets @ Montreal Canadiens (4:00 PM) | **Zach Werenski — Goals** | 0.5 | **Under** | 80.9% no-vig consensus (list, 2:12 PM PT) | Same goalie source-conflict flag and goals Less standing order. `NO_MODEL_P`. | Over 0.5 = 19.1%; 1 goal |
| 4 | NHL | Columbus Blue Jackets @ Montreal Canadiens (4:00 PM) | **Alex Newhook — Goals** | 0.5 | **Under** | 79.6% no-vig consensus (list, 2:12 PM PT) | Same goalie source-conflict flag and goals Less standing order. `NO_MODEL_P`. | Over 0.5 = 20.4%; 1 goal |
| 5 | NHL | Dallas Stars @ Ottawa Senators (4:00 PM) | **Arttu Hyry — Assists** | 0.5 | **Under** | 78.9% no-vig consensus (list, 2:12 PM PT) | Oettinger/Ullmark **CONFIRMED** both sources. **NHL assists Less 0.5 standing order (Dec 3)**. `NO_MODEL_P`. | Over 0.5 = 21.1%; 1 assist |
| 6 | NHL | Dallas Stars @ Ottawa Senators (4:00 PM) | **Andre Burakovsky — Assists** | 0.5 | **Under** | 74.5% no-vig consensus (list, 2:12 PM PT) | Goalies confirmed; assists Less 0.5 standing order. `NO_MODEL_P`. | Over 0.5 = 25.5%; 1 assist |
| 7 | NHL | Dallas Stars @ Ottawa Senators (4:00 PM) | **Claude Giroux — Assists** | 0.5 | **Under** | 70.3% no-vig consensus (list, 2:12 PM PT) | Goalies confirmed; assists Less 0.5 standing order. `NO_MODEL_P`. | Over 0.5 = 29.7%; 1 assist |
| 8 | NHL | Dallas Stars @ Ottawa Senators (4:00 PM) | **Dylan Cozens — Assists** | 0.5 | **Under** | 68.5% no-vig consensus (list, 2:12 PM PT) | Goalies confirmed; assists Less 0.5 standing order; below 0.70 floor. `NO_MODEL_P`. | Over 0.5 = 31.5%; 1 assist |
| 9 | NBA | Chicago Bulls @ Atlanta Hawks (4:00 PM) | **Nickeil Alexander-Walker — Steals** | 0.5 | **Over** | 67.0% no-vig consensus (list, 1:40 PM PT) | Not listed on injury report. `NO_MODEL_P`; below 0.70 floor. Only Over leg in the draft. | Under 0.5 = 33.0%; 0 steals |
| 10 | NBA | Chicago Bulls @ Atlanta Hawks (4:00 PM) | **Luguentz Dort — Steals** | 1.5 | **Under** | 65.6% no-vig consensus (list, 1:40 PM PT) | Not listed on injury report. `NO_MODEL_P`; below 0.70 floor. | Over 1.5 = 34.4%; 2 steals |
| 11 | NBA | LA Clippers @ Indiana Pacers (4:00 PM) | **Pascal Siakam — Assists** | 3.5 | **Under** | 57.5% market_nv no-vig consensus (unders list, 2:11 PM PT) | Official NBA 5:30 PM ET (2:30 PM PT) report: **Available (Personal Reasons)**; unders list at 2:11 PM PT still flagged **Questionable** — **recheck**. **NBA assists Less chronic-leak market with market_fair < 0.75**; `unvalidated equal-book consensus`; `NO_MODEL_P`. | Over 3.5 = 42.5%; 4 assists |
| 12 | NBA | San Antonio Spurs @ Memphis Grizzlies (5:00 PM) | **Devin Vassell — Rebounds** | 4.5 | **Under** | 62.9% market_nv no-vig consensus (unders list, 2:11 PM PT) | Not listed. Flags: `unvalidated equal-book consensus`, `verify: possible stale line / news`. `NO_MODEL_P`; below 0.70 floor. | Over 4.5 = 37.1%; 5 rebounds |
| 13 | NBA | Miami Heat @ Dallas Mavericks (5:00 PM) | **Santi Aldama — Assists** | 2.5 | **Under** | 62.7% market_nv no-vig consensus (unders list, 2:11 PM PT) | Not listed. **NBA assists Less chronic-leak market < 0.75**; `soft line`, `unvalidated equal-book consensus`, `non-standard Dabble multiplier — payout unknown`. `NO_MODEL_P`. | Over 2.5 = 37.3%; 3 assists |
| 14 | NBA | Brooklyn Nets @ Portland Trail Blazers (7:00 PM) | **Day'Ron Sharpe — Assists** | 3.5 | **Under** | 59.5% market_nv no-vig consensus (unders list, 2:11 PM PT) | Listed Available in unders row / Not listed on official 2:30 PM PT report. **NBA assists Less chronic-leak market < 0.75**; `soft line`, `unvalidated equal-book consensus`; **raw model 49.3% is below the market** (flag). `NO_MODEL_P`. | Over 3.5 = 40.5%; 4 assists |
| 15 | NBA | Philadelphia 76ers @ Sacramento Kings (7:00 PM) | **Zach LaVine — Rebounds** | 3.5 | **Under** | 58.2% market_nv no-vig consensus (unders list, 2:11 PM PT) | Not listed. Flags: `unvalidated equal-book consensus`, `verify: possible stale line / news`. `NO_MODEL_P`; below 0.70 floor. | Over 3.5 = 41.8%; 4 rebounds |
| 16 | NBA | Houston Rockets @ Los Angeles Lakers (7:30 PM) | **Austin Reaves — Rebounds** | 4.5 | **Under** | 60.1% market_nv no-vig consensus (unders list, 2:11 PM PT) | Injury status Available in unders row; not listed on 2:45 PM PT predictions. `unvalidated equal-book consensus`; `NO_MODEL_P`; below 0.70 floor. | Over 4.5 = 39.9%; 5 rebounds |

Notes on the basis:
- List-row probabilities come from the 2:08–2:15 PM PT list builds (`data/lists/props50_nba_2026-12-29.rerender.md`, `props50_nhl_2026-12-29.rerender.md`, `all100_nba_2026-12-29.md`, `all100_nhl_2026-12-29.md`). Underlying Dabble quotes are stamped 1:40 PM PT (NBA) and 2:12 PM PT (NHL).
- Unders-row probabilities come from `data/lists/unders_2026-12-29.rerender.json` rows (86 registry-rejected NBA Unders, generated 2:16 PM PT; `line_as_of` 2:11 PM PT). Those rows carry `probability_label: UNSUPPORTED · raw model diagnostic only; no certified probability`; the raw model numbers are not used as a ranking claim.
- Every leg is a **player prop**. No game-market, team-total, spread, or moneyline legs are in this draft.

---

## 2. Joint probability and payout sanity (independence illustration only)

- All-16 hit probability (independent): **0.2524%** (about 1 in 396).
- P(≥15 of 16): **2.13%**; P(≥14 of 16): **8.60%**; P(≥13 of 16): **22.36%**.
- Expected hits: **11.10 / 16** (expected misses 4.90). Average leg probability: **69.35%**.
- Same-game correlation: #1–#4 are four CBJ skaters' Goals Under 0.5 in one game; #5–#8 are four DAL/OTT skaters' Assists Under 0.5 in one game. A low-scoring/shutout game helps all four in a cluster; a 4-goal period or a 3-assist game kills multiple legs at once. Positive correlation raises P(all 16) above the independence figure but increases variance. No correlation-adjusted estimate is claimed.
- Allowed-market fallback diagnostics (Section 4): independent all-16 **0.0261%**, expected hits **9.56 / 16**, average leg **59.78%**; every leg below the 0.70 floor.
- If the CAR@PIT goalie were confirmed and the top 4 CAR@PIT legs (#A1–#A4 in Section 6) replaced the 4 weakest legs (#11, #14, #15, #16), the independent all-16 would rise from **0.252%** to **0.276%**. That variant is **not** used because Bussi is only LIKELY and sources conflict on the Pittsburgh goalie.
- Dabble 16-pick **Hedge** table in `data/dabble_payouts.json` (standard picks; not necessarily applicable to shielded/adjusted picks): 0 misses 10000x, 1 miss 250x, 2 misses 20x, 3 misses 8x, 4 misses 3x, 5 misses 1x, 6 misses 0.5x. With an expected ~4.9 misses, most outcomes land near the 1x–3x tiers; deep-shield picks can also collapse the all-16 multiplier below the stake (Dec 8 / Dec 10 cases in the autopsy). Several drafted rows carry `non-standard Dabble multiplier — payout unknown`. **Read the actual Dabble betslip multiplier before any dollar stake; no EV or ROI claim is made.**

---

## 3. NHL goalie / injury check and NBA injury check (latest derived files)

### 3.1 Goalies (DFO capture 2:36 PM PT; ESPN/availability capture 2:50–2:51 PM PT)

Source: `research/nhl/near_tip/nhl_near_tip_2026-12-29.json` (generated 2026-12-29T14:36:35-08:00 PT; DFO `__NEXT_DATA__`, status updates 7:51–9:52 AM PT) and `research/availability/2026-12-29.md` (ESPN scoreboard probable starters saved 8:03 AM PT; availability updated 2:51 PM PT). `scripts/nhl_goalie_pretip.py` targets SQLite `data/nhl_goalie_pretip.sqlite3`, which was not opened.

| NHL game (start PT) | DFO away goalie | DFO home goalie | ESPN/availability probable starters | Use in draft |
|---|---|---|---|---|
| CBJ @ MTL (4:00 PM) | Jet Greaves — **CONFIRMED** | Jakub Dobes — **CONFIRMED** | Greaves Expected / **Jacob Fowler Expected** | DFO clear; **MTL source conflict flagged**; legs #1–#4 used with recheck flag |
| DAL @ OTT (4:00 PM) | Jake Oettinger — **CONFIRMED** | Linus Ullmark — **CONFIRMED** | Oettinger Expected / Ullmark Expected | Clear; legs #5–#8 |
| NSH @ TBL (4:00 PM) | Juuse Saros — **UNCONFIRMED** | Dennis Hildeby — **CONFIRMED** | Saros Expected / Hildeby Expected | **Dropped/flag**; no fresh visible Dabble rows used |
| DET @ NYR (4:00 PM) | Daniil Tarasov — **UNCONFIRMED** | Dylan Garand — **CONFIRMED** | Tarasov Expected / Joonas Korpisalo Expected | **Dropped/flag**; only stale 12:20 AM PT gap_scan rows, not used |
| CAR @ PIT (4:00 PM) | Brandon Bussi — **LIKELY** | Sergei Murashov — **CONFIRMED** | Bussi Expected / Arturs Silovs Expected | **All CAR@PIT legs dropped from main draft**; listed as flagged alternates in Section 6 |
| VGK @ CHI (5:00 PM) | — (not posted) | — (not posted) | Spencer Knight / Adin Hill Expected | No fresh visible rows; unconfirmed |
| SJS @ CGY (5:00 PM) | — (not posted) | — (not posted) | Dustin Wolf / Eric Comrie Expected | No fresh visible rows; unconfirmed |
| STL @ COL (6:00 PM) | — (not posted) | — (not posted) | Scott Wedgewood / Joel Hofer Expected | No fresh visible rows; unconfirmed |
| NJD @ UTA (6:00 PM) | — (not posted) | — (not posted) | Karel Vejmelka / Connor Hellebuyck Expected | No fresh visible rows; unconfirmed |
| PHI @ SEA (6:40 PM) | — (not posted) | — (not posted) | Philipp Grubauer / Dan Vladar Expected | No fresh visible rows; unconfirmed |
| TOR @ ANA (7:00 PM) | — (not posted) | — (not posted) | Lukas Dostal / Anthony Stolarz Expected | No fresh visible rows; unconfirmed |

DFO injury/sidecar statuses for the 8 selected NHL players: all **KEEP**, no injury status, no B2B flag for CBJ/MTL/DAL/OTT. Excluded NHL injury/DEMOTE names appearing in visible rows: Evgeni Malkin (PIT, Goals Under 0.5, **Day-To-Day** — exclude), and the CAR@PIT skaters are all DEMOTE for CAR B2B. Note: MTL goalie conflict (Dobes vs Fowler) and PIT goalie conflict (Murashov vs Silovs) are source conflicts between DFO and ESPN, not resolved by this run.

### 3.2 NBA injury check (official NBA 5:30 PM ET report = 2:30 PM PT; ESPN snapshot 2:50 PM PT; predictions 2:45 PM PT)

Selected NBA players:
- Nickeil Alexander-Walker (ATL): Not listed.
- Luguentz Dort (ATL): Not listed.
- Pascal Siakam (IND): **Available (Personal Reasons)** on the official 5:30 PM ET report; unders list at 2:11 PM PT still flagged Questionable — **recheck before slip**.
- Devin Vassell (SA): Not listed.
- Santi Aldama (DAL): Not listed.
- Day'Ron Sharpe (BKN): Available in unders row; predictions key `dayron sharpe` Not listed.
- Zach LaVine (SAC): Not listed.
- Austin Reaves (LAL): Available in unders row; predictions Not listed.

Flagged/excluded from visible rows:
- **Grayson Allen (ORL@CHA) Assists Under 3.5 (60.3%)** — Day-To-Day in list/unders at 2:11–2:13 PM PT; not listed on the official 5:30 PM ET report or 2:50 PM PT ESPN snapshot. Looks cleared, but **flag and recheck**; not drafted.
- **Naz Reid (CHA) Assists Under 2.5 (50.2%)** — Probable on official 5:30 PM ET report; exclude/flag.
- **Tari Eason (HOU) Rebounds Under 5.5 (55.2%)** — Questionable on official 5:30 PM ET report; exclude.
- **Joel Embiid (PHI) Assists Under 4.5 (64.8%)** and **LeBron James (PHI) Assists Under 6.5 (58.6%)** — Questionable on the 11:00 AM ET report, no later upgrade shown; exclude/flag.
- **Baba Miller (LAC) Assists Under 2.5** — Probable on official 5:30 PM ET report (ESPN Day-To-Day earlier); flag, no market_nv value in the unders row; not drafted.
- **Aaron Nesmith (LAC/IND row) Assists Under 2.5 (56.8%)** — Day-To-Day; exclude.
- **Nic Claxton (CHI)** — Available on official 5:30 PM ET report (was Probable); eligible but not drafted (Reb+Ast Under 9.5 58.3% is a top alternate).
- **CJ McCollum (ATL)** — Available on official 5:30 PM ET report; eligible, alternate only.
- **Donovan Clingan (POR)** — Questionable; exclude.
- **Damian Lillard (POR)** — Available on official 5:30 PM ET report after earlier Questionable; unders row still shows conflicting injury flags (`injury: Questionable`, `injury: Out`); flag, not drafted.

---

## 4. Standing-order conflict and allowed-market fallback (not a valid slip)

Current Dabble Picks standing rules (`research/dabble_tracking/CHECKLIST.md`, v2.1; `ALL_TIME_AUTOPSY_2026-12-26.md`; `build_dabble16_v2.py`):

- **NHL goals Less stays excluded** (Nov 25 standing order; do not quietly reintroduce). Blocks #1–#4.
- **NHL assists Less 0.5 stays excluded** (Dec 3; app did not offer Less). Blocks #5–#8.
- **NFL props stay off** (CoS-028). No NFL events today; props50 NFL has 0 events.
- **Drop all `NO_MODEL_P` / market-only legs.** Today all 16 drafted legs are market-only; the calibration registry rejected every model leg.
- **Chronic leak markets need verified sharp consensus ≥ 75%:** NBA assists Less (and NBA threes Less, NBA points either side, NHL points Less, NHL shots on goal Less). #11, #13 and #14 are NBA assists Less with market_fair 57.5%, 62.7% and 59.5% — below 0.75; they fail this gate unless verified sharp consensus ≥ 75%. Standard 1.0x legs with market_fair < 0.65 are dropped (#11, #13, #14, #15, #16 are below 65% or at 57.5–62.9%).
- **Probability floor** `market_fair_p >= 0.70`; if short, fill from ≥ 65% then lower and flag `BELOW_PROB_FLOOR`. Main draft has 7 legs ≥ 70% (the blocked NHL legs #1–#7) and 9 legs at 57.5–68.5%.
- **Side cap <= 10** unless every majority-side leg is ≥ 75%. Main draft is **15 Under / 1 Over**; majority-side (Under) legs are not all ≥ 75% (only #1–#5 are ≥ 75%), so this is violated.
- **≤ 4 legs/game; 1 leg/player; ≤ 2 NBA Less per game; ≤ 2 NBA threes More 0.5; NBA + NHL only; unstarted games only; exclude Q/O/D/DTD/GTD/Out/scratched.** Main draft complies on max 4/game (CBJ 4, DAL 4, CHI 2), 1 leg/player, NBA Less per game (MIA 1, BKN 1), NBA threes (0), scope (NBA+NHL), and unstarted games (all tips 4:00 PM PT or later). It violates the side cap and the provenance/standing-market rules.

If the explicit markets are enforced (no goals Less, no assists Less 0.5, no NFL props), the best visible rows are the following **allowed-market fallback**. It is **not valid** under current rules because every leg is `NO_MODEL_P`, every leg is below the 70% floor, the side cap is again violated (15 Under / 1 Over), and several are NBA assists Less chronic-leak legs under 75%. **Do not place this fallback**; it is shown to demonstrate why no rule-compliant 16 exists.

| # | Sport | Game | Player / market | Side & line | Market no-vig |
|---:|---|---|---|---|---:|
| F1 | NBA | CHI @ ATL | Nickeil Alexander-Walker — Steals | Over 0.5 | 67.0% |
| F2 | NBA | CHI @ ATL | Luguentz Dort — Steals | Under 1.5 | 65.6% |
| F3 | NBA | CHI @ ATL | Matas Buzelis — Rebounds + Assists | Over 6.5 | 58.3% |
| F4 | NBA | CHI @ ATL | CJ McCollum — Rebounds + Assists | Over 4.5 | 57.0% |
| F5 | NBA | SA @ MEM | Devin Vassell — Rebounds | Under 4.5 | 62.9% |
| F6 | NBA | SA @ MEM | Stephon Castle — Rebounds | Under 5.5 | 59.2% |
| F7 | NBA | SA @ MEM | Zach Edey — Rebounds | Under 7.5 | 59.2% |
| F8 | NBA | SA @ MEM | Dylan Harper — Rebounds | Under 5.5 | 58.4% |
| F9 | NBA | MIA @ DAL | Santi Aldama — Rebounds | Under 5.5 | 62.0% |
| F10 | NBA | MIA @ DAL | Daniel Gafford — Rebounds | Under 8.5 | 57.6% |
| F11 | NBA | MIA @ DAL | Cooper Flagg — Rebounds | Under 7.5 | 56.9% |
| F12 | NBA | MIA @ DAL | Bobby Portis — Rebounds | Under 4.5 | 56.4% |
| F13 | NBA | BKN @ POR | Ja Morant — Rebounds | Under 3.5 | 59.3% |
| F14 | NBA | BKN @ POR | Trey Murphy III — Assists | Under 2.5 | 58.0% |
| F15 | NBA | HOU @ LAL | Austin Reaves — Rebounds | Under 4.5 | 60.1% |
| F16 | NBA | HOU @ LAL | Amen Thompson — Assists | Under 3.5 | 58.5% |

Fallback diagnostics: independent all-16 **0.0261%**; average leg **59.78%**; expected hits 9.56/16; max 4 legs per game (CHI, SA, MIA each 4); **every leg below the 0.70 floor (`BELOW_PROB_FLOOR`)**; all market-only (`NO_MODEL_P`); F14/F16 are NBA assists Less chronic-leak legs under 75%. Therefore: **NO-SLIP under current rules** unless Blaine explicitly waives the Nov 25 / Dec 3 / CoS-028 / NO_MODEL_P / chronic-leak rules or a fresh full board with certified model probabilities arrives before tip.

---

## 5. Alternates by game (from the visible rows; same capture times)

| Game | Alternates (market no-vig; same capture) | Notes |
|---|---|---|
| CBJ @ MTL (4:00) | Charlie Coyle Goals Under 0.5 78.9%; Chris Kreider Assists Under 0.5 78.7%; Zachary Bolduc Goals Under 0.5 78.2%; Chris Kreider Goals Under 0.5 77.9%; Sean Monahan Assists Under 0.5 76.9%; Kent Johnson Goals Under 0.5 75.9%; Valeri Nichushkin Assists Under 0.5 73.2%; Matthew Knies Goals Under 0.5 73.1%; Alex Newhook Assists Under 0.5 72.0%; Zachary Bolduc Assists Under 0.5 71.6%; Noah Dobson Assists Under 0.5 70.6%; Charlie Coyle Assists Under 0.5 70.2%; Nick Suzuki Goals Under 0.5 68.4%; Kent Johnson Assists Under 0.5 65.7% | All goals/assists Less are blocked by standing orders. Allowed-market options: Lane Hutson Assists Over 0.5 53.7%; Nick Suzuki Assists Over 0.5 53.2%; Zach Werenski Assists Over 0.5 50.8%. Goalie conflict (Dobes vs Fowler) affects every leg here. |
| DAL @ OTT (4:00) | Drake Batherson Assists Under 0.5 65.3% | Only 5 fresh DAL@OTT rows are visible (list truncation); all are assists Less (blocked). No allowed-market fresh row visible. |
| CHI @ ATL (4:00) | Matas Buzelis Rebounds+Assists Over 6.5 58.3%; Nic Claxton Rebounds+Assists Under 9.5 58.3%; CJ McCollum Rebounds+Assists Over 4.5 57.0%; Dyson Daniels Rebounds+Assists Over 13.5 57.0%; Nickeil Alexander-Walker Rebounds Under 3.5 56.9%; Nicolas Claxton Rebounds Under 7.5 56.2% (probable/now Available); Nickeil Alexander-Walker Assists Under 3.5 56.0%; Dyson Daniels Assists Under 6.5 55.4%; Tre Jones Points+Rebounds Under 14.5 54.5%; Norman Powell Points+Assists Over 22.5 53.4%; Tre Jones Points+Assists Under 16.5 53.4%; Onyeka Okongwu Rebounds+Assists Over 10.5 53.4% | Nickeil already used (#9) — do not double; replace #9 if using his rebounds/assists. Max 4 CHI@ATL legs. |
| ORL @ CHA (4:00) | Grayson Allen Assists Under 3.5 60.3% (**Day-To-Day flag; latest official not listed — recheck**); Brandon Miller Points+Rebounds Over 25.5 57.0%; Brandon Miller Assists Under 3.5 56.5%; Dennis Schroder Points+Assists Under 15.5 56.0%; Grant Williams Points+Rebounds Over 9.5 56.0%; Grayson Allen Rebounds Under 3.5 55.8% (same flag); Jalen Suggs Assists Under 5.5 53.7%; Anthony Black Rebounds Under 4.5 53.6% | Naz Reid Assists Under 2.5 50.2% — Probable; exclude. No ORL@CHA leg is in the main draft. |
| LAC @ IND (4:00) | Aaron Nesmith Assists Under 2.5 56.8% (**Day-To-Day — exclude**); Aaron Gordon Rebounds Under 5.5 53.3%; Kelly Oubre Jr. Rebounds Under 4.5 51.1% (Available); Pascal Siakam Rebounds Under 5.5 51.1% (same player as #11 — do not double); Andrew Nembhard Points+Assists Over 21.5 54.5% / Points+Rebounds Over 16.5 52.2% | #11 Siakam carries the Questionable-to-Available source discrepancy; recheck. |
| MIA @ DAL (5:00) | Santi Aldama Rebounds Under 5.5 62.0% (same player as #13 — do not double); Daniel Gafford Rebounds Under 8.5 57.6%; Cooper Flagg Rebounds Under 7.5 56.9%; Bobby Portis Rebounds Under 4.5 56.4%; Zaccharie Risacher Rebounds Under 4.5 54.8%; Bam Adebayo Rebounds Under 8.5 54.2%; Cooper Flagg Assists Under 9.5 53.1% | Use Santi Aldama rebounds only as a replacement for #13, not in addition. |
| SA @ MEM (5:00) | Stephon Castle Rebounds Under 5.5 59.2% (Available); Zach Edey Rebounds Under 7.5 59.2%; Dylan Harper Rebounds Under 5.5 58.4%; Cedric Coward Assists Under 3.5 57.5% (Available); Cam Spencer Rebounds Under 3.5 55.7%; Dylan Harper Assists Under 5.5 54.4%; Cedric Coward Rebounds Under 7.5 53.8% | Max 4 SA@MEM legs; #12 Vassell has a stale-line/news verification flag. |
| MIL @ OKC (5:00) | Only stale 5:48 AM PT gap_scan rows: Kenrich Williams Rebounds Under 5.5 (Dabble −133; model 72.8%); Kenrich Williams Rebounds Under 4.5 (+137; model 53.7%); Ousmane Dieng Points Under 7.5 (+108; model 58.4%); Shai Gilgeous-Alexander Points Under 32.5 (+110; model 68.3%, 10:19 PM PT row) | **No fresh list row visible (9h stale).** Ryan Rollins Assists Under 5.5 is **Out** (NBA official 5:30 PM ET report) — exclude. Do not use without a fresh pull. |
| BKN @ POR (7:00) | Ja Morant Rebounds Under 3.5 59.3% (Available); Trey Murphy III Assists Under 2.5 58.0%; Egor Demin Assists Under 2.5 56.9%; Donovan Clingan Rebounds Under 10.5 56.4% (**Questionable — exclude**); Deni Avdija Rebounds Under 7.5 54.2%; Damian Lillard Assists Under 3.5 53.7% (Available; conflicting injury flags — recheck) | #14 Sharpe carries a soft-line flag and raw model below market. |
| PHI @ SAC (7:00) | Joel Embiid Assists Under 4.5 64.8% (**Questionable — exclude**); LeBron James Assists Under 6.5 58.6% (**Questionable — exclude**); Domantas Sabonis Rebounds Under 12.5 55.7% (Available); Darius Acuff Jr. Assists Under 7.5 55.9%; Tyrese Maxey Rebounds Under 3.5 53.6%; Zach LaVine Assists Under 2.5 53.6% | #15 LaVine has a stale-line/news verification flag. |
| HOU @ LAL (7:30) | Amen Thompson Assists Under 3.5 58.5%; Fred VanVleet Assists Under 5.5 57.9%; Kevin Durant Rebounds Under 4.5 57.4%; Walker Kessler Rebounds Under 11.5 56.2%; Alperen Sengun Rebounds Under 9.5 56.0%; Tari Eason Rebounds Under 5.5 55.2% (**Questionable — exclude**) | Allowed-market alternates are mostly assists Less chronic-leak legs under 75%. |
| CAR @ PIT (4:00) — **GOALIE UNCONFIRMED; DO NOT USE** | Jordan Staal Goals Under 0.5 83.5% (DEMOTE B2B); Nicholas Robertson Assists Under 0.5 83.4%; Taylor Hall Goals Under 0.5 83.0% (DEMOTE B2B); Ben Kindel Goals Under 0.5 81.4%; Nikolaj Ehlers Goals Under 0.5 77.9% (B2B); Tommy Novak Goals Under 0.5 76.7%; Logan Stankoven Goals Under 0.5 76.1% (B2B); Evgeni Malkin Goals Under 0.5 75.9% (**Day-To-Day — exclude**); Kris Letang Assists Under 0.5 74.8%; Sidney Crosby Goals Under 0.5 74.1%; Bryan Rust Goals Under 0.5 73.1%; Seth Jarvis Goals Under 0.5 73.0% (B2B); Tommy Novak Assists Under 0.5 72.5%; Ben Kindel Assists Under 0.5 71.4%; Nicholas Robertson Points Under 0.5 71.1%; Jackson Blake Goals Under 0.5 70.5% (B2B); Taylor Hall Assists Under 0.5 70.1% (B2B) | Bussi **LIKELY** (not Confirmed) per DFO; ESPN says Bussi/Silovs Expected while DFO says Murashov Confirmed. Dropped from main draft. If both goalies are confirmed on a 3:30 PM PT recheck, the top 4 names (excluding Malkin) are the highest-probability visible rows; all are goals/assists Less and blocked by standing orders anyway. |

---

## 6. Near-miss lines and inverse side (same line, opposite side)

For every drafted leg the line is a half-point line, so a near miss is exactly one unit above the Under line (or zero units on an Over 0.5) and the inverse side at the same line wins by construction. The **inverse-side no-vig probability** is 1 − the selected-side probability below. Near-miss inversion is **not a tradable edge**: FBQ-FS-20261228-0809-0009 (2026-12-28, NO EDGE) found 36.92% of historical NBA half-point legs finished 0.5 from the line (rebounds 33.08%, assists 45.39%), but the pregame-observable inversion rule hit only 51.56% with post-fee ROI **−8.46%** on 19,578 OOS rows; conditional inverse ROI is a post-game mechanical diagnostic only.

| # | Drafted leg | Inverse side (no-vig) | Near-miss condition |
|---:|---|---:|---|
| 1 | Del Bel Belluz — Goals Under 0.5 | Over 0.5 = 18.0% | 1 goal misses by 1; inverse Over 0.5 wins by 1 |
| 2 | Nichushkin — Goals Under 0.5 | Over 0.5 = 18.6% | 1 goal |
| 3 | Werenski — Goals Under 0.5 | Over 0.5 = 19.1% | 1 goal |
| 4 | Newhook — Goals Under 0.5 | Over 0.5 = 20.4% | 1 goal |
| 5 | Hyry — Assists Under 0.5 | Over 0.5 = 21.1% | 1 assist |
| 6 | Burakovsky — Assists Under 0.5 | Over 0.5 = 25.5% | 1 assist |
| 7 | Giroux — Assists Under 0.5 | Over 0.5 = 29.7% | 1 assist |
| 8 | Cozens — Assists Under 0.5 | Over 0.5 = 31.5% | 1 assist |
| 9 | Alexander-Walker — Steals Over 0.5 | Under 0.5 = 33.0% | 0 steals |
| 10 | Dort — Steals Under 1.5 | Over 1.5 = 34.4% | 2 steals |
| 11 | Siakam — Assists Under 3.5 | Over 3.5 = 42.5% | 4 assists; near-coinflip |
| 12 | Vassell — Rebounds Under 4.5 | Over 4.5 = 37.1% | 5 rebounds |
| 13 | Aldama — Assists Under 2.5 | Over 2.5 = 37.3% | 3 assists |
| 14 | Sharpe — Assists Under 3.5 | Over 3.5 = 40.5% | 4 assists; near-coinflip |
| 15 | LaVine — Rebounds Under 3.5 | Over 3.5 = 41.8% | 4 rebounds |
| 16 | Reaves — Rebounds Under 4.5 | Over 4.5 = 39.9% | 5 rebounds |

Also list the near-miss lines that are **not** drafted because the opposite side was the higher-probability side or the player was excluded: Evgeni Malkin Goals Under 0.5 75.9% (Day-To-Day; inverse Over 0.5 24.1%); Grayson Allen Assists Under 3.5 60.3% (Day-To-Day flag; inverse Over 3.5 39.7%); Joel Embiid Assists Under 4.5 64.8% (Questionable; inverse Over 4.5 35.2%); Baba Miller Assists Under 2.5 (Probable; no market_nv); Tari Eason Rebounds Under 5.5 55.2% (Questionable; inverse Over 5.5 44.8%); Naz Reid Assists Under 2.5 50.2% (Probable; near-coinflip).

---

## 7. Risks, flags, false-positive concerns, and limitations

- **No certified model / no edge:** all 16 legs are `NO_MODEL_P` market-only. The calibration registry rejected every eligible model leg (all100 NHL 100; all100 NBA 90; props50 NHL 50; props50 NBA 50; unders 86). No ROI/EDGE claim is made. Do not treat a high market no-vig probability as a model edge.
- **Raw model disagreement is a false-positive flag:** in the unders list, Day'Ron Sharpe's raw model (49.3%) is **below** the market (59.5%), and several other rows have model below market; the raw model is uncertified (`UNSUPPORTED · raw model diagnostic only`). Where the raw model and market disagree, prefer the market anchor and flag the leg; do not treat the raw model as alpha.
- **Stale-line / news flags:** Vassell (#12) and LaVine (#15) carry `verify: possible stale line / news`; Santi Aldama (#13) and Day'Ron Sharpe (#14) carry `soft line`; Siakam (#11) has a Questionable-to-Available source discrepancy. Recheck news and lines before any slip.
- **Unvalidated consensus:** all unders-list rows carry `unvalidated equal-book consensus`; list rows are labeled market-only no-vig consensus. These are not verified sharp-book anchors.
- **Non-standard Dabble multiplier:** the unders list flags `non-standard Dabble multiplier — payout unknown`. Do not assume the standard 16-pick payout table; read the app betslip.
- **Standing-order conflicts:** NHL goals Less (Nov 25), NHL assists Less 0.5 (Dec 3), and the `NO_MODEL_P` provenance filter block the main draft; NBA assists Less chronic-leak rows (#11, #13, #14) are below the 75% sharp-anchor requirement; side cap ≤ 10 is violated (15 Under / 1 Over). **No-SLIP under current rules unless Blaine explicitly waives.**
- **NHL goalie flags/conflicts:** Bussi (CAR) is LIKELY, not Confirmed; Saros (NSH) and Tarasov (DET) are Unconfirmed; CBJ@MTL has a DFO-vs-ESPN conflict (Dobes vs Fowler). The main draft excludes all CAR@PIT/NSH@TBL/DET@NYR legs; if the MTL conflict is unresolved at slip time, drop #1–#4 and replace with lower-probability NBA or confirmed-goalie legs. Later NHL games had no DFO goalie posted at 2:36 PM PT; no fresh visible rows were available for them.
- **Concentration/correlation:** four CBJ legs (Goals Under) and four DAL/OTT legs (Assists Under) are same-game same-direction clusters. Positive correlation raises all-16 probability vs independence but means one high-scoring or high-assist game can kill multiple legs together. The 8 NBA legs are lower probability (57.5–67.0%) and mostly Unders; the draft average leg is only 69.35%.
- **Visible-board limitation:** fresh Dabble rows visible for only 3 of 11 NHL games and 8 of 9 NBA games (no fresh MIL@OKC). The lists truncate at 60 market-sides (NHL 307 market-sides; NBA 242 market-sides). Full rows live in `master.db.list_snapshots`, which was not opened. A truly maximum joint-probability 16-leg set would require the full board and a fresh goalie/injury recheck before tip; this draft is the best from the visible subset only.
- **Name/team mapping:** prior run flagged possible list join anomalies (e.g., players listed under games not matching their team). Today's NHL predictions agree with the list mapping for the selected CBJ/MTL/DAL/OTT players, but **verify every name/team on the Dabble app** before any slip.
- **History and forward grading:** all-time Dabble final 16-leg slips: 1 of 61 hit 16/16; average 10.82 hits; leg hit rate 68.2%; recent Nov 28–Dec 25 65.0%. The already-written `research/forward_tracker/report_2026-12-29.md` (10:13 AM PT) shows **no positive-edge segment**: all graded 35,120 legs hit 83.3% vs mean ask 84.1% (hit−ask −0.9 pp, edge none, flag SEED-MIX); the 0.95+ price band hit 94.6% vs 97.1% ask (−2.5 pp, REAL SEED-MIX negative); NBA overall 82.4% vs 83.4% ask (−1.0 pp); player assists 84.0% vs 84.5% (−0.5 pp). Dec 28 grading (in `research/slate_plans/2026-12-29_plan.md`) shows 30 of 30 Kalshi tickets lost with 89.1% graded leg hit rate vs 89.3% price. High-probability legs can still lose money versus price.
- **Scope:** NBA + NHL only on Dabble per standing scope. NFL: no events today (`scheduled_events: 0`; props off under CoS-028). MLB: no events (offseason). NCAAB: 77 games today; no Dabble pick'em rows in derived lists, and no confirmed lineup/scratch feed (ESPN NCAAB injuries returned no rows). NCAAF: ECU vs SC (11:00 AM PT, started), OKST vs CLEM (2:30 PM PT, started), HOU vs ORE (6:00 PM PT); no Dabble pick'em rows in derived lists and standing scope is NBA+NHL only. No NCAAF/NCAAB/MLB legs drafted.
- **Reference-input availability:** `research/dabble16_daily` stale (Nov 10–12 scripts/JSON; not used); `research/strategy_lab/LEG_SELECTION_LEADERBOARD.md` has 0 WINNERS; `research/forward_tracker/report_2026-12-29.*` used as written grading only; `scripts/nhl_goalie_pretip.py` DB not opened (derived DFO/availability files used); no SQLite database opened anywhere; no credential file read; no live process, port 8787, recorder, or production model touched; no external message; no git commit/push.
- **Scratch/output files (only under `research/freebuff_runs/dabble16_20261229_work/`):** `list_md_dabble_rows.json` (120 unique Dabble rows from the four list markdown files), `picklog_dec29_dabble.json` (48 stale Dec-29 gap_scan rows from the 7:54 AM PT pick-log snapshot; not used for selection except MIL@OKC context), `selection_2026-12-29.json` (draft legs). No raw prediction dumps were created; no existing study report was overwritten.

---

## 8. Suggested next steps (before first tip ~4:00 PM PT)

1. Blaine decides whether to **waive** the Nov 25 NHL goals Less order, Dec 3 NHL assists Less 0.5 order, the chronic-leak market gate for NBA assists Less, the provenance `NO_MODEL_P` filter, and/or CoS-028 NFL props. Without a waiver, log **NO-SLIP** (no rule-compliant 16 exists from these files).
2. Re-check goalies at ~3:30 PM PT: **CBJ@MTL Dobes vs Fowler conflict**, **CAR@PIT Bussi/Murashov/Silovs conflict**, **NSH@TBL Saros**, **DET@NYR Tarasov**. If CAR@PIT both goalies confirm and Blaine waives standing orders, re-evaluate the top 4 CAR@PIT rows (Jordan Staal, Nicholas Robertson, Taylor Hall, Ben Kindel) as replacements; they raise independent all-16 from 0.252% to 0.276% but are all goals/assists Less.
3. Re-check **Pascal Siakam** status (official 5:30 PM ET: Available — Personal Reasons) and re-pull the **full Dabble board** for missing games (NSH@TBL, DET@NYR, VGK@CHI, SJS@CGY, STL@COL, NJD@UTA, PHI@SEA, TOR@ANA, MIL@OKC) from the Dabble app or a fresh full snapshot, then re-run the probability-first selection; the scratch data for this report is in `research/freebuff_runs/dabble16_20261229_work/`.
4. Read the actual Dabble betslip multiplier for any shield-adjusted / non-standard 16-pick payout before any dollar stake; do not assume 10,000x. Stake remains **$0.00** in this DRAFT.
5. Verify every player/team/line on the Dabble app before building a slip; do not copy list rows without checking the app mapping.
