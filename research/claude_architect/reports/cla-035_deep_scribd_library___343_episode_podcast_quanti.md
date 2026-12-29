# CLA-035 — Deep Scribd Library & 343-Episode Podcast Quantitative Formula Extraction

**Author:** Claude Architect (Worker 5) · **Date:** 2026-12-26 (PST) · **Status:** research/spec only

**Scope held:** no production code edited, no live SQLite opened, no daemons touched, nothing pushed, no secrets read. All numbers below come from markdown/JSON/JSONL files in the repo.

**Tooling caveat (read first):** this runner denies `python3` and DuckDB, so every calculation here was done with inline `jq` (logistic IRLS, cluster sandwich errors, Kelly bisection). The Python modules in section 6 were **written but not executed**; each ships with test vectors computed independently in `jq`, and ticket T01 is to run them. The jq programs are saved in `research/claude_architect/reports/CLA-035_scripts/queries.md`.

---

## 1. Bottom line

1. **The two corpora are a source of risk controls, not alpha.** Every completed child study of the Scribd and podcast extractions is NO EDGE (13 of 13: FBQ-697, 698, 699, 701, 702, 724, 727, 739, 741, 742, 743, 744, 745), and the SCRIBD-B01..B07 batches themselves produced no promoted fix. Of 222 extracted Scribd items only 28 are NEW against `MASTER_FINDINGS.md`; 84 are already known and 110 are variants.
2. **The highest-leverage formula in either corpus is the price-controlled edge regression** (Scribd B05-02 / S04-05): `logit P(hit) = a + b_mkt·logit(ask) + b_edge·(logit p_model − logit ask)`. It converts "what Kelly fraction should we use" from an opinion (the podcasts say half, quarter, an eighth) into an estimate: for one binary bet expected log growth is linear in `p`, so the right stake is Kelly at the posterior mean, and the Kelly multiplier is approximately `b_edge`.
3. **On our own settled placed legs `b_edge` is not distinguishable from zero.** 2,692 unique settled Kalshi legs, 15 dates (Dec 1–25 plus 5 November rows): `b_edge = −0.295`, date-clustered 95% CI [−0.95, +0.36]. NBA only: +0.103 [−0.11, +0.32]. YES legs: −0.66 [−1.21, −0.11]; NO legs: +0.30 [−0.17, +0.77]. This agrees with FBQ-724 on all quotes (0.018 and 0.033, CIs spanning zero). The measured Kelly multiplier today is 0.
4. **Forward check (train ≤ Dec 10, test Dec 16–25, 1,518 legs, 6 dates):** adding the model-edge term made log loss *worse* than a two-parameter market recalibration by 0.0013 nats (date-clustered CI [+0.0005, +0.0021]). Full Kelly at `p_cal` would have asked for 3.7 bankrolls per date across 166 legs; Kelly at the market-anchored posterior stakes nothing.
5. **The podcast rule "divide Kelly by 1 + (n−1)ρ" is safe for longshot tickets and unsafe for stacks of high-priced legs.** Against the exact optimum it is within 4% of the right stake for two overlapping 40x–150x tickets, but for ten 87c legs with ρ = 0.1 it asks for 121% of bankroll (exact: 71%), and at ρ = 0.2 it earns 45% of the achievable growth. Use the exact solver in section 6.1; keep the closed form as a sanity check only.
6. **Overlapping tickets have a closed-form correlation.** Two all-hit tickets that share a core and have independent satellites with hit probabilities `S_A`, `S_B` are correlated `ρ = P_K·S_A·S_B·(1−P_K) / sqrt(P_A(1−P_A)·P_B(1−P_B))`; with equal satellites `ρ = S(1−P_K)/(1−P_K·S)`, roughly the satellite hit probability. Ignoring it costs 14% of growth at S = 0.5 and 41% at S = 0.8.
7. **Certification needs an effective sample size.** On the placed-leg ledger the calibration residual has a design effect of 1.66 (event clusters) to 1.88 (date clusters): 2,692 legs carry the information of about 1,430–1,620 independent ones. The 85–95% `p_cal` bucket (1,536 legs, hit 88.8%, claimed 89.4%) has a Wilson lower bound of 87.1% treated as independent and 86.8% event-clustered; both miss the blueprint's "claimed minus 2 pp" line (87.4%).
8. **Microstructure: taking is the cheaper side for us in NBA.** FBQ-699's maker simulation (1c spreads, 60 minutes before tip) shows bid fills 7.2 pp worse than unconditional in NBA and no detectable penalty in NCAAB. Under a Glosten–Milgrom model that implies an informed share of at least ~14% in NBA and ~9.5% pooled, far above what a 1c spread pays for. The only maker cell worth a forward test is NCAAB.
9. **Four errors in the extraction ledger were found and corrected** (section 5.6): a wrong Bayes simplification in S06-12, a Shin overround example in S07-18 that does not reproduce, a mean–variance Kelly shortcut that overbets a 90c leg by 24%, and a two-outcome Shin de-vig that is identical to the additive method.
10. **Coverage gap:** Scribd batch 8 (139 of 1,114 chunks) was never extracted (the Freebuff run ended in `timeout` at 5,400 s), 33 documents failed transiently at harvest, and the poker/decision-science podcast batch (FBQ-700, 36 episodes) is still `launched`.

---

## 2. Corpus inventory and coverage

### 2.1 Scribd library

| Item | Value | Source |
|---|---:|---|
| Documents in corpus | 303 | `research/discovery/scribd_docs/corpus/catalog.json` |
| Words | 1,967,293 | same |
| Buckets | advanced_stats 62, betting_pricing 62, analytics_coaching_injury 60, ml_models 60, quant_trading 59 | same |
| Candidate chunks | 1,114 in 8 batches | `corpus/freebuff_batches/index.json` |
| Chunks extracted | 975 (batches 1–7) | `research/freebuff_runs/scribd_b0{1..7}_extraction.json` |
| Chunks not extracted | 139 (batch 8) | `logs/SCRIBD-B08_scribd_batch_08_extra.status.json`: `state: timeout`, 5,400 s |
| Harvest failures | 4 empty/preview, 33 transient | `corpus/harvest_log.json` |

| Batch | Items | NEW | PARTIAL | KNOWN |
|---|---:|---:|---:|---:|
| B01 | 44 | 3 | 24 | 17 |
| B02 | 30 | 4 | 9 | 17 |
| B03 | 35 | 5 | 16 | 14 |
| B04 | 26 | 5 | 14 | 7 |
| B05 | 38 | 5 | 19 | 14 |
| B06 | 23 | 2 | 12 | 9 |
| B07 | 26 | 4 | 16 | 6 |
| **Total** | **222** | **28** | **110** | **84** |

Batch 8, first-pass keyword scan done for this brief (not a full extraction): 129 "copula" hits (Trivedi & Zimmer, *Dynamic Copulas with Long Range Dependence*, a copula pairs-trading note), 43 "poisson", 20 "calibration", 11 "kelly", 11 "inventory", 8 "market maker". The Kelly hits are the conclusion and reference pages of *Optimal Betting Strategy Win-Draw-Loss* (docs 175184181 and 382752456), whose formulas batch 4 already captured as S04-17, so batch 8 holds no new sizing formula. Its untouched microstructure chunks are Madhavan's practitioner guide (470165503#28), *High Frequency Market Microstructure Insights* (283219060), *Order Imbalance and Stock Returns* (900689279#22), a no-transaction-band hedging appendix (1069618256#32, formula A.3 for expected time between hedges) and *Digital Options: Pricing and Greeks* (636664159#1). The FX market-making chunk (467007843#2) is unusable: its text is a font-substitution cipher.

Transient-failed documents that match this brief by title and are worth a retry: *Ergodicity and Gambling* (1099249835), *calibration* (515384747), *An Experimental Investigation of Calibration Techn…* (1027117794), *Discrimination vs Calibration* (1048086552), *Calibration Imbalanced Data* (981888601), *tail dependence for heavy-tailed scale mixtures…* (801664983), *Copula Functions for Residual Dependency* (1009008539), Adrian & Brunnermeier *CoVaR* (379007981).

### 2.2 Podcast corpus

| Item | Value | Source |
|---|---:|---|
| Episodes | 343 | `research/discovery/podcast_alpha/corpus/catalog.json` |
| Words | 3,061,748 | same |
| Categories | sharp_betting 86, analytics_film 78, quant_trading 57, coaching_incentives 51, poker_decision 36, sports_science_injury 35 | same |
| Theme "correlation / parlays / RFQ / market making" | 180 episodes with ≥3 distinct terms | `analysis/theme_summary.md` |
| Theme "pricing / calibration / decision" | 112 episodes | same |

| Extraction | Category | Episodes | Ideas logged | Tested, no edge | Not testable yet | Verdict |
|---|---|---:|---:|---:|---:|---|
| FBQ-697 | sharp betting and pricing | 86 | 24 | 18 | 6 | NO EDGE |
| FBQ-698 | analytics and scheme | 78 | — | — | — | NO EDGE |
| FBQ-699 | quant trading and market making | 57 | 32 | 20 | 12 | NO EDGE |
| FBQ-700 | poker and decision science | 36 | — | — | — | still `launched` |
| FBQ-701 | injury and workload | 35 | — | — | — | NO EDGE |
| FBQ-702 | coaching and incentives | 51 | — | — | — | NO EDGE |

Idea counts for FBQ-697 and FBQ-699 were recounted from the JSONL ledgers in `podcast_alpha/freebuff_extracts/`; the other three ledgers were not recounted.

**What I read and what I did not.** The raw stores (`episodes.jsonl.gz`, `scribd_docs.jsonl.gz`) are gzip files this runner cannot open. I worked from the seven Scribd extraction JSON files (all 138 non-KNOWN items read with their formulas), the batch 8 markdown, the FBQ-697 and FBQ-699 idea ledgers (56 ideas, all read), the podcast theme index and triage, and the study summaries in `MASTER_FINDINGS.md`. I did not re-read the 343 transcripts.

### 2.3 What the corpora have already produced

| Study | Origin | What it tested | Verdict |
|---|---|---|---|
| FBQ-724 | Scribd B05-02 / S04-05 | `b_edge` audit and market-shrinkage gate, 28,629 YES legs, 20 ET dates | NO EDGE; `b_edge` 0.018 (35–70c) and 0.033 (80–95c), CIs span zero; shrinking to market improves Brier |
| FBQ-727 | Scribd B01-27 / S07-09 | split-half reliability, EB shrinkage, Yeo–Johnson ratings | NO EDGE |
| FBQ-699 §2 | podcast Q01–Q13 | maker fills, spread, depth imbalance | NO EDGE; maker fill ROI −5.5% [−8.5, −1.9] pooled at 1c, 60 min |
| FBQ-699 §4 | podcast Q19–Q26 | fractional and correlation-adjusted Kelly | NO EDGE; every Kelly path on real `model_p` ruins |
| FBQ-697 | podcast | CLV, steam fade, favourite shading, same-player correlation | NO EDGE |
| FBQ-739 | podcast alpha 8 | stoppage-only vs mid-play cash-out | NO EDGE |
| FBQ-741 | podcast alpha 1 | implied legs and correlation-sign disagreements | NO EDGE |
| FBQ-742 | podcast alpha 4 | early injury exits, Protected vs standard | NO EDGE (only 4 ET dates of PROT quotes; fail-closed) |
| FBQ-743 | podcast alpha 2 | CFB key numbers, bowls and late season | NO EDGE |
| FBQ-744 | podcast alpha 3 | NBA 2PA/3PA/FTA points decomposition | NO EDGE |
| FBQ-745 | 5 new episodes | hypothesis batch | NO EDGE |
| FBQ-740 | podcast alpha 6 | untested SGP correlations | still `launched` |

Prior Kelly work outside these corpora, all NO EDGE as sizing rules: SLQ-002 (edge-uncertainty Kelly; "most robust rule is Kelly = 0"), XRES-019 (correlated risk units; full Kelly ungrouped ruins 100%), GH-006 (fill-uncertainty Kelly), FBQ-143, FBQ-199, FBQ-229 (CVaR / correlation slate Kelly), FBQ-250, FBQ-265 (water-filling), FBQ-267 (minimax robust Kelly), FBQ-358 (multivariate Kelly). One sizing-adjacent DEPLOYABLE FIX exists: Kelly / maximum-affordable final-leg hedging beats riding (Δ log-wealth +0.27 to +0.34 on both folds), though its forward 2026-27 fold was not scored.

**Caution carried from CLA-032:** about 18 `research/freebuff_runs/fbq*.py` scripts share a Student-t market-baseline fitter (`fit_b1_t`) with a sign-flipped degrees-of-freedom gradient, which makes a challenger look better than the baseline. I did not check whether the studies in this table use it. Any future "beats `B1_market_close`" claim from the tests proposed here must pass a finite-difference gradient check on its baseline (protocol rule P7, section 8.1).

---

## 3. Formula catalogue, ranked by leverage

Leverage = (how much it changes a decision we make daily) × (testable on data we hold) × (not already settled). "Verified" means recomputed in this session.

### 3.1 Sizing

| # | Formula | Corpus source | Status in repo | Verified here | Use |
|---|---|---|---|---|---|
| A1 | All-in cost `c = ask + ceil(7·ask·(1−ask))/100`; full Kelly `f* = (p − c)/(1 − c)` | podcast Q19, Q21; Scribd S03-23, S07-26 | `engine/shadow_fixes.py:114` (fee); `engine/parlay.py` uses `edge/(payout−1)`, the same expression | yes: `f*(0.90, 0.87) = 0.2308` | base case |
| A2 | Market-anchored posterior `logit p = a + b_mkt·logit q + b_edge·(logit p_model − logit q)`; stake = Kelly at this `p`; multiplier ≈ `b_edge` | Scribd B05-02, S04-05; podcast Q19 ("fraction shrinks with uncertainty") | FBQ-724 ran the audit on quotes; not wired into sizing, never run on placed legs | yes: section 5.1–5.2 | **replaces the hand-set 0.25** |
| A3 | Exact cluster Kelly: maximise `Σ_k P(k)·log(1 + f(k·b − (n−k)))`, `b = (1−c)/c` | Scribd S04-17 (joint log utility), S04-08 | `size_portfolio` solves the general case by scenarios | yes: tables in 5.3 | audit and caps |
| A4 | Closed form `f = f*/(1 + (n−1)ρ)` | podcast Q19, Q23, Q26 | FBQ-699 simulated it | yes: accurate for longshots, overbets high-priced stacks | sanity check only |
| A5 | Overlap correlation `ρ = P_K·S_A·S_B(1−P_K)/sqrt(P_A(1−P_A)P_B(1−P_B))` | derived here from the blueprint's shared-core structure; motivated by S04-11 (`Var = sᵀCs`) | not found in repo | yes: 5.4 | SAFE-ticket pair sizing |
| A6 | Growth ≈ KL advantage `E_p[log(p̂/q)]` | Scribd S04-08, B01-23 | XRES-008 (no edge as a ranker) | no | reporting metric only |
| A7 | CVaR bound `CVaR_α(Z) = min_ρ [ρ + E(Z−ρ)₊/α]`; volatility-scaled risk | Scribd S03-23, B01-03; podcast Q25 | FBQ-229 | no | already tested |
| A8 | Mean–variance shortcut `f = Σ⁻¹μ` | Scribd S03-23 (MVE), S04-11 | FBQ-358 | yes: **overbets** a 90c leg by 24% (0.287 vs 0.231) | do not use on binaries above ~75c |

### 3.2 Variance and uncertainty estimators

| # | Formula | Corpus source | Status | Verified here | Use |
|---|---|---|---|---|---|
| B1 | Design effect `deff = Var_cluster(mean)/Var_iid(mean)`, `n_eff = n/deff`; equicorrelated form `Var(mean_L) = σ²[ρ + (1−ρ)/L]`, `L_eff = 1/[ρ + (1−ρ)/L]` | Scribd S07-04 (stated for ensembles) | clustered bootstraps are standard in FBQ studies; the certification gate uses plain Wilson | yes: deff 1.66–1.88 on placed legs | certification, power planning |
| B2 | Wilson lower bound at `n_eff` | blueprint Layer 3 + B1 | not in the gate | yes: 5.5 | certified buckets |
| B3 | CR1 cluster sandwich for logistic: `V = H⁻¹(Σ_g s_g s_gᵀ)H⁻¹·G/(G−1)`, `t(G−1)` intervals | Scribd S04-05, S04-13, B05-32 (cluster-robust errors) | FBQ-724 | yes: 5.1 | every regression gate |
| B4 | Ticket log-probability error: `SD(log P̂) = sqrt((1−r)Σg_i² + r(Σg_i)²)`, `g_i = (1−p_i)·se_logit,i` | derived here; motivated by blueprint "one equation" and podcast Q19 | not found | yes: 20 legs at 0.90, se 0.3 → 0.134 (r = 0), 0.322 (r = 0.25), 0.600 (r = 1) | ticket EV gate |
| B5 | 90% interval coverage `(1/N)Σ 1[y_i ∈ CI_i]` and posterior predictive checks | Scribd S02-18, S04-03, S06-06 | partial | no | model QA |
| B6 | Split-half reliability and bootstrap stability | Scribd B01-27 | FBQ-727 NO EDGE | no | done |
| B7 | Tail-dependence ratio `R = P̂(x≤q₁, y≤q₂)/(0.05·0.05)`, flag `R > 2`; Kendall/Spearman acceptance within 2 SE | Scribd S04-01, S06-18, B01-06 | FBQ-648 done, FBQ-772 queued | no | covered by FBQ-772 |

### 3.3 Pricing-efficiency tests and de-vig

| # | Formula | Corpus source | Status | Verified here |
|---|---|---|---|---|
| C1 | Forecast-encompassing regression (same as A2) with WLS weight `1/[p(1−p)]` variant | Scribd S04-05, S04-13, B05-32 | FBQ-724 | yes |
| C2 | Multinomial-logit efficiency test `log(p_j/p_ref) = α_j + β_j·logit π_j`, H0: α = 0, β = 1, LR ~ χ² | Scribd S03-09, S07-12, S06-04 | not run as such | the binary analogue gives `b_mkt = 0.82` [0.70, 0.94] on placed legs |
| C3 | Favourite–longshot table by implied-probability decile | Scribd S03-12, S07-24 | MASTER line 596 family | no |
| C4 | Shin de-vig `p_i = [sqrt(z² + 4(1−z)π_i²/Π) − z]/(2(1−z))` | Scribd S07-18, S07-26, S04-07 | XRES-006 and MASTER line 596: choice of de-vig method is immaterial | yes: two-outcome Shin equals additive de-vig |
| C5 | Wrapper-quote filter: drop quotes with spread ≥ W | Scribd S04-06 (NEW) | not tested | no |

### 3.4 Market microstructure

| # | Formula | Corpus source | Status | Verified here |
|---|---|---|---|---|
| D1 | Glosten–Milgrom quotes for a binary: `ask = P(v=1 given buy)`, `bid = P(v=1 given sell)` | Scribd S06-12, S03-28, B01-43 | diagnostics only | yes, and inverted for an informed share (5.7) |
| D2 | Adverse selection of a fill `E[y given fill] − E[y]`; realized spread `2·D·(P − mid_{t+τ})` | podcast Q05, Q06, Q10, Q11; Scribd S06-19, B01-43 | FBQ-400 simulator, XRES-010, FBQ-699 | used FBQ-699 table |
| D3 | Microprice `(P_bid·V_ask + P_ask·V_bid)/(V_bid + V_ask)`; OBI `(ΣV_bid − ΣV_ask)/(ΣV_bid + ΣV_ask)` | Scribd S03-15, S03-01; podcast Q09, Q12 | FBQ-562 launched; FBQ-699 no edge | no |
| D4 | VPIN `Σ abs(V_B − V_S)/(N·V)` on equal-volume buckets | Scribd S03-16 (NEW), S06-19 | not tested | no |
| D5 | Huang–Stoll three-way spread decomposition | Scribd S07-21 (NEW) | not testable: no signed trade tape | no |
| D6 | Stoll / Avellaneda–Stoikov inventory quote `m = p* − β·I`, `S = 2(A + λq)`, `λ = ½σ²ZT` | Scribd B01-31, B05-34, S06-11; podcast Q07, Q08, Q27 | GH-009 NO EDGE (post-fee ROI −9.8%) | no |
| D7 | Compound-Poisson Skellam quote jumps: `N_t ~ Poisson(λt)`, `J ~ Skellam(μ₁, μ₂)` | Scribd S03-14 (NEW), S06-03, S07-13 | not tested on Kalshi quotes | moments only |
| D8 | Roll spread `2·sqrt(−Cov(ΔP_t, ΔP_{t−1}))`; Amihud `abs(R)/DVol` | Scribd S06-19 | not tested | no |
| D9 | Kyle lambda `λ = σ_v/(2σ_u)`; OIB return regression with lag reversal | Scribd S03-28, S07-23, S02-14, B05-27 | not tested | no |

Distribution-model items (LKJ priors, tier-mixture team priors, zero-inflated and truncated count models, Yeo–Johnson state space, Bayesian model averaging with Occam's window, blade-chest intransitivity) are outside this brief's four themes and are already queued or completed elsewhere (FBQ-707, FBQ-727, FBQ-766 to FBQ-772); they are not re-proposed.

---

## 4. Derivations that the catalogue rests on

**4.1 Why "fractional Kelly" is a shrinkage estimate, not a risk preference.** A stake of fraction `f` on a $1 binary bought at all-in cost `c` turns wealth into `1 + f(1−c)/c` on a hit and `1 − f` on a miss. Expected log growth `G(f; p) = p·log(1 + f·b) + (1−p)·log(1 − f)`, `b = (1−c)/c`, is linear in `p`. If `p` is uncertain with posterior mean `p̄`, then `E_p[G(f; p)] = G(f; p̄)`, so the growth-optimal stake is `f = (p̄ − c)/(1 − c)`: full Kelly at the posterior mean. All of the caution belongs in `p̄`. With the posterior written as A2 and `a ≈ 0`, `b_mkt ≈ 1`, `p̄ − q ≈ b_edge·(p_model − q)`, so the stake is approximately `b_edge` times the naive Kelly stake. "Quarter Kelly" is the claim `b_edge ≈ 0.25`. That claim is testable, and section 5.1 tests it.

**4.2 Correlated legs.** For `n` simultaneous bets the objective is `E log(1 + Σ f_i r_i)` over the joint outcome distribution (S04-17). For exchangeable legs with pairwise correlation `ρ` the second-order expansion gives `f_i ∝ 1/(1 + (n−1)ρ)`, because `Σ = σ²[(1−ρ)I + ρ·11ᵀ]` has `Σ⁻¹1 = 1/(σ²(1 + (n−1)ρ))`. The expansion ignores two things that matter for our legs: the wealth constraint `Σf < 1` and the strong negative skew of a high-priced binary (lose 100% of stake, win 15%). Section 5.3 measures how much.

**4.3 Overlapping tickets.** Ticket A hits when core K and satellite set A both hit: `P_A = P_K·S_A`. With independent satellites `P(A and B) = P_K·S_A·S_B`, so `Cov = P_K·S_A·S_B·(1 − P_K)`. Dividing by the two Bernoulli standard deviations gives A5. For equal satellites this simplifies exactly to `ρ = S(1 − P_K)/(1 − P_K·S)`.

**4.4 Ticket probability error.** `log P = Σ log p_i` and `d log p/d logit p = 1 − p`, so a logit error with standard error `se_i` on leg `i` moves `log P` by `g_i = (1 − p_i)·se_i`. If any two legs' logit errors have correlation `r` (a shared calibration shift), `Var(log P̂) = (1 − r)Σg_i² + r(Σg_i)²`. The shared part grows with `n²`, which is the Nov 4 failure in the blueprint: a common overstatement does not diversify across legs.

---

## 5. New quantitative results from this brief

Data for 5.1, 5.2 and 5.5: `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl`, the deduplicated placed-leg ledger rebuilt from `data/real_kalshi_combos.jsonl` (one row per market ticker and side, median ask and `p_cal`, settled outcome). Of 9,751 settled contracts, 2,692 have both an ask and a `p_cal` strictly inside (0.01, 0.99): 1,886 NBA, 435 NCAAB, 347 NHL, 24 NFL; 1,300 YES and 1,392 NO; 15 dates, of which 2,687 rows fall in Dec 1–25.

**Selection caveat that applies to all of section 5:** these are legs the system chose to place, so the range of `p_cal − ask` is truncated and the sample is not the quote universe. 59% of them had `p_cal` below the ask (mean logit gap −0.081, SD 0.420).

### 5.1 Price-controlled edge regression on placed legs

Model: `logit P(y=1) = a + b_mkt·logit(ask) + b_edge·(logit p_cal − logit ask)`. Newton IRLS; CR1 sandwich clustered by date; intervals use `t(G−1)`.

| Sample | n | Dates | a | b_mkt (SE) | b_edge | Clustered SE | 95% CI for b_edge | iid SE |
|---|---:|---:|---:|---:|---:|---:|---|---:|
| All | 2,692 | 15 | 0.248 | 0.819 (0.055) | **−0.295** | 0.305 | [−0.950, +0.360] | 0.160 |
| YES | 1,300 | 13 | 0.351 | 0.668 (0.058) | **−0.660** | 0.252 | [−1.210, −0.110] | 0.204 |
| NO | 1,392 | 13 | −0.194 | 1.187 (0.221) | **+0.302** | 0.215 | [−0.166, +0.770] | 0.204 |
| NBA | 1,886 | 12 | 0.144 | 0.892 (0.092) | **+0.103** | 0.097 | [−0.110, +0.317] | 0.218 |

Reading:

- No sample shows `b_edge` reliably above zero. The pooled point estimate is negative.
- The YES interval excludes zero on the negative side, but four samples were examined; a Holm adjustment puts that result at roughly p ≈ 0.09 (t = −2.62 on 12 degrees of freedom, times four). Treat it as a lead for T02, not a finding.
- `b_mkt` is below 1 for the pooled sample ([0.70, 0.94]) and for YES ([0.54, 0.79]): at equal model and market probability, high-priced placed YES legs hit less often than their ask. Fitted hit rates at `p_cal = ask`:

| Ask | All | YES | NO |
|---:|---:|---:|---:|
| 0.70 | 0.719 | 0.715 | 0.693 |
| 0.85 | 0.841 | 0.819 | 0.866 |
| 0.95 | 0.935 | 0.910 | 0.965 |

- With 12–15 clusters the sandwich errors are themselves noisy (the pooled intercept's clustered SE is smaller than its iid SE, a sign of that). The intervals are indicative.

### 5.2 Forward split

Train on dates ≤ Dec 10 (1,169 legs, 8 dates), skip Dec 12 (5 legs, embargo), test on Dec 16–25 (1,518 legs, 6 dates, hit rate 87.9%). Train coefficients: three-parameter `[0.189, 0.840, −0.450]`; market-only `[0.053, 0.919]`.

| Forecast on the test set | Log loss | Brier |
|---|---:|---:|
| Raw ask | 0.36203 | 0.104647 |
| `p_cal` (model) | 0.36284 | 0.104946 |
| Market-only recalibration (2 parameters) | **0.36149** | **0.104633** |
| Market + model edge (3 parameters) | 0.36281 | 0.104915 |

| Paired difference in log loss | Mean | Date-clustered SE | Reading |
|---|---:|---:|---|
| (market + edge) − (market only) | +0.00131 | 0.00032 | CI [+0.0005, +0.0021]: the edge term hurts |
| `p_cal` − ask | +0.00081 | 0.00279 | no difference |
| market-only − ask | −0.00054 | 0.00114 | no difference |

Hypothetical single-contract economics on the test legs (each leg bought alone at its ask plus the exact taker fee; the legs were in fact bought inside combos, so this is a diagnostic, not realized P&L):

| Rule | Legs staked | Sum of bankroll fractions | Return per $ staked |
|---|---:|---:|---:|
| Flat, every leg | 1,518 | — | −1.81% (SE 1.26%) |
| Flat, legs with `p_cal` > cost | 166 | — | −0.64% (SE 0.98%) |
| Full Kelly at `p_cal` | 166 | 22.0 (3.67 per date; mean 13.3% per leg) | −0.38% |
| Full Kelly at unclipped 3-parameter posterior | 45 | 2.65 | −3.1% |
| Full Kelly at market-only recalibration, or with `b_edge` clipped at 0 | 0 | 0 | — |

Two points. First, full Kelly on high-priced legs is enormous (13% of bankroll per leg on average), so any error in `p` is expensive; the 1% per-ticket and 3% per-day caps in `engine/parlay.py:size_portfolio` are what actually set the stake for such legs. Second, the unclipped posterior staked 45 legs only because a negative `b_edge` turns disagreement into a contrarian bet; module 6.1 clips `b_edge` to [0, 1] for that reason.

### 5.3 Correlation-scaled Kelly against the exact optimum

Joint law: common-shock mixture (with probability ρ all legs share one draw, otherwise independent). Pairwise Bernoulli correlation equals ρ, and for a given ρ this law has the heaviest "all legs lose" tail, so it is the conservative reference. Stakes are per leg, as a fraction of bankroll. "Growth kept" = growth at the rule's stake ÷ growth at the exact stake.

Two legs:

| p, cost | ρ | Single-leg f* | Exact f | Rule f*/(1+ρ) | Growth kept by rule | Growth kept by ignoring ρ |
|---|---:|---:|---:|---:|---:|---:|
| 0.90, 0.87 | 0.2 | 0.2308 | 0.1855 | 0.1923 | 99.8% | 92.2% |
| 0.90, 0.87 | 0.6 | 0.2308 | 0.1409 | 0.1442 | 99.9% | 43.2% |
| 0.90, 0.87 | 0.8 | 0.2308 | 0.1267 | 0.1282 | 100.0% | 4.1% |
| 0.60, 0.55 | 0.2 | 0.1111 | 0.0917 | 0.0926 | 100.0% | 95.3% |
| 0.60, 0.55 | 0.6 | 0.1111 | 0.0691 | 0.0694 | 100.0% | 61.1% |

Five and ten legs:

| p, cost | n | ρ | Exact f | Rule f | Exact total | Rule total | Growth kept by rule |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0.90, 0.87 | 5 | 0.1 | 0.1277 | 0.1648 | 0.639 | 0.824 | 80.1% |
| 0.90, 0.87 | 5 | 0.2 | 0.1037 | 0.1282 | 0.518 | 0.641 | 90.4% |
| 0.90, 0.87 | 5 | 0.4 | 0.0778 | 0.0888 | 0.389 | 0.444 | 97.2% |
| 0.90, 0.87 | 10 | 0.1 | 0.0712 | 0.1215 | 0.712 | **1.215** | infeasible (stake exceeds bankroll) |
| 0.90, 0.87 | 10 | 0.2 | 0.0569 | 0.0824 | 0.569 | 0.824 | 44.7% |
| 0.90, 0.87 | 10 | 0.4 | 0.0413 | 0.0502 | 0.413 | 0.502 | 93.0% |
| 0.60, 0.55 | 5 | 0.2 | 0.0589 | 0.0617 | 0.294 | 0.309 | 99.7% |
| 0.60, 0.55 | 10 | 0.2 | 0.0359 | 0.0397 | 0.359 | 0.397 | 98.7% |

The rule is fine near even money and fails where our legs live. In these tables it overbets in every row; it is not a bound in general, because for the longshot tickets of 5.4 it lands slightly under the exact stake. These tables assume `p` is known; with the `b_edge` evidence above, the practical stake is far lower still.

### 5.4 Two overlapping tickets

Equal tickets, payout `1/cost`, shared core with hit probability `P_K`, independent satellites each `S`.

| Ticket | P_K | S | P(hit) | ρ exact | Single f* | Exact f each | Rule f*/(1+ρ) | Growth kept by rule | Growth kept ignoring overlap |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 40x | 0.070 | 0.5 | 0.0350 | 0.482 | 1.026% | 0.715% | 0.692% | 99.9% | 85.9% |
| 40x, heavy overlap | 0.0437 | 0.8 | 0.0350 | 0.793 | 1.022% | 0.579% | 0.570% | 100.0% | 58.7% |
| 40x, light overlap | 0.175 | 0.2 | 0.0350 | 0.171 | 1.026% | 0.897% | 0.876% | 100.0% | 98.4% |
| 150x | 0.020 | 0.5 | 0.0100 | 0.495 | 0.336% | 0.233% | 0.224% | 99.9% | 86.7% |
| 4x | 0.500 | 0.6 | 0.3000 | 0.429 | 6.667% | 4.711% | 4.667% | 100.0% | 84.3% |

For the blueprint's "two overlapping SAFE tickets" the closed form is good enough: compute ρ from A5 and divide each ticket's Kelly stake by `1 + ρ`. At quarter Kelly a 40x ticket's stake is 0.18–0.26% of bankroll, under the 1% cap, so here the Kelly arithmetic, not the cap, sets the stake.

### 5.5 Effective sample size for certification

| Residual | n | Mean | iid SE | Date-cluster SE (G = 15) | deff | Event-cluster SE (G = 259) | deff | Event ICC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| y − p_cal | 2,692 | +0.02 pp | 0.68 pp | 0.93 pp | 1.88 | 0.87 pp | 1.66 | 0.026 |
| y − ask | 2,692 | −0.65 pp | 0.67 pp | 0.89 pp | 1.78 | 0.90 pp | 1.82 | 0.032 |
| y − p_cal, bucket 0.85–0.95 | 1,536 | −0.59 pp | 0.81 pp | 0.73 pp (G = 14) | 0.81 | 0.95 pp (G = 217) | 1.40 | 0.021 |

- Legs within one event share about 2–3% of their residual variance. With a size-weighted 27 legs per event that is enough to cut the effective sample by 30–45%.
- The date-clustered deff below 1 in the bucket row is noise from 14 clusters; module 6.2 never credits a deff under 1.
- Applied to the 85–95% bucket (1,364 hits in 1,536, 88.8%): Wilson 95% lower bound 87.13% if independent, 86.80% at the event-clustered `n_eff` of 1,097. Mean claimed probability is 89.39%, so the blueprint line "claimed minus 2 pp" is 87.39%. The bucket misses under both calculations, by 0.3 pp and 0.6 pp.
- For planning: the slope `b_edge` has a much larger design effect than a mean (clustered SE 0.305 against iid 0.160, a ratio of 3.6 in variance).

### 5.6 Corrections to the extraction ledger

| Item | What the ledger says | What is right |
|---|---|---|
| S06-12 | `P(v=v_H given buy) = μθ/[μθ + (1−μ)γ]` "(example 5/8)" | The numerator drops a term. From the stated likelihoods `P(buy given v_H) = μ + (1−μ)γ`, `P(buy given v_L) = (1−μ)γ`, Bayes gives `[μθ + (1−μ)γθ]/[μθ + (1−μ)γ]`. With μ = 0.25, θ = γ = 0.5 this is 0.3125/0.5 = 5/8; the ledger's version gives 1/4. |
| S07-18 | Shin two-outcome overround `R = [sqrt(p(p+σ)) + sqrt((1−p)(1−p+σ))]/(1−μ) − 1`; "observed R = 6.9% implies σ ≈ 0.06" | At σ = 0.06, p = 0.5, μ = 0 the expression gives R = 5.83%. Reaching 6.9% needs μ ≈ 0.010. Do not use the 0.06 figure as a default. |
| S03-23 / S04-11 | Mean–variance equivalence, `Var = sᵀCs`, as a route to stakes | For a binary at 0.90 bought at 0.87 the second-order stake `m/E[r²]` is 0.287 against exact Kelly 0.231 (+24%). Use the exact solver. |
| S07-18, S07-26 | Shin as a distinct de-vig | For two outcomes Shin and additive de-vig coincide: (0.90, 0.16) → z = 0.0641, p = (0.870, 0.130); additive gives the same. Multiplicative gives 0.849, 2.1 pp lower on the favourite. (The identity was checked on two examples here and is, to my knowledge, a known result; the choice of method was already found immaterial in XRES-006.) |
| S02-20 | "margin_est = 4.09 points → P(win) = 36.9% implies σ ≈ 12.2" | Consistent only if 36.9% is the *underdog's* probability: Φ(4.09/12.2) = 0.631. |
| S04-17 | joint Kelly example "B0 = 0.1357, L0 = 0.0643" | Not checkable: the odds are not in the extract. Do not use as a test vector. |

### 5.7 What the maker numbers imply about informed flow

FBQ-699 (its table columns: sport, minutes to tip, spread, limit, n, fills, fill rate, unconditional payout, fill-conditional payout, adverse selection with CI, fill ROI with CI):

| Cell (bid at 1c spread) | Fills | Fill rate | Adverse selection | Fill ROI |
|---|---:|---:|---|---|
| All sports, 60 min | 2,773 | 10.2% | −4.75 pp [−6.65, −2.45] | −5.54% [−8.50, −1.93] |
| NBA, 60 min | 1,626 | 10.0% | −7.15 pp [−9.65, −4.51] | −7.33% [−11.83, −2.62] |
| NBA, 180 min | 4,753 | 27.8% | −4.65 pp [−6.26, −3.17] | −5.53% [−7.87, −2.97] |
| NCAAB, 90 min | 1,197 | 17.9% | +2.46 pp [−0.76, +5.94] | −0.05% [−5.90, +5.99] |
| NCAAB, 180 min | 1,502 | 27.3% | −0.33 pp [−3.67, +2.32] | −0.93% [−6.76, +3.81] |

In the Glosten–Milgrom model with fair value `p`, informed share `μ` and uninformed traders who buy with probability `γ`, a maker whose bid is hit expects `p − E[v given sell] = μ·p(1−p)/[(1−μ)(1−γ) + μ(1−p)]`. For `γ = 0.5` this is at most about `μ/2` (at `p = 0.5`), so a pooled penalty `ā` implies `μ ≥ 2ā`: **at least 9.5% informed flow pooled and 14.3% in NBA at 60 minutes**. The zero-profit half-spread at that μ is the penalty itself (4.8c and 7.2c), against a posted half-spread of 0.5c. The exact inversion needs the penalty by price bucket, which FBQ-699 does not report; that is ticket T06. NCAAB is the one cell where the interval includes zero.

---

## 6. Copy-ready Python modules

**Status: written, not executed** (no Python in this runner). Each function's expected outputs in 6.5 were computed with `jq` from the same formulas, so a failing vector means a transcription error in the Python, not an unknown.

Suggested home: a new research-only package `research/lib/cla035/` that nothing in `engine/` imports. Dependencies: standard library, `numpy`, `scipy` (both already used by `engine/parlay.py`). For portfolios of many different tickets keep using the scenario optimiser that already exists (`engine/parlay.py:size_portfolio`, exact joint log-wealth by SLSQP, then ×0.25, 1% per ticket, 3% per day); the functions below supply what it lacks: the posterior that should feed it, closed-form audits, and the uncertainty and microstructure estimators.

### 6.1 `sizing_kelly.py`

```python
"""CLA-035 M1. Fee-inclusive binary Kelly, market-anchored shrinkage, correlated clusters and
overlapping tickets. Research / shadow use only. Standard library only."""
from __future__ import annotations

import math

EPS = 1e-6


def logit(p: float) -> float:
    p = min(max(p, EPS), 1.0 - EPS)
    return math.log(p / (1.0 - p))


def expit(x: float) -> float:
    return 1.0 / (1.0 + math.exp(-x))


def kalshi_taker_fee(ask: float) -> float:
    """Exact taker fee per $1-face contract (same rule as engine/shadow_fixes.py:kalshi_taker_fee_ceil)."""
    return math.ceil(7.0 * ask * (1.0 - ask) - 1e-12) / 100.0


def all_in_cost(ask: float) -> float:
    return ask + kalshi_taker_fee(ask)


def kelly_binary(p: float, cost: float) -> float:
    """Full-Kelly bankroll fraction for a $1 binary bought at all-in `cost`.
    For an all-hit ticket pass cost = 1 / decimal_payout."""
    if not 0.0 < cost < 1.0:
        raise ValueError("cost must be in (0, 1)")
    return max(0.0, (p - cost) / (1.0 - cost))


def shrink_to_market(p_model: float, q_market: float, a: float = 0.0,
                     b_mkt: float = 1.0, b_edge: float = 0.0) -> float:
    """Posterior mean used for sizing:
        logit p = a + b_mkt * logit(q) + b_edge * (logit(p_model) - logit(q)).
    Coefficients come from the registry, fitted on strictly earlier ET dates. b_edge is clipped to
    [0, 1]: a negative estimate means "no usable model information", not "bet against the model".
    q_market must be the same price definition the registry was fitted on (ask or mid)."""
    b = min(max(b_edge, 0.0), 1.0)
    lq = logit(q_market)
    return expit(a + b_mkt * lq + b * (logit(p_model) - lq))


def cluster_state_probs(n: int, p: float, rho: float) -> list[float]:
    """P(k of n legs hit) under a common-shock mixture: with probability rho every leg shares one
    draw, otherwise legs are independent. Pairwise Bernoulli correlation equals rho. For a given
    rho this has the heaviest all-miss tail, so it is the conservative reference law."""
    probs = [(1.0 - rho) * math.comb(n, k) * p ** k * (1.0 - p) ** (n - k) for k in range(n + 1)]
    probs[n] += rho * p
    probs[0] += rho * (1.0 - p)
    return probs


def kelly_exchangeable_cluster(n: int, p: float, cost: float, rho: float) -> float:
    """Exact equal-stake full-Kelly fraction PER LEG for n legs with common p, cost and
    pairwise correlation rho (law: cluster_state_probs)."""
    if n < 1 or not 0.0 <= rho <= 1.0:
        raise ValueError("need n >= 1 and 0 <= rho <= 1")
    if p <= cost:
        return 0.0
    b = (1.0 - cost) / cost
    probs = cluster_state_probs(n, p, rho)

    def slope(f: float) -> float:
        return sum(pk * (k * b - (n - k)) / (1.0 + f * (k * b - (n - k)))
                   for k, pk in enumerate(probs))

    lo, hi = 0.0, 0.9999 / n
    if slope(lo) <= 0.0:
        return 0.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if slope(mid) > 0.0:
            lo = mid
        else:
            hi = mid
    return lo


def kelly_cluster_rule(f_single: float, n: int, rho: float) -> float:
    """Closed-form screen f_single / (1 + (n - 1) * rho). Within 4% of the exact stake for
    low-probability tickets; overbets stacks of high-priced legs (CLA-035 section 5.3)."""
    return f_single / (1.0 + (n - 1) * rho)


def overlap_rho(p_core: float, s_a: float, s_b: float) -> float:
    """Outcome correlation of two all-hit tickets that share a core (hit prob p_core) and have
    independent satellites (hit probs s_a, s_b)."""
    pa, pb = p_core * s_a, p_core * s_b
    cov = p_core * s_a * s_b * (1.0 - p_core)
    return cov / math.sqrt(pa * (1.0 - pa) * pb * (1.0 - pb))


def kelly_two_tickets(p_a: float, p_b: float, p_both: float, cost_a: float, cost_b: float,
                      sweeps: int = 100) -> tuple[float, float]:
    """Exact joint full-Kelly fractions for two binary tickets (four states), by coordinate
    bisection on the concave log-wealth objective."""
    ba, bb = (1.0 - cost_a) / cost_a, (1.0 - cost_b) / cost_b
    states = ((p_both, ba, bb), (p_a - p_both, ba, -1.0), (p_b - p_both, -1.0, bb),
              (1.0 - p_a - p_b + p_both, -1.0, -1.0))
    if min(s[0] for s in states) < -1e-12:
        raise ValueError("inconsistent joint probabilities")

    def slope(fa: float, fb: float, axis: int) -> float:
        return sum(pr * (ra, rb)[axis] / (1.0 + fa * ra + fb * rb) for pr, ra, rb in states)

    f = [0.0, 0.0]
    for _ in range(sweeps):
        for axis in (0, 1):
            def g(x: float) -> float:
                return slope(x, f[1], 0) if axis == 0 else slope(f[0], x, 1)
            lo, hi = 0.0, max(0.0, 0.9999 - f[1 - axis])
            if g(0.0) <= 0.0:
                f[axis] = 0.0
                continue
            for _ in range(60):
                mid = 0.5 * (lo + hi)
                if g(mid) > 0.0:
                    lo = mid
                else:
                    hi = mid
            f[axis] = lo
    return f[0], f[1]


def sizing_decision(p_model: float, ask: float, cell: dict, n_cluster: int = 1,
                    rho_cluster: float = 0.0, kelly_mult: float = 0.25,
                    per_ticket_cap: float = 0.01) -> dict:
    """Shadow sizing record for one leg. `cell` is a registry row with keys a, b_mkt, b_edge,
    b_edge_ci_lo, fitted with logit(ask) as the market covariate. Fail-closed: the model edge is
    used only when the lower confidence bound of b_edge is above zero."""
    cost = all_in_cost(ask)
    usable = cell.get("b_edge_ci_lo", -1.0) > 0.0
    b_edge = cell["b_edge"] if usable else 0.0
    p_post = shrink_to_market(p_model, ask, cell["a"], cell["b_mkt"], b_edge)
    f_single = kelly_binary(p_post, cost)
    f_exact = (kelly_exchangeable_cluster(n_cluster, p_post, cost, rho_cluster)
               if n_cluster > 1 else f_single)
    f_rule = kelly_cluster_rule(f_single, n_cluster, rho_cluster)
    return {
        "cost": cost, "p_model": p_model, "p_post": p_post, "b_edge_used": b_edge,
        "f_naive_model": kelly_binary(p_model, cost), "f_single": f_single,
        "f_cluster_exact": f_exact, "f_cluster_rule": f_rule,
        "f_final": min(f_exact * kelly_mult, per_ticket_cap),
        "rule_overbets": f_rule > 1.05 * f_exact,
    }
```

### 6.2 `variance_estimators.py`

```python
"""CLA-035 M2. Cluster-aware uncertainty: design effect, effective-n Wilson bound, cluster-robust
logistic regression, date-block bootstrap, ticket log-probability error. numpy + scipy."""
from __future__ import annotations

import math

import numpy as np
from scipy.stats import t as student_t


def design_effect(resid, cluster) -> dict:
    """deff = Var_cluster(mean) / Var_iid(mean) with the CR1 factor G/(G-1); n_eff = n / deff."""
    resid = np.asarray(resid, float)
    n, m = resid.size, resid.mean()
    v_iid = resid.var(ddof=1) / n
    _, inv = np.unique(np.asarray(cluster), return_inverse=True)
    sums = np.bincount(inv, weights=resid - m)
    g = sums.size
    v_cl = float((sums ** 2).sum()) * g / (g - 1) / n ** 2
    return {"n": int(n), "g": int(g), "mean": float(m), "se_iid": math.sqrt(v_iid),
            "se_cluster": math.sqrt(v_cl), "deff": v_cl / v_iid, "n_eff": n * v_iid / v_cl}


def effective_count(count: float, rho: float) -> float:
    """Equicorrelated effective count: 1 / (rho + (1 - rho) / count). Works for ensemble members
    (Scribd S07-04) and for legs inside one event."""
    return 1.0 / (rho + (1.0 - rho) / count)


def wilson_lower(hits: float, n: float, z: float = 1.96, deff: float = 1.0) -> float:
    """Wilson lower bound evaluated at n_eff = n / max(deff, 1). A deff below 1 is never credited."""
    n_eff = n / max(deff, 1.0)
    ph = hits / n
    centre = ph + z * z / (2.0 * n_eff)
    half = z * math.sqrt(ph * (1.0 - ph) / n_eff + z * z / (4.0 * n_eff ** 2))
    return (centre - half) / (1.0 + z * z / n_eff)


def logit_cluster_fit(X, y, cluster, iters: int = 50, ridge: float = 1e-9) -> dict:
    """Logistic MLE by Newton steps with a CR1 cluster sandwich covariance."""
    X = np.asarray(X, float)
    y = np.asarray(y, float)
    n, k = X.shape
    beta = np.zeros(k)
    for _ in range(iters):
        p = 1.0 / (1.0 + np.exp(-(X @ beta)))
        hess = (X * (p * (1.0 - p))[:, None]).T @ X + ridge * np.eye(k)
        step = np.linalg.solve(hess, X.T @ (y - p))
        beta = beta + step
        if np.max(np.abs(step)) < 1e-10:
            break
    p = 1.0 / (1.0 + np.exp(-(X @ beta)))
    hinv = np.linalg.inv((X * (p * (1.0 - p))[:, None]).T @ X + ridge * np.eye(k))
    _, inv = np.unique(np.asarray(cluster), return_inverse=True)
    g = int(inv.max()) + 1
    scores = np.zeros((g, k))
    np.add.at(scores, inv, X * (y - p)[:, None])
    cov = hinv @ (scores.T @ scores) @ hinv * g / (g - 1)
    return {"beta": beta, "se_cluster": np.sqrt(np.diag(cov)), "se_iid": np.sqrt(np.diag(hinv)),
            "n": int(n), "g": g}


def edge_regression(y, p_model, q_market, cluster) -> dict:
    """Price-controlled edge regression (Scribd B05-02 / S04-05):
        logit P(y=1) = a + b_mkt * logit(q) + b_edge * (logit(p_model) - logit(q)).
    Returns a registry row; intervals use t(G - 1)."""
    q = np.clip(np.asarray(q_market, float), 1e-6, 1.0 - 1e-6)
    pm = np.clip(np.asarray(p_model, float), 1e-6, 1.0 - 1e-6)
    lq = np.log(q / (1.0 - q))
    gap = np.log(pm / (1.0 - pm)) - lq
    fit = logit_cluster_fit(np.column_stack([np.ones_like(lq), lq, gap]), y, cluster)
    tcrit = float(student_t.ppf(0.975, fit["g"] - 1))
    b, se = fit["beta"], fit["se_cluster"]
    return {"a": float(b[0]), "b_mkt": float(b[1]), "b_edge": float(b[2]),
            "se_b_mkt": float(se[1]), "se_b_edge": float(se[2]),
            "b_edge_ci_lo": float(b[2] - tcrit * se[2]), "b_edge_ci_hi": float(b[2] + tcrit * se[2]),
            "n": fit["n"], "g": fit["g"]}


def block_bootstrap_ci(values, cluster, stat=np.mean, reps: int = 2000, seed: int = 0):
    """Percentile interval from resampling whole clusters (ET dates or events)."""
    rng = np.random.default_rng(seed)
    values = np.asarray(values, float)
    ids, inv = np.unique(np.asarray(cluster), return_inverse=True)
    groups = [values[inv == i] for i in range(ids.size)]
    draws = np.empty(reps)
    for r in range(reps):
        pick = rng.integers(0, ids.size, ids.size)
        draws[r] = stat(np.concatenate([groups[i] for i in pick]))
    return float(np.percentile(draws, 2.5)), float(np.percentile(draws, 97.5))


def ticket_log_p_sd(p_legs, logit_se, common_share: float = 0.0) -> float:
    """SD of log(joint hit probability) of an all-hit ticket. Leg i contributes
    g_i = (1 - p_i) * logit_se_i; `common_share` is the correlation between any two legs'
    logit errors (a shared calibration shift)."""
    g = (1.0 - np.asarray(p_legs, float)) * np.asarray(logit_se, float)
    return math.sqrt((1.0 - common_share) * float((g ** 2).sum()) + common_share * float(g.sum()) ** 2)


def ticket_ev_lower(p_joint: float, payout: float, log_sd: float, z: float = 1.0) -> float:
    """Lower bound on the EV multiple p_joint * payout after z standard deviations of
    log-probability error. Gate: require the result to exceed 1."""
    return p_joint * payout * math.exp(-z * log_sd)
```

### 6.3 `pricing_checks.py`

```python
"""CLA-035 M3. De-vig helpers for two-sided sportsbook benchmarks and a favourite-longshot table.
The choice of de-vig method was found immaterial (XRES-006); these exist so every study uses
one implementation. Standard library + numpy."""
from __future__ import annotations

import math

import numpy as np


def devig_multiplicative(pi: list[float]) -> list[float]:
    total = sum(pi)
    return [x / total for x in pi]


def devig_additive(pi: list[float]) -> list[float]:
    margin = (sum(pi) - 1.0) / len(pi)
    return [x - margin for x in pi]


def devig_shin(pi: list[float]) -> tuple[list[float], float]:
    """Shin probabilities p_i = (sqrt(z^2 + 4 (1 - z) pi_i^2 / S) - z) / (2 (1 - z)), with z chosen
    so they sum to 1. For two outcomes the result equals devig_additive."""
    total = sum(pi)

    def probs(z: float) -> list[float]:
        return [(math.sqrt(z * z + 4.0 * (1.0 - z) * x * x / total) - z) / (2.0 * (1.0 - z)) for x in pi]

    lo, hi = 0.0, 0.5
    for _ in range(100):
        z = 0.5 * (lo + hi)
        if sum(probs(z)) > 1.0:
            lo = z
        else:
            hi = z
    z = 0.5 * (lo + hi)
    return probs(z), z


def longshot_table(price, outcome, cluster, bins: int = 10) -> list[dict]:
    """Realized minus implied frequency by price decile, with cluster counts per bin."""
    price = np.asarray(price, float)
    outcome = np.asarray(outcome, float)
    cluster = np.asarray(cluster)
    edges = np.quantile(price, np.linspace(0.0, 1.0, bins + 1))
    rows = []
    for i in range(bins):
        last = i == bins - 1
        mask = (price >= edges[i]) & ((price <= edges[i + 1]) if last else (price < edges[i + 1]))
        if mask.sum() == 0:
            continue
        rows.append({"bin": i, "n": int(mask.sum()), "clusters": int(np.unique(cluster[mask]).size),
                     "mean_price": float(price[mask].mean()), "hit": float(outcome[mask].mean()),
                     "gap": float(outcome[mask].mean() - price[mask].mean())})
    return rows
```

### 6.4 `microstructure.py`

```python
"""CLA-035 M4. Quote-level estimators for Kalshi binaries: microprice, imbalance, spreads,
snapshot VPIN, Glosten-Milgrom quotes and the implied informed share, maker posting gate,
compound-Poisson Skellam quote-jump moments. Research / shadow use only."""
from __future__ import annotations

import math

import numpy as np


def microprice(bid: float, ask: float, bid_size: float, ask_size: float) -> float:
    total = bid_size + ask_size
    return 0.5 * (bid + ask) if total <= 0 else (bid * ask_size + ask * bid_size) / total


def book_imbalance(bid_sizes, ask_sizes) -> float:
    b, a = float(np.sum(bid_sizes)), float(np.sum(ask_sizes))
    return 0.0 if b + a <= 0 else (b - a) / (b + a)


def effective_spread(trade_price: float, mid: float) -> float:
    return 2.0 * abs(trade_price - mid)


def realized_spread(side: int, trade_price: float, mid_later: float) -> float:
    """side = +1 when the taker bought, -1 when the taker sold."""
    return 2.0 * side * (trade_price - mid_later)


def roll_spread(prices) -> float:
    d = np.diff(np.asarray(prices, float))
    if d.size < 3:
        return 0.0
    cov = float(np.cov(d[1:], d[:-1])[0, 1])
    return 2.0 * math.sqrt(-cov) if cov < 0 else 0.0


def vpin_bvc(volumes, dmids, bucket_volume: float, sd_dmid: float, window: int = 50) -> np.ndarray:
    """VPIN on quote snapshots with bulk-volume classification: the buy share of the volume
    traded between two snapshots is Phi(dmid / sd_dmid). sd_dmid must come from earlier data."""
    v = np.asarray(volumes, float)
    d = np.asarray(dmids, float)
    if not sd_dmid > 0 or bucket_volume <= 0:
        return np.array([])
    imbalances, vb, vs, filled = [], 0.0, 0.0, 0.0
    for vol, dm in zip(v, d):
        share = 0.5 * (1.0 + math.erf(dm / sd_dmid / math.sqrt(2.0)))
        remaining = float(vol)
        while remaining > 1e-12:
            take = min(remaining, bucket_volume - filled)
            vb += take * share
            vs += take * (1.0 - share)
            filled += take
            remaining -= take
            if filled >= bucket_volume - 1e-12:
                imbalances.append(abs(vb - vs) / bucket_volume)
                vb = vs = filled = 0.0
    imb = np.asarray(imbalances)
    if imb.size < window:
        return np.array([])
    csum = np.cumsum(np.insert(imb, 0, 0.0))
    return (csum[window:] - csum[:-window]) / window


def gm_quotes(p: float, mu: float, gamma: float = 0.5) -> tuple[float, float]:
    """Zero-profit Glosten-Milgrom (bid, ask) for a $1 binary with fair value p, informed share
    mu, and uninformed traders who buy with probability gamma."""
    ask = (mu * p + (1.0 - mu) * gamma * p) / (mu * p + (1.0 - mu) * gamma)
    bid = (1.0 - mu) * (1.0 - gamma) * p / ((1.0 - mu) * (1.0 - gamma) + mu * (1.0 - p))
    return bid, ask


def implied_informed_share(p: float, adverse: float, gamma: float = 0.5) -> float:
    """Invert p - E[v | our bid was hit] = adverse (a positive number) for the informed share."""
    den = p * (1.0 - p) + adverse * (1.0 - gamma) - adverse * (1.0 - p)
    return float("nan") if den <= 0 else adverse * (1.0 - gamma) / den


def maker_post_ok(p_fair: float, limit: float, adverse_hat: float, maker_fee: float,
                  margin: float = 0.01) -> bool:
    """Post a resting bid at `limit` only if the distance to fair value covers the measured
    fill penalty for this sport / price / time / spread bucket, the fee and a margin."""
    return (p_fair - limit) >= adverse_hat + maker_fee + margin


def skellam_jump_moments(lam: float, mu1: float, mu2: float, minutes: float) -> dict:
    """Quote change in ticks over `minutes` when jumps arrive at rate lam per minute and each
    jump is Skellam(mu1, mu2) (Scribd S03-14, S06-03, S07-13)."""
    mean = lam * minutes * (mu1 - mu2)
    var = lam * minutes * ((mu1 + mu2) + (mu1 - mu2) ** 2)
    return {"mean_ticks": mean, "sd_ticks": math.sqrt(var), "p_no_jump": math.exp(-lam * minutes)}
```

### 6.5 Test vectors (`tests/test_cla035_vectors.py`)

All expected values were computed in this session with `jq`. Tolerance 1e-4 unless noted.

```python
import math

from research.lib.cla035 import microstructure as ms
from research.lib.cla035 import pricing_checks as pc
from research.lib.cla035 import sizing_kelly as sk
from research.lib.cla035 import variance_estimators as ve

TOL = 1e-4


def close(a, b, tol=TOL):
    return abs(a - b) <= tol


def test_fee_and_single_kelly():
    assert close(sk.kalshi_taker_fee(0.87), 0.01)
    assert close(sk.kelly_binary(0.90, 0.87), 0.230769)
    assert close(sk.kelly_binary(0.035, 0.025), 0.010256)


def test_cluster_exact():
    assert close(sk.kelly_exchangeable_cluster(2, 0.90, 0.87, 0.6), 0.140853)
    assert close(sk.kelly_exchangeable_cluster(5, 0.90, 0.87, 0.2), 0.103684)
    assert close(sk.kelly_exchangeable_cluster(10, 0.90, 0.87, 0.2), 0.056895)
    assert close(sk.kelly_exchangeable_cluster(10, 0.90, 0.87, 0.4), 0.041278)
    assert close(sk.kelly_exchangeable_cluster(5, 0.60, 0.55, 0.2), 0.058876)
    assert close(sk.kelly_cluster_rule(0.230769, 10, 0.1), 0.121457)   # total 1.21: infeasible


def test_overlap():
    assert close(sk.overlap_rho(0.07, 0.5, 0.5), 0.481865)
    fa, fb = sk.kelly_two_tickets(0.035, 0.035, 0.0175, 0.025, 0.025)
    assert close(fa, 0.007146, 2e-5) and close(fb, 0.007146, 2e-5)
    fa, _ = sk.kelly_two_tickets(0.3, 0.3, 0.18, 0.25, 0.25)
    assert close(fa, 0.047111, 2e-5)


def test_shrink_clips_negative_edge():
    cell = {"a": 0.189, "b_mkt": 0.840, "b_edge": -0.450, "b_edge_ci_lo": -1.2}
    out = sk.sizing_decision(0.93, 0.87, cell)
    assert out["b_edge_used"] == 0.0 and out["f_final"] == 0.0


def test_wilson_and_log_sd():
    assert close(ve.wilson_lower(1364, 1536), 0.8713)
    assert close(ve.wilson_lower(1364, 1536, deff=1.4007), 0.8680)
    assert close(ve.wilson_lower(264, 300, deff=1.8), 0.8219)
    assert close(ve.ticket_log_p_sd([0.9] * 20, [0.3] * 20, 0.0), 0.134164)
    assert close(ve.ticket_log_p_sd([0.9] * 20, [0.3] * 20, 0.25), 0.321714)
    assert close(ve.ticket_log_p_sd([0.9] * 20, [0.3] * 20, 1.0), 0.6)


def test_devig_and_gm():
    probs, z = pc.devig_shin([0.90, 0.16])
    assert close(z, 0.064111) and close(probs[0], 0.87) and close(probs[1], 0.13)
    assert close(pc.devig_additive([0.90, 0.16])[0], 0.87)
    bid, ask = ms.gm_quotes(0.9, 0.1)
    assert close(ask - 0.9, 0.016667) and close(0.9 - bid, 0.019565)
    assert close(ms.implied_informed_share(0.9, 0.019565), 0.1, 1e-3)
    assert close(ms.implied_informed_share(0.5, 0.0475), 0.095)
```

Data-backed vector for `edge_regression` and `design_effect` (run on `CLA-057_scripts/dataset_a_dedup.jsonl`, rows with ask and `p_cal` strictly inside (0.01, 0.99), clustered by `date`): expect `a = 0.2475`, `b_mkt = 0.8188`, `b_edge = −0.2950`, clustered SEs `0.0820, 0.0545, 0.3053`, iid SEs `0.1599, 0.0885, 0.1604`, `n = 2692`, `g = 15`; `design_effect(y − p_cal, date)` → `deff = 1.8837`, `se_cluster = 0.009284`; by event (second dash-separated token of the ticker) → `deff = 1.6630`, `g = 259`.

---

## 7. Schemas

All files are new research artefacts under `research/` (suggested directory `research/sizing_shadow/`). None is read by production.

**7.1 `edge_regression_registry.jsonl`** — one row per cell and as-of date.

| Field | Type | Note |
|---|---|---|
| `cell_id` | str | `sport/side`, e.g. `nba/yes`; `pooled` |
| `asof_et_date` | date | the slate the row may be used on |
| `train_start`, `train_end` | date | `train_end ≤ asof_et_date − 2` |
| `max_graded_at` | timestamp | latest `graded_at` in the training rows; must precede the first decision of `asof_et_date` |
| `price_def` | str | `ask` or `mid`; the same definition must be passed to `shrink_to_market` |
| `n`, `g_dates`, `g_events` | int | rows and cluster counts |
| `a`, `b_mkt`, `b_edge` | float | coefficients |
| `se_b_mkt`, `se_b_edge` | float | CR1, the wider of date and event clustering |
| `b_edge_ci_lo`, `b_edge_ci_hi` | float | `t(G−1)` |
| `status` | str | `usable` if `b_edge_ci_lo > 0` and `g_dates ≥ 20` and `n ≥ 1500`; else `fail_closed` |
| `code_sha` | str | commit of the fitting script |

**7.2 `sizing_shadow_log.jsonl`** — one row per candidate leg at decision time.

`ts_utc, et_date, ticket_id, market_ticker, side, event_id, sport, ask, fee, cost, p_model, p_cal, registry_cell_id, registry_asof, p_post, b_edge_used, n_cluster, rho_cluster, f_naive_model, f_single, f_cluster_exact, f_cluster_rule, rule_overbets, f_final, f_production, outcome, graded_at`

`f_production` is the fraction the live sizing actually chose (read from its logs, never recomputed); `outcome` and `graded_at` are filled by the grader.

**7.3 `ticket_overlap.jsonl`** — one row per pair of same-date tickets that share at least one leg.

`et_date, ticket_a, ticket_b, n_shared_legs, p_core, s_a, s_b, p_a, p_b, rho_overlap, cost_a, cost_b, f_a_single, f_b_single, f_a_joint_exact, f_b_joint_exact, stake_a_actual, stake_b_actual, hit_a, hit_b`

**7.4 `ticket_ev_uncertainty.jsonl`** — one row per ticket.

`ticket_id, et_date, n_legs, p_joint, payout, ev_multiple, sum_g, sum_g2, idio_se_source, common_shift_sd, log_p_sd, ev_lower_1sd, gate_pass, hit`

**7.5 `maker_toxicity_buckets.parquet`** — one row per bucket and as-of date.

`asof_et_date, sport, price_band, minutes_to_tip_band, spread_band, n_quotes, n_fills, n_et_dates, y_all, y_fill, adverse, adverse_ci_lo, adverse_ci_hi, adverse_shrunk, mu_hat, fill_roi, fill_roi_ci_lo, fill_roi_ci_hi`

**7.6 `certified_bucket_neff.json`** — one row per certification bucket.

`bucket_id, sport, family, side, band, n, hits, claimed_p, deff_event, deff_date, n_eff, wilson_lo_iid, wilson_lo_neff, certified_iid, certified_neff, asof_et_date`

---

## 8. Leak-free walk-forward designs

### 8.1 Common protocol

- **P1 Time unit.** ET slate date (America/New_York), as in FBQ-724.
- **P2 Information set.** A row may enter the training set for a decision at time T only if its `graded_at` is before T. Prices and model probabilities are those logged at decision time, never closing or settlement prices. In the placed-leg extract the field is `g`.
- **P3 Expanding window with embargo.** Refit at most once per ET date; `train_end ≤ decision date − 2`. Late games grade after midnight and the same player ladders recur on consecutive slates.
- **P4 One row per contract.** One row per (market ticker, side) per date, median ask and `p_cal` across tickets, so a leg used in ten tickets counts once.
- **P5 Inference.** CR1 errors clustered by ET date and by event (report the wider), plus a date-block bootstrap with 2,000 resamples. Fewer than 20 date clusters → the result is labelled UNDERPOWERED whatever its p-value.
- **P6 Baseline.** The challenger must beat a two-parameter market-only recalibration fitted on the same training window. Beating the raw ask or the raw model is not sufficient.
- **P7 Baseline integrity.** Any fitted baseline passes a finite-difference gradient check before its numbers are quoted (the `fit_b1_t` issue, CLA-032 section 2).
- **P8 Multiplicity.** Cells are listed before the run; Holm across cells; anything else is labelled exploratory.
- **P9 Fixed exclusions and samples.** Nov 28–29 2026 (excluded in every prior study), void and DNP legs, asks outside (0.01, 0.99). Every result is reported on two samples: placed legs (selected) and the all-quote F3 panel.

### 8.2 W1 — `b_edge` registry and fail-closed sizing (ticket T02)

- **Hypothesis.** In at least one pre-registered cell the model's logit gap to the ask carries information beyond the ask (`b_edge > 0`), and sizing at the market-anchored posterior loses less than sizing at `p_cal`.
- **Data.** Placed legs rebuilt from `data/real_kalshi_combos.jsonl` (recipe in `CLA-057_scripts/queries.sh`, step 1); the F3 quote panel used by FBQ-724.
- **Cells (6).** NBA-YES, NBA-NO, NCAAB-YES, NCAAB-NO, NHL-all, pooled.
- **Procedure.** For each ET date D from the ninth date on: fit `edge_regression` on rows graded before D − 1; append a registry row; for every leg on D compute `sizing_decision` and log it. No coefficient is ever refit using D or later.
- **Primary metric.** Paired out-of-sample log-loss difference, posterior minus market-only recalibration, date-clustered.
- **Secondary.** Return per dollar under `f_final` against `f_production`; sum of stake per date; share of legs with `rule_overbets`.
- **Pass.** In a cell: `b_edge_ci_lo > 0` on ≥ 20 ET dates and ≥ 1,500 legs, and the log-loss difference interval lies wholly below zero. Passing earns a proposal to feed `p_post` into the scenario optimiser in shadow; nothing more.
- **Kill.** After 40 ET dates with no passing cell, set the single-leg Kelly multiplier to 0 (minimum stake only where other gates pass) and stop refitting.
- **Power.** Detecting `b_edge = 0.25` with 80% power needs SE ≤ 0.089. Pooled, the present SE of 0.305 at 15 dates implies about 175 dates. NBA alone, 0.097 at 12 dates implies about 14, but a 12-cluster SE is unreliable; plan on 30 NBA dates.
- **Exploratory arm.** YES-side veto: skip YES legs whose logit gap of `p_cal` over the ask exceeds τ, with τ ∈ {0.1, 0.2, 0.3} chosen on training dates only. Metric: hit rate minus ask, vetoed against kept. Drop if the date-clustered interval of the difference includes zero after 20 dates.

### 8.3 W2 — cluster and overlap exposure audit (ticket T03)

- **Data.** Ticket ledger with legs and stakes (`data/real_kalshi_combos.jsonl`); `research/loss_autopsy/legs_all.jsonl` (224 graded placed tickets, Dec 1–25).
- **Procedure.** Per date, list ticket pairs sharing legs; compute `P_K`, `S_A`, `S_B` from ticket-time probabilities (the logged joint simulation where available, otherwise the product of leg `p_cal`); `overlap_rho`; `kelly_two_tickets`; compare with actual stakes. Separately, per same-event leg cluster inside a ticket set, compare summed exposure with `kelly_exchangeable_cluster`.
- **Metrics.** (a) Share of dates on which combined stake on overlapping tickets exceeds 0.25 × the exact joint optimum. (b) Realized co-hit frequency of shared cores against `P_K`, by tercile of predicted ρ. (c) What-if log wealth at the exact joint stake against the actual stake.
- **Gate.** Descriptive; no promotion. With hit rates near 3.5% and 224 tickets, expect about eight ticket hits: ticket-level co-hit is UNDERPOWERED by construction, so calibrate (b) on cores, which hit far more often.

### 8.4 W3 — ticket EV uncertainty gate (ticket T04)

- **Estimating the inputs (training dates only).** Per bucket (sport × family × price band): fit a per-date logit shift `δ_d` in `logit P(y) = logit(p_cal) + δ_d`; the common-shift SD `s_c` is the SD of `δ_d` across dates after subtracting its sampling variance (floor at 0). The idiosyncratic leg error `σ_i` is the bucket's calibration standard error on the logit scale. Then `Var(log P̂) = Σ g_i²σ_i² + s_c²(Σ g_i)²`, which is `ticket_log_p_sd` with `se_i² = σ_i² + s_c²` and `common_share = s_c²/se_i²`.
- **Gate.** `ticket_ev_lower(p_joint, payout, log_sd, z = 1) > 1`.
- **Backtest.** Real tickets from the ninth date on, and the simulated-ticket panel used by prior studies (`fs_parlay_legs`, real outcomes, folds F1/F2) for power.
- **Primary metric.** Return per dollar of tickets that pass minus tickets that fail, date-block bootstrap.
- **Kill.** If the difference interval includes zero on both F1 and F2, drop the gate and keep `log_p_sd` as a reported field only.

### 8.5 W4 — effective-sample certification (ticket T05)

- **Procedure.** For every certified bucket and as-of date, compute `design_effect` of `y − claimed_p` clustered by event on the out-of-sample rows available before that date, then `wilson_lower(..., deff)`. Record both certification decisions.
- **Metric.** Forward hit rate minus claimed probability over the next 14 ET dates, for buckets that lose certification under `n_eff` against buckets that keep it.
- **Adopt** the `n_eff` gate if the "lost" group under-delivers its claim by more than the "kept" group (interval excludes zero). **Keep the current gate** if the interval still includes zero after 30 dates, and publish both bounds.

### 8.6 W5 — maker toxicity map and posting gate (ticket T06)

- **Precondition.** At least 15 ET dates in `fbq404_work/shadow_sim.parquet`; FBQ-724 recorded 10, with maker claims disallowed below 15.
- **Buckets.** Sport × 10c price band × minutes to tip {180, 90, 60} × spread {1c, 2c, 3–5c}. `adverse_hat` from strictly earlier dates, shrunk toward the sport mean by empirical Bayes; `mu_hat` by `implied_informed_share` at the bucket's mean price.
- **Gate.** `maker_post_ok(p_fair, limit, adverse_hat, maker_fee)`, with the maker fee taken from the FBQ-400 simulator rather than assumed.
- **Metric.** Fill ROI net of fee for gated against ungated resting bids; number of fills.
- **Pre-registered cell.** NCAAB, 1c spread, 90–180 minutes: the only cell whose penalty interval includes zero today.
- **Pass.** Gated fill ROI lower bound above zero over ≥ 15 ET dates. **Kill.** Interval includes zero at 30 ET dates.

### 8.7 W6 — snapshot VPIN as a do-not-trade filter (ticket T07)

- **Inputs.** Volume between consecutive snapshots (difference of cumulative volume) and mid change from `quote_time_log`; `sd_dmid` per sport from earlier dates; bucket volume = one fiftieth of the market's median daily volume on earlier dates.
- **Tests.** Does top-quintile VPIN at decision time predict (a) a larger absolute mid move over the next 30 minutes and (b) a worse taker outcome `y − ask`? Logistic and linear regressions with date clusters, controlling for spread, minutes to tip and price band.
- **Kill.** Volume missing on more than 30% of snapshots, or both coefficient intervals include zero after 20 dates.

---

## 9. Prioritised implementation tickets

Ticket IDs are local to this report; the queue owner assigns FBQ numbers (the highest in `queue.json` today is FBQ-772).

| ID | Pri | Executor | Effort | Depends | Deliverable | Acceptance |
|---|---|---|---|---|---|---|
| T01 | P0 | OpenCode | 0.5 day | — | `research/lib/cla035/` with the four modules of section 6 and `tests/test_cla035_vectors.py` | Every vector in 6.5 passes; the data-backed regression and design-effect vectors reproduce to 1e-3; nothing under `engine/` imports the package. Any failing vector is reported with the Python value beside the jq value. |
| T02 | P0 | Freebuff | 1 day | T01 | W1: registry, shadow sizing log, six-cell report | Protocol P1–P9 followed; per-cell `b_edge` with date- and event-clustered intervals; forward log-loss table; kill and pass rules applied as written. |
| T03 | P1 | Freebuff | 1 day | T01 | W2: `ticket_overlap.jsonl` and exposure audit | Every same-date ticket pair with shared legs listed; predicted ρ against realized core co-hit; statement of whether actual combined stakes exceed the exact joint stake. |
| T04 | P1 | Freebuff | 1 day | T01 | W3: `ticket_ev_uncertainty.jsonl`, gate backtest on real and simulated tickets | Inputs estimated on training dates only; pass-minus-fail return with block-bootstrap interval on F1 and F2. |
| T05 | P1 | Freebuff | 0.5 day | T01 | W4: `certified_bucket_neff.json` | Both Wilson bounds per bucket; count of buckets that change status; forward comparison. Coordinate with the registry-renewal work in CLA-034 and CLA-057. |
| T06 | P2 | Freebuff | 1 day | T01, 15 ET dates of shadow sim | W5: toxicity buckets and posting-gate test | Penalty by price bucket (missing from FBQ-699); NCAAB cell verdict. |
| T07 | P2 | Freebuff | 1 day | T01 | W6: snapshot VPIN study | Coverage of the volume field reported first; two regressions with clustered intervals. |
| T08 | P2 | Freebuff + harvester owner | 0.5 day | — | Scribd batch 8 extraction, run as two halves of about 70 chunks; retry of the 33 transient documents | `scribd_b08_extraction.{md,json}` exist in the same item schema; the eight documents named in 2.1 are fetched or recorded as permanently unavailable. |
| T09 | P3 | Queue owner | 15 min | — | Fold two arms into queued FBQ-760 instead of opening new studies: Skellam quote-jump timing (D7) and the wrapper-quote spread filter (C5) | FBQ-760 prompt mentions both. |
| T10 | P3 | parked | — | signed trade prints | Huang–Stoll decomposition (D5) | Not startable: needs a trade tape. Whether the recorder can log Kalshi prints is a production question for its owner. |

**Prompt text for T02** (copy into the queue item):

> Research only. Do not open `master.db`, `pm.db`, `snapshots.db` or their `-wal`/`-shm` files; no orders, no pushes, no edits under `engine/`. Rebuild the placed-leg table from `data/real_kalshi_combos.jsonl` (recipe: `research/claude_architect/reports/CLA-057_scripts/queries.sh`, step 1). Using `research/lib/cla035/variance_estimators.py:edge_regression`, run the expanding-window design W1 in `research/claude_architect/reports/cla-035_deep_scribd_library___343_episode_podcast_quanti.md` section 8.2 under protocol P1–P9 (section 8.1) for the six cells listed there, on placed legs and on the FBQ-724 F3 quote panel. First reproduce the full-sample check: n = 2,692, 15 dates, `b_edge = −0.295`, clustered SE 0.305. Write `edge_regression_registry.jsonl` and `sizing_shadow_log.jsonl` in the schemas of section 7. Report per cell: `b_edge` with date- and event-clustered 95% intervals, the paired forward log-loss difference against the market-only recalibration, and stake totals under `f_final` against production. Apply the pass and kill rules exactly as written; label any cell with fewer than 20 date clusters UNDERPOWERED.

---

## 10. Do not re-queue

| Idea from the corpora | Already settled by |
|---|---|
| Half / quarter / fractional Kelly as a growth rule | SLQ-002, FBQ-143, FBQ-699 §4 |
| CVaR-, drawdown- and correlation-constrained slate Kelly | FBQ-229, XRES-019 |
| Minimax / epistemic-ball robust Kelly | FBQ-267 |
| Water-filling Kelly under caps | FBQ-265 |
| Differentiable or learned Kelly head | FBQ-199, FBQ-250 |
| Fill-uncertainty Kelly for RFQ combos | GH-006 |
| Multivariate (mean–variance) Kelly | FBQ-358 |
| Avellaneda–Stoikov inventory requote for RFQ | GH-009 |
| Static depth imbalance as a fill-quality signal | FBQ-699 Q05, Q09, Q12 (no edge); FBQ-562 still running |
| Choice of de-vig method (Shin, power, additive, odds-ratio) | XRES-006; MASTER line 596 |
| Same-player correlation correction to joint price | FBQ-697 items 012–015; FBQ-648 |
| LKJ cross-stat covariance | FBQ-707 |
| Copula tail dependence | FBQ-772 (queued) |
| Split-half reliability, Yeo–Johnson ratings | FBQ-727 |
| Median versus mean for skewed props | EXT-001 |
| RFQ quote timing and maker competition | SLQ-009, FBQ-405 |
| Stoppage-only cash-outs | FBQ-739 |
| Price-conditional edge on the quote universe | FBQ-724 (T02 extends it to placed legs and to sizing; it does not repeat it) |

---

## 11. Limitations and reproducibility

1. **No Python was run.** Section 6 is unexecuted code with jq-derived test vectors. T01 exists to close that gap; until it passes, treat the modules as a specification.
2. **Small, selected sample.** Section 5.1–5.2 and 5.5 use 2,692 placed legs over 15 dates (6 test dates in the forward split). Placed legs are chosen by the model, so the gap between `p_cal` and the ask is truncated. Cluster-robust errors with 12–15 clusters are approximate. The YES-side negative slope does not survive a multiplicity adjustment.
3. **Single-leg economics are hypothetical.** The legs were bought inside RFQ combos. The Kelly stake totals in 5.2 show the scale of what full Kelly would ask for; they are not a P&L.
4. **The exact-Kelly tables depend on the joint law.** I used the common-shock mixture, the heaviest-tailed law for a given pairwise correlation. Under a milder law (a Gaussian copula) the exact stake would be higher and the closed-form rule's overbet smaller. One result does not depend on the law: for ten 87c legs at ρ = 0.1 the rule's total stake is 121% of bankroll.
5. **Corpus coverage.** I read the extraction ledgers, not the 343 transcripts or the 303 documents; the raw stores are gzip files this runner cannot open. Scribd batch 8 received a keyword scan and three chunk reads, not an extraction. Idea counts for FBQ-698, 701 and 702 were not recounted.
6. **Second-hand study numbers.** Figures attributed to FBQ, SLQ, GH and XRES studies are quoted from `MASTER_FINDINGS.md` and the study markdown; I did not re-run them, and I did not check which of them use the `fit_b1_t` baseline.
7. **External facts.** The Shin two-outcome identity is confirmed numerically on two examples here and otherwise rests on my recollection of the literature; web access is withheld in this runner, so it was not looked up.
8. **File state.** `engine/parlay.py` and `engine/shadow_fixes.py` were read on 2026-12-26 at about 15:48 PST; other agents edit production files during the day, so line numbers may drift.

**Reproduce:** `research/claude_architect/reports/CLA-035_scripts/queries.md` holds the jq programs for 5.1 (regression with cluster sandwich), 5.2 (forward split and Kelly stake totals), 5.3–5.4 (exact Kelly solvers), 5.5 (design effects) and the Shin, Glosten–Milgrom and Wilson checks. Input for the data-backed ones: `research/claude_architect/reports/CLA-057_scripts/dataset_a_dedup.jsonl`.
