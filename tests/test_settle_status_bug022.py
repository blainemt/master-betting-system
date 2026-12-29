"""BUG-022 (Bugs, Dec 9 2026): exp221_forward.settle_public default max_get=400 silently stops; callers that treat
y is None as void (exp237_backfill.py:120) mislabel legs that were never fetched. research/bugs/settle_status.py separates
void_scalar / unfinalized / fetch_error / not_checked_budget, and warns loudly when the cap is hit."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'research' / 'bugs'))
import settle_status as S  # noqa: E402


def fake_bulk_factory(answers, cap_seen):
    """mimics exp221 settle_public: caches finalized yes/no only, stops after `cap` successful GETs, returns GET count."""
    def bulk(need, res, cp, cap):
        n = 0
        for t in need:
            if t in res:
                continue
            if n >= cap:
                break
            n += 1
            a = answers.get(t)
            if a in ('yes', 'no'):
                res[t] = a
        cap_seen.append((len(need), cap, n))
        return n
    return bulk


def fake_fetch_factory(answers, calls):
    def fetch(t):
        calls.append(t)
        a = answers.get(t)
        if a == 'error':
            raise OSError('boom')
        if a in ('yes', 'no'):
            return {'status': 'finalized', 'result': a}
        if a == 'scalar':
            return {'status': 'finalized', 'result': 'scalar'}
        return {'status': 'active', 'result': ''}
    return fetch


def test_cap_skipped_legs_are_not_voids(tmp_path):
    tick = [f'KXTEST-26DEC01AAA{i}' for i in range(10)]
    answers = {t: 'yes' for t in tick[:3]}
    answers.update({t: 'scalar' for t in tick[3:5]})
    answers.update({t: 'error' for t in tick[5:6]})
    answers.update({t: 'open' for t in tick[6:7]})
    # tick[7:] answered yes but only reachable if the cap allows
    answers.update({t: 'yes' for t in tick[7:]})
    calls, caps = [], []
    r = S.settle_status(tick, res={}, voids={}, max_get=4, bulk=fake_bulk_factory(answers, caps),
                        fetch=fake_fetch_factory(answers, calls), shared_cache=str(tmp_path / 'shared.jsonl'),
                        status_cache=str(tmp_path / 'status.jsonl'))
    st = r['status']
    assert r['cap_hit'] is True
    assert any('SETTLE CAP HIT' in w for w in r['warnings'])
    # legs beyond the cap are fetched by the status pass and classified correctly
    assert st[tick[7]] == 'settled_yes' and st[tick[9]] == 'settled_yes'
    assert st[tick[3]] == 'void_scalar' and st[tick[4]] == 'void_scalar'
    assert st[tick[5]] == 'fetch_error'
    assert st[tick[6]] == 'unfinalized'
    assert 'not_checked_budget' not in r['counts']


def test_status_budget_marks_not_checked_not_void(tmp_path):
    tick = [f'KXTEST-26DEC01BBB{i}' for i in range(6)]
    answers = {t: 'scalar' for t in tick}
    r = S.settle_status(tick, res={}, voids={}, max_get=0, status_budget=2, bulk=fake_bulk_factory(answers, []),
                        fetch=fake_fetch_factory(answers, []), shared_cache=str(tmp_path / 's.jsonl'),
                        status_cache=str(tmp_path / 'st.jsonl'))
    assert r['counts'].get('void_scalar') == 2
    assert r['counts'].get('not_checked_budget') == 4


def test_scalar_sidecar_prevents_refetch_and_never_enters_res(tmp_path):
    shared = tmp_path / 'shared.jsonl'; status = tmp_path / 'status.jsonl'
    t = 'KXTEST-26DEC01CCC'
    calls = []
    res = {}
    r1 = S.settle_status([t], res=res, voids={}, bulk=fake_bulk_factory({}, []), fetch=fake_fetch_factory({t: 'scalar'}, calls),
                         shared_cache=str(shared), status_cache=str(status))
    assert r1['status'][t] == 'void_scalar' and calls == [t]
    assert t not in res                      # never in res: y = (res[t] == side) would score it a miss
    assert not shared.exists()               # shared yes/no cache untouched
    rows = [json.loads(l) for l in open(status)]
    assert rows == [dict(rows[0], ticker=t, status='void_scalar')]
    _, voids = S.load_known(str(shared), str(status), str(tmp_path / 'noft.jsonl'))
    calls2 = []
    r2 = S.settle_status([t], res={}, voids=voids, bulk=fake_bulk_factory({}, []), fetch=fake_fetch_factory({t: 'scalar'}, calls2),
                         shared_cache=str(shared), status_cache=str(status))
    assert r2['status'][t] == 'void_scalar' and calls2 == [] and r2['status_gets'] == 0


def test_frozen_settle_public_unchanged():
    src = (ROOT / 'research' / 'strategy_lab' / 'exp221_forward.py').read_text()
    assert 'def settle_public(tickers, res, cp, max_get=400):' in src
