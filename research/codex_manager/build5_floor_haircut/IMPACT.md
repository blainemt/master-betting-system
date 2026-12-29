# Impact

Option A is exploratory. Candidate counts include all other builder filters and used/pending exclusions, before rung selection; ticket figures below treat each historical leg independently, with no cancellations or rebuilding. The recorded p_cal and ask fields are used for CBB; the current HEAD uses min(ask,p_cal)-0.02 for spreads/totals.

| Floor | A pool candidates HEAD → A | Removed / added | Historical eligible slots HEAD → A | Historical removed / added | Tickets with removed leg |
|---|---:|---:|---:|---:|---:|
| 0.70 | 56 → 70 | 3 / 17 | 404 → 388 | 16 / 0 | 5/15 |
| 0.75 | 30 → 44 | 1 / 15 | 355 → 345 | 18 / 8 | 5/15 |
| 0.80 | 10 → 10 | 1 / 1 | 272 → 278 | 17 / 23 | 6/15 |
| 0.85 | 4 → 9 | 0 / 5 | 112 → 187 | 7 / 82 | 4/15 |

Historical tickets evaluated at their actual recorded floors:
37 slots removed, 4 added, 9/15 tickets have at least one removed slot (counterfactual, no reconstruction).

Sandbox runs used a 3:00 PM PT frozen clock on Dec 3, MINLEAD=0, default cuts, no reuse, copied pending/placed exclusions, targets 50 and 100. Dry guards skip fresh injury pulls; no placement. Exact selected tickers and all per-leg comparison counts are in dry_comparison.json. Posted is 1/product(ask), cal_joint is product(cal_use).

| Floor/target | Option | Candidates removed/added | Selected removed/added | Common selected cal changed | Legs HEAD → new | Posted HEAD → new | cal_joint HEAD → new | Exits HEAD/new |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 0.70-50 | A | 3/17 | 9/6 | 17 | 27 → 24 | 90.935 → 82.798 | 0.0034466 → 0.0065732 | 0/0 |
| 0.70-50 | B | 0/0 | 0/0 | 5 | 27 → 27 | 90.935 → 90.935 | 0.0034466 → 0.0038366 | 0/0 |
| 0.70-100 | A | 3/17 | 11/8 | 17 | 29 → 26 | 168.34 → 164.25 | 0.0017866 → 0.0034462 | 0/0 |
| 0.70-100 | B | 0/0 | 0/0 | 5 | 29 → 29 | 168.34 → 168.34 | 0.0017866 → 0.0019888 | 0/0 |
| 0.75-50 | A | 1/15 | 8/7 | 17 | 26 → 25 | 82.328 → 90.266 | 0.0038201 → 0.0058975 | 0/0 |
| 0.75-50 | B | 0/0 | 0/0 | 5 | 26 → 26 | 82.328 → 82.328 | 0.0038201 → 0.0042524 | 0/0 |
| 0.75-100 | A | 1/15 | 7/8 | 19 | 27 → 28 | 100.4 → 208.37 | 0.0028907 → 0.0025748 | 0/0 |
| 0.75-100 | B | 0/0 | 0/0 | 6 | 27 → 27 | 100.4 → 100.4 | 0.0028907 → 0.0033029 | 0/0 |
| 0.80-50 | A | 1/1 | 1/1 | 6 | 8 → 8 | 2.772 → 2.6384 | 0.30971 → 0.32195 | 5/5 |
| 0.80-50 | B | 0/0 | 0/0 | 1 | 8 → 8 | 2.772 → 2.772 | 0.30971 → 0.3109 | 5/5 |
| 0.80-100 | A | 1/1 | 1/1 | 6 | 8 → 8 | 2.772 → 2.6384 | 0.30971 → 0.32195 | 5/5 |
| 0.80-100 | B | 0/0 | 0/0 | 1 | 8 → 8 | 2.772 → 2.772 | 0.30971 → 0.3109 | 5/5 |
| 0.85-50 | A | 0/5 | 0/5 | 1 | 2 → 7 | 1.1816 → 2.1899 | 0.80679 → 0.3867 | 5/5 |
| 0.85-50 | B | 0/0 | 0/0 | 1 | 2 → 2 | 1.1816 → 1.1816 | 0.80679 → 0.8099 | 5/5 |
| 0.85-100 | A | 0/5 | 0/5 | 1 | 2 → 7 | 1.1816 → 2.1899 | 0.80679 → 0.3867 | 5/5 |
| 0.85-100 | B | 0/0 | 0/0 | 1 | 2 → 2 | 1.1816 → 1.1816 | 0.80679 → 0.8099 | 5/5 |
