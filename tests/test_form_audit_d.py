"""Wave D research-method invariants; no production/source-ledger writes."""
import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd

PATH=Path(__file__).resolve().parents[1]/'research/loop_runs/form_audit_2026-10-30/d_audit.py'
spec=importlib.util.spec_from_file_location('form_audit_d',PATH)
audit=importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit)


def test_zero_variance_feature_cannot_change_forecast():
    d=pd.DataFrame({'x':[1.]*120,'y':[0.,1.]*60,'raw':[.4]*120})
    p=audit.offset_fit_predict(d,d,['x'])
    np.testing.assert_allclose(p,d.raw,atol=1e-12)


def test_offset_is_bounded_and_uses_training_only():
    d=pd.DataFrame({'x':[-1.,1.]*60,'y':[0.,1.]*60,'raw':[.5]*120})
    test=pd.DataFrame({'x':[-100.,100.],'raw':[.5,.5]})
    p=audit.offset_fit_predict(d,test,['x'])
    assert p[0]<.5<p[1]
    assert np.max(np.abs(np.log(p/(1-p))))<=.5+1e-12
    test['y']=[1,0]
    np.testing.assert_array_equal(p,audit.offset_fit_predict(d,test,['x']))


def test_whole_game_bootstrap_preserves_within_game_cancellation():
    a=np.array([[1.,1.],[-1.,1.],[2.,1.],[-2.,1.]])
    ci=audit.interval_sums(a,np.array(['a','a','b','b']))
    assert ci==[[0.,0.]]


def test_reliability_keeps_empty_deciles_and_probability_one():
    r=audit.reliability(np.array([0.,1.]),np.array([0.,1.]))
    assert len(r['deciles'])==10
    assert r['deciles'][0]['n']==r['deciles'][9]['n']==1
    assert r['deciles'][1]['predicted'] is None
    assert r['ece']==0
