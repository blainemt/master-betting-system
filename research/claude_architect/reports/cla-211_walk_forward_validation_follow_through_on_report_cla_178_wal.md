# CLA-211 — Follow-through on CLA-178: walk-forward validation of the revised "Practical rule from the experiments" (GB-145)

**Role:** Chief Quant & Pre-Live Auditor (Claude) · **Written:** 2026-12-27, 2:48–3:20 AM PT · **Mode:** research, spec and prototype only
**Parent report:** `research/claude_architect/reports/cla-178_walk_forward_validation_practical_rule_from_the_experiments.md` (revised rule "R178", rules R1–R8, section 9)
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. No database was opened, no quote request or order was sent, no production file was edited, nothing was committed.

---

## 0. Executive summary

1. **Verdict: the revised rule is still rejected as a way to raise leg hit rate; a corrected version (R211) is promoted to shadow as the pre-bet and post-mortem audit.** Nothing goes live. Standing rules are unchanged.
2. **The CLA-178 prototype has now been executed for the first time.** Its self-test passes, it ran over all 413 fully priced real tickets, and an independent Python re-derivation reproduces the parent report's headline numbers (560 / 413 / 44 tickets; rule replay 159 survived against 158.6 expected).
3. **Only one piece of the rule changes realized accuracy: the protected-floor threshold (R8).** Protected YES floors asked at 85–94¢ hit 84.4% (473 legs); at 95–99¢ they hit 97.4% (117 legs). Dropping the soft ones takes the count of surviving replayed tickets from 0.97 to 1.00 of what their asks imply and lifts the hit rate of the "90%+ set" from 91.9% to 92.7%. It rests on six dates, so it stays in shadow. Long tickets still under-return in dollars after every rule is applied ($0.61 per $1 at 24.5 legs); only short tickets (about 9 legs) return $1.00 per $1.
4. **"One leg per player" (R3) is rejected and replaced.** It did not improve ticket calibration (0.97 → 0.96) and the legs it keeps are no better than the ones it drops. Same-player dependence is structural: a YES floor plus a NO ceiling on the same stat survives 6.0 points less than the product of its asks (1,811 tracked pairs); cross-stat legs on one player survive slightly more than the product. No placed ticket has ever held a same-stat pair, so the replacement is a guard, not a change to current builds.
5. **The padding rule (R2) holds on a larger panel in all three date blocks**, but it is a cost rule. Legs with a cost ratio above 1.25 returned 0.971 of stake per leg against 0.992 for the rest. For calibration the leg's mid does all the work: flags add nothing once the mid is used.
6. **NO ceilings and tail-total boosters are untouched by the rule.** Admitted NO ceilings hit 91.2% at a 90.3¢ ask; tails hit 89.9% at 90.1¢. No rule offset beats the plain ask for either group.
7. **Dabble:** only one same-player pair exists across 78 graded 16-leg slips, so the rule has nothing to act on there.
8. **No forward data exists yet.** The parent's promotion tests need data from after Dec 27; the tracker has no graded results past Dec 25 and no ticket has settled since Dec 26. Section 9 gives a scoreboard of where each test stands and how many slates it needs.
9. **Not shown:** NFL (254 legs at 90¢+), NCAAF (32) and MLB (0) are too thin to pass or fail anything.

---

## 1. What this follow-through covered

CLA-178 left five things open. Each was picked up here.

| Open item in CLA-178 | Done here | Section |
|---|---|---|
| Prototype `cla178_rule_audit.py` "never executed" | Executed: self-test `PASS`; run over 413 real tickets; outcomes joined; shadow backfill written | 2, 3 |
| Revised rule R1–R8 was proposed but never replayed as a whole | Legs classed by R178 status; walk-forward offsets; ticket replay with R1+R2, +R3, +R8 | 3, 4 |
| R2 thresholds came from the same panel they were scored on | Re-scored on a larger tracker extract (31,103 legs) in three date blocks; walk-forward Brier against the mid; Dec 26 NHL holdout | 5 |
| R3 rested on one pooled correlation (0.133) | Split by pair type on tracked and placed legs; exact joint formulas tested | 6 |
| R8 rested on a first-appearance cut of placed legs; the twin quote was not taken at placement time | Band-by-date table; standard-series twin quote joined as of the placement second | 7 |

Promotion tests in CLA-178 section 9.5 require data collected after 2026-12-27. There is none (section 9), so no rule is promoted beyond shadow in this report.

## 2. Data, method and replication

### 2.1 Tooling

Python runs in this session (it was refused in the CLA-178 runner), so every number below comes from the four scripts in `CLA-211_scripts/`, run with `python3 -I`. Inputs are JSONL extracts written by earlier briefs; no database, parquet or network source was read.

| Source | Used for | Size |
|---|---|---|
| `CLA-175_scripts/tl.jsonl` | Graded real Kalshi combo ticket-legs, Sep 23 – Dec 26 | 18,202 rows, 561 tickets |
| `CLA-182_scripts/panel.jsonl` | Tracked legs with last pre-game bid and ask, Dec 3–25 (NBA props, NCAAB lines, NHL points) | 31,103 graded legs, 21 dates |
| `CLA-182_scripts/q.jsonl` | Every tracker quote, for the as-of-placement twin join | 220,855 quotes |
| `CLA-182_scripts/placed_status.jsonl` | Tracker mid at placement for placed legs | 4,334 legs |
| `CLA-197_scripts/nhl_dec26.jsonl` | Dec 26 NHL points legs graded from box scores (the only graded tracker legs after Dec 25) | 280 graded legs |
| `CLA-080_scripts/fills.jsonl` | Real fills by posted-multiple zone | 234 fills |
| `CLA-111_scripts/wf_slips.jsonl` | Dabble 16-leg slips | 78 slips |

### 2.2 Walk-forward design

- Folds by game date, as in the parent: F1 Nov 1–15, F2 Nov 16–30, F3 Dec 1–10, F4 Dec 11–20, F5 Dec 21–26 (October is burn-in). Tracked panel blocks: Dec 3–10, Dec 11–17, Dec 18–25.
- Every rule input (ask, bid, ticket leg list, twin quote) is taken at or before placement. Offsets for a leg dated D are `sum(hit − p) / (n + 200)` over strictly earlier dates.
- Thresholds are frozen at the CLA-178 values (85¢, 97.5¢, cost ratio 1.25, 95¢). None was re-tuned here.
- Standard errors are clustered by game date (legs, pairs) or slate (tickets).
- Unique legs are one row per market, side and R178 status, first appearance. This differs from the parent (market, side, independence flag), so group counts differ by 1–6%.

### 2.3 Replication of CLA-178

| Quantity | CLA-178 | This run |
|---|---|---|
| Core tickets / fully priced / slates | 560 / 413 / 44 | 560 / 413 / 44 |
| Tickets with every leg hit (fully priced) | 7 | 7 |
| As placed: survived / expected at asks | 7 / 14.8 | 7 / 14.8 |
| In-band legs, all kept | 53 / 55.5 | 53 / 55.8 |
| Rule replay (in band, highest ask per game) | 159 / 158.6 on 298 tickets | 159 / 158.6 on 298 tickets |
| Same replay, ties broken to the first-listed leg | — | 166 / 159.1 on 300 tickets |
| Same game, different player correlation | +0.002 (SE 0.005), placed | +0.0011 (SE 0.0015), tracked, 226,921 pairs |

Two defects surfaced:

- **Duplicate rows.** `tl.jsonl` repeats legs on 4 tickets (73 extra rows; two of the four are fully priced). They were removed here. The effect on the parent's totals is 0.3 expected wins in one row.
- **Tie-break sensitivity.** "Highest ask per game" has ties. Keeping the last-listed tied leg gives 159 wins; keeping the first-listed gives 166. Both are inside the slate-clustered error (3.2–3.7 points), and the parent's conclusion (a conforming ticket is calibrated) holds either way. The audit record should not be read to a precision finer than that.

## 3. The prototype, executed

`python3 CLA-178_scripts/cla178_rule_audit.py --selftest` prints `PASS`. Run over the 413 fully priced tickets (14,556 ticket-legs after de-duplication):

| Check | Result |
|---|---|
| Leg class against the CLA-175 table | 0 mismatches |
| `k_game` against the CLA-175 table | Differs on 708 of 14,556 ticket-legs. Cause: the table counts void legs in `k`, the prototype sees graded legs only. Not a prototype fault; at bet time both see every leg |
| Posted-multiple zones | SHORT 64, MID 77, LONG 161, XL 111 tickets |
| Ticket-leg flags | `BELOW_BAND` 4,498; `YES_PROP_NOT_PROT` 3,028; `SAME_PLAYER` 2,296; `PROT_FLOOR_SOFT` 1,795; `PAD_HIGH` 320; `NO_BID` on every leg (the ledger stores no bid) |

Limits found by running it: with no bid in the ledger, `kappa`, `WIDE_QUOTE` and `p_survive_mid` are null on every historical ticket, so the placed-leg backfill cannot test R2. `protected_picks` is not recorded per ticket and was set true. The backfill with outcomes joined is `CLA-211_scripts/combo_rule_audit_backfill.jsonl` (413 records).

## 4. Does the revised rule improve hit rate or calibration on placed legs?

### 4.1 Legs by R178 status

Status, first match wins: `R1_BELOW_BAND` (ask under 85¢), `R2_PAD_HIGH` (97.5¢+), `R8_PROT_SOFT` (protected YES under 95¢), `R3_SAME_PLAYER` (2+ legs on the player on that ticket), `ADMIT`. Test dates (Nov 1 – Dec 26), unique legs:

| Status | Legs | Dates | Mean ask | Hit | Hit − ask (SE) | Brier | Walk-forward Brier change with status offset (SE) |
|---|---|---|---|---|---|---|---|
| `ADMIT` | 4,013 | 36 | 90.3 | 90.8 | +0.5 (0.4) | 0.0828 | +0.00004 (0.00005) |
| `R3_SAME_PLAYER` | 708 | 14 | 91.5 | 90.8 | −0.7 (0.7) | 0.0825 | +0.00017 (0.00014) |
| `R8_PROT_SOFT` | 481 | 7 | 89.9 | 84.6 | **−5.2 (0.7)** | 0.1331 | −0.00106 (0.00064) |
| `R2_PAD_HIGH` | 164 | 9 | 98.5 | 98.8 | +0.3 (1.4) | 0.0122 | +0.00019 (0.00016) |
| `R1_BELOW_BAND` | 2,547 | 40 | 76.1 | 74.7 | −1.5 (1.0) | 0.1854 | +0.00020 (0.00020) |

By fold, hit minus ask in points (legs):

| Fold | `ADMIT` | `R3_SAME_PLAYER` | `R8_PROT_SOFT` | `R2_PAD_HIGH` | `R1_BELOW_BAND` |
|---|---|---|---|---|---|
| F1 Nov 1–15 | +0.2 (479) | +1.2 (183) | — (1) | +1.6 (5) | +0.3 (513) |
| F2 Nov 16–30 | +2.3 (691) | −1.2 (94) | — (2) | −6.3 (26) | −1.0 (571) |
| F3 Dec 1–10 | +0.2 (903) | −0.6 (113) | — | — | −0.7 (554) |
| F4 Dec 11–20 | −0.1 (916) | −6.7 (53, one date) | — | +1.5 (4) | −1.3 (345) |
| F5 Dec 21–26 | 0.0 (1,024) | −0.6 (265) | **−5.3 (478)** | +1.5 (129) | −4.3 (564) |

Reading:

- Admitted legs sit on their ask in every fold. That is calibration of the price, not an edge.
- The only status with a shortfall beyond noise is the soft protected floor, and all but three of its legs are from Dec 21–26.
- Same-player legs are 1.2 points behind admitted legs (SE about 0.8). Not a finding.
- Placed 98¢+ legs hit 98.8% (129 of 129 in F5). The builder's own width limit (`OOS_MAX_SPREAD = 0.04`, `research/live_snipe/preplacement_gate.py:107`) already keeps the wide ones out; section 5 shows what the unfiltered universe looks like.

### 4.2 The four leg groups in the brief

Test dates, unique legs. "Brier change" is ask plus the earlier-date offset for the leg's R178 status, minus the plain ask; negative is better.

| Group | Legs / dates | Ask | Hit | Hit − ask (SE) | Brier at ask | Brier change (SE) | Admitted legs: n, hit − ask (SE) | Flagged legs |
|---|---|---|---|---|---|---|---|---|
| All legs asked 90–99¢ | 3,221 / 36 | 93.0 | 92.3 | −0.7 (0.4) | 0.0705 | −0.00006 (0.00010) | 2,307, +0.2 (0.5) | R8 271: −6.8 (1.1); R3 487: −1.7 (1.1); R2 156: +0.3 (1.4) |
| Protected YES floors, 85–99¢ | 631 / 7 | 91.5 | 87.3 | −4.2 (0.9) | 0.1103 | −0.00078 (0.00043) | 60, −0.9 (1.5) | R8 481: −5.2 (0.7); R3 36: −4.0 (1.8); R2 54: all hit |
| NO ceilings, 85–99¢ | 2,813 / 24 | 90.7 | 91.3 | +0.6 (0.4) | 0.0787 | +0.00003 (0.00006) | 2,253, +0.8 (0.6) | R3 481: −0.8 (1.0); R2 79: all hit |
| Tail totals, spreads, win margins, 85–99¢ | 833 / 26 | 90.1 | 89.9 | −0.2 (0.7) | 0.0900 | +0.00015 (0.00010) | 833, −0.2 (0.7) | none (no rule applies) |
| Unprotected YES props, 85–99¢ | 1,036 / 28 | 90.5 | 90.5 | 0.0 (0.7) | 0.0849 | +0.00008 (0.00011) | 823, +0.1 (1.0) | R3 191: +0.2 (1.5); R2 22: −7.5 (2.0) |

Legs at 90–99¢ by sport, admitted against flagged:

| Sport | Admitted: legs / dates, hit − ask (SE) | Flagged: legs / dates, hit − ask (SE) |
|---|---|---|
| NBA | 1,413 / 30, +0.4 (0.6) | 825 / 15, −2.9 (1.0) |
| NHL | 408 / 17, +1.2 (1.3) | 11 / 2, all hit |
| NFL | 177 / 10, +0.2 (2.8) | 77 / 4, −3.6 (1.0) |
| NCAAB | 277 / 12, −1.5 (0.9) | 1 |
| NCAAF | 32 / 4, −7.3 (5.3) | 0 |
| MLB | 0 | 0 |

Tail legs by sport (85–99¢): NBA 264 legs +2.1 (1.7); NHL 83, +3.0 (3.4); NCAAB 419, −1.7 (1.1); NCAAF 46, −3.8 (5.1); NFL 21, −4.7 (10.8).

**Answer to the brief's question.** For NO ceilings and tail boosters the rule changes nothing: no flag applies to tails, and the flags that touch ceilings carry no signal. For 90%+ legs overall the status offsets leave Brier unchanged. For protected floors the rule separates a group that hits 97% from one that hits 84%; the Brier gain (−0.00078) clears the parent's 0.0005 bar in size but not in confidence (z −1.8, 7 dates against the 20 required).

### 4.3 Ticket replay under the revised rule

Each fully priced ticket rebuilt from its own legs and placement asks; identical stripped sets counted once; sets under two legs dropped; errors clustered by slate.

"Return per $1" is the mean of `survived / product of asks`: what $1.00 staked on each replayed ticket at the product-of-asks price pays back, before fees and maker markup.

| Variant | Unique tickets / slates | Mean legs | Survived | Expected at asks | Ratio | Diff, points (SE) | Excess misses per ticket (SE) | Return per $1 (slate SE) |
|---|---|---|---|---|---|---|---|---|
| As placed | 413 / 44 | 35.2 | 7 | 14.8 | 0.47 | −1.9 (0.6) | +0.45 (0.21) | $0.06 (0.03) |
| R1 + R2 (asks 85–97¢) | 315 / 41 | 30.3 | 54 | 55.9 | 0.97 | −0.6 (1.8) | +0.29 (0.20) | $0.51 (0.12) |
| + R3 (highest ask per player) | 315 / 41 | 27.4 | 58 | 60.5 | 0.96 | −0.8 (1.7) | +0.20 (0.18) | $0.53 (0.10) |
| R1 + R2 + R8 (soft protected floors dropped), no R3 | 305 / 41 | 26.4 | 67 | 67.3 | **1.00** | −0.1 (2.4) | +0.03 (0.14) | $0.59 (0.13) |
| Full R178 (R1 + R2 + R3 + R8) | 305 / 41 | 24.5 | 71 | 71.6 | 0.99 | −0.2 (2.5) | 0.00 (0.15) | $0.61 (0.11) |
| Full R178, test folds only | 291 / 36 | 25.1 | 66 | 66.4 | 0.99 | −0.1 (2.6) | 0.00 (0.15) | — |
| Full R178 without unprotected YES props | 264 / 33 | 22.6 | 63 | 68.7 | 0.92 | −2.2 (2.8) | +0.08 (0.16) | $0.56 (0.11) |
| Full R178 + one leg per game | 294 / 41 | 8.7 | 167 | 155.4 | 1.07 | +3.9 (3.7) | −0.04 (0.08) | $1.00 (0.11) |

Full R178 by fold (survived / expected): F1 20 / 17.4; F2 10 / 8.1; F3 7 / 10.0; F4 4 / 4.4; F5 25 / 26.5.

- R8 is the step that brings the count of survivors level with the product of asks (0.97 → 1.00). R3 does nothing (0.97 → 0.96).
- Legs R3 keeps (highest ask on the player) ran −3.3 points against their ask (SE 1.4, 403 legs); the ones it drops ran −2.0 (SE 1.2, 494 legs). Keeping the "safer" leg does not pick a better leg.
- **Counts and dollars disagree for long tickets.** With every rule applied the number of survivors is right, yet $1.00 per ticket returns $0.61, because the survivors are the short tickets and the long ones (which carry the large payouts) survive less often than their asks say. Only when tickets are cut to about 9 legs does the return reach $1.00. Ticket length, not any leg rule, is what separates the two. The dollar figure is dominated by a few long-ticket payouts, so read it as direction; its standard error understates the uncertainty.
- A calibrated ticket is still not a winning one. The short version survives 57% of the time at a 2.2x posted multiple and returns its stake on average; the full-R178 version survives 23% of the time at 11.9x.

## 5. R2 — padding and the cost ratio, on the tracked panel

`kappa = ln(mid) / ln(ask)`. "Return per $1" is the mean of `hit / ask`: what $1.00 staked on the single leg at its ask pays back. Tracked legs asked 85–99¢, last pre-game quote, thresholds frozen from CLA-178:

| Leg status | Legs / dates | Ask | Mid | Hit | Hit − ask (SE) | Hit − mid (SE) | Return per $1 (SE) | Cost ratio: quoted / realized |
|---|---|---|---|---|---|---|---|---|
| OK (`kappa` ≤ 1.25, ask under 97.5¢) | 11,667 / 21 | 90.1 | 89.2 | 89.3 | −0.7 (0.4) | +0.2 (0.3) | $0.992 (0.004) | 1.10 / 1.08 |
| `KAPPA_HIGH` (ask under 97.5¢) | 3,265 / 21 | 94.6 | 91.3 | 91.8 | −2.7 (0.8) | +0.5 (0.6) | $0.971 (0.009) | 1.63 / 1.53 |
| Ask 98–99¢ | 2,636 / 21 | 98.5 | 95.1 | 95.7 | −2.9 (0.7) | +0.6 (0.5) | $0.971 (0.007) | 3.43 / 3.02 |

By date block, return per $1 (cost ratio quoted / realized):

| Block | OK | `KAPPA_HIGH` | Ask 98–99¢ |
|---|---|---|---|
| Dec 3–10 | $0.990 (1.10 / 1.10) | $0.978 (1.68 / 1.41) | $0.958 (4.21 / 3.97) |
| Dec 11–17 | $0.991 (1.09 / 1.08) | $0.973 (1.60 / 1.49) | $0.979 (3.12 / 2.46) |
| Dec 18–25 | $0.994 (1.10 / 1.06) | $0.959 (1.58 / 1.70) | $0.976 (2.95 / 2.59) |

By leg type, all dates:

| Leg type | OK: legs, hit − ask, return | `KAPPA_HIGH`: legs, hit − ask (SE), return | Ask 98–99¢: legs, hit − ask (SE), return |
|---|---|---|---|
| YES floors (standard series) | 1,965, 0.0, $1.000 | 162, −7.3 (3.2), $0.921 | 59, −18.6 (8.9), $0.811 |
| NO ceilings | 4,918, −0.5, $0.995 | 837, −5.2 (1.4), $0.945 | 342, −7.1 (1.9), $0.928 |
| NCAAB totals, spreads, moneylines | 4,784, −1.3, $0.985 | 2,266, −1.5 (0.9), $0.984 | 2,235, −1.8 (0.6), $0.982 |

Walk-forward Brier, test dates from the sixth onward (16 dates). Change against the plain ask; negative is better:

| Segment | Legs | Ask | Mid | Ask + flag offset | Mid + flag offset against mid |
|---|---|---|---|---|---|
| All, 85–99¢ | 13,474 | 0.0822 | −0.00157 (0.00076) | −0.00026 (0.00010) | +0.00005 (0.00003) |
| Asked 90–99¢ | 9,379 | 0.0656 | −0.00178 (0.00108) | −0.00030 (0.00014) | +0.00004 (0.00004) |
| YES floors, 90–99¢ | 1,015 | 0.0927 | −0.00782 (0.00461) | −0.00082 (0.00032) | +0.00001 (0.00010) |
| NO ceilings, 90–99¢ | 3,012 | 0.0710 | −0.00342 (0.00124) | −0.00043 (0.00026) | +0.00011 (0.00008) |
| NCAAB lines, 90–99¢ | 5,352 | 0.0575 | +0.00029 (0.00052) | −0.00013 (0.00020) | +0.00001 (0.00005) |

What this settles:

- **The flag is real and stable.** Both flagged groups returned under $0.98 per $1 in every block; OK legs returned $0.99. A flagged leg costs about $0.15 of expected return on a $5.00 ticket; an OK leg about $0.04.
- **It is the mid, restated.** Flag offsets improve on the ask by 0.0003; the mid improves on it by 0.0016–0.0078 for props; adding flags to the mid makes it slightly worse. For true hit probability, use `min(ask, mid)` as the leg probability and keep `KAPPA_HIGH` as cost telemetry.
- **Player props are where it bites.** A flagged NBA or NHL prop (mean ask 94–98¢) hits 80–91%, not 95–98%. NCAAB lines show no gain from the mid at all.
- **The fixed 97.5¢ line is redundant when a bid exists** and showed no harm on placed legs (98.8% hit). It is kept only as a fallback for legs with no bid.
- **R1 on this panel:** legs asked 80–84¢ returned $0.987 per $1 (4,160 legs, hit − mid +0.2) against $0.989 at 85–89¢. The parent's "80–84¢ ran 2.8 points under ask" does not appear outside the placed sample. The 85¢ floor is a risk and ticket-length filter with no calibration content.

Dec 26 NHL holdout (legs graded after the parent's panel ended): 136 in-band legs hit 93.4% at a 91.1¢ ask (+2.3, SE 1.9). Only 14 were flagged (all hit). **Too few flagged legs to confirm or contradict anything.**

Mid-based ticket survival (placed in-band legs that have a tracker mid at placement, 111 unique leg sets on 12 slates): 17 survived; 23.1 expected at asks; 20.2 expected at `min(ask, mid)`. Brier 0.1084 → 0.1042 (change −0.0042, SE 0.0043; Dec 15+: −0.0066, SE 0.0026). The direction is right and the size is unproven.

## 6. R3 — same-player dependence is structural

Tracked in-band legs with a bid, residual = outcome minus mid, pairs on the same player in the same game:

| Pair type | Pairs / dates | Residual correlation (SE) | Both hit | Product of mids | Both hit − product of mids (SE) | Both hit − product of asks (SE) | Exact formula: value, both hit − exact (SE) |
|---|---|---|---|---|---|---|---|
| Different player, same game | 226,921 / 18 | +0.0011 (0.0015) | — | — | — | — | — |
| Different stats, both NO | 6,680 / 17 | +0.101 (0.018) | 81.7 | 81.0 | +0.7 (0.8) | −2.0 (1.0) | — |
| Different stats, both YES | 1,570 / 17 | +0.190 (0.043) | 81.7 | 78.2 | +3.6 (1.3) | +0.3 (1.6) | — |
| Different stats, YES + NO | 5,663 / 17 | −0.027 (0.018) | 80.0 | 79.4 | +0.6 (1.1) | −2.0 (1.3) | — |
| Same stat, both NO (ladder) | 608 / 17 | +0.448 (0.077) | 81.1 | 79.5 | +1.6 (1.0) | −4.2 (2.0) | tighter leg's mid: 83.6, −2.5 (1.1) |
| Same stat, YES + NO (corridor) | 1,811 / 17 | **−0.146 (0.023)** | 75.5 | 76.9 | −1.5 (1.3) | **−6.0 (2.0)** | `mid_yes + mid_no − 1`: 75.1, +0.4 (1.1) |

The corridor correlation is negative in every block (−0.141, −0.191, −0.119). Placed legs agree: same-stat YES + NO pairs correlate at −0.120 (SE 0.032, 220 pairs); different-stat same-side pairs at +0.13 to +0.22.

What follows:

- **The pooled 0.133 in CLA-178 is an average of opposite signs.** A flat one-leg-per-player rule removes pairs that help (cross-stat, same side) along with pairs that hurt.
- **Corridor.** A YES floor and a NO ceiling on one player's stat both win only if the stat lands between the rungs, so the joint is exactly `p_yes + p_no − 1`. Tracked pairs match that to 0.4 points. Priced as a product of asks, a corridor overstates survival by 6 points: $5.00 staked on the pair at the product price returns $4.63, against $4.92 for two OK legs from different players.
- **Ladder.** Two same-side rungs survive together only when the tighter one does. The extra rung adds price but no information. The tighter rung also hit 2.5 points under its own mid (SE 1.1), which supports the standing rule: when the safer rung is capped, switch player instead of stepping to the tighter rung.
- **None of this has cost anything yet.** The 413 priced tickets hold 1,469 cross-stat same-side pairs, 283 cross-stat opposite pairs, and **zero** ladder or corridor pairs. On-ticket cross-stat pairs: both NO 84.2% against a product of asks of 84.0% (291 pairs); YES + NO 82.0% against 85.0% (133 pairs, 6 dates); both YES 79.0% against 83.4% (272 pairs), which is the protected-floor shortfall of section 7 appearing twice.
- **Dabble.** Across 78 graded 16-leg slips there is one same-player pair. Slips are already one leg per player; no test is possible and no change is needed. Slips stay at exactly 16 legs. The dependence is there if a slip ever did double up: CLA-206 measures +0.369 between same-player legs across the graded Dabble leg table, so keep one leg per player on a slip.

## 7. R8 — protected YES floors

Unique protected YES legs, first appearance, hits / legs by game date:

| Ask band | Legs | Mean ask | Hit | Nov 10 | Nov 27 | Dec 21 | Dec 22 | Dec 23 | Dec 24 | Dec 25 | Dec 26 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| under 85¢ | 204 | 79.4 | 69.1 | 3/7 | 1/6 | 69/98 | 8/9 | 12/20 | 1/2 | 19/25 | 28/37 |
| 85–89¢ | 212 | 87.1 | 83.5 | 1/1 | 1/1 | 68/84 | 4/4 | 41/47 | — | 15/18 | 47/57 |
| 90–94¢ | 261 | 92.0 | 85.1 | — | 1/1 | 79/94 | 3/4 | 61/73 | — | 21/24 | 57/65 |
| 95–97¢ | 69 | 95.9 | 95.7 | — | — | 16/16 | 1/1 | 13/13 | — | 11/12 | 25/27 |
| 98–99¢ | 48 | 98.4 | 100.0 | — | 2/2 | — | — | 21/21 | — | 1/1 | 24/24 |

712 of the 796 legs are NBA, 84 NFL. The 95¢ line separates the groups on every date with a usable count: 85–94¢ hit 83–86% on each of Dec 21, 23, 25 and 26; 95–99¢ hit 92–100%.

**Twin quote at placement.** For each protected leg, the latest standard-series quote at or before the ticket's placement second (575 legs have twin quotes; 275 have one before placement on a ticket placed before tip; 71 were placed after tip and are left out). Median quote age 65 minutes.

| Protected ask | Legs | Ask | Twin mid | Hit |
|---|---|---|---|---|
| under 85¢ | 60 | 78.9 | 76.9 | 70.0 |
| 85–89¢ | 71 | 87.3 | 85.2 | 83.1 |
| 90–94¢ | 104 | 91.8 | 89.4 | 86.5 |
| 95¢+ | 40 | 96.6 | 94.1 | 95.0 |

- The protected ask sits 2.2¢ above the twin mid on average. A "92¢" protected floor is an 89¢ leg on the standard book, and it hit 86.5%.
- The twin mid is a slightly better probability than the protected ask (Brier 0.1335 against 0.1350; change −0.0014, SE 0.0010; four dates). Not significant.
- A twin-mid threshold does not beat the ask threshold out of sample. On Dec 24–26, legs asked under 95¢ whose twin mid was 90¢+ hit 85.0% (20 legs), the same as those with a twin under 90¢ (84.6%, 78 legs). Legs asked 95¢+ hit 91.7% (22 of 24) in this subset and 95.3–97.4% in the full first-appearance set.
- **A 95¢ ask is not sufficient on its own.** In the tracked universe, standard YES floors asked 95–99¢ hit 89.3% (253 legs) because many sit in wide books (mean mid 89.2). The placed protected legs at 95¢+ had a twin mid of 94.1. R8 therefore needs the width check beside it.

Effect on the "90%+ set", ticket-leg rows from the v2 backfill (repeats included): legs counted in the set hit 92.7% (5,183 rows, mean leg probability 93.1); protected floors at 90¢+ kept out of it hit 86.6% (737 rows). Without R8 the set hits 91.9%.

Two sibling briefs written the same night agree on the counts. CLA-206 reports 114 of 117 at 95¢+ and 222 of 259 at 90–95¢ (here 114 of 117 and 222 of 261). CLA-205 reports 85.1% at 90–95¢ and 96.6% at 95–98¢ on NBA legs, and fits a class-only haircut on earlier protected legs (logit shift −0.4155) that cut the gap from −4.8 to −1.1 points on 386 walk-forward legs. The threshold here and that haircut are two readings of the same shortfall: the threshold decides which floors count as 90%+ legs, the haircut gives a probability for the ones that do not. Both are shadow-only and rest on the same four to seven dates.

`*PROT` stays mandatory on every YES player prop and Protected Picks stays on. R8 only decides which protected floors are *counted* as 90%+ legs. When R8 removes a floor from a build, replace it with a different player's floor at 95¢+, never a tighter rung on the same player.

## 8. Revised rule R211, features, pseudocode and shadow record

### 8.1 Rule table

| # | Rule | Threshold | Change from R178 | Evidence here | Status |
|---|---|---|---|---|---|
| R1 | Build from legs asked 85¢+ | `ask >= 0.85` | none | Filter only; no mispricing below the line on tracked legs | Shadow filter |
| R2a | Leg probability is the lower of ask, mid and (protected legs) twin mid | `p_leg = min(...)` | new | Mid beats ask by 0.0016–0.0078 Brier on props; flags add nothing to it | Shadow field |
| R2b | Flag legs that cost more survival than they pay | `kappa > 1.25` with a bid; `ask >= 0.975` only with no bid | 97.5¢ line demoted to fallback | $0.971 per $1 in all three blocks | Shadow flag `KAPPA_HIGH` / `PAD_HIGH` |
| R3a | Price a same-stat YES + NO pair on one player exactly | joint `= p_yes + p_no − 1` | replaces one-leg-per-player | −6.0 points against product of asks; exact formula within 0.4 | Shadow flag `CORRIDOR` |
| R3b | A second same-side rung on one player and stat adds no survival information | joint `= tightest leg` | replaces one-leg-per-player | Tighter rung −2.5 against its mid | Shadow flag `LADDER_REDUNDANT` |
| R3c | Cross-stat legs on one player are allowed | none | replaces one-leg-per-player | Joint at or above product of mids | Informational |
| R4 | No per-game cap for accuracy | none | none | Correlation +0.0011 (SE 0.0015) | Informational |
| R5 | Full multiplier only under 25x posted | zone table unchanged | none | No fills since Dec 26 | Shadow field |
| R6, R7 | Quote drift and maker presence after each add | unchanged | none | No quote log exists | Blocked on a collector run by the order-authorised role |
| R8 | A protected YES floor counts as a 90%+ leg only if asked 95¢+, in a book 4¢ wide or less when a bid is known, with a twin mid of 92¢+ when one is known | `ask >= 0.95`, `width <= 0.04`, `twin_mid >= 0.92` | width and twin conditions added | 97.4% above, 84.4% below | Shadow flag `PROT_FLOOR_SOFT` |
| S1–S3 | Protected Picks on; `*PROT` on every YES prop; switch player at a capped rung; Dabble exactly 16 legs | hard | none | — | Unchanged |

### 8.2 Feature definitions (additions to CLA-178 section 9.2)

| Field | Definition |
|---|---|
| `stat` | Series with `PROT` removed (so a protected and a standard leg on the same stat share a ladder) |
| `thr` | Fourth dash-separated segment of the market ticker as a number; null for team-level legs |
| `twin_mid` | Mid of the standard-series market with the same game, player and rung, latest quote at or before the audit time |
| `prot_premium` | `ask − twin_mid` |
| `p_leg` | `min(ask, mid, twin_mid)` over the values that exist |
| `pair_types` | Per leg: `LADDER_REDUNDANT` (same player, stat, side), `CORRIDOR` (same player and stat, opposite sides), `CROSS_STAT_SAME_SIDE`, `CROSS_STAT_OPPOSITE` |
| `p_survive_struct_ask`, `p_survive_struct_leg` | Product over legs, except within one player and stat: ladder = lowest probability on that side; corridor = lowest YES + lowest NO − 1, floored at 0 |
| `n_90_set` | Legs with `p_leg >= 0.90` that are not `PROT_FLOOR_SOFT` |

### 8.3 Pseudocode

```
audit_v2(ticket):
    drop repeated (market_ticker, side) legs            -> DUPLICATE_LEG
    run the v1 audit on the remaining legs              (band, kappa, width, zone, standing-rule flags)
    for leg:
        p_leg = min(ask, mid if bid, twin_mid if known)
        remove SAME_PLAYER
        if bid exists: remove PAD_HIGH                  (KAPPA_HIGH decides)
        if cls == PROT_YES and (ask < 0.95 or width > 0.04 or twin_mid < 0.92):
            add PROT_FLOOR_SOFT
    for each pair of legs on one player in one game:
        same stat, same side  -> LADDER_REDUNDANT
        same stat, yes + no   -> CORRIDOR
        otherwise             -> CROSS_STAT_* (recorded, no flag)
    p_survive_struct = exact joint inside (player, stat) groups x product elsewhere
    write one combo_rule_audit.v2 record; change nothing
```

Prototype: `CLA-211_scripts/cla211_rule_audit_v2.py` (imports the v1 file, does not edit it). **Executed:** `--selftest` prints `PASS`; `cla211_run_v2_backfill.py` ran it over the 413 tickets (42 duplicate legs removed on 2 tickets, 0 ladder, 0 corridor, 1,810 `PROT_FLOOR_SOFT` ticket-legs) and wrote `combo_rule_audit_v2_backfill.jsonl`.

### 8.4 Shadow record `combo_rule_audit.v2`

One JSON line per audited ticket, appended to a new file under `research/` (suggested `research/shadow/combo_rule_audit.jsonl`). The audit never blocks or edits a ticket. All v1 fields are kept; added fields are shown. Values are from the self-test ticket.

```json
{
  "schema": "combo_rule_audit.v2",
  "ticket_id": "selftest-v2", "mode": "shadow",
  "n_legs": 7, "n_duplicate_legs": 1, "n_games": 3,
  "pair_counts": {"LADDER_REDUNDANT": 1, "CORRIDOR": 1, "CROSS_STAT_SAME_SIDE": 0, "CROSS_STAT_OPPOSITE": 1},
  "n_prot_floor_soft": 1, "n_kappa_high": 3, "n_pad_high": 1, "n_90_set": 5,
  "p_survive_ask": 0.7110, "p_survive_struct_ask": 0.7460, "p_survive_leg": 0.6460, "p_survive_struct_leg": 0.6791,
  "flags": ["DUPLICATE_LEG", "CORRIDOR_PAIR", "LADDER_REDUNDANT_PAIR"],
  "legs": [
    {"market_ticker": "KXNBAPTSPROT-26DEC28DETCHI-CHINPOWELL24-10", "side": "yes", "ask": 0.96, "bid": 0.94,
     "twin_mid": 0.93, "prot_premium": 0.03, "p_leg": 0.93, "stat": "KXNBAPTS", "thr": 10.0,
     "pair_types": ["CORRIDOR"], "flags": ["CORRIDOR"]}
  ],
  "settled": null, "n_miss": null, "ticket_hit": null
}
```

The counts and the four survival values are the ones the self-test prints. The struct value at asks is above the plain product here because the ladder's redundant rung is dropped (×1/0.95) while the corridor costs only 0.003. Stakes stay in dollars in the ticket input; the audit stores none.

Post-mortem join after settlement, by `ticket_id` and `market_ticker`: fill `settled`, `n_miss`, `ticket_hit` and per-leg `y`, then rebuild the tables of sections 4.1, 4.3, 5, 6 and 7 split by flag.

## 9. Promotion scoreboard

The formal clock starts with data dated after 2026-12-27. Nothing has accrued: the last graded ticket slate is Dec 26, tracker results stop at Dec 25 (`research/forward_tracker/results.jsonl` was last fetched Dec 26, 2:05 AM PT), and the fills extract ends Dec 26. "Pre-check" is what the existing data would say; it does not count toward promotion.

| Rule | Test (from CLA-178 section 9.5 unless marked revised) | Pre-check on existing data | New data needed |
|---|---|---|---|
| R1 | 20 slates: admitted legs within 1.0 point of ask | 36 dates, +0.5 (SE 0.4): would pass | 20 slates |
| R2b | 1,500+ flagged tracked legs on 20+ dates returning under $0.99 per $1. **Revised:** realized cost ratio at or above 1.25 in each half (the old "within 0.25 of quoted" clause fails for 98¢+ legs, where the ratio is unstable: gaps of 0.24, 0.66, 0.36) | 5,901 legs on 21 dates at $0.971; realized ratio 1.41–3.97 in every block: would pass the revised test | About 260 flagged legs accrue per tracked date, so the date count binds: 20 dates. Requires the tracker grader to keep writing results |
| R2a (new) | `min(ask, mid)` beats the ask on walk-forward Brier by 0.0005+ with z of 2+ on 20+ dates, for player props | −0.0034 (z 2.8) NO ceilings; −0.0078 (z 1.7) YES floors; 12–13 dates | 20 dates; a bid must be logged with each placed leg |
| R3a (new) | 300+ corridor pairs on 10+ new dates with both-hit within 2 points of `p_yes + p_no − 1` and 3+ points under the product of asks | 1,811 pairs, +0.4 and −6.0: would pass | About 87 pairs per tracked date: 10 dates |
| R3b (new) | 150+ ladder pairs on 10+ new dates with the tighter rung at or below its mid | 608 pairs, −2.5 (SE 1.1) | About 31 pairs per date: 10 dates |
| R4 | Stays informational | — | — |
| R5 | 30 new fills per zone on 8+ dates | Extract holds 25 / 46 / 101 / 62 fills on 10–17 dates | SHORT zone is the slow one (about 2.5 fills per date): 12+ slates |
| R6, R7 | 100 same-second quote snapshots on 5+ slates | 0 snapshots | A collector, run by the order-authorised role |
| R8 | 300 protected YES legs at 95¢+ on 10+ dates hitting 94%+. **Revised second half:** 300 legs at 85–94¢ hitting 3+ points under their mean ask with a date-clustered z of 2.5+ (the old "under 90%" clause passes for any calibrated leg in that band, whose mean ask is 89.8¢) | 117 legs on 6 dates at 97.4%; 473 legs at 84.4% against an 89.8¢ ask (−5.4): would pass | About 29 legs at 95¢+ per protected slate: 10–11 slates |

For any flag proposed as a veto the parent's Brier condition still applies (beat the plain ask by 0.0005 with a paired, date-clustered z of 2+ on 20+ dates). Only the protected-floor offset is close (−0.00078, z −1.8, 7 dates).

Kill conditions are unchanged from CLA-178 for R1, R2, R5–R8. For R3a: kill if both-hit sits within 2 points of the product of asks on 300 new pairs.

## 10. Caveats and what was not verified

- **No forward sample.** Every table is from the period the parent already saw, apart from the 280 Dec 26 NHL legs, which hold 14 flagged legs. The gain from this report is execution, replication, a larger panel and sharper cuts, not new dates.
- **R8 is six dates in one week**, almost all NBA. NFL protected floors (84 legs) ran worse and are too few to treat separately.
- **Placed legs are selected.** The builder changed several times; fold differences mix market and builder behaviour.
- **The tracked panel is a different extract from the parent's** (31,103 legs against 25,712). It keeps wide and one-sided books, which is why 98–99¢ legs hit 95.7% here against 96.7–97.6% there. The sign and block-stability of the result are the same.
- **Tracked pairs are candidate legs, not legs we placed together.** Zero ladder or corridor pairs exist on real tickets, so R3a and R3b have no ticket-level test.
- **Twin-quote join:** 275 of 796 protected legs have a pre-placement twin quote on a pre-tip ticket; the tracker covers NBA only and the median quote is 65 minutes old.
- **`protected_picks` is assumed true** in the backfill; the ledger does not record it per ticket.
- **Mid-based ticket survival** uses the tracker mid at the leg's earliest placement, reused for later tickets holding the same leg.
- **NFL, NCAAF, MLB** remain "not shown".
- **Side effect to clean up.** Importing the v1 prototype created `CLA-178_scripts/__pycache__/cla178_rule_audit.cpython-313.pyc` (and one in `CLA-211_scripts/__pycache__/`). I tried to remove both and the removal was refused in this session. They are bytecode caches with no effect on any result; delete them or run with `python3 -B` in future.
- **Reference lines.** `research/live_snipe/preplacement_gate.py` was 4,060 lines at 3:02 AM PT: `DEFAULT_MAX_LEGS_PER_GAME = None` at line 91, `OOS_MAX_SPREAD = 0.04` at line 107, `mandatory_prot_yes_player_props` at lines 2068 and 2424. Read, not edited.

## 11. Reproducibility

All in `research/claude_architect/reports/CLA-211_scripts/`, run from `research/claude_architect/reports` with `python3 -I -B`:

| File | What it does | Output |
|---|---|---|
| `cla211_placed.py` | Replication, v1 prototype run, R178 status tables, walk-forward offsets, ticket replay, placed-leg pair types, as-of twin join | `placed_out.txt`, `combo_rule_audit_backfill.jsonl`, `prot_twin_asof.jsonl` |
| `cla211_tracked.py` | Cost-ratio flags by block, walk-forward Brier against the mid, ask bands, pair structure, Dec 26 NHL holdout, mid-based ticket replay, Dabble pairs | `tracked_out.txt` |
| `cla211_counts.py` | On-ticket pair counts, protected YES by band and date, fills by zone | `counts_out.txt` |
| `cla211_rule_audit_v2.py` | Shadow audit v2 prototype with `--selftest` (passes) | — |
| `cla211_run_v2_backfill.py` | v2 audit over the 413 tickets with outcomes joined | `combo_rule_audit_v2_backfill.jsonl` |
| `cla211_extra.py` | Return per $1 for each replay variant; prototype mismatch totals | printed |
