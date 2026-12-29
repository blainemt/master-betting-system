import ast
import hashlib
import importlib
import os
from pathlib import Path
import socket
import subprocess
import sys
import urllib.request

import pytest

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(HERE))
import place2_guards as g


def leg(**kw):
    return dict({'leg': 'Example Player', 'team': 'NY', 'sport': 'nba', 'side': 'yes', 'live_ask': .9}, **kw)


def test_new_out_and_aliases():
    a = leg()
    fresh = {'NYK': ['José Smith Jr.', 'Old Player']}
    kept, dropped = g.new_out_drop([a], fresh, {'NY': ['old player']})
    assert not kept and 'José Smith Jr.' in dropped[0]['reason']
    assert g.new_out_drop([a], fresh, {'NYK': ['jose smith', 'OLD PLAYER']}) == ([a], [])
    assert g.new_out_drop([a], [{'team': 'NYK', 'player': 'José Smith III', 'status': 'Out'}], {'NY': ['JOSE SMITH']}) == ([a], [])
    own = leg(leg='José Smith IV', side='no', sport='nhl')
    assert g.new_out_drop([own], fresh, {'NY': ['Jose Smith']})[1][0]['reason'].startswith('player Out')
    assert g.new_out_drop([leg(out_at_build=['old player'])], {'NYK': ['Old Player']})[1] == []


@pytest.mark.parametrize('report,ok', [(None, False), (None, True), ({}, False), ([], False)])
def test_failed_report(report, ok):
    nba, cbb = leg(), leg(sport='cbb')
    kept, dropped = g.new_out_drop([nba, cbb], report, fresh_ok=ok)
    assert kept == [cbb] and dropped[0]['reason'] == 'no fresh injury report'


def test_empty_success():
    a = leg()
    assert g.new_out_drop([a], {}, fresh_ok=True) == ([a], [])


@pytest.mark.parametrize('price,expected', [(.949, True), (.95, False), (.99, False), (None, False)])
def test_yes_price(price, expected):
    a = leg(live_ask=price)
    assert bool(g.reject_yes_ge_95c([a])[0]) == expected


def test_yes_side_and_freshness():
    a = leg(side='no', live_ask=None)
    missing_side = {'leg': 'A', 'live_ask': .95}
    fresh = leg(ask_at_place=.96, live_ask=.5)
    kept, rejected = g.reject_yes_ge_95c([a, missing_side, fresh])
    assert kept == [a] and len(rejected) == 2


@pytest.mark.parametrize('override', [0.0, 0.1, -1, None, 'abc', float('nan'), float('inf')])
def test_floor_cannot_lower(override):
    assert g.enforce_min_quote({'pct': .59}, override)[0] is False
    assert g.enforce_min_quote({'pct': .60}, override) == (True, [], .60)


def test_floor_raise_and_invalid():
    assert g.enforce_min_quote({'pct': .7}, .8)[0] is False
    assert g.enforce_min_quote({'pct': .8}, .8) == (True, [], .8)
    assert not g.enforce_min_quote({})[0]
    assert not g.enforce_min_quote({'pct': float('nan')})[0]
    assert g.enforce_min_quote({'y': .5, 'posted_mult': 2})[0]


@pytest.mark.parametrize('value', ['0', '0.0', '-1', 'nan', 'abc'])
def test_env_cannot_bypass(monkeypatch, value):
    monkeypatch.setenv('MINPCT', value)
    assert g.effective_minpct(os.environ['MINPCT']) == .60
    assert not g.enforce_min_quote({'pct': .59}, g.effective_minpct(os.environ['MINPCT']))[0]


def test_no_network(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError('network attempted')
    monkeypatch.setattr(socket, 'socket', blocked)
    monkeypatch.setattr(urllib.request, 'urlopen', blocked)
    mod = importlib.reload(g)
    mod.new_out_drop([leg()], {}, fresh_ok=True)
    mod.reject_yes_ge_95c([leg()])
    mod.enforce_min_quote({'pct': .6})
    mod.effective_minpct('0')


def test_module_stdlib_and_no_order_calls():
    source = (HERE / 'place2_guards.py').read_text()
    tree = ast.parse(source)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            assert all(a.name.split('.')[0] in sys.stdlib_module_names for a in node.names)
        if isinstance(node, ast.ImportFrom):
            assert node.module.split('.')[0] in sys.stdlib_module_names
    for forbidden in ('kq', 'requests', 'urlopen', 'PUT'):
        assert forbidden not in source


def test_patch_copy_and_live_unchanged(tmp_path):
    live = ROOT / 'research/live_snipe/dec02_hp/place2.py'
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    before = digest(live)
    copy = tmp_path / 'place2.py'
    copy.write_bytes((HERE / 'place2_orig_snapshot.py').read_bytes())
    with (HERE / 'place2_guards.patch').open('rb') as patch:
        subprocess.run(['patch', '-p0', str(copy)], stdin=patch, check=True, capture_output=True)
    subprocess.run([sys.executable, '-m', 'py_compile', str(copy)], check=True)
    text = copy.read_text()
    assert text == (HERE / 'patched_place2_copy.py').read_text()
    assert 'enforce_min_quote' in text.split('def cands(')[1].split('\nb1=')[0]
    section = text.split('def recheck(')[1].split('def quotes(')[0]
    assert 'new_out_drop' in section and 'reject_yes_ge_95c' in section
    final = text.split('# Re-pull both ESPN feeds')[1].split("st,resp=kq.req('PUT'")[0]
    assert 'new_out_drop' in final and 'reject_yes_ge_95c' in final and 'sys.exit(4)' in final
    assert digest(live) == before
