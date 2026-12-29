#!/usr/bin/env python3
"""Read-only Dabble grading, with auditable final ESPN evidence and side scorecards.

Usage: python3 research/dabble_tracking/grade_dabble.py --output-dir NEW_DIRECTORY
The default output is data/real_bets, but existing ledger/summary files are never
overwritten. Use --check to reproduce and compare them without writing either.
Add a JSON manifest under slips/ (see existing examples) for each new delivery.
No imports of services, order placement, live models or mutable database helpers.
"""
from __future__ import annotations

import argparse
import collections
import csv
import datetime as dt
from decimal import Decimal, InvalidOperation
import gzip
import hashlib
import io
import json
import math
from pathlib import Path
import re
import sqlite3
import sys
import urllib.request
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from models.grade_evidence import explicit_dnp, matched_rows, statistic
from models.harness import norm_name
from research.dabble_tracking.common import norm_market, side_of

PT = ZoneInfo('America/Los_Angeles')
SPORTS = {'nba': 'basketball/nba', 'nhl': 'hockey/nhl', 'nfl': 'football/nfl',
          'cfb': 'football/college-football', 'mlb': 'baseball/mlb'}
SPECS = {
    'nba': {'points': [('PTS',)], 'rebounds': [('REB',)], 'assists': [('AST',)],
            'threes': [('3PT',)], 'steals': [('STL',)], 'blocks': [('BLK',)],
            'points_rebounds_assists': [('PTS',), ('REB',), ('AST',)],
            'points_rebounds': [('PTS',), ('REB',)],
            'points_assists': [('PTS',), ('AST',)],
            'blocks_steals': [('BLK',), ('STL',)],
            'rebounds_assists': [('REB',), ('AST',)]},
    'nhl': {'points': [('G',), ('A',)], 'goals': [('G',)], 'assists': [('A',)],
            'shots_on_goal': [('S',)], 'saves': [('goalies', 'SV')],
            'blocks': [('BS',)]},
    'nfl': {'receptions': [('receiving', 'REC')], 'reception_yds': [('receiving', 'YDS')],
            'rush_yds': [('rushing', 'YDS')], 'pass_yds': [('passing', 'YDS')],
            'rush_rec_yds': [('rushing', 'YDS'), ('receiving', 'YDS')],
            'pass_rush_yds': [('passing', 'YDS'), ('rushing', 'YDS')],
            'pass_tds': [('passing', 'TD')], 'rush_tds': [('rushing', 'TD')],
            'rec_tds': [('receiving', 'TD')]},
}
# College football uses the same ESPN category/label contract for these stats.
# Keep it explicit: unsupported stats and absent players still stay unresolved.
SPECS['cfb'] = {market: list(specs) for market, specs in SPECS['nfl'].items()}
TD_MARKETS = {'anytime_td', 'rush_tds', 'rec_tds', 'pass_tds'}


def dateof(value):
    try:
        return dt.datetime.fromisoformat(value.replace('Z', '+00:00')).astimezone(PT).date().isoformat()
    except (AttributeError, TypeError, ValueError):
        return None


def pregame(row):
    return decision_timing(row) == 'pregame'


def decision_timing(row):
    """Unknown clocks cannot prove that a recorder appearance preceded tip."""
    shown = aware_instant(row.get('shown_at'))
    start = aware_instant(row.get('start_utc'))
    if shown is None:
        return 'unknown_forecast_clock'
    if start is None:
        return 'unknown_event_start_clock'
    return 'pregame' if shown < start else 'at_or_after_start'


def comp(box):
    return box.get('header', {}).get('competitions', [{}])[0]


def final(box):
    return comp(box).get('status', {}).get('type', {}).get('completed') is True


def digest(data):
    return hashlib.sha256(data).hexdigest()


def finite_native_number(value):
    """Native JSON stats must be numbers; bool/null/text are not zero evidence."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def dumps(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n'


def save_new(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x') as fh:
        fh.write(dumps(value))


def manifest_issues(slip):
    """Structural intake only; missing contract evidence stays in the ledger."""
    if not isinstance(slip, dict):
        return ['manifest must be a JSON object']
    issues = []
    for key in ('slip_id', 'date', 'title'):
        if not isinstance(slip.get(key), str) or not slip[key].strip():
            issues.append(f'{key} must be a nonempty string')
    if isinstance(slip.get('date'), str):
        try:
            if dt.date.fromisoformat(slip['date']).isoformat() != slip['date']:
                raise ValueError('noncanonical date')
        except ValueError:
            issues.append('date must be a valid YYYY-MM-DD Pacific delivery date')
    cohorts = {'delivered', 'offered_variant', 'archived_revision', 'pre_window',
               'ungrouped_candidates', 'ambiguous_delivery'}
    if 'cohort' in slip and (not isinstance(slip['cohort'], str) or slip['cohort'] not in cohorts):
        issues.append('cohort is not a recognized saved-delivery cohort')
    # Legacy candidate archives explicitly retain unknown entry mode.
    if slip.get('mode', 'hedge') not in ('hedge', 'all_in', 'unknown'):
        issues.append('mode must be hedge, all_in or unknown')
    if not isinstance(slip.get('legs'), list) or not slip['legs']:
        return issues + ['legs must be a nonempty list']
    for slot, row in enumerate(slip['legs'], 1):
        if not isinstance(row, dict):
            issues.append(f'slot {slot}: leg must be a JSON object')
            continue
        for key in ('player', 'market', 'side'):
            if not isinstance(row.get(key), str) or not row[key].strip():
                issues.append(f'slot {slot}: {key} must be a nonempty string')
        for key, normalize in (('market', norm_market), ('side', side_of)):
            if isinstance(row.get(key), str) and row[key].strip():
                try:
                    normalize(row[key])
                except ValueError:
                    issues.append(f'slot {slot}: unrecognized {key} {row[key]!r}')
        line = row.get('line')
        if (isinstance(line, bool) or not isinstance(line, (int, float))
                or not math.isfinite(line)):
            issues.append(f'slot {slot}: line must be a finite number')
    return issues


def load_manifests(paths):
    """Read each source once and reject ambiguous intake without skipping rows."""
    if not paths:
        raise ValueError('No manifests selected')
    loaded, errors, seen_paths, seen_ids = [], [], set(), set()
    for supplied in paths:
        path = Path(supplied).resolve()
        if path in seen_paths:
            errors.append(f'{path}: duplicate manifest path')
            continue
        seen_paths.add(path)
        try:
            body = path.read_bytes()
            slip = json.loads(body)
        except (OSError, ValueError, UnicodeError) as ex:
            errors.append(f'{path}: cannot read JSON: {ex}')
            continue
        issues = manifest_issues(slip)
        if issues:
            errors.append(f'{path}: ' + '; '.join(issues))
            continue
        if slip['slip_id'] in seen_ids:
            errors.append(f'{path}: duplicate slip_id {slip["slip_id"]!r}')
            continue
        seen_ids.add(slip['slip_id'])
        source = {'path': str(path.relative_to(ROOT)) if path.is_relative_to(ROOT) else str(path),
                  'sha256': digest(body), 'bytes': len(body), 'slip_id': slip['slip_id'],
                  'cohort': slip.get('cohort', 'delivered'), 'legs': len(slip['legs'])}
        loaded.append((slip, source))
    if errors:
        raise ValueError('Manifest intake rejected; no files were skipped:\n' + '\n'.join(errors))
    return loaded


def wilson(wins, n):
    if not n:
        return [None, None]
    z = 1.959963984540054
    p = wins / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [max(0., center - half), min(1., center + half)]


def break_even(table, n, mode='hedge'):
    """Homogeneous independent per-leg p, including every Hedge partial tier."""
    tiers = table.get(mode, {}).get(str(n))
    if tiers is None:
        return None
    if mode == 'all_in':
        tiers = {'0': tiers}
    lo, hi = 0., 1.
    for _ in range(70):
        p = (lo + hi) / 2
        ev = sum(math.comb(n, int(k)) * p ** (n - int(k)) * (1-p) ** int(k) * v
                 for k, v in tiers.items())
        if ev < 1:
            lo = p
        else:
            hi = p
    return (lo + hi) / 2


def settlement_capability_issue(league, market, period='full_game'):
    """Implementation support, never proof that a venue offers this contract."""
    full_game = market in SPECS.get(league, {}) or (league == 'nfl' and market == 'anytime_td')
    if not full_game:
        return 'unsupported_sport_market'
    if period == '1q':
        if league == 'nba' and market in ('points', 'rebounds'):
            return None
        return 'unsupported_market_period'
    if period != 'full_game':
        return 'unsupported_contract_period'
    return None


def integer_box_cell(value, league, label):
    """Validate native count cells before float conversion or aggregation."""
    if isinstance(value, bool) or not isinstance(value, (str, int, float)):
        return False
    if label == '3PT':
        if not isinstance(value, str) or re.fullmatch(r'[0-9]+-[0-9]+', value) is None:
            return False
        made, attempted = value.split('-')
        return Decimal(made) <= Decimal(attempted)
    try:
        number = Decimal(str(value))
        return (number.is_finite() and number == number.to_integral_value()
                and (number >= 0 or league in ('nfl', 'cfb') and label == 'YDS'))
    except (InvalidOperation, ValueError, OverflowError):
        return False


def supplemental_stat_number(value, league, market):
    """Roster JSON uses native numbers with the same integer/sign stat domain.

    Supplemental threes are a made count, not a native made-attempted cell.
    Only football yardage permits negative integers; every count is nonnegative.
    """
    signed_yards = (league in ('nfl', 'cfb')
                    and market in ('rush_yds', 'pass_yds', 'reception_yds'))
    return (finite_native_number(value)
            and integer_box_cell(value, league, 'YDS' if signed_yards else ''))


def unique_roster_fields(items):
    """A repeated raw category/stat name is unavailable, even if values agree.

    Do not silently choose a copy or combine category fragments. Unrelated
    unique fields remain usable; existing compact caches cannot prove this.
    """
    counts = collections.Counter(item['name'] for item in items)
    return {item['name']: item for item in items if counts[item['name']] == 1}


def boxscore_container_issue(box):
    """Validate player traversal without coercing malformed native containers.

    A bad branch could hide another matching athlete, even on the opponent.
    Missing fields keep the parser's empty defaults; present nulls do not.
    Statistic headers must be string arrays, and non-DNP stats must be arrays.
    This checks shapes, not header/PBP schemas, cell values or column alignment.
    """
    issue = 'malformed_boxscore_containers'
    score = box.get('boxscore', {})
    if not isinstance(score, dict) or not isinstance(score.get('players', []), list):
        return issue
    for team in score.get('players', []):
        if (not isinstance(team, dict) or not isinstance(team.get('team', {}), dict)
                or not isinstance(team.get('statistics', []), list)):
            return issue
        for category in team.get('statistics', []):
            if (not isinstance(category, dict)
                    or not isinstance(category.get('athletes', []), list)):
                return issue
            for row in category.get('athletes', []):
                if (not isinstance(row, dict)
                        or not isinstance(row.get('athlete', {}), dict)):
                    return issue
    # Validate traversal first so its established failure reason retains
    # precedence. Strings/mappings must never be indexed as statistic arrays.
    for team in score.get('players', []):
        for category in team.get('statistics', []):
            for key in ('labels', 'keys'):
                if key in category and (not isinstance(category[key], list)
                        or any(not isinstance(label, str) for label in category[key])):
                    return 'malformed_boxscore_stat_arrays'
            for row in category.get('athletes', []):
                if (not row.get('didNotPlay') and 'stats' in row
                        and not isinstance(row['stats'], list)):
                    return 'malformed_boxscore_stat_arrays'
    return None


def finite_box_statistic(box, league, player, specs):
    """Keep valid ESPN integers, signed yardage and made-attempted threes.

    Validate every applicable component before shared-parser summation. A
    valid duplicate cannot conceal a malformed cell or an ambiguous label.
    """
    if boxscore_container_issue(box):
        return None
    rows = matched_rows(box, league, player)
    for spec in specs:
        for category, row in rows:
            if row.get('didNotPlay') or len(spec) == 2 and category.get('name') != spec[0]:
                continue
            labels = category.get('labels') or category.get('keys') or []
            values = row.get('stats') or []
            if spec[-1] in labels:
                if labels.count(spec[-1]) != 1:
                    return None
                index = labels.index(spec[-1])
                if index >= len(values) or not integer_box_cell(values[index], league, spec[-1]):
                    return None
    try:
        value = statistic(box, league, player, specs)
    except OverflowError:
        return None
    return value if finite_native_number(value) else None


def own_team_td_categories(box, league, player, required):
    """A missing TD row needs native category evidence from this player's team.

    Opponent categories cannot establish a zero. Duplicate team containers or
    categories and absent TD columns do not establish complete evidence either.
    """
    teams = [team for team in box.get('boxscore', {}).get('players', [])
             if matched_rows({'boxscore': {'players': [team]}}, league, player)]
    if len(teams) != 1:
        return False
    for name in required:
        categories = [c for c in teams[0].get('statistics', []) if c.get('name') == name]
        if len(categories) != 1:
            return False
        category = categories[0]
        labels = category.get('labels') or category.get('keys') or []
        if (not isinstance(labels, list) or labels.count('TD') != 1
                or not isinstance(category.get('athletes'), list)):
            return False
    return True


def stat_value(box, league, player, market, period='full_game'):
    if (settlement_capability_issue(league, market, period)
            or boxscore_container_issue(box)):
        return None
    rows = matched_rows(box, league, player)
    if not rows:
        return None
    if period == '1q':
        # Require a complete final PBP and exact athlete ID. Full-game absence
        # never becomes a quarter zero. Reconcile full-game scoring first.
        ids = {str(row['athlete']['id']) for _, row in rows}
        if len(ids) != 1 or not box.get('plays'):
            return None
        pid = next(iter(ids))
        plays = box['plays']
        if any(type(p.get('period', {}).get('number')) is not int
               or p['period']['number'] < 1 for p in plays):
            return None
        if max(p.get('period', {}).get('number', 0) for p in plays) < 4:
            return None
        points = sum(float(p.get('scoreValue') or 0) for p in plays
                     if p.get('scoringPlay') and p.get('participants')
                     and str(p['participants'][0].get('athlete', {}).get('id')) == pid)
        if points != finite_box_statistic(box, league, player, [('PTS',)]):
            return None
        qplays = [p for p in plays if p.get('period', {}).get('number') == 1
                  and p.get('participants')
                  and str(p['participants'][0].get('athlete', {}).get('id')) == pid]
        if market == 'points':
            return sum(float(p.get('scoreValue') or 0) for p in qplays if p.get('scoringPlay'))
        if market == 'rebounds':
            # Complete scoring does not establish complete rebound evidence.
            # Reconcile this player's full-game count before locating 1Q.
            rebounds = [p for p in plays if p.get('participants')
                        and str(p['participants'][0].get('athlete', {}).get('id')) == pid
                        and p.get('type', {}).get('text') in ('Offensive Rebound', 'Defensive Rebound')
                        and 'team rebound' not in p.get('text', '').lower()
                        and 'deadball' not in p.get('text', '').lower()]
            if len(rebounds) != finite_box_statistic(box, league, player, [('REB',)]):
                return None
            return float(sum(p.get('type', {}).get('text') in ('Offensive Rebound', 'Defensive Rebound')
                             and 'team rebound' not in p.get('text', '').lower()
                             and 'deadball' not in p.get('text', '').lower() for p in qplays))
        return None
    if market == 'anytime_td' and league == 'nfl':
        categories = ['rushing', 'receiving', 'kickReturns', 'puntReturns']
        # Missing category rows can mean zero only with participation elsewhere
        # and complete final team categories; passing TDs never count.
        if not own_team_td_categories(box, league, player, categories):
            return None
        result = 0.
        for category in categories:
            if any(c.get('name') == category and not r.get('didNotPlay') for c, r in rows):
                value = finite_box_statistic(box, league, player, [(category, 'TD')])
                if value is None:
                    return None
                result += value
        return result if finite_native_number(result) else None
    value = finite_box_statistic(box, league, player, SPECS.get(league, {}).get(market, [])) if market in SPECS.get(league, {}) else None
    if value is None and league == 'nfl' and market in ('rush_tds', 'rec_tds'):
        cat = 'rushing' if market == 'rush_tds' else 'receiving'
        if (all(c.get('name') != cat for c, _ in rows)
                and any(not r.get('didNotPlay') for _, r in rows)
                and own_team_td_categories(box, league, player, [cat])):
            return 0.
    return value


def requested_espn_athlete_id(row):
    """Explicit ESPN namespaces only; never reinterpret a venue/local player ID."""
    requested = set()
    for key in ('espn_athlete_id', 'native_espn_athlete_id'):
        value = row.get(key)
        if value is None or isinstance(value, str) and not value.strip():
            continue
        if (isinstance(value, bool) or not isinstance(value, (str, int))
                or not re.fullmatch(r'[1-9][0-9]*', str(value).strip())):
            return None, 'invalid_requested_espn_athlete_id'
        requested.add(str(value).strip())
    if len(requested) > 1:
        return None, 'contradictory_requested_espn_athlete_ids'
    return next(iter(requested), None), None


def contract_evidence_issue(row, box):
    """Reject contradictory identities before any stat, DNP or roster fallback.

    Legacy low-level callers and forecast logs retain their full-game default.
    Delivered manifests must explicitly save the period; enrichment preserves
    its absence rather than manufacturing a contract field.
    """
    period = row.get('period', None if row.get('slip_pick') else 'full_game')
    if period is None:
        return 'missing_contract_period'
    if period not in ('full_game', '1q'):
        return 'unsupported_contract_period'
    issue = settlement_capability_issue(row.get('league'), row.get('market'), period)
    if issue:
        return issue
    event = row.get('event_id')
    if not event and row.get('slip_pick'):
        return 'missing_contract_event_id'
    athlete_id, issue = requested_espn_athlete_id(row)
    if issue:
        return issue
    if not box:
        return None
    issue = boxscore_container_issue(box)
    if issue:
        return issue
    if event:
        ids = [box.get('header', {}).get('id'), comp(box).get('id')]
        ids = [str(value) for value in ids if value is not None and str(value).strip()]
        if not ids:
            return 'missing_final_event_id'
        if any(value != str(event) for value in ids):
            return 'final_event_id_mismatch'
    rows = matched_rows(box, row['league'], row['player'])
    if athlete_id:
        if rows:
            ids = {str(r.get('athlete', {}).get('id')).strip() for _, r in rows
                   if r.get('athlete', {}).get('id') is not None}
            if not ids or '' in ids:
                return 'missing_final_athlete_id'
            if ids != {athlete_id}:
                return 'final_athlete_id_mismatch'
    if not rows and any(norm_name(r.get('athlete', {}).get('displayName')) == norm_name(row['player'])
                        for team in box.get('boxscore', {}).get('players', [])
                        for cat in team.get('statistics', []) for r in cat.get('athletes', [])):
        # matched_rows rejects names shared by distinct IDs. That contradiction
        # blocks supplemental recovery even when the saved pick has no ESPN ID.
        return 'ambiguous_final_athlete_identity'
    expected_team = row.get('source_team') or row.get('team')
    # matched_rows rejects ambiguous names across distinct athlete IDs.
    if expected_team and matched_rows(box, row['league'], row['player']):
        teams = {team.get('team', {}).get('abbreviation')
                 for team in box.get('boxscore', {}).get('players', [])
                 if matched_rows({'boxscore': {'players': [team]}}, row['league'], row['player'])}
        if None in teams or not teams:
            return 'missing_player_team_evidence'
        if teams != {expected_team}:
            return 'player_team_mismatch'
    return None


def grade_pick(row, box):
    issue = contract_evidence_issue(row, box)
    if issue:
        return {'result': 'unresolved', 'actual': None, 'reason': issue}
    if not box or not final(box):
        return {'result': 'unresolved', 'actual': None, 'reason': 'missing_final_box'}
    if explicit_dnp(box, row['league'], row['player']):
        return {'result': 'void', 'actual': None, 'reason': 'explicit_DNP'}
    value = stat_value(box, row['league'], row['player'], row['market'], row.get('period', 'full_game'))
    if not finite_native_number(value):
        return {'result': 'unresolved', 'actual': None, 'reason': 'missing_player_or_stat_evidence'}
    if value == row['line']:
        return {'result': 'push', 'actual': value, 'reason': 'tie_drops_out'}
    hit = value > row['line'] if row['side'] == 'more' else value < row['line']
    return {'result': 'win' if hit else 'loss', 'actual': value, 'reason': 'final_box_stat'}


def slim_box(box, include_plays=False):
    c = comp(box)
    out = {'header': {'id': box.get('header', {}).get('id'), 'competitions': [{
        'id': c.get('id'), 'date': c.get('date'), 'status': {'type': {'completed': final(box)}},
        'competitors': [{k: x.get(k) for k in ('id', 'homeAway', 'score', 'team')} for x in c.get('competitors', [])]
    }]}, 'boxscore': {'players': []}}
    malformed = boxscore_container_issue(box)
    if malformed:
        # Keep the evidence failure visible on cache reload. Converting this
        # subtree to empty lists would change both identity and zero evidence.
        out['boxscore'] = box['boxscore']
    for t in ([] if malformed else box.get('boxscore', {}).get('players', [])):
        tnew = {'team': {k: t.get('team', {}).get(k) for k in ('id', 'abbreviation', 'displayName')}, 'statistics': []}
        for cat in t.get('statistics', []):
            cn = {k: cat.get(k) for k in ('name', 'labels', 'keys') if cat.get(k) is not None}
            cn['athletes'] = []
            for r in cat.get('athletes', []):
                rn = {k: r.get(k) for k in ('stats', 'didNotPlay', 'starter', 'reason') if k in r}
                rn['athlete'] = {k: r.get('athlete', {}).get(k) for k in ('id', 'displayName')}
                cn['athletes'].append(rn)
            tnew['statistics'].append(cn)
        out['boxscore']['players'].append(tnew)
    if include_plays:
        out['plays'] = [{k: p[k] for k in ('period', 'participants', 'scoringPlay', 'scoreValue', 'type', 'text') if k in p}
                        for p in box.get('plays', [])]
    return out


class Evidence:
    def __init__(self, allow_network=False):
        self.allow_network = allow_network
        self.boxes = {}
        self.sources = {}
        self.cache = HERE / 'evidence'
        self.cache.mkdir(exist_ok=True)
        self.manifest = self.cache / 'manifest.json'
        self.participation_path = self.cache / 'participation.json'
        self.participation = json.loads(self.participation_path.read_text()) if self.participation_path.exists() else {}
        if self.manifest.exists():
            self.sources = json.loads(self.manifest.read_text())

    def get(self, league, event, period='full_game'):
        if not event:
            return None
        basic_key = f'{league}_{event}'
        key = basic_key + ('_1q' if period == '1q' else '')
        if key in self.boxes:
            return self.boxes[key]
        cached = self.cache / f'{key}.json'
        candidates = [cached, ROOT/f'data/raw/grading/espn_{basic_key}.json',
                      ROOT/f'research/postmortems/final_2026-10-29_work/boxes/{basic_key}.json',
                      ROOT/f'research/codex_review_2026-11-02/evidence/box_{basic_key}.json',
                      ROOT/f'data/raw/nba_v2/summary/{event}.json',
                      ROOT/f'data/nba_1q/summary/{event}.json']
        # The dedicated 1Q cache retains complete PBP.
        if period == '1q':
            candidates.insert(1, ROOT/f'data/nba_1q/summary/{event}.json')
        box, origin, raw = None, None, None
        for path in candidates:
            if not path.exists():
                continue
            content = path.read_bytes()
            obj = json.loads(content)
            if final(obj) and (period != '1q' or obj.get('plays')):
                box, origin, raw = obj, str(path.relative_to(ROOT)), content
                break
        url = f'https://site.api.espn.com/apis/site/v2/sports/{SPORTS[league]}/summary?event={event}'
        if box is None and self.allow_network:
            try:
                with urllib.request.urlopen(url, timeout=20) as response:
                    raw = response.read()
                obj = json.loads(raw)
                if final(obj):
                    box, origin = obj, url
            except (OSError, ValueError) as ex:
                print(f'Unresolved {key}: {ex}', file=sys.stderr)
        if box is not None:
            if not cached.exists():
                box = slim_box(box, include_plays=period == '1q')
                save_new(cached, box)
                self.sources[key] = {'source': origin, 'source_sha256': digest(raw), 'url': url,
                                     'cache_sha256': digest(cached.read_bytes()), 'final': True}
                self.manifest.write_text(dumps(self.sources))
            self.boxes[key] = box
        return box

    def core_get(self, url):
        url = url.replace('http:', 'https:')
        key = 'core_' + digest(url.encode())[:24]
        path = self.cache / (key + '.json')
        if path.exists():
            return json.loads(path.read_text())
        if not self.allow_network:
            return None
        with urllib.request.urlopen(url, timeout=20) as response:
            body = response.read()
        obj = json.loads(body)
        save_new(path, obj)
        self.sources[key] = {'url': url, 'source_sha256': digest(body), 'cache_sha256': digest(path.read_bytes())}
        self.manifest.write_text(dumps(self.sources))
        return obj

    def supplemental(self, row, box):
        """Resolve box-absent zero-stat players via an exact ESPN game roster.

        A positive game-specific gamesPlayed is required for a zero. Merely
        being on a season roster or having active=False proves nothing.
        """
        key = f"{row['league']}:{row.get('event_id')}:{norm_name(row['player'])}"
        if key in self.participation:
            return self.participation[key]
        if not row.get('slip_pick') or not self.allow_network or not box or not final(box):
            return None
        league = row['league']
        if league not in ('nfl', 'nba'):
            return None
        sport = SPORTS[league].split('/')[0]
        event = row['event_id']
        base = f'https://sports.core.api.espn.com/v2/sports/{sport}/leagues/{league}'
        found = []
        for team in comp(box).get('competitors', []):
            tid = team.get('id') or team.get('team', {}).get('id')
            url = f'{base}/events/{event}/competitions/{event}/competitors/{tid}/roster?limit=100'
            try:
                roster = self.core_get(url)
                for entry in (roster or {}).get('entries', []):
                    display = norm_name(entry.get('displayName', ''))
                    if not display or norm_name(row['player']).split()[-1] not in display.split():
                        continue
                    athlete = self.core_get(entry['athlete']['$ref'])
                    names = {norm_name(athlete.get(k, '')) for k in ('displayName', 'fullName')}
                    names.add(norm_name(athlete.get('firstName', '')+' '+athlete.get('lastName', '')))
                    if norm_name(row['player']) not in names:
                        continue
                    rawstats = self.core_get(entry['statistics']['$ref']) if entry.get('statistics') else None
                    cats = {name: {key: stat.get('value') for key, stat in
                                   unique_roster_fields(cat.get('stats', [])).items()}
                            for name, cat in unique_roster_fields(
                                (rawstats or {}).get('splits', {}).get('categories', [])).items()}
                    values = {}
                    for market, cat, name in [('rush_tds','rushing','rushingTouchdowns'),
                            ('rec_tds','receiving','receivingTouchdowns'), ('receptions','receiving','receptions'),
                            ('rush_yds','rushing','rushingYards'), ('reception_yds','receiving','receivingYards')]:
                        if supplemental_stat_number(cats.get(cat, {}).get(name), league, market):
                            values[market] = cats[cat][name]
                    parts = [('rushing','rushingTouchdowns'), ('receiving','receivingTouchdowns'),
                             ('returning','kickReturnTouchdowns'), ('returning','puntReturnTouchdowns')]
                    if all(supplemental_stat_number(cats.get(cat, {}).get(name), league, 'anytime_td')
                           for cat, name in parts):
                        total = sum(cats[cat][name] for cat, name in parts)
                        if supplemental_stat_number(total, league, 'anytime_td'):
                            values['anytime_td'] = total
                    found.append({'athlete_id': str(athlete['id']), 'player': athlete['displayName'],
                                  'team': team.get('team', {}).get('abbreviation'),
                                  'didNotPlay': entry.get('didNotPlay'),
                                  'gamesPlayed': cats.get('general', {}).get('gamesPlayed'),
                                  'actuals': values, 'roster_url': url,
                                  'statistics_url': (entry.get('statistics') or {}).get('$ref')})
            except (OSError, KeyError, ValueError) as ex:
                print(f'Participation unresolved {key}: {ex}', file=sys.stderr)
        if len(found) == 1:
            self.participation[key] = found[0]
            self.participation_path.write_text(dumps(self.participation))
            return found[0]
        return None


def captured_source(raw, size):
    """Compact recorder method only; never decode an unbounded entry snapshot.

    market_method may describe a benchmark or model family rather than the
    strike's origin. Preserve that location; it authenticates no app contract.
    """
    value = dict(captured_market_method=None, captured_source_schema=None,
                 captured_source_status='absent_entry_snapshot')
    if size is not None and size > 65536:
        value['captured_source_status'] = 'oversized_entry_snapshot'
        return value
    if raw is None:
        return value
    try:
        entry = json.loads(raw)
        if not isinstance(entry, dict):
            raise ValueError()
    except (TypeError, ValueError, UnicodeError, RecursionError):
        value['captured_source_status'] = 'malformed_entry_snapshot'
        return value
    if 'capture_probabilities' not in entry:
        value['captured_source_status'] = 'missing_capture_probabilities'
        return value
    capture = entry['capture_probabilities']
    if not isinstance(capture, dict):
        value['captured_source_status'] = 'malformed_capture_probabilities'
        return value
    schema = capture.get('schema')
    value['captured_source_schema'] = schema if isinstance(schema, str) and len(schema) <= 128 else None
    if schema != 'capture_probabilities_v1':
        value['captured_source_status'] = 'unsupported_capture_schema'
        return value
    method = capture.get('market_method')
    if method is None or isinstance(method, str) and not method.strip():
        value['captured_source_status'] = 'missing_market_method'
    elif not isinstance(method, str):
        value['captured_source_status'] = 'invalid_market_method'
    elif len(method) > 2048:
        value['captured_source_status'] = 'oversized_market_method'
    else:
        value.update(captured_market_method=method, captured_source_status='captured')
    return value


def load_picklog(snapshot_dir=HERE):
    """Freeze the read-only query once, allowing completely offline replays."""
    snapshot_dir.mkdir(parents=True, exist_ok=True)
    snapshot = snapshot_dir / 'pick_log_snapshot.json.gz'
    if snapshot.exists():
        return json.loads(gzip.decompress(snapshot.read_bytes()))
    cols = ('id,shown_at,page,league,event_id,player,market,selection,line,venue,'
            'dabble_line,venue_price,model_prob,result,actual,start_utc,flags')
    with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as con:
        con.execute('PRAGMA query_only=ON')
        con.row_factory = sqlite3.Row
        available = {r['name'] for r in con.execute('PRAGMA table_info(pick_log)')}
        if 'line_source' in available:
            cols += ',line_source'
        # Bound bytes in SQLite before transporting the entry; retain only the
        # compact source fields, never the full decoded cache or raw entry list.
        source = ("length(CAST(entry_snapshot_json AS BLOB))" if 'entry_snapshot_json' in available else 'NULL')
        raw = (f'CASE WHEN {source} <= 65536 THEN entry_snapshot_json END'
               if 'entry_snapshot_json' in available else 'NULL')
        cols += f',{source} AS _source_size,{raw} AS _source_entry'
        rows = []
        for record in con.execute(f'SELECT {cols} FROM pick_log WHERE '
                "venue IN ('Dabble','Kalshi') AND player IS NOT NULL ORDER BY shown_at,id"):
            row = dict(record)
            row.update(captured_source(row.pop('_source_entry'), row.pop('_source_size')))
            rows.append(row)
        events = {r['event_id']: dict(r) for r in con.execute('SELECT * FROM events')}
    for r in rows:
        e = events.get(r['event_id'], {})
        r['start_utc'] = r['start_utc'] or e.get('start_utc')
        r['game_date'] = dateof(r['start_utc'])
        r['game'] = f"{e.get('away_abbr') or e.get('away')}@{e.get('home_abbr') or e.get('home')}"
    snapshot.write_bytes(gzip.compress(dumps(rows).encode(), mtime=0))
    return rows


def normalized_log(rows, intake=None):
    """Normalize finite strikes, optionally accounting for every snapshot slot.

    Exclusions are raw recorder slots, not selected bets or sports losses.
    Neither accepted normalization nor its market label verifies an app offer.
    """
    out = []
    exclusions = []
    count = 0
    for slot, r in enumerate(rows, 1):
        count += 1
        stage = 'market'
        try:
            market = norm_market(r['market'])
            stage = 'side'
            side = side_of(r['selection'])
            stage = 'line'
            if isinstance(r['line'], bool):
                raise ValueError('Boolean is not a contract strike')
            line = float(r['line'])
            if not math.isfinite(line):
                raise ValueError('Contract strike must be finite')
            item = dict(r, market=market, side=side, line=line)
        except (TypeError, ValueError, OverflowError):
            if intake is not None:
                raw = {key: r.get(key) for key in (
                    'id', 'shown_at', 'start_utc', 'game_date', 'venue', 'league',
                    'event_id', 'player', 'market', 'selection', 'line', 'period')}
                # Preserve invalid native non-finite values without emitting
                # nonstandard JSON. Ordinary JSON values retain their types.
                raw = {key: ({'nonfinite_float': repr(value)}
                             if isinstance(value, float) and not math.isfinite(value)
                             else value) for key, value in raw.items()}
                exclusions.append(dict(snapshot_slot=slot,
                    reason=stage + '_normalization_error', raw=raw))
            continue
        out.append(item)
    if intake is not None:
        timing = collections.Counter(decision_timing(r) for r in out)
        intake.update(schema_version=1, input_snapshot_slots=count,
            accepted_snapshot_slots=len(out), excluded_snapshot_slots=len(exclusions),
            exclusions_by_reason=dict(sorted(collections.Counter(
                row['reason'] for row in exclusions).items())), exclusions=exclusions,
            denominator_note='Recorder input slots, not first selections, lost bets or independent trials. '
                             'Excluded contracts are ungraded; accepted normalization verifies no US app offer. '
                             'Finite numeric strikes retain their legacy normalization; '
                             'boolean and non-finite strikes are excluded.',
            settlement_support=settlement_support_counts(out),
            decision_timing=dict(schema_version=1, accepted_snapshot_slots=len(out),
                by_status={status: timing[status]
                           for status in ('pregame', 'unknown_forecast_clock',
                                          'unknown_event_start_clock', 'at_or_after_start')},
                note='All accepted recorder slots before window and first-selection filters. '
                     'Unknown or at/after-start clocks are selection-ineligible inputs, '
                     'not losses or voids. Known pregame clocks verify no offer or freshness.'))
    return out


def settlement_support_counts(rows):
    """Capabilities of accepted recorder slots before any selected cohort."""
    supported, unsupported = 0, 0
    reasons, periods = collections.Counter(), collections.Counter()
    for row in rows:
        periods['explicit' if 'period' in row else 'legacy_default'] += 1
        period = row.get('period', 'full_game')
        if period is None:
            issue = 'missing_contract_period'
        elif period not in ('full_game', '1q'):
            issue = 'unsupported_contract_period'
        else:
            issue = settlement_capability_issue(row.get('league'), row.get('market'), period)
        if issue:
            unsupported += 1
            reasons[issue] += 1
        else:
            supported += 1
    return dict(schema_version=1, supported_snapshot_slots=supported,
        unsupported_snapshot_slots=unsupported, unsupported_by_reason=dict(sorted(reasons.items())),
        period_sources=dict(sorted(periods.items())),
        scope='Accepted normalization slots before date, first-selection and comparison filters; '
              'repeated IDs remain separate slots. Implementation support verifies no identity, '
              'final evidence, grade, US app offer or calibrated probability.')


class LogIndex:
    def __init__(self, rows, snapshot_dir=HERE):
        self.rows = rows
        self.picks = collections.defaultdict(list)
        self.players = collections.defaultdict(list)
        self.games = collections.defaultdict(set)
        event_file = snapshot_dir / 'event_snapshot.json'
        if not event_file.exists():
            with sqlite3.connect(f'file:{ROOT}/data/master.db?mode=ro', uri=True) as con:
                con.row_factory = sqlite3.Row
                save_new(event_file, [dict(r) for r in con.execute('SELECT event_id,league,start_utc,home,away,home_abbr,away_abbr FROM events')])
        self.events = json.loads(event_file.read_text())
        for r in rows:
            k = (r['game_date'], norm_name(r['player']))
            self.picks[k + (r['market'], r['line'], r['side'])].append(r)
            self.players[k].append(r)
            self.games[(r['game_date'], r['game'])].add((r['league'], r['event_id']))

    def __iter__(self):
        return iter(self.rows)


def enrich(row, date, logs, evidence):
    row = dict(row)
    row['market'] = norm_market(row['market'])
    row['side'] = side_of(row['side'])
    row['period'] = row.get('period', None if row.get('slip_pick') else 'full_game')
    row['source_team'] = row.get('source_team') or row.get('team')
    k = (date, norm_name(row['player']))
    matches = [x for x in logs.picks[k + (row['market'], row['line'], row['side'])]
               if not row.get('league') or x['league'] == row['league']]
    bindings = matches or logs.players[k]
    if not row.get('event_id') and len({m['event_id'] for m in bindings}) == 1:
        row['event_id'] = bindings[0]['event_id']
    if not row.get('league') and len({m['league'] for m in bindings}) == 1:
        row['league'] = bindings[0]['league']
    if not row.get('event_id'):
        # A source game without a stored contract can still bind unambiguously.
        game = re.sub(r'\s+', '', row.get('game', '')).upper()
        evs = {(lg, ev) for lg, ev in logs.games[(date, game)] if not row.get('league') or row['league'] == lg}
        if len(evs) == 1:
            row['league'], row['event_id'] = next(iter(evs))
    if not row.get('event_id'):
        game = re.sub(r'\s+', '', row.get('game', '')).lower()
        candidates = []
        for e in logs.events:
            day = dateof(e['start_utc'])
            if not day or day < date or (day != date and not row.get('allow_multiday')):
                continue
            if row.get('league') and e['league'] != row['league']:
                continue
            if abs((dt.date.fromisoformat(day) - dt.date.fromisoformat(date)).days) > 1:
                continue
            aliases = [f"{e['away']}@{e['home']}", f"{e['away_abbr']}@{e['home_abbr']}"]
            if game in [re.sub(r'\s+', '', x).lower() for x in aliases]:
                candidates.append(e)
        if len(candidates) == 1:
            row['league'], row['event_id'] = candidates[0]['league'], candidates[0]['event_id']
    if not row.get('league'):
        row['league'] = 'unknown'
    row['pick_log_id'] = next((m['id'] for m in matches if m['event_id'] == row.get('event_id')), None)
    issue = contract_evidence_issue(row, None)
    if issue:
        row.update(result='unresolved', actual=None, reason=issue)
        return row
    box = evidence.get(row['league'], row.get('event_id'), row['period']) if row['league'] in SPORTS else None
    issue = contract_evidence_issue(row, box)
    if issue:
        row.update(result='unresolved', actual=None, reason=issue)
        return row
    if box:
        teams = []
        for team in box.get('boxscore', {}).get('players', []):
            if any(norm_name(r.get('athlete', {}).get('displayName')) == norm_name(row['player'])
                   for c in team.get('statistics', []) for r in c.get('athletes', [])):
                teams.append(team.get('team', {}).get('abbreviation'))
        if not row.get('team') and len(set(teams)) == 1:
            row['team'] = teams[0]
        row['event_date'] = dateof(comp(box).get('date'))
        key = f"{row['league']}_{row['event_id']}" + ('_1q' if row['period'] == '1q' else '')
        row['box_source'] = str((evidence.cache / f'{key}.json').relative_to(ROOT))
        row['box_url'] = evidence.sources.get(key, {}).get('url')
        if row['event_date'] != date and not row.get('allow_multiday'):
            row.update(result='unresolved', actual=None, reason='event_date_mismatch')
            return row
    row.update(grade_pick(row, box))
    if row['reason'] == 'missing_player_or_stat_evidence' and row['period'] == 'full_game':
        extra = evidence.supplemental(row, box)
        if extra:
            athlete_id, _ = requested_espn_athlete_id(row)
            if not athlete_id:
                # A known native player remains the identity anchor even when
                # its requested stat is missing and the pick saved no ESPN ID.
                native_ids = {str(r.get('athlete', {}).get('id')).strip()
                              for _, r in matched_rows(box, row['league'], row['player'])
                              if r.get('athlete', {}).get('id') is not None
                              and str(r['athlete']['id']).strip()}
                if len(native_ids) == 1:
                    athlete_id = next(iter(native_ids))
            if athlete_id:
                supplied_id = extra.get('athlete_id')
                if supplied_id is None or not str(supplied_id).strip():
                    row['reason'] = 'missing_supplemental_athlete_id'
                    return row
                if str(supplied_id).strip() != athlete_id:
                    row['reason'] = 'supplemental_athlete_id_mismatch'
                    return row
            expected_team = row.get('source_team') or row.get('team')
            if expected_team and extra.get('team') != expected_team:
                row['reason'] = 'supplemental_player_team_mismatch'
                return row
            row['team'] = extra['team'] or row.get('team')
            row['participation_url'] = extra['roster_url']
            if extra.get('didNotPlay') is True:
                row.update(result='void', actual=None, reason='explicit_game_roster_DNP')
            elif (finite_native_number(extra.get('gamesPlayed'))
                    and extra['gamesPlayed'] == 1):
                actuals = extra.get('actuals')
                if not isinstance(actuals, dict):
                    row['reason'] = 'invalid_supplemental_actuals'
                    return row
                if row['market'] not in actuals:
                    return row
                value = actuals[row['market']]
                if not supplemental_stat_number(value, row['league'], row['market']):
                    row['reason'] = 'invalid_supplemental_stat'
                    return row
                hit = value > row['line'] if row['side'] == 'more' else value < row['line']
                row.update(result='push' if value == row['line'] else 'win' if hit else 'loss',
                           actual=value, reason='exact_game_roster_gamesPlayed_and_stat')
    return row


def contract_key(r):
    return (r['league'], r.get('event_id'), norm_name(r['player']), r['market'], r['line'], r['side'], r.get('period', 'full_game'))


def aware_instant(value):
    """Unknown or naive clocks cannot establish decision-time availability."""
    try:
        instant = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
        return instant.astimezone(dt.timezone.utc) if instant.utcoffset() is not None else None
    except (AttributeError, TypeError, ValueError, OverflowError):
        return None


def first_pregame_forecasts(rows):
    """Earliest aware instant, then native recorder ID, per venue/contract.

    Source order is only the tie-break for duplicate identical time/ID slots.
    Recorder IDs are native numeric SQLite IDs. Input rows are never modified.
    """
    chosen = {}
    for row in rows:
        if not pregame(row):
            continue
        key = row['venue'], contract_key(row)
        old = chosen.get(key)
        order = aware_instant(row['shown_at']), row['id']
        if old is None or order < (aware_instant(old['shown_at']), old['id']):
            chosen[key] = row
    return sorted(chosen.values(), key=lambda r: (aware_instant(r['shown_at']), r['id']))


def comparison_references(rows, since, through):
    """Earliest exact-side captured strike, never an authenticated app offer.

    A reference needs timezone-aware shown and start clocks strictly before tip.
    Unknown clocks remain in the recorder timing denominator, not this index.
    """
    refs = {}
    for row in rows:
        if (row['venue'] != 'Dabble' or not since <= (row['game_date'] or '') <= through
                or not pregame(row) or row.get('dabble_line') != row['line']):
            continue
        key = contract_key(row)
        instant = aware_instant(row.get('shown_at'))
        old = refs.get(key)
        old_time = aware_instant(old.get('shown_at')) if old else None
        if (old is None or instant is not None and
                (old_time is None or (instant, row['id']) < (old_time, old['id']))):
            refs[key] = row
    return refs


def source_origin(label):
    """Descriptive origin label, never independent US app verification."""
    method = (label or '').lower()
    if 'model line only' in method or 'not playable as-is' in method:
        return 'model_only_strike'
    elif method.startswith('dabble line (auto)'):
        return 'auto_labeled_dabble_line_unverified'
    elif method.startswith('user-entered dabble line'):
        return 'user_labeled_dabble_line_unverified'
    elif method.startswith('book line'):
        return 'sportsbook_line_unverified_for_dabble'
    return 'unknown_offer_origin'


def comparison_reference(row, references):
    """Separate same-time strike evidence from hindsight; keep all failures."""
    ref = references.get(contract_key(row))
    label = ref.get('line_source') if ref else None
    label = label if isinstance(label, str) else None
    method = ref.get('captured_market_method') if ref else None
    schema = ref.get('captured_source_schema') if ref else None
    status = ref.get('captured_source_status') if ref else None
    if (not isinstance(method, str) or status != 'captured'
            or schema != 'capture_probabilities_v1'):
        method = None
    origin = source_origin(label or method)
    resolution = ('explicit_line_source' if label else
                  'captured_market_method' if method else 'unknown')
    if label and method:
        resolution = 'consistent_origin_labels'
    if label and method and source_origin(label) != source_origin(method):
        origin = 'unknown_offer_origin'
        resolution = 'conflicting_source_labels'
    shown, captured = aware_instant(row.get('shown_at')), aware_instant(ref.get('shown_at')) if ref else None
    timing = ('no_exact_side_period_reference' if ref is None else
              'unknown_forecast_clock' if shown is None else
              'unknown_reference_clock' if captured is None else
              'prior_or_same_time' if captured <= shown else 'future_only')
    return {'timing': timing, 'reference_id': ref.get('id') if ref else None,
            'reference_shown_at': ref.get('shown_at') if ref else None,
            'reference_line_source': label, 'reference_origin': origin,
            'reference_market_method': method, 'reference_capture_schema': schema,
            'reference_capture_status': status, 'reference_source_resolution': resolution,
            'verified_us_app_offer': False,
            'evidence_scope': 'logged strike only; US app contract, availability and payout unverified'}


def stats(rows, benchmark):
    settled = [r for r in rows if r['result'] in ('win', 'loss')]
    n = len(settled)
    wins = sum(r['result'] == 'win' for r in settled)
    ci = wilson(wins, n)
    return {'n': n, 'wins': wins, 'losses': n-wins, 'hit_rate': wins/n if n else None,
            'wilson_95': ci, 'void': sum(r['result'] == 'void' for r in rows),
            'push': sum(r['result'] == 'push' for r in rows),
            'unresolved': sum(r['result'] == 'unresolved' for r in rows),
            'standard_16_hedge_break_even': benchmark,
            'above_break_even_at_95': bool(n and ci[0] > benchmark),
            'below_break_even_at_95': bool(n and ci[1] < benchmark)}


def scorecard(rows, benchmark):
    groups = collections.defaultdict(list)
    for r in rows:
        for key in [('ALL', 'ALL', r['side']), (r['league'], 'ALL', r['side']),
                    (r['league'], r['market'], r['side'])]:
            groups[key].append(r)
    # Include absent More/Less cells explicitly (N=0) for useful comparison.
    for lg, market, _ in list(groups):
        for side in ('more', 'less'):
            groups.setdefault((lg, market, side), [])
    return [dict(league=k[0], market=k[1], side=k[2], **stats(v, benchmark)) for k, v in sorted(groups.items())]


def summarize(slip, rows, payouts):
    counts = collections.Counter(r['result'] for r in rows)
    n = len(rows) - counts['void'] - counts['push']
    status = 'L' if counts['loss'] else 'unresolved' if counts['unresolved'] else 'refund' if n < 2 else 'W'
    tiers = payouts.get(slip.get('mode', 'hedge'), {}).get(str(n))
    base = None
    if not counts['unresolved'] and tiers is not None:
        base = (tiers.get(str(counts['loss']), 0) if isinstance(tiers, dict)
                else tiers if status == 'W' else 0)
    if n < 2 and not counts['unresolved']:
        base = 1.
    # These are STANDARD TABLE scenarios, never actual ticket payouts. A saved
    # tap or screenshot is not enough to reconstruct all correlated adjustments.
    return {'slip_id': slip['slip_id'], 'date': slip['date'], 'title': slip['title'],
            'source': slip.get('source'), 'mode': slip.get('mode', 'hedge'), 'original_legs': len(rows),
            'hits': counts['win'], 'active_legs': n, 'counts': dict(counts), 'status': status,
            'full_win': status == 'W' and 2 <= n <= 16 and slip.get('cohort', 'delivered') in ('delivered', 'offered_variant', 'archived_revision', 'pre_window'),
            'reconstruction': slip.get('reconstruction', 'exact_delivered_top_legs'),
            'cohort': slip.get('cohort', 'delivered'), 'placed_status': slip.get('placed_status', 'placed_per_user'),
            'standard_table_return_x': base,
            'standard_table_partial_payout': bool(base and base > 0 and status == 'L'),
            'actual_return_x': None, 'actual_profit': None,
            'payout_note': 'standard unadjusted scenario only; actual boosts/shields/correlation/stake not fully saved',
            'stake_if_saved': slip.get('stake'), 'note': slip.get('note', ''),
            'losing_picks': [f"{r['player']} {r['side']} {r['line']} {r['market']} (actual {r['actual']})" for r in rows if r['result'] == 'loss'],
            'unresolved_picks': [r['player'] for r in rows if r['result'] == 'unresolved']}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--since', default='2026-10-25')
    ap.add_argument('--through', default='2026-11-02')
    ap.add_argument('--output-dir', type=Path, default=ROOT/'data/real_bets')
    ap.add_argument('--snapshot-dir', type=Path, default=HERE,
                    help='new directory to freeze a new read-only DB snapshot for future grading runs')
    ap.add_argument('--manifest', action='append', type=Path,
                    help='explicit manifest path; repeat for each source in this scoped audit')
    ap.add_argument('--allow-network', action='store_true', help='GET missing final ESPN summaries')
    ap.add_argument('--check', action='store_true', help='compare existing outputs without modifying them')
    args = ap.parse_args()
    targets = [args.output_dir/'dabble_ledger.csv', args.output_dir/'dabble_slips_summary.json']
    intake_path = args.output_dir/'forecast_intake_exclusions.json.gz'
    if not args.check and any(p.exists() for p in targets + [intake_path]):
        ap.error('Output already exists: choose a NEW --output-dir, or use --check (never overwrites existing real_bets files).')
    paths = args.manifest if args.manifest is not None else sorted((HERE/'slips').glob('*.json'))
    if args.manifest is None:  # Dec 3 2026: skip manifests explicitly marked exclude_from_grading (superseded rebuilds) so legs are not double counted
        def _graded(path):
            try: d = json.loads(path.read_text())
            except (OSError, ValueError): return True
            return not (isinstance(d, dict) and d.get('exclude_from_grading') is True)
        skipped = [p.name for p in paths if not _graded(p)]
        paths = [p for p in paths if p.name not in skipped]
        if skipped: print('Skipping superseded manifests (exclude_from_grading):', ', '.join(skipped))
    try:
        inputs = load_manifests(paths)
    except ValueError as ex:
        ap.error(str(ex))
    payouts = json.loads((ROOT/'data/dabble_payouts.json').read_text())
    benchmark = break_even(payouts, 16)
    intake = {}
    logs = LogIndex(normalized_log(load_picklog(args.snapshot_dir), intake), args.snapshot_dir)
    intake_body = gzip.compress(dumps(intake.pop('exclusions')).encode(), mtime=0)
    intake.update(exclusions_file=(str(intake_path.relative_to(ROOT))
                  if intake_path.is_relative_to(ROOT) else str(intake_path)),
                  exclusions_sha256=digest(intake_body))
    evidence = Evidence(args.allow_network)
    summaries, ledger, delivered = [], [], []
    for slip, _ in inputs:
        rows = [enrich(dict(r, allow_multiday=True, slip_pick=True), slip['date'], logs, evidence) for r in slip['legs']]
        summary = summarize(slip, rows, payouts)
        summaries.append(summary)
        in_window = args.since <= slip['date'] <= args.through
        for i, row in enumerate(rows, 1):
            row.update(slip_id=slip['slip_id'], date=slip['date'], leg_number=i,
                       source=slip.get('source', row.get('source')), cohort=slip.get('cohort', 'delivered'),
                       reconstruction=summary['reconstruction'], in_window=in_window)
            ledger.append(row)
        if in_window and slip.get('cohort', 'delivered') == 'delivered':
            delivered.extend(rows)
        print(slip['slip_id'], f"{summary['hits']}/{summary['active_legs']}", summary['status'], summary['counts'])
    # Keep missing-period contracts in the unresolved denominator. Their None
    # key remains distinct from an explicitly saved full-game contract.
    unique = list({contract_key(r): r for r in delivered
                   if r.get('period', 'full_game') in (None, 'full_game')}.values())
    # Exact normal Dabble strikes, no alt-floor substitutions. Shield/boost taps
    # at the SAME strike stay normal-line for accuracy, not for actual payout EV.
    comparisons = {}
    reference_index = comparison_references(logs, args.since, args.through)
    refs = set()
    for r in logs:
        if (r['venue'] == 'Dabble' and args.since <= (r['game_date'] or '') <= args.through
                and pregame(r)
                and r.get('dabble_line') == r['line']):
            refs.add(contract_key(r)[:5])
    for venue in ('Dabble', 'Kalshi'):
        candidates = []
        for r in logs:
            if (r['venue'] != venue or not args.since <= (r['game_date'] or '') <= args.through
                    or not pregame(r)
                    or contract_key(r)[:5] not in refs):
                continue
            if venue == 'Dabble' and r.get('dabble_line') != r['line']:
                continue
            candidates.append(r)
        chosen = first_pregame_forecasts(candidates)
        graded = [enrich(dict(r, side=r['side']), r['game_date'], logs, evidence) for r in chosen]
        for row in graded:
            row['comparison_reference'] = comparison_reference(row, reference_index)
        reference_groups = collections.defaultdict(list)
        origin_groups = collections.defaultdict(list)
        for row in graded:
            reference_groups[row['comparison_reference']['timing']].append(row)
            origin_groups[row['comparison_reference']['reference_origin']].append(row)
        comparisons[venue] = {'definition': 'first timezone-aware pregame displayed forecast by shown instant then numeric recorder ID, per venue and exact contract; matching a Dabble-labeled strike anywhere in the window; unverified US app offers, not placed tickets; exact-side/period and as-of reference cohorts reported separately',
                              'scorecard': scorecard(graded, benchmark),
                              'coverage': stats(graded, benchmark),
                              'reference_cohorts': {key: dict(row_count=len(value), **stats(value, benchmark))
                                                    for key, value in sorted(reference_groups.items())},
                              'reference_origin_cohorts': {key: dict(row_count=len(value), **stats(value, benchmark))
                                                           for key, value in sorted(origin_groups.items())},
                              'verified_us_app_offer_rows': 0,
                              'calibration_admission': 'none; captured strikes and source labels are not offer verification',
                              'row_count': len(graded),
                              'game_count': len({(r['league'], r.get('event_id')) for r in graded}),
                              'audit_rows': [{k: r.get(k) for k in ('id', 'league', 'event_id', 'player', 'market', 'line', 'side',
                                                                   'shown_at', 'game_date', 'result', 'actual', 'reason', 'box_source',
                                                                   'period', 'model_prob', 'flags', 'line_source',
                                                                   'captured_market_method', 'captured_source_schema',
                                                                   'captured_source_status', 'comparison_reference')}
                                             for r in graded]}
        print(venue, 'unverified strike comparison', stats(graded, benchmark))
    audit_path = args.snapshot_dir / f'normal_line_audit_{args.since}_{args.through}.json.gz'
    audit_body = dumps({v: c.pop('audit_rows') for v, c in comparisons.items()}).encode()
    if audit_path.exists():
        if gzip.decompress(audit_path.read_bytes()) != audit_body:
            raise SystemExit('Comparison evidence differs: use a new --snapshot-dir for a new audit.')
    else:
        audit_path.write_bytes(gzip.compress(audit_body, mtime=0))
    for c in comparisons.values():
        c['audit_rows_file'] = str(audit_path.relative_to(ROOT)) if audit_path.is_relative_to(ROOT) else str(audit_path)
        c['audit_rows_sha256'] = digest(audit_path.read_bytes())
    data = {'schema_version': 4, 'window': {'since': args.since, 'through': args.through, 'timezone': str(PT)},
            'forecast_intake': intake,
            'manifest_inputs': [source for _, source in inputs],
            'manifest_scope': {'mode': 'explicit_paths' if args.manifest is not None else 'slips_directory',
                               'all_deliveries_established': False,
                               'note': 'Only these hashed input files were graded; directory presence or an explicit subset does not establish every delivered selection.'},
            'method': 'final ESPN boxes; explicit DNP and pushes drop out; unresolved never becomes zero',
            'placement_basis': 'Blaine says every delivered slip was placed; file-only revisions and candidate pools separately labeled',
            'slips': summaries, 'full_winners': [s['slip_id'] for s in summaries if s['full_win'] and args.since <= s['date'] <= args.through and s['cohort'] == 'delivered'],
            'overall_pick_exposures': stats(delivered, benchmark), 'unique_normal_line_picks': stats(unique, benchmark),
            'more_less_scorecard': scorecard(unique, benchmark),
            'non_td_scorecard': scorecard([r for r in unique if r['market'] not in TD_MARKETS], benchmark),
            'comparisons': comparisons,
            'break_even': {mode: {str(n): break_even(payouts, int(n), mode) for n in payouts[mode]} for mode in ('all_in', 'hedge')},
            'uncertainty_note': 'Wilson intervals are marginal descriptive binomial intervals. Opposite sides, repeated players and same-game legs are dependent; no causal More-vs-Less or profitability claim.',
            'payout_source': payouts['_source']}
    fields = ['slip_id', 'date', 'leg_number', 'cohort', 'reconstruction', 'in_window', 'player', 'team', 'source_team',
              'league', 'event_id', 'event_date', 'market', 'line', 'side', 'period', 'actual', 'result', 'reason',
              'model_p', 'tap', 'pick_log_id', 'game', 'source', 'box_source', 'box_url', 'participation_url']
    stream = io.StringIO(newline='')
    writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore', lineterminator='\n')
    writer.writeheader()
    writer.writerows(ledger)
    contents = [stream.getvalue(), dumps(data)]
    if args.check:
        for p, content in zip(targets, contents):
            if p.read_text() != content:
                raise SystemExit(f'Reproduction differs: {p}')
        if intake_path.read_bytes() != intake_body:
            raise SystemExit(f'Reproduction differs: {intake_path}')
        print('PASS: ledger, summary and intake exclusions reproduce exactly; no output writes')
    else:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for path, content in zip(targets, contents):
            with path.open('x') as fh:
                fh.write(content)
        with intake_path.open('xb') as fh:
            fh.write(intake_body)
    print('Full winners:', data['full_winners'])


if __name__ == '__main__':
    main()
