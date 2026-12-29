"""BUG-045: live tracker post-check skipped every NBA threes leg (ESPN '3PT' is 'made-attempted')."""
import importlib.util
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'research/live_tracker/postcheck/stat_check.py'
spec = importlib.util.spec_from_file_location('stat_check_bug045', P)
sc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sc)

# ESPN NBA box row as returned on Dec 15 2026 (DEN @ POR): labels -> values
ROW = dict(zip(['MIN', 'PTS', 'FG', '3PT', 'FT', 'REB', 'AST', 'TO', 'STL', 'BLK', 'OREB', 'DREB', 'PF', '+/-'],
               ['36', '23', '8-18', '3-7', '4-8', '6', '14', '5', '2', '0', '3', '3', '1', '+3']))


def test_num_reads_made_part_of_made_attempted():
    assert sc.num('3-7') == 3.0
    assert sc.num('0-0') == 0.0
    assert sc.num('7') == 7.0
    assert sc.num(None) is None


def test_threes_value_from_espn_row():
    assert sc.stat_val('nba', 'threes', ROW) == 3.0
    assert sc.stat_val('nba', 'points', ROW) == 23.0
    assert sc.stat_val('nba', 'pra', ROW) == 43.0


class _FakeEspn:
    def __init__(self, state):
        self.state = state

    def find(self, sport, ymd, code):
        return {'id': '1', 'state': self.state}

    def players(self, sport, eid):
        return {sc.norm('Stephon Castle'): ROW}


def test_no_threes_leg_already_reached_is_lost_live():
    st, det = sc.check_leg(_FakeEspn('in'), 'KXNBA3PT-26DEC15SASCLE-SASCASTLE00-3', 'no', {'yes_sub_title': 'Stephon Castle: 3+'})
    assert st == 'lost', (st, det)
    assert 'threes 3 vs 3+' in det


def test_yes_threes_leg_under_after_final_is_lost():
    row_final = dict(ROW, **{'3PT': '1-7'})
    e = _FakeEspn('post')
    e.players = lambda sport, eid: {sc.norm('Stephon Castle'): row_final}
    st, det = sc.check_leg(e, 'KXNBA3PT-26DEC15SASCLE-SASCASTLE00-3', 'yes', {'yes_sub_title': 'Stephon Castle: 3+'})
    assert st == 'lost', (st, det)


def test_alias_maps_kalshi_codes_to_espn_codes():
    assert sc._ab('nba', 'SAS') == 'SA'
    assert sc._ab('nba', 'GSW') == 'GS'
    assert sc._ab('nba', 'NYK') == 'NY'
    assert sc._ab('nba', 'NOP') == 'NO'
    assert sc._ab('nba', 'WAS') == 'WSH'
    assert sc._ab('nba', 'UTA') == 'UTAH'
    # NHL codes already equal ESPN's; the old inverted map turned NJ into NJD
    for c in ('NJ', 'SJ', 'TB', 'LA', 'UTA', 'WSH'):
        assert sc._ab('nhl', c) == c


def _finder(sport, board):
    e = sc.ESPNData()
    e.boards[(sport, '20261215')] = board
    return e


def test_find_matches_sas_and_nj_games():
    nba = _finder('nba', [{'id': '1', 'state': 'post', 'home': 'CLE', 'away': 'SA'}])
    assert nba.find('nba', '20261215', 'SASCLE')['id'] == '1'
    nhl = _finder('nhl', [{'id': '2', 'state': 'post', 'home': 'NJ', 'away': 'NYR'}])
    assert nhl.find('nhl', '20261215', 'NYRNJ')['id'] == '2'
    utah_nba = _finder('nba', [{'id': '3', 'state': 'pre', 'home': 'UTAH', 'away': 'DEN'}])
    assert utah_nba.find('nba', '20261215', 'DENUTA')['id'] == '3'
    utah_nhl = _finder('nhl', [{'id': '4', 'state': 'post', 'home': 'UTA', 'away': 'NYI'}])
    assert utah_nhl.find('nhl', '20261215', 'NYIUTA')['id'] == '4'
