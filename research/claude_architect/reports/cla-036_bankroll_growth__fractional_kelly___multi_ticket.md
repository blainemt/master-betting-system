# CLA-036: Bankroll growth, fractional Kelly and multi-ticket portfolio optimizer

Author: Claude Architect, Worker 2. Written 2026-12-26 about 15:45 PT. Research and specification only. No production file was edited, no live database was opened, nothing was pushed, and no daemon was touched.

**Evidence tags.** **[M]** measured by me in this session from files in the repo (Appendix B). **[R]** quoted from an existing repo study, not re-run. **[C]** closed-form arithmetic from stated assumptions. **[H]** design choice or prior, not yet tested.

---

## 0. Answer first

1. **A log-growth optimizer fed today's evidence stakes $0 on every sleeve.** Placed legs hit 86.23% against a mean ask of 86.85%: −0.62 pp before fees, 95% date-clustered interval −1.83 to +0.59 (4,626 unique priced contracts, 16 dates) **[M]**. RFQ fills then take a further cut. Fractional Kelly of a non-positive edge is zero at every fraction.
2. **No staking rule reaches $1M without edge.** If no bet has positive expected value, then P(bankroll ever reaches G) ≤ (starting bankroll + all deposits) / G. From $500 to $1M that is at most **0.05%** (§6.1) **[C]**. Sizing changes how the money is lost, not this bound.
3. **December's profit came from cashing out, not from tickets hitting.** The 224 placed tickets of Dec 1–25 show +$134.90. Three Christmas cash-outs account for +$530.80. All three tickets later had a losing leg, and it was **the same leg** (a 3+ steals leg in DEN@GSW). Held to settlement the month is about −$415 on about $417 staked, with 1 ticket of 215 fully priced hitting against 6.9 expected from the ask products **[M]**.
4. **Heavily reused legs did worse.** Contracts placed on 3 or more tickets hit 3.0 pp under their ask (95% interval −5.1 to −0.9, n = 890). Single-ticket contracts were on their ask (−0.1 pp) **[M]**. This is exploratory, but it argues for the exposure caps below on return grounds as well as variance grounds.
5. **The number of legs is the main cost lever.** At the measured leg ratio and logged fill ratios, expected return per dollar is about −7% at 10 legs, −28% at 25 legs and −62% at 45 legs **[M+C]**.
6. **Recommended operating split while unproven** (a loss budget, not an investment): of a daily amount the owner is prepared to lose, **75% consistency ladder, 25% Lock-First big parlay, 0% live Contrarian Ceiling YES** (paper only). At $20/day that is an expected loss of about $5/day (§5) **[C+H]**.
7. **Build order:** canonical ticket ledger, shadow exposure report, fill-ratio curve, walk-forward replay, then the optimizer and tier gates (§9). Nothing goes into the live gate until it passes §7 on dates after Dec 26.

---

## 1. Starting state and constraints

### 1.1 Bankroll and owner rules

| Item | Value | Source |
|---|---|---|
| Live cash, Dec 26 about 15:12 PT | <redacted> | `research/bankroll_scaling/LEDGER.md` (latest entry) **[R]** |
| Open-position mark at the same time | $109.91 (23 positions) | same **[R]** |
| Lifetime cash + mark − net deposits, as of Dec 1 | −$2,801.02 | same ledger, "Book P&L walk" **[R]** |
| Stake rule for Dec 26 | $5 per slip | `BLAINE_STANDING_ORDERS.md:486-489` |
| Deploy rule | full balance, no unbet floor (Dec 8) | `BLAINE_STANDING_ORDERS.md:32` |
| Leg rules | no per-game leg cap; many legs allowed | `BLAINE_STANDING_ORDERS.md:22` |
| Daily ladder | 10/15/20/25 clean picks (Dec 25) | `BLAINE_STANDING_ORDERS.md:483-484` |
| Gate default max stake | $1.00 | `research/live_snipe/preplacement_gate.py:83` |
| Gate per-leg wave cap | 2 tickets | `preplacement_gate.py:95-96` |
| Engine sizing | ¼ Kelly, ≤1% per ticket, ≤3% per day | `engine/parlay.py:11-47` |

Line numbers refer to the files as read on Dec 26 about 15:45 PT. I did not trace how $5 slips pass a $1 gate default.

**Two owner rules conflict with risk-optimal sizing**: deploy the full balance, and place on a negative measured edge. The optimizer must not silently override either. It records `owner_override=true` and prints the expected loss and the probability of losing the whole day's stake next to the slate. The per-game rule is respected throughout: this design adds **no per-ticket per-game leg cap**. Game concentration is controlled only across tickets, as a portfolio measure.

### 1.2 What placed money has done, Dec 1–25 **[M]**

Source: `research/loss_autopsy/legs_all.jsonl`.

| Ticket size (fully priced tickets) | Tickets | Expected all-hit (∏ask) | Actual all-hit | Mean missed legs |
|---|---:|---:|---:|---:|
| 2–10 legs | 11 | 3.85 | 1 | 1.55 |
| 11–20 | 39 | 1.53 | 0 | 3.74 |
| 21–40 | 86 | 1.19 | 0 | 5.74 |
| 41–70 | 62 | 0.35 | 0 | 5.81 |
| 71+ | 17 | 0.01 | 0 | 9.24 |

The shortfall is descriptive. Tickets share legs, so they are not independent trials and I attach no p-value.

- Ticket-weighted legs hit 85.67% against 87.18% ask (−1.5 pp). The same figure per unique contract is −0.62 pp. Observed misses across tickets were 1,174 against 1,051 implied by the asks (+12%).
- By contract reuse: 1 ticket −0.14 pp (n = 3,037, clustered SE 0.60); 3+ tickets −2.98 pp (n = 890, SE 1.06).
- Concentration on slates with 6 or more tickets: the most-used contract sat on 17%–62% of the day's tickets; the most-used game on 78%–100%.
- Same-day ticket pairs (2,012): 55.5% share at least one contract; mean Jaccard overlap 0.073; 8.4% exceed 0.25; 1.2% exceed 0.80.

**Ledger traps for anyone rebuilding this.** `ticket_won` and `ticket_pnl` count cash-outs as wins. A ticket with no priced legs has an empty ask product of 1 and adds a phantom expected win (9 tickets). Both must be handled.

### 1.3 Prior repo results this design builds on **[R]**

| Study (`research/freebuff_runs/MASTER_FINDINGS.md`) | Finding used here |
|---|---|
| SLQ-002 (:382) | With edge uncertainty, the robust Kelly stake is zero; no path from $10 to $1M at broad-sample edge |
| SLQ-005 (:573) | A 10% chance of $1M needs about +2.0 to +3.5 pp per leg under its assumptions |
| FBQ-012 (:218) | Zero-edge architectures: no positive growth cell at observed haircut |
| FBQ-160 (:1109) | Observed RFQ markup makes cross-game tickets unprofitable at observed leg edge |
| FBQ-016 (:239) | Non-overlapping tickets cut variance and drawdown sharply; this is a risk result, not an edge |
| FBQ-289 (:2265), FBQ-333 (:2535) | Cross-game and cross-sport residual correlation is small and unstable |
| FBQ-230 (:1916) | At $50k+, per-market capacity binds (assumed $50/$250/$1k caps) |
| FBQ-317 (:2521) | Labelled EDGE, but conditional on assumed or proxy-priced edge streams. It is **not** used here as evidence of executable edge |

`research/MODEL_BLUEPRINT.md` layers 5–6 supply the structure: overlapping SAFE plus BIG tickets, fractional Kelly for proven singles and small combos, a small fixed fraction for big parlays, and stake increases only through promotion gates.

---

## 2. Probability and price inputs

The optimizer is only as good as these. It never sizes from raw `model_p`.

### 2.1 Leg probability used for money

For leg i in cell h (sport × market family × side × ask band), with ask a_i and per-contract fee φ_i = 0.07·a_i·(1−a_i):

```
b_i      = a_i + φ_i                                  # break-even probability
delta_h  = walk-forward mean(y − a) in cell h, dates < d
se_h     = date-clustered SE of delta_h
tau      = between-cell SD of delta (method of moments, dates < d)
delta_s  = delta_h · tau² / (tau² + se_h²)            # shrunk edge
p_i      = clip( a_i + min(delta_s, p_cal_i − a_i), 0.001, 0.999 )
p_lo_i   = clip( a_i + delta_s − 1.645·sqrt(tau²·se_h²/(tau²+se_h²)), 0.001, p_i )
```

The model can lower a leg below the market but cannot raise it above what its cell has realized. If CLA-007's `p_surv` ships, use `min(p_i, p_surv_i)` for Lock-First tickets.

### 2.2 Joint probability

Reuse the CLA-002 engine and `engine/sim.py`. Do not build a third copula. Required structure:

```
Z_i = s_i·sqrt(rho_x)·F_slate + loading_g·G_game + loading_p·H_player + residual_i·eps_i
Y_i = 1[ Z_i < Phi^-1(p_i*) ]
```

- **Identical contracts share one outcome.** Same ticker and side on two tickets is one random variable.
- **Nested rungs share one latent.** 20+ points and 25+ points for one player use the same Z with different thresholds. Treating them as independent is the largest possible error here.
- Cross-game rho_x defaults to 0 and every result is also reported at ±0.02 (CLA-002 §5).
- **Model-error shock.** One shared draw per cell and slate moves all legs of that cell together:
  `p_i* = expit( logit(p_i) + tau_c·xi_cell + tau_l·zeta_i )`, with tau_c fitted from date-level residual variance on earlier dates. This matters more than game correlation: forty legs that are each 2 pp optimistic together lose far more than forty independent errors.

Scenario count must satisfy `S ≥ 400 / min_t q_t`, where q_t is ticket t's joint probability (about 5% relative error on the rarest ticket). Below that the Kelly solver fits simulation noise.

### 2.3 Price

After a quote, use the actual all-in multiple M_t (payout ÷ cost including fees). Before a quote:

```
M_hat_t = r_hat(n_t, mix) / prod_{i in t} a_i
```

r_hat is the fill ratio M·∏a. Logged values from `data/real_kalshi_combos.jsonl` (`fill_multiple_net / fair_mult`, where `fair_mult` = 1/∏side_ask, checked on 4 rows) **[M]**:

| Legs | Rows | Median ratio | Range |
|---|---:|---:|---|
| 2–10 | 1 | 0.98 | n/a |
| 11–20 | 4 | 1.00 | 0.36–1.15 |
| 21–40 | 19 | 0.86 | 0.12–0.96 |
| 41–70 | 8 | 0.53 | 0.43–0.86 |
| 71+ | 3 | 0.56 | 0.18–0.79 |

Only 35 rows carry both fields, and they are not a random sample. Ticket T04 replaces this table. FBQ-160 reports about 0.75 from 70 rows **[R]**.

---

## 3. The optimizer

### 3.1 Notation

B = sizing bankroll = cash + Σ over open positions of the lower of cost and executable bid. Open long-shot parlays with no bid count as **$0**. s_t = stake, f_t = s_t/B, Y_ts ∈ {0,1} = ticket t hits in scenario s, q_t = mean_s Y_ts, M_t = all-in multiple.

Single ticket: `EV_t = q_t·M_t − 1`, `f*_t = max(0, EV_t/(M_t − 1))`.

### 3.2 Mode A, evidence mode (only mode allowed to grow stakes)

Concave program over the joint scenarios:

```
maximize   (1/S) Σ_s log r_s ,     r_s = 1 + Σ_t f_t·(M_t·Y_ts − 1)

subject to
  f_t ≥ 0
  Σ_t f_t ≤ F_day(tier)
  f_t ≤ F_ticket(tier)
  Σ_{t∋u} f_t ≤ F_u                          for each factor u (contract, family, date)
  Σ_t (1[u∈t] − nu_u)·q_t·M_t·f_t ≤ 0        value-share cap (linear in f)
  log( (1/S) Σ_s exp(−λ·log r_s) ) ≤ 0       drawdown constraint (convex)
```

- The last line is the risk-constrained Kelly bound (Busseti, Ryu and Boyd): with λ = ln β / ln α, repeated i.i.d. slates fall below fraction α of the starting bankroll with probability less than β. Default α = 0.5, β = 0.05, so λ = 4.32. Real slates are not i.i.d., so treat it as a guide.
- Apply fraction κ **after** solving: f = κ·f_full, then re-clip to caps.
- `κ = min( κ_tier, e_lo² / (e_lo² + se_e²) )` with e_lo the lower-bound edge. If e_lo ≤ 0 then κ = 0.
- Solve with `p_lo`, not `p`. Report the `p` solution for comparison only.

**$1 minimum.** If `f_t·B < $1`, place $1 only when the log growth at the forced fraction is still positive:

```
g_t(f) = q_t·ln(1 + f·(M_t−1)) + (1−q_t)·ln(1−f)
include at $1  iff  g_t(1/B) > 0, and all caps still hold
```

Otherwise drop the ticket. Never round up into negative growth.

### 3.3 Mode B, owner-budget mode (what applies today)

With no positive edge, log utility says hold cash. When the owner still wants action, the honest objective is to get the most chance of a meaningful hit for a stated expected cost:

```
maximize   P( union over t of { Y_t = 1 and s_t·M_t ≥ G_hit } )

subject to Σ_t s_t·(1 − q_t·M_t) ≤ L        expected-loss budget, dollars per day
           Σ_t s_t ≤ D                      daily stake budget
           s_t ∈ {0} ∪ [1, s_max]
           exposure caps of §4
```

Choose greedily from a candidate pool of 50 or fewer tickets, adding the ticket with the largest gain in union probability per dollar of expected loss, scored on the shared scenarios. Union coverage is submodular, which makes greedy a reasonable heuristic; with several budget constraints I claim no approximation guarantee.

Every Mode B slate prints: `E[loss]`, `P(all tickets lose)`, `π_core`, `N_eff`, largest contract and game value share.

### 3.4 Output labels

`mode ∈ {A_EVIDENCE, B_OWNER_BUDGET, NO_BET}`. A Mode B slate is never described as positive expected value, and its results never count toward promotion (§4.3) unless its legs were logged before tip with their prices.

---

## 4. Exposure caps and stake gates

### 4.1 Definitions

For factor u (contract, family = player + side across all stats and rungs, game, date, sport, model cell):

```
StakeShare_u = Σ_{t∋u} s_t / Σ_t s_t
ValueShare_u = Σ_{t∋u} s_t·q_t·M_t / Σ_t s_t·q_t·M_t       # share of expected payout one failure kills
```

ValueShare is the better control. A $2.50 long shot can carry more of the portfolio's payout than a $10 short ticket.

Ticket payoff correlation when shared legs are identical and the rest independent, with π_S = ∏ p over the shared legs:

```
P(a and b) = q_a·q_b / π_S
R_ab = q_a·q_b·(1/π_S − 1) / sqrt( q_a(1−q_a)·q_b(1−q_b) )
N_eff = (Σ s_t)² / (sᵀ R s)
```

Worked case **[C]**: two 15-leg tickets sharing 10 core legs at 0.92, with 5 own legs each at 0.90. q = 0.257 each, R = 0.45, P(at least one hits) = 0.362 against 0.447 with no shared legs.

### 4.2 The core bound

If every ticket contains core set C, then **P(at least one ticket hits) ≤ π_C = ∏_{i∈C} p_i** **[C]**.

| Core legs | p each | π_C |
|---:|---:|---:|
| 10 | 0.92 | 0.434 |
| 20 | 0.92 | 0.189 |
| 10 | 0.87 | 0.248 |
| 20 | 0.87 | 0.062 |

Overlap does not change expected value. It raises the chance that several tickets hit together and lowers the chance that any hits.

Nested ladder against disjoint ladder at p = 0.90 **[C]**: nested 10⊂15⊂20⊂25 gives P(at least one) = 0.349. Four disjoint tickets of the same sizes give 0.578. Disjoint needs 70 distinct good legs instead of 25, and later picks are weaker, so the real gap is smaller. A nested ladder also breaks the 2-tickets-per-leg cap for its first 15 legs. **Build the ladder as two pairs with separate cores.**

### 4.3 Caps

| Cap | Value | Type | Status |
|---|---|---|---|
| Tickets per contract per day | 2 | hard | exists (`preplacement_gate.py:95-96`) |
| Tickets per family (player + side, all rungs and stats) | 2 | hard | proposed in CLA-007; the current key includes the line (`:429-462`) |
| ValueShare per contract or family, when ≥3 tickets | 0.50 | hard | **[H]** |
| ValueShare per game | 0.60 | penalty and warning; hard only if ≥4 games are available | **[H]** |
| ValueShare per model cell | 0.50 | warning | **[H]** |
| Core survival π_C for a shared core | ≥ 0.35 | hard for ladder sleeve | **[H]** |
| N_eff with 4 or more tickets | ≥ 2.0 | hard | **[H]** |
| Legs per game per ticket | none | n/a | owner rule |

Caps apply over the whole PT slate date, including manual and ad-hoc tickets read from live fills. A cap that sees only one wave, or only one placer, does not hold (`BLAINE_STANDING_ORDERS.md:453`).

### 4.4 Stake tiers, gated on out-of-sample evidence

Tiers are held per **cell × architecture** (sleeve, leg-count band). They do not transfer.

| Tier | Entry requirements (all, on dates the rule was frozen before) | κ | Per ticket | Per day |
|---|---|---:|---|---|
| T0 paper / budget | default | 0 | Mode B only | Mode B only |
| T1 calibrated | ≥500 unique legs, ≥14 dates, hit − ask lower bound ≥ −1 pp | 0 | Mode B only | Mode B only |
| T2 probe | ≥2,000 legs, ≥30 dates, e-value ≥ 20, date-clustered ROI lower bound > 0 after fees, CLV > 0, fill-adjusted architecture EV lower bound > 0, miss-count test passes | 0.10 | ≤0.5% | ≤1.5% |
| T3 certified | ≥5,000 legs, ≥60 dates, two separate folds pass | 0.25 | ≤1% | ≤3% |
| T4 scaled | ≥150 dates including a full season, fills observed at the proposed size | 0.35 | ≤2% | ≤5% |

The counts are design choices **[H]**. The T3 percentages match `engine/parlay.py`.

**Why 2,000 legs.** Detecting a 2 pp edge at p = 0.87 with 80% power needs about 1,750 independent legs; the December design effect of 1.57 raises that to about 2,750 **[C+M]**. T2 sits at 2,000 as a floor, and the e-value is the binding test.

**Why ticket outcomes cannot promote a long shot.** To detect a 20% ROI edge at one-sided 5% with 80% power **[C]**: M=2 (+5% only) needs about 2,500 tickets; M=10 about 1,500; M=500 about **82,000**. Big-parlay certification therefore rests on leg edge, joint calibration and fill ratio. Winning one is not evidence.

**Anytime-valid edge test**, safe under daily peeking. For date d:

```
E_d = 1 + λ_d · mean_{i in d}( y_i − b_i ),   λ_d ∈ [0, 1], chosen from dates < d
E   = Π_d E_d
```

Under the null E[y − b | past] ≤ 0, E is a non-negative supermartingale, so P(E ever ≥ 20) ≤ 0.05. With many cells, apply e-BH.

**Joint calibration (miss-count) test.** `D_d = Σ_t ( m_t − Σ_{i∈t}(1−p_i) )` per date; fail if the date-clustered z of ΣD_d exceeds +1.645.

**Demotion**, checked daily, one tier per trigger: the mirrored e-process (b − y) reaches 20; bankroll falls 20% from its high-water mark; CLV is negative over the last 500 legs; or the miss-count test fails twice in 14 days. Promotion needs a fresh window after any demotion.

**"Scale after a hit" is not a gate.** `MODEL_BLUEPRINT.md` layer 6 quotes moving to $5–10 after a $100–200+ hit. A larger bankroll may justify a larger dollar stake at the same fraction, but one hit says nothing about edge. Deposits and cash-outs change B; they never change tier.

---

## 5. Splitting the money between sleeves

### 5.1 Sleeve definitions

| Sleeve | Definition | Status |
|---|---|---|
| S1 Consistency ladder | Daily 10/15/20/25 clean-pick ladder | owner directive |
| S2 Lock-First big parlay | 25–60 legs ranked by survival (CLA-007), 100x+ targets | spec, not wired |
| S3 Contrarian Ceiling YES | Cheap YES tail rungs (CLA-009) | **paper only** until its own gates pass |
| S0 Cash | Everything not allocated | default |

### 5.2 What each size costs **[M+C]**

Expected return per dollar `= r_hat(n)·(p/a)^n − 1`, independence assumed. "Contract" uses p/a = 0.9929 (all unique contracts). "Reused" uses 0.9660 (legs on 3+ tickets), a stress case.

| Legs | Fill ratio used | Contract | Reused |
|---:|---:|---:|---:|
| 2 | 1.00 | −1.4% | −6.7% |
| 3 | 1.00 | −2.1% | −9.9% |
| 5 | 1.00 | −3.5% | −15.9% |
| 10 | 1.00 | −6.9% | −29.2% |
| 15 | 0.95 | −14.6% | −43.5% |
| 25 | 0.86 | −28.0% | −63.8% |
| 45 | 0.53 | −61.5% | −88.8% |
| 100 | 0.56 | −72.5% | −98.2% |

The fill ratios for short tickets come from very few rows and are likely generous. I read `fill_multiple_net` as the after-fee multiple, so fees are inside r; I did not verify that in the placer code.

### 5.3 Recommended split

**Today (every cell at T0).** Mode A: 100% cash. Mode B: **S1 75%, S2 25%, S3 0% live.**

Illustration at $5 per slip **[C]**:

| Slate | Stake | Expected loss per day | Over 30 days |
|---|---:|---:|---:|
| Proposed: 10, 15, 20-pick + one Lock-First (45 legs) | $20 | about $5.25 | about $160 |
| As directed: 10/15/20/25 + one Lock-First | $25 | about $6.65 | about $200 |
| As directed, reused-leg stress | $25 | about $14 | about $420 |

The 20-pick value (−22%) is interpolated. Dropping the 25-pick changes an owner directive, so the optimizer keeps all four rungs unless Blaine says otherwise. The proposed row is a recommendation only.

S1 gets the larger share because it loses least per dollar and produces the leg-level data that can promote a cell. S2 gets a fixed small share because it is the only route to a large single payout. S3 stays on paper because its report found two-sided pricing and sample size insufficient for any ROI claim.

**Do not** raise S2 because of the Dec 25 result. Its profit depended on the cash-out. CLA-001 and CLA-005 own cash-out policy; this optimizer treats a cash-out as a separate decision and sizes entries as if held.

**Once a cell reaches T2.** Mode A decides the split from the joint solve. Ceilings on the Kelly risk budget: short combos on certified cells (2–5 legs, a new sleeve S1a) 80%, ladder rungs 20%, S2 5%, S3 5%, each only if that architecture holds the tier itself. Mode B spending, if any, is booked separately so it cannot hide inside Mode A's record.

---

## 6. The path from $500 to $1M

### 6.1 Without edge **[C]**

Let W be bankroll, with total deposits at most D. If every wager, including cash-outs, has non-positive conditional expected value, then W plus the undeposited remainder is a non-negative supermartingale, and by Ville's inequality

```
P( W ever ≥ G ) ≤ (W_0 + D) / G
```

$500 to $1M: at most 0.05%. With <redacted> of further deposits: at most 0.55%.

### 6.2 With edge: what Kelly would stake **[C]**

| Multiple M | True EV per $ | Full Kelly | ¼ Kelly stake on $500 | Bankroll needed for a $1 ticket at ¼ Kelly |
|---:|---:|---:|---:|---:|
| 2 | +5% | 5.00% | $6.25 | $80 |
| 10 | +10% | 1.11% | $1.39 | $360 |
| 100 | +20% | 0.202% | $0.25 | $1,980 |
| 500 | +20% | 0.040% | $0.05 | $9,980 |
| 1000 | +20% | 0.020% | $0.03 | $19,980 |

Even with a large, real 20% edge, a $1 ticket at 500x is about 20 times quarter Kelly on $500. It is $1 / $500 = 0.2% of bankroll, five times **full** Kelly, which has negative long-run growth.

### 6.3 Speed **[C]**

ln($1M / $500) = 7.60 units of log growth. Hypothetical case: 2-leg cross-game combos, ask 0.87 per leg plus fee, true p 0.89 per leg (+2 pp), EV +2.8% per ticket.

| Sizing | Independent tickets per day | Days to $1M (median path, no capacity limit) |
|---|---:|---:|
| 1% per ticket, 3% per day (engine caps) | 3 | about 9,600 |
| ¼ Kelly = 2.3% per ticket | 5 | about 2,700 |

The second row stakes about 12% of bankroll a day, above even the T4 daily cap; it is shown only as a faster bound. This edge has **not** been measured; the measured figure is negative. The table shows that even a genuine 2 pp edge is a multi-year project at prudent size. Capacity would slow it further: FBQ-230 found large bankrolls limited by per-market caps **[R]**.

### 6.4 Milestones (entry needs both bankroll and tier)

| Bankroll | What is possible | What binds |
|---|---|---|
| $500–$2k | Mode B; after T2, probe stakes on 2–5 leg combos | $1 minimum |
| $2k–$10k | Proportional Kelly on short combos | evidence |
| $10k–$100k | Multi-sport portfolio | RFQ depth; record quoted size on every ticket |
| Over $100k | Unknown | capacity; no local evidence supports any figure |

Stake is always `min(Kelly stake, observed capacity)`. Deposits are not growth: track time-weighted return separately from bankroll.

**Drawdown guide** (diffusion approximation, edge known exactly): P(ever falling to fraction α) ≈ α^(2/κ − 1). For α = 0.5 that is 0.8% at κ = 0.25 and 12.5% at κ = 0.5. It does not hold for lumpy long-shot portfolios; use the scenario constraint of §3.2 there.

---

## 7. Walk-forward out-of-sample test design

### 7.1 Data status

December 1–26 is **exposed**: I and earlier studies have looked at it. It may be used to build and debug. Confirmation uses slate dates **from 2026-12-27 on**, with rules and thresholds frozen in a committed pre-registration file first.

### 7.2 Leakage rules

1. Every fitted quantity for date d (delta_h, tau, correlations, shock variance, r_hat, κ, tiers) uses dates strictly before d, and only outcomes already final at decision time.
2. Candidate legs, asks, bids and injury status carry timestamps before tip. A later quote is never substituted.
3. The candidate pool is what existed at decision time, not the legs that were eventually placed. Where the pool was not saved, the replay is labelled `POOL_RECONSTRUCTED` and cannot promote anything.
4. Folds split by slate date; no game appears in two folds.
5. Voids follow the venue's payout rule; never drop them silently.
6. Cash-outs are excluded from the primary return and reported separately.

### 7.3 Policies compared on the same candidate pools

| Id | Policy |
|---|---|
| P0 | Actual placed tickets and stakes |
| P1 | `engine.parlay.size_portfolio` as written |
| P2 | P0 tickets with §4.3 caps applied (violating tickets rebuilt or dropped) |
| P3 | Mode A optimizer |
| P4 | Mode B optimizer, matched daily stake to P0 |
| P5 | Cash |

Counterfactual tickets have no quote. Score each at r ∈ {0.5, 0.6, 0.75, 0.86, 1.0} and by the fitted r_hat. A conclusion that changes sign across that range is INCONCLUSIVE.

### 7.4 Pre-registered endpoints

Date-block bootstrap, B = 2,000; also game-clustered for leg endpoints; Benjamini–Hochberg q = 0.05 over the six.

| # | Endpoint | Pass | Kill |
|---|---|---|---|
| E1 | Edge of reused (3+) legs minus single-use legs | upper bound < 0 confirms the cap's return value | interval above −0.5 pp: keep caps for variance only |
| E2 | P2 vs P0, P(all tickets lose) per date | lower with interval excluding 0 | no reduction |
| E3 | P2 vs P0, expected and realized return per $ | not worse than −2 pp | worse by more than 5 pp |
| E4 | P4 vs P0, days with a hit ≥ G_hit per $ of expected loss | higher, interval excluding 0 | lower |
| E5 | Joint calibration: miss-count z under §2.2 vs independence-at-ask | \|z\| ≤ 1.645 and better log score on ticket hit counts | z > 2 |
| E6 | r_hat forecast error on new quotes, out of sample | median absolute log error ≤ 0.15 | > 0.30 |

**Stopping.** Looks only at 14, 28 and 56 new dates. E1 has a clustered SE of about 1.1 pp on the current reused sample. An 80%-power test of a 3 pp effect needs about 1.2 pp, so plan on at least 16 new dates of similar volume. If the true effect is smaller than the exploratory estimate, which is likely, it needs more.

**Sanity checks the harness must pass first:** shuffled outcomes within date give no positive return; a synthetic stream with a known +3 pp edge is promoted; a zero-edge stream is promoted in no more than 5% of 1,000 runs; identical tickets give R = 1.

Verdict vocabulary: `EDGE`, `DEPLOYABLE FIX` (risk or cost improvement, no profit claim), `NO EDGE`, `INCONCLUSIVE`. The likely best outcome for the caps and Mode B is `DEPLOYABLE FIX`.

---

## 8. Schemas

All new files live under `research/portfolio_opt/`.

### 8.1 `tickets.jsonl`, the canonical ledger (one row per ticket, append-only)

```json
{"ticket_id":"str","order_id":"str","slate_date":"YYYY-MM-DD","placed_ts":"iso8601",
 "venue":"kalshi|dabble","sleeve":"S1|S1a|S2|S3|manual","mode":"A_EVIDENCE|B_OWNER_BUDGET|UNKNOWN",
 "owner_override":false,"stake_all_in":0.0,"payout_if_win":0.0,"multiple_all_in":0.0,
 "ask_product":0.0,"fill_ratio":0.0,"quoted_size":0.0,
 "legs":[{"ticker":"str","side":"yes|no","family_key":"player|side","game_id":"str","sport":"str",
          "market":"str","line":0.0,"ask":0.0,"bid":0.0,"p_cal":0.0,"p_used":0.0,"cell":"str",
          "quote_ts":"iso8601","tip_ts":"iso8601","result":"hit|miss|void|pending"}],
 "cashout_proceeds":null,"cashout_ts":null,"settled_revenue":null,"settled_if_held":null,
 "status":"open|won|lost|cashed|void","source_rows":[0]}
```

### 8.2 `exposure.json` (one per decision)

```json
{"slate_date":"","asof_ts":"","bankroll":{"cash":0,"open_mark_conservative":0,"B":0},
 "n_tickets":0,"stake_total":0,"expected_loss":0,"p_all_lose":0,"p_any_hit":0,"pi_core":null,
 "n_eff":0,"R":[[1.0]],
 "factors":[{"type":"contract|family|game|cell|sport","key":"","tickets":["id"],
             "stake_share":0,"value_share":0,"cap":0,"breach":false}],
 "breaches":[],"scenarios":0,"seed":0,"inputs_sha256":{}}
```

### 8.3 `tiers.json`

```json
{"version":1,"asof":"","cells":[{"cell":"nba|player_points|no|0.85-0.90","arch":"S1a:2-5","tier":0,
  "n_legs":0,"n_dates":0,"edge":0,"edge_lo":0,"e_value":1,"clv":null,"miss_z":null,
  "kappa":0,"f_ticket":0,"f_day":0,"since":"","last_demotion":null,"frozen_prereg":"path@sha"}]}
```

A missing, stale (older than 36 h) or unparseable `tiers.json` means T0 for every cell.

### 8.4 Core routine

```python
def decide(pool, ledger_today, B, tiers, cfg, seed):
    legs = price_legs(pool, tiers)                  # §2.1; drop stale or post-tip quotes
    cands = candidate_tickets(legs, cfg)            # existing builders; gate every candidate
    Y = simulate(cands, ledger_today.open, seed)    # §2.2; open tickets share the scenarios
    certified = [t for t in cands if tiers.kappa(t) > 0 and t.ev_lo > 0]
    out = solve_kelly(certified, Y, B, cfg.caps) if certified else []
    if not out and cfg.owner_budget:
        out = solve_budget(cands, Y, cfg.owner_budget, cfg.caps)
    report = exposure(out, ledger_today, Y, B)
    if report.hard_breaches:
        return NoBet(report)                        # fail closed
    return out, report                              # no order code in this module
```

This is an unexecuted sketch. Open tickets must enter both the scenarios and the caps: `engine/parlay.py` currently reserves open dollars but does not model their payoffs.

---

## 9. Implementation tickets

Freebuff = research and backtests. OpenCode = code. All are additive. None may place an order or open a live database.

| Id | Pri | Owner | Work | Acceptance |
|---|---|---|---|---|
| T01 | P0 | OpenCode | Build `tickets.jsonl` from `data/real_kalshi_combos.jsonl` (mixed placement, grade and correction rows), receipts and `legs_all.jsonl` | Cash walk matches the ledger to the cent for Dec 26 or lists every gap; cash-outs separated; `settled_if_held` filled; no empty-product expected wins |
| T02 | P0 | OpenCode | Shadow `exposure.py`: §4.1 measures over all of a date's fills | On Dec 25, reports the DEN@GSW steals leg on all three cashed tickets with value share 1.0 among them; unit test for R = 1 on duplicates |
| T03 | P0 | OpenCode | Implement CLA-007's family cap (do not write a second one) and check every live placer goes through `scripts/place_combo.py` | Replay of Dec 26 flags rung-split exposure; `scripts/check_placers_use_gate.py` clean |
| T04 | P0 | Freebuff | Fill-ratio curve r_hat(legs, sports, max legs per game, stake) from all quote logs, including rejected quotes | Walk-forward error reported (E6); table in §2.3 replaced; row counts per bin |
| T05 | P0 | Freebuff | Pre-register §7 and start saving the full candidate pool at every decision | Committed prereg before the Dec 27 slate or first following; pool snapshots with quote timestamps |
| T06 | P1 | Freebuff | Replay P0–P5 on exposed December data as a dry run, then confirm on new dates | All four sanity checks pass; endpoints with intervals |
| T07 | P1 | Freebuff | Test reused-leg underperformance (E1); separate reuse from price band, sport and market family | Stratified estimate on new dates; verdict |
| T08 | P1 | OpenCode | `optimizer.py` (§3, §8.4) on `engine/sim.py` or the CLA-002 engine | Matches closed-form f* on single and two-independent-ticket cases within 1%; zero stake when EV ≤ 0; never exceeds a hard cap in property tests |
| T09 | P1 | OpenCode | `tiers.py`: e-process, miss-count test, demotion, `tiers.json` | Null false-promotion ≤ 5% in simulation; stale file forces T0 |
| T10 | P2 | Freebuff | Fit model-error shock variance tau_c by cell and compare ticket-count calibration | E5 report |
| T11 | P2 | OpenCode | Preflight card: expected loss, P(all lose), π_core, N_eff, top value shares, override flag | Written to the preflight file in plain dollars |

Promotion path for any component: UNWIRED → SHADOW_PAPER → LIVE, with the gate edit in a separate reviewed change.

---

## 10. Limits of this report

- The leg and ticket measurements cover one month, 16 to 20 dates, and data already examined by others. The reuse split was chosen after seeing the buckets. Treat it as a hypothesis.
- I did not reconcile my ticket totals against API cash. The all-ticket stake of about $417 is derived from the P&L fields.
- The fill-ratio table rests on 35 rows.
- p/a raised to the leg count assumes legs independent and equally mispriced. It is an approximation.
- I did not run the optimizer, the e-process or the copula. §8.4 is a sketch.
- The cap values, tier thresholds and sleeve percentages are design choices to be tested, not fitted optima. The brief asks for an "optimal split"; no data here can identify one beyond "zero, until something has edge".
- External results (Kelly, Busseti et al., Ville, Baker–McHale style shrinkage) are cited from general knowledge, not re-read in this session.
- Venue capacity, per-market limits and tax treatment were not checked.

---

## Appendix A. Formulas in one place

| Quantity | Formula |
|---|---|
| Ticket EV per $ | q·M − 1 |
| Full Kelly, single ticket | max(0, (qM − 1)/(M − 1)) |
| Log growth at fraction f | q·ln(1 + f(M−1)) + (1−q)·ln(1−f) |
| Break-even per leg | a + 0.07·a(1−a) |
| Fill ratio | r = M·∏a |
| Shared-core ceiling | P(any hit) ≤ ∏_{core} p |
| Ticket correlation | q_a q_b (1/π_S − 1) / sqrt(q_a(1−q_a) q_b(1−q_b)) |
| Effective bets | (Σs)² / (sᵀRs) |
| Reach-target bound, no edge | (W_0 + D)/G |
| Legs to detect edge δ (one-sided 5%, 80% power) | 6.18·p(1−p)/δ² × design effect |

## Appendix B. Reproducing the measured numbers

Run from the repo root. All reads are of JSONL files.

Unique-contract leg edge with date-clustered SE:

```
jq -s -c '(map(select(.result=="hit" or .result=="miss")) | group_by([.ticker,.side])|map(.[0])|map(select(.ask!=null)|{d:.slate_date, e:((if .result=="hit" then 1 else 0 end)-.ask)})) as $u | ($u|length) as $N | (($u|map(.e)|add)/$N) as $m | {N:$N, edge:$m, se:((($u|group_by(.d)|map((map(.e - $m)|add)|.*.)|add)|sqrt)/$N)}' research/loss_autopsy/legs_all.jsonl
```

Reuse split:

```
jq -s -c 'map(select((.result=="hit" or .result=="miss") and .ask!=null)) | group_by([.ticker,.side])|map({d:.[0].slate_date, k:length, e:((if .[0].result=="hit" then 1 else 0 end)-.[0].ask)}) as $u | def cl(a): (a|length) as $N | ((a|map(.e)|add)/$N) as $m | {N:$N, edge:$m, se:(((a|group_by(.d)|map((map(.e - $m)|add)|.*.)|add)|sqrt)/$N)}; {reuse1:cl($u|map(select(.k==1))), reuse3plus:cl($u|map(select(.k>=3)))}' research/loss_autopsy/legs_all.jsonl
```

Expected against actual all-hit tickets:

```
jq -s -c '(group_by(.combo)|map((map(select(.result!="void"))) as $L | {n:length, miss:($L|map(select(.result=="miss"))|length), priced:(($L|map(select(.ask==null))|length)==0), pa:(reduce ($L[]|.ask//1) as $x (1; .*$x))})) | map(select(.priced)) | {priced:length, expected:(map(.pa)|add), zero_miss:(map(select(.miss==0))|length)}' research/loss_autopsy/legs_all.jsonl
```

Fill ratio by leg count:

```
jq -s -c 'map(select(.fill_multiple_net!=null and .fair_mult!=null and .n_legs!=null and .fair_mult>0)|{n:.n_legs, r:(.fill_multiple_net/.fair_mult)}) | map(.+{b:(if .n<=10 then "02-10" elif .n<=20 then "11-20" elif .n<=40 then "21-40" elif .n<=70 then "41-70" else "71+" end)})|group_by(.b)|map({b:.[0].b, k:length, median:(map(.r)|sort|.[(length/2|floor)])})' data/real_kalshi_combos.jsonl
```
