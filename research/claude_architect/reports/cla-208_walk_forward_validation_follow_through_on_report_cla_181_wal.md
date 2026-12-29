# CLA-208 — Follow-through on CLA-181: does the NCAAB price cap survive build-time quotes, and what must change before it ships

Worker 4, 2026-12-27. Research and specification only. No bets, RFQs, database reads, production edits, commits or pushes.

## 1. Verdict

CLA-181 promoted one change: for NCAAB legs the model rates 0.90 or higher, use `min(cal_p, ask)` instead of the model probability, both in parlay math and in the 0.90 screen. **That promotion stands.** The result does not depend on the last pre-game quote, which was the main untested risk. Three things in its specification need correcting before it ships, and one of its shadow items needs a harder bar.

No new graded slates exist since CLA-181 was written (the tracker log was last written at 7:14 PM PT on Dec 26). So this is not a second forward test. It re-cuts the same Dec 3–26 legs and fills along lines CLA-181 did not: quote time, anchor definition, market, tie order, placed tickets, and an expanding refit.

| # | Question CLA-181 left open | Result | Verdict |
|---|---|---|---|
| 1 | Does the cap need the closing quote? | No. With quotes taken 12, 6, 3 and 1 hours before tip the Brier gain is −0.0038 to −0.0048 in both windows (z −3.2 to −5.4), and the 0.90 screen lifts hit rate by 2.1 to 2.8 pp from 12 hours in | **Promotion stands** |
| 2 | Was the promoted rule the tested rule? | No. The prototype switches to the mid on quotes 8c or wider; CLA-181's tables tested the plain ask. The hybrid is the least sharp of five anchors, or tied for it, in all 8 checkpoint-by-window cells | **Ship plain `min(cal_p, ask)`**; drop the hybrid from the promoted rule |
| 3 | Is the capped number calibrated at build time? | Slightly high. Three to twelve hours out the ask cap over-states by 0.6 to 1.8 pp per leg. `min(cal_p, ask − width/4)` is within 0.9 pp in all 8 cells, but I chose it after seeing the data | **Shadow** the quarter-width version |
| 4 | Does it hold for every NCAAB market? | Brier change is negative in 10 of 10 market-side-window cells. Only spreads are individually significant forward; totals YES is −0.0009 (SE 0.0024) | Promote for all NCAAB markets; no separate claim for totals |
| 5 | Is the five-leg ticket check sound? | Not as written. Tied model probabilities make the win count depend on row order: 31 to 39 of 46 forward tickets | **Fix the order** in the spec (section 5.2) |
| 6 | Do wide quotes matter at build time? | More than at the close. 16–49% of 90c+ legs are quoted 8c or wider 6–12 hours out, against 4–7% at the last quote. Quotes 3–5c wide run 2.2 to 4.6 pp under the ask in all 6 cells | Wide flag stands; **promote** "show the mid when width is over 2c" in the pre-bet audit |
| 7 | Does the additive RFQ price predictor hold under daily refits? | Any additive floor beats the product of asks (paired −0.35 log units, SE 0.11). The fitted bucket constants do not beat the unfitted $0.0006 rule (−0.024, SE 0.036) and tie it when weighted by stake | **Stays shadow**; simplify to one constant; add a paired test to its bar |
| 8 | Do in-play fills drive the RFQ result? | No. Error is 0.21 on 25 after-tip fills and 0.25 on 65 pre-game fills | Closed |
| 9 | Should the cap extend to other sports or Dabble? | NBA: still a no-op 6 hours out. NHL: −0.0002 to −0.0004. Dabble `min(model, no-vig)`: −0.0024 pooled, not significant, reversed on the last two slates | **Reject** the extension; log only |
| 10 | Are CLA-181's promotion checks passable? | Its four checks pass only 6 of 12 historical six-date windows, although the Brier check passes 12 of 12 | **Revise** two checks (section 6) |
| 11 | Protected floors | Unchanged by any of this. Placed protected YES floors asked 90–95c hit 85.2% (291 legs); those asked 96c or more hit 89 of 89, including 40 of 40 on Dec 26 | No new rule here; supports the 96c floor already proposed in CLA-178 and CLA-184 |

What the owner should take from this:

- The Bet Placer ticket for the NCAAB cap can go ahead with the plain ask. It works on the quotes the builder actually sees: placed NCAAB legs went in a median 2.9 hours before tip.
- On real tickets the cap removes over-statement but not weakness. Placed NCAAB legs where the model sat more than 5 pp above the placed ask hit 71.6% against a 79.8c ask and an 89.0% model (116 legs, 40 tickets).
- The class that cost the most is still untouched. Protected star floors asked 90–95c are 5 to 9 pp under their ask, and the NBA model already sits at the price, so a price cap cannot help there.

## 2. Scope and terms

CLA-181 listed what it could not test. This run takes five of those items plus four it did not list.

| Item | Source of the gap |
|---|---|
| Quote time: every CLA-181 number uses the last pre-game quote | Not listed in CLA-181; found here |
| Anchor: prototype (hybrid) differs from the tested rule (ask) | Not listed; found here |
| Five-leg test depends on tie order | Not listed; found here |
| Promotion checks never tried against history | Not listed; found here |
| In-play fills not separated | CLA-181 section 7 |
| Single fit/score split for the RFQ constants | CLA-181 section 6 asks for weekly refits |
| Placed NCAAB legs never joined to model probabilities | CLA-181 section 4.8 used asks only |
| Dabble: "the 90%+ claims do not apply" | CLA-181 section 4.8 |
| Whether production already caps NCAAB | CLA-181 section 7 |

Terms:

- **`cal_p`**: the production calibrated model probability logged with a quote.
- **Ask, bid, mid, width**: own-side Kalshi quote; mid is the average; width is ask minus bid.
- **Gap**: hit rate minus stated probability, in percentage points (pp). Negative means over-confident.
- **Brier change**: Brier score of a rule minus that of raw `cal_p` on the same legs. Negative is better.
- **Claim window**: Dec 3–16, what the studies behind the "Gap context" paragraph could see. **Forward window**: Dec 17–26 (NCAAB tracked legs end Dec 23).
- **Checkpoint**: the latest tracker quote at or before tip minus 12, 6, 3 or 1 hours. "First" is the first quote logged; "last" is the last pre-game quote.
- **Fair multiple**: 1 divided by the product of a combo's leg asks.

## 3. Data, split and method

| Source | Rows used | Dates | Supplies |
|---|---:|---|---|
| `CLA-181_scripts/wf90.jsonl` | 4,939 NCAAB legs with `cal_p` ≥ 0.90 | Dec 6–23 | Last-quote ask, bid, `cal_p`, result, series |
| `CLA-185_scripts/panel.jsonl` | 32,773 tracked legs (NBA, NCAAB, NHL) | Dec 3–26 | Quote and `cal_p` at first, 12 h, 6 h, 3 h, 1 h and last |
| `CLA-181_scripts/fills_sp.jsonl` | 223 December combo fills | Dec 1–26 | Fill price, product of asks, legs, sports, stake |
| `CLA-185_scripts/placed.jsonl` | 18,117 ticket-leg rows | Sep 23–Dec 26 | Hours to tip at placement |
| `CLA-175_scripts/tl.jsonl` | 18,202 ticket-leg rows | Sep 23–Dec 26 | Placed ask, result, leg class |
| `CLA-088_scripts/legs_u.jsonl` | 409 graded Dabble legs with model and no-vig probability | Oct 21–Dec 25 | NBA and NHL only |

Method:

- **No fitted parameters in the cap.** `min(cal_p, ask)` has nothing to fit, so both windows are honest tests of it. For that reason the as-of tables use all 14 claim-window dates; CLA-181's tables start at Dec 6 because its comparison rules needed three training dates.
- **Fitted items are walk-forward.** The RFQ constants and the wide-quote fraction are refit before each date on strictly earlier dates only.
- **Standard errors** are clustered by slate date. A cell with one or two dates has no usable error and is shown without one.
- **Tools.** The runner refused Python again, so every figure comes from inline `jq`. The programs and check values are in `CLA-208_scripts/README.md`. The prototype in section 5.4 has not been executed.
- **Coverage.** Tracked legs with a model probability and a two-sided quote exist for NBA, NCAAB and NHL only. NFL appears on placed legs; NCAAF and MLB have no usable sample in these windows.

## 4. Results

### 4.1 CLA-181's numbers reproduce

| Check | CLA-181 | This run |
|---|---|---|
| NCAAB forward legs, hit rate, mean `cal_p` | 2,068, 91.5%, 95.0% | 2,068, 91.54%, 94.97% |
| Brier of raw `cal_p`, forward | 0.07769 | 0.07769 |
| Brier change of `min(cal_p, ask)`, forward | −0.0038 (0.0008) | −0.00380 (0.00079) |
| Same, Dec 6–16 | −0.0073 (0.0016) | −0.00729 (0.00164) |
| Gap of `min(cal_p, ask)`, forward and Dec 6–16 | −0.6, −0.2 | −0.60, −0.24 |
| Five-leg tickets, forward | 46 tickets, 36 won, 35.3 predicted | Same in the file's row order; 31 to 39 won in other orders (section 4.5) |
| Forward fills, mean ln(price / product) | 93, 0.73 | 93, 0.726 |
| Error of frozen bucket constants; of the $0.0006 rule | 0.23; 0.29 | 0.230; 0.290 |
| Quotes 8c or wider, claim window | 341 legs, −16.8 (4.2) | 341 legs, −16.8 (4.2) |

Every figure matched. The one qualification is the ticket count, covered below.

### 4.2 The cap does not need the closing quote

NCAAB legs with `cal_p` ≥ 0.90 at each checkpoint, using the ask and `cal_p` from that same checkpoint. Claim window is Dec 3–16 (14 dates); forward is Dec 17–23 (6 dates; 5 at the 12 h and 6 h checkpoints).

| Checkpoint | Median hours before tip (claim, forward) | Legs (claim, forward) | Raw gap, pp | Capped gap, pp | Brier change, claim (SE) | Brier change, forward (SE) |
|---|---|---|---|---|---:|---:|
| First quote | 22.5, 21.8 | 3,940, 2,059 | −2.2, −3.5 | −1.4, −1.9 | −0.0022 (0.0007) | −0.0026 (0.0010) |
| 12 h | 17.3, 18.4 | 3,339, 1,421 | −2.3, −4.3 | −0.6, −1.8 | −0.0038 (0.0012) | −0.0043 (0.0008) |
| 6 h | 8.0, 10.9 | 3,675, 1,553 | −2.8, −4.2 | −0.8, −1.4 | −0.0043 (0.0012) | −0.0043 (0.0008) |
| 3 h | 4.3, 5.8 | 3,824, 1,847 | −2.8, −3.8 | −0.6, −1.0 | −0.0044 (0.0011) | −0.0044 (0.0011) |
| 1 h | 2.0, 2.9 | 3,907, 2,008 | −2.7, −3.3 | −0.4, −0.6 | −0.0048 (0.0013) | −0.0043 (0.0009) |
| Last | 1.0, 1.8 | 3,948, 2,068 | −2.7, −3.4 | −0.3, −0.6 | −0.0055 (0.0016) | −0.0038 (0.0008) |

The 0.90 screen at the same checkpoints (a leg passes if `min(cal_p, ask)` is still 0.90 or higher):

| Checkpoint | Claim: raw hit, kept (share), kept hit, dropped hit | Forward: raw hit, kept (share), kept hit, dropped hit |
|---|---|---|
| First quote | 92.4%, 3,715 (94%), 93.4%, 76.4% | 91.5%, 1,871 (91%), 92.6%, 80.3% |
| 12 h | 92.2%, 2,889 (87%), 94.4%, 78.2% | 90.5%, 1,181 (83%), 93.1%, 77.9% |
| 6 h | 91.8%, 3,136 (85%), 94.1%, 78.7% | 90.7%, 1,284 (83%), 93.5%, 77.3% |
| 3 h | 91.9%, 3,267 (85%), 94.1%, 78.8% | 91.2%, 1,527 (83%), 93.7%, 79.1% |
| 1 h | 92.0%, 3,303 (85%), 94.5%, 78.0% | 91.6%, 1,663 (83%), 93.9%, 80.6% |
| Last | 92.0%, 3,298 (84%), 94.7%, 78.5% | 91.5%, 1,696 (82%), 93.6%, 82.0% |

Reading the tables:

- From 12 hours in, the Brier gain is the same size at every checkpoint and is 3.2 to 5.4 standard errors from zero in both windows. The gain at the last quote is not a closing-line artefact.
- The screen lifts the hit rate of the 90%+ set by 2.1 to 2.8 pp from 12 hours in, and the removed legs hit 77–82%.
- At the first quote (about 22 hours out) the gain is roughly half as large. Quotes are widest there, so the ask is a poor price (section 4.6).
- The capped number is still a little high before the last quote: −0.6 to −1.8 pp at 12 h, 6 h and 3 h. Section 4.3 addresses that.

Which checkpoint matters in practice: the 1,159 placed NCAAB ticket-leg rows with a known tip went in a median 2.9 hours before tip (middle half 1.3 to 4.9 hours). 15% were placed 6 or more hours out and 9% after the scheduled tip.

### 4.3 Which anchor: ask, hybrid, mid, or something between

CLA-181's tables tested `min(cal_p, ask)`. Its prototype and section 5.1 specify something else: the mid when the quote is 8c or wider, otherwise the ask. That hybrid was never scored. Five anchors, same legs as section 4.2:

Gap in pp (claim, forward). Standard errors are 0.5 to 0.9 pp in every cell.

| Anchor inside `min(cal_p, ·)` | 12 h | 6 h | 3 h | Last |
|---|---|---|---|---|
| Ask (tested in CLA-181) | −0.6, −1.8 | −0.8, −1.4 | −0.6, −1.0 | −0.3, −0.6 |
| Hybrid: mid if width ≥ 8c, else ask (CLA-181 prototype) | +1.5, −0.6 | +0.3, −0.6 | −0.0, −0.3 | +0.2, −0.2 |
| Mid | +2.3, +0.4 | +1.2, +0.2 | +0.9, +0.5 | +0.9, +0.4 |
| Mid if width > 2c, else ask | +2.2, +0.3 | +1.1, +0.0 | +0.8, +0.2 | +0.7, +0.1 |
| Ask − width/4 | +0.5, −0.9 | +0.0, −0.8 | +0.0, −0.4 | +0.2, −0.2 |

Brier change against raw `cal_p`, in units of 0.0001 (claim, forward). Standard errors are 8 to 18 units.

| Anchor | 12 h | 6 h | 3 h | Last |
|---|---|---|---|---|
| Ask | −38, −43 | −43, −43 | −44, −44 | −55, −38 |
| Hybrid | −19, −36 | −39, −37 | −40, −41 | −49, −32 |
| Mid | −20, −44 | −40, −43 | −41, −45 | −50, −34 |
| Mid if width > 2c | −20, −44 | −39, −42 | −40, −44 | −49, −34 |
| Ask − width/4 | −37, −47 | −46, −46 | −45, −47 | −55, −38 |

Share of these legs quoted 8c or wider: 51% and 25% at 12 h, 22% and 17% at 6 h, 8% and 15% at 3 h, 4% and 8% at the last quote.

- **All five anchors work.** Every cell is a Brier gain of at least two standard errors except the hybrid and the two mid rules at 12 h in the claim window.
- **The hybrid is the least sharp, or tied for it, in all 8 cells**, trailing the best anchor by 0.0005 to 0.0019. At the last quote in the forward window it is 0.0006 worse than the plain ask (SE 0.00035). It should not be the promoted rule: it was not tested by CLA-181 and it is never the best choice here.
- **The ask cap is over-confident in all 8 cells** (−0.3 to −1.8 pp) and **the mid cap is under-confident in all 8** (+0.2 to +2.3 pp).
- **Ask minus a quarter of the width sits between them**: within 0.9 pp in all 8 cells, and best or tied-best on Brier in 7 of 8. The Brier differences are far inside one standard error, and I picked the quarter after seeing the wide-quote table in section 4.6. It is a shadow candidate, not a finding.

### 4.4 Where the gain comes from

**By how far the model sits above the ask.** NCAAB `cal_p` ≥ 0.90, last quote, CLA-181's walk-forward rows.

| `cal_p` minus ask | Dec 6–16: legs, `cal_p`, ask, hit | Hit − `cal_p` (SE) | Hit − ask (SE) | Dec 17–23: legs, `cal_p`, ask, hit | Hit − `cal_p` (SE) | Hit − ask (SE) |
|---|---|---:|---:|---|---:|---:|
| 0 or less | 1,505, 94.5, 97.2, 96.1 | +1.6 (0.6) | −1.0 (0.6) | 1,052, 94.4, 97.1, 94.8 | +0.3 (0.5) | −2.4 (0.6) |
| 0 to 2 pp | 412, 95.5, 94.6, 94.2 | −1.3 (1.2) | −0.5 (1.2) | 322, 95.8, 95.0, 91.3 | −4.5 (2.1) | −3.7 (2.1) |
| 2 to 5 pp | 389, 95.6, 92.2, 94.3 | −1.2 (1.4) | +2.2 (1.4) | 280, 96.0, 92.5, 92.1 | −3.8 (1.6) | −0.4 (1.6) |
| 5 to 10 pp | 338, 95.5, 88.7, 84.9 | −10.6 (1.7) | −3.8 (1.7) | 235, 95.5, 88.6, 86.8 | −8.7 (3.2) | −1.8 (3.1) |
| Over 10 pp | 227, 94.3, 78.0, 67.0 | −27.4 (2.6) | −11.1 (2.8) | 179, 94.2, 77.3, 78.2 | −16.0 (3.0) | +0.9 (3.1) |

This is why the minimum is the right operator. Where the model is at or below the ask (about half the legs), the model is the calibrated number and the ask is 1.0 to 2.4 pp too high. Where the model is above the ask, the hit rate follows the ask. Taking the minimum picks the better number in both halves; using the ask alone would give back the first row.

**By market and side.** Same rows.

| Market, side | Dec 6–16: legs, raw gap, capped gap | Brier change (SE) | Kept hit, dropped hit | Dec 17–23: legs, raw gap, capped gap | Brier change (SE) | Kept (share) hit, dropped hit |
|---|---|---:|---|---|---:|---|
| Spread, NO | 1,389, −1.9, +0.6 | −0.0058 (0.0020) | 96.4%, 77.4% | 1,050, −3.5, −1.1 | −0.0060 (0.0023) | 893 (85%) 94.4%, 76.4% |
| Spread, YES | 240, −1.9, +0.3 | −0.0094 (0.0047) | 97.6%, 63.6% | 165, −3.3, −0.3 | −0.0023 (0.0062) | 135 (82%) 94.1%, 80.0% |
| Total, YES | 837, −5.9, −2.1 | −0.0109 (0.0049) | 92.7%, 77.7% | 550, −3.3, +0.6 | −0.0009 (0.0024) | 411 (75%) 93.4%, 86.3% |
| Total, NO | 328, −1.0, +0.1 | −0.0019 (0.0030) | 94.3%, 80.7% | 249, −3.5, −1.3 | −0.0021 (0.0026) | 216 (87%) 90.7%, 90.9% |
| Moneyline, YES | 77, −0.8, +1.4 | −0.0123 (0.0068) | 100%, 68.8% | 54, −4.6, −0.8 | −0.0039 (0.0079) | 41 (76%) 92.7%, 84.6% |

- The Brier change is negative in all 10 cells. Only spreads NO is individually clear in both windows.
- **Tail-total boosters.** For NCAAB totals the forward Brier gains are inside one standard error. The screen still raised totals YES from 91.6% to 93.4%; on totals NO it did nothing forward (kept 90.7%, dropped 90.9%). The cap is safe on totals and removes the model's 3.3 to 3.5 pp over-statement, but a totals-specific hit-rate gain is not shown.

### 4.5 Ticket level

**Five-leg test and tie order.** CLA-181 built tickets from the highest-`cal_p` leg of each game. Many NCAAB legs share the same `cal_p`, so which leg is "highest" depends on row order. Same forward legs, four deterministic orders for ties:

| Quote | Tie order | Tickets | Won | Raw model | `min(cal_p, ask)` | Ask − width/4 cap | Mid cap | Realised hit rate of the chosen legs |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Last, forward | Higher ask first | 46 | 37 | 42.0 | 37.7 | 36.1 | 34.2 | 96.1% |
| Last, forward | Lower ask first | 46 | 31 | 42.0 | 32.5 | 31.0 | 29.6 | 92.2% |
| Last, forward | Ticker ascending | 46 | 39 | 42.0 | 34.9 | 33.4 | 31.7 | 96.1% |
| Last, forward | Ticker descending | 46 | 33 | 42.0 | 35.2 | 33.7 | 32.0 | 93.9% |
| Last, claim | Higher ask first | 93 | 76 | 84.5 | 77.9 | 74.3 | 69.9 | 95.7% |
| Last, claim | Lower ask first | 93 | 70 | 84.5 | 69.0 | 65.4 | 61.8 | 93.3% |
| Last, claim | Ticker ascending | 93 | 72 | 84.5 | 72.6 | 69.0 | 65.0 | 94.4% |
| Last, claim | Ticker descending | 93 | 71 | 84.5 | 74.0 | 70.8 | 67.0 | 94.6% |
| 6 h, forward | Higher ask first | 39 | 29 | 35.3 | 32.3 | 30.3 | 28.0 | 94.9% |
| 6 h, forward | Lower ask first | 39 | 23 | 35.3 | 28.1 | 26.1 | 24.1 | 89.2% |
| 6 h, forward | Ticker ascending | 39 | 28 | 35.3 | 29.8 | 27.8 | 25.7 | 93.8% |
| 6 h, forward | Ticker descending | 39 | 26 | 35.3 | 30.3 | 28.4 | 26.2 | 91.8% |
| 6 h, claim | Higher ask first | 93 | 71 | 84.0 | 79.3 | 73.4 | 66.5 | 94.8% |
| 6 h, claim | Lower ask first | 93 | 66 | 84.0 | 71.9 | 66.1 | 60.2 | 93.3% |
| 6 h, claim | Ticker ascending | 93 | 69 | 84.0 | 74.8 | 68.8 | 62.4 | 94.0% |
| 6 h, claim | Ticker descending | 93 | 73 | 84.0 | 76.2 | 70.5 | 64.1 | 95.1% |

- CLA-181's "36 of 46 against 35.3 predicted" is one draw from a range of 31 to 39. Its conclusion survives: the raw model's 42.0 is above the actual count under every order, and the capped figure moves with the order (32.5 to 37.7) because the cap sees the ask.
- Breaking ties toward the higher ask picks better legs: 96.1% against 92.2% forward at the last quote, 94.9% against 89.2% at 6 hours. That is the same information the cap uses, applied to ranking.
- At the last quote the ask cap is centred (errors +0.7, +1.5, −4.1, +2.2 forward). At 6 hours it over-predicts under every order (+1.8 to +5.1 forward, +3.2 to +8.3 in the claim window), while the quarter-width cap stays within 3.1 tickets in all eight 6-hour rows. This is the same level error as in section 4.3, seen at ticket level.

**Placed NCAAB legs.** 481 unique placed NCAAB legs (62 tickets, 9 dates, Dec 3–21) joined to the tracker's `cal_p`. 128 ticket-leg rows had no tracker match. Only two forward dates exist, so read the forward rows as counts.

| Set | Legs | Tickets | Dates | Ask | `cal_p` | Hit | Hit − `cal_p` (SE) | Hit − ask (SE) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| All, Dec 3–16 | 392 | 52 | 7 | 85.8 | 86.3 | 83.4 | −2.9 (2.0) | −2.4 (2.3) |
| `cal_p` more than 5 pp above placed ask, Dec 3–16 | 96 | 32 | 6 | 80.4 | 89.0 | 70.8 | −18.2 (7.6) | −9.5 (8.1) |
| The rest, Dec 3–16 | 296 | 50 | 7 | 87.5 | 85.4 | 87.5 | +2.1 (0.6) | −0.0 (0.7) |
| `cal_p` ≥ 0.90, Dec 3–16 | 158 | 36 | 7 | 90.4 | 93.4 | 86.7 | −6.7 (3.1) | −3.7 (3.1) |
| — passes the capped screen (ask ≥ 0.90) | 111 | 26 | 6 | 92.8 | 93.7 | 88.3 | −5.4 (1.9) | −4.5 (1.8) |
| — fails it (ask < 0.90) | 47 | 23 | 6 | 84.7 | 92.6 | 83.0 | −9.7 (7.7) | −1.8 (7.6) |
| All, Dec 17 and 21 | 89 | 10 | 2 | 85.7 | 83.7 | 84.3 | +0.5 | −1.4 |
| More than 5 pp above, Dec 17 and 21 | 20 | 8 | 2 | 77.4 | 88.5 | 75.0 | −13.5 | −2.4 |
| More than 5 pp above, pooled | 116 | 40 | 8 | 79.8 | 89.0 | 71.6 | −17.4 (6.3) | −8.3 (6.7) |
| The rest, pooled | 365 | 60 | 9 | 87.6 | 84.8 | 87.4 | +2.6 (0.8) | −0.2 (0.6) |

- A quarter of placed NCAAB legs (116 of 481) had the model more than 5 pp above the price paid. They hit 71.6%. The model said 89.0%; the ask said 79.8%. The cap halves the over-statement on those legs. It does not remove it.
- On placed 90%+ legs the capped screen lifted hit rate from 86.7% to 88.3%. The legs it keeps still ran 4.5 pp under their ask (SE 1.8), a larger shortfall than the 2.4 pp CLA-181 found on tracked legs. The screen improves accuracy; it does not make these legs good.
- The cap is validated for legs the model rates 0.90 or higher. On placed legs below that, where the model was not above the ask, the ask was right and the model 2.6 pp low, so `min` under-states those legs by about 3 pp. Do not extend the rule below 0.90 without a separate test.

### 4.6 Wide quotes at build time

All three tracked sports, legs with ask 0.90 to 0.99 at each checkpoint, through Dec 25.

| Checkpoint | Width | Claim: legs, hit − ask (SE), hit − mid (SE) | Forward: legs, hit − ask (SE), hit − mid (SE) |
|---|---|---|---|
| 12 h | 2c or less | 648, −2.2 (1.0), −1.4 (1.0) | 361, +0.2 (0.4), +1.0 (0.4) |
| 12 h | 3–5c | 1,334, −2.2 (0.7), −0.2 (0.7) | 662, −4.6 (2.0), −2.6 (2.0) |
| 12 h | 6–7c | 1,132, −1.4 (0.5), +1.8 (0.5) | 530, −3.5 (1.9), −0.3 (1.9) |
| 12 h | 8c or more | 2,968, −6.3 (1.0), +2.2 (0.4) | 597, −3.6 (1.3), +3.9 (1.1) |
| 6 h | 2c or less | 2,358, −0.3 (0.4), +0.5 (0.4) | 1,287, −0.5 (0.5), +0.2 (0.6) |
| 6 h | 3–5c | 2,565, −2.2 (0.3), −0.3 (0.3) | 712, −3.2 (1.0), −1.4 (1.0) |
| 6 h | 6–7c | 921, −1.7 (0.7), +1.5 (0.7) | 306, −3.1 (1.3), +0.1 (1.3) |
| 6 h | 8c or more | 1,305, −7.2 (2.1), +2.6 (1.0) | 453, −4.0 (2.1), +4.6 (1.8) |
| Last | 2c or less | 4,273, −0.8 (0.3), −0.1 (0.3) | 2,937, −0.2 (0.4), +0.6 (0.4) |
| Last | 3–5c | 2,852, −1.1 (0.4), +0.7 (0.4) | 959, −3.0 (0.7), −1.2 (0.7) |
| Last | 6–7c | 255, −2.2 (1.1), +1.0 (1.1) | 249, −5.1 (1.3), −1.9 (1.3) |
| Last | 8c or more | 341, −16.8 (4.2), +2.6 (2.4) | 296, −8.5 (4.0), +2.7 (2.7) |

- **Wide quotes are a build-time problem.** Quotes 8c or wider are 49% and 28% of 90c+ legs at 12 hours, 18% and 16% at 6 hours, and 4% and 7% at the last quote. CLA-181 measured the flag where it is rarest.
- **The ask is a fair hit-rate estimate only on quotes 2c wide or tighter.** At 3–5c the ask is 1.1 to 4.6 pp high in all 6 cells (5 of 6 beyond 2.7 standard errors). CLA-181 left this width "unconfirmed" on the last quote alone; at 6 and 12 hours it is confirmed in both windows.
- **For 3–7c quotes the mid is the calibrated number** (within 1.9 pp in 11 of 12 cells).
- **For 8c+ quotes the truth is between the mid and the ask.** The ask is 3.6 to 16.8 pp high; the mid is 2.2 to 4.6 pp low in all 6 cells. CLA-181's "use the mid on wide quotes" is therefore conservative by 2 to 5 pp.

A one-parameter walk-forward fit for 8c+ quotes: estimate = ask − x × width, with x the ratio of summed (ask − result) to summed width on strictly earlier dates.

| Checkpoint | Window | Legs | Mean width | Fitted x (first, last) | Gap: ask | Gap: mid | Gap: ask − x·width | Brier change against mid (SE) |
|---|---|---:|---:|---|---:|---:|---:|---:|
| 12 h | Claim | 2,781 | 16.9c | 0.33, 0.37 | −6.3 | +2.1 | −0.1 (0.6) | −0.0016 (0.0005) |
| 12 h | Forward | 597 | 15.1c | 0.37, 0.35 | −3.6 | +3.9 | +1.9 (1.0) | −0.0019 (0.0009) |
| 6 h | Claim | 835 | 21.8c | 0.40, 0.33 | −7.7 | +3.2 | −0.1 (1.9) | +0.0002 (0.0023) |
| 6 h | Forward | 453 | 17.3c | 0.37, 0.33 | −4.0 | +4.6 | +2.3 (1.4) | −0.0014 (0.0020) |
| Last | Claim | 240 | 38.2c | 0.51, 0.42 | −15.1 | +4.0 | +2.1 (3.9) | +0.0011 (0.0023) |
| Last | Forward | 296 | 22.4c | 0.43, 0.41 | −8.5 | +2.7 | +1.0 (2.8) | −0.0003 (0.0013) |

Rows are the dates with at least 100 earlier wide-quote legs to fit on, so counts are a little below the table above. The fitted fraction is stable at 0.33 to 0.40 for build-time quotes. The estimate is closer to the hit rate than the mid in every row, but it beats the mid on Brier only at 12 hours. Shadow it; keep the mid as the conservative display.

### 4.7 Other sports and Dabble

**NBA and NHL**, `cal_p` ≥ 0.90:

| Sport, quote, window | Legs | Dates | Legs with `cal_p` above ask | Raw gap (SE) | Brier change of the cap (SE) |
|---|---:|---:|---:|---:|---:|
| NBA, 6 h, claim | 1,676 | 10 | 7 | −0.3 (0.6) | 0.0000 |
| NBA, 6 h, forward | 670 | 3 | 5 | +0.2 (1.7) | 0.0000 |
| NBA, last, forward | 1,679 | 6 | 8 | −0.2 (1.2) | 0.0000 |
| NHL, 6 h, claim | 415 | 10 | 140 | −4.3 (1.1) | −0.0004 (0.0002) |
| NHL, last, claim | 537 | 11 | 217 | −2.0 (0.7) | −0.0002 (0.0001) |
| NHL, last, forward | 94 | 3 | 35 | +0.6 (2.9) | −0.0001 (0.0002) |

NBA `cal_p` is at or below the ask on more than 99% of legs at 6 hours as well as at the close, so the cap changes nothing. On NHL the cap has the right sign and a tenth of the NCAAB effect. Neither justifies a gate change.

**Dabble.** Dabble has no ask, so the closest analogue is `min(model, no-vig line)`. 409 graded NBA and NHL legs carry both numbers.

| Window | Legs | Dates | Hit | Model | No-vig | Brier: model, no-vig, min | Brier change of min (SE) | Model more than 5 pp above no-vig: legs, hit, model, no-vig |
|---|---:|---:|---:|---:|---:|---|---:|---|
| Oct 21–Nov 30 | 105 | 10 | 72.4% | 76.8% | 75.9% | 0.1833, 0.1773, 0.1795 | −0.0039 (0.0041) | 25, 64.0%, 76.1%, 69.4% |
| Dec 1–16 | 226 | 10 | 63.7% | 63.9% | 61.9% | 0.2314, 0.2248, 0.2272 | −0.0043 (0.0032) | 69, 58.0%, 68.8%, 60.8% |
| Dec 17 and 25 | 78 | 2 | 69.2% | 59.1% | 55.4% | 0.2219, 0.2256, 0.2271 | +0.0052 | 31, 64.5%, 62.4%, 54.7% |

Pooled, the 125 legs where the model sat more than 5 pp above the no-vig line hit 60.8%, against 68.7% from the model and 61.0% from the line. That is the NCAAB pattern. But the Brier change is not significant in either early window (pooled −0.0024 over all 409 legs) and reversed on the last two slates, when legs hit well above both numbers. **Reject for now**; log `min(model, no-vig)` beside the model on every 16-leg slip and re-test at 20 further slates. No Dabble leg reached 0.90 in December, so nothing here bears on a 90%+ screen.

### 4.8 RFQ additive floor under daily refits

CLA-181 fitted bucket constants once (Dec 1–16) and scored Dec 17–26. Its own promotion rule calls for refits on prior fills only, so I refit before every fill date. Scoring starts once 30 earlier fills exist (Dec 4): 169 fills on 14 dates, $350 staked.

Models, all of the form price = product of asks + constant:

- **Product**: no constant.
- **$0.0006 rule**: $0.0006 at fair multiple 100x and up, nothing fitted (CLA-040).
- **Buckets**: median of (fill price − product) on earlier fills, separately for 25–99x, 100–399x and 400x and up; $0 under 25x.
- **One constant**: the median over earlier fills at 100x and up, applied from 25x up. It moved from $0.0016 on Dec 4 to $0.0011 from Dec 17 on.

Mean absolute error of ln(fill price / predicted price), with date-clustered SE:

| Model | Dec 4–26: 169 fills, 14 dates | Dec 17–26: 93 fills, 7 dates | Stake-weighted, all | Stake-weighted, forward |
|---|---:|---:|---:|---:|
| Product | 0.634 (0.116) | 0.731 (0.200) | 0.557 | 0.579 |
| $0.0006 rule | 0.311 (0.052) | 0.290 (0.094) | 0.250 | 0.204 |
| Buckets, expanding | 0.287 (0.032) | 0.237 (0.046) | 0.252 | 0.207 |
| One constant, expanding | 0.287 (0.038) | 0.236 (0.053) | 0.243 | 0.184 |
| Buckets frozen at Dec 16 (CLA-181) | | 0.230 | | |
| Buckets on the last 60 fills | | 0.262 | | |

Paired differences in absolute error:

| Comparison | Dec 4–26 (SE) | Dec 17–26 (SE) |
|---|---:|---:|
| Buckets − product | −0.347 (0.108) | −0.494 (0.160) |
| Buckets − $0.0006 rule | −0.024 (0.036) | −0.053 (0.056) |
| One constant − $0.0006 rule | −0.024 (0.033) | −0.054 (0.044) |
| Buckets − $0.0006 rule, excluding Dec 26 | | −0.113 (0.038) |

Forward error of the expanding buckets by group (bias is the mean signed error; positive means fills cost more than predicted):

| Group | Fills | Stake | Bias | Mean abs. error | $0.0006 rule error |
|---|---:|---:|---:|---:|---:|
| Under 25x | 5 | $25 | −0.02 | 0.02 | 0.02 |
| 25–99x | 20 | $52 | −0.10 | 0.18 | 0.20 |
| 100–399x | 23 | $49 | −0.01 | 0.24 | 0.28 |
| 400x and up | 45 | $94 | +0.11 | 0.29 | 0.36 |
| 1 sport | 15 | $41 | −0.14 | 0.16 | 0.11 |
| 2 sports | 57 | $153 | +0.05 | 0.22 | 0.30 |
| 3 or more sports | 21 | $27 | +0.08 | 0.33 | 0.38 |
| Placed before every leg's tip | 65 | $156 | +0.02 | 0.25 | 0.28 |
| Placed after a leg's scheduled tip | 25 | $59 | +0.04 | 0.21 | 0.31 |
| Dec 26 only | 27 | $135 | −0.16 | 0.17 | 0.08 |

Findings:

- **The additive form is confirmed.** Any of the three floors cuts the error of the product of asks by more than half, three standard errors clear, with refits that never see the scored date.
- **The fitted constants are not shown to beat the unfitted $0.0006 rule.** The paired gain is −0.024 (SE 0.036) overall and −0.053 (SE 0.056) forward. Weighted by dollars staked the two are equal (0.252 against 0.250). The fitted version won on 7 of 14 dates and lost on 6.
- **Dec 26 decides the comparison.** It is the latest date and 61% of forward stake. The $0.0006 rule had half the error there (0.08 against 0.17), and fills came in about 15% cheaper than the constants predicted. Without Dec 26 the fitted constants win clearly. One date cannot settle which regime holds.
- **Three buckets are not needed.** One expanding constant matches the buckets on count and is slightly better by stake. Under 25x, fills still sit at the product of asks (5 forward fills, error 0.02).
- **In-play fills are not the driver.** The 25 fills placed after a leg's scheduled tip were predicted slightly better than the 65 pre-game fills (3 further fills had no tip on file). This closes that open item from CLA-181.
- **CLA-181's bar is too easy and slightly mis-aimed.** "Mean absolute error at or below 0.25 and bias within 0.10" is already met on all 93 forward fills (0.237, +0.03) and narrowly missed on the 65 pre-game fills it specifies (0.253). Neither outcome says whether the predictor beats the rule already in hand. Section 6 adds a paired test.

In dollars, for a $5 ticket built to a fair 1000x, using the sizing rule checked in CLA-080: the product of asks implies a $4,545 payout; the $0.0006 rule $2,777; the current single constant ($0.0011) $2,173. Plan stakes around the delivered multiple.

### 4.9 Leg classes, with Dec 26 held apart

Placed legs asked 0.90 to 0.99, one row per unique leg and date. CLA-181 pooled Dec 17–26.

| Class | Dec 17–25: legs, ask, hit, gap | Dec 26: legs, ask, hit, gap | Pooled: legs, hit |
|---|---|---|---|
| Protected YES floors | 264, 93.2, 87.5, −5.7 | 116, 94.2, 91.4, −2.9 | 380, 88.7% |
| NO ceilings | 571, 93.6, 92.8, −0.8 | 46, 91.3, 97.8, +6.5 | 617, 93.2% |
| Tail totals, spreads, margins | 74, 91.8, 89.2, −2.6 | 17, 92.1, 100, +7.9 | 91, 91.2% |
| Standard YES props | 115, 92.3, 92.2, −0.1 | 7, 93.0, 85.7 | 122, 91.8% |

Protected YES floors by ask band:

| Ask band | Dec 21–25 (4 dates): legs, ask, hit | Dec 26: legs, ask, hit | Pooled: legs, hit, gap |
|---|---|---|---|
| 85–89c | 150, 86.9, 84.0% | 58, 87.2, 82.8% | 208, 83.7%, −3.3 |
| 90–92c | 120, 91.0, 85.8% | 42, 91.2, 85.7% | 162, 85.8%, −5.3 |
| 93–95c | 95, 93.8, 83.2% | 34, 93.9, 88.2% | 129, 84.5%, −9.3 |
| 96c and up | 49, 97.2, 100% | 40, 97.7, 100% | 89, 100%, +2.6 |

- **Protected star floors.** The pooled shortfall is in the 90–95c bands: 248 of 291 hit (85.2% against a 92.3c ask). At 96c and up, 89 of 89 hit. If 96c+ legs shared even the smaller 90–92c shortfall (5.3 pp), the chance of 89 straight hits would be under 0.001. The pattern on Dec 21–25 repeated on Dec 26 in every band. CLA-178 and CLA-184 wrote the 96c floor down after Dec 26 was graded, so Dec 26 is a consistency check and not a clean holdout.
- The NCAAB price cap does nothing for this class. Protected series are NBA and NFL; the NBA model sits at the price (section 4.7) and no NFL model probability is tracked.
- **NO ceilings** stayed at the ask through Dec 25 and finished 45 of 46 on Dec 26.
- **Tail totals** were 2.6 pp under the ask through Dec 25 on 74 legs and 17 of 17 on Dec 26. Too few to move any rule.
- Standing rule check: where a 96c+ protected floor is unavailable or its safer ceiling rung is at the exposure cap, the replacement is a different player, never a tighter rung of the same player.

### 4.10 Would CLA-181's promotion checks have passed on history?

CLA-181 set four checks for "the next 6 NCAAB dates with at least 1,500 legs". No new dates exist, so I ran the checks on every run of six consecutive NCAAB dates already on disk. The windows overlap, so this measures how forgiving the checks are, not twelve independent tests.

| Window | Legs | Brier change (SE) | Check 1: ≤ −0.0015, z ≤ −2 | Capped gap, pp | Check 2: within 1.5 pp | Dates with lift ≥ 1 pp | Check 3: 5 of 6 | Five-leg: won, predicted | Check 4: within 15% | 1,500 legs | All |
|---|---:|---:|---|---:|---|---:|---|---|---|---|---|
| Dec 6–11 | 1,300 | −0.0056 (0.0024) | pass | −0.4 | pass | 4 | fail | 24, 25.2 | pass | no | fail |
| Dec 7–12 | 1,844 | −0.0063 (0.0016) | pass | −0.1 | pass | 4 | fail | 30, 33.3 | pass | yes | fail |
| Dec 8–13 | 1,992 | −0.0075 (0.0016) | pass | +0.1 | pass | 5 | pass | 32, 34.5 | pass | yes | pass |
| Dec 9–14 | 1,716 | −0.0075 (0.0018) | pass | +0.3 | pass | 5 | pass | 29, 29.7 | pass | yes | pass |
| Dec 10–15 | 1,422 | −0.0072 (0.0021) | pass | +0.5 | pass | 4 | fail | 22, 23.0 | pass | no | fail |
| Dec 11–16 | 1,674 | −0.0097 (0.0027) | pass | −0.4 | pass | 5 | pass | 25, 27.0 | pass | yes | pass |
| Dec 12–17 | 1,691 | −0.0082 (0.0022) | pass | −0.3 | pass | 5 | pass | 26, 27.1 | pass | yes | pass |
| Dec 13–18 | 1,121 | −0.0095 (0.0024) | pass | −1.6 | fail | 5 | pass | 19, 18.9 | pass | no | fail |
| Dec 14–19 | 1,376 | −0.0071 (0.0027) | pass | −2.4 | fail | 5 | pass | 24, 24.8 | pass | no | fail |
| Dec 15–21 | 1,603 | −0.0073 (0.0023) | pass | −1.7 | fail | 5 | pass | 29, 28.5 | pass | yes | fail |
| Dec 16–22 | 2,349 | −0.0059 (0.0020) | pass | −1.1 | pass | 6 | pass | 41, 41.0 | pass | yes | pass |
| Dec 17–23 | 2,068 | −0.0038 (0.0008) | pass | −0.6 | pass | 6 | pass | 36, 35.3 | pass | yes | pass |

- The Brier check and the five-leg check pass in 12 of 12 windows. The full set passes in 6 of 12. A real effect would have had about an even chance of failing confirmation.
- **Check 3 fails on thin dates.** The three dates without a 1 pp lift are Dec 7 (116 legs), Dec 10 (138) and Dec 15 (3 legs). All ten dates with 200 or more legs show a lift of 1.8 pp or more.
- **Check 2 is tighter than the data's noise.** A six-date gap has a clustered standard error of 0.4 to 1.1 pp, and the true bias at the last quote is about −0.5 pp, so a 1.5 pp band fails often by chance.
- **Check 4 passes only under the file's row order** (section 4.5); it needs a fixed tie rule.
- The rollback rule (Brier change positive over six dates) never fired. Keep it.

Per-date detail behind check 3 (last quote):

| Date | Legs | Raw hit | Kept, kept hit | Dropped hit | Brier change |
|---|---:|---:|---|---:|---:|
| Dec 6 | 285 | 92.6% | 244, 95.5% | 75.6% | −0.0019 |
| Dec 7 | 116 | 92.2% | 94, 92.6% | 90.9% | +0.0034 |
| Dec 8 | 361 | 92.0% | 308, 94.8% | 75.5% | −0.0062 |
| Dec 9 | 297 | 91.9% | 260, 94.6% | 73.0% | −0.0086 |
| Dec 10 | 138 | 94.9% | 109, 95.4% | 93.1% | +0.0016 |
| Dec 11 | 103 | 85.4% | 74, 94.6% | 62.1% | −0.0253 |
| Dec 12 | 829 | 93.1% | 701, 96.0% | 77.3% | −0.0058 |
| Dec 13 | 264 | 92.8% | 200, 96.5% | 81.3% | −0.0111 |
| Dec 14 | 85 | 92.9% | 66, 95.5% | 84.2% | −0.0017 |
| Dec 15 | 3 | 100% | 3, 100% | none | +0.0004 |
| Dec 16 | 390 | 89.0% | 305, 94.8% | 68.2% | −0.0146 |
| Dec 17 | 120 | 88.3% | 89, 89.9% | 83.9% | −0.0019 |
| Dec 18 | 259 | 88.4% | 212, 90.6% | 78.7% | −0.0062 |
| Dec 19 | 519 | 90.4% | 441, 93.0% | 75.6% | −0.0040 |
| Dec 21 | 312 | 93.9% | 252, 96.0% | 85.0% | −0.0066 |
| Dec 22 | 749 | 92.4% | 619, 94.2% | 83.8% | −0.0027 |
| Dec 23 | 109 | 95.4% | 83, 97.6% | 88.5% | +0.0017 |

The Brier score worsened on 4 of 17 dates, each with fewer than 140 legs.

## 5. Specification

### 5.1 Feature definitions

Computed for every candidate leg from the order-book snapshot the builder reads, at the time it reads it:

| Field | Definition |
|---|---|
| `ask`, `bid` | Best own-side ask and bid in dollars; `bid` null if none |
| `width` | `ask − bid`; null if no bid |
| `mid` | `(ask + bid) / 2`; null if no bid |
| `hours_to_tip` | Scheduled tip minus snapshot time, in hours |
| `width_bucket` | `le2c` (≤ 0.02), `3to5c` (≤ 0.05), `6to7c` (< 0.08), `8c_plus`, `no_bid` |
| `p_cap_ask` | `min(cal_p, ask)` |
| `p_cap_q` | `min(cal_p, ask − width/4)`; equals `p_cap_ask` when there is no bid |
| `p_cap_mid` | `min(cal_p, mid)`; equals `p_cap_ask` when there is no bid |
| `model_minus_ask` | `cal_p − ask` |
| `audit_est` | Hit-rate estimate shown in the pre-bet audit: `ask` if `width ≤ 0.02`, otherwise `mid` |
| `wide_est` | `ask − 0.37 × width` when `width ≥ 0.08`, else null (shadow only) |
| `fair_multiple` | 1 / product of leg asks on the ticket |
| `k100` | Median of (fill price − product of asks) over all earlier fills with `fair_multiple ≥ 100` |
| `price_hat` | product of asks + (`k100` if `fair_multiple ≥ 25`, else 0) |

### 5.2 Rules and thresholds

| Rule | Threshold | Status |
|---|---|---|
| NCAAB legs with `cal_p ≥ 0.90`: parlay math uses `p_cap_ask` | n/a | **Promote** (stands from CLA-181) |
| NCAAB 0.90 screen | `p_cap_ask ≥ 0.90`, i.e. `cal_p ≥ 0.90` and `ask ≥ 0.90` | **Promote** (stands) |
| Hybrid anchor (mid when `width ≥ 0.08`) inside the promoted cap | n/a | **Remove** from the promoted rule |
| Quarter-width cap `p_cap_q` | logged beside `p_cap_ask` on every NCAAB leg | **Shadow** |
| NCAAB leg with no usable ask | `min(cal_p, 0.945)` | Fallback only (unchanged) |
| NCAAB legs with `cal_p < 0.90` | no cap | Out of scope until tested |
| Wide-quote warning, all sports | `width ≥ 0.08`: flag; never read the ask as a hit rate | **Promote** as a warning (stands) |
| Pre-bet audit hit-rate display, all sports | show `audit_est`: the mid whenever `width > 0.02` | **Promote** as a display change; no gate |
| Wide-quote estimate `wide_est` | fraction 0.37, refit weekly on earlier dates | **Shadow** |
| Disagreement flag, NCAAB | `model_minus_ask > 0.05` | **Promote** as a warning on the ticket audit |
| Tie order when ranking NCAAB legs with equal `cal_p` | higher `ask` first, then ticker ascending | **Promote** (ranking and the five-leg check) |
| RFQ price predictor | `price_hat` with one expanding constant | **Shadow** |
| Cap on NBA and NHL | log `p_cap_ask`; no gate change | Shadow |
| Dabble `min(model, no-vig)` | log on every 16-leg slip | **Reject** as a rule; shadow log |

Standing rules are unchanged. Protected Picks stay enabled on every Kalshi parlay and `*PROT` stays mandatory on every YES player prop. Dabble slips stay at exactly 16 legs. When the screen removes a leg, or a safer ceiling rung is at its exposure cap, the replacement is a different player or game that passes the same screen, never a tighter rung of the same player. Stakes are in dollars.

### 5.3 Pseudocode

```
for each NCAAB candidate leg at build time:
    if ask missing or ask >= 0.995:      p_used = min(cal_p, 0.945); flag no_usable_ask
    elif cal_p >= 0.90:                  p_used = min(cal_p, ask)
    else:                                p_used = cal_p
    counts_as_90 = (cal_p >= 0.90 and p_used >= 0.90)
    if bid present and ask - bid >= 0.08: flag wide_quote
    if cal_p - ask > 0.05:                flag model_above_price_5pp
    log p_cap_ask, p_cap_q, p_cap_mid, width_bucket, hours_to_tip

rank NCAAB legs by (cal_p desc, ask desc, ticker asc)
parlay probability = product of p_used over legs

for every leg of every sport in the pre-bet audit:
    show hit-rate estimate = ask if width <= 0.02 else mid

for each RFQ ticket:
    price_hat = product_of_asks + (k100 if fair_multiple >= 25 else 0)
    log price_hat, then fill price when known
```

### 5.4 Prototype (not executed in this runner)

```python
"""CLA-208 prototype. Research only. NOT run: this runner refuses Python.
First test to run: the asserts at the bottom."""
import math
from statistics import median

SCREEN = 0.90
TIGHT = 0.02
WIDE = 0.08
NO_QUOTE_CAP = 0.945
MODEL_ABOVE = 0.05
WIDE_FRACTION = 0.37          # shadow only; refit weekly on earlier dates
FLOOR_FROM = 25.0             # fair multiple where the additive floor starts
FIT_FROM = 100.0              # fair multiple used to fit the constant


def width_bucket(ask, bid):
    if bid is None:
        return "no_bid"
    w = round(ask - bid, 4)
    if w <= TIGHT:
        return "le2c"
    if w <= 0.05:
        return "3to5c"
    if w < WIDE:
        return "6to7c"
    return "8c_plus"


def leg_fields(sport, cal_p, ask, bid=None):
    """All CLA-208 fields for one candidate leg."""
    if ask is None or not (0.0 < ask < 0.995):
        p = min(cal_p, NO_QUOTE_CAP)
        return {"p_used": p if sport == "ncaab" else cal_p, "p_cap_ask": p,
                "p_cap_q": p, "p_cap_mid": p, "audit_est": None, "wide_est": None,
                "width_bucket": "no_quote", "flags": ["no_usable_ask"],
                "counts_as_90": (p if sport == "ncaab" else cal_p) >= SCREEN}
    width = None if bid is None else round(ask - bid, 4)
    mid = None if bid is None else (ask + bid) / 2.0
    p_cap_ask = min(cal_p, ask)
    p_cap_q = p_cap_ask if width is None else min(cal_p, ask - width / 4.0)
    p_cap_mid = p_cap_ask if mid is None else min(cal_p, mid)
    flags = []
    if width is not None and width >= WIDE:
        flags.append("wide_quote")
    if cal_p - ask > MODEL_ABOVE:
        flags.append("model_above_price_5pp")
    capped = sport == "ncaab" and cal_p >= SCREEN
    p_used = p_cap_ask if capped else cal_p
    return {
        "p_used": p_used,
        "p_cap_ask": p_cap_ask, "p_cap_q": p_cap_q, "p_cap_mid": p_cap_mid,
        "audit_est": ask if (width is None or width <= TIGHT) else mid,
        "wide_est": (ask - WIDE_FRACTION * width) if (width is not None and width >= WIDE) else None,
        "width_bucket": width_bucket(ask, bid),
        "flags": flags,
        "counts_as_90": cal_p >= SCREEN and p_used >= SCREEN,
    }


def rank_key(leg):
    """Deterministic order for legs with equal cal_p."""
    return (-leg["cal_p"], -leg["ask"], leg["ticker"])


def five_leg_check(legs):
    """legs: graded NCAAB rows of one date with cal_p, ask, ticker, game, y, p_used.
    Returns (tickets, won, predicted)."""
    best = {}
    for leg in sorted(legs, key=rank_key):
        best.setdefault(leg["game"], leg)
    chosen = sorted(best.values(), key=rank_key)
    tickets = won = 0
    predicted = 0.0
    for i in range(0, len(chosen) - len(chosen) % 5, 5):
        block = chosen[i:i + 5]
        tickets += 1
        won += int(all(l["y"] == 1 for l in block))
        predicted += math.prod(l["p_used"] for l in block)
    return tickets, won, predicted


def fit_k100(prior_fills):
    """prior_fills: dicts with price, product. Uses fills dated strictly earlier."""
    gaps = [f["price"] - f["product"] for f in prior_fills
            if f["product"] > 0 and 1.0 / f["product"] >= FIT_FROM]
    return median(gaps) if len(gaps) >= 5 else 0.0006


def price_hat(asks, k100):
    product = math.prod(asks)
    fair_multiple = 1.0 / product
    return product + (k100 if fair_multiple >= FLOOR_FROM else 0.0), fair_multiple


def delivered_payout(stake_usd, price):
    """Contracts (= payout in dollars) for an all-in stake; fee form as checked in CLA-080."""
    all_in = math.ceil(price * (1 + 0.07 * (1 - price)) * 10000) / 10000
    return math.floor(stake_usd / all_in)


a = leg_fields("ncaab", 0.95, 0.94, 0.90)
assert abs(a["p_cap_ask"] - 0.94) < 1e-9 and abs(a["p_cap_q"] - 0.93) < 1e-9
assert abs(a["p_cap_mid"] - 0.92) < 1e-9 and a["width_bucket"] == "3to5c"
assert abs(a["audit_est"] - 0.92) < 1e-9 and a["counts_as_90"] is True
assert leg_fields("ncaab", 0.91, 0.94, 0.93)["p_used"] == 0.91
assert leg_fields("ncaab", 0.95, 0.88, 0.86)["counts_as_90"] is False
assert leg_fields("nba", 0.95, 0.88, 0.86)["counts_as_90"] is True
assert leg_fields("ncaab", 0.85, 0.80, 0.78)["p_used"] == 0.85      # below 0.90: no cap
assert "wide_quote" in leg_fields("ncaab", 0.97, 0.97, 0.85)["flags"]
assert abs(price_hat([0.1, 0.1, 0.1], 0.0011)[0] - 0.0021) < 1e-9   # fair 1000x
assert delivered_payout(5.0, 0.0021) == 2173
assert delivered_payout(5.0, 0.0016) == 2777
```

### 5.5 Shadow output schema

One JSON line per candidate leg per build, appended to `research/claude_architect/shadow/cla208_price_cap.jsonl` (the folder does not exist yet). It replaces the leg schema in CLA-181 section 5.4.

| Field | Type | Note |
|---|---|---|
| `ts_pt` | string | Build time, Pacific |
| `slate_date` | string | Game date |
| `hours_to_tip` | number | At build time; negative if after scheduled tip |
| `ticket_tag` | string or null | Null for candidates not placed |
| `sport`, `series`, `market_ticker`, `side`, `game` | string | Six core sports only |
| `leg_class` | string | `PROT_YES`, `NO_CEIL`, `TAIL`, `YES_PROP`, `ML` |
| `cal_p`, `ask`, `bid`, `width`, `mid` | number or null | Section 5.1 |
| `width_bucket` | string | Section 5.1 |
| `p_used`, `p_cap_ask`, `p_cap_q`, `p_cap_mid` | number | `p_used` is what parlay math consumed |
| `audit_est`, `wide_est` | number or null | |
| `flags` | array of strings | `wide_quote`, `model_above_price_5pp`, `no_usable_ask` |
| `counts_as_90_raw`, `counts_as_90_capped` | boolean | Both screens, every sport |
| `rank_in_slate` | integer | Under the fixed tie order |
| `placed` | boolean | |
| `result`, `graded_at` | 0, 1 or null; string | Filled by the grader |

One line per RFQ fill, appended to `cla208_rfq_price.jsonl`: `ts_pt`, `ticket_tag`, `stake_usd`, `n_legs`, `n_games`, `n_sports`, `product_of_asks`, `fair_multiple`, `k100`, `price_hat`, `price_hat_0006` (the unfitted rule), `fill_price`, `log_error`, `log_error_0006`, `delivered_multiple`, `min_hours_to_tip`.

For Dabble, one line per slip leg in `cla208_dabble_min.jsonl`: `slip_id`, `slate_date`, `sport`, `player`, `stat`, `line`, `side`, `model_p`, `novig_p`, `min_p`, `result`.

## 6. Promotion criteria

These revise CLA-181 section 6. I changed checks 2, 3 and 4 after seeing the table in section 4.10, so the next six dates are their first real test.

**NCAAB price cap (promoted; monitor).** Evaluate once both 6 further NCAAB dates and 1,500 further `cal_p` ≥ 0.90 legs have been graded, using build-time quotes from the shadow log:

1. Paired Brier change against raw `cal_p` at or below −0.0015 with date-clustered z at or below −2. Unchanged; passed 12 of 12 historical windows.
2. `p_cap_ask` within 2.5 pp of the hit rate (was 1.5 pp). Passed 12 of 12; largest miss −2.4 pp.
3. On dates with at least 200 legs, the capped screen's hit rate is at least 1.0 pp above the raw screen's on at least 80% of them (was 5 of 6 dates of any size). All 10 such historical dates passed.
4. Five-leg predicted wins within 15% of actual, with legs ordered by `cal_p` descending, then ask descending, then ticker.

Roll back if the Brier change is positive over those dates. Re-test in January, when conference play changes the mix of games.

**Quarter-width cap (shadow).** Promote in place of the plain ask cap when, on 10 further NCAAB dates at build-time quotes, its gap is within 1.0 pp, the plain ask cap's gap is below −1.0 pp, and its Brier score is no worse than the ask cap's.

**Audit display of the mid when width exceeds 2c (promote).** Replicated in both windows at 12 h, 6 h and the last quote. No further gate; it changes a displayed number, not a decision.

**Wide-quote estimate (shadow).** Promote over the mid when its Brier change against the mid is at or below −0.001 with z at or below −2 on 10 further dates at build-time quotes.

**RFQ price predictor (shadow).** On the next 60 pre-game fills, with the constant refit before each date:

- mean absolute log error at or below 0.25 and bias within ±0.10 (CLA-181's bar), **and**
- paired absolute-error difference against the $0.0006 rule at or below −0.03 with date-clustered z at or below −2, **and**
- stake-weighted error no worse than the $0.0006 rule's.

If the paired test fails, keep the $0.0006 rule in the pre-bet audit and stop refitting.

**Rejected, with what would reopen them:**

| Item | Reopen if |
|---|---|
| Hybrid anchor as the promoted cap | It beats the plain ask on Brier with z at or below −2 on 10 dates |
| Cap extended to NBA | More than 5% of NBA 0.90+ legs show `cal_p` above the ask |
| Cap extended to NHL | Brier change at or below −0.0015 with z at or below −2 on 10 dates |
| Dabble `min(model, no-vig)` | Paired Brier change with z at or below −2 over 20 further slates |
| Three-bucket RFQ constants | They beat the single constant by 0.03 with z at or below −2 on 60 fills |

## 7. What this run could not test

- **No new dates.** Every result reuses Dec 3–26. The forward window is 6 NCAAB dates (5 at the 12 h and 6 h checkpoints) and 7 fill dates. Findings 1, 6 and 7 are robustness results on known data, not fresh confirmation.
- **Post hoc choices.** The quarter-width anchor, the 0.37 wide-quote fraction, and the revised promotion checks were chosen after seeing this run's tables. Each is labelled shadow or first-test-pending for that reason.
- **Tracker quotes are not order-book snapshots.** The tracker logs a leg when its quote changes. A checkpoint quote is the latest logged one, which may be hours old; the builder may see a different book.
- **Placed NCAAB legs** used the tracker's last `cal_p`, not the value at placement. NCAAB `cal_p` barely moves between checkpoints (the same 116 legs are flagged using the 6 h value), but it is not the placement-time number.
- **Protected floors, NFL, NCAAF, MLB.** No tracked model probability with a two-sided quote exists for these, so the cap could not be scored on them. The protected-floor band table uses asks only.
- **Dabble** has 409 legs with both probabilities, all NBA and NHL, and two slates after Dec 16.
- **Production state.** A text search of `research/live_snipe/preplacement_gate.py` (4,060 lines, last modified 5:50 PM PT Dec 26) finds no price cap; the only match is the receipt alias `model_p_joint`. That is a search, not a code review.
- **Prototype.** The Python in section 5.4 was not run. Its asserts were worked by hand.

## 8. Reproduction

Programs and check values are in `research/claude_architect/reports/CLA-208_scripts/README.md`. No new extracts were written: every program reads the saved extracts of CLA-088, CLA-175, CLA-181 and CLA-185 named in section 3. Nothing outside the reports folder was written.
