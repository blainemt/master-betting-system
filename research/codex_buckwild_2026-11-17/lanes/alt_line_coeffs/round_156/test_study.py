import importlib.util
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

spec = importlib.util.spec_from_file_location('study156',Path(__file__).with_name('study.py'))
s = importlib.util.module_from_spec(spec); spec.loader.exec_module(s)

def planned():
    return [{'round':156,'lane':'alt_line_coeffs','record_type':'planned_look','status':'PLANNED_EXPLORATORY','sample_id':s.SAMPLE,'family_ids':s.FAMILIES,'prereg_sha256':'hash'}]

def test_ledger_rejects_closed_or_consumed():
    s.check_ledger(planned(),[],'hash')
    with pytest.raises(RuntimeError): s.check_ledger(planned(),[],'different')
    with pytest.raises(RuntimeError): s.check_ledger(planned()+[{'record_type':'scored_look','sample_id':'NBA-2001-02-other'}],[],'hash')
    with pytest.raises(RuntimeError): s.check_ledger(planned(),[{'sample_id':'NBA-2001-2002'}],'hash')
    with pytest.raises(RuntimeError): s.check_ledger(planned()+[{'record_type':'scored_look','family_ids':[s.FAMILIES[0]]}]*3,[],'hash')
    with pytest.raises(RuntimeError): s.check_ledger(planned()+[{'round':156,'lane':'alt_line_coeffs','record_type':'scored_look'}],[],'hash')

def test_features_and_complements():
    d = pd.DataFrame({'p':[.7,.2], 'b2b':[1.,0.], 'form':[.2,-.4], 'matchup':[.5,-.5]})
    f = s.evaluator.features(d,'fatigue_form'); m = s.evaluator.features(d,'matchup_orientation')
    assert np.allclose(f.interaction,[.2,0]) and np.allclose(m.interaction,[.5,.5])
    p = s.evaluator.predict(f,'fatigue_form',np.array([.1,.2,.3]))
    y = np.array([1,0]); assert np.allclose((p-y)**2,((1-p)-(1-y))**2)
    assert s.evaluator.columns('fatigue_form',False)==['b2b','form']

def test_training_cut_and_holm():
    first = pd.Timestamp('2002-02-01',tz='UTC')
    rows = pd.DataFrame({'date':pd.to_datetime(['2002-01-29','2002-01-30','2002-01-31','2002-02-01'],utc=True)})
    assert s.evaluator.training_mask(rows,first).tolist()==[True,True,False,False]
    assert np.allclose(s.assembler.holm([.01,.04,.03,.8]),[.04,.09,.09,.8])
