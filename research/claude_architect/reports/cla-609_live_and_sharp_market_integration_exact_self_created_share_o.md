# CLA-609 — Live and Sharp-Market Integration: Exact Self-Created Share of All Shot Attempts (catalog NBA-08)

Claude Architect, Worker 2 · written 2026-12-28 (04:54–05:20 AM PT) · **research / spec / shadow prototype only**

No bets, no RFQs, no production edits, no daemon restarts, no commits. No SQLite database was opened. No outcome for a game on or after 2026-12-27 was opened; the newest graded outcome used is 2026-12-25. `python3` needed approval in this runner, so all analysis ran as inline `jq` over JSONL extracts. The Python prototype `cla609_live_gate.py` was **never executed**; the jq shadow stage is the reference.

---

## 0. Bottom line

1. **Creation tier does not change how Kalshi steam or DraftKings game-line moves pass through to points, assists or threes legs.** After any move the last Kalshi mid is calibrated in every tier (7,150 graded legs, 88 games, Dec 3–25). The rule stays the one CLA-113, CLA-114 and CLA-602 set: **re-quote after news or steam and use the new mid; never shift p by tier.**
2. **One new mechanism holds at z ≈ 4 in the box score.** When teammates who between them create **8+ self-created attempts per game** (`VSC_out ≥ 8`) are ruled Out, the remaining **high- and mid-creation** players score **+4.1 ± 0.9 and +4.3 ± 1.0 points** over their 20-game mean, with +2.7 to +3.1 more FGA. **Low-creation** teammates gain **+0.1 ± 0.6** points despite +1.4 minutes. This replicates CLA-330 under a new, continuous definition: the vacated shots go to creators, not to finishers.
3. **The Kalshi mid only partly prices that shift.** On points legs with `VSC_out ≥ 8`, the residual in the inheritance direction (YES for high/mid creators, NO for low creators) is **+6.7 ± 2.6 pp** (319 legs, 22 games). It is positive in both date halves, under leave-one-game-out (+5.7 to +7.8), for news known 6+ hours before the last quote (+5.4 ± 3.2), and on 11 of 15 teams. The mid hardly moves in that direction between T−6h and the last quote (+0.3c), so this is not a latency trade. It is a mean-shift the book under-applies.
4. **It does not pass the promotion bar.** In a walk-forward run (fit Dec 3–14, score Dec 15–25) the Brier gain is t = **1.54** on points. The threes version is t = **−0.18**: its in-sample +8 pp came from the training half only. Across about 450 looks in this brief, nothing reaches Holm significance; the best cell is |z| 2.9. **Shadow only**: `S1_INHERIT_*` and `S2_LOW_CREATOR_NO_INHERIT`.
5. **In-game state:** a tier-neutral halftime re-price (second-half mean = 0.5 × L20 mean, SD = L20 SD/√2) is calibrated at 90%+ (NO 96.4 rated vs 96.4 hit, n = 851). Tier adds nothing: high 96.0 vs 95.0, low 96.5 vs 97.5. **No tier term in any live re-price.**
6. **What to use now on Kalshi, with no promotion needed:** the hard gates. Re-quote any leg whose teammate Out stamp is newer than its last quote. Block legs on players listed Out. Treat Questionable as a block on YES (−8.4 pp, n = 46). Skip quotes wider than 5c. Check that the injury snapshot is under 20 minutes old. None of these needs the self-created feed. The feed's role stays ranking and audit only.

---

## 1. Scope, data and constraints

| Item | Value |
|---|---|
| Sport | NBA (catalog NBA-08 is NBA-specific; §10 covers the other five core sports) |
| Graded legs | 7,150 standard-series Kalshi NBA legs: points 2,563, assists 1,961, threes 2,626 (CLA-145 `legs145`), Dec 3–25, 88 games |
| Tracker quotes | CLA-114 `ft.jsonl`: last pre-tip quote, first quote inside T−6h. Graded ask equals the last tracker ask on **7,150 of 7,150** rows |
| As-of features | CLA-145 `feat145` self-created attempt share `scs`, `sc36`, `min20`, `m20`, `lsd` (strictly prior games). Tier terciles: low < 0.1914 ≤ mid < 0.3387 ≤ high |
| Sharp lines | DraftKings open/close total and spread (CLA-113 `games_nba`), oriented to the player's team (3,587 of 7,150 rows home) |
| Injury news | CLA-114 `ev.jsonl` ESPN status events with item stamps (Nov 25–Dec 26). Out events kept only if stamped before tip, with prior-10 minutes ≥ 20 and realised minutes 0 |
| Live state | CLA-033 per-quarter points from play text. This matches the box on 89.6% of player-games, so treat it as approximate |
| Holdout | Dec 27+ sealed (not opened) |
| The Odds API "5M" feed | The archive has featured lines every 30–60 min and props only at the close (CLA-114). Sharp-book **prop** latency cannot be measured from disk. DraftKings game-line open/close is the only sharp input tested |

Standard SE: game-clustered SE of `hit − mid`. "Residual" = hit rate minus mean last mid, in percentage points (pp).

---

## 2. What earlier briefs settled (not re-derived)

- **CLA-145:** the ESPN shot-type twin correlates 0.957 with the paid BBI creation grade and 0.97 with the free unassisted-make proxy. An exact scraper is not worth building. Walk-forward Brier change on points floors and ceilings is null.
- **CLA-235:** a history-only ladder ignores the injury report (25 of 155 rated 0.90+ floors on Dec 27 belonged to players listed Out). The role-drift flag was a stacked-rung artefact.
- **CLA-329 / CLA-424:** the SD cushion explains the low-creator floor cell. No creation veto rescues a placed ticket. Placed *PROT points floors run 9–10 pp under the ask, a cost of *PROT pricing below 96c, not of creation.
- **CLA-330:** star-creator assist YES floors are a lead (98/101 vs 91.7% ask). When the creator sits, high/mid teammates score +2.3 to +3.0. A "finisher needs his creator" veto has no support. Points floors on different players are independent.
- **CLA-113 / CLA-114 / CLA-602:** game-line moves pass through one-for-one to game tails, not to NBA props. Kalshi reprices 10–20 minutes after the ESPN stamp, before our archive sees it (median 21 min). Pre-news and post-news mids have equal Brier on teammate legs.

This brief asks one new question: **does creation tier change how news, steam or in-game state should move a leg?**

---

## 3. Baseline: last Kalshi mid by tier (P0)

| Market · side | All: n / hit / mid / resid ± SE | high | mid | low |
|---|---|---|---|---|
| points YES | 900 / 79.4 / 80.0 / −0.6 ± 1.3 | −0.1 ± 2.1 (397) | −2.0 ± 2.6 (268) | +0.1 ± 2.8 (235) |
| points NO | 1,663 / 82.3 / 82.1 / +0.2 ± 0.9 | −1.5 ± 1.9 (586) | −0.7 ± 1.8 (527) | **+2.9 ± 1.3** (550) |
| assists YES | 692 / 84.4 / 82.5 / +1.9 ± 1.3 | **+4.3 ± 1.5** (421) | +1.1 ± 2.7 (207) | −11.0 ± 6.0 (64) |
| assists NO | 1,269 / 83.5 / 83.9 / −0.4 ± 1.1 | −2.1 ± 1.8 (523) | +1.3 ± 2.0 (410) | +0.1 ± 1.7 (336) |
| threes YES | 824 / 81.3 / 79.8 / +1.5 ± 1.4 | +1.0 ± 2.1 (359) | +1.5 ± 2.2 (261) | +2.3 ± 3.1 (204) |
| threes NO | 1,802 / 83.6 / 83.4 / +0.3 ± 0.9 | −0.3 ± 1.7 (681) | −0.4 ± 1.5 (610) | +1.7 ± 1.7 (511) |

Brier of the mid: points YES 0.157, points NO 0.134, assists YES 0.126, threes YES 0.146.

The two cells at ~2 SE repeat known leads:
- High-creator assist floors (CLA-330 F3, CLA-424; this is the third look on overlapping legs).
- Low-creator points NO ceilings: low creators rarely blow up, and the points mean already says most of it.

Neither cell is new.

---

## 4. Sharp-market and Kalshi steam × creation tier

### 4.1 Kalshi mid moves, first T−6h quote to last pre-tip quote (P1)

| Market · side | Bucket | n | hit | last mid | early mid | resid vs last | resid vs early |
|---|---|---:|---:|---:|---:|---:|---:|
| points NO | down 2c+ | 104 | 75.0 | 76.0 | 79.9 | −1.0 ± 4.5 | −4.9 |
| points NO | up 2c+ | 134 | 84.3 | 81.8 | 78.8 | +2.5 ± 3.1 | +5.5 |
| points YES | down 2c+ | 64 | 79.7 | 76.5 | 79.4 | +3.2 ± 4.2 | +0.2 |
| points YES | up 2c+ | 58 | 75.9 | 80.3 | 76.8 | −4.4 ± 4.9 | −0.9 |
| assists NO | up 2c+ | 106 | 84.9 | 83.3 | 79.9 | +1.6 ± 3.2 | +5.0 |
| threes NO | down 2c+ | 68 | 77.9 | 77.1 | 80.0 | +0.8 ± 5.0 | −2.0 |

- Moves are information: the stale early mid is off by about the size of the move. The last mid is calibrated.
- The tier split inside moved buckets has 15–47 legs per cell and swings in both directions, for example mid-tier points NO up2 +10.8 ± 5.0 against high-tier −9.8 ± 7.6. No tier cell holds a sign across markets.
- **Rule:** after a 2c+ move, use the last mid. Creation tier gets no say.

### 4.2 DraftKings game-line moves and levels (P2; 32 market × cell rows, 128 tier cells inspected for points and assists)

- Largest tier cells: high-creator points YES when the spread moved 1.5+ toward the team, −12.1 ± 5.6 (68 legs). Low-creator points YES in low totals (≤ 222), +10.9 ± 4.2 (79). High-creator points NO as 8+ favourites, −8.3 ± 4.9 (85). That is about 3 of 128 cells past 2 SE, which is the noise rate.
- The CLA-330 F1 lead (star creators' history-only floors stronger as big favourites) does **not** show against the mid: high-creator points YES at fav8 is +1.3 ± 5.5 and at dog8 +3.5 ± 5.4.
- One all-tier cell worth logging, though not topic-specific: **points YES legs when the DraftKings total fell 2+ points: −4.4 ± 2.1 (299 legs).** CLA-113 found no game-line pass-through to NBA props on a different cut (implied team total, +0.1 ± 0.9), so this is a watch item for the steam brief family, not a creation rule.

**Verdict:** steam × creation is null. The creation feed adds nothing to steam handling.

---

## 5. Injury news × vacated self-created attempts

### 5.1 Feature

`VSC_out(team, slate, t)` is the sum, over teammates with status `Out` at evaluation time `t` and prior-10 minutes ≥ 20, of each teammate's as-of **self-created attempts per game** = `sc36 × min20 / 36` (games strictly before the slate).

Among legs with any qualifying teammate Out (3,335 legs, 66 games), VSC quartiles are 2.0 / 4.6 / 8.6, with p90 = 10.8. A threshold of 8 ≈ "the team's primary creator, or two secondary creators, is out".

### 5.2 Leg residuals by VSC bucket (P3; points legs shown)

| Side · VSC bucket | n (games) | resid ± SE | high | mid | low |
|---|---|---|---|---|---|
| YES · none out | 474 (70) | −0.7 ± 1.8 | +0.7 | −2.5 | −1.2 |
| YES · 0–4 | 209 (34) | +1.7 ± 3.0 | −3.3 | +6.8 | +5.8 |
| YES · 4–8 | 105 (21) | −9.1 ± 4.1 | −2.4 | −20.0 | −4.2 |
| YES · **8+** | 112 (22) | +3.7 ± 4.0 | **+6.7 ± 5.3** | +5.5 ± 6.4 | −0.5 ± 8.1 |
| NO · none out | 899 (70) | +0.1 ± 1.1 | −2.9 | +0.4 | +3.1 |
| NO · 0–4 | 361 (34) | −0.2 ± 1.8 | +2.3 | −1.5 | −1.9 |
| NO · 4–8 | 196 (21) | +5.2 ± 2.7 | +0.6 | +8.3 | +6.4 |
| NO · **8+** | 207 (22) | −3.5 ± 3.5 | −5.3 ± 6.2 | **−15.4 ± 7.0** | **+5.6 ± 3.6** |

The 4–8 bucket does not follow the 8+ pattern: YES −9.1, NO +5.2. The effect is not monotone in VSC. Only the 8+ bucket lines up with the box mechanism. Read this as a threshold phenomenon (a true primary-creator absence) or as noise; 22 games cannot tell the two apart.

### 5.3 Box-score mechanism (P4; player-games with min20 ≥ 20, in games with a qualifying Out)

| VSC bucket · tier | n | Δpoints vs L20 ± SE | ΔFGA | Δminutes |
|---|---:|---:|---:|---:|
| none · high / mid / low | 161 / 165 / 150 | −0.21 / −0.36 / −0.39 | −0.0 / −0.7 / −0.6 | −0.0 / −1.0 / −0.2 |
| 0–8 · high / mid / low | 159 / 166 / 136 | +0.54 / +0.53 / +1.19 | +1.0 / +0.5 / +0.7 | +1.0 / +1.0 / +2.3 |
| **8+ · high** | 41 | **+4.05 ± 0.93** | +3.05 | +3.32 |
| **8+ · mid** | 39 | **+4.31 ± 1.04** | +2.65 | +2.85 |
| **8+ · low** | 69 | **+0.07 ± 0.59** | +0.86 | +1.42 |

When the vacated shots are self-created, creators absorb them; finishers get minutes but no shots. This is the cleanest piece of evidence the NBA-08 family has produced. It is a **mechanism**, not yet a price edge.

### 5.4 Is it priced? Signed residual in the inheritance direction (P6, P8, P9)

Signed residual `= (hit − mid) × sg`, where `sg` = +1 for high/mid YES and low NO, and −1 for high/mid NO and low YES. The sign comes from CLA-330's prior finding, not from this data. The cut at 8 is the third-quartile value, fixed before the cells were viewed.

| Slice (points legs, VSC ≥ 8 unless stated) | n | games | signed resid ± SE |
|---|---:|---:|---:|
| All | 319 | 22 | **+6.7 ± 2.6** |
| VSC ≥ 6 / ≥ 10 | 472 / 180 | 31 / 12 | +3.1 ± 2.5 / +7.6 ± 3.4 |
| Dec 3–14 / Dec 15–25 | 197 / 122 | 13 / 9 | +5.3 ± 3.3 / +9.0 ± 4.1 |
| high+mid / low | 190 / 129 | 22 / 21 | +8.6 ± 3.8 / +3.9 ± 4.2 |
| YES / NO | 112 / 207 | 22 / 22 | +4.0 ± 3.9 / +8.1 ± 3.0 |
| mid ≥ 0.85 | 114 | 22 | +4.3 ± 2.7 |
| every Out stamped before last quote | 273 | 19 | +6.1 ± 2.8 |
| Out known ≥ 6 h before last quote / < 6 h | 120 / 199 | 9 / 16 | +5.4 ± 3.2 / +7.5 ± 3.6 |
| Leave-one-game-out range | — | — | +5.7 to +7.8 |
| VSC < 8 (control) | 871 | 51 | −1.7 ± 1.5 |
| assists, VSC ≥ 8 | 230 | 22 | +0.4 ± 2.3 |
| threes, VSC ≥ 8 | 313 | 22 | +8.0 ± 3.0 |

Book reaction (P8): the mean Kalshi mid move from the first T−6h quote to the last, in the inheritance direction, is **+0.3c** on points and 0.0c on threes for VSC ≥ 8. It is the same ~0 for legs with no Out. The residual is the same against the early and the last mid (+7.1 vs +6.8).

So most of the absence is already in the price at T−6h (via rung choice and mid), but the size of the shift is too small for creators and too large for finishers. That fits the CLA-114 finding that the tracker's projected minutes never change for teammates after an Out, and it points at the second-order book behaviour: **makers move all teammates' prices together and do not separate creators from finishers.**

At mid ≥ 0.85 (the region the tickets use), by tier × side (P9):

| Tier · side | n | hit | mid |
|---|---:|---:|---:|
| high YES | 16 | 93.8 | 88.8 |
| mid YES | 11 | 90.9 | 88.4 |
| high NO | 22 | 90.9 | 89.3 |
| mid NO | 20 | 80.0 | 90.3 |
| low NO | 40 | 97.5 | 90.9 |
| low YES | 5 | 100 | 88.5 |

The usable YES side on Kalshi: high/mid points floors with VSC ≥ 8 hit **25 of 27 (92.6%) vs 88.6% mid**. That is far too few legs to act on.

### 5.5 Walk-forward (P7): fit the shrunk shift on Dec 3–14, apply on Dec 15–25

Shift = training signed residual × n/(n+100), applied in the `sg` direction, capped to [0.005, 0.995].

| Arm | train n | shift (pp) | test flagged legs (games) | Brier mid → shifted | per-game t |
|---|---:|---:|---:|---|---:|
| points, VSC ≥ 8 | 197 | +3.5 | 122 (9) | 0.13999 → 0.13946 | **1.54** |
| threes, VSC ≥ 8 | 194 | +7.2 | 119 (9) | 0.12386 → 0.12390 | −0.18 |
| points + threes, VSC ≥ 8 | 391 | +6.4 | 241 (9) | 0.13194 → 0.13154 | 1.09 |
| points, VSC ≥ 6 | 288 | +1.1 | 184 (13) | 0.13999 → 0.13981 | 1.11 |
| points + threes, VSC ≥ 10 | 240 | +6.5 | 112 (4) | 0.13194 → 0.13171 | 1.17 |
| points + threes, VSC ≥ 8, mid ≥ 0.85 | 150 | +3.7 | 90 (9) | 0.06717 → 0.06700 | 1.06 |

Every points arm gains a little; none comes close to t ≥ 3. The threes in-sample cell does not carry forward. **Points only, shadow only.**

### 5.6 News after the quote (P3b)

There are 344 legs whose teammate Out was stamped after the leg's last tracker quote. The median stamp was 26 minutes after the quote, which means the tracker had stopped quoting.

Residuals: points NO −4.3 ± 4.5 (85), points YES +1.1 ± 5.8 (43), threes YES +9.0 ± 5.6 (41). There is no tier-specific signal at these sizes. The operational rule is about the quote, not the probability: **a quote older than the newest relevant injury stamp is stale and must be refreshed before the leg is placed.**

### 5.7 Own status

Legs whose own tracker label was Questionable hit 8.4 pp under the mid (46 legs). Day-To-Day ran +2.4 (137). CLA-114 found Day-To-Day sit rates fall from 69% at T−6h to 29% at T−30. Questionable YES legs stay blocked by the standing injury check. This brief adds nothing about creation here.

---

## 6. Live in-game state × creation tier (P5)

Halftime re-price of pre-game points legs: `need = rung − first-half points`. The second half is normal with mean 0.5 × L20 mean and SD max(L20 SD, 0.3 × mean, 2)/√2, with a half-point continuity correction.

| Side · re-priced bucket | n | rated | hit | high (rated / hit) | mid | low |
|---|---:|---:|---:|---|---|---|
| NO · 90%+ | 851 | 96.4 | 96.4 | 96.0 / 95.0 | 96.6 / 96.3 | 96.5 / 97.5 |
| NO · 80–90 | 274 | 85.6 | 87.6 | 86.0 / 89.0 | 85.2 / 86.7 | 85.5 / 86.6 |
| NO · 60–80 | 291 | 71.6 | 77.0 | 71.6 / 74.1 | 72.5 / 76.3 | 70.5 / 81.7 |
| YES · 90%+ | 64 | 93.0 | 96.9 | 92.9 / 95.6 | 93.3 / 100 | — |
| YES · 80–90 | 154 | 84.5 | 83.8 | 84.5 / 82.5 | 84.7 / 88.0 | 84.2 / 79.2 |
| YES · 40–60 | 113 | 50.1 | 37.2 | 51.1 / 38.3 | 49.7 / 34.3 | 49.1 / 38.7 |

- At the top (the only region a live add-on or a cash-out read would use) the simple re-price is calibrated, and tier changes nothing.
- Coin-flip YES legs at halftime hit 37%, not 50%, in every tier. Players behind at the half also lose second-half minutes (foul trouble, blowouts, injuries), so a second-half mean of half the L20 mean is too generous for them. This is a general live-model note, not a creation effect.
- **Live rule:** no creation-tier term in any in-game re-price.
- In-game creator exit: ESPN play-by-play has no injury text (CLA-033), so a mid-game "creator left" event can only be inferred from substitutions and minutes. Spec in §8.3; not testable on disk.

---

## 7. Impact by leg family

| Family | Effect of this topic | Action |
|---|---|---|
| **Protected star floors (*PROT YES)** | None from steam or the live state. With VSC ≥ 8, high/mid-creator points floors hit 25/27 at 85c+ vs 88.6% mid (shadow). *PROT under 96c remains the dominant cost (CLA-296/424) | Keep the mid as p_leg. Use `S1_INHERIT_YES_RANK_UP` only as a **tie-break** between candidate floors of equal mid, in shadow. If the safer rung on an inheriting player is at its exposure cap, switch to a different player, never a tighter rung |
| **Right-tail breakouts (YES high rungs)** | Mechanism: +4 points for high/mid creators when 8+ self-created attempts are vacated; low creators +0.1 | Shadow `S2_LOW_CREATOR_NO_INHERIT`: never pick a low-creation teammate as the "next man up" breakout after a creator Out. High/mid creators are the candidates, still at mid price |
| **Player NO ceilings** | High/mid NO ceilings with VSC ≥ 8 run 15 pp under the mid in the mid tier | Already banned on Kalshi. The flag doubles as an audit note: these are the worst NO legs |
| **Independent extreme tail-total / spread boosters** | Not touched. Team-level creation and totals was null in CLA-145/516. DraftKings total moves pass through to game tails one-for-one (CLA-113) | Re-price game boosters at the latest sharp total; no creation input |
| **Dabble 16-leg slips** | Dabble lines sit within 0.75 SD of the mean (CLA-235), where the mechanism matters most. With VSC ≥ 8: rank "More" on high/mid creators and "Less" on low-creation teammates; avoid "Less" on high/mid creators | Shadow ranking for Blaine's manual 16-leg build. Always exactly 16 legs; on NHL slates wait for goalie and injury reports around 2:30 PM PT |
| **Combo multiplier efficiency** | Points floors on different players are independent (CLA-330). Inheritance makes two creators on the same short-handed team more positively correlated (both gain shots) | Do not stack two inheriting creators from the same team on one ticket beyond the existing per-game cap. Same-team stacking is also a CLA-282 cost (−3.8 pp) |
| **Pre-bet audit** | Hard gates G0–G3 (§8.1) do the real work: stale quotes, news after the quote, own Out/Questionable, stale snapshots | Add `vsc_out`, `n_out`, `news_after_quote` and `injury_snapshot_age_min` to the immutable pre-bet snapshot |
| **Post-mortem** | Grade each miss as minutes, efficiency, volume or role (CLA-235). New: record `vsc_out` at placement and the realised ΔFGA of teammates | Lets a forward test of S1/S2 run on placed legs as well as tracker legs |

Stakes: no change. Shadow rows carry `stake_delta_usd = 0` (dollars). Ticket stakes stay whatever Blaine requests, passed explicitly with `--stake`.

---

## 8. Implementable specification

### 8.1 Feature definitions, timing and staleness

| Field | Definition | Source at evaluation time `t` |
|---|---|---|
| `scs` | As-of self-created attempt share: self-created FGA (ESPN shot types pull-up, step-back, driving, turnaround, fadeaway, isolation; unassisted makes per CLA-145) / all FGA, last 20 games strictly before the slate | Nightly feature build (CLA-235 extraction) |
| `tier` | `high` if scs ≥ 0.3387, `mid` if ≥ 0.1914, else `low` | — |
| `sc36`, `min20` | Self-created attempts per 36 min; 20-game minutes | Same |
| `VSC_out` | Σ over teammates with status Out at `t`, prior-10 minutes ≥ 20, and a game inside the team's previous 6 games, of `sc36 × min20 / 36` | Official NBA injury report edition plus ESPN snapshot; take the newer status |
| `news_after_quote` | Any qualifying Out with stamp > the leg's last quote time | Same plus Kalshi quote time |
| `injury_snapshot_age_min` | `t` − capture time of the newest injury snapshot | Archive metadata |
| `mid`, `width` | (bid + ask)/2 and ask − bid of the latest Kalshi quote | Kalshi GET (placer path) |
| `quote_age_min` | `t` − last quote time | Same |
| `dk_total_move` | Latest DraftKings total − open | The Odds API featured markets (archive has 30–60 min spacing; live polling interval set by the Odds API job) |

**Timing.** Evaluate at pool build (prewarm, about every 15 min) and again **immediately before placement**:

1. NBA official reports post at fixed editions. Re-evaluate within 5 minutes of each edition and of each ESPN status change.
2. Prefer the early-placement window after the injury check (standing order). Kalshi needs 10–20 minutes after an ESPN stamp to reprice teammates (CLA-114). A leg on a team with an Out stamped under 20 minutes ago is placed only after a fresh quote at least 20 minutes after the stamp.
3. No placement on a team inside the window between an injury report edition and our capture of it. If the snapshot is over 20 minutes old, flag `G3` and refresh first.

### 8.2 Gate and flag table (shadow schema `cla609.nba08.live.v1`)

| Flag | Condition | Effect now | Effect if promoted |
|---|---|---|---|
| `I1_PROT_REQUIRED` | YES player prop not on a *PROT series | Block (standing order) | — |
| `G1_OWN_LISTED_OUT` | Own status Out/Doubtful | Block | — |
| `G1_OWN_DTD` | Own status Questionable/Day-To-Day/GTD | Block YES; Dabble skip | — |
| `G0_WIDE_QUOTE` | width > 5c | Skip quote (CLA-125) | — |
| `G0_STALE_QUOTE_REQUOTE` | quote age > 10 min | Re-quote | — |
| `G2_NEWS_AFTER_QUOTE_REQUOTE` | teammate Out stamp > last quote | Re-quote; wait ≥ 20 min after the stamp | — |
| `G3_INJURY_SNAPSHOT_STALE` | snapshot age > 20 min | Refresh before placement | — |
| `S1_INHERIT_YES_RANK_UP` | points YES, VSC_out ≥ 8, tier high/mid | Shadow log | Tie-break rank up among equal-mid floors; never a p shift above the mid |
| `S1_INHERIT_NO_CEILING_VETO` | points NO, VSC_out ≥ 8, tier high/mid | Shadow (NO ceilings already banned) | Dabble: never "Less" |
| `S2_LOW_CREATOR_NO_INHERIT` | points leg, VSC_out ≥ 8, tier low | Shadow | Dabble "Less" rank up; Kalshi breakout-candidate veto |
| `S3_HIGH_CREATOR_AST_YES_WATCH` | assists YES, tier high | Shadow (CLA-330 F3 lead) | Per CLA-330 criteria |

Every row: `p_leg = mid`, `p_shift = 0`, `stake_delta_usd = 0`, `action = "NONE"`.

Reference jq stage, run on the Dec 25 legs (`CLA-609_scripts/shadow_stage.jq`, pasted inline against `j3.jsonl`):

```
select(.dt == "2026-12-25") | {schema: "cla609.nba08.live.v1", slate: .dt, g, tm, pl, m, k, sd, tip, t_eval: .tq, mid: (.ml * 1000 | round / 1000), ask: .al, width: (.wl * 100 | round), quote_age_min: 0, mins_to_tip: .tl, tier, scs: (.scs * 1000 | round / 1000), vsc_out: (.vsc * 10 | round / 10), n_out: .nout, news_after_quote: (.out_pre_q < .nout), own_status: .inj} | . + {flags: ([ ...G1/G0/G2/S1/S2/S3 conditions as in the table... ]), p_leg: .mid, p_shift: 0, stake_delta_usd: 0, action: "NONE"}
```

Output on Dec 25: 182 legs in 2 games. Flags raised: G0 wide 7, G1 DTD 8, G2 news-after-quote 7, S1 YES rank-up 5, S1 NO veto 8, S2 4, S3 8. Ticket legs are not in this extract, so these are tracker legs, not placements.

### 8.3 Pseudocode (pre-placement and live)

```
for leg in candidate_pool:                       # prewarm refresh and final pre-placement pass
    q = latest_kalshi_quote(leg)                 # GET only
    st = merge(official_report_latest, espn_latest)   # newer stamp wins
    if snapshot_age(st) > 20 min:  refresh(st)
    outs = [p for p in team(leg) if st[p] == Out and p.prior10_min >= 20 and p.in_last6]
    vsc  = sum(p.sc36 * p.min20 / 36 for p in outs)
    if any(stamp(p) > q.ts for p in outs) or now - max(stamp(p)) < 20 min:
        requeue(leg, after = max(stamp(p)) + 20 min)    # re-quote; never shift p
        continue
    flags = gates(leg, q, st) + shadow_flags(leg, tier(leg.player), vsc)
    write_shadow_row(leg, q.mid, flags, p_shift=0, stake_delta_usd=0)
    # selection still sorts by mid; S1 is only a logged tie-break until promoted

live (in-game, research only; cash-out stays locked OFF):
    at halftime: need = rung - h1_points
    p_live = Phi((0.5*L20_mean - need + 0.5) / (max(L20_sd, 0.3*L20_mean, 2)/sqrt(2)))   # no tier term
    creator-exit inference: teammate with VSC share >= 8 has 0 seconds after a substitution-out
        and a team timeout/period boundary passes without re-entry -> log LIVE_CREATOR_EXIT (shadow)
```

The Python port `CLA-609_scripts/cla609_live_gate.py` implements the pre-placement part with dataclasses for legs, features and statuses. It was **not executed** here; parity with the jq stage must be checked before any use.

---

## 9. Promotion criteria and multiple testing

**Looks counted in this brief:** about 450. That is 18 base cells, about 60 Kalshi-move cells, about 190 DraftKings cells, 96 VSC cells, 12 stale cells, 9 mechanism cells, about 30 halftime cells, 14 robustness slices, 6 walk-forward arms and about 15 others. Add these to the multiple-testing ledger under family **NBA-08 / live-sharp**. Holm at 5% over 450 looks needs |z| ≈ 3.9. The best cell here is |z| 2.9 (high-creator assists YES, a known lead) and the pre-signed inheritance cell is 2.6.

**S1/S2 inheritance, promotion to a ranking input (never a p shift):**
1. Forward data only, opened after Blaine approves (Dec 27+ stays sealed until then). Leave one untouched holdout of 10 slates.
2. At least 60 forward flagged points legs at mid ≥ 0.85, from at least 25 games and 10 teams.
3. Signed residual vs last mid > 0 with a game-clustered **forward t ≥ 3.0**, and a walk-forward Brier gain > 0 with a game-clustered 95% interval excluding 0.
4. Same sign in both forward halves, and on legs whose Outs were known ≥ 6 h before the quote (rules out latency).
5. Box mechanism re-confirmed forward: high/mid Δpoints ≥ +2, low ≤ +1.
6. Maya sign-off on the fee, leakage, look-count and proxy-price checks below, then Blaine's yes.

Expected volume: VSC ≥ 8 occurred in 22 of 88 games, about one game per slate day. Reaching criterion 2 takes about 6–8 weeks. **Sunset:** if the forward t is under 1.0 after 40 flagged games, or by March 15, 2027, close the flag.

**Hard gates G0–G3** need no promotion; they are restatements of existing rules (CLA-114, CLA-125, CLA-235 and the standing injury check). Adding them to the placer is a production change, so it still needs Blaine's approval.

---

## 10. Other core sports

| Sport | Analogue | Status |
|---|---|---|
| NHL | Non-derivative attempt share `nd` (CLA-516): net-front players' points NO 85c+ −3.4 ± 1.9 vs mid, shadow `NHL_DERIV_NO_WATCH`. The goalie and injury report around 2:30 PM PT is the news event | No live/steam interaction tested. Re-quote after the goalie report; no shift |
| NCAAB | Twin builds (r 0.84) but totals and floors are priced (CLA-516) | Research only. **No NCAAB legs on live tickets** |
| NFL / NCAAF | No shot-creation analogue. YAC share was null (CLA-516) | N/A |
| MLB | No analogue | N/A |

No soccer, tennis or UFC was considered.

---

## 11. Red-team (Maya) checklist

- **Leakage.** `.min == 0` (realised minutes of the absent player) filters Out stamps that held. A live gate sees some Outs that later flip, so the live VSC is noisier than the backtest's and the effect should shrink. `vsc` uses features strictly before the slate. The tracker injury label is as of the last quote.
- **Selection.** `legs145` holds standard-series legs that were quoted and graded. It contains no *PROT rows, so the *PROT-specific effect is untested (protected mids track standard mids per CLA-303).
- **Proxy price.** All residuals are against the last mid, not the fill. Placed *PROT legs fill above the mid. A 4–6 pp residual is smaller than the 9–10 pp *PROT-under-96c cost.
- **Sample.** 22 games and 15 teams carry the inheritance cell. Leave-one-game-out holds, but 9 test games is thin, and the 4–8 VSC bucket runs the other way.
- **Clustering.** SEs cluster by game. Same-team legs on one game are correlated, so a team-date cluster would be similar here (one team per Out game in most cases).
- **Multiple testing.** About 450 looks; nothing survives Holm. The sign was fixed by CLA-330, and the threshold at the third quartile before viewing the cells. Both were still chosen by this analyst.
- **Data quality.** Halftime points come from play-text parsing (89.6% box match). Dec 22, 23 and 26 have no box on disk.
- **Fee.** No fee arithmetic is involved: shadow flags change no prices or stakes.

---

## 12. Files

All in `research/claude_architect/reports/CLA-609_scripts/` (the README there has every program body):

- `mv609.jsonl` (13,699 quote rows), `j1.jsonl`, `j2.jsonl`, `j3.jsonl` (7,150 graded legs with tier, DraftKings lines and VSC)
- `p0_base.json` … `p9_robust.json` (pass outputs)
- `shadow_stage.jq`, `shadow_cla609_example_2026-12-25.jsonl` (schema `cla609.nba08.live.v1`)
- `cla609_live_gate.py` (unexecuted Python port)

Reused inputs: CLA-114 `ft.jsonl` / `ev.jsonl`, CLA-145 `legs145.jsonl` / `feat145.jsonl`, CLA-113 `games_nba.jsonl`, CLA-602 `gm.jsonl`, CLA-033 `pq_2026_27.jsonl`.
