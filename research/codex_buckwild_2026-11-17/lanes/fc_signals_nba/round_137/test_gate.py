import copy
import unittest
from manifest_gate import valid_manifest, TIMES

def sample():
    d=dict(game_id='G',player_id='P',team_id='T',ticker='K',rung='10+',source_receipt_id='S',extraction_receipt_id='E',schedule_receipt_id='H',forecast_receipt_id='F',quote_receipt_id='Q',extraction_version='v1',source_span='span',source_sha256='a'*64,extraction_sha256='b'*64,extraction_source_sha256='a'*64,forecast_sha256='c'*64,published_before_tip=True,independent_extraction_receipt=True,signal='out',side='yes',lead_minutes=30,bid=.39,ask=.4,size=1,forecast_probability=.45,game_date_pt='2026-12-22',tip='2026-12-23T04:00:00Z',known='2026-12-23T03:00:00Z',source_receipt='2026-12-23T03:01:00Z',extraction_receipt='2026-12-23T03:02:00Z',schedule_receipt='2026-12-23T02:00:00Z',forecast_receipt='2026-12-23T03:20:00Z',quote='2026-12-23T03:29:30Z',decision='2026-12-23T03:30:00Z')
    d.update({f+'_uncertainty_seconds':0 for f in TIMES});return d
class GateTests(unittest.TestCase):
    def test_happy_and_exact_cutoff(self): self.assertEqual(valid_manifest(sample()),(True,[]))
    def test_rejections(self):
        cases=[('source_sha256','short','invalid_source_sha256'),('extraction_source_sha256','d'*64,'source_hash_mismatch'),('source_span','','missing_source_span'),('game_id',None,'missing_game_id'),('published_before_tip',False,'flag'),('independent_extraction_receipt',False,'independent_extraction'),('signal','rumor','signal'),('side','under','side'),('lead_minutes',True,'lead'),('ask',float('nan'),'invalid_ask'),('bid',.41,'quote_prices'),('size',0,'size'),('size',1.5,'size'),('forecast_probability',1,'forecast_probability_range'),('known','2026-12-23T03:00:00','invalid_time_known'),('quote_uncertainty_seconds',-1,'invalid_uncertainty_quote'),('game_date_pt','2026-12-23','game_date_mismatch'),('decision','2026-12-23T03:30:01Z','decision_late'),('known','2026-12-23T03:01:01Z','ordering_known_source_receipt'),('extraction_receipt','2026-12-23T03:20:01Z','ordering_extraction_receipt_forecast_receipt'),('quote','2026-12-23T03:28:59Z','quote_stale'),('quote','2026-12-23T03:30:01Z','ordering_quote_decision'),('decision_uncertainty_seconds',1,'decision_late')]
        for key,val,expected in cases:
            with self.subTest(key=key,val=val):
                d=copy.deepcopy(sample());d[key]=val;ok,errors=valid_manifest(d)
                self.assertFalse(ok);self.assertIn(expected,errors)
    def test_sealed_and_nov24_rejected(self):
        for day in ('2026-11-24','2026-11-25','2026-12-21'):
            d=sample();d['tip']=day+'T20:00:00-08:00';d['game_date_pt']=day
            self.assertIn('outside_permitted_dates',valid_manifest(d)[1])
    def test_permitted_historical_tip(self):
        d=sample();d['tip']='2026-11-23T20:00:00-08:00';d['game_date_pt']='2026-11-23'
        self.assertNotIn('outside_permitted_dates',valid_manifest(d)[1])
    def test_pt_date_ambiguity(self):
        d=sample();d['tip']='2026-12-23T08:00:00Z';d['tip_uncertainty_seconds']=1
        self.assertIn('tip_date_ambiguous',valid_manifest(d)[1])
    def test_utc_offsets_equivalent(self):
        d=sample();d['decision']='2026-12-22T19:30:00-08:00';self.assertTrue(valid_manifest(d)[0])
    def test_missing_uncertainty(self):
        d=sample();del d['source_receipt_uncertainty_seconds'];self.assertIn('invalid_uncertainty_source_receipt',valid_manifest(d)[1])
    def test_unbounded_uncertainty(self):
        d=sample();d['tip_uncertainty_seconds']=10**100;self.assertIn('invalid_uncertainty_tip',valid_manifest(d)[1])
    def test_impossible_year(self):
        d=sample();d['tip']='9999-12-31T23:59:59Z';self.assertIn('invalid_time_tip',valid_manifest(d)[1])
if __name__=='__main__':unittest.main(verbosity=2)
