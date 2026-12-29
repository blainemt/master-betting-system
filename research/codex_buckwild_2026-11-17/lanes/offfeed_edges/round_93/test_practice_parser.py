import unittest
from practice_parser import parse
H='| Player | Team | Date | Practice |\n| --- | --- | --- | --- |\n'
T='2026-11-28T01:00:00Z'
class TestParser(unittest.TestCase):
 def test_good(self):self.assertEqual(len(parse(H+'| Jane Doe | BUF | 2026-11-27 | DNP |',T)['rows']),1)
 def test_missing_date(self):self.assertFalse(parse(H+'| Jane Doe | BUF | | DNP |',T)['rows'])
 def test_status_conflict(self):
  a=parse(H+'| Jane Doe | BUF | 2026-11-27 | DNP |\n| Jane Doe | BUF | 2026-11-27 | FP |',T);self.assertEqual((len(a['rows']),a['conflicts']),(0,1))
 def test_mixed_teams(self):
  a=parse(H+'| Jane Doe | BUF | 2026-11-27 | DNP |\n| Jane Doe | KC | 2026-11-27 | DNP |',T);self.assertFalse(a['rows'])
 def test_dedup(self):self.assertEqual(len(parse(H+2*'| Jane Doe | BUF | 2026-11-27 | DNP |\n',T)['rows']),1)
 def test_hidden(self):self.assertEqual(parse(H+'| Jane Doe | BUF | 2026-11-27 | DNP |',T,True)['reason'],'hidden_flag')
 def test_flattened(self):self.assertEqual(parse('Player Name Team Fri\nJane Doe\nBUF\nDNP',T)['reason'],'no_coherent_dated_table')
 def test_future(self):self.assertFalse(parse(H+'| Jane Doe | BUF | 2026-11-29 | DNP |',T)['rows'])
 def test_receipt_missing(self):self.assertEqual(parse(H,None)['reason'],'invalid_receipt')
 def test_header_duplicate(self):self.assertFalse(parse('| Player | Team | Team | Date | Practice |\n|---|---|---|---|---|\n|Jane Doe|BUF|KC|2026-11-27|DNP|',T)['rows'])
if __name__=='__main__':unittest.main()
