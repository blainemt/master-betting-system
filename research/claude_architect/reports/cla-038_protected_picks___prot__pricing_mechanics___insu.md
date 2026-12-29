# CLA-038 — Protected Picks (*PROT) Pricing Mechanics & Insurance-Value Decomposition

**Author:** Claude Architect (Worker 6) · **Date:** Sat Dec 26 2026 (PT) · **Status:** research/spec only. No DB opened, no production code edited, no orders or RFQs sent, no git push.

---

## 0. Bottom line

1. **What *PROT actually insures is narrow.** The captured rule text pays the pre-tip fair price only when a player **enters in the first half and never enters after halftime, and has not already cleared the line**. It does not cover blowout benching, foul trouble, minutes limits, or any injury after the player has appeared in the second half. Pre-game DNP / late scratch is already voided to fair price on the standard (STD) market, so *PROT adds nothing there.
2. **On screen asks, *PROT YES is expensive.** In 232 matched pre-tip YES pairs at 80–97c (Dec 2 2026), the *PROT ask sat **+3.19c above STD in NBA (n=214)** and **+1.67c in NFL (n=18)**. 97% of NBA pairs had a positive premium.
3. **Most of that premium is spread, not insurance pricing.** *PROT books are ~6x wider (17.4c vs 3.0c mean spread), and the *PROT **NO** ask is also higher than STD NO (+4.1c, n=295) when theory says it should be lower.
4. **Fair insurance value is about 0.5c per NBA leg and 0.8–1.9c per NFL leg**, using prior void probabilities (not measured in this repo — see §4). On screen asks every NBA cell is net negative (−1.5c to −3.9c per leg). The only cells that look fair-to-underpriced are **NFL rushing yards (RB) and NFL receptions 90–94c**, on tiny samples (n=2 each).
5. **The decision that matters is unmeasured.** Parlays fill by RFQ, not at screen asks, and the repo holds **no paired *PROT-vs-STD RFQ quote**. If the RFQ maker passes through the screen premium, an all-*PROT 32-leg NBA ticket pays about **32% of the STD multiple** for a ~+21% protection benefit (EV ratio ≈ 0.39). If the maker prices protection actuarially, the ticket is roughly EV-neutral (≈ 0.99). §8 is a copy-ready spec to measure this with twin quotes.
6. **Standing rule is honoured.** §7 routes every YES leg to *PROT when available. Trap cells are handled by **replacing the leg**, never by switching protection off.

---

## 1. Evidence used

| Source (derived JSON/markdown only) | What it gave | Size |
|---|---|---|
| `research/kalshi_scout/high_prob_legs_dec02.json` (public-API scan, Dec 2 2026 4:09 PM PT, asks 0.80–0.97, pre-tip) | Paired *PROT vs STD quotes, NBA + NFL | 2,155 player-prop legs → **597 matched pairs** (232 YES, 365 NO) |
| `research/live_snipe/dec16_nostlblk/markets_raw.json` (raw market JSON, Dec 16 2026 ~5 AM PT) | Verbatim `rules_secondary` for *PROT and STD; 112 KXNBASTOCK / KXNBASTOCKPROT pairs | 88 pairs with usable two-sided books |
| `research/strategy_lab/exp73_cache/markets_KXNBAPTSPROT-…-15.json` | Verbatim *PROT rule on a points market (finalized) | 1 market |
| `research/calibration/2026-12-26.md`, `research/availability/2026-12-25.md` | Dec 25 *PROT leg outcomes and injury statuses | narrative |
| `scripts/place_combo.py` (BP-85), `research/live_snipe/preplacement_gate.py` | Current routing and gating of *PROT YES legs | code read |
| `research/strategy_lab/EXPERIMENT_LOG.md` line 1799 | Confirms paired quotes were "not in our logs" before this report | — |

**Not available:** `CLA-037_protected_star_floor_booster_engine.md` does not exist yet (only its helper scripts). No paired RFQ quotes exist anywhere under `research/`. Python execution was denied in this session, so all numbers come from `jq`/`grep` over the files above; the query is in Appendix A. The file `CLA-038_scripts/q00_find_prot.py` was written but **never run**.

---

## 2. Contract mechanics (verbatim rules)

**Standard prop** (`KXNBASTL`, `KXNBABLK`, `KXNBASTOCK`, Dec 16 capture):

> "If a player is inactive, or active but never takes the court, the market settles to a fair price. Once a player enters the game the market settles based on the player's [stat] recorded."

**Protected prop** (`KXNBAPTSPROT` Nov 10; `KXNBASTOCKPROT` Dec 16 — same template):

> "This Contract is designated as protected. If the individual player enters the game during the first half of the game but does not enter the game after the conclusion of the first half, including any overtime period, this Contract resolves to the fair price prior to the opening tip of the game unless the player records the required number of [stat], in which case this Contract settles based on actual statistics. If the player enters the game after the conclusion of the first half, this Contract settles based on actual statistics, regardless of first-half participation. Injury, an injury designation, or being ruled out is not required for protection."

### 2.1 Settlement matrix

| Scenario | STD YES | *PROT YES | Incremental protection |
|---|---|---|---|
| Inactive / DNP / late scratch (never takes the court) | fair price | fair price (see caveat) | **none** |
| Plays 1H only, line **not** reached (injury, ejection, illness, coach's decision) | **0** | **pre-tip fair price F** | **yes — the only covered event** |
| Plays 1H only, line already reached | 1 | 1 | none |
| Any 2H or OT appearance, then exits (injury at 3Q 11:30, foul-out) | stats | stats | **none** |
| Blowout benching, minutes restriction, foul trouble with any 2H appearance | stats | stats | **none** |
| Sits 1H, enters in 2H | stats | stats | none |
| Game cancelled / not started within 48h | fair price | fair price | none |

**Caveats to verify:**
- The captured *PROT text does not repeat the "inactive / never takes the court" clause. The Dec 25 Hachimura *PROT leg showed market status `inactive` exactly like its STD sibling, which is consistent with identical DNP handling, but the fair-price settlement itself was not captured.
- **NFL *PROT rule text was not captured** in the files read. This report assumes the same first-half template. Confirm from one `KXNFLRECPROT` market's `rules_secondary` before relying on NFL numbers.
- **Combo settlement.** Working assumption (repo note "SCH-P15: DNP settles at fair price"): a combo leg resolved at fair price F scales the combo payout by F. Not verified from a settled combo in this session.

### 2.2 What Dec 25 shows about the uncovered risks

Every *PROT miss cited in `research/calibration/2026-12-26.md` was a second-half-participation loss, where protection cannot trigger:

| Leg (*PROT YES) | Result | Why protection did not apply |
|---|---|---|
| Giannis Antetokounmpo 8+ reb | 7 reb, 28 min, −35 blowout | played after halftime |
| Klay Thompson 10+ PRA, 2+ 3PT | 6 PRA, 0 3PT, 19 min, −27 blowout | played after halftime |
| Davion Mitchell 4+ ast | 2 ast, 20 min, −25 blowout | played after halftime |
| Paul George 10+ pts | 6 pts, 25 min blowout | played after halftime |
| Curry 30+ PRA, Hartenstein 20+ PRA, J. Brown 25+ PRA | missed by 1–7 | ordinary stat miss |

Zero first-half-only triggers appear among the cited Dec 25 *PROT misses. Blowout and role risk — the dominant loss cause that night — is uninsured.

---

## 3. Observed *PROT premium

Premium π = *PROT YES ask − STD YES ask, same player, line, game, timestamp (±1s fetch).

### 3.1 Headline (Dec 2 2026, 80–97c, pre-tip)

| Sport | Side | Pairs | Mean ask diff | Mean bid diff | π > 0 | π = 0 | π < 0 |
|---|---|---|---|---|---|---|---|
| NBA | YES | 214 | **+3.19c** | −11.13c | 208 | 2 | 4 |
| NBA | NO | 295 | +4.11c | −3.67c | 253 | 26 | 16 |
| NFL | YES | 18 | **+1.67c** | −8.33c | 17 | 1 | 0 |
| NFL | NO | 70 | +4.31c | −0.91c | 57 | 13 | 0 |

NBA YES histogram (cents:count): −4:1, −2:1, −1:2, 0:2, 1:17, 2:37, **3:82**, 4:33, 5:18, 6:18, 7:1, 8:1, 9:1. Median and mode are 3c.

**Book quality (NBA YES pairs):** mean spread STD 3.04c vs *PROT 17.36c; mean ask size STD 898 vs *PROT 557 contracts. Only 6 of 214 pairs had both books ≤3c wide (mean π = 2.17c). Premium by time to tip: ≤60 min 3.36c (n=160); 60–240 min 2.70c (n=54). NFL YES pairs were ~25 hours from kickoff.

### 3.2 Reading the premium

Theory (§5) says a protected YES is worth more and a protected NO is worth **less** than standard. The data show **both** *PROT asks are higher. So the screen premium is mainly a liquidity/inventory spread on a thinner book, with an insurance component of unknown size inside it. Two consequences:

- Screen ask-to-ask π is an **upper bound** on what an informed RFQ maker needs to charge.
- *PROT bids are far worse (−11c NBA YES). Any exit or mark-to-market through the *PROT order book is costly.

### 3.3 Lower-price cross-check (Dec 16 2026, steals+blocks, 10–83c)

88 clean `KXNBASTOCK`/`KXNBASTOCKPROT` pairs (24 excluded for placeholder books: TOR, WAS, GSW, IND games and W. Carter). Tallied by hand from the extracted quotes.

| STD ask band | n | Mean π | π as % of price |
|---|---|---|---|
| 60–83c | 14 | +2.00c | ~2.9% |
| 40–59c | 26 | +1.65c | ~3.4% |
| 20–39c | 35 | +1.20c | ~4.3% |
| <20c | 13 | +0.92c | ~6.3% |
| **All** | **88** | **+1.42c** | — |

Distribution: −1c:2, 0:18, +1:33, +2:18, +3:11, +4:5, +5:1. Here *PROT bids roughly equal STD bids, so the maker lifts the ask only. Premium rises with price in cents, consistent with π ∝ F (§5), but its level (~3% of price) is several times the plausible void rate.

---

## 4. Void probability (priors — not measured here)

Define for a leg:
- `q_exit` = P(player enters in 1H and never enters after halftime)
- `r` = P(line already reached | such an exit)
- `q_eff = q_exit × (1 − r)` = probability the protection actually pays

**No file read in this session contains a measured `q_exit`.** The values below are judgment priors with wide ranges, to be replaced by the measurement in §8.3. They drive every "net value" figure in §6, so treat those as conditional on these priors.

| Sport / role | `q_exit` prior (range) | `r` at 80–84 / 85–89 / 90–94 / 95–98c | Notes |
|---|---|---|---|
| NBA scorer, points | 0.7% (0.4–1.2%) | 10 / 15 / 20 / 30% | in-game injury, ejection |
| NBA big, rebounds | 0.8% (0.4–1.4%) | 15 / 20 / 25 / 30% | slightly higher contact/ejection |
| NBA guard, assists | 0.7% (0.4–1.2%) | 15 / 20 / 25 / 30% | |
| NBA PRA | 0.7% (0.4–1.2%) | 10 / 15 / 20 / 25% | |
| NBA threes (1+/2+ lines) | 0.7% (0.4–1.2%) | 30–45% | low lines often cleared in 1H |
| NFL RB, rush yards | 2.5% (1.5–4.0%) | 10 / 15 / 20 / 25% | highest contact exposure |
| NFL WR/TE, rec / rec yards | 1.8% (1.0–3.0%) | 10 / 15 / 25 / 30% | |
| NFL QB, pass yards / TDs | 1.0% (0.5–2.0%) | 10 / 10 / 15 / 20% | |
| NHL | — | — | **no *PROT series listed** in any capture (Dec 2 scan, Dec 26 tracker) |

Modifiers (direction only, magnitudes unmeasured): Questionable/Probable or first game back raises `q_exit`; fringe-rotation players can be benched for the whole second half by coach's decision, which also triggers protection; high-foul bigs rarely foul out before halftime.

---

## 5. Formulas

Let `p` = P(STD YES), `F` = pre-tip fair price of the *PROT contract, `a_s`, `a_p` = STD and *PROT YES asks.

**Fair *PROT price.** The trigger event is a subset of STD-NO outcomes, so

```
P_prot = p + q_eff · F,   and with F ≈ P_prot:   P_prot = p / (1 − q_eff)
fair premium  π* = P_prot − p = p · q_eff / (1 − q_eff)  ≈  q_eff · F
```

**Insurance value per leg** (brief's definition: P(void event) × payout preserved):

```
V = q_eff · F                      (dollars per $1 contract)
net value of protection = V − π,   π = a_p − a_s
break-even void probability  q_BE = π / F
```

**Synthetic check.** Long *PROT YES + long STD NO pays 1 normally and 1 + F on a trigger, so its fair cost is 1 + q_eff·F. Hence `a_p + a_no_std − 1` is a model-free upper bound on V the market is charging.

**Protected NO (for completeness).** STD NO is worth 1 − p; *PROT NO is worth (1 − p) − q_eff·F, so *PROT NO should be cheaper. Never route NO legs to *PROT (already the BP-85 behaviour).

**Parlay.** For a ticket with legs i, replacing STD by *PROT changes EV by the factor

```
ρ = Π_i (1 + q_eff,i · F_i / p_i) · (M_prot / M_std)
  ≈ (1 + Σ q_eff,i) · (M_prot / M_std)
```

where M is the quoted payout multiple. **Ticket-level break-even:** `M_prot / M_std ≥ Π_i 1 / (1 + q_eff,i)` (≈ `1 − Σ q_eff,i` when the sum is small). If the maker prices from leg asks, `M_prot / M_std ≈ Π a_s,i / a_p,i`.

**Model probability for a *PROT leg.** Use `cal_p_prot = cal_p_std / (1 − q_eff)` (about +0.5pp NBA, +1–2pp NFL at these prices). Judging *PROT legs on STD calibration cells (current BP-85 gate behaviour) is therefore slightly conservative, which is the safe direction.

---

## 6. Decomposition table

Premium: observed mean screen ask-to-ask, Dec 2 2026. `q_eff` and value: priors from §4. Value `V = q_eff × F` with F at the *PROT ask. **Net = V − π.** Cells with n < 5 are flagged ⚠ and should not drive decisions.

### 6.1 NBA

| Stat (role) | Band | n | π (c) | `q_eff` prior | V (c) | **Net (c)** | `q_BE` | Verdict |
|---|---|---|---|---|---|---|---|---|
| Points (scorer) | 80–84 | 24 | 2.21 | 0.63% | 0.53 | **−1.7** | 2.6% | overpriced |
| Points | 85–89 | 19 | 2.37 | 0.60% | 0.53 | **−1.8** | 2.6% | overpriced |
| Points | 90–94 | 9 | 2.00 | 0.56% | 0.53 | **−1.5** | 2.1% | overpriced (least bad) |
| Points | 95–97 | 1 ⚠ | 2.00 | 0.49% | 0.48 | −1.5 | 2.0% | insufficient data |
| Rebounds (big) | 80–84 | 29 | 3.48 | 0.68% | 0.58 | **−2.9** | 4.1% | trap |
| Rebounds | 85–89 | 30 | 3.43 | 0.64% | 0.58 | **−2.9** | 3.8% | trap |
| Rebounds | 90–94 | 29 | 3.62 | 0.60% | 0.57 | **−3.0** | 3.8% | trap |
| Rebounds | 95–97 | 2 ⚠ | 2.00 | 0.56% | 0.55 | −1.5 | 2.0% | insufficient data |
| Assists (guard) | 80–84 | 9 | 3.89 | 0.60% | 0.51 | **−3.4** | 4.5% | trap |
| Assists | 85–89 | 13 | 3.62 | 0.56% | 0.51 | **−3.1** | 4.0% | trap |
| Assists | 90–94 | 13 | 3.08 | 0.53% | 0.50 | **−2.6** | 3.2% | overpriced |
| Assists | 95–97 | 1 ⚠ | 2.00 | 0.49% | 0.48 | −1.5 | 2.0% | insufficient data |
| PRA | 80–84 | 19 | 4.42 | 0.63% | 0.54 | **−3.9** | 5.1% | **worst trap** |
| PRA | 85–89 | 10 | 3.10 | 0.60% | 0.54 | **−2.6** | 3.4% | overpriced |
| PRA | 90–94 | 3 ⚠ | 2.67 | 0.56% | 0.53 | −2.1 | 2.8% | insufficient data |
| Threes | all | 0 | — | ~0.4% | ~0.4 | — | — | **no matched YES pair in band** |
| Steals | 80–84 | 2 ⚠ | 0.50 | — | — | — | — | insufficient data |
| Blocks | 80–84 | 1 ⚠ | 4.00 | — | — | — | — | insufficient data |
| Steals+blocks | 60–83 | 14 | 2.00 | — | — | — | ~2.9% | Dec 16 capture, different band |

### 6.2 NFL (assumes same first-half rule — unverified)

| Stat (position) | Band | n | π (c) | `q_eff` prior | V (c) | **Net (c)** | `q_BE` | Verdict |
|---|---|---|---|---|---|---|---|---|
| Rush yards (RB) | 80–84 | 1 ⚠ | 1.00 | 2.25% | 1.87 | **+0.9** | 1.2% | possibly underpriced |
| Rush yards (RB) | 85–89 | 1 ⚠ | 1.00 | 2.13% | 1.87 | **+0.9** | 1.1% | possibly underpriced |
| Receptions (WR/TE) | 80–84 | 3 ⚠ | 1.67 | 1.62% | 1.36 | −0.3 | 2.0% | about fair |
| Receptions | 85–89 | 2 ⚠ | 1.50 | 1.53% | 1.35 | −0.2 | 1.7% | about fair |
| Receptions | 90–94 | 2 ⚠ | 1.00 | 1.35% | 1.26 | **+0.3** | 1.1% | possibly underpriced |
| Rec yards (WR/TE) | 80–84 | 3 ⚠ | 2.67 | 1.62% | 1.37 | −1.3 | 3.2% | overpriced |
| Rec yards | 85–89 | 3 ⚠ | 2.00 | 1.53% | 1.36 | −0.6 | 2.2% | mildly overpriced |
| Pass yards (QB) | 85–89 | 2 ⚠ | 1.50 | 0.90% | 0.80 | −0.7 | 1.7% | mildly overpriced |
| Pass TDs (QB) | 80–84 | 1 ⚠ | 1.00 | 0.90% | 0.75 | −0.3 | 1.2% | about fair |

### 6.3 NHL

No `KXNHL*PROT` series appears in the Dec 2 scan, the Dec 26 live tracker, or the forward ledgers. Shots/points rows cannot be filled; *PROT is not available, so NHL YES legs stay STD under §7 with an explicit log note.

### 6.4 Where *PROT is underpriced vs a trap

- **Underpriced / fair (tentative, n ≤ 3 per cell):** NFL RB rushing yards; NFL receptions at 90–94c; NFL pass TDs. All depend on the NFL rule matching the NBA template and on the §4 priors.
- **Least bad in NBA:** points at 90–94c (π 2.0c, needs `q_eff` ≥ 2.1%).
- **Traps on screen prices:** NBA PRA 80–84c (needs 5.1%), NBA assists 80–89c (4.0–4.5%), NBA rebounds all bands (3.8–4.1%). These need void rates 5–8x the prior to break even.
- **Structural trap in every cell:** buying *PROT because of blowout, minutes or foul risk. None of that is covered (§2.2).

**Robustness.** NBA verdicts hold across the whole prior range: even at the top of the range (`q_exit` 1.4%, r = 0) V is ≤ 1.4c against premiums of 2.0–4.4c. NFL verdicts do **not** survive the prior range and the sample sizes; they are hypotheses.

### 6.5 Ticket-level impact

32-leg NBA YES ticket, mean ask 88c, `q_eff` 0.6% per leg:

| Assumed RFQ premium per leg | M_prot / M_std | Protection benefit | **EV ratio ρ** |
|---|---|---|---|
| Screen pass-through, 3.2c | 0.32 | ×1.21 | **0.39** |
| Half pass-through, 1.6c | 0.56 | ×1.21 | 0.68 |
| Actuarial, 0.55c | 0.82 | ×1.21 | **0.99** |
| Zero | 1.00 | ×1.21 | 1.21 |

Break-even for this ticket: `M_prot / M_std ≥ 0.83`. One twin RFQ answers which row is real.

---

## 7. Leg-selection rule (always route YES to *PROT)

Compatible with BP-85 as shipped (`apply_protected_picks_default`, `PROTECTED_PICKS_YES_DEFAULT = True`). Spec only; no code changed.

```
for each candidate leg L on a Kalshi parlay ticket:
  R1  if L.side == NO:            keep STD. Never *PROT. (protected NO is worth less)
  R2  if L.side == YES and a *PROT twin exists and is active:
          route to the *PROT ticker. ALWAYS. No price-based override.
  R3  if L.side == YES and no *PROT twin exists (NHL, game lines, unlisted player/line):
          keep STD, tag prot_unavailable=true with reason, count it on the ticket.
  R4  same-contract dedupe: STD and *PROT of one player/line are one leg (existing hard rule).
  R5  probability: cal_p_prot = cal_p_std / (1 − q_eff_cell); gate on STD calibration cells (as today).
  R6  log π = a_prot − a_std and the STD twin quote for every routed leg (§8).

ranking / pool construction (before RFQ):
  S1  score each YES candidate with net_c = q_eff_cell · a_prot·100 − π_observed.
  S2  prefer candidates with higher net_c at equal model edge.
  S3  TRAP SCREEN: if π_observed ≥ 4c, or π_observed / a_prot ≥ 4.5%, or *PROT spread ≥ 25c,
      REPLACE THE LEG with another candidate. Do not un-protect it.
  S4  if replacement would leave the ticket short, keep the leg on *PROT and tag prot_trap_kept=true.

ticket level:
  T1  when RFQ budget allows, request the STD-twin quote at the same instant (log only, never fill).
  T2  record ratio = M_prot / M_std and breakeven = Π 1/(1 + q_eff_i). Tag ticket prot_fair = (ratio ≥ breakeven).
  T3  prot_fair == false is a logged warning for Blaine, not a block. The standing rule wins.
```

Thresholds in S3 come from the Dec 2 distribution (π ≥ 4c is the top third of NBA pairs, 72 of 214; 3c is the mode) and are provisional until §8 data exist. T1 sends an extra RFQ and therefore needs an RFQ-cleared owner and Blaine's sign-off; it is not something this report authorises.

---

## 8. Copy-ready logging spec

### 8.1 Paired screen quotes — `data/derived/prot_pairs/prot_pair_quotes.jsonl`

One row per (pair, snapshot). Public market GETs only. Capture every *PROT market with a STD twin at T−24h, T−4h, T−60m, T−15m, T−2m, and at each placement.

```json
{
  "schema": "prot_pair_quote.v1",
  "ts_utc": "2026-12-27T01:45:02Z",
  "snapshot_tag": "T-15m",
  "sport": "NBA",
  "game_key": "26DEC26BOSIND",
  "tip_utc": "2026-12-27T02:00:00Z",
  "minutes_to_tip": 15.0,
  "player": "Jayson Tatum",
  "player_id": "kalshi-uuid",
  "position": "F",
  "role": "starter",
  "injury_status": "available",
  "stat_family": "points",
  "line": 20,
  "base_series": "KXNBAPTS",
  "std_ticker": "KXNBAPTS-26DEC26BOSIND-BOSJTATUM0-20",
  "prot_ticker": "KXNBAPTSPROT-26DEC26BOSIND-BOSJTATUM0-20",
  "std":  {"yes_bid": 0.88, "yes_ask": 0.90, "no_bid": 0.10, "no_ask": 0.12, "yes_ask_size": 900, "last": 0.89, "volume": 1200, "status": "active"},
  "prot": {"yes_bid": 0.80, "yes_ask": 0.93, "no_bid": 0.07, "no_ask": 0.20, "yes_ask_size": 550, "last": 0.92, "volume": 40,   "status": "active"},
  "premium_ask_c": 3,
  "premium_mid_c": -2.5,
  "synthetic_cost": 1.05,
  "price_band": "90-94",
  "rules_hash_std": "sha256:…",
  "rules_hash_prot": "sha256:…",
  "fetch_skew_ms": 420
}
```

Rules: `fetch_skew_ms` ≤ 2000 or drop the row; `price_band` from `std.yes_ask`; store the full `rules_secondary` once per new hash in `prot_rules_text.jsonl`, so a rule change is detected; do **not** filter by ask band (the Dec 2 scan truncated at 0.80–0.97 and lost pairs at the edges).

### 8.2 Twin RFQ quotes — `data/derived/prot_pairs/prot_twin_rfq.jsonl`

```json
{
  "schema": "prot_twin_rfq.v1",
  "ts_utc": "…", "ticket_tag": "D27A_100", "n_legs": 32, "n_yes_prot": 21, "n_yes_std_unavailable": 4, "n_no": 7,
  "legs": [{"std_ticker": "…", "prot_ticker": "…", "side": "yes", "a_std": 0.90, "a_prot": 0.93, "q_eff_prior": 0.0056}],
  "rfq_prot": {"rfq_id": "…", "quote_multiple": 61.2, "quote_ts_utc": "…", "maker_tag": "…", "filled": true},
  "rfq_std":  {"rfq_id": "…", "quote_multiple": 74.5, "quote_ts_utc": "…", "maker_tag": "…", "filled": false},
  "ratio": 0.821, "breakeven_ratio": 0.889, "implied_premium_per_prot_leg_c": 0.87, "prot_fair": false,
  "quote_gap_ms": 900
}
```

`implied_premium_per_prot_leg_c = mean(a_prot) · (1 − ratio^(1/n_yes_prot)) · 100`. Require `quote_gap_ms` ≤ 5000. The STD twin is quote-only.

### 8.3 Void-event ledger — `data/derived/prot_pairs/prot_void_events.jsonl`

One row per settled *PROT leg and per player-game in the listing universe:

```json
{"schema": "prot_void.v1", "game_key": "…", "player_id": "…", "sport": "NBA", "position": "C", "injury_status_pre": "questionable",
 "entered_1h": true, "entered_2h_or_ot": false, "stat_at_last_exit": 3, "line": 6, "line_met_at_exit": false,
 "protection_triggered": true, "std_result": "no", "prot_settlement_value": 0.87, "pretip_last_std": 0.85, "pretip_last_prot": 0.88,
 "exit_reason": "injury|ejection|coach|illness|unknown", "source": "pbp+kalshi_settlement"}
```

Backfill `entered_1h` / `entered_2h_or_ot` from play-by-play substitution logs for the last two seasons to measure `q_exit` by sport × position × role × injury status, and `r` by stat × price band. This replaces every prior in §4.

### 8.4 Sample-size targets and acceptance tests

| Quantity | Target | Why |
|---|---|---|
| Screen pairs per sport × stat × band cell | ≥ 150 over ≥ 10 dates | ±0.25c on mean π at sd ≈ 1.5c |
| Twin RFQs | ≥ 40 tickets over ≥ 8 dates, across leg counts | separates pass-through from actuarial pricing |
| `q_exit` | ≥ 20,000 player-games per sport from play-by-play | ±0.12pp at 0.7% |
| Settled *PROT triggers with captured settlement value | ≥ 20 | confirms what "fair price prior to tip" resolves to |

Tests: (1) every pair row has both tickers resolving to the same player/line/game; (2) `rules_hash_prot` change raises an alert; (3) `premium_ask_c` recomputes from the stored quotes; (4) no row is written from a live DB.

---

## 9. Limitations

- **Two snapshots.** Premium evidence is one evening (Dec 2) plus one early-morning steals+blocks capture (Dec 16). Premiums may differ by date, time of day and maker.
- **Band truncation.** The Dec 2 file kept only asks in 0.80–0.97, so pairs where *PROT rose above 0.97 are missing; the 95–98c band is nearly empty (4 NBA pairs) and its premium is biased low.
- **Void probabilities are priors**, not measurements. NBA conclusions are robust to them; NFL conclusions are not.
- **Position** is proxied by stat family and role; no position field was joined.
- **Screen ≠ RFQ.** No twin RFQ exists; §6.5 is a scenario table, not a measurement.
- **NFL rule text, *PROT DNP clause, combo fair-price scaling** are unverified (§2.1).
- **Dec 16 table** was tallied by hand from extracted quotes, with a judgment call on which 24 placeholder books to exclude.
- 3PT has no matched YES pair in the band; NHL has no *PROT listing.

---

## 10. Recommended next steps

1. **Run one twin RFQ** on the next ticket (needs an RFQ-cleared owner and Blaine's go-ahead). It decides whether the standing rule costs ~1% or ~60% of ticket EV.
2. **Start the §8.1 pair logger** on public market GETs at the five pre-tip snapshots.
3. **Backfill §8.3 from play-by-play** to replace the §4 priors.
4. **Capture one NFL *PROT `rules_secondary`** and one fair-price-settled *PROT market to close the §2.1 caveats.
5. Until 1–3 land: keep *PROT on for all YES legs, apply the §7 trap screen by leg replacement, and do not count *PROT as protection against blowouts or minutes risk when sizing.

---

## Appendix A — reproduction query (read-only)

```bash
jq -r '
def mean: if length==0 then null else (add/length) end;
[.legs[] | select(.market_type=="player_prop")
 | {k: ((.ticker|sub("PROT-";"-")) + "|" + .side), side, prot: (.protected==true),
    ask, bid, ask_size, sport, base: (.series|sub("PROT$";"")), mtt: .minutes_to_tip}]
| group_by(.k) | map(select(length==2 and (.[0].prot != .[1].prot)))
| map({side: .[0].side, sport: .[0].sport, base: .[0].base,
       s: (map(select(.prot|not))[0]), p: (map(select(.prot))[0])})
| map(. + {d: ((.p.ask - .s.ask)*100|round)})
| group_by(.sport + "|" + .side)[]
| "\(.[0].sport)|\(.[0].side) n=\(length) mean_ask_diff_c=\(map(.d)|mean)"
' research/kalshi_scout/high_prob_legs_dec02.json
```

Dec 16 pairs: `grep -o` on `"ticker": "KXNBASTOCK(PROT)?-…"` through `yes_bid_dollars` in `research/live_snipe/dec16_nostlblk/markets_raw.json`, fields cut on `"`.
