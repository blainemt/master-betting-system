"""BUG-024: dec09_hp receipts must name the dec09_hp script, not a hardcoded dec08_hp path."""
import os, sys, re
D = '/workspace/master-betting/research/live_snipe/dec09_hp'

def _load():
    sys.path.insert(0, D)
    import importlib
    import leg_log_fields
    importlib.reload(leg_log_fields)
    return leg_log_fields

def test_script_name_uses_real_dir():
    llf = _load()
    assert llf.script_name(os.path.join(D, 'pp4.py')) == 'research/live_snipe/dec09_hp/pp4.py'
    assert llf.script_name(os.path.join(D, 'pp3.py')) == 'research/live_snipe/dec09_hp/pp3.py'

def test_script_name_relative_path_from_cwd():
    llf = _load()
    old = os.getcwd()
    try:
        os.chdir(D)
        assert llf.script_name('pp4.py') == 'research/live_snipe/dec09_hp/pp4.py'
    finally:
        os.chdir(old)

def test_no_hardcoded_dec08_source_in_dec09_placers():
    for f in ('build5.py', 'leg_log_fields.py'):
        s = open(os.path.join(D, f)).read()
        assert "source='dec08_hp'" not in s, f
        assert "return 'research/live_snipe/dec08_hp/'" not in s, f
