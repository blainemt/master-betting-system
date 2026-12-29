#!/usr/bin/env python3
"""Render the FBQ-865 report markdown from fbq865_results.json."""
import json
from pathlib import Path

ROOT = Path('/workspace/master-betting')
WORK = ROOT / 'research/freebuff_runs/fbq865_work'
OUT = ROOT / 'research/freebuff_runs/fbqx865_maker_at_mid_fill_rate_report.md'

d = json.load(open(WORK / 'fbq865_results.json'))
cal = d['calibration']
t60 = d['t60_path']
shadow = d['shadow_sim']
ledger = cal + t60 + shadow


def f(x, dg=4, pct=False, sign=False):
    if x is None:
        return '—'
    try:
        x = float(x)
    except Exception:
        return str(x)
    if x != x:
        return '—'
    if pct:
        x = x * 100.0
    s = f'{x:+.{dg}f}' if sign else f'{x:.{dg}f}'
    return s


def pp(x, dg=2, sign=True):
    if x is None:
        return '—'
    try:
        x = float(x)
    except Exception:
        return str(x)
    if x != x:
        return '—'
    return f'{x*100:+.{dg}f}' if sign else f'{x*100:.{dg}f}'


def se(x, dg=2):
    if x is None:
        return '—'
    try:
        x = float(x)
    except Exception:
        return str(x)
    if x != x:
        return '—'
    return f'{x*100:.{dg}f}'


def find(rows, **kw):
    out = []
    for r in rows:
        ok = True
        for k, v in kw.items():
            if k == 'variant_startswith':
                ok = ok and str(r.get('variant', '')).startswith(v)
            elif k == 'variant_contains':
                ok = ok and (v in str(r.get('variant', '')))
            elif k == 'variant_exact':
                ok = ok and r.get('variant') == v
            else:
                ok = ok and r.get(k) == v
        if ok:
            out.append(r)
    return out


def one(rows, **kw):
    x = find(rows, **kw)
    return x[0] if x else None


L = []
A = L.append

A('**These dates have all been used in earlier research: the results below can only KILL an idea or NOMINATE it for a forward paper test on new games. Nothing here is a promotion.**')
A('')
A('# FBQ-865: Resting limit at the mid on 85–95c Kalshi legs — fill rate and adverse selection')
A('')
A('**VERDICT: KILL.** A resting limit at the mid on 85–95c legs does not have a positive, fee-adjusted out-of-sample edge. Fills are not strongly adversely selected, but the mid entry itself is worth roughly zero before fill risk, and the fill rate is low. No cell or train-selected rule passes the pre-declared bar.')
A('')
A('Written December 27, 2026 (Pacific). Research only: no bets, no orders, no network, no protected databases, no live code or model edits. All new files are inside `research/freebuff_runs/`.')
A('')
A('## 1. Executive summary')
A('')
A('1. **The mid is not cheap.** On all 50,022 legs, outcomes match the raw mid: `hit - mid = +0.08pp` (date-cluster `t = 0.36`), which matches the Dec 27 finding. The ask overpays by **1.69c** on average (`85–89c`: 1.48c; `90–95c`: 1.83c). By split, `hit - mid` is `+0.93pp` train (`t 1.17`), `-0.07pp` test (`t -0.23`), `+0.21pp` holdout (`t 0.53`). No split has a significant positive mid gap. Mid-entry ROI with the maker fee stress is `+0.85%` train, `-0.28%` test, `+0.04%` holdout.')
A('2. **Mid limits fill only about 1 in 10 times on the T-60 path.** On the holdout T-60 snapshot path (14,295 legs with T-60 ask in 85–95c and at least one later pre-tip snapshot), the ask later quotes at or below the T-60 mid for **10.45%** of legs (1,494 fills; SE 0.45pp; date cluster). By sport: NBA 10.34%, NCAAB 11.75%, NHL 5.76%, NFL 12.56%. By band: 85–89c 10.02%, 90–95c 10.76%. The snapshot path is on a ~30-minute grid, so true continuous fills are higher; the mandated `shadow_sim` cache (finer quote path, entry median T-21) gives an 85–95c mid-limit fill rate of **25.93%** (95% game-bootstrap CI 23.6–28.5%; date CI 22.3–30.2%), with join-bid 9.49% and bid+1c 24.41%.')
A('3. **Fills are mildly worse, not catastrophically worse.** T-60 mid fills hit **88.76%** vs **89.41%** for unfilled legs (`-0.66pp`, SE 0.99pp, `t -0.66`; 85–89c `-1.47pp`, `t -0.84`; 90–95c `-0.27pp`, `t -0.23`). In `shadow_sim`, mid fills hit 88.73% vs 89.72% (`-0.99pp`, SE 1.58pp, `t -0.62`; bootstrap CI -4.31pp to +2.41pp by game). The counterargument is directionally true in the 2c-spread midpoint cell (18.37% fill rate, `-2.94pp` hit gap, `t -1.96`), but the overall adverse-selection estimate is small and not significant.')
A('4. **No positive out-of-sample ROI after fees.** T-60 mid fills returned **-0.67%** per fill with the `0.0175*P*(1-P)` maker fee stress (SE 1.08pp, `t -0.62`; `-0.48%` at zero fee), and **-$0.0006 per $1 posted** per posted order. Taker entry at the ask on the same legs returned `-1.63%` (`t -3.59`). `shadow_sim` mid fills returned `+0.25%` with the continuous fee stress (`t 0.16`; `+0.45%` at zero fee), or `-0.67%` under the FBQ-400 ceil-fee sensitivity; the bootstrap ROI CI includes zero and negative values. No cell is positive and significant in both test and holdout.')
A('5. **Train cannot pick a usable rule.** The mechanical train pick (sport x band, n >= 100, highest `hit - mid`) is NCAAF 90–95c (`+3.71pp` train, `t 2.78`; mid ROI `+4.01%`). In test it collapses to `+0.18pp` (`t 0.32`, ROI `+0.03%`), and NCAAF has no holdout rows or Dec snapshot path. Restricted to sports with Dec path data, the train pick is NFL 85–89c (`+2.24pp` train, `t 0.52`): test `+0.96pp` (`t 1.08`), holdout calibration `-0.27pp` (`t -0.09`), and 22 holdout T-60 fills (ROI `+10.3%`, `t 1.91`, n=22). That fails the pre-declared bar (needs same sign and |t| >= 2.0 in both test and holdout, plus positive OOS ROI) and is noise.')
A('6. **Ledger:** 209 variants (70 calibration, 103 T-60 path, 36 shadow-sim cells), all listed in section 12 and in `fbq865_work/fbq865_ledger.csv`. Zero nominated.')
A('')
A('## 2. Inputs and integrity checks')
A('')
A('| Item | Result |')
A('|---|---|')
A(f'| Leg export | `research/daex_cloud/exports/kalshi_legs_85_95_pregame_2025-11-03_2026-12-26.jsonl` |')
A(f'| SHA-256 | `{d["inputs"]["jsonl_sha256"]}` |')
A(f'| Rows | {d["inputs"]["jsonl_rows"]:,} |')
A('| Split counts (date) | train (<= 2026-09-30) 2,929 / 149 dates; test (2026-10-01..2026-11-30) 30,301 / 61 dates; holdout (2026-12-01..2026-12-26) 16,792 / 24 dates |')
A('| Sport counts | NCAAB 17,478; NBA 13,615; NCAAF 10,816; NFL 5,910; NHL 2,203 |')
A('| Holdout sport coverage | NBA 8,958; NCAAB 5,830; NHL 1,501; NFL 503; NCAAF 0 |')
A('| Ask bands | 85–89c 20,425; 90–95c 29,597 (holdout: 6,891 / 9,901) |')
A('| Snapshot path | `research/runpod_gpu/batch19_build/data/kalshi_pregame_snapshots.parquet`: 3,028,906 rows, 523 snapshots, ET dates 2026-12-03..2026-12-26 only |')
A('| Holdout join | 16,414 of 16,792 holdout legs join snapshot ticker+side; 15,226 have a T-60 snapshot in (45,75] nearest 60 and >= 1 later pre-tip snapshot; 14,295 have T-60 ask in 85–95c (85–89: 5,928; 90–95: 8,367) |')
A('| Snapshot path timing | T-60 entry snapshot median `minutes_to_tip = 51.95` (range 46.06–72.78); 14,775 legs have 1 later snapshot, 451 have 2 |')
A('| Shadow-sim cache | `research/freebuff_runs/xres042_work/inputs/shadow_sim.parquet`: 9,989 rows / 10 ET dates (2026-12-08..2026-12-21); 85–95c subset 1,917 (NBA 1,294; NCAAB 500; NHL 123) |')
A('| Outcome check | 3,937 holdout legs compared with `research/forward_tracker/results.jsonl`: 0 mismatches |')
A('| Cutoff guard | 0 JSONL rows with date >= 2026-12-27; snapshot ET max date 2026-12-26 |')
A('| Other checks | 9 of 15,226 T-60 legs have ET date != JSONL date (used JSONL `date` for clusters/split); 16 ticker-sides have >1 `game_start_utc` in the snapshot subset |')
A('| Tool paths | `research/freebuff_runs/maker_fill_simulator.py` and `fbq404_work/shadow_sim.parquet` do not exist on this box; used the available copies `xres042_work/inputs/maker_fill_simulator.py` and `xres042_work/inputs/shadow_sim.parquet` |')
A('')
A('**Critical data limit:** the snapshot path file only covers Dec 3–26, 2026 (holdout). There is no quote path for train or test, so fill rates and fill-conditional hit rates can only be measured on holdout. Train can only choose a mid-vs-ask calibration cell; it cannot choose or validate a fill rule. All path results below are holdout-only and are not a forward paper test.')
A('')
A('## 3. Definitions and method')
A('')
A('- **Mid / mid limit.** Calibration mid = `(bid + ask) / 2`. The executable Kalshi limit at the mid is `L_mid = min(max(floor(mid*100)/100, bid), ask - 0.01)`. Because Kalshi asks are in cents, `ask_later <= mid` is equivalent to `ask_later <= floor(mid)`, so the crossing rule uses `L_mid`. On a 1c spread the mid is not a tradable tick and `L_mid = bid`; on a 2c spread `L_mid = bid + 1c`.')
A('- **T-60 mid / entry.** On the snapshot path, pick the single snapshot with `minutes_to_tip` in (45, 75] nearest 60 (FBQ-400 `TARGET_BINS`). `L_mid` is computed from that snapshot\'s bid/ask. Entry is at that snapshot; future asks are snapshots strictly later (smaller `minutes_to_tip`) and before tip.')
A('- **Fill rule (strict quote crossing).** `fill = 1` if `min(side_ask on later snapshots) <= L + 1e-9`. Variants: `L_mid` (primary), `L_bid` (join bid), `L_1c = min(bid + 1c, ask - 1c)`. This is quote crossing, not trade-through; the 30-minute snapshot grid undercounts continuous fills.')
A('- **Ask bands.** Defined on the quote ask for the 50,022-leg calibration (`85–89c`: `0.85 <= ask < 0.90`; `90–95c`: `0.90 <= ask <= 0.95`). For the T-60 path test, the primary population is defined on **T-60 ask** in the band; a sensitivity uses the export quote ask band (`jsonl_band`, all 15,226 legs).')
A('- **Fees (brief formula).** Taker `0.07 * P * (1-P)`; maker fee stress `0.0175 * P * (1-P)`, where `P` is the fill/entry price. Profit per $1 contract = `hit - P - fee`. The FBQ-400 simulator also reports its default ceil-fee sensitivity (`ceil(rate*P*(1-P)*100)/100` per contract) separately.')
A('- **Standard errors.** Influence-function cluster SE with `G/(G-1)` correction, clustered by game and by date; the larger of the two is reported with the t-stat. For fill vs unfilled differences both groups share the cluster.')
A('- **Splits.** train <= 2026-09-30; test 2026-10-01..2026-11-30; holdout 2026-12-01..2026-12-26. Rules are chosen on train only.')
A('- **Shadow-sim (mandatory FBQ-400 check).** `maker_fill_simulator.standardize_shadow_cache()` on `shadow_sim.parquet`; `future_min_ask = min_side_ask_pretip` (strictly after each entry to tip); 85–95c ask subset; filled at `L_bid`, `L_1c` (`fill_at_L_plus_1c`), and `L_mid` (constructed). Pooled rows also use `maker_fill_simulator.cell_stats(..., B=500)` for the mandated clustered bootstrap CIs.')
A('')
A('## 4. Does the outcome match the mid? Split calibration')
A('')
A('Table 4.1 — All 50,022 legs, by split (all sports, both ask bands). `hit - mid` and `hit - ask` are gaps per $1 contract in percentage points; ROIs are per $1 contract after the stated fee and are unconditional (assume mid fills).')
A('')
A('| Split | n | hit | hit - mid (pp) | SE | t | cluster | hit - ask (pp) | t | mid ROI maker % | t | ask ROI taker % | t |')
A('|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|')
for split in ['train', 'test', 'holdout']:
    r = one(cal, variant_exact=f'CAL|{split}|ALL|ALL|quote_mid')
    A(f"| {split} | {r['n']:,} | {f(r['hit'])} | {pp(r['hit_minus_mid'])} | {se(r['se_hit_minus_mid'])} | {f(r['t_hit_minus_mid'],2)} | {r['cluster_hm']} | {pp(r['hit_minus_ask'])} | {f(r['t_hit_minus_ask'],2)} | {pp(r['roi_mid_maker170'])} | {f(r['t_roi_mid'],2)} | {pp(r['roi_ask_taker'])} | {f(r['t_roi_ask'],2)} |")
A('')
A('Table 4.2 — Calibration by split and ask band (all sports).')
A('')
A('| Split | Band | n | hit | hit - mid (pp) | t | hit - ask (pp) | t | mid ROI maker % | t | ask ROI taker % | t |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for split in ['train', 'test', 'holdout']:
    for band in ['85-89', '90-95']:
        r = one(cal, variant_exact=f'CAL|{split}|ALL|{band}|quote_mid')
        A(f"| {split} | {band} | {r['n']:,} | {f(r['hit'])} | {pp(r['hit_minus_mid'])} | {f(r['t_hit_minus_mid'],2)} | {pp(r['hit_minus_ask'])} | {f(r['t_hit_minus_ask'],2)} | {pp(r['roi_mid_maker170'])} | {f(r['t_roi_mid'],2)} | {pp(r['roi_ask_taker'])} | {f(r['t_roi_ask'],2)} |")
A('')
A('Table 4.3 — Calibration by split and sport (all bands pooled).')
A('')
A('| Split | Sport | n | hit | hit - mid (pp) | t | hit - ask (pp) | t | mid ROI maker % | t | ask ROI taker % | t |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
for split in ['train', 'test', 'holdout']:
    for sport in ['NBA', 'NCAAB', 'NCAAF', 'NFL', 'NHL']:
        r = one(cal, variant_exact=f'CAL|{split}|{sport}|ALL|quote_mid')
        if not r:
            continue
        A(f"| {split} | {sport} | {r['n']:,} | {f(r['hit'])} | {pp(r['hit_minus_mid'])} | {f(r['t_hit_minus_mid'],2)} | {pp(r['hit_minus_ask'])} | {f(r['t_hit_minus_ask'],2)} | {pp(r['roi_mid_maker170'])} | {f(r['t_roi_mid'],2)} | {pp(r['roi_ask_taker'])} | {f(r['t_roi_ask'],2)} |")
A('')
A('The `qmb == 60` subset (15,124 legs with the export quote exactly at T-60) gives the same picture: train `hit - mid +0.85pp` (`t 0.85`), test `-0.07pp` (`t -0.23`), holdout `+0.21pp` (`t 0.53`). Full sport x band cells are in the ledger appendix.')
A('')
A('## 5. How often does a T-60 mid limit fill? (holdout snapshot path)')
A('')
A('Primary population: holdout legs with a T-60 snapshot, at least one later pre-tip snapshot, and T-60 ask in 85–95c (n = 14,295). Fill rule: later minimum side ask <= `L_mid`.')
A('')
A('Table 5.1 — T-60 mid fill rate, hit rates, and adverse selection by sport and ask band (all fills use `L_mid`).')
A('')
A('| Sport | Band | n | games | dates | fills | fill % | SE pp | t | cluster | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|')
rows_sel = []
for sport in ['ALL', 'NBA', 'NCAAB', 'NHL', 'NFL']:
    if sport == 'ALL':
        for band in ['ALL', '85-89', '90-95']:
            rows_sel.append(('ALL', band))
    else:
        for band in ['ALL', '85-89', '90-95']:
            rows_sel.append((sport, band))
for sport, band in rows_sel:
    r = one(t60, variant_exact=f'T60_MID|t60_band|{sport}|{band}')
    if not r:
        continue
    A(f"| {sport} | {band} | {r['n']:,} | {r['n_games']} | {r['n_dates']} | {r['n_fill']:,} | {pp(r['fill_rate'],2,False)} | {se(r['se_fill'])} | {f(r['t_fill'],2)} | {r['cluster_fill']} | {pp(r['hit_fill'],2,False)} | {pp(r['hit_unfill'],2,False)} | {pp(r['adverse_fill_unfill'])} | {se(r['se_adverse'])} | {f(r['t_adverse'],2)} | {r['cluster_adverse']} | {pp(r['roi_fill_maker'])} | {f(r['t_roi_fill'],2)} | {pp(r['roi_fill_fee0'])} |")
A('')
A(f"Overall (85–95c T-60 ask): **10.45%** fill rate (1,494 / 14,295; SE 0.45pp). The export-quote-band sensitivity (all 15,226 holdout legs, including 931 whose T-60 ask had moved outside 85–95c) gives **10.78%** fill (1,641 / 15,226; SE 0.49pp), hit fill 88.97% vs 89.39% unfilled (`-0.42pp`, `t -0.45`), ROI/fill `-0.96%` (`t -0.93`).")
A('')
A('Table 5.2 — Limit-style and spread sensitivity (all sports). `L_mid` is the primary; `L_bid` and `L_1c` show the neighboring passive limits. Spread buckets are on the T-60 snapshot spread.')
A('')
A('| Variant | n | fills | fill % | SE pp | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |')
A('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|')
for r in t60:
    if r['sport'] == 'ALL' and r['band'] == 'ALL' and r['variant'] in [
        'T60_MID|t60_band|ALL|ALL', 'T60_BID|t60_band|ALL|ALL', 'T60_BID1C|t60_band|ALL|ALL',
        'T60_MID|jsonl_band|ALL|ALL', 'T60_BID|jsonl_band|ALL|ALL', 'T60_BID1C|jsonl_band|ALL|ALL',
        'T60_MID|t60_band|spread_1c|ALL', 'T60_MID|t60_band|spread_2c|ALL',
        'T60_MID|t60_band|spread_3-5c|ALL', 'T60_MID|t60_band|spread_gt5c|ALL']:
        A(f"| {r['variant']} | {r['n']:,} | {r['n_fill']:,} | {pp(r['fill_rate'],2,False)} | {se(r['se_fill'])} | {pp(r['hit_fill'],2,False)} | {pp(r['hit_unfill'],2,False)} | {pp(r['adverse_fill_unfill'])} | {se(r['se_adverse'])} | {f(r['t_adverse'],2)} | {r['cluster_adverse']} | {pp(r['roi_fill_maker'])} | {f(r['t_roi_fill'],2)} | {pp(r['roi_fill_fee0'])} |")
A('')
A('Key readings:')
A('- The 1c-spread cell (47% of legs) has `L_mid = bid`; it fills 6.33% and shows **positive** fill hit selection (`+2.46pp`, `t 1.48`, not significant; ROI `+2.56%`, `t 1.42`).')
A('- The 2c-spread cell has `L_mid = bid + 1c`; it fills 18.37% and shows the clearest adverse selection (`-2.94pp`, SE 1.50pp, `t -1.96`; ROI `-2.50%`, `t -1.58`). This supports the counterargument that midpoint fills happen more often on legs that get worse.')
A('- Join-bid fills are only 3.81% of legs and are slightly positively selected (`+0.97pp`, `t 0.65`; ROI `+1.46%`, `t 0.93`), but not significant. Bid+1c fills 9.79% and is slightly negative (`-0.63pp`, `t -0.61`).')
A('')
A('## 6. Mandated FBQ-400 shadow_sim adverse-selection simulation')
A('')
A('Ran `maker_fill_simulator.py` against `shadow_sim.parquet` (available path; `fbq404_work/shadow_sim.parquet` is absent). The 85–95c subset has 1,917 legs across 296 games and 10 ET dates (2026-12-08..2026-12-21). Entries are the cache\'s own (median `minutes_to_tip = 21.4`, i.e. late pregame, not T-60), and future min ask is strictly after entry to tip. `L_mid` is constructed from bid/ask exactly as in section 3.')
A('')
A('Table 6.1 — Pooled 85–95c and band breakdown (all sports). Continuous fee stress `0.0175*P*(1-P)` for the ROI columns; FBQ-400 ceil-fee ROI and bootstrap CIs are listed below.')
A('')
A('| Variant | Band | n | fills | fill % | SE pp | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|')
for r in shadow:
    if r['sport'] == 'ALL':
        A(f"| {r['variant']} | {r['band']} | {r['n']:,} | {r['n_fill']:,} | {pp(r['fill_rate'],2,False)} | {se(r['se_fill'])} | {pp(r['hit_fill'],2,False)} | {pp(r['hit_unfill'],2,False)} | {pp(r['adverse_fill_unfill'])} | {se(r['se_adverse'])} | {f(r['t_adverse'],2)} | {r['cluster_adverse']} | {pp(r['roi_fill_maker'])} | {f(r['t_roi_fill'],2)} | {pp(r['roi_fill_fee0'])} |")
A('')
A('Table 6.2 — By sport (both bands).')
A('')
A('| Variant | Sport | n | fills | fill % | SE pp | hit fill % | hit unfill % | adverse (pp) | SE pp | t | cluster | ROI/fill maker % | t | ROI/fill fee0 % |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|')
for r in shadow:
    if r['band'] == 'ALL' and r['sport'] != 'ALL':
        A(f"| {r['variant']} | {r['sport']} | {r['n']:,} | {r['n_fill']:,} | {pp(r['fill_rate'],2,False)} | {se(r['se_fill'])} | {pp(r['hit_fill'],2,False)} | {pp(r['hit_unfill'],2,False)} | {pp(r['adverse_fill_unfill'])} | {se(r['se_adverse'])} | {f(r['t_adverse'],2)} | {r['cluster_adverse']} | {pp(r['roi_fill_maker'])} | {f(r['t_roi_fill'],2)} | {pp(r['roi_fill_fee0'])} |")
A('')
A('Table 6.3 — Mandated pooled FBQ-400 `cell_stats` output (clustered bootstrap, B=500; `ask_crosses_bid_pretip` = `fill_at_L` at the bid).')
A('')
A('| Variant | fill rate | game CI | date CI | E[hit \\| fill] | E[hit \\| unfill] | adverse vs unfill | game CI | date CI | ROI/fill ceil | game CI | ROI/fill fee0 |')
A('|---|---:|---|---|---:|---:|---:|---|---|---:|---|---:|')
for r in shadow:
    if r['sport'] == 'ALL' and r['band'] == 'ALL' and 'fbq400_cell_stats' in r:
        cs = r['fbq400_cell_stats']
        p = cs['point']
        g = cs['ci_gid']
        dt = cs['ci_date']
        A(f"| {r['variant']} | {p['fill_rate']*100:.2f}% | [{g['fill_rate'][0]*100:.1f}%, {g['fill_rate'][1]*100:.1f}%] | [{dt['fill_rate'][0]*100:.1f}%, {dt['fill_rate'][1]*100:.1f}%] | {p['y_fill']:.4f} | {p['y_unfilled']:.4f} | {p['adverse_vs_unfilled']*100:+.2f}pp | [{g['adverse_vs_unfilled'][0]*100:+.2f}, {g['adverse_vs_unfilled'][1]*100:+.2f}] | [{dt['adverse_vs_unfilled'][0]*100:+.2f}, {dt['adverse_vs_unfilled'][1]*100:+.2f}] | {p['roi_fill_ceil']*100:+.2f}% | [{g['roi_fill_ceil'][0]*100:+.2f}%, {g['roi_fill_ceil'][1]*100:+.2f}%] | {p['roi_fill_fee0']*100:+.2f}% |")
A('')
A('The mandated strict-crossing bid fill (`ask_crosses_bid_pretip`) is 9.49% with E[hit | fill] = 89.01% vs 89.51% unfilled (`-0.50pp`, `t -0.19`); bid+1c fill is 24.41% with `-0.76pp` (`t -0.46`) and ROI/fill `+0.39%` (`t 0.25`). The mid-limit estimate is 25.93% fill with `-0.99pp` adverse selection (`t -0.62`) and `+0.25%` ROI/fill (`t 0.16`, fee stress; `+0.45%` fee 0). Per-sport mid ROI is negative for NBA (`-0.78%`, `t -0.42`) and positive but noisy for NCAAB (`+1.58%`, `t 0.45`) and NHL (`+8.84%`, `t 1.70`, 27 fills). Nothing is significant after clustering.')
A('')
A('## 7. Train-selected rule (chosen on train only)')
A('')
A('Decision rule fixed before reading outcomes: among train sport x band cells with n >= 100, choose the cell with the highest train `hit - mid`; evaluate it on test and holdout (calibration) and on holdout T-60 path fills if that sport exists in the Dec snapshot path.')
A('')
A('Table 7.1 — Train-selected rules.')
A('')
A('| Pick | Rule | Train n | Train hit - mid (pp) | Train t | Train mid ROI % | Test n | Test hit - mid (pp) | Test t | Test mid ROI % | Holdout n | Holdout hit - mid (pp) | Holdout t | Holdout mid ROI % | Holdout T-60 path |')
A('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|')
sel_mech = one(cal, variant_exact='CAL_SELECTED|test|NCAAF|90-95')
sel_mech_tr = one(cal, variant_exact='CAL|train|NCAAF|90-95|quote_mid')
sel_mech_ho = one(cal, variant_exact='CAL|holdout|NCAAF|90-95|quote_mid')
A(f"| Mechanical (all sports) | NCAAF 90–95c | {sel_mech_tr['n']} | {pp(sel_mech_tr['hit_minus_mid'])} | {f(sel_mech_tr['t_hit_minus_mid'],2)} | {pp(sel_mech_tr['roi_mid_maker170'])} | {sel_mech['n']:,} | {pp(sel_mech['hit_minus_mid'])} | {f(sel_mech['t_hit_minus_mid'],2)} | {pp(sel_mech['roi_mid_maker170'])} | {sel_mech_ho['n'] if sel_mech_ho else 0} | — | — | — | no NCAAF rows or snapshot path |")
sel_ps_tr = one(cal, variant_exact='CAL|train|NFL|85-89|quote_mid')
sel_ps_te = one(cal, variant_exact='CAL_SELECTED_PATHSPORT|test|NFL|85-89')
sel_ps_ho = one(cal, variant_exact='CAL_SELECTED_PATHSPORT|holdout|NFL|85-89')
sel_path = one(t60, variant_exact='SELECTED_PATHSPORT_T60_MID|holdout|NFL|85-89')
A(f"| Path-covered sports only | NFL 85–89c | {sel_ps_tr['n']} | {pp(sel_ps_tr['hit_minus_mid'])} | {f(sel_ps_tr['t_hit_minus_mid'],2)} | {pp(sel_ps_tr['roi_mid_maker170'])} | {sel_ps_te['n']:,} | {pp(sel_ps_te['hit_minus_mid'])} | {f(sel_ps_te['t_hit_minus_mid'],2)} | {pp(sel_ps_te['roi_mid_maker170'])} | {sel_ps_ho['n']} | {pp(sel_ps_ho['hit_minus_mid'])} | {f(sel_ps_ho['t_hit_minus_mid'],2)} | {pp(sel_ps_ho['roi_mid_maker170'])} | {sel_path['n']} legs, {sel_path['n_fill']} fills, fill {sel_path['fill_rate']*100:.1f}%, hit fill {sel_path['hit_fill']*100:.1f}% vs {sel_path['hit_unfill']*100:.1f}%, ROI/fill {sel_path['roi_fill_maker']*100:+.1f}% (`t {sel_path['t_roi_fill']:.2f}`), adverse `{sel_path['adverse_fill_unfill']*100:+.1f}pp` (`t {sel_path['t_adverse']:.2f}`) |")
A('')
A('Neither pick qualifies. The mechanical NCAAF pick fails in test (ROI `+0.03%`, `t 0.04`) and has no holdout path. The path-covered NFL pick has only 22 holdout fills and does not replicate in holdout calibration (`-0.27pp`, `t -0.09`); its path ROI `t 1.91` is below the |t| >= 2 bar and comes from 209 tested variants. No rule is nominated.')
A('')
A('## 8. Counterargument first: are fills mostly on legs that get worse?')
A('')
A('Yes, by construction each fill is a price drop from the T-60 mid. The data show a **mild** adverse-selection effect, not a large one:')
A('- T-60 mid fills: hit rate 88.76% vs 89.41% unfilled (`-0.66pp`, SE 0.99pp, `t -0.66`); 85–89c `-1.47pp` (`t -0.84`); 90–95c `-0.27pp` (`t -0.23`).')
A('- Spread split: 2c-spread mid fills (the true midpoint, `L = bid + 1c`) show the worst selection: `-2.94pp` (`t -1.96`) and `-2.50%` ROI/fill. 1c-spread floor-mid fills (= join bid) show slightly positive selection (`+2.46pp`, `t 1.48`), so averaging them hides the 2c-spread weakness.')
A('- `shadow_sim`: mid fills `-0.99pp` (`t -0.62`; game-bootstrap CI `-4.31` to `+2.41pp`); bid fills `-0.50pp` (`t -0.19`); bid+1c `-0.76pp` (`t -0.46`). All CIs include zero.')
A('- Even if fills were not adverse at all (zero selection), the T-60 mid entry would earn only `hit - L_mid - maker fee ≈ -0.48%` before adverse selection, because outcomes already match the mid. The problem is the missing edge, not a large fill-selection penalty.')
A('')
A('## 9. Verdict')
A('')
A('**KILL.**')
A('')
A('- Resting at the T-60 mid on 85–95c legs fills ~10.45% on the T-60 snapshot path (25.93% in the finer late-pregame `shadow_sim` cache at a different entry time).')
A('- Fills are only mildly adversely selected (T-60 `-0.66pp`, `t -0.66`; shadow `-0.99pp`, `t -0.62`; 2c-spread cell `-2.94pp`, `t -1.96`).')
A('- Mid-entry ROI is ~zero before fill risk (holdout `+0.04%`, `t 0.10`; test `-0.28%`, `t -0.83`) and negative after fill risk in the T-60 path (`-0.67%` per fill, `t -0.62`; `-0.48%` at zero fee). `shadow_sim` mid ROI is `+0.25%` continuous-fee (`t 0.16`) and `-0.67%` under the FBQ-400 ceil fee, with CIs spanning zero.')
A('- No train-selected rule survives test and holdout; no cell has a positive, significant OOS result in both test and holdout. These dates were used before, so only a forward paper test on new games could promote anything; nothing here earns one.')
A('')
A('## 10. Limitations')
A('')
A('1. **No train/test quote path.** `kalshi_pregame_snapshots.parquet` (and all copies / `quote_time_log`) only cover Dec 3–26, 2026. Fill rates, fill-conditional hit rates, and the mid-limit ROI are holdout-only; train can only select from calibration (`hit - mid`). This is not a full walk-forward fill test.')
A('2. **Coarse quote grid.** Quote logs are ~30 minutes apart. The T-60 entry snapshot is a median `T-52` (window 45–75 nearest 60) and only 1–2 later snapshots exist. This undercounts continuous-path fills. The `shadow_sim` cache has a finer quote path but entries near T-21, not T-60.')
A('3. **Quote crossing vs trade-through.** Fill means a quote at or below the limit, not trades that printed through the limit. This is optimistic versus trade-through and still does not produce a positive edge.')
A('4. **Band / timing mismatch.** The 50,022-leg export uses the last pregame quote for Dec (median ~T-21 for holdout), while the T-60 path test uses T-60 ask. 931 of 15,226 holdout legs had T-60 ask outside 85–95c; the export-band sensitivity gives the same answer (10.78% fill, ROI `-0.96%`).')
A('5. **No NCAAF path.** NCAAF has 10,816 test legs but 0 holdout legs and no snapshot path; the mechanical train pick (NCAAF 90–95c) cannot be path-tested and dies in test.')
A('6. **Fees.** The brief formula `0.0175*P*(1-P)` is continuous. The FBQ-400 simulator ceil-fee sensitivity (1-contract ceil) is harsher and produces even lower ROI; both are reported. Series-specific maker fee zero vs 0.0175 could help zero-fee prop series by at most ~0.2pp on these prices, not enough to change the verdict.')
A('7. **Minor data notes.** 16 ticker-sides have >1 `game_start_utc` in the snapshot subset; 9 legs had ET date != JSONL date; 3,937 holdout outcomes matched `results.jsonl` with 0 mismatches. Fixed windows (45,75] and band edges follow FBQ-400 and the export brief.')
A('')
A('## 11. Reproduction')
A('')
A('- Script: `research/freebuff_runs/fbq865_work/analyze_fbq865.py`')
A('- Outputs: `research/freebuff_runs/fbq865_work/fbq865_results.json`, `research/freebuff_runs/fbq865_work/fbq865_ledger.csv`')
A('- Run log: `research/freebuff_runs/fbq865_work/analyze_run.log`')
A('- Run: `cd /workspace/master-betting && python3 research/freebuff_runs/fbq865_work/analyze_fbq865.py`')
A('- Report generated by `research/freebuff_runs/fbq865_work/make_report.py`.')
A('')
A('## 12. Full variant ledger (209 variants)')
A('')
A('All variants are listed below. ROI columns use the brief fee formulas unless labelled ceil. `—` means not applicable / empty cell.')
A('')
A('### L1. Calibration variants (70)')
A('')
A('| Variant | Split | Sport | Band | n | hit | hit-mid pp | SE pp | t | cl | hit-ask pp | t | ROI mid maker % | t | ROI ask taker % | t |')
A('|---|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|')
for r in cal:
    A(f"| {r['variant']} | {r['split']} | {r['sport']} | {r['band']} | {r['n']:,} | {f(r['hit'])} | {pp(r['hit_minus_mid'])} | {se(r['se_hit_minus_mid'])} | {f(r['t_hit_minus_mid'],2)} | {r['cluster_hm']} | {pp(r['hit_minus_ask'])} | {f(r['t_hit_minus_ask'],2)} | {pp(r['roi_mid_maker170'])} | {f(r['t_roi_mid'],2)} | {pp(r['roi_ask_taker'])} | {f(r['t_roi_ask'],2)} |")
A('')
A('### L2. T-60 path fill variants (103)')
A('')
A('| Variant | Sport | Band | n | fills | fill % | SE pp | t | cl | hit fill % | hit unfill % | adverse pp | SE pp | t | cl | ROI fill maker % | t | ROI fill fee0 % |')
A('|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|')
for r in t60:
    A(f"| {r['variant']} | {r['sport']} | {r['band']} | {r['n']:,} | {r['n_fill']:,} | {pp(r['fill_rate'],2,False)} | {se(r['se_fill'])} | {f(r['t_fill'],2)} | {r['cluster_fill']} | {pp(r['hit_fill'],2,False)} | {pp(r['hit_unfill'],2,False)} | {pp(r['adverse_fill_unfill'])} | {se(r['se_adverse'])} | {f(r['t_adverse'],2)} | {r['cluster_adverse']} | {pp(r['roi_fill_maker'])} | {f(r['t_roi_fill'],2)} | {pp(r['roi_fill_fee0'])} |")
A('')
A('### L3. Shadow-sim variants (36)')
A('')
A('| Variant | Sport | Band | n | fills | fill % | SE pp | t | cl | hit fill % | hit unfill % | adverse pp | SE pp | t | cl | ROI fill maker % | t | ROI fill fee0 % |')
A('|---|---|---|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---|---:|---:|---:|')
for r in shadow:
    A(f"| {r['variant']} | {r['sport']} | {r['band']} | {r['n']:,} | {r['n_fill']:,} | {pp(r['fill_rate'],2,False)} | {se(r['se_fill'])} | {f(r['t_fill'],2)} | {r['cluster_fill']} | {pp(r['hit_fill'],2,False)} | {pp(r['hit_unfill'],2,False)} | {pp(r['adverse_fill_unfill'])} | {se(r['se_adverse'])} | {f(r['t_adverse'],2)} | {r['cluster_adverse']} | {pp(r['roi_fill_maker'])} | {f(r['t_roi_fill'],2)} | {pp(r['roi_fill_fee0'])} |")
A('')

OUT.write_text('\n'.join(L) + '\n')
print('wrote', OUT, 'lines', len(L), 'ledger', len(ledger))
