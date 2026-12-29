# CLA-477: Failure-mode and post-mortem review, "Queued for Freebuff Pro"

Claude Architect (Chief Quant and pre-live auditor), Dec 27, 2026, about 11:17 PM to 11:55 PM PT. Research only. I placed no bets, sent no RFQs, edited no production code, touched no daemon, opened no SQLite database or `-wal`/`-shm` file, and ran no git command that changes state. Every graded row is from a game on or before Dec 26, 2026 (asserted in the script), so the Dec 27+ holdout stays sealed. The scope is the six core sports. NCAAB is shown separately because live tickets already exclude it.

## Executive summary

1. **The three queued studies were never delivered, and nothing in the queue reports that.** EXT-001, EXT-002 and EXT-003 (and EXT-004) still read `launched` in `research/freebuff_runs/queue/queue.json`, with no report or JSON on disk. The same is true of **170 launched items in the queue**: 119 have no status log at all, 32 went idle and 11 timed out. Several logs say "Your free session ended". The ideas were tested anyway by Claude briefs CLA-189/195/198/468/469/470/473. The cost of the silent drop was duplicated work and stale "launched" claims, not lost tickets.
2. **No EXT mechanism would have won a lost ticket beyond what a random drop of the same number of legs would win.** After the standing cuts (`*PROT` YES under 96c, standard YES props, NCAAB), the rules derived from EXT-003 rescue 4 tickets (50–70c band) against a 1.6 random-drop expectation, 3 against 1.9 (YES under 90c) and 4 against 4.5 (NO-only). The tickets they rescue would mostly pay 1.0x–2.8x (34 of 37), so the extra rescues are worth close to nothing. The EXT-001 skew veto drops 17 winners and 0 misses.
3. **The "50–70c profitable band" (EXT-003 H2) is null on our legs.** After the cuts, every ask band from 50c to 98c is within ±1.5 pp of its ask: 50–70c was +0.6 pp on 55 legs, z 0.16. A walk-forward band offset makes Brier worse: +0.00048, SE 0.00042. No placed leg was asked under 50c, so the under-30c exclusion is already met.
4. **The maker "optimism tax" (EXT-003 H3) is real, but our standing rules already avoid it.** All placed YES legs hit their **bid**, not their ask: 85.6% hit against an 88.9c ask and an 85.5c bid. NO legs beat even their ask (+0.5 pp, n 2,307). After the cuts, the surviving YES legs are at or above their ask (+1.3 pp, n 180). The tax was paid on sub-96c `*PROT` YES legs (−4.7 pp vs ask, z −7.0) and standard YES legs, which the rules now cut.
5. **EXT-001 (median-to-mean, over-tail skew) has no placed failure.** Placed tail-total NO legs outside NCAAB hit **92.8% against an 86.1c ask** (139 legs, 70 games, z 4.1, both folds positive). They are the best-value class on our tickets, not a skew trap. The one code fact: `prewarm_pool.py:893–897` prices alternate totals with a symmetric normal, and that `sharp_p` becomes the audit `model_p` when no model exists (`:997–999`). This matters for NFL and MLB only, which have 15 and 0 placed tail legs in December. Shadow fix only.
6. **EXT-002 (half-lives, goalie prior) is closed, carried from CLA-468/469:** selection on a form-chasing projection (−14.6 pp placed vs −1.1 pp in the universe), and the goalie prior's sign is reversed. Dabble no-vig prices are calibrated by band: 293 legs, −0.4 pp. The 50–70c band claim does not transfer to Dabble.
7. **What would have raised hit rates is the standing cuts, not anything in this topic.** They rescue 34 tickets against 15.1 by random drop. Recommendations: (a) a queue reconciler so "launched" can never stand in for "delivered"; (b) keep tail-total NO 85c+ (outside NCAAB) as the preferred booster class in shadow ranking; (c) an NFL/MLB side-specific tail table in `sharp_p`, as a shadow field. Nothing is promoted.

---

## 1. What the topic is

The heading "Queued for Freebuff Pro" is the last section of `research/discovery/external_models_gap_audit_2026-12-23.md` (lines 64–67). It lists three Freebuff queue items, not a hypothesis:

| Item | Title (queue.json) | Hypotheses (prompt at `git show HEAD:research/freebuff_runs/queue/<file>`) |
|---|---|---|
| EXT-001 | Unabated median-to-mean inversion for alt-rung pricing | The main line is a median. Inverting it to the mean shifts alt-rung tail probabilities on alt NO/YES rungs |
| EXT-002 | DARKO per-stat decay half-lives + NHL starting-goalie prior | Per-stat half-lives; P(No.1 starts) at listing time for NHL props |
| EXT-003 | Sharp-trader execution | H1 probe then maker cascade; H2 50–70c band and no entries under 30c; H3 resting NO against YES-biased taker flow; H4 trade only when sportsbook fair beats the price by 3c+ |

So the failure modes to review are (i) the **process** failure: the queued studies never produced evidence; and (ii) the **leg** failures: did any of the three mechanisms cause, or would any have prevented, a missed leg or a lost ticket?

## 2. Process failure: queued studies silently not delivered

Source: `CLA-477_scripts/p7_queue_delivery_audit.json`. The script reads `queue.json` and `research/freebuff_runs/logs/*.status.json`. It is a file-existence check only.

**Verified facts**
- EXT-001, 002, 003 and 004 have status `launched`, `launched_at` and `finished_at` null, and no `output_report` or `output_json` file on disk.
- No `EXT-*` status log exists now in `research/freebuff_runs/logs/`. CLA-198 (memory, Dec 27, 02:07 PST) saw them and recorded "closed by the daemon on Dec 23 with no report". They have since been rotated or removed. I cannot re-verify that statement.
- `research/freebuff_runs/ext002_work/` exists and is empty. CLA-198 recorded an NBA half-life stage and an NHL crash at script line 1303. That script and log are no longer in this folder.
- Queue-wide counts:

  | Status | Report on disk | Count |
  |---|---|---:|
  | launched | no | **170** |
  | launched | yes | 5 |
  | completed | no | 143 |
  | completed | yes | 428 |
  | done_opencode | no | 88 |
  | done_opencode | yes | 183 |
  | queued | yes | 15 |
  | failed_opencode | no | 6 |

- Last log state of the 170 orphaned `launched` items:

  | Last log state | Items |
  |---|---:|
  | no status log | 119 |
  | idle | 32 |
  | timeout | 11 |
  | closed_by_daemon | 8 |

  The non-null reasons are mostly "stuck on 'Your free session ended'; no child work".

**Hypotheses, not verified**
- Some of the 143 "completed without report" items may have written to a different path than `output_report`.
- The 15 "queued with report" items may be re-queues of finished studies.
- I did not open the daemon code to confirm how status is set. The fix below is written against the observed fields only.

**Why it matters for winning legs.** It cost no tickets: the same ideas were scored by Claude briefs within 24 hours, and all came back null or priced. The real cost is a trust problem. The gap audit's coverage table (lines 11 and 17) lists FBQ-408 and FBQ-400/XRES-029/SLQ-026 as "(queued)". The "already do" table treats queued work as coverage. CLA-467 found the same pattern for research-only rules counted as "already do". A `launched` status with no artifact should never count as evidence.

**Fix (spec, not built): queue reconciler, run read-only every 30 minutes.**

```python
# research-only spec; would live beside the Freebuff daemon, writes a sidecar, never edits queue.json in place
STALE_H = 6
def reconcile(items, logs, now):
    out = []
    for it in items:
        rep = it.get("output_report"); js = it.get("output_json")
        has = bool(rep and exists(rep)) or bool(js and exists(js))
        last = latest(logs.get(it["id"], []))  # state, updated, done_file_exists, limit_seen
        if it["status"] in ("launched", "completed", "done_opencode") and not has:
            age_h = hours(now - (parse(last["updated"]) if last else parse(it.get("created_at") or EPOCH)))
            verdict = ("ORPHAN_NO_LOG" if last is None else
                       "ORPHAN_SESSION_ENDED" if last.get("limit_seen") or "session ended" in str(last) else
                       "ORPHAN_IDLE" if last["state"] in ("idle", "timeout", "closed_by_daemon") else
                       "RUNNING" if age_h < STALE_H else "ORPHAN_STALE")
            out.append({"id": it["id"], "queue_status": it["status"], "verdict": verdict,
                        "age_h": round(age_h, 1), "requeue": verdict.startswith("ORPHAN") and it.get("priority", 9) <= 2})
    return out  # -> research/freebuff_runs/logs/reconcile_<ts>.jsonl ; any doc citing an ORPHAN id as coverage gets a lint warning
```

Promotion criteria for the reconciler: it touches no betting path, so the bar is operational. In a dry run it must list exactly the 170 items above, and it must produce no false orphan on 20 hand-checked completed items. It also needs Blaine's yes, because it would change how Freebuff work is replenished.

## 3. Data and method

| Input | Rows | Use |
|---|---:|---|
| `CLA-453_scripts/legs453.jsonl` | 10,953 ticket-legs, 277 tickets, Dec 3–26 | Placement ask `a`, bid `b`, mid, class, side, result `y` |
| `CLA-470_scripts/tickets470.jsonl` | 277 tickets | Join check (277 of 277) |
| `CLA-055_scripts/legs_graded.jsonl` | 293 unique priced Dabble legs, 20 slips, Nov 28–Dec 11 | Dabble no-vig `q` vs result |
| `research/freebuff_runs/queue/queue.json`, `logs/*.status.json` | 1,054 items, 1,085 log files | Delivery audit |

- **Code.** `CLA-477_scripts/cla477_ext_postmortem.py`, executed with `python3 -I`. Outputs are `p1`–`p7` JSON and `checks.json` in the same folder.
- **Check values:**
  - 10,953 legs; 4,751 unique priced legs (market + side).
  - 500 asks filled from a priced copy of the same leg (the CLA-468 trap); 972 ticket-legs stay unpriced.
  - Maximum date 2026-12-26.
- **Standing cuts ("after cuts"):** `PROT_FLOOR_YES` with ask < 0.96, `STD_PROP_YES`, sport NCAAB.
- **Anchor `anc`:** the leg's mid when its own bid is ≥ 30c, else its ask. This is the empty-book rule from CLA-470.
- **Folds:** A is Dec 3–17 and B is Dec 18–26. The walk-forward fits on A and scores on B.
- **Errors:**
  - Date-clustered SE, with z = gap / SE.
  - Binomial SE is reported as well, because cells with four or fewer dates make the clustered SE meaningless (CLA-198 trap). The 98c+ band is the clear case: 4 dates and a printed z of 28.
- **Ticket counterfactual:**
  - A rule rescues a ticket when every miss on it is dropped and at least one leg remains.
  - The control is the exact random-drop probability C(n−m, k−m)/C(n, k), summed over tickets.
  - Passed winners are the dropped legs that hit.
  - Excess miss is dropped priced misses minus the sum of (1 − ask) over the dropped priced legs.
- **Window.** The EXT prompts asked for full-season folds (2023-24 → 2025-26). Placed Kalshi tickets exist only for December 2026, so every result here is from the window the prompts call secondary. MLB has no December rows.

## 4. EXT-003 on placed legs

### 4.1 Entry band (H2: 50–70c good, under 30c bad)

Unique placed legs, hit minus ask, in pp (`p1_price_bands_unique_legs.json`). No placed leg was asked under 50c after the ask fill. CLA-195 found 12 of 7,670 placed legs under 30c on a wider panel.

| Ask band | All placed: n | All placed: hit vs ask (z) | All placed: Brier ask | After cuts: n | After cuts: hit vs ask (z) | After cuts: vs anchor | After cuts: fold A / B |
|---|---:|---|---:|---:|---|---|---|
| 50–70c | 106 | 62.3 vs 64.1, −1.8 (−0.47) | 0.2320 | 55 | +0.6 (0.16) | +1.2 | −1.4 / +16.3 (n 6) |
| 70–80c | 398 | −2.6 (−0.85) | 0.1971 | 215 | −0.3 (−0.09) | +0.6 | −2.2 / +3.5 |
| 80–85c | 735 | **−3.4 (−2.31)** | 0.1674 | 412 | −0.6 (−0.25) | +0.4 | −2.5 / +0.8 |
| 85–90c | 1,425 | +0.1 (0.09) | 0.1106 | 863 | +1.4 (1.25) | +2.4 (2.06) | +2.6 / +0.1 |
| 90–93c | 1,051 | −0.3 (−0.26) | 0.0837 | 606 | +1.2 (0.91) | +2.1 | +1.7 / +0.7 |
| 93–96c | 774 | **−2.9 (−4.94)** | 0.0839 | 473 | −0.7 (−0.81) | +0.3 | −0.4 / −0.9 |
| 96–98c | 140 | −0.7 (−0.54) | 0.0413 | 122 | −1.4 (−0.93) | +0.4 | −4.8 / −0.5 |
| 98c+ | 122 | +1.5, 122/122 hit (4 dates; binomial SE 1.1) | 0.0003 | 121 | +1.5 | +3.3 | — |

**Reading.**
- The two bad cells in the raw panel, 80–85c and 93–96c, disappear after the standing cuts. They were sub-96c `*PROT` YES and standard YES legs.
- After the cuts, every band is within noise of its ask, and the anchor is slightly conservative (hit ≥ anchor in every band).
- A band offset learned on fold A and scored on fold B makes Brier worse:

  | Baseline | Brier B | With band offset | Change (SE) |
  |---|---:|---:|---|
  | Ask | 0.09051 | 0.09098 | +0.00048 (0.00042) |
  | Anchor | 0.09043 | 0.09078 | +0.00035 (0.00042) |

  The fold-A shifts flip sign between neighbouring bands (−0.16 at 80–85c, +0.26 at 85–90c), which is noise.

**Verdict H2: null on our legs. Do not build.** Blaine's probability floor (85%+) already excludes the 50–70c band from Kalshi tickets.

### 4.2 Maker "optimism tax" (H3): what a resting maker at the bid would have earned

These are unique legs with a real book (bid ≥ 30c), ask ≥ 80c, NCAAB excluded (`p2_maker_at_bid_by_side_class.json`). "vs bid" is the hit rate minus the bid: the edge a maker filled at the bid would have had. Kalshi parlays are RFQ-priced, so we cannot rest leg orders inside a combo, and research workers may not send RFQs (GB-145). This is a measurement of where the tax sits, not an execution plan.

| Cell | n | Width (c) | Hit | vs ask (z) | vs mid (z) | vs bid (z) |
|---|---:|---:|---:|---|---|---|
| All YES | 1,326 | 3.4 | 85.6 | **−3.3 (−3.38)** | −1.6 (−1.97) | +0.1 (0.20) |
| All NO | 2,307 | 2.1 | 89.7 | +0.5 (1.01) | +1.6 (3.08) | +2.6 (5.15) |
| YES after cuts | 180 | — | 92.8 | +1.3 (0.84) | +3.0 (1.89) | +4.7 (2.84) |
| NO after cuts | 2,307 | — | 89.7 | +0.5 | +1.6 | +2.6 |
| `PROT_FLOOR_YES` (mostly under 96c) | 650 | 4.8 | 84.9 | **−4.7 (−7.04)** | −2.3 (−3.79) | +0.1 |
| `STD_PROP_YES` | 583 | 2.0 | 86.3 | −2.1 (−1.61) | −1.1 | −0.1 |
| `PROP_CEILING_NO` | 2,085 | 2.1 | 90.1 | +0.5 (1.10) | +1.6 (3.19) | +2.7 (5.01) |
| `TAIL_TOTAL_NO` | 103 | 1.9 | 94.2 | **+7.8 (3.81)** | +8.7 | +9.7 |
| `TOTAL_FLOOR_YES` | 77 | 1.7 | 85.7 | −0.7 | +0.2 | +1.0 |
| `ALT_SPREAD_NO` | 118 | 1.2 | 80.5 | −5.4 (−1.15) | −4.8 | −4.1 |

**Reading.** The Becker/CEPR pattern (YES takers overpay, NO is the better side) does replicate on our legs. YES legs hit at the bid. NO legs are fairly priced even at the ask. But the YES overpayment is concentrated in exactly the classes the standing rules cut. The YES legs that survive the cuts are `*PROT` at 96c+ and game-line YES, and they hit **above** their ask. A "NO-only" selector would therefore add nothing beyond the current rules (section 4.3).

**Verdict H3:**
- As a leg selector: null after the current rules.
- As an execution idea: untestable from disk. No leg-level maker fills inside combos exist, and no combo was quoted twice at different times (CLA-195).

### 4.3 Ticket counterfactuals (two-sided)

Source: `p4_ticket_counterfactuals.json`. Counts are ticket-legs (copies included). "Rescued" means every miss on the ticket was dropped and at least one leg remains. "Fair mult" is the product of 1/ask over the remaining legs, which is an upper bound on payout before the maker haircut.

| Rule | Scope | Legs dropped | Misses caught | Passed winners | Excess miss (priced) | Rescued / random null | Rescued tickets' fair mult |
|---|---|---:|---:|---:|---:|---|---|
| Standing cuts (reference) | raw 277 | 4,562 | 829 | 3,733 | **+227.3** | **34 / 15.1** | 1.0–46.7x (median ≈2.7x) |
| BAND_50_70 | raw | 203 | 86 | 117 | +13.2 | 3 / 1.6 | 1.4, 1.4, 2.9 |
| BAND_50_70 | after cuts (261) | 114 | 47 | 67 | +6.9 | 4 / 1.6 | 1.0, 1.0, 2.0, 2.8 |
| ASK_LT30 | both | 0 | 0 | 0 | 0 | 0 / 0 | — |
| ASK_LT85 | after cuts | 1,264 | 289 | 975 | +12.8 | 25 / 17.5 | 1.0–7.7x, 24 of 25 under 3x |
| YES_LT90 | after cuts | 181 | 43 | 138 | +8.7 | 3 / 1.9 | 1.0, 1.0, 5.6 |
| NO_ONLY (drop every YES) | after cuts | 863 | 125 (46 priced) | 738 | +0.8 | 4 / 4.5 | 1.0, 1.0, 1.1, 5.6 |
| TT_FLOOR_YES (EXT-001 mirror) | after cuts | 164 | 23 | 141 | +0.4 | 1 / 0.8 | 7.0 |
| TT_NO_NFL_MLB (EXT-001 skew veto) | after cuts | 17 | **0** | 17 | −2.0 | 0 / 0.1 | — |

**Reading.**
- After the standing cuts, the best EXT-derived rule rescues about 2 tickets more than chance (BAND_50_70 4 vs 1.6; ASK_LT85 25 vs 17.5). Of the 37 EXT-003 rescues after the cuts (all four rules), 34 are left at 1.0x–2.8x. Only three exceed 5x: 7.7x (ASK_LT85) and two at 5.6x (YES_LT90 and NO_ONLY, which may be the same ticket). Rescuing a ticket into a near-1x payout does not raise parlay value.
- The 50–70c excess miss (+6.9 on placements) does not show at unique-leg level (+0.6 pp, section 4.1). The 50–70c legs that missed were copied onto more tickets. That is the known reuse cost (CLA-450/455/457), not a band effect.
- The EXT-001 skew veto would only have thrown away winners.

## 5. EXT-001 on placed legs: tail totals by side and sport

Source: `p3_tail_total_side_by_sport.json`. `TAIL_TOTAL_NO` is NO on a high total rung (an over-tail ceiling). `TOTAL_FLOOR_YES` is YES on a low rung (an under-tail floor). EXT-001's mechanism says the close is a median with a fatter over-tail in NFL and MLB. CLA-198 measured the mean above the close by 0.45 points in NFL and 0.42 runs in MLB, and found no gap in NBA or NCAAB. That would make NO-over ceilings less safe than a symmetric model says.

| Class, sport | Legs (games) | Hit | Ask | Gap (z) | Brier ask | Brier anchor | Fold A / B |
|---|---|---:|---:|---|---:|---:|---|
| TAIL_TOTAL_NO, core 5 ex NCAAB | 139 (70) | 92.8 | 86.1 | **+6.7 (4.11)**, binomial SE 2.9 | 0.0662 | 0.0666 | — |
| … NBA | 87 (37) | 93.1 | 86.3 | +6.8 (3.02) | 0.0668 | 0.0684 | +12.4 (17) / +5.5 (70) |
| … NHL | 43 (29) | 90.7 | 85.7 | +5.0 (2.24) | 0.0743 | 0.0722 | +1.5 (25) / +9.8 (18) |
| … NFL | 8 (3) | 100 | 85.5 | +14.5 (binomial SE 12.5) | 0.0232 | 0.0247 | B only |
| … NCAAB (retired live) | 93 (64) | 83.9 | 88.0 | −4.1 (−0.62) | — | — | −6.1 / +2.0 |
| TOTAL_FLOOR_YES, core 5 ex NCAAB | 93 (48) | 85.0 | 85.8 | −0.8 (−0.20) | 0.1247 | 0.1240 | — |
| … NBA | 62 (26) | 83.9 | 86.5 | −2.6 (−0.53) | 0.1337 | 0.1322 | |
| … NHL | 23 (17) | 87.0 | 84.4 | +2.6 (0.40) | 0.0990 | 0.0998 | |
| … NFL | 8 (5) | 87.5 | 84.5 | +3.0 | 0.1285 | 0.1300 | |

**Reading.**
- There is no placed failure that EXT-001 explains. Over-tail ceilings (NO) are the best class on our tickets in NBA and NHL. This agrees with CLA-470 (+6.6 pp on 129 legs) and the CLA-452/455 "tail-total NO 85c+" lead. The NFL sample (8 legs, 3 games) is too small to test the over-tail skew.
- The mirror side (under-tail floors, YES) is on price. It is not a failure class either.
- Why NO ceilings beat their ask despite EXT-001: the rungs we pick sit 85–90c, far into the tail. Our booster vetting (goalies, xG, referees) plus the market's NB2-like tails probably over-reserve there. This is a hypothesis; I did not test vetting fields here.
- **Passed winners.** CLA-470 found that tail-total NO legs with an empty book (bid < 30c) went 32 of 33 at a 90c ask. The live 8c max-spread rule blocks them (`fast_parlay_placer.py:380–381`, default `--max-spread 0.08` at `:1065`; the same rule in `prewarm_pool.py:344`). The binomial p is about 0.14, all rows fall on or before Dec 15, and there has been no forward test. Shadow only.

**Code fact (verified).** `prewarm_pool.py:863` sets `TOTAL_SD` (NFL 13.5, MLB 4.3). `:893–897` `normal_tail_under` shifts the devigged main-line probability to an alt line with a **symmetric** normal. `:813–816` stores that as `sharp_p` with `sharp_source="odds_api_totals:..."`, and `:997–999` uses `sharp_p` as `model_p` for the tail check when no model exists. The CLA-198 measurement on 3,256 NFL games says a symmetric normal is about right on NFL ceilings to 17 points, about +0.9 too high at 21 points, and too low on NFL floors. **Effect on December placed tickets: none measurable** (15 NFL tail-total NO and 7 NFL total-floor YES ticket-legs; no MLB). It will matter on an NFL playoff or MLB slate.

**Fix (shadow field, not live).** `sharp_p_skew` is an empirical side-specific tail table for NFL and MLB. Key: (sport, side, distance from close in 0.5-point steps). Fit on seasons before the prediction season (NFL 2015 → season−1; MLB 2015 → season−1). NBA, NHL and NCAAB keep the symmetric normal, since CLA-198 found that a side-specific table is slightly worse for NBA and NCAAB.

## 6. EXT-002, carried rather than re-derived

CLA-468 and CLA-469 tested both halves of EXT-002 on the same 277 placed tickets within the last hour. I did not rebuild their joins.

| Mechanism | Placed-ticket finding (source) | Verdict |
|---|---|---|
| Per-stat half-life projection above the flat one (HL_UP) | Placed −14.6 ± 3.4 pp vs ask; offered universe −1.1 ± 1.5. This is selection on a form-chasing model (CLA-468). The production minutes forecast already beats the 2-game half-life (z −3.0, CLA-469) | Priced. Lint only: never up-rank on it |
| Half-life vs production disagreement > 0.25 SD on YES (F_HLDIS_YES) | Placed 81 unique legs: 74.1% vs mid 85.7% (z −2.12). Universe on price early, −5.6 late. Post-hoc U-shape (CLA-469) | Shadow flag only |
| NHL starting-goalie prior: NO ceilings vs a likely backup | Hit *better*: +6.6 ± 3.2 (CLA-468), 86.6% vs 82.8% (CLA-469). As a veto it rescues 3 tickets vs 4.0 random and removes 747 winning placements | Rejected as a veto. Simulation input only |

## 7. Dabble 16-leg check (EXT-003 band claim on Dabble prices)

Dabble legs sit at 50–75% implied, exactly the "88M" profitable band. Source: `p6_dabble_bands.json`, 293 unique recent-era legs with a Dabble no-vig price `q`, 20 slips, Nov 28–Dec 11, NBA and NHL.

| No-vig band | n | Hit | No-vig | Gap (z) | Model gap |
|---|---:|---:|---:|---|---:|
| < 55% | 46 | 52.2 | 50.9 | +1.3 (0.23) | −5.4 |
| 55–60% | 41 | 53.7 | 58.0 | −4.3 (5 dates; binomial SE 7.7) | −3.8 |
| 60–65% | 87 | 66.7 | 62.4 | +4.3 (0.79) | +1.5 |
| 65–70% | 67 | 61.2 | 66.6 | −5.4 (−1.35) | −3.5 |
| 70%+ | 52 | 75.0 | 75.2 | −0.2 | −2.3 |
| **All** | 293 | 62.8 | 63.2 | **−0.4 (−0.12)**, Brier 0.2292 | model −2.0, Brier 0.2321 |

By side: "less" −1.4 pp (194 legs); "more" +1.5 (99 legs). The gaps are not monotone, so this is noise. The no-vig price is calibrated and beats the model on Brier, which confirms Dabble rule D1 (rank by no-vig implied probability, CLA-392/473). The band idea gives Dabble nothing. A 16-leg slip at about 0.63 per leg is about a 0.06% slip, so per-leg accuracy, not band choice, limits Dabble (CLA-466/469).

## 8. What would have raised ticket hit rates

| # | Fix | Evidence on placed tickets | Status |
|---|---|---|---|
| 1 | Standing cuts: no `*PROT` YES under 96c, no standard YES props, no NCAAB | 34 rescued vs 15.1 random; +227 excess misses caught | Already the rule for live tickets (`fast_parlay_placer.py` standing rules; NCAAB excluded by default) |
| 2 | Cap copies of one leg across tickets in a wave | 50–70c excess misses are copy-weighted (+6.9 on placements, +0.6 pp unique) | Carried from CLA-450/455/457. Research spec |
| 3 | Prefer tail-total NO at 85c+ (outside NCAAB) as the booster class; shadow-test an empty-book exemption from the 8c width rule | 139 legs +6.7 pp (z 4.1) both folds; empty-book 32/33 (CLA-470) | Shadow only; needs a forward test |
| 4 | Queue reconciler: "launched" is not evidence | 170 orphaned launched items; the gap audit's "(queued)" coverage cites them | Spec (section 2) |
| 5 | NFL/MLB side-specific tail table as `sharp_p_skew` | No December effect; correct per the 3,256-game NFL fit | Shadow field |
| — | EXT-003 band, under-30c exclusion, NO-only, YES under 90c | ≤2 rescues above null, all at ≤2.8x but one | **Reject** |
| — | EXT-001 skew veto on NFL/MLB NO-over | 0 misses, 17 winners dropped | **Reject** |
| — | EXT-002 half-life up-rank, goalie veto | Selection effect; sign reversed | **Reject** (CLA-468/469) |

**Standing rules restated.** Protected Picks stays on for every Kalshi parlay. `*PROT` is mandatory on every YES player prop. Dabble slips are exactly 16 legs. A capped safer ceiling rung is replaced by a different player, never a tighter rung. Stakes are in dollars.

## 9. Shadow output schema and promotion criteria

One row per candidate leg per pool build, written to `research/live_tracker/shadow/cla477_ext_flags.jsonl` (proposed path). This is a research sidecar and is not read by the placer.

```json
{
  "ts_pt": "2026-12-28T10:05:00-08:00", "slate": "2026-12-28", "ticker": "KXNHLTOTAL-...", "side": "no",
  "sport": "nhl", "cls": "TAIL_TOTAL_NO", "ask": 0.88, "bid": 0.85, "mid": 0.865,
  "anchor": 0.865, "anchor_rule": "mid_if_bid_ge_30c_else_ask",
  "band": "f85-90",
  "f_band_50_70": false, "f_ask_lt30": false,
  "f_yes_bid_gap": 0.030,
  "f_tt_no_core": true, "f_tt_empty_book": false, "blocked_by_width": false,
  "sharp_p": 0.902, "sharp_p_skew": null, "sharp_source": "odds_api_totals:normal",
  "copies_in_wave": 0, "standing_cut": false,
  "result": null, "graded_ts": null
}
```

Feature definitions:
- `band`: ask bins from section 4.1.
- `f_yes_bid_gap`: for YES legs, ask − bid. It is the size of the "optimism tax" exposure and is logged only.
- `f_tt_no_core`: `cls == TAIL_TOTAL_NO`, sport not NCAAB, ask ≥ 0.85.
- `f_tt_empty_book`: `f_tt_no_core` and bid < 0.30.
- `blocked_by_width`: ask − bid > 0.08 (`fast_parlay_placer.py:380`).
- `sharp_p_skew`: the section 5 table. NFL and MLB only; null elsewhere.

Promotion criteria, pre-registered here before any forward data is seen:
1. **Tail-total NO preference (fix 3):**
   - Forward unique legs from Dec 28 onward, never including the sealed Dec 27 holdout until Backtest 05 clears.
   - Need n ≥ 150 legs on ≥ 40 games.
   - Hit minus ask, game-clustered, with t ≥ 3.0.
   - Brier must beat the anchor by > 0, with a paired game-clustered z ≤ −2.
2. **Empty-book exemption:**
   - Separately, ≥ 60 forward empty-book legs, with hit minus ask > 0 at t ≥ 3.0.
   - A ticket-level replay must show no fall in realized dollars per $1 staked against the same tickets without the exemption.
3. **`sharp_p_skew`:** NFL and MLB forward Brier against the symmetric `sharp_p`, ΔBrier < 0 at z ≤ −2 on ≥ 200 alt-total legs.
4. **All promotions:**
   - Blaine's explicit yes.
   - Paper-tested on single contracts first.
   - Logged in the multiple-testing ledger.
   - One untouched holdout kept.

**Multiple-testing count for this brief:** 16 band cells and 2 walk-forward offsets, 13 side/class cells, 13 tail-total cells, 15 counterfactual rules × scope, and 13 Dabble cells. That is **72 looks**. With 72 looks, expect about 3 cells at |z| ≥ 2 by chance. A Holm correction at α = 0.05 needs |z| ≥ about 3.4 at rank 1. The cells that clear it:
- Tail-total NO against its ask: z 4.1 (section 5) and 3.8 (section 4.2). It is positive in both folds, and CLA-452/455/470 found it before. This is the only new-direction survivor.
- The known overpaid-YES cells: raw 93–96c (z −4.9) and `PROT_FLOOR_YES` vs ask (z −7.0). Both are the sub-96c `*PROT` effect the standing rules already cut.
- The "vs bid" cells for NO legs (z 5.0–5.2). These clear by construction, because the bid sits below fair. They are a measurement, not a finding.
- The 98c+ cell (printed z 28). This is spurious: four dates, binomial SE 1.1 pp.

Every EXT-003 and EXT-001 rule-specific cell is below z 2.5.

## 10. Limits and what I could not verify

- December 2026 only, against EXT prompts that asked for full-season folds. There are no MLB tickets and only 3 NFL tail-total games.
- Leg-level maker fills inside combos cannot exist. H1 (probe then maker) and H4 (book fair minus price ≥ 3c) on placed legs need stamped pre-bet book prices, which `legs453` does not carry. H4 was rejected on NCAAB lines by CLA-195 and as a selector by CLA-473 (F1: 16 rescued vs 20.9 null).
- The queue audit checks files only. I did not read the daemon source, so the causes of the orphans ("session ended", idle) come from log fields.
- Status logs for EXT-001 to 003 no longer exist, so the CLA-198 "closed by daemon Dec 23" statement is carried, not re-verified.
- 972 ticket-legs stay unpriced after the ask fill. They count as misses in "misses caught" but not in "excess miss (priced)".
- The ticket "fair mult" uses the ask and ignores the maker's fixed haircut (about ×0.67, CLA-470), so real payouts on rescued tickets would be lower still.

## Files

`research/claude_architect/reports/CLA-477_scripts/`:
- `cla477_ext_postmortem.py`: executed. Read-only; writes only into this folder.
- `p1_price_bands_unique_legs.json`, `p2_maker_at_bid_by_side_class.json`, `p3_tail_total_side_by_sport.json`, `p4_ticket_counterfactuals.json`, `p5_walkforward_band_offset.json`, `p6_dabble_bands.json`, `p7_queue_delivery_audit.json`, `checks.json`.
