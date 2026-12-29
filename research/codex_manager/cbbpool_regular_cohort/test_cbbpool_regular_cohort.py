"""CM-18: regular-season CBB cohort + cal_use = min(ask, p_cal). Runs only on copies/patches in this folder."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]  # /workspace/master-betting
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO))

from regular_cohort import (  # noqa: E402  — vendored follow-up copy
    bucket_obs,
    bucket_obs_all,
    cbb_cal_use,
    regular_table,
    recalibrate_leg,
)

EXPECTED = [
    ('synthetic_alt_spread', '70%-75%', 2314, 0.725, 0.627),
    ('synthetic_alt_spread', '75%-80%', 2207, 0.774, 0.681),
    ('synthetic_alt_spread', '80%-85%', 1947, 0.825, 0.734),
    ('synthetic_alt_spread', '85%-90%', 1838, 0.875, 0.792),
    ('synthetic_alt_spread', '90%-95%', 1685, 0.925, 0.866),
    ('moneyline', '80%-85%', 951, 0.825, 0.761),
    ('moneyline', '85%-90%', 932, 0.875, 0.814),
    ('synthetic_alt_total', '80%-85%', 6359, 0.826, 0.822),
]

LIVE = [
    REPO / 'research/live_snipe/dec03_hp/cbbpool.py',
    REPO / 'research/live_snipe/dec03_hp/build5.py',
    REPO / 'research/cbb/evaluate.py',
    REPO / 'research/cbb/regular_cohort.py',
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture(scope='module')
def live_hashes():
    return {p: sha256(p) for p in LIVE if p.exists()}


def test_finding_table_n_weighted():
    t = regular_table()
    for kind, bucket, n, pred, obs in EXPECTED:
        row = t[(t.kind == kind) & (t.bucket == bucket)].iloc[0]
        assert abs(row.n - n) < 1
        assert abs(row.predicted - pred) < 0.001
        assert abs(row.observed - obs) < 0.001


def test_bucket_obs_uses_regular_not_all():
    obs, n = bucket_obs('synthetic_alt_spread', 0.82)
    obs_all, _ = bucket_obs_all('synthetic_alt_spread', 0.82)
    assert abs(obs - 0.734) < 0.001
    assert abs(n - 1947) < 1
    assert abs(obs_all - 0.794) < 0.001
    assert obs < obs_all
    # totals essentially unchanged
    obs_t, _ = bucket_obs('synthetic_alt_total', 0.82)
    obs_t_all, _ = bucket_obs_all('synthetic_alt_total', 0.82)
    assert abs(obs_t - 0.822) < 0.001
    assert abs(obs_t - obs_t_all) < 0.01
    assert bucket_obs('synthetic_alt_spread', -1)[0] is None


def test_cbb_cal_use_is_min_ask_pcal():
    assert cbb_cal_use(0.84, 0.734) == pytest.approx(0.734)
    assert cbb_cal_use(0.70, 0.86) == pytest.approx(0.70)
    assert cbb_cal_use(0.85, 0.85) == pytest.approx(0.85)
    assert cbb_cal_use(0.84, None) is None
    # score component used by build5.score
    ask, p_cal = 0.84, 0.734
    assert cbb_cal_use(ask, p_cal) / ask < 1
    assert 0.84 / 0.84 == 1  # old policy (cal_use = ask) always scored 1.0


def test_regular_table_prefers_explicit_cohort():
    raw = pd.read_csv(REPO / 'research/cbb/reliability.csv')
    derived = regular_table(raw)
    # synthesize an explicit regular row with a sentinel observed
    extra = derived.iloc[[0]].copy()
    extra['observed'] = 0.123456
    combined = pd.concat([raw, extra], ignore_index=True)
    got = regular_table(combined)
    assert set(got.cohort) == {'regular'}
    match = got[(got.kind == extra.kind.iloc[0]) & (got.bucket == extra.bucket.iloc[0])]
    assert abs(match.iloc[0].observed - 0.123456) < 1e-12


def test_recalibrate_leg_rewrites_p_cal():
    leg = dict(kind='synthetic_alt_spread', model_p=0.82, p_cal=0.794)
    out = recalibrate_leg(leg)
    assert abs(out['p_cal'] - 0.734) < 0.001
    assert abs(out['p_cal_regular'] - 0.734) < 0.001
    assert abs(out['p_cal_all'] - 0.794) < 0.001
    assert out['cal_cohort'] == 'regular'


def test_dec03_placed_fixture_before_after():
    fixture = json.loads((HERE / 'placed_cbb_legs_dec03_fixture.json').read_text())
    assert len(fixture) == 62
    assert sum(1 for r in fixture if r['below_ask_all']) == 22
    assert sum(1 for r in fixture if r['below_ask_regular']) == 30
    assert sum(1 for r in fixture if r['score_ratio_new'] < 1) == 30
    assert all(abs(r['score_ratio_old'] - 1) < 1e-12 for r in fixture)
    assert all(abs(r['cal_use_old'] - r['ask']) < 1e-12 for r in fixture)
    assert all(abs(r['cal_use_new'] - min(r['ask'], r['p_cal_regular'])) < 1e-12 for r in fixture)
    # independent recompute from model_p
    for r in fixture:
        obs, _ = bucket_obs(r['kind'], r['model_p'])
        assert abs(obs - r['p_cal_regular']) < 1e-9
        assert abs(obs - r['p_cal_regular_recomputed']) < 1e-9


def test_patched_copies_compile_and_contain_policy():
    for name in [
        'patched_cbbpool_copy.py',
        'patched_build5_copy.py',
        'patched_evaluate_copy.py',
        'regular_cohort.py',
        'build5_floor_on_pcal.py',
    ]:
        src = (HERE / name).read_text()
        ast.parse(src)
        subprocess.check_call([sys.executable, '-m', 'py_compile', str(HERE / name)])
    b5 = (HERE / 'patched_build5_copy.py').read_text()
    assert "cal_use=min(a, c['p_cal'])" in b5
    assert "c['p_cal']<F" in b5
    assert 'cal_use<F' not in b5  # recommended copy keeps the floor on p_cal
    ev = (HERE / 'patched_evaluate_copy.py').read_text()
    assert ev.count("('regular',") == 2
    pool = (HERE / 'patched_cbbpool_copy.py').read_text()
    assert 'regular_table' in pool
    assert '--recalibrate' in pool
    # recalibrate exits before Kalshi fetch
    assert pool.index("sys.exit(0)") < pool.index("fetch('KXNCAAMBGAME')")


def test_followup_and_evaluate_patches_dry_run(live_hashes, tmp_path):
    """Patches apply to copies; live files are not written by this test."""
    before = dict(live_hashes)
    for patch, snap, dest_name in [
        ('evaluate.patch', HERE / 'evaluate_orig_snapshot.py', 'evaluate.py'),
        ('regular_cohort_followup.patch', REPO / 'research/cbb/regular_cohort.py', 'regular_cohort.py'),
        ('build5_floor_on_pcal.patch', REPO / 'research/live_snipe/dec03_hp/build5.py', 'build5.py'),
    ]:
        out = tmp_path / dest_name
        # Use a working copy so we never write the live path
        work = tmp_path / f'src_{dest_name}'
        work.write_bytes(snap.read_bytes())
        r = subprocess.run(
            ['patch', '-p1', '--dry-run', str(HERE / patch)],
            cwd=REPO, capture_output=True, text=True,
        )
        assert r.returncode == 0, r.stdout + r.stderr
        # actual apply onto the isolated copy via -o
        r2 = subprocess.run(
            ['patch', '-p1', '-o', str(out), str(work), str(HERE / patch)],
            cwd=REPO, capture_output=True, text=True,
        )
        # -p1 with a standalone file may fail because the patch has a repo-relative path;
        # fall back to applying in a mini tree.
        if r2.returncode != 0:
            tree = tmp_path / f'tree_{dest_name}'
            rel = {
                'evaluate.py': 'research/cbb/evaluate.py',
                'regular_cohort.py': 'research/cbb/regular_cohort.py',
                'build5.py': 'research/live_snipe/dec03_hp/build5.py',
            }[dest_name]
            target = tree / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(snap.read_bytes())
            r3 = subprocess.run(
                ['patch', '-p1', '-i', str(HERE / patch)],
                cwd=tree, capture_output=True, text=True,
            )
            assert r3.returncode == 0, r3.stdout + r3.stderr
            out.write_bytes(target.read_bytes())
        assert out.exists() and out.stat().st_size > 0
    after = {p: sha256(p) for p in before}
    assert after == before


def test_importing_helper_makes_no_network(monkeypatch):
    import socket
    def boom(*a, **k):
        raise AssertionError('network call during regular_cohort use')
    monkeypatch.setattr(socket, 'socket', boom)
    t = regular_table()
    bucket_obs('synthetic_alt_spread', 0.82)
    cbb_cal_use(0.84, 0.734)
    assert len(t) > 0


def test_regular_cohort_module_has_no_kalshi_imports():
    src = (HERE / 'regular_cohort.py').read_text()
    tree = ast.parse(src)
    imported = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported += [n.name.split('.')[0] for n in node.names]
        elif isinstance(node, ast.ImportFrom):
            imported.append((node.module or '').split('.')[0])
    assert 'kq' not in imported
    assert 'requests' not in imported
    assert 'urllib' not in imported
    assert 'kq' not in src and 'urlopen' not in src
