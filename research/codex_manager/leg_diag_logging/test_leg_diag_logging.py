"""Tests for the leg diagnostic logging patch. No live-DB I/O, no live edits."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from engine.book_floor import QuoteIndex, blended, book_floor_prob

ROOT = Path('/workspace/master-betting')
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import leg_diag_log as ldl  # noqa: E402

PATCH = HERE / 'leg_diag_logging.patch'
BUILD5 = 'research/live_snipe/dec03_hp/build5.py'
POOL = 'research/live_snipe/dec03_hp/pool.py'
HELPER = 'research/live_snipe/dec03_hp/leg_diag_log.py'
LIVE_DIR = ROOT / 'research/live_snipe/dec03_hp'
IDENT_KEYS = ('ticker', 'side', 'ask', 'cal_use', 'model_p', 'p_adj', 'floor_rule', 'sport', 'game', 'line')
FROZEN_NOW = 'NOW=datetime(2026,12,3,23,0,tzinfo=timezone.utc)'
FROZEN_TIP = "TIPFLOOR=datetime(2026,12,3,20,0,tzinfo=timezone.utc)"


def _quotes(player='Test Player', event_id='401910000', line=22.5, k_time='2026-12-04T18:00:00Z', p_over=None):
    # -110/-110 is 0.5 no-vig; optional skewed prices if needed later
    def q(side, book='FanDuel', price=-110):
        return dict(league='nba', event_id=event_id, player=player, market='PROP:player_points',
                    book=book, line=line, selection=side, price=price, fetched_at=k_time)
    return [q('over'), q('under'), q('over', 'DraftKings'), q('under', 'DraftKings')]


def test_quote_times_and_lead_h():
    got = ldl.quote_times('2026-12-04T12:00:00-08:00', '2026-12-04T16:00:00-08:00')
    assert got['ts_quote'] == '2026-12-04T12:00:00-08:00'
    assert got['lead_h'] == pytest.approx(4.0)
    assert ldl.quote_times(None, '2026-12-04T16:00:00-08:00') == {'ts_quote': None, 'lead_h': None}
    assert ldl.quote_times('2026-12-04T12:00:00-08:00', None)['lead_h'] is None
    # Z suffix becomes an offset
    z = ldl.iso_with_offset('2026-12-04T20:00:00Z')
    assert z.endswith('+00:00') or z.endswith('+0000')


def test_book_components_match_daily_plan_blended():
    ix = QuoteIndex(_quotes())
    inc = 0.88
    got = ldl.book_components(
        ix, 'nba', '401910000', 'Test Player', 'player_points', 10,
        '2026-12-04T23:00:00Z', '2026-12-04T20:00:00Z', inc, '2026-12-04',
    )
    # Same book_nb as QuoteIndex.fields (daily_plan line 145)
    packed = ix.fields('nba', '401910000', 'Test Player', 'player_points', 10,
                       '2026-12-04T23:00:00Z', '2026-12-04T20:00:00Z')
    assert packed['book_nb'] is not None
    assert got['book_nb'] == pytest.approx(packed['book_nb'])
    assert got['book_nb'] == pytest.approx(book_floor_prob(22.5, 0.5, 10, 'player_points', 'nba'))
    # Same source string as daily_plan line 146
    p_live, source = blended(inc, packed['book_nb'], '2026-12-04')
    assert got['model_source'] == source == 'blend50(model,book_nb)'
    assert got['model_incumbent'] == pytest.approx(inc)
    # The blended live p is NOT stored / not used as incumbent
    assert got['model_incumbent'] != pytest.approx(p_live)


def test_book_components_null_when_no_coverage_or_incumbent():
    ix = QuoteIndex(_quotes())
    none = ldl.book_components(
        ix, 'nba', 'missing', 'Nobody', 'player_points', 10,
        '2026-12-04T23:00:00Z', '2026-12-04T20:00:00Z', 0.88, '2026-12-04',
    )
    assert none['book_nb'] is None
    assert none['model_incumbent'] == pytest.approx(0.88)
    assert none['model_source'] == blended(0.88, None, '2026-12-04')[1]
    empty = ldl.book_components(None, 'nba', None, None, None, None, None, None, None, '2026-12-04')
    assert empty['book_nb'] is None and empty['model_incumbent'] is None
    assert empty['model_source'] == blended(None, None, '2026-12-04')[1]


def test_for_cbb_leg_null_book_fields_but_quote_times():
    got = ldl.for_cbb_leg(dict(tip='2026-12-04T16:00:00-08:00', ts_quote='2026-12-04T12:00:00-08:00'))
    assert got['book_nb'] is None and got['model_incumbent'] is None and got['model_source'] is None
    assert got['ts_quote'] == '2026-12-04T12:00:00-08:00'
    assert got['lead_h'] == pytest.approx(4.0)
    empty = ldl.for_cbb_leg({})
    assert empty['book_nb'] is None and empty['ts_quote'] is None and empty['lead_h'] is None


def test_for_pool_leg_copies_and_looks_up():
    ix = QuoteIndex(_quotes(player='Jane Doe', event_id='E1', line=15.5, k_time='2026-12-04T18:00:00Z'))
    games = {'nba:ATLPHI': {'eid': 'E1', 'tip': '2026-12-04T23:00:00Z'}}
    asof = '2026-12-04T20:00:00Z'
    hit = ldl.for_pool_leg(
        dict(lg='nba', game='ATLPHI', player='Jane Doe', mk='player_points', k=8, side='yes',
             model_p=0.86, tip='2026-12-04T23:00:00Z'),
        ix, games=games, asof=asof, slate_date='2026-12-04',
        default_ts_quote='2026-12-04T19:00:00+00:00',
    )
    packed = ix.fields('nba', 'E1', 'Jane Doe', 'player_points', 8, '2026-12-04T23:00:00Z', asof)
    assert hit['book_nb'] == pytest.approx(packed['book_nb'])
    assert hit['model_incumbent'] == pytest.approx(0.86)
    assert hit['model_source'] == 'blend50(model,book_nb)'
    assert hit['ts_quote'] == '2026-12-04T19:00:00+00:00'
    assert hit['lead_h'] == pytest.approx(4.0)
    # already-logged values (including explicit None) are copied, not looked up
    copied = ldl.for_pool_leg(
        dict(book_nb=None, model_incumbent=None, model_source=None, ts_quote=None, lead_h=None,
             lg='nba', game='ATLPHI', player='Jane Doe', mk='player_points', k=8, side='yes', model_p=0.86),
        ix, games=games, asof=asof, slate_date='2026-12-04',
        default_ts_quote='2026-12-04T19:00:00+00:00',
    )
    assert copied == dict(book_nb=None, model_incumbent=None, model_source=None, ts_quote=None, lead_h=None)
    # NO side without yes_model_p does not invent 1-model_p
    no = ldl.for_pool_leg(
        dict(lg='nba', game='ATLPHI', player='Jane Doe', mk='player_points', k=8, side='no',
             model_p=0.86, tip='2026-12-04T23:00:00Z'),
        ix, games=games, asof=asof, slate_date='2026-12-04',
        default_ts_quote='2026-12-04T19:00:00+00:00',
    )
    assert no['model_incumbent'] is None
    assert no['book_nb'] == pytest.approx(packed['book_nb'])  # still the over book_nb


def _seed_tree(tmp: Path):
    for rel in (BUILD5, POOL, 'research/live_snipe/dec03_hp/refresh_asks.py',
                'research/live_snipe/dec03_hp/cbbpool.py'):
        dest = tmp / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / rel, dest)
    return dest.parent


def test_patch_dry_run_clean_on_temp_and_live_tree(tmp_path):
    _seed_tree(tmp_path)
    r = subprocess.run(['patch', '-p1', '--dry-run', '-i', str(PATCH)],
                       cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    r2 = subprocess.run(['patch', '-p1', '--dry-run', '-i', str(PATCH)],
                        cwd=ROOT, capture_output=True, text=True)
    assert r2.returncode == 0, r2.stdout + r2.stderr
    assert not (LIVE_DIR / 'leg_diag_log.py').exists()


def test_applied_temp_copy_populated_and_null_fields(tmp_path):
    _seed_tree(tmp_path)
    r = subprocess.run(['patch', '-p1', '-i', str(PATCH)], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    import types
    mod = types.ModuleType('leg_diag_log_applied')
    exec((tmp_path / HELPER).read_text(), mod.__dict__)
    ix = QuoteIndex(_quotes(player='Scoot Henderson', event_id='401910099', line=18.5,
                            k_time='2026-12-04T00:30:00Z'))
    games = {'nba:UTAPOR': {'eid': '401910099', 'tip': '2026-12-04T03:00:00+00:00'}}
    hit = mod.for_pool_leg(
        dict(lg='nba', game='UTAPOR', player='Scoot Henderson', mk='player_points', k=10,
             side='yes', model_p=0.87, tip='2026-12-04T03:00:00+00:00'),
        ix, games=games, asof='2026-12-04T01:00:00+00:00', slate_date='2026-12-03',
        default_ts_quote='2026-12-04T00:45:00+00:00',
    )
    assert hit['book_nb'] is not None and 0 < hit['book_nb'] < 1
    assert hit['model_incumbent'] == pytest.approx(0.87)
    assert hit['model_source'] == 'blend50(model,book_nb)'
    assert hit['ts_quote'] == '2026-12-04T00:45:00+00:00'
    assert hit['lead_h'] == pytest.approx(2.25)
    miss = mod.for_pool_leg(
        dict(lg='nba', game='OTHER', player='Nobody', mk='player_points', k=10, side='yes',
             model_p=0.87, tip='2026-12-04T03:00:00+00:00'),
        ix, games={'nba:OTHER': {'eid': 'nope', 'tip': '2026-12-04T03:00:00+00:00'}},
        asof='2026-12-04T01:00:00+00:00', slate_date='2026-12-03',
        default_ts_quote='2026-12-04T00:45:00+00:00',
    )
    assert miss['book_nb'] is None
    assert miss['model_incumbent'] == pytest.approx(0.87)
    # ticket-style leg dict next to model_p / cal_use
    leg = dict(sport='nba', ticker='KXNBAPTS-X', side='yes', model_p=0.87, cal_use=0.85, **hit)
    assert 'book_nb' in leg and 'ts_quote' in leg and 'lead_h' in leg


def _instrument_build5(path: Path, dump: Path):
    t = path.read_text()
    t = t.replace('NOW=datetime.now(timezone.utc)', FROZEN_NOW, 1)
    old_tip = "_h,_m=[int(x) for x in os.environ.get('MINTIP_PT','00:00').split(':')]; TIPFLOOR=datetime.now(PT).replace(hour=_h,minute=_m,second=0,microsecond=0).astimezone(timezone.utc)   # legs from games tipping before this PT clock time are skipped"
    assert old_tip in t, 'TIPFLOOR assignment not found'
    t = t.replace(old_tip, FROZEN_TIP, 1)
    ident = repr(IDENT_KEYS)
    dump_path = repr(str(dump))
    dump_src = (
        "import json as _json; _ident=lambda rows:[{k:l.get(k) for k in " + ident + "} for l in rows]; "
        "open(" + dump_path + ",'w').write(_json.dumps(dict(sel=_ident(sel),cand=_ident(cand),n_sel=len(sel),n_cand=len(cand),"
        "n_u=len(U),fields=[dict(ticker=l.get('ticker'),side=l.get('side'),book_nb=l.get('book_nb'),"
        "model_incumbent=l.get('model_incumbent'),model_source=l.get('model_source'),"
        "ts_quote=l.get('ts_quote'),lead_h=l.get('lead_h'),sport=l.get('sport')) for l in sel[:20]]"
        "),default=str))\n"
    )
    marker = "for l in sel: print('  ',l['sport'],l['game'],l['tip'][11:16],l['leg'][:46],l['market'],l['line'],l['side'],'ask',l['ask'],'sp',l['spread'],'p_adj',round(l['p_adj'],3),'raw',round(l['model_p'],3))\n"
    assert marker in t, 'selected-leg print loop not found'
    t = t.replace(marker, marker + dump_src, 1)
    path.write_text(t)


def test_dry_run_pick_identity_and_logged_fields(tmp_path, monkeypatch):
    monkeypatch.setenv('MAIN_LINE_INDEX', '0')
    tree = tmp_path / 'repo'
    _seed_tree(tree)
    r = subprocess.run(['patch', '-p1', '-i', str(PATCH)], cwd=tree, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr

    def sandbox(name, build5_src, extras=()):
        d = tmp_path / name
        d.mkdir()
        shutil.copy2(build5_src, d / 'build5.py')
        for name_ in ('guards.py', 'pool.json', 'cbbpool.json', 'inj_base_pull.json',
                      'bad_teams.txt', 'rfqs.json', 'main_line_log.py'):
            fp = LIVE_DIR / name_
            if fp.exists():
                shutil.copy2(fp, d / name_)
        for fp in LIVE_DIR.glob('placed_*.json'):
            shutil.copy2(fp, d / fp.name)
        for extra in extras:
            src = tree / extra
            if src.exists():
                shutil.copy2(src, d / Path(extra).name)
        (d / 'livegate.py').write_text("def blocked(minutes=10):\n    return set(), {}\n")
        dump = d / 'dump.json'
        _instrument_build5(d / 'build5.py', dump)
        env = os.environ.copy()
        env.update(MAIN_LINE_INDEX='0', FLOOR='0.80', TARGET='100', POSTED='150',
                   MINLEAD='0', ONLY='nba,nhl,cbb', MINPOSTED_FRAC='0',
                   PYTHONDONTWRITEBYTECODE='1')
        proc = subprocess.run([sys.executable, 'build5.py', 'ZZident', '--dry'],
                              cwd=d, capture_output=True, text=True, env=env, timeout=120)
        return proc, dump

    head_proc, head_dump = sandbox('head', ROOT / BUILD5)
    pat_proc, pat_dump = sandbox('patched', tree / BUILD5, extras=(HELPER,))
    assert head_dump.exists(), head_proc.stdout + '\n' + head_proc.stderr
    assert pat_dump.exists(), pat_proc.stdout + '\n' + pat_proc.stderr
    head = json.loads(head_dump.read_text())
    pat = json.loads(pat_dump.read_text())
    print('IDENTITY n_sel', head['n_sel'], 'n_cand', head['n_cand'], 'n_u', head['n_u'],
          'patched', pat['n_sel'], pat['n_cand'], flush=True)
    assert head['sel'] == pat['sel']
    assert head['cand'] == pat['cand']
    assert pat['n_sel'] == head['n_sel'] and pat['n_cand'] == head['n_cand']
    assert pat['fields'], 'expected selected legs'
    # Index disabled: book_nb is null; quote times still fill from pool built_pt / tip.
    for f in pat['fields']:
        assert f['book_nb'] is None
        if f['sport'] == 'cbb':
            assert f['model_incumbent'] is None and f['model_source'] is None
        if f['side'] == 'yes' and f['sport'] != 'cbb':
            # YES incumbent is copied from model_p even with an empty index
            assert f['model_incumbent'] is not None
        # ts_quote / lead_h should be present when the pool has built_pt and tip
        assert f.get('ts_quote') or f['sport'] in ('cbb', 'nba', 'nhl')
