from scripts.unders_oos_shrink import evaluate, score


def test_date_split_and_no_holdout_fit():
    rows = [dict(date=f'2026-10-{d:02}', p=.85, y=y) for d, y in [(1, 0), (2, 0), (3, 1)]]
    first = evaluate({'under': rows, 'over': rows})
    rows[-1]['y'] = 0
    second = evaluate({'under': rows, 'over': rows})
    assert first['train_dates'] == ['2026-10-01', '2026-10-02']
    assert first['holdout_dates'] == ['2026-10-03']
    assert first['sides']['under']['alpha'] == second['sides']['under']['alpha']
    assert first['promoted'] is False
    assert score([dict(p=.79, y=1)], .2) == score([dict(p=.79, y=1)])
    assert evaluate({'under': [], 'over': []})['sides']['under']['alpha'] == 1


def test_offline_cli_smoke(tmp_path, monkeypatch):
    import json
    import sqlite3
    import sys
    from scripts import unders_oos_shrink as script
    path = tmp_path/'picks.db'
    with sqlite3.connect(path) as c:
        c.execute('CREATE TABLE events(event_id, start_utc)')
        c.execute('CREATE TABLE pick_log(id, shown_at, league, event_id, player, market, selection, line, venue, model_prob, result, flags, start_utc)')
        for i in range(3):
            date = f'2026-10-{21+i}'
            c.execute('INSERT INTO pick_log VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',
                      (i, date+'T12:00:00+00:00', 'nba', str(i), 'A', 'PROP:player_assists',
                       'under', 4.5, 'Dabble', .85, 'win', '["calibration_shrink=0.85"]', date+'T20:00:00+00:00'))
    monkeypatch.setattr(sys, 'argv', ['unders_oos_shrink', '--db', str(path), '--output', str(tmp_path)])
    script.main()
    data = json.loads((tmp_path/'OOS_80_89_SHRINK.json').read_text())
    assert data['holdout_dates'] == ['2026-10-23']
    assert data['existing_market_shrink_flags'] == {'calibration_shrink=0.85': 3}
    assert (tmp_path/'OOS_80_89_SHRINK.md').exists()
    expanded = json.loads((tmp_path/'OOS_80_89_EXPANDED.json').read_text())
    assert len(expanded['splits']) == 3
    assert expanded['pooled_expanding']['under']['baseline']['n'] == 2
    assert (tmp_path/'OOS_80_89_EXPANDED.md').exists()


def test_expanding_windows_and_unique_pool():
    from scripts.unders_oos_shrink import expanded
    rows = [dict(date=f'2026-10-{d}', p=.85, y=y) for d, y in [(21, 0), (22, 1), (23, 0)]]
    out = expanded({'under': rows, 'over': rows})
    assert [(s['train_dates'], s['holdout_dates']) for s in out['splits']] == [
        (['2026-10-21'], ['2026-10-22']),
        (['2026-10-21', '2026-10-22'], ['2026-10-23']),
        (['2026-10-22'], ['2026-10-23'])]
    assert out['pooled_expanding']['under']['baseline']['n'] == 2
    alpha = out['splits'][0]['sides']['under']['alpha']
    rows[1]['y'] = 0
    assert expanded({'under': rows})['splits'][0]['sides']['under']['alpha'] == alpha
    assert not out['promoted']
