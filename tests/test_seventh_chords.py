"""P41's narrow knowledge addition; deterministic retrieval, not agent quality tests."""
from pathlib import Path
import unittest
from music_core.core import MusicCore
ROOT=Path(__file__).resolve().parents[1]

class P41SeventhChordsTests(unittest.TestCase):
    def setUp(self):
        self.core=MusicCore()

    def test_direct_concepts_are_reviewed_and_source_linked(self):
        for name in ('seventh-chord-inversion','fully-diminished-seventh-chord'):
            rid='concept:'+name
            rec=self.core.records[rid]
            self.assertEqual(rec['review']['status'],'reviewed')
            self.assertEqual(rec['domains'],['D04'])
            self.assertTrue(all(ref['source_id'] in self.core.sources for ref in rec['source_refs']))
            self.assertIn(rid,self.core._glosses)

    def test_seventh_chord_search_and_triads_remain_distinct(self):
        pairs=[('七和弦转位','concept:seventh-chord-inversion'),('全减七和弦','concept:fully-diminished-seventh-chord'),('三和弦转位','concept:triad-inversion')]
        for query,target in pairs:
            result=self.core.search_knowledge(query,max_results=5)
            self.assertEqual(result['results'][0]['record_id'],target)

    def test_pitch_class_rule_does_not_authorize_unobserved_root(self):
        rec=self.core.records['concept:fully-diminished-seventh-chord']
        self.assertIn('不能唯一还原',rec['limits'][0])
        # Core retrieval returns knowledge, not an inferred score/audio root.
        result=self.core.search_knowledge('减七和弦',max_results=1)
        self.assertEqual(result['results'][0]['record_id'],rec['id'])

if __name__=='__main__':unittest.main()
