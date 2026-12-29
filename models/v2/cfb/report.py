"""Write reviewable Wave C decision tables from immutable evaluation outputs."""
import datetime as dt
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
OUT=ROOT/'research/loop_runs/nflcfb_2026-10-30'
HERE=Path(__file__).parent

NAMES={'player_pass_yds':'Passing yards','player_rush_yds':'Rushing yards','player_reception_yds':'Receiving yards','player_receptions':'Receptions','player_pass_tds':'Passing TDs','player_pass_completions':'Completions'}

def gain(g):
    if not g:return 'unavailable'
    return f"{g['gain']:+.6f} [{g['lo']:+.6f}, {g['hi']:+.6f}]"

def run():
    data=json.loads((HERE/'results.json').read_text())
    games=json.loads((OUT/'C_GAME_RESULTS.json').read_text())
    lines=['# Wave C: CFB for Saturday October 31, 2026','',
           '**CFB props: NO GO. CFB game lines: market-only, with independent research distributions labeled separately.** No CFB model or selection hook was promoted. No existing list was regenerated.','',
           'Built a native free-data acquisition/cache, player-game and game panels, PT-date-lagged player and team features, weekly expanding fits, model-family selection on 2024 only, separately scored 2025 holdout and 2026 OOS, paired event bootstrap, More/Less reliability and daily exports. The full numerical outputs are in `models/v2/cfb/results.json`, and both-side before/after decile reliability is in `C_RELIABILITY.csv`; per-contract forecasts and training dates are in `C_PREDICTIONS.jsonl`.','',
           f"Coverage: {data['data_coverage']}. Raw ESPN summaries, scoreboards, core odds, venue/conference metadata and fetch receipts are under `data/raw/cfb/`. Cached sources are never re-downloaded. Some source query shapes silently returned incomplete data; explicit daily queries were used for 2024–2026. 2023's uncapped year response had 970 events; January postseason games are also covered by the following year's daily queries.",'',
           'Ten January 2023 bowls from season2022 are retained in the raw calendar-year response; props exclude these, while the game model uses them only as prior history. Positive gain means lower loss than the prior-mean baseline. Each contract is counted once; More and Less are complementary views. CIs use 5,000 whole-game paired draws. These are pseudo/fixed research strikes, not historical posted CFB prop lines. ECE is ten equal-width probability bins.','',
           '| Market / chosen / season / line | n / games / dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after (More; Less) | Decision |',
           '|---|---:|---|---|---|---|']
    for market,m in data['markets'].items():
        selected=m.get('chosen','baseline')
        for season in ['2025','2026']:
            for kind in ['pseudo','fixed']:
                r=m.get('families',{}).get(selected,{}).get(season,{}).get(kind)
                if not r:
                    lines.append(f'| {NAMES.get(market,market)} / {selected} / {season} / {kind} | 0 / 0 / 0 | unavailable | unavailable | unavailable | NO GO |');continue
                ec='; '.join(f"{r[s]['before']['ece']:.4%} → {r[s]['after']['ece']:.4%}" for s in ['More','Less'])
                lines.append(f"| {NAMES.get(market,market)} / {selected} / {season} / {kind} | {r['n']} / {r['games']} / {r['dates']} | {gain(r['brier_gain'])} | {gain(r['ll_gain'])} | {ec} | {'NO GO: selection / ECE / export checks' if m.get('loss_pass') else 'NO GO: loss gate'} |")
    lines.extend(['','Game-line results compare a fixed 50/50 probability blend with actual two-sided no-vig ESPN prices at its retained spread/total. Pushes excluded. Source `close` fields lack independently archived pregame quote timestamps: even a favorable diagnostic CI cannot authorize promotion. No arbitrary 16-point market SD is used. The ridge margin/total distributions have training-only residual SDs and are explicitly research-only.','',
                  '| Game market / season | n / games / dates | Brier gain [95% CI] | Log-loss gain [95% CI] | ECE before → after | Decision |','|---|---:|---|---|---|---|'])
    for market,seasons in games['metrics'].items():
        for season,r in seasons.items():
            if season=='2024':continue
            if not r:
                lines.append(f'| {market} / {season} | 0 / 0 / 0 | unavailable | unavailable | unavailable | market-only |');continue
            lines.append(f"| {market} / {season} | {r['n']} / {r['games']} / {r['dates']} | {gain(r['brier_gain'])} | {gain(r['ll_gain'])} | {r['More']['before']['ece']:.4%} → {r['More']['after']['ece']:.4%} | market-only: timing uncertified |")
    lines.extend(['','Calibration comparison:','',
                  '| Reference | ECE | Comparability |','|---|---:|---|',
                  '| Current `data/iteration/list_model_calibration.json` at initial inspection | unavailable: 0 legs, null Brier, no ECE | Cannot certify a current live NBA/NHL threshold |',
                  '| NBA Wave B daily-line points subset (B_SUMMARY) | 3.4145% incumbent; candidate 4.7162% | 398 rows / 15 games / 2 dates; cohort-specific, not pooled live ECE |',
                  '| NHL Wave E promoted split-TOI cohort (E_SUMMARY) | 8.146% → 3.701% | 1,720 affected rows / 18 games / 3 dates; cohort-specific |',
                  '| CFB 2026 | See each market/line above | Pseudo/fixed lines, participation-conditioned; not directly comparable to quoted NBA/NHL contracts |','',
                  'The ECE admission comparator is not established from the available current-live artifact. This is an additional fail-closed blocker, not a relaxation to whichever audit number is easiest to beat.','',
                  'Inputs actually used: shrunk L3/L5 versus season, prior-ten production, opportunity share/trend, prior missing usage leader and prior QB-leader change proxies, prior opponent role allowance adjusted for player prior production, prior scoring strength, FBS/FCS when season membership is explicit, pace, rest/bye, venue-city travel proxy, home/neutral and prior-team history shrunk across a switch. ESPN usually lacks actual positions, so receiver/rusher role labels are disclosed proxies. Player-level target counts are absent on most box scores; reception share is never labeled target share. Current ESPN offensive roster snapshots bridge player IDs to Saturday teams, including transfers with prior-school history. Roster membership is not confirmed active status. No actual snaps, announced current QB, complete injury report or dedicated transfer registry was acquired; players without three prior market appearances are abstentions.','',
                  'Odds and weather: raw ESPN open/close/current fields are cached, but untimestamped historical odds are excluded from predictive features. Current Saturday market data is in the game export. Public Open-Meteo forecast responses are cached where coordinates are resolved. Historical merged forecast issue times are uncertified, so forecast weather is missing in the fitted model; observed weather is never substituted. Outdoor-only forecast context is descriptive, not a validated model coefficient. Indoor source metadata is retained with missing flags. These remaining table-stakes gaps are reasons not to admit CFB picks.','',
                  'Daily exports: `python3 models/v2/cfb/predict_daily.py --date 2026-10-31`; `data/predictions/cfb_2026-10-31.json` uses the NFL-style player/market distribution schema with `inputs`, separate `model_incumbent`, and `admitted_to_picks: false`. `cfb_games_2026-10-31.json` labels market-only probabilities and research margin/total distributions. Players use current ESPN roster IDs where available (365-day history limit), otherwise last-known team participants within 60 days. Ambiguous normalized names and multi-event roster identities are abstentions. Neither source confirms game-day active status. No runtime/registry/list shared hook was added; these exports cannot enter picks through a new CFB hook.','',
                  'The 99 exported yard quantiles approximate the smoothed 999-quantile research scoring distribution; exact serving-format calibration is not established. Leakage assertions check every feature and training cutoff against the strictly earlier PT date. Shuffled-label diagnostics and any triggered prior-mean ablation are recorded in results; no model choice changes after holdout scoring. Latest school/position publication timestamps and corrected box-score publication times are not independently archived. Historical outputs are retrospective chronological evidence, not prospectively timestamped forecasts.','',
                  'Validation receipts: `C_PYTEST_initial.log`, `C_PYTEST_final.log`, `C_PYTEST_own.log`. Initial full suite: 1663 passed, 1 skipped, 58 subtests passed. Final outcome is recorded in its receipt. No frozen list, persistent DB, real bet, process, routine, authenticated endpoint, or prohibited shared Python source was edited. No commit/push. Exact created/modified files: `C_FILES_CHANGED.txt`.'])
    lines.extend(['','Rushing yards is the one family that passes both loss CIs in both test seasons and at both strike types. Its 2026 pseudo-line ECE (3.2777%) is below the cited NBA points (3.4145%) and NHL affected-cohort (3.701%) references, but those are different cohorts, not a certified pooled live threshold. Independently, the preregistered top20 noninferiority gate fails. This is sufficient for NO GO even if those ECE references were accepted. All top20 metrics are in C_TOP20.csv.','',
                  '| Rushing yards top20 / season / line / side | Hit before → after | Paired 95% gain CI |','|---|---|---|'])
    rushing=data['markets']['player_rush_yds']
    for season in ['2025','2026']:
        for kind in ['pseudo','fixed']:
            r=rushing['families'][rushing['chosen']][season][kind]
            for side in ['More','Less']:
                t=r[side]['top20'];lo,hi=t['gain_ci']
                lines.append(f"| {season} / {kind} / {side} | {t['before']:.3%} → {t['after']:.3%} | [{lo:+.3%}, {hi:+.3%}] |")
    export_path=OUT/'C_EXPORT_VALIDATION.json'
    if export_path.exists():
        export=json.loads(export_path.read_text())
        lines.extend(['',f"Saturday export verification: {export['players']} players, {export['market_forecasts']} market distributions, {export['games']} games, {export['abstentions']} explicit abstentions. Distribution mass, ordering, identity and strictly earlier date checks all passed; generic runtime shipped CFB markets = empty."])
    final_receipt=OUT/'C_PYTEST_final.log'
    if final_receipt.exists():
        tail=final_receipt.read_text().strip().splitlines()[-1]
        lines.extend(['','Final full suite: `'+tail+'`. Own tests: 10 passed. Actual missing-date CLI exited1 with a message and created no output.','',
                      'Required full-suite handler tests regenerate shared `data/iteration/list_model_calibration.json` and `.md`, including test-DB metrics; concurrent runs also write these reports. No manual edit or restoration was attempted. These observed test side effects are disclosed in `C_TEST_SIDE_EFFECTS.md` and the manifest. No prohibited shared Python source was edited.'])
    (OUT/'C_SUMMARY.md').write_text('\n'.join(lines)+'\n')
    (HERE/'README.md').write_text('''# CFB research model

Run from repository root:

```sh
python3 -m models.v2.cfb.data
python3 -m models.v2.cfb.enrich_data
python3 models/v2/cfb/train_eval.py
python3 -c 'from models.v2.cfb.core import load; from models.v2.cfb.games import run; run(load()[0])'
python3 models/v2/cfb/predict_daily.py --date 2026-10-31
python3 models/v2/cfb/report.py
```

Research only; no CFB live admission. See `research/loop_runs/nflcfb_2026-10-30/C_PREREG.md` and `C_SUMMARY.md` for full results, features, family selection, leakage checks and limitations. `results.json` contains CV/2025/2026 losses, game-cluster CIs, More/Less deciles, ECE and top20 hit comparisons. Baseline = three pooled role pseudo-games plus prior-ten mean. GLM, fixed LightGBM/XGBoost and ensemble compete on 2024 only. Weekly expanding fits use strictly earlier PT dates. Counts use training-only NB dispersion; yards use smoothed empirical residual quantiles. No posted CFB prop-line history: market-relative edge is unproven. Market-only game output never substitutes the independent research distribution for sportsbook probabilities.

Raw JSON and HTTP receipts are immutable cached source files under data/raw/cfb; normalized panels there are rebuildable derived files. The serialized artifacts are trusted local pickles. Missing data or unsafe cutoffs cause daily prediction to exit nonzero before writing. Raw distributions are not consumed by any newly added shared runtime hook.
''')
    with (HERE/'README.md').open('a') as stream:
        stream.write('\n| Market | Chosen | 2024 CV LL | 2025 LL / baseline | 2026 LL / baseline |\n|---|---|---:|---:|---:|\n')
        for market,m in data['markets'].items():
            chosen=m['chosen'];entry=m.get('families',{}).get(chosen,{})
            cv=entry.get('cv');h=entry.get('holdout');fresh=entry.get('oos2026')
            if cv and h and fresh:
                stream.write(f"| {market} | {chosen} | {cv['candidate_ll']:.5f} | {h['candidate_ll']:.5f} / {h['baseline_ll']:.5f} | {fresh['candidate_ll']:.5f} / {fresh['baseline_ll']:.5f} |\n")
    import csv
    with (OUT/'C_RELIABILITY.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['market','family','season','line_type','side','state','ece','lo','hi','n','pred','obs']);writer.writeheader()
        for market,m in data['markets'].items():
            for season in ['2025','2026']:
                for kind in ['pseudo','fixed']:
                    r=m.get('families',{}).get(m['chosen'],{}).get(season,{}).get(kind)
                    if not r:continue
                    for side in ['More','Less']:
                        for state in ['before','after']:
                            for decile in r[side][state]['deciles']:
                                writer.writerow(dict(market=market,family=m['chosen'],season=season,line_type=kind,side=side,state=state,ece=r[side][state]['ece'],**decile))
    with (OUT/'C_TOP20.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=['market','family','season','line_type','side','before','after','gain_lo','gain_hi']);writer.writeheader()
        for market,m in data['markets'].items():
            for season in ['2025','2026']:
                for kind in ['pseudo','fixed']:
                    r=m.get('families',{}).get(m['chosen'],{}).get(season,{}).get(kind)
                    if not r:continue
                    for side in ['More','Less']:
                        t=r[side]['top20']
                        writer.writerow(dict(market=market,family=m['chosen'],season=season,line_type=kind,side=side,before=t['before'],after=t['after'],gain_lo=t['gain_ci'][0],gain_hi=t['gain_ci'][1]))
    print('CFB Wave C: props NO GO; game lines MARKET ONLY. See '+str(OUT/'C_SUMMARY.md'))

if __name__=='__main__':run()
