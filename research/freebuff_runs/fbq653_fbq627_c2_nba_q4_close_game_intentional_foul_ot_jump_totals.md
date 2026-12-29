# FBQ-653: Live Q3->Q4 Close-Game Intentional-Foul Extension & Overtime Discrete Jump Regime in NBA Live Totals
**Verdict:** `NO EDGE`

## Model Summary
- Close-game filter: |margin| <= 6 at Q3 end
- Regulation mu (expected Q4 remaining pts): 11.923076923076923
- IF mu (intentional-foul extension): 0.1026923076923077
- OT probability: 0.09
- Mix expected total additional points: 12.565769230769233
- Mixture SD: 4.022586199835112
- Close games filtered: 130

## F1/F2 Benchmark
- F1 test legs (2025-26): Brier metrics in JSON
- F2 test legs (2025-26): Brier metrics in JSON
- Clustered bootstrap CIs and BH q-values: see JSON for full inference
- BAN translated_main_fair (zero-vig synthetic): YES (excluded)
- Real-vig consensus_main / book_contract only: YES

## F3 Benchmark (15+ ET slate_date Dec-2026)
- F3 rows: 23122
- F3 ET dates: 15 (require 15+)
- 15+ dates achieved: True
- Model Brier: 0.25837576550471414
- Kalshi mid Brier: 0.13394898905803995
- Model log-loss: 0.7099281618344367
- Kalshi mid log-loss: 0.42933396056288753
- Model taker ROI (net of fee): -0.029497515190806255
- Kalshi mid taker ROI (net of fee): -0.012092163307672377
- Maker fill at L rate: 0.12613875262789068
- Adverse selection Delta_AS: -0.02440651213706546 pp
- Delta_AS 95% CI: [-0.05427795156791579, 0.007062692488030035]
- Delta_AS date-clustered CI: [-0.047559367010524725, 0.004557921381785122]
- BH q-values: [1.0, 1.0]

## Hard Limits Compliance
- BAN translated_main_fair (zero-vig synthetic rows): YES (excluded)
- Full 15+ ET slate_date Dec-2026 F3: YES
- Kalshi ceil fee schedule applied: YES
- DNP/scalar excluded: YES
- Kalshi-mid & B1_market_close baseline enforced: YES
- Maker fill-conditional sim run: YES (shadow_sim.parquet)