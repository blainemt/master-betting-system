from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/fast_parlay_placer.py')
s=p.read_text()
old='''            if keep_alts:
                return kept, dropped
        kept, dd = dedupe_conflicts(kept)
'''
new='''            if keep_alts:
                # GB-198: v2 keeps alternate lines here, but the mandatory model gate still applies.
                from research.live_snipe.mandatory_model_gate import gate_legs
                _floor = getattr(args, "model_gate_floor", None) or 0.90
                _g = gate_legs(kept, floor=_floor, ticket=str(getattr(args, "label", "") or ""),
                               path=PLACER_NAME + ":v2", log=True, allow_trade_refresh=True)
                wave_report.setdefault("mandatory_model_gate", []).append(_g["summary"])
                gd = [{"ticker": r.get("ticker"), "side": r.get("side"), "reasons": r.get("reasons"),
                       "stage": "mandatory_model_gate"} for r in _g["rejected"]]
                return _g["kept"], dropped + gd
        kept, dd = dedupe_conflicts(kept)
'''
assert s.count(old)==1
p.write_text(s.replace(old,new)); print('v2 path gated')
