import json, unittest
from archive_notes import normalize, spans
from meta_notes import inspect

class Methods(unittest.TestCase):
    def test_shape_and_string_leaves(self):
        value={'json':json.dumps({'injury_or_rotation_notes':['  first note ',{'player':'A','note':'second note'}]})}
        actual=inspect(json.dumps(value))
        self.assertEqual(actual['status'],'nonempty')
        self.assertEqual(actual['unique_nonempty_strings'],3)
    def test_failure_states(self):
        self.assertEqual(inspect('bad')['status'],'metadata_malformed')
        self.assertEqual(inspect('{"json":"bad"}')['status'],'extraction_malformed')
        self.assertEqual(inspect('{"json":{}}')['status'],'field_absent')
        self.assertEqual(inspect('{"json":{"injury_or_rotation_notes":null}}')['status'],'null')
    def test_unicode_and_span(self):
        self.assertEqual(normalize('ＡBC, Test!'),'abc test')
        self.assertEqual(len(spans('one two three four five six seven eight')),0)
        self.assertEqual(len(spans('longword1 longword2 longword3 longword4 longword5 longword6 longword7 longword8')),1)

if __name__=='__main__': unittest.main()
