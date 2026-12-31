import sys, tempfile, pathlib
sys.path.insert(0, '.')
import pytest
sys.argv=['x']
import tests.test_preplacement_gate as T
import research.bankroll.stake_schedule as ss
ss.default_stake = lambda *a, **k: 5.0
tmp = pathlib.Path(tempfile.mkdtemp())
r = T._pc([T._pc_leg(1), T._pc_leg(2)], tmp)
print(r.decision, r.allowed, (r.prebet_audit or {}).get('verdict') if isinstance(r.prebet_audit, dict) else r.prebet_audit)
print([n for n in r.notes if 'prot' in n.lower() or 'audit' in n.lower()][:6])
print('legs', [l.get('ticker') for l in (getattr(r,'legs',None) or [])][:4])
