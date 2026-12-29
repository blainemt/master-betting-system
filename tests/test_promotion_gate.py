from models.iterate import promotion_gate


def _rows(dates):
    out = []
    for i in range(400):
        out.append(dict(start_utc=f'{dates[i % len(dates)]}T23:00:00+00:00', shown_at=f'{dates[i % len(dates)]}T20:00:00+00:00', event_id=str(i % 20), player='p', market='PROP:player_points',
                        raw_fair=.55, model_prob=.6, result='win' if i % 2 else 'loss', flags='[]'))
    return out


def test_gate_rejects_single_slate_eval():
    g = promotion_gate(_rows(['2026-10-22']), {'prop': {'shrink': .85, 'w': .35}, 'game': {'shrink': .85, 'w': .15}}, {'prop': {'shrink': 1., 'w': .5}, 'game': {'shrink': 1., 'w': .5}})
    assert not g['pass'] and 'slate date' in g['reason']


def test_gate_rejects_noise_difference():
    p = {'prop': {'shrink': .85, 'w': .35}, 'game': {'shrink': .85, 'w': .15}}
    g = promotion_gate(_rows(['2026-10-22', '2026-10-23']), p, dict(p))
    assert not g['pass']


def test_logging_dates_do_not_make_multiple_game_dates():
    rows = _rows(['2026-10-21', '2026-10-22'])
    for r in rows:
        r['event_start_utc'] = '2026-10-23T01:00:00+00:00'
    p = {'prop': {'shrink': .85, 'w': .35}, 'game': {'shrink': .85, 'w': .15}}
    g = promotion_gate(rows, p, p)
    assert not g['pass'] and g['dates'] == 1


def test_clear_multiday_cluster_win_passes():
    rows = _rows(['2026-10-22', '2026-10-23'])
    for r in rows:
        r['result'] = 'win'
    p = {'prop': {'shrink': .85, 'w': 0}, 'game': {'shrink': .85, 'w': 0}}
    candidate = {'params': p, 'market_params': {'prop|main:unknown': {'shrink': 1., 'w': 1.}}}
    g = promotion_gate(rows, {'params': p}, candidate)
    assert g['pass'] and g['ci95'][1] < 0
    assert g['games'] == 20


def test_one_game_cannot_supply_cluster_evidence():
    rows = _rows(['2026-10-22', '2026-10-23'])
    for r in rows:
        r['event_id'] = 'same'
    p = {'prop': {'shrink': .85, 'w': .35}, 'game': {'shrink': .85, 'w': .15}}
    assert not promotion_gate(rows, p, p)['pass']


def test_missing_game_dates_fail_closed():
    rows = _rows(['2026-10-22', '2026-10-23'])
    for r in rows:
        del r['start_utc']
    p = {'prop': {'shrink': .85, 'w': .35}, 'game': {'shrink': .85, 'w': .15}}
    assert not promotion_gate(rows, p, p)['pass']
