from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/dec29_rinser/accept_generic.py')
s=p.read_text()
old="_gate([], floor="
new="_gs, _gb = kq.req('GET', '/trade-api/v2/markets/%s' % mt)\n_gate(((_gb or {}).get('market') or {}).get('mve_selected_legs') or [], floor="
assert s.count(old)==1
p.write_text(s.replace(old,new)); print('ok')
g=Path('/workspace/master-betting/research/live_snipe/mandatory_model_gate.py')
s=g.read_text()
old='''    res = gate_legs(legs, **kw)\n    if res["rejected"]:'''
new='''    res = gate_legs(legs, **kw)\n    if not res["kept"] and not res["rejected"]:\n        raise RuntimeError("mandatory model gate: no legs supplied; refusing")\n    if res["rejected"]:'''
assert s.count(old)==1
g.write_text(s.replace(old,new)); print('gate ok')
