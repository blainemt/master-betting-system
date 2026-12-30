#!/usr/bin/env python3
import json, os, csv, pandas as pd
OUT = os.path.dirname(os.path.abspath(__file__))
REPORT = '/workspace/master-betting/research/gb200_zero_miss/lane_reports/GB200-013.md'

disc = pd.read_csv(f'{OUT}/discovery_variant_ledger.csv')
frozen = json.load(open(f'{OUT}/frozen_rules.json'))
hold = json.load(open(f'{OUT}/holdout_eval.json'))
price = pd.read_csv(f'{OUT}/live_price_comparison.csv')
pbp = pd.read_csv(f'{OUT}/pbp_support_ledger.csv')
dmeta = json.load(open(f'{OUT}/discovery_summary.json'))
tickets = json.load(open(f'{OUT}/live_ticket_ml_quotes.json'))

# price lookup le600
price_600 = {r['rule_id']: r for _, r in price[price['age_window']=='le600'].iterrows()}
hres = {r['id']: r for r in hold['results']}

rule_order = ['R1_P3_m3_all','R6_P3_m4_all','R7_P3_m3eq_all','R2_P3_m2_t300','R3_P3_m2_t600',
              'R4_P3_m1_t60','R5_P3_m1_t120','R8_P3_m2_all','R9_P2_m4_all','R10_P2_m3_all','POLICY_foldstable97']

def fmt_rule(rid):
    if rid == 'POLICY_foldstable97':
        h = hres[rid]['holdout']
        return ('union R1,R2,R3,R4,R6,R7', '— (not a single cell)', '—', '—', f"{h['n']} / {h['games']}g / {h['hit']:.4f} / n/a", 'NOT CONFIRMED')
    f = next(x for x in frozen['rules'] if x['id'] == rid)
    h = hres[rid]['holdout']
    pr = price_600.get(rid)
    pstr = f"ask {pr['mean_spread_minus1p5_ask']:.4f} (n={int(pr['n_snap'])}, {int(pr['n_games'])}g)" if pr is not None else 'n/a'
    fs = 'yes' if f['discovery']['fold_stable'] else 'no'
    dstr = f"{f['discovery']['n_snap']} / {f['discovery']['n_games']}g / {f['discovery']['hit']:.4f}"
    hstr = f"{h['n']} / {h['games']}g / {h['hit']:.4f} / n/a" if h['n'] else '0 / 0g / — / n/a'
    return (f['label'], dstr, pstr, fs, hstr, hres[rid]['verdict'])

lines = []
lines.append('# GB200-013 — NHL E_live_state: live score-margin / time / period states at 97%+ win rate\n')
lines.append('**Lane:** E_live_state (NHL only) · **Date:** 2026-12-29/30 · **Research only — no bets, no orders, no DB writes.**\n')

lines.append('## Summary\n')
lines.append(f"- **Universe:** real live game-state snapshots, NHL only, from `inputs/live_states_preholdout.jsonl`. **Discovery** (ET slate dates 2026-12-09..2026-12-27): **{dmeta['universe']['dedup_state_rows']:,} distinct state rows, {dmeta['universe']['events']} games, {dmeta['universe']['dates']} dates** (16 dates; 15,726 raw in-play rows deduped to 10,045). **Holdout** (ET slate dates 2026-12-28 and 2026-12-29, read once after rules were frozen): **{hold['holdout_dedup_rows']:,} distinct state rows, {hold['holdout_events_finals']} games, 2 dates** (3,263 raw in-play rows).")
lines.append(f"- **Variant count:** **{dmeta['variant_count']} discovery variants** in one grid (P3/P2/OT x margin threshold/exact x time bin). **{dmeta['pass97_count']}** cells hit >= 97%. **BH q=0.10: {dmeta['bh_pass_count']} pass**; **Bonferroni: {dmeta['bonf_pass_count']} pass** (`P3 lead>=2 <=10 min`, `P3 lead>=1 <=1 min`). **10 frozen rules + 1 combined policy** were written to `frozen_rules.json` before the holdout was read and scored once. Supporting **4-season PBP scan** (3 full seasons + 2026-27 YTD) evaluated the same 121 cells over 4,395 games (1,312 + 1,312 + 1,312 + 459 games by season). Supporting **live-price join** produced 20 matched rule x freshness rows (10 rules x 2 windows).")
lines.append("- **No state is 100% in history.** The multi-season PBP base rate is 99.0-99.7% for the best states, not 100%. Small all-win live cells are noisy and overfit-prone.")
lines.append("- **CONFIRMED (replicates discovery folds + 4-season PBP >=97% + holdout >=97%):** `P3 lead>=3 any time` (discovery 100% n=816/40g, PBP 99.55% 1,839g, holdout 100% n=181/9g), `P3 lead>=4 any time` (100% n=310/17g, PBP 99.71% 797g, holdout 100% n=81/4g), `P3 lead exactly 3 any time` (100% n=506/37g, PBP 99.40% 1,507g, holdout 100% n=100/7g). **Caveat:** holdout has only 4-9 games per rule; the three rules do **not** individually pass discovery BH/Bonferroni because all-win cells have weak exact p-values; confidence comes mainly from the 4-season PBP base rate.")
lines.append("- **NOT CONFIRMED:** `P3 lead>=2 <=5 min` (holdout 96.69%, 15 games), `P3 lead>=2 <=10 min` (94.23%), `P3 lead>=1 <=1 min` (93.02%), `P3 lead>=1 <=2 min` (93.67%), `P3 lead>=2 any time` (92.87%), `P2 lead>=3 any time` (90.91%; PBP only 95.75%), and the combined policy (94.79%). **All holdout misses come from one game:** NSH @ TB on 2026-12-29 (TB led 4-2 with 9:54 left in P3, NSH tied in regulation, NSH won in shootout 5-4). This is why snapshot-level hit rates overstate certainty and why game-cluster scoring matters.")
lines.append("- **INCONCLUSIVE:** `P2 lead>=4 any time` (discovery only 4 games; PBP 99.00% 426g; holdout 100% n=76/3g; discovery fold stability fails due to 1-2 games per fold).")
lines.append("- **Bottom line for the NHL ladder:** the only states defensible as 97%+ are **3+ goal leads in P3** (at any point in P3) and the 4+ goal / exact-3 subsets. A 1-goal or 2-goal lead in P3 is **not** a zero-miss state: it can be blown (holdout NSH@TB; PBP P3 2+ lead all P3 = 98.33%, P3 1+ lead final 2 min = 98.20%). Do not treat late 1-2 goal leads as 97%+ locks.\n")

lines.append('## Frozen-rule results\n')
lines.append('| Sport | Rule | Discovery n / games / hit | Discovery live price (leading -1.5 spread ask, win by 2+, age<=600s) | Fold stable | Holdout n / games / hit / price | PBP support (hit, games) | Verdict |')
lines.append('|---|---|---|---|---|---|---|---|')
for rid in rule_order:
    f = next((x for x in frozen['rules'] if x['id']==rid), None)
    label, dstr, pstr, fs, hstr, verdict = fmt_rule(rid)
    if f is not None:
        pb = f['pbp_support']
        pbstr = f"{pb['hit']:.4f} ({pb['n_games']}g)" if pb.get('n_games') else '—'
    else:
        pbstr = 'min component 0.9903'
    lines.append(f"| NHL | {label} | {dstr} | {pstr} | {fs} | {hstr} | {pbstr} | **{verdict}** |")

lines.append('\n**Price column notes:** live ladder data (`research/live_game/capture/joined_ladder/`) has only **SPREAD and TOTAL** rungs, no live moneyline (`KXNHLGAME`), and only for ET dates 2026-12-09..2026-12-13. The price shown is the leading team\'s **-1.5 spread yes-ask** (pays if the leading side wins by 2+), matched to the nearest rung, age<=600s; it is a **proxy/lower bound**, not the moneyline ask. Holdout (Dec 28-29) has no joined live ladder, so holdout price is n/a.')
lines.append('Fold stability rule: >=2 valid folds (>=5 games) and all valid folds hit >= 97%. Folds: F1 Dec 9-12 (31 games, 3,929 rows), F2 Dec 13-18 (28 games, 2,266 rows), F3 Dec 19-27 (38 games, 3,850 rows). Holdout dates were not used to select or tune any rule.\n')

lines.append('## Live price comparison\n')
lines.append('### A) Matched Dec 9-13 spread ladders (win-by-2+ proxy)')
lines.append('| Rule | Age<=600s n / games | Mean -1.5 ask | Observed win by 2+ | Observed win outright | Edge (win by 2+ − ask) | z (game-cluster) |')
lines.append('|---|---|---|---|---|---|---|')
for _, r in price[price['age_window']=='le600'].iterrows():
    lines.append(f"| {r['label']} | {int(r['n_snap'])} / {int(r['n_games'])}g | {r['mean_spread_minus1p5_ask']:.4f} | {r['observed_win_by2_rate']:.4f} | {r['observed_win_outright_rate']:.4f} | {r['edge_winby2_minus_ask']:+.4f} | {r['z_edge']} |")
lines.append('\nThe leading-side -1.5 ask is for a **2+ goal win**, so it must be compared with the win-by-2+ rate, not the outright win rate. For 1-goal leads, win-by-2+ is much lower than the ask (negative edge), while the outright win rate is the relevant 97% question. Positive win-by-2+ edges for 3+ goal leads are small (n=5-9 games, uncorrected across 20 price rows) and are not a certified edge. No live moneyline (ML) ask series exists in the derived joined ladder files; coverage is 5 dates, far below the 15-date F3 gate, so no live-price EDGE claim is made.\n')
lines.append('### B) Live KXNHLGAME ticket asks with recorded live state (Dec 8, 4 rows / 2 states)')
lines.append('| Date | Ticker | Side | Ask | Live state | Result |')
lines.append('|---|---|---|---|---|---|')
for t in tickets:
    lines.append(f"| {t['date']} | {t['ticker']} | {t['side']} | {t['ask']:.2f} | {t['live_state_reason']} | {t['result']} |")
lines.append('\nThese 4 rows are the only live NHL moneyline asks with a recorded live state in the derived inputs. All 4 hit; asks were 0.93-0.96 for 2-3 goal leads in P2/P3, versus 98.3-99.6% historical win rates for those states. Sample is 2 games on 1 date (Dec 8), so this is a forward-test hypothesis only, not an edge claim. Live legs in `real_distinct_legs.parquet` = 134 NHL rows, but only 25 rows in `real_legs_preholdout.jsonl` carry `live_state_reason` (Dec 8); 188 NHL rows are `placed_in_game=true`, of which 163 have no state text.\n')

lines.append('## Supporting 4-season PBP base rates (independent of live capture)\n')
lines.append('| State | Snapshots | Games | Hit | By season (2023-24 / 2024-25 / 2025-26 / 2026-27) |')
lines.append('|---|---|---|---|---|')
for nm in ['P3|margin>=3|t[0,1200]','P3|margin>=4|t[0,1200]','P3|margin==3|t[0,1200]','P3|margin>=2|t[0,300]','P3|margin>=2|t[0,600]','P3|margin>=1|t[0,60]','P3|margin>=1|t[0,120]','P3|margin>=2|t[0,1200]','P2|margin>=4|t[1200,2400]','P2|margin>=3|t[1200,2400]']:
    r = pbp[pbp['name']==nm].iloc[0]
    ss = json.loads(r['season_stats'])
    sstr = ' / '.join(f"{v['hit']:.4f}({v['games']}g)" for k,v in sorted(ss.items()))
    lines.append(f"| {nm.replace('|', ' ')} | {int(r['n_snap']):,} | {int(r['n_games']):,} | {r['hit']:.4f} | {sstr} |")
lines.append('\nPBP = `research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`, regular season games only (4,395), state sampled every 30s in P2/P3 plus OT goal states. This supports the base rate but is not Kalshi execution evidence.\n')

lines.append('## Method and guardrails\n')
lines.append('- Sport: NHL only (`league=="nhl"`), never pooled. ET slate date derived from `start_utc`/`date` (America/New_York), not UTC `[:10]`.')
lines.append('- Discovery rows: `status=="in"`, period present, leading side defined (`margin_home != 0`), final winner from the trailing `is_final` row of the same event (all 97 discovery events and all 18 holdout events have finals). Exact duplicate (event, period, sec_remaining, score) snapshots removed.')
lines.append('- Outcome: `y = 1` if leading side is the final winner. Ties excluded. `sec_remaining` is total regulation/OT seconds left (P3 0-1200, P2 1200-2400, OT 0-300).')
lines.append('- Test: mean hit vs 0.97, one-sided; cluster-robust SE by game (`event_id`); conservative p uses `0.97^games` for all-win cells. BH q=0.10 and Bonferroni 0.05/121 across all 121 variants. Game-cluster SE, not snapshot count, is the unit of inference.')
lines.append('- Holdout: `frozen_rules.json` was written from discovery only; `holdout_eval.py` read Dec 28-29 capture once. No holdout rows were used to choose rules, thresholds, or verdicts.')
lines.append('- Live prices: only derived `joined_ladder` files (SPREAD/TOTAL, Dec 9-13) and `real_legs_preholdout.jsonl` live_state_reason rows (25 NHL rows, Dec 8). No `.db` file opened; no live process, recorder, model, or trading API touched.')
lines.append('- **Limits:** (1) Discovery has only 97 games over 16 dates and holdout has 18 games over 2 dates; game-level clusters are small. (2) Live ladder has no moneyline rung, so the 97%+ outright question is compared with a win-by-2+ spread proxy; the 4 Dec-8 ML asks are directional only. (3) Snapshot weighting gives more rows to games with tight clocks; game-cluster SE and per-game counts mitigate this. (4) PBP is 3 prior seasons + 2026-27 through Dec 3 (459 games), not the Dec live sample. (5) Small all-win cells are overfit-prone and are not individually BH-significant except R3/R4, which fail holdout.\n')

lines.append('## Evidence / files\n')
lines.append('Work directory: `research/freebuff_runs/gb200_013_nhl_live_state_work/`')
lines.append('| File | Content |')
lines.append('|---|---|')
lines.append('| `discover.py`, `discovery_variant_ledger.csv`, `discovery_summary.json` | 121-variant discovery scan, folds, BH/Bonferroni, live spread-price proxy join |')
lines.append('| `pbp_scan.py`, `pbp_support_ledger.csv`, `pbp_support_summary.json`, `pbp_scan.out` | Supporting 4-season PBP base-rate scan over the same 121-cell grid |')
lines.append('| `freeze_rules.py`, `frozen_rules.json` | 10 frozen rules + combined policy, selected from discovery only |')
lines.append('| `holdout_eval.py`, `holdout_eval.json` | Single holdout scoring pass on Dec 28-29 live states |')
lines.append('| `price_compare.py`, `live_price_comparison.csv`, `live_ticket_ml_quotes.json` | Live spread ladder comparison and live ML ticket quotes |')
lines.append('| `write_report.py` | Builds this report |')
lines.append('\nInputs read (read-only): `inputs/live_states_preholdout.jsonl`, `inputs/real_legs_preholdout.jsonl` (NHL live rows only), `research/live_game/capture/2026-12-28.jsonl`, `2026-12-29.jsonl` (NHL only), `research/live_game/capture/joined_ladder/2026-12-09..13` and `batches_2026-12-09..13`, `research/nightly_deep_2026-12-04/nhl_pbp_cache/*.json.gz`. No `.db` file opened. No existing report overwritten.\n')

lines.append('## Recommended next steps\n')
lines.append('1. Use only `P3 lead>=3` (and subsets lead>=4 / exactly 3) as the 97%+ live-state anchors; treat 1-2 goal P3 leads as high-probability but not zero-miss (PBP 98.2-99.1%, holdout blow-up observed).')
lines.append('2. Forward-test live `KXNHLGAME` asks at these states; the 4 Dec-8 quotes (0.93-0.96 for 98-99.6% states) hint at possible live ML value, but require a real multi-date ML quote log and fee/spread accounting before any claim.')
lines.append('3. Re-score on more holdout games and more live-ladder dates (>=15 dates) before promoting any live-price edge.')
lines.append('4. Keep the single-game NSH @ TB collapse as a standing reminder: a 2-goal P3 lead can be lost; cluster by game and report game-level hit rates.\n')

text = '\n'.join(lines)
with open(f'{OUT}/GB200-013.md', 'w') as f:
    f.write(text)
with open(REPORT, 'w') as f:
    f.write(text)
print('wrote', REPORT, len(text), 'chars')
