# CoS-084 triage — FBQ-568 and XRES-LIVE-2136465547822838217 (2026-12-25)

- Owner: Model Researcher
- Scope: CoS-084 triage plus stale `DEPLOYABLE FIX` header cleanup in `research/freebuff_runs/MASTER_FINDINGS.md`
- Live wiring: **none**. Paper-only. No SQLite opened. No live daemon, live DB, or `:8787` touched.
- Inputs read: FBQ-568 `.py/.json/.md`, XRES stick-or-switch `.py/.json/.md`, commit `27d486e99`, Blindspots Pass 178 `c3bb8231b`, QA-2026-12-25-1356 `82d054285`, MR-78 `42e02b4b1`.
- Verification: `verify_cos084.py` -> `results.json`; `verify_xres_null.py` -> `verify_xres_null.json`. Historical and F3 panels were rebuilt with FBQ-568's own loader functions and match its published counts exactly (historical events 37,182; F3 rows 18,957 / 18 ET dates; F3 mid Brier 0.157539).

## Counterarguments first

1. **FBQ-568 is not uniformly worse than a 1-parameter side-shift on history.** On F2 it beats the global 1-parameter baseline on pooled low-count (best dBrier -0.000953 vs -0.000575) and on NBA 3PM (-0.000743 vs -0.000529). On F1 it also beats the global shift inside NFL receptions, NHL points and NHL SOG, none of which is a pass cell. The failure is on F1 for the two groups that earned the `DEPLOYABLE FIX` stamp (NBA 3PM and pooled), and on F3 against Kalshi mid for every cell.
2. **On F3, FBQ-568's best model is slightly less bad than the historical 1-parameter shift** (ALL_LOWCOUNT dBrier +0.000314 vs +0.000401). Being less wrong than a mis-transferred sportsbook side bias is not a calibration gain over Kalshi mid.
3. **The XRES FWER claim reproduces exactly**, and a block sign-flip sensitivity that keeps short serial runs did not push the combined gate above 5%. The case against adoption is power and scope, not a failed reproduction.
4. **`frozen_evaluator --blind` again printed `PROMOTE_OK`** for FBQ-568 while brier skill vs market was -0.03426 and post-fee ROI was -3.18%. That label is a reproduction check, not evidence of an edge.

## 1. FBQ-568 — disposition: **KILL** (live taker wiring and calibration prior)

Self-reported verdict: `DEPLOYABLE FIX`, EDGE=False, DEPLOYABLE_FIX=True. Its own gate definition lets DEPLOYABLE_FIX fire on a strict historical F1/F2 pass alone, with no F3 Kalshi-mid requirement.

### Does it beat Kalshi mid on F3 real Kalshi (q <= 0.05, >= 15 ET dates)? **No. HIGH confidence.**
- F3 panel: 18,957 rows, 18 ET dates (NBA 3PM 10,558 rows / 17 dates; NHL points 8,399 rows / 14 dates).
- **0 of 36** F3 calibration cells have negative dBrier or dLL vs Kalshi mid. **0 of 144** F3 calibration tests have a negative point estimate.
- Best cell per group (least bad): ALL_LOWCOUNT `HURDLE_KELLY_MKT` dBrier **+0.000314**; NBA 3PM `HURDLE_KELLY_MKT` **+0.000405**; NHL points `NB2_BCE_FULL` **+0.000166**.
- Frozen evaluator on the same 18,957 rows: brier_model 0.162937 vs brier_market 0.157539, skill -0.034258, post-fee ROI -3.183%.

### Does it beat `logit(fair) + c * side_sign` on F1/F2? **No on F1 for its pass cells. MODERATE confidence.**
One global `c` fitted on train log-loss (F1 train c = -0.06060; F2 train c = -0.06283). Baseline Brier reproduced to 6 decimals.

| fold | group | n sides | 1-param dBrier | best FBQ-568 dBrier | FBQ-568 beats 1-param? |
|---|---|---:|---:|---:|---|
| F1 | POOLED_LOWCOUNT (pass cells) | 25,230 | -0.000244 | -0.000226 (ZIP_BCE_MKT) | No |
| F1 | NBA_PROP_tpm (pass cells) | 11,844 | -0.000415 | -0.000362 (ZIP_BCE_MKT) | No |
| F1 | NFL_PROP_receptions | 7,316 | +0.000002 | -0.000304 | Yes (not a pass cell) |
| F1 | NHL_PROP_points | 3,020 | +0.000221 | -0.000175 | Yes (not a pass cell) |
| F1 | NHL_PROP_shots_on_goal | 3,050 | -0.000630 | -0.000671 | Yes, marginally (not a pass cell) |
| F2 | POOLED_LOWCOUNT (pass cells) | 23,300 | -0.000575 | -0.000953 (HURDLE_BCE_FULL) | Yes |
| F2 | NBA_PROP_tpm (pass cells) | 11,162 | -0.000529 | -0.000743 (HURDLE_BCE_FULL) | Yes |
| F2 | NFL / NHL points / NHL SOG | 5,952 / 3,132 / 3,054 | -0.000422 / -0.001257 / -0.000341 | -0.001369 / -0.001800 / -0.000565 | Yes |

The best pass-cell model on F1 pooled is `NB2_BCE_MKT` at -0.000203, also worse than -0.000244. So the historical lift that triggered the stamp is matched or beaten by one constant on F1 in both stamped groups, and it does not carry to Kalshi.

### Why the historical lift does not transfer
Historical sportsbook NBA 3PM NO hit rate minus devigged fair: +2.139 pp (2023-24), +2.207 pp (2024-25), +2.508 pp (2025-26). On F3 Kalshi NBA 3PM the sign flips: NO realized minus mid = **-1.139 pp**, YES **+1.078 pp**. The historical 1-parameter shift (c = -0.07794, fit on all 2023-26) therefore makes F3 worse than mid: ALL dBrier +0.000401 (date CI [+0.000190, +0.000614]), NBA 3PM +0.000550 (date CI [+0.000248, +0.000799]), NHL points +0.000214 (date CI [-0.000234, +0.000802]).

### F3 real-Kalshi taker metrics
- Arms: 73 total, 55 scored, 18 `too_few` (n=0). Positive post-fee ROI: 2, both the same 17 legs.
- Best arm `NB2_BCE_FULL|EDGE0` (= `NB2_BCE_FULL|NBA_TPM_EDGE0`): **n=17**, 15 games, **10 ET dates**, ROI **+2.71%**, gid CI **[-19.24%, +22.99%]**, date CI [-17.29%, +24.87%], p_gid 0.712.
- Next best scored arm: `ZIP_BCE_FULL|NBA_TPM_EDGE0`, n=162, 17 dates, ROI **-0.68%**.
- Arms with >= 15 ET dates: 42, of which positive ROI: **0**.
- `f3_roi_pass` = `[]`. F3 ROI tests 110: 4 positive (the two n=17 arms x gid/date), 79 BH q<=0.05 and **negative**.
- Holm: **0 of 860** formal tests pass; minimum Holm p = 0.85957.

**Disposition: KILL for live taker wiring, and full KILL rather than CALIBRATION PRIOR ONLY.** It loses to Kalshi mid on every F3 cell, and on F1 it does not beat the 1-parameter side-shift in the groups that earned the stamp. Confidence HIGH on the F3 failure, MODERATE on "no calibration-prior value" because F2 history does beat the 1-parameter baseline.

## 2. XRES-LIVE-2136465547822838217 — disposition: **ADOPT_HARNESS** (paper promotion gate only, zero live wiring), with conditions

Commit `27d486e99` added the MD and PY plus the MASTER_FINDINGS entry. The JSON exists on disk but is gitignored (`.gitignore:48 research/freebuff_runs/xres*.json`). Self label: `NO EDGE / DEPLOYABLE HARNESS FIX`, EDGE=False, DEPLOYABLE_FIX=True.

### Claims checked
- **K=25 null-replay FWER 99.20% -> 0.90%: reproduced exactly.** Re-running `simulate_null_replay` on the rebuilt pool (1,596 centered real-vig paired slate ROI differences, sd 0.292044, same seed) gives naive nightly peeking 0.992 and combined gate 0.009. All K in {1, 5, 10, 25} match the JSON.
- **Serial dependence:** lag-1 autocorrelation of the centered slate differences is small, from -0.054 to +0.115 across the 7 selection streams. A block sign-flip null (blocks of 3, 5, 10 slates, K=25, 1,000 replays) gives combined-gate FWER 1.6%, 1.2%, 1.1% (block 1: 1.1%). Still under 5%. This is a sensitivity check, not a proof under arbitrary dependence. Confidence MODERATE.
- **Replay {'STICK': 19, 'KEEP_TESTING': 10, 'SWITCH': 0}:** verified as counts, but it is **not a replay of paired streams**. The code says per-slate streams are not retained and screens claimed ROI/n proxies; its own note says no candidate has a mature paired anytime-valid stream, so SWITCH cannot occur. It shows nothing about the gate's decisions on real candidates.
- Stream decisions: 0 SWITCH across F1/F2 and F3 streams. F3 has 20 ET dates; most F3 subset streams have 19 and fail the 20-slate maturity gate.

### Counterarguments
1. **Power at small N is very low for realistic edges.** Published 80% MDE, ROI, switch threshold = pooled Delta_control 10.73 pp: at 20 slates, 19.32 pp (K=1) to 23.54 pp (K=25); at 40 slates, 16.38 pp (K=1). Even the threshold-0 "stat" MDE is 8.73 pp (20 slates, K=1) and 4.89 pp (100 slates, K=25). A real few-point ROI edge will sit in KEEP_TESTING for a long time. Acceptable for a false-promotion guard, not a discovery tool.
2. **The bar uses the pooled max Delta_control (NCAAB 10.73 pp)** for pooled variants, which is stricter than NBA's 3.19 pp. Conservative, but it adds to the power loss.
3. **The combined rule is an OR** of the betting confidence sequence and the OBF boundary, each at half alpha. OBF assumes approximately independent increments; under the block nulls the combined false switches came from the OBF side, and the rate stayed <= 1.6%.
4. **Cross-variant correlation** is not simulated (variants drawn independently). Bonferroni remains valid under dependence; positive correlation lowers FWER and costs nothing in validity.
5. Power simulations use normal slate paths; heavy tails would raise the required horizon. The study says this itself.

**Disposition: ADOPT_HARNESS**, paper promotion gate only, zero live wiring. Conditions: keep the >=20 slate / >=200 leg maturity gate; do not treat the 29-candidate proxy screen as evidence; report KEEP_TESTING as "not certified", not as a near-promotion; label it PROMOTION HARNESS / NO EDGE. Not KILL, because the FWER reduction is real and reproduced. Not HOLD, because the dependence sensitivity did not break the 5% target. Confidence MODERATE.

## 3. MASTER_FINDINGS header cleanup

Already downgraded before this triage (verified on disk; QA-2026-12-25-1356 `82d054285` records the same, closed by `1eeef1447`):
- FBQ-506 L3767 `NO EDGE / POLICY NOTE ONLY`
- FBQ-501 L3772 `NO EDGE / NOT DEPLOYABLE`
- FBQ-508 L3786 `NO EDGE / HOLD-POLICY ONLY`
- FBQ-517 L3848 `NO EDGE / NOT DEPLOYABLE`
- SLQ-061 L4072 `NO EDGE / NOT DEPLOYABLE`
- FBQ-561 L4093 `NO EDGE / NOT DEPLOYABLE`
- FBQ-569 L4123 `NO EDGE / NOT DEPLOYABLE`

Changed in this triage (verdict text only, rest of each line kept):
- FBQ-568 L4163: `DEPLOYABLE FIX` -> `NO EDGE / NOT DEPLOYABLE / KILL` with the audit note.
- XRES-LIVE-2136465547822838217 L4266: `DEPLOYABLE FIX` -> `PROMOTION HARNESS / NO EDGE` with the audit note.

The working tree of MASTER_FINDINGS.md also holds uncommitted appends from other runs (SLQ-066, FBQ-588, FBQ-587, SLQ-065, FBQ-591, FBQ-590, GH-024, FBQ-594, FBQ-592 as of this check). Those were left uncommitted: commit `61c00da0c` contains HEAD plus only these two line edits.
