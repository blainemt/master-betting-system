import json
import socket
import sqlite3

import pytest

from research.live_snipe import shadow_ledger as ledger


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setattr(socket, 'socket', lambda *a, **kw: pytest.fail('network forbidden'))


def leg(i, **kwargs):
    return ledger.annotate(dict(game=f'game{i}', ticker=f'leg{i}', p_model=.94, ask=.85, **kwargs))


def test_full_ticket_rules_and_durable_idempotence(tmp_path):
    rows = [leg(i) for i in range(4)]
    record = ledger.build_record('2026-10-21', 'fixture', 123, rows)
    assert [t['n_legs'] for t in record['proposals']['tickets']] == [2, 3, 4]
    assert record['proposals']['tickets'][-1]['joint_p'] == pytest.approx(.94**4)
    assert record['admitted_legs'][0]['gap'] == pytest.approx(.09)
    db = tmp_path / 'ledger.sqlite3'
    assert ledger.append_record(db, record)['created']
    assert not ledger.append_record(db, record)['created']
    later = dict(record, observed_at=124)
    assert ledger.append_record(db, later)['created']
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT count(*) FROM shadow_runs').fetchone()[0] == 2
    same_game = [dict(r, game='same') for r in rows]
    assert [t['n_legs'] for t in ledger.proposals(same_game)['tickets']] == [2]


def test_rules_reject_gap_missing_confirm_and_ev():
    bad = dict(leg(1), p=.99, p_model=.99, model_p=.99, ask=.80)
    # 19c disagreement fails unchanged admission.
    assert not ledger.build_record('n', 'fixture', 1, [bad])['admitted_legs']
    props = [leg(i, player='same', starter=True, in_lineup=True) for i in range(2)]
    assert not ledger.proposals(props)['tickets']
    expensive = [dict(leg(i), p=.89, p_model=.89, model_p=.89, ask=.90) for i in range(2)]
    assert not ledger.proposals(expensive)['tickets']


def scan_row(i, **kwargs):
    return dict(ticker=f'KXNBAPTS-26OCT21PHXPOR-PLAYER{i}-10', game=f'game{i}',
                player=f'Player {i}', est=.99, p_model=.94, live_estimated=True,
                ask=.85, bid=.85, starter=True, in_lineup=True, stat='pts', strike=10,
                scan_ts=1000, **kwargs)


def test_replay_grades_without_using_final_confirmation(tmp_path):
    rows = [scan_row(i) for i in range(2)]
    # Historical finals contain starters; never use that future evidence to admit.
    missing = scan_row(3)
    missing.pop('in_lineup')
    rows.append(missing)
    scans = tmp_path / 'scans_2026-10-21.jsonl'
    scans.write_text(''.join(json.dumps(r) + '\n' for r in rows))
    finals = {f'game{i}': {'_players': {str(i): {'name': f'Player {i}', 'pts': 12, 'starter': True}}} for i in (0, 1, 3)}
    (tmp_path / 'finals_2026-10-21.json').write_text(json.dumps(finals))
    (tmp_path / 'kalshi_bet8_2026-10-21_legs.json').write_text(json.dumps(dict(placed_pt='then', legs=rows[:2])))
    db = tmp_path / 'shadow.sqlite3'
    result = ledger.replay(tmp_path, db, tmp_path, tmp_path)['nights'][0]
    assert result['counts']['admitted_observations'] == 2
    assert result['counts']['proposed_tickets'] == 1
    assert result['counts']['live_evidence_ready_tickets'] == 0
    assert result['grades']['hit_observations'] == 2
    assert result['actual_bets'][0]['exact_yes_ticket_proposed']
    ledger.replay(tmp_path, db, tmp_path, tmp_path)
    with sqlite3.connect(db) as conn:
        assert conn.execute('SELECT count(*) FROM shadow_runs').fetchone()[0] == 1
        record = json.loads(conn.execute('SELECT payload FROM shadow_runs').fetchone()[0])
    assert not record['order_ready'] and not record['orders_placed']
    assert record['proposals']['tickets'][0]['outcome'] is True
    assert record['admitted_legs'][0]['source_timestamps']['quote_ts'] is None


def test_convert_never_coerces_truthy_starter_to_confirmation():
    row = scan_row(0)
    row['starter'] = 'yes'
    row['in_lineup'] = True
    assert not ledger.rules.admit(ledger.convert(row))[0]


@pytest.mark.parametrize('mid', [None, .20, .99])
def test_explicit_model_probability_and_optional_mid(mid):
    rows = [dict(leg(i), model_p=.89, ask=.74, mid=mid, live=True) for i in range(2)]
    record = ledger.build_record('n', 'fixture', 1, rows)
    assert len(record['admitted_legs']) == 2
    for row in record['observations'] + record['proposals']['tickets'][0]['legs']:
        assert row['model_p'] == .89
        assert row['mid'] == mid
        assert row['gap'] == pytest.approx(.15)
        assert row['admitted']
    rejected = ledger.build_record('n', 'fixture', 1, [dict(rows[0], model_p=.88, mid=.99)])
    assert not rejected['admitted_legs']
    assert rejected['observations'][0]['admission_reasons']


def test_replay_uses_unblended_model_not_mid():
    row = scan_row(0)
    row.update(est=.40, p_model=.88, ask=.85, bid=.99)
    converted = ledger.convert(row)
    assert converted['model_p'] == .88
    assert not ledger.rules.admit(converted)[0]
    row.pop('p_model')
    assert ledger.convert(row)['model_p'] == .40
    row.pop('est')
    assert ledger.convert(row)['model_p'] is None


def test_journal_model_precedence_and_bid_cents():
    row = ledger.journal_leg(dict(p_model=.88, est=.99, hit_prob=.95, yes_ask=85, yes_bid=75))
    assert row['model_p'] == .88
    assert row['mid'] == pytest.approx(.80)
