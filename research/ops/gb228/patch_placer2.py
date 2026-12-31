from pathlib import Path
p = Path('research/live_snipe/fast_parlay_placer.py')
s = p.read_text()
old = '''            for l in legs:
                m = mk.get(l.get("ticker"))
                if not m:
                    new.append(l)
                    continue
                f = refresh_leg(l, m)
                if _f(f.get("side_ask")) != _f(l.get("side_ask")):'''
new = '''            for l in legs:
                m = mk.get(l.get("ticker"))
                ask_field = "yes_ask_dollars" if side_of(l) == "yes" else "no_ask_dollars"
                raw_ask = (m or {}).get(ask_field)
                try:
                    raw_ask = float(raw_ask) if raw_ask not in (None, "") else None
                except (TypeError, ValueError):
                    raw_ask = None
                # Only trust a complete live price; a missing/0/1 ask keeps the quoted-leg record.
                if not m or raw_ask is None or not 0.0 < raw_ask < 1.0:
                    new.append(l)
                    continue
                f = refresh_leg(l, m)
                for k in ("model_gate", "canonical_version", "canonical_p", "side_first"):
                    if k in l:
                        f[k] = l[k]
                if _f(f.get("side_ask")) != _f(l.get("side_ask")):'''
assert s.count(old) == 1
s = s.replace(old, new)
p.write_text(s)
print('ok')
