"""Offline check of the 70%-of-target accept floor wiring in place2.py (source-level) and the arithmetic."""
import re
src=open(__import__('os').path.join(__import__('os').path.dirname(__file__),'place2.py')).read()
assert "(n/allin)<0.70*float(_tm)" in src and "r.get('target_multiple')" in src
def fails(n,allin,tm): return bool(tm) and (n/allin)<0.70*tm
assert fails(33.02,1.0579,50)          # GCa: 31.2x on 50x -> refused
assert not fails(815.38,1.0469,1000)   # GJa 778.9x ok
assert not fails(61.62,1.0539,50)      # GAa 58.5x ok
assert not fails(10,1.0,None)
print('ok')
