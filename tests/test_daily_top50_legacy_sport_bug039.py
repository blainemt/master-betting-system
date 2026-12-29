"""BUG-039: `--list legacy --sport X` crashed with KeyError 'legacy' in top_lists.build."""
import pytest
import daily_top50


def test_legacy_with_sport_is_clean_usage_error(capsys):
    with pytest.raises(SystemExit) as e:
        daily_top50.main(['--list', 'legacy', '--sport', 'nba', '--no-freeze'])
    assert e.value.code == 2
    assert 'drop --sport' in capsys.readouterr().err


def test_per_sport_kinds_never_include_legacy():
    import top_lists
    assert 'legacy' not in top_lists.LISTS
