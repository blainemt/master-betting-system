import json
from list_guard import is_frozen, safe_write, rerender_path

TODAY = '2026-10-30'


def test_new_file_written(tmp_path):
    p = tmp_path / 'top50_2026-10-30.md'
    assert safe_write(p, 'x', today=TODAY) == p and p.read_text() == 'x'


def test_unfrozen_today_overwritten(tmp_path):
    p = tmp_path / 'top50_2026-10-30.md'; p.write_text('Generated · not frozen.')
    safe_write(p, 'new', today=TODAY)
    assert p.read_text() == 'new' and not rerender_path(p).exists()


def test_frozen_md_today_protected(tmp_path):
    p = tmp_path / 'top50_2026-10-30.md'; p.write_text('Generated · frozen as `list:daily_top50` v1.')
    out = safe_write(p, 'empty not frozen', today=TODAY)
    assert out.name == 'top50_2026-10-30.rerender.md' and 'v1' in p.read_text()


def test_frozen_json_version_protected(tmp_path):
    p = tmp_path / 'unders_2026-10-30.json'; p.write_text(json.dumps({'version': 3, 'rows': [1]}))
    safe_write(p, '{}', today=TODAY)
    assert json.loads(p.read_text())['version'] == 3 and rerender_path(p).exists()


def test_json_frozen_flag_and_null_version(tmp_path):
    p = tmp_path / 'best20_2026-10-30.json'; p.write_text(json.dumps({'frozen': True}))
    assert is_frozen(p, TODAY)
    p.write_text(json.dumps({'version': None}))
    assert not is_frozen(p, TODAY)


def test_past_date_protected_even_if_unfrozen(tmp_path):
    p = tmp_path / 'alt50_nhl_2026-10-28.md'; p.write_text('not frozen')
    safe_write(p, 'rerender', today=TODAY)
    assert p.read_text() == 'not frozen'
    assert (tmp_path / 'alt50_nhl_2026-10-28.rerender.md').read_text() == 'rerender'
