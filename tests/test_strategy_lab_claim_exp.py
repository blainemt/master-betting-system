"""BUG-020: concurrent Strategy Lab runs must never get the same experiment number."""
import importlib.util, json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

P = Path(__file__).resolve().parents[1] / 'research' / 'strategy_lab' / 'claim_exp.py'


def mod():
    s = importlib.util.spec_from_file_location('claim_exp_t', P); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def _one(d):
    return mod().claim(d, 'w', 't')[0]


def test_next_after_files_log_and_claims(tmp_path):
    (tmp_path / 'exp232_x.py').write_text(''); (tmp_path / 'EXPERIMENT_LOG.md').write_text('## Exp 234: y\n')
    m = mod()
    assert m.claim(tmp_path, 'a', 'x') == [235]
    assert m.claim(tmp_path, 'b', 'y', count=2) == [236, 237]
    assert [json.loads(l)['n'] for l in (tmp_path / 'exp_claims.jsonl').read_text().splitlines()] == [235, 236, 237]


def test_concurrent_claims_are_unique(tmp_path):
    (tmp_path / 'exp10_a.py').write_text('')
    with ProcessPoolExecutor(8) as ex:
        got = list(ex.map(_one, [str(tmp_path)] * 24))
    assert sorted(got) == list(range(11, 35))
