# CLA-391 — Leg-Selection Rules: Linked GitHub repositories (ranked by best thread score)

Date: 2026-12-27, 9:01–9:50 PM PT. Author: Claude Architect (Worker 2). Research, spec and prototype only. I opened no database, edited no production file, sent no order or RFQ, started or stopped no daemon, and made no git change. No results for games on or after December 27 were opened. The Dec 27 candidate legs used in the worked examples are ungraded quotes. `python3` needed approval in this runner, so every number here comes from inline `jq` over files on disk. The programs are in §11 and `CLA-391_scripts/README.md`.

## Executive summary

1. **Nothing in this topic is a leg-selection signal.** The section (`research/discovery/reddit_alpha/catalog.md:628–703`) is a list of 74 repository and gist links (CLA-203 counted 62 when the catalog was shorter). They are ranked by a harvest score that adds 5 points just for containing a GitHub link. CLA-203 rejected every in-scope recipe in it for probability, selection and sizing. CLA-293 built the one procedure CLA-203 kept, a four-part selection audit. This brief turns those verdicts into explicit rules: what a leg needs to get onto a ticket, what may *not* be used to select it, and how much of a wave may ride on shared legs. It also adds three new tests.
2. **New test 1: a player "hot hand" record does not pick winning legs.** This is the "heat index" and Elo idea from hotstreakfront, nba-prop-prediction-model and playerElo, turned into a leg rule. The panel is 5,006 NBA prop legs with a mid of 85% or more and a quote no wider than 5c, over 13 walk-forward dates (Dec 7–25).
   - Legs whose player beat the mid on earlier dates hit **+1.13 pp** over the mid (SE 0.82, 1,207 legs).
   - Legs whose player trailed the mid hit **+0.72 pp** (SE 1.49, 888 legs).
   - All legs ran **+0.60 pp** (SE 0.47). The hot and cold groups do not differ.
   - **Same-day leak control:** letting the record see the player's other legs on the scored day splits the groups to **+3.25 pp and −2.38 pp**. That is a 5.6 pp spread created purely by the timing leak.
3. **New test 2: recent L20 form must not veto or boost a leg.** Form here is the share of the last 20 games in which the player cleared the line.
   - Legs where form looked 10 pp+ *riskier* than the mid hit **+2.54 pp over the mid** (SE 0.85, 447 legs).
   - Legs where form looked 5 pp+ safer hit +1.15 pp (SE 0.81).
   - Blending form into the mid does not improve Brier score at any fixed weight from −0.2 to +0.3. The mid alone scores 0.07762, weight +0.1 scores 0.07763, and weight −0.1 scores 0.07772. Both halves agree.
   - **Rule: the mid already prices recent form. Do not drop a leg because the player has been cold.**
4. **New test 3: shared legs across a wave cost the chance of cashing any ticket.** Monte Carlo replay of 339 placed tickets on 42 waves (1,000 draws per wave, legs at their calibrated `p_leg`):
   - Expected waves with at least one winning ticket: 10.03 if each wave's tickets were independent, **9.09 with the overlap they actually had**. Realised: 5.
   - Waves where tickets shared, on average, 50% or more of their log-probability with another ticket kept only **84.4%** of their independent chance of any cash (15 waves, $318 staked). Waves under 25% overlap kept 99.3%.
   - The two latest waves were the worst: **Dec 26, 23 tickets, $115.91, P(any cash) 0.478 → 0.329**; Dec 25, 0.667 → 0.391.
   - Reused legs are not less *accurate*. Legs on 2–3 tickets ran +0.89 pp over the ask and legs on 4+ tickets +1.11, against +0.39 for solo legs. The cost is variance, not leg hit rate.
5. **Rules adopted for the spec (§5):**
   - leg probability = tight-quote mid, with `min(model, mid)` when a model exists;
   - record, agreement, form and repository-score selectors are forbidden unless a rule holds a PASS certificate;
   - one leg per entity and at most 3 per game;
   - **a new wave overlap cap**: no ticket may share more than 50% of its log-probability with any other ticket in the wave, and no leg may sit on more than `max(2, ceil(N/3))` of N tickets;
   - the existing `*PROT` YES 96c floor, Protected Picks on every parlay, the 16-leg Dabble rule and the switch-player rule, all unchanged.
   None of this is promoted to live code; Blaine has to approve any change.
6. **Ranking and dollars.** The overlap cap does not change any ticket's expected dollars. Example: a 10-ticket 100x wave at $2.50 per ticket with true ticket win chance 0.006 returns $15.00 expected on $25.00 in every case. What changes is how often the wave cashes at all: 5.8% if the tickets are disjoint, about 4.0% at the Dec 26 overlap level.

---

## 1. Topic and scope

### 1.1 What the section is

`catalog.md:628` is the heading; lines 630–703 list 74 repository and gist links, each with a "best thread score". The score is from `harvest_reddit_alpha.py` `score()` (CLA-203 §1.2): keyword weights plus **5 points per GitHub link** (up to 10), plus Reddit votes and comment counts. A high rank therefore means "a betting-vocabulary post that linked a repository", not "a method that works". Two of the top four repositories are soccer and out of scope. The top in-scope repository (sports-quant, NFL over/under) was taken apart by a reviewer in its own thread for a same-day leak and hindsight bin selection.

### 1.2 What earlier briefs settled (not re-run)

| Recipe or rule | Source repositories | Verdict | Where |
|---|---|---|---|
| Seed-ensemble top-3 consensus pick | sports-quant | Reject: 51.6% of 3,084 NFL O/U picks, break-even 52.4% | CLA-203 §4.1 |
| Keep score bins with a profitable record | sports-quant | Reject: +2.2 pp hindsight, −1.0 pp walk-forward; null sim fabricates +2.0 | CLA-203 §4.4, CLA-293 §4.2 |
| Consensus direction on NFL tail-total boosters | sports-quant | Reject; `sq_sig_q` shadow column only | CLA-203 §4.2 |
| Model-and-mid agreement as a 90%+ qualifier | sports-quant (consensus idea) | Reject: agreement legs hit their mid (+0.35 pp, SE 0.21) | CLA-203 §4.3 |
| Block bins with a negative record | — | Mildly anti-predictive (−0.56 pp vs intent) | CLA-293 §4.2, CLA-196 |
| Estimator agreement for Dabble top 16 | sports-quant | Reject: 69.5% vs engine 70.4% | CLA-203 §4.6 |
| Pitcher run suppression on MLB NO-over tails | Bernoullis-on-the-Mound | Reject: Brier worse, z 1.6–2.2 | CLA-203 §4.7 |
| Last-N averages, heat index, per-touch, deception, fatigue | nba-prop-prediction-model, hotstreakfront, TVRPlus, Pitcher-Deception-Score, fatigueDetector | Mapped to earlier nulls | CLA-203 §4.8 |
| Duplicated ticket-leg rows in any record test | — | Effect size inflated about 8x, sign unstable; S4 is mandatory | CLA-293 §4.3 |

### 1.3 What is new here

1. A player-level walk-forward record rule with a same-day leak control (the "heat index" and Elo ideas expressed as a leg filter). Not tested before at player level.
2. A recent-form (L20 empirical clearance rate) veto, boost and blend against the Kalshi mid.
3. A wave-level Monte Carlo of how shared legs cut the chance of cashing at least one ticket. CLA-293 measured overlap but not its cost in win probability.
4. Reuse accuracy on exact leg ids. The lead in CLA-361 said reused legs hit worse; checked here.
5. A complete rule book for the four Kalshi rungs and Dabble 16, with worked examples on Dec 27 candidate legs.

---

## 2. Data

| Panel | File | Rows used | Dates | Sports |
|---|---|---:|---|---|
| NBA prop legs with ask, bid, result, L20 box features | `CLA-053_scripts/nba_panel_box.jsonl` | 13,215 total; 7,993 at mid ≥ 0.80 and width ≤ 5c (`CLA-391_scripts/p_rows.jsonl`); 5,006 test legs at mid ≥ 0.85 | Dec 3–25 (17 dates; Dec 3–6 record-only, 13 test dates) | NBA |
| Placed Kalshi tickets with exact leg ids, `p_leg`, results | `CLA-277_scripts/ticket_inputs_replay.jsonl` | 339 tickets, 42 waves, 10,914 ticket-leg rows | Oct 21–Dec 26 | NBA, NFL, NHL, NCAAB, NCAAF |
| Dec 27 candidate legs, ungraded | `CLA-293_scripts/shadow_legs_2026-12-27.jsonl` | 1,310 | Dec 27 | NBA, NHL |

Definitions:

- `mid = (ask + bid) / 2`. `width = ask − bid`.
- `y` is 1 if the leg won.
- Player record at date D: `pn` = number of the player's earlier legs (same side, mid ≥ 0.80, tight quote) dated strictly before D, and `pg` = their mean of `y − mid`.
- Leak control: `ln`/`lg` are the same quantities over legs dated on or before D, excluding the leg itself.
- L20 form: `emp = R20/n20` for YES and `1 − R20/n20` for NO. `R20` is the number of the last 20 games in which the player reached the line, built as-of in CLA-053. Requires `n20 ≥ 10`.
- `heat = emp − mid`.
- Standard errors are clustered by slate date (CR1): `SE = sqrt(Σ_k s_k²)/N × sqrt(K/(K−1))`.

Walk-forward discipline:

- A leg's record uses only earlier dates.
- The L20 features are the as-of box features CLA-053 built from games before the leg's date.
- Thresholds (±3 pp record, n ≥ 10; heat ≥ +5 pp or ≤ −10 pp) were fixed before the first scoring pass and not tuned.

---

## 3. Results

### 3.1 Player record ("hot hand") rule on NBA legs

Test legs: mid ≥ 0.85, width ≤ 5c, Dec 7–25.

| Set | Legs | Dates | Hit | Mid | Gap vs mid (SE) | Brier of mid |
|---|---:|---:|---:|---:|---|---:|
| All test legs | 5,006 | 13 | 91.19% | 90.59% | +0.60 (0.47) | 0.07976 |
| NO side | 3,499 | 13 | 91.63% | 90.95% | +0.68 (0.53) | 0.07604 |
| YES side | 1,507 | 13 | 90.18% | 89.77% | +0.41 (0.65) | 0.08839 |
| **P1 hot**: `pn ≥ 10`, `pg > +0.03` | 1,207 | 11 | 91.88% | 90.75% | +1.13 (0.82) | 0.07443 |
| P1 neutral: `pn ≥ 10`, \|`pg`\| ≤ 0.03 | 669 | 10 | 91.48% | 90.72% | +0.76 (0.95) | 0.07650 |
| **P1 cold**: `pn ≥ 10`, `pg < −0.03` | 888 | 11 | 91.67% | 90.95% | +0.72 (1.49) | 0.07521 |
| Thin record: `pn < 10` | 2,242 | 13 | 90.54% | 90.33% | +0.21 (0.57) | 0.08540 |
| *Leak control*, hot (`lg > +0.03`) | 1,498 | 12 | 94.06% | 90.81% | **+3.25 (0.69)** | 0.05674 |
| *Leak control*, cold (`lg < −0.03`) | 1,076 | 12 | 88.48% | 90.86% | **−2.38 (1.58)** | 0.10162 |

Reading:

1. **Hot minus cold is +0.41 pp (SE about 1.7).** A player's record against the market says nothing about his next leg. All three record groups sit within 0.5 pp of the panel-wide +0.60.
2. **The leak control is the warning.** Let the record see the player's other legs on the same night and the groups separate by 5.6 pp. Those legs share the player's minutes, game script and box score. This is the reviewer's "same-day ranking" fault from the sports-quant thread, reproduced on our own legs. Any player-level or entity-level record that includes the scored slate is invalid.
3. Thin-record legs (players with fewer than 10 earlier tight legs) ran +0.21 pp. That is not separable from the rest.
4. CLA-390, written the same evening on the top-120 thread topic, reached the same verdict from box-score momentum: its hot-hand rule was null and made walk-forward Brier worse. This brief measures a different quantity, the player's record against the Kalshi mid rather than his box-score streak, so the two results are independent confirmations.

### 3.2 Recent form (L20 clearance rate) against the mid

Test legs with `n20 ≥ 10`: 4,756.

| Form class | Side | Legs | Hit | Mid | Gap vs mid (SE) |
|---|---|---:|---:|---:|---|
| Cold (`heat ≤ −0.10`) | NO | 272 | 92.65% | 89.90% | +2.75 (1.60) |
| Cold | YES | 175 | 91.43% | 89.23% | +2.20 (1.87) |
| **Cold, both** | — | **447** | **92.17%** | **89.63%** | **+2.54 (0.85)** |
| Neutral | NO | 2,099 | 92.33% | 91.61% | +0.72 (0.67) |
| Neutral | YES | 886 | 89.95% | 90.13% | −0.18 (0.63) |
| Neutral, both | — | 2,985 | 91.62% | 91.17% | +0.45 (0.58) |
| Hot (`heat ≥ +0.05`) | NO | 935 | 90.70% | 89.82% | +0.87 (0.82) |
| Hot | YES | 389 | 91.00% | 89.18% | +1.83 (1.70) |
| **Hot, both** | — | **1,324** | **90.79%** | **89.63%** | **+1.15 (0.81)** |

By half (Dec 7–16 / Dec 17–25):

| Class | First half: legs, gap (SE) | Second half: legs, gap (SE) |
|---|---|---|
| Cold | 235, +1.78 (0.92) | 212, +3.38 (1.50) |
| Neutral | 1,418, +0.96 (0.82) | 1,567, −0.00 (0.71) |
| Hot | 661, +0.59 (0.76) | 663, +1.71 (1.47) |

By market, cold class:

| Market | Legs | Gap (SE) |
|---|---:|---|
| Points | 140 | +4.27 (2.83) |
| Rebounds | 115 | +3.03 (2.08) |
| Threes | 94 | +4.68 (2.21) |
| Assists | 98 | −2.58 (4.16) |

By mid band, cold class:

| Mid band | Legs | Gap (SE) |
|---|---:|---|
| 85–90 | 254 | +2.85 (1.44) |
| 90–95 | 160 | +2.38 (1.66) |
| 95+ | 33 | +0.88 (3.12) |

Blend test: `p = mid + β × (emp − mid)`, clipped to [0.01, 0.995], with fixed β (not fitted):

| β | −0.2 | −0.1 | 0 (mid) | +0.1 | +0.2 | +0.3 |
|---|---:|---:|---:|---:|---:|---:|
| Brier, all 4,756 | 0.07792 | 0.07772 | **0.07762** | 0.07763 | 0.07775 | 0.07798 |
| First half | 0.07821 | 0.07796 | 0.07782 | **0.07779** | 0.07789 | 0.07810 |
| Second half | 0.07765 | 0.07749 | **0.07743** | 0.07748 | 0.07762 | 0.07787 |

Reading:

1. **A cold-form veto would throw away good legs.** Legs where L20 form looked at least 10 pp riskier than the market hit +2.5 pp *above* the mid, in both halves and on both sides. The market's price, not the player's last 20 games, is the better guide.
2. **This is not a usable fade either.** Both extremes beat the mid (cold +2.5, hot +1.2, neutral +0.45), so the relation is not monotone. A linear blend in either direction makes Brier worse or leaves it flat. The likely reason is that both extremes are legs where the market moved off the player's form for a reason the form cannot see: role, minutes, opponent or injury news. The market was right about that more often than the form.
3. **Multiple testing.** Cold against neutral is about +2.1 pp (SE about 1.0, z ≈ 2.0), one of 13 versions tested in this brief (§9). It is below the program's t ≥ 3.0 promotion bar. It is logged as a shadow column (`form_heat`), not as a rule.

### 3.3 Wave overlap: what shared legs cost in "any ticket cashes"

For each wave (one slate), legs were drawn independently at their `p_leg` (the ask minus the class offset from CLA-277; for `*PROT` YES under 96c this is about 4 pp below the ask). This was done 1,000 times with an LCG (seed 20391). The simulation counted waves with at least one winning ticket and compared that with `1 − Π(1 − q_t)`, the same tickets treated as independent. Same-game and same-player correlation is not modelled, so the overlap cost below is a lower bound.

| Measure | Value |
|---|---:|
| Waves / tickets | 42 / 339 |
| Expected winning tickets, Σ q (MC check) | 12.55 (12.43) |
| Realised winning tickets | 6 |
| Expected waves with ≥ 1 win, tickets independent | 10.03 |
| Expected waves with ≥ 1 win, actual overlap | **9.09** |
| Realised waves with ≥ 1 win | 5 |
| Waves with 4+ tickets: independent / overlap | 7.75 / 6.85 |

Overlap measure per ticket: `f_i = max over other tickets j of Σ_{legs shared with j} ln p / Σ_{legs of i} ln p`. This is the share of ticket i's log-probability that also sits on its most similar sibling. Waves with two or more tickets and an independent P(any) above 0.02 (32 waves), grouped by the wave's mean `f_i`:

| Mean `f_i` | Waves | Tickets | Staked | Σ P(any), independent | Σ P(any), overlap | Efficiency η | Waves that cashed |
|---|---:|---:|---:|---:|---:|---:|---:|
| < 0.25 | 10 | 57 | $100.24 | 2.79 | 2.77 | **0.993** | 3 |
| 0.25–0.50 | 7 | 83 | $113.03 | 1.20 | 1.12 | 0.928 | 0 |
| ≥ 0.50 | 15 | 156 | $318.03 | 5.16 | 4.35 | **0.844** | 2 |

Recent waves:

| Wave | Tickets | Staked | Mean `f_i` | Tickets with `f_i ≥ 0.5` / `≥ 0.8` | η |
|---|---:|---:|---:|---|---:|
| Dec 8 | 15 | $20.63 | 0.46 | 5 / 3 | 0.69 |
| Dec 11 | 13 | $13.60 | 0.65 | 12 / 1 | 0.95 |
| Dec 16 | 13 | $39.50 | 0.54 | 7 / 5 | 0.80 |
| Dec 17 | 14 | $13.69 | 0.40 | 6 / 2 | 0.81 |
| Dec 21 | 22 | $32.41 | 0.36 | 5 / 3 | 0.96 |
| Dec 23 | 8 | $10.51 | 0.20 | 0 / 0 | 0.93 |
| **Dec 25** | 17 | $27.22 | 0.71 | 15 / 10 | **0.59** |
| **Dec 26** | 23 | $115.91 | 0.73 | 21 / 11 | **0.69** |

Across all waves, 143 of 296 tickets had `f_i ≥ 0.5` and 78 had `f_i ≥ 0.8`.

Two tickets with win chance q each that share a fraction f of their log-probability have `P(any) = 2q − q^(2−f)`. The ratio to the independent case, η:

| q (per ticket) | f = 0.25 | 0.50 | 0.75 | 0.90 | 1.00 |
|---|---:|---:|---:|---:|---:|
| 0.010 (100x at R = 1) | 0.989 | 0.955 | 0.846 | 0.688 | 0.503 |
| 0.004 (250x) | 0.994 | 0.970 | 0.876 | 0.714 | 0.501 |
| 0.002 (500x) | 0.996 | 0.979 | 0.895 | 0.732 | 0.501 |
| 0.001 (1000x) | 0.998 | 0.985 | 0.912 | 0.750 | 0.500 |

Reading:

1. **Overlap below half is nearly free and overlap above three-quarters is not.** One shared anchor leg costs almost nothing. Near-duplicate tickets (f ≥ 0.75) give up 9–15% of their combined cash chance per pair, and the loss compounds when many tickets overlap at once (η 0.59 on Dec 25).
2. **The newest waves are the most concentrated.** Dec 25 and Dec 26 carried $143 of the $584 replay stake at η 0.59–0.69. The standing order "vary players across tickets" was not being met.
3. Overlap does not change expected dollars, only the distribution. Realised results (5 waves cashed against 9.09 expected) are worse than either line for a separate reason: tickets miss their own prices (CLA-295, CLA-361). That is a leg-pricing issue, not an overlap issue.

### 3.4 Are reused legs less accurate?

Unique leg × slate, excluding NCAAB and `*PROT` YES, ask 85–98c; `nt` = tickets holding the leg on that slate.

| Set | Legs | Dates | Hit | Ask | Gap vs ask (SE) |
|---|---:|---:|---:|---:|---|
| All | 3,458 | 39 | 91.09% | 90.52c | +0.57 (0.37) |
| Solo (`nt = 1`) | 2,293 | 39 | 91.02% | 90.63c | +0.39 (0.52) |
| `nt` 2–3 | 935 | 29 | 91.44% | 90.55c | +0.89 (0.75) |
| `nt` 4+ | 230 | 13 | 90.43% | 89.33c | +1.11 (1.52) |
| Before Dec 14, solo / reused | 1,438 / 686 | 31 / 23 | — | — | +0.59 (0.53) / +1.96 (0.78) |
| Dec 14–26, solo / reused | 855 / 479 | 8 / 6 | — | — | +0.04 (1.05) / −0.54 (1.36) |

On this panel, reused legs are not worse. The late-period difference (−0.58 pp, SE about 1.7) has the sign of the CLA-361 lead, but the early period reverses it. **The exposure cap is justified by variance, not by leg accuracy.** CLA-361's −2.9 pp reuse lead is not confirmed on this panel. The panels differ: CLA-361 used 162 fully priced tickets from Nov 30–Dec 26; this one uses all 339 tickets and asks 85–98c.

---

## 4. What each repository idea becomes as a leg rule

| Repository idea | As a leg rule | Status |
|---|---|---|
| Top-3 model consensus (sports-quant) | "Admit a leg only if 2+ estimators agree it is 90%+" | **Forbidden selector.** Agreement legs hit their mid (CLA-203 §4.3) |
| Algorithm-score bins (sports-quant) | "Prefer families or bands that have been profitable" | **Forbidden selector.** Walk-forward −1.0 pp; null +2.0 pp (CLA-203, CLA-293) |
| Heat index (hotstreakfront), last-5 averages (nba-prop-prediction-model), player Elo (playerElo) | "Prefer players running hot against the market; avoid cold ones" | **Forbidden selector** (§3.1, §3.2). Logged as `player_rec_gap` and `form_heat` |
| Bernoulli run suppression (Bernoullis-on-the-Mound) | "Boost MLB NO-over tails when both starters suppress runs" | **Forbidden selector** (CLA-203 §4.7). The closing total already carries it (r = −0.37) |
| Consensus direction on NFL tail totals | "Boost NO Over / YES Over boosters the ensemble agrees with" | Shadow column `sq_sig_q` only. Judge on the 2027 and 2028 seasons together |
| Odds tooling (pinnacle-odds-benchmark, oddscli, sports-betting) | De-vig and price checks | Already covered: the tight-quote mid is the leg probability (CLA-188, CLA-281) |
| Reviewer's controls (leak, shuffled features, hindsight bins, duplicates) | Certificate any rule must pass before it may select legs | **Adopted** as gate G0 (§5.1) |
| "Best thread score" | Rank discovery work or legs by it | **Forbidden.** The score rewards the link itself |

---

## 5. The rule book

The rules apply in order. A leg must pass every gate. "Veto" means the leg may not go on any Kalshi ticket or Dabble slip. "Cap" means a limit on how many legs or tickets share something.

### 5.1 Gate G0: what may select a leg

| ID | Rule |
|---|---|
| G0.1 | The leg probability is `p_leg` = the mid when `width ≤ 5c`. With a production model, use `min(cal_p, mid)` (CLA-184). No other number may rank, admit or veto a leg. |
| G0.2 | A record, agreement, form, Elo, consensus or repository-sourced flag may affect selection **only if** its rule holds a `PASS` certificate (§8). Today every such rule is `FAIL`: R1, R2, R3 (CLA-293); P1 player record and P2 form (this brief); `sq_sig_q` (shadow). |
| G0.3 | Any record used anywhere (audit or report) must be built from dates strictly before the slate and from unique legs. Same-slate legs of the same player, game or entity may never enter a record (leak control §3.1: a 5.6 pp false spread). |
| G0.4 | Never rank discovery work, repositories or legs by the harvest "best thread score". |

### 5.2 Gate G1: standing scope and protection (unchanged)

| ID | Rule |
|---|---|
| G1.1 | Sports: NBA, NFL, NHL, NCAAF, MLB on live tickets. NCAAB is research only and excluded by default (`fast_parlay_placer.py` and `prewarm_pool.py`; no `--include-ncaab`). No soccer, tennis, UFC or other sports. |
| G1.2 | Protected Picks on every Kalshi parlay. |
| G1.3 | Every YES player prop must be the `*PROT` series. A standard YES prop is vetoed and replaced by its `*PROT` twin (`NEEDS_PROT_TWIN`). |
| G1.4 | `*PROT` YES legs need an ask of **96c or more**. Under 96c they hit 79–90% against 86–93c asks on four panels: CLA-276, CLA-293 (89.6% of 202 unique legs against 93.33c), CLA-359 (forward z −2.8) and CLA-363 (79.4% against 86.4c). |
| G1.5 | No player NO ceiling "trap" legs, meaning a NO on a line the player clears in a typical game (CLA-386 distance gate). |
| G1.6 | When the safer ceiling rung of a player is at its exposure cap, **switch to a different player**. Never move to a tighter rung on the same player (CLA-306: switching beats the tighter rung). |

### 5.3 Gate G2: leg inclusion thresholds

| ID | Leg class | Admit when | Veto when | Basis |
|---|---|---|---|---|
| G2.1 | All | `0.85 ≤ p_leg ≤ 0.97`, `width ≤ 3c` preferred | `width > 5c` (77.4% against a 91.4c ask); missing quote; start time unverified; in-play | CLA-363 V1, CLA-375 |
| G2.2 | Fillers at 98c+ | only to reach an exact rung when nothing at 85–97c fits | otherwise vetoed: waste w ≈ 0.9 (98c+ hit 2.4 pp under the mid) | CLA-374, CLA-361 |
| G2.3 | 95–97c legs | admitted, ranked after 85–94c | — | waste w ≈ 0.18–0.5; κ 0.77 |
| G2.4 | `*PROT` YES star floors | ask ≥ 0.96, tight quote, player confirmed active (injury report after news) | ask < 0.96 | G1.4 |
| G2.5 | Right-tail breakout YES (`*PROT`) | same as G2.4. Ladder breakout rungs are calibrated at the mid (CLA-378) | form-based boosts (§3.2) | CLA-378, this brief |
| G2.6 | Tail-total and spread boosters | `p_leg ≥ 0.90`, tight quote; NHL NO Over 9.5 only after goalie confirmation (prior 0.925) | game-total YES (79.5% against 84.5c, lead only, CLA-363); consensus-direction boosts | CLA-364, CLA-381, CLA-203 |
| G2.7 | NO ceilings, player props | `p_leg ≥ 0.85` and the distance gate holds (NFL ceiling needs about 18 pts of room at 90%) | an L20 cold or hot flag is **not** a reason to admit or veto (§3.2) | CLA-386, this brief |

### 5.4 Gate G3: independence and per-ticket caps

| ID | Rule | Basis |
|---|---|---|
| G3.1 | **One leg per entity per ticket.** An entity is the game plus the player code, or the game plus the series with `PROT` removed. | Same-entity residual correlation 0.166; double misses 3.8x the independent rate (CLA-362) |
| G3.2 | At most **3 legs per game per ticket**. | RFQ fill price: game share > 25% costs 0.43 in log fill price (CLA-372), not accuracy |
| G3.3 | No anti-aligned pairs in one game (for example a team-total NO Over with a teammate's YES points floor). | Only anti-aligned pairs cost (CLA-380) |
| G3.4 | Different players in different games: treat as independent (residual correlation 0.000). Same-game props: about 0 (0.003–0.016). Same-game game lines: 0.10–0.17. Never add a correlation *credit* to a multiplier. | CLA-374, CLA-348 |
| G3.5 | Rank admitted legs by κ = `ln(ask)/ln(p_leg)` (multiplier per unit of risk), highest first. | CLA-356 |

### 5.5 Gate G4: wave caps (new from §3.3)

A wave is all tickets proposed for one slate, across all labels and rungs.

| ID | Cap | Threshold | Action |
|---|---|---|---|
| G4.1 | Pairwise ticket overlap | `f_i ≤ 0.50` for every ticket: no ticket may share more than half of its log-probability with any other ticket in the wave | Rebuild the later ticket with different players. If no alternative exists, drop it rather than ship a near-duplicate |
| G4.2 | Leg reuse | A leg may sit on at most `max(2, ceil(N/3))` of the N tickets in the wave | Switch player (G1.6) on the excess tickets |
| G4.3 | Dollar concentration | Dollars on tickets holding the single most-shared leg ≤ 50% of the wave's stake | Warning; report the dollar figure to Blaine (CLA-293 `DUP_CONCENTRATION`) |
| G4.4 | Wave efficiency | `η = P(any, overlap) / P(any, independent) ≥ 0.90`, computed pre-bet by simulation | Warning below 0.90; strong warning below 0.75 (Dec 25 and Dec 26 levels) |

Ladders: if Blaine asks for a nested ladder, where the 250x is the 100x plus legs, the smaller rung has `f = 1` by design. Report it under G4.1 as `NESTED_BY_REQUEST` instead of rebuilding. A nested ladder adds payoff in states where the smaller rung already wins, but it does not add cash chances.

### 5.6 Rung-specific notes (Kalshi 100x / 250x / 500x / 1000x)

Leg budget = `ln(M) / ln(1/ask)` at an average ask of 85c to 90c, before RFQ haircut.

| Rung | Leg budget | Rules that bind | Comment |
|---|---|---|---|
| 100x | 28–44 legs | G2.1, G3.1–G3.2 | The only rung reliably buildable under the caps (CLA-377: compliant capacity ln 6.08 at ≤ 3 per game; CLA-356: 11 of 19 slates by κ) |
| 250x | 34–52 | G4.1 binds early because pools are thin | Check pool capacity first; CLA-375 found the Dec 27 pool capped near 3x at strict rules |
| 500x | 38–59 | G4.1 and G4.2 | Fits on no slate under ≤ 3 per game in CLA-363 |
| 1000x | 43–66 | All | Fills paid a median 0.71 of the rung; a 92c leg was below the tick on 20 of 39 (CLA-362). Do not chase it with 98c+ fillers (G2.2) |

### 5.7 Dabble 16-leg slips

| ID | Rule |
|---|---|
| D1 | Exactly 16 legs. Blaine places Dabble slips himself. |
| D2 | Rank by the anchor price `p_leg` (tight mid or de-vigged book), highest first. One leg per player, at most 2 per game. D1 replay: 7 of 12 slips 16/16 against 6.86 expected (CLA-356). |
| D3 | No agreement, record or form re-ranking (CLA-203 §4.6: 69.5% against 70.4%; §3.1–3.2 here). |
| D4 | On NHL slates, finalise after goalie and injury reports (about 2:30 PM PT). |
| D5 | Same-player Dabble legs correlate 0.384 (CLA-362), so D2's one-per-player rule is mandatory, not a preference. |
| D6 | Target average leg p ≥ 0.965 when the board allows: 0.965^16 = 0.565. At the historical 0.70 average, a slip is perfect about once in 300 (0.70^16 = 0.0033). |

### 5.8 Pre-bet and post-mortem audit

| Stage | Check | Output |
|---|---|---|
| Pre-bet | G0–G4 lint per leg and per ticket; G4 wave simulation (1,000 draws); duplicate check against tickets already placed today (exact leg-id set) | `cla391.leg_rules.v1`, `cla391.wave_overlap.v1` rows (§7) |
| Pre-bet | Immutable snapshot of the pool and quotes (existing audit; never `--skip-audit`) | existing files |
| Post-mortem | Collapse to unique legs before any record or "what missed" tally (S4) | `unique_leg_gap`, `row_gap` |
| Post-mortem | For any proposed new rule: S1 leak control, S2 shuffled or null control, S3 hindsight against walk-forward, S4 unique legs | certificate (§8) |

---

## 6. Worked examples

All quotes are from the ungraded Dec 27 candidate file. They show how the rules act and are not recommendations to bet.

**Example 1: a record flag gives no credit.** `KXNBA3PT-26DEC27ATLSAS-ATLLDORT0-5:no` (Luguentz Dort, NO 5+ threes). Ask 0.93, mid 0.925, width 1c, `cal_p` 0.9284. CLA-293's R1 fires because the bin `nba|player_threes|no|92.5-94.9` has a +1.12 pp record over 222 earlier legs.

- G0.1: `p_leg = min(0.9284, 0.925) = 0.925`.
- G0.2: R1 is `FAIL`, so the flag is ignored.
- G2.1: admitted (85–97c, width 1c).
- κ = ln 0.93 / ln 0.925 = 0.0726 / 0.0780 = **0.93**.

The leg goes in on its own price, exactly as if R1 had not fired.

**Example 2: a negative record does not veto.** `KXNBA3PT-26DEC27ATLSAS-SASCBRYANT11-4:no` (Carter Bryant, NO 4+ threes). Ask 0.95, mid 0.935, width 3c. R3 fires because its bin ran −1.58 pp over 234 earlier legs.

- R3 is `FAIL` and mildly anti-predictive, so the flag is ignored.
- G2.3 admits the leg, ranked after the 85–94c legs.
- κ = ln 0.95 / ln 0.935 = 0.0513 / 0.0672 = **0.76**. Its κ already ranks it low; no record is needed for that.

**Example 3: YES prop must be Protected.** `KXNBA3PT-26DEC27BKNNYK-BKNTMURPHY25-1:yes` (Trey Murphy III, YES 1+ threes). Ask 0.94, standard series.

- G1.3 vetoes the standard leg.
- The builder looks up the `KXNBA3PTPROT` twin. Twin ask 0.97: admitted under G2.4. Twin ask 0.95: vetoed under G1.4.
- If vetoed, the builder takes the next player in κ order. It does not drop to a different rung of Murphy.

**Example 4: entity and game caps.** On one ticket the builder proposes Dort NO 5+ threes, Dort YES 1+ threes (`*PROT` twin), Bryant NO 4+ threes and Champagnie YES 1+ threes (`*PROT` twin), all in ATL@SAS.

- G3.1: the two Dort legs are one entity, so keep one. Keep the higher-κ leg, Dort NO 5+ (κ 0.93).
- G3.2: three legs remain in ATL@SAS, which is at the cap.
- A fourth ATL@SAS candidate goes to the next ticket or is replaced from another game.

**Example 5: NHL legs and quote width.** BOS@NJ: Mittelstadt NO 2+ points (ask 0.93, mid 0.91, width 4c) and Pastrnak NO 3+ points (ask 0.92, mid 0.905, width 3c).

- Both pass G2.1. Mittelstadt sits in the 4–5c width cell (efficiency e −0.54, CLA-363), so it ranks after tight-quote legs.
- κ: Mittelstadt ln 0.93 / ln 0.91 = 0.0726 / 0.0943 = 0.77; Pastrnak ln 0.92 / ln 0.905 = 0.0834 / 0.0998 = 0.84.
- Pastrnak goes first. Both are in one game, so G3.2 allows at most one more BOS@NJ leg.

**Example 6: a cold player is not vetoed.** A hypothetical NO-points leg at mid 0.90 where the player cleared the line in 6 of his last 20 games. Form says `emp` = 0.70, so `heat` = −0.20, which is "cold".

- Under §3.2 such legs hit +2.5 pp *above* their mid.
- G2.7: the leg is admitted at `p_leg = 0.90`. `form_heat = −0.20` is logged and nothing else changes.

**Example 7: wave cap in dollars.** Blaine asks for ten 100x tickets at $2.50 each ($25.00 total). Each ticket's true win chance is 0.006 (R about 0.6, as in CLA-356).

| Build | P(at least one ticket cashes) | Expected return | Stake |
|---|---:|---:|---:|
| Disjoint tickets (`f_i` about 0) | 1 − 0.994^10 = **5.8%** | 10 × $2.50 × 100 × 0.006 = **$15.00** | $25.00 |
| Overlap like Dec 26 (η 0.69) | about **4.0%** | $15.00 | $25.00 |

G4.1 and G4.2 would have flagged 21 of the 23 Dec 26 tickets. The fix is to switch players on the later tickets, not to change any leg's probability.

**Example 8: Dabble 16.** Take the top 16 by `p_leg` from the Dec 27 NBA and NHL board with one per player and at most 2 per game. If the average p is 0.95, P(16/16) = 0.95^16 = 0.44. Adding a "hot" player in place of the 16th-ranked leg is forbidden (D3).

---

## 7. Shadow-output schemas

Nothing in production reads these. Proposed location: `research/claude_architect/reports/CLA-391_scripts/`.

### 7.1 Per leg: `cla391.leg_rules.v1`

| Field | Type | Definition |
|---|---|---|
| `schema`, `shadow_only`, `selection_effect` | string, true, `"none"` | contract markers; a reader refuses rows with `shadow_only != true` |
| `asof_ts`, `slate`, `leg_id`, `ticker`, `side`, `sport`, `series`, `entity_key`, `game_id`, `player` | — | identity; `entity_key` = game + player code, or game + series with `PROT` removed |
| `ask`, `bid`, `mid`, `width_c`, `cal_p` | number | quote at capture |
| `p_leg` | number / null | `min(cal_p, mid)` if `width_c ≤ 5`, else null |
| `kappa` | number | `ln(ask)/ln(p_leg)` |
| `g1_scope_ok`, `g1_prot_ok`, `needs_prot_twin`, `prot_floor_ok` | bool | G1 |
| `g2_band`, `g2_veto_reason` | string / null | `85-94`, `95-97`, `98+`, `width>5`, `prot<96`, `unverified_start` |
| `player_rec_n`, `player_rec_gap_pp` | int, number | P1 inputs, strictly earlier dates only (logged) |
| `form_n20`, `form_emp`, `form_heat_pp` | int, number, number | P2 inputs (logged) |
| `sq_sig_q` | number / null | NFL tail-total boosters only (CLA-203) |
| `rule_cert` | object | `{"R1": "FAIL", "R2": "FAIL", "R3": "FAIL", "P1": "FAIL", "P2": "FAIL", "SQ": "SHADOW"}` |

### 7.2 Per wave: `cla391.wave_overlap.v1`

| Field | Definition |
|---|---|
| `wave_id`, `slate`, `n_tickets`, `stake_usd_total` | — |
| `n_unique_legs`, `n_rows` | distinct leg ids; ticket-leg rows |
| `p_any_indep` | `1 − Π_t (1 − q_t)`, where `q_t = Π p_leg` |
| `p_any_sim`, `sim_draws`, `sim_seed` | Monte Carlo with shared legs (default 1,000 draws) |
| `eta` | `p_any_sim / p_any_indep` |
| `ticket_f` | list of `{ticket_id, f_i, sibling_ticket_id}` |
| `n_f50`, `n_f80` | tickets with `f_i ≥ 0.5` / `≥ 0.8` |
| `max_leg_nt`, `leg_reuse_cap` | most tickets on one leg; `max(2, ceil(N/3))` |
| `top_leg_stake_usd`, `top_leg_stake_share` | G4.3 |
| `flags` | any of `G4_OVERLAP`, `G4_REUSE`, `G4_DOLLAR`, `G4_ETA_LOW`, `NESTED_BY_REQUEST` |

### 7.3 Prototype logic (Python, stdlib only; **not executed**: `python3` needed approval in this runner. The jq programs in §11 ran and compute the same quantities.)

```python
import math, random

def p_leg(leg):
    if leg.get("width_c") is None or leg["width_c"] > 5:
        return None
    mid = leg["mid"]
    return min(leg["cal_p"], mid) if leg.get("cal_p") is not None else mid

def leg_veto(leg):
    if leg["sport"] not in {"nba", "nfl", "nhl", "ncaaf", "mlb"}:
        return "scope"
    if leg["side"] == "yes" and leg["is_player_prop"] and not leg["is_prot"]:
        return "needs_prot_twin"
    if leg["is_prot"] and leg["side"] == "yes" and leg["ask"] < 0.96:
        return "prot<96"
    p = p_leg(leg)
    if p is None:
        return "width>5"
    if not 0.85 <= p <= 0.97 and not leg.get("rung_filler_ok"):
        return "band"
    return None   # player_rec_gap, form_heat, R1-R3 are never consulted here

def ticket_ok(legs):
    ent, game = {}, {}
    for l in legs:
        ent[l["entity_key"]] = ent.get(l["entity_key"], 0) + 1
        game[l["game_id"]] = game.get(l["game_id"], 0) + 1
    return max(ent.values()) <= 1 and max(game.values()) <= 3

def wave_overlap(tickets, draws=1000, seed=20391):
    """tickets: list of dicts {id, stake, legs: [{leg_id, p}]}"""
    lp = {l["leg_id"]: l["p"] for t in tickets for l in t["legs"]}
    q = [math.prod(l["p"] for l in t["legs"]) for t in tickets]
    p_ind = 1 - math.prod(1 - x for x in q)
    rng, hits_any = random.Random(seed), 0
    ids = list(lp)
    for _ in range(draws):
        hit = {i: rng.random() < lp[i] for i in ids}
        hits_any += any(all(hit[l["leg_id"]] for l in t["legs"]) for t in tickets)
    f = []
    for i, t in enumerate(tickets):
        tot = sum(math.log(l["p"]) for l in t["legs"])
        best, sib = 0.0, None
        si = {l["leg_id"] for l in t["legs"]}
        for j, u in enumerate(tickets):
            if i == j:
                continue
            shared = si & {l["leg_id"] for l in u["legs"]}
            share = sum(math.log(lp[k]) for k in shared) / tot if tot else 0.0
            if share > best:
                best, sib = share, u["id"]
        f.append({"ticket_id": t["id"], "f_i": best, "sibling_ticket_id": sib})
    n = len(tickets)
    nt = {}
    for t in tickets:
        for l in t["legs"]:
            nt[l["leg_id"]] = nt.get(l["leg_id"], 0) + 1
    cap = max(2, math.ceil(n / 3))
    p_sim = hits_any / draws
    eta = p_sim / p_ind if p_ind > 0 else None
    flags = []
    if any(x["f_i"] > 0.5 for x in f): flags.append("G4_OVERLAP")
    if nt and max(nt.values()) > cap: flags.append("G4_REUSE")
    if eta is not None and eta < 0.90: flags.append("G4_ETA_LOW")
    return {"n_tickets": n, "p_any_indep": p_ind, "p_any_sim": p_sim, "eta": eta,
            "ticket_f": f, "max_leg_nt": max(nt.values()) if nt else 0,
            "leg_reuse_cap": cap, "flags": flags}
```

---

## 8. Promotion criteria

**For any selector in G0.2** (record, agreement, form, Elo, consensus) to move from `FAIL` to `PASS`, all of the following:

1. Walk-forward selected-minus-rest gap ≥ +1.5 pp **against the Kalshi mid** on unique legs, date-clustered t ≥ 3.0 (program bar), over ≥ 30 slates and ≥ 1,000 unique legs.
2. The same sign in both chronological halves, and in each sport where it is applied.
3. The leak control (record including the scored slate) and the shuffled-feature control both run. The shuffled control's selected-minus-rest gap must be within ±0.5 pp of zero. The clean effect must survive when every same-slate leg of the same player, game or entity is excluded from the inputs.
4. Above the 95th percentile of the calibrated-null simulation (outcomes drawn from the mid).
5. Paired Brier against the mid improves at z ≤ −2.
6. Counted in the multiple-testing ledger with every version tried. One untouched holdout stays sealed until the rule is frozen.
7. Paper-tested on single contracts first; Blaine sees it and says yes before it touches a live ticket or Dabble slip.

**Specific to this brief:**

- `form_heat` (P2): today's cold-set result is +2.1 pp against neutral at z ≈ 2.0 and not monotone. It would need t ≥ 3.0 on ≥ 1,000 new unique cold legs, and a monotone or explicitly two-sided specification registered *before* scoring. Even then it could only *stop a veto*, never add a boost.
- `player_rec_gap` (P1): no lead; keep logging only.
- **G4 wave caps** are risk controls, not probability inputs. To move them from warning to a hard pre-bet block, Blaine's approval is enough. The forward check is that waves built under G4.1–G4.2 reach η ≥ 0.90 in simulation on at least 10 consecutive multi-ticket waves without reducing the number of tickets Blaine asked for by more than one.

---

## 9. Multiple-testing ledger (this brief)

| # | Version | Panel | Result | Counted |
|---|---|---|---|---|
| 1 | P1 hot record (`pn ≥ 10`, `pg > +0.03`) | NBA tracked, 13 dates | +1.13 (0.82) vs all +0.60 | yes |
| 2 | P1 cold record | same | +0.72 (1.49) | yes |
| 3 | P1 neutral and thin-record groups | same | +0.76, +0.21 | yes |
| 4 | P1 same-day leak (control) | same | +3.25 / −2.38 | control |
| 5 | P2 hot form (`heat ≥ +0.05`) | same, n20 ≥ 10 | +1.15 (0.81) | yes |
| 6 | P2 cold form (`heat ≤ −0.10`) | same | +2.54 (0.85) | yes |
| 7 | P2 by side, half, market, band | same | §3.2 tables | yes (4 cuts) |
| 8 | Blend β ∈ {−0.2 … +0.3} | same | best β = 0 or +0.1 | yes (6 values) |
| 9 | Reuse accuracy by `nt` and period | placed replay | null | yes (3 buckets × 2 periods) |
| 10 | Wave overlap MC | placed replay | descriptive | no (not a selector) |

That is 13 selector versions plus their cuts. No version reaches t ≥ 3.0 against a matched rest group.

---

## 10. Verified, not verified, limits

**Verified (ran in this session):**

- The catalog section and its 74 links. Every number in §3, from the programs in §11; outputs are saved in `CLA-391_scripts/`.
- The Dec 27 example quotes, from `CLA-293_scripts/shadow_legs_2026-12-27.jsonl`.

**Taken from earlier reports, not re-run:** every figure cited with a CLA number (§1.2 and §5), including the `*PROT` 96c evidence, κ and waste tables, entity correlations and ladder capacity.

**Not verified:**

- No repository was fetched (web access is withheld in this runner).
- The as-of construction of `R20`/`n20` is CLA-053's; I did not rebuild it.
- The `*PROT` twin asks in Example 3 are hypothetical.

**Limits:**

- The player-record and form tests are NBA only (13 dates, 5,006 legs). NHL, NFL and MLB legs are not in this panel.
- The panel's legs ran +0.60 pp over their mid overall. That is a December level effect, and every subgroup inherits it.
- The wave simulation draws legs independently. Same-game line correlation (0.10–0.17) and same-entity correlation (0.166) would push η lower, so the overlap cost shown is a floor.
- `p_leg` in the replay is the ask minus a class offset, not a mid.
- Waves are slates. If Blaine runs separate waves within a slate, G4 should be computed per slate anyway, because the tickets settle together.
- The 1,000-draw simulation has a standard error of about 1.5 pp on a single wave's P(any) near 0.4. The bucket totals in §3.3 average over many waves.

---

## 11. Files and programs

Under `research/claude_architect/reports/CLA-391_scripts/`:

| File | Content |
|---|---|
| `p_rows.jsonl` | 7,993 NBA legs with walk-forward player record (`pn`, `pg`) and leak-control record (`ln`, `lg`) |
| `out_player_record.json` | §3.1 table and P2 headline groups |
| `out_form_splits.json` | §3.2 splits by side, half, market and band |
| `out_form_blend_brier.json` | §3.2 blend grid |
| `wave_overlap_mc.jsonl` | §3.3 per-wave Monte Carlo (42 rows) |
| `wave_pair_overlap.jsonl` | §3.3 per-wave `f_i` summaries |
| `out_reuse_accuracy.json` | §3.4 |
| `README.md` | the exact jq commands, golden values and runner notes |

Golden values for a re-run:

- all test legs 5,006, gap +0.60;
- P1 hot 1,207 at +1.13; leak hot 1,498 at +3.25;
- P2 cold 447 at +2.54;
- MC Σ P(any) 9.09 against 10.03 independent; Dec 26 η 0.69;
- reuse solo 2,293 at +0.39.
