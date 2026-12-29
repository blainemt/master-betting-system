"""Collect and seal a recipe-bound, zero-stake NBA/NHL forward panel.

Public GETs only. No operational registry, betting or service-control calls.
The historical cache is streamed one source file at a time and snapshotted.
"""
import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from research.megaparlay.common import ROOT, digest, now, read, stamp, write
from research.megaparlay.forward import POLICIES, seal
from research.megaparlay.forward_recipe import identity
from research.megaparlay.grade_forward import verify_ledger
from research.megaparlay.paper_scope import SCOPE

ARTIFACT = ROOT/'research/catchup_recovery_2026_11_03/game_model_artifacts_v2.json'
PROTOCOL = ROOT/'research/overnight_nov3/megaparlay_round_5/PROTOCOL.md'
FAMILIES = {'GAME': 'ML', 'SPREAD': 'SPREAD', 'TOTAL': 'TOTAL', 'TEAMTOTAL': 'TEAM_TOTAL'}
PANEL_SCOPE = 'nov6-nba-nhl-ml-and-half-integer-game-lines-v1'


def source_json(path, manifest):
    raw = path.read_bytes()
    manifest.append(dict(path=str(path.relative_to(ROOT)), sha256=hashlib.sha256(raw).hexdigest()))
    return json.loads(raw)


def snapshot_history(days):
    """Match incumbent loaders' game selection/deduplication, without player rows."""
    from research.megaparlay.score import canon
    games = {'nba': {}, 'nhl': {}}
    manifest = []
    paths = list((ROOT/'data/raw/nba_v2/scoreboard').glob('*.json'))
    paths += list((ROOT/'data/raw/nba_v2/scoreboard_updates').glob('*.json'))
    paths += list((ROOT/'data/raw/games_v2').glob('espn_nba_*.json'))
    for path in sorted(paths):
        for e in source_json(path, manifest).get('events', []):
            c = e['competitions'][0]
            if not c.get('status', e.get('status', {})).get('type', {}).get('completed') or e.get('season', {}).get('type') not in (2, 3):
                continue
            cs = {r['homeAway']: r for r in c['competitors']}
            if set(cs) != {'home', 'away'}:
                continue
            day = stamp(e['date']).astimezone(ZoneInfo('America/New_York')).date().isoformat()
            if day >= min(days):
                continue
            gid = str(e['id'])
            games['nba'][gid] = dict(gid=gid, date=day, season=int(e['season']['year'])-1,
                home=canon(cs['home']['team']['abbreviation']), away=canon(cs['away']['team']['abbreviation']),
                home_score=float(cs['home']['score']), away_score=float(cs['away']['score']))
    for folder in ('data/raw/nhl_v2/box', 'data/raw/nhl_box'):
        for path in sorted((ROOT/folder).glob('*.json')):
            d = source_json(path, manifest)
            if not (d.get('playerByGameStats') and d.get('gameDate') and d.get('gameState') in ('OFF', 'FINAL')) or d['gameDate'] >= min(days):
                continue
            gid = str(d['id'])
            games['nhl'][gid] = dict(gid=gid, date=d['gameDate'], season=int(gid[:4]),
                home=canon(d['homeTeam']['abbrev']), away=canon(d['awayTeam']['abbrev']),
                home_score=d['homeTeam']['score'], away_score=d['awayTeam']['score'])
    return {s: sorted(g.values(), key=lambda r: (r['date'], r['gid'])) for s, g in games.items()}, manifest


def capture(days, out):
    from research.megaparlay.capture import PublicClient, SPORT_PATHS
    client = PublicClient()
    col, _ = client.get('/multivariate_event_collections/KXMVECROSSCATEGORY-R')
    observed = now()
    write(out/'collection.json.gz', dict(observed_at=observed, payload=col))
    assoc = {e['ticker']: e for e in col['multivariate_contract']['associated_events']}
    for sport in ('nba', 'nhl'):
        for day in days:
            payload, _ = client.get('https://site.api.espn.com/apis/site/v2/sports/'+SPORT_PATHS[sport]+'/scoreboard',
                                    dates=day.replace('-', ''), limit=1000)
            write(out/f'espn_{sport}_{day}.json.gz', dict(observed_at=now(), payload=payload))
    markets = {}
    scans = []
    for sport in ('nba', 'nhl'):
        for suffix in FAMILIES:
            series = 'KX'+sport.upper()+suffix
            pages, total, retained = 0, 0, 0
            for payload, _ in client.pages('/markets', 'markets', series_ticker=series, status='open', limit=1000):
                pages += 1
                # Receipt completion, rather than request start, bounds input possession.
                observed = now()
                for m in payload['markets']:
                    total += 1
                    from research.megaparlay.common import event_day
                    day = event_day(m['ticker'])
                    if day not in days:
                        continue
                    if m['ticker'] in markets:
                        raise ValueError('Duplicate native ticker during capture')
                    retained += 1
                    markets[m['ticker']] = dict(m, _slate_day=day, _sport=sport,
                        _capture_utc=observed, _combo_rules=assoc.get(m['event_ticker']))
            scans.append(dict(series=series, pages=pages, scanned=total, retained=retained, exhausted_cursor=True))
    write(out/'markets.json.gz', list(markets.values()))
    write(out/'receipts.json', client.receipts)
    write(out/'scan.json', dict(series=scans, completed_at=now(),
        note='Eight scoped game-line series only; no claim of full sports coverage.'))
    return list(markets.values())


def recipe_for(sport, art, implementation):
    return dict(version=art['version']+';paired-integer-residuals;frozen-CDF', sport=sport,
        fitted_parameters=art, artifact_sha256=digest(ARTIFACT), artifact_scope=sport,
        training_cutoff=art['training_cutoff'], calibration_cutoff=art['calibration_cutoff'],
        implementation_sha256=implementation, raw_challenger_available=True,
        uncertainty='Empirical outcome residuals only; no parameter simulation or operational certificate.')


def score_contract(m, g, features, art, recipe_id, observed_at, snapshot_sha, generated):
    from models.sport_priors.team_scores import means, score_samples, masses, calibrated_masses
    from research.megaparlay.score import team_selection
    kind = FAMILIES[m['ticker'].split('-')[0].removeprefix('KX'+m['_sport'].upper())]
    if kind == 'ML':
        if m.get('floor_strike') is not None:
            raise ValueError('moneyline_has_numeric_strike')
        line = None
    else:
        try:
            line = float(m['floor_strike'])
        except (ValueError, TypeError, KeyError):
            raise ValueError('missing_numeric_strike')
        if not math.isfinite(line) or m.get('strike_type') != 'greater' or not math.isclose(line % 1, .5, abs_tol=1e-10):
            raise ValueError('requires_greater_half_integer_strike')
    chosen = 'over' if kind == 'TOTAL' else team_selection(m, g)
    if chosen is None:
        raise ValueError('team_selection_unresolved')
    kw = dict(selection='over' if kind in ('TOTAL', 'TEAM_TOTAL') else chosen)
    if kind == 'TEAM_TOTAL':
        kw['team'] = chosen
    mu = means(features, art)
    mm = masses(score_samples(mu, art), kind, -line if kind == 'SPREAD' else (line or 0), **kw)
    if mm['push'] != 0:
        raise ValueError('nonbinary_probability_mass')
    pp = calibrated_masses(mm, art['calibrators'][kind])
    return dict(ticker=m['ticker'], event=m['event_ticker'], game_id=m['_sport']+':'+g['event_id'],
        game=g['game'], sport=m['_sport'], kind=kind, market=kind, selection='yes', line=line,
        player='Game line', team=g[chosen] if chosen in ('home', 'away') else g['away']+'/'+g['home'],
        leg=m.get('yes_sub_title') or m.get('title'), start_utc=g['start_utc'], p=pp['win'],
        raw_p=mm['win'], price=float(m.get('yes_ask_dollars') or 0),
        ask_size=float(m.get('yes_ask_size_fp') or 0), status=m.get('status'),
        combo_eligible=m.get('_combo_rules') is not None, captured_at=m['_capture_utc'],
        model_generated=generated, model_version=recipe_id, recipe_id=recipe_id,
        probability_source='joint-team-scores-recovery-v1 frozen 2024 CDF',
        probability_available_after=observed_at, input_observed_at=observed_at,
        input_snapshot_sha256=snapshot_sha, feature_snapshot=dict(features),
        score_selection=kw, model_mean=mu, raw_masses=mm,
        certified=False, paper_only=True, stake_dollars=0, result=None)


def replay(rows, recipes):
    from models.sport_priors.team_scores import means, score_samples, masses, calibrated_masses
    errors = []
    for r in rows:
        rec = recipes[r['recipe_id']]
        if identity(rec) != r['recipe_id'] or r['model_version'] != r['recipe_id']:
            raise ValueError('Recipe identity mismatch')
        art = rec['fitted_parameters']
        mu = means(r['feature_snapshot'], art)
        mm = masses(score_samples(mu, art), r['kind'], -r['line'] if r['kind'] == 'SPREAD' else (r['line'] or 0),
                    **r['score_selection'])
        p = calibrated_masses(mm, art['calibrators'][r['kind']])['win']
        error = max(abs(p-r['p']), abs(mm['win']-r['raw_p']))
        if error > 1e-12:
            raise ValueError('Saved inputs do not reproduce forecast')
        errors.append(error)
    return dict(rows=len(rows), max_absolute_probability_error=max(errors, default=0))


def run(days, out):
    from models.sport_priors.team_scores import panel
    from research.megaparlay.score import schedule, match_game
    out = Path(out)
    if out.exists():
        raise ValueError('Use a fresh panel directory')
    if any(day <= datetime.now(timezone.utc).astimezone(ZoneInfo('America/Los_Angeles')).date().isoformat() for day in days):
        raise ValueError('This panel requires future PT dates')
    implementation_paths = [Path(__file__), Path(__file__).with_name('forward.py'), Path(__file__).with_name('paper_scope.py'),
        Path(__file__).with_name('score.py'), Path(__file__).with_name('grade_forward.py'),
        Path(__file__).with_name('review_panel.py'), Path(__file__).with_name('compare_forward.py'),
        Path(__file__).with_name('common.py'), Path(__file__).with_name('capture.py'),
        Path(__file__).with_name('forward_recipe.py'),
        ROOT/'models/sport_priors/team_scores.py', ROOT/'models/sport_priors/core.py']
    hashes = {str(p.resolve().relative_to(ROOT)): digest(p) for p in implementation_paths}
    art_raw = ARTIFACT.read_bytes()
    artifacts = json.loads(art_raw)
    artifact_hash = hashlib.sha256(art_raw).hexdigest()
    histories, sources = snapshot_history(days)
    write(out/'history.json.gz', histories)
    write(out/'history_sources.json.gz', sources)
    snapshot_sha = digest(out/'history.json.gz')
    history_observed = now()
    write(out/'history_receipt.json', dict(observed_at=history_observed, normalized_sha256=snapshot_sha,
        source_manifest_sha256=digest(out/'history_sources.json.gz'),
        games={s: len(rr) for s, rr in histories.items()},
        latest_dates={s: max((r['date'] for r in rr), default=None) for s, rr in histories.items()},
        original_input_publication_times=None,
        note='Actual snapshot possession before future games; historical source publication clocks are unknown.'))
    markets = capture(days, out/'capture')
    schedules = schedule(out/'capture', days)
    observed_at = now()
    input_files = [out/'history.json.gz', out/'history_receipt.json']
    input_files += [out/'capture'/f'espn_{sport}_{day}.json.gz' for sport in ('nba', 'nhl') for day in days]
    write(out/'input_receipt.json', dict(observed_at=observed_at, artifact_sha256=artifact_hash,
        inputs_sha256={str(p.relative_to(out)): digest(p) for p in input_files},
        original_publication_times=None,
        note='Actual completion bound on possession of the exact feature inputs and fitted bytes.'))
    recipes, features = {}, {}
    for sport in ('nba', 'nhl'):
        art = artifacts[sport]
        if max(art['training_cutoff'], art['calibration_cutoff']) >= min(days):
            raise ValueError('Fitted artifact reaches forecast date')
        rec = recipe_for(sport, art, hashes)
        rid = identity(rec)
        recipes[rid] = rec
        for day in days:
            targets = [dict(gid=g['event_id'], date=day, season=g['season'], home=g['home'], away=g['away'],
                           home_score=None, away_score=None) for g in schedules[sport] if g['day'] == day]
            for f in panel(histories[sport]+targets, sport):
                if f['date'] == day:
                    features[sport, str(f['gid'])] = (f, art, rid)
    generated = now()
    rows, rejected = [], []
    for m in markets:
        try:
            g = match_game(m, m['_sport'], schedules)
            if not g:
                raise ValueError('schedule_mapping_unresolved')
            if g['state'] != 'pre':
                raise ValueError('schedule_not_pregame')
            f, art, rid = features[m['_sport'], g['event_id']]
            rows.append(score_contract(m, g, f, art, rid, observed_at, snapshot_sha, generated))
        except (ValueError, KeyError) as ex:
            rejected.append(dict(ticker=m['ticker'], reason=str(ex)))
    if digest(ARTIFACT) != artifact_hash or any(digest(ROOT/p) != h for p, h in hashes.items()):
        raise ValueError('Model implementation or fitted artifact changed during capture')
    write(out/'recipes.json', recipes)
    write(out/'scored.json.gz', rows)
    write(out/'score_rejections.json', rejected)
    replication = replay(rows, recipes)
    asof = datetime.now(timezone.utc)
    forecasts, rejections, n = seal(rows, asof, None)
    # Bind reproducibility fields excluded from the older sampler's document shape.
    scored = {r['ticker']: r for r in rows}
    for r in forecasts:
        r['score_selection'] = scored[r['ticker']]['score_selection']
        r['kind'] = scored[r['ticker']]['kind']
    sealed_at = now()
    protocol = dict(marker='megaparlay_round_5', decision_asof=asof.isoformat(), sealed_at=sealed_at,
        date=days, policies=list(POLICIES), forecasts=len(forecasts), candidate_rows=n,
        independent_games=len({r['game_id'] for r in forecasts}), rejections=dict(rejections),
        panel_scope=PANEL_SCOPE, paper_eligibility_scope=SCOPE, implementation_sha256=hashes,
        protocol_sha256=digest(PROTOCOL), code_sha256=digest(__file__),
        artifacts={str(p): digest(p) for p in (out/'recipes.json', out/'scored.json.gz', out/'score_rejections.json',
            out/'history.json.gz', out/'history_receipt.json', out/'input_receipt.json',
            out/'capture/markets.json.gz', out/'capture/scan.json', out/'capture/receipts.json')},
        paper_only=True, certified=False, stake_dollars=0, orders=0, rfqs=0,
        comparison='Raw versus frozen-CDF on the identical selected binary outcome; cohorts stay separate by policy/sport/market/side/recipe.',
        publication_clocks_known=False, honest_hit_probability=None, clv=None, promoted=False)
    write(out/'forecasts.json', forecasts)
    write(out/'protocol.json', protocol)
    lock = dict(marker='megaparlay_round_5', locked_at=now(), original_ledger=str(out),
        sha256={name: digest(out/name) for name in ('protocol.json', 'forecasts.json')})
    if forecasts:
        verify_ledger(out, lock)
        replay(forecasts, recipes)
    write(out/'lock.json', lock)
    old = read(ROOT/'research/overnight_nov3/megaparlay_round_2/forward_nov5/forecasts.json')
    result = dict(marker='megaparlay_round_5', created_at=now(), captured=len(markets), scored=len(rows),
        score_rejections=dict(Counter(r['reason'] for r in rejected)), numerical_candidates=n,
        policy_records=len(forecasts), physical_games=protocol['independent_games'],
        by_sport=dict(Counter(r['sport'] for r in forecasts)),
        by_market=dict(Counter(r['market'] for r in forecasts)),
        overlap_prior_nov5_games=sorted({r['game_id'] for r in forecasts} & {r['game_id'] for r in old}),
        exact_replay=replication, locked_ledger_sha256=digest(out/'lock.json'),
        recipes=len(recipes), input_publication_times=None, promoted=False, certified=0,
        stake_dollars=0, honest_hit_probability=None, clv=None,
        limitations=['A single future date cannot certify selected tails.',
            'Original historical publication clocks are unknown; snapshots prove possession now only.',
            'The incumbent ignores fresh injury/goalie/lineup information and parameter uncertainty.',
            'No Dabble offer, combo execution, fees, fills, ROI or joint probability evidence.'])
    write(out/'summary.json', result)
    print({k: result[k] for k in ('captured', 'scored', 'numerical_candidates', 'policy_records', 'physical_games', 'exact_replay')}, flush=True)
    return result


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--dates', nargs='+', required=True)
    ap.add_argument('--out', required=True)
    a = ap.parse_args()
    run(sorted(set(a.dates)), a.out)
