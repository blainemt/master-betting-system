"""Bugs BUG-040 (Dec 11 2026): calibrated p for the pp4 EV gate.

pp4.py (d44d7fee0) gated on c.get('cal_use') of the raw pool leg. fw_pool legs never carry cal_use, so every ticket
exited 22 at accept, including CBB model legs whose 'pre' IS the calibrated reliability p_cal. This returns the
calibrated p the receipt already logs (leg_log_fields._merge_cal), or None:
  - cal_use when a calibrated policy value exists (pool YES-side cal_use, build5 CBB cal_use)
  - else cal_p only when cal_applied is True (CBB reliability p_cal)
  - never raw model p (NBA/NHL rerun pmf: cal_applied False), never market_fallback / live_ingame
  - never a value equal to the leg's ask (cal_prob's missing-model fallback returns the ask; Blindspots pass 146)
Pure function; never raises (returns None on any error, so the gate fails closed)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from leg_log_fields import _merge_cal


def gate_cal_p(c):
    try:
        if not str(c.get('src') or c.get('p_source') or '').startswith('model'):
            return None
        m = _merge_cal(c)
        v = m.get('cal_use')
        if v is None and m.get('cal_applied') is True:
            v = m.get('cal_p')
        if v is None:
            return None
        v = float(v)
        if not 0.0 < v < 1.0:
            return None
        ask = c.get('ask')
        if ask is not None and abs(v - float(ask)) < 1e-9:
            return None
        return v
    except Exception:
        return None
