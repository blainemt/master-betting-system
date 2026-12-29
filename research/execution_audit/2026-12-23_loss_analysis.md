# Loss analysis, slate 2026-12-23 (FINAL — all 25/25 fills settled)

Generated Dec 24 2026 ~9:52 AM PT from `research/execution_audit/2026-12-23.json` and `research/execution_audit/2026-12-23_leg_grades.json` (public Kalshi markets API, read-only; `grade_legs.py` updated to retry transient SSL/network timeouts).

Final status: **25/25 graded fills settled LOST (-$30.64 total staked)**. Leg grading coverage: **1,133/1,263 legs graded** (15 scalar voids; 115 ungraded solely on the 8 legacy `D22_*` tickets whose markets are missing/unreturned, 0 ungraded across all 17 `D23*` Bet Placer tickets).

## 1. Final leg-level hit rate vs ask

| slice | n graded | hit rate | mean side_ask | hit - ask |
|---|---:|---:|---:|---:|
| All graded legs (ticket-weighted) | 1,098 | 87.52% | 90.24% | -2.72 pp |
| Pregame legs (ticket-weighted) | 825 | 87.64% | 90.44% | -2.80 pp |
| Live legs (ticket-weighted; interim for H27 due Jan 11) | 273 | 87.18% | 89.66% | -2.48 pp |
| **Unique pregame legs (overall)** | **604** | **87.75%** | **90.23%** | **-2.48 pp** |
| Unique pregame — `no_model` (`model_p is None`) | 132 | 77.27% | 84.07% | **-6.80 pp** |
| Unique pregame — `model >= ask` | 210 | 89.05% | 90.01% | -0.96 pp |
| Unique pregame — `model < ask` | 262 | 91.98% | 93.50% | -1.52 pp |
| Unique pregame — `YES_REG` | 40 | 72.50% | 83.32% | **-10.82 pp** |
| Unique pregame — `YES_PROT` (interim for H28 due Jan 1) | 170 | 84.71% | 90.69% | **-5.98 pp** |
| Unique pregame — `NO_REG` | 394 | 90.61% | 90.73% | **-0.12 pp** |

## 2. Missed legs by wave (25/25 settled NO)

### A. Legacy scripts (`place_four_80.py`, `place_lock_set.py`) — 8/8 settled NO, -$7.84
Every leg on these 8 tickets had **`model_p = None`** (unmodeled filler) and every ticket failed the 0.85 `fill/fair` requote target (median 0.347 on `place_four_80.py`, 0.568 on `place_lock_set.py`).
- `D22_P80_100` (28L, ff 0.346): 4 misses (all `no_model`, 2 PROT).
- `D22_P80_250` (33L, ff 0.532): 9 misses (all `no_model`, 4 PROT).
- `D22_P80_500` (37L, ff 0.349): 7 misses (all `no_model`, 1 PROT).
- `D22_P80_1000` (42L, ff 0.231): 4 misses (all `no_model`, 1 PROT).
- `D22_LOCK_100` (36L, ff 0.688): 7 misses (all `no_model`, 1 PROT).
- `D22_LOCK_250` (49L, ff 0.738): 6 misses (all `no_model`, 3 PROT).
- `D22_LOCK_500` (47L, ff 0.447): 3 misses (all `no_model`, 1 PROT).
- `D22_LOCK_1000` (52L, ff 0.210): 8 misses (all `no_model`, 2 PROT).

**Why they missed & rule:** Unmodeled ~0.80–0.85 ask legs hit only 77.27% vs 84.07% ask (-6.80 pp), compounded by severe maker haircuts (0.21–0.74). Requiring a calibrated `model_p` on every leg plus the 0.85 `fill/fair` requote target blocks all 8 tickets.

### B. BP-54 Protected Picks wave (`D23_LOCK_A/B`, `D23_LAD_100/250/500`) — 5/5 settled NO, -$6.41
Execution was strong on 4/5 (`fill/fair` 0.975, 1.077, 0.977, 0.861; `D23_LAD_500` was 0.605).
- `D23_LOCK_A` (14L, ff 0.975, 2 misses, both `model >= ask`): `LACKSANDERS4-15` PTS NO (0.88 vs 0.927), `WASASARR20-3` 3PT NO (0.84 vs 0.873).
- `D23_LOCK_B` (38L, ff 1.077, 4 misses, all `model >= ask`): `OKCIHARTENSTEIN55-6` AST NO (0.83 vs 0.856), `ATLLDORT0-20` PTS NO (0.91 vs 0.930), `UTAJNURKIC30-4` REB YES PROT (0.93 vs 0.949), `PORSCISSOKO91-3` 3PT NO (0.86 vs 0.872).
- `D23_LAD_100` (59L, ff 0.977, 7 misses, all `model >= ask`): `LALLDONCIC77-25` PTS YES PROT (0.87 vs 0.919), `CHARKALKBRENNER11-4` AST NO (0.92 vs 0.947), `ATLZEJIOFOR20-8` REB NO (0.89 vs 0.916), `LACKSANDERS4-4` 3PT NO (0.92 vs 0.937), `LACMSTRUSSF-8` REB NO (0.91 vs 0.921), `ORLNVUCEVIC9-3` 3PT NO (0.86 vs 0.961), `ATLLDORT0-8` REB NO (0.94 vs 0.954).
- `D23_LAD_250` (96L, ff 0.861, **2 misses — BOTH `model < ask`**): `CHACANDERSON5-6` AST NO (0.96 vs 0.956), `LACBLOPEZ11-5` 3PT NO (0.97 vs 0.955).
- `D23_LAD_500` (128L, ff 0.605, 5 misses, all `model >= ask`): `DALCMARTIN16-4` 3PT NO (0.93 vs 0.938), `BOSJWALSH27-6` REB NO (0.88 vs 0.887), `CHANREID0-5` 3PT NO (0.92 vs 0.924), `ORLNVUCEVIC9-3` 3PT NO (0.86 vs 0.961), `UTALMARKKANEN23-30` PTS NO (0.93 vs 0.953).

**Why they missed & signal:** Structural NO-side fat-tail overconfidence, not variance — **18 of 20 missed instances (90%) were NO-side legs**, led by **8x 3PT NO** (`WASASARR20-3`, `PORSCISSOKO91-3`, `LACKSANDERS4-4`, `ORLNVUCEVIC9-3` x2 at 96.1% model vs 86% ask, `LACBLOPEZ11-5`, `DALCMARTIN16-4`, `CHANREID0-5`) and **3x AST NO** (`OKCIHARTENSTEIN55-6`, `CHARKALKBRENNER11-4`, `CHACANDERSON5-6`), plus 2x `YES PROT`. That aligns with `FBQ-409` (`NO_ORIG` -> `YES_ALT_BOTH` bust-rate cut) and `BP-59` (`ba69736a6`) vetoing `KXNBA3PT NO >= 80c`. In addition, **both** of `D23_LAD_250`'s only 2 misses violated `model_p >= ask`, and `D23_LAD_500` missed the 0.85 `fill/fair` requote target.

### C. Late pregame wave (`D23L_100/250/500/1000`) — 4/4 settled NO, -$5.95
1/4 cleared 0.85 `fill/fair` (`D23L_250` at 0.864; others 0.797, 0.275, 0.297).
- `D23L_100` (54L, ff 0.797, 5 misses): 3/5 had `model < ask`, 2 PROT (`LALLDONCIC77-25`, `GSWGSANTOS15-5`).
- `D23L_250` (62L, ff 0.864, 4 misses): 3/4 had `model < ask`, 2 PROT (`GSWYLENDEBORG1-10`, `MINADOSUNMU13-1`).
- `D23L_500` (66L, ff 0.275, 11 misses): **8/11 had `model < ask`** and **10/11 were `YES PROT`**!
- `D23L_1000` (73L, ff 0.297, 8 misses): **6/8 had `model < ask`**, 2 PROT.

**Summary:** **20 of 28 misses (71.4%) had `model_p < side_ask`**, and **16 of 28 (57.1%) were `YES PROT`**.

### D. In-game live wave (`D23_LIVE_50/150/500/1000`) — 4/4 settled NO, -$4.45
0/4 cleared 0.85 `fill/fair` (0.445–0.724).
- `D23_LIVE_50` (41L, ff 0.724, 7 misses): 4/7 `model < ask`.
- `D23_LIVE_150` (46L, ff 0.485, 4 misses): 2/4 `model < ask`, 1 PROT.
- `D23_LIVE_500` (54L, ff 0.445, 6 misses): 4/6 `model < ask`, 3 PROT.
- `D23_LIVE_1000` (56L, ff 0.470, 6 misses): 2/6 `model < ask`, 2 PROT.

**Summary:** **12 of 23 misses (52.2%) had `model_p < side_ask`**, and live legs overall hit 87.18% vs 89.66% ask (-2.48 pp, n=273).

### E. Late-night wave (`D23N_100/250/500/1000`) — 4/4 settled NO, -$5.99
0/4 cleared 0.85 `fill/fair` (0.541–0.695).
- `D23N_100` (35L, ff 0.620, 7 misses): pre-BP-59 logging gap left per-leg `side_ask`/`model_p` missing (BP-59 backfilled quote price 0.0330 and quote age 7.1s).
- `D23N_250` (36L, ff 0.605, 5 misses): **4/5 `model < ask`**, 1 PROT.
- `D23N_500` (38L, ff 0.695, 5 misses): **3/5 `model < ask`**, 2 PROT.
- `D23N_1000` (43L, ff 0.541, 8 misses): 3/8 `model < ask`.

**Summary:** On the 3 logged tickets (`D23N_250/500/1000`), **10 of 18 misses (55.6%) had `model_p < side_ask`**, and 0/4 tickets cleared 0.85 `fill/fair`.

## 3. Rules & OOS Tests to Validate Fixes
1. **Strict `model_p >= side_ask` gate (already wired in BP-59 `ba69736a6`):** Would have blocked 71% of misses on `D23L`, 52% on `D23_LIVE`, 56% on `D23N_250..1000`, and 2/2 misses on `D23_LAD_250`. **Preregistered OOS test: H23 (scores on or after Dec 25, 2026).**
2. **Exclude `YES_PROT` / test `YES_PROT` mispricing:** Unique pregame `YES_PROT` legs hit 84.71% vs 90.69% ask (**-5.98 pp**, n=170), vs `NO_REG` at 90.61% vs 90.73% (-0.12 pp, n=394). **Preregistered OOS test: H28 (scores on or after Jan 1, 2027).**
3. **Live-leg mispricing & 0.85 `fill/fair` enforcement:** 0/8 fills on `D23_LIVE` and `D23N` cleared 0.85 `fill/fair`, giving up $12.13 in EV vs posted quotes on Dec 23 alone. **Preregistered OOS test: H27 (scores on or after Jan 11, 2027).**
4. **No unmodeled (`model_p is None`) filler legs:** `no_model` legs hit 77.27% vs 84.07% ask (-6.80 pp, n=132).
