"""CFB board finals merge: dedupe by event id, never shrink, patch incomplete games."""
from models.v2.cfb.data import apply_finals_to_games, iter_board_finals


def _game(eid, completed=False, state='in', home=14.0, away=0.0, extra=True):
    g = {
        'event': eid,
        'date': '2026-11-28',
        'kickoff': '2026-11-28T20:30Z',
        'season': 2026,
        'completed': completed,
        'state': state,
        'neutral': False,
        'indoor': False,
        'venue': {'id': '1', 'keep': True},
        'odds': [{'provider': 'DraftKings'}],
        'teams': [
            {'id': '61', 'abbr': 'UGA', 'home': True, 'score': home, 'stats': {'firstDowns': '8'}},
            {'id': '59', 'abbr': 'GT', 'home': False, 'score': away, 'stats': {}},
        ],
    }
    return g


def test_iter_guardian_and_espn_boards():
    compact = {'n': 1, 'finals': 1, 'games': [{
        'id': '401856760', 'status': 'Final', 'completed': True,
        'home': {'abbr': 'UGA', 'score': '63'},
        'away': {'abbr': 'GT', 'score': '0'},
    }]}
    rows = list(iter_board_finals(compact))
    assert rows == [{
        'id': '401856760', 'completed': True, 'state': 'post',
        'home_abbr': 'UGA', 'away_abbr': 'GT', 'home_score': 63.0, 'away_score': 0.0,
    }]
    espn = {'events': [{'id': '401856760', 'competitions': [{
        'competitors': [
            {'homeAway': 'home', 'score': '63', 'team': {'abbreviation': 'UGA'}},
            {'homeAway': 'away', 'score': '0', 'team': {'abbreviation': 'GT'}},
        ],
        'status': {'type': {'completed': True, 'name': 'STATUS_FINAL', 'state': 'post'}},
    }]}]}
    assert list(iter_board_finals(espn))[0]['home_score'] == 63.0


def test_merge_updates_incomplete_keeps_other_fields_no_shrink():
    games = [_game('401856760'), _game('KEEP', completed=True, state='post', home=10, away=25)]
    finals = list(iter_board_finals({'games': [{
        'id': '401856760', 'completed': True, 'status': 'Final',
        'home': {'abbr': 'UGA', 'score': 63},
        'away': {'abbr': 'GT', 'score': 0},
    }]}))
    before = len(games)
    stats = apply_finals_to_games(games, finals)
    assert stats['updated'] == 1
    assert stats['appended'] == 0
    assert len(games) == before
    g = games[0]
    assert g['completed'] is True
    assert g['state'] == 'post'
    assert g['teams'][0]['score'] == 63.0
    assert g['teams'][1]['score'] == 0.0
    assert g['venue'] == {'id': '1', 'keep': True}
    assert g['odds'] == [{'provider': 'DraftKings'}]
    assert g['teams'][0]['stats'] == {'firstDowns': '8'}
    assert games[1]['event'] == 'KEEP'
    assert games[1]['teams'][0]['score'] == 10


def test_append_missing_only_when_requested():
    games = [_game('KEEP', completed=True, state='post')]
    finals = list(iter_board_finals({'games': [{
        'id': 'NEW', 'completed': True, 'status': 'Final',
        'home': {'abbr': 'A', 'score': 1},
        'away': {'abbr': 'B', 'score': 2},
    }]}))
    apply_finals_to_games(games, finals, append_missing=False)
    assert [g['event'] for g in games] == ['KEEP']
    apply_finals_to_games(games, finals, append_missing=True)
    assert [g['event'] for g in games] == ['KEEP', 'NEW']
