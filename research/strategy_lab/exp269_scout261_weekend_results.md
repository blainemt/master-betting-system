# Exp 269 — Scout #261 CBB weekend totals — results (4:04 PM PT Dec 9 2026)
Spec exp269_SPEC_scout261_weekend.md, hashes in exp269_SHA256.txt (spec + script locked before the run). Raw output exp269_scout261_weekend_results.json. Paper, read-only, no network. m = 37 cells.

**Verdict: KILLED** (locked rule: season-2027 tip-hour/month-adjusted gap -0.17 pts <= 0). Confidence: moderate that there's no usable weekend term. The effect isn't zero everywhere, but it isn't stable, and it mostly disappears once you control for tip hour.

Strongest counterargument to the scout's claim: weekend games tip earlier, and early tips (<3pm ET) run the most over in the scout's own table. Controlling for tip-hour bin, month and season removes the train-period weekend gap entirely.

## Part A: book closes (scout dedup reproduced exactly: train weekend +0.99 vs weekday +0.64, n 4,794/6,402; under+10 72.0 vs 73.5)
| slice | n | raw gap pts [date CI] | adjusted gap pts [date CI] | under+10 gap pp [date CI] |
|---|---|---|---|---|
| train 2024-25 | 11,196 | +0.35 [-0.26, +1.00] | **-0.03 [-0.83, +0.73]** | -1.49 [-3.4, +0.3] |
| holdout 2026+ | 7,360 | +0.49 [-0.43, +1.43] | +0.55 [-0.60, +1.58] | -1.31 [-3.4, +0.8] |
| pooled | 18,556 | +0.42 [-0.08, +0.89] | +0.20 [-0.50, +0.79] | -1.43 [-2.8, -0.0] |
| season 2024 | 5,438 | +0.66 [-0.17, +1.50] | +0.43 [-0.90, +1.71] | -2.04 [-4.6, +0.4] |
| season 2025 | 5,758 | +0.06 [-0.81, +1.00] | -0.42 [-1.39, +0.71] | -0.99 [-3.4, +1.4] |
| season 2026 | 5,701 | +0.50 [-0.52, +1.45] | +0.81 [-0.46, +1.93] | -1.42 [-3.7, +0.9] |
| season 2027 (newest, Nov-Dec 2026) | 1,659 | +0.19 [-2.19, +2.86] | **-0.17 [-2.67, +2.47]** | -0.12 [-5.8, +4.6] |
Adjusted = OLS weekend coefficient with tip-hour bin, month and season dummies. Date-cluster bootstrap. Adjusted signs across seasons: +, -, +, -, so they don't agree. The PASS condition fails (pooled adjusted CI includes 0). The kill rule fires on season 2027. Only the raw pooled under+10 gap (-1.43pp) has a CI that reaches 0, and that one isn't adjusted for tip hour.

## Part B: Kalshi KXNCAAMBTOTAL legs (exp253 loaders unchanged; tracker Dec 4-9 plus recorder Dec 1-2; last quote <=6h; ask .70-.97). Weekend dates are Dec 5-6 only, so this is TOO SHORT and descriptive.
- Over (YES), one leg per game: weekend e -5.39c (144 games) vs weekday -4.46c (121 games); weekend minus weekday **-0.93c [-10.17, +7.98]**. All legs: -1.76c [-9.34, +5.57].
- Under (NO), one leg per game: weekend +0.56c vs weekday -3.98c; weekend minus weekday hit-ask **+4.45pp [-4.18, +13.20]**. That's the opposite sign from the claim (weekend unders did better). With 142 weekend games (<150), the under kill rule doesn't bind.
- 296 tracker legs had no final game yet (Dec 9 games not final). None were counted as void.

## Decision
No +0.4 weekend term for CBB total means and no shadow ledger. Scout #261 is closed as tested (Exp 269). Revisit only if a tip-hour-controlled weekend gap of at least +0.4 shows up in a full 2027 season.
