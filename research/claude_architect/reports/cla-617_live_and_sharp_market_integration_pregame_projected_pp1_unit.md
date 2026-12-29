# CLA-617 — Live and sharp-market integration: pregame projected PP1 unit changes (NHL-05)

**Worker:** Claude Architect, Worker 5 · **Date:** 2026-12-28 PT (05:25–05:50 AM) · **Catalog row:** NHL-05 (`research/discovery/niche_micro_stats_catalog.md:75`)
**Status:** research and shadow spec only. Nothing here places a bet, sends or accepts an RFQ, changes a stake or probability, or edits production code. No SQLite database was opened. The Dec 27+ holdout was not opened: every pass ends on Dec 26.
**Scripts and extracts:** `research/claude_architect/reports/CLA-617_scripts/` (`README.md` holds every program verbatim and the golden values).
**Tooling:** `python3` was refused in this runner ("requires approval"), so all analysis ran as inline `jq`. The Python in section 7 is an unexecuted prototype.

---

## 1. Bottom line

1. **Timing.** The DailyFaceoff projected PP1 page is captured a median **22.3 h before puck drop** (the night before). The first tracked Kalshi quote on an NHL points leg comes a median **9.8 h** before the start and the last one **1.0 h** before. 95% of first quotes (1,427 of 1,508) come after the page. Whatever the page says is public before our first quote.
2. **Kalshi does not reprice NHL points legs on PP1 news during the day.** Between the first and last pregame quote, NO mids drift down by the same 0.2–0.6c in every class (PROMOTED −0.2, DEMOTED −0.4, STAY −0.6, OFF −0.3; game-clustered SE 0.1–0.3). The same holds for players whose realised unit **differed from the projection**, who are the morning-skate surprises (projected on but off the unit: −0.5; projected off but on the unit: −0.2). The first and last mids have the same Brier (0.13311 vs 0.13308 on 1,478 NO legs), and the last mid is calibrated in every class (residuals −2.1 to +1.6, each within 1 SE).
3. **Sharp books do not move on it either.** On 254 NHL points 0.5 props with an Odds API open (about 24 h out) and close, the devigged move from open to close is +0.4 (STAY), 0.0 (PROMOTED), −0.4 (DEMOTED) and +0.1 (OFF) points, all within 1 SE. There is no steam to follow and no lag to exploit.
4. **Injury-driven vacancies are not repriced, and not mispriced.** On team-games where a last-game PP1 member did not dress (102 NO legs, 12 games), the intraday move is −0.4 (same as baseline) and hit minus last mid is −1.2 ± 6.3.
5. **Live in-game.** A naive re-price works. Take the pregame mid, back out a Poisson rate, and scale it to the time left. At the 2nd intermission it is calibrated for PP1 and non-PP1 players alike: 91.2% hit vs 91.2% predicted (1,713 alive NO legs, 88 games, SE 0.8). The one in-game state that looked like a PP1 interaction is a PP1-projected player whose opponent took 4+ penalties in P1–P2: 82.7% vs 88.3% (−5.5 ± 4.0). It has the same sign in both halves but fails a two-way walk-forward: Brier is worse in one direction (0.11435 → 0.11577) and barely better in the other (0.16925 → 0.16865). It stays shadow. There are no readable in-game NHL prop quotes, and the live state tape carries no NHL strength or penalty fields, so no live rule can be scored against a live mid.
6. **Integration verdict.** NHL-05 adds nothing on top of the last pregame Kalshi mid, sharp steam, injury news or live state. Its only operational outputs are the ones earlier briefs already found:
   - the **same-unit exposure group** (dependence between points legs inside one projected PP1 unit; CLA-242/338);
   - a **unit-call staleness check** for the pre-bet audit;
   - a **post-mortem miss class** ("missed ceiling with a power-play point").
   NHL-05 should not gate or boost any leg. Re-quote at the current mid, as for every other leg.

0 promotions. About 89 cells were tested in this brief (section 9); none reaches forward t ≥ 3.

---

## 2. What was already established (do not re-derive)

| Brief | Finding that bears on integration |
|---|---|
| CLA-153 | Last game's unit names 83% of tonight's unit. A fresh vacancy happens in 8% of team-games, and the guessed promotee is right 60% of the time. Change labels are null against the ask. The DailyFaceoff archive was thought to be post-puck-drop (corrected by CLA-243). |
| CLA-243 | A page captured before puck drop names **85.4%** of the realised unit vs 81.2% for carry-forward. Captures run the night before. The guard is run `finished_at` before the scheduled start (`data/raw/lineups/runs/<day>.json`). Class offsets lose to the mid (Brier 0.14509 vs 0.14484). |
| CLA-338 | Points legs inside one projected unit are dependent (phi 0.18). Same-side NO pairs hit 1.035× the product; opposite-side pairs hit 0.936×. Projected changes do nothing to team goals or tail totals. Page age over 48 h does not lower call accuracy (88.1% vs 87.2%). First 90% NO rung by class is tabulated there. |
| CLA-432 | 1,597 placed NHL player ticket-legs hit 86.4% vs an 86.5% ask; every class is within 2.6 pp of its ask. Topic vetoes rescue 1–3 of 145 losing tickets, while random drops of the same size rescue 1.75. 50% of missed points ceilings had a power-play point (vs 14% of hits). Retire NHL-05 as a selector. |
| CLA-242/152 | The PP1 share label is right about 89% of the time. Same-unit dependence holds (two first-unit NO 2+ legs miss together 1.58× as often as independence implies). Every leg-level tag loses to the mid walk-forward. |
| CLA-114 | NBA: Kalshi reprices props 10–20 min after a material Out. Our archive sees news a median 21 min after the ESPN stamp. The Odds API archive has props only at open and close. |
| CLA-612 | Steam dominates and crew data adds nothing on top. NHL in-game penalties are not in `live_state_v1`. |

The new question here is whether NHL-05 information arrives **after** our selection quote (so that a re-quote or hold is needed), whether sharp books or Kalshi **move** on it, and whether it interacts with **live state**.

---

## 3. Data and leakage controls

| Source | Used for | Window | Leakage control |
|---|---|---|---|
| `CLA-338_scripts/panel338.jsonl` (tracked legs, `src == "trk"`) | class labels `chg`, `proj`, realised `inow` | Dec 3–11, 16–17 | Class uses only the page captured before the start (`lead` > 0) and the last unit observed before the game. `inow` is used only as an outcome or diagnostic. |
| `CLA-090_scripts/legs_fl.jsonl` | first, previous and last pregame Kalshi quote, model `cal_p` at first and last | Dec 3–25 | All quotes are pregame (last quote median 1.0 h before the start). |
| `CLA-284_scripts/book_props_nhl.jsonl` | Odds API open and close, NHL points 0.5 | Dec 16, 17, 26 overlap | The close is read about 4 min before the start. CLA-284 flagged it as up to 51 min after the last Kalshi logger run, so it is an upper bound on what was knowable at our quote. |
| `data/raw/grading/espn_nhl_*.json` | in-game goals (scorer, assisters, strength, period) and penalties by period | Oct 28–Dec 26 used | Dec 27 games are in the files and are filtered out (`sd != "2026-12-27"`; legs end Dec 26). |
| `CLA-338_scripts/pt338.jsonl` | dressed players, last unit, vacancy | Nov 25–Dec 26 | `tonight` fields are used only as outcomes. |

Join quality:
- 1,508 of 1,647 tracked panel legs found their quote path.
- 1,892 NO legs (tracked + Dec 26) found their ESPN game. Points rebuilt from plays match the box on 1,885 of 1,892 (99.6%).
- 254 player-games matched an Odds API open and close.

---

## 4. Tests and results

### 4.1 T1 — When does PP1 information arrive relative to our quotes?

| Quantity (1,508 tracked NO/YES legs) | Median |
|---|---|
| Page capture finished, hours before start (`cap_h`) | 22.3 |
| First tracked Kalshi quote, hours before start (`ft_h`) | 9.8 |
| Last tracked pregame quote, hours before start (`lt_h`) | 1.0 |
| First quote earlier than the page capture | 81 legs (5.4%) |

NHL morning skates (local late morning, about 7–9 h before a 7 PM local start) fall **between** the first and last tracked quote. If the market used morning-skate unit confirmations, it would show up as a class-dependent drift from first to last quote, especially for the players whose realised unit differed from the projection. Section 4.2 shows it does not.

### 4.2 T2 — Kalshi intraday pass-through (first → last pregame mid), NO legs

Columns: `mv` = last mid − first mid in NO-probability points (game-clustered SE); `res` = hit − last mid (SE); Brier at first and last mid.

| Class | n | games | hit | first mid | last mid | mv (SE) | res vs last (SE) | Brier first | Brier last |
|---|---|---|---|---|---|---|---|---|---|
| All | 1,478 | 77 | 82.7 | 82.5 | 82.1 | −0.4 (0.1) | +0.6 (1.4) | 0.13311 | 0.13308 |
| STAY | 767 | 77 | 81.9 | 81.4 | 80.9 | −0.6 (0.1) | +1.0 (2.0) | 0.14030 | 0.14026 |
| PROMOTED | 70 | 34 | 82.9 | 81.5 | 81.3 | −0.2 (0.2) | +1.6 (4.6) | 0.12996 | 0.12840 |
| DEMOTED | 63 | 34 | 82.5 | 85.0 | 84.6 | −0.4 (0.2) | −2.1 (5.0) | 0.15815 | 0.15744 |
| OFF | 578 | 77 | 83.9 | 83.9 | 83.6 | −0.3 (0.1) | +0.3 (1.7) | 0.12121 | 0.12146 |

By projection against the realised unit (the morning-skate surprise test):

| Projected / realised | n | games | mv (SE) | res vs last (SE) |
|---|---|---|---|---|
| on / on | 676 | 76 | −0.5 (0.1) | +1.0 (2.2) |
| on / **off** (projected member lost the slot) | 161 | 49 | −0.5 (0.1) | +1.3 (3.7) |
| **off** / on (unprojected player got the slot) | 58 | 34 | −0.2 (0.1) | +2.4 (5.1) |
| off / off | 583 | 77 | −0.3 (0.1) | −0.1 (1.6) |

Other cuts:
- **Move size and direction.** Moves of 2c or more are more common for PROMOTED (17 of 70, 24%) than STAY (17%), OFF (11%) or DEMOTED (10%), but they have no direction: 8 of the 17 PROMOTED moves went up and 9 down. This is more noise, not repricing.
- **Production model refresh.** `cal_p` changed by more than 0.5c on 75% of legs, by the same −0.5 to −0.8 in every class. The last model value is no better than the last mid (PROMOTED Brier 0.13151 vs 0.12840).
- **DEMOTED and actually off the unit.** 80.0% vs 84.4c (−4.4 ± 5.7, 50 legs). This matches the CLA-243 Dec 3–10 cell that failed on Dec 26. Not significant.

**Reading.** Kalshi NHL points markets show no class-specific drift on PP1 information and no lag to the realised unit. The last pregame mid is calibrated for changed and surprised players. **There is nothing to wait for and nothing to front-run.** The uniform −0.4c NO drift is market-wide (all classes), not a PP1 effect.

### 4.3 T3 — Sharp-book steam (Odds API open about 24 h → close), points 0.5

| Class | n | games | open → close (SE) | mean abs move | moves of 2 pp+ | YES 1+ hit − close (SE) |
|---|---|---|---|---|---|---|
| STAY | 155 | 22 | +0.4 (0.4) | 2.6 | 44 | **+8.3 (5.1)** |
| PROMOTED | 17 | 9 | 0.0 (0.8) | 1.7 | 6 | +3.5 (10.3) |
| DEMOTED | 10 | 8 | −0.4 (0.6) | 1.3 | 2 | +4.9 (19.2) |
| OFF | 72 | 17 | +0.1 (0.3) | 1.5 | 18 | −3.1 (7.1) |

- Books do not steam on projected changes; open and close agree to within 1 pp in every class. The Brier at open vs close is 0.25092 vs 0.24913 overall.
- Incumbents (STAY) going over 0.5 points hit 61.3% against a 53.0% book close (+8.3 ± 5.1, t 1.6, 3 dates). This repeats the CLA-338 shadow lead (YES 1+ point on incumbents +11.9 ± 6.4 vs the Kalshi ask, 30 legs).
- **It is not placeable on Kalshi.** It is a plain `KXNHLPTS` YES leg, the standing order requires `*PROT` on every YES player prop, and NHL has no `*PROT` series (CLA-432).
- On Dabble, the same leg ("more 0.5 points") hit 24 of 38 in CLA-432. At about 61–63% it is far below the hit rate a 16-leg slip needs. **Shadow only.**

### 4.4 T4 — Injury news: PP1 vacancies

A vacancy is a last-game PP1 member who did not dress tonight. Only team-games with no missing game files are counted (`gap == 0`).

| Team-game | n NO legs | games | mv (SE) | moves of 2c+ | hit − last mid (SE) |
|---|---|---|---|---|---|
| No vacancy | 1,136 | 65 | −0.4 | 150 | −0.6 (1.5) |
| Vacancy | 102 | 12 | −0.4 | 16 | −1.2 (6.3) |

- No projected PP1 player carried an injury tag on the page (`pp1inj` = 0 on every row), so the page itself is not an injury source.
- Vacancies are neither repriced during the day nor mispriced at the last quote. The sample is small (12 games).
- The CLA-114 NBA rule (Kalshi reprices 10–20 min after a material Out) is the only injury-timing rule with support. It applies here as a generic **hold-and-re-quote**, not as a PP1 adjustment.

### 4.5 T5 — Live in-game state (mechanism only, no live quotes)

**Naive live re-price.** For a NO ceiling "fewer than k points" with pregame mid m:
- solve λ from P(Poisson(λ) ≤ k−1) = m;
- at the end of period j with s points so far, set p_live = P(Poisson(λ·(3−j)/3) ≤ k−1−s);
- if s ≥ k the leg is dead.

| State | Cell | n | games | hit | p_live | res (SE) | Brier |
|---|---|---|---|---|---|---|---|
| 1st intermission | all alive | 1,821 | 88 | 85.8 | 85.4 | +0.4 (1.0) | 0.10775 |
| 1st intermission | PP1-projected | 990 | 88 | 84.4 | 84.1 | +0.4 (1.4) | 0.11449 |
| 1st intermission | PP1, one point from busting | 178 | 68 | 60.1 | 56.8 | +3.3 (3.8) | 0.23716 |
| 2nd intermission | all alive | 1,713 | 88 | 91.2 | 91.2 | 0.0 (0.8) | 0.07170 |
| 2nd intermission | not projected | 777 | 88 | 93.4 | 92.9 | +0.5 (1.1) | 0.05709 |
| 2nd intermission | PP1-projected | 936 | 88 | 89.3 | 89.8 | −0.4 (1.1) | 0.08382 |
| 2nd intermission | PP1, one point from busting | 300 | 84 | 75.3 | 74.6 | +0.7 (2.6) | 0.18046 |
| 2nd intermission | PP1, p_live 85–95 | 103 | 59 | 88.3 | 93.0 | −4.6 (3.2) | 0.10365 |
| 2nd intermission | not projected, p_live 85–95 | 239 | 75 | 89.1 | 88.5 | +0.7 (2.3) | 0.09791 |

In-game whistle state at the 2nd intermission. `op` = opponent non-fight, non-misconduct penalties in P1–P2.

| Projected | op 0–1 | op 2–3 | op 4+ |
|---|---|---|---|
| no | +3.4 (1.7), n 212 | −0.8 (1.6), n 428 | 0.0 (2.7), n 137 |
| PP1 | +2.5 (1.7), n 255 | −0.2 (1.5), n 513 | **−5.5 (4.0), n 168, 26 games** |
| PP1, early half (Dec 3–8) | +3.0 (2.8) | −0.2 (1.9) | −7.9 (6.7), n 68 |
| PP1, late half (Dec 9–26) | +2.0 (2.0) | −0.3 (2.6) | −3.9 (4.7), n 100 |

- **Two-way walk-forward of a one-parameter logit offset** on the PP1 × op 4+ cell: fit on early and test on late, Brier 0.11435 → 0.11577 (worse); fit on late and test on early, 0.16925 → 0.16865 (better by 0.0006). This is null.
- The per-penalty linear slope is −0.4 ± 0.8 pp for PP1 and −0.4 ± 0.6 pp for others. The bucket shape is driven by a few penalty-heavy games, not a smooth dose-response.
- **The low-whistle cell (+2.5 to +3.4 in both classes)** is a general game-state effect, not a PP1 one.
- **A PP goal already scored by the team** (PP1 member, `ppg2 > 0`): −2.2 ± 2.4 (286 legs). This is null.
- **Trap.** A 3+ ceiling with 2 points already after P2 hit 11 of 24 against 66.7% predicted (−20.9 ± 8.7). The naive formula under-states the hot-game branch when one point from busting. Any future live cash-out or hedge model must not use a flat Poisson for that state. This is consistent with CLA-075's warning about confident live models.

**Reading.** Pregame PP1 class adds nothing to a live re-price that starts from the pregame mid. The class is already in the mid, and the time-scaled Poisson carries it. In-game whistle is the only plausible live PP interaction and it is not supported. Beyond that, **it cannot be scored**:
- there are no readable in-game NHL prop quotes (`research/live_game/capture/joined_ladder/` has spread and total only, Dec 9–13);
- `live_state_v1` has no NHL strength, penalty or PP clock fields.

---

## 5. Integration spec: timing, staleness, gates and boosts

### 5.1 Timeline for an NHL slate (PT)

| Time (PT) | Event | Action |
|---|---|---|
| T−30 to T−20 h | DailyFaceoff page capture (`data/raw/lineups/runs/<day>.json` `finished_at`) | Build the projected unit and the class. Write the exposure group `nhl:pp1:<date>:<team>`. |
| Morning of slate | Odds API featured lines and opening props (5M-credit plan; props at open and close only in the archive) | Log the open for steam. NHL-05 adds no steam signal (4.3). |
| About T−9 h onwards | First Kalshi quotes on NHL points legs | Select at the current mid. No PP1 offset (4.2). |
| Morning skate (about T−9 to T−6 h local) | Unit confirmations, scratches | Refresh the injury index. On a material Out (PP1 member or starting goalie), hold that game's legs **20 min** and re-quote (CLA-114 rule). No PP1 probability shift (4.4). |
| About 2:30 PM PT | Goalie and injury reports (Dabble standing order) | Finalise Dabble. Refresh the unit call if a page re-capture exists. |
| T−60 to T−5 min | Placement | Re-quote at the mid. Unit-call staleness check (5.2). Same-unit exposure lint. |
| Intermissions | Live state | **No live NHL prop action** (in-game placement not approved; no live quotes; no NHL strength fields). Log the naive re-price to the shadow file only. |

### 5.2 Staleness checks (pre-bet audit, flag only)

1. `pp1_page_pre_start`: the page run's `finished_at` must be before the scheduled start. Otherwise the unit call is `POST_START` and is dropped. This is the CLA-153 trap: some captures ran at 5:43–8:02 PM PT.
2. `pp1_page_lead_h`: hours from capture to start. Flag `STALE_PAGE` if over 36 h. Accuracy does not degrade with page age (CLA-338), so this is informational and never a block.
3. `pp1_last_unit_gap`: real team games missing from disk before tonight. If 1 or more, the carry-forward unit is `STALE_LAST_UNIT`. ESPN files are missing for Dec 12–15 and Dec 18–22.
4. `kalshi_quote_age_min`: re-quote if the mid is more than 10 min old at placement, for any leg, not just NHL-05.
5. `odds_snapshot_age_min`: a 5M featured snapshot no older than 10 min. Ignore moves that cross the in-play boundary (CLA-612).
6. `injury_requote_pending`: true for 20 min after a material Out on the leg's team.

### 5.3 Gate and boost table by leg family

| Leg family | Pregame NHL-05 | With steam | With injury news | Live | Action |
|---|---|---|---|---|---|
| Protected star floors (`*PROT` YES) | NHL has no `*PROT` series. NBA/NFL floors are untouched by NHL-05. | n/a | n/a | n/a | **None.** NHL plain YES points legs stay off Kalshi tickets (standing rule). |
| NHL player NO ceilings (points, assists, goals) | Class priced (CLA-432: within 2.6 pp of ask). Same-unit dependence is real. | No class steam (4.3) | Vacancy null (4.4) | Naive re-price calibrated; whistle cell null (4.5) | **Exposure group only.** Never stack two NO ceilings and a YES floor from one unit on opposite sides (0.936× joint). If a safer ceiling rung is at its exposure cap, **switch player**, never a tighter rung on the same player. |
| Right-tail breakouts | "Projected drop keeps scoring profile" (CLA-338). Misses are PP breakouts on reused ceilings (CLA-432). | n/a | n/a | One-from-bust trap (4.5) | Do not treat DEMOTED as a safer ceiling. Post-mortem class only. |
| Independent extreme tail totals (NHL NO Over 9.5 etc.) | No effect on team goals (CLA-338) | No | No | Not tested live; NHL total live SD over-claims (CLA-560) | **None.** Do not let NHL-05 veto boosters and shrink supply. |
| Dabble 16 | Changed-player skips rescue 0 slips (CLA-432); incumbent "more 0.5" about 61–63% | n/a | n/a | n/a | **Last tie-break only** among candidates whose no-vig prices are within 1c. Slip stays exactly 16 legs. |
| Combo multiplier efficiency | Vetoes remove legs at the ask and rescue no more than random (CLA-432) | n/a | n/a | n/a | **No vetoes.** Use the exposure group to spread waves across units, not to drop legs. |
| Pre-bet audit | Unit-call fields absent today | Snapshot age | Re-quote hold | n/a | Add the 5.2 flags (shadow). |
| Post-mortem | 50% of missed ceilings had a PP point (CLA-432) | n/a | n/a | Log intermission state | Tag `MISS_PP_POINT`, `MISS_UNIT_SURPRISE`, `MISS_HOT_GAME_ONE_FROM_BUST`. |

---

## 6. Feature definitions

| Field | Definition |
|---|---|
| `pp1_proj` | Set of five letters-only, accent-folded, lower-case skater keys listed as PP1 on the latest DailyFaceoff page whose run `finished_at` is before the scheduled start (`dfo_<day>.jsonl`, CLA-243 parser). |
| `pp1_last` | Top five skaters by power-play seconds in the team's last game on disk (ESPN `powerPlayTimeOnIce`). |
| `pp1_class` | STAY (in both), PROMOTED (projected, not last), DEMOTED (last, not projected), OFF (neither), UNKNOWN (no page or no last unit). |
| `pp1_vacancy_n` | Number of `pp1_last` members not on tonight's dressed list. Pregame use needs the official lineup, so it is morning-skate news. |
| `pp1_page_lead_h` | (scheduled start − run `finished_at`) in hours. |
| `pp1_last_unit_gap` | Team games between the last unit game on disk and tonight. |
| `pp1_exposure_group` | `nhl:pp1:<slate>:<team>` for any player in `pp1_proj`. |
| `mid_first`, `mid_now` | Kalshi (bid+ask)/2 at selection and at placement. `mid_move_pp` = 100 × (`mid_now` − `mid_first`) on the leg side. |
| `book_open_p`, `book_now_p` | Devigged mean of US books' main-line over/under (one-sided alternates excluded), from the 5M featured or props snapshot. `book_move_pp` = 100 × (now − open). |
| `live_lambda` | λ solving P(Poisson(λ) ≤ k−1) = pregame `mid_now` for a NO "fewer than k" leg (50-step bisection on [0.0001, 8]). |
| `live_p` | P(Poisson(λ·f_rem) ≤ k−1−s), with `f_rem` = 2/3 after P1 and 1/3 after P2, and s = points so far. Null if s ≥ k. |
| `live_opp_pen_p12` | Opponent penalties in P1–P2, excluding fighting, misconducts, match penalties and shootout markers. Requires a new field in the live tape; not available today. |
| `live_one_from_bust` | k − s == 1 at an intermission. |

---

## 7. Prototype (Python, unexecuted)

```python
"""cla617_pp1_live_sharp_shadow.py — shadow-only NHL-05 integration lint.

Never places, never changes a probability or a stake. Writes one JSON row per leg.
Unexecuted: python3 was refused in the CLA-617 runner; parity reference is the jq in CLA-617_scripts/README.md.
"""
from __future__ import annotations
import math
from dataclasses import dataclass, asdict
from typing import Optional

STALE_PAGE_H = 36.0
QUOTE_MAX_AGE_MIN = 10.0
SNAPSHOT_MAX_AGE_MIN = 10.0
INJURY_HOLD_MIN = 20.0


def pois_cdf(lam: float, k: int) -> float:
    if k < 0:
        return 0.0
    term = math.exp(-lam)
    s = 0.0
    for i in range(k + 1):
        s += term
        term *= lam / (i + 1)
    return s


def implied_lambda(mid_no: float, k: int) -> float:
    """lambda such that P(Poisson(lambda) <= k-1) == mid_no, for a NO 'fewer than k' leg."""
    lo, hi = 1e-4, 8.0
    for _ in range(50):
        x = (lo + hi) / 2
        if pois_cdf(x, k - 1) > mid_no:
            lo = x
        else:
            hi = x
    return (lo + hi) / 2


def live_p(mid_no: float, k: int, pts_so_far: int, periods_done: int) -> Optional[float]:
    if pts_so_far >= k:
        return None  # leg already lost
    lam = implied_lambda(mid_no, k)
    f_rem = max(0.0, (3 - periods_done) / 3.0)
    return pois_cdf(lam * f_rem, k - 1 - pts_so_far)


def pp1_class(key: str, proj: Optional[set], last: Optional[set]) -> str:
    if proj is None or last is None:
        return "UNKNOWN"
    if key in proj and key in last:
        return "STAY"
    if key in proj:
        return "PROMOTED"
    if key in last:
        return "DEMOTED"
    return "OFF"


@dataclass
class ShadowRow:
    schema: str
    ts_utc: str
    slate: str
    ticker: str
    side: str
    threshold: int
    team: str
    player_key: str
    pp1_class: str
    pp1_exposure_group: Optional[str]
    pp1_page_lead_h: Optional[float]
    pp1_page_pre_start: Optional[bool]
    pp1_last_unit_gap: Optional[int]
    pp1_vacancy_n: Optional[int]
    kalshi_mid_first: Optional[float]
    kalshi_mid_now: Optional[float]
    kalshi_quote_age_min: Optional[float]
    mid_move_pp: Optional[float]
    book_open_p: Optional[float]
    book_now_p: Optional[float]
    book_move_pp: Optional[float]
    odds_snapshot_age_min: Optional[float]
    injury_requote_pending: bool
    phase: str                      # PREGAME | INT1 | INT2
    live_p: Optional[float]
    live_one_from_bust: Optional[bool]
    flags: list
    p_leg: Optional[float]          # always == kalshi_mid_now pregame; NHL-05 never shifts it
    action: str = "LOG_ONLY"
    applied: bool = False
    stake_usd_change: float = 0.0


def lint_leg(leg: dict, ctx: dict) -> dict:
    """leg: ticker, side, threshold, team, player_key, mid_first, mid_now, quote_ts_age_min,
    book_open_p, book_now_p, snapshot_age_min, phase, pts_so_far.
    ctx: slate, now_utc, pp1_proj{team:set}, pp1_last{team:set}, page_lead_h{team}, page_finished_before_start{team},
    last_unit_gap{team}, vacancy_n{team}, injury_out_ts_min_ago{team}."""
    t, k = leg["team"], leg["player_key"]
    proj = ctx["pp1_proj"].get(t) if ctx["page_finished_before_start"].get(t) else None
    cls = pp1_class(k, proj, ctx["pp1_last"].get(t))
    flags = []
    lead = ctx["page_lead_h"].get(t)
    if ctx["page_finished_before_start"].get(t) is False:
        flags.append("PP1_PAGE_POST_START")
    elif lead is not None and lead > STALE_PAGE_H:
        flags.append("STALE_PAGE")
    gap = ctx["last_unit_gap"].get(t)
    if gap is not None and gap >= 1:
        flags.append("STALE_LAST_UNIT")
    qa = leg.get("quote_ts_age_min")
    if qa is not None and qa > QUOTE_MAX_AGE_MIN:
        flags.append("REQUOTE")
    sa = leg.get("snapshot_age_min")
    if sa is not None and sa > SNAPSHOT_MAX_AGE_MIN:
        flags.append("STEAM_STALE")
    out_ago = ctx["injury_out_ts_min_ago"].get(t)
    hold = out_ago is not None and out_ago < INJURY_HOLD_MIN
    if hold:
        flags.append("INJURY_HOLD")
    lp, one = None, None
    if leg.get("phase") in ("INT1", "INT2") and leg["side"] == "no" and leg.get("mid_pregame") is not None:
        done = 1 if leg["phase"] == "INT1" else 2
        lp = live_p(leg["mid_pregame"], leg["threshold"], leg["pts_so_far"], done)
        one = (leg["threshold"] - leg["pts_so_far"]) == 1
        if one and leg["threshold"] >= 3:
            flags.append("LIVE_ONE_FROM_BUST_UNMODELED")
    mf, mn = leg.get("mid_first"), leg.get("mid_now")
    bo, bn = leg.get("book_open_p"), leg.get("book_now_p")
    row = ShadowRow(
        schema="cla617.nhl05.live_sharp.v1", ts_utc=ctx["now_utc"], slate=ctx["slate"],
        ticker=leg["ticker"], side=leg["side"], threshold=leg["threshold"], team=t, player_key=k,
        pp1_class=cls, pp1_exposure_group=(f"nhl:pp1:{ctx['slate']}:{t}" if proj and k in proj else None),
        pp1_page_lead_h=lead, pp1_page_pre_start=ctx["page_finished_before_start"].get(t),
        pp1_last_unit_gap=gap, pp1_vacancy_n=ctx["vacancy_n"].get(t),
        kalshi_mid_first=mf, kalshi_mid_now=mn, kalshi_quote_age_min=qa,
        mid_move_pp=(None if mf is None or mn is None else round(100 * (mn - mf), 2)),
        book_open_p=bo, book_now_p=bn,
        book_move_pp=(None if bo is None or bn is None else round(100 * (bn - bo), 2)),
        odds_snapshot_age_min=sa, injury_requote_pending=hold, phase=leg.get("phase", "PREGAME"),
        live_p=lp, live_one_from_bust=one, flags=flags, p_leg=mn,
    )
    return asdict(row)


def lint_ticket(rows: list) -> dict:
    """Same-unit exposure lint (CLA-338): opposite-side legs in one projected unit are flagged."""
    groups: dict = {}
    for r in rows:
        g = r.get("pp1_exposure_group")
        if g:
            groups.setdefault(g, set()).add(r["side"])
    opposite = sorted(g for g, sides in groups.items() if len(sides) > 1)
    return {"schema": "cla617.nhl05.ticket.v1", "n_groups": len(groups),
            "opposite_side_groups": opposite,
            "flags": (["PP1_UNIT_OPPOSITE_SIDES"] if opposite else []),
            "action": "LOG_ONLY", "applied": False, "stake_usd_change": 0.0}
```

Parity targets for a test file are the golden values in `CLA-617_scripts/README.md`. For example, `implied_lambda(0.86, 2)` must return 0.654 and `live_p(0.86, 2, 0, 2)` must return 0.9794. That matches row 1 of `live617.jsonl` (`KXNHLPTS-26DEC03BUFCGY-BUFJDOAN91-2`) and a hand check: e^−0.654 × 1.654 = 0.860; e^−0.218 × 1.218 = 0.979. Aggregate checks: 1,713 alive at the 2nd intermission, mean `pl2` 0.912.

---

## 8. Shadow-output schema

Pregame and intermission rows go to `research/live_tracker/shadow/nhl05_live_sharp_<slate>.jsonl` (proposed path, not created). The fields are as in `ShadowRow`:

```
{schema: "cla617.nhl05.live_sharp.v1", ts_utc, slate, ticker, side, threshold, team, player_key,
 pp1_class: STAY|PROMOTED|DEMOTED|OFF|UNKNOWN, pp1_exposure_group, pp1_page_lead_h, pp1_page_pre_start,
 pp1_last_unit_gap, pp1_vacancy_n, kalshi_mid_first, kalshi_mid_now, kalshi_quote_age_min, mid_move_pp,
 book_open_p, book_now_p, book_move_pp, odds_snapshot_age_min, injury_requote_pending,
 phase: PREGAME|INT1|INT2, live_p, live_one_from_bust,
 flags: [PP1_PAGE_POST_START, STALE_PAGE, STALE_LAST_UNIT, REQUOTE, STEAM_STALE, INJURY_HOLD, LIVE_ONE_FROM_BUST_UNMODELED],
 p_leg, action: "LOG_ONLY", applied: false, stake_usd_change: 0}
```

Each ticket row: `{schema: "cla617.nhl05.ticket.v1", ticket_id, n_groups, opposite_side_groups, flags, action: "LOG_ONLY", applied: false, stake_usd_change: 0}`.

Each post-mortem row, written after settlement: `{schema: "cla617.nhl05.pm.v1", ticker, hit, pp1_class, realised_on_unit, had_pp_point, miss_class: MISS_PP_POINT|MISS_UNIT_SURPRISE|MISS_HOT_GAME_ONE_FROM_BUST|MISS_OTHER|HIT}`.

---

## 9. Promotion criteria, multiple-testing ledger and limits

**Promotion criteria** (all required, then Blaine's explicit yes):
1. A registered rule, written before data collection, counted in the multiple-testing ledger.
2. **Pregame rules** are scored against the last pregame Kalshi **mid** (not the ask). **Live rules** are scored against a captured in-game Kalshi NHL prop mid, which does not exist yet: the capture must be built first, and the live state needs NHL strength and penalty fields.
3. At least 30 games and 150 first-observation legs out of sample, chronological walk-forward, both halves the same sign, game-clustered forward t ≥ 3.0, and a Brier gain over the mid.
4. Paper test on single contracts first. The Dec 27+ holdout stays untouched until the rule is frozen.
5. A rule may only re-rank or flag. It may not drop supply unless it beats random drops of the same size on ticket rescues (the CLA-432 control).

**This brief's ledger entry:** about 89 cells:
- 16 intraday class cells, 4 move-size cells, 8 book cells, 10 vacancy cells;
- about 49 live cells (overall, class, whistle, PP goal, rung × state, halves, slopes, 1st intermission, price bands);
- 2 walk-forward fits.

0 reached forward t ≥ 3. The largest effects were |t| about 1.6 (book STAY YES +8.3 ± 5.1) and 1.4 (live PP1 × op 4+, −5.5 ± 4.0; PP1 p_live 85–95, −4.6 ± 3.2).

**Shadow leads, not promoted:**
- S617-1: PP1 × opponent 4+ penalties by the 2nd intermission makes the live re-price too high (−5.5 ± 4.0). It needs live NHL prop quotes and penalty fields to test.
- S617-2: incumbents' YES 1+ point beats the book close (+8.3 ± 5.1), repeating the CLA-338 lead. It is not placeable on Kalshi (no `*PROT`) and too weak for Dabble.
- S617-3: the one-from-bust trap for any future live model (−20.9 ± 8.7 on 24 legs).

**Limits:**
- The tracked Kalshi panel covers 11 dates (Dec 3–17) and 77 games.
- The book overlap is 3 dates and 22 games.
- Vacancy has 12 games.
- The live mechanism has 88 games with no live quotes.
- Penalty types are parsed from ESPN play text, and coincidental minors are not netted out.
- Book closes may be later than our last Kalshi quote (CLA-284), which biases T3 toward finding steam. None was found.
- The Odds API archive holds props only at open and close, so intraday sharp prop latency cannot be measured. Measuring it would need live 5M capture at a 10-minute cadence on NHL points props, budgeted from the 1.5–2.6M monthly credits reserved for live sharp capture (`research/odds_api_backfill/PLAN.md:30`).

**Recommended next steps (research only):**
1. Add NHL `situationCode`-derived strength and penalty counts to `live_state_v1`, and capture in-game Kalshi NHL points quotes at intermissions. Without both, no live PP1 rule can ever be scored.
2. Re-capture the DailyFaceoff page after morning skate (about 11 AM PT) as well as the night before, so `pp1_class` reflects confirmed units. T2 says the market does not react, so this is for post-mortem accuracy, not edge.
3. Keep NHL-05 retired as a selector. Carry only the exposure group, the staleness flags and the post-mortem miss classes.
