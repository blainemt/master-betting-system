from pathlib import Path

def sub(path, pairs):
    p = Path(path)
    s = p.read_text()
    for old, new, n in pairs:
        c = s.count(old)
        assert c == n, (path, old, c)
        s = s.replace(old, new)
    p.write_text(s)
    print("patched", path)

sub('research/live_snipe/fast_parlay_placer.py', [
    ('float(res.get("model_gate_floor") or 0.87)', 'float(res.get("model_gate_floor") or 0.85)', 2),
    ('float(getattr(args, "model_gate_floor", None) or 0.87)', 'float(getattr(args, "model_gate_floor", None) or 0.85)', 3),
    ('_tiebreak_gate_floor"] = max(0.87, float(getattr(args, "model_gate_floor", None) or 0.90))', '_tiebreak_gate_floor"] = max(0.85, float(getattr(args, "model_gate_floor", None) or 0.90))', 1),
    ('_floor = getattr(args, "model_gate_floor", None) or 0.87', '_floor = getattr(args, "model_gate_floor", None) or 0.85', 2),
    ('gate_legs(r.get("legs") or [], floor=getattr(args, "model_gate_floor", None) or 0.87,', 'gate_legs(r.get("legs") or [], floor=getattr(args, "model_gate_floor", None) or 0.85,', 1),
    ('action=_FloorAction, default=0.87)', 'action=_FloorAction, default=0.85)', 1),
    ('action=_FloorAction, default=0.87,', 'action=_FloorAction, default=0.85,', 3),
])
sub('research/live_snipe/leg_policy_v2.py', [
    ('floor = max(0.87, float(cfg.get("fallback_floor") or 0.87))', 'floor = max(0.85, float(cfg.get("fallback_floor") or 0.85))', 1),
    ('    ask_floor = 0.87\n', '    ask_floor = 0.85\n', 1),
    ('cfg.get("sweet_spot_min", 0.87)', 'cfg.get("sweet_spot_min", 0.85)', 1),
    ('cfg.get("floor", 0.87)', 'cfg.get("floor", 0.85)', 1),
    ('cfg.get("min_ask", 0.87)', 'cfg.get("min_ask", 0.85)', 1),
    ('if ask is None or ask < 0.87 - 1e-9:\n        return None\n    p = parts(l)', 'if ask is None or ask < 0.85 - 1e-9:\n        return None\n    p = parts(l)', 1),
    ('def _tie_gate_ok(l, cfg, fl=0.87):', 'def _tie_gate_ok(l, cfg, fl=0.85):', 1),
    ('floor = max(0.87, _f(cfg.get("min_ask")) or 0.0)', 'floor = max(0.85, _f(cfg.get("min_ask")) or 0.0)', 1),
    ('cal < max(0.87, fl)', 'cal < max(0.85, fl)', 1),
    ('mp < max(0.87, _f(cfg.get("_tiebreak_gate_floor")) or 0.87)', 'mp < max(0.85, _f(cfg.get("_tiebreak_gate_floor")) or 0.85)', 1),
    ('shared_cap=2, fl=0.87, want=None)', 'shared_cap=2, fl=0.85, want=None)', 1),
])
sub('research/live_snipe/leg_policy_v2.json', [
    ('"min_ask": 0.87,', '"min_ask": 0.85,', 1),
    ('"floor": 0.87,', '"floor": 0.85,', 1),
    ('"fallback_floor": 0.87,', '"fallback_floor": 0.85,', 1),
    ('"sweet_spot_min": 0.87,', '"sweet_spot_min": 0.85,', 1),
])
sub('research/live_snipe/mandatory_model_gate.py', [
    ('DEFAULT_FLOOR = 0.87', 'DEFAULT_FLOOR = 0.85', 1),
    ('default 0.87; caller may pass', 'default 0.85; caller may pass', 1),
])
sub('research/live_snipe/kq.py', [
    ("else 0.87}", "else 0.85}", 1),
])
