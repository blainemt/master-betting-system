"""CoS-034: Dabble grader crashed with ValueError: unknown market 'shots'.

Dec 11 slip files 2026-12-11_dabble16_1142_A/B store the Dabble feed stat key 'shots'
(NHL, stat_label 'shots on goal') plus 'three-made', 'assists_points' and
'assists_rebounds'. The nightly grader (scripts/daily_dabble_20261115.py) builds
'PROP:player_<stat>' and calls research/dabble_tracking/common.norm_market.
"""
import csv
import shutil
import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from research.dabble_tracking.common import norm_market  # noqa: E402

SLIPS = ROOT / 'research/dabble_tracking/slips'
EVIDENCE = ROOT / 'research/bugs/cos034_dabble/evidence'
SNAPSHOT = ROOT / 'research/daily_grading_2026-12-16/dabble_snapshot'


def _nightly_market(leg):
    """Same in-memory conversion the nightly grader applies to stat-schema slips."""
    return leg.get('market') or 'PROP:player_' + leg['stat']


def test_feed_stat_aliases():
    assert norm_market('shots') == 'shots_on_goal'
    assert norm_market('PROP:player_shots') == 'shots_on_goal'
    assert norm_market('three-made') == 'threes'
    assert norm_market('PROP:player_three-made') == 'threes'
    # assists-first combo keys used to fall through to the single-stat regexes.
    assert norm_market('assists_points') == 'points_assists'
    assert norm_market('PROP:player_assists_points') == 'points_assists'
    assert norm_market('assists_rebounds') == 'rebounds_assists'
    assert norm_market('PROP:player_assists_rebounds') == 'rebounds_assists'


def test_existing_names_unchanged():
    for name in ['shots_on_goal', 'PROP:player_shots_on_goal', 'sog', 'threes', '3pm', 'points',
                 'assists', 'rebounds', 'points_assists', 'rebounds_assists', 'points_rebounds',
                 'PROP:player_anytime_touchdown', 'sacks', 'double_double']:
        assert norm_market(name)
    assert norm_market('PROP:player_shots_on_goal') == 'shots_on_goal'
    assert norm_market('assists') == 'assists'
    assert norm_market('rebounds') == 'rebounds'
    assert norm_market('points_assists') == 'points_assists'
    # Unknown names still fail loudly rather than grading the wrong stat.
    for bad in ['shots on target', 'blocked shots', 'total_shots']:
        with pytest.raises(ValueError):
            norm_market(bad)


def test_every_slip_market_normalizes():
    bad = []
    for p in sorted(SLIPS.glob('*.json')):
        slip = json.loads(p.read_text())
        legs = slip.get('legs') or []
        conv = 'date' not in slip or 'slip_id' not in slip or any('market' not in l for l in legs)
        for i, leg in enumerate(legs, 1):
            m = _nightly_market(leg) if conv else leg['market']
            try:
                norm_market(m)
            except ValueError as e:
                bad.append((p.name, i, m, str(e)))
    assert not bad, bad


def _load_nightly():
    spec = importlib.util.spec_from_file_location('daily_dabble_nightly', ROOT / 'scripts/daily_dabble_20261115.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _converted_legs(slip):
    return [dict(player=l.get('player'), team=l.get('team'), league=l.get('league'),
                 market=l.get('market') or 'PROP:player_' + l['stat'], line=l['line'],
                 side=str(l['side']).lower(), game=l.get('game', '')) for l in slip['legs']]


# Expected grades from the final ESPN box scores (NHL shots = column 'S'; the 'SOG'
# column is 0 for every skater in these boxes). Checked by hand against the raw boxes.
EXPECTED = {
    '2026-12-11_dabble16_1142_A': [
        ('Joel Farabee', 'shots_on_goal', 3.0, 'loss'), ('Matt Coronato', 'shots_on_goal', 3.0, 'loss'),
        ('Matvei Michkov', 'shots_on_goal', 3.0, 'loss'), ('Jackson Blake', 'points', 1.0, 'win'),
        ('Matias Maccelli', 'shots_on_goal', 0.0, 'win'), ('Taylor Hall', 'shots_on_goal', 2.0, 'win'),
        ('Alexis Lafrenière', 'shots_on_goal', 3.0, 'loss'), ('Emmitt Finnie', 'shots_on_goal', 2.0, 'win'),
        ('J.T. Miller', 'shots_on_goal', 0.0, 'win'), ('Lucas Raymond', 'points', 3.0, 'win'),
        ('Alex Laferriere', 'shots_on_goal', 3.0, 'win'), ('Will Smith', 'shots_on_goal', 3.0, 'loss'),
        ('Derrick White', 'threes', 4.0, 'win'), ('Devin Vassell', 'points_assists', 16.0, 'win'),
        ('Jayson Tatum', 'assists', 7.0, 'loss'), ('Stephon Castle', 'threes', 3.0, 'win')],
    '2026-12-11_dabble16_1142_B': [
        ('Adam Klapka', 'shots_on_goal', 2.0, 'loss'), ('Mikael Backlund', 'shots_on_goal', 3.0, 'win'),
        ('Travis Konecny', 'shots_on_goal', 3.0, 'loss'), ('Jordan Martinook', 'shots_on_goal', 4.0, 'loss'),
        ('Matthew Schaefer', 'shots_on_goal', 5.0, 'loss'), ('Tony DeAngelo', 'shots_on_goal', 3.0, 'loss'),
        ('Marco Kasper', 'shots_on_goal', 1.0, 'loss'), ('Tye Kartye', 'shots_on_goal', 1.0, 'loss'),
        ('Viktor Arvidsson', 'shots_on_goal', 1.0, 'win'), ('Artemi Panarin', 'shots_on_goal', 6.0, 'win'),
        ('Ivar Stenberg', 'shots_on_goal', 5.0, 'win'), ('Joel Armia', 'shots_on_goal', 0.0, 'win'),
        ('Macklin Celebrini', 'assists', 3.0, 'win'), ('Julian Champagnie', 'rebounds_assists', 8.0, 'win'),
        ('Mitchell Robinson', 'points', 6.0, 'loss'), ('Paul George', 'rebounds', 6.0, 'win')],
}


class _BoxOnly:
    """Evidence stand-in serving the saved final ESPN boxes, no cache writes."""
    cache = EVIDENCE
    sources = {}

    def get(self, league, event, period='full_game'):
        p = EVIDENCE / f'{league}_{event}.json'
        return json.loads(p.read_text()) if event and p.exists() else None

    def supplemental(self, row, box):
        return None


EVENTS = {'Calgary Flames @ Philadelphia Flyers': '401892906',
          'New York Islanders @ Carolina Hurricanes': '401892907',
          'New York Rangers @ Detroit Red Wings': '401892905',
          'Los Angeles Kings @ San Jose Sharks': '401892908',
          'San Antonio Spurs @ Boston Celtics': '401909456'}


@pytest.mark.parametrize('slip_id', sorted(EXPECTED))
def test_dec11_ab_legs_grade_from_box_scores(slip_id):
    g = _load_nightly()
    slip = json.loads((SLIPS / f'{slip_id}.json').read_text())
    legs = _converted_legs(slip)
    got = []
    for leg, src in zip(legs, slip['legs']):
        row = g.enrich(dict(leg, event_id=src.get('event_id') or EVENTS[src['game']],
                            allow_multiday=True, slip_pick=True), slip['date'],
                       _NoLogs(), _BoxOnly())
        got.append((row['player'], row['market'], row['actual'], row['result']))
        assert row['side'] == g.side_of(src['side'])
        assert row['line'] == src['line']
        if row.get('team'):
            assert row['team'] == src['team'], (row['player'], row['team'], src['team'])
    assert got == EXPECTED[slip_id]


class _NoLogs:
    """Empty pick-log index: legs carry their own league and event id."""
    import collections
    picks = collections.defaultdict(list)
    players = collections.defaultdict(list)
    games = collections.defaultdict(set)
    events = []


def test_shots_use_shots_on_goal_column_not_sog_column():
    box = json.loads((EVIDENCE / 'nhl_401892908.json').read_text())
    vals = {}
    for t in box['boxscore']['players']:
        for c in t['statistics']:
            L = c.get('labels') or []
            for r in c['athletes']:
                if r['athlete']['displayName'] in ('Artemi Panarin', 'Alex Laferriere') and 'S' in L:
                    vals[r['athlete']['displayName']] = (r['stats'][L.index('S')], r['stats'][L.index('SOG')])
    assert vals['Artemi Panarin'] == ('6', '0')
    assert vals['Alex Laferriere'] == ('3', '0')


needs_snapshot = pytest.mark.skipif(not (SNAPSHOT / 'event_snapshot.json').exists(),
                                    reason='nightly snapshot not present')


@needs_snapshot
def test_sidecar_grades_dec11_slips_end_to_end(tmp_path):
    out = tmp_path / 'out'
    scratch = ROOT / 'research/bugs/cos034_dabble' / f'_test_cache_{os.getpid()}'
    cmd = [sys.executable, str(ROOT / 'research/bugs/cos034_dabble/nightly_dabble_grade_cos034.py'),
           '--since', '2026-10-21', '--through', '2026-12-15', '--snapshot-dir', str(SNAPSHOT),
           '--output-dir', str(out), '--cache-dir', str(scratch),
           '--extra-evidence', str(EVIDENCE)]
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True, timeout=600)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    assert r.returncode == 0, r.stderr[-3000:]
    rows = list(csv.DictReader((out / 'dabble_ledger.csv').open()))
    for slip_id, exp in EXPECTED.items():
        got = [(x['player'], x['market'], float(x['actual']) if x['actual'] else None, x['result'])
               for x in rows if x['slip_id'] == slip_id]
        assert got == exp, slip_id
