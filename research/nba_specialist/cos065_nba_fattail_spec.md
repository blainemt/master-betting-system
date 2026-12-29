# CoS-065 Track 1B — NBA Fat-Tail Taxonomy & Hard Exclusion Rules Spec

**Owner:** NBA Specialist  
**Date:** 2026-12-23 (PT)  
**Scope:** NBA domain autopsy of `>= 80%` / `>= 90%` busted legs (YES & NO sides), causal fat-tail failure taxonomy, zero-leakage feature specs, and candidate pregame hard exclusion rules for immediate OOS testing by Matchup Engineer & Model Researcher.  
**Constraints verified:** 0 live wiring; 0 protected DBs touched; all statistics verified from on-disk JSON/JSONL logs (`data/real_kalshi_combos.jsonl`, `research/nba_specialist/forward_logger/logs/2026-12-{17..23}/*`, `research/nba_specialist/forward_logger/replay_lowalt/2026-12-{03..13}/*`, `research/nba_specialist/forward_logger/data/hist_box.jsonl`) and public ESPN summary API.

---

## 1. Tonight's Dec 23 Case Studies (CHA @ ORL, Event `401910173`)

Both tonight's flagship `4+ AST NO` busts came from the **same Charlotte Hornets roster** at Orlando (`CHA @ ORL`, closing line `ORL -3.5`, closing total `208.5`, tip `4:00 PM PT`). By `8:54` left in Q3 (`CHA 69, ORL 66`), **both players already had 5 assists** and had shattered `4+ AST NO` before playing 18 minutes.

### 1.1 `Ryan Kalkbrenner 4+ AST NO` (`KXNBAAST-26DEC23CHAORL-CHARKALKBRENNER11-4`)

| Field | Value (Verified Pre-Tip & Live) |
|---|---|
| **Real Ticket Exposure** | Placed on Dec 23 Kalshi combo `0c9b3a62` (`100x`, `0.80` floor) at `ask=0.92, bid=0.91, raw_model_p=0.9474, cal_p=0.9236` |
| **Forward-Logger Snapshots** | `adhoc` (12:50 PT): ask `0.92`, cal `0.9236`; `T-90` (14:35 PT): ask `0.93`, cal `0.9323`; `T-60` (15:00 PT): ask `0.91`, cal `0.9149`; `T-5` (15:45 PT, `10.5 min` to tip): ask `0.92`, bid `0.90`, `raw=0.9474`, `cal=0.9236` |
| **Pregame Lineup & Minutes** | `is_starter=True (confirmed)` via `nba.com_daily_lineups` & RotoWire at `T-5`, yet model **`proj_min=18.67`** |
| **CHA Team Injuries (T-5)** | **Moussa Diabate OUT** (`28.71 proj_min`, primary center), **PJ Hall OUT** (`5.80 proj_min`), Kon Knueppel OUT (`6.0m`), Michael Ajayi OUT (`12.0m`), Kylan Boswell OUT (`12.0m`) |
| **2026-27 Prior Game Log (`hist_box.jsonl`)** | `N=27` games played (`3` starts, `24` bench), `mean_min=18.0`, `mean_AST=1.296`, `var=1.320`, `Fano=1.018`, `AST/36=2.59`, `max_AST=4`, `P(AST>=4)=1/27 (3.7%)`, `L10=0/10`, dist=`{0:8, 1:9, 2:5, 3:4, 4:1}`, `flag_trap_miss_gt15=False` |
| **Starter vs Bench Split (Prior)** | **As starter (`n=3`): `27.3 min/g`** (`1.33 AST`) vs **Off bench (`n=24`): `16.8 min/g`** (`1.29 AST`). Last 4 games (Dec 16-21) already ramped to `21, 26, 17, 26` min (`22.5 min/g`). |
| **Dec 23 Live Box Score (`8:54 Q3`)** | `[S] 17 MIN, 4 PTS, 4 REB, 5 AST, 2-3 FG, 0 TO, 1 PF` (**4 AST reached in 14 min by early Q3; 5 AST by 17 min**) |

**Exact Causal Mechanism (Mode 4 Starter Promotion + Mode 1 Non-Linear Discrete Tail):**
1. **Stale bench minutes under confirmed starter promotion:** With CHA's primary center Moussa Diabate (`28.7m`) and backup big PJ Hall OUT, Kalkbrenner was confirmed as the starting center at `T-5`. His prior starter average was `27.3 min` (`+10.5 min` over his bench average), yet the model still priced `4+ AST NO` off a stale **`proj_min = 18.67`**.
2. **Non-linear Poisson/NegBin right-tail explosion on low-count AST:** At `mean = 1.30` (`Fano = 1.018`), pure `Poisson(1.30)` gives `P(AST >= 4) = 4.31%` (matching `raw_model_p = 0.9474` / `5.26%` bust prob). Simply scaling his `2.59 AST/36` to a `27 min` starter workload lifts `mean` from `1.30 -> 1.94` (`+0.64 AST`), which **triples** `P(AST >= 4)` to **`13.22%`** under pure Poisson and **`15.67%`** under NegBin (`Fano = 1.35`). Furthermore, `P(AST >= 3)` was already `5/27 = 18.5%` — one extra high-post handoff/kickout in a starter role turns a 92c lock into a ~15% bust risk.
3. **Caught pregame by:** **Rule R3** (`NO & is_starter=True & prior_start_rate < 0.50`; Kalkbrenner was `3/27 = 11.1%`).

---

### 1.2 `Christian Anderson Jr. 4+ AST NO` (`KXNBAAST-26DEC23CHAORL-CHACANDERSON5-4`)

| Field | Value (Verified Pre-Tip & Live) |
|---|---|
| **Forward-Logger Snapshots** | `adhoc` (12:50 PT): ask `0.79`, bid `0.76`, raw `0.7908`, cal `0.7901`; `T-90` (14:35 PT): ask `0.81`, bid `0.77`, cal `0.8075`; `T-60` (14:50 PT): ask `0.79`, bid `0.78`, cal `0.7901` |
| **Related Dec 23 Ticket** | `6+ AST NO` (`CHACANDERSON5-6`) was also placed on real combo `8b74b902` (`250x`, `0.80` floor) at `ask=0.96, cal_p=0.96, is_lock=True` |
| **Pregame Lineup & Minutes** | `is_starter=False (bench)`, `proj_min=17.54` |
| **2026-27 Prior Game Log (`hist_box.jsonl`)** | `N=27` games played (all bench), `mean_min=16.3`, `mean_AST=2.296`, `var=3.542`, **`Fano=1.542`**, **`AST/36=5.08`**, **`max_AST=8`**, **`P(AST>=4)=6/27 (22.2%)`**, `L10=2/10 (20.0%)`, dist=`{0:4, 1:6, 2:8, 3:3, 4:3, 5:1, 6:1, 8:1}`, **`flag_trap_miss_gt15=True`** |
| **Dec 23 Live Box Score (`8:54 Q3`)** | `[B] 14 MIN, 2 PTS, 2 REB, 5 AST, 1-3 FG, 0 TO, 2 PF` (**5 AST in 14 min — busted `4+ AST NO` easily and 1 AST from busting the 96c `6+ AST NO` lock!**) |

**Exact Causal Mechanism (Mode 1 Overdispersed High-Rate Guard Tail + Already-Flagged Empirical Trap):**
1. **High AST/36 + heavy overdispersion (`Fano = 1.542`):** Anderson Jr. is a true bench playmaker (`5.08 AST/36`, `max = 8`). His assist distribution is severely right-skewed (`var/mean = 1.542`). Under Poisson(`2.30`), `P(AST >= 4) = 20.07%` and `P(AST >= 6) = 3.00%`. Under empirical Negative Binomial (`mean = 2.30, Fano = 1.54-1.70`), `P(AST >= 4) = 22.3%-22.8%` (matching his exact `22.2%` empirical bust rate!) and `P(AST >= 6) = 6.3%-7.1%` (more than **double** the Poisson tail and well above the `4%` implied by Kalshi's `96c` ask!).
2. **Pre-existing trap flag ignored:** `flag_trap_miss_gt15` was ALREADY `True` pregame (`hist_miss_rate = 0.2222`, `L10 = 0.20`).
3. **Caught pregame by:** **Rule R1** (`emp_bust = 22.2% >= 15%`), **Rule R2** (`NO 4+ AST` with `hit_ge_thr_l10 >= 1` and `AST/36 = 5.08 >= 3.5`), AND **Rule R7** (`AST/3PM & Fano >= 1.5 & hit_ge_thr_l10 >= 1`).

---

## 2. Historical NBA `>= 80%` / `>= 90%` Bust Autopsy (YES & NO Sides)

### 2.1 Real Kalshi Tickets (`data/real_kalshi_combos.jsonl`)

Across all finalized NBA legs in `real_kalshi_combos.jsonl`, there are **7,625 ticket-leg occurrences** representing **4,406 unique `(market_ticker, side)` legs**.

- **Unique legs `ask >= 0.80`:** `N = 3,162`, `340 busts` (`10.75%` vs `10.89%` implied). At `ask >= 0.90`: `N = 1,608`, `118 busts` (`7.34%` vs `7.33%`).
- **Ticket-leg occurrences `ask >= 0.80`:** `N = 5,618`, `593 busts` (`10.56%` vs `10.58%`). At `ask >= 0.90`: `N = 3,048`, `247 busts` (`8.10%` vs `7.32%`, **`+0.78 pp` excess** — repeat exposure concentrates on busted legs!).
- **Unique legs `cal_p >= 0.90`:** `N = 747`, `67 busts` (`8.97%` vs `7.42%` cal implied, **`+1.55 pp` excess**). At `cal_p >= 0.95`: NO `17.65%` vs `3.53%` (`N=17, +14.12 pp`); YES `7.81%` vs `3.62%` (`N=64, +4.19 pp`).

#### Real Combos — Unique NBA Legs (`ask >= 0.80`) by Side x Stat

| Side | Stat | N (Unique) | Busts | Actual Bust % | Implied Bust % (`1-ask`) | Excess Bust | Ticket Occurrences Bust % (Excess) |
|---|---|---:|---:|---:|---:|---:|---|
| **NO** | **AST** | 231 | 31 | **13.42%** | 9.83% | **+3.59 pp** | 13.00% (+3.42 pp, N=377) |
| **NO** | **PTS** | 376 | 40 | 10.64% | 10.70% | -0.06 pp | 9.38% (-0.75 pp, N=661) |
| **NO** | **REB** | 311 | 29 | 9.32% | 10.57% | -1.24 pp | 10.72% (+0.36 pp, N=541) |
| **NO** | **3PM** | 367 | 31 | 8.45% | 9.54% | -1.10 pp | 8.65% (-0.89 pp, N=682) |
| **NO** | **SPREAD** | 93 | 12 | 12.90% | 14.44% | -1.54 pp | 11.88% (-1.53 pp, N=160) |
| **NO** | **COMBO_STAT** | 13 | 3 | 23.08% | 15.15% | +7.92 pp | 23.81% (+9.48 pp, N=21) |
| **YES** | **PTS** | 228 | 36 | **15.79%** | 11.93% | **+3.86 pp** | **16.97% (+5.43 pp, N=442)** |
| **YES** | **AST** | 268 | 34 | **12.69%** | 10.47% | **+2.22 pp** | **13.18% (+2.98 pp, N=516)** |
| **YES** | **3PM** | 312 | 34 | 10.90% | 12.10% | -1.21 pp | 10.63% (-0.91 pp, N=536) |
| **YES** | **REB** | 621 | 54 | 8.70% | 10.21% | -1.52 pp | 8.00% (-1.99 pp, N=1125) |
| **YES** | **COMBO_STAT** | 18 | 5 | 27.78% | 12.50% | +15.28 pp | 27.03% (+14.86 pp, N=37) |

#### Real Combos — Unique NBA Legs (`ask >= 0.80`) by Side x Price Band

| Side | Band | N | Busts | Actual Bust % | Implied Bust % | Excess Bust |
|---|---|---:|---:|---:|---:|---:|
| **NO** | **80-85c** | 208 | 45 | **21.63%** | 17.85% | **+3.78 pp** (+5.57 pp on occ.) |
| **NO** | 85-90c | 509 | 61 | 11.98% | 12.75% | -0.76 pp |
| **NO** | 90-95c | 716 | 51 | 7.12% | 7.91% | -0.79 pp |
| **NO** | 95c+ | 106 | 4 | 3.77% | 4.00% | -0.23 pp (+1.55 pp on occ.) |
| **YES** | 80-85c | 346 | 59 | 17.05% | 17.77% | -0.71 pp |
| **YES** | 85-90c | 491 | 57 | 11.61% | 12.85% | -1.24 pp |
| **YES** | **90-95c** | 631 | 56 | **8.87%** | 8.04% | **+0.83 pp** (+2.18 pp on occ.) |
| **YES** | 95c+ | 155 | 7 | 4.52% | 3.96% | +0.55 pp |

**Notable Structural / Repeat Real-Ticket Busts:**
- **Single-game pace/OT NO massacre (`26DEC16 LAL@MIN`):** Austin Reaves `5+ 3PM NO` (92c, 6 tix -> 5), `8+ REB NO` (92c, 5 tix -> 10), `35+ PTS NO` (86c, 5 tix -> 35); Ayo Dosunmu `8+ REB NO` (94c, 4 tix -> 10); Trey Lyles `4+ 3PM NO` (93c, 4 tix -> 4). Correlated game-script explosion killed 24 ticket-legs in one game.
- **High-priced `AST NO` ceiling spikes:** Isaiah Joe `6+ AST NO` (`26DEC10 DET@PHI`, 94c, 6 tix -> 8 AST); Brook Lopez `4+ AST NO` (`26NOV15 CHA@LAC`, 94c, 2 tix -> 6 AST — direct historical twin of Kalkbrenner); Kevin Huerter `6+ AST NO` (`26DEC18 CLE@DET`, 94c -> 6 AST).
- **High-priced `YES` floor collapses:** Jayson Tatum `15+ PTS YES` (`26DEC11 SAS@BOS`, 92c, 10 tix -> 14 PTS) & `1+ 3PM YES` (93c, 6 tix -> 0); Brandon Ingram `2+ AST YES` (88c, 8 tix -> 0) & `10+ PTS YES` (93c, 7 tix -> 6) on `26DEC21 DEN@LAC`; Ayo Dosunmu `10+ PTS YES` (94c, 5 tix -> 7) & `2+ AST YES` (91c, 6 tix -> 1) on `26DEC21 PHX@MIN`; Austin Reaves `1+ 3PM YES` (94c, 6 tix -> 0) on `26DEC21 IND@LAL`.

---

### 2.2 Dec 3-22 Settled Prop Universe (`N = 18,230` Pre-Tip Graded Legs)

Combining `replay_lowalt/2026-12-{03..13}/graded_ladder.jsonl` (`6,574` legs) and `logs/2026-12-{17,18,21,22}/graded_ladder.jsonl` (`11,656` pre-tip legs):
- **`ask >= 0.80` pool:** `N = 7,477`, `891 busts` (**`11.92%`** vs `10.49%` ask implied = **`+1.43 pp` excess**; `+0.16 pp` vs `cal_p`).
- **`ask >= 0.90` pool:** `N = 3,736`, `269 busts` (**`7.20%`** vs `5.78%` ask implied = **`+1.42 pp` excess**, i.e., **+24.6% relative excess bust rate**!).
- **`cal_p >= 0.80` pool:** `N = 6,559`, `798 busts` (**`12.17%`** vs `10.86%` ask implied = **`+1.31 pp`**; vs `11.35%` cal implied = **`+0.82 pp`**). On the **NO side (`cal_p >= 0.80`, `N=4,467`)**, EVERY single stat busts above `cal_p` by `+1.09 pp` to `+1.40 pp` (overall **`+1.23 pp`** vs `cal_p`, **`+1.69 pp`** vs `ask`).

#### Dec 3-22 Graded Props (`ask >= 0.80`) — Stat x Side

| Side | Stat | N | Busts | Actual Bust % | Exp (`1-ask`) | Excess vs Ask | Exp (`1-cal`) | Excess vs Cal | `>=90c` Excess vs Ask |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **YES** | **PTS** | 507 | 75 | 14.79% | 13.99% | +0.80 pp | 14.85% | -0.06 pp | **+3.93 pp** (12.20% vs 8.27%, N=123) |
| **YES** | **REB** | 861 | 111 | 12.89% | 11.49% | **+1.40 pp** | 12.50% | +0.40 pp | +0.16 pp (N=387) |
| **YES** | **AST** | 463 | 55 | 11.88% | 10.60% | **+1.28 pp** | 11.57% | +0.31 pp | **+2.61 pp** (8.77% vs 6.17%, N=228) |
| **YES** | **3PM** | 480 | 63 | 13.12% | 13.38% | -0.26 pp | 13.89% | -0.77 pp | **+1.65 pp** (9.72% vs 8.08%, N=144) |
| **NO** | **PTS** | 1,248 | 148 | 11.86% | 10.53% | **+1.33 pp** | 11.33% | +0.53 pp | **+2.19 pp** (8.41% vs 6.22%, N=630) |
| **NO** | **REB** | 1,175 | 146 | 12.43% | 10.38% | **+2.04 pp** | 11.13% | **+1.29 pp** | **+1.80 pp** (7.54% vs 5.74%, N=597) |
| **NO** | **AST** | 1,162 | 128 | 11.02% | 8.86% | **+2.16 pp** | 10.86% | +0.16 pp | **+1.22 pp** (5.78% vs 4.56%, N=692) |
| **NO** | **3PM** | 1,581 | 165 | 10.44% | 9.16% | **+1.28 pp** | 10.96% | -0.53 pp | +0.69 pp (5.78% vs 5.09%, N=935) |

#### Dec 3-22 Graded Props — Worst Stat x Side x Price-Band Fat-Tail Pockets

| Cell | N | Busts | Actual Bust % | Exp (`1-ask`) | Excess vs Ask | Excess vs Cal |
|---|---:|---:|---:|---:|---:|---:|
| **NO AST 80-85c** | 216 | 52 | **24.07%** | 17.80% | **+6.28 pp** | **+5.85 pp** |
| **YES PTS 90-95c** | 116 | 15 | **12.93%** | 8.51% | **+4.42 pp** | **+3.77 pp** |
| **NO PTS 95c+** | 242 | 18 | **7.44%** | 3.29% | **+4.15 pp** | **+3.25 pp** |
| **NO REB 95c+** | 279 | 19 | **6.81%** | 3.10% | **+3.71 pp** | **+2.64 pp** |
| **YES REB 80-85c** | 214 | 46 | **21.50%** | 17.94% | **+3.56 pp** | **+2.97 pp** |
| **YES AST 90-95c** | 128 | 15 | **11.72%** | 8.19% | **+3.53 pp** | **+2.74 pp** |
| **YES 95c+ (all)** | 217 | 15 | **6.91%** | 3.57% | **+3.34 pp** | **+2.06 pp** |
| **NO 4+ AST (all >=80c)** | 337 | 45 | **13.35%** | 10.81% | **+2.55 pp** | — |
| **NO 3+ 3PM (all >=80c)** | 362 | 49 | **13.54%** | 11.90% | **+1.63 pp** | — |

#### Dec 3-22 Context Buckets (Strictly Prior Features & Pregame/Game Context, `ask >= 0.80`)

| Side | Context Bucket | N | Busts | Actual Bust % | Exp (`1-ask`) | Excess Bust |
|---|---|---:|---:|---:|---:|---:|
| **NO** | **OT game (`is_ot=True`)** | 109 | 21 | **19.27%** | 10.44% | **+8.83 pp** |
| **NO** | **High closing total `>= 235` (live)** | 76 | 10 | **13.16%** | 8.28% | **+4.88 pp** |
| **NO** | **Prior empirical bust `>= 15%` (`prior_n>=5`)** | 1,371 | 248 | **18.09%** | 13.91% | **+4.18 pp** |
| **NO** | **Hit `>= thr` in L10 `>= 2x`** | 1,545 | 255 | **16.50%** | 13.34% | **+3.17 pp** |
| **NO** | **L5 minutes surge `>= +5 min`** | 353 | 43 | **12.18%** | 9.36% | **+2.82 pp** |
| **NO** | **Starter promotion (`is_starter & prior_sr<0.5`)** | 253 | 27 | **10.67%** | 8.06% | **+2.61 pp** (`+5.99 pp` on `cal>=0.80`) |
| **NO** | **AST/3PM high Fano `>= 1.5`** | 327 | 38 | **11.62%** | 9.35% | **+2.27 pp** |
| **NO** | **Prior max `>= thr` (ever hit ceiling)** | 4,078 | 535 | **13.12%** | 10.92% | **+2.20 pp** |
| **NO** | *Contrast: Prior max `< thr` (never hit)* | 1,010 | 46 | *4.55%* | *4.88%* | *-0.33 pp (SAFE)* |
| **NO** | **Heavy outage `out_pmin_sum >= 100m` (live)** | 745 | 71 | **9.53%** | 8.58% | **+0.95 pp** (vs `-0.88 pp` when `<75m`) |
| **YES** | **Low sample `prior_n < 10`** | 89 | 18 | **20.22%** | 11.94% | **+8.28 pp** |
| **YES** | **Actual blowout `|margin| >= 15` (starter)** | 189 | 33 | **17.46%** | 11.29% | **+6.17 pp** |
| **YES** | **Prior empirical bust `>= 20%` (`prior_n>=5`)** | 530 | 109 | **20.57%** | 14.86% | **+5.71 pp** |
| **YES** | **Prior empirical bust `>= 15%` (`prior_n>=5`)** | 844 | 166 | **19.67%** | 14.51% | **+5.16 pp** |
| **YES** | **Bench player (`is_starter=False`, live)** | 146 | 25 | **17.12%** | 12.65% | **+4.47 pp** |
| **YES** | **Big spread `|spread| >= 10` & starter (live)** | 154 | 23 | **14.94%** | 10.93% | **+4.01 pp** |
| **YES** | *Contrast: Prior emp bust `< 10%` (`prior_n>=10`)* | 918 | 78 | *8.50%* | *9.96%* | *-1.47 pp (EDGE)* |

---

## 3. Causal NBA Fat-Tail Failure Taxonomy

On the live-logged Dec 17-22 `ask >= 0.80` universe (where full pregame injury, lineup, spread/total, and actual-minutes fields exist: `189` NO busts out of `2,258` legs; `113` YES busts out of `905` legs), **88.9% of NO busts (168/189)** and **93.8% of YES busts (106/113)** map directly to at least one of four causal NBA failure modes (modes can co-occur):

### Mode 1 — Low-Count Discrete Stat Fat Tails (`33.3%` of NO busts / `27.4%` of YES busts)
- **Mechanics:** Assists and 3PM are low-count discrete processes with heavy overdispersion (`Fano = var/mean >= 1.5`) and zero-inflation. Gaussian or Poisson tail approximations drastically understate `P(X >= 4)` on `AST NO` and `P(X >= 3/4)` on `3PM NO`, and understate `P(X = 0)` / `P(X <= 1)` on `1+ 3PM YES` and `2+ AST YES`.
- **Empirical signature:** `NO AST 80-85c` busts at **24.07%** (`+6.28 pp` excess); `NO 4+ AST` overall busts at **13.35%** (`+2.55 pp`); `NO 3+ 3PM` busts at **13.54%** (`+1.63 pp`); `NO AST/3PM` with `Fano >= 1.5` busts at `+2.27 pp` excess.
- **Concrete math (Dec 23):** Christian Anderson Jr. (`mean=2.30, Fano=1.542`) has `Poisson(2.30) P(AST>=6) = 3.00%`, whereas empirical Negative Binomial gives `6.3%-7.1%` (>2x the Poisson tail!).

### Mode 2 — Teammate-Out Usage/Assist Cascades & Heavy Rotation Outages (`58.2%` of NO busts / `52.2%` of YES busts)
- **Mechanics:** Raw inactive counts are noisy because every team lists 3-4 G-League/two-way inactives (`out_cnt >= 4` occurred on 100% of live teams!). The true causal variable is **missing rotation minutes (`out_pmin_sum >= 100 min` or `rot20_out >= 2`)** and **position-matched outages** (starting center OUT -> backup big minutes spike like Kalkbrenner; primary ball-handler OUT -> secondary guard assist-rate cascade).
- **Empirical signature:** Live `NO ask >= 0.80` legs on teams missing `>= 100 projected minutes` bust at **9.53% (`+0.95 pp` excess)** vs **7.11% (`-0.88 pp` safer than ask)** when `< 75 min` are OUT — a **`+1.83 pp` excess bust swing**.

### Mode 3 — Pace, Overtime, & Blowout/Garbage-Time Minute Shifts (`36.0%` of NO busts / `38.9%` of YES busts)
- **Mechanics (asymmetric by side & role!):**
  - **OT games:** +5 extra minutes crush NO legs — **19.27% bust rate (`+8.83 pp` excess, nearly 2x implied!)**, while helping YES legs (`-2.00 pp`).
  - **High-total shootouts (`close_total >= 235`):** Pace expansion lifts NO bust rate to **13.16% (`+4.88 pp` excess)** — exemplified by `26DEC16 LAL@MIN` killing 5 separate 86-94c NO legs in one game.
  - **Blowouts (`|close_spread| >= 10`, `|margin| >= 15`):** Pull starters early in Q4 -> **crushes starter YES legs** (`14.94%`, `+4.01 pp` pregame on `|spread|>=10`; `17.46%`, `+6.17 pp` in actual blowouts) while **inflating bench garbage-time minutes** -> hurts bench NO legs (`+0.63 pp` vs `-1.12 pp` for starter NOs in blowouts!).

### Mode 4 — Starter/Bench Role Flips, Minutes Surges, & Small-Sample Volatility (`39.2%` of NO busts / `51.3%` of YES busts)
- **Mechanics:**
  - **Starter promotions with stale bench `proj_min` (Kalkbrenner prototype):** Bench player confirmed as starter (`is_starter=True & prior_start_rate < 0.50`) busts NO legs at **`+2.61 pp` excess vs ask** and **`+5.99 pp` excess on `cal_p >= 0.80`** (`17.48%` bust rate, `N=143`).
  - **Recent minutes surge (`L5_min - season_min >= +5 min`):** Rolling season averages lag role ramps -> NO legs bust at **12.18% (`+2.82 pp` excess)**.
  - **Small sample / bench volatility on YES:** `prior_n < 10` busts YES legs at **20.22% (`+8.28 pp` excess!)** and bench YES legs bust at **17.12% (`+4.47 pp` excess)**.

---

## 4. Concrete Causal Feature Specs (Zero-Leakage, Ready for OOS Modeling)

Every feature below is strictly pregame (`t < tip`, prior box scores `game_date < slate_date` only).

| Feature Name | Exact Formula | Verified On-Disk Data Path | Zero-Leakage Rule | Expected Direction |
|---|---|---|---|---|
| `emp_bust_rate_prior` | `mean(stat >= thr)` for NO; `mean(stat < thr)` for YES over prior games (`min > 0`) | `forward_logger/data/hist_box.jsonl` (also precomputed as `hist_miss_rate` in `ladder.jsonl`) | Strictly `box.date < leg.date` | **Strongest predictor of busts on BOTH YES and NO** (`+4.2` to `+5.2 pp` excess when `>= 0.15`) |
| `prior_max_ge_thr` | `1[max(prior_stat) >= thr]` and `hit_ge_thr_l10 = sum_{L10}(stat >= thr)` | `forward_logger/data/hist_box.jsonl` | Strictly `box.date < leg.date` | High positive risk on **NO** (`+2.20 pp` vs `-0.33 pp` when `0`) |
| `stat_fano_prior` | `Var(prior_stat) / Mean(prior_stat)` (requires `prior_n >= 5, mean > 0`) | `forward_logger/data/hist_box.jsonl` | Strictly `box.date < leg.date` | Positive risk on **NO AST/3PM** (`+2.27 pp` when `>= 1.5`); enables exact NegBin tail `P_NB(X >= thr)` |
| `stat_per36_prior` | `36 * sum(prior_stat) / sum(prior_min)` | `forward_logger/data/hist_box.jsonl` | Strictly `box.date < leg.date` | Positive risk on **NO AST** when `>= 3.5` (flags high-rate bench playmakers like Anderson Jr. `5.08`) |
| `starter_promo_flag` | `1[is_starter == True and prior_start_rate < 0.50]` | `logs/{date}/lineups.jsonl` + `hist_box.jsonl` | Latest pre-tip `post_tip_capture=False` lineup + `box.date < leg.date` | High positive risk on **NO** (`+5.99 pp` on `cal_p>=0.80`); pair with `starter_min_gap = prior_starter_min - proj_min` |
| `min_surge_l5` | `mean(min_{L5}) - mean(min_{season})` | `forward_logger/data/hist_box.jsonl` | Strictly `box.date < leg.date` | Positive risk on **NO** (`+2.82 pp` when `>= +5.0 min`) |
| `team_out_pmin_sum` | `sum(projected_minutes)` over deduplicated `player_norm` with `status == 'OUT'` (latest pre-tip consensus) | `logs/{date}/injuries.jsonl` | Latest `post_tip_capture=False` consensus snapshot | Positive risk on **NO** when `>= 100 min` (`+1.83 pp` vs `< 75 min`); never use raw inactive count |
| `abs_spread_x_starter` | `abs(close_home_spread) * 1[is_starter == True]` & `close_total` | `logs/{date}/lines.jsonl` + `lineups.jsonl` | Latest pre-tip `post_tip_capture=False` line | Positive risk on **YES** when `|spread| >= 10` & starter (`+4.01 pp`); positive risk on **NO** when `close_total >= 235` (`+4.88 pp`) |
| `small_sample_or_bench_yes` | `1[side == 'yes' and (prior_n < 10 or is_starter == False)]` | `hist_box.jsonl` + `logs/{date}/lineups.jsonl` | Strictly `box.date < leg.date` + pre-tip lineup | High positive risk on **YES** (`+6.15 pp` excess) |

---

## 5. Candidate Hard Exclusion Rules (Descriptive / In-Sample Discovery — Ready for Preregistered OOS Test)

> **IMPORTANT:** All metrics below are **descriptive / in-sample** on the Dec 3-22 graded pre-tip prop universe (`ask >= 0.80`, `N = 7,477`, `891 busts`, baseline `bust = 11.92%`, `hit - ask = -1.43 pp`; and `cal_p >= 0.80`, `N = 6,559`, baseline `hit - ask = -1.31 pp`). They are handed off to Matchup Engineer & Model Researcher for preregistered walk-forward OOS validation with game-clustered CIs before any live wiring.

| Rule ID | Pregame Predicate (Zero-Leakage) | Side | Legs Excl. (N, %) | Busts Caught (N, %) | Excl. Bust % vs Kept Bust % | Excl. `h-a` vs Kept `h-a` (Net Delta) | Catches Dec 23 Busts? |
|---|---|---|---:|---:|---:|---:|---|
| **R1** | `prior_n >= 5 AND emp_bust_rate_prior >= 0.15` | Both | 2,215 (29.6%) | 414 (46.5%) | 18.69% vs 9.06% | -4.56 pp vs -0.11 pp (**+1.32 pp**) | **Anderson Jr.** (`22.2%`) |
| **R2** | `NO & AST & thr <= 4 & (hit_ge_thr_l10 >= 1 OR AST/36 >= 3.5)` | NO | 237 (3.2%) | 41 (4.6%) | 17.30% vs 11.74% | -4.57 pp vs -1.32 pp (**+0.10 pp**) | **Anderson Jr.** (`L10=2, 5.08/36`) |
| **R3** | `NO & is_starter == True & prior_start_rate < 0.50` | NO | 253 (3.4%) | 27 (3.0%) | 10.67% vs 11.96% (`17.48%` on `cal>=0.80`) | -2.61 pp vs -1.39 pp (`-5.99 pp` on `cal>=0.80`) | **Kalkbrenner** (`sr=11.1%`) |
| **R4** | `NO & min_surge_l5 >= +5.0 & prior_max >= thr` | NO | 254 (3.4%) | 37 (4.2%) | 14.57% vs 11.82% | -3.57 pp vs -1.35 pp (**+0.08 pp**) | Flags role-ramp NOs |
| **R5** | `YES & (prior_n < 10 OR is_starter == False)` | YES | 221 (3.0%) | 41 (4.6%) | 18.55% vs 11.71% | -6.15 pp vs -1.28 pp (**+0.14 pp**) | — |
| **R6** | `YES & is_starter == True & abs(close_spread) >= 10.0` | YES | 154 (2.1%) | 23 (2.6%) | 14.94% vs 11.85% | -4.01 pp vs -1.37 pp (**+0.05 pp**) | — |
| **R7** | `NO & (close_total >= 235 OR (stat in {AST,3PM} & fano >= 1.5 & hit_ge_thr_l10 >= 1))` | NO | 358 (4.8%) | 45 (5.1%) | 12.57% vs 11.88% | -2.95 pp vs -1.35 pp (**+0.08 pp**) | **Anderson Jr.** (`Fano=1.54`) |
| **UNION (R1-R7)** | **Any of R1-R7 triggers** | **All (`ask>=0.80`)** | **3,137 (42.0%)** | **512 (57.5%)** | **16.32% vs 8.73%** | **-3.65 pp vs +0.18 pp (+1.61 pp)** | **BOTH Kalkbrenner & Anderson Jr.** |
| **UNION (R1-R7)** | *Sub-slice: YES `ask >= 0.80` (`N=2,311`)* | **YES** | **1,071 (46.3%)** | **191 (62.8%)** | **17.83% vs 9.11%** | **-4.17 pp vs +1.92 pp (+2.82 pp)** | — |
| **UNION (R1-R7)** | *Sub-slice: NO `ask >= 0.80` (`N=5,166`)* | **NO** | **2,066 (40.0%)** | **321 (54.7%)** | **15.54% vs 8.58%** | **-3.38 pp vs -0.51 pp (+1.15 pp)** | **BOTH** |
| **UNION (R1-R7)** | *Sub-slice: ALL `cal_p >= 0.80` (`N=6,559`)* | **All (`cal>=0.80`)** | **2,727 (41.6%)** | **438 (54.9%)** | **16.06% vs 9.39%** | **-3.40 pp vs +0.18 pp (+1.49 pp)** | **BOTH** |

**Recommended Additional OOS Candidate (R8 — Rotation-Minutes Outage):**
- `NO & team_out_pmin_sum >= 100.0 & prior_max >= thr` (live Dec 17-22 shows `+1.83 pp` excess bust gap between `>= 100m` OUT and `< 75m` OUT; test OOS once Dec 23+ live injury logs expand sample).

---

## 6. Handoff Notes for Matchup Engineer & Model Researcher

1. **Immediate OOS priority 1 (highest leverage):** Test **R1 (`emp_bust_rate_prior >= 0.15`) + R5 (`YES prior_n<10 or bench`) + R6 (`YES starter & |spread|>=10`)** on YES legs (descriptively flips YES `ask>=0.80` from `-0.90 pp` to `+1.92 pp`!) and **R1 + R2 + R3 + R4 + R7** on NO legs.
2. **Model fix to pair with hard exclusions:** Replace Gaussian/Poisson upper-tail approximations on `AST` and `3PM` with **Negative Binomial (`mu, Fano`)** AND dynamically override `proj_min` when `is_starter == True` (using `prior_starter_min` or position-matched replacement minutes when a `>= 20m` teammate at the same position is OUT — directly eliminating the Kalkbrenner failure mode).
3. **Never use raw `out_cnt`** from `injuries.jsonl` — always deduplicate by `player_norm` and weight by `projected_minutes` (`team_out_pmin_sum`).
