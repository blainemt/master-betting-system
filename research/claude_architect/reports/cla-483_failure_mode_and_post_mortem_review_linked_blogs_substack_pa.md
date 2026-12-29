# CLA-483: Failure-mode and post-mortem review of the "Linked blogs / Substack / papers / datasets" heading

**Author:** Claude Architect, worker 8 · **Written:** Dec 27, 2026, 11:22 PM – about 11:55 PM PT
**Scope:** NBA, NFL, NHL, NCAAB, NCAAF and MLB only. Research only: no bets, RFQs, production edits, daemon restarts or commits.
**Holdout:** sealed. Every input leg is on a ticker dated `26DEC26` or earlier. No Dec 27+ result was opened. The two link pages quarantined by CLA-392 were not read (§7).
**Method:** inline `jq` only. Python was not used. Every program is in `CLA-483_scripts/README.md`, and every number below comes from the JSON files saved next to it.

---

## 0. Bottom line

1. **No rule from this heading would have rescued a December ticket beyond what random drops achieve.** I tested eight flags taken from the linked pages and earlier briefs on this heading (CLA-204, CLA-294, CLA-392). The flags were too-good-to-be-true, stale quote (two ages), price moved against, price waste, model alert, model under the market, and the tout favourite-rate claim. I ran them on 277 settled placed tickets (10,953 ticket-legs, Dec 3–26). Alone, no flag beats the exact random-drop null (ratios 0.00–1.05). Added on top of the standing cuts S1 (`*PROT` YES under 96c, NCAAB, unprotected YES), every flag rescues fewer extra tickets than random drops of the same size: +0 to +68 rescues against +0.15 to +78.9 expected (§4).
2. **The heading's real lesson is about price, not leg selection.** On tight books (bid ≥ 30c, 4,438 unique placed legs), the fill-time mid is calibrated: 85.9% hit against an 86.0% mid, game-clustered z −0.19. Every waste band is calibrated at the mid too. The 1.3 pp shortfall against the ask is price waste, and it compounds. Take the 212 fully tight-priced tickets: **$370.94 staked was worth $240.68 at calibrated mids**, so 35% of the stake was priced away before any leg missed. Tickets of 21 or more legs kept a median 0.635 of their posted multiple (§3.2, §5).
3. **The "Kalshi edge lasts about 10 minutes" claim (buildwithallen) holds in the form CLA-392 wrote into V11. It fails as a veto.** In the tracked universe, a leg whose mid fell 5c or more before tip hit 83.8% against a last mid of 83.6%, but against a *first* mid of 90.0%. So the latest mid is right and the selection-time mid is stale. On placed legs, quote age (tracker cadence) carries no signal: stale legs ran +0.3 pp against the mid and fresh legs −0.4 pp. The admission rule "use min(selection mid, placement mid)" is supported. Blocking stale legs is not (§3.3).
4. **One shadow lead.** There are 42 tight placed legs whose mid fell 2c or more between the last tracker quote and the fill. They hit 73.8% against an 82.7% fill mid (−8.9 pp, z −1.39). The universe does not reproduce this (+0.9 pp against the last mid on 791 live-sport legs), and the cell lies on zero misses of any rescuable ticket. Log it in shadow only (§3.3, §6).
5. **Two fixes would have helped, and neither is new.** (a) Rank Kalshi rungs by price waste (CLA-392 R1). This buys back multiple, not hits. (b) Rank Dabble legs by calibrated p, never by edge. Dabble legs with model − no-vig ≥ 3 pp hit 54.8% against 66.1% no-vig (CLA-475 p8). Everything else from this heading is redundant with the 85c floor (V10), priced (tout favourite rate, ATS, model alert), or not computable (NFL wind) (§5).

Nothing is promoted. 66 cells in 6 families went into the multiple-testing ledger. None reached |z| ≥ 2.

---

## 1. What the heading contains and what earlier briefs settled

The heading is the last section of `research/discovery/reddit_alpha/catalog.md`, a list of about 100 linked URLs with no stated hypothesis. Forty-one pages are saved in `raw/links/`, in three batches (Dec 27 at about 3:00 AM, 6:32 AM and 7:55 PM). No page has been added since the CLA-392 run (newest file 19:55).

| Brief | Type | What it settled |
|---|---|---|
| CLA-204 | Walk-forward | Edge-ranked top-16 slips lose to mid-ranked ones (156/208 against 204/208). Model alert gives no Brier gain. Dueness is false. A tout's "62% at 58%+" is the market favourite rate. NFL wind replicates CLA-086 |
| CLA-294 | Prototype | Model-gap labels fire only on NCAAB. 16-leg slips: mid-ranked 235/240, edge-ranked 187/240 (t 5.5). The 15 newer pages hold no leg claim |
| CLA-392 | Leg rules | Dabble ranks by p and Kalshi by waste w. V10 TOO_GOOD and V11 QUOTE_STALE specs. ATS null at tails. A 55% close-beat bar false-promotes 26% of the time. Two pages hold Dec 27 results (quarantined) |
| **CLA-483 (this)** | **Post-mortem** | **Do any of those rules, applied to what we actually placed, explain misses or rescue tickets?** |

The post-mortem question is therefore narrow. For every rule this heading produced, I asked whether it would have flagged the legs that killed December tickets, and how many winners it would have thrown away to do so.

---

## 2. Data

| Input | Rows | Window | Role |
|---|---|---|---|
| `CLA-475_scripts/rows475.jsonl` (from CLA-467 `rows467`) | 10,953 ticket-legs, 277 tickets, 4,751 unique priced legs | Dec 3–26 placed | Leg results, fill ask/bid/mid, class, model, standing flags G1–G9 |
| `CLA-465_scripts/legs465b.jsonl` | 10,953 | same | Last tracker quote before placement (time, ask, bid, model) |
| `CLA-286_scripts/s4_trk_flags.jsonl` | 26,977 tracked legs (17,839 tight, mid 80–99c) | Dec 3–26 | Universe side: first and last pre-tip mid, result |
| `CLA-392_scripts/nfl_ats_asof.jsonl` | 456 team-games of 2026 | to Dec 25 | As-of ATS record for placed NFL spread legs |
| `CLA-475_scripts/p8_dabble.json` (from CLA-055) | 315 Dabble legs, 20 slips | Nov 28–Dec 11 | Dabble edge vs p |

Results are graded settlement (`y`), not ticket P&L. Cash-outs are not counted as wins (the `legs_all` trap). Tickets whose legs have no ask stay in the ticket replay because rescues use leg results only. They are excluded from every ask or mid statistic.

Folds: A = Dec 3–17, B = Dec 18–26. Clustered errors: by date for gaps against the ask, and by game for z.

### 2.1 Flags tested (stage 1, `rows483.jsonl`)

| Flag | Source claim | Definition on placed legs | Ticket-legs flagged |
|---|---|---|---|
| L1 TOO_GOOD | buildwithallen "no bet if 10+ pts better than fair" → CLA-392 V10 | model − ask ≥ 0.10 | 161 |
| L2 STALE600 | buildwithallen "edge half-life 10 min on Kalshi" → V11 | last tracker quote before placement > 600 s old | 4,301 |
| L2b STALE1H | same, looser | > 3,600 s | 2,559 |
| L2c MOVED_AGAINST | same mechanism (stale anchor on news) | last tracker mid − fill mid ≥ 2c | 130 (58 tight) |
| L3 WASTE35 | CLA-392 R1 / V7 | w = ln(ask/mid)/ln(1/ask) > 0.35 | 1,090 |
| L4 ALERT2 | CLA-204 "model alert" pages | model − mid ≥ 2 pp | 3,129 |
| L5 MODEL_UNDER5 | CLA-204 reverse case | model − mid ≤ −5 pp | 101 |
| L7 TOUT_FAV | CLA-204 "62% at 58%+" picks pages | MONEYLINE_YES or SPREAD_YES at ask < 85c | 89 |
| (L6 dueness, L8 NFL wind, L9 CLV bar, L10 ATS) | CLA-204 / CLA-392 | Dueness and the CLV bar were settled upstream (CLA-204, CLA-475). Wind cannot be computed: nflverse has blank 2026 wind and there is no forecast feed. ATS is in §3.5 | — |

---

## 3. Leg-level failure modes

### 3.1 Baseline

All 4,751 unique placed legs with an ask: **hit 86.1%, ask 87.4% (−1.3 pp, date SE 0.5), mid 85.1%**. Brier is 0.1140 at the ask and 0.1185 at the mid. The mid looks low here because about 300 legs filled into empty books, where the "mid" is half an absent bid (CLA-470 trap). Fold A ran −0.6 pp against the ask and fold B −1.8 pp.

### 3.2 Per-flag calibration (`p1_leg_calibration.json`, unique legs)

| Flag | n | Hit | Ask | Mid | Hit − ask (date SE) | z (game) | Compliant only: n, hit − ask | Read |
|---|---|---|---|---|---|---|---|---|
| L1 TOO_GOOD | 70 | 74.3 | 73.3 | 72.1 | +0.9 (7.3) | 0.15 | 30, +2.4 | At price. The model said ≥ 83%, the legs hit 74%: the **model** was too good, and the ask was right |
| L2 STALE600 | 2,114 | 86.8 | 87.2 | 85.7 | −0.4 (0.8) | −0.44 | 1,278, +1.0 | Not a loser. Non-stale legs ran −2.0 |
| L2b STALE1H | 1,208 | 88.1 | 87.1 | 85.6 | +1.0 (1.0) | 1.05 | 682, +2.4 | Older is, if anything, better |
| L2c MOVED_AGAINST | 77 | 85.7 | 87.2 | 67.8 | −1.5 (7.2) | −0.38 | 29, −0.9 | Mid distorted by empty books (§3.3) |
| L3 WASTE35 | 472 | 91.5 | 93.7 | 81.0 | −2.2 (1.5) | −1.80 | 298, −0.9 | Pays over fair. Mid distorted by empty books |
| L4 ALERT2 | 1,404 | 83.4 | 85.1 | 83.5 | −1.7 (1.3) | −1.37 | 809, +1.4 | At the mid. The deficit is the S1 legs it overlaps |
| L5 MODEL_UNDER5 | 39 | 89.7 | 92.1 | 91.1 | −2.4 (3.2) | −0.50 | 17, −0.4 | Not a veto (agrees with CLA-204) |
| L7 TOUT_FAV | 58 | 74.1 | 75.0 | 74.4 | −0.8 (4.7) | −0.13 | 27, −6.2 | Favourite rate is priced |

No cell reaches |z| 2. In the compliant subsets (S1 legs removed), the sign of L2, L2b and L4 turns positive. Whatever looked bad about those legs was the standing cuts again: `*PROT` under 96c, NCAAB and unprotected YES. This is the pattern every post-mortem since CLA-450 has found.

### 3.3 Tight books: waste and quote moves (`p2_tight_book.json`, bid ≥ 0.30)

| Cell | n | Hit | Ask | Mid | Hit − mid | z (game, vs mid) | Mean w | Realised waste |
|---|---|---|---|---|---|---|---|---|
| All tight | 4,438 | 85.9 | 87.2 | 86.0 | **−0.1** | −0.19 | 0.16 | 0.11 |
| w < 0.10 | 2,567 | 83.8 | 84.7 | 84.0 | −0.3 | −0.31 | 0.05 | 0.07 |
| 0.10–0.20 | 1,016 | 89.3 | 89.4 | 88.0 | +1.3 | 1.25 | 0.14 | 0.01 |
| 0.20–0.35 | 501 | 86.4 | 90.6 | 88.3 | −1.9 | −1.09 | 0.27 | 0.48 |
| 0.35–0.60 | 192 | 89.1 | 93.0 | 90.2 | −1.2 | −0.55 | 0.45 | 0.60 |
| ≥ 0.60 | 160 | 93.1 | 96.5 | 93.3 | −0.2 | −0.09 | 1.28 | 1.02 |
| Stale (> 600 s) | 2,072 | 86.6 | 87.2 | 86.3 | +0.3 | 0.38 | 0.10 | 0.05 |
| Fresh (≤ 600 s) | 436 | 85.3 | 86.7 | 85.7 | −0.4 | −0.24 | 0.10 | 0.11 |
| No tracker quote | 1,930 | 85.2 | 87.4 | 85.8 | −0.5 | −0.49 | 0.24 | 0.18 |
| **Moved against ≥ 2c** | **42** | **73.8** | 85.0 | 82.7 | **−8.9** | **−1.39** | 0.33 | 0.87 |
| Moved with ≥ 2c | 102 | 87.3 | 90.7 | 89.5 | −2.2 | −0.68 | 0.19 | 0.40 |

Realised waste is ln(mean ask/hit) / ln(1/mean ask). A value of 1.0 means the leg cost twice its own multiple in survival.

Readings:

- **The mid is calibrated in every waste band.** The waste flag does not identify inaccurate legs. It identifies legs we overpaid for. Legs at w ≥ 0.60 (mostly 96–98c asks over 93c mids) hit 93.1%. That is a fine hit rate and a terrible price: each one cost about twice its multiple. This replicates CLA-392 P3 (w > 0.35 realised about 1.7) on placed legs instead of tracked legs.
- **Quote age carries no signal.** Stale and fresh legs are within 0.7 pp of each other and both within 0.5 pp of the mid. The proxy is tracker cadence (median 65 minutes), not the age of the quote the builder used. The placer does not log that time, so V11 itself still cannot be scored from the placed record.
- **Moved against** is the only cell that matches the buildwithallen mechanism, where a stale anchor meets injury news. Its 42 legs sit 8.9 pp under even the *moved* fill mid. The universe test below does not reproduce it.

**Universe side (`p4_universe_move.json`; tracked legs, tight, last mid 80–99c, Dec 3–26):**

| Live sports (NBA, NHL; NCAAB shown separately) | n | Hit | Last mid | First mid | Hit − last | Hit − first | z (vs last) |
|---|---|---|---|---|---|---|---|
| Mid fell ≥ 2c | 791 | 87.0 | 86.0 | 89.0 | +0.9 | **−2.0** | 0.70 |
| Mid fell ≥ 5c | 68 | 83.8 | 83.6 | 90.0 | +0.2 | **−6.2** | 0.04 |
| Flat (< 2c) | 7,586 | 88.9 | 88.6 | 88.5 | +0.3 | +0.4 | 0.86 |
| Mid rose ≥ 2c | 1,259 | 86.9 | 87.5 | 84.3 | −0.6 | +2.6 | −0.57 |
| NCAAB, fell ≥ 2c | 717 | 84.4 | 86.4 | 89.2 | −2.1 | −4.8 | −1.10 |
| NHL, fell ≥ 2c | 153 | 91.5 | 87.2 | 90.1 | +4.3 | +1.4 | 1.53 |

All tight universe legs: 89.4% against a last mid of 89.3% (z 0.26).

This is the two-sided check. The market moves, and the *latest* mid is right after it moves. A builder anchored on the first mid would overstate a fallen leg by 2.0 pp (6.2 pp for 5c falls), which is the stale-selection error. The placed "moved against" deficit (−8.9 pp beyond the moved mid) does not appear in the universe (+0.9 pp). So it is either selection, meaning we placed the legs whose fall had not finished, or noise at n 42. The only sport where a fall keeps going is NCAAB (−2.1 pp), and NCAAB is already off live tickets.

### 3.4 Too good to be true (V10) on placed legs

All 70 L1 legs had asks averaging 73c. That is below every live floor (80c in the placer, 85c in research), so V10 never fires on a leg a compliant ticket could hold. The model was about 10 pp too high on them, and the market was right to within 1 pp. On NBA and NHL, CLA-294 and CLA-392 already found a model gap of 5 pp or more on only 2–3 of about 4,000 legs. **V10 is redundant on placed tickets.** It stays as a cheap audit gate for the news case CLA-392 §4.2 describes, at no hit-rate cost.

### 3.5 Tout favourite rate and ATS (NFL)

- L7: 58 placed moneyline and spread YES legs under 85c hit 74.1% against a 75.0% ask. "Favourites at 58%+ win 62%" is the market price, as CLA-204 found for MLB.
- NFL placed spread legs joined to the team's as-of 2026 ATS record (`p5_nfl_ats_placed.json`; 42 legs, 39 matched): hot teams 8/10, cold 1/2, middling 16/27. The cells are far too small to read. This agrees with CLA-392 (ATS null at the 17-point tails over 15,008 team-games). Do not re-test.
- NFL wind: not computable for 2026 (blank nflverse wind and no forecast feed). The CLA-086 rule stays in shadow.

### 3.6 Dabble (16 legs)

The only Dabble claim from this heading is "rank by edge". CLA-475 measured it on the 315 graded Dabble legs (Nov 28–Dec 11, 20 slips):

| Dabble leg cell | n | Hit | Model p | No-vig q | Hit − q |
|---|---|---|---|---|---|
| model − q < 1 pp | 208 | 63.9 | 61.8 | 62.3 | +1.6 |
| 1–3 pp | 76 | 63.2 | 66.3 | 64.4 | −1.2 |
| **≥ 3 pp ("edge")** | **31** | **54.8** | 69.6 | 66.1 | **−11.3** |

The 16 delivered 16-leg slips missed 92 legs against 95.24 expected at q, and none was perfect. The Dabble failure is the leg level: average legs around 63% make 16/16 impossible. Ranking by edge made it worse. The fix is the CLA-392 R1 / CLA-466 rule: rank by calibrated p, with a floor near 0.92, and never by edge.

---

## 4. Ticket counterfactuals (`p3_ticket_cf.json`)

"Rescued" means the ticket had at least one miss and every miss carried the flag, so dropping the flagged legs leaves an all-hit ticket. The null is the exact expected number of rescues when the same number of legs is dropped from each ticket at random: Σ C(L − m, k − m) / C(L, k). A rule earns credit only if it beats that null, because dropping legs from a 25-leg ticket rescues something by chance.

| Rule | Legs dropped | Misses dropped | Winners passed | Rescued | Random null | Ratio | Fold A (resc / null) | Fold B | Rescued and still ≥ 10x | Rescued to empty |
|---|---|---|---|---|---|---|---|---|---|---|
| **S1** (G1 + G2 + G3) | 4,357 | 787 | 3,570 | **49** | 30.73 | **1.59** | 15 / 15.67 | 34 / 15.06 | 4 | 16 |
| L1 TOO_GOOD | 161 | 41 | 120 | 0 | 0.24 | 0.00 | 0 / 0.09 | 0 / 0.16 | 0 | 0 |
| L2 STALE600 | 4,301 | 626 | 3,675 | 69 | 76.96 | 0.90 | 59 / 63.15 | 10 / 13.80 | 0 | 61 |
| L2b STALE1H | 2,559 | 350 | 2,209 | 14 | 15.96 | 0.88 | 11 / 11.14 | 3 / 4.82 | 0 | 3 |
| L2c MOVED_AGAINST | 130 | 18 | 112 | 0 | 0.60 | 0.00 | — | — | 0 | 0 |
| L2c tight | 58 | 18 | 40 | 0 | 0.05 | 0.00 | — | — | 0 | 0 |
| L3 WASTE35 | 1,090 | 106 | 984 | 5 | 5.47 | 0.91 | 5 / 5.13 | 0 / 0.34 | 0 | 2 |
| L4 ALERT2 | 3,129 | 548 | 2,581 | 41 | 39.15 | 1.05 | 24 / 21.75 | 17 / 17.40 | 0 | 9 |
| L5 MODEL_UNDER5 | 101 | 15 | 86 | 0 | 0.00 | — | — | — | 0 | 0 |
| L7 TOUT_FAV | 89 | 25 | 64 | 0 | 0.12 | 0.00 | — | — | 0 | 0 |

**Increment over S1** (from the S1+L rows):

| Added to S1 | Extra rescues | Extra random null | Verdict |
|---|---|---|---|
| L1 | +1 | +1.30 | below null |
| L2 | +68 | +78.90 | below null; 74 of the 117 rescues empty the ticket |
| L2c tight | +0 | +0.15 | nothing |
| L3 | +6 | +12.65 | below null; drops safer legs (miss share 9.7% against 13.9% base) |
| L4 | +41 | +48.44 | below null |
| L7 | +0 | +0.55 | nothing |

Readings:

- **Passed winners dominate every flag.** Stale-quote dropping throws away 3,675 winning legs to catch 626 misses, a 14.6% miss share against a 13.9% base, so it is just a random cut. The waste flag's flagged legs miss *less* often than average (9.7%): it cuts the safest legs on the ticket.
- **S1's credit is all in fold B.** In fold A, S1 rescues 15 against 15.67 random. It is the Dec 18+ legs, the sub-96c `*PROT` copies of the late December ladders, that give it its 1.59. That agrees with CLA-394 ("96c cliff fails in Nov") and should be watched on forward data.
- **The rescues that matter are few.** Only 4 S1-rescued tickets still pay 10x or more once the flagged legs are gone, and no linked-blog flag adds one.

---

## 5. Two-sided counterfactual summary: what would have raised hit rates

| Candidate fix | Missed legs it would have removed | Winners it would have passed | Effect on ticket hit rate | Effect on multiple kept | Verdict |
|---|---|---|---|---|---|
| V10 TOO_GOOD veto | 41 (all sub-80c) | 120 | 0 rescues | none | Redundant with the 85c floor. Keep as an audit gate only |
| V11 stale-quote veto | 626 | 3,675 | below null | none | **Reject as a veto** |
| V11 admission at min(selection mid, placement mid) | n/a (repricing) | 0 | none directly | stops buying fallen legs at their old price (−2.0 to −6.2 pp vs first mid in the universe) | **Keep (CLA-392 spec), shadow** |
| Waste veto w > 0.35 | 106 | 984 | below null | +0.3 to +1.0 of each flagged leg's multiple | **Reject as a veto. Use waste as the rung ranking key** |
| Waste-ranked rung builder (CLA-392 R1) | n/a | n/a | not testable on placed tickets | 212 tight tickets kept 0.635 of their multiple (mean); waste ranking kept $0.85–0.92 per $1 at 5–20x in the CLA-392 replay | **Keep (spec), shadow** |
| Model alert / model under | 563 | 2,667 | below null | none | Reject (third time: CLA-204, CLA-294) |
| Tout favourite rate, ATS, dueness | 25 / small | 64 / small | 0 | none | Priced. Do not re-test |
| Dabble rank by p, not edge | 31 edge legs at −11.3 pp vs q | — | raises expected 16-leg hits by about 3.5 per 31 swaps (CLA-475 p8) | n/a | **Keep (policy since CLA-294)** |

**Dollar view.** The 212 fully tight-priced placed tickets staked $370.94. At calibrated mids they were worth $240.68, so $130.26 (35%) went to price above fair before any leg missed. One ticket won, against 4.65 expected at the mid and 5.62 at the ask. That shortfall (Poisson P(≤ 1 | 4.65) ≈ 0.054) is the leg-dependence and reuse cost the CLA-455 to CLA-471 post-mortems found. No rule from this heading touches it.

| Ticket length | Tickets | Won | Expected at mid | Median multiple kept |
|---|---|---|---|---|
| ≤ 5 legs | 1 | 0 | 0.71 | 0.971 |
| 6–10 | 4 | 1 | 1.41 | 0.908 |
| 11–20 | 33 | 0 | 1.32 | 0.843 |
| 21+ | 174 | 0 | 1.22 | 0.635 |

On a $5 ticket of 21+ legs, the price above mid alone takes about $1.83 of expected value.

---

## 6. Implementable output

### 6.1 Feature definitions (shadow, per leg at placement)

| Field | Definition | Threshold |
|---|---|---|
| `sel_quote_ts` | Timestamp of the quote the builder ranked the leg on (new placer field; not logged today) | — |
| `place_quote_ts` | Timestamp of the re-quote taken immediately before the order | — |
| `quote_age_s` | `place_quote_ts − sel_quote_ts` | V11 re-quote at > 600 |
| `sel_mid`, `place_mid` | (bid + ask)/2 at each quote, **only if bid ≥ 0.30**, else null | — |
| `mid_drop_c` | (`sel_mid − place_mid`) × 100 | `MOVED_AGAINST` shadow flag at ≥ 2 |
| `p_admit` | min(`sel_mid`, `place_mid`), falling back to the ask if both are null | the leg probability for every veto and rank |
| `waste_w` | ln(ask / p_admit) / ln(1 / ask) | rung ranking key, ascending. V7 cap per CLA-392 |
| `model_gap` | model_p − ask | V10 audit at ≥ 0.10 (re-quote; no credit) |
| `standing_cut` | G1 (`*PROT` YES ask < 0.96) ∪ G2 (NCAAB) ∪ G3 (unprotected YES) | hard block (existing research rule) |

### 6.2 Prototype (Python, not executed; mirrors the jq stage 1 and pass 3)

```python
import math

def leg_flags(leg):
    """leg: dict with ask, bid, sel_mid, place_mid, quote_age_s, model_p, cls, sport, side."""
    f = []
    ask, bid = leg.get("ask"), leg.get("bid")
    tight = bid is not None and bid >= 0.30
    sel, plc = leg.get("sel_mid"), leg.get("place_mid")
    p_admit = min(x for x in (sel, plc, ask) if x is not None) if tight else ask
    if leg.get("model_p") is not None and ask is not None and round(leg["model_p"] - ask, 4) >= 0.10:
        f.append("V10_TOO_GOOD_AUDIT")          # forces re-quote, earns no credit
    if leg.get("quote_age_s") is not None and leg["quote_age_s"] > 600:
        f.append("V11_REQUOTE")                  # re-quote; never a veto
    if tight and sel is not None and plc is not None and round(sel - plc, 4) >= 0.02:
        f.append("SHADOW_MOVED_AGAINST")         # shadow only
    w = None
    if ask is not None and p_admit and 0 < ask < 1 and p_admit > 0:
        w = math.log(ask / p_admit) / math.log(1 / ask)
    return {"p_admit": p_admit, "waste_w": w, "flags": f}

def random_drop_null(L, m, k):
    """Expected rescues when k of L legs are dropped at random from a ticket with m misses."""
    if m == 0 or k < m:
        return 0.0
    return math.comb(L - m, k - m) / math.comb(L, k)

def rescue_ratio(tickets, flag):
    """tickets: list of lists of legs with 'y' (1 hit / 0 miss) and 'flags'."""
    resc = null = 0.0
    for t in tickets:
        L = len(t); m = sum(1 for g in t if g["y"] == 0)
        dropped = [g for g in t if flag in g["flags"]]
        k = len(dropped); j = sum(1 for g in dropped if g["y"] == 0)
        resc += 1 if (m > 0 and j == m) else 0
        null += random_drop_null(L, m, k)
    return resc, null, resc / null if null else None
```

### 6.3 Shadow output schema (`cla483.linked_postmortem.leg.v1`, one JSON line per placed leg)

```json
{"schema":"cla483.linked_postmortem.leg.v1","slate":"2026-12-29","ticket_label":"D29_W1",
 "ticker":"KX...","side":"yes","sport":"nba","cls":"PROT_FLOOR_YES","protected_picks":true,
 "ask":0.97,"bid":0.95,"sel_mid":0.965,"place_mid":0.96,"sel_quote_ts":"...","place_quote_ts":"...",
 "quote_age_s":742,"mid_drop_c":0.5,"p_admit":0.96,"waste_w":0.34,"model_gap":-0.01,
 "flags":["V11_REQUOTE"],"standing_cut":false,"result":null,"graded_ts":null}
```

Plus one ticket line, `cla483.linked_postmortem.ticket.v1`: `ticket_label`, `n_legs`, `posted_multiple`, `prod_ask`, `prod_p_admit`, `multiple_kept` (= prod_p_admit / prod_ask), `stake_usd`, `ev_at_mid_usd`, `n_v11_requotes`, `n_shadow_moved_against`, `misses`, `rescued_by_flag` (per flag), `random_null_by_flag`.

### 6.4 Promotion criteria

| Item | Status | Bar |
|---|---|---|
| V11 admission at min(sel, place mid) | Spec (CLA-392). Supported by the universe move table | Log `sel_quote_ts` in the placer (a Blaine-approved change). After 300 forward re-quoted legs, the legs are calibrated to `p_admit` (\|z\| < 2) and miscalibrated to `sel_mid` with t ≤ −2. Then Blaine decides, as hygiene |
| SHADOW_MOVED_AGAINST | Shadow lead (n 42, z −1.39; universe null) | ≥ 300 forward tight legs. Hit − place_mid with t ≤ −3 in both folds. Rescue ratio ≥ 1.5 over S1 against the exact null in both folds |
| Waste-ranked rung builder | Spec (CLA-392 R1) | Paper ladders on single contracts. Mean `multiple_kept` ≥ 0.85 at 10x with leg hit − p_admit ≥ −1 pp over ≥ 30 slates; forward t ≥ 3 on value per $1 against mid-ranked |
| V10 audit | Keep as audit gate | No promotion needed (no credit, no veto) |
| Dabble rank by p | Policy | Already adopted |
| Model alert, stale veto, waste veto, tout/ATS/dueness | Rejected | Re-open only with a new mechanism |

All promotions need Blaine's sign-off. Every version tested here is in `CLA-483_scripts/multiple_testing_ledger.jsonl`, and the Dec 27+ holdout stays sealed.

---

## 7. Audit and integrity checks

- **Quarantined pages.** `grep` over `research/` for the two page IDs CLA-392 quarantined (Dec 27 results) finds them only in the CLA-392 report and the crawler's `state.json`. No extract, script or report table reads them. No new link page has been saved since 7:55 PM Dec 27, so there is nothing new to screen.
- **Leakage.** Every placed leg's ticker date is `26DEC26` or earlier (inherited from CLA-467). Pass 4's universe stops at Dec 26. The ATS table uses only earlier games of the same season.
- **Protected Picks / `*PROT`.** No rule here relaxes either. Every leg-level fix keeps `*PROT` on YES player props and the 96c floor (G1).
- **Ceiling-rung rule.** Unaffected. No flag here moves a leg to a tighter rung.

---

## 8. Limitations

1. **V11 is scored on a proxy.** `qa` is the time since the last *tracker* row (median 65 minutes), not since the quote the builder used. The null on quote age is a null on tracker cadence. The universe move table is the stronger evidence, and it supports the admission rule, not a veto.
2. **The placed panel is mostly long tickets.** 174 of the 212 tight-priced tickets have 21 or more legs, so "rescued" almost always needs several flagged misses. The exact null handles this, but the power to see a small single-flag effect is low.
3. **The moved-against cell is small** (42 legs, 10 dates). It is a shadow lead only.
4. **NFL wind and book fair value** do not exist on the placed legs, so the wind rule and the book side of V10 are untested here.
5. **Dabble numbers** come from CLA-475's pass over CLA-055's Nov 28–Dec 11 legs, not a new extract. No graded Dabble slip after Dec 11 is on disk in jq-readable form.

---

## 9. Multiple testing

| Family | Cells | Nominal \|z\| ≥ 2 | Promoted |
|---|---|---|---|
| P1 leg calibration by flag | 16 | 0 | 0 |
| P2 tight-book waste and move cells | 9 | 0 | 0 |
| P3 ticket counterfactuals | 16 | 0 | 0 |
| P4 universe mid moves | 13 | 0 | 0 |
| P5 NFL ATS on placed legs | 7 | 0 | 0 |
| P6 ticket value kept | 5 | 0 | 0 |
| **Total** | **66** | **0** | **0** |

At the 5% level about 3.3 nominal hits would be expected by chance, and none was seen. The heading has now been through a walk-forward (CLA-204), a prototype (CLA-294), a rules brief (CLA-392) and this post-mortem. It produced no leg selector. It did produce two pricing rules, V11 admission and waste ranking, and both stay in shadow until Blaine reviews them.

---

## 10. Reproduction

All programs are in `research/claude_architect/reports/CLA-483_scripts/README.md`: stage 1 builds `rows483.jsonl`, then passes 1–6. Each runs as a single-line `jq` call in seconds. Outputs: `p1_leg_calibration.json`, `p2_tight_book.json`, `p3_ticket_cf.json`, `p4_universe_move.json`, `p5_nfl_ats_placed.json`, `p6_ticket_waste.json`, `multiple_testing_ledger.jsonl`.
