"""Build GB200-022-R2 NCAAB lane report from compact ledger outputs."""
import json
import subprocess
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/00_FBQ-GB200-022-R2_work'
TARGET = ROOT / 'research/gb200_zero_miss/lane_reports/00_FBQ-GB200-022-R2.md'

def to_md(df, index=False):
    cols = list(df.columns)
    out = ['| ' + ' | '.join(str(c) for c in cols) + ' |',
           '|' + '|'.join(['---'] * len(cols)) + '|']
    for _, row in df.iterrows():
        vals = []
        for c in cols:
            v = row[c]
            if isinstance(v, float) and np.isnan(v):
                vals.append('')
            else:
                vals.append(str(v).replace('|', '/'))
        out.append('| ' + ' | '.join(vals) + ' |')
    return '\n'.join(out)


pd.DataFrame.to_markdown = lambda self, index=False: to_md(self, index=index)

led = pd.read_csv(WORK / 'final_ledger.csv')
cl = pd.read_csv(WORK / 'final_contrasts_ledger.csv')
diag = pd.read_csv(WORK / 'redteam_diagnostics.csv')
disc = json.loads((WORK / 'discovery_summary.json').read_text())
hold = json.loads((WORK / 'holdout_summary.json').read_text())

assert not TARGET.exists(), 'target report exists; refusing to overwrite'
r = subprocess.run(['git', 'ls-files', '--error-unmatch', str(TARGET.relative_to(ROOT))],
                   cwd=ROOT, capture_output=True, text=True)
assert r.returncode != 0, 'target report is git-tracked; refusing to overwrite'

# guard: do not overwrite any tracked report
r2 = subprocess.run(['git', 'ls-files', '--error-unmatch', str(TARGET.relative_to(ROOT))],
                    cwd=ROOT, capture_output=True, text=True)
assert r2.returncode != 0


def pct(x):
    if pd.isna(x):
        return ''
    return f'{100*x:.2f}%'


def pp(x):
    if pd.isna(x):
        return ''
    return f'{100*x:+.2f}pp'


def tbl(df, fmt):
    return df.to_markdown(index=False)


def acct_row(r):
    fs = f"{int(r['fold_same'])}/{int(r['fold_valid'])}"
    return {
        'Univ': r['universe'], 'ID': r['variant_id'], 'Rule': r['rule'],
        'Disc n': int(r['n']),
        'Disc hit': pct(r['hit']),
        'Disc price': ('' if pd.isna(r['price']) else f"{r['price']:.3f}"),
        'Disc edge': pp(r['edge']),
        'Folds': fs + (' stable' if bool(r['fold_stable']) else ' unstable'),
        'Hold n': ('' if pd.isna(r['hold_n']) else int(r['hold_n'])),
        'Hold hit': pct(r['hold_hit']),
        'Hold price': ('' if pd.isna(r['hold_price']) else f"{r['hold_price']:.3f}"),
        'Hold edge': pp(r['hold_edge']),
        'Verdict': r['verdict'],
    }


lines = []
A = lines.append

A('# 00_FBQ-GB200-022-R2 — NCAAB F_submarkets refill pass 2: red-team of round-ask AVOID rules, alt-line ladder pricing, cross-market extremes, U3 multi-date holdout, and U2 model gap')
A('')
A('**Lane:** 00_FBQ-GB200-022-R2 (`F_submarkets`, **NCAAB only**, never pooled with other sports) · **Refill pass 2** · **Date:** 2026-12-30 PT · **Research only — no bets, no orders, no DB writes, no live changes, no git operations.**')
A('')
A('New versioned report. All earlier reports (`GB200-022.md`, `00_FBQ-GB200-022-R1.md`, `GB200-017-R2.md`, `00_FBQ-GB200-019-R1.md`, and all other lane reports) were left untouched; this report did not exist and was not git-tracked. Scripts and compact outputs are in `research/freebuff_runs/00_FBQ-GB200-022-R2_work/`. This pass reads earlier lane reports/ledgers and tests **NEW** variants or red-teams earlier candidates; no identical test is repeated.')
A('')
A('## Summary')
A('')
A('- **Universe U1 (real Kalshi NCAAB 85–95c pregame quotes, `kalshi_legs_85_95.csv.gz`):** 17,478 legs / 179 dates / 3,012 games (2025-11-03..2026-12-23). Hit **88.61%** vs mean ask **90.53%** (edge **−1.91pp**). No own holdout rows.')
A('- **Universe U2 (real distinct CBB ticket legs, `real_distinct_legs.parquet`, price 0.80–0.95):** discovery **507 legs** (14 dates, 2026-11-03..2026-12-21), hit **86.59%** vs price **89.21%** (**−2.63pp**); holdout **214 legs / 1 slate (2026-12-29)**, hit **89.72%** vs price **90.50%** (**−0.78pp**). Holdout has no `model_p`/`cal_p`/`live=True` rows.')
A('- **Universe U3 (NEW in this lane: NCAAB model-priced legs `ncaab/oos_priced_legs.parquet` + `holdout_priced_legs.parquet`, ask 0.80–0.95):** discovery **5,532 legs / 16 dates (2026-12-01..12-16)**, hit **87.31%** vs ask **88.67%** (**−1.36pp**); holdout **885 legs / 2 dates (2026-12-28..12-29)**, hit **88.25%** vs ask **88.56%** (**−0.31pp**). Multi-date holdout source used as the proxy for U1 rules that map on market/side/line/ask.')
A('- **Universe FS (supporting only, `fs_parlay_legs.parquet` NCAAB ML YES 0.80–0.95, real-vig `book_game_contract`):** 2,801 legs / 2 seasons; baseline hit **86.11%** vs ask **87.69%** (**−1.58pp**) and vs real-vig fair **83.73%** (**+2.39pp**). Supporting shape/calibration check only; no ROI/EDGE claim from FS.')
A(f"- **Variant count (NEW):** **{disc['n_filters']} filter variants + {len(cl)} contrasts + {len(diag)} red-team diagnostics = {disc['n_filters'] + len(cl) + len(diag)} formal tests.** All are new (new metric, new feature, new design, or new universe/feature). Full ledger: `discovery_filters_ledger.csv`, `discovery_contrasts_ledger.csv`, `redteam_diagnostics.csv`, `final_ledger.csv`. **Lane cumulative (F_submarkets, NCAAB): 111 + 89 + 61 = 261 formal tests.**")
A(f"- **Multiplicity (46 filters):** **BH q=0.10 passes {disc['bh_pass_filters']} / {disc['n_filters']} filters**; **3/46 pass Bonferroni 0.05/46 = 0.001087** (C02, D01, D04); **8 filters are discovery-qualified** (disc n≥20 + BH q≤0.10 + fold-stable). Global BH across all 59 discovery tests passes 7.")
A('- **Verdicts (46 filters):** **CONFIRMED 2 (both AVOID / negative-edge ask-cost warnings)** · **NOT CONFIRMED 38** · **INCONCLUSIVE 6** · **0 positive-edge CONFIRMED**. Confirmed: `C02` (Spread & game has no ML quote ≥0.90: disc −2.26pp → U3 holdout proxy −4.20pp, n=196) and `C05` (Spread line ≥25: disc −3.27pp → holdout proxy −1.69pp, n=117).')
A('- **Red-team of R1\'s 5 "CONFIRMED AVOID" round-ask rules (E01/E02/E03/E05/E06) using bid–ask mid/bid and width-matched comparison:** all 5 lose vs ask (−2.37 to −3.48pp) but **edge vs mid is −1.07 to +0.51pp, none significant (p_cons 0.26–0.79)**, and edge vs bid is **+0.80 to +3.80pp**. The round-grid ask penalty is **not independent of quote width**: grid-minus-off-grid edge is −0.61pp in tight quotes (p=0.81), −1.44pp in 3–5c quotes (p=0.12), +2.00pp in wide ≥6c quotes (p=0.51). **Conclusion: the R1 round-ask "AVOID" rules are ask-cost/half-spread warnings, not evidence of probability mispricing; the width is the real cost driver.**')
A('- **New U1 alt-line ladder feature:** expensive-vs-sibling residual ≥+2c is −2.56pp (n=760, BH q=0.066, folds 4/4, qualified but **no holdout field → INCONCLUSIVE**); cheap-vs-sibling residual is not significant (−1.56pp, p=0.21). Ladder-rich ≥3 lines is near the −1.9pp baseline (−1.78pp). No tradable ladder edge.')
A('- **New U1 cross-market/extreme-line rules:** Spread ≥25 is CONFIRMED AVOID (above); Spread in a game without a ≥0.90 ML quote is CONFIRMED AVOID (above); spread & heavy ML favorite ≥0.90 is not BH-qualified (−3.18pp, n=504); extreme total ≥160 / ≤120 not qualified; heavy-favorite ML leg is nominal +0.83pp (n=1277, p=0.39, folds unstable). All are ask-cost warnings, no positive edge.')
A('- **New U1 snapshot-clock findings are a feed-cadence artifact:** exact 60m/30m/multiple-of-30 flags are negative (−1.78 / −3.06 / −2.13pp, qualified) but the Dec 7–23 2026 fold has **0 exact 30/60m quotes** (feed cadence changed), so they are time-period confounded and not usable for the Dec-30 ladder; **INCONCLUSIVE** on holdout.')
A('- **U3 new sub-market cells (10): 0/10 qualify; no U2 new cell qualifies except the unconfirmable model-gap slice.** U2 `cal_p − price ≥ 0` is discovery **−7.61pp** (n=217, p_cons 0.017, BH 0.092, folds 3/3) but U2 holdout has no `cal_p` → **INCONCLUSIVE**; read as model overprediction/selection slice, not a certified edge. U2 alt_spread side NO is ~0 in discovery (n=159) but −9.91pp on holdout (n=54, not qualified). FS early-line flag is −1.91pp vs ask (n=384) and **+2.44pp vs fair**; no FS variant qualifies (all BH q>0.4); supporting only.')
A('- **Open side-NO vs side-YES red-team lead does not replicate cleanly:** U1 matched within-game Total NO−YES **+0.52pp** (p=0.64), ML NO−YES **+0.39pp** (p=0.001, NO *better*), Spread×line NO−YES −0.39pp (only 23 matched games, p=0.90); U3 discovery matched NO−YES **+0.29pp** (761 games, p=0.78) → U3 holdout (Dec 28–29, 135 games) **−3.11pp** (p=0.41). Spread-minus-Total: U3 discovery +1.04pp (508 games, p=0.69) → holdout −1.59pp (78 games, p=0.66). The earlier spread-side-NO asymmetry remains an unconfirmed, unstable lead.')
A('')
A('## Red-team diagnostics: R1 round-ask AVOID rules vs mid/bid and width-matched grid contrast')
A('')
rt = diag[diag['diag_id'].str.startswith('RT_E')].copy()
rt_rows = pd.DataFrame({
    'Rule (R1)': rt['diag_id'],
    'n': rt['n'].astype(int),
    'Hit': [pct(x) for x in rt['hit']],
    'Ask': [f'{x:.3f}' for x in rt['ask']],
    'Mid': [f'{x:.3f}' for x in rt['mid']],
    'Bid': [f'{x:.3f}' for x in rt['bid']],
    'Edge vs ask': [pp(x) for x in rt['edge_ask']],
    'Edge vs mid': [pp(x) for x in rt['edge_mid']],
    'Edge vs bid': [pp(x) for x in rt['edge_bid']],
    'p_cons (mid)': [f"{x:.3f}" for x in rt['p_cons_mid']],
})
A(rt_rows.to_markdown(index=False))
A('')
wd = diag[diag['diag_id'].str.startswith('RT_griddiff')].copy()
wd_rows = pd.DataFrame({
    'Width stratum': [s.replace('RT_griddiff_', '') for s in wd['diag_id']],
    'Matched games': wd['n'].astype(int),
    'Grid legs': wd['grid_n'].astype(int),
    'Off-grid legs': wd['off_n'].astype(int),
    'Grid edge vs ask': [pp(x) for x in wd['grid_edge']],
    'Off-grid edge vs ask': [pp(x) for x in wd['off_edge']],
    'Diff (grid − off)': [pp(x) for x in wd['diff']],
    'p_game': [f"{x:.3f}" for x in wd['p_game']],
    'p_cons': [f"{x:.3f}" for x in wd['p_cons']],
})
A(wd_rows.to_markdown(index=False))
A('')
A('**Read:** (1) The R1 E01/E02/E03/E05/E06 rules still lose against the ask (−2.37 to −3.48pp; p_game ≤0.002) — that is a real taker-cost warning. (2) Against the mid, 4 of 5 are within ±0.51pp (p_cons 0.56–0.79); E03 (ask exactly 0.90) is −1.07pp vs mid (p_cons 0.256). Against the bid all are positive (+0.80 to +3.80pp). (3) Once quote width is held fixed, grid asks are **not** reliably worse than off-grid asks (diff −0.61 / −1.44 / +2.00pp; p_cons 0.81 / 0.12 / 0.51). The round-ask penalty is mostly the half-spread/width cost, not round-number mispricing. These diagnostics are not counted in the 46 filter variants and are not used for selection.')
A('')
A('## NEW U1 features (ladder residual, cross-market, snapshot clock)')
A('')
A('- **Alt-line ladder residual (B01–B05, n=8,867 ladder legs):** within game×family×side with ≥3 quoted lines, residual = ask − OLS(ask~line). Top-residual (expensive) legs: ≥+2c **−2.56pp** (n=760, BH q=0.066, 4/4 folds, qualified, INCONCLUSIVE no holdout); ≥+1c −2.36pp (n=1,297, p=0.026, not BH). Cheap residual ≤−2c −1.56pp (n=728, p=0.21); ≤−1c −1.05pp (p=0.29). Ladder-rich overall −1.78pp (BH 0.023) is slightly above the −1.91pp baseline — not a distinct effect.')
A('- **Cross-market favorite strength (C01–C04):** game max ML ask ≥0.90 identifies a heavy favorite. Spread in heavy-fav games −3.18pp (n=504, not BH); Spread in games **without** a heavy-fav ML quote **−2.26pp** (n=4,962, BH 0.015, 4/4 folds) → holdout proxy −4.20pp (n=196) = **CONFIRMED (AVOID)**. Total in heavy-fav games −2.50pp (n=946, not BH); heavy-fav ML leg +0.83pp (n=1,277, p=0.39, folds unstable).')
A('- **Extreme line thresholds (C05–C08):** Spread ≥25 **−3.27pp** (n=1,196, BH 0.046, 4/4 folds) → holdout proxy −1.69pp (n=117) = **CONFIRMED (AVOID)**; Spread ≤3 −3.68pp (n=422, not BH, holdout n=15); Total ≥160 −1.41pp (n=4,088, not BH); Total ≤120 −2.21pp (n=753, not BH).')
A('- **Snapshot clock artifact (D01–D04):** exact 60m −1.78pp (n=8,323, BH 0.015), exact 30m −3.06pp (n=1,979, BH 0.092), exact 120m −5.27pp (n=489, BH 0.046 but folds 2/3 unstable), multiple-of-30m −2.13pp (n=11,163, BH 0.015). **Caveat:** quotes at exact 30/60m exist only in the earlier feed cadence (2025-26 and Nov 2026); the Dec 7–23 2026 fold has zero such quotes. These are period-confounded, not a Dec-30 ladder rule.')
A('')
A('## NEW U3 / U2 / FS variants (summary)')
A('')
A('- **U3 Family E (10 cells, 0/10 qualified, 0 BH passes):** Spread ≥15 & ask 0.85–0.90 −1.25pp (n=280, holdout n=57, −2.72pp); Total ≥150 & 0.85–0.90 −0.05pp (n=504); Spread 8–14 & 0.90–0.95 −0.40pp (n=195, holdout n=19, −13.42pp); Total 141–155 & 0.90–0.95 −3.32pp (n=136, holdout n=25, −0.56pp); Total side NO & ≥150 +0.22pp (n=1,620, holdout −1.23pp); Spread side NO & ≥15 −1.48pp (n=873, holdout −2.85pp); home non-total side NO −1.89pp (n=956, holdout −3.39pp); home non-total side YES +1.37pp (n=365, holdout +1.49pp); Spread ≤7 & side YES −0.06pp (n=108, holdout n=25, +9.16pp); Total side NO & 0.90–0.95 −0.01pp (n=847, holdout −0.49pp). No U3 cell is discovery-qualified; holdout n<20 for several cells.')
A('- **U2 Family F (9 cells):** `cal_p − price ≥ 0` **−7.61pp** (n=217, p_cons 0.017, BH 0.092, folds 3/3) is the only qualified cell → holdout `cal_p` is null (n=0) → **INCONCLUSIVE**. `cal_p − price ≤ −0.03` −0.65pp (n=115); `model_p − price ≥ 0` −5.20pp (n=176, p=0.17); `model_p − price ≤ −0.03` −4.11pp (n=62); live leg +4.58pp (n=33, 1 fold); alt_spread side NO −0.01pp (n=159, holdout −9.91pp n=54); total side NO −0.19pp (n=84, holdout +0.25pp n=48); spread side NO −6.40pp (n=25); spread/alt_spread side NO −0.88pp (n=184, holdout −13.25pp n=61). None except F01 is qualified; F01 has no holdout field.')
A('- **FS Family G (10 supporting-only checks, 0 BH passes):** early-line flag −1.91pp vs ask (n=384, **+2.44pp vs fair**); early × home continuity ≤0.2 −3.17pp (n=105); early × away continuity ≥0.5 −1.80pp (n=60); min_games 6–9 −0.35pp (n=335); min_games 10–14 −1.17pp (n=399); home continuity 0.2–0.5 −0.45pp (n=1,469); away continuity 0.2–0.5 −1.29pp (n=1,461); early × home continuity ≥0.5 −6.30pp (n=58, vs fair −1.90pp); early × low tempo +0.22pp (n=56); early × high tempo −1.54pp (n=151). All slices remain calibrated vs real-vig fair; no FS edge is certifiable (supporting only).')
A('')
A('## Frozen candidate filters (8 discovery-qualified; scored once on holdout)')
A('')
A('Discovery-qualified = n≥20 + BH q≤0.10 + fold-stable. Holdout: U1 C02/C05 use the U3 holdout proxy (Dec 28–29, 885 band legs, 2 dates); B04/B05/D01/D02/D04 have no holdout field (INCONCLUSIVE); F01 has no U2 holdout cal_p (n=0 → INCONCLUSIVE). Sport is NCAAB in every row.')
A('')
qrows = pd.DataFrame([acct_row(r) for _, r in led[led['disc_qualified']].iterrows()])
A(qrows.to_markdown(index=False))
A('')
A('**Verdict counts (all 46 filters): CONFIRMED 2 (both AVOID) · NOT CONFIRMED 38 · INCONCLUSIVE 6 · positive-edge CONFIRMED 0.**')
A('')
A('## Contrasts (7 new: 5 discovery + 2 holdout-only; all NEW designs)')
A('')
cl_rows = pd.DataFrame({
    'ID': cl['contrast_id'],
    'Universe': cl['universe'],
    'Contrast': cl['contrast'],
    'Matched games': cl['games'],
    'Diff': [pp(x) for x in cl['diff']],
    'p_game': [f"{x:.3f}" if pd.notna(x) else '' for x in cl['p_game']],
    'p_date': [f"{x:.3f}" if pd.notna(x) else '' for x in cl['p_date']],
    'p_cons': [f"{x:.3f}" if pd.notna(x) else '' for x in cl['p_cons']],
    'a mean': [pp(x) for x in cl['a_mean']],
    'b mean': [pp(x) for x in cl['b_mean']],
})
A(cl_rows.to_markdown(index=False))
A('')
A('**Read:** (1) Side NO vs YES is **not** a stable within-game effect: U1 Total +0.52pp (p=0.64), U1 ML +0.39pp (p=0.001, NO better), U1 Spread×line −0.39pp (23 games, p=0.90), U3 discovery +0.29pp (p=0.78) → U3 multi-date holdout −3.11pp (p=0.41). This red-teams R1\'s open spread-side-NO lead; do not carry it as a rule. (2) Spread minus Total within game: U3 discovery +1.04pp (p=0.69) → holdout −1.59pp (p=0.66), consistent with R1\'s finding of no robust market-level mispricing once matched within game.')
A('')
A('## Method, guardrails, and limitations')
A('')
A('- **Read-only derived inputs only:** `inputs/kalshi_legs_85_95.csv.gz` (U1), `inputs/real_distinct_legs.parquet` (U2), `research/gb200_zero_miss/ncaab/oos_priced_legs.parquet` + `holdout_priced_legs.parquet` (U3), `inputs/fs_parlay_legs.parquet` (FS). No SQLite/DB files opened; no `.db*` touched; no recorders, live processes, port 8787, or trading APIs; no bets/orders; no git commit/push.')
A('- **Sport scope:** `sport=="NCAAB"` (U1/FS) and `sport=="cbb"` (U2); U3 is the NCAAB model-priced extract. No other sport outcomes are pooled.')
A('- **Holdout discipline:** the discovery script loads only pre-holdout rows and asserts all dates < 2026-12-28. Rules were frozen in `frozen_rules.json` (SHA-256 `' + disc['frozen_sha256'] + '`, `frozen_rules.sha256`). The holdout script verifies the hash, then loads U2 `is_holdout==1` (214 legs) and U3 holdout (885 band legs, Dec 28–29) and scores once. No rule was added, removed, or tuned after holdout scoring.')
A('- **Features:** U1 alt-line ladder OLS residual; game max ML ask (heavy-favorite proxy); exact clock flags; U3 kind×line×side/home-away cells; U2 model/calibration gap; FS early-line flag, middle min_games/continuity bins. U1→U3 proxy masks use kind/side/line/ask/game-ML-max computed on the U3 holdout frame.')
A('- **Statistics:** B=2,000 nonparametric cluster bootstrap by game and by date (two-sided p with +1 smoothing, conservative p_cons = max); BH q=0.10 across the 46 filters (discovery gate) and global BH across 59 discovery tests; Bonferroni 0.05/46. Folds: U1 4 chronological row-balanced date folds; U2/U3 3 date folds; FS 2 season folds (valid fold n≥10; U1 needs ≥3 valid and same-sign ≥max(3, valid−1); U2/U3/FS need all valid same-sign, ≥2 valid).')
A('- **Verdict rule (fixed before holdout):** disc n<20 → INCONCLUSIVE; not discovery-qualified → NOT CONFIRMED; qualified but no holdout field / holdout n<20 → INCONCLUSIVE; qualified + holdout n≥20 same sign → CONFIRMED (AVOID if negative edge); opposite sign → NOT CONFIRMED. FS is supporting only and never CONFIRMED.')
A('- **No synthetic-ask ROI claim:** FS NCAAB is 100% `book_game_contract` with `fair < ask` (0 synthetic `translated_main_fair` rows), used only as a supporting vig/calibration check. No maker-priced ROI/EDGE claim; FBQ-400 maker fill simulator not triggered.')
A('- **Holdout caveat:** U3 holdout is **2 dates (Dec 28–29), 885 band legs**, and U2 holdout is **1 date (Dec 29), 214 legs** — short of the multi-date F3 coverage gate (15+ dates, 23k+ legs). U1 confirmed rules are scored via the U3 holdout proxy, not the full U1 quote universe. Treat C02/C05 as **sign-replicated AVOID warnings**, not certified positive edges; recheck as more Dec-30+ slates with bid/ask/width fields arrive.')
A('- **Data gaps:** no NCAAB player-prop legs in extracts (obscure props untestable — data gap, not a negative finding); U1/U2/U3 have no conference/team-tier labels (small-conference proxy is not directly testable; FS `f_is_conf` is the only conference flag and is supporting-only); U1 has no bid/ask in holdout proxy; U2 holdout has no `model_p`/`cal_p`/`live=True`; U3 holdout has 2 dates and no `min_games`; the alt-line ladder residual is computed only inside the 85–95c extract (truncated sibling set).')
A('- **Bottom line for the 80–95% ladder:** NCAAB 85–95% quotes stay calibrated at mid; the replicated holdout-consistent findings remain **ask-cost AVOID warnings** (extreme spread lines ≥25, spread in games without a ≥0.90 ML favorite, and R1 round-grid/wide-quote asks). No positive-edge NCAAB sub-market rule is CONFIRMED in this pass. For per-leg 80–95% accuracy, prefer tight/ML quotes and check the mid, not the ask; the side-NO lead does not replicate cleanly and should not be used as a rule.')
A('')
A('## Artifacts')
A('')
A('- `research/freebuff_runs/00_FBQ-GB200-022-R2_work/ncaab_022r2_defs.py` — loaders, new features, masks, 46 variant definitions.')
A('- `ncaab_022r2_discovery.py` — discovery scan, cluster bootstrap, folds, BH/Bonferroni, contrasts, red-team diagnostics, freeze.')
A('- `ncaab_022r2_holdout.py` — SHA-256 check + single frozen holdout scoring pass + holdout contrasts.')
A('- `frozen_rules.json` + `frozen_rules.sha256`, `frozen_variants.csv`; `discovery_filters_ledger.csv`, `discovery_contrasts_ledger.csv`, `redteam_diagnostics.csv`, `final_ledger.csv`, `final_contrasts_ledger.csv`; `discovery_summary.json`, `holdout_summary.json`; `discovery_stdout.txt`, `holdout_stdout.txt`; `build_report.py`.')
A('- Disk hygiene: no `*_preds.csv` / prediction parquet dumps were created; only compact ledgers/JSON/markdown/scripts remain. Shared input parquets were not modified or deleted.')
A('')
A('## Appendix — all 46 new filter variants (Sport = NCAAB)')
A('')
allrows = pd.DataFrame([acct_row(r) for _, r in led.iterrows()])
A(allrows.to_markdown(index=False))
A('')
A('**Variant count: 46 filter variants + 7 contrasts + 8 red-team diagnostics = 61 formal tests (all NEW; lane F_submarkets cumulative = 111 prior + 89 R1 + 61 R2 = 261 formal tests). CONFIRMED 2 (both AVOID / negative-edge ask-cost warnings) · NOT CONFIRMED 38 · INCONCLUSIVE 6 · positive-edge CONFIRMED 0.**')
A('')

TARGET.write_text('\n'.join(lines))
print('wrote', TARGET, len('\n'.join(lines)), 'chars')
