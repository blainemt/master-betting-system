"""Bugs BUG-026: CBB receipt model_p is the calibrated p_cal; the raw model p must be logged too."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / 'research' / 'live_snipe' / 'dec09_hp'


def _llf():
    spec = importlib.util.spec_from_file_location('llf_bug026', D / 'leg_log_fields.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def test_cbb_model_leg_keeps_raw_and_cal():
    m = _llf()
    c = dict(src='model', lg='cbb', side='no', ask=0.93, bid=0.92, pre=0.9571118349619979,
             p_cal=0.9571118349619979, p_raw=0.9934, t='KXNCAAMBSPREAD-26DEC09IWGONZ-GONZ58')
    f = m.leg_fields(c)
    assert f['model_p'] == 0.9571118349619979          # unchanged meaning (what the placer used)
    assert f['p_cal'] == 0.9571118349619979
    assert f['model_p_raw'] == 0.9934
    assert f['model_p_kind'] == 'cbb_p_cal'


def test_rerun_and_unpriced_legs():
    m = _llf()
    f = m.leg_fields(dict(src='model_rerun_nba_x.json', lg='nba', side='yes', ask=0.9, bid=0.89, pre=0.91))
    assert f['model_p_raw'] == 0.91 and f['model_p_kind'] == 'raw' and f['p_cal'] is None
    g = m.leg_fields(dict(src='market_fallback', lg='cbb', side='no', ask=0.9, bid=0.89, pre=None))
    assert g['model_p'] is None and g['model_p_raw'] is None and g['model_p_kind'] is None


def test_fwpool_carries_raw_p():
    s = (D / 'fwpool.py').read_text()
    assert "p_raw=(x.get('model_p') if f=='cbbpool.json' else None)" in s
    assert "p_raw=((mv or {}).get('p_raw') if src.startswith('model') else None)" in s
