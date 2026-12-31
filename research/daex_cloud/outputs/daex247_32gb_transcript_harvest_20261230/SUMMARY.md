# 32 GB daemon transcript harvest — Dec 30, 2026 ~12:25 PM PT

Deliverable files stayed on the private DAEX Cloud computers. daex files pull is refused for those computers. The notes below are from the saved chat transcripts. No BEGIN_FILE blocks were printed, so the source files were not reconstructed. No nomination in any of these waves.

## lane4 OpenCode dc89a570 on owdxcbmeb7

| Task | Commit | Tests | Finding |
|---|---|---|---|
| daex247_01455 wave 1384 NCAAF maker-fills | 56d8e71 | 6 unit tests passed (reported in transcript) | NO NOMINATION. All 14 lower-median-bid variants KILL (training t gate). Maker fills simulated. |
| daex247_01456 wave 1385 NBA rfq-sizing | 1a34c5f | reported passed | NO NOMINATION. No local RFQ quotes; payout ratios labeled approximations. All 19 NBA variants UNTESTABLE (0 training rows). |
| daex247_01458 wave 1387 NCAAB winning-side-alts | 9cd6d8e | 6 unit tests passed | NO NOMINATION. All 9 variants UNTESTABLE (0 favorite-spread training games). |
| daex247_01460 wave 1389 NBA maker-fills | 9c6df30 | 6 unit tests passed | NO NOMINATION. All 14 upper-median-bid variants UNTESTABLE (NBA 0 training rows). Maker fills simulated. |

## lane5 OpenCode 1268827b on tilsgsykn9

| Task | Commit | Tests | Finding |
|---|---|---|---|
| daex247_01464 auto-001393 NBA sharp-discounts | 1438509 | 5/5 | NO NOMINATION. 3 killed holdout nonpositive, 3 killed test nonpositive, 6 insufficient sample. |
| daex247_01467 auto-001396 NCAAF profitable-pregame | ee5f010 | 5/5 | NO NOMINATION. 13 killed test nonpositive, 2 insufficient sample. |
| daex247_01469 auto-001398 NFL sharp-discounts | f39e514 | 5/5 | NO NOMINATION. 5 killed test nonpositive, 7 insufficient sample. |
| daex247_01470 auto-001395 NHL rfq-sizing | 387ea4b | 5/5 | NO NOMINATION. 1 killed holdout nonpositive, 8 killed test and holdout nonpositive, 6 insufficient sample. |

Later sends to both OpenCode chats failed: "Reconnect this chat with an OpenCode Console key before sending."

## Added Dec 30, 2026 ~4:24 PM PT

| Chat | Task | Commit | Tests | Finding |
|---|---|---|---|---|
| dc89a570 lane4 | daex247_01463 auto-001392 NCAAF winning-side-alts | f49cc74 | 6 unit tests passed | NO NOMINATION. All 9 midpoint-bracket variants UNTESTABLE. Test favorite-spread low/high -6.47% / -7.04%; cushion low/high -2.67% / -3.63%. |
| 1268827b lane5 | daex247_01471 00-llmr-bet-check-10am-20261230-1000 | 1e1c04e | 2/2 | Referenced derived inputs were absent locally, so ticket status, dollar exposure, freshness, anomalies, and grading gaps were unavailable. No live action. |

