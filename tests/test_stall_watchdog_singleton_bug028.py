import subprocess, sys, importlib.util
from pathlib import Path
R = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('c', R/'research/bugs/check_stall_watchdog_singleton.py'); c = importlib.util.module_from_spec(spec); spec.loader.exec_module(c)
PS = """ 439744 22:30:46 /bin/bash research/stall_watchdog.sh
2353398 16-20:41:38 bash research/stall_watchdog.sh
3517768 00:18 timeout 3h nice -n 5 codex exec prompt mentions research/stall_watchdog.sh
 12 01:00 grep stall_watchdog
"""
def test_counts_both_launch_forms_not_mentions():
    assert [p for p,_,_ in c.instances(PS)] == [439744, 2353398]
def test_single_ok(tmp_path):
    f = tmp_path/'ps.txt'; f.write_text(PS.splitlines()[1] + '\n')
    assert c.main(['--ps-file', str(f)]) == 0
def test_dup_flags(tmp_path):
    f = tmp_path/'ps.txt'; f.write_text(PS)
    assert c.main(['--ps-file', str(f)]) == 2
def test_patch_applies_and_guards(tmp_path):
    p = R/'research/bugs/stall_watchdog_singleton.patch'
    assert subprocess.run(['git','apply','--check',str(p)], cwd=R).returncode == 0
    s = (R/'research/stall_watchdog.sh').read_text()
    assert 'flock' not in s  # not yet applied (protected)
    txt = p.read_text(); assert 'flock -n 9 || exit 0' in txt
