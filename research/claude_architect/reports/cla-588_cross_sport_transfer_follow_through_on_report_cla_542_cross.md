# CLA-588 — Cross-Sport Transfer follow-through on CLA-542 ("1. What can go into a Kalshi combo right now")

**Worker:** Claude Architect, Worker 6 · **Written:** 2026-12-28, 03:54–04:45 PT · **Status:** research and shadow spec only. No orders, no RFQs, no production edits, no SQLite, no daemons touched, no commit.
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF, MLB only.
**Personas:** Devon (builder) wrote §2–§5. Maya (red-team) wrote §6 and the verdict lines. Sora's exploration notes are in §8.
**Holdout:** no outcome was read for any game on or after Dec 27, 2026. Every graded number uses games through Dec 26. Three Dec 26 tickets that had a leg on a Dec 27+ game were dropped before their settlement rows were read, and 74 Dec 27+ legs were dropped from the leg table (§1). The Dec 26–27 pool snapshots in §4 contain **quotes only**.
**Tooling:** `python3` was refused again in this runner, so every pass is a one-line jq program. They are saved in `CLA-588_scripts/README.md`. A fork desk-checked CLA-542's unexecuted Python prototype by rebuilding each subcommand in jq (§5).

---

## 0. Bottom line

1. **CLA-542's main claim holds with real bids, and now in more than one snapshot.** The claim: eligibility class is an access map, not an accuracy signal; the mid is the leg probability; the cost is the half-spread. On the unselected tight-book tracker panel (NBA, NCAAB, NHL, Dec 3–25), the **mid stays calibrated in every keep bin**, while the **ask overstates hit rate as keep falls** (NBA 95¢+ with keep ≤ 0.65: hit 0.947, mid 0.965, ask 0.982; −1.8 pp vs mid, z −1.3; −3.6 pp vs ask, z −2.5). Here keep is `ln(ask)/ln(mid)`. A walk-forward keep-bin offset on top of the mid **loses on Brier in all three sports** (NBA Δ +0.000115, SE 0.000061; NCAAB +0.000090, SE 0.000062; NHL +0.000283, SE 0.000196). **3 more versions, 0 promotions.** Keep measures price cost, not accuracy.
2. **On placed legs with real bids (Dec 23–26, 1,178 unique graded contracts), the CLA-306 wide-book trap shows up again.** NBA `*PROT` YES with a wide book (> 5¢): 0.850 hit against a 0.919 ask (−7.0 pp, z −1.8) and a 0.890 anchor (−3.9 pp, z −1.1). With a tight book: 0.880 against 0.901 (−2.1 pp, z −0.6) and 0.883 (−0.2 pp). The NFL `*PROT` floors on the Dec 25–26 tickets had **no bid recorded**. They hit 24 of 32 against a 0.892 ask (2 games, z −1.3). That is too thin to grade NFL, but it agrees with CLA-559's NFL `*PROT` < 96¢ deficit.
3. **The "right now" supply that CLA-542 measured was the overnight low point, not typical supply.** Across 87 pool snapshots (Dec 26 19:19 to Dec 27 23:50 PT), secure supply peaked at **08:53 PT Dec 27 with 129 secure legs in 32 independent games** (NBA 12, NFL 10, NHL 8, NCAAF 2). At 23:50 it was 11 games. Even at the peak, secure-only legs (one per game) reach only **2.46x** taking the best leg in each game, or **8.0x** taking the lowest-ask secure leg in each game (product of mids 0.094). So CLA-542 §5.2 stands: **every rung of 50x or more needs non-secure or same-game legs** in every sport mix seen so far.
4. **The keep ranking by leg type carries over to 87 snapshots, with two corrections.** Tail-total NO and spread NO are the most efficient legs in NFL, NHL and NBA (median keep 0.92–0.93). **NFL `*PROT` floors improve from 0.70 to 0.82 during the day**: the median book width is 4¢ over all snapshots, against 7.5¢ in the single overnight pool. **NHL team-total NO is worse than CLA-542 said** (0.62, only 43% of its books tight). Protected floors stay mid-table (NBA 0.80, NFL 0.82). Only about 10% of NBA protected floors with a tight book also clear the 96¢ secure bar (32 of 291 at the peak).
5. **The ticket-level test of Sora's "95¢+ share" hypothesis cannot be decided yet.** Of 72 settled, unsealed tickets from Dec 23–26, **0 won**. The 32 with full prices expected 1.42 wins under the anchor (P(0 wins) = 0.20), 1.73 under the ask, and 1.99 under the fill price. Fair value per $1 (product of anchors × filled multiple) averaged **$0.40** on low-95¢-share tickets (n 28) and **$0.34** on high-share tickets (n 4). The direction matches the hypothesis, but n = 4.
6. **CLA-542's Python prototype reproduces its golden values but has 4 material defects.** All are latent today: a NO on a YES-only event passes, unknown or non-core series are not blocked, a missing bid escapes the empty-book veto, and the per-game tie-break is missing (§5). **Fix them before any shadow use.**
7. **S542-1 (keep-first ordering) is the same rule as CLA-581's S581-1** (`e = ln a / ln mid`). Merge them. CLA-581's replay (−0.26 to −0.29 misses per block, z −1.89 to −2.98, not promotable) is the current evidence. S542-2 (NCAAF `secure_unproven`) is unchanged: no NCAAF leg at 90¢+ was graded before the seal. S542-3 (NHL/MLB team-level floor) is still spec-only. NHL team-total YES keeps 0.82 but has no unselected graded panel on disk.

---

## 1. Inputs and extracts

| Input | Content | Use |
|---|---|---|
| CLA-542 report and `CLA-542_scripts/` | Reference report, registry, shadow pool rows, unexecuted `combo_transfer_lint.py` | Claims under test; desk-check |
| `data/real_kalshi_combos.jsonl` (read with grep + jq; not SQLite) | `combo_fill` rows (legs with side ask/bid, filled multiple) and `settlement` rows | Placed legs with bids (§2), tickets (§3) |
| `reports/CLA-547_scripts/ul.jsonl` | 8,014 graded placed legs through Dec 26 with class (`cls`) and outcome | Leg outcomes, joined on `ticker:side` |
| `reports/CLA-182_scripts/panel.jsonl` | 31,103 unselected tracker legs (NBA props, NCAAB game lines, NHL points), Dec 3–25, with bid/ask/mid | Keep-bin calibration and walk-forward (§2.2) |
| `data/prewarm_pool/pool_20261226T*.json`, `pool_20261227T*.json`, `latest_pool.json` | 87 snapshots, 19:19 Dec 26 to 23:50 Dec 27 PT, for the Dec 26–28 slates | Supply and keep by sport over time (§4). Quotes only |

Extracts written to `CLA-588_scripts/`:

- `fill_legs_raw.jsonl`: 3,277 ticket-legs from 79 tickets on slates Dec 23–26.
- `fill_legs_y.jsonl`: the same legs with the 74 legs on Dec 27+ games removed, joined to outcomes.
- `uleg.jsonl`: 1,178 unique graded contracts with mid, width, anchor and keep.
- `t1_class_book.jsonl`, `t2_keep_bins_panel.jsonl`, `t2_wf_keep_offset.jsonl`, `t3_supply_series.jsonl`, `t3_keep_by_type.jsonl`, `t4_ticket_level.json`.
- `tk_settle_open.jsonl`: settlement status for the 76 tickets with no sealed legs only. The probe file that also held the 3 sealed tickets was deleted unread.
- `lint_desk_check.md`: the fork's findings.

Definitions match CLA-542 §6.1:

- `mid = (ask + bid)/2`
- `tight = width ≤ 0.05` (implemented as `< 0.0501` to avoid float-equality errors on exact 5¢ widths)
- `p_anchor = mid` if tight, else `ask − 0.03`
- `secure = tight ∧ mid ≥ 0.90 ∧ (ask ≥ 0.96 if *PROT YES)`
- `keep = ln(ask)/ln(mid)`
- Game-clustered SE: `sqrt(Σ_g (Σ_i∈g (y − p))²)/n`

---

## 2. Leg accuracy with real bids

### 2.1 Placed legs, Dec 23–26, by sport × class × book state

`t1_class_book.jsonl`. Unique contracts. "nobid" means the fill row recorded no side bid. Cells with n ≥ 20:

| Sport | Class | Book | n | Games | Hit | Ask | Anchor | Gap vs ask (z) | Gap vs anchor (z) | Brier ask / anchor |
|---|---|---|---|---|---|---|---|---|---|---|
| NBA | Player NO ceiling | tight | 464 | 27 | 0.920 | 0.908 | 0.898 | +1.2 (+0.8) | +2.2 (+1.4) | 0.0743 / 0.0747 |
| NBA | Std YES prop | tight | 110 | 22 | 0.809 | 0.865 | 0.855 | −5.6 (−1.2) | −4.6 (−1.0) | 0.1485 / 0.1469 |
| NBA | `*PROT` YES | tight | 142 | 18 | 0.880 | 0.901 | 0.883 | −2.1 (−0.6) | −0.2 (−0.1) | 0.1044 / 0.1042 |
| NBA | `*PROT` YES | **wide** | 60 | 15 | **0.850** | 0.919 | 0.890 | **−7.0 (−1.8)** | −3.9 (−1.1) | 0.1242 / 0.1209 |
| NBA | `*PROT` YES | nobid | 145 | 7 | 0.897 | 0.915 | 0.885 | −1.8 (−1.9) | +1.2 (+1.4) | 0.0927 / 0.0925 |
| NBA | Tail-total NO | tight | 63 | 6 | 0.873 | 0.862 | 0.855 | +1.1 (+0.3) | +1.8 (+0.5) | 0.1073 / 0.1079 |
| NBA | Total YES | tight | 33 | 6 | 0.818 | 0.872 | 0.863 | −5.4 (−0.5) | −4.5 (−0.4) | 0.1507 / 0.1487 |
| NFL | `*PROT` YES | nobid | 32 | 2 | **0.750** | 0.892 | 0.862 | −14.2 (−1.3) | −11.2 (−1.3) | 0.1938 / 0.1862 |
| NFL | Player NO ceiling | tight | 33 | 1 | 0.879 | 0.873 | 0.866 | +0.6 | +1.3 | — |
| NHL | Player NO ceiling | tight | 21 | 9 | 1.000 | 0.909 | 0.896 | +9.1 (+2.6) | +10.4 (+2.6) | 0.0084 / 0.0109 |

The remaining cells hold 1–13 legs each: NFL std YES 21 (2 games), NHL tail-total NO 11 (3 games), NFL tail-total NO 4, NFL total YES 4, NCAAF team YES 1. NCAAB has no placed legs, which is consistent with the exclusion.

**Verdict (Maya):** in all three sports with enough legs, the anchor is at least as good as the ask on Brier wherever the two differ. The wide-book `*PROT` cell repeats CLA-306 (wide 90¢+ books hit far below ask) on a fresh four-day window. It also shows that the **ask − 3¢ anchor still overstates wide protected books by about 4 pp**. The NFL and NHL cells rest on 1–9 games, so they are descriptive only. None of the 20 cells reaches |z| 3.

### 2.2 Unselected tracker legs: does keep carry accuracy information?

`t2_keep_bins_panel.jsonl`. Tight books, ask ≥ 85¢, games before Dec 27. Bins: k1 keep > 0.85, k2 0.75–0.85, k3 0.65–0.75, k4 ≤ 0.65. There are 22 cells with n ≥ 30; selected rows:

| Sport | Ask band | Keep bin | n | Games | Hit | Mid | Ask | vs mid (z) | vs ask (z) |
|---|---|---|---|---|---|---|---|---|---|
| NBA | 85–90 | k1 | 2,666 | 109 | 0.869 | 0.863 | 0.870 | +0.6 (+1.0) | −0.1 (−0.2) |
| NBA | 85–90 | k2 | 87 | 46 | 0.828 | 0.856 | 0.878 | −2.8 (−0.7) | −5.1 (−1.2) |
| NBA | 90–95 | k1 | 2,432 | 109 | 0.917 | 0.911 | 0.918 | +0.6 (+1.1) | −0.1 (−0.2) |
| NBA | 90–95 | k2 | 297 | 88 | 0.909 | 0.906 | 0.924 | +0.3 (+0.2) | −1.5 (−0.9) |
| NBA | 95+ | k1 | 410 | 102 | 0.949 | 0.953 | 0.958 | −0.5 (−0.5) | −1.0 (−0.9) |
| NBA | 95+ | k2 | 353 | 106 | 0.938 | 0.947 | 0.957 | −0.9 (−0.7) | −1.9 (−1.4) |
| NBA | 95+ | k3 | 393 | 103 | 0.957 | 0.957 | 0.969 | 0.0 (0.0) | −1.2 (−1.2) |
| NBA | 95+ | **k4** | 225 | 73 | 0.947 | 0.965 | **0.982** | −1.8 (−1.3) | **−3.6 (−2.5)** |
| NCAAB (excl.) | 90–95 | k2 | 849 | 456 | 0.905 | 0.906 | 0.924 | −0.2 (−0.2) | −1.9 (−1.8) |
| NCAAB (excl.) | 95+ | k2 | 732 | 441 | 0.939 | 0.951 | 0.960 | −1.2 (−1.3) | −2.2 (−2.3) |
| NCAAB (excl.) | 95+ | k4 | 1,284 | 579 | 0.974 | 0.968 | 0.985 | +0.6 (+1.1) | −1.1 (−1.9) |
| NHL | 85–90 | k1 | 466 | 99 | 0.867 | 0.862 | 0.870 | +0.4 (+0.2) | −0.4 (−0.2) |
| NHL | 90–95 | k1 | 435 | 97 | 0.903 | 0.909 | 0.917 | −0.6 (−0.3) | −1.3 (−0.8) |
| NHL | 90–95 | **k2** | 68 | 41 | **0.985** | 0.916 | 0.931 | **+7.0 (+4.3)** | +5.4 (+3.7) |

The pattern is the same in every sport. The ask's overstatement grows as keep falls, because a low keep means a wide half-spread relative to `1 − mid`. The mid itself does not drift with keep. That is the mechanism behind CLA-581's ρ result, `ρ = (a − mid)/(1 − a)`, seen through the keep ratio. Keep and ρ are the same quantity up to a monotone transform at a fixed mid.

**The NHL 90–95¢ k2 cell** is 68 legs over 41 games and 12 dates, and **every one is a player-points NO ceiling**. Widths are 3¢ (62 legs), 4¢ (4) and 5¢ (2), and the legs went 67 of 68, including 24 of 25 on Dec 10. It is beyond a Bonferroni bar for 22 cells (|z| about 2.84), but it was found by slicing. It is in the same direction as CLA-542 §4.4 (NHL NO ceilings 90–95¢ +1.2 pp), and it runs into the runbook's warning against NO-ceiling traps. It is logged as **shadow lead S588-2** and is **not** a ticket rule (§7).

**Walk-forward (`t2_wf_keep_offset.jsonl`).** Each cell is sport × ask band × keep bin. For each test date the offset is `Σ_prior(y − mid)/(n_prior + 100)` from strictly earlier dates, and `p1 = clip(mid + offset)`.

| Sport | Scored legs | Brier mid | Brier ask | Brier mid + keep offset | Δ (offset − mid) | SE (game-clustered) | Verdict |
|---|---|---|---|---|---|---|---|
| NBA | 6,707 | 0.08658 | 0.08664 | 0.08669 | +0.000115 | 0.000061 | worse (z +1.9) |
| NCAAB | 7,953 | 0.07233 | 0.07248 | 0.07241 | +0.000090 | 0.000062 | worse (z +1.5) |
| NHL | 925 | 0.09402 | 0.09413 | 0.09431 | +0.000283 | 0.000196 | worse (z +1.4) |

**Verdict (Maya):** rejected (3 versions). In every sport with bid data, the mid beats the ask, and adding keep to the mid makes the forecast worse. Keep belongs in ordering by price efficiency (S581-1 = S542-1), never in the probability.

---

## 3. Ticket level: Sora's "95¢+ share" hypothesis

`t4_ticket_level.json`. Tickets on slates Dec 23–26 with no leg on a Dec 27+ game: 76. Settled: 72. **Wins: 0.** Of the 72, 32 have an ask on every leg and a recorded filled multiple (median multiple about 107x).

| Quantity (32 priced tickets) | Value |
|---|---|
| Expected wins, Σ product of anchors (mid if tight, else ask − 3¢) | 1.42 → P(0 wins) = 0.20 |
| Expected wins, Σ product of asks | 1.73 |
| Expected wins, Σ 1/filled multiple (the maker's fill price) | 1.99 → P(0 wins) = 0.105 |
| Fair value per $1 = product of anchors × filled multiple, tickets with ≤ 30% of legs at 95¢+ (n 28, mean share 8%) | **$0.40** (mean keep 0.89, mean ln M 4.39) |
| Same, tickets with > 30% of legs at 95¢+ (n 4, mean share 48%) | **$0.34** (mean keep 0.82, mean ln M 4.66) |
| CLA-542 formula `M^(1 − 1/keep)` (low / high share) | $0.60 / $0.39 |

How to read it:

- The 0-for-72 record is not evidence against "mid is truth" (P = 0.20).
- The fill price implied more wins than the asks did, which means the maker charged more than the product of asks. This matches CLA-547: fill ≈ A + f, +2% per same-game leg.
- Fair value per dollar comes out at **$0.40, not the formula's $0.60**. The keep formula assumes the maker pays the full product of asks (100% credit), but these fills paid about 1.73/1.99 ≈ 87% of it.
- The 95¢+ share comparison has 4 tickets on one side. It points the hypothesised way ($0.34 vs $0.40) but is untestable until about 30 high-share tickets settle.

**Correction to CLA-542 §5.3:** replace `M^(1 − 1/keep)` with `credit × M^(1 − 1/keep)`, where credit is the realised fill-to-ask ratio. That ratio was about 0.87 on Dec 23–26 tickets, and per CLA-581 it falls as posted size grows. The ranking of leg types does not change. The dollar levels drop by about 13% and should still never be quoted as forecasts.

---

## 4. Secure supply "right now", across 87 snapshots

### 4.1 Supply over the day

`t3_supply_series.jsonl`. Pregame legs with both quotes. Columns are legs / tight / secure / secure games; for NBA and NFL, `*PROT` floors are shown as total / tight / secure (ask ≥ 96¢).

| Snapshot (PT) | Slates | NBA | NBA `*PROT` | NFL | NFL `*PROT` | NHL | NCAAF |
|---|---|---|---|---|---|---|---|
| Dec 26 19:19 | 26–27 | 92/78/54/14 g | 32/25/4 | 39/38/32/10 g | 4/3/2 | 35/20/8/4 g | 3/3/3/1 g |
| Dec 26 23:53 | 26–27 | 142/108/55/12 g | 93/60/11 | 105/62/31/9 g | 71/28/0 | 23/19/4/4 g | — |
| **Dec 27 08:53** | 27–28 | **367/341/79/12 g** | **317/291/32** | **189/147/37/10 g** | 151/109/2 | 32/28/9/8 g | 5/5/4/2 g |
| Dec 27 11:23 | 27–28 | 383/367/83/12 g | 335/319/38 | 125/102/39/10 g | 87/64/5 | 38/29/8/7 g | 6/6/5/2 g |
| Dec 27 13:52 | 27–28 | 356/343/84/12 g | 308/295/39 | 68/56/17/4 g | 53/41/4 | 41/29/9/7 g | 6/6/5/2 g |
| Dec 27 16:10 | 27–28 | 215/177/72/11 g | 170/132/32 | 40/25/10/3 g | 32/17/3 | 40/30/11/6 g | 6/6/5/2 g |
| Dec 27 18:39 | 27–28 | 45/39/32/5 g | 24/18/13 | 12/11/9/2 g | 4/3/1 | 26/19/6/5 g | 6/6/5/2 g |
| Dec 27 21:14 | 27–28 | 13/10/10/3 g | 0/0/0 | 7/5/4/1 g | 3/1/0 | 21/17/3/3 g | 6/6/5/2 g |
| Dec 27 23:50 (CLA-542) | 27–28 | 50/33/18/4 g | 34/17/2 | 9/4/4/1 g | 5/0/0 | 21/18/4/4 g | 6/6/5/2 g |

Secure-only multiplier, one leg per game:

| Snapshot | Secure games (NBA/NFL/NHL/NCAAF) | Best-anchor leg per game: product of mids / asks → multiple | Lowest-ask secure leg per game → multiple (product of mids) |
|---|---|---|---|
| Dec 26 19:19 | 29 (14/10/4/1) | 0.425 / 0.597 → 1.67x | — |
| **Dec 27 08:53** | **32 (12/10/8/2)** | 0.294 / 0.407 → **2.46x** | **8.0x** (0.094) |
| Dec 27 11:23 | 25 (12/4/7/2) | 0.398 / 0.489 → 2.04x | — |
| Dec 27 23:50 | 11 (4/1/4/2) | 0.591 / 0.678 → 1.48x | — |

At the 08:53 peak the 129 secure legs were:

- NBA: 32 `*PROT` YES, 23 spread NO, 12 team-total YES, 8 team-total NO, 3 tail-total NO, 1 moneyline.
- NFL: 17 spread NO, 10 team-total YES, 4 tail-total NO, 4 team-total NO, 2 `*PROT` YES.
- NHL: 7 team-total NO, 1 spread NO, 1 team-total YES.
- NCAAF: 2 spread NO, 2 team-total YES.

**Verdict (Devon / Maya):**

- **Timing.** The morning pool (08:50–11:30 PT) holds about 3x the independent secure games of the overnight pool. It is also when `*PROT` books are tightest. That backs the runbook's "pregame, placed early after injury checks" rule with numbers, and it confirms CLA-542's M7 (the 23:50 supply was a lower bound).
- **The ceiling is structural.** Secure-only independent legs top out between 2.5x and 8x even at the peak. A 50x rung needs `Σ ln(1/ask) = 3.91`, and the whole secure set is about `ln 8 = 2.08` at best. Rungs from 50x to 1000x therefore always carry non-secure or same-game legs, in every sport mix seen.
- **NFL `*PROT` almost never clears 96¢ with a tight book**: 2 of 109 tight floors at 08:53 and at most 8 of 60 in any snapshot. An NFL "protected star floor" is in practice an 88–95¢ leg, in the band where CLA-559 found NFL `*PROT` < 96¢ at z −3.0.

### 4.2 Keep by sport × leg type over all snapshots

`t3_keep_by_type.jsonl`. Pregame rows with mid ≥ 85¢; each row is one ticker in one snapshot.

| Sport | Leg type | Tickers | Games | Median width | Median keep | p25 keep | Tight share | CLA-542 (one pool) |
|---|---|---|---|---|---|---|---|---|
| NFL | tail-total NO | 7 | 7 | 1¢ | **0.93** | 0.91 | 100% | 0.93 |
| NBA | tail-total NO | 4 | 4 | 1¢ | **0.93** | 0.87 | 100% | — |
| NFL | spread NO | 24 | 11 | 1¢ | **0.92** | 0.85 | 100% | 0.92 |
| NHL | spread NO | 16 | 13 | 2¢ | **0.92** | 0.89 | 100% | 0.95 |
| NHL | game total NO | 4 | 4 | 2¢ | 0.88 | 0.83 | 100% | — |
| NCAAF | spread NO | 8 | 3 | 2¢ | 0.83 | 0.79 | 100% | 0.85 |
| NFL | `*PROT` YES floor | 104 | 11 | 4¢ | 0.82 | 0.73 | 73% | **0.70** |
| NHL | team-total YES | 13 | 13 | 5¢ | 0.82 | 0.77 | 68% | 0.86 |
| NBA | `*PROT` YES floor | 345 | 16 | 4¢ | 0.80 | 0.71 | 91% | 0.74 |
| NBA | spread NO | 94 | 19 | 1¢ | 0.80 | 0.66 | 95% | 0.80 |
| NBA | team-total YES / NO | 36 / 29 | 19 / 18 | 2¢ | 0.80 / 0.80 | 0.66 / 0.59 | 95% / 97% | 0.75 / 0.66 |
| NCAAF | team-total NO / YES | 3 / 2 | 2 / 2 | 2¢ | 0.80 / 0.72 | 0.80 / 0.50 | 98–100% | 0.89 / 0.80 |
| NFL | team-total YES | 21 | 11 | 2¢ | 0.66 | 0.50 | 100% | 0.80 |
| NHL | team-total NO | 23 | 17 | 6¢ | **0.62** | 0.52 | 43% | 0.70 |
| NFL | team-total NO | 14 | 9 | 3¢ | **0.57** | 0.50 | 100% | — |

Why NFL team totals keep so little: these legs are priced at 97–99¢. A 1–2¢ half-spread there is a large share of `1 − mid` (CLA-542 §9). NBA spread NO has a 1¢ median width but a p25 keep of 0.66 for the same reason.

**Verdict:** the ranking by leg type is stable across snapshots and sports. The most efficient legs are game-line NO tails and spread NO (NFL, NHL, NBA), then the NHL game total. Protected floors sit in the middle. NHL team-total NO and NFL team totals are the least efficient. Ordering should therefore stay "tightest relative spread first" (S581-1), applied within Blaine's probability floor and the `*PROT` rules.

---

## 5. Desk-check of CLA-542's `combo_transfer_lint.py` (not executed; rebuilt in jq)

Full table: `CLA-588_scripts/lint_desk_check.md` (fork). **Parity:**

- registry: 102 of 102 core-6 series match on sport, kind and YES-only.
- lint: 86 of 86 rows of the 23:50 pool match on kind, tight, anchor, status and secure, including the 6 legs at exactly 5¢.
- supply: 11 games; products 0.591 / 0.678.
- backtest: counts and hit/ask match in all five sports; walk-forward Brier and SE match exactly, with no leakage. The only mismatch is the second decimal of z (D7).

Material defects. None is triggered by today's inputs, but all must be fixed before any shadow run:

| ID | Location | Defect | Consequence | Fix |
|---|---|---|---|---|
| D1 | `lint_leg` (≈ L111) | `yes_only` hard-coded to `False`; the registry is never read | A NO on a YES-only event (NBA GAME/1H/1Q/RACE, the 3 NCAAF YES-only series) passes | Pass the registry in and look up `yes_only` by series; BLOCK when it is missing |
| D2 | `lint_leg` / `kind_of` | Unknown series fall through to `game`; NO is blocked only for NCAAB | A non-core-6 NO leg would PASS, which breaks the core-6 rule | `sport ∉ CORE6` or series ∉ registry → BLOCK `unknown_series` |
| D3 | `lint_leg` (≈ L122) | The empty-book veto needs a bid to be present | An 85¢+ leg with **no bid** is not blocked | Treat `bid is None` like `bid < 0.30` |
| D4 | `supply` (≈ L157) | The best leg per game ignores the `fair_log_keep` tie-break | Results depend on input order on ties | Sort key `(secure, p_anchor, fair_log_keep)` |

Minor items: D5, a fragile prop-token regex; D6, NO on `*PROT` can still be marked secure; D7, z computed from unrounded values; D8–D12, dead `cwbb` code, crash paths on malformed rows and schema drift.

---

## 6. Red-team (Maya)

- **M1. Placed-leg window.** §2.1 covers 4 slates. NFL and NHL cells come from 1–9 games, and the "nobid" `*PROT` rows all come from Dec 26 waves whose fill rows recorded no bid: placer waves D26/D26EVE plus manual and untracked tickets. CLA-577 found the manual path skips the injury check, which may lower hit rates for reasons unrelated to price. The NFL 24/32 should not be read as a book effect.
- **M2. Tracker panel coverage.** Bids exist only for NBA props, NCAAB game lines and NHL points through Dec 21. NFL, NCAAF and MLB still have **no unselected bid panel** outside SQLite, so §2.2 transfers only to those three sports. The NFL and NCAAF keep tables in §4.2 are quote-only.
- **M3. Snapshot weighting.** §4.2 counts each ticker once per snapshot, so markets listed early and often weigh more. The ticker and game counts are shown so this can be checked. The ranking survives looking at p25 keep as well as the median.
- **M4. Ticket test power.** 32 priced tickets and 0 wins. The P(0) values and the $0.40 / $0.34 split are descriptive. "Credit ≈ 0.87" uses Σ product of asks / Σ 1/fill on those tickets, which is dominated by the low-multiple tickets.
- **M5. Overlap with siblings.** Keep ordering is CLA-581's S581-1. The wide-book `*PROT` deficit is CLA-306. The NFL `*PROT` < 96¢ deficit is CLA-559. This brief adds the keep-bin walk-forward, the 87-snapshot supply clock, real-bid placed cells and the lint desk-check. It does not rediscover those results.
- **M6. Multiple-testing ledger.** This brief adds 20 descriptive placed cells, 22 keep-bin cells, **3 walk-forward versions (all rejected)** and 1 ticket comparison. The one cell beyond Bonferroni (NHL 90–95¢ k2) is logged as a shadow lead only.

---

## 7. Deliverable: features, thresholds, pseudocode, shadow schema, promotion criteria

### 7.1 Features (additions to CLA-542 §6.1; all as of quote time)

| Feature | Definition |
|---|---|
| `book_state` | `nobid` if bid is null; `empty` if bid < 0.30 and ask ≥ 0.85; `tight` if `ask − bid < 0.0501`; else `wide` |
| `p_anchor` | `mid` if tight. If wide: `ask − 0.03`, **and record `wide_prot_flag` on `*PROT` YES** (wide protected books ran about 4 pp below this anchor, §2.1). `nobid` / `empty` → BLOCK |
| `keep` | `ln(ask)/ln(mid)`, defined only when tight; null otherwise |
| `rho` | `(ask − mid)/(1 − ask)` (CLA-581); logged only |
| `supply_clock` | Per snapshot and sport: `secure_games`; `supply_ratio = secure_games / max(secure_games over the slate's earlier snapshots)` |
| `credit` | Per filled ticket: `Π ask / fill_price`, logged after the fill |

### 7.2 Pseudocode (shadow monitor; the placer is not changed)

```
for snap in pool_snapshots(slate):                       # every prewarm refresh
    rows = [lint_leg_v2(l, registry) for l in snap.legs]  # D1–D4 fixed; unknown series -> BLOCK
    for sp in CORE6 - {ncaab}:
        sec = [r for r in rows if r.sp == sp and r.secure]
        log supply_clock(snap.gen, sp, len(sec), n_games(sec), peak_so_far[sp])
    best = one_per_game(rows_secure, key=(p_anchor, keep))     # D4 tie-break
    log secure_only_multiple(best), min_ask_multiple(rows_secure)
at placement (shadow only):
    warn "supply_low" if Σ secure_games < 0.5 * slate_peak_secure_games   # e.g. 11 vs 32 on Dec 27
    warn "wide_prot" for every *PROT YES leg with book_state == wide
    order independent fillers by keep descending within Blaine's floor      # S581-1 (= S542-1)
after fill:
    log credit = Π ask / fill_price; fair_value = Π p_anchor × filled_mult
```

### 7.3 Shadow-output schemas

- `cla588.supply_clock.v1`: `snapshot_gen, slates[], sport, legs, tight, secure_legs, secure_games, prot_legs, prot_tight, prot_secure, peak_secure_games_so_far, supply_ratio`
- `cla588.leg_book.v1`: `ticker, side, sport, cls, ask, bid, book_state, mid, p_anchor, keep, rho, secure, wide_prot_flag` (+ `outcome, graded_at` only after the seal for that date is lifted)
- `cla588.ticket_value.v1`: `ticket, slate_date, n_legs, n_tight, share_95, prod_ask, prod_anchor, filled_mult, credit, fair_value_per_dollar, ticket_keep, supply_ratio_at_placement` (+ `won, revenue` after settlement)

### 7.4 Promotion criteria (nothing is promoted)

| ID | Candidate | Status | Promote only if |
|---|---|---|---|
| S542-1 → **merged into S581-1** | Fillers ordered by keep (= `ln a/ln mid`) | Shadow | CLA-581 criteria: forward t ≥ 3.0 on misses per block over ≥ 20 slates, hit no worse than −1 pp, then Blaine |
| **S588-1** | `supply_low` placement-timing warning plus supply clock | Shadow monitor (quotes only, no accuracy claim) | 20 forward slates showing tickets placed at `supply_ratio ≥ 0.8` have more independent secure games per ticket **and** a fair value per dollar no lower than night tickets (t ≥ 3.0 on the per-ticket difference). Then Blaine. Timing is already runbook policy, so this only measures it |
| **S588-2** | NHL player-points NO ceiling, 90–95¢, keep 0.75–0.85 (67/68, +7.0 pp vs mid) | Shadow lead only | Runbook bars NO-ceiling traps. Needs ≥ 150 forward legs over ≥ 15 dates, hit ≥ mid + 2 pp at t ≥ 3.0, a mechanism note, and Blaine's explicit decision on player NO legs. Paper single contracts first |
| S588-3 | `wide_prot_flag` (wide `*PROT` YES books are not secure, anchor ask − 3¢ still about 4 pp high) | Audit tag | Already CLA-306 policy. Tag only |
| S542-2 | NCAAF `secure_unproven` | Unchanged | No NCAAF 90¢+ leg graded before the seal; the gate stays at 150 legs / 15 games |
| S542-3 | NHL / MLB team-level YES floor as the star-floor analog | Spec only | Needs an unselected NHL team-total YES panel; none exists outside SQLite. NHL TT YES keep 0.82, 68% tight |
| — | Keep-bin probability offset | **Rejected** (3 WF versions) | — |
| — | Lint port v1 | **Blocked** until D1–D4 are fixed | Rerun the parity jq passes in `lint_desk_check.md` after the fix |

---

## 8. Per-sport transfer summary (analog, data, expected effect on leg hit probability, test plan)

| Sport | Analog of "what can go in, right now" | Data available (no SQLite) | Expected effect on leg hit probability | Test plan |
|---|---|---|---|---|
| **NBA** | Full access. `*PROT` YES floors (345 tickers over two days; about 10% secure at 96¢ with a tight book), spread / team-total / tail-total NO, YES-only game markets | Placed legs with outcomes (Dec 23–26, 1,048 unique; 903 with a bid), tracker panel (14k), 87 snapshots | None from class or keep; mid calibrated across keep bins. **Wide `*PROT` −3.9 pp vs anchor** (n 60) | S581-1 forward; S588-3 tag; grade the `*PROT` 96¢+ split once the seal lifts |
| **NFL** | `*PROT` YES (only 2 of 109 tight floors at 96¢+ at the peak), spread / tail-total NO with the best keep on the board (0.92–0.93) | Placed (Dec 25–26, 2 games), snapshots; **no tracker bid panel** | `*PROT` < 96¢ likely below ask (CLA-559 z −3.0; here 24/32 with no bid, n.s.). Game-line NO legs: none expected | Build an NFL unselected bid panel from `data/raw/weekend_football/*` ladders; week-clustered test after Week 18 |
| **NHL** | No YES player props. Spread NO (keep 0.92), game total NO (0.88), team-total YES (0.82) as the floor analog; team-total NO is the least efficient (0.62) | Tracker NHL points (Dec 3–21), placed legs, snapshots | Mid calibrated in k1. **S588-2: NO ceilings 90–95¢ k2 +7.0 pp (shadow)** | S588-2 forward count; S542-3 needs a team-total YES unselected panel |
| **NCAAF** | Bowls: spread NO (0.83), team totals; 2 secure games per slate | Snapshots; placed legs end Nov 28 (+1 Dec 26 leg) | Unproven (−8.4 pp at 90¢+ on 30 legs, CLA-542) | S542-2 unchanged; grade bowl legs from Jan 2 onward once the seal lifts |
| **NCAAB** | Excluded by rule (no placed legs Dec 23–26) | Tracker game lines (16k) | Counterfactual: mid calibrated across keep bins; ask −1.1 to −2.2 pp at 95¢+ | No live test; counterfactual only |
| **MLB** | No series listed (offseason) | Model walk-forward buckets only | Unknown on Kalshi; player floors are Dabble-only unless MLB `*PROT` lists | Registry snapshot at the 2027 opener; supply clock from day 1 |

**Dabble (exactly 16 legs).** The transfer lessons: the price is the leg probability, and a wide book is not evidence of a high probability. For the 16-leg list, take legs whose book was tight at the de-vig point and fill across independent games. On Dec 27 morning there were 32 secure independent games across 4 sports, enough to fill a 16-leg slip without same-game stacking. At night there were 11, which is not enough. **Build Dabble lists from the morning pool (after the 2:30 PM PT NHL goalie report on NHL slates), not from the overnight pool.**

**Pre-bet and post-mortem audit additions (spec only):**

1. Log `supply_ratio` at placement.
2. Log `book_state` per leg, and BLOCK `nobid` / `empty`. The Dec 25–26 NFL `*PROT` legs had no recorded bid.
3. Log `credit` and `fair_value_per_dollar` per ticket, so a post-mortem can separate variance from markup. On Dec 23–26 tickets, fair value averaged $0.40 per $1 before variance.

---

## 9. Exploration log (Sora, 15% slot)

- **Credit, not keep, is the bigger lever at 100x.** On the 32 priced tickets, the fill took about 13% off the product of asks, while the keep formula's spread cost took about 40%. The two compound. Testable: across tickets of the same M, `fair_value` should fall with both `1 − credit` and `1 − keep`, and CLA-581 says credit falls with posted size. Sent to Maya. It needs about 30 more settled tickets.
- **Morning-peak supply also explains Dabble.** Overnight pools under-fill a 16-leg independent list (11 games). This may account for some of the same-game stacking on night slips. Testable on Dabble history: hit rate of slips by build hour. The data is in `research/freebuff_runs/dabble_hedge_legs.csv` (to Dec 11).
- **NFL protected floors are a wide-book family that tightens in the morning** (median keep 0.70 at night against 0.82 over the day). If the CLA-559 NFL `*PROT` < 96¢ deficit is partly a wide-book effect, it should shrink for floors placed in the morning. That can be tested on Dec 21–26 fills once their bids are recovered.
- **Dead end:** looking for an accuracy signal in keep. Three walk-forward versions lost to the plain mid. Family closed.

---

## 10. Files

`research/claude_architect/reports/CLA-588_scripts/`:

- `README.md` (programs)
- `fill_legs_raw.jsonl`, `fill_legs_y.jsonl`, `uleg.jsonl`
- `t1_class_book.jsonl`
- `t2_keep_bins_panel.jsonl`, `t2_wf_keep_offset.jsonl`
- `t3_supply_series.jsonl`, `t3_keep_by_type.jsonl`, `t3_err.txt` (empty)
- `t4_ticket_level.json`, `tk_settle_open.jsonl`
- `lint_desk_check.md`

A temporary raw settlement extract covering all tickets was used only through the join to tickets with no Dec 27+ legs, then deleted. No Dec 27+ ticket outcome was printed or analysed.
