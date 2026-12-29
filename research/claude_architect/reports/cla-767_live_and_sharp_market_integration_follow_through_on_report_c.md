# CLA-767 — Live and sharp-market integration: follow-through on CLA-736 (BUM × live/sharp, post-mortem pass 2)

Claude Architect Worker 5, 2026-12-28, about 09:50–10:40 AM PT. Research, audit and shadow specification only. I placed no bets, sent or accepted no RFQs, edited no production code, restarted nothing, and made no commits or pushes. I opened no SQLite database, no `-wal`/`-shm` file and no protected app. I printed no secrets. Every graded row is from slates before 2026-12-27, checked on both the ticker date token and `slate_date`. The one Dec 28 pool file I opened was read for **field names only**: quotes, no outcomes.

**Runner limits.** `python3` (including `python3 -c`) needed approval in this runner, so **every number below comes from executed inline `jq`**. The programs are in `CLA-767_scripts/README.md`, and every output is a JSON file in the same folder. The Python in §7 is a specification sketch and has **not been executed**.

## Executive summary

CLA-736 ended with three items for the live and sharp lane: the missing injury check on receipts (`NO_RECORD`), a placebo noise floor for post-mortem filters, and the 2-of-205 ticket shortfall. This pass tests each against the live state: timing of news and quotes against placement, steam, and in-play status.

1. **News that lands after placement is not a miss source.** I rebuilt the as-of injury state for 1,892 unique pregame NBA player legs (Dec 1–23) from 142 archived ESPN snapshots and 161 Out events for players averaging 20+ minutes.
   - YES floors whose 20+ minute teammate was ruled Out after placement hit **18/18** (ask 85.4).
   - NO ceilings in the same position hit 91.8% against an ask of 90.7 (85 legs, +1.0 pp, SE 2.4).
   - So CLA-736's planned `CHECK_AFTER_PLACEMENT` red flag is a **process flag, not an accuracy flag**.
2. **One cell is bad but cannot be tested yet: news that was public, but that our feed had not captured.** In 11 NO ceilings, a 20+ minute teammate's Out was stamped by ESPN at least 20 minutes before placement, but our archive had not seen it yet. They hit **63.6% against an ask of 90.3** (4 misses vs 1.07 expected; game-clustered z −2.41; 5 games, 2 dates).
   - All 11 fall in the second half (Dec 16–23), so there is no walk-forward test. It becomes shadow lead **S767-1**, not a rule.
   - When the archive *had* seen the news, the same legs sat at the ask (194 legs, +0.46 pp).
3. **The news timing curve sets the staleness rule.** Of the 161 events (20+ minute players ruled Out):
   - 25.5% are stamped in the last 90 minutes before tip and 32.3% in the last 120;
   - only 1.9% fall in the last 30.
   - The hazard is about **0.08–0.10 events per team-game per hour between T−120 and T−30, against about 0.01 at other times**.
   - Hence the freshness limits: an injury check must be ≤ 10 minutes old inside T−150..T−30, ≤ 5 minutes inside T−30, and ≤ 60 minutes otherwise.
   - On placed legs, this rule does **not** separate hit rates (FRESH −1.1 pp, STALE +1.1 pp, both |z| < 1.4). It is an audit control, not a veto.
4. **The CLA-736 placebo bar applied to the live/sharp gates: none clears it.** Unique placed legs, Dec 8–23, on legs that are legal today (no *PROT YES under 96c, no unprotected YES prop, no NCAAB; 2,088 legs):

   | Gate | Hit vs ask | z_placebo | z_date | Dates | Efficiency |
   |---|---|---:|---:|---:|---:|
   | In-play at submit | 84.4 vs 90.7 | 2.32 | 2.30 | 5 | 1.076 |
   | Paid 3c or more over the two-sided mid | 85.2 vs 91.2 | 2.11 | 1.80 | 7 | 1.070 |
   | Steam down 2c | — | 0.14 | — | — | — |
   | Steam up 2c (beats its ask) | 94.1 vs 88.0 | −1.42 | — | — | — |
   | Quote older than 90 min | — | −1.42 | — | — | — |
   | Injury not evaluated | — | −0.14 | — | — | — |

   Both live gates with signal are already process rules: the fail-closed in-play block (CLA-745) and pricing off the current two-sided mid instead of an ask well above it (CLA-664, CLA-688). Neither reaches z ≥ 3 on ≥ 8 dates. **Promote nothing new.**
5. **Live and sharp state does not explain the ticket shortfall.** On the 15 highest-product held tickets, I counted 23 missed legs:
   - 0 of the 17 timed misses were in-play, and none was paid more than 2c over the mid;
   - 13 sit in classes the standing rules now ban: *PROT YES under 96c 6, unprotected YES 4, NCAAB 3;
   - **10 of the 14 missed tickets missed only on banned legs.**

   This agrees with CLA-736's finding that coupling is not the cause, and adds that live state is not the cause either.
6. **New audit defect: the placement clock itself is missing for Dec 25–26.**
   - 2,653 graded ledger rows have a date-only or null `placed`: NBA 2,083, NFL 442, NHL 109, NCAAF 19.
   - The Dec 26 receipt stores `placed: true` (a boolean). The real times sit in `logged_at_pt` and `order.created_time`, and the ledger's lookup at `research/loss_autopsy/pm_kalshi.py:305` reads neither.
   - So no as-of check (injury, quote age, in-play, steam) can be timed for the Christmas slates. That includes the 6 *PROT misses above.
   - The archive cannot stand in for the placer's own check. On Dec 1, the receipt says ESPN was fetched 3 seconds before placement, but the archive's latest snapshot was 22 hours old.
7. **Deliverable.** An as-of live block with a fixed gate order (G0–G6), a receipt-field specification that extends CLA-736 §7.3, the shadow schema `cla767.asof_live.v1`, and pre-registered promotion criteria (§6–§8). No live change.

---

## 0. Data and what ran

| Source | Use |
|---|---|
| `research/loss_autopsy/legs_all.jsonl` (read-only) | Placed legs, results, `placed`, `player_id`, `player_team`, `event_id` |
| `CLA-689_scripts/st689.jsonl` | 16,637 ESPN NBA status rows from 142 snapshots (Nov 25 – Dec 26, `ts` = capture time) |
| `CLA-689_scripts/ev689c.jsonl` | 325 Out transitions with ESPN stamp `d`, capture time `tseen`, next game `g`/`tip`, minutes `fpm`/`pmn` |
| `CLA-689_scripts/sched689.jsonl` | ESPN NBA schedule (tip times) |
| `CLA-715_scripts/placed_gate_out.jsonl` | 7,358 placed ticket-legs (NBA/NHL/NCAAB, Dec 1–23) with the last tracker quote at or before placement, mid, width, steam, quote age, in-play and hard-rule holds (`cla715.niche_live_gate.v2`) |
| `data/real_bets/2026-12-26_D26EVE_PROT_100X.json` | Key paths and three time fields only (`placed`, `logged_at_pt`, `order.created_time`) |
| `data/prewarm_pool/latest_pool.json` (Dec 28 09:58 PT) | Field names only |

**Panel `a767_panel.jsonl`.** It holds 4,276 graded NBA ticket-legs with a full placement timestamp (Dec 1–23).
- **De-duplication:** 2,820 unique leg-sides; 2,054 unique player legs; 1,892 pregame and 162 in-play.
- **Clock handling:** `placed` is parsed with jq `strptime`/`mktime`, which ignores `%z`. Every row is `-08:00`, so the true epoch is the parsed value plus 28,800 s. ESPN `ts`/`d`/`tseen` and schedule `tip` are already true UTC.
- **Fields added to each leg:**
  - lead to tip;
  - archive snapshot age at placement;
  - own status at placement and at tip;
  - counts of 20+ minute teammate Out stamps after placement, in the stale window (after the last snapshot, before placement), and in the 6 h before placement;
  - opponent Out stamps after placement.

**Leg tests are on de-duplicated legs.** A placed leg sits on up to 13 tickets (the CLA-715 copy-inflation trap). SEs are clustered by game, or by date where stated.

**Not covered.** NHL goalie and NFL injury timing (no as-of archive joined here), and MLB (no placed MLB legs since September; BUM stays weight 0 per CLA-710/736). Dec 25–26 NBA legs (no placement clock, §5).

---

## 1. Injury news against the placement clock (Tests A1–A4)

### 1.1 Own-player status

Of 2,810 player ticket-legs with a placement clock:
- 2,809 had a clean ESPN status ("not listed") in the latest archive snapshot before placement, and 1 was listed Out;
- all 2,810 were still clean in the last snapshot before tip.

Kalshi voided all 11 DNP rows (CLA-736). **An own-player status change is not a hit-rate channel**: it voids the leg, which only shortens the ticket. The channel that can move a leg's hit rate is teammates and opponents.

### 1.2 Teammate and opponent Out news, by timing (`out_a1_news_after_placement.json`)

Unique pregame NBA player legs. "Teammate" means a teammate who averaged 20+ minutes (max of forecast and tracker minutes in the prior week).

| Side | News class | n | Games / dates | Hit | Ask | Hit − ask, pp (date SE) |
|---|---|---:|---|---:|---:|---:|
| NO ceiling | none | 991 | — / 11 | 90.11 | 88.94 | +1.17 (1.09) |
| NO | teammate Out stamped **after** placement, before tip | 85 | — / 4 | 91.76 | 90.73 | +1.04 (2.41) |
| NO | teammate Out stamped 0–6 h **before** placement and seen by the archive | 188 | — / 8 | 88.83 | 88.37 | +0.46 (2.26) |
| NO | teammate Out stamped before placement, **after the last archive snapshot** | 24 | — / 3 | 75.00 | 90.62 | −15.62 (8.99) |
| YES floor | none | 513 | — / 11 | 83.24 | 84.44 | −1.21 (1.12) |
| YES | teammate Out after placement | 18 | — / 3 | **100** | 85.44 | +14.56 (5.55) |
| YES | teammate Out 0–6 h before | 70 | — / 5 | 92.86 | 88.03 | +4.83 (2.52) |
| NO | **opponent** Out after placement | 54 | — / 4 | 98.15 | 91.44 | +6.70 (1.37) |

### 1.3 News age at placement (`out_a2_news_age_at_placement.json`)

The age is minutes from the latest 20+ minute teammate Out stamp to placement, within 6 h. SEs are game-clustered.

| Side | Age | n (games) | Hit − ask, pp (SE) | z |
|---|---|---|---:|---:|
| NO | 0–20 min (Kalshi has not finished repricing; CLA-114: 10–20 min) | 24 (5) | −3.71 (5.11) | −0.73 |
| NO | 20–120 min | 81 (14) | +3.02 (4.11) | 0.74 |
| NO | 120–360 min | 124 (18) | −3.62 (2.73) | −1.33 |
| NO | no news | 1,059 (80) | +1.18 (1.10) | 1.08 |
| YES | any age | 84 (≈15) | +5 to +9 | ≤ 1.45 |
| NO, star (30+ min) Out | any | 89 (12) | −3.45 (3.04) | −1.13 |
| NO, age ≥ 20 min, **archive had not seen it** | — | **11 (5)** | **−26.64 (11.06)** | **−2.41** |
| NO, age ≥ 20 min, archive had seen it | — | 194 (28) | +0.46 (2.45) | 0.19 |

**Read.**
- News inside the Kalshi repricing lag (0–20 min) is not a measurable loss: −3.7 pp, z −0.7.
- News already absorbed into the quote is priced, as CLA-114, CLA-653 and CLA-708 found.
- YES floors gain when a teammate sits. That is a windfall, not a selector (z ≤ 1.45, about 15 games), and it agrees with CLA-602's finding that steam and news are null on YES floors. *PROT legs could not be tested: none of the 1,892 timed legs is a *PROT ticker, because *PROT legs start Dec 21 and Dec 25–26 have no clock.
- **The only bad cell is "public but unseen".** All 11 legs are Dec 16–23 (`out_a4_walkforward_blind_news.json`: no first-half instances).
  - Example: SAS Wembanyama and Vassell Out about 250 minutes before placement, while the archive was 22 h stale. Two SAS NO ceilings missed.
  - Example: LAC Garland Out about 100 minutes before placement. One of three LAC NO ceilings missed.
  - The mechanism is coherent: usage moves to teammates, and CLA-602 found big-out teammates' NO ceilings under-priced (shadow, walk-forward t 1.0).
  - But with 11 legs on 2 dates there is no forward test. The binomial P(≥ 4 misses | 11 legs, 9.7% miss rate) is 0.016 before multiplicity.
  - **Verdict: shadow lead S767-1, no rule.**

### 1.4 When news arrives (Test B)

The base is 161 Out events for 20+ minute players, joined to a scheduled game (Nov 25 – Dec 26, about 408 team-games).

| Window before tip | Share of events | Events per team-game | Hazard per team-game per hour |
|---|---:|---:|---:|
| 0–30 min | 1.9% | 0.007 | 0.014 |
| 30–60 | 10.5% | 0.042 | 0.084 |
| 60–90 | 13.1% | 0.051 | 0.102 |
| 90–120 | 6.8% | 0.027 | 0.054 |
| 120–180 | 2.5% | 0.010 | 0.010 |
| 180–360 | 6.2% | 0.025 | 0.008 |
| 360–720 | 17.4% | 0.068 | 0.011 |

- The median event is stamped 417 minutes before tip (p10 58, p25 90).
- Our archive saw events a median **68 minutes** after the ESPN stamp (p90 319). That is far too slow to audit a placement, which is why the placer's own fetch time must go on the receipt.

**Staleness arithmetic for one leg's own team.**
- A 60-minute-old check inside T−120..T−30 misses a 20+ minute Out with probability about 8%. Outside that window the figure is about 1%.
- The measured cost per missed event on a NO ceiling is −3.5 to −4 pp in the priced cells, and up to −27 pp in the unseen cell.
- So a 60-minute check in the hot window costs about 0.3–2.1 pp per NO ceiling. A 10-minute check costs 0.05–0.4 pp.
- 51% of placed pregame legs were placed inside T−150..T−30, the hot window.

### 1.5 Does a lead-dependent freshness rule separate outcomes? (`out_a5_lead_dependent_freshness.json`)

The rule: check age limit 5 min if lead ≤ 30, 10 min if lead ≤ 150, else 60 min. Archive snapshot age serves as the proxy for check age.

| Class | n (games) | Hit − ask, pp (game SE) |
|---|---|---:|
| FRESH | 514 (49) | −1.13 (1.70) |
| STALE | 1,378 (88) | +1.12 (0.85) |
| Flat rule: archive ≤ 60 min | 1,588 (81) | +0.78 (0.88) |
| Flat rule: archive > 60 min | 304 (31) | −0.87 (1.81) |

**There is no hit-rate case for a freshness veto.** 73% of legs would be "STALE" on the archive proxy, which says more about the archive (about 30–60 minute polling with 20-hour gaps) than about the placer. The proxy cannot reconstruct what the placer saw: on Dec 1, all 36 legs show an archive age of 1,336 minutes, yet their receipts record a live ESPN fetch at 15:40:47 PT, 3 s before placement.

**Conclusion.** The freshness rule is an **audit and process control**. It makes `NO_RECORD` impossible and lets the post-mortem time a scratch. It is not a selector.

---

## 2. CLA-736's placebo bar on the live/sharp gates (Test C1, `out_c1_live_gate_placebo.json`)

**Method.**
- Unique placed legs, Dec 8–23, from `placed_gate_out.jsonl`, with S = Σ(ask − y) = excess misses.
- **Analytic random-subset placebo:** for a subset of size k drawn without replacement from N legs, E[S] = kμ and Var[S] = kσ²(N−k)/(N−1). The placebo z is (S − kμ)/√Var. This is the closed form of CLA-736's 2,000-draw placebo.
- Date-clustered and game-clustered z of mean(ask − y) against 0.
- Efficiency = mean ask ÷ mean hit.
- Halves: H1 Dec 8–17, H2 Dec 18–23.

### 2.1 On legs legal today (clean; N = 2,088, base ask − hit −0.07 pp)

| Gate | n | Games | Dates | Hit | Ask | S | z_placebo | z_game | z_date | Efficiency | H1 / H2 ask − hit, pp (n) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **In-play at submit** | 115 | 16 | 5 | 84.35 | 90.72 | +7.33 | **2.32** | 2.28 | 2.30 | **1.076** | +2.7 (6) / +6.6 (109) |
| **Paid ≥ 3c over the two-sided mid** | 108 | 28 | 7 | 85.19 | 91.16 | +6.45 | **2.11** | 1.77 | 1.80 | **1.070** | +4.7 (26) / +6.4 (82) |
| Steam down ≥ 2c (60 min) | 40 | 30 | 8 | 85.00 | 85.60 | +0.24 | 0.14 | 0.11 | 0.10 | 1.007 | +0.4 / +0.9 |
| Steam up ≥ 2c | 51 | 26 | 9 | 94.12 | 88.02 | −3.11 | −1.42 | −1.96 | −1.48 | 0.935 | −2.1 / −9.1 |
| Quote age > 90 min | 455 | 79 | 8 | 89.67 | 87.80 | −8.51 | −1.42 | −1.37 | −0.98 | 0.979 | −2.9 / +0.5 |
| Width > 5c | 11 | 6 | 3 | 90.91 | 88.18 | −0.30 | −0.29 | — | — | 0.970 | — |
| No tracker quote at placement | 903 | 98 | 10 | 89.70 | 89.75 | +0.48 | 0.16 | 0.05 | 0.11 | 1.001 | +0.1 / +0.0 |
| Injury not evaluated (CLA-715 hold) | 709 | 84 | 9 | 88.15 | 87.95 | −1.41 | −0.14 | −0.13 | −0.18 | 0.998 | −0.7 / +0.6 |
| Model snapshot stale | 264 | 45 | 5 | 85.98 | 85.26 | −1.92 | −0.37 | — | −0.30 | 0.992 | — |

(One-sided books with a bid under 30c do not occur among quoted legs in this window.)

### 2.2 On all placed legs (N = 3,314, base ask − hit +1.09 pp)

| Gate | Clean-set result | All-legs result |
|---|---|---|
| Steam down | null (S +0.24) | S +5.44, z_placebo 1.82, z_date 2.29 |
| Injury not evaluated | null (z_placebo −0.14) | z_date 2.70 |
| No tracker quote | null (z_placebo 0.16) | z_date 3.54 |

In every case the all-legs excess comes from legs the standing rules already block: *PROT YES under 96c, unprotected YES props, NCAAB. That is the same lesson as CLA-736 §6: rank a gate only after removing the standing-rule legs.

**Read.**
- Two live gates carry signal on legal legs, and both are known process rules:
  - **in-play on a pregame ticket** (CLA-641, CLA-715, CLA-745: fail-closed start check);
  - **an ask 3c or more over the current two-sided mid** (CLA-664, CLA-685, CLA-688: price and floor on the current tight mid).
- Neither reaches the CLA-736 promotion bar (z_placebo ≥ 3 and z_date ≥ 3 on ≥ 8 dates). They stay process gates for Blaine to approve, not statistical vetoes.
- **Steam is null on legal legs, in both directions** (the up-steam legs beat their ask). This agrees with CLA-645, CLA-689 and CLA-718: steam is absorbed by the current mid. Re-quote, never shift.
- **A missing injury evaluation costs nothing on legal legs** (−0.14). This confirms CLA-736 §5.2 on a different panel.

---

## 3. Live state and the short-ticket shortfall (Test D1, `out_d1_top15_ticket_misses.json`)

I rebuilt the 15 highest ask-product held tickets: all legs present, none void, ask present on every leg. 12 of them match CLA-736's list on date and length. Mine drops three Dec 26 tickets and adds Dec 25 15-leg, Dec 16 33-leg and Dec 25 17-leg tickets.

| Missed-leg class | Missed legs | Tickets | Live flag on those legs |
|---|---:|---:|---|
| *PROT YES 88–90c (Dec 25) | 6 | 5 | unknowable: date-only placement clock |
| Unprotected YES prop (Dec 1–2) | 4 | 3 | in-play 0; mid unknown (no tracker quote) |
| NCAAB (Dec 2, 3, 9) | 3 | 3 | in-play 0; +2c over mid |
| Clean: NBA/NHL NO ceilings and NBA game-line NOs (Dec 11, 16, 23) | 10 | 4 | in-play 0; −1 to +2c over mid |

- 1 ticket won and 14 missed.
- **10 of the 14 missed only on legs that today's standing rules ban.** The other 4 are long tickets (14, 19, 20 and 33 legs) with clean misses.
- No missed leg with a clock was in-play or paid 3c or more over the mid.
- Removing a banned leg changes the ticket (fewer legs, different RFQ price), so I claim no counterfactual wins.

**Conclusion.** Live state (in-play, steam, quote age) is not what sank the short tickets. The standing-rule classes and the CLA-311 small-ticket price explain them.

---

## 4. Brier and calibration on the timed NBA panel

| Split | n | Games | Hit | Ask | Brier (ask) | Misses / expected |
|---|---:|---:|---:|---:|---:|---|
| H1 Dec 1–12 | 975 | 44 | 85.64 | 85.33 | 0.1148 | 140 / 143.0 |
| H2 Dec 16–23 | 917 | 50 | 90.95 | 90.22 | 0.0797 | 83 / 89.7 |
| Ask under 85c | 363 | 56 | 73.83 | 75.25 | 0.1887 | 95 / 89.8 |
| Ask 85–89c | 584 | 77 | 89.90 | 87.33 | 0.0910 | 59 / 74.0 |
| Ask 90–95c | 838 | 88 | 92.00 | 92.08 | 0.0733 | 67 / 66.4 |
| Ask 96–99c | 107 | 21 | 98.13 | 97.73 | 0.0180 | 2 / 2.4 |

- Timed NBA pregame legs are calibrated to the ask in both halves.
- The 85–89c band beats its ask here (+2.6 pp). Together with CLA-736 §6, this says the "85–90c leak" in `MISS_PATTERNS.md` is not present before the seal.
- No live or news feature tested here improves on the ask's Brier score, so none is proposed as a probability input.

---

## 5. Audit defect: missing placement clock on Dec 25–26

| Slate | Sport | Graded rows | `placed` |
|---|---|---:|---|
| Dec 25 | NBA | 612 | date only (`2026-12-25`) |
| Dec 25 | NFL | 231 | date only |
| Dec 25 | NCAAF | 10 | null |
| Dec 26 | NBA | 1,471 | null |
| Dec 26 | NFL | 211 | null |
| Dec 26 | NHL | 109 | null |
| Dec 26 | NCAAF | 9 | null |

- **Cause, as far as I can tell.** `pm_kalshi.py:305` picks `ts_pt, placed_at, placed_pt, ts_rfq, fill_pt, fill_ts_utc, fill_time_utc, executed_ts, created_time, date` from top-level source keys.
  - The Dec 26 receipt has `placed: true` (a boolean), `logged_at_pt: "2026-12-26T16:50:36-08:00"`, `order.created_time: "2026-12-27T00:39:19Z"` (nested) and `fills[].created_time` (nested).
  - None of these is a top-level key the lookup reads, so `placed` comes out null. The Dec 25 rows fall through to `date`.
  - I read one receipt. That the other Dec 25–26 sources look the same is inferred from the 100% null and date-only rate.
- **Effect.**
  - In-play status, injury freshness, quote age and steam cannot be audited for the two biggest slates of the month.
  - CLA-745 already found that the D26LATE waves were all in-game. This defect hides that kind of failure from the post-mortem.
  - `legs[].game_time_pt` on the receipt is a bare wall-clock string ("5:00 PM PT") with no date or zone, so it cannot be a trusted start either.
- **Fix (spec for the loss-autopsy lane, not done by me).** Read `order.created_time`, then `fills[0].created_time`, then `logged_at_pt`, in that order, before `date`. Mark the result `placed_source` and keep the receipt's `start_utc` alongside it.

---

## 6. Integration spec: as-of live block `cla767.asof_live.v1`

This is the gate order at submit time for every Kalshi parlay leg, and for Dabble slip legs where marked. **Shadow only.** Every row is written with `action = "NONE"` until Blaine approves a change. G0 and G1 restate existing standing rules and earlier findings. G3 adds this pass's thresholds.

| Gate | Input and clock | Rule | Outcome |
|---|---|---|---|
| G0 standing rules | ticker, series, sport | Core 6 sports only; no NCAAB legs; *PROT mandatory on every YES player prop; *PROT YES ask ≥ 0.96; Protected Picks on for the ticket | BLOCK (already standing) |
| G1 clock | `submit_utc` = order `created_time`; `start_utc` = min(ESPN start, Odds API `commence_time`) (CLA-700) | Start unknown → BLOCK (fail-closed, CLA-745). `submit_utc ≥ start_utc` on a pregame ticket → BLOCK. Lead < 0 on a live ticket: block the first 20 min of play (CLA-745 −9.9 pp) | BLOCK |
| G2 quote | Kalshi orderbook fetched ≤ 60 s before submit | `mid = (bid + ask)/2` needs bid > 0 and width ≤ 8c. `ask − mid ≥ 0.03` → REQUOTE (this pass: −6.0 pp, z 2.1). `p_leg = mid`, except *PROT 96c+ keeps the ask anchor (CLA-741) | REQUOTE |
| G3 injury/news freshness | Placer's own ESPN (or official NBA PDF) fetch: `injury_fetched_utc` | `age = submit − fetched`. Limit 5 min if lead ≤ 30; 10 min if 30 < lead ≤ 150; 60 min otherwise. Age over the limit → REFETCH, then re-run G2. NHL: same, with a `goalie_check`. MLB (2027): `officials_check` | REFETCH (process) |
| G3b news lag | Latest 20+ min teammate Out stamp `d` from the fetch | `submit − d < 20 min` and the leg is a NO ceiling on that team → HOLD until 20 min have passed or the mid has moved ≥ 2c, then REQUOTE. YES floors: INFO only | HOLD (shadow) |
| G3c S767-1 shadow | Same fetch plus the feed's own capture log | NO ceiling on a team with a 20+ min Out stamped ≥ 20 min before submit that the feed had not captured → write `S767_1 = true`. No action | INFO |
| G4 book steam | The Odds API, two polls ≥ 5 min apart; age = now − fetch (the `last_update` field is the poll time, not the book's move time) | Devigged book move against the leg ≥ 2c with the Kalshi mid unmoved → REQUOTE. Never shift p. Steam is null on legal legs both ways (§2.1) | REQUOTE |
| G5 boosters | Extreme tail-total or spread NO boosters | Same G1–G2 and G4 (no player inputs). Price at the current two-sided mid; the book move is absorbed (CLA-643). No BUM or umpire input (CLA-710) | as G2/G4 |
| G6 replacement | Any leg failing G0–G3b | Replace with the next eligible leg by current mid. If the safer ceiling rung of the same player is at its cap, **switch player; never tighten the rung**. Dabble: refill to **exactly 16**, then re-run G3 on the replacement | — |

### 6.1 Receipt fields (extends CLA-736 §7.3; placer change, needs Blaine's approval)

```json
{
  "placed_utc": "order.created_time (ISO, Z)",
  "placed_source": "order.created_time | fills[0].created_time | logged_at_pt",
  "start_check": {"espn_start_utc": "...", "odds_api_commence_utc": "...", "trusted_start_utc": "...", "lead_min": 0},
  "legs[]": {
    "quote_check": {"ask": 0.0, "bid": 0.0, "mid": 0.0, "width_c": 0, "quote_utc": "..."},
    "injury_check": {"source": "espn_injuries|nba_official_pdf", "fetched_utc": "...", "content_sha1": "...",
                     "player_status": "NL|Q|DTD|Out", "teammates_out_20min": [{"name": "...", "stamp_utc": "..."}],
                     "age_min_at_submit": 0, "limit_min": 10},
    "news_lag": {"latest_teammate_out_stamp_utc": "...", "min_before_submit": 0},
    "book_check": {"source": "odds_api", "poll_utc": ["...", "..."], "devig_p": [0.0, 0.0], "move_c": 0.0},
    "goalie_check": "NHL only",
    "officials_check": "MLB only, from 2027 opening day"
  }
}
```

No secret or key value goes on a receipt. `content_sha1` is a hash of the fetched injury payload. It proves which edition was read without storing the edition.

### 6.2 Shadow row `cla767.asof_live.v1` (one per leg per build or submit)

| Field | Definition |
|---|---|
| `leg_key` | `ticker|side` |
| `sport`, `side`, `is_prot`, `is_player` | from the ticker |
| `submit_utc`, `start_utc`, `lead_min` | G1 |
| `g1` | `PASS`, `BLOCK_START_UNKNOWN`, `BLOCK_IN_PLAY`, `BLOCK_FIRST20_LIVE` |
| `ask`, `bid`, `mid`, `width_c`, `over_mid_c` | G2 (`over_mid_c = round(100·(ask − mid))`) |
| `g2` | `PASS`, `REQUOTE_OVER_MID`, `NO_TWO_SIDED` |
| `inj_age_min`, `inj_limit_min`, `g3` | `FRESH`, `REFETCH`, `NO_RECORD` |
| `tm_out_lag_min`, `g3b` | minutes since the latest 20+ min teammate Out stamp; `PASS`, `HOLD_NEWS_LAG`, `INFO_YES` |
| `s767_1` | bool (G3c) |
| `book_move_c`, `g4` | `PASS`, `REQUOTE_BOOK_MOVE`, `NOT_EVALUATED` (fewer than 2 polls) |
| `p_leg` | current mid; ask for *PROT 96c+ |
| `action` | always `"NONE"` in shadow |
| `y` | filled after grading, in a separate file joined by `leg_key` (never written at build time) |

---

## 7. Prototype logic (unexecuted Python sketch; the jq programs in the README are the reference)

```python
HOT = [(30, 5), (150, 10), (10**9, 60)]           # (max lead_min, limit_min)

def inj_limit(lead_min):
    for max_lead, lim in HOT:
        if lead_min <= max_lead:
            return lim

def asof_live(leg, now, start, quote, inj, book):
    r = {"leg_key": leg.key, "action": "NONE"}
    if start is None:
        r["g1"] = "BLOCK_START_UNKNOWN"; return r
    lead = (start - now) / 60
    r["lead_min"] = lead
    if lead < 0 and leg.ticket_mode == "pregame":
        r["g1"] = "BLOCK_IN_PLAY"; return r
    if lead < 0 and -lead < 20:
        r["g1"] = "BLOCK_FIRST20_LIVE"; return r
    r["g1"] = "PASS"
    if quote.bid and quote.bid > 0 and quote.ask - quote.bid <= 0.08:
        mid = (quote.ask + quote.bid) / 2
        r["over_mid_c"] = round(100 * (quote.ask - mid))
        r["g2"] = "REQUOTE_OVER_MID" if quote.ask - mid >= 0.03 else "PASS"
        r["p_leg"] = quote.ask if (leg.is_prot and quote.ask >= 0.96) else mid
    else:
        r["g2"] = "NO_TWO_SIDED"
    if leg.is_player:
        if inj is None:
            r["g3"] = "NO_RECORD"
        else:
            age = (now - inj.fetched) / 60
            r["inj_age_min"], r["inj_limit_min"] = age, inj_limit(lead)
            r["g3"] = "FRESH" if age <= inj_limit(lead) else "REFETCH"
            outs = [o for o in inj.teammates_out_20min if o.stamp <= now]
            if outs:
                lag = (now - max(o.stamp for o in outs)) / 60
                r["tm_out_lag_min"] = lag
                if leg.side == "no" and lag < 20:
                    r["g3b"] = "HOLD_NEWS_LAG"
                elif leg.side == "yes":
                    r["g3b"] = "INFO_YES"
                else:
                    r["g3b"] = "PASS"
                r["s767_1"] = leg.side == "no" and any(
                    (now - o.stamp) >= 1200 and o.feed_seen > now for o in outs)
    if book and len(book.polls) >= 2 and book.polls[-1].t - book.polls[0].t >= 300:
        mv = 100 * (book.polls[-1].p - book.polls[0].p) * (1 if leg.side == "yes" else -1)
        r["book_move_c"] = mv
        r["g4"] = "REQUOTE_BOOK_MOVE" if (mv <= -2 and abs(quote.mid_move_c) < 1) else "PASS"
    else:
        r["g4"] = "NOT_EVALUATED"
    return r
```

---

## 8. Promotion criteria (pre-registered)

1. **G3 freshness and the receipt fields** are process controls, not accuracy rules.
   - Acceptance: `NO_RECORD` under 5% of player legs, and `placed_source` filled on 100% of fills, within one week of the receipt change.
   - Any receipt whose `injury_check.fetched_utc` is later than `placed_utc` is a red audit flag.
   - News stamped after placement is **not** a red flag (§1.2).
2. **S767-1 (unseen-news NO ceiling).**
   - Becomes a candidate veto only with: ≥ 60 flagged legs on ≥ 10 dates after the seal is lifted; hit − current mid ≤ −5 pp with game-clustered z ≤ −3; the same sign in both halves; and z_placebo ≥ 3 against random NO-ceiling subsets.
   - Retire it if it is at or above −2 pp after 60 legs, or if not met by 2027-02-28.
3. **G3b news-lag HOLD.** It stays shadow unless the 0–20 minute NO cell reaches ≥ 80 legs with hit − mid ≤ −4 pp and z ≤ −3. Today: 24 legs, −3.7 pp, z −0.7.
4. **G2 over-mid REQUOTE and the G1 in-play BLOCK** are already recommended process gates. This pass adds placebo z 2.11 / 2.32 and efficiency 1.07 / 1.08 on legal legs. Promoting them as statistical vetoes needs z_placebo ≥ 3 and z_date ≥ 3 on ≥ 8 dates in an untouched forward window. Every run counts in the multiple-testing ledger, and Blaine must say yes.
5. **YES-floor teammate-out boost.** Ranking INFO only. Its accuracy has to be measured on *PROT YES legs at 96c+, since CLA-708 found the opposite sign on *PROT contracts (−3.9 pp). There is no stake or probability boost.
6. **BUM.** Unchanged (CLA-710 §7, CLA-736 §7.4): only 2027 live rows with a posting clock can test it; retire 2027-11-15.

---

## 9. Impact on the brief's priority list

| Area | Finding | Change |
|---|---|---|
| Protected star floors (*PROT YES) | 6 of 23 short-ticket misses are *PROT YES 88–90c on Dec 25, which the 96c rule bans. None of the 1,892 timed legs is *PROT (clock missing Dec 25–26), so news timing on *PROT is untested | Enforce the 96c rule. Fix the clock (§5) so the next post-mortem can time *PROT legs |
| Right-tail breakouts / YES floors | Teammate-out YES floors 18/18 after placement, +5 to +9 pp at any age (n 84, z ≤ 1.45) | Ranking INFO only |
| NO ceilings | Priced news is neutral. News inside the 0–20 min repricing lag −3.7 pp (null). Public-but-unseen news −26.6 pp (11 legs, shadow S767-1). Rung rule unchanged: switch player, never tighten | G3b shadow HOLD, S767-1 shadow |
| Extreme tail-total/spread boosters | No player-news channel. Steam null on legal legs; book moves absorbed | G2/G4 re-quote only |
| Dabble 16-leg | Freshness does not move hit rates; replace failing legs by current mid | Refill to exactly 16; re-run G3 on replacements |
| Combo multiplier efficiency | Shortfall is in rules-banned classes and short tickets, not live state. In-play and over-mid legs cut efficiency by about 7% per leg | Keep the G1/G2 process gates |
| Pre-bet / post-mortem auditing | Placement clock missing on 2,653 Dec 25–26 rows; injury check missing Dec 9–26; archive lag median 68 min | Receipt spec §6.1; ledger lookup fix §5 |

---

## 10. Maya red-team

- **Archive is not the placer's check.** All "stale" and "unseen" classes use our archive's capture time as a proxy. The Dec 1 receipts prove the placer fetched ESPN live while the archive was 22 h stale. S767-1 is therefore "news our archive missed". That stands in for what a placer with the same feeder would have missed; it is not a measurement of what the placer saw.
- **Small n.** S767-1 has 11 legs, 5 games and 2 dates, and the SAS pair is one event. G3b has 24 legs. Treat every news cell as descriptive.
- **Ask, not mid, in §1.** `legs_all` has no bid, so §1 compares with the ask paid. At 85c+ the ask is about 1c over the mid. §2 has the mid and uses it.
- **Selection.** Legs placed after teammate news were chosen with that news on the screen (or not). The YES windfall may be selection by the builder, not a market error. That is why it is INFO only.
- **Minutes threshold.** "20+ minutes" is the max of forecast and tracker minutes over the prior week (CLA-689). Players returning from long absences may be under-counted.
- **NBA only for news.** NHL goalie timing, NFL inactives and NCAAF were not joined. NCAAB is excluded from live tickets anyway.
- **Placebo is analytic.** The closed-form variance equals the random-subset placebo's variance. It assumes the subset is a simple random sample, so it ignores clustering. The date and game z columns cover that.
- **Top-15 rebuild.** It differs from CLA-736's list by 3 tickets, because my "complete ticket" test drops three Dec 26 tickets. Conclusions are counts of miss classes and do not depend on the exact list.
- **Multiplicity.** About 72 tests this pass: A1 14, A2 13, A3 14, A4 8, A5 6, B 1, C1 20 (10 gates × 2 sets), D1 1. Bonferroni needs |z| ≥ 3.4. Nothing clears it. The largest |z| is −2.41 (S767-1, game-clustered), plus the existing process gates at 2.3.
- **Scope.** NBA, NHL, NFL, NCAAF and NCAAB (the last only as an excluded class) and MLB (via BUM status). No soccer, tennis or UFC.

## 11. Multiple-testing ledger entry

`CLA-767, family live/sharp × CLA-736 follow-through (news-after-placement, news age, archive freshness, lead-dependent freshness rule, placebo-floored live gates, short-ticket live attribution), tests ~72, max |z| 2.41 (S767-1 unseen-news NO ceilings, 11 legs, shadow), live gates on legal legs: in-play z_placebo 2.32, over-mid 2.11 (existing process gates), steam/quote-age/injury-not-evaluated null, verdict NULL for new rules, promoted 0. Defects: ledger placement clock missing Dec 25–26 (2,653 rows; pm_kalshi.py:305 lookup misses order.created_time/logged_at_pt).`

## 12. Still owed

1. Blaine to approve or reject the receipt spec (§6.1) and the G1/G2 process gates. Both are placer changes.
2. Loss-autopsy lane: placement clock lookup fix (§5), then re-run CLA-736 §5 and this report's §1 on Dec 25–26 legs, including *PROT.
3. Join the NHL goalie confirmation and NFL inactives to the placement clock (same panel design as `a767_panel.jsonl`).
4. Forward-log S767-1 and G3b from the first slate after the seal is lifted. Do not reuse Dec 16–23.
