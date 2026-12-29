"""Plain-English summary generated only from saved evaluation artifacts."""
import argparse
from pathlib import Path
import json

HERE=Path(__file__).resolve().parent


def number(value, percent=False):
    return 'unavailable' if value is None else f'{value:.1%}' if percent else f'{value:.4f}'


def report(directory):
    directory=Path(directory).resolve()
    data=json.loads((directory/'results.json').read_text())
    comparisons=data['comparisons'];nov=data['nov4']
    lines=['# Layer 2 joint simulation engine — engine_round_1','',
        'The unified engine is implemented for NBA, NHL, NCAAB, NFL and CFB. MLB has an explicit input scaffold and refuses to return a probability until its plate-appearance model is implemented and validated. All five working engines generate 10,000 shared outcomes per game. The API prices moneylines, arbitrary alternate spreads/totals, team totals and supported player-prop rungs from those same outcomes, including any requested set of same-game legs.','',
        '**Decision: research only. Nothing is promoted or certified.** The current-production comparison, tail evidence, availability data and independently measured CLV must all pass before ticket admission. The builder adapter enforces that refusal by default. No operational builder or production model is switched.','',
        'The engine samples pace, team strength, playing time and player rates. NBA/NCAAB negative-binomial player proposals are reconciled to the team score, with blowout effects on starter/bench minutes. NHL shares a shot environment and goalie-adjusted conversion process across shots, goals, helpers and team scores; shootout decisive goals are kept out of skater goals. Football shares drive outcomes across 3/6/7/8-point scoring, game script, pass yards, receiving yards, completions and touchdowns. Unknown rotation members are represented by an explicit residual.','',
        'The API returns marginal win/loss/push/void masses, a conditional probability for settled legs, all-win joint probability and joint nonloss probability. Its Monte Carlo interval measures sampling error only. Duplicate rungs reuse an outcome, nested rungs have the correct intersection, and contradictory legs cannot win together. The full market surface exposes all integer thresholds in simulated support; arbitrary offered thresholds can be queried directly.','',
        'The walk-forward evaluation uses only earlier-date results, with every game on a date forecast before that date updates the state. Parameters were fixed before scoring. The screening sample is evenly spaced from October 1, 2025 through November 4, 2026, plus every available completed November 4 game. This is an expanding-state evaluation, not a random train/test split. The trial does not fit a calibration transform on its test outcomes.','',
        '| Sport | Historical games | Eligible holdout games | Simulated holdout games |',
        '|---|---:|---:|---:|']
    for sport,value in data['inventory'].items():
        lines.append(f'| {sport.upper()} | {value["history_games"]:,} | {value["eligible_games"]:,} | {value["evaluated_games"]:,} |')
    lines+=['','The following comparisons use identical contracts and outcomes. A negative delta favors the engine. The interval resamples whole games and gives each game equal weight after averaging its contracts. “Selected” means saved forecasts from the selected production family; “predecessor” is explicitly different from the current empirical NBA distribution. CFB comparisons, when available, use the existing blended research challenger and are labeled accordingly. Missing comparisons remain missing.','',
        '| Sport / market | Paired contracts | Games | Engine log loss | Baseline log loss | Game-weighted delta [95% interval] | Baseline |',
        '|---|---:|---:|---:|---:|---|---|']
    for key,value in sorted(comparisons.items()):
        pair=value['paired']
        if not pair['n']:
            continue
        ci=pair['ci95']
        lines.append(f'| {key} | {pair["n"]:,} | {pair["game_clusters"]} | {number(value["paired_engine"]["log_loss"])} | {number(value["baseline"]["log_loss"])} | {number(pair["delta_log_loss"])} [{number(ci[0])}, {number(ci[1])}] | {", ".join(value["baseline_kinds"])} |')
    lines+=['','The engine also emits diagnostic synthetic ladders for all game-line families and supported player stats. These are useful for detecting tail failure and coherence problems. They are not evidence that those lines were actually offered, executable or profitable. Detailed log loss, Brier scores and tails by sport/market are in results.json.','',
        'Tail checks use buckets beginning at 85%, 90%, 95%, 97% and 99%. The table below uses paired engine forecasts only. Each bucket keeps one deterministic contract per game so dozens of correlated rungs cannot masquerade as independent trials. The Wilson bounds are descriptive screening evidence; they are not a substitute for a held-out, point-in-time offered-contract certification set.','',
        '| Sport / market | Bucket | Distinct games | Claimed p | Hit rate | Wilson lower |',
        '|---|---|---:|---:|---:|---:|']
    for key,value in sorted(comparisons.items()):
        for q,tail in value['paired_engine']['tails'].items():
            if tail['games']:
                lines.append(f'| {key} | {float(q):.0%}+ | {tail["games"]} | {number(tail["mean_p"],True)} | {number(tail["hit_rate"],True)} | {number(tail["wilson"][0],True)} |')
    pair=nov['paired'];ci=pair['ci95']
    lines+=['','The November 4 replay reads the exact immutable leg definitions and frozen ticket probabilities. It uses the archived pregame production roster/mean exports saved with the November 4 work, never a current roster reconstructed from the outcome. Replay rows retain repeated exposure across tickets; performance statistics deduplicate the exact ticker. Same-game probabilities are saved separately, rather than multiplying marginals within a game.','',
        f'The replay grades {nov["unique_graded"]} unique contracts. Engine log loss is {number(nov["engine"]["log_loss"])} versus {number(nov["production"]["log_loss"])} for the frozen production/ticket forecasts. The game-weighted difference is {number(pair["delta_log_loss"])}'+(f' [{number(ci[0])}, {number(ci[1])}].' if ci else '.'),
        f'Replay row statuses: {json.dumps(nov["statuses"],sort_keys=True)}. Unsupported identities or ambiguous settlement are recorded as unsupported; missing official player boxes remain pending, never graded as losses or wins.','',
        'Material limits remain. Historical rosters are inferred from earlier appearances and lack a complete timestamped availability archive. Scratch/play probabilities and college/rookie opportunity priors are not certified. Older NHL boxes were pruned: official PBP finals/identities and retained SOG/points outcomes remain, but true historical TOI is missing and the retained prior-only TOI estimate is explicitly imputed. Basketball score allocation is approximate and does not simulate every shot/rebound event. Football uses a drive proxy with simplified overtime, special teams and nonnegative yardage. NHL goalie confirmation, empty-net tactics and special teams need further validation. Supplied context fields are supported, but missing weather/QB/goalie confirmations are not silently manufactured.','',
        'Some current NBA empirical families do not have a matching saved historical probability array. Their NB predecessor is reported separately; November 4 uses the actual frozen ticket model probabilities. No win over a predecessor is sufficient to replace the current distribution. There is no independently measured CLV for these engine forecasts, and no tail bucket is admitted. Full joint probabilities also need held-out combination-level calibration before production use.','',
        'The package contains a shared research adapter for megaparlay, lockalts and coinflip. It groups legs by game, calls engine.price(game_id, legs), and multiplies across games only under an explicit cross-game independence assumption. Its default certification requirement rejects round 1. See README.md for a runnable example and settlement conventions.','',
        'The inherited validation suite had 15 targeted tests, covering all five sports, score/yardage/touchdown conservation, nested and contradictory rungs, duplicate legs, DNP voids, integer pushes, parameter uncertainty, timing rejection, market surfaces, immutable arrays and the builder admission gate. The completion sample uses 10,000 screening simulations for each evaluated game; its joints and high-tail forecasts are not high-precision admission evidence. Public round-2 pricing uses at least 100,000 shared draws.','',
        f'Evidence directory: `{directory.relative_to(HERE)}`. `results.json` contains per-family log loss/Brier/tails and baseline provenance; `predictions.json.gz` contains scored rows; `nov4_replay.json` contains exact-leg statuses; `nov4_same_game_joints.json` contains game groups; `nov4_games.json` provides replayable timestamped inputs; `promotion.json` is the machine-readable no-promotion decision; `input_manifest.json` hashes file inputs. Database reads use read-only connections.','',
        'All writes and the local commit are limited to research/engine. No push, bet, order, RFQ, frozen-list edit, real-bet-data edit, data deletion, server restart or recorder restart was performed.']
    if data['notes']:
        lines+=['','Input/comparison exceptions:']+['- '+s for s in data['notes']]
    (HERE/'REPORT.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);report(p.parse_args().directory)
