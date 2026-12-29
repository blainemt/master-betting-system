# CLA-643: Live and sharp-market integration for section 4, "Blueprint: all-sport booster engine"

Claude Architect, worker 2, Dec 28 2026, 06:11–06:40 PT. Research, spec and prototype only. No orders, no RFQs, no daemons touched, no production code edited, nothing committed.

- **Source blueprint:** `research/discovery/all_sport_booster_universe.md` §4 (GB-145). It has six parts: independent tail totals and alt spreads, role-locked NO ceilings, a live cushion scanner, an RFQ haircut map, game-script stacking, and integration rules.
- **Question:** how should the engine use live sharp-book steam and injury news from the Odds API 5M feed, plus live in-game state? That means timing, staleness checks, and when those inputs gate or boost a leg before placement.
- **Scope:** NBA, NFL, NHL, NCAAF and MLB for live tickets. NCAAB appears below only as a **research lab**, because it is the only team-total series in the forward tracker with time-stamped Kalshi quotes. It stays blocked on live tickets.
- **Holdout:** every graded row is from a game before Dec 27, 2026. The only Dec 28 file read was the 04:31 PT prewarm pool, which holds quotes only.
- **What ran:** `python3` needed approval in this runner, so every number here comes from one-line jq passes. They are saved with exact bodies in `research/claude_architect/reports/CLA-643_scripts/README.md`. The Python prototype `cla643_booster_live_gate.py` was desk-checked (three defects fixed, §7.2) but **never executed**.

Roles used: Devon (Builder) wrote the gate and engine spec. Maya (Red-Team) audited each claim; her notes are in §12. Sora's contrarian items are in §13.

---

## 1. Bottom line

1. **Steam, news and quote age are hold signals, not probability inputs.** The leg probability stays the current tight Kalshi mid. On 3,379 booster-band Kalshi tail-total legs (NCAAB lab), the mid taken at least an hour before tip was calibrated in every DraftKings open→close move bucket. A walk-forward offset that adds the book move *worsened* Brier on both sides (NO +0.00037, SE 0.00033; YES +0.00016, SE 0.00020). That offset even had look-ahead, because the close comes after the quote. CLA-635 found the same for NBA, NCAAB and NHL props.
2. **The first Kalshi quote is the trap, not later steam.** 86% of the first quotes on these legs were wider than 5¢. Those wide first quotes averaged a 0.796 mid against a 0.904 hit rate, while the same legs' later tight mid was 0.909. A booster priced off an opening or wide quote is mis-priced by about 10 points. The gate holds anything over 4¢ wide.
3. **Quote age does not cost accuracy on tail totals.** The hit rate matched the last mid whether the last quote came under 30 minutes before tip (0.880 vs 0.908, z −1.25) or 180+ minutes before (0.933 vs 0.920). So the age check is a process check (re-quote before sending), not a veto.
4. **Live team legs leak in pregame-style combos, except tail-total NO.** On core-sport (NBA, NHL, NFL) placed team legs Dec 8–25, counted once each at first placement:
   - Tail-total NO legs hit 75 of 81 pregame (ask 0.859) and 38 of 41 live (ask 0.870).
   - Live NBA spreads and YES totals hit 39 of 51 against an ask of 0.870: 12 misses vs 6.6 expected (exact Poisson-binomial p = 0.027 one-sided, 13 games, so not clustered).
   - Rule: no started game in a pregame combo. A live lane, if any, is tail-total NO only, behind the live-state gates.
5. **Injury news after placement did not hurt booster legs.** Placed NBA team legs with a 20+ minute player ruled Out *after* placement hit 19 of 21 (ask 0.858), against 0.856 vs 0.857 with no news. Kalshi re-prices teammates within 10–20 minutes (CLA-114), so news gets a 20-minute **hold and re-quote** window, not a probability shift.
6. **The real gap is book freshness.** The prewarm pool's `sharp_age_min` is the cache-file age (CLA-635). Team legs carry `sharp_source = odds_api_spreads:ml_margin_model`, which is a derived number. `tail_total_boosters.py` checks consensus distance but never checks consensus age. On the Dec 28 04:31 pool, **171 of 171 legs had no book timestamp**. The engine must carry the Odds API `book_last_update` per leg and fail closed (HOLD) without it.
7. **Shadow run on the Dec 28 04:31 pool (quotes only), 171 legs:**
   - 11 ELIGIBLE_BOOSTER: team-total NO, 92–98¢, NHL ×7, NBA ×2, NFL ×1, NCAAF ×1.
   - 109 BLOCK: `*PROT` YES under 96¢.
   - 17 HOLD_REQUOTE: `*PROT` YES 96¢+ but wider than 4¢.
   - 20 SHADOW_ONLY: alt-spread NO.
   - 14 ELIGIBLE_FILLER: YES team-total floors.
   - So **no `*PROT` anchor was placeable at 04:31**. The anchor supply problem is bigger than the booster supply problem.
8. **Nothing in this brief is promotable.** 63 looks were taken, and none clears forward t ≥ 3.0. Tail-total NO stays the lead booster family on in-sample, overlapping placed-leg evidence (§2.3). Its forward test (F1, §11) needs team-market quotes logged with book timestamps, which the tracker does not do today.

---

## 2. What the engine is and what was already measured

### 2.1 Booster families and the production code they map to

| Family | Blueprint part | Production code today | Status before this brief |
|---|---|---|---|
| Tail-total NO (game and team totals) | §4.1 | `tail_total_boosters.py` (BP-88): NHL Over 9.5+ with consensus ≤ 6.0, goalies, xG, refs; NBA line ≥ 255.5 and ≥ consensus + 25, ask ≥ 0.90, pace and OT-trap vetoes; NFL line ≥ 58.5 and ≥ consensus + 12, ask ≥ 0.90; width ≤ 4¢; fails closed if consensus is missing | Lead. In-sample evidence above the ask |
| YES team-total floors / low game-total YES | §4.1 | prewarm `team_total_yes` | Calibrated filler |
| Alt-spread NO | §4.1 | prewarm `spread_no` | Failed late (CLA-452). Shadow only |
| `*PROT` YES star floors (anchors) | §4.6 | prewarm `prot_yes_floor`; placer | Under 96¢ it is the largest leak; at 96¢+ it went 73 of 73 (CLA-635) |
| Role-locked NO ceilings | §4.2 | prewarm and placer | Calibrated filler; the role lock did not survive (CLA-210) |
| Live cushion | §4.3 | `live_state.py`, `live_placeable.py` | Zero lift: Kalshi already quotes Tier-A states at 99.8–99.9¢ (CLA-124) |
| RFQ haircut map | §4.4 | none | Independent legs get 99–101% credit; same-game legs 92–96% (GB-145) |
| Game-script stacking | §4.5 | none | Blocked: stacked same-player legs −3.8 pp (CLA-282) |

### 2.2 Prior live/sharp results this design rests on

| Result | Source | n |
|---|---|---|
| Kalshi prop mid calibrated in every steam bucket; walk-forward momentum offset Brier Δ ≤ 0.00004 | CLA-635 | 29,674 legs |
| Teammate prop mids flat 0–10 min after an ESPN Out stamp, fully moved by 10–20 min; pre-news and last mid have equal Brier | CLA-114 | 1,192 legs, 24 games |
| Live NBA placements 0.846 vs live ask 0.901 | CLA-635 | 156 legs |
| Tier-A live cushion legs hit 99.6–100%, but Kalshi quotes them at 99.8–99.9¢: zero lift | CLA-124 | 1,288–19,420 per sport |
| NHL live: pregame-mid Poisson re-price calibrated; a PP shifts tail rungs under 1¢ when 6+ goals are needed and 3–8¢ when 1–2 are needed | CLA-617, CLA-619 | 15–28 games |
| DK total move passes through (NHL r 0.21, z 3.7); close beats open on Brier | CLA-619 | 320 games |
| Build-time quote Brier = last pre-tip quote Brier on NO ceilings (0.0660) | CLA-298 | 3,455 legs |
| Book open→close on tail rungs: close calibrated; pricing off the stale open costs −8.3 pp after a 4+ adverse move (pooled ex-NCAAB 2026, z −3.39) | CLA-640, **sibling still in progress, unreviewed** | 687 rungs in that bucket |

### 2.3 Booster evidence on placed legs, and why it is weaker than it looks

- CLA-364: team-level tails outside NCAAB, 173 legs at 82–96¢, hit 92.5% vs 88.4%.
- CLA-452: tail-total NO at 85¢+, 103 of 107 vs 0.896.
- CLA-298: tail-total NO, 121 of 129 at 87.2¢.
- This brief's §4.5: pregame tail-total NO, 75 of 81 at 0.859.

These are **the same December placed legs** cut four ways. They are not four confirmations. Every one is in-sample, picked by the production builder, and z ≤ 2.3. Treat them as one lead.

---

## 3. Inputs and timing

### 3.1 Feeds

| Input | Source | Freshness field | Cost / cadence |
|---|---|---|---|
| Kalshi side quote (ask, bid, size) | `kq.req("GET", …/orderbook)` | request time | GET-only |
| Book featured lines (h2h, spreads, totals) | Odds API v4 `/sports/{key}/odds`, 10-book group incl. Pinnacle | `bookmakers[].last_update`, `markets[].last_update` | markets × regions per call: 3 credits per sport per poll |
| Book player props | Odds API per-event odds | same | 6 markets × 1 group = 6 credits per event per poll; props described as one-minute updates |
| Injury status | ESPN injuries and official NBA report editions (CLA-114 parsers) | ESPN item stamp `d`; first-seen time | free |
| NHL starting goalies | existing `load_nhl_goalie_confirmations` | confirmation time | free; ~2:30 PM PT |
| Live state | `live_state.fetch_live_state` (ESPN summary, 15 s cache) | request-start stamp | free |

**Credit budget on the 5M plan:** `research/odds_api_backfill/PLAN.md` keeps at least 1.5M credits (about 2.6M in practice) per month for live sharp capture.
- Featured lines for the five live sports every 5 minutes from T−8 h, plus every minute in the last 60 minutes: about (96 + 60) polls × 3 credits × 5 sports ≈ **2,340 credits/day ≈ 70k/month**.
- Props for about 12 events per day, every 5 minutes over the final 2 hours: 24 × 6 × 12 ≈ **1,730/day ≈ 52k/month**.
- Both fit inside the reserve with room to spare, so the budget is no reason to skip book stamps.

### 3.2 Slate timeline (Pacific)

| Time | Engine action |
|---|---|
| T−8 h to T−6 h | First pool build. Tag families and compute consensus distance. Wide or first quotes are never priced. Early placement is allowed (CLA-182: early placement safe). |
| Every 5 min | Book featured-line poll. Store `(event, book, total, spread, last_update)`. Recompute the adverse move since each candidate's Kalshi quote stamp. |
| On ESPN status change (20+ min player, either team) | Open a 20-minute news window for every leg in that game. Hold placements there until Kalshi has re-quoted after stamp + 20 min. |
| ~2:30 PM PT (NHL slates) | Goalie confirmation. NHL tail-total NO stays HOLD until both starters are confirmed (existing `check_nhl_goalies`). The Dabble NHL slip waits for this too. |
| T−60 min to tip | Book poll every minute. The book stamp must be ≤ 180 s old to pass. |
| Placement | Re-quote the Kalshi side (≤ 60 s). Re-check book stamp, news window and exposure. Build the RFQ, re-quote after each booster addition, keep the best maker. |
| Tip | Every leg in that game leaves the pregame lane. |
| In-game (live lane, shadow only) | Tail-total NO only. Live state ≤ 60 s old. NHL power-play freeze when ≤ 2 goals are needed. Tier-A cushion legs are labelled zero-lift and never counted as boosters. |
| Settlement + 1 day | Post-mortem join (§10). |

---

## 4. New tests in this brief

### 4.1 Lab and join

`nc643.jsonl` has 7,246 NCAAB Kalshi total legs (697 games, Dec 3–23). Each leg has its First, H and Last tracker quotes, joined to the ESPN DraftKings open total, close total and final score.
- The rung parse (`line = k − 0.5`) reproduces the outcome from the final total on 7,246 of 7,246 legs.
- Aligned move `al` = (close − open) × (+1 for YES Over, −1 for NO Over). A positive value means the book moved toward the leg.
- **Booster band:** H mid ≥ 0.85, H and Last width ≤ 5¢, H at least 1 h before tip. That leaves 3,379 legs.

**Look-ahead note:** the DraftKings close is near tip, after the H quote. Any test of "does the book move add to the H mid" therefore *over*-states what a real-time gate could know. A null here is a strong null.

### 4.2 P1: book move vs Kalshi mid (booster band)

| Aligned DK move | n | Games | Hit | First mid | H mid | Last mid | z vs First | z vs H | z vs Last | Brier at H |
|---|---|---|---|---|---|---|---|---|---|---|
| ≤ −2 (against) | 941 | 325 | 0.886 | 0.839 | 0.900 | 0.898 | 2.33 | −0.78 | −0.68 | 0.1000 |
| −2 to −1 | 530 | 191 | 0.943 | 0.809 | 0.911 | 0.910 | 5.85 | 2.33 | 2.37 | 0.0529 |
| −1 to +1 (flat) | 524 | 110 | 0.893 | 0.805 | 0.908 | 0.908 | 3.17 | −0.66 | −0.66 | 0.0956 |
| +1 to +2 | 484 | 185 | 0.907 | 0.808 | 0.911 | 0.911 | 3.81 | −0.21 | −0.24 | 0.0815 |
| ≥ +2 (toward) | 900 | 331 | 0.916 | 0.788 | 0.915 | 0.917 | 6.16 | 0.07 | −0.08 | 0.0764 |

By side, the NO Over (tail) legs gave H-mid z of −0.48, **3.96**, 0.04, 0.44 and −0.47 across the five buckets. The YES Over (floor) legs gave −0.64, 0.16, −0.93, −0.63 and 0.59.

Reading:
- **The H mid absorbs the book move.** The last-quote Brier equals the H Brier in every bucket, to the fourth decimal.
- **The First mid is far off in every bucket** (z 2.3 to 6.2). That is quote width, not steam (§4.4).
- **One cell is outlying:** NO Over with a 1–2 point adverse move hit 0.969 against 0.912 (n 287, 96 games, spread across 18 slates). It is not monotone, since the 2+ adverse bucket is on the mid. It is one of 15 cells tested in this table, so it goes into the ledger and gets no rule. Sora's §13 item 1 offers a reversion story to test forward.

### 4.3 P2: walk-forward book-move offset

`p = clip(H mid + b·al/10)`. `b` is fit on strictly earlier dates with ridge 5 and scored on Dec 8–23.

| Side | n | Games | Days | Brier, H mid | Brier, offset | Δ (offset − mid) | SE (game-clustered) |
|---|---|---|---|---|---|---|---|
| NO Over (tail) | 1,126 | 415 | 14 | 0.08853 | 0.08890 | +0.00037 | 0.00033 |
| YES Over (floor) | 1,197 | 445 | 14 | 0.08561 | 0.08576 | +0.00016 | 0.00020 |

The offset is worse on both sides, even with look-ahead. **No steam term enters the booster probability.**

### 4.4 Width of the first quote

| First quote | n | Hit | First mid | H mid |
|---|---|---|---|---|
| ≤ 5¢ wide | 460 | 0.924 | 0.907 | 0.907 |
| > 5¢ wide | 2,919 | 0.904 | 0.796 | 0.909 |

The tight first quote is as good as the later one. The wide one is about 11 points low. Rule G1 (width ≤ 4¢) covers this, so no separate first-quote rule is needed.

### 4.5 P3: quote age at the last quote (booster band, no horizon filter)

| Last quote before tip | n | Games | Hit | Last mid | z | Mean \|DK move\| |
|---|---|---|---|---|---|---|
| < 30 min | 485 | 107 | 0.880 | 0.908 | −1.25 | 1.86 |
| 30–90 min | 1,875 | 538 | 0.907 | 0.905 | 0.14 | 2.06 |
| 90–180 min | 692 | 342 | 0.915 | 0.912 | 0.19 | 1.99 |
| 180+ min | 327 | 207 | 0.933 | 0.920 | 0.82 | 1.79 |

There is no stale-quote penalty. The direction is even the opposite: the freshest bucket is the weakest, though not significantly. This differs from NBA props, where a quote over 2 h old before tip cost 2–3.5 points (CLA-607). So the engine keeps the age check **family-specific**: it is a veto for props and hygiene only for tail totals.

### 4.6 P4 and P5: placed team legs by placement horizon (core sports vs NCAAB)

Unique contract-sides at their earliest placement, from `CLA-641_scripts/tl_lead.jsonl`: core team legs Dec 8–25, NCAAB Dec 2–21.

| Group | Horizon | n | Games | Hit | Ask | Hit − ask | z (game) | At 85¢+: n, hit vs ask |
|---|---|---|---|---|---|---|---|---|
| Core | live | 105 | 23 | 0.838 | 0.868 | −3.0 pp | −0.60 | 71: 0.887 vs 0.895 |
| Core | 0–180 min | 126 | 44 | 0.889 | 0.843 | +4.6 | 1.45 | 78: 0.910 vs 0.877 |
| Core | 180+ min | 106 | 38 | 0.840 | 0.849 | −0.9 | −0.24 | 47: 0.936 vs 0.906 |
| NCAAB | live | 46 | 22 | 0.891 | 0.875 | +1.7 | 0.39 | 38: 0.921 vs 0.901 |
| NCAAB | 0–180 min | 253 | 106 | 0.798 | 0.866 | −6.8 | −2.17 | 188: 0.878 vs 0.904 |
| NCAAB | 180+ min | 210 | 80 | 0.838 | 0.838 | 0.0 | 0.01 | 108: 0.889 vs 0.906 |

Core sports by family (P5):

| Family | Horizon | n | Hits | Mean ask | Misses | Expected misses |
|---|---|---|---|---|---|---|
| Tail-total NO (NBA 61, NHL 15, NFL 5) | pregame | 81 | 75 | 0.859 | 6 | 11.4 |
| Tail-total NO (NBA 23, NHL 16, NFL 2) | live | 41 | 38 | 0.870 | 3 | 5.4 |
| NBA spread + YES total | pregame | 108 | 92 | 0.848 | 16 | 16.4 |
| NBA spread + YES total | live | 51 | 39 | 0.870 | 12 | 6.6 |
| NHL spread NO | pregame | 22 | 16 | 0.808 | 6 | 4.2 |

Reading:
- Pregame NBA spreads and YES totals are fair.
- Placed live, they ran double their expected misses. That matches the CLA-635 live NBA result on props.
- Tail-total NO held up both pregame and live.
- NHL spread NO is weak (16 of 22) and joins alt-spread NO in shadow.
- The NCAAB 0–180 min cell (−6.8, z −2.2) is one more reason the NCAAB block stays.

### 4.7 P6: injury news relative to placement (NBA placed legs)

A news event here means a player averaging 20+ minutes over his last 10 games moves to Out, on either team in the game (`CLA-114_scripts/ev.jsonl`). Legs are unique, at earliest placement.

| Family | News | n | Games | Hit | Ask | Hit − ask | z |
|---|---|---|---|---|---|---|---|
| Team legs | none | 222 | 41 | 0.856 | 0.857 | −0.1 | −0.04 |
| Team legs | Out after placement | 21 | 6 | 0.905 | 0.858 | +4.7 | 1.01 |
| Prop NO | none | 1,357 | 79 | 0.901 | 0.893 | +0.7 | 0.68 |
| Prop NO | Out after placement | 114 | 10 | 0.886 | 0.886 | 0.0 | 0.00 |
| Prop YES (unprotected) | none | 549 | 68 | 0.851 | 0.876 | −2.5 | −1.48 |
| `*PROT` YES | none | 406 | 28 | 0.835 | 0.882 | −4.7 | −1.95 |
| `*PROT` YES | Out after placement | 114 | 6 | 0.842 | 0.886 | −4.4 | −0.84 |

News after placement does not separate hits from misses in any family. The `*PROT` YES shortfall is the known under-96¢ leak, and it is present with or without news. Cells with news in the 20 minutes before placement have 7–15 legs and 1–2 games, which is too few to read.

---

## 5. Gate and boost design

### 5.1 Principle

The engine does three things with live and sharp inputs, and only three:
1. **BLOCK** a leg that breaks a standing order or a measured leak.
2. **HOLD** a leg until it has a fresh, tight Kalshi re-quote that post-dates any new information.
3. **RANK** eligible boosters by current mid.

It **never adds** a steam, news or quote-age term to the probability. Every test of such a term, here and in CLA-114, CLA-298 and CLA-635, came out null or harmful. "Boost" in this design means **multiplier boost from an independent leg**, not a probability boost.

### 5.2 Decision table by family

| Family | Pregame verdict when all gates pass | Live lane | Probability used | Extra vetoes |
|---|---|---|---|---|
| Tail-total NO, game or team total, ask 0.85–0.985 | ELIGIBLE_BOOSTER | shadow only, tail-total NO only | current Kalshi mid | BP-88 rung and consensus-distance rules; NHL goalies, xG, refs; NBA OT trap and pace; NFL wind 15+ under-tail note (CLA-364) |
| YES team-total floor / low game-total YES | ELIGIBLE_FILLER | blocked | mid | none beyond the gates |
| Alt-spread NO (all sports), NHL spread NO | SHADOW_ONLY | blocked | mid | none |
| `*PROT` YES, ask ≥ 0.96, `protected` true | ELIGIBLE_ANCHOR | blocked | mid | own player Out/Doubtful → BLOCK |
| `*PROT` YES under 96¢ | BLOCK | blocked | — | — |
| Unprotected YES player prop | BLOCK | blocked | — | — |
| Player NO ceiling | ELIGIBLE_FILLER | blocked | mid | no tighter rung when the safer rung is capped; switch player |
| Any NCAAB leg, any non-core sport | BLOCK | blocked | — | — |

### 5.3 Gates in order

- **G0, compliance (BLOCK):**
  - core sport, and not NCAAB;
  - a YES player prop must be `*PROT` with `protected` true and ask ≥ 0.96;
  - no NO leg on a YES-only event (`KXNBAGAME`, `KXNBA1H`, `KXNBA1Q`, `KXNBARACE` as exact base series; `KXNBA1HSPREAD` and `KXNBA1HTOTAL` allow NO);
  - the game has not started (pregame lane);
  - the leg is on fewer than 3 tickets in this wave (`REUSE_CAP`);
  - the player or game unit has less than $10.00 on it across the wave. At that cap, switch player; never drop to a tighter rung.
- **G1, quote hygiene (HOLD):** a two-sided quote, width ≤ 4¢, Kalshi quote ≤ 60 s old at placement.
- **G2, book stamp (HOLD), team legs only:**
  - `book_last_update` is present;
  - it is ≤ 600 s old, or ≤ 180 s inside the last hour;
  - a cache-file mtime does not count.
- **G3, adverse book move after the Kalshi quote (HOLD), team legs only:**
  - The move is signed against the leg: + is bad for NO Over.
  - Thresholds: NBA 2.0 points, NCAAF 2.0, NFL 1.5, NHL 0.25 goals, MLB 0.5 runs.
  - The book stamp must also be newer than the Kalshi quote.
  - The action is to re-quote Kalshi. It is **not** a veto. If the re-quoted mid still clears the band, the leg passes.
- **G4, news window (HOLD):** a 20+ minute player on either team turns Out within the last 20 minutes, and the Kalshi quote is older than the stamp + 20 min.
- **G5, NHL goalies (HOLD):** both starters confirmed (existing code).
- **G6, live (live lane only, HOLD):** live state ≤ 60 s old; NHL power-play freeze when ≤ 2 goals are needed to lose the leg; tape score cross-checked against the Kalshi ladder (CLA-124 stale-score trap).
- **G7, RFQ (drop the leg):**
  - After each booster is added, re-quote the RFQ.
  - Drop the booster if its credit, (new multiplier ÷ base multiplier) ÷ (1/ask), is under 0.97.
  - Also drop it if the previous best maker stops quoting.
- **Flags only (logged, no action):**
  - `F_SHARP_DISAGREE_5C`: |book-implied p − mid| > 0.05;
  - `F_SHARP_DERIVED`: the sharp number comes from a margin model, not a book rung;
  - `F_MAKER_RISK_99C`: ask > 0.985;
  - `F_SHADOW_ONLY_FAMILY`.

### 5.4 Why the G3 thresholds sit where they do

Each threshold is set near the size where a stale price would mislead, using CLA-640's stale-open loss and the typical move sizes in P1. In the P1 lab, a 2+ point NCAAB move appeared on 941 of 3,379 booster legs. Kalshi had absorbed it by the H quote, so the hold only matters when the Kalshi quote **pre-dates** the move. That condition is checked explicitly.

The NHL value of 0.25 goals sits above the S619-1 lead threshold of 0.10 goals (CLA-619), so that a hold fires only on moves large enough to change a 10+ goal tail by about 1¢.

None of these thresholds was fit. They are hygiene settings, and F5 in §11 tests their cost in held legs.

---

## 6. Exact feature definitions

| Feature | Definition | Unit |
|---|---|---|
| `mid` | (side_ask + side_bid) / 2 from the latest Kalshi orderbook GET; null if bid ≤ 0 | probability |
| `width` | side_ask − side_bid | dollars per contract |
| `quote_age_s` | now − Kalshi GET time | s |
| `lead_min` | (tip − now) / 60; tip from Odds API `commence_time`, cross-checked with Kalshi `occurrence_utc` − game length | min |
| `book_age_s` | now − max over the chosen sharp books of `bookmakers[].markets[].last_update` for the event's totals (or spreads) market | s |
| `cons_total`, `cons_spread` | median across books with `book_age_s` ≤ 600 of the main total / spread line | points, goals or runs |
| `dist` | NO Over: rung line − `cons_total`; YES Over: `cons_total` − rung line | points |
| `adverse_move` | sign × (`cons_total` now − `cons_total` at the Kalshi quote stamp); sign +1 for NO Over, −1 for YES Over | points |
| `news_open` | any ESPN status change to Out (or Doubtful) for a player with prior-10 mean minutes ≥ 20, on either team, with stamp within 20 min of now | bool |
| `own_status` | the leg player's ESPN status at decision | label |
| `live_started` | now ≥ tip or the live state says in progress | bool |
| `goals_needed` | NHL NO Over: rung − current total goals | goals |
| `tickets_holding` | tickets in the current wave holding this exact contract-side | count |
| `unit_dollars` | dollars staked this wave on legs sharing this player (props) or game (team legs) | $ |
| `rfq_credit` | (multiplier with leg ÷ multiplier without) ÷ (1/ask) at the best quote | ratio |

---

## 7. Prototype

### 7.1 Engine pseudocode

```
build_wave(slate, stake_dollars, n_tickets, ladder):
  pool  = prewarm_pool(slate)                      # GET-only
  book  = odds_api.featured(slate, last_update=True)
  news  = espn.status_events(slate)
  for leg in pool:
      q   = kalshi.orderbook(leg)                  # fresh, <= 60 s
      v   = gate_leg(leg, now, q, tip, book.now(leg), book.at(leg, q.ts), news(leg.game), live(leg.game),
                     exposure.tickets(leg), exposure.dollars(unit(leg)), mode="pregame")
      shadow.write(v.to_row(build_ts))
  anchors  = top ELIGIBLE_ANCHOR by mid, distinct players, per-unit cap
  for t in 1..n_tickets:
      ticket = pick anchors for t (vary players across tickets; reuse cap 3)
      for b in boosters_ranked(pool, exclude games on ticket):   # one per game, independent
          before = rfq.best(ticket)
          after  = rfq.best(ticket + b)
          if after.maker_missing or rfq_credit(before.mult, after.mult, b.ask) < 0.97: continue
          ticket += b
          if multiplier(ticket) >= ladder_target(t): break
      audit.snapshot(ticket)                       # immutable pre-bet record, no --skip-audit
  return tickets                                   # placement only on Blaine's request
```

### 7.2 Python port

`CLA-643_scripts/cla643_booster_live_gate.py` (about 280 lines) has `gate_leg`, `family`, `rfq_credit`, `add_boosters` and `dabble_sixteen`. It was never executed. The desk-check against the jq stage found and fixed three defects:
1. A YES-only *prefix* match would have blocked legal NO legs on `KXNBA1HSPREAD` and `KXNBA1HTOTAL`. It is now an exact base-series match.
2. `(lead_min or 999) <= 60` treated a lead of exactly 0 as "not in the last hour". It is now an explicit None check.
3. The `protected` flag check from the jq stage was missing. `B_PROT_FLAG_FALSE` has been added.

### 7.3 jq shadow stage (as run on the Dec 28 04:31 pool)

The stage implements G0 partially (no exposure data in the pool) and G1. It also raises the G2 flag. G3–G6 need feeds the pool does not carry. The exact body is in the scripts README under "Shadow gate". The opening of the program, as run over `data/prewarm_pool/latest_pool.json`:

```
jq -c '(.generated_pt[0:19] + "Z" | fromdateiso8601 + 28800) as $T | .generated_pt as $G | .legs[] | ... ' data/prewarm_pool/latest_pool.json
```

Results:

| Family | Verdict | n |
|---|---|---|
| `*PROT` YES | BLOCK (`B_PROT_LT96`) | 109 |
| `*PROT` YES | HOLD_REQUOTE (`H_WIDE_GT4C`) | 17 |
| Team-total NO | ELIGIBLE_BOOSTER | 11 |
| Team-total YES | ELIGIBLE_FILLER | 14 |
| Alt-spread NO | SHADOW_ONLY | 20 |

- Flags: `F_NO_BOOK_STAMP` 171 of 171, `F_SHARP_DERIVED` 20 (all spread NO), `F_MAKER_RISK_99C` 7, `F_SHARP_DISAGREE_5C` 3.
- Leads at build ran 389–909 minutes, all pregame.
- The 11 boosters:
  - NHL team totals NO "6+": TB, VAN, NSH, EDM, VGK, DET, SJ, at 92–97¢;
  - NBA team totals NO: DEN 138+ (97¢), CLE 125+ (96¢);
  - NFL NYG 39+ (98¢);
  - NCAAF VT 38+ (96¢).
- There are no game-total legs (`KXNHLTOTAL` NO Over 9.5) in this pool: `tail_vet_dropped` = 9.

This is a shadow record of quotes, not a recommendation. No Dec 28 outcome was opened.

---

## 8. Shadow-output schema: `cla643.booster_engine.live.v1`

One JSON line per leg per evaluation:

| Field | Type | Notes |
|---|---|---|
| `schema` | str | `cla643.booster_engine.live.v1` |
| `build_ts` / `build_pt` | epoch / ISO PT | evaluation time |
| `ticker`, `side`, `sport`, `game_key`, `leg_type` | str | |
| `fam` | enum | PROT_YES, TAIL_TOTAL_NO, TOTAL_YES_FLOOR, ALT_SPREAD_NO, SPREAD_YES, PROP_NO_CEILING, PROP_YES_UNPROTECTED |
| `ask`, `bid`, `width`, `mid` | float | Kalshi side quote |
| `quote_age_s` | float | |
| `lead_min` | float | negative = started |
| `book_stamp`, `book_age_s` | epoch, float | null → `H_NO_BOOK_STAMP` |
| `cons_total`, `cons_spread`, `dist`, `adverse_move` | float | team legs |
| `sharp_p`, `sharp_source`, `sharp_books` | | logged; flag only |
| `news_open`, `news_stamp`, `own_status` | bool, epoch, str | |
| `live_started`, `live_state_age_s`, `goals_needed`, `on_pp` | | |
| `tickets_holding`, `unit_dollars` | int, $ | |
| `rfq_credit`, `best_maker_present` | float, bool | written after the RFQ step |
| `block`, `hold`, `flag` | [str] | codes from §5.3 |
| `verdict` | enum | BLOCK, HOLD_REQUOTE, SHADOW_ONLY, ELIGIBLE_BOOSTER, ELIGIBLE_ANCHOR, ELIGIBLE_FILLER |
| `p_leg` | float | = `mid`; never adjusted |
| `outcome`, `graded_ts` | 0/1, epoch | filled by the post-mortem job only after settlement and only for dates the holdout rule allows |

---

## 9. Dabble 16-leg integration

- **Exactly 16 legs or no slip.** `dabble_sixteen` returns an empty list rather than 15 or 17.
- **Leg probability:** Dabble has no Kalshi mid, so the probability is the power-devigged sharp-book price (CLA-188: power devig calibrates). It must carry a `book_last_update` ≤ 15 minutes old at slip build.
- **Same gates as Kalshi:**
  - the G4 news window;
  - the G5 goalie hold (NHL slips wait for the ~2:30 PM PT goalie and injury report, as the standing order says);
  - no started games.
- **Preferences from prior evidence:**
  - Structural unders (NHL goals and assists less, NBA double-double less) hit 88.9% and 80.8% by half, against 59–63% for other legs (CLA-179).
  - A per-event cap of 4 changed one slate of 31 (CLA-298), so it stays at 4.
- **Steam on Dabble:** a Dabble line that has not moved while the sharp line moved toward our side is the one place steam could add value, because Dabble's price is fixed. That has not been tested; it is F4 in §11. Until then, steam is a ranking tie-breaker only and is logged.
- **Blaine places Dabble slips himself.** The engine only writes the 16-leg candidate list and its shadow rows.

---

## 10. Combo multiplier efficiency and auditing

### 10.1 What a booster buys, in dollars

Take the GB-145 base: 4 `*PROT` YES legs, best quote 1.31x, so a $5.00 ticket pays $6.54.
- An independent 92¢ NHL NO Over 9.5 at 99.3% credit lifts the quote to 1.42x, paying **$7.10** (+$0.56).
- In exchange, the ticket's hit probability is multiplied by that leg's true hit rate. The 2026-27 base rate is 0.925 (CLA-364: P(10+ goals) 7.5%, n 592).
- Expected value changes by the factor credit × p / ask = 0.993 × 0.925 / 0.92 ≈ **0.998**.

So at fair prices a booster is EV-neutral and adds variance. It only earns money where p > ask, which is the unproven tail-total NO lead. On a long-shot ladder, a booster is a way to reach a target multiplier with the **smallest loss of hit probability per unit of multiplier**. The efficiency ranking is therefore by mid (highest p first), as CLA-204 found. It is not ranked by "edge".

### 10.2 Rules that protect multiplier efficiency

- One booster per game, and never from a game already on the ticket. Same-game legs got 92–96% credit, and two of them lowered the best quote.
- Re-quote after each addition and drop below 0.97 credit.
- Flag 99¢+ legs (`F_MAKER_RISK_99C`). They add at most 1% and can push away the best maker.
- Reuse cap of 3 tickets per leg per wave. CLA-452 found −2.8 pp at 4–6 tickets and −4.5 pp at 7+.
- Per-unit cap of $10.00 per wave. On Dec 26, one player sat on 30 of 38 tickets ($163.87 of $203.65; CLA-298).

### 10.3 Pre-bet audit

- Write the immutable pre-bet snapshot with every shadow field from §8 for every leg on the ticket, plus the RFQ quotes from all makers and the chosen maker.
- **Never use `--skip-audit` on a live ticket.**
- Block the ticket if any leg's verdict at the snapshot is not ELIGIBLE_*.
- Block the ticket if `pp` (Protected Picks) is not true. CLA-635 found `pp` false or missing on 36 of 79 recent tickets.

### 10.4 Post-mortem, after settlement and holdout-allowed dates only

- **Leg-level:** join each shadow row to its outcome. Report hit vs `p_leg` by family, verdict, gate code, horizon and news state, with game-clustered SE and Brier.
- **Ticket-level:** misses vs Σ(1 − p_leg), the attribution of each miss to its family, and realised vs posted multiplier (the credit check).
- **Held legs:** for every HOLD that later cleared, compare the mid at hold with the mid at release. That is the cost or benefit of the hold (F5).
- **Traps to avoid:**
  - In `legs_all.jsonl`, cash-outs count as wins.
  - In the tracker, `r` is the market result, so a leg hit is `r == sd`.
  - Filter sealed legs by the ticker date token, not by `slate_date`.

---

## 11. Promotion criteria and forward tests

Standing gates for anything that changes live tickets:
- forward t ≥ 3.0 on unique legs, game-clustered;
- Brier not worse than the mid;
- every tested version counted in the multiple-testing ledger;
- one untouched holdout;
- Blaine's explicit yes.

**The current hard override is research only.** Nothing below is to be wired into live code until Blaine lifts it.

| Test | Hypothesis | Data needed | Pass rule |
|---|---|---|---|
| F1 | Core tail-total NO at 85–98.5¢ hits above its mid | Tracker logging of core team-market Kalshi quotes (GET-only), with book stamps | ≥ 300 unique legs over ≥ 15 slates; hit − mid t ≥ 3.0 (game-clustered); Brier ≤ mid |
| F2 | Live NBA spreads and YES totals under-hit their live ask (pregame-combo leak) | Shadow rows with `live_started` | Confirms the block if hit − ask ≤ −3 pp at t ≤ −2; the block stays either way (standing CLA-635 rule) |
| F3 | G2/G3 holds do not cost accuracy: legs released after a re-quote hit their release mid | Hold/release pairs | \|hit − release mid\| t < 2 and median hold < 10 min |
| F4 | On Dabble, a sharp move toward our side that Dabble has not matched raises the leg hit rate above the devigged sharp probability | Dabble board snapshots + Odds API stamps | t ≥ 3.0 on ≥ 400 legs; then a ranking tie-breaker only |
| F5 | The G3 thresholds hold fewer than 10% of booster candidates | Shadow rows | Pure ops metric; tune if above |
| F6 | The P1 outlier (NCAAB NO Over, 1–2 point adverse move, 0.969 vs 0.912) repeats out of sample | Tracker NCAAB totals after Dec 26, once the holdout opens | Research only (NCAAB is blocked live); t ≥ 3.0 after Holm across the 15 P1 cells |

**Ledger entry for this brief:**
- 63 looks: P1 15 cells, P2 2 fits, P3 12 cells, P4 6, P5 18, P6 10.
- 0 promotions.
- 1 cell with |z| ≥ 3 (the P1 NO 1–2 point cell, z 3.96), recorded as F6.

---

## 12. Maya's red-team notes

1. **Lab transfer.** Every timed-quote test of team totals here is NCAAB, because the tracker logs no NBA, NHL or NFL team markets (CLA-179). Steam absorption also held on NBA and NHL props (CLA-635), so transfer is plausible, but it is not shown. F1 needs the tracker change.
2. **Look-ahead in P1 and P2 cuts the safe way.** Using the close (after H) can only *help* the offset. It still lost, so the null is conservative. Do not reuse P1's bucket hit rates as as-of probabilities.
3. **One placed sample counted four times.** §2.3 is a single December sample. Its z-values are not independent.
4. **Selection.** The placed team legs were picked by the production builder, which already applies BP-88 vetoes. Their hit rates describe *builder-selected* legs, not the family.
5. **Clustering.** The live NBA leak (12 of 51 missed) sits on 13 games. The exact p of 0.027 ignores within-game correlation, so the true evidence is weaker. The block rests on CLA-635 plus this, not on this alone.
6. **P6 coverage.** `ev.jsonl` ends Dec 26, uses ESPN item stamps that our archive sees a median of 21 minutes late, and covers NBA only. "News after placement" could include news that was public at placement but not yet archived. That biases toward a null, and the null matches CLA-114.
7. **Rung parse.** The NCAAB ticker suffix means "total ≥ k". It is validated on 7,246 of 7,246 outcomes. Do not assume the same for team-total series without checking (`KXNHLTEAMTOTAL-…-TB6` reads "TB scores 6+").
8. **The `sharp_p` on spread legs is a margin-model output.** It is flagged, never used.

---

## 13. Sora's contrarian items (for `research/dreamer/CONTRARIAN_BACKLOG.md`)

1. **Mean-reverting small moves.** A 1–2 point total move on an extreme rung may be noise money that over-corrects Kalshi's tail rung. That would make NO Over *better* after a small adverse move (the P1 outlier) and neutral after a big one. Test: F6, plus NFL and NBA once team-market quotes are logged.
2. **News as a variance cut, not a mean shift.** When a star sits, the team total falls *and* its variance falls: fewer heaters, slower pace. A NO Over tail rung could gain more than the mean shift implies. Test on NBA final-total dispersion conditional on a 30+ minute player Out (CLA-058 schedule-based absences) against the close, two-sided, on games before Dec 27.
3. **Maker inventory as the hidden state.** The best maker's credit on independent legs (99–101%) may drop late on heavy NHL slates when it already carries many NO Over tails. Log `rfq_credit` by maker and slate stack size; a hazard model of maker absence by added-leg count. Shadow logging only. Research workers may not send RFQs (GB-145 control).

---

## 14. Files

All under `research/claude_architect/reports/CLA-643_scripts/`:

| File | Contents |
|---|---|
| `README.md` | Every program body, inputs and check values |
| `nc643.jsonl` | NCAAB Kalshi total legs × DraftKings open/close (7,246) |
| `p1_book_move_vs_kalshi.json` | P1 |
| `p2_wf_book_move_offset.json` | P2 |
| `p3_quote_age.json` | P3 |
| `p4_placed_team_tail_timing.json` | P4 |
| `p5_team_tail_by_family_live.json` | P5 |
| `nba_news643.jsonl` | P6 join |
| `p6_news_timing.json` | P6 |
| `shadow_cla643_pool_20261228_0431.jsonl` | 171 shadow rows, schema `cla643.booster_engine.live.v1` |
| `cla643_booster_live_gate.py` | Python port, unexecuted |
