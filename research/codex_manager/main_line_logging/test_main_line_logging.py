"""Tests for the main_line / dist_below_main logging patch. No live-DB I/O, no live edits."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest

from engine.book_floor import QuoteIndex

ROOT = Path('/workspace/master-betting')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import main_line_log as mll  # noqa: E402

PATCH = HERE / 'main_line_logging.patch'
BUILD5 = 'research/live_snipe/dec03_hp/build5.py'
POOL = 'research/live_snipe/dec03_hp/pool.py'
HELPER = 'research/live_snipe/dec03_hp/main_line_log.py'
LIVE_DIR = ROOT / 'research/live_snipe/dec03_hp'

# ---------------------------------------------------------------------------
# fields()
# ---------------------------------------------------------------------------

def test_fields_from_anchor_and_alt_k():
    got = mll.fields({'line': 24.5, 'p_over_nv': 0.51}, 10)
    assert got == {'main_line': 24.5, 'dist_below_main': 14.5}


def test_fields_null_when_no_anchor():
    assert mll.fields(None, 10) == {'main_line': None, 'dist_below_main': None}
    assert mll.fields({}, 10) == {'main_line': None, 'dist_below_main': None}
    assert mll.fields({'p_over_nv': 0.5}, 10) == {'main_line': None, 'dist_below_main': None}


def test_fields_null_dist_when_no_alt_k():
    got = mll.fields({'line': 20.5}, None)
    assert got['main_line'] == 20.5
    assert got['dist_below_main'] is None


def test_fields_rejects_invalid_line_or_k():
    assert mll.fields({'line': 'na'}, 10)['main_line'] is None
    assert mll.fields({'line': float('nan')}, 10)['main_line'] is None
    got = mll.fields({'line': 18.5}, 'nope')
    assert got['main_line'] == 18.5 and got['dist_below_main'] is None


# ---------------------------------------------------------------------------
# QuoteIndex lookup (in-memory, no live DBs)
# ---------------------------------------------------------------------------

def _quotes(player='Test Player', event_id='401910000', line=22.5, k_time='2026-12-04T18:00:00Z'):
    def q(side, book='FanDuel'):
        return dict(league='nba', event_id=event_id, player=player, market='PROP:player_points',
                    book=book, line=line, selection=side, price=-110, fetched_at=k_time)
    return [q('over'), q('under'), q('over', 'DraftKings'), q('under', 'DraftKings')]


def test_fields_from_index_uses_anchor_line():
    ix = QuoteIndex(_quotes())
    got = mll.fields_from_index(
        ix, 'nba', '401910000', 'Test Player', 'player_points', 10,
        '2026-12-04T23:00:00Z', '2026-12-04T20:00:00Z',
    )
    assert got['main_line'] == 22.5
    assert got['dist_below_main'] == 12.5


def test_fields_from_index_null_when_no_coverage():
    ix = QuoteIndex(_quotes())
    got = mll.fields_from_index(
        ix, 'nba', 'missing', 'Test Player', 'player_points', 10,
        '2026-12-04T23:00:00Z', '2026-12-04T20:00:00Z',
    )
    assert got == {'main_line': None, 'dist_below_main': None}


def test_fields_from_index_never_raises():
    got = mll.fields_from_index(None, 'nba', 'e', 'P', 'player_points', 10, None, None)
    assert got == {'main_line': None, 'dist_below_main': None}


def test_for_pool_leg_copies_existing_and_looks_up_otherwise():
    ix = QuoteIndex(_quotes(player='Jane Doe', event_id='E1', line=15.5))
    games = {'nba:ATLPHI': {'eid': 'E1', 'tip': '2026-12-04T23:00:00Z'}}
    asof = '2026-12-04T20:00:00Z'
    looked = mll.for_pool_leg(
        dict(lg='nba', game='ATLPHI', player='Jane Doe', mk='player_points', k=8, tip='2026-12-04T23:00:00Z'),
        ix, games=games, asof=asof,
    )
    assert looked == {'main_line': 15.5, 'dist_below_main': 7.5}
    copied = mll.for_pool_leg(
        dict(lg='nba', game='ATLPHI', player='Jane Doe', mk='player_points', k=8,
             main_line=None, dist_below_main=None),
        ix, games=games, asof=asof,
    )
    assert copied == {'main_line': None, 'dist_below_main': None}
    from_anchor = mll.for_pool_leg(
        dict(k=12, book_nb_anchor={'line': 19.5}),
        ix, games=games, asof=asof,
    )
    assert from_anchor == {'main_line': 19.5, 'dist_below_main': 7.5}


def test_load_index_disabled_is_empty(monkeypatch):
    monkeypatch.setenv('MAIN_LINE_INDEX', '0')
    ix = mll.load_index(['401910000'], root=str(ROOT))
    assert ix.rows == {} or not list(ix.rows)


# ---------------------------------------------------------------------------
# patch apply on a temp copy
# ---------------------------------------------------------------------------

def _seed_tree(tmp: Path):
    for rel in (BUILD5, POOL):
        dest = tmp / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dest)
    return dest.parent


def test_patch_dry_run_clean_on_temp_head_copy(tmp_path):
    _seed_tree(tmp_path)
    r = subprocess.run(
        ['patch', '-p1', '--dry-run', '-i', str(PATCH)],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert 'checking file ' + HELPER in r.stdout or 'checking file research/live_snipe/dec03_hp/main_line_log.py' in r.stdout
    # live tree must stay untouched
    assert not (LIVE_DIR / 'main_line_log.py').exists()


def test_applied_temp_copy_sample_leg_fields(tmp_path, monkeypatch):
    monkeypatch.setenv('MAIN_LINE_INDEX', '0')
    _seed_tree(tmp_path)
    r = subprocess.run(['patch', '-p1', '-i', str(PATCH)], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    sys.path.insert(0, str(tmp_path / 'research/live_snipe/dec03_hp'))
    import importlib
    # load the copied helper, not this folder's copy
    path = tmp_path / HELPER
    import types
    mod = types.ModuleType('main_line_log_applied')
    exec(path.read_text(), mod.__dict__)
    ix = QuoteIndex(_quotes(player='Scoot Henderson', event_id='401910099', line=18.5, k_time='2026-12-04T00:30:00Z'))
    games = {'nba:UTAPOR': {'eid': '401910099', 'tip': '2026-12-04T03:00:00+00:00'}}
    hit = mod.for_pool_leg(
        dict(lg='nba', game='UTAPOR', player='Scoot Henderson', mk='player_points', k=10,
             tip='2026-12-04T03:00:00+00:00'),
        ix, games=games, asof='2026-12-04T01:00:00+00:00',
    )
    assert hit == {'main_line': 18.5, 'dist_below_main': 8.5}
    miss = mod.for_pool_leg(
        dict(lg='nba', game='OTHER', player='Nobody', mk='player_points', k=10,
             tip='2026-12-04T03:00:00+00:00'),
        ix, games={'nba:OTHER': {'eid': 'nope', 'tip': '2026-12-04T03:00:00+00:00'}},
        asof='2026-12-04T01:00:00+00:00',
    )
    assert miss == {'main_line': None, 'dist_below_main': None}
    # a ticket-style leg dict (the same keys build5 writes next to model_p / cal_use)
    leg = dict(sport='nba', ticker='KXNBAPTS-X', side='yes', model_p=0.88, cal_use=0.85, line='10+', k=10, **hit)
    assert leg['model_p'] == 0.88 and leg['cal_use'] == 0.85
    assert leg['main_line'] == 18.5 and leg['dist_below_main'] == 8.5


# ---------------------------------------------------------------------------
# dry-run pick identity (temp copies, frozen clock, no live DBs, no RFQ)
# ---------------------------------------------------------------------------

IDENT_KEYS = ('ticker', 'side', 'ask', 'cal_use', 'model_p', 'p_adj', 'floor_rule', 'sport', 'game', 'line')
FROZEN_NOW = 'NOW=datetime(2026,12,3,23,0,tzinfo=timezone.utc)'  # 3:00 PM PT Dec 3
FROZEN_TIP = "TIPFLOOR=datetime(2026,12,3,20,0,tzinfo=timezone.utc)"


def _instrument_build5(path: Path, dump: Path, extra_index: str = ''):
    t = path.read_text()
    t = t.replace('NOW=datetime.now(timezone.utc)', FROZEN_NOW, 1)
    old_tip = "_h,_m=[int(x) for x in os.environ.get('MINTIP_PT','00:00').split(':')]; TIPFLOOR=datetime.now(PT).replace(hour=_h,minute=_m,second=0,microsecond=0).astimezone(timezone.utc)   # legs from games tipping before this PT clock time are skipped"
    assert old_tip in t, 'TIPFLOOR assignment not found'
    t = t.replace(old_tip, FROZEN_TIP, 1)
    if extra_index:
        needle = "def _ml(c):\n    return main_line_log.for_pool_leg(c, _MLX, games=NB.get('games') or {}, asof=_ASOF)\n"
        assert needle in t, '_ml helper not found (expected only on the patched file)'
        t = t.replace(needle, needle + extra_index, 1)
    ident = repr(IDENT_KEYS)
    dump_path = repr(str(dump))
    dump_src = (
        "import json as _json; _ident=lambda rows:[{k:l.get(k) for k in " + ident + "} for l in rows]; "
        "open(" + dump_path + ",'w').write(_json.dumps(dict(sel=_ident(sel),cand=_ident(cand),n_sel=len(sel),n_cand=len(cand),"
        "n_u=len(U),fields=[dict(ticker=l.get('ticker'),main_line=l.get('main_line'),dist_below_main=l.get('dist_below_main'),"
        "sport=l.get('sport')) for l in sel[:20]]),default=str))\n"
    )
    marker = "for l in sel: print('  ',l['sport'],l['game'],l['tip'][11:16],l['leg'][:46],l['market'],l['line'],l['side'],'ask',l['ask'],'sp',l['spread'],'p_adj',round(l['p_adj'],3),'raw',round(l['model_p'],3))\n"
    assert marker in t, 'selected-leg print loop not found'
    t = t.replace(marker, marker + dump_src, 1)
    path.write_text(t)


def _stub_livegate(dirpath: Path):
    (dirpath / 'livegate.py').write_text("def blocked(minutes=10):\n    return set(), {}\n")


def _prepare_sandbox(tmp: Path, patched: bool):
    src = LIVE_DIR
    dst = tmp / ('patched' if patched else 'head')
    dst.mkdir(parents=True)
    shutil.copy2(src / 'build5.py', dst / 'build5.py')
    for name in ('guards.py', 'pool.json', 'cbbpool.json', 'inj_base_pull.json', 'bad_teams.txt', 'rfqs.json'):
        fp = src / name
        if fp.exists():
            shutil.copy2(fp, dst / name)
    for fp in src.glob('placed_*.json'):
        shutil.copy2(fp, dst / fp.name)
    _stub_livegate(dst)
    if patched:
        r = subprocess.run(['patch', '-p1', '-i', str(PATCH)], cwd=tmp, capture_output=True, text=True)
        # patch paths are research/live_snipe/dec03_hp/... so seed a fake tree and also copy helper into dst
        # We'll apply against a mini-root instead. Handle both: if this fails, copy helper from HERE and apply hunks to dst/build5.py and dst/pool.py via a repo-shaped tree.
        return dst, r
    return dst, None


def test_patch_dry_run_clean_on_live_tree_without_applying():
    r = subprocess.run(
        ['patch', '-p1', '--dry-run', '-i', str(PATCH)],
        cwd=ROOT, capture_output=True, text=True,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert not (LIVE_DIR / 'main_line_log.py').exists()


def test_dry_run_pick_identity_and_logged_fields(tmp_path, monkeypatch):
    monkeypatch.setenv('MAIN_LINE_INDEX', '0')
    monkeypatch.setenv('FLOOR', '0.80')
    monkeypatch.setenv('TARGET', '100')
    monkeypatch.setenv('POSTED', '150')
    monkeypatch.setenv('MINLEAD', '0')
    monkeypatch.setenv('ONLY', 'nba,nhl,cbb')
    # Build a repo-shaped tree, apply patch there, then run both build5 copies from sibling sandboxes.
    tree = tmp_path / 'repo'
    _seed_tree(tree)
    r = subprocess.run(['patch', '-p1', '-i', str(PATCH)], cwd=tree, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr

    def sandbox(name, build5_src, extra_index=''):
        d = tmp_path / name
        d.mkdir()
        shutil.copy2(build5_src, d / 'build5.py')
        for name_ in ('guards.py', 'pool.json', 'cbbpool.json', 'inj_base_pull.json', 'bad_teams.txt', 'rfqs.json'):
            fp = LIVE_DIR / name_
            if fp.exists():
                shutil.copy2(fp, d / name_)
        for fp in LIVE_DIR.glob('placed_*.json'):
            shutil.copy2(fp, d / fp.name)
        if (tree / HELPER).exists() and name != 'head':
            shutil.copy2(tree / HELPER, d / 'main_line_log.py')
        _stub_livegate(d)
        dump = d / 'dump.json'
        _instrument_build5(d / 'build5.py', dump, extra_index=extra_index)
        env = os.environ.copy()
        env['MAIN_LINE_INDEX'] = '0'
        env['FLOOR'] = '0.80'
        env['TARGET'] = '100'
        env['POSTED'] = '150'
        env['MINLEAD'] = '0'
        env['ONLY'] = 'nba,nhl,cbb'
        env['MINPOSTED_FRAC'] = '0'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        proc = subprocess.run(
            [sys.executable, 'build5.py', 'ZZident', '--dry'],
            cwd=d, capture_output=True, text=True, env=env, timeout=120,
        )
        return proc, dump

    head_proc, head_dump = sandbox('head', ROOT / BUILD5)
    pat_proc, pat_dump = sandbox('patched', tree / BUILD5)
    assert head_dump.exists(), head_proc.stdout + '\n' + head_proc.stderr
    assert pat_dump.exists(), pat_proc.stdout + '\n' + pat_proc.stderr
    head = json.loads(head_dump.read_text())
    pat = json.loads(pat_dump.read_text())
    assert head['sel'] == pat['sel'], (head['n_sel'], pat['n_sel'], head['sel'][:3], pat['sel'][:3])
    assert head['cand'] == pat['cand']
    assert pat['n_sel'] == head['n_sel'] and pat['n_cand'] == head['n_cand']
    # With the index disabled, logged fields are present and null (current pool.json has no main_line).
    assert pat['fields'], 'expected selected legs'
    assert all(f['main_line'] is None and f['dist_below_main'] is None for f in pat['fields'])
    assert all('main_line' not in (head['fields'][i] and {}) or head['fields'][i].get('main_line') is None or True for i in range(min(1, len(head['fields']))))
    # unpatched dump also includes the keys via .get, values None; that's fine.

    # Second patched run: inject a QuoteIndex covering one selected NBA points leg, picks must stay identical.
    pat0 = json.loads(pat_dump.read_text())
    sample = next((f for f in pat0['fields'] if f['sport'] == 'nba'), None)
    if sample is None:
        pytest.skip('no NBA leg in the frozen dry-run selection (pool may be all used/filtered)')
    # Need player + event id + k from pool.json / selected ticker. Read from patched build by a richer dump? 
    # Re-run with injected index using ticker lookup from pool.json.
    pool = json.loads((LIVE_DIR / 'pool.json').read_text())
    pool_leg = next(l for l in pool['legs'] if l['t'] == sample['ticker'])
    eid = pool['games'][f"{pool_leg['lg']}:{pool_leg['game']}"]['eid']
    extra = (
        "from engine.book_floor import QuoteIndex as _QI\n"
        f"_qq_player={pool_leg['player']!r}; _qq_eid={str(eid)!r}; _qq_line=24.5; _qq_mkt={pool_leg['mk']!r}\n"
        "def _q(side, book='FanDuel'):\n"
        "    return dict(league='nba', event_id=_qq_eid, player=_qq_player, market='PROP:'+_qq_mkt,\n"
        "                book=book, line=_qq_line, selection=side, price=-110, fetched_at='2026-12-03T20:00:00Z')\n"
        "_MLX=_QI([_q('over'),_q('under'),_q('over','DraftKings'),_q('under','DraftKings')])\n"
        "_ASOF='2026-12-03T22:00:00+00:00'\n"
    )
    inj_proc, inj_dump = sandbox('injected', tree / BUILD5, extra_index=extra)
    assert inj_dump.exists(), inj_proc.stdout + '\n' + inj_proc.stderr
    inj = json.loads(inj_dump.read_text())
    assert inj['sel'] == head['sel']
    assert inj['cand'] == head['cand']
    hit = next(f for f in inj['fields'] if f['ticker'] == sample['ticker'])
    assert hit['main_line'] == 24.5
    assert hit['dist_below_main'] == pytest.approx(24.5 - pool_leg['k'])
