"""Research G must not infer player zeros or grade nonfinal boxes as binary."""
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location(
    'g_grade_test', Path(__file__).resolve().parents[1]
    / 'research/loop_runs/fix_2026-10-29/g_grade.py')
G = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(G)


def box(final=True, dnp=False):
    return {
        'header': {'competitions': [{
            'status': {'type': {'completed': final, 'detail': 'Final' if final else 'In Progress'}},
            'competitors': [
                {'homeAway': 'home', 'team': {'abbreviation': 'H'}, 'score': '110'},
                {'homeAway': 'away', 'team': {'abbreviation': 'A'}, 'score': '100'},
            ],
        }]},
        'boxscore': {'players': [{'statistics': [{
            'labels': ['MIN', 'PTS', 'REB', 'AST', '3PT'],
            'athletes': [{'athlete': {'id': '123', 'displayName': 'Exact Player'},
                          'stats': ['30', '12', '5', '2', '3-8'], 'didNotPlay': dnp}],
        }]}]},
    }


def row(stat='points', side='over', line=9.5, player='Exact Player'):
    return dict(sport='nba', stat=stat, side=side, line=line, player=player)


def test_nonfinal_cannot_be_a_research_binary_result():
    assert G.grade(row(), box(final=False))['result'] == 'unresolved'


def test_missing_exact_player_is_not_zero_or_dnp():
    actual = G.grade(row(player='Exact P.'), box())
    assert actual['result'] == 'unresolved'
    assert 'actual' not in actual


def test_explicit_dnp_is_void():
    assert G.grade(row(), box(dnp=True))['result'] == 'void'


def test_threes_grade_uses_makes_and_signed_cushion_distance():
    actual = G.grade(row(stat='threes', side='under', line=2.5), box())
    assert actual['actual'] == 3
    assert actual['signed_distance'] == -.5
    assert actual['result'] == 'loss'


def test_combination_requires_every_component_and_preserves_pushes():
    actual = G.grade(row(stat='points_rebounds_assists', line=19), box())
    assert actual['actual'] == 19
    assert actual['result'] == 'push'
    b = box()
    b['boxscore']['players'][0]['statistics'][0]['labels'][-2] = 'UNKNOWN'
    assert G.grade(row(stat='points_rebounds_assists'), b)['result'] == 'unresolved'


def test_game_spread_grades_the_selected_team():
    assert G.grade(row(stat='SPREAD', side='away', line=10.5), box())['result'] == 'win'
    assert G.grade(row(stat='SPREAD', side='home', line=-10.5), box())['result'] == 'loss'


def test_ambiguous_normalized_name_is_unresolved():
    b = box()
    rows = b['boxscore']['players'][0]['statistics'][0]['athletes']
    rows.append(dict(rows[0], athlete={'id': '456', 'displayName': 'Exact Player'}))
    assert G.grade(row(), b)['result'] == 'unresolved'


def test_official_scalar_preserves_first_forecast_and_complements_no_payout():
    original = dict(result='unresolved', model_prob=.91, book_nv=None, actual=None)
    official = dict(result='void/scalar', kalshi_result='scalar')
    result = G.official_grade(original, official, 'no', {'settlement_value_dollars': '.08'})
    assert result['result'] == 'void'
    assert abs(result['official_scalar'] - .92) < 1e-12
    assert result['model_prob'] == .91
    assert result['book_nv'] is None
    assert original['result'] == 'unresolved'


def test_official_binary_grade_can_settle_missing_box_evidence():
    original = dict(result='unresolved', model_prob=.8, first_capture='saved')
    result = G.official_grade(original, {'result': 'miss', 'kalshi_result': 'yes'}, 'no')
    assert result['result'] == 'loss'
    assert result['first_capture'] == 'saved'
    assert result['model_prob'] == .8
