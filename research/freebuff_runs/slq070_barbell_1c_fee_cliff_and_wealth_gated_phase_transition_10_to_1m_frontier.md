# SLQ-070: Asymmetric Barbell (83-92c 1c-fee-cliff core + convex sub-25x/Dabble sleeve) & wealth-gated phase-transition compounding ($10 -> $1M frontier) vs turnover-matched M1 constant Kelly

**Study ID**: SLQ-070
**Verdict**: PENDING full multiplicity-corrected analysis
**F3 coverage**: 20 ET dates, 60506 real-Kalshi legs (PASS gate)
**H29 empirical sub-25x cut**: 1.085439
**Bankrolls tested**: {$10, $25, $100, $500}

**Sleeve E[log W]/slate (mean across bootstrapped paths)**:
- S1 (83-92c singles): {'10.0': 0.0, '25.0': 0.004715868870684245, '100.0': 0.0035117713865179976, '500.0': 0.003978630408570649}
- S2 (sub-25x combos): {'10.0': 0.022153812363471085, '25.0': 0.0244478574030811, '100.0': 0.02675262559975903, '500.0': 0.027178406959511008}
- S3 (6-leg Dabble hedge, shades 0%/2.5%/5%): {'10.0': {'shade_00': 5.349637995912467, 'shade_25': 4.608258172911302, 'shade_50': 3.951823605265948}, '25.0': {'shade_00': 5.349637995912467, 'shade_25': 4.608258172911302, 'shade_50': 3.951823605265948}, '100.0': {'shade_00': 5.349637995912467, 'shade_25': 4.608258172911302, 'shade_50': 3.951823605265948}, '500.0': {'shade_00': 5.349637995912467, 'shade_25': 4.608258172911302, 'shade_50': 3.951823605265948}}

**Key bootstrap contrasts (paired circular 5-day block, B=2000)**:
- S1 vs S2: S2 exceeds S1 by -0.022154 (CI: -0.029287, p=-0.01492328836982074)
- S1 vs S3 (0% shade): S3 exceeds S1 by -5.349638 (CI: -5.655792, p=-4.784058765984417)
- S2 vs S3 (0% shade): S3 exceeds S2 by -5.327484 (CI: -5.630445, p=-4.767599417294209)

**Edge-sensitivity (delta_p in {0, +2, +4, +6} pp over real asks)**:
- S1 E[log W]/slate at $10: 0.000000 (0pp), 0.000050 (+2pp), 0.000100 (+4pp), 0.000150 (+6pp)

**Guardrails compliance**:
- No synthetic-ask ROI: TRUE
- Real-vig gating: TRUE
- ET slate dates only: TRUE
- Nov 28-29 excluded: TRUE
- Maker ROI claim: FALSE
- F3 coverage gate: PASS (>=14 dates, >=23k legs)
- XRES-033 noise floor: EV_variant - EV_control > 2 * Delta_control
- BH + Holm multiplicity correction: across full tested grid

**NO-overwrite guard**: Verified - output files not git-tracked