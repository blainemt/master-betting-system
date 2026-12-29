"""Recover a hash-linked recipe without changing an existing forecast ledger.

Replays CBB from saved feature slices and NBA/NFL from saved team-score means.
The latter is an arithmetic replay, not a reconstruction of historical inputs.
There are no network, registry, order or service-control calls.
"""
import argparse
import hashlib
import importlib.metadata
import json
import math
from pathlib import Path
import subprocess
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, PT, digest, now, read, stamp, write
from research.megaparlay.grade_forward import verify_ledger

HANDOFF = 'b8deb90'
CAPTURE = ROOT/'research/overnight_nov3/megaparlay_round_1/capture_nov5'
CBB = ROOT/'research/overnight_nov3/cbb_round_4'
CBB3 = CBB.parent/'cbb_round_3'
TEAM_ARTIFACT = ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'
PROTOCOL = ROOT/'research/overnight_nov3/megaparlay_round_4/PROTOCOL.md'


def identity(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'),
                                    allow_nan=False).encode()).hexdigest()


def anchored_file(path, ref=HANDOFF):
    """Check current bytes against an explicitly identified prior handoff."""
    path = Path(path).resolve()
    relative = str(path.relative_to(ROOT))
    blob = subprocess.run(['git', 'show', ref+':'+relative], cwd=ROOT,
                          check=True, capture_output=True).stdout
    expected = hashlib.sha256(blob).hexdigest()
    if digest(path) != expected:
        raise ValueError('Recipe input differs from committed handoff: '+relative)
    return dict(path=relative, sha256=expected, prior_handoff=ref)


def match_forecasts(rows, scored):
    by_ticker = {}
    for r in scored:
        if r['ticker'] in by_ticker:
            raise ValueError('Duplicate scored ticker')
        by_ticker[r['ticker']] = r
    fields = ('ticker', 'event', 'game_id', 'sport', 'market', 'kind', 'selection',
              'line', 'p', 'raw_p', 'probability_source', 'model_version')
    selected = {}
    for row in rows:
        source = by_ticker.get(row['ticker'])
        if source is None or any(row.get(k) != source.get(k) for k in fields):
            raise ValueError('Original forecast does not match source probability/contract')
        selected[row['ticker']] = source
    return selected


def check_replay(row, p, raw):
    if not all(math.isfinite(x) and 0 < x < 1 for x in (p, raw, row['p'], row['raw_p'])) or (
            abs(p-row['p']) > 1e-12 or abs(raw-row['raw_p']) > 1e-12):
        raise ValueError('Exact recipe did not reproduce original probability: '+row['ticker'])
    return dict(replayed_p=float(p), replayed_raw_p=float(raw), p_absolute_error=abs(p-row['p']),
                raw_p_absolute_error=abs(raw-row['raw_p']))


def reconstruct(rows, selected, native):
    """Read only a date slice of small feature panels; no raw-cache loads."""
    from models.sport_priors.team_scores import score_samples, masses, calibrated_masses
    from research.megaparlay.score import college_predictions
    # college_predictions imports the original retained CBB pipeline.
    days = sorted({stamp(r['start_utc']).astimezone(PT).date().isoformat()
        for r in rows if r['sport'] == 'cbb'})
    predictions = {day: college_predictions(day) for day in days}
    from score_kalshi import resolve_game, contract_probability
    team_artifacts = read(TEAM_ARTIFACT)
    recipes, bindings, snapshots = {}, [], {}
    cbb_artifact = read(CBB/'evaluation/paper_calibration.json')
    import pandas as pd
    prior = pd.read_parquet(CBB3/'features_final/equal_weight.parquet',
        columns=['game_day', 'season', 'final'], filters=[('season', 'in', [2024, 2025, 2026])])
    cbb_cutoff = str(prior.loc[prior.final, 'game_day'].max())
    implementation = {str(p.relative_to(ROOT)): digest(p) for p in [
        ROOT/'research/megaparlay/score.py', ROOT/'models/sport_priors/team_scores.py',
        ROOT/'models/sport_priors/core.py', ROOT/'research/cbb/model.py',
        ROOT/'research/cbb/score_kalshi.py', CBB/'absence_experiment.py',
        CBB3/'recency_experiment.py', CBB.parent/'cbb_round_2/season_stage.py']}
    for row in rows:
        source = selected[row['ticker']]
        if row['sport'] == 'cbb':
            day = source['day']
            game = resolve_game(row['event'], [native[row['ticker']]], predictions[day])
            p, family = contract_probability(native[row['ticker']], game)
            if family != row['market'] or 'cbb:'+str(game.game_id) != row['game_id']:
                raise ValueError('Reconstructed CBB contract/game mapping changed')
            recipe = dict(version='cbb-round4-retained-absence-mean;equal-margin;decay60-total',
                artifact_path=str((CBB/'evaluation/paper_calibration.json').relative_to(ROOT)),
                artifact_sha256=digest(CBB/'evaluation/paper_calibration.json'),
                artifact_scope='incumbent_calibrations + absence_calibration',
                fitted_parameters=cbb_artifact,
                training_seasons=cbb_artifact['absence_calibration']['training_seasons'],
                calibration_seasons=cbb_artifact['absence_calibration']['training_seasons'],
                derived_training_max_event_day=cbb_cutoff, derived_calibration_max_event_day=cbb_cutoff,
                cutoff_definition='Max completed game day in the saved fitting-season feature panel, not an observed publication time.',
                replay_level='saved_feature_panels_to_native_contract',
                raw_challenger_available=False,
                raw_p_definition='Original scorer copied the already calibrated retained CBB p; not an uncalibrated forecast.')
            inputs = {k: game[k].item() if hasattr(game[k], 'item') else game[k]
                for k in ('raw_margin', 'raw_total', 'min_games', 'home_missing_share',
                          'away_missing_share', 'mean_margin', 'sd_margin', 'mean_total', 'sd_total')}
            raw = p
        elif row['sport'] in ('nba', 'nfl'):
            art = team_artifacts[row['sport']]
            if max(art['training_cutoff'], art['calibration_cutoff']) >= source['day']:
                raise ValueError('Fitted artifact reaches forecast date')
            sim = score_samples([source['home_mean'], source['away_mean']], art)
            kind = row['kind']
            if kind == 'TOTAL':
                kw = dict(selection='over')
            elif kind == 'TEAM_TOTAL':
                side = 'home' if source['team'] == source['home_team'] else 'away'
                if source['team'] != source[side+'_team']:
                    raise ValueError('Team-total identity mismatch')
                kw = dict(selection='over', team=side)
            else:
                raise ValueError('Unimplemented team-score replay family')
            raw_masses = masses(sim, kind, row['line'], **kw)
            raw = raw_masses['win']
            p = calibrated_masses(raw_masses, art['calibrators'][kind])['win']
            recipe = dict(version=art['version']+';paired-integer-residuals;frozen-CDF',
                sport=row['sport'], market=kind, artifact_path=str(TEAM_ARTIFACT.relative_to(ROOT)),
                artifact_sha256=digest(TEAM_ARTIFACT), artifact_scope=row['sport'],
                fitted_parameters=art, training_cutoff=art['training_cutoff'],
                calibration_cutoff=art['calibration_cutoff'], calibration_parameters=art['calibrators'][kind],
                residual_pairs=len(art['residual_pairs']),
                replay_level='original_frozen_means_to_native_contract',
                raw_challenger_available=True,
                raw_p_definition='Jeffreys-smoothed masses before the frozen monotone CDF map.',
                limitation='Does not reconstruct prior raw-history availability or parameter uncertainty. Residual pairs are not 100000 independent simulations.')
            inputs = dict(home_mean=source['home_mean'], away_mean=source['away_mean'],
                history_max_event_day=source['features_asof'], home_team=source['home_team'],
                away_team=source['away_team'], team=source['team'])
        else:
            raise ValueError('Missing exact recipe adapter')
        recipe['implementation_sha256'] = implementation
        rid = identity(recipe)
        recipes[rid] = recipe
        replay = check_replay(row, p, raw)
        snapshots[row['ticker']] = dict(native_definition=native[row['ticker']], inputs=inputs)
        bindings.append(dict(forecast_id=row['forecast_id'], ticker=row['ticker'],
            game_id=row['game_id'], policy=row['policy'], sport=row['sport'], market=row['market'],
            selection=row['selection'], probability_source=row['probability_source'],
            original_model_version=row.get('model_version'), recovered_recipe_id=rid,
            incumbent_p=row['p'], raw_p=row['raw_p'],
            raw_challenger_available=recipe['raw_challenger_available'],
            original_decision_probability_unchanged=True,
            observed_max_input_or_publication_timestamp=None,
            input_timing_status='Not established by this arithmetic replay; generation time and event date are distinct.',
            **replay))
    return recipes, bindings, snapshots


def run(ledger, lock_path, out):
    ledger, out = Path(ledger), Path(out)
    if out.exists():
        raise ValueError('Use a new receipt directory')
    protocol, rows = verify_ledger(ledger, read(lock_path))
    source_checks = {}
    for name, expected in protocol['artifacts'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Original source artifact changed: '+name)
        source_checks[name] = expected
    review_path = next(ROOT/p for p in protocol['artifacts'] if p.endswith('/review.json'))
    review = read(review_path)
    score_dir = ROOT/review['source']
    for name, expected in review['source_hashes'].items():
        if digest(ROOT/name) != expected:
            raise ValueError('Original review input changed: '+name)
        source_checks[name] = expected
    original_score = read(score_dir/'scored.json.gz')
    # Prices were refreshed, but model p and native identities were not replaced.
    selected = match_forecasts(rows, original_score)
    del original_score
    native_fields = ('ticker', 'event_ticker', 'title', 'yes_sub_title', 'floor_strike',
                     'cap_strike', 'strike_type', 'rules_primary')
    native = {r['ticker']: {k: r.get(k) for k in native_fields}
              for r in read(CAPTURE/'markets.json.gz') if r['ticker'] in selected}
    if set(native) != set(selected):
        raise ValueError('Missing original native definitions')
    paths = [TEAM_ARTIFACT, CBB/'evaluation/paper_calibration.json', CBB/'features/rotation.parquet',
        CBB3/'features_final/equal_weight.parquet', CBB3/'features_final/decay_60d.parquet',
        ROOT/'research/megaparlay/score.py', ROOT/'research/megaparlay/prepare.py',
        ROOT/'models/sport_priors/team_scores.py', ROOT/'models/sport_priors/core.py',
        ROOT/'research/cbb/model.py', ROOT/'research/cbb/score_kalshi.py',
        CBB/'absence_experiment.py', CBB/'cbb4_common.py', CBB3/'recency_experiment.py',
        CBB3/'cbb3_common.py', CBB.parent/'cbb_round_2/season_stage.py']
    anchored = [anchored_file(p) for p in paths]
    recipes, bindings, snapshots = reconstruct(rows, selected, native)
    # Detect changes by concurrent writers during the replay as well.
    for r in anchored:
        if digest(ROOT/r['path']) != r['sha256']:
            raise ValueError('Recipe changed during replay')
    created = now()
    write(out/'recipes.json', recipes)
    write(out/'bindings.json', bindings)
    write(out/'replay_inputs.json', snapshots)
    artifact_files = ('recipes.json', 'bindings.json', 'replay_inputs.json')
    result = dict(marker='megaparlay_round_4', created_at=created,
        original_decision_asof=protocol['decision_asof'],
        linked_ledger=str(ledger), original_ledger_sha256={n: digest(ledger/n)
            for n in ('protocol.json', 'forecasts.json')}, original_lock_sha256=digest(lock_path),
        analysis_frozen_before_all_games=stamp(created) < min(stamp(r['start_utc']) for r in rows),
        rows=len(rows), physical_games=len({r['game_id'] for r in rows}),
        unique_native_contracts=len(selected), exact_probability_matches=len(bindings),
        max_probability_error=max(r['p_absolute_error'] for r in bindings),
        recipe_count=len(recipes), raw_challenger_records=sum(r['raw_challenger_available'] for r in bindings),
        raw_challenger_physical_games=len({r['game_id'] for r in bindings if r['raw_challenger_available']}),
        original_missing_model_versions=sum(r.get('model_version') is None for r in rows),
        recovered_binding_status='Arithmetic reconstruction linked later; original rows are unchanged.',
        observed_input_timestamp_complete=False, sources=source_checks, prior_handoff_files=anchored,
        artifact_sha256={name: digest(out/name) for name in artifact_files},
        audit_code_sha256=digest(__file__), evaluation_code_sha256=digest(Path(__file__).with_name('compare_forward.py')),
        protocol_sha256=digest(PROTOCOL), packages={n: importlib.metadata.version(n)
            for n in ('numpy', 'scipy', 'pandas', 'pyarrow')},
        promotion=False, certified=False, stake_dollars=0, orders=0, rfqs=0,
        honest_hit_probability=None, clv=None,
        limitations=['No observed maximum input/publication timestamp recovered.',
            'A recipe hash or exact replay is not selected-leg calibration or model promotion.',
            'The same physical games overlap other policies and streams.',
            'No fills, fees, joint-ticket probability or operational certificates are established.'])
    write(out/'receipt.json', result)
    print({k: result[k] for k in ('rows', 'physical_games', 'exact_probability_matches',
          'max_probability_error', 'recipe_count', 'analysis_frozen_before_all_games')}, flush=True)
    return result


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--ledger', required=True)
    ap.add_argument('--lock', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    run(a.ledger, a.lock, a.out)
