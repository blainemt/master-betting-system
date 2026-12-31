"""Build the GB200-022-R3 lane report markdown from compact ledgers (NCAAB only)."""
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
OUT = ROOT / 'research/freebuff_runs/00_FBQ-GB200-022-R3_work'
REPORT = ROOT / 'research/gb200_zero_miss/lane_reports/00_FBQ-GB200-022-R3.md'

led = pd.read_csv(OUT / 'final_ledger.csv')
cled = pd.read_csv(OUT / 'final_contrasts_ledger.csv')
diag = pd.read_csv(OUT / 'redteam_diagnostics.csv')
dsum = json.loads((OUT / 'discovery_summary.json').read_text())
hsum = json.loads((OUT / 'holdout_summary.json').read_text())


def pct(x):
    return '' if pd.isna(x) else f'{x*100:.2f}%'


def pp(x):
    return '' if pd.isna(x) else f'{x*100:+.2f}pp'


def nfmt(x):
    if pd.isna(x):
        return ''
    return str(int(round(float(x))))


def disc_cell(r):
    return f"{nfmt(r['n'])} / {pct(r['hit'])} / {r['price']:.3f} / {pp(r['edge'])}"


def hold_cell(r):
    if pd.isna(r.get('hold_n')) or pd.isna(r.get('hold_hit')):
        return ''
    return f"{int(r['hold_n'])} / {pct(r['hold_hit'])} / {r['hold_price']:.3f} / {pp(r['hold_edge'])}"


def fold_cell(r):
    if pd.isna(r.get('fold_valid')):
        return ''
    return f"{int(r['fold_same'])}/{int(r['fold_valid'])} stable" if bool(r['fold_stable']) else f"{int(r['fold_same'])}/{int(r['fold_valid'])} unstable"


def verdict_short(v):
    if v == 'CONFIRMED (AVOID)':
        return 'CONFIRMED (AVOID)'
    if v == 'CONFIRMED (KEEP)':
        return 'CONFIRMED (KEEP; sign-only)'
    return v


q = led[led['disc_qualified']].copy()
lines = []
A = lines.append

A('# 00_FBQ-GB200-022-R3 — NCAAB F_submarkets refill pass 3: red-team of R2 CONFIRMED rules vs mid/width, liquidity-depth/timing/cross-line slices, U3 favorite/coverage slices, and U2/FS new cells')
A('')
A('**Lane:** 00_FBQ-GB200-022-R3 (`F_submarkets`, **NCAAB only**, never pooled with other sports) · **Refill pass 3** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**')
A('')
A('New versioned report (`00_FBQ-GB200-022-R3.md`; file did not exist and was not git-tracked). All earlier lane reports and ledgers were left untouched. Scripts and compact outputs are in `research/freebuff_runs/00_FBQ-GB200-022-R3_work/`. This pass reads earlier GB-200 lane reports (`GB200-022`, `00_FBQ-GB200-022-R1`, `R2`, `017-R2/R3`, `019-R1/R2`) and ledgers, then tests **NEW** variants and red-teams R2 candidates; exact rule-text overlap with prior 022/017 filter ledgers = **0**.')
A('')
A('## Summary')
A('')
A('- **Universe U1 (real Kalshi NCAAB 85–95c pregame quotes, `kalshi_legs_85_95.csv.gz`):** 17,478 legs / 179 dates / 3,012 games (2025-11-03..2026-12-23). Hit **88.61%** vs mean ask **90.53%** (edge **−1.91pp**); no own holdout rows.')
A('- **Universe U2 (real distinct CBB ticket legs, `real_distinct_legs.parquet`, price 0.80–0.95):** discovery **507 legs** (14 dates, 2026-11-03..2026-12-21); holdout **214 legs / 1 slate (2026-12-29)**, hit 89.72% vs price 90.50% (−0.78pp). Holdout has no `model_p`/`cal_p`/`live` rows.')
A('- **Universe U3 (NCAAB model-priced legs `ncaab/oos_priced_legs.parquet` + `holdout_priced_legs.parquet`, ask 0.80–0.95):** discovery **5,532 legs / 16 dates (2026-12-01..12-16)**; holdout **885 legs / 2 dates (2026-12-28..12-29)**. Holdout has `p_cal`/`p_raw` but **no `p_home`** (so `p_home` rules are INCONCLUSIVE on holdout).')
A('- **Universe FS (supporting only, `fs_parlay_legs.parquet` NCAAB ML YES 0.80–0.95, real-vig `book_game_contract`):** 2,801 legs / 2 seasons; baseline hit **86.11%** vs ask **87.69%** and vs real-vig fair **83.73%**. All 68,286 NCAAB rows are `book_game_contract` with `fair < ask`; **0 synthetic `translated_main_fair` rows**. Supporting shape/calibration check only; no ROI/EDGE claim from FS.')
A('- **Variant count (NEW):** **55 filter variants + 5 contrasts + 8 red-team diagnostics = 68 formal tests.** Full ledgers: `discovery_filters_ledger.csv`, `discovery_contrasts_ledger.csv`, `redteam_diagnostics.csv`, `final_ledger.csv`, `final_contrasts_ledger.csv`. **Lane cumulative (F_submarkets, NCAAB): 111 + 89 + 61 + 68 = 329 formal tests.**')
A('- **Multiplicity (55 filters):** **BH q=0.10 passes 10/55 filters**; **Bonferroni 0.05/55 = 0.000909 passes 0/55** (bootstrap floor p=0.001); **9 filters are discovery-qualified** (disc n≥20 + BH q≤0.10 + fold-stable). Global BH across all 67 discovery tests (informational) passes 8 filters.')
A('- **Verdicts (55 filters):** **CONFIRMED (AVOID) 3** (`L12`, `L13`, `N03`; weak/attenuated ask-cost warnings) · **CONFIRMED (KEEP) 1** (`Q08`; **sign-only**, holdout edge +0.19pp, not economically meaningful) · **INCONCLUSIVE 4** (`L02`, `L09`, `M01`, `Q12`) · **NOT CONFIRMED 47** · **0 strong positive-edge CONFIRMED**.')
A('- **R2 red-team (C02, C05) — ask-cost warnings, not independent probability mispricing:** `C02` (Spread & no ML≥0.90) loses −2.26pp vs ask but **−0.04pp vs mid** (p_cons 0.97) and +2.17pp vs bid; width×ask-band stratified `C02 − C01` is **+1.04pp vs ask** (p_cons 0.55) and **+1.27pp vs mid** (p_cons 0.45). `C05` (Spread line ≥25) loses −3.27pp vs ask, **−1.08pp vs mid** (p_cons 0.37), +1.12pp vs bid; stratified `≥25 − 15–24` is **−1.29pp vs ask** (p_cons 0.38) and **−1.42pp vs mid** (p_cons 0.29). Both remain taker-cost warnings; neither is a robust mid-bias rule independent of quote width.')
A('- **New timing lead (contrast C3):** width×ask-band stratified edge of **very-early quotes (`≥720m`) minus late quotes (`≤30m`) is +5.13pp vs ask** (p_game 0.029, p_date 0.039, p_cons 0.039; global BH q 0.22, not discovery-qualified). Late quotes cost more vs ask than very-early quotes; no holdout quote-time field → cannot confirm on holdout. This is consistent with M01 (−1.98pp ask for 60–120m) and prior timing/width results, not a positive keep.')
A('- **New U3 favorite/underdog dimension:** spread side NO on model-favorite −2.07pp (n=948), on underdog −0.49pp (n=688); spread side YES on favorite +2.81pp (n=273, p_cons 0.24, folds 2/3 unstable). Matched within-game favorite-minus-underdog spread side-NO contrast C4 = −0.05pp discovery (p_cons 0.999) → holdout C5 +2.91pp (24 games, p_game 0.76) = no effect.')
A('- **Q08 caveat (`CONFIRMED (KEEP)` sign-only):** discovery 70/71 = 98.59% hit vs 89.30% ask (**+9.30pp**), folds 3/3, BH q 0.027, but holdout is **260/295 = 88.14% vs 87.95% ask (+0.19pp, p_cons 0.93)**. The sign replicates trivially but the magnitude collapses to zero; **do not use this as a positive-edge keep** for the 80–95% ladder. It is primarily a coverage/data-completeness slice of 8 discovery games.')
A('- **Holdout attenuation for AVOID warnings:** `L12/L13` spread alt-line ladder span ≥8/≥12: discovery −2.58/−2.44pp (n=4103/3416, 4/4 folds) → holdout proxy −1.65pp (n=305, p_cons 0.51; identical holdout proxy set for both) = weak sign replication. `N03` Total & game max spread ≥15: discovery −1.85pp (n=9321, 4/4) → holdout proxy −0.24pp (n=546, p_cons 0.94) = near-baseline sign replication only. `N01` (Spread & game total ≥150, disc −2.44pp) **reversed** on holdout proxy (+2.91pp, n=95) = NOT CONFIRMED. Treat all as ask-cost warnings, not certified mispricing.')
A('')
A('## Red-team diagnostics: R2 CONFIRMED rules C02 and C05 vs mid/bid and width×ask-band strata')
A('')
A('These rows are diagnostics (not new variant selection) and are not BH-gated. U1 only; edge vs bid is shown for context (not a maker ROI claim; no maker fill simulation run).')
A('')
A('| ID | Rule | n | Hit | Ask | Mid | Bid | Edge vs ask | Edge vs mid | Edge vs bid | p_cons (mid) | LOO dates negative | Excl Dec-2026 edge vs ask | Season 2025-26 edge vs ask | Season 2026-27 edge vs ask |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|')
for _, r in diag[diag['diag_type'] == 'arm'].iterrows():
    A(f"| {r['diag_id']} | {r['rule']} | {nfmt(r['n'])} | {pct(r['hit'])} | {r['ask']:.3f} | {r['mid']:.3f} | {r['bid']:.3f} | {pp(r['edge_ask'])} | {pp(r['edge_mid'])} | {pp(r['edge_bid'])} | {r['p_cons_mid']:.3f} | {r['loo_dates_neg']} | {pp(r['excl_dec26_edge_ask'])} | {pp(r['season_2025_26_edge_ask'])} | {pp(r['season_2026_27_edge_ask'])} |")
A('')
A('| ID | Comparison (width × ask-band stratified) | n_a | n_b | Games | Strata | Diff vs ask | p_cons (ask) | Diff vs mid | p_cons (mid) |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
dmap = {r['diag_id']: r for _, r in diag.iterrows()}
for base, label in [('RT_diff_C02_C01', 'C02 minus C01'), ('RT_diff_C05_1524', 'Spread ≥25 minus 15–24')]:
    ra = dmap.get(base + '_ask')
    rm = dmap.get(base + '_mid')
    if ra is None:
        continue
    A(f"| {base} | {label} | {nfmt(ra['n_a'])} | {nfmt(ra['n_b'])} | {nfmt(ra['games'])} | {nfmt(ra['strata_used'])} | {pp(ra['diff'])} | {ra['p_cons']:.3f} | {pp(rm['diff'])} | {rm['p_cons']:.3f} |")
A('')
A('**Read:** `C02` edge vs mid is −0.04pp (p_cons 0.97); `C05` is −1.08pp vs mid (p_cons 0.37). After width×ask-band stratification, `C02` is slightly *better* than `C01` (+1.04pp ask, p=0.55) and `C05` is −1.29pp vs spread 15–24 (p=0.38). The negative ask edges are the half-spread/taker cost; there is no robust probability mispricing independent of quote width.')
A('')
A('## Discovery-qualified candidate filters (9; scored once on frozen holdout)')
A('')
A('Discovery-qualified = filter, disc n≥20, BH q≤0.10, fold-stable. Holdout: U1 `L12/L13/N01/N03` use the U3 holdout proxy (Dec 28–29, 885 band legs); U2/U3 rules use own holdout; `Q12` has no holdout `p_home` → INCONCLUSIVE; `L02/L09/M01` have no holdout field → INCONCLUSIVE. Sport is NCAAB in every row.')
A('')
A('| Sport | Univ | ID | Rule | Discovery n / hit / price / edge | Fold stability | Holdout n / hit / price / edge | Holdout source | Verdict |')
A('|---|---|---|---|---|---|---|---|---|')
for _, r in q.iterrows():
    A(f"| NCAAB | {r['universe']} | {r['variant_id']} | {r['rule']} | {disc_cell(r)} | {fold_cell(r)} | {hold_cell(r)} | {r['hold_src']} | {verdict_short(r['verdict'])} |")
A('')
A('**Verdict counts (all 55 filters): CONFIRMED (AVOID) 3 · CONFIRMED (KEEP, sign-only) 1 · INCONCLUSIVE 4 · NOT CONFIRMED 47 · strong positive-edge CONFIRMED 0.**')
A('')
A('## New contrasts (4 discovery + 1 holdout; all NEW designs)')
A('')
A('| ID | Universe | Contrast | n_a | n_b | Games / strata | Diff | p_game | p_date | p_cons |')
A('|---|---|---|---:|---:|---|---:|---:|---:|---:|')
for _, r in cled.iterrows():
    gs = nfmt(r.get('games', np.nan))
    if pd.notna(r.get('strata_used', np.nan)):
        gs = f"{gs} / {int(r['strata_used'])}"
    pg = '' if pd.isna(r['p_game']) else f"{r['p_game']:.3f}"
    pdt = '' if pd.isna(r.get('p_date', np.nan)) else f"{r['p_date']:.3f}"
    pcn = '' if pd.isna(r['p_cons']) else f"{r['p_cons']:.3f}"
    A(f"| {r['contrast_id']} | {r['universe']} | {r['contrast']} | {nfmt(r.get('n_a', np.nan))} | {nfmt(r.get('n_b', np.nan))} | {gs} | {pp(r['diff'])} | {pg} | {pdt} | {pcn} |")
A('')
A('**Read:** (1) `C1`/`C2` confirm the R2 red-team result: after matching width and ask band, `C02` is not worse than `C01` and `C05` is not meaningfully worse than spread 15–24 (p_cons 0.55/0.38). (2) `C3` very-early (`≥720m`) minus late (`≤30m`) is **+5.13pp vs ask** (p_cons 0.039, width×ask-band stratified); late quotes are worse vs ask, but no holdout timing field exists. (3) `C4`/`C5` favorite/underdog spread side-NO: discovering −0.05pp (p=0.999), holdout +2.91pp (24 games, p_game 0.76) = no robust effect.')
A('')
A('## New variants by family (qualified filters shown; full 55-row table in Appendix)')
A('')
A('- **U1 Family L (liquidity/depth/coverage/alt-line span, 14 new):** qualified negatives: `L02` game 3–5 legs **−4.59pp** (n=695, BH 0.069, 3/4 folds; no holdout field), `L09` Spread & game has 2 ML-quoted legs **−3.76pp** (n=549, BH 0.099, 3/3; no holdout), `L12` spread-line span ≥8 **−2.58pp** (n=4103, BH 0.018, 4/4 → holdout proxy −1.65pp, n=305), `L13` span ≥12 **−2.44pp** (n=3416, 4/4 → same proxy −1.65pp). `L14` span ≤3 −4.07pp (n=619, BH 0.069) failed fold stability. Other cells: `L01` ≤2 legs −1.34pp (n=1846); `L03` ≥11 legs −1.21pp (n=2662); `L04–L06` slate size −1.65 to +0.54pp (not qualified); `L07/L08/L10/L11` ML-leg coverage −0.75 to −1.94pp (not qualified). Pattern: low-to-mid depth games and wide spread ladders have higher ask cost, no positive keep.')
A('- **U1 Family M (new timing bins, 3):** `M01` quote 60–120m **−1.98pp** (n=8900, BH 0.018, 4/4; no holdout timing field → INCONCLUSIVE). `M02` 240–720m −0.14pp (n=145), `M03` 720–1440m −0.49pp (n=570), neither qualified. Combined with `C3`, very-early versus late contrasts point to late-quote ask cost, not a positive edge.')
A('- **U1 Family N (cross-market raw-line interactions, 4):** `N01` Spread & game total ≥150 **−2.44pp** (n=2811, BH 0.027, 4/4; holdout proxy +2.91pp, n=95 → NOT CONFIRMED); `N03` Total & game max spread ≥15 **−1.85pp** (n=9321, BH 0.027, 4/4; holdout proxy −0.24pp, n=546 → weak CONFIRMED AVOID); `N02` Spread & total ≤130 −1.67pp (n=827, not BH); `N04` Total & max spread ≤7 −0.29pp (n=113, not qualified).')
A('- **U1 Family P (new price point, 1):** `P01` ask exactly 0.85 −1.86pp (n=1293, BH 0.347, not qualified; holdout proxy n=47 not scored as qualified).')
A('- **U3 Family Q (16):** `Q08` no GAME quote **+9.30pp** (70/71, BH 0.027, 3/3; holdout 260/295 +0.19pp, p=0.93 → sign-only CONFIRMED KEEP, not economically usable). `Q12` model home win prob 0.60–0.85 **−2.66pp** (n=1756, BH 0.099, 3/3; no holdout p_home → INCONCLUSIVE). Other cells: `Q01` spread side NO favorite −2.07pp (n=948); `Q02` underdog −0.49pp (n=688); `Q03` side YES favorite +2.81pp (n=273, p=0.24); `Q04/Q05` spread home/away −0.83/−0.75pp; `Q06/Q07` ML home/away −2.65/−3.99pp (n=111/107); `Q09/Q10` spread≥15 × model total ≥150/≤140 −1.61/−2.54pp; `Q11` total≥150 & game max spread≥15 +0.04pp (n=1655); `Q13` p_home 0.15–0.40 −0.14pp (n=728); `Q14` spread & ask 0.80–0.85 −0.56pp (n=416); `Q15` total & 0.80–0.85 −2.31pp (n=706); `Q16` ML & 0.80–0.85 −6.42pp (n=66). No Q positive edge survives economically.')
A('- **U2 Family R (8):** 0/8 pass BH. `R01` total side YES −7.90pp (n=165, p=0.17); `R02` alt_spread side YES +3.43pp (n=30, p=0.42); `R03` moneyline side YES −0.94pp (n=31, p=0.99); `R04` price <0.90 & side YES −6.32pp (n=114, p=0.11); `R05` cal_p−model_p ≥0 **−10.70pp** (n=117, p=0.026 but BH 0.13, folds 2/3 unstable; holdout lacks model/cal fields); `R06` cal_p−model_p ≤−0.02 −0.37pp (n=120); `R07` n_tickets 2–5 +0.46pp (n=168); `R08` alt_spread price 0.80–0.90 −4.58pp (n=76, p=0.28). No U2 new cell qualifies.')
A('- **FS Family S (9 supporting-only):** 0/9 pass BH; all vs ask negative except `S08` early×neutral +0.68pp (n=46). Nominal: `S01` min_games 15–20 −3.09pp (n=559, p=0.089, folds 2/2); `S05` tempo ≤60 −4.58pp (n=136, p=0.16); `S06` pred-tempo exceeds tempo >5 −3.04pp (n=464, p=0.080, folds 2/2); `S09` home continuity 0.5–0.7 −2.32pp (n=500, p=0.145). FS remains supporting only and never confirms.')
A('')
A('## Method, guardrails, and limitations')
A('')
A('- **Read-only derived inputs only:** `inputs/kalshi_legs_85_95.csv.gz` (U1), `inputs/real_distinct_legs.parquet` (U2), `research/gb200_zero_miss/ncaab/oos_priced_legs.parquet` + `holdout_priced_legs.parquet` (U3), `inputs/fs_parlay_legs.parquet` (FS). No SQLite/DB files opened; no `.db*` touched; no recorders, live processes, port 8787, or trading APIs; no bets/orders; no git commit/push.')
A('- **Sport scope:** `sport=="NCAAB"` (U1/FS) and `sport=="cbb"` (U2); U3 is the NCAAB model-priced extract. No other sport outcomes were pooled.')
A('- **Holdout discipline:** the discovery script loads only pre-holdout rows and asserts all dates < 2026-12-28. Rules were frozen in `frozen_rules.json` (SHA-256 `' + dsum['frozen_sha256'] + '`, `frozen_rules.sha256`). The holdout script verifies the hash, then loads U2 `is_holdout==1` (214 legs, 1 slate 2026-12-29) and U3 holdout (885 band legs, Dec 28–29) and scores once. No rule was added, removed, or tuned after holdout scoring; `p_home` is absent on holdout as expected from the extract schema.')
A('- **Features (new in this pass):** U1 game leg depth, slate game count, ML-quoted leg count per game, spread alt-line span, game total line / game max spread line cross-interactions, timing bins 60–120/240–720/720–1440m, exact ask 0.85. U3 favorite/underdog from model margin sign (`mm`) × team, kind-split home/away, missing-GAME coverage from full priced universe, model-total cross-line combos, p_home middle bins, family × 0.80–0.85 ask band. U2 side YES by market, `cal_p−model_p` shift, n_tickets 2–5, alt_spread 0.80–0.90. FS min_games sub-bins, home/away game-count imbalance, extreme tempo tails, ±5 pred-tempo gap, early×neutral, home continuity 0.5–0.7.')
A('- **Holdout proxies (U1 rules):** spread-line span, game total line ≥150/≤130, game max spread line ≥15/≤7, and ask exactly 0.85 are mapped to U3 holdout using the full priced universe of the holdout extract. These are proxies, not the original U1 85–95c quote universe; `L12` and `L13` share the same non-zero holdout proxy set (305 legs) because all holdout spread legs have span ≥12. Depth/slate/ML-count/timing rules have no holdout field → INCONCLUSIVE if qualified.')
A('- **Statistics:** B=2,000 nonparametric cluster bootstrap by game and by date (two-sided p with +1 smoothing, conservative p_cons = max); BH q=0.10 across the 55 filters (discovery gate) and global BH across 67 discovery tests (informational); Bonferroni 0.05/55. Folds: U1 4 chronological row-balanced date folds; U2/U3 3 date folds; FS 2 season folds (valid fold n≥10; U1 needs ≥3 valid and same-sign ≥max(3, valid−1); U2/U3/FS need all valid same-sign, ≥2 valid).')
A('- **Verdict rule (fixed before holdout):** disc n<20 → INCONCLUSIVE; not discovery-qualified → NOT CONFIRMED; qualified but no holdout field / holdout n<20 → INCONCLUSIVE; qualified + holdout n≥20 same sign → CONFIRMED (AVOID if negative edge; KEEP if positive edge); opposite sign → NOT CONFIRMED. FS is supporting only and never CONFIRMED. Note `Q08` is CONFIRMED (KEEP) only by trivial sign replication; its holdout edge is +0.19pp (p=0.93), not an economically usable edge.')
A('- **No synthetic-ask ROI claim / no maker claim:** FS NCAAB is 100% `book_game_contract` with `fair < ask` (0 synthetic `translated_main_fair` rows), used only as a supporting vig/calibration check. No maker-priced ROI/EDGE claim; FBQ-400 `maker_fill_simulator.py` not triggered.')
A('- **Holdout caveat:** U3 holdout is **2 dates (Dec 28–29), 885 band legs**, and U2 holdout is **1 date (Dec 29), 214 legs** — short of the multi-date F3 coverage gate (15+ dates, 23k+ legs). U1 confirmed rules are scored via U3 proxies. Treat L12/L13/N03 as **sign-replicated, attenuated AVOID warnings**, not certified edges; recheck as more Dec-30+ slates arrive.')
A('- **Data gaps:** no NCAAB player-prop legs in extracts (obscure props untestable — data gap, not a negative finding); U1/U2/U3 have no conference/team-tier labels (small-conference proxy not directly testable; FS `f_is_conf` supporting-only); U2 NCAAB role/minutes/rest/b2b/home_away/spread-size fields 100% NULL; U3 holdout lacks `p_home` and `min_games`; U2 holdout lacks `model_p`/`cal_p`; U1 timing/width/receipt fields have no holdout proxy.')
A('- **Bottom line for the 80–95% ladder:** No new strong positive-edge NCAAB sub-market rule is CONFIRMED in this pass. The replicated signals remain **ask-cost / liquidity warnings** (spread alt-line span, total in wide-spread games, late/60–120m quotes, mid-depth games) and the R2 red-team confirms C02/C05 are not independent probability mispricing. For per-leg 80–95% accuracy, prefer tight/ML quotes and mid-price checks, avoid wide/late/round-grid asks, and do not use Q08 as a keep (holdout edge ~0).')
A('')
A('## Artifacts')
A('')
A('- `research/freebuff_runs/00_FBQ-GB200-022-R3_work/ncaab_022r3_defs.py` — loaders, new features, 55 variant definitions, U1→U3 proxy masks.')
A('- `ncaab_022r3_discovery.py` — discovery scan, cluster bootstrap, folds, BH/Bonferroni, contrasts, red-team diagnostics, freeze.')
A('- `ncaab_022r3_holdout.py` — SHA-256 check + single frozen holdout scoring pass + holdout contrast C5.')
A('- `frozen_rules.json` + `frozen_rules.sha256`, `frozen_variants.csv`; `discovery_filters_ledger.csv`, `discovery_contrasts_ledger.csv`, `redteam_diagnostics.csv`, `final_ledger.csv`, `final_contrasts_ledger.csv`; `discovery_summary.json`, `holdout_summary.json`; `discovery_stdout.txt`, `holdout_stdout.txt`; `build_report.py`.')
A('- Disk hygiene: no `*_preds.csv` / prediction parquet dumps were created; only compact ledgers/JSON/markdown/scripts remain. Shared input parquets were not modified or deleted.')
A('')
A('## Appendix — all 55 new filter variants (Sport = NCAAB)')
A('')
A('| Sport | Univ | ID | Rule | Disc n / hit / price / edge | Folds | Hold n / hit / price / edge | Verdict |')
A('|---|---|---|---|---|---|---|---|')
for _, r in led.iterrows():
    A(f"| NCAAB | {r['universe']} | {r['variant_id']} | {r['rule']} | {disc_cell(r)} | {fold_cell(r)} | {hold_cell(r)} | {verdict_short(r['verdict'])} |")
A('')
A('**Variant count: 55 filter variants + 5 contrasts + 8 red-team diagnostics = 68 formal tests (all NEW; lane F_submarkets cumulative = 111 + 89 + 61 + 68 = 329 formal tests). CONFIRMED (AVOID) 3 · CONFIRMED (KEEP, sign-only) 1 · INCONCLUSIVE 4 · NOT CONFIRMED 47 · strong positive-edge CONFIRMED 0.**')
A('')

REPORT.parent.mkdir(parents=True, exist_ok=True)
if REPORT.exists():
    raise SystemExit(f'Refusing to overwrite existing report: {REPORT}')
REPORT.write_text('\n'.join(lines))
print('wrote', REPORT, 'chars', len('\n'.join(lines)))
