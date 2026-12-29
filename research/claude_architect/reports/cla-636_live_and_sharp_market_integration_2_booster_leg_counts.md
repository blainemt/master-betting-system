# CLA-636: Live and sharp-market integration, topic 2: booster-leg counts

**Worker:** Claude Architect, worker 4. **Run:** 2026-12-28, 06:02–06:20 PT. **Mode:** research, spec and prototype only. No bets, RFQs or production edits, no database opened. Dec 27+ results stay sealed.
**Scripts and extracts:** `research/claude_architect/reports/CLA-636_scripts/`. Its `README.md` holds every jq program verbatim. `cla636_booster_live_gate.py` is the stdlib prototype; it has not been executed.
**Runner note:** `python3` was refused in this runner. Every number below comes from inline `jq` passes over sibling JSONL extracts. The Python prototype is a port of the spec and has not been run.

---

## 0. Verdict

**SHADOW. One rule to wire as a shadow monitor; nothing goes to live code.**

1. **Count booster legs with fresh probabilities.** Price every booster with the latest sharp line and the latest Kalshi mid at placement, and size the booster count on those numbers. Selection-time numbers are the wrong input.
   - This is the only arm with consistent evidence. It was replayed on synthetic booster legs from 685 MLB dates.
   - Per ticket it cut misses by 0.028 (K = 3), 0.044 (K = 5, t 2.6), 0.043 (K = 8) and 0.064 (K = 12, t 2.4).
   - The second half of the dates agrees in sign (−0.021 to −0.029).
   - It stays below the t ≥ 3.0 promotion bar, and MLB has no forward games until 2027. The NBA replay points the same way but has 17 to 31 dates and is not significant.
2. **A steam veto alone is worth little.** Dropping legs whose sharp probability fell 2 pp or more, without re-ranking the rest on fresh numbers, recovers only 14–31% of the refresh gain: −0.004 to −0.020 misses per MLB ticket. Each of the K = 3, 5 and 8 veto gains is within 1.4 SE of zero. The value lies in re-ranking on fresh numbers, not in vetoing.
3. **Kalshi drift passes through.** A booster whose Kalshi mid fell 2c or more between its first and last pregame quote hit about 3 pp under the first mid in NBA, and within 0.5 pp of the last mid. So the last mid is the right count input.
   - NCAAB spread NO is the exception: Kalshi under-moved, and those legs still ran 7.5 pp under the last mid (SE 3.5). NCAAB is excluded from Kalshi tickets, but the gap matters for Dabble.
4. **Steam after the fill is a timing cost, not a selection signal.**
   - Of 1,885 unique booster-region legs on placed tickets, the share whose Kalshi mid later fell 3c or more below the fill ask was 3.0% for fills within 2 h of the start. It was 4.4% at 2–6 h and **27.3% at 6 h or more**.
   - Real tickets carried 2.44 booster misses each, against 2.04 expected at the fill asks. Re-pricing the same legs at their last pregame mid gives 2.33, which closes 74% of the gap.
5. **Steam × booster on real team-level legs is directional but underpowered.**
   - NBA real total and spread boosters (179 unique legs, Oct 20 – Dec 19) beat their asks by 6.3 pp (SE 2.2) overall. By DraftKings open-to-close move the excess ran +3.6 (against), +6.2 (flat) and +10.4 (for): monotone, but the gaps sit within about one SE.
   - NHL (129 legs) is flat at −0.8 pp (SE 3.0). Its 18 against-moved legs ran −3.5 pp (SE 8.3).
6. **In-game booster rungs are calibrated at the mid; the live edge is null.**
   - Kalshi in-game NBA/NHL spread and total rungs at mid 85–99c (Dec 9–14, 24–28 games per market) hit within one SE of the mid in all four markets.
   - Two cells sit 5 pp under the mid with SE 3.7–5.2: NBA spreads in Q4 and NHL totals in P1. They are shadow vetoes only.
   - Booster legs actually placed after the start ran 3.4 pp under ask (SE 1.5, 18 games).
7. **Production observation** (read-only, file state at 06:15 PT):
   - `prewarm_pool.load_sharp_payloads` accepts game odds up to 20 min old by default, but **prop caches up to 720 min old**.
   - `tail_total_boosters.load_consensus_totals` takes the newest of the last 12 snapshot files within ±1 day and **never compares their age with the current time**.
   - Both are inputs to booster counts. This spec proposes explicit age gates (§4.2) for Blaine to review. Nothing was edited.

**Dollars at stake (illustrative, not a forecast):** at the $2.50 default ticket stake, a 100x ticket pays $250. In the MLB replay at K = 8, refresh raised the clean rate from 71.6% to 75.8%. On a ticket priced at fair value, that is about 4.2 pp more chance of being paid. Posted asks do not leave positive EV, and earlier briefs (CLA-305, CLA-357) found that no policy returned its stake at posted asks. The gain is in hit probability, which is this brief's priority, not in quote EV.

---

## 1. Scope, data and leakage controls

**Sports.** NBA, NFL, NHL, NCAAB, NCAAF, MLB only. NCAAB results are reported for research and Dabble. Kalshi tickets keep excluding NCAAB.

**Inputs.** All are sibling extracts listed in the scripts README.

| Source | Rows used | Window | Role |
|---|---|---|---|
| `CLA-113 steam_legs.jsonl` (synthetic tail legs from DK / six-book open and close) | 68,056 booster-region legs (p0 0.85–0.99), six sports | MLB 2021–2026; NBA, NCAAB, NCAAF and NHL 2026-27 to Dec 26; NFL 35 games | Sharp-steam effect and count replay |
| `CLA-090 legs_fl.jsonl` (Kalshi tracker, first/prev/last pregame quote) | 11,555 booster-region legs (first mid 0.85–0.99) | Dec 3–25 | Kalshi drift, quote age |
| `CLA-305 ticket_legs_rung.jsonl` + `CLA-206 tl2.jsonl` (real placed ticket-legs + placement time) | 3,480 ticket-legs / 1,964 unique legs joined to the tracker; 494 NHL and 715 NBA team-level legs joined to DK | Oct – Dec 26 | Real-ticket drift, timing, team-level steam |
| `CLA-075 kq_join.jsonl` (in-game Kalshi rungs + state tape) | 8,444 booster-region rung-side snapshots | Dec 9–14 | Live state |
| `CLA-619 esp619.jsonl`, `CLA-113 games_nba.jsonl`, `data/raw/nba_v2/summary` | 320 NHL games, 341 NBA games | 2026-27 | DK open/close joins |

**Leakage controls.**
- Synthetic legs: thresholds and probabilities use residuals from strictly earlier dates only (CLA-113 builder P1). `p1` uses the closing line. That is information available at placement only if the ticket is placed near the close, which is exactly the refresh policy being tested.
- Kalshi drift: the first and last pregame quotes are both before tip. The result (`hit`) is only used as the label.
- Real tickets: fill ask and placement time are pre-result. The "post-fill drift" uses the last pregame mid. That is after the fill, so it is **an audit and post-mortem variable, never a selection feature**, and the report treats it that way.
- Every ticket pass filters `ld < 2026-12-27`. No Dec 27+ result was opened.

**Splits.** "H1/H2" is the chronological median date of each sport's sample. All standard errors are clustered by date (synthetic and replay) or by game (Kalshi legs).

---

## 2. Definitions carried from earlier booster-count work

- **Booster leg:** a non-anchor leg added for multiplier, priced 85–98c. That covers team-level extreme tail totals and alt spreads, structural NO ceilings, and `*PROT` YES floors at 96c+ (CLA-305, CLA-357, GB-145 universe).
- **Count budget:** at fair prices a standard combo at multiplier M carries about ln M expected misses whatever the legs (CLA-357). Only the drag ∏(p/ask) is controllable, plus the accuracy of the p used to count.
  - Per-leg efficiency is e = ln(p/ask)/ln(1/ask).
  - Ticket drag budget: ē = D/ln M, with D = ln ∏(p/ask); block below −0.14 (CLA-357).
- **Margin unit:** a moneyline and a spread on the same game are one unit, not two (CLA-305). Same-game booster pairs double-miss at 2.2x the independent rate (CLA-451).
- **Switch player, not rung:** when the safer rung is at its exposure cap, switch players. The safest rung beat tighter rungs by +14.6 pp on real tickets (CLA-305).

This brief adds the time dimension: which p to count with, how old it may be, and what live/news events change it before placement.

---

## 3. Results

### 3.1 Sharp-book steam on booster legs (P1, synthetic legs, six sports)

Booster-region legs (p0 0.85–0.99, totals and spreads, set off the opening line). Buckets by dd = p1 − p0 for our side: A2 ≤ −4 pp, A1 −4 to −2, FL within ±2, U1 +2 to +4, U2 ≥ +4.

| Sport | Bucket | n | Dates | p0 | p1 | Hit | Hit − p0 (SE) | Hit − p1 (SE) | Brier p0 → p1 |
|---|---|---|---|---|---|---|---|---|---|
| MLB | ALL | 43,134 | 685 | .912 | .910 | .913 | +0.2 (0.2) | +0.3 (0.2) | .0781 → .0779 |
| MLB | A1 | 3,810 | 657 | .905 | .877 | .889 | −1.5 (0.7) | +1.3 (0.7) | .0978 → .0978 |
| MLB | A2 | 1,277 | 453 | .894 | .840 | .847 | **−4.6 (1.3)** | +0.7 (1.3) | .1308 → .1285 |
| MLB | U2 | 505 | 269 | .884 | .934 | .943 | +5.9 (1.2) | +0.9 (1.2) | .0572 → .0535 |
| NBA | ALL | 2,620 | 38 | .912 | .909 | .912 | 0.0 (0.6) | +0.3 (0.6) | .0788 → .0777 |
| NBA | A1 | 285 | 37 | .912 | .885 | .867 | −4.6 (2.1) | −1.8 (2.1) | .1169 → .1150 |
| NBA | A2 | 240 | 37 | .897 | .833 | .829 | **−6.8 (2.9)** | −0.4 (2.8) | .1444 → .1413 |
| NBA | U1 | 243 | 37 | .905 | .932 | .975 | +7.0 (1.0) | +4.3 (0.9) | .0301 → .0269 |
| NCAAB | ALL | 19,260 | 46 | .910 | .908 | .906 | −0.4 (0.3) | −0.2 (0.3) | .0840 → .0833 |
| NCAAB | A2 | 1,655 | 46 | .892 | .828 | .812 | **−8.0 (1.1)** | −1.6 (1.1) | .1581 → .1515 |
| NCAAB | U2 | 857 | 45 | .879 | .930 | .928 | +4.9 (0.9) | −0.3 (0.9) | .0691 → .0666 |
| NCAAF | ALL | 2,252 | 24 | .911 | .904 | .923 | +1.2 (0.8) | +1.8 (0.8) | .0699 → .0693 |
| NCAAF | A2 | 342 | 23 | .897 | .809 | .848 | −4.9 (1.6) | +3.9 (1.3) | .1294 → .1239 |
| NFL | ALL | 314 | 11 | .916 | .901 | .908 | −0.8 (2.1) | +0.6 (2.2) | .0830 → .0852 |
| NHL | ALL | 476 | 14 | .910 | .909 | .914 | +0.4 (1.6) | +0.5 (1.6) | .0784 → .0774 |
| NHL | A1+A2 | 60 | 9 | .912 | .866 | .833 | −7.9 (SE about 8) | −3.3 | n/a |

The full table, including the FL/U1 rows for every sport, is the P1 output. The rows above are the ones the spec uses.

Reading:
- Against-moves pass through about one for one. Hit − p0 tracks dd, and hit − p1 sits near zero, with two small leftovers:
  - NBA A1: −1.8 (SE 2.1).
  - NCAAB A2: −1.6 (SE 1.1). Large NCAAB moves are slightly under-reflected even at the close.
- Refreshing improves Brier in five of six sports. NFL is the exception, with 314 legs on 11 dates.
- The share of booster legs with an against-move of 2 pp or more is the "stale exposure" a count carries:
  - MLB 11.8%, NBA 20.0%, NCAAB 19.2%, NCAAF 26.9%, NHL 12.6%.
  - NFL 37.9%, but ESPN's NFL open is a look-ahead number (CLA-113), so treat it as unreliable.
- **NCAAF** beats both p0 and p1 by about 1.8 pp in every bucket. That is a base-rate offset in the 24-date sample, not a steam effect. It does not change the pass-through reading.

### 3.2 Booster-count replay: refresh vs stale vs veto (P2, P2b)

For each sport and date, each game contributes its safest booster-region leg and the top K games form one ticket (distinct games, so every leg is independent):
- **S** (stale): select and rank by p0.
- **F** (refresh): select and rank by p1.
- **V** (veto): drop legs with dd ≤ −2 pp, then rank by p0.

Results are paired by date.

| Sport | K | Dates | S clean | V clean | F clean | S misses (pred p0) | F misses (pred p1) | ΔF − S misses (SE) | ΔV − S (SE) | H2 ΔF |
|---|---|---|---|---|---|---|---|---|---|---|
| MLB | 3 | 677 | .889 | .892 | **.917** | .117 (.116) | .089 (.093) | **−0.028 (0.014)** | −0.004 (0.006) | −0.027 |
| MLB | 5 | 666 | .805 | .814 | **.850** | .209 (.202) | .165 (.171) | **−0.044 (0.017)** | −0.011 (0.008) | −0.021 |
| MLB | 8 | 627 | .716 | .721 | **.758** | .324 (.340) | .281 (.300) | **−0.043 (0.021)** | −0.006 (0.010) | −0.029 |
| MLB | 12 | 514 | .593 | .607 | **.636** | .516 (.532) | .451 (.483) | **−0.064 (0.027)** | n/a | n/a |
| MLB | 15 | 237 | .515 | .532 | .557 | .658 (.683) | .603 (.627) | −0.055 (0.043) | n/a | n/a |
| NBA | 3 | 31 | .839 | .871 | .935 | .161 (.135) | .065 (.084) | −0.097 (0.085) | 0.000 (0.046) | −0.077 |
| NBA | 5 | 25 | .720 | .800 | .840 | .280 (.224) | .160 (.146) | −0.120 (0.120) | −0.040 (0.070) | −0.222 |
| NBA | 8 | 17 | .588 | .647 | .765 | .529 (.358) | .235 (.249) | −0.294 (0.187) | −0.059 (0.135) | −0.857 (7 dates) |
| NCAAB | 3 | 46 | .826 | .870 | .826 | .196 (.137) | .174 (**.068**) | −0.022 (0.091) | −0.043 (0.030) | +0.217 |
| NCAAB | 5 | 46 | .826 | .870 | .717 | .217 (.229) | .283 (**.123**) | +0.065 (0.095) | −0.043 (0.030) | +0.217 |
| NCAAB | 8 | 46 | .652 | .696 | .652 | .435 (.366) | .370 (.214) | −0.065 (0.109) | −0.043 (0.043) | −0.043 |
| NCAAF | 3 | 12 | .750 | .833 | .917 | .250 (.128) | .083 (.071) | −0.167 (0.112) | −0.083 (0.083) | 0.000 |
| NHL | 3–8 | 14 / 6 / 5 | 1.0 / 1.0 / 0.8 | same | same | n/a | n/a | 0 | 0 | n/a |
| NFL | 3–8 | 4 / 2 / 2 | too few | | | | | | | |

The V column for K = 12 and 15 is in the P2b output (V clean .607 and .532; V misses .496 and .641).

Findings:
1. **Refresh is the arm that works, and veto-only is not enough.** In MLB the refresh gain is stable across K, with t of 2.0, 2.6, 2.0 and 2.4 for K = 3, 5, 8 and 12. The veto captures 14–31% of it (K = 3: 14%, 5: 25%, 8: 14%, 12: 31%). The rest comes from re-ranking: moves *for* a leg promote it, and small against-moves under 2 pp demote it.
2. **A fresh count budget is calibrated; a stale one is not.**
   - Fresh Σ(1 − p1) predicted MLB misses within 0.004–0.032 per ticket.
   - The stale budget under-predicted NBA misses by 0.17 at K = 8 (.358 predicted vs .529 realised). A stale count overfills tickets.
3. **Trap: selecting the maximum fresh p lands on extreme-tail cells that overstate in NCAAB.** F picked NCAAB legs with mean p1 ≈ 0.98, and realised misses ran 2.3–2.6x the prediction (.174 vs .068 at K = 3). The empirical residual CDF is thin there.
   - Spec consequence: in the count budget, cap p_fresh at 0.97 for any leg whose probability comes from a model or residual CDF rather than a two-sided market mid. MLB and NBA did not show this.
4. **Dabble-length extrapolation (MLB only; no other sport has 12+ distinct games per date in this sample).**
   - At K = 12, refresh lifts the clean rate from .593 to .636 (+4.3 pp) and cuts misses by 0.064.
   - At K = 15 the gain is −0.055 (SE 0.043).
   - A 16-leg Dabble slip of comparable legs would gain about 0.06–0.07 fewer misses. That is an extrapolation, not a measurement: Dabble legs are mostly props, and §3.3 shows prop drift also passes through.

### 3.3 Kalshi drift on booster-region tracker legs (P3, P4)

Buckets are by the move in the leg's Kalshi mid from first to last pregame quote (DN ≤ −2c, FL, UP ≥ +2c). The median lead from first quote to tip is 8–11 h for NBA, NHL and NCAAB lines.

| Class | Bucket | n | Games | First mid | Last mid | Hit | Hit − first (SE) | Hit − last (SE) |
|---|---|---|---|---|---|---|---|---|
| NBA prop NO | ALL | 3,856 | 104 | .908 | .908 | .913 | +0.5 (0.5) | +0.5 (0.5) |
| NBA prop NO | DN | 356 | 81 | .899 | .863 | .865 | **−3.3 (2.1)** | +0.2 (2.1) |
| NBA prop NO | UP | 347 | 92 | .887 | .915 | .899 | +1.2 (1.5) | −1.6 (1.5) |
| NBA prop YES | DN | 143 | 64 | .893 | .865 | .860 | −3.3 (2.9) | −0.5 (2.9) |
| NHL prop NO | DN | 89 | 52 | .904 | .879 | .888 | −1.7 (3.9) | +0.9 (3.9) |
| NCAAB spread NO | DN | 151 | 114 | .910 | .883 | .808 | **−10.2 (3.5)** | **−7.5 (3.5)** |
| NCAAB spread NO | UP | 240 | 202 | .898 | .925 | .942 | +4.4 (1.6) | +1.7 (1.6) |
| NCAAB total NO | DN | 240 | 141 | .896 | .863 | .863 | −3.3 (3.2) | 0.0 (3.3) |
| NCAAB total YES | DN | 148 | 98 | .901 | .872 | .845 | −5.6 (3.7) | −2.7 (3.7) |

Timing cuts (P4), as hit − last mid:

| Class | Late drop only (last step ≤ −2c) | Early drop only | Last quote > 2 h before tip | Last quote ≤ 2 h | Any drop, H1 | Any drop, H2 |
|---|---|---|---|---|---|---|
| NBA props | +2.0 (2.9), n 154 | +1.8 (1.7), n 370 | −0.1 (0.9), n 1,039 | +0.6 (0.5), n 4,415 | −0.7 (2.4) | +1.0 (2.4) |
| NCAAB lines | −1.0 (3.7), n 120 | −0.3 (2.0), n 459 | +1.2 (0.8), n 1,255 | −0.5 (0.5), n 5,360 | −0.7 (2.2) | **−5.4 (4.0)** |
| NHL prop NO | +6.3 (7.1), n 14 | −3.1 (4.9), n 60 | −1.7 (2.3), n 264 | +1.6 (1.3), n 614 | −1.4 (4.7) | n 17 |

Reading:
- In NBA and NHL the Kalshi mid is the leg probability after drift, whether the drift came early or late. A drop is not a veto. It is a re-price, and the leg stays if it still clears the floor at the new mid. This agrees with CLA-097, CLA-184 and CLA-274 ("mid is the leg probability").
- NCAAB spread NO: Kalshi under-reacts to downward drift, and the under-reaction is worse in H2. For Dabble NCAAB legs, a drop of 2c or more on the Kalshi mirror should be a **veto**, not a re-price (shadow).
- Quote age over 2 h: no consistent penalty. NBA −0.7 pp vs ≤ 2 h, NHL −3.3 (SE ~2.6), NCAAB +1.7. CLA-607 found −2 to −3.5 pts on drive legs. Keep a requote rule as hygiene (it is cheap); do not claim an edge.

### 3.4 Real tickets: drift after the fill, placement timing, and the miss budget (P5, P6)

These are 168 placed Kalshi tickets with booster-region legs (ask 0.85–0.99) joined to the tracker. Of 5,078 joined ticket-legs, 5,061 carried a placement time.

**Drift after the fill.** Buckets are by last pregame mid − fill ask, over unique legs:

| Bucket | n | Games | Ask | Last mid | Hit | Hit − ask (SE) | Hit − last mid (SE) |
|---|---|---|---|---|---|---|---|
| All | 1,964 | 245 | .900 | .887 | .894 | −0.7 (0.8) | +0.7 (0.8) |
| POST_DN (≤ −3c) | 181 | 56 | .909 | .845 | .867 | **−4.2 (2.5)** | +2.2 (2.6) |
| POST_FL | 1,752 | 242 | .900 | .891 | .896 | −0.4 (0.8) | +0.5 (0.8) |
| POST_UP (≥ +2c) | 31 | 21 | .884 | .920 | .936 | +5.1 (4.4) | +1.5 (4.5) |

Restricted to legs whose last tracker quote came after the fill (1,127 of 1,885 unique legs with lead > 0), POST_DN is −3.8 (SE 3.6, n 106). Without NCAAB it is −0.8 (SE 3.2, n 98). Most of the post-fill penalty is NCAAB.

**Placement lead time (non-NCAAB unique legs).** The median lead time is 1.77 h.

| Lead before start | n | Games | Hit − ask (SE) | Share with POST_DN after fill |
|---|---|---|---|---|
| under 2 h | 930 | 83 | +1.4 (1.1) | 3.0% |
| 2–6 h | 496 | 52 | −2.7 (1.5) | 4.4% |
| 6 h or more | 176 | 27 | −1.6 (2.0) | **27.3%** |

**Ticket miss budget.** Per ticket, booster-region legs in the tracker panel:

| Tickets | Legs per ticket | Realised misses | Expected at fill ask | Expected at last mid |
|---|---|---|---|---|
| All 168 | 20.7 | **2.435** | 2.037 | 2.332 |
| 105 with ≥ 1 POST_DN leg | 23.4 | 2.962 | 2.262 | 2.662 |
| 63 without | 16.2 | 1.556 | 1.662 | 1.782 |

Reading:
- The asks under-count misses by 0.40 per ticket. The last mid closes 74% of that gap. The ask-to-mid half-spread accounts for part of it; CLA-097 found the ask overstates by about half the spread.
- Early fills absorb most of the later drift: 27% of legs filled 6 h or more ahead moved 3c or more against after the fill. The hit-rate cost is not significant outside NCAAB. The standing order is to place early, after injury checks. The data support "after the injury window" as the binding part: place inside the last pregame injury cycle, not the night before.
- 105 of 168 tickets carried at least one leg that drifted against after the fill. For tickets that need every leg, one such leg is enough to make "steam after the fill" the commonest audit tag (§6).

### 3.5 Real team-level boosters vs DraftKings open → close (P8, P9)

Real NBA and NHL TOTAL/SPREAD/GAME/TEAMTOTAL ticket-legs (ask 0.80–0.99, unique market-sides, before Dec 27) were joined to DK open/close by Kalshi event code = Pacific date + away + home.
- Totals use a Poisson mean (NHL) or a normal with SD 17.31 (NBA) fitted at the open and at the close.
- Spreads and moneylines use the moneyline no-vig move (NHL) or a normal margin with SD 14.10 (NBA).
- dd = refreshed − stale leg probability. AG ≤ −2 pp, FL, UP ≥ +2 pp.

| League | Bucket | n | Games | Ask | Hit | Hit − ask (SE) |
|---|---|---|---|---|---|---|
| NBA | ALL | 179 | 66 | .859 | .922 | **+6.3 (2.2)** |
| NBA | AG | 51 | 34 | .846 | .882 | +3.6 (5.2) |
| NBA | FL | 91 | 45 | .872 | .934 | +6.2 (2.8) |
| NBA | UP | 37 | 24 | .842 | .946 | +10.4 (5.2) |
| NBA | spread NO, AG / FL / UP | 19 / 43 / 18 | | | | +0.1 / +6.3 / +4.6 |
| NBA | total NO, AG / FL / UP | 13 / 23 / 8 | | | | +5.2 / +4.8 / +15.5 |
| NHL | ALL | 129 | 74 | .868 | .861 | −0.8 (3.0) |
| NHL | TOTAL AG / FL / UP | 8 / 58 / 17 | | | | +0.1 / −2.6 / +9.4 |
| NHL | SPREAD AG / FL / UP | 9 / 13 / 10 | | | | −7.4 / −3.4 / +5.3 |
| NHL | pooled AG vs not AG | 18 vs 103 | | | | −3.5 (8.3) vs −0.4 (3.4) |
| NHL | TOTAL NO, DK μ up > 0.10 goals | 15 | 13 | .880 | .867 | −1.3 (8.4) |

Reading:
- NBA real team-level boosters ran 6.3 pp over ask (Oct 20 – Dec 19). The gradient by DK move is monotone (AG < FL < UP), but no pairwise gap reaches 1.5 SE.
- NHL is flat. Its against-move cells hold 8 to 18 legs.
- This is the right shape for the spec (re-rank by fresh sharp probability) and too small to size anything. It also agrees with CLA-619's S619-1 lead: 9+ goal games ran 30.4% after DK moved the total up by more than 0.10 goals, against 23.1% predicted.
- The normal and Poisson leg probabilities sit 3–4 pp under the asks (NBA .835/.831 vs .859). These simple parametric tails are too fat for extreme rungs, so they serve as direction signals only, never as the count probability. The count uses the mid (§4.1).

### 3.6 In-game booster rungs (P7, P6b)

These are Kalshi in-game NBA and NHL spread and total rung-sides with mid 0.85–0.99 and width ≤ 5c (Dec 9–14). The SE is clustered by game.

| Market | Rows | Rung-sides | Games | Mid | Hit | Hit − mid (SE) | Notes |
|---|---|---|---|---|---|---|---|
| NBA spread | 3,308 | 648 | 24 | .936 | .923 | −1.3 (2.4) | Q4 −5.4 (5.2), n 405; mid 85–90c −3.5 (4.3) |
| NBA total | 3,146 | 555 | 24 | .934 | .931 | −0.2 (2.5) | Q1 −1.9 (4.0); 95c+ +1.3 (1.0) |
| NHL spread | 962 | 182 | 28 | .937 | .949 | +1.2 (1.9) | P3 +3.2 (1.2) |
| NHL total | 1,028 | 226 | 28 | .936 | .918 | −1.8 (2.8) | P1 −5.1 (3.7); 90–95c −4.3 (4.0) |
| First snapshot per rung-side | | | | | | NBA spread −0.6, NBA total +0.3, NHL spread +1.5, NHL total −0.9 | |
| Stale tape (age > 90 s or score mismatch) | | | | | | NBA spread −2.1 (2.5), NHL total −2.6 (3.5) | slightly worse than all |

Real booster legs filled after the start (P6b): 91 unique legs, hit .879 vs ask .913 (−3.4, SE 1.5, 18 games). Without NCAAB: 75 legs, −5.9 (SE 1.1, but only 6 games). Pregame fills were −0.5 (SE 0.8).

Reading:
- At the mid, in-game boosters are calibrated. The ask overstates by half the spread, as before.
- The real in-play fills lost about the spread plus a few points, in very few games.
- Live additions are therefore allowed only at mid ≥ 0.90, width ≤ 3c, a fresh tape, and outside the two weak period cells. They are counted at the mid. This matches CLA-617 (the pregame-mid Poisson live re-price is calibrated) and CLA-075.

### 3.7 Production code observations (read-only)

| File:line (state at 06:15 PT Dec 28) | What it does | Count-relevant gap |
|---|---|---|
| `research/live_snipe/prewarm_pool.py:576-577`, `:1272` | `load_sharp_payloads(max_age_min=20.0, prop_max_age_min=720.0)`; CLI `--odds-max-age-min` default 20 | Prop sharp numbers can be up to 12 h old when they enter `combine_probs` and `best_p` |
| `research/live_snipe/prewarm_pool.py:1026-1035` | `combine_probs`: `best_p = 0.5·model_p + 0.5·sharp_p` | No age weighting. A stale `sharp_p` has the same weight as a fresh one |
| `research/live_snipe/prewarm_pool.py:1168-1173` | Live games: marks `model_p`/`sharp_p` as `prob_stale_pregame`; `rank_p` uses the live Kalshi price | Consistent with §3.6 |
| `research/live_snipe/tail_total_boosters.py:570-600` | `load_consensus_totals`: newest of the last 12 snapshot parquet files from ±1 day, then the ESPN DK over/under | No comparison of snapshot age with now. If the harvester stalls, the booster vet uses an old consensus total |
| `research/live_snipe/tail_total_boosters.py:35-59` | NHL rung ≥ 10, consensus ≤ 6.0, side ask ≥ 0.85; NBA line ≥ 255.5, margin ≥ 25; `MAX_SPREAD = 0.04` | Thresholds are static. They apply to whatever consensus total was loaded |

These are proposals for Blaine, not edits.

---

## 4. Specification: Booster Count v2-LS (live/sharp)

### 4.1 Feature definitions

All times are UTC epoch seconds in the pipeline and Pacific in reports. `t_sel` = when the leg was selected into the pool. `t_place` = when the ticket is about to be submitted.

| Feature | Exact definition | Source |
|---|---|---|
| `k_mid_sel` | (yes_ask + yes_bid)/2 for the leg's side at `t_sel` | Kalshi orderbook (pool row) |
| `k_mid_now` | Same at `t_place`, from a requote no older than 60 s | `kq.req("GET", …/orderbook)` |
| `k_width_now` | side ask − side bid at `t_place` | same |
| `k_quote_age_s` | `t_place` − timestamp of the last orderbook change seen for this market | requote response / tracker |
| `s_p_open` | Devigged sharp probability of the leg at the first snapshot of the day (Pinnacle if present, else median of DK/FD/MGM). Totals and spreads are read off the alt-line ladder if offered; otherwise the main line is translated with the walk-forward residual CDF (CLA-113 P1 rule) | Odds API game snapshots |
| `s_p_sel`, `s_p_now` | Same at `t_sel` and at the latest snapshot ≤ `t_place` | same |
| `s_age_min` | (`t_place` − fetch time of the snapshot behind `s_p_now`)/60 | file mtime / `fetched_at_utc` |
| `d_sharp` | `s_p_now − s_p_sel` | derived |
| `d_open` | `s_p_now − s_p_open` (steam since open) | derived |
| `d_kal` | `k_mid_now − k_mid_sel` | derived |
| `lag_gap` | `d_sharp − d_kal`. Below 0 means the sharp line fell more than Kalshi | derived |
| `news_flag` | 1 if, within the last 30 min, ESPN or the Odds API shows a status change (OUT, doubtful, game-time decision → out, or starting-goalie change) for a player on either team of the leg's game, **or** that player's props vanished from the Odds API event payload | ESPN injuries / Odds API event odds |
| `news_age_min` | Minutes since the newest such change | same |
| `cons_total_age_min` | Age of the consensus total behind a tail-total booster's vet | `load_consensus_totals` snapshot timestamp |
| `live` | `t_place` ≥ scheduled start | schedule |
| `tape_age_s`, `tape_mm` | State-tape age and score-mismatch flag at `t_place` (CLA-075) | live state tape |
| `period`, `need` | Period number; goals or points still needed for the rung | state tape |
| `p_fresh` | Pregame, two-sided market: `min(k_mid_now, s_p_now)` if `s_age_min ≤ 20` (game) or `≤ 30` (props), else `k_mid_now`. `*PROT` YES props: `k_mid_now` (the PROT mid equals the standard mid, CLA-303). Model or residual-CDF only: `min(p, 0.97)` (NCAAB trap, §3.2). Live: `k_mid_now` only | derived |

### 4.2 Gate order (run per leg at `t_place`, before ticket assembly)

```
G0  STANDING RULES (unchanged, hard):
    Protected Picks on; every YES player prop is *PROT; no NCAAB on Kalshi;
    no player NO ceiling traps; safer rung capped -> switch player, never tighter rung;
    margin unit (ML + spread same game = one unit); <= 1 booster per game (CLA-451 same-game 2.2x).
G1  FRESHNESS (hard in shadow, proposal for live):
    s_age_min <= 20 (game lines) / <= 30 (props) else REFRESH sharp;
    k_quote_age_s <= 120 and requote <= 60 s old else REQUOTE;
    tail-total booster: cons_total_age_min <= 60 else BLOCK (fail closed);
    after REFRESH/REQUOTE recompute every feature; at most 2 refresh cycles, then DROP.
G2  NEWS FREEZE:
    news_flag == 1 and news_age_min < 20 -> FREEZE every booster on that game
    (Kalshi lags ESPN by 10-20 min, CLA-114); after 20 min REQUOTE and continue at the new mid.
    Star (top-2 usage) out on the team of a spread NO / team-total / *PROT floor leg -> recompute p_fresh;
    teammates' *PROT floors may be re-scored (CLA-398: scratch lifts teammate floors) but only at the requoted mid.
G3  STEAM:
    d_sharp <= -0.02 and lag_gap <= -0.02 (Kalshi has not followed) -> DROP (the ask is stale against us).
    d_sharp <= -0.02 and Kalshi followed -> keep, count at p_fresh, must still clear floor.
    d_sharp >= +0.02 and lag_gap >= +0.02 -> BOOST tag: rank first among equals; p_fresh still capped by k_mid_now.
    NCAAB (Dabble only): d_kal <= -0.02 on a spread NO -> DROP (under-reaction, §3.3).
G4  LIVE (only if live):
    tape_age_s <= 60, tape_mm false, k_width_now <= 0.03, k_mid_now >= 0.90;
    shadow vetoes: NBA spread period 4, NHL total period 1; p_fresh = k_mid_now.
G5  FLOOR:
    p_fresh >= max(Blaine's requested floor, 0.85); *PROT YES >= 0.96 at k_mid_now (CLA-276/296).
```

### 4.3 Booster count rule

Given anchors A (already accepted) and candidate boosters B, sorted by `p_fresh` (BOOST tag first among ties, then lower drag):

```
budget_clean = Blaine's target ticket hit probability, or default ∏ p_fresh(anchors) × 0.75
for b in B:
    if same game / unit already used: continue            # independence (CLA-305, 451)
    if e(b) = ln(p_fresh/ask)/ln(1/ask) < -0.14: continue   # drag budget (CLA-357 ē rule, per leg)
    if ∏ p_fresh(A ∪ {b}) < budget_clean: break
    A.add(b)
expected_misses = Σ (1 - p_fresh)   # report this, not Σ(1 - ask)
```

The count is whatever the fresh product allows. The same rule with `k_mid_sel` or `s_p_sel` is what the replay calls **S**, and it overfills (§3.2, NBA K = 8: 0.53 realised vs 0.36 expected misses).

### 4.4 Timing protocol (Pacific time)

| When | Action |
|---|---|
| Morning to T−6 h | Build the pool (`prewarm_pool.py`, cached sharp allowed). Record `k_mid_sel` and `s_p_sel`. **No placement**: 27% of legs filled this early later drift 3c or more against (§3.4) |
| NHL ~2:30 PM, NBA ~T−90 to T−30 min (official injury windows) | Refresh sharp (≤ 20 min), requote Kalshi, run G1–G5, compute the count |
| T−30 min to start | Place. One requote ≤ 60 s before submit. If a G2 freeze is active, wait up to 20 min, then requote. Otherwise drop the leg and switch to the next independent booster |
| Live | Additions only through G4. Count at the mid |
| After settlement | Post-mortem tags (§6) |

Dabble: exactly 16 legs. Run the same G1–G3 on each Dabble leg against its Kalshi or sharp mirror. Replace any dropped leg with the next-best fresh leg from another game, so the slip always holds 16. On NHL slates finalise after the 2:30 PM goalie and injury reports. Blaine places Dabble slips himself.

### 4.5 Prototype

`CLA-636_scripts/cla636_booster_live_gate.py` (stdlib, unexecuted) implements:
- `p_fresh`, `gate_leg` (G0–G5, returns a decision and reasons);
- `count_boosters` (§4.3), `dabble_fill16`;
- `shadow_row` (§6 schema) and `--selftest` (fixtures for every gate branch).

It reads pool JSON rows and never calls Kalshi or the Odds API. Requote and refresh results are passed in as data.

---

## 5. Impact by objective

| Objective | What this changes | Evidence strength |
|---|---|---|
| **Protected star floors** (`*PROT` YES) | Count at `k_mid_now`, floor 96c at the requoted mid. Star-out news re-scores teammates only after the 20-min freeze. Prop sharp age ≤ 30 min, not 720 | NBA prop YES drift passes through (−0.5 vs last mid). PROT under 96c fails (CLA-276/296) |
| **Right-tail breakouts** | Not a booster class. G3's BOOST tag (sharp up, Kalshi lagging) is the only live/sharp hook. Shadow | None measured here |
| **Independent extreme tail-total / spread boosters** | G1 consensus-age gate (fail closed), G3 steam drop when Kalshi lags, refresh re-rank. NHL S619-1 (DK up > 0.10 goals → avoid NO Over 8.5/9.5) feeds G3 | Synthetic: strong pass-through (A2 −4.6 to −8.0 pp vs stale). Real legs: directional, n ≤ 51 per cell |
| **Dabble 16-leg accuracy** | Fresh-probability ranking; NCAAB spread NO drift is a veto; always refill to 16 | MLB K = 12: +4.3 pp clean, −0.064 misses (t 2.4). K = 16 not measurable |
| **Combo multiplier efficiency** | Drag per leg computed at `p_fresh`. Stale asks after steam are dropped, not "cheap". BOOST legs do not add count beyond the fresh budget | Ask understates misses by 0.40 per ticket; mid closes 74% |
| **Pre-bet audit** | The snapshot must include `s_p_sel`, `s_p_now`, `s_age_min`, `k_mid_sel`, `k_mid_now`, `k_quote_age_s`, `news_flag`, `tape_age_s`, gate decisions | Required for any later forward test |
| **Post-mortem** | Tag every miss (§6). POST_DN legs are the commonest steam footprint (105 of 168 tickets) | §3.4 |

---

## 6. Shadow output schema: `cla636.booster_live.v1`

One JSON line per candidate booster per placement attempt, written to `research/claude_architect/reports/CLA-636_scripts/shadow/` (proposal; nothing is wired):

```json
{
  "schema": "cla636.booster_live.v1",
  "slate_date": "2026-12-29", "wave": "D29a", "ticket_ref": null,
  "ticker": "KXNHLTOTAL-26DEC29XXXYYY-10", "side": "no", "sport": "nhl",
  "cls": "tail_total_no", "game_unit": "26DEC29XXXYYY|margin_or_total",
  "is_prot": false, "live": false,
  "t_sel": 1798550000, "t_place": 1798570000, "lead_h": 1.6,
  "k_mid_sel": 0.915, "k_mid_now": 0.905, "k_ask_now": 0.92, "k_width_now": 0.02, "k_quote_age_s": 40,
  "s_p_open": 0.93, "s_p_sel": 0.925, "s_p_now": 0.90, "s_age_min": 12, "s_source": "pinnacle_alt",
  "d_sharp": -0.025, "d_open": -0.03, "d_kal": -0.01, "lag_gap": -0.015,
  "news_flag": 0, "news_age_min": null, "cons_total_age_min": 14,
  "tape_age_s": null, "tape_mm": null, "period": null, "need": null,
  "p_fresh": 0.90, "p_stale": 0.925, "e_drag": -0.07,
  "gates": {"G0": "pass", "G1": "pass", "G2": "pass", "G3": "keep_followed", "G4": "na", "G5": "pass"},
  "decision": "KEEP", "reasons": ["d_sharp<=-0.02 but kalshi followed"],
  "count_rank": 3, "ticket_count_after": 7, "expected_misses_fresh": 0.62, "expected_misses_stale": 0.48,
  "outcome": null, "post": {"k_mid_last_pregame": null, "post_drift": null, "tag": null}
}
```

Post-mortem `post.tag` values, assigned after settlement in this order:
1. `STEAM_IGNORED`: `d_sharp ≤ −0.02` at placement, but the leg was placed.
2. `STEAM_AFTER`: `post_drift = k_mid_last_pregame − k_ask_fill ≤ −0.03`.
3. `NEWS`: `news_flag` set within 60 min of the start.
4. `LIVE_STATE`: an in-play fill, or tape age > 60 s.
5. `VARIANCE`: none of the above.

---

## 7. Promotion criteria and multiple testing

Promotion needs Blaine's explicit approval after he has seen the forward results. Every item below is required:

1. **Forward shadow:** at least 30 core-5 Kalshi slates (NBA, NHL, NFL, NCAAF; MLB from 2027) after the holdout is opened by Blaine. The paired per-ticket miss difference between F (fresh count) and S (selection-time count) on the same candidate pools must reach **t ≥ 3.0**, clustered by slate.
2. Both forward halves have the same sign. Brier of `p_fresh` is below Brier of `p_stale` in each sport with at least 300 legs.
3. The fresh count budget is calibrated: |realised − Σ(1 − p_fresh)| ≤ 0.10 misses per ticket at K ≥ 8.
4. Guardrails: G1 drops ≤ 15% of boosters per slate, so it does not empty tickets. Removing all NCAAB rows does not flip the sign (CLA-486 trap).
5. Single contracts first: paper-test `p_fresh` against `p_stale` on single legs before any ticket-level use.

**Ledger.** About 290 cells across 9 programs (P1–P9). None is promoted. The entry is in `CLA-636_scripts/ledger_entry_cla636.json`. The largest in-sample t is 2.6, below the bar even before correcting for the number of cells.

---

## 8. Maya (red-team) review

1. **The synthetic legs are not Kalshi legs.** They are thresholds set from the walk-forward residual quantiles of the open, so they measure sharp-line pass-through, not Kalshi pricing. Real-leg checks (§3.4, §3.5) agree in direction but are underpowered.
2. **`p1` is the close.** "Refresh" in the replay means refreshing at the close. A real placement 30–90 min before the start sees most but not all of the move. CLA-113 (ESPN NBA/NCAAB "close" within 1 pt of the line about 5 min before tip in 98% of games) bounds that gap but does not remove it. Expect the forward gain to be smaller.
3. **MLB dominates the significant cells** and has no forward games until 2027. MLB "steam" here is a six-book quorum on totals and moneylines, not a single sharp book.
4. **Selection on maximum fresh p fails in NCAAB** (§3.2). The 0.97 cap is a patch fitted in-sample. It needs its own forward check.
5. **Post-fill drift is not available at placement.** It is used only for timing policy and audit tags. The timing table (§3.4) mixes ticket types: early tickets were mostly NBA prop waves. Lead time is not randomised.
6. **One stream stopped in P6:** 17 of 5,078 rows were lost to a "PT"-format timestamp. That is under 0.4% of rows, and the summaries are unaffected at the stated precision.
7. **The normal and Poisson team-level probabilities** in §3.5 are deliberately crude (fixed SD, no overdispersion). They sort legs by move direction only.
8. **In-game sample:** 24–28 games over six days. The two weak period cells are among about 40 in-game cells tested, so expect one or two at |z| ≈ 1.4 by chance.

---

## 9. Sora (open exploration): three contrarian hypotheses

Queued for `research/dreamer/CONTRARIAN_BACKLOG.md` by whoever holds write access (this worker writes only its report):

1. **Steam as a hazard clock (survival model).** Model the time to the first ≥ 2 pp sharp move per booster as a hazard that depends on lead time, sport and injury-window proximity. Choose each leg's placement time to minimise the expected stale share, given that 27% of 6 h+ fills drift later. Test: fit on Oct–Nov ticket-legs, score Dec.
2. **Kalshi under-reaction as an option on the mirror side (NCAAB, Dabble).** NCAAB spread NO legs whose Kalshi mid fell ≥ 2c ran 7.5 pp under the last mid. The inverse is that the YES side of those markets is under-priced after down-drift. Test it on the tracker as single contracts. It stays research-only because NCAAB is off Kalshi tickets.
3. **Maker-side signal (RFQ microstructure).** When the best maker (GB-145: 3bfc7aa4) stops quoting a ticket after a booster is added, treat that as an informed steam signal. Test whether legs that make it drop out miss more than their mid. Testing needs RFQ logs, and research workers may not create RFQs (GB-145 control), so this waits for data Grok or Blaine already collect.

---

## Appendix A: programs not printed in the scripts README

**P2b** (`jq -s -r '<P2b>' S/CLA-113_scripts/steam_legs.jsonl`):

```
def r3: (. * 1000 | round) / 1000; def pick($L; $pol): if $pol == "S" then ($L|max_by(.p0)|{p:.p0, hit, p1}) elif $pol == "F" then ($L|map(select(.p1 >= 0.85 and .p1 < 0.99))|if length == 0 then null else (max_by(.p1)|{p:.p1, hit, p1}) end) else ($L|map(select((.p1 - .p0) > (0 - 0.02)))|if length == 0 then null else (max_by(.p0)|{p:.p0, hit, p1}) end) end; map(select(.sp == "mlb" and .fam != "ML_FAV" and .p0 >= 0.85 and .p0 < 0.99)) | [group_by(.d)[] | .[0].d as $d | (group_by(.g)) as $G | (12,15) as $K | {d:$d, K:$K, r: ([("S","F","V") as $pol | ([$G[] | pick(.; $pol)] | map(select(. != null)) | sort_by(0 - .p) | .[0:$K]) as $T | select(($T|length) == $K) | {pol:$pol, miss:($T|map(1 - .hit)|add), pm:($T|map(1 - .p)|add), clean:(if ($T|map(.hit)|min) == 1 then 1 else 0 end)}])} | select((.r|length) == 3)] | group_by(.K)[] | length as $n | .[0].K as $K | (map((.r[1].miss - .r[0].miss))) as $x | ($x|add/$n) as $m | ["mlb", $K, $n, "S_clean", (map(.r[0].clean)|add/$n|r3), "S_miss", (map(.r[0].miss)|add/$n|r3), "S_pred", (map(.r[0].pm)|add/$n|r3), "F_clean", (map(.r[1].clean)|add/$n|r3), "F_miss", (map(.r[1].miss)|add/$n|r3), "F_pred", (map(.r[1].pm)|add/$n|r3), "V_clean", (map(.r[2].clean)|add/$n|r3), "V_miss", (map(.r[2].miss)|add/$n|r3), "dF", ($m|r3), "se", ((($x|map((. - $m)*(. - $m))|add)/($n*($n - 1)))|sqrt|r3)] | @tsv
```

**P8 build** (`cat S/CLA-619_scripts/esp619.jsonl S/CLA-305_scripts/ticket_legs_rung.jsonl | jq -n -c '<P8>' > S/CLA-636_scripts/f_nhl_booster_dk.jsonl`):

```
def imp: tonumber as $o | if $o < 0 then ((0 - $o)/((0 - $o) + 100)) else (100/($o + 100)) end; def pgt($mu; $L): ($L|floor) as $k | (reduce range(0; $k + 1) as $i ({s:0, t:((0 - $mu)|exp)}; .s += .t | .t = (.t * $mu / ($i + 1)))) | 1 - .s; def solve($L; $q): reduce range(0; 40) as $i ([1, 12]; ((.[0] + .[1])/2) as $m | if pgt($m; $L) < $q then [$m, .[1]] else [.[0], $m] end) | (.[0] + .[1])/2; def nv($o; $u): ($o|imp) as $a | ($u|imp) as $b | $a/($a + $b); def mu($ov; $un): if $ov == null or $un == null or $ov.odds == null or $un.odds == null then null else ($ov.line | ltrimstr("o") | tonumber) as $L | solve($L; nv($ov.odds; $un.odds)) end; reduce inputs as $r ({G:{}, L:[]}; if ($r|has("eid")) then (((($r.utc | sub("Z"; ":00Z") | fromdateiso8601) - 28800) | strftime("%y%b%d") | ascii_upcase) + $r.a + $r.h) as $key | .G[$key] = {hg:$r.hg, ag:$r.ag, home:$r.h, away:$r.a, muo:mu($r.too; $r.tuo), muc:mu($r.toc; $r.tuc), pho:(if $r.mlo != null and $r.mlao != null then nv($r.mlo; $r.mlao) else null end), phc:(if $r.mlc != null and $r.mlac != null then nv($r.mlc; $r.mlac) else null end), utc:$r.utc} elif ($r.sp == "nhl" and ($r.m|test("^KXNHL(TOTAL|SPREAD|TEAMTOTAL|GAME)-"))) then .L += [$r] else . end) | .G as $G | .L[] | (.m|split("-")) as $p | select($G[$p[1]] != null) | {tk, ld, m, s, ask: .a, y, th, ser: ($p[0]|ltrimstr("KXNHL")), tm: ($p[2] | sub("[0-9]+"; "")), g: $p[1]} + $G[$p[1]]
```

Trap: a first version used `a:` for the away team and overwrote the leg's ask field `a`. The game fields are now `home` and `away`.

**P8s summary** (`jq -s -r '<P8s>' S/CLA-636_scripts/f_nhl_booster_dk.jsonl`):

```
def r4: (. * 10000 | round) / 10000; def pgt($mu; $L): ($L|floor) as $k | (reduce range(0; $k + 1) as $i ({s:0, t:((0 - $mu)|exp)}; .s += .t | .t = (.t * $mu / ($i + 1)))) | 1 - .s; def st: length as $n | if $n == 0 then [0] else (map(.y - .ask)|add/$n) as $r0 | (group_by(.g) | map(map(.y - .ask - $r0)|add)) as $c | [$n, ($c|length), (map(.ask)|add/$n|r4), (map(.y)|add/$n|r4), ($r0|r4), ((($c|map(.*.)|add)|sqrt)/$n|r4), (map(.p0 // empty)|if length > 0 then add/length|r4 else null end), (map(.p1 // empty)|if length > 0 then add/length|r4 else null end)] end; def bk: if .dd == null then "NA" elif .dd <= (0 - 0.02) then "AG" elif .dd < 0.02 then "FL" else "UP" end; map(select(.y != null and .ask != null and .ld < "2026-12-27")) | group_by(.m + "|" + .s) | map(.[0]) | map(if .ser == "TOTAL" then ((pgt(.muo; .th - 0.5)) as $yo | (pgt(.muc; .th - 0.5)) as $yc | . + {p0: (if .s == "yes" then $yo else 1 - $yo end), p1: (if .s == "yes" then $yc else 1 - $yc end)} | . + {dd: (.p1 - .p0)}) elif .ser == "GAME" or .ser == "SPREAD" then ((if .tm == .home then (.phc - .pho) else (.pho - .phc) end) as $tmv | . + {dd: (if (.ser == "GAME" and .s == "yes") or (.ser == "SPREAD" and .s == "yes") then $tmv else (0 - $tmv) end)}) else . + {dd: null} end) | map(select(.ask >= 0.80 and .ask < 0.99)) as $U | (["ALL"] + ($U|st) | @tsv), ($U|group_by(.ser)[] | .[0].ser as $s | (["S_" + $s] + st | @tsv), (group_by(bk)[] | (["S_" + $s + "_" + (.[0]|bk)] + st) | @tsv)), (["TOTAL_NO_mu_up_gt0.10"] + ($U|map(select(.ser == "TOTAL" and .s == "no" and (.muc - .muo) > 0.10))|st) | @tsv), (["TOTAL_NO_mu_dn_lt-0.10"] + ($U|map(select(.ser == "TOTAL" and .s == "no" and (.muc - .muo) < (0 - 0.10)))|st) | @tsv), (["TOTAL_NO_mu_flat"] + ($U|map(select(.ser == "TOTAL" and .s == "no" and ((.muc - .muo)|fabs) <= 0.10))|st) | @tsv), (["pooled_AG"] + ($U|map(select(bk == "AG"))|st) | @tsv), (["pooled_notAG"] + ($U|map(select(bk != "AG" and bk != "NA"))|st) | @tsv)
```

**P9b build** (`cat S/CLA-636_scripts/nba_teams.jsonl S/CLA-113_scripts/games_nba.jsonl S/CLA-305_scripts/ticket_legs_rung.jsonl | jq -n -c '<P9b>' > S/CLA-636_scripts/f_nba_booster_dk.jsonl`):

```
def al: {"NO":"NOP","NY":"NYK","SA":"SAS","GS":"GSW","UTAH":"UTA","WSH":"WAS"} as $M | ($M[.] // .); reduce inputs as $r ({T:{}, G:{}, L:[]}; if ($r|has("dt")) then .T[$r.g] = $r elif ($r|has("fk")) then .G[$r.g] = $r elif ($r.sp == "nba" and ($r.m|test("^KXNBA(TOTAL|SPREAD|TEAMTOTAL)-"))) then .L += [$r] else . end) | .T as $T | (reduce (.G[]) as $g ({}; if $T[$g.g] != null then ($T[$g.g]) as $t | (((($t.dt | sub("Z"; ":00Z") | fromdateiso8601) - 28800) | strftime("%y%b%d") | ascii_upcase) + ($t.t.away|al) + ($t.t.home|al)) as $k | .[$k] = ($g + {home: ($t.t.home|al), away: ($t.t.away|al)}) else . end)) as $K | .L[] | (.m|split("-")) as $p | select($K[$p[1]] != null) | {tk, ld, m, s, ask: .a, y, th, ser: ($p[0]|ltrimstr("KXNBA")), tm: ($p[2] | sub("[0-9]+"; "")), g: $p[1]} + ($K[$p[1]] | {to, tc, so, sc, hm, ft, home, away})
```

**P9s summary** (`jq -s -r '<P9s>' S/CLA-636_scripts/f_nba_booster_dk.jsonl`):

```
def r4: (. * 10000 | round) / 10000; def erf($x): ($x | if . < 0 then 0 - . else . end) as $a | (1 / (1 + 0.3275911 * $a)) as $t | (1 - ((((1.061405429 * $t - 1.453152027) * $t + 1.421413741) * $t - 0.284496736) * $t + 0.254829592) * $t * ((0 - $a * $a) | exp)) as $y | if $x < 0 then 0 - $y else $y end; def Phi($z): 0.5 * (1 + erf($z / 1.4142135623730951)); def st: length as $n | if $n == 0 then [0] else (map(.y - .ask)|add/$n) as $r0 | (map(.y - .p1)|add/$n) as $r1 | (group_by(.g) | map({a:(map(.y - .ask - $r0)|add), b:(map(.y - .p1 - $r1)|add)})) as $c | [$n, ($c|length), (map(.ask)|add/$n|r4), (map(.y)|add/$n|r4), ($r0|r4), ((($c|map(.a*.a)|add)|sqrt)/$n|r4), (map(.p0)|add/$n|r4), (map(.p1)|add/$n|r4), ($r1|r4), ((($c|map(.b*.b)|add)|sqrt)/$n|r4)] end; def bk: if .dd <= (0 - 0.02) then "AG" elif .dd < 0.02 then "FL" else "UP" end; map(select(.y != null and .ask != null and .ld < "2026-12-27" and .to != null and .tc != null and .so != null and .sc != null and (.ser == "TOTAL" or .ser == "SPREAD"))) | group_by(.m + "|" + .s) | map(.[0]) | map(if .ser == "TOTAL" then (1 - Phi((.th - 0.5 - .to)/17.31)) as $yo | (1 - Phi((.th - 0.5 - .tc)/17.31)) as $yc | . + {p0: (if .s == "yes" then $yo else 1 - $yo end), p1: (if .s == "yes" then $yc else 1 - $yc end)} else (if .tm == .home then (0 - .so) else .so end) as $eo | (if .tm == .home then (0 - .sc) else .sc end) as $ec | (1 - Phi((.th - 0.5 - $eo)/14.10)) as $yo | (1 - Phi((.th - 0.5 - $ec)/14.10)) as $yc | . + {p0: (if .s == "yes" then $yo else 1 - $yo end), p1: (if .s == "yes" then $yc else 1 - $yc end)} end | . + {dd: (.p1 - .p0)}) | map(select(.ask >= 0.80 and .ask < 0.99)) as $U | (["ALL"] + ($U|st) | @tsv), ($U|group_by(bk)[] | (["ALL_" + (.[0]|bk)] + st) | @tsv), ($U|group_by(.ser + "_" + .s)[] | (.[0].ser + "_" + .[0].s) as $c | (["C_" + $c] + st | @tsv), (group_by(bk)[] | (["C_" + $c + "_" + (.[0]|bk)] + st) | @tsv)), (["AG_minus_FL_hit"] + [(($U|map(select(bk == "AG"))|map(.y - .ask)|add/length) - ($U|map(select(bk == "FL"))|map(.y - .ask)|add/length))|r4] | @tsv)
```

The NBA residual SDs came from `jq -s -c 'map(select(.tc != null and .ft != null and .sc != null and .hm != null and .to != null and .so != null)) | length as $n | {n: $n, sd_t: (map((.ft - .tc) * (.ft - .tc))|add/$n|sqrt), sd_m: (map((.hm + .sc) * (.hm + .sc))|add/$n|sqrt)}' S/CLA-113_scripts/games_nba.jsonl`, which gives n 341, sd_t 17.31 and sd_m 14.10.
