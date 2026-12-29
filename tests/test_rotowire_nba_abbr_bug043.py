"""BUG-043: RotoWire NBA lineups never matched SA/GS/NO/NY/UTAH/WSH games (ESPN codes vs RotoWire SAS/GSW/...).
On Dec 11 the only game was SAS@BOS, so capture raised 'no matched published pregame starters'."""
from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import recorder.sources as S

PAGE = (Path(__file__).parent / 'fixtures' / 'rotowire_nba_lineups_2026-12-11.html').read_bytes()
EVENT = dict(event_id='401909456', away='San Antonio Spurs', home='Boston Celtics', away_abbr='SA', home_abbr='BOS',
             start_utc='2026-12-12T01:00:00+00:00')


def run(fn):
    added = []
    fake = SimpleNamespace(now=datetime(2026, 12, 11, 22, 0, tzinfo=timezone.utc), get=lambda *a, **k: PAGE,
                           add=lambda table, *a, **k: added.append(k) or 1)
    try:
        n = fn(fake, [EVENT])
    except RuntimeError as e:
        return 0, str(e)
    return n, added


@pytest.mark.xfail(not hasattr(S, 'ROTOWIRE_NBA_ABBR'), reason='R-45 patch not applied yet', strict=True)
def test_sas_bos_starters_captured():
    n, added = run(S.__dict__[[k for k, v in vars(S).items() if isinstance(v, type) and hasattr(v, 'nba_lineups')][0]].nba_lineups)
    assert n == 10
    assert {a['team'] for a in added} == {'San Antonio Spurs', 'Boston Celtics'}


def test_alias_table_covers_espn_codes():
    espn = {'SA', 'GS', 'NO', 'NY', 'UTAH', 'WSH'}
    alias = getattr(S, 'ROTOWIRE_NBA_ABBR', None)
    if alias is None:
        pytest.xfail('R-45 patch not applied yet')
    assert espn <= set(alias.values())
