from pathlib import Path
p=Path('/workspace/master-betting/research/live_snipe/fast_parlay_placer.py')
s=p.read_text()
old='''        kept, dd = dedupe_conflicts(kept)\n        return kept, dropped + dd\n'''
new='''        kept, dd = dedupe_conflicts(kept)\n        # GB-198: mandatory shared model gate. Every leg needs a fresh in-house model_p\n        # >= floor and >= side_ask, plus prop minutes/role, injury and trade checks.\n        from research.live_snipe.mandatory_model_gate import gate_legs\n        _floor = getattr(args, "model_gate_floor", None) or 0.90\n        _g = gate_legs(kept, floor=_floor, ticket=str(getattr(args, "label", "") or ""),\n                       path=PLACER_NAME, log=True, allow_trade_refresh=True)\n        kept = _g["kept"]\n        gd = [{"ticker": r.get("ticker"), "side": r.get("side"), "reasons": r.get("reasons"),\n               "stage": "mandatory_model_gate"} for r in _g["rejected"]]\n        wave_report.setdefault("mandatory_model_gate", []).append(_g["summary"])\n        return kept, dropped + dd + gd\n'''
assert s.count(old)==1, s.count(old)
s=s.replace(old,new)
old2='''        def accept_one(r):\n            try:\n                accept_quoted_rung(transport, r, min_fill_ratio=args.min_fill_ratio)\n'''
new2='''        def accept_one(r):\n            try:\n                # GB-198: re-run the mandatory model gate on the final legs (after swaps /\n                # inversion rebuilds) immediately before accepting the quote.\n                from research.live_snipe.mandatory_model_gate import gate_legs\n                _g = gate_legs(r.get("legs") or [], floor=getattr(args, "model_gate_floor", None) or 0.90,\n                               ticket=str(r.get("label") or ""), path=PLACER_NAME + ":pre_accept",\n                               log=True, allow_trade_refresh=False)\n                r["mandatory_model_gate"] = _g["summary"]\n                if _g["rejected"] or not r.get("legs"):\n                    r["decision"] = "refuse_mandatory_model_gate"\n                    r["mandatory_model_gate_rejected"] = _g["rejected"]\n                    if r.get("rfq_id"):\n                        try:\n                            _rq().delete_rfq(transport, r["rfq_id"])\n                        except Exception:\n                            pass\n                    return r\n                accept_quoted_rung(transport, r, min_fill_ratio=args.min_fill_ratio)\n'''
assert s.count(old2)==1, s.count(old2)
s=s.replace(old2,new2)
old3='''    ap.add_argument("--leg-policy", choices=("legacy", "v2"), default="legacy")\n'''
new3='''    ap.add_argument("--model-gate-floor", type=float, default=0.90,\n                    help="GB-198 mandatory model gate: per-leg model_p floor (default 0.90)")\n    ap.add_argument("--leg-policy", choices=("legacy", "v2"), default="legacy")\n'''
assert s.count(old3)==1
s=s.replace(old3,new3)
p.write_text(s)
print('patched')
