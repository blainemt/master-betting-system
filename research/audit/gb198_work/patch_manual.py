from pathlib import Path
ROOT=Path('/workspace/master-betting')
GATE_PM = """ legs=rec['legs']\n # GB-198 mandatory shared model gate (fresh model_p >= floor and >= side_ask, minutes/role, injury, trade)\n sys.path.insert(0,'/workspace/master-betting')\n from research.live_snipe.mandatory_model_gate import require_all_legs\n require_all_legs(legs, floor=float(globals().get('MODEL_GATE_FLOOR', 0.90)), ticket=label, path=__file__, allow_trade_refresh=True)\n"""
for f in ['research/live_snipe/dec29_pm/place.py','research/live_snipe/dec29_nbanhl/place.py']:
    p=ROOT/f; s=p.read_text()
    old=" legs=rec['legs']\n"
    assert s.count(old)==1,(f,s.count(old))
    if 'mandatory_model_gate' in s: continue
    p.write_text(s.replace(old,GATE_PM,1)); print('patched',f)

GATE_R = """    import sys as _sys\n    _sys.path.insert(0, '/workspace/master-betting')\n    from research.live_snipe.mandatory_model_gate import require_all_legs as _gate\n    _gate(%s, floor=%s, ticket=str(globals().get('LABEL', '')), path=__file__, allow_trade_refresh=True)\n"""
import re
for f in sorted((ROOT/'research/live_snipe/dec29_rinser').glob('*.py')):
    s=f.read_text()
    if 'mandatory_model_gate' in s or "'/accept'" not in s: continue
    lines=s.split('\n')
    out=[]; done=0
    for ln in lines:
        if "'/accept'" in ln and 'PUT' in ln:
            indent=ln[:len(ln)-len(ln.lstrip())]
            legsvar='legs_used' if 'legs_used' in s else 'legs'
            floor="float(globals().get('MODEL_GATE_FLOOR', 0.90))"
            block=GATE_R % (legsvar, floor)
            block='\n'.join((indent+b.lstrip()) if b.strip() else b for b in block.split('\n'))
            out.append(block.rstrip('\n'))
            done+=1
        out.append(ln)
    if done:
        f.write_text('\n'.join(out)); print('patched', f.name, done, 'legsvar', 'legs_used' if 'legs_used' in s else 'legs')
