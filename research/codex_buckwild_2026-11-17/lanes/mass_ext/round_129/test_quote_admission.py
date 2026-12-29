"""Synthetic gate tests only; no actual market rows are read."""
import copy, json
from quote_admission import admit

base={'sport':'NBA','market_kind':'full_game_total','side':'yes','event_id':'synthetic-event','ticker':'synthetic-ticker','rule_version':'synthetic-r1','settlement_source':'synthetic-source','identity_verified':True,'rules_verified':True,'settlement_verified':True,'result':'yes','line':220.5,'ask':0.49,'ask_size':1,'quote_time':'2027-01-01T18:00:00Z','start_time':'2027-01-01T19:00:00Z','settled_time':'2027-01-01T22:00:00Z','forecast_frozen_at':'2027-01-01T17:00:00Z','forecast_p':0.51,'forecast_custody_verified':True}
assert admit(base)==[]
cases=[('sport','NHL','sport'),('market_kind','prop','market_kind'),('side','unknown','side'),('ticker','','ticker'),('identity_verified',False,'identity_unverified'),('rule_version','','rule_version'),('rules_verified',False,'rules_unverified'),('settlement_source','','settlement_source'),('settlement_verified',False,'settlement_unverified'),('result','void','void_pending_or_invalid'),('ask',float('nan'),'ask'),('ask',1,'ask_range'),('ask_size',0,'depth'),('line',float('inf'),'line'),('quote_time','2027-01-01T19:00:00Z','not_pregame'),('settled_time','2027-01-01T18:59:59Z','settlement_time'),('forecast_frozen_at','2027-01-01T18:00:00Z','forecast_not_prequote'),('forecast_custody_verified',False,'forecast_custody'),('forecast_p',1,'forecast_p'),('quote_time','2027-01-01T18:00:00','timestamp')]
for field,value,expected in cases:
    row=copy.deepcopy(base);row[field]=value
    assert expected in admit(row), (field,admit(row))
row=copy.deepcopy(base);row.pop('forecast_frozen_at');row.pop('forecast_p');row.pop('forecast_custody_verified')
assert admit(row,require_forecast=False)==[] and admit(row,require_forecast=True)
print(json.dumps({'positive':1,'negative':len(cases),'price_only':1,'all_passed':True},indent=2))
