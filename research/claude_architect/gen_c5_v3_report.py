import json
from pathlib import Path
d = json.loads(Path('/workspace/master-betting/research/claude_architect/c5_v3_discovery/agent37_out/000/output/c5_v3_discovery_results.json').read_text())
t60, t15, t120 = d['T60'], d['T15'], d['T120']
def fmt(v, plus=False):
    if v is None or (isinstance(v, float) and v != v): return '—'
    return f'{v:+.2f}' if plus else f'{v:.2f}'
lines = []
lines.append('\n\n---\n')
lines.append('## C5-mid + C1-min v3 Discovery Results (Agent37 Tier 2, Dec 26 2026 PT — strictly `<= 2026-12-26`)\n')
lines.append('**VERDICT: 0 of 100 clearing cell-sides survive Empirical Bayes shrinkage (`shrunk_pnl_pp > 0`). Per frozen v3 rules, C5 is KILLED on the logged series at T-60.** No cell is chosen to advance to the final set. **All numbers below are discovery-only (19 PT dates, Dec 3–26; zero Dec 27+ outcomes read).**\n')
lines.append('- **Run:** Agent37 Tier 2 batch `5d0a0baa6a484f78b836d6520266db2b` (20.3s compute, $0.00022, instance deleted/verified). Timestamp: `2026-12-27T05:14Z` (`2026-12-26 21:14 PT`).')
lines.append('- **Ledger:** **1 entry**, **132 cell-sides searched**; prior tries in `experiment_log.jsonl` (9,621 total): `FBQ-033` (68 log / 34 report), `FBQ-034` (189 log / 101 report), `FBQ-004` (24), `FBQ-040` (70).')
lines.append('- **Overall T-60 (`57,398` scored markets / `890` games / `19` PT dates; `0` voids/cancellations; `281` scalar settlements scored at `settlement_value_dollars`; `460` active late Dec 26 excluded):**')
lines.append(f'  - YES midpoint error: **`{fmt(t60["overall"]["yes_mid_err_pp"], True)} pp`** (max cluster SE `{fmt(t60["overall"]["yes_mid_err_se"])}`, `t = {fmt(t60["overall"]["yes_mid_err_t"], True)}`)')
lines.append(f'  - YES net profit after ask+fee: **`{fmt(t60["overall"]["yes_pnl_pp"], True)} pp`** (SE `{fmt(t60["overall"]["yes_pnl_se"])}`, `t = {fmt(t60["overall"]["yes_pnl_t"], True)}`)')
lines.append(f'  - NO net profit after ask+fee: **`{fmt(t60["overall"]["no_pnl_pp"], True)} pp`** (SE `{fmt(t60["overall"]["no_pnl_se"])}`, `t = {fmt(t60["overall"]["no_pnl_t"], True)}`)')
lines.append(f'  - Hierarchical shrinkage (EB): **`tau² = {t60["eb_info"]["cell_sides_pnl"]["tau2_pp2"]} pp²`** (`tau = 0.000 pp`) across 100 clearing cell-sides (also `tau² = 0.0` on 56 cells mid-err & PnL) — all cell spread is consistent with sampling noise around the additive cost curve.')
lines.append('- **C1-min (pooled `logit(p) = a + b*logit(mid)`, YES-only, leave-whole-date-out CV, 19 dates):**')
cw, cu = t60['c1_min']['unit_weighted'], t60['c1_min']['unweighted']
lines.append(f'  - Unit-weighted: raw `mid` log-loss **`{cw["raw_mid_logloss"]}`** vs CV **`{cw["c1_cv_logloss"]}`** (`Δ = {cw["delta_logloss_c1_minus_mid"]:+.6f}`), Brier `{cw["raw_mid_brier"]}`→`{cw["c1_cv_brier"]}`, fit `a={cw["full_fit_a"]}, b={cw["full_fit_b"]}`.')
lines.append(f'  - Unweighted: raw `mid` log-loss **`{cu["raw_mid_logloss"]}`** vs CV **`{cu["c1_cv_logloss"]}`** (`Δ = {cu["delta_logloss_c1_minus_mid"]:+.6f}`, **worse**), Brier `{cu["raw_mid_brier"]}`→`{cu["c1_cv_brier"]}`, fit `a={cu["full_fit_a"]}, b={cu["full_fit_b"]}`.')
lines.append('- **Dropped markets & scalar settlements by series:**')
lines.append('  - T-60: `binary=57,117`, `scalar=281` (`KXNBAREB:68, KXNBA3PT:60, KXNBAAST:53, KXNBAPTS:53, KXNHLPTS:47`), `unsettled_active=460`, `void_cancelled=0`.')
lines.append('  - T-15: `binary=44,879`, `scalar=113` (`KXNBA3PT:30, KXNBAPTS:27, KXNBAREB:24, KXNBAAST:22, KXNHLPTS:10`), `unsettled_active=463`.')
lines.append('  - T-120: `binary=55,012`, `scalar=431` (`KXNBA3PT:106, KXNBAREB:104, KXNBAPTS:92, KXNBAAST:84, KXNHLPTS:45`), `unsettled_active=456`.')
lines.append('- **Diagnostic observation (NOT selectable, discovery noise/structure):** `NCAAB spread` YES `50-70` (`mid_err=+4.73 pp, t=+2.23, pnl=+2.26 pp, t=+1.07, shrunk=-1.97 pp`) and `70-90` (`mid_err=+4.69 pp, t=+2.08, pnl=+2.52 pp, t=+1.12, shrunk=-1.33 pp`) drove the largest raw midpoint gap (mirroring `-4.7 pp` on NO `30-50`/`10-30`), and T-15 showed `NCAAB ML 90+` YES/NO `+2.39/+2.34 pp` (`t≈2.7`, `shrunk=+0.01 pp`). Mild favorite-longshot slope (`b≈1.03`), still ≤0 after EB shrinkage/fees (and NCAAB cannot enter Kalshi parlays).\n')
lines.append('### Top 5 raw cell-sides (T-60, clearing `>=60g/12d` — ALL shrink negative)')
lines.append('| Sport | Type | Band | Side | g | d | Mid err (pp) | Ask+fee PnL (pp) | SE | t | Shrunk (pp) |')
lines.append('| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
for x in t60['top_raw_cell_sides'][:5]:
    lines.append(f"| {x['sport']} | {x['type']} | {x['band']} | {x['side'].upper()} | {x['games']} | {x['dates']} | {fmt(x['mid_err_pp'],True)} | {fmt(x['pnl_pp'],True)} | {fmt(x['pnl_se'])} | {fmt(x['pnl_t'],True)} | {fmt(x['shrunk_pnl_pp'],True)} |")
lines.append('\n### Sensitivity (reported only — NEVER used to choose cells)')
lines.append('| Window | Scored m/g/d | YES mid err (pp, t) | YES PnL (pp, t) | NO PnL (pp, t) | C1-min ΔLL (w / unw) | tau² | Shrunk>0 |')
lines.append('| --- | --- | --- | --- | --- | --- | ---: | ---: |')
for lbl, w in [('T-15 [5,25]', t15), ('T-60 [45,75] (primary)', t60), ('T-120 [105,135]', t120)]:
    lines.append(f"| {lbl} | {w['scored_tickers']:,}/{w['scored_games']}/{w['scored_dates']} | {fmt(w['overall']['yes_mid_err_pp'],True)} ({fmt(w['overall']['yes_mid_err_t'],True)}) | {fmt(w['overall']['yes_pnl_pp'],True)} ({fmt(w['overall']['yes_pnl_t'],True)}) | {fmt(w['overall']['no_pnl_pp'],True)} ({fmt(w['overall']['no_pnl_t'],True)}) | {w['c1_min']['unit_weighted']['delta_logloss_c1_minus_mid']:+.6f} / {w['c1_min']['unweighted']['delta_logloss_c1_minus_mid']:+.6f} | {w['eb_info']['cell_sides_pnl']['tau2_pp2']} | {len(w['top_shrunk_positive_cell_sides'])} |")
lines.append('\n### All 66 cells — T-60 discovery (including small cells)')
lines.append('| Sport | Type | Band | g | d | 60g/12d? | Mid err | YES PnL (t) | NO PnL (t) | Shrunk all |')
lines.append('| --- | --- | --- | ---: | ---: | --- | ---: | ---: | ---: | ---: |')
for c in t60['cells_66']:
    yp = f"{fmt(c['yes_pnl_pp'],True)} ({fmt(c['yes_pnl_t'],True)})" if c['yes_pnl_pp'] is not None else '—'
    np_ = f"{fmt(c['no_pnl_pp'],True)} ({fmt(c['no_pnl_t'],True)})" if c['no_pnl_pp'] is not None else '—'
    lines.append(f"| {c['sport']} | {c['type']} | {c['band']} | {c['games']} | {c['dates']} | {'Y' if c['clears_60g_12d'] else 'small'} | {fmt(c['mid_err_pp'],True)} | {yp} | {np_} | {fmt(c['shrunk_pnl_all_pp'],True)} |")
lines.append('\n### Caveats & scope limits')
lines.append('- **Logged series only:** misses `KXNBATEAMTOTAL`, NBA PRA, `KXNBAREBPROT`, `KXNBA3PTPROT`, `KXNHLAST`, `KXNHLANYGOAL`, NHL SOG, NFL props, MLB.')
lines.append('- **3-date full-listing dropped-event audit:** still owed before choosing any cell (moot for selection since 0 cells qualify, still open for audit completeness).')
lines.append('- **Pooled NBA props:** pts/reb/ast/3pt pooled; stat splits exploratory only.')
lines.append('- **G3 (Pinnacle)** stays separate (waiting on matched Pinnacle counts); **G1/G2** on hold.')
md = '\n'.join(lines)
Path('/workspace/master-betting/research/claude_architect/c5_v3_discovery/C5_V3_DISCOVERY_REPORT.md').write_text(md)
print('LEN:', len(md))