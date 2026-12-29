"""BUG-021: Kalshi RFQ quotes can arrive without no_contracts_fp; pp3/pp4 qlist() must skip them, not KeyError mid-RFQ."""
import re, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1] / 'research/live_snipe/dec09_hp'

def _qlist_src(name):
    s = (ROOT / name).read_text()
    i = s.index('def qlist'); return s[i:s.index('\ndef ', i + 5)]

def test_guarded():
    for f in ('pp3.py', 'pp4.py'):
        q = _qlist_src(f)
        if "x['no_contracts_fp']" in q:
            assert "x.get('no_contracts_fp') is None" in q, f

def test_skip_behaviour():
    quotes = [dict(rfq_id='r', status='open', no_bid_dollars='0.5'),
              dict(rfq_id='r', status='open', no_bid_dollars='0.5', no_contracts_fp='2.0')]
    q = _qlist_src('pp3.py')
    cond = re.search(r"if (x\.get\('rfq_id'\).*?): continue", q).group(1)
    kept = [x for x in quotes if not eval(cond, {'rid': 'r', 'x': x})]
    assert len(kept) == 1 and float(kept[0]['no_contracts_fp']) == 2.0
