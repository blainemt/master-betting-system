"""Offline contract identity checks; no app import, database, network or model."""
import copy
import importlib.util
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
ROUND = ROOT / 'research/overnight_nov3/dabble16_round_76'


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


fixed = load(ROOT / 'feeds/parsers.py', 'subject_fixed')
baseline = load(ROUND / 'baseline_parsers.py', 'subject_baseline')


def sample(name):
    return json.loads((ROOT / 'research/odds_samples' / (name + '.json')).read_bytes())


class SubjectBoundary(unittest.TestCase):
    def test_all_sixteen_saved_athlete_samples_are_unchanged(self):
        cases = [('Bovada', 'bovada_nba_joined', 'nba'),
                 ('Bovada', 'bovada_nhl_joined', 'nhl'),
                 ('Bovada', 'bovada_nfl_joined', 'nfl'),
                 ('DraftKings', 'dk_props_path_joined', 'nfl'),
                 ('FanDuel', 'fanduel_nba_joined', 'nba'),
                 ('FanDuel', 'fanduel_nhl_joined', 'nhl'),
                 ('FanDuel', 'fanduel_event_joined', 'nfl'),
                 ('Pinnacle', 'pinnacle_nba_joined', 'nba'),
                 ('Pinnacle', 'pinnacle_nhl_joined', 'nhl'),
                 ('Pinnacle', 'pinnacle_nfl_joined', 'nfl'),
                 ('Dabble', 'dabble_nba_joined', 'nba'),
                 ('Dabble', 'dabble_nhl_joined', 'nhl'),
                 ('Dabble', 'dabble_nfl_joined', 'nfl'),
                 ('Underdog', 'underdog_nba_joined', 'nba'),
                 ('Underdog', 'underdog_nhl_joined', 'nhl'),
                 ('Underdog', 'underdog_nfl_joined', 'nfl')]
        for book, filename, sport in cases:
            with self.subTest(filename=filename):
                data = sample(filename)
                original = baseline.parse(book, data, sport)
                self.assertTrue(original)
                self.assertEqual(fixed.parse(book, data, sport), original)

    def test_exact_team_names_all_supported_title_separators(self):
        for sep in (' @ ', ' at ', ' v ', ' v. ', ' vs ', ' vs. '):
            for player in ('Washington Wizards', 'Detroit Pistons', ' DETROIT   PISTONS '):
                with self.subTest(sep=sep, player=player):
                    self.assertEqual(fixed.subject_rejection(player, 'Washington Wizards' + sep + 'Detroit Pistons'),
                                     'event_team_subject')

    def test_aggregate_and_pair_labels(self):
        for name in ('Both Teams Total', 'BOTH TEAMS TOTAL', 'Total Rebounds'):
            self.assertEqual(fixed.subject_rejection(name), 'aggregate_subject')
        for name in ('Dyson Daniels & Austin Reaves', 'Dyson Daniels + Austin Reaves'):
            self.assertEqual(fixed.subject_rejection(name), 'multiple_player_subject')

    def test_individual_punctuation_and_compound_statistics_are_not_subjects(self):
        for name in ('P.J. Washington', 'Karl-Anthony Towns', 'Jabari Smith Jr.', "De'Andre Hunter", 'Washington'):
            self.assertIsNone(fixed.subject_rejection(name, 'Washington Wizards @ Detroit Pistons'))
        for label in ('Points and Rebounds', 'Points, Rebounds and Assists'):
            self.assertIsNotNone(fixed.stat(label)[0])

    def test_unknown_individual_remains_unknown_not_a_roster_certificate(self):
        self.assertIsNone(fixed.subject_rejection('Unknown Athlete', 'Washington Wizards @ Detroit Pistons'))
        self.assertIsNone(fixed.subject_rejection('Washington Wizards', 'unstructured provider title'))

    def test_bovada_team_total_no_longer_a_player_prop(self):
        data = sample('bovada_nba_joined')
        data['event']['description'] = 'Washington Wizards @ Detroit Pistons'
        for m in data['prop_group']['markets']:
            m['description'] = 'Total Points - Washington Wizards'
        self.assertTrue(baseline.parse('Bovada', data, 'nba'))
        self.assertEqual(fixed.parse('Bovada', data, 'nba'), [])

    def dk(self, name, participants):
        return dict(events=[dict(id='event', name='Washington Wizards @ Detroit Pistons',
                                 startEventDate='2026-11-10T00:00:00Z')],
                    markets=[dict(id='market', eventId='event', name=name)],
                    selections=[dict(marketId='market', outcomeType='Over', points=10.5,
                                     displayOdds=dict(american='-110'), participants=participants)])

    def test_dk_two_explicit_players_never_collapse_to_the_first(self):
        data = self.dk('Player Assists', [dict(type='Player', name='Dyson Daniels'),
                                          dict(type='Player', name='Austin Reaves')])
        self.assertEqual(baseline.parse('DraftKings', data, 'nba')[0]['player'], 'Dyson Daniels')
        self.assertEqual(fixed.parse('DraftKings', data, 'nba'), [])

    def test_dk_text_pair_and_aggregate_fallbacks(self):
        for label in ('Dyson Daniels & Austin Reaves Assists', 'Both Teams Total Points',
                      'Washington Wizards Points'):
            data = self.dk(label, [])
            self.assertTrue(baseline.parse('DraftKings', data, 'nba'))
            self.assertEqual(fixed.parse('DraftKings', data, 'nba'), [])

    def test_dk_one_explicit_player_with_team_participant_is_preserved(self):
        data = self.dk('Player Points', [dict(type='Player', name='P.J. Washington'),
                                       dict(type='Team', name='Dallas Mavericks')])
        self.assertEqual(fixed.parse('DraftKings', data, 'nba'), baseline.parse('DraftKings', data, 'nba'))

    def test_period_and_unsupported_dabble_types_stay_excluded(self):
        for label in ('first-quarter-points', 'blocked-shots'):
            data = copy.deepcopy(sample('dabble_nba_joined'))
            data['market']['resultingType'] = label
            self.assertEqual(fixed.parse('Dabble', data, 'nba'), [])


if __name__ == '__main__':
    unittest.main()
