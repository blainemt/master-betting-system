# Dec 26 2026 evening execution note (Kalshi Market Scout, 8:00 PM PT pass)

Source: research/execution_audit/2026-12-26.md and CUMULATIVE.md, regenerated 8:00 PM PT by execution_audit.py (read-only, no orders, no RFQs).

## New wave since the 2:57 PM PT pass: Grok Bot executor GB-144 (D26EVE_PROT_*), placed 4:31-4:50 PM PT

| tag | legs | stake $ | posted x | all-in x | fill/fair(a) | quote age s | result |
|---|---|---|---|---|---|---|---|
| D26EVE_PROT_MAX | 52 | 5.00 | 42.60 | 32.29 | 0.758 | 14.5 | unsettled |
| D26EVE_PROT_100X | 64 | 4.97 | 162.36 | 143.84 | 0.886 | 13.1 | lost |
| D26EVE_PROT_250X | 86 | 4.79 | 1941.19 | 549.81 | 0.283 | 8.1 | lost |
| D26EVE_PROT_500X | 82 | 4.79 | 1356.46 | 549.81 | 0.405 | 7.4 | lost |
| D26EVE_PROT_1000X | 94 | 4.81 | 6325.19 | 1038.46 | 0.164 | 7.3 | lost |

Wave: n=5, $24.15 staked, median fill/fair 0.405, 1/5 >= 0.85, 100% of posted size filled, 0 slippage vs maker quote, fee 6.4-6.5% of stake (matches formula). EV given up vs posted (legs fair at ask) about $12.1 on $24.15. 4 settled, 0 won, -$19.35.

Second Grok Bot executor wave today to accept fills far below the 0.85 requote target (GB-141 at 2:16 PM: 0.788/0.562/0.177). Same pattern: once posted goes above about 1000x, makers fill at about 550x-1170x no matter what is posted, so fill/fair falls to 0.16-0.41.

## Loss analysis (4 settled losers)
- All 4 died on the same leg: KXNBA3PTPROT-26DEC26TORORL-TORIQUICKLEY5-1 (Immanuel Quickley 1+ threes, YES), side_ask 0.82-0.84, model_p 0.857. That was the only missed leg on each ticket so far (hits 22/32/28/34, 41-59 legs not yet final when graded).
- Why: one leg priced near 0.83 sat in all four tickets, so one miss killed the whole wave. The model edge on it was only 1.7-3.7 pp over ask. This is not a pricing error. It is concentration: the same 17% risk was taken 4 times.
- Rule that would have avoided it: a cap on shared legs across a wave (no leg in more than 2 tickets of a wave unless model_p - side_ask >= 5 pp). This is the same family as prereg H24 (same-game miss clustering, scored on or after Jan 1 2027). Proposed out-of-sample test: from Dec 27, score waves for P(all tickets lost on one shared leg) against a simulated wave with the shared-leg cap, using leg_grades. Prereg to be written before any Dec 27+ outcomes are read.
- The rest of the GB-144 legs were in line (no other misses at grade time).

## Not gradable for fill/fair (no maker quote logged)
Untracked or manual fills on the Dec 26 slate: blaine_manual VKA5VBCUX (32 legs, $14.88, lost; 4 CIN@IND NFL yardage legs missed: Burrow 200+ pass yds, Chase 50+, Gesicki 15+, Higgins 40+), untracked J433D7LNP (46 legs, $8.95), 32KXFZM2M (52 legs, $4.98), ODN7H3D7K (40 legs, $5.00), plus 3 tag-less combo_fill rows (QF5TMGMHW 65 legs, AV6C2BC6R 58, K6XOSNXXI 53). Placers should log the chosen RFQ quote so these can be audited.

## Cumulative post-rule (n=182, 48 waves)
By posted multiple, median fill/fair: <25x 0.959 (n 26), 25-100x 0.737 (33), 100-300x 0.722 (34), 300-1000x 0.581 (40), >=1000x 0.275 (49). No bucket has n >= 147, so still no per-bucket floor (confidence low). Overall share >= 0.85 is 25%.

## Actionable
1. Grok Bot executors (GB-141, GB-144): enforce the 0.85 requote target before accepting. Accepting 0.16-0.41 cost about 60-84% of EV on those tickets before any model edge.
2. Posted >=1000x: makers cap the real payout at about 550x-1170x. Target <=300x posted, or requote until fill/fair >= 0.85.
3. Cap shared legs across a wave (above). The Quickley leg alone took out 4 of 5 GB-144 tickets.
