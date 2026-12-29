from feeds import dabble_board as d

FIX = {'data': [{'id': 'f1', 'name': 'A @ B', 'advertisedStart': '2026-10-30T00:00:00Z', 'status': 'Open',
  'markets': [{'id': 'm1', 'name': 'Zach LaVine assists 3.5', 'resultingType': 'assists', 'status': 'open', 'isDisplayed': True},
              {'id': 'm2', 'name': 'Tucker Kraft receptions', 'resultingType': 'receptions', 'status': 'open', 'isDisplayed': True},
              {'id': 'm3', 'name': 'Zion Williamson first-quarter-points 5.5', 'resultingType': 'first-quarter-points', 'status': 'open'}],
  'selections': [{'id': 's1', 'name': 'Zach LaVine assists 3.5 over'}, {'id': 's2', 'name': 'Zach LaVine assists 3.5 under'},
                 {'id': 's3', 'name': 'Tucker Kraft receptions 4.5 over'}, {'id': 's4', 'name': 'Tucker Kraft receptions 4.5 under', 'isScratched': True},
                 {'id': 's5', 'name': 'Zion Williamson first-quarter-points 5.5 under'}],
  'prices': [{'selectionId': f's{i}', 'marketId': m, 'price': 1.8} for i, m in ((1, 'm1'), (2, 'm1'), (3, 'm2'), (4, 'm2'), (5, 'm3'))]}]}


def test_board_check():
    b = dict(leagues=['nba', 'nfl'], errors={}, rows=d.parse_fixtures('nba', FIX))
    assert {(r['player'], r['stat'], r['line']) for r in b['rows']} == {('Zach LaVine', 'assists', 3.5), ('Tucker Kraft', 'receptions', 4.5)}
    for r in b['rows']: r['league'] = 'nfl' if r['player'] == 'Tucker Kraft' else 'nba'
    chk = lambda **k: d.check(dict(dict(league='nba', selection='under', start_utc='2026-10-30T00:00:00Z'), **k), b)[0]
    assert chk(player='Zach LaVine', market='PROP:player_assists', line=3.5) == 'on'
    assert chk(player='Zach LaVine', market='PROP:player_assists', line=4.5) == 'line_diff'
    assert chk(player='Zion Williamson', market='PROP:player_assists', line=3.5) == 'off'
    assert chk(player='Tucker Kraft', league='nfl', market='PROP:player_receptions', line=4.5) == 'side_off'
    assert chk(player='X', league='mlb', market='PROP:player_hits', line=0.5) == 'unknown'
    assert d.check(dict(league='nba', player='Zach LaVine', market='PROP:player_assists', selection='under', line=3.5), None)[0] == 'unknown'
