"""BUG-025: bull/bear Dabble legs graded by prop outcome from saved box scores."""
import csv, os, sys

ROOT = '/workspace/master-betting'
sys.path.insert(0, os.path.join(ROOT, 'research/bugs'))
import bullbear_dabble_prop_grade as bg


def test_all_32_dec8_dabble_legs_grade():
    rows = bg.grade()
    assert len(rows) == 32
    graded = [r for r in rows if r['result'] in ('win', 'loss')]
    assert len(graded) == 32
    assert sum(r['result'] == 'win' for r in graded) == 23


def test_agrees_with_graded_dabble_ledger_where_both_exist():
    rows = bg.grade()
    checked = [r for r in rows if r['ledger_crosscheck']]
    assert len(checked) == 14
    assert all(r['ledger_crosscheck'] == r['result'] for r in checked)


def test_market_is_part_of_the_match():
    # De'Aaron Fox threes 1.5 less lost (2 threes); his steals row in the ledger is a different market.
    rows = {r['player'] + '|' + r['stat']: r for r in bg.grade()}
    fox = rows["De'Aaron Fox|threes"]
    assert fox['result'] == 'loss' and float(fox['actual']) == 2.0


def test_outcome_rules():
    assert bg.outcome(1.0, 0.5, 'more') == 'win'
    assert bg.outcome(0.0, 0.5, 'more') == 'loss'
    assert bg.outcome(3.0, 2.5, 'less') == 'loss'
    assert bg.outcome(2.0, 2.5, 'less') == 'win'
    assert bg.outcome(2.0, 2.0, 'more') == 'push'
    assert bg.outcome(None, 0.5, 'more') is None


def test_frozen_grader_untouched():
    src = open(os.path.join(ROOT, 'research/edge_scout/bullbear_grade.py')).read()
    assert 'bullbear_dabble_prop_grade' not in src
