"""Plain-English report and expanded calibration tables from saved evidence."""
from collections import defaultdict
from datetime import datetime,timezone
import gzip
import json
from common import HERE,VERSION,REFERENCE_BE,read_rows,stats

LABEL={'player_shots_on_goal':'SOG','player_points':'points','player_goals':'goals','player_assists':'assists','player_saves':'goalie saves',
       'player_rush_yds':'rushing yards','player_reception_yds':'receiving yards','player_pass_yds':'passing yards','player_receptions':'receptions','player_anytime_td':'anytime TD'}


def pct(x):return '—' if x is None else f'{100*x:.1f}%'
def ci(x):return '—' if not x else f'{100*x[0]:.1f}–{100*x[1]:.1f}%'


def table(header,rows):
    return ['| '+' | '.join(header)+' |','|'+'|'.join(['---']*len(header))+'|']+['| '+' | '.join(map(str,r))+' |' for r in rows]


def make_report():
    props={s:json.loads((HERE/f'{s}_metrics.json').read_text()) for s in ['nhl','nfl']}
    comp=json.loads((HERE/'production_comparison.json').read_text())
    dab=json.loads((HERE/'dabble_metrics.json').read_text())
    priced=json.loads((HERE/'game_offer_metrics.json').read_text())
    score_path=max(HERE.glob('scores_*.json'),key=lambda p:p.name)
    scores=json.loads(score_path.read_text())
    game_rows={s:list(read_rows(HERE/f'{s}_game_oos.jsonl.gz')) for s in ['nhl','nfl','cfb']}
    lines=['# NHL and football model report for Blaine','',
      f'Completed {datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")}. Model `{VERSION}`. Local research and paper scoring only.','',
      '**The new models improve the simple historical baseline, but they do not establish a profitable replacement for the existing production models.** NHL shots/points and the covered NFL props still lose or tie the saved production model on matched 2025 tests. Keep those incumbents. The useful additions here are explicit NHL goals/assists/saves coverage, independent game-line probabilities, real college first-half models, and a scorer that refuses unsupported or unavailable legs. No bets were placed.','',
      '**Which types look most promising?** In the captured Dabble replay, NHL points More and assists Less are worth continued paper tracking. NHL SOG Less is closer to its forecast than several football Less types. NFL receiving-yard, receptions and rushing-yard Less remain overconfident on offered lines. Goals Less can look easy in historical distributions, but is excluded whenever Dabble does not offer it. Goalie saves are thin and require a confirmed starter. None is certified for scaling stakes.','',
      '## What changed','',
      'NHL player models use lagged TOI level and variance, PP exposure/rank, earlier shared-shift partners, opponent shots allowed, club goalie save history, and back-to-backs. Skater count probabilities integrate three TOI scenarios rather than one TOI estimate; residual dispersion removes the variance already explained by that mixture. Missing PP/shift history stays unknown. Saves retain a signed empirical residual distribution that includes early exits in the starter population. Individual confirmed-goalie effects and target-game linemate changes have not been historically validated; confirmation gates scoring eligibility rather than creating an invented bump.','',
      'NFL props add lagged snaps, team opportunity, targets/carries/attempts, catch rate, yards per target/carry and role volatility. Anytime TD is a binary scoring event, excluding passing-TD credit, and More-only. These are conditional-on-playing models; no current roster alone is treated as confirmation. New/low-history players inherit the prior implementation’s position and prior-season hierarchy. College/draft scouting, current weather and injury-driven role changes remain gaps.','',
      'Game lines use independent lagged team scoring/allowance and Elo strength, with season regression and rest. Supported families are moneyline, spread/puck line, total and each team total. CFB also has separate first-half spread, total and team-total targets from actual quarter scores. NFL first-half output is withheld: recent calibration-season half-score coverage is missing. There is no market probability or Kalshi ask in a model feature. NHL full-game outcomes include official overtime/shootout final scoring.','',
      '## Chronological evidence','',
      'Fold 1 fits through season 2023, calibrates on 2024 and tests 2025. Fold 2 fits through 2024, calibrates on 2025 and tests 2026. NHL seasons use their starting year. Whole dates are held out of every player/team history until after prediction. Model parameters are fixed in source; no candidate is chosen because it won a new test. Earlier repository research already examined these seasons, so this is development evidence requiring a new prospective test.','',
      'Player log loss below averages the fixed threshold ladder, not just actively offered normal lines. Lower is better. These population results include low-volume players and easy thresholds. They cannot certify a normal-line edge.','']
    rows=[]
    for sport,d in props.items():
        base={(r['market'],r['fold']):r for r in d['baseline'] if r['side']=='More'}
        for r in d['challenger']:
            if r['side']!='More':continue
            b=base[(r['market'],r['fold'])]
            rows.append([sport.upper(),LABEL[r['market']],r['fold'],r['n'],f"{b['logloss']:.4f}",f"{r['logloss']:.4f}",f"{r['brier']:.4f}"])
    lines+=table(['Sport','Stat','Test season','Threshold rows','Simple baseline LL','New LL','New Brier'],rows)
    lines+=['','[Raw versus calibrated losses](raw_vs_calibrated.json) also shows when the earlier-season CDF correction helps or hurts each later test. A fitted calibrator is not automatically a held-out improvement.','',
            'The stronger test is the same player, game, line and outcome against the existing saved production forecast:','']
    lines+=table(['Sport','Stat','Matched rows','Production LL','New LL','Production − new LL 95% game CI'],[
        [r['sport'].upper(),LABEL[r['market']],r['challenger']['n'],f"{r['production']['logloss']:.4f}",f"{r['challenger']['logloss']:.4f}",
         '['+', '.join(f'{v:.4f}' for v in r['paired']['game_cluster_95'])+']'] for r in comp])
    lines+=['','A negative interval favors production. These results are why this directory does not silently replace operational models. Goals, assists, saves and football TDs lack a matching saved production benchmark here.','',
      '## Actual Dabble lines: More/Less versus break-even','',
      'The table uses the earliest captured offered line for each player/stat/game/side, then retains estimates in the requested 60–75% band. It is a retrospective replay of all such offers, not a record of selected bets or fills. Event start, both teams and opponent must match; only offered sides exist. All distinct-line results and five-point buckets are also retained in [dabble_metrics.json](dabble_metrics.json). Multiple players/markets in a game remain correlated. Intervals bootstrap whole games.','',
      f'The comparison reference is {pct(REFERENCE_BE)}: the mathematical per-leg threshold for two equal, independent legs at an assumed 3× all-or-nothing payout. Actual Dabble payout, shields, boosts, ties and same-game adjustments control the entry’s break-even. No individual Dabble-leg ROI is invented.','']
    selected=dab['earliest_line_model_60_75']
    lines+=table(['Sport','Stat','Side','N / games','Mean model p','Hit rate','95% game CI','Hit − reference'],[
        [r['sport'].upper(),LABEL[r['market']],r['side'],f"{r['n']} / {r['games']}",pct(r['mean_p']),pct(r['hit']),ci(r.get('hit_95')),f"{100*(r['hit']-REFERENCE_BE):+.1f}pp"] for r in selected])
    tdrows=[r for r in dab['earliest_line_per_player_stat_side'] if r['market']=='player_anytime_td']
    tdtext=('Anytime TD More raw-receipt replay: '+', '.join(f"{r['n']} offers / {r['games']} games, mean p {pct(r['mean_p'])}, hit {pct(r['hit'])}" for r in tdrows)+'.' if tdrows else 'NFL anytime TD has no matched settled Dabble offer history in these captures.')
    lines+=['','Tiny passing/saves/TD samples are uninformative. Positive retrospective results are candidates for forward tracking, not certified probabilities. In particular, an 80% realized result in a bucket forecast near 63% is not evidence that a new 80% prediction is calibrated. '+tdtext,'',
      f"All distinct offered settled sides: {dab['unique_settled_sides']:,}; integer pushes excluded: {dab['pushes_excluded']}. Join/timing/coverage exclusions (raw repeated snapshot rows): `{json.dumps(dab['exclusions'],sort_keys=True)}`. Goal Less history applies only to players/boards that actually offered it.",'',
      '## Game lines and Kalshi’s 75–95% band','',
      'The next table pools only 2026 test predictions in the requested band, across the fixed tested lines and both directions. Rows are correlated threshold events, not independent legs. “Hit” close to mean p supports a distribution; it says nothing about whether an ask is cheap. Exact-line, direction, season and five-point evidence is in [RELIABILITY.csv](RELIABILITY.csv) and [CALIBRATION.md](CALIBRATION.md).','']
    grow=[]
    for sport,rs in game_rows.items():
        for market in sorted({r['market'] for r in rs}):
            sub=[r for r in rs if r['fold']==2026 and r['market']==market and .75<=r['p']<.95]
            s=stats(sub)
            if s['n']:grow.append([sport.upper(),market,f"{s['n']} / {s['games']}",pct(s['mean_p']),pct(s['hit']),ci(s.get('hit_95'))])
    lines+=table(['Sport','Family','N / games','Mean p','Hit','95% game CI'],grow)
    mac_counts={year:len({r['gid'] for r in game_rows['cfb'] if r['fold']==year and r['mac'] and r['weekday'] in [1,2,3]}) for year in [2025,2026]}
    lines+=['','NHL moneyline calibration shifts between seasons and is not ready for promotion. CFB margin/spread and some first-half/total buckets have the most useful high-probability support, but MAC weekday subsets and exact prices are much thinner than the all-game sample. '
            f'The independent Tuesday–Thursday MAC game counts are {mac_counts[2025]} in 2025 and {mac_counts[2026]} in 2026; that does not certify this week’s MACtion. '
            '[cfb_game_metrics.json](cfb_game_metrics.json) separates that subset from Saturdays. Newly final CFB summaries are captured locally rather than left out of the next-slate team history. No first-half target is obtained by halving the final score.','',
      'NHL requested over thresholds, on all 2026 test games:','']
    lines+=table(['Over line','Games','Mean p','Hit','95% game CI'],[
        [line,s['n'],pct(s['mean_p']),pct(s['hit']),ci(s.get('hit_95'))]
        for line in [3.5,4.5,5.5]
        for s in [stats([r for r in game_rows['nhl'] if r['fold']==2026 and r['market']=='TOTAL' and r['side']=='More' and r['line']==line])]])
    lines+=['','The separate game-lines/finals capture is read directly. Historical “close” fields fetched after a game are excluded from contemporaneous price proof. The Kalshi replay contains actual recorded pregame asks paired to final scores. Assumed general taker fees use a multiplier of 1 and centicent rounding, [per Kalshi’s official schedule](https://kalshi.com/docs/kalshi-fee-schedule.pdf). Series-specific fees, size/depth, fill slippage and combo maker pricing are not certified by these rows.','']
    lines+=table(['Sport','Market','Side','N / games','Hit','Mean ask + fee','Mean net per $1 payout','95% game CI'],[
        [r['sport'].upper(),r['market'],r['side'],f"{r['n']} / {r['games']}",pct(r['hit']),pct(r['mean_cost']),f"${r['net_per_contract']:+.3f}",
         '['+', '.join(f'${v:+.3f}' for v in r['net_95'])+']' if r.get('net_95') else '—'] for r in priced['kalshi']])
    lines+=['','No family has an independent positive-return certificate. There is no contemporaneous CFB ask/final join or historical Kalshi team-total/moneyline proof in this replay. Apparent screen edges on those types stay paper-only.','',
      '## Use in daily builds','',
      'Refresh the next slate and score it without touching the live app, recorder, frozen lists, existing real bets or combo builder:','',
      '```bash','OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python3 research/codex_nhl_fb_2026-11-03/run.py --date 2026-11-04 --days 4 --refresh-public','```','',
      'Use the actual slate date. `--entry-break-even` may be supplied only when calculated from the real entry payout; its default is unknown. `scorer.py --offers FILE.json` also accepts normalized explicit offers on verified future schedule events. See [USAGE.md](USAGE.md) for schema and reproducibility.','',
      f'The dated run scored {scores["n_scored"]:,} offers across {len(scores["events"])} future games, with {scores["n_supported"]:,} passing exact-line calibration support and {scores["n_screen_passes"]} passing the other preliminary screens. **{scores["n_eligible"]} qualify as proven betting edges.** These counts reflect the saved capture, not a promise that the quote is current when this report is read. [Dated CSV](scores_{scores["date"]}.csv) and [full compressed output](scores_{scores["date"]}.json.gz) include `model_p`, `raw_p`, team, offered side/line, exact Kalshi ticker/ask, fee assumption, edge, evidence and exclusions.','',
      'A bucket must have at least 100 exact-line observations and 30 games in each fold, with its entire 95% calibration-error interval inside ±5 percentage points. Quotes older than 30 minutes, missing goalie/participation confirmation, missing Dabble payout and large model/market disagreements fail their screens. Independent priced-edge proof is a separate gate; currently every new challenger row remains `eligible_for_daily_build=false`. Existing production models remain in place.','',
      'For daily paper builds, keep one leg per game to avoid treating correlated rows as independent and follow Blaine’s one-player-per-entry and one-points-prop-per-team rules. That is an integration instruction, not a new combo builder. Recheck actual goal-Less availability and confirmed goalies near start. Validate the paper selections prospectively, including line changes and entry payouts, before scaling.','',
      'Full rebuild: `python3 research/codex_nhl_fb_2026-11-03/run.py --date 2026-11-04 --days 4 --rebuild --refresh-public`. This needs the existing source caches; compact trusted-local model bundles and calibration support are committed for daily scoring. Full OOS rows and raw public receipts remain generated local artifacts with hashes. No deletions, pushes, trades, server restarts or recorder restarts are performed by these scripts.','']
    if (HERE/'VERIFICATION.json').exists():
        verification=json.loads((HERE/'VERIFICATION.json').read_text())
        lines += [f"Saved verification: {verification['tests']}; all {verification['compressed_models_smoke']} compressed models loaded and produced finite predictions. [Verification record](VERIFICATION.json).",'']
    (HERE/'REPORT.md').write_text('\n'.join(lines))
    calibration=['# Reliability details','',
                 'Five-point buckets below use the fixed threshold ladders, not a claim of normal-line profitability. Full exact-line tables are in RELIABILITY.csv. N counts correlated threshold rows; games give independent event coverage. The two folds are separate. Dabble offered-line reliability is in dabble_metrics.json.','']
    for sport in ['nhl','nfl','cfb']:
        for kind in ['player','game'] if sport!='cfb' else ['game']:
            d=json.loads((HERE/f'{sport}_{"game_" if kind=="game" else ""}metrics.json').read_text())
            metrics=d['challenger'] if kind=='player' else d['metrics']
            calibration += [f'## {sport.upper()} {kind}','']
            cells=[]
            for r in metrics:
                for b in r.get('buckets',[]):
                    if b['n'] and .6<=b['lo']<.95:
                        cells.append([LABEL.get(r['market'],r['market']),r['side'],r['fold'],f"{b['lo']:.0%}–{b['hi']:.0%}",
                                      f"{b['n']} / {b['games']}",pct(b['mean_p']),pct(b['hit']),ci(b.get('hit_95'))])
            calibration+=table(['Market','Side','Fold','Bucket','N / games','Predicted','Observed','95% game CI'],cells)+['']
    (HERE/'CALIBRATION.md').write_text('\n'.join(calibration))


if __name__=='__main__':make_report()
