"""BUG-052: residual unguarded consumers of name-keyed NHL predictions (Blindspots pass 167).

Covers the shared helper scripts/nhl_name_collision.py and the Leg Provenance Checker guard.
Run: python3 -m pytest -q tests/test_nhl_name_collision_consumers_bug052.py
Temp fixtures plus read-only repo files; outputs go to tmp_path."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts import nhl_name_collision as g  # noqa: E402

VAN = {'forwards': [{'id': 8480012, 'firstName': {'default': 'Elias'}, 'lastName': {'default': 'Pettersson'}}],
       'defensemen': [{'id': 8483678, 'firstName': {'default': 'Elias'}, 'lastName': {'default': 'Pettersson'}}]}
ANA = {'forwards': [{'id': 1, 'firstName': {'default': 'Other'}, 'lastName': {'default': 'Player'}}], 'defensemen': []}


def setup_root(root, rosters=True, van=True, pred=True):
    ros = root / 'data' / 'raw' / 'nhl_v2' / 'rosters'
    ros.mkdir(parents=True, exist_ok=True)
    if rosters:
        if van:
            (ros / 'VAN_2026_2026-12-16.json').write_text(json.dumps(VAN))
        (ros / 'ANA_2026_2026-12-16.json').write_text(json.dumps(ANA))
    if pred:
        p = root / 'data' / 'predictions'
        p.mkdir(parents=True, exist_ok=True)
        (p / 'nhl_2026-12-16.json').write_text(json.dumps({'players': {
            'elias pettersson': {'display': 'Elias Pettersson', 'team': 'VAN'},
            'other player': {'display': 'Other Player', 'team': 'ANA'}}}))
    g._CACHE.clear()


def test_helper_active_blocks_shared_name_only(tmp_path):
    setup_root(tmp_path)
    assert g.state('2026-12-16', tmp_path)[0] == 'ACTIVE'
    assert g.blocked('2026-12-16', 'Elias Pettersson (#40)', tmp_path)[0] is True
    assert g.blocked('2026-12-16', 'Other Player', tmp_path)[0] is False


@pytest.mark.parametrize('kw', [dict(rosters=False), dict(van=False), dict(pred=False)])
def test_helper_fails_closed(tmp_path, kw):
    setup_root(tmp_path, **kw)
    assert g.state('2026-12-16', tmp_path)[0] == 'INACTIVE'
    assert g.blocked('2026-12-16', 'Other Player', tmp_path)[0] is True


def test_description_parsing():
    assert g.name_from_description('Elias Pettersson (#40) points no 3+') == 'elias pettersson'
    assert g.name_from_description('Elias Pettersson (#40): 1+ points') == 'elias pettersson'
    assert g.name_from_description('Noah Cates shots_on_goal less 1.5') == 'noah cates'
    assert g.name_from_description('Nick Suzuki assists more 0.5') == 'nick suzuki'


def _candidates(path):
    legs = []
    for tk, pl in [('KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-1', 'Elias Pettersson (#40)'),
                   ('KXNHLPTS-26DEC16VANANA-VANEPETTERSSON40-2', 'Elias Pettersson (#40)')]:
        legs.append(dict(ticker=tk, player=pl, side='no', ask=0.48, model_p=0.8552, p_cal=0.86,
                         cal_source='family_table_shrink', quote_ts='2026-12-16T14:55:00-08:00',
                         tip='2026-12-16T18:00:00-08:00', sport='NHL'))
    path.write_text(json.dumps({'legs': legs}))


def _run(cands, out):
    r = subprocess.run([sys.executable, str(ROOT / 'scripts' / 'leg_provenance_check.py'), '--date', '2026-12-16',
                        '--wave', 'bugs_test', '--candidates', str(cands), '--as-of', '2026-12-16T15:00:00-08:00',
                        '--out', str(out)], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return json.loads(out.read_text())


def test_provenance_excludes_calibrated_pettersson_legs(tmp_path):
    c = tmp_path / 'c.json'
    _candidates(c)
    d = _run(c, tmp_path / 'o.json')
    assert d['allowlist'] == []
    assert len(d['exclude']) == 2
    for x in d['exclude']:
        assert 'UNMODELED' in x['reason_codes']
        assert any(r['rule'] == 'NHL_NAME_COLLISION' for r in x['reasons'])


def test_real_roster_cache_flags_only_pettersson_today():
    if not (ROOT / 'data' / 'predictions' / 'nhl_2026-12-16.json').exists():
        pytest.skip('no Dec 16 NHL predictions')
    assert g.duplicate_names('2026-12-16') == {'elias pettersson': ['8480012', '8483678']}
