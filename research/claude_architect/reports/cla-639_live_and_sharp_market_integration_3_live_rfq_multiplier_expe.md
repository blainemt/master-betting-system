# CLA-639: Live and sharp-market integration — 3. Live RFQ multiplier experiments (GB-145 §3)

- **Author:** Claude (Chief Quant & Pre-Live Auditor), 2026-12-28, 06:04–06:25 AM PT. Research, specification and shadow prototype only.
- **Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB. No soccer, tennis, UFC or other sport is used anywhere. The two EPL legs in the GB-145 RFQ file were left out of every calculation here.
- **Builds on:** CLA-076 (same-second RFQ control), CLA-175/176/177 (walk-forward), CLA-265 (prototype), CLA-360 (leg rules), CLA-454/485 (post-mortem, knee), CLA-546/582 (cross-sport, knee curve), CLA-470 (mid efficiency, empty-book anchor), CLA-090/113 (steam), CLA-114 (injury latency), CLA-182/209/272/300/370 (source status, ESPN tiers), CLA-124 (live state).
- **Labels:** **[M]** measured in this run; **[V]** read from a repo file or an earlier report; **[H]** a design choice of mine; **[U]** not verified.
- **What ran:** Python 3 (stdlib plus numpy) on JSONL extracts and the `data/real_bets/2026-12-2[678]_*.json` placement records. That's ten analysis scripts, one shadow-gate module and 23 unit tests, all executed and all passing. No SQLite database or `-wal`/`-shm` file was opened. No production file was edited, and no API, RFQ, order or git-state command was run. Two commands were refused by the permission layer and not retried: a `git log` on the placer, and a shell loop. Nothing in the analysis depends on them.

## Executive summary

1. **RFQ makers price the Kalshi asks shown on screen, not sharp books or news.** The best maker quotes about 1.002 × the product of the leg asks read in the same second [V CLA-076]. That credit didn't change once base games went live (independent add-ons: median ln-ratio +0.0022 before tip, +0.0020 after) [M]. So when the displayed ask is stale after a book steam or an injury, the maker hands that staleness to us. Kalshi lags ESPN news by 10–20 minutes [V CLA-114]. **Any steam or news gate has to run on our side, before the RFQ goes out.**
2. **Timing matters through quote width, not through the maker's markup.** On 223 real fills, hours-to-first-start adds nothing to the knee fill curve. Walk-forward MAE gets worse (z +0.89). An in-play share term is t 4.1 in-sample, but it falls to t 2.3 under a jackknife, the within-date contrast is +0.15 ± 0.21, and walk-forward it is null (z −0.44) [M]. Width, on the other hand, swings a lot with the clock. NBA/NHL legs at 85–99c are 5c+ wide 2.6–3.4% of the time between T−4h and T−1h, but 9.8% at T−8h, 26.5% at T−12h and 5.9% inside T−10 min [M].
3. **The 4:32 AM PT Dec 28 wave (D28_OPEN) shows the cost.** It went out 6.6 h before the first start, with 64% of legs 5c+ wide. The small rungs "beat posted" (fill ÷ posted 1.04–1.10), but that was a mirage. At the mid, the wave returned **$0.06 per $1** before fees (stake-weighted), against $0.24 on Dec 27 and $0.56 on Dec 26 [M]. The maker charged the full spread on about 100 legs: a hidden 2.6–2.7% per leg, against 1.2–2.0% on Dec 27.
4. **Kalshi moves before and after placement are not a leg veto.** On 2,227 placed NBA/NHL pre-tip legs, the mid at placement and the last pre-game mid have the same Brier (0.10745 vs 0.10747). Only 0.3–1.1% of legs moved 3c+ against us before tip. Drift since the first quote is null (≤ −3c: −2.1 pp, SE 2.8). An up-tick on the last change shows +1.9 pp in-sample (SE 0.5), but it is null walk-forward on Brier (−0.5e-4, day SE 1.7e-4) [M]. One caveat: the tracker stops quoting a player within about 15 minutes of an Out stamp [V CLA-114], so news shocks are under-represented here.
5. **The placer has four staleness gaps** [V, code]:
   - It reads markets once (`fast_parlay_placer.py:908`).
   - It never re-reads leg asks between the build and the quote accept (`:760–836`).
   - Its only quote check is `quote ≥ target × 0.5` (`:805`).
   - Its standing rules don't exclude legs whose game has started (`:342–382`).

   `prewarm_pool.py` adds two more: it keeps using a stale game-odds cache when a refresh fails (`:589–598`), and it accepts prop caches up to 720 minutes old, including caches from `/tmp/dab_v2_test` (`:577, :583`).
6. **Deliverable: shadow gate `cla639.rfq_live_gate.v1`.** It has leg verdicts (PASS / FLAG / REQUOTE / SWAP / BLOCK), ticket verdicts (ACCEPT_OK / WARN / TRIM / DEFER / REFUSE), a timing window, a re-read-before-accept check, a mid-efficiency DEFER, KNEE/DOMINATED_RUNG checks and a Dabble 16-leg check. Replayed on the 67 priced Dec 26–28 tickets ($275.52 staked), it would have refused all 67. The main reasons were *PROT YES under 96c (2,102 ticket-legs), player NO ceilings (596), 5c+ spreads, 5 dominated rungs and 6 quotes under the placer's own 0.5 floor [M]. Nothing is promoted.
7. **Governance flag for Blaine** [M]: 18 tickets ($63.88) carry placement stamps after the 12:36 PM PT Dec 27 research-only override. That's 13 between 1:39 and 2:45 PM on Dec 27, and 5 at 4:32 AM on Dec 28. One of them (D28_OPEN_500X) was accepted at 158.7x, below its own 250x floor. The D27_NBA_NO90 tickets hold 29–57 player NO legs each, against the standing order. I can't tell from disk whether these were authorized.

---

## 1. Scope, data and safety

| Source | Rows | Use |
|---|---:|---|
| `CLA-582_scripts/fx.jsonl` | 223 priced fills, Dec 1–26 | Fill markup `lm = ln(price / Π ask)` vs knee, live share, timing [V build, M analysis] |
| `CLA-461_scripts/tl3.jsonl` | 18,336 graded ticket-legs | Phase (`pre`/`live`/`tipping`/`unknown`) and minutes to tip per leg, joined to fills on the combo ticker's middle segment (223/223 joined) [M] |
| `CLA-209_scripts/pf.jsonl` | 2,889 unique placed legs, Dec 1–26 | Tracker row in force at placement: side mid, first mid, last change kind and age, minutes to tip, last pre-game mid, result [V build] |
| `CLA-265_scripts/stage_a_rfq_obs.jsonl` | 40 RFQs, 206 quotes, Dec 26 17:06–17:19 PT | Maker ratio to the same-second ask product, before and after base games went live [V build] |
| `CLA-182_scripts/q.jsonl` | 220,855 tracker quote rows, Dec 3–25 | Width by horizon [V build] |
| `data/real_bets/2026-12-2[678]_*.json` | 70 records, 67 priced tickets, 4,214 ticket-legs | Placement-time fields only: asks, bids, start, phase, model and sharp timestamps, chosen quote, fills. **No settlement field read**; Dec 27+ results stay sealed [M] |
| `research/live_snipe/fast_parlay_placer.py` (1,116 lines), `prewarm_pool.py` (1,290 lines) | — | Code facts, line numbers as of 06:10 PT Dec 28 [V] |

**Leakage control.** Fill-curve walk-forward fits on Dec 1–16 and scores Dec 17–26. The up-tick test refits on strictly earlier dates for each test date. Leg tests use the tracker row at or before placement. Post-placement moves (placement → last pre-game mid) are labelled hindsight; they are used only to size the value of re-quoting, never as a decision feature. Dec 27–28 records are used for **prices and timestamps only**. CLA-485 had already used Dec 27 fills as a pricing holdout, so the Dec 27 pricing rows here are a second look, and the ledger records them as such.

**Not on disk.** There is no Odds API intraday prop path for any placed leg (CLA-114: the archive has featured lines every 30–60 min and props only at the close). There is no RFQ quote log beyond GB-145's one evening. Graded in-play RFQ fills: 33 tickets with any live leg. There are no maker IDs on 199 of 223 fills [V CLA-582]. MLB, NFL and NCAAF have no placed-leg tracker rows (the tracker logs NBA, NHL and NCAAB only [V CLA-272]).

---

## 2. Already known (do not re-derive) [V]

| Fact | Source |
|---|---|
| Best maker prices independent add-ons at the same-second ask product × ~1.002; full credit only below ~20x posted | CLA-076, CLA-175/177 |
| Fill ÷ posted: 0.96 under 20x, 0.69 at 20–300x, 0.48 at 300–3,000x, 0.12 above; payout plateau ~816x net; knee `max(0, ln F − ln 300)` holds forward | CLA-454, CLA-485, CLA-582 |
| The leg probability is the tight mid; bid < 30c → use the ask; 5c+ wide legs run −7.0 pp vs ask | CLA-265, CLA-470, CLA-461 |
| *PROT YES under 96c under-hits by 5–9 pp; 96c+ went 93 of 93; switch player, never a tighter rung | CLA-360, CLA-454, CLA-306 |
| Book open→close moves pass through about 1:1; re-priced at the close the legs are calibrated | CLA-113, CLA-607 |
| Kalshi teammate prop mids move fully 10–20 min after an ESPN Out stamp; our archive sees the item a median 21 min after the stamp | CLA-114 |
| ESPN tier at T−60 (snapshot ≤ 180 min): Out/Doubtful → void 15/16; fresh Questionable → 9/20 | CLA-300, CLA-370 |
| After-tip legs with no live label: −3.5 pp vs ask; live legs are UNMODELED; stale-score tape trap | CLA-272, CLA-124 |
| Steam thresholds: FLAG 2 pp against, BLOCK 4 pp book or 5c Kalshi | CLA-090 |
| Same-game surcharge is an in-play effect (4 fills) | CLA-265 finding 6 |

---

## 3. Findings

### 3.1 Makers inherit the displayed ask, including at tip [M]

Ratios to the same-second product of leg asks, GB-145 Dec 26 (`p5_out.json`). The cut is 17:11:00 PT; three of four base games started about 17:10–17:15 [V CLA-076].

| RFQ class | Before tip: n, ref-maker median ln-ratio | After tip: n, ref-maker median ln-ratio |
|---|---|---|
| Base (4 *PROT YES legs) | 1, +0.0019 | 5: −0.0515, −0.0513, −0.0194, +0.0014, +0.0020 (in time order) |
| Independent add-on (NHL/NBA/NCAAF, other games) | 11, +0.0022 | 9, +0.0020 |
| Same-game add-on (DET@CHI) | 2, +0.038 | 6, +0.060 |

Reading:

- Independent credit is untouched by live state. The maker keeps pricing at the displayed asks.
- The base dipped to −5% for about 3 minutes after tip, then returned to +0.2%. The likeliest cause is the asks jumping at tip (Powell 94c → 99c [V GB-145 §3]) while the maker priced near its own fair value. So the *posted product* is an unstable control inside the first minutes of a game.
- In-play same-game legs cost about 6%, as CLA-265 found.

One evening and one base ticket, so all of this is descriptive.

**Implication.** Nothing in the RFQ price protects a leg from news the displayed ask hasn't absorbed yet. A maker that tracked sharp books would quote steamed legs away from the ask product; GB-145 never shows that. Steam and injury gates must act on leg selection before the RFQ, and on a re-read before accept.

### 3.2 Fill markup vs timing and live state (223 fills) [M]

`lm = ln(fill price / Π ask)`. OLS with date-clustered sandwich errors (D/(D−1)); `p1_out.json`, `p2_out.json`.

| Model | Term | b | SE | t | Walk-forward Dec 17–26 MAE (base 0.286) |
|---|---|---:|---:|---:|---|
| K0 | `lnF`, knee | 0.029, 0.534 | 0.021, 0.075 | 1.4, 7.1 | — |
| K1 | + live share | 0.696 | 0.171 | 4.07 | 0.281 (Δ −0.006, z −0.44; 4 of 7 days better) |
| K2 | + any live leg | 0.139 | 0.188 | 0.74 | 0.396 (worse, z +2.31) |
| K3 (186 timed) | + log(1 + h to first start) | 0.057 | 0.064 | 0.89 | 0.294 vs 0.271 (worse, z +0.89) |

- **Live share is fragile.** The leave-one-date-out jackknife SE is 0.303 (t 2.3), and dropping Dec 16 alone moves b to 0.41. Dec 16 has five all-live tickets with mean lm 1.70. Within-date live-minus-pregame residuals average +0.15 (SE 0.21, 6 dates). Only 8 of 130 training fills have a live leg. This is logged as **shadow lead S639-1, "in-play legs raise the maker markup"**, and it is not proven.
- **Time to start adds nothing to the markup.** Residuals by band: 0–1 h −0.07 (n 101), 1–3 h +0.01 (n 35), 3–6 h +0.06 (n 42), 6 h+ −0.02 (n 8).

**Forward check, Dec 27–28 placer records** (`p7_out.json`): the knee curve is re-centred on the Dec 26 records (offset −0.085, n 33). Mean residual is +0.013 at 10–20 min (n 16), −0.257 at 20–120 min (n 8) and +0.010 at 120 min+ (n 5). The ≤10 min band (+1.15, n 4) is four 1,000x rungs posted at 21,000–38,000x, so it reflects the plateau, not the timing. **There's no timing term in the maker's markup.**

### 3.3 Placed legs vs the Kalshi path (2,227 NBA/NHL pre-tip legs) [M]

Hit minus side mid at placement, in pp, with date-clustered SE (`p3_out.json`, `p4_out.json`).

| Cut | n | hit − mid | SE |
|---|---:|---:|---:|
| All | 2,227 | +0.64 | 0.57 |
| Drift since first quote ≤ −3c (against) | 165 | −2.13 | 2.84 |
| Flat (±1c) | 1,072 | +1.10 | 0.94 |
| Drift ≥ +3c (toward) | 152 | +1.26 | 3.55 |
| Last change down, ≤ 35 min before placement | 240 | −2.18 | 2.38 |
| Last change up (`px_up`) | 890 | +1.87 | 0.54 |
| Last change down (`px_dn`) | 938 | +0.10 | 0.62 |
| Mid ≥ 0.88, post-placement move ≥ 2c against (hindsight) | 20 | −5.93 | 8.43 |
| Placed after tip (all sports) | 199 | +0.40 | 2.42 |

- **Up-tick.** It is positive against "other" in each date third (+1.1, +1.6, +3.0 pp), and floors and ceilings both show up > down. But a walk-forward offset logit gains −0.5e-4 Brier over 1,541 test legs (day SE 1.7e-4; 6 of 9 days better). That is telemetry, not a boost.
- **Post-placement moves are rare and small.** The share of legs that moved 3c+ against before tip is 0.3% (placed 0–30 min out), 0.3% (30–90), 1.1% (90–240) and 0.8% (240+). Mean absolute moves are 0.04–0.82c. Brier of the placement mid is 0.10745, against 0.10747 for the last pre-game mid. **Re-quoting at tip adds nothing for tracker-visible moves.** The large news shocks (an Out) are missing from this panel because the tracker stops quoting those players. That gap is why the gate leans on the ESPN tier and book steam, not on the Kalshi path.
- **NCAAB** (excluded from live tickets) is noisy: all −1.5 (SE 2.2), last change down −3.5 (SE 1.9).

### 3.4 Input ages at RFQ time, Dec 26–28 (4,214 ticket-legs) [M]

From `p6_out.json`, placement-time fields only.

| Item | Value |
|---|---|
| Quote created → first fill | p10 / p50 / p90 = 8.2 / 12.3 / 16.6 s |
| Minutes from quote to the ticket's first start | p10 / p50 / p90 = 5.6 / 18.2 / 397.7 |
| Legs with `sharp_p` | 166 of 4,214 (3.9%), all game-level (spreads 66, derived team totals 82, totals 10, moneyline 8). **No prop leg carried a sharp price** |
| `sharp_age_min` | p50 0.0, p90 19.3, max 19.4. None over 20 |
| `sharp_p − ask` | p5 −4.6 pp, median +0.9 pp, p95 +3.6 pp; 26 legs had sharp 3+ pp under the ask |
| Model age at quote | p50 1.3 h, p90 8.3 h; 487 ticket-legs over 6 h (mostly D28_OPEN, median 8.3 h) |
| Injury label | "Not listed" 2,373, "Active" 158, none recorded 1,683. No Out, Doubtful or Questionable leg was placed |
| Legs 5c+ wide | 567. Legs after start: 1 (D26LATE_BIG_PROT_5, placed about 2 h after a start) |

**What this means for steam.** The Odds API reaches only about 4% of placed legs, and only through game lines. For *PROT YES player floors, which are the bulk of every ticket, there is no sharp price at RFQ time. So prop steam can't gate them today. They rely on the ESPN tier plus the Kalshi path. The 5M plan makes intraday prop polling affordable (§4.4).

### 3.5 Multiplier efficiency at the mid, and the clock [M]

EV per $1 at the mid, before fees = `fill_multiple × Π anchor`, where anchor = mid if bid ≥ 30c, else ask (`p8_out.json`, `mid_eff_d26_28.jsonl`).

| Group | n | EV per $1 at the mid | Fill ÷ posted | Π anchor ÷ Π ask |
|---|---:|---:|---:|---:|
| Dec 26 | 34 | $0.56 (stake-weighted) | — | — |
| Dec 27 | 28 | $0.24 | — | — |
| Dec 28 (D28_OPEN, T−6.6 h) | 5 | **$0.06** | 0.12–1.10 | 0.05–0.11 |
| Posted ≤ 300x | 36 | $0.59 (median) | 0.88 | 0.71 |
| 300–3,000x | 21 | $0.20 | 0.55 | 0.34 |
| 3,000x+ | 9 | $0.02 | 0.11 | 0.23 |

A posted multiple built from wide asks overstates the cost of the ticket. When the maker fills at or above posted, it has priced the ticket at the ask product, so we still pay every leg's half-spread. On D28_OPEN_100X, posted was 168x and the fill 175x, but at the product of mids the expected return was $0.10 per $1 before fees. Posted at the mid would have been 1,770x.

Width by horizon, NBA/NHL at ask 85–99c (`p9_out.json`; tracker rows in force at T−h):

| Minutes before start | 720 | 480 | 360 | 240 | 180 | 120 | 60 | 30 | 10 |
|---|---|---|---|---|---|---|---|---|---|
| Share of legs 5c+ wide | 26.5% | 9.8% | 4.5% | 2.9% | 2.6% | 3.1% | 3.4% | 4.7% | 5.9% |
| Mean half-spread ÷ price | 2.96% | 1.70% | 1.52% | 1.39% | 1.32% | 1.39% | 1.40% | 1.58% | 1.64% |

NCAAB is 2–5 times wider at every horizon (80.7% wide at T−12h, 17.3% at T−10min).

**Timing rule:** build and RFQ inside **T−4h to T−1h of the earliest leg's start**, after the injury check, and never inside T−10 min. Early placement is safe on availability [V CLA-373], so the reason to wait is width, not news.

### 3.6 Placer and pool staleness facts [V, code as of 06:10 PT Dec 28]

| Where | What it does | Gap |
|---|---|---|
| `fast_parlay_placer.py:908` | One `fetch_markets` call per run; `refresh_leg` (`:315–339`) copies ask, bid and status | No second read before accept |
| `:342–382` `standing_rule_problems` | Status must be active/open; price, spread ≤ `--max-spread` (default 0.08, `:1065`); *PROT on YES props; no player NO | Doesn't check that the game hasn't started; 8c is above the 5c line where legs run −7 pp |
| `:514–526` `count_live_games` | Counts live games from the pool's `phase` field | Phase was written at pool build time (`prewarm_pool.py:266`), so it goes stale |
| `:785–794` | Polls quotes every 1.5 s; breaks once quotes exist and ≥ min(5, 12) s have passed, or at 12 s | — |
| `:805` | Accepts if `quote ≥ target × min_fill_ratio` (0.5) | No check against the leg asks or the curve; no sibling-rung check |
| `prewarm_pool.py:576–598` | Game odds are fetched if the cache is older than 20 min; if that fetch fails or there is no key, the stale file is loaded anyway, with `age_min` recorded | Stale payloads can feed `sharp_p` |
| `:577, :615` | Prop caches are accepted up to 720 min old | A 12-hour-old prop price can count as "sharp" |
| `:583` | Searches `/tmp/dab_v2_test/*/odds_cache` too | Provenance outside the repo |

### 3.7 Governance observations [M]

These come from placement records only. I make no claim about authorization.

- Tickets stamped after the 12:36 PM PT Dec 27 override in `CLAUDE.md`: D27_NBA_NO90 ×4, D27_NBA_YES90 ×4 and D27_PM_PROT ×5 between 13:39 and 14:45 PT; D28_OPEN ×5 at 04:32 PT on Dec 28. That's 18 tickets and $63.88 in total. All carry `placer: research/live_snipe/fast_parlay_placer.py`, and every record shows `prebet_audit_verdict: BLOCK`.
- D28_OPEN_500X was accepted at 158.7x against a 500x target. That is below the default 0.5 floor (`:805`), so that run must have used another `--min-fill-ratio` or another code path [U]. Its 250x sibling had filled at 400x three seconds earlier, which makes the 500x rung dominated.
- The D27_NBA_NO90 tickets have no YES legs. They hold 29–57 NO legs each on player markets (596 ticket-legs in the replay), which the standing orders and `:368–370` forbid. How they passed the rule is [U]; the git history query was refused.

---

## 4. Integration specification

### 4.1 Timeline per wave (shadow) [H, thresholds from §3 and §2]

| Clock (relative to the earliest leg's start) | Step | Inputs | Staleness check | Action |
|---|---|---|---|---|
| T−24h to T−6h | Opener log | Odds API game lines (h2h/spreads/totals, us+eu), 5M plan | `book_last_update` per book; quorum 3+ books | Record the reference line per game; no placement (books wide) |
| T−6h to T−4h | News sweep | ESPN injury snapshots (NBA `data/raw/nba_v2/injuries`, NFL `nfl_v4` with carry-forward), official reports | Snapshot ≤ 180 min old; NFL feed keeps only 25 entries per team [V CLA-370] | Out/Doubtful → SWAP the player (same stat, different player, mid ≥ the original − 0.5c); fresh Q → CONFIRM |
| every 5 min from T−4h | Steam tracker | Odds API game lines every 5 min; props per event every 5 min for players on the candidate list | Sharp read ≤ 20 min (game) or ≤ 60 min (prop), else `STEAM_STALE`; a booster leg with stale sharp → REQUOTE | Book no-vig move against the side since the Kalshi quote last changed: ≥ 2 pp FLAG, ≥ 4 pp SWAP. Toward the side: log only, never a boost |
| T−4h to T−1h | **Build window** | Prewarm pool (age ≤ 15 min), Kalshi side ask/bid | Kalshi mid fall ≥ 5c since pool build → REQUOTE the leg; spread ≥ 5c → BLOCK; bid < 30c → anchor = ask | Ticket-level DEFER if hidden spread > 2.0% per leg or > 25% of legs wide |
| RFQ (≤ 90 s budget) | Quote | RFQ to makers | — | REFUSE if quote < 0.5 × target, < 0.5 × curve (plateau-capped), or ≤ a filled lower sibling (DOMINATED_RUNG) |
| Accept − 15 s | **Re-read** | GET every leg's market again | Re-read ≤ 15 s old | Any leg ask moved ≥ 2c, any leg in play, or any new Out → DEFER, rebuild, re-RFQ |
| T−10 min to T+0 | No placement | — | — | BLOCK every leg starting within 10 min |
| In play | Live tickets only, research | Score feed (ESPN/NHL), Kalshi ladder | Score ≤ 60 s old and consistent with the ladder or the previous poll [V CLA-124] | Live legs stay UNMODELED; a pregame ticket holding any started leg → REFUSE |
| Post-fill | Audit | Fill row, quotes, receipts | — | Write the shadow row (§7); post-mortem tags (§5) |

### 4.2 Gate logic (pseudocode)

```
for each candidate leg L at build time:
    v = PASS
    if sport not in core6 or (kalshi and sport == NCAAB): BLOCK
    anchor = mid if bid >= 0.30 else ask
    if spread is None or spread >= 0.045: BLOCK
    if kalshi and player prop:
        if YES and not *PROT: BLOCK
        if NO: BLOCK                                     # standing order: no player NO ceilings
        if YES and *PROT and ask < 0.96: SWAP           # switch player, never a tighter rung
    m = minutes to start
    if m <= 0 and pregame ticket: BLOCK
    if 0 < m < 10: BLOCK
    if m > 360: flag EARLY_WIDE_BOOK_RISK
    if player prop:
        tier Out/Doubtful with snapshot <= 180 min: SWAP
        tier Questionable fresh: REQUOTE (confirm)
    if sharp_now and sharp_at_kalshi_quote and sharp age within its limit:
        d = sharp_now - sharp_at_quote
        d <= -0.04: SWAP; d <= -0.02: FLAG; d >= +0.02: log only
    elif booster leg: REQUOTE (needs a fresh sharp read)
    if kalshi mid fell >= 5c since pool build: REQUOTE

ticket:
    any BLOCK or SWAP -> REFUSE (rebuild with swaps first)
    any REQUOTE -> DEFER
    hidden = mean(ln ask - ln anchor) > 0.020 or wide share > 0.25 -> DEFER
    posted > 3000x -> TRIM (KNEE_CAP); posted > 300x -> STOP_ADDING_LEGS
    quote checks (floor, curve outlier, dominated sibling) -> REFUSE
    no re-read within 15 s, or any ask moved >= 2c -> DEFER
    ev_mid = quote x prod(anchor) < 0.30 -> WARN
    dabble: exactly 16 legs, else REFUSE
```

### 4.3 What boosts and what never boosts [H, evidence in §2–3]

- **Never boost on steam toward the leg.** Moves pass through about 1:1 [V CLA-113], and the up-tick lift fails walk-forward [M]. Favourable steam is logged only.
- **Never boost on "fill beat posted".** It signals wide asks, not value (§3.5).
- The only positive selection signals this lineage supports are the existing ones: rank by kappa = ln(ask)/ln(p) with the mid as p [V CLA-360]; *PROT YES at 96c+; independent tail-total NO boosters at 85–90c+ outside NCAAB [V CLA-454/470]; and SCR-1, a shadow lead that teammates' YES floors gain after a post-T−60 scratch (+7.2 pp, 14 team-games [V CLA-398]). This gate does not add a boost.

### 4.4 Odds API 5M budget for the steam tracker [V billing rule, H estimate]

Billing is markets × regions per call; props use the single-event endpoint; the 5M plan is 5,000,000 credits for $119 a month (`research/FREE_ODDS_SOURCES.md:229–241`).

| Feed | Calls | Credits per day (in season) |
|---|---|---:|
| Game lines, 3 markets × 2 regions, every 5 min over 14 h, 5 sports | 168 × 5 | about 5,000 |
| NBA props, 6 markets, 10 games, every 5 min from T−6h (72 polls) | 720 | about 4,300 |
| NHL props, 3 markets, 10 games, 72 polls | 720 | about 2,200 |
| NFL props, 6 markets, 14 games, Sundays only | — | about 6,000 per Sunday |

The total is roughly 0.4M credits a month, about 8% of the plan. Polling every minute in the last hour would add about 15%. The NBA pool sets no stricter cap. Note that the Odds API has **no injury feed**: news comes from ESPN snapshots and official reports, and the odds feed serves as the news proxy through steam.

---

## 5. Impact on each priority

| Area | What this brief finds | Rule (shadow) |
|---|---|---|
| **Protected star floors (*PROT YES)** | No sharp prop price reaches them today (§3.4). The Kalshi path is null as a veto (§3.3). In the replay, 2,102 Dec 26–28 ticket-legs were *PROT YES under 96c, the class the evidence condemns. | Keep *PROT mandatory. SWAP under 96c to another player. ESPN Out/Doubtful → SWAP; fresh Q → confirm. Once props are polled, book steam against a floor ≥ 4 pp → SWAP. |
| **Right-tail breakouts** | Not a live-ticket class under the standing orders (no player NO ceilings; YES ceilings unproven). Up-steam is never a breakout signal. | Log only. |
| **Independent extreme tail-total / spread boosters** | The only legs that carry a sharp price at RFQ time (166 legs, all sharp age ≤ 19.4 min). Independent credit holds in play (§3.1). | Require a sharp read ≤ 20 min, else REQUOTE. Book move ≥ 4 pp against → SWAP the game, never a tighter line. NCAAB stays off Kalshi. |
| **Dabble 16-leg accuracy** | There is no RFQ, so the multiplier rules don't apply, but the leg gates do. 11.5% of graded Dabble legs were `ungraded_nobox` [V CLA-461]. | Exactly 16 legs (REFUSE otherwise). Same steam, injury and width gates, venue `dabble` (NCAAB allowed there). On NHL slates, finalize after the ~2:30 PM PT goalie report. |
| **Combo multiplier efficiency** | Timing affects value through width (§3.5): EV at the mid is $0.56 → $0.24 → $0.06 across Dec 26–28. The knee and dominated-rung waste is still present (5 dominated rungs, 9 tickets over 3,000x posted). | DEFER on wide books; build inside T−4h..T−1h; KNEE TRIM; DOMINATED_RUNG REFUSE; plateau-capped curve outlier check; re-read before accept. |
| **Pre-bet / post-mortem audit** | Every Dec 27–28 record shows audit BLOCK yet was placed (§3.7). The placer records hold no re-read and no sharp-at-quote snapshot. | Write the §7 row beside each receipt. Post-mortem tags: `STEAM_AGAINST_UNGATED`, `NEWS_AFTER_BUILD`, `WIDE_BOOK_DEFER_IGNORED`, `DOMINATED_RUNG`, `IN_PLAY_ON_PREGAME`, `PROT_LT96`, `PLAYER_NO`, `OTHER`. |

---

## 6. Thresholds and their evidence

| Constant | Value | Evidence |
|---|---|---|
| `MAX_SPREAD` | 5c (0.045 with float tolerance) | 5c+ legs −7.0 pp vs ask [V CLA-461]; 10.6 pp ask overstatement in NBA [V CLA-097] |
| `EMPTY_BID` | 30c | Empty-book anchor [V CLA-470] |
| `PROT_MIN_ASK` | 0.96 | 93 of 93 at 96c+, −5 to −9 pp below [V CLA-360/454] |
| `MIN_START_MIN` | 10 min | Width rises inside T−10 (§3.5); tipping −8.3 pp on one slate [V CLA-373] |
| `EARLY_WARN_MIN` | 360 min | 5c+ share 4.5% → 9.8% → 26.5% from T−6h to T−12h [M] |
| `HIDDEN_SPREAD_PER_LEG` | 2.0% | Window T−4h..T−1h runs 1.3–1.4%; T−8h 1.7%; T−12h 3.0% [M]; D28_OPEN 2.6–2.7%, Dec 27 1.2–2.0% [M] |
| `WIDE_SHARE_DEFER` | 25% | D28_OPEN 64%; Dec 27 waves 0–21% [M] |
| `STEAM_FLAG/BLOCK_PP` | 2 / 4 pp | CLA-090; pass-through about the move size [V CLA-113] |
| `KALSHI_BLOCK_C` | 5c | CLA-090 |
| `SHARP_GAME_MAX_AGE_MIN` | 20 min | Prewarm default (`prewarm_pool.py:576`) |
| `SHARP_PROP_MAX_AGE_MIN` | 60 min | [H] tighter than prewarm's 720 |
| `INJURY_SNAPSHOT_MAX_MIN` | 180 min | Tier works only on recent snapshots [V CLA-300] |
| `ACCEPT_REREAD_MAX_S` / `ACCEPT_MOVE_C` | 15 s / 2c | [H]; quote-to-fill p90 is 16.6 s (§3.4) |
| `KNEE_POSTED` / `STOP_ADD_POSTED` | 3,000x / 300x | CLA-485 / CLA-265 |
| `CURVE_B`, `PLATEAU_FILL` | (0.0802, 0.0289, 0.5339), 800x | K0 fit here; plateau ~816x net [V CLA-454] |
| `EV_MID_WARN` | $0.30 per $1 | [H]; ≤ 300x tickets median $0.59 |

---

## 7. Shadow-output schema (`cla639.rfq_live_gate.v1`)

One JSON line per candidate ticket, written beside the pre-bet receipt. It never gates placement until promoted.

```json
{
  "schema": "cla639.rfq_live_gate.v1", "mode": "shadow", "promotes": false,
  "as_of_utc": "2026-12-28T12:32:20Z", "slate_date": "2026-12-28", "wave": "D28_OPEN",
  "ticket_id": "D28_OPEN_100X", "verdict": "REFUSE",
  "reasons": ["57 leg(s) BLOCK", "11 leg(s) need a player swap before the RFQ",
              "books too wide: 2.64% hidden spread per leg, 64% legs 5c+ (wait for T-4h..T-1h)",
              "EV at the mid $0.10 per $1 before fees", "no leg re-read within 15 s of accept"],
  "n_legs": 89, "stake_dollars": 4.9974,
  "posted_ask": 168.36, "posted_anchor": 1769.72, "hidden_spread_per_leg": 0.02643, "wide_share": 0.64,
  "quote_mult": 175.44, "curve_mult": 133.99, "ev_per_dollar_anchor": 0.0991,
  "legs_blocked": 57, "legs_swap": 11, "legs_requote": 0,
  "leg_verdicts": [{"ticker": "...", "side": "yes", "verdict": "SWAP", "reasons": ["*PROT YES ask 0.93 < 0.96 (switch player, never a tighter rung)"],
                    "flags": ["EARLY_WIDE_BOOK_RISK", "STEAM_UNKNOWN"], "anchor": 0.92, "spread": 0.02,
                    "min_to_start": 397.7, "steam_pp": null, "kalshi_move_c": null}]
}
```

The ticket-level values are the real D28_OPEN_100X replay row; the single leg verdict shown is illustrative. Required leg inputs, all decision-time: `ticker, side, sport, side_ask, side_bid, start_s, injury_tier, injury_snapshot_age_min, sharp_p_now, sharp_p_at_quote, sharp_age_min, sharp_kind, kalshi_mid_at_pool, live_state`. Required ticket inputs: `stake, target_multiple, quote_mult, reread{age_s, asks}, sibling_fills, live_ticket`.

---

## 8. Prototype, tests and replay

- `CLA-639_scripts/cla639_rfq_live_gate.py` contains `gate_leg`, `gate_ticket`, `curve_fill`, `anchor_p` and `shadow_row`. It is pure functions: no I/O, no API calls.
- `test_cla639_rfq_live_gate.py` has **23 tests, all passing** (`python3 -m unittest …`). They cover core-6 and NCAAB handling, *PROT and player NO, the PROT-under-96 SWAP wording, width and empty bids, start and tipping, live score freshness, injury tiers, steam both ways, stale sharp on boosters, Kalshi drop, Dabble 16, wide-book DEFER, re-read and move, dominated rung, quote floor, an in-play leg on a pregame ticket, curve monotonicity and the plateau cap.
- `p10_replay_d26_28.py` → `shadow_replay_d26_28.jsonl` and `p10_out.json`: 67 priced tickets, all REFUSE in both variants (with the re-read check counted, and with it waived).
  - Ticket reasons: legs BLOCK on 66; player swap needed on 34; EV at mid < $0.30 on 28; STOP_ADDING_LEGS on 22; books too wide on 17; knee on 9; quote below 0.5 × target on 6; DOMINATED_RUNG on 5; curve outlier on 4; in-play leg on 1.
  - Leg reasons: *PROT YES < 96c 2,102; no start time 1,451 (Dec 26 Grok-executor records lack `start_utc`); no bid recorded 762 (same records; a replay artifact, not a market fact); player NO 596; 5c+ spread 567; YES prop without *PROT 145; starts within 10 min 16; started 1.
  - Read the "books too wide" count with care: 12 of the 17 are Dec 26 records with missing bids, and the 5 real ones are D28_OPEN.
- **What the replay is not.** It isn't an outcome test: Dec 27+ results are sealed and none were read. It shows how often current practice would trip each shadow rule.

---

## 9. Experiments for an order-authorized session (pre-registered; not run)

Each RFQ creation is an outward action. Run these only after Blaine approves them. Use $5 target-cost RFQs that are deleted without accept, as GB-145 did, and keep every result in `multiple_testing_ledger.jsonl`.

| ID | Design | Primary metric | Decision |
|---|---|---|---|
| E1 timing ladder | The same 4-leg independent ticket (core-6, no NCAAB) quoted at T−8h, T−4h, T−2h, T−1h and T−15m on 5+ slates; same-second leg asks and bids logged | `ln(quote / Π anchor)` by horizon, clustered by slate | Keep the window rule if T−4h..T−1h beats T−8h by ≥ 1% per leg with t ≥ 3 |
| E2 re-read guard | On each RFQ, re-read leg asks at quote time; count tickets where any leg moved ≥ 2c between build and quote | Share flagged; maker ratio on flagged vs clean | Promote DEFER if flagged tickets' anchor-EV is lower with t ≥ 3 over 50+ RFQs |
| E3 steam lag | Odds API props every 1–5 min on candidate players; for book moves ≥ 2 pp, log the Kalshi side mid every minute until it catches up | Kalshi catch-up time; leg hit − mid for gated vs ungated legs (forward) | Promote the steam SWAP if gated legs under-hit the mid by ≥ 3 pp with forward t ≥ 3 |
| E4 in-play independent credit | One live independent booster added to a pregame base after its game starts, against a pregame booster control, same second | ln-ratio difference | Confirms or retires S639-1 |
| E5 dominated rung | Quote 250x and 500x rungs of one wave back to back | Share where the 500x quote ≤ the 250x quote | Promote DOMINATED_RUNG REFUSE if ≥ 20% |

---

## 10. Promotion criteria

A rule moves from shadow to binding only if all of these hold:

1. Blaine has seen the rule and said yes. No live code changes before that.
2. Forward t ≥ 3.0 on post-registration data. Dec 27+ results stay sealed until Backtest 05 permits, and one untouched holdout is kept.
3. Every tested variant is counted in the ledger: 12 tests here, in `multiple_testing_ledger.jsonl`.
4. It doesn't lower leg hit probability against the mid on any core-6 sport with n ≥ 100 (Brier difference ≤ 0 with day-clustered SE).
5. It never forces a tighter rung (swap players instead), never drops *PROT, keeps Dabble at 16 legs, and keeps Protected Picks on.
6. Paper test on single contracts first where the rule is leg-level (steam SWAP, injury SWAP, width BLOCK).

Ticket-level pricing rules (DEFER on width, KNEE TRIM, DOMINATED_RUNG, re-read) are cost rules. They need E1, E2 or E5 evidence, not hit-rate evidence.

---

## 11. Not verified

- Who authorized the 18 post-override tickets, and how D28_OPEN_500X passed the 0.5 floor or the NO90 tickets passed the player-NO rule: no git history was readable, and the run logs weren't searched.
- Whether makers use any external sharp feed. GB-145 is one evening, and maker IDs are missing on 199 of 223 fills.
- Prop-level book steam timing on Kalshi legs: no intraday prop archive exists.
- Width by horizon for *PROT tickers specifically. The tracker panel is mostly standard props; D28_OPEN's 64% wide at T−6.6h suggests protected books are thinner early.
- MLB, NFL and NCAAF leg paths: no tracker rows.

## 12. Files

All in `research/claude_architect/reports/CLA-639_scripts/`:

- Analysis scripts: `p0_explore.py`, `p1_fill_timing.py`, `p2_live_jackknife.py`, `p3_leg_paths.py`, `p4_up_tick_wf.py`, `p5_rfq_live_state.py`, `p6_input_age_at_rfq.py`, `p7_forward_pricing_timing.py`, `p8_mid_efficiency.py`, `p9_width_by_horizon.py`, `p10_replay_d26_28.py`.
- Gate and tests: `cla639_rfq_live_gate.py`, `test_cla639_rfq_live_gate.py`.
- Outputs: `p1_out.json` to `p10_out.json` (no `p0`), `fills639.jsonl` (223 fills with phase and timing), `rfq_input_age_d26_28.jsonl` (4,214 placement-time ticket-legs, no outcomes), `mid_eff_d26_28.jsonl`, `shadow_replay_d26_28.jsonl`, `multiple_testing_ledger.jsonl`.
