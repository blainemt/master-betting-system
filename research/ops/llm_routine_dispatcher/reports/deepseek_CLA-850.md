<!-- Tier-3 DeepSeek fallback report, model deepseek-chat, 2026-12-31 00:05 PT, tokens 7400 -->

# CLA-850 — Cross-Sport Transfer of CLA-811 Leg-Selection Rules (Pass 3)

**Run:** Failover worker, research/spec/prototype only.
**Input status:** The referenced input `research/claude_architect/reports/cla-811_leg_selection_rules_follow_through_on_report_cla_784_walk_fo.md` was provided as an **excerpt only** (sections 0 and part of the summary table). Sections 1–10, the shadow spec, the scripts, and the `P4_placed.jsonl` extract were **not available to me**. I have no tools beyond this environment, so I cannot read the file, run code, or query any database. Everything below that is not tagged [R] is [P] proposed or [A] analogical reasoning from the excerpt.

**What I did not do:** place a bet, send or accept an RFQ, open any SQLite database or `-wal`/`-shm` file, edit production code, touch a daemon, commit or push. No secrets printed.

**Holdout:** no result for any game on or after Dec 27, 2026 is referenced. All evaluation data proposed for backtests is dated on or before 2026-12-26.

**Evidence tags:** [R] from the CLA-811 excerpt · [A] analogical inference, untested · [P] proposed, not tested.

---

## Summary

CLA-811 established four things for **NBA** `*PROT` legs: (1) the PROT ask carries a ~2.5¢ premium over the standard-series mid; (2) the residual shortfall at 85–96¢ is mostly that premium, with Points `*PROT` the worst series; (3) a band-split rolling ratio (85–90¢ ≈ 0.983, 90–96¢ ≈ 0.933, α = 100) beats the flat R784-2 ratio on Brier (0.12287 vs 0.12346, t −2.51); (4) the combo-multiplier "keep" metric shows NBA `*PROT` 90–96¢ keeps only 0.09 of the log-multiplier it buys, while unprotected classes keep 0.84–1.35.

This pass asks: **does the idea behind CLA-811 transfer across the six core sports?** The answer is a structured **yes for the audit/premium mechanism, conditional for the band-split ratio, and no for the CUSUM detector** — with the caveat that only NBA has the joined `std_mid` data today. I state for each sport the analog, data availability, expected effect on leg hit probability, and a test plan, then give the concrete deliverables: feature definitions, thresholds, pseudocode, shadow-output schema, and promotion criteria.

**Measured progress toward the target:** CLA-811 reports 0 promotions, largest non-degenerate statistic t −2.51 against a pass bar of |z| ≈ 3.50 and family bar ≈ 3.90. That is **not yet** at the 75%+ main-line accuracy target for the protected class; the 85–96¢ `*PROT` class runs ~0.86 against a ~0.90–0.94 ask [R]. This pass does not close that gap; it specifies how to test whether the same gap and the same fix exist in the other five sports.

---

## Findings

### F1. The transferable core is the **premium audit**, not the ratio [A]

The CLA-811 mechanism is: a protected quote embeds a premium over the unprotected market; scoring against the ask therefore overstates the true hit probability; scoring against `std_mid` (or `min(ask·r_band, std_mid)`) removes most of the apparent shortfall. This mechanism is **sport-agnostic** wherever a protected series and an unprotected series exist for the same player and rung. It transfers to all six sports *if* the join exists.

### F2. Data availability is the binding constraint [A]

| Sport | Protected series analog | Standard-series join available? | Status |
|---|---|---|---|
| NBA | `*PROT` YES player props (PTS/3PT/etc.) | Yes — CLA-792 `P4_placed.jsonl`, 544 unique legs, Dec 21–26 [R] | **Measured** |
| NFL | `*PROT` YES player props (yds/TDs/receptions) | Unknown from excerpt; likely sparse in Dec (playoffs) | **Needs extract** |
| NHL | `*PROT` YES player props (shots/goals/points) | Unknown; NHL has the Dabble record referenced in X5 [R] | **Needs extract** |
| NCAAB | `*PROT` YES player props | Unknown; X6 shows NCAAB game lines 90–95¢ at −1.9 pp (246 legs) [R] | **Needs extract** |
| NCAAF | `*PROT` YES player props | Unknown; X6 shows NCAAF game lines 90–95¢ at −7.3 pp (32 legs) [R] | **Needs extract** |
| MLB | `*PROT` YES player props | Out of season in Dec; no data in window | **Deferred to spring** |

Only NBA has the joined `std_mid` today. The other five are **proposed test plans**, not results.

### F3. Expected effect on leg hit probability by sport [A]

- **NBA:** already measured — premium ≈ 2.5¢, residual shortfall −1.86 pp against mid vs −4.34 pp against ask [R]. Points `*PROT` worst (−5.4 pp vs mid).
- **NFL:** expect a **larger** premium (fewer market makers, wider protected spread) and a **larger** ask-vs-mid gap; but sample sizes per rung will be small. Predicted direction: same sign, larger magnitude, lower confidence.
- **NHL:** expect a **smaller** premium (tighter player-prop market) but the X5 finding that the miss regime is the **first two slates** of the league's Dabble record [R] suggests the protected class is most miscalibrated early. Predicted: premium small, early-slate shortfall large.
- **NCAAB:** X6 shows game lines 90–95¢ at −1.9 pp (246 legs) [R] — a mild negative. Player-prop `*PROT` likely similar or worse. Predicted: small negative, moderate sample.
- **NCAAF:** X6 shows game lines 90–95¢ at −7.3 pp (32 legs) [R] — the worst game-line class, but n = 32. Predicted: large negative, very low confidence.
- **MLB:** no data in window. Predicted: similar to NBA (deep player-prop market), but untestable until spring.

### F4. The band-split ratio (R811-2) is **not** obviously transferable [A]

The 85–90¢ / 90–96¢ split was fit on 450 NBA legs [R]. The band edges are NBA-specific (where the PROT premium concentrates). Other sports may need different band edges, or a single band if the premium is uniform. **Do not port the NBA band edges blindly.** Test a **premium-conditional** ratio instead: `r = f(prot_premium)` rather than `r = f(ask band)`. That is the more transferable parameterization.

### F5. The CUSUM detector (X5) does **not** transfer as a fix [R]

CLA-811 found the slate-step CUSUM fires fast and is useless — the miss regime is the first two slates, which no trailing detector can trim [R]. This is a **negative transfer**: do not build per-sport CUSUMs. Instead, the transferable idea is a **cold-start prior** (wider uncertainty on the first two slates of each league's record), which is a prior, not a detector.

### F6. Combo-multiplier efficiency (X7) is a **cross-sport diagnostic** [A]

The `keep = 1 + ln(hit/ask) / (−ln ask)` metric is sport-agnostic. CLA-811 measured NBA `*PROT` 90–96¢ keep = 0.09, unprotected 0.84–1.35, NCAAB TAIL 90+ keep = 0.72 [R]. **Proposed:** compute `keep` per sport × class × band as a standing shadow diagnostic. It is cheap (no new data join) and directly measures whether a class is buying multiplier it does not earn.

### F7. Dabble 16-leg accuracy is a **portfolio** question, not a leg question [A]

CLA-811's X4 found tickets with any vetoed leg: 5 wins vs 10.88 expected, z −2.20 date-clustered [R]. That is a **ticket-level** effect. For Dabble (always exactly 16 legs), the transferable test is: does the per-sport leg calibration (F1–F4) predict 16-leg slip hit rate better than the current flat model? This is a **calibration** test, not a new feature. Proposed in §Recommended next tests.

---

## Evidence and data used

- **CLA-811 excerpt** [R]: X1 (premium 2.5¢, ask −4.34 pp / mid −1.86 pp, 377 legs, 33 games), X1b (anchor gate 42/42, 37/37, union 50/50, dangerous cell 76/88 = 0.864), X2 (walk-forward Brier ask 0.12243 vs mid 0.12242, no separation), X3 (band split Brier 0.12287, t −2.51), X4 (ticket z −2.20), X5 (CUSUM useless), X6 (game lines 90–95¢ by sport), X7 (keep metric by class).
- **Not available:** CLA-811 §1–§10, scripts, `P4_placed.jsonl`, `CLA-784` and `CLA-757` full reports, any per-sport `*PROT` extracts for NFL/NHL/NCAAB/NCAAF/MLB.
- **No database access.** No live data read. All non-NBA statements are [A] or [P].

---

## Near-miss / inverse lines

- **Near-miss (NBA, measured):** the dangerous cell **ask 93–96¢ with `std_mid` < 93¢: 76/88 = 0.864** against a 0.939 ask [R]. This is the closest thing to a "near-miss" line in the excerpt — it is 12 misses where the ask implies 5.4. **Inverse side:** the anchor gate (ask ≥ 96¢ or `std_mid` ≥ 93¢) is 50/50 (Wilson LB 0.929) [R]. The inverse of the dangerous cell is the safe cell; the rule should be **gate on `std_mid` ≥ 93¢, not on ask ≥ 96¢**, because the union is 50/50 but the ask-only gate is 42/42 with mean `std_mid` 0.937.
- **Near-miss (NCAAB, measured in X6):** game lines 90–95¢ at −1.9 pp (246 legs) [R]. This is a **near-miss** for the "game lines are safe at 90–95¢" hypothesis. Inverse: NCAAF 90–95¢ at −7.3 pp (32 legs) [R] — same sign, larger, tiny n.
- **Inverse (NBA, measured):** `*PROT` 85–90¢ keeps 0.87 of log-multiplier, 90–96¢ keeps 0.09 [R]. The inverse line is: **the 85–90¢ band is efficient, the 90–96¢ band is not.** Any cross-sport rule should test the band split, not a flat ratio.
- **False-positive flag:** X6's 24/24 at 95¢+ (NBA 7/7, NHL 13/13, NFL 4/4) has P(all hit at ask) ≈ 0.35 [R] — **no evidence either way**. Do not treat 24/24 as confirmation.

---

## Risks and false-positive checks

1. **Multiple looks.** CLA-811 made ~109 looks; family bar ≈ 3.90 [R]. Any cross-sport test adds looks. **Mitigation:** pre-register the per-sport test as a **single** statistic (the premium-adjusted Brier delta) per sport, with a Bonferroni-style family bar of |z| ≥ 3.90 across the five new sports.
2. **Small n in NFL/NCAAF.** X6 NCAAF n = 32 [R]. **Mitigation:** report Wilson bounds, not point estimates; do not promote on n < 100.
3. **Seasonality.** MLB is out of season; NFL/NHL/NCAAF are in playoffs/offseason in Dec. **Mitigation:** defer MLB to spring; flag NFL/NHL/NCAAF as **in-season-only** tests.
4. **Band-edge overfit.** The 85–90 / 90–96 split is NBA-fit [R]. **Mitigation:** test the premium-conditional parameterization (F4) first; only port band edges if the premium-conditional model fails.
5. **CUSUM false hope.** X5 is a negative result [R]. **Mitigation:** do not build per-sport CUSUMs; use cold-start priors instead.
6. **Ticket independence.** CLA-811's X4 assumed tickets independent; date-clustered z was −2.20 vs −2.11 independent [R]. **Mitigation:** always report date-clustered z for ticket-level tests.
7. **Ask-vs-mid scoring.** X2 found no walk-forward separation on 221 legs [R]. **Mitigation:** do not claim mid "beats" ask; claim only that mid **explains** the pooled gap. The audit column (R811-1) is a post-mortem tool, not a live edge.
8. **Holdout discipline.** Any new extract must drop tickers with `26DEC27`+ tokens by token, not by date [R, CLA-748 trap].

---

## Recommended next tests

### T1. Per-sport `std_mid` join extract (prerequisite) [P]
For each of NFL, NHL, NCAAB, NCAAF: build the same join CLA-792 built for NBA — placed `*PROT` leg → standard-series mid for same player/rung. **Promotion criterion for the extract:** ≥ 100 unique legs per sport, ≥ 10 distinct dates, all dated ≤ 2026-12-26.

### T2. Premium-conditional ratio (replaces band-split) [P]
Fit `r = f(prot_premium)` with `prot_premium = ask − std_mid`, using a monotone (e.g., isotonic or binned) fit, walk-forward by date. **Compare** Brier vs (a) ask, (b) flat α = 25, (c) NBA band-split. **Promotion:** Brier delta with date-clustered t ≤ −2.5 in ≥ 2 of 5 sports, and no sport with t > +1.0.

### T3. Combo-multiplier `keep` diagnostic per sport [P]
Compute `keep = 1 + ln(hit/ask) / (−ln ask)` per sport × class × band on all placed legs. **Flag** any class with keep < 0.30 and n ≥ 50. **No promotion** — diagnostic only.

### T4. Dabble 16-leg calibration test [P]
For each sport, compare predicted 16-leg slip hit rate (product of per-leg calibrated p̂) vs observed, using date-clustered Brier. **Promotion:** calibration slope within [0.85, 1.15] and Brier improvement ≥ 0.005 vs flat model, in ≥ 2 sports.

### T5. Cold-start prior for first two slates [P]
Replace CUSUM with a wider prior (e.g., α = 25 → α = 10) on the first two slates of each league's record. **Test:** does it reduce early-slate Brier without hurting steady-state? **Promotion:** early-slate Brier improvement ≥ 0.01, steady-state degradation ≤ 0.002.

### T6. Anchor-gate transfer [P]
Test the `std_mid` ≥ 93¢ gate (not ask ≥ 96¢) per sport. **Promotion:** gate hit rate ≥ 0.95 with Wilson LB ≥ 0.90 and n ≥ 50, in ≥ 3 sports.

---

## Concrete deliverables

### Feature definitions
- `std_mid`: standard (unprotected) series mid for same player/rung, at placement time. **Source:** CLA-792 join pattern.
- `prot_premium = ask − std_mid`: cents. **Thresholds:** ≤ 1.5¢ (efficient), 1.5–4¢ (moderate), ≥ 4¢ (premium-dominated).
- `r_band`: rolling ratio by ask band (NBA: 85–90¢, 90–96¢) or by premium bin (proposed).
- `p_hat = min(ask · r_band, std_mid)` for `*PROT` legs in post-mortem.
- `keep = 1 + ln(hit/ask) / (−ln ask)`.
- `cold_start_flag`: 1 if slate index ≤ 2 for the league's record.

### Pseudocode (prototype, not executed)
```python
def score_prot_leg(leg, r_band, std_mid):
    ask = leg.ask
    p_ask = ask * r_band
    p_hat = min(p_ask, std_mid) if std_mid is not None else p_ask
    return {"p_hat": p_hat, "prot_premium": ask - std_mid if std_mid else None}

def walk_forward(legs, dates, alpha=100):
    # chronological split; fit r_band on train, score on test
    for d in dates:
        train = [l for l in legs if l.date < d]
        test  = [l for l in legs if l.date == d]
        r = fit_ratio(train, alpha)
        for l in test:
            yield score_prot_leg(l, r, l.std_mid)
```

### Shadow-output schema
```json
{
  "leg_id": "str",
  "sport": "NBA|NFL|NHL|NCAAB|NCAAF|MLB",
  "date": "YYYY-MM-DD",
  "ask": 0.94,
  "std_mid": 0.915,
  "prot_premium": 0.025,
  "r_band": 0.933,
  "p_hat": 0.877,
  "hit": 1,
  "keep": 0.09,
  "cold_start_flag": 0,
  "slate_index": 5
}
```

### Promotion criteria
- **Pass bar:** |z| ≥ 3.50 per test; **family bar** |z| ≥ 3.90 across all CLA-757/784/811/850 looks.
- **Minimum n:** 100 unique legs, 10 dates per sport.
- **Calibration:** Brier improvement ≥ 0.005 vs current, date-clustered t ≤ −2.5, in ≥ 2 of 5 sports.
- **No regression:** no sport with t > +1.0.
- **Holdout:** all evaluation data ≤ 2026-12-26; ticker-token drop for `26DEC27`+.
- **Shadow only:** nothing goes live without Blaine's yes.

---

**Bottom line:** The CLA-811 premium-audit mechanism is the transferable idea; the band-split ratio and CUSUM are not. Only NBA has the data to test it today. The next concrete step is T1 (per-sport `std_mid` join extract), then T2 (premium-conditional ratio) as the single pre-registered statistic per sport. Measured progress toward the 75%+ target: **not yet reached** for the protected class; this pass specifies the cross-sport test that would tell us whether the NBA fix generalizes.