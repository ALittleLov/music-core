"""P43 retrieval-only contract and arithmetic checks on original educational examples."""
from pathlib import Path
import re
import unittest
from music_core.core import MusicCore

ROOT=Path(__file__).resolve().parents[1]
def pitches(fragment):
    """MIDI note numbers, only for the single-digit octaves and accidentals in these examples."""
    return [12*(int(octave)+1)+'C D EF G A B'.index(note)+{'♯':1,'♭':-1,'':0}[acc]
            for note,acc,octave in re.findall(r'([A-G])([♯♭]?)([0-9])',fragment)]
def delta(first,second):
    return [b-a for a,b in zip(first,second,strict=True)]

class P43Knowledge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.core=MusicCore()

    def test_exact_doubling_terms(self):
        for q in ('同度加倍','八度加倍','melodic doubling','unison doubling','octave doubling'):
            with self.subTest(query=q):
                hit=self.core.search_knowledge(q,max_results=1,abstain_on_low_coverage=True)
                self.assertEqual(hit['results'][0]['record_id'],'concept:doubling')

    def test_doubling_compares_simultaneous_sounding_pitch(self):
        record=self.core.records['concept:doubling']
        line=next(s for s in record['verification_methods'] if 'D4–' in s)
        notes=pitches(line)
        self.assertEqual(len(notes),9)
        self.assertEqual(delta(notes[:4],notes[4:8]),[12]*4)
        self.assertEqual(notes[8]-notes[2],15)
        self.assertIn('晚两拍',line)
        self.assertIn('同时',line)
        self.assertEqual(record['source_refs'][0]['source_id'],'source:open-music-theory-2e')

    def test_chromatic_and_scale_step_examples(self):
        record=self.core.records['concept:transposition']
        step=next(s for s in record['observation_cues'] if 'G4–A4–B♭4' in s)
        chromatic=next(s for s in record['observation_cues'] if 'E4–F♯4–G4' in s)
        notes=pitches(step)
        self.assertEqual(delta(notes[:3],notes[3:6]),[2,1,2])
        self.assertEqual(delta(notes[:3],pitches(chromatic)),[-3]*3)
        self.assertEqual(record['source_refs'][0]['source_id'],'source:lattner-musical-relations-2017')

if __name__=='__main__':
    unittest.main()
