import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec=importlib.util.spec_from_file_location('study153',Path(__file__).with_name('study.py'))
s=importlib.util.module_from_spec(spec);spec.loader.exec_module(s)

def ledger():
    return [{'round':153,'lane':'alt_line_coeffs','record_type':'planned_look','status':'PLANNED_EXPLORATORY','sample_id':s.SAMPLE,'family_ids':s.FAMILIES,'prereg_sha256':'hash'}, {'round':150,'record_type':'scored_look','sample_id':s.SAMPLE}]

def test_ledger_fails_closed():
    s.check_ledger(ledger(),[],'hash')
    for addition in ({'record_type':'sample_closure','sample_id':s.SAMPLE}, {'record_type':'scored_look','family_ids':[s.FAMILIES[0]],'sample_id':'elsewhere'}, {'record_type':'scored_look','round':999,'sample_id':'NBA-2002-03-other'}):
        with pytest.raises(RuntimeError):s.check_ledger(ledger()+[addition],[],'hash')
    with pytest.raises(RuntimeError):s.check_ledger(ledger(),[{'sample_id':'2002-2003'}],'hash')
    with pytest.raises(RuntimeError):s.check_ledger(ledger(),[],'wrong')
    with pytest.raises(RuntimeError):s.check_ledger(ledger()+[{'round':153,'lane':'alt_line_coeffs','record_type':'scored_look'}],[],'hash')

def test_interaction_nested_and_side_complement():
    d=pd.DataFrame({'p':[.7,.2], 'b2b':[1.,0.], 'form':[.2,-.4], 'matchup':[.5,-.5]})
    f=s.evaluator.features(d,'fatigue_form');m=s.evaluator.features(d,'matchup_orientation')
    assert np.allclose(f.interaction,[.2,0]) and np.allclose(m.interaction,[.5,.5])
    assert s.evaluator.columns('fatigue_form',False)==['b2b','form']
    beta=np.array([.1,.2,.3]);p=s.evaluator.predict(f,'fatigue_form',beta)
    assert np.allclose(p+(1-p),1)

def test_training_embargo():
    first=pd.Timestamp('2003-02-01',tz='UTC')
    d=pd.DataFrame({'date':pd.to_datetime(['2003-01-29','2003-01-30','2003-01-31','2003-02-01'],utc=True)})
    assert s.evaluator.training_mask(d,first).tolist()==[True,True,False,False]

def test_holm_and_insufficient_data():
    assert np.allclose(s.assembler.holm([.01,.04,.03,.8]),[.04,.09,.09,.8])
    d=pd.DataFrame({'gid':['a'],'date':pd.to_datetime(['2003-01-01'],utc=True),'p':[.5],'y':[1],'b2b':[0.],'form':[.2],'matchup':[.1]})
    assert s.evaluator.evaluate(d,'fatigue_form',draws=2,coefficient_draws=2)['status'].startswith('unavailable')
