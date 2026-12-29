# CLA-661 — Live and Sharp-Market Integration: Candidate X Handles for the "AI & Betting Alpha" List

**Worker:** Claude Architect, Worker 6 · **Run:** 2026-12-28, from 06:39 PT · **Type:** research, specification and shadow prototype. No production file changed, no bet or RFQ sent, no SQLite database opened, no daemon touched, nothing committed.

**Evidence tags:** [M] measured in this run from files on disk · [R] taken from an earlier report, named · [P] proposed, not tested.

**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. The X logs contain soccer, tennis, crypto and weather posts. They are counted in the totals but play no part in any rule.

**Holdout:** no result for any game on or after December 27, 2026 was opened. The forward test of CLA-197's shadow flag and the Commanders–Vikings external sim (live hit 2) stay ungraded here.

---

## 1. Verdict

**X posts from these handles, and from the whole "AI & Betting Alpha" stream as it stands, should never boost a leg. At most they may hold one. No current channel is fast enough or newsy enough to hold any leg either.**

1. **The daily X scan is far too slow to touch a pregame leg.** A logged post is captured a median **81 hours** after it is written (p25 15 h, p90 92 days). Only 104 of 2,038 posts (5.1%) were captured within 3 hours, and 223 (10.9%) within 6 hours. The fastest scan channel, the Dec 26 evening pass, still has a median of 6.0 hours. [M §4]
2. **The live-list listener is fast.** It triaged its four hits 1, 3, 7 and 8 minutes after posting. That beats our ESPN injury archive (median 21 min after the ESPN stamp, [R CLA-114]), and it beats the 10–20 minutes Kalshi takes to absorb an Out [R CLA-114]. But n is 4, and the listener has been paused with Grok's routines since Dec 27. [M §4.2]
3. **Neither channel carries game-level news.** None of the 1,511 logged post texts is an injury, scratch, lineup or goalie item about a core-sport game. 13 match a news term and 219 match a core-sport term. Only 2 match both, and both are product pitches ("we track live NBA & NFL injury reports…"). The rule-of-three upper bound on the game-level-news rate is **0.2% of posts**. [M §5]
4. **The candidate handles post season-level analytics, not game-level facts.** @MoneyPuckdotcom: 4 posts, Dec 24–26 (defensive-pair goals against, standings, an AI link, one textless). @EvolvingHockey: 0 posts. The six unverified brand handles (Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit): 0 posts, and they remain unverified. None of the eight is in `tracked_authors.json`, which has 47 authors; the one text hit is an unrelated "evolving-machines" repo. [M §6]
5. **What the content would add is already null.** On 90c+ NHL legs, leak-free MoneyPuck features change walk-forward Brier by ±0.0002 or less on a 0.068 base. A starter-probability prior gives 93.0 / 92.7 / 92.5% on NO Over 9.5 across terciles [R CLA-197]. The live-list hits produced one promotion harness and three NO EDGE results. One of those found that a "stale Kalshi vs sharp book" flag **worsens** live leg accuracy: Kalshi-mid Brier is 0.1550 against 0.1749 for sharp fair, on 1,649 live legs [R XRES-LIVE-2136952075145838812]. [M §7]
6. **The market-side timing budget leaves no room for news to raise hit rate.** After a 20+ minute player is ruled out, the pre-news Kalshi mid has the same Brier as the last pregame mid (1,192 teammate legs) [R CLA-114]. Legs whose last quote fell 0–20 minutes after an Out hit **+1.8 pp** over mid, not under (244 legs) [R CLA-653]. A faster news source can save cents of price. It has not been shown to change whether a leg hits, and the brief ranks hit probability over quote EV. [§8]

**Recommendation.**
- Keep both candidate NHL handles **research-only**. Add @MoneyPuckdotcom to `tracked_authors.json` as tier `method` (data source; its X posts do not gate). Hold @EvolvingHockey until it shows up in two scans. Do not add the six brands until someone verifies the handles on X.
- Build the **news-class router and hold-only gate** in §9 in shadow. Until a channel with measured p90 capture lag of 15 minutes or less carries game-level news, it will log `research_only` on every post and PASS on every leg. That is the correct output.
- Do not promote anything from this brief. The criteria in §9.6 are set so that, at the measured news rate, they will almost certainly never be met. That is deliberate.

---

## 2. What the topic is

The topic is the three-line heading at `research/discovery/external_models_gap_audit_2026-12-23.md` lines 59–62. It is a list of accounts to follow, not a hypothesis. CLA-197 already ran the walk-forward version (null on content, funnel 0 edges in 36 specs). This brief asks a different question: **how would X posts from these accounts combine with Odds API sharp-book steam, injury news and live game state at placement time?** That becomes three testable questions:

- **Latency.** Does a post arrive before the leg is placed and before Kalshi has absorbed the news? (§4)
- **Content.** Does any post carry a game-level fact a leg can depend on? (§5, §6)
- **Value.** If it did, would acting on it raise hit probability or calibration, or only price? (§7, §8)

---

## 3. Data and method

| Source | Used for | Coverage |
|---|---|---|
| `research/claude_architect/reports/CLA-197_scripts/posts.jsonl` (flattened `seen_posts.json`) | Every logged X post | 2,038 posts, capture dates Dec 16, 17, 23, 24, 25, 26 |
| Post ids (X snowflakes) | Exact creation time: `((id >> 22) + 1288834974657) / 1000` | Checked against `created_at` on 524 rows: every row within 1 s [M] |
| Scan file mtimes in `research/discovery/x_research/*.md`; `added_pt` stamps | Capture time | Date-only rows take that date's scan-file mtime, an upper bound that can only overstate lag |
| `research/discovery/x_research/live_hits.md` | Live-list listener triage stamps | 4 hits, Dec 25–27 |
| `research/discovery/x_research/tracked_authors.json` | Tracked-author membership | 47 authors |
| `research/freebuff_runs/MASTER_FINDINGS.md`, `xres_live_*` reports | What the live-list hits became | 4 tasks |
| `CLA-197_scripts/nhl_legs.jsonl` | Leg-level baseline: hit, mid, Brier by chronological fold | 597 tight 90c+ NHL points legs, Dec 3–21 |
| CLA-114, CLA-635, CLA-640, CLA-644, CLA-653 reports and memory | Market-side timing and steam rules | Named where used |

**Tools.** jq only. This runner refuses Python execution, so the prototype in §9.5 is written but not run. Every program and its check values are in `CLA-661_scripts/README.md`.

**Walk-forward.** No model is fitted here. The baseline in §7.2 is reported by chronological fold. The one prior fitted test it relies on (CLA-197 P4) refit before each test date on earlier dates only.

---

## 4. Latency: when does a post reach us?

### 4.1 Daily scan, all channels [M]

| Statistic | Capture lag (hours) |
|---|---|
| n | 2,038 |
| p10 | 5.4 |
| p25 | 14.9 |
| **p50** | **80.8** |
| p75 | 371.6 |
| p90 | 2,205 (92 days) |
| captured within 1 h | 27 (1.3%) |
| captured within 3 h | 104 (5.1%) |
| captured within 6 h | 223 (10.9%) |
| captured after 24 h | 1,424 (69.9%) |
| captured after 7 days | 768 (37.7%) |
| negative lag (clock error) | 0 |

The scan has been getting faster, but it is still hours behind.

| Capture date | n | Median lag (h) | Within 3 h |
|---|---|---|---|
| Dec 16 | 671 | 553 | 4 |
| Dec 17 | 104 | 183 | 2 |
| Dec 23 | 232 | 62 | 25 |
| Dec 24 | 436 | 59 | 9 |
| Dec 25 | 303 | 17 | 25 |
| Dec 26 | 292 | 9.9 | 39 |

The Dec 26 run broken out by channel:

| Channel | n | p10 (h) | p50 (h) | ≤3 h | ≤6 h |
|---|---|---|---|---|---|
| `evening_2026-12-26` | 96 | 2.2 | 6.0 | 15 | 51 |
| `LIST` (the private list, morning pass) | 43 | 1.7 | 6.5 | 8 | 19 |
| `T2_props_copula` | 23 | 1.0 | 44.7 | 4 | 5 |
| `T3_agent_harness` | 24 | 1.1 | 45.1 | 5 | 6 |
| `T2_quant_calib` | 16 | 2.8 | 48.9 | 3 | 5 |
| `T1_live_latency` | 21 | 4.0 | 57.1 | 1 | 3 |
| `T1_kalshi_micro` | 14 | 0.9 | 65.5 | 3 | 4 |
| `T1_deep_repos` | 11 | 16.2 | 172 | 0 | 0 |
| `T2_deep_quant` | 21 | 25.6 | 183 | 0 | 0 |

How this compares with the placement clock: 45% of placed NBA legs go in 90 or more minutes before tip [R CLA-114 §3.6], and the Dabble NHL deadline follows the 2:30 PM PT goalie report. To affect a leg, a post must be captured before placement and within the 10–20 minutes before Kalshi absorbs the news. The daily scan meets that on essentially no posts.

### 4.2 Live-list listener [M]

| Post | Created (PT) | Triaged (PT) | Lag |
|---|---|---|---|
| 2136465547822838217 (@betashop, agentic stick-or-switch) | Dec 25 06:14 | Dec 25 06:15 | 1 min |
| 2136944352773779512 (external NFL sim vs market) | Dec 26 13:56 | Dec 26 14:05 | 8 min |
| 2136952075145838812 (Kalshi vs Polymarket lead-lag) | Dec 26 14:27 | Dec 26 14:35 | 7 min |
| 2137144555770396715 (Polymarket price-band P&L) | Dec 27 03:12 | Dec 27 03:15 | 3 min |

This is the only channel fast enough for a pre-placement gate. With four observations, its p90 is unknown, so §9.2 makes a 14-day trailing p90 of 15 minutes or less a condition for any channel to feed the gate. The listener is paused along with Grok's routines until the Dec 29 7:37 PM PT reset, so its current lag is effectively infinite.

---

## 5. Content: is any post game-level news? [M]

Classifier (README P5): an injury, status or lineup term (*ruled out, questionable, doubtful, scratch, will not play, out tonight, starting goalie, in net, confirmed starter, game-time decision, GTD, inactive, lineup, injury report, probable, day-to-day, rest*) and a core-sport term in the same post.

| Set | Posts |
|---|---|
| Posts with logged text | 1,511 |
| Any news term | 13 |
| Any core-sport term | 219 |
| **Both** | **2**: @EdgeWireSports ("Welcome to EdgeWire Sports. We track live NBA & NFL injury reports, late scratches…", captured 53 h late) and @JOSYSTEMS ("Bookie… runs 1,000-sim Monte Carlo possession models… with live injury and lin…", captured 172 h late) |
| Both, captured within 3 h | 0 |

Both matches are product announcements. Neither is a fact about a game. With 0 in 1,511, the 95% upper bound on the rate of game-level news is 3 / 1,511 = 0.20% of posts. The 527 rows without text are author-shape or handle-shape rows from query and channel scans. They come from the same quant, AI and methodology queries, so there is no reason to expect them to differ.

The list was built to find methods, and that is what it finds. A pre-placement gate needs a *news-tier* source: team beat writers, NHL goalie announcers, official injury feeds. None of those is in the list or among the candidates.

---

## 6. The candidate handles [M]

| Handle | Posts logged | Content | Capture lag | In `tracked_authors.json`? |
|---|---|---|---|---|
| @MoneyPuckdotcom | 4 (Dec 24, 24, 25, 26) | Defensive pairs with lowest goals against (250+ 5v5 min); NHL standings; "Best use of AI in hockey yet" link; one with no text | 14.3, 7.5, 4.1, 9.7 h | No |
| @EvolvingHockey | 0 | n/a | n/a | No |
| Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit | 0 | Handles not verified (no X lookup in this runner) | n/a | No |

None of the four MoneyPuck posts is a game-level probability, a starting-goalie call or a lineup. MoneyPuck's starting-goalie probabilities live on its website. Even as a feature they are null on tail totals: 93.0 / 92.7 / 92.5% NO Over 9.5 by starter-prior tercile, n 3,760 team-games [R CLA-197 §6.5], and the NHL goalie-confirmation window is null on player points [R CLA-653].

---

## 7. What the content has been worth

### 7.1 Downstream verdicts from the live-list channel [M from files]

| Hit | Task | Verdict | What it means for legs |
|---|---|---|---|
| @betashop stick-or-switch | XRES-LIVE-2136465547822838217 | PROMOTION HARNESS / NO EDGE. Naive nightly peeking falsely switches 99.2% of the time vs 0.9% for the anytime-valid gate; 0 SWITCH among 29 candidates | Useful as a promotion guard (§9.6). No leg effect |
| External NFL sim vs market | XRES-LIVE-2136944352773779512 | NO EDGE, 0 graded outcomes | The only game-level probabilities the list has produced, and they are ungradeable so far. Anything on Dec 27+ is sealed |
| Kalshi vs Polymarket lead-lag | XRES-LIVE-2136952075145838812 | NO-GO / NO EDGE. Kalshi led 66.8% of directional ≥2c gap episodes (183 of 274). 69.7% of ≥2c sharp-book moves were already in Kalshi at the snapshot. Stale flag: Kalshi-mid Brier 0.1550 vs sharp fair 0.1749 (+0.0199, CI 0.0144–0.0252, n 1,649 live legs, 481 events); on stale rows the sharp-favoured side hit 25.4% vs 29.3% Kalshi-implied (−3.84 pp, CI −6.76 to −0.90). Cash-out on the flag loses 4.62 pp per triggered ticket | **In-game, trust the Kalshi mid over sharp books.** Never let an X-sourced "Kalshi is stale" claim move a live leg or force a cash-out |
| Polymarket price-band P&L | XRES-LIVE-2137144555770396715 | Work directory only, no verdict in `MASTER_FINDINGS.md` yet | None yet |

The scan channel's funnel is 73 posts of interest in 2,038, 36 graded specs and **0 edges** [R CLA-197 §4].

### 7.2 Leg-level baseline any X gate would have to beat [M]

These are NHL player-points legs at a 90c+ ask with width under 5c, from `CLA-197_scripts/nhl_legs.jsonl`. All are NO legs, and none is from Dec 27 or later.

| Fold (chronological) | Dates | n | Hit % | Mid % | Ask % | Brier (mid) | Brier (ask) |
|---|---|---|---|---|---|---|---|
| f1 | Dec 3–7 (5) | 239 | 90.0 | 91.6 | 92.5 | 0.0905 | 0.0910 |
| f2 | Dec 8–12 (5) | 245 | 91.8 | 91.3 | 92.3 | 0.0760 | 0.0760 |
| f3 | Dec 16 (1) | 26 | 96.2 | 91.3 | 91.9 | 0.0383 | 0.0377 |
| f4 | Dec 17–21 (3) | 87 | 94.3 | 92.2 | 93.2 | 0.0531 | 0.0529 |
| **All** | 14 dates | **597** | **91.6** | **91.6** | 92.5 | **0.0768** | 0.0770 |

The mid is calibrated in aggregate (91.6 hit vs 91.6 mid). The ask sits about 0.9 pp above the hit rate, the familiar price markup. Fold-to-fold swings of −1.6 to +4.9 pp are date noise at n ≈ 90–245. Moving this baseline by 3 pp at t ≥ 3 would take about 2,800 flagged legs (§9.6). The gate can only ever flag legs on game-level news posts, and the channel has produced none.

### 7.3 Reused leg-level results the spec depends on [R]

| Question | Result | Source |
|---|---|---|
| Is the pre-news Kalshi mid worse calibrated? | No. NO legs 0.1272 vs 0.1281; YES legs 0.1354 vs 0.1346, on 1,192 teammate legs in 24 games, in each of three chronological folds | CLA-114 §3.4 |
| Do legs quoted right after an Out lose? | No. Last quote 0–20 min after an Out: +1.8 pp vs mid (244 legs) | CLA-653 |
| How fast does Kalshi absorb an Out? | Flat 0–10 min, full +2.0c by 10–20 min (teammates); opponents flat | CLA-114 §3.3 |
| Does Kalshi momentum predict? | No. Absorbed by the current mid (WF null, NBA/NCAAB/NHL) | CLA-635 |
| Unabsorbed book steam? | ≥4c against the leg with Kalshi flat: −8% EV; block, don't boost | CLA-640 |
| In-play legs? | Hit about 85% whatever the ask (90–96c, z −2.98); legs placed after start −4.1 pp vs ask | CLA-644, CLA-641 |
| Old quotes? | Last quote more than 90 min old (or more than 2 h before tip): −2 to −3.5 pts; re-quote | CLA-607, CLA-629 |
| Pool `sharp_age_min`? | Cache-file age, not book update time; steam gates are blind on about half of NBA/NHL legs and all NFL legs (NOT_EVALUATED, not PASS) | CLA-635, CLA-650 |

---

## 8. How the topic combines with steam, injury news and live state

| Layer | Timing | Staleness check | Role for an X item |
|---|---|---|---|
| X live-list listener | 1–8 min after post (n 4); paused | Channel p90 ≤ 15 min over 14 days; post age ≤ 6 h | **Hold trigger only** for game-level news about the leg's player, a 20+ min teammate, or (NHL team-goals/total/spread legs) a goalie |
| X daily scan | p50 81 h | Never fresh enough | Research queue only (Maya audit) |
| ESPN injury feed (our archive) | Median 21 min after ESPN stamp, p90 55 [R CLA-114] | Status-age cap tightening toward tip [R CLA-114 §4.2] | Confirms or releases an X hold within 30 min |
| Odds API 5M (sharp consensus) | 5-min poll; `last_update` is the poll stamp [R memory] | `sharp_age_min` is cache age, so it must be recomputed from the fetch stamp; NOT_EVALUATED if missing | After an X hold: if consensus moved ≥4c against the leg and the Kalshi mid moved <1c → BLOCK. Otherwise no effect |
| Kalshi quote | Absorbs Outs in 10–20 min | Re-quote if more than 90 min old | Source of the leg probability after release. Use the current mid unchanged |
| Live in-game state | n/a | In-play recomputed at submit [R CLA-651] | X items NOT_EVALUATED in-game. No in-play adds. Never cash out on an X or sharp "stale" claim |

**Gate or boost?** Gate only. Nothing in §7 supports raising any leg's probability, rank or dollar stake on an X post, and §7.1 shows the nearest live analogue (sharp-vs-Kalshi staleness) hurts accuracy.

---

## 9. Specification (shadow only)

### 9.1 Per-handle decision

| Handle | Decision | List tier | Gate eligibility |
|---|---|---|---|
| @MoneyPuckdotcom | Recommend adding to `tracked_authors.json` (Blaine's private X list is his to edit) | `method` | None. Season analytics only |
| @EvolvingHockey | Hold until a post of interest appears in 2 separate scans | n/a | None |
| Unabated, Dunks & Threes, Outlier, Props.cash, Dimers, Pikkit | Do not add until the handle is verified on X | n/a | None |
| *Gap, not a candidate:* a news tier (NHL goalie announcers, team beat writers) | Out of scope for this brief. It is the only kind of account that could ever trigger the gate. Log as an open question for Blaine | `news` | Hold-only, via §9.2 |

### 9.2 Feature definitions and thresholds

| Feature | Definition | Threshold | Basis |
|---|---|---|---|
| `post_created_s` | `((post_id >> 22) + 1288834974657) / 1000` | n/a | Snowflake decode, verified ±1 s on 524 rows |
| `capture_lag_min` | `captured_s − post_created_s` | n/a | §4 |
| `channel_p90_lag_min` | p90 of `capture_lag_min` over the trailing 14 days, per channel | ≤ 15 to feed the gate | Must beat Kalshi's 10–20 min absorption [R CLA-114] |
| `tier` | `news` or `method`, set by hand when the author is added | Gate needs `news` | §5 |
| `gln` | Regex match on game-level news terms (prototype `GLN_RE`) **and** tier `news` | Required | §5 |
| `relation` | `own` (leg's player named), `teammate` (20+ min rotation teammate named; NBA/NCAAB/NFL/NCAAF), `goalie` (either probable goalie named; NHL team-total/game-total/spread/moneyline legs only) | Required | CLA-114; CLA-653 (goalie hold only on team-goal legs) |
| `post_age_min` | `now − post_created_s` | > 360 → ignore | Already priced |
| `confirmed` | ESPN or official status change, or Odds API consensus move ≥2c toward the news, for the same player | Within 30 min of the post or the hold lapses | False X news must not freeze legs |
| `release_after_s` | `post_created_s + 20 min` | Leg may be re-quoted after this | CLA-114 absorption window |
| `book_move_c` / `kalshi_move_c` | Odds API devigged consensus and Kalshi mid now minus at the post, cents, signed toward the leg | BLOCK if `book_move_c ≤ −4` and `|kalshi_move_c| < 1` | CLA-640 |
| `quote_age_min` | Age of the Kalshi quote | > 90 → HOLD_REQUOTE | CLA-607, CLA-629 |
| `in_play` | Recomputed at submit from start time and live state | true → NOT_EVALUATED (never PASS) | CLA-644, CLA-650, CLA-651 |

**Rules by priority area (no probability or stake change anywhere):**
- **Protected star floors (`*PROT` YES).** A hold on an own-player or teammate item applies the same way. If the leg stays held at build time, swap in a **different player** at the same safe rung. Never drop to a tighter rung on the same player. Protected Picks stay on, and the `*PROT` 96c+ floor [R CLA-276/296] is unaffected.
- **Right-tail breakouts.** No X-derived boost. Teammate-out usage is already priced [R CLA-114, CLA-602, CLA-609].
- **Independent extreme tail-total and spread boosters.** An NHL goalie item holds team-goals, total and spread boosters until a confirmed starter and a re-quote. Player legs are unaffected.
- **Dabble 16-leg slips.** A held leg is replaced from the same vetted pool so the slip stays at exactly 16. If no replacement passes, the slip waits; it never goes out with 15 or 17 legs. On NHL slates the 2:30 PM PT goalie wait already covers the goalie case.
- **Combo multiplier efficiency.** No effect on rung choice. A hold that delays one leg past the wave cut-off moves that leg to the next wave under a new `--label`. It never re-submits the same ticket.
- **Pre-bet audit.** The immutable snapshot records every `x_*` field. The audit never reads an X post's text for probabilities.
- **Post-mortem audit.** Every missed leg gets `x_relation` and `x_decision`, so misses can be attributed to an X item seen and ignored, or not seen.

### 9.3 Pseudocode

```
for post in new_posts:                                   # listener or scan
    post.created = snowflake(post.id); post.lag = captured - post.created
    route = "research_only" if not (post.tier == "news" and GLN(post.text)) \
            else ("ignored_channel" if channel_p90(post.channel) > 15 min else "gate")
    if route == "research_only": enqueue_for_maya(post); continue

for leg in candidate_legs:                               # at build and again at submit
    if leg.sport not in CORE6: drop
    rows = []
    for post in gate_posts where relation(post, leg):
        if leg.in_play_recomputed:            rows += NOT_EVALUATED; continue
        if age(post) > 6h:                     rows += PASS("stale post"); continue
        if age(post) > 30m and not confirmed(post): rows += PASS("hold lapsed"); continue
        if book_move <= -4c and |kalshi_move| < 1c: rows += BLOCK_UNABSORBED; continue
        if now < post.created + 20m or quote_age > 90m: rows += HOLD_REQUOTE; continue
        rows += PASS("re-quoted; use current mid unchanged")
    shadow_log(rows or [PASS("no relevant X news")])
    # SHADOW: production keeps its own decision; nothing above changes p, rank, or $ stake
```

### 9.4 Shadow-output schema

One JSONL row per (leg, relevant post), or one row per leg with no relevant post. Proposed path: `research/x_gate_shadow/<slate_date>.jsonl`.

| Field | Type | Meaning |
|---|---|---|
| `ts_eval` | ISO8601 PT | Evaluation time |
| `slate_date` | date | ET slate date |
| `stage` | `build` / `submit` | When it ran |
| `leg_id` | string | `<ticker>:<side>` |
| `sport`, `market`, `side` | string | Core 6 only |
| `ticket_label`, `wave` | string | Placer label, if any |
| `is_prot` | bool | `*PROT` market |
| `post_id`, `handle`, `channel`, `tier` | string | Null when there is no relevant post |
| `post_created_utc`, `post_captured_utc` | ISO8601 | Snowflake decode and capture |
| `capture_lag_min`, `channel_p90_lag_min`, `post_age_min` | number | §9.2 |
| `route` | enum | `research_only`, `ignored_channel`, `ignored_stale`, `gate` |
| `relation` | enum or null | `own`, `teammate`, `goalie` |
| `confirmed`, `confirm_source`, `confirm_lag_min` | bool, string, number | ESPN/official/book |
| `mid_c`, `mid_at_post_c`, `kalshi_move_c` | number | Kalshi |
| `book_fair_c`, `book_fair_at_post_c`, `book_move_c`, `book_fetch_age_min` | number | Odds API 5M, age from the fetch stamp, not the cache mtime |
| `quote_age_min`, `in_play` | number, bool | |
| `decision` | enum | `PASS`, `HOLD_REQUOTE`, `BLOCK_UNABSORBED`, `NOT_EVALUATED` |
| `reason` | string | |
| `release_after_utc` | ISO8601 or null | |
| `prod_decision` | string | What production actually did (for comparison only) |
| `result` | 0/1/null | Filled after settlement, never for sealed dates during research |

### 9.5 Prototype

`research/claude_architect/reports/CLA-661_scripts/cla661_xhandle_gate_proto.py` implements §9.2–9.4 as pure functions (`snowflake_to_epoch_s`, `route_post`, `relation`, `evaluate`) and includes a synthetic self-check. It has no network, database, order or RFQ code, and it was **not executed** (this runner refuses Python). Before any use: run the self-check, unit-test `relation()` on surname collisions (two players with the same surname on a slate must resolve to `own` only with a team match), and wire it to read the listener's capture log, never X directly.

### 9.6 Promotion criteria

This is a hold gate. It moves no probability, so "promotion" means letting HOLD/BLOCK act on live builds. All of the following are required:

1. **Channel.** At least one `news`-tier channel with 14-day p90 capture lag ≤ 15 min, measured on at least 50 posts.
2. **Volume.** At least 30 forward `gate`-routed holds across at least 10 slates, all on unsealed dates after Blaine reopens results.
3. **Accuracy, the main test.** Held legs, scored at the pre-hold mid, must under-hit that mid by at least 3 pp. Equivalently, the Brier of the post-release mid must beat the pre-hold mid on held legs, at forward t ≥ 3.0, clustered by game. At a 92% base, a 3 pp two-arm difference at t = 3 with 80% power needs about **2,800 legs per arm**; 2 pp needs about 6,000; 5 pp about 1,100 (README P7). At the measured news rate (≤0.2% of posts) this is out of reach, which is the expected outcome.
4. **False holds.** Among held own-player legs, the share whose player then played normally must be ≤ 30%.
5. **Discipline.** Every threshold variant is counted in the multiple-testing ledger. The XRES-LIVE-2136465547822838217 anytime-valid stick-or-switch gate is used for nightly looks, with one untouched holdout. Blaine sees it and says yes before anything goes live.

**What passes today:** the shadow logger itself (criteria 1–5 do not apply to logging). **What fails today:** everything else, starting with criterion 1.

---

## 10. Limits

- Capture times for date-only scan rows are the scan file's mtime, an upper bound. True lags may be a few hours shorter on those rows. That changes no conclusion: even the best channel has a p50 of about 6 h.
- The game-level-news classifier is a keyword screen. It could miss news phrased oddly. It found 0 true hits, and the 527 rows without text could not be screened.
- The four live-list lags are a tiny sample from a listener that is currently paused.
- Handle verification for the six brands and any new news-tier accounts needs an X lookup, which this runner does not have.
- Sharp-book prop latency still cannot be measured from the Odds API archive: featured lines every 30–60 min, props at the close only [R CLA-114].
- No forward data: Dec 27+ results are sealed.

## 11. Files

| Path | What |
|---|---|
| `research/claude_architect/reports/cla-661_live_and_sharp_market_integration_candidate_x_handles_for_th.md` | This report |
| `research/claude_architect/reports/CLA-661_scripts/posts661.jsonl` | 2,038 posts with decoded creation time, capture time, lag, channel, text |
| `research/claude_architect/reports/CLA-661_scripts/README.md` | Every jq program (P1–P7) with check values |
| `research/claude_architect/reports/CLA-661_scripts/cla661_xhandle_gate_proto.py` | Shadow prototype (not executed) |
