from pathlib import Path
ROOT=Path('/workspace/master-betting')
p=ROOT/'research/live_snipe/fast_parlay_placer.py'
s=p.read_text()
old='''    """Accept the best quote found by quote_rung_live, then verify fills. LIVE ONLY."""\n    rq = _rq()\n'''
new='''    """Accept the best quote found by quote_rung_live, then verify fills. LIVE ONLY."""\n    rq = _rq()\n    # GB-198: mandatory shared model gate for every caller of this accept helper\n    # (fast placer and manual RFQ scripts that reuse it).\n    from research.live_snipe.mandatory_model_gate import gate_legs\n    _g = gate_legs(res.get("legs") or [], floor=float(res.get("model_gate_floor") or 0.90),\n                   ticket=str(res.get("label") or ""), path="fast_parlay_placer.accept_quoted_rung",\n                   log=True, allow_trade_refresh=False)\n    res["mandatory_model_gate"] = _g["summary"]\n    if _g["rejected"] or not res.get("legs"):\n        res["decision"] = "refuse_mandatory_model_gate"\n        res["mandatory_model_gate_rejected"] = _g["rejected"]\n        if res.get("rfq_id"):\n            try:\n                rq.delete_rfq(transport, res["rfq_id"])\n            except Exception:\n                pass\n        return res\n'''
assert s.count(old)==1
p.write_text(s.replace(old,new)); print('accept_quoted_rung gated')

GATE = """    import sys as _sys\n    _sys.path.insert(0, '/workspace/master-betting')\n    from research.live_snipe.mandatory_model_gate import require_all_legs as _gate\n    _gate(%s, floor=float(globals().get('MODEL_GATE_FLOOR', 0.90)), ticket=str(globals().get('LABEL', '')), path=__file__, allow_trade_refresh=True)\n"""
for f in sorted((ROOT/'research/live_snipe/dec29_rinser').glob('*.py')):
    s=f.read_text()
    if 'mandatory_model_gate' in s: continue
    lines=s.split('\n'); out=[]; done=0
    for ln in lines:
        if 'PUT' in ln and '/accept' in ln:
            indent=ln[:len(ln)-len(ln.lstrip())]
            legsvar='legs_used' if 'legs_used' in s else ('legs' if 'legs' in s else '[]')
            block=GATE % legsvar
            out.extend(indent+b.lstrip() for b in block.rstrip('\n').split('\n'))
            done+=1
        out.append(ln)
    if done:
        f.write_text('\n'.join(out)); print('patched', f.name, done)
