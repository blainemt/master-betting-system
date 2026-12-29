import base64
import copy
import hashlib
import json
import unittest
import reconcile


def record(obj, start, end):
    b=json.dumps(obj).encode()
    return {'status':200,'body_base64':base64.b64encode(b).decode(),'body_sha256':hashlib.sha256(b).hexdigest(),'start_utc':start,'end_utc':end}


def fixture():
    start='2026-12-01T10:00:00+00:00'; end='2026-12-01T10:00:01+00:00'
    later='2026-12-01T10:01:01+00:00'; later_end='2026-12-01T10:01:02+00:00'
    schedule={'events':[{'date':'2026-12-02T01:00:00Z','competitions':[{'competitors':[{'team':{'abbreviation':'AAA'}},{'team':{'abbreviation':'BBB'}}]}]}]}
    def market(t):
        return {'ticker':'KXNBAGAME-26DEC01AAA-BBB-'+t,'status':'active','yes_ask_dollars':'.55','yes_bid_dollars':'.50','no_ask_dollars':'.50','yes_ask_size_fp':'3','yes_bid_size_fp':'2'}
    ev={'event_ticker':'KXNBAGAME-26DEC01AAA-BBB','sub_title':'AAA vs BBB','markets':[market('AAA'),market('BBB')]}
    response={'events':[ev], 'cursor':''}
    r={'date_pt':'2026-12-01','errors':[],'schedule':record(schedule,start,end),
       'first':[record(response,start,end)],'second':[record(response,later,later_end)],
       'first_completed_utc':end,'second_started_utc':later,'completed_utc':later_end}
    rows, summary=reconcile.reconstruct(r)
    return r, {'rows':list(rows.values()),'summary':{**summary,'capture_sha256':'abc'}}


class ReconcileChecks(unittest.TestCase):
    def test_matching_and_modified_quote(self):
        r,c=fixture()
        self.assertEqual(reconcile.compare(r,c,'abc')['mismatch_count'],0)
        c['rows'][0]['second']['ask']=.56
        self.assertEqual(reconcile.compare(r,c,'abc')['mismatch_count'],1)

    def test_missing_or_duplicated_row(self):
        r,c=fixture(); saved=copy.deepcopy(c['rows'][0]); c['rows'].pop()
        self.assertTrue(any('missing' in x for x in reconcile.compare(r,c,'abc')['differences']))
        c['rows'].append(saved)
        self.assertTrue(any('duplicate' in x for x in reconcile.compare(r,c,'abc')['differences']))

    def test_source_hash(self):
        r,c=fixture(); r['first'][0]['body_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'hash mismatch'): reconcile.compare(r,c,'abc')

    def test_time_gate(self):
        r,c=fixture(); r['second_started_utc']='2026-12-01T10:01:00+00:00'; r['second'][0]['start_utc']=r['second_started_utc']
        with self.assertRaisesRegex(ValueError,'less than 60'): reconcile.compare(r,c,'abc')

    def test_incomplete_cursor(self):
        r,c=fixture(); r['second'][0]=record({'events':[],'cursor':'more'},r['second'][0]['start_utc'],r['second'][0]['end_utc'])
        with self.assertRaisesRegex(ValueError,'pagination'): reconcile.compare(r,c,'abc')

    def test_bad_depth_excluded(self):
        m={'ticker':'t','status':'active','yes_ask_dollars':'.55','yes_bid_dollars':'.50','no_ask_dollars':'.50','yes_ask_size_fp':'.5','yes_bid_size_fp':'2'}
        self.assertIsNone(reconcile.quote(m))

    def test_duplicate_source_market_not_admitted(self):
        r,c=fixture(); payload=reconcile.decode(r['first'][0]); payload['events'][0]['markets'][1]=copy.deepcopy(payload['events'][0]['markets'][0])
        r['first'][0]=record(payload,r['first'][0]['start_utc'],r['first'][0]['end_utc'])
        self.assertTrue(any('extra cohort key' in x for x in reconcile.compare(r,c,'abc')['differences']))

if __name__=='__main__': unittest.main()
