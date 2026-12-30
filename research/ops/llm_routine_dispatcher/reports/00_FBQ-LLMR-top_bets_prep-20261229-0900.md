# Top bets prep: Kalshi protected-parlay shortlist, Tue Dec 29, 2026 (9:00 AM PT run)

**DRAFT. Nothing here is placed. Any bet needs Blaine's explicit yes.** This worker placed no order, sent no RFQ and no external message, opened no SQLite database, read no credential file, edited no live model or recorder, and made no git commit or push. Protected Picks stay on for Kalshi parlays. A Dabble slip is exactly 16 legs; this report builds no Dabble slip. All stakes below are in dollars.

Brief: `LLMR-top_bets_prep-20261229-0900`. Run window: 09:00–09:25 PT. Target report did not exist and was not git-tracked before this write. All evaluation evidence cited is dated on or before 2026-12-26, except already-written grading/forward reports, which are marked as post-cutoff context.

---

## 0. Bottom line (read this first)

1. **The clean supply today is 50 legs (41 grade A, 9 grade B) across 21 games, and it cannot reach 50x at the ask.** The all-50 ask product is **21.8x** (mid 34.7x, est-prob product 44.5x), with **3.63 expected misses** if legs were independent. Adding all 25 grade-F 98c+ fillers lifts the ask product only to **34.0x**. Any clean ticket is a low-to-mid-teens multiple, not a 50x–1000x ticket.
2. **To reach 50x or more, a ticket must add vetoed legs.** The next supply is 85–95c `*PROT` YES legs and lower-probability tails. Those are the same legs that carry the `PROT_LT96` veto and the 0.95+ price-band negative gap. No clean path exists to 50x, 100x, 250x, 500x or 1000x today.
3. **Best clean classes:** 15 grade-A + 1 grade-B team-total NO tails (preferred boosters), 5 grade-A NBA + 4 grade-B NHL team-total YES anchors, 7 safe grade-A `*PROT` YES floors (plus Pascal Siakam conditional on a Day-To-Day tag), and 17 alternate-spread NO legs allowed only as a lower-quality, correlated class.
4. **Derived files show $28 already exposed today.** Five `D29_OPEN` NBA/NHL tickets at $5 each (53, 35, 44, 57 and 58 legs) and one `D29_RINSER_CBB` ticket at $3 (53 legs). Every fill multiple is below its label and below fair: 50X filled 33.33x, 100X 55.56x, 250X 126.58x, 500X 294.12x, 1000X **144.93x**, CBB 5000x (fair 17,212.33x). Labels are not fill multiples.
5. **Clean legs are mostly unused:** 11 of the 50 clean legs are on today's placed NBA/NHL tickets; **39 are unused**. The highest clean reuse is Josh Giddey at 3 tickets. The placed tickets lean heavily on sub-96c `*PROT` legs, not on this clean list.
6. **No edge is claimed.** Edge Scout still records **0 theories passed OOS**; the Dec 29 Edge Research report records **0 certified winners** and kills NBA YES90, NCAAB favorite alt-spread cushion, and NCAAF blowout backup-usage claims. Sharp p sits more than 1.5c above the mid on 28 of the 50 clean legs. That is a false-positive risk, not a free edge.

---

## 1. Inputs, stamps and gates

| Input | Stamp (PT) | Use |
|---|---|---|
| `data/prewarm_pool/pool_20261229T0915.json` (= `latest_pool.json`) | Dec 29 09:15:17 | 369 legs, dry-run/read-only, 0 non-GET calls. 341 legs on Dec 29 PT games, 28 on Dec 30 or later. Frozen copy used for every count below. |
| `data/prewarm_pool/odds_cache/game_{nba,nhl,ncaaf}.json` | last updates about 09:00 | Consensus spreads, totals, moneylines; NBA implied team totals and cushions. |
| `data/predictions/nba_2026-12-29.json` | generated 07:25:43; injuries as of 07:25:35 | NBA model p, projected minutes, injury status. |
| `data/predictions/nhl_2026-12-29.json` | generated 07:25:09 | NHL model context. Notes say roster candidates, not confirmed lineups; goalie prior defaults to .900 without cached pregame confirmation. |
| `research/live_snipe/dec29_am/live_v2.json`, `live_v2_1000.json` | 07:28, 07:29 | Existing placed NBA/NHL tickets and leg usage. |
| `research/live_snipe/dec29_rinser/legs.json`, `result_D29_RINSER_CBB.json` | 09:06, 09:13 | NCAAB legs list; accepted 53-leg CBB ticket. |
| `research/live_snipe/dec29_rinser/espn.json` | 09:00 | NCAAB schedule and start times only; no injury data. |
| `research/forward_tracker/report_2026-12-28.md` | Dec 28 07:29 | Already-written grading report; post-cutoff context only. **0.95+ price band: hit 0.947 vs 0.971 ask, −2.5pp, REAL SEED-MIX negative.** |
| `research/loss_autopsy/MISS_PATTERNS.md` | Dec 29 morning | Already-written grading report; post-cutoff context only. Dec 28: 30 of 31 Kalshi tickets lost; blowout-game and protected-YES are the top bust classes. |
| `research/edge_scout/LEADERBOARD.md` | last updated Dec 9 | 0 passed OOS; all theories paper only. |
| `research/alpha_scanner/ALPHA_DIGEST.md` | cycles through 09:14 | No slate-specific market item; cycles 36–38 kept no top-decile item except general microstructure threads. |
| `research/ops/llm_routine_dispatcher/reports/00_LLMR-edge_research-20261229-0615.md` | Dec 29 07:29 | Verdicts: ER3-14 NCAAB alt-spread cushion KILL; ER3-16 NBA YES90 KILL; ER3-24 NCAAF blowout data gate; 0 certified winners. |

### 1.1 Gates applied

All gates come from research dated on or before 2026-12-26. The Dec 29 morning `MISS_PATTERNS.md` and the Dec 29 Edge Research report are used as flags, not as new fit data.

| Gate | Rule | Reason |
|---|---|---|
| Slate date | Include only games whose `start_utc` converts to **2026-12-29 PT**; exclude Dec 30+ and in-progress games | ET/PT slate-date rule; avoids the `kalshi_occurrence_datetime` +3h trap. |
| Estimated probability | `*PROT` YES: `est = mid`. All others: `est = min(mid, best_p)` | Mid is conservative on `*PROT`; model p on low floors is optimistic. For non-`*PROT`, best_p is model or sharp p. |
| `PROT_LT96` | Protected YES ask below 96c → avoid | CLA-296 (−6pp), CLA-359 (forward z −2.8), CLA-724, CLA-736; only veto that survived placebo. |
| `WIDE_PROT` / `WIDE` | Protected spread above 4c, other legs above 5c → avoid | Width leak: CLA-701, CLA-363. |
| `98C_WASTE` | Ask 98c+ → filler only, never multiplier | 98c+ adds almost no multiple; forward 95c+ band is REAL negative. |
| `NO_MODEL_P` | `best_p` null / `prob_source=NO_MODEL_P` → avoid | Unmodeled price proxy: 86.5% hit vs 88.6% ask in Dec 26–27 holdout. |
| `MODEL_BELOW_MID` | `*PROT`: best_p more than 6pp below mid; others: more than 3pp below mid → avoid | Conservative min rule; CLA-181–212. |
| `LT85` | `est < 0.85` → avoid | Below Blaine's 85–90% research priority. |
| Entity / correlation | One leg per player; cap the clean core at 1–2 legs per game; no anti-aligned pairs; no same-game redundant stacks | S13/S14 reuse and per-game caps; CLA-372 RFQ maker prices same-game share. |

**Counts from the 09:15 pool:** 369 total → 341 today PT, 28 future. Today: NBA 295, NHL 35, NCAAF 11; no NFL, MLB offseason. Clean tiers: **41 A, 9 B, 25 F (98c+ only), 266 X**. Block flags: `PROT_LT96` 236, `LT85` 118, `WIDE_PROT` 38, `MODEL_BELOW_MID` 33, `98C_WASTE` 29, `NO_MODEL_P` 9. A leg can carry several flags. Clean by type: `*PROT` 8, team-total YES 9, team-total NO 16, spread NO 17. Clean by sport: NBA 26, NHL 21, NCAAF 3.

**Grade definitions:** A = no block and est ≥ 0.90. B = no block and 0.85 ≤ est < 0.90. F = only 98c+ waste blocks. X = any other block. Grade is a hit-probability screen, not an EV or edge claim.

---

## 2. Slate context and injury/lineup caveats

NBA spread/total are consensus medians from the odds cache. NHL goalie confirmations are empty in `tail_ctx_cache.json` and `goalie_confirmations={}`; **every NHL leg below is conditional on confirming the starter**. A backup for the opponent of a team whose 5.5 total we fade raises the tail risk.

| Sport | Game (PT start) | Consensus | Key injuries / notes |
|---|---|---|---|
| NBA | CHI @ ATL (16:10) | ATL −5.5, 233.5 | ATL: Jalen Johnson, Gueye, Newell, Veesaar, Wiggins Out; McCollum Questionable; Kispert Day-To-Day. CHI: Smith Out; Claxton Day-To-Day. |
| NBA | ORL @ CHA (16:10) | CHA −1.5, 203.5 | ORL: Banchero, F. Wagner, Bitadze, Isaac, Penda, Nelson Out; J. Richardson Questionable. CHA: Knueppel, White Out; Diabate Questionable; Reid Day-To-Day. |
| NBA | LAC @ IND (16:10) | IND −8.5, 224.0 | IND: Haliburton Out; Siakam Day-To-Day; Jarace Walker Day-To-Day. LAC: Beal Out; Garland, Baba Miller Day-To-Day. |
| NBA | MIA @ DAL (17:10) | MIA −1.5, 230.0 | DAL: Irving, Lively, Washington, Howard, Lawal Out. MIA: Giannis not listed. |
| NBA | SAS @ MEM (17:10) | SAS −3.5, 218.5 | SAS: Fox, K. Johnson, Quaintance Out; Wembanyama, Maliq Brown, McLaughlin Day-To-Day. MEM: GG Jackson, Jerome, Post, Saunders Out. |
| NBA | MIL @ OKC (17:10) | OKC −12.5, 226.5 | MIL: Kuzma, Turner, Jaquez Out. OKC: Holmgren, Jalen Williams, Wallace, Mitchell, Sorber, Jaylin Williams Out. |
| NBA | BKN @ POR (19:10) | POR −8.5, 221.5 | BKN: Traore Out. POR: Sharpe Out; Lillard Questionable; Clingan Day-To-Day. |
| NBA | PHI @ SAC (19:10) | PHI −9.5, 231.5 | PHI: Embiid Day-To-Day; LeBron James Day-To-Day. SAC: Keegan Murray, Simmons, Black Out. |
| NBA | HOU @ LAL (19:40) | HOU −3.0, 226.5 | LAL: Luka Dončić Day-To-Day. HOU: Tari Eason, Fred VanVleet not listed. |
| NHL | 11 games, 16:10–19:10 | totals 5.5–6.5 | **No goalie confirmed.** CAR@PIT, CBJ@MTL, DAL@OTT, DET@NYR, NSH@TB, SJ@CGY, VGK@CHI, STL@COL, NJ@UTA, PHI@SEA, TOR@ANA. |
| NCAAF | ECU @ South Carolina (11:00) | SC −14.0, 47.0 | No NCAAF injury/weather feed in the pool. Early start; confirm before any use. |
| NCAAF | Oklahoma State @ Clemson (17:30) | CLEM −3.0, 50.5 | Start source `kalshi_occurrence_datetime(unreliable)`; no clean legs. |
| NCAAF | Houston @ Oregon (18:00) | ORE −4.5, 60.5 | No injury feed; start source reliable. |
| NCAAB | 77 ESPN events; first tip 09:00 | — | **UVA @ Clemson started 09:00 PT and was already in progress by 09:15.** No NCAAB injury feed. |
| NFL / MLB | none / offseason | — | No legs. |

---

## 3. DRAFT shortlist (today's PT slate)

`Basis` is the conservative estimated probability. `Used` is the number of today's placed `D29_OPEN` NBA/NHL tickets holding that exact ticker and side. `Inverse / near-miss` names the opposite side and the adjacent-line near miss. Every row is a candidate only; none is a bet or an edge claim.

### 3.1 Anchor winning-side YES legs (team totals; no clean moneyline)

No moneyline YES leg passed the clean gates (the two NBA/NHL/NCAAF moneylines are 81–85c and fail `LT85` or have no model). The clean winning-side YES anchors are team-total floors.

| Sport | Game (PT) | Market / side (line) | Ask/bid | Est p and basis | Lineup caveat / cushion | Inverse / near-miss | Used |
|---|---|---|---|---|---|---|---:|
| NBA | CHI @ ATL (16:10) | Atlanta over 100.5 — **YES** | .96/.95 | **.929** = min(mid .955, sharp .929) | Implied ATL 119.5, cushion +19.0. ATL missing Jalen Johnson, Gueye, Newell, Veesaar, Wiggins; McCollum Q. Confirm late lineup. | Inverse: ATL 100 or fewer. Near miss: 101 clears by 1; next line 104.5 would miss. | 0 |
| NBA | LAC @ IND (16:10) | LA Clippers over 89.5 — **YES** | .96/.94 | **.930** = min(mid .950, sharp .9298) | Implied LAC 107.8, cushion +18.2. LAC: Beal Out; Garland DTD. | Inverse: LAC 89 or fewer. Near miss: 90 clears; next line 94.5 would miss. | 0 |
| NBA | HOU @ LAL (19:40) | LA Lakers over 93.5 — **YES** | .96/.94 | **.926** = min(mid .950, sharp .9265) | Implied LAL 111.8, cushion +18.2. Luka DTD (LAL); confirm active. | Inverse: LAL 93 or fewer. Near miss: 94 clears; next line 98.5 would miss. | 0 |
| NBA | MIA @ DAL (17:10) | Miami over 97.5 — **YES** | .95/.94 | **.922** = min(mid .945, sharp .922) | Implied MIA 115.8, cushion +18.2. DAL missing Irving, Lively, Washington, Howard, Lawal. | Inverse: MIA 97 or fewer. Near miss: 98 clears; next line 102.5 would miss. | 0 |
| NBA | BKN @ POR (19:10) | Brooklyn over 89.5 — **YES** | .95/.93 | **.917** = min(mid .940, sharp .9166) | Implied BKN 106.5, cushion +17.0. BKN Traore Out; POR Sharpe Out, Lillard Q. | Inverse: BKN 89 or fewer. Near miss: 90 clears; next line 94.5 would miss. | 0 |
| NHL (B) | CAR @ PIT (16:10) | Carolina over 1.5 — **YES** | .90/.89 | **.895** = min(mid .895, sharp .9236) | CAR ML 1.44 favorite; needs 2+. **Goalie unconfirmed.** | Inverse: CAR 0–1. Near miss: 2 goals clears; next line 2.5 would miss. | 2 |
| NHL (B) | STL @ COL (18:10) | Colorado over 1.5 — **YES** | .90/.89 | **.895** = min(mid .895, sharp .9222) | COL ML 1.49 favorite; total 6.5. **Goalie unconfirmed.** | Inverse: COL 0–1. Near miss: 2 clears; next 2.5 misses. | 2 |
| NHL (B) | VGK @ CHI (17:10) | Vegas over 1.5 — **YES** | .86/.85 | **.855** = min(mid .855, sharp .883) | VGK ML 1.60 favorite; total 6.0. **Goalie unconfirmed.** | Inverse: VGK 0–1. Near miss: 2 clears; next 2.5 misses. | 2 |
| NHL (B) | DET @ NYR (16:10) | NY Rangers over 1.5 — **YES** | .86/.84 | **.850** = min(mid .850, sharp .8505) | NYR ML 1.67 favorite; total 5.5. **Goalie unconfirmed.** | Inverse: NYR 0–1. Near miss: 2 clears; next 2.5 misses. | 0 |

### 3.2 Safe `*PROT` YES player floors (NBA only)

All are protected side YES. `Est = mid`; the raw model p is shown so the reader can see the model optimism. `Min` is projected minutes and `Mean` the model mean for the stat. Floors are 2+ (line 1.5), 4+ assists (line 3.5), or 6+ rebounds (line 5.5).

| Game (PT) | Player (team) | Market / side (line) | Ask/bid | Model p | Est p | Min / mean | Injury and lineup caveat | Inverse / near-miss | Used |
|---|---|---|---|---|---|---:|---|---|---|---:|
| MIA @ DAL (17:10) | Giannis Antetokounmpo (MIA) | 6+ rebounds — **YES** (5.5) | .96/.93 | .9757 | **.945** | 31.4 / 11.95 | Not listed. Same game as DAL over 134.5 NO and MIA over 97.5 YES; use one or two, not all. | Inverse: 0–5 rebounds. Near miss: exactly 6; a 7+ floor would miss. | 2 |
| HOU @ LAL (19:40) | Tari Eason (HOU) | 2+ rebounds — **YES** (1.5) | .96/.92 | .9611 | **.940** | 24.7 / 5.61 | Not listed. Same game as LAL over 93.5 YES, HOU over 132.5 NO, VanVleet; cap at 1–2. | Inverse: 0–1. Near miss: exactly 2; a 3+ floor would miss. | 2 |
| SAS @ MEM (17:10) | Julian Champagnie (SAS) | 2+ rebounds — **YES** (1.5) | .96/.93 | .9533 | **.945** | 30.1 / 5.41 | Not listed. Same game as SAS over 130.5 NO filler; avoid adding more. | Inverse: 0–1. Near miss: exactly 2; a 3+ floor would miss. | 1 |
| CHI @ ATL (16:10) | Josh Giddey (CHI) | 4+ assists — **YES** (3.5) | .96/.93 | .9312 | **.945** | 29.0 / 9.03 | Not listed. **Already on 3 tickets**; reuse cap risk. Same game as ATL over 100.5, CHI over 132.5 NO, ATL spread NO. | Inverse: 0–3 assists. Near miss: exactly 4; a 5+ floor would miss. | 3 |
| PHI @ SAC (19:10) | Jaylen Brown (PHI) | 2+ rebounds — **YES** (1.5) | .97/.93 | .9281 | **.950** | 30.4 / 4.92 | Not listed. Spread is 4c, at the limit. Same game as Maxey and PHI spread/total legs; cap. | Inverse: 0–1. Near miss: exactly 2; a 3+ floor would miss. | 1 |
| PHI @ SAC (19:10) | Tyrese Maxey (PHI) | 2+ assists — **YES** (1.5) | .96/.93 | .9228 | **.945** | 34.7 / 4.98 | Not listed. Same game as Jaylen Brown; do not stack both unless accepted correlation. | Inverse: 0–1. Near miss: exactly 2; a 3+ floor would miss. | 1 |
| HOU @ LAL (19:40) | Fred VanVleet (HOU) | 2+ assists — **YES** (1.5) | .96/.92 | .9203 | **.940** | 29.1 / 4.93 | Not listed. Same game as Eason and LAL/HOU totals; cap. | Inverse: 0–1. Near miss: exactly 2; a 3+ floor would miss. | 0 |
| LAC @ IND (16:10) | Pascal Siakam (IND) | 2+ rebounds — **YES** (1.5) | .97/.94 | .9529 | **.955** | 31.3 / 5.40 | **DAY-TO-DAY.** Model is conditional on playing. Treat as conditional, not safe, until active. Same game as LAC over 89.5 and IND spread NO. | Inverse: 0–1. Near miss: exactly 2; a 3+ floor would miss. | 0 |

**Filler-only high-probability `*PROT` legs (not safe multipliers):** Cameron Boozer 2+ reb .99; Shai Gilgeous-Alexander 2+ ast .99; Deni Avdija 2+ ast .98; Austin Reaves 2+ ast .98; Dyson Daniels 2+ ast .99 (used 3); Dylan Harper 2+ ast .98; Jalen Suggs 2+ ast .98; VJ Edgecombe 2+ reb .98. LeBron James 2+ ast .99 and Luka Dončić 2+ reb .98 are also Day-To-Day. All are 98c+ waste; use only as an explicitly approved filler, never as the claimed path to a tier.

### 3.3 Vetted independent team-total NO tails (preferred booster class)

These are the clean tail-total boosters. `Est = min(mid, sharp p)`; `mid` is the tight Kalshi mid. For the NHL rows, `goalie unconfirmed` means the `tail_ctx_cache` confirmation map is empty; confirm the opponent's starter before use. For NBA rows, the cushion is the line minus consensus implied team total.

| Sport | Game (PT) | Market / side (line) | Ask/bid | Est p and basis | Cushion / lineup caveat | Inverse / near-miss | Used |
|---|---|---|---|---|---|---|---:|
| NHL | DAL @ OTT (16:10) | Dallas over 5.5 — **NO** | .97/.95 | **.960** = min(mid .960, sharp .976) | DAL ML 2.30 underdog; total 5.5. **Goalie unconfirmed.** | Inverse: YES Dallas 6+. Near miss: 6 goals; NO at 6.5 would still win. | 1 |
| NHL | CAR @ PIT (16:10) | Pittsburgh over 5.5 — **NO** | .96/.94 | **.950** = min(mid .950, sharp .9638) | PIT ML 2.90 underdog; total 6.5. **Goalie unconfirmed.** | Inverse: YES PIT 6+. Near miss: 6. | 0 |
| NHL | CBJ @ MTL (16:10) | Columbus over 5.5 — **NO** | .95/.94 | **.945** = min(mid .945, sharp .9678) | CBJ ML 2.25 underdog; total 5.5. **Goalie unconfirmed.** | Inverse: YES CBJ 6+. Near miss: 6. | 0 |
| NHL | STL @ COL (18:10) | St. Louis over 5.5 — **NO** | .95/.94 | **.945** = min(mid .945, sharp .9592) | STL ML 2.81 underdog; total 6.5. **Goalie unconfirmed.** | Inverse: YES STL 6+. Near miss: 6. | 0 |
| NHL | DET @ NYR (16:10) | Detroit over 5.5 — **NO** | .95/.93 | **.940** = min(mid .940, sharp .9668) | DET ML 2.32 underdog; total 5.5. **Goalie unconfirmed.** | Inverse: YES DET 6+. Near miss: 6. | 0 |
| NHL | NSH @ TB (16:10) | Nashville over 5.5 — **NO** | .95/.93 | **.940** = min(mid .940, sharp .9595) | NSH ML 2.06 underdog; total 5.5. **Goalie unconfirmed.** | Inverse: YES NSH 6+. Near miss: 6. | 0 |
| NHL | VGK @ CHI (17:10) | Chicago over 5.5 — **NO** | .95/.93 | **.940** = min(mid .940, sharp .9632) | CHI ML 2.50 underdog; total 6.0. **Goalie unconfirmed.** | Inverse: YES CHI 6+. Near miss: 6. | 0 |
| NHL | NJ @ UTA (18:10) | New Jersey over 5.5 — **NO** | .93/.91 | **.920** = min(mid .920, sharp .9434) | NJ ML 1.92 near pick; total 6.0. **Goalie unconfirmed.** | Inverse: YES NJ 6+. Near miss: 6. | 0 |
| NHL | PHI @ SEA (18:50) | Seattle over 5.5 — **NO** | .93/.91 | **.920** = min(mid .920, sharp .9436) | SEA ML 1.75 favorite; fading a favorite at 5.5 is the weaker NHL profile. **Goalie unconfirmed.** | Inverse: YES SEA 6+. Near miss: 6. | 1 |
| NHL | SJ @ CGY (17:10) | San Jose over 5.5 — **NO** | .92/.90 | **.910** = min(mid .910, sharp .9362) | SJ ML 2.10 underdog; total 6.5. **Goalie unconfirmed.** | Inverse: YES SJ 6+. Near miss: 6. | 0 |
| NHL (B) | TOR @ ANA (19:10) | Anaheim over 5.5 — **NO** | .90/.88 | **.890** = min(mid .890, sharp .9223) | ANA ML 1.91 slight favorite; total 6.5. **Goalie unconfirmed.** | Inverse: YES ANA 6+. Near miss: 6. | 0 |
| NBA | MIA @ DAL (17:10) | Dallas over 134.5 — **NO** | .96/.95 | **.942** = min(mid .955, sharp .9424) | Implied DAL 114.2; cushion **+20.2**. DAL missing Irving, Lively, Washington, Howard, Lawal. | Inverse: YES DAL 135+. Near miss: 135; a 138.5 NO line would have won. | 0 |
| NBA | ORL @ CHA (16:10) | Orlando over 120.5 — **NO** | .96/.95 | **.934** = min(mid .955, sharp .9343) | Implied ORL 101.0; cushion **+19.5**. ORL missing Banchero, F. Wagner, Bitadze, Isaac. | Inverse: YES ORL 121+. Near miss: 121; a 124.5 NO line would have won. | 0 |
| NBA | BKN @ POR (19:10) | Portland over 133.5 — **NO** | .96/.94 | **.930** = min(mid .950, sharp .9296) | Implied POR 115.0; cushion **+18.5**. POR Sharpe Out; Lillard Q; Clingan DTD. | Inverse: YES POR 134+. Near miss: 134; a 137.5 NO line would have won. | 0 |
| NBA | HOU @ LAL (19:40) | Houston over 132.5 — **NO** | .96/.95 | **.926** = min(mid .955, sharp .9265) | Implied HOU 114.8; cushion **+17.8**. HOU clean; LAL Luka DTD. | Inverse: YES HOU 133+. Near miss: 133; a 136.5 NO line would have won. | 0 |
| NBA | CHI @ ATL (16:10) | Chicago over 132.5 — **NO** | .94/.93 | **.923** = min(mid .935, sharp .9235) | Implied CHI 114.0; cushion **+18.5**. CHI Smith Out; Claxton DTD. | Inverse: YES CHI 133+. Near miss: 133; a 136.5 NO line would have won. | 0 |

**Correlation note:** All team-total NO tails on one game are redundant; the pool already keeps one total/team-total per game. Do not pair the team-total NO above with the same team's alt-spread NO below in a single clean ticket unless the correlation is explicitly accepted. For NHL, a backup goalie for the opponent of the faded team raises the tail; confirm the opponent's starter.

### 3.4 Allowed but lower-quality clean legs: alternate-spread NO and NCAAF

This class is **allowed, not preferred**. The prior shadow estimate for alternate-spread NO is **−4.4pp** (CLA-403), and the Dec 29 Edge Research kills the NCAAB favorite alt-spread cushion and flags NCAAF blowout backup usage as a data gate. The NBA/NHL spread NOs below are the opposite side of a blowout threshold: the miss is that team winning by threshold+1 or more. Near miss: a win by exactly the threshold busts the NO; a lower/earlier main spread would have cashed easily for the favorite side. Use at most one spread leg per game, and do not stack with the game's team-total NO unless correlation is accepted.

| Sport | Game (PT) | Market / side (line) | Ask/bid | Est p and basis | Main line / caveat | Inverse / near-miss | Used |
|---|---|---|---|---|---|---|---:|
| NBA | CHI @ ATL (16:10) | Atlanta wins by over 30.5 — **NO** | .97/.96 | **.965** = min(mid .965, sharp .9836) | ATL −5.5; threshold 31. Shadow class. | Inverse: YES ATL 31+. Near miss: 31; ATL −5.5 would have covered easily. | 0 |
| NBA | HOU @ LAL (19:40) | Houston wins by over 27.5 — **NO** | .97/.96 | **.965** = min(mid .965, sharp .9829) | HOU −3.0; threshold 28. | Inverse: YES HOU 28+. Near miss: 28. | 0 |
| NBA | ORL @ CHA (16:10) | Charlotte wins by over 26.5 — **NO** | .97/.96 | **.965** = min(mid .965, sharp .9851) | CHA −1.5; threshold 27. **Correlated with ORL spread NO; use at most one.** | Inverse: YES CHA 27+. Near miss: 27. | 0 |
| NBA | ORL @ CHA (16:10) | Orlando wins by over 25.5 — **NO** | .97/.96 | **.965** = min(mid .965, sharp .9846) | CHA −1.5 (ORL +1.5); threshold 26. **Correlated with CHA spread NO; use at most one.** | Inverse: YES ORL 26+. Near miss: 26. | 0 |
| NBA | SAS @ MEM (17:10) | Memphis wins by over 22.5 — **NO** | .97/.96 | **.965** = min(mid .965, sharp .9823) | SAS −3.5; threshold 23. | Inverse: YES MEM 23+. Near miss: 23. | 0 |
| NBA | BKN @ POR (19:10) | Portland wins by over 32.5 — **NO** | .97/.95 | **.960** = min(mid .960, sharp .9808) | POR −8.5; threshold 33. | Inverse: YES POR 33+. Near miss: 33. | 0 |
| NBA | LAC @ IND (16:10) | Indiana wins by over 32.5 — **NO** | .96/.95 | **.955** = min(mid .955, sharp .9815) | IND −8.5; threshold 33. | Inverse: YES IND 33+. Near miss: 33. | 0 |
| NBA | PHI @ SAC (19:10) | Philadelphia wins by over 34.5 — **NO** | .96/.95 | **.955** = min(mid .955, sharp .9839) | PHI −9.5; threshold 35. | Inverse: YES PHI 35+. Near miss: 35. | 0 |
| NCAAF | ECU @ SC (11:00) | East Carolina wins by over 10.5 — **NO** | .97/.96 | **.946** = min(mid .965, sharp .9462) | SC −14.0; threshold 11. No injury/weather feed; early start. Sharp below mid. | Inverse: YES ECU 11+. Near miss: ECU by 11; SC −14 would have covered easily. | 0 |
| NCAAF | HOU @ ORE (18:00) | Houston wins by over 17.5 — **NO** | .94/.93 | **.932** = min(mid .935, sharp .932) | ORE −4.5; threshold 18. No injury feed. | Inverse: YES HOU 18+. Near miss: 18. | 0 |
| NCAAF | ECU @ SC (11:00) | South Carolina wins by over 35.5 — **NO** | .92/.91 | **.913** = min(mid .915, sharp .9128) | SC −14.0; threshold 36. **Same game as ECU spread; max one.** | Inverse: YES SC 36+. Near miss: 36; SC −14 would have covered easily. | 0 |
| NHL | CAR @ PIT (16:10) | Pittsburgh wins by over 2.5 goals — **NO** | .91/.89 | **.900** = min(mid .900, sharp .937) | PIT ML 2.90 underdog. **Goalie unconfirmed.** | Inverse: YES PIT by 3+. Near miss: 3; PIT +1.5 would have covered. | 0 |
| NHL | STL @ COL (18:10) | St. Louis wins by over 2.5 goals — **NO** | .91/.89 | **.900** = min(mid .900, sharp .9314) | STL ML 2.81 underdog. **Goalie unconfirmed.** | Inverse: YES STL by 3+. Near miss: 3. | 0 |
| NHL (B) | VGK @ CHI (17:10) | Chicago wins by over 2.5 goals — **NO** | .89/.88 | **.885** = min(mid .885, sharp .9136) | CHI ML 2.50 underdog. **Goalie unconfirmed.** | Inverse: YES CHI by 3+. Near miss: 3. | 0 |
| NHL (B) | DAL @ OTT (16:10) | Dallas wins by over 2.5 goals — **NO** | .88/.86 | **.870** = min(mid .870, sharp .8998) | DAL ML 2.30 underdog. **Goalie unconfirmed.** | Inverse: YES DAL by 3+. Near miss: 3. | 0 |
| NHL (B) | CBJ @ MTL (16:10) | Columbus wins by over 2.5 goals — **NO** | .87/.86 | **.865** = min(mid .865, sharp .8965) | CBJ ML 2.25 underdog. **Goalie unconfirmed.** | Inverse: YES CBJ by 3+. Near miss: 3. | 0 |
| NHL (B) | DET @ NYR (16:10) | Detroit wins by over 2.5 goals — **NO** | .87/.86 | **.865** = min(mid .865, sharp .9019) | DET ML 2.32 underdog. **Goalie unconfirmed.** | Inverse: YES DET by 3+. Near miss: 3. | 0 |

### 3.5 NCAAB watchlist (price-only; no independent model)

The NCAAB legs come from `research/live_snipe/dec29_rinser/legs.json`, not the prewarm pool. They carry **no model p, no injury feed and no independent hit estimate**. `Est p` below is only the ask-implied price, so it is not comparable to the modeled estimates above. Keep these out of any clean-core claim unless Blaine explicitly accepts price-only legs. The first game, UVA @ Clemson (09:00), was already in progress by 09:15 and is excluded.

| Game (PT) | Market / side (line) | Ask | Price-only p | Caveat | Inverse / near-miss | Correlation |
|---|---|---:|---:|---|---|---|
| HCU @ OK State (11:00) | Oklahoma State ML — **YES** | .98 | .98 | Price only; no injury feed. Early start. | Inverse: HCU ML. Near miss: 1-pt win hits ML but fails a -10.5 spread; opposite spread side wins. | All NCAAB favorites share chalk factor; cap one per game. |
| SC State @ South Carolina (15:00) | South Carolina ML — **YES** | .99 | .99 | Price only; no injury feed. | Inverse: SC State ML. Near miss: 1-pt win; spread side fails. | Chalk factor. |
| Radford @ Maryland (15:30) | Maryland ML — **YES** | .97 | .97 | Price only; no injury feed. | Inverse: Radford ML. Near miss: 1-pt win. | Chalk factor. |
| UNF @ Georgia (16:00) | Georgia ML — **YES** | .99 | .99 | Price only; no injury feed. | Inverse: UNF ML. Near miss: 1-pt win. | Chalk factor. |
| FDU @ Villanova (16:00) | Villanova ML — **YES** | .99 | .99 | Price only; no injury feed. | Inverse: FDU ML. Near miss: 1-pt win. | Chalk factor. |
| Penn @ Michigan State (17:00) | Michigan State ML — **YES** | .99 | .99 | Price only; no injury feed. | Inverse: Penn ML. Near miss: 1-pt win. | Chalk factor. |
| UTRGV @ Arkansas (17:00) | Arkansas ML — **YES** | .99 | .99 | Price only; no injury feed. | Inverse: UTRGV ML. Near miss: 1-pt win. | Chalk factor. |
| ORU @ TCU (17:00) | TCU ML — **YES** | .98 | .98 | Price only; no injury feed. | Inverse: ORU ML. Near miss: 1-pt win. | Chalk factor. |
| SDAK @ Iowa (17:30) | Iowa ML — **YES** | .99 | .99 | Price only; no injury feed. | Inverse: SDAK ML. Near miss: 1-pt win. | Chalk factor. |
| Pacific @ Utah State (18:00) | Utah State ML — **YES** | .98 | .98 | Price only; no injury feed. | Inverse: Pacific ML. Near miss: 1-pt win. | Chalk factor. |
| SIU @ Arizona State (18:00) | Arizona State ML — **YES** | .96 | .96 | Price only; no injury feed. | Inverse: SIU ML. Near miss: 1-pt win. | Chalk factor. |
| Lamar @ Boise State (18:00) | Boise State ML — **YES** | .96 | .96 | Price only; no injury feed. | Inverse: Lamar ML. Near miss: 1-pt win. | Chalk factor. |
| SD State @ Nevada (19:00) | Nevada ML — **YES** | .96 | .96 | Price only; no injury feed. | Inverse: SD State ML. Near miss: 1-pt win. | Chalk factor. |

**Do not treat the accepted 53-leg CBB ticket as a shortlist.** The `D29_RINSER_CBB` result file shows 53 legs, $3 stake, quote 5000x, fair 17,212.33x, `prebet_audit = skipped_user_directed_oneoff`, and 21 legs below 85c ask (including Mt St Mary's .45, Syracuse .55, Bryant +2.5 .58, LIU +41.5 .58, Pepperdine .58, Siena .60). It is a high-variance ticket, not evidence of a high-hit-probability core.

### 3.6 Tier construction: what clean supply can and cannot do

Products use the 50 clean A/B legs and the 25 F fillers from the 09:15 pool. `Expected misses` is the sum of `1 − est` under an independence assumption; same-game legs are correlated, so it is a rough count, not a precise forecast.

| Basket | Legs | Ask product | Mid product | Est-prob product | Expected misses |
|---|---:|---:|---:|---:|---:|
| All clean A/B | 50 | **21.8x** | 34.7x | 44.5x | 3.63 |
| Clean, cap 1 leg/game | 21 | 2.8x | 3.3x | 3.4x | 1.19 |
| Clean, cap 2 legs/game | 36 | 8.3x | 11.7x | 12.4x | 2.42 |
| Clean, cap 3 legs/game | 47 | 18.9x | 29.4x | 35.2x | 3.41 |
| Clean + all 25 F fillers | 75 | 34.0x | — | — | — |

**Tier read:**

- **Under about 20x:** a clean ticket is possible only by using nearly every clean leg, including correlated same-game legs. A safer clean core is cap 1–2 legs/game: 2.8x–8.3x at ask, 1.2–2.4 expected misses.
- **50x:** no clean path. The clean list plus all 98c+ fillers still gives only 34.0x at ask. Reaching 50x needs roughly 1.5x more multiple from the vetoed band (85–95c `*PROT` YES or low-probability tails), or accepting a lower hit rate. This is a DRAFT conditional request, not a recommendation under the clean gates.
- **100x / 250x / 500x / 1000x:** progressively more vetoed legs are needed. The already-placed tickets show the pattern: 35–58 legs, fills 33.3x–294.1x, and the 1000X label filled only **144.9x**. No fill today reached 500x, and none is close to a 1000x fill. Do not describe a label as a fill multiple.

---

## 4. Existing exposure today (derived files; not placed by this worker)

| Ticket | Legs | Stake | Quote fill | Fair multiple | Status | Notes |
|---|---:|---:|---:|---:|---|---|
| `D29_OPEN_50X` | 53 | $5 | 33.33x | 41.92x | PLACED | 07:28 file; quote below 50x label. |
| `D29_OPEN_100X` | 35 | $5 | 55.56x | 71.34x | PLACED | 07:28 file; quote below 100x label. |
| `D29_OPEN_250X` | 44 | $5 | 126.58x | 177.75x | PLACED | 07:28 file; quote below 250x label. |
| `D29_OPEN_500X` | 57 | $5 | 294.12x | 412.88x | PLACED | 07:28 file; quote below 500x label. |
| `D29_OPEN_1000X` | 58 | $5 | **144.93x** | 192.87x | PLACED | 07:29 `live_v2_1000`; `live_v2` rung 4 was quote-below-floor at 144.9x, then retried and accepted. |
| `D29_RINSER_CBB` | 53 | $3 | 5000x | 17,212.33x | PLACED | 09:13 result; `prebet_audit` skipped `skipped_user_directed_oneoff`; 21 legs below 85c. |
| **Total** | **229 unique** (176 NBA/NHL + 53 CBB) | **$28** | — | — | — | Five `D29_OPEN` tickets share legs; max reuse 3 tickets on Giddey/D. Daniels/Vassell. |

Clean overlap: 11 of the 50 clean A/B legs are on today's placed NBA/NHL tickets; **39 are unused**. Clean `Used` counts above range 0–3. The tickets heavily use sub-96c `*PROT` legs and lower-ask tails; a new clean wave would mostly add different contracts, not repeat the placed ones. Still check exact ticker/side before any future build.

---

## 5. Avoid list, near-miss lessons and likely false positives

### 5.1 Legs and classes to avoid

| Avoid | Today's size / examples | Why |
|---|---|---|
| **Sub-96c `*PROT` YES** | 236 legs carry `PROT_LT96` in the 09:15 pool. Examples: every 85–95c protected floor used heavily by the placed tickets. | Vetoed band: CLA-296, CLA-359, CLA-724, CLA-736; Dec 26–27 holdout `*PROT` YES hit 87.1% vs 90.7% ask. |
| **98c+ filler as a multiplier** | 29 `98C_WASTE` flags; 25 are pure F. Ask product of all 25 F is only 1.56x. | Forward tracker 95c+ hit 0.947 vs 0.971 ask (−2.5pp, REAL negative). 98c adds almost no multiple. |
| **Wide spreads** | 38 `WIDE_PROT` flags; protected spread above 4c, other legs above 5c. | Width leak: CLA-701, CLA-363. Jaylen Brown/Tari Eason/VanVleet are at 4c and must not be joined by any wider duplicate. |
| **Model below mid / no model** | 33 `MODEL_BELOW_MID`; 9 `NO_MODEL_P`; all 16 non-clean race/odds legs. | Unmodeled legs hit 86.5% vs 88.6% ask in the Dec 26–27 holdout. No independent probability means no hit estimate. |
| **Day-To-Day players** | Pascal Siakam (2+ reb), LeBron James (2+ ast), Luka Dončić (2+ reb). | Model p is conditional on playing; an OUT turns the leg into a loss. Confirm active before any use. |
| **In-progress / start-time traps** | UVA @ Clemson started 09:00 PT and appears in the 09:13 CBB ticket (Virginia ML .72). Several NCAAF/next-day legs use `kalshi_occurrence_datetime(unreliable)`. | Never use a started game. Convert to PT first; the occurrence field can be +3h off. Dec 30+ games are out of today's slate. |
| **NCAAB low-ask legs** | Mt St Mary's ML .45, Syracuse .55, Bryant +2.5 .58, LIU +41.5 .58, Pepperdine .58, Siena .60, Evansville +7.5 .61, Drake/Merrimack .64, UMBC/San Francisco .70. | These legs are in the accepted 53-leg 5000x ticket; 21 of its legs are below 85c. They are high-variance, unmodeled, and not high-hit candidates. |
| **NHL without goalie confirmation** | All 11 NHL games; `goalie_confirmations={}`. | A backup for the opponent of a faded team raises the 5.5-goal tail. Confirm starters; do not add multiple same-game NHL tails. |
| **NCAAF spread/team-total price proxies** | ECU @ SC, Houston @ Oregon, Oklahoma State @ Clemson. | No injury/weather feed in the pool; ER3-24 says NCAAF blowout backup usage is a data gate; OK State start time is unreliable. Only ECU/Houston/SC spread NO passed the clean price screen. |
| **Same-game stacks** | ORLCHA has 3 clean legs; CHIATL 4; HOULAL 5; MIADAL 3; PHISAC 3; SASMEM 2; BKNPOR 3; LACIND 3; etc. | Legs on one game are correlated. The clean core should cap at 1–2 per game; never pair anti-aligned sides. RFQ makers price same-game share (CLA-372). |
| **Label multiples as targets** | 50X filled 33.3x, 100X 55.6x, 250X 126.6x, 500X 294.1x, 1000X 144.9x; CBB 5000x. | Labels and posted products overstate fills. Always read `quote_multiple` and `chosen_quote_summary.fill_mult`. |

### 5.2 Near-miss and inverse-side lessons

- **1-unit misses dominate.** A 2+ rebound/assist floor that hits exactly 2 is a 1-unit near miss for the next floor; a 4+ assist floor that hits exactly 4 is a 1-unit near miss for 5+. Low floors are safer because the inverse (0–1 for a 2+ floor) needs a near-DNP or foul-out, not just a quiet night.
- **Blowout games were the top Dec 28 bust class.** Twenty-six missed ticket-legs were blowout-related, and alternate-spread NOs are exposed to exactly that. The inverse side (favorite wins by threshold+1) is usually a 2–4c lottery; do not flip to it as a rescue.
- **A line that barely hits is not edge.** If Atlanta scores 101 against a 100.5 line, the over barely cashes, but that says nothing about the next line (104.5) or about the opposite side. The same applies to 5.5-goal NO tails: a 6-goal game is a one-goal near miss, not a reason to buy the 3–8c YES lottery.
- **Protected YES concentration remains dangerous.** The Dec 26–27 holdout had 63 missed `*PROT` YES legs (87.1% vs 90.7% ask). The Dec 29 morning report still shows protected-YES as the #2 bust type. Use only the 96c+ floors above, keep the floor low, and do not reuse one player across many tickets.
- **No opposite-side rescue for negative cells.** Edge Research ER3-17 killed both sides of near-spread YES/NO in high-total games; ER3-14 killed NCAAB alt-spread cushion; ER3-16 killed NBA YES90. The inverse side is not a free fix.

### 5.3 Likely false positives (do not trust)

1. **Sharp p above the mid on 28 of 50 clean legs.** Most tail-total NO and alternate-spread NO legs show sharp p 1.5–4pp above the Kalshi mid. Book/devig probabilities lost to the mid in prior walk-forward tests; score these at the mid and claim no edge.
2. **High raw model p on low `*PROT` floors.** The PMF tail at 2+ rebounds/assists is optimistic, and the protected ask runs above the unprotected twin. `Est = mid` already removes most of this; the raw model p is not the hit estimate.
3. **The 5000x CBB ticket.** It looks huge, but the quote is 5000x against a 17,212x fair multiple (`fill_over_fair = 0.29`), with 21 low-ask legs, no prebet audit, and no independent model. It is not a validated edge and should not be repeated as a core.
4. **0.95+ price band is negative.** Forward tracker: hit 0.947 vs 0.971 ask, −2.5pp, conservative bound negative, REAL SEED-MIX. A 98c+ leg is not safe just because it usually wins.
5. **No OOS pass.** Leaderboard: 0 theories passed OOS. Edge Research: 2,546 idea records, 1,733 dead ends, 813 untested, 0 certified winners. The clean list is a probability screen, not a claimed positive-EV strategy.
6. **Post-cutoff context is not fit data.** The Dec 28 forward report and Dec 29 morning autopsies are used only as already-written warning context; they are not used to refit the gates.

---

## 6. If Blaine asks for a wave (checklist, not an action)

1. Get Blaine's explicit yes, stake in dollars, ticket count, tiers, probability floor, maximum legs per game, and whether 85–95c `*PROT` legs are allowed. Without explicit approval, stay on the clean gates and accept a low multiple.
2. Refresh before building: NBA injuries/forecast (currently 07:25 PT, fresh at run time), NHL goalie confirmations (currently empty), NCAAF injury/weather (missing), and the latest prewarm pool (rewritten every 15 minutes).
3. Freeze the pool copy used; reclassify with the gates in §1.1; compare exact tickers against today's placed tickets and reuse counts.
4. For a clean wave, use cap 1–2 legs per game, one leg per player, no anti-aligned pairs, and prefer the team-total NO/YES anchors and the 7 safe `*PROT` floors. Exclude Siakam unless active; exclude LeBron/Luka filler.
5. For any 50x+ request, state plainly that it requires vetoed legs or lower hit probability; do not call a 33x fill "50x" or a 144.9x fill "1000x".
6. Run the placer's prebet audit (never `--skip-audit`); check `quote_multiple`, `chosen_quote_summary.fill_mult`, both record files, and API fills. For a Dabble slip, use exactly 16 legs. Protected Picks stay on for Kalshi parlays.
7. No SQLite, no credential files, no live-model or recorder edits, no external messages, no git commit/push without explicit direction.

---

## Appendix A. Clean-pool summary tables

| Sport | Clean A/B legs | Type split |
|---|---:|---|
| NBA | 26 | 8 `*PROT` YES, 8 spread NO, 5 team-total NO, 5 team-total YES |
| NHL | 21 | 11 team-total NO, 6 spread NO, 4 team-total YES |
| NCAAF | 3 | 3 spread NO |
| **Total** | **50** | **8 prot, 17 spread NO, 16 team-total NO, 9 team-total YES** |

| Tier | Legs | Notes |
|---|---:|---|
| A (est ≥ .90, no block) | 41 | 8 `*PROT` (7 safe + Siakam conditional DTD); 15 team-total NO; 5 NBA team-total YES; 13 spread NO (8 NBA / 3 NCAAF / 2 NHL). |
| B (.85 ≤ est < .90, no block) | 9 | 4 NHL team-total YES; 1 NHL team-total NO; 4 NHL spread NO. |
| F (98c+ only, other gates pass) | 25 | 10 `*PROT`, 10 NBA spread NO, 5 team-total; filler only, ask product 1.56x. |
| X (blocked) | 266 | Any other block. |

**Clean A/B price products:** all 50 at ask 21.8x, mid 34.7x, est 44.5x. By category at ask: `*PROT` 1.36x, team-total YES 2.09x, team-total NO 2.43x, spread NO 3.16x. By category est: `*PROT` 1.56x, team-total YES 2.54x, team-total NO 3.08x, spread NO 3.63x.

## Appendix B. Reproducibility

All counts and products were computed locally with lightweight inline Python from the frozen `pool_20261229T0915.json` copy (and the named odds/prediction/exposure JSONs). No script, intermediate CSV or parquet was written. The only new file from this run is this report. PT conversion used `America/Los_Angeles`; Kalshi ticker sides were kept distinct; exposure was counted as `(ticker, side)` across `placed=true` rungs. No SQLite database was opened.
