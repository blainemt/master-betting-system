# XRES-020: CLV process grading

## Hypothesis
CLV should be a lower-variance process grade than short-window realized P&L and should predict later post-fee ROI.

## Data
Historical `fs_parlay_scored_*` panels and `fs_parlay_part_nba_2023-24_scored.parquet` were read-only. Historical asks are book/consensus proxies. The Dec 1-16 2026 panel uses `price_source=kalshi_ask` and is a zero-refit forward sanity check. Exact taker fee is `ceil(7*a*(1-a))/100` per contract.

## Folds
Strict season folds were evaluated for 2024-25 and 2025-26 after earlier seasons; no test-season tuning was performed and gid overlap was checked. The required 2023-24 -> 2024-25 fold has zero eligible train rows in the stored model-covered panels, so it is reported as unavailable rather than fabricated. 2026-27 is available only in the secondary forward ask panel. Rows dated 2026-11-28/29 were excluded.

## Results per season + pooled
- 2024-25: train n=0, test n=33,720, gid overlap=0.
  all: n=33,720, ROI=-0.09618638473841037, game CI=[-0.0962509703582375, -0.09611556179982307], date CI=[-0.09628584254940332, -0.09607698775289643].
  selected: n=9,479, ROI=-0.023959233991045516, game CI=[-0.05470718520354599, 0.008424033750733815], date CI=[-0.06308475882829084, 0.01376626413218151].
- 2025-26: train n=33,720, test n=69,298, gid overlap=0.
  all: n=69,298, ROI=-0.08920140533065307, game CI=[-0.08962203022033105, -0.0887682292718788], date CI=[-0.09036591491487748, -0.08789645589873453].
  selected: n=13,600, ROI=0.007134382136401858, game CI=[-0.01582529998248425, 0.030892392026518393], date CI=[-0.021427441546162437, 0.03145504437411681].
- historical_all: n=103,018, hit=0.5, post-fee ROI=-0.09149959478704436, game 95% CI=[-0.09177660852298031, -0.09119980789452556], date 95% CI=[-0.09235937121880407, -0.0905061579595673], Brier model=0.2419589016977123, Brier market=0.23944629818231797, BH q=0.001998001998001998, Holm p=0.001998001998001998.
- historical_selected: n=23,079, hit=0.5039213137484293, post-fee ROI=-0.006019037172808358, game 95% CI=[-0.025964248804998355, 0.013645388339282154], date 95% CI=[-0.029648534162104678, 0.01596684858652199], Brier model=0.2392252751408035, Brier market=0.22986546233656233, BH q=0.002664002664002664, Holm p=0.003996003996003996.
- forward_all: n=22,891, hit=0.7748023240574898, post-fee ROI=-0.029558629988873108, game 95% CI=[-0.038892879427552395, -0.01946608119216658], date 95% CI=[-0.03611143137791449, -0.02238596525252539], Brier model=0.157860607459824, Brier market=0.15041842682796433, BH q=0.003992007992007992, Holm p=0.005988011988011988.
- forward_selected: n=4,887, hit=0.6120319214241866, post-fee ROI=-0.038597526920549345, game 95% CI=[-0.08073966341059463, 0.0016952775753002922], date 95% CI=[-0.09052542690510067, 0.0035543509477931], Brier model=0.2315648335357508, Brier market=0.20681150034209017, BH q=0.0073486513486513486, Holm p=0.0073486513486513486.

## Dec 2026 forward sanity check
This is a zero-refit check on real Kalshi asks. It is not a tiny train/test gate.

## Multiplicity
All 4 run variants, including the selected and unselected slices, were included in BH and Holm correction. Bootstrap CIs use 1000 game and date cluster draws.

## Verdict
**INCONCLUSIVE.** CLV could not be computed because no joinable closing price exists in the supplied local data. No proxy ROI is promoted to EDGE.

## Why it worked/failed
The process comparison can be computed, but the central CLV mechanism cannot: the sportsbook snapshot export has zero exact or gid-date joins to the historical leg rows, while ess001 uses Kalshi ticker identifiers not present in the leg panel.

## Next hypothesis
Persist late Kalshi prices with a stable leg/ticker mapping and rerun the same preregistered folds; then test CLV first, ROI second.

## Limitations
No SQLite was opened. Historical prices are proxies. The model panels are precomputed, and 2023-24 model coverage is sport-dependent. Cluster bootstrap intervals describe row performance, not model uncertainty.

## 5-line summary
1. OOS metric: historical all-legs proxy post-fee ROI -0.09149959478704436 on n=103,018.
2. 95% CI: game [-0.09177660852298031, -0.09119980789452556]; date [-0.09235937121880407, -0.0905061579595673].
3. Mechanism: CLV was not identifiable because no closing snapshot joined to the leg identity.
4. Verdict: INCONCLUSIVE; Why it missed: no joinable closing prices, so no CLV claim.
5. Artifacts: xres020_clv_process_grading.py, .json, .md, and _preds.csv.
