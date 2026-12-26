"""Synthetic fixtures only; no redistributed model output or music material."""
import copy
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import unittest

from music_core.engine_note_import import import_engine_note_events
from music_core.bridge import MusicBridge
from music_core.core import MusicCore
from music_core.evidence_validation import validate_bundle

ROOT = Path(__file__).resolve().parents[1]
H = 'a' * 64
def note(start, stop, pitch=60, confidence=.43, slot=1):
    return dict(onset=start, offset=stop, pitch=pitch, conf=confidence, slot=slot)

def raw(rows=None):
    return {'schema':'polyphonic-notes/v1','algorithm':'dettato-static8-hann-v1',
            'interval':[2.,4.], 'notes_json': rows if rows is not None else [
                note(1.99,2.05),note(2,2.3),note(2,2.3,60,.99,2),
                note(3.85,4),note(3.98,4.01),note(4,4.1)],
            'boundary_note':'padding', 'diagnostics':{}}

def pack(x): return json.dumps(x).encode()
def imp(x=None, **kw):
    args = dict(analyzed_audio_sha256=H,media_ref='media:example',media_offset_s=20.,
                producer_version='0.1.6',input_kind='mixture')
    args.update(kw)
    return import_engine_note_events(pack(raw() if x is None else x),**args)

class NoteImport(unittest.TestCase):
    def test_event_preservation(self):
        x=raw();r=imp(x);b=r['bundle']
        self.assertEqual(b['source_type'],'model_estimate')
        self.assertEqual(b['coverage'],{'start':22.,'end':24.})
        self.assertEqual([q['time_start'] for q in b['observations']],[22,22,23.85])
        self.assertEqual([q['time_end'] for q in b['observations']],[22.3,22.3,24])
        self.assertEqual([q['value']['raw_slot'] for q in b['observations']],[1,2,1])
        self.assertTrue(all(q['target']=='unknown' and not q['value']['slot_is_identity'] for q in b['observations']))
        self.assertEqual([q['raw_index'] for q in r['boundary_candidates']],[0,4,5])
        self.assertEqual([q['original'] for q in r['boundary_candidates']],[x['notes_json'][i] for i in [0,4,5]])
        self.assertEqual(r['audit']['raw_count'],6);self.assertEqual(r['audit']['contained_count'],3)
        digest=hashlib.sha256(pack(x)).hexdigest()
        self.assertEqual(r['audit']['raw_json_sha256'],digest)
        for q,i in zip(b['observations'],[1,2,3]):
            self.assertEqual(q['raw_ref'],f'sha256:{digest}#/notes_json/{i}')
            original=x['notes_json'][i];v=q['value']
            self.assertEqual((v['input_onset_s'],v['input_offset_s'],v['estimated_midi'],v['raw_confidence'],v['raw_slot']),
                             tuple(original[k] for k in ['onset','offset','pitch','conf','slot']))
        self.assertEqual(imp(),r)
        validate_bundle(b,{'model_estimate'})
    def test_cache_wrapper(self):
        x=dict(raw(),cache_key='b'*64,cache_hit=False)
        r=imp(x)
        self.assertEqual(r['audit']['reported_cache_key'],'b'*64)
        self.assertIs(r['audit']['reported_cache_hit'],False)
        self.assertEqual(r['audit']['raw_count'],6)
        for y in [dict(raw(),cache_key='b'*64),dict(x,cache_hit=1),dict(x,cache_key='bad')]:
            with self.assertRaises(ValueError): imp(y)
    def test_named_input_not_role(self):
        b=imp(input_kind='named_stem',input_label='flute')['bundle']
        self.assertTrue(all(q['target']=='unknown' and q['value']['declared_input_label']=='flute' for q in b['observations']))
        self.assertNotEqual(b['bundle_id'],imp()['bundle']['bundle_id'])
        self.assertNotEqual(b['bundle_id'],imp(media_offset_s=0,input_kind='named_stem',input_label='flute')['bundle']['bundle_id'])
        self.assertNotEqual(b['bundle_id'],imp(analyzed_audio_sha256='b'*64,input_kind='named_stem',input_label='flute')['bundle']['bundle_id'])
    def test_clock(self):
        self.assertEqual(imp(media_offset_s=0)['bundle']['coverage'],{'start':2.,'end':4.})
        # Relative crop origin 0 retains negative padded events separately.
        x=raw([note(-.01,.05),note(0,.1),note(.2,.3)])
        x['interval']=[0,1]
        r=imp(x);self.assertEqual(r['bundle']['observations'][0]['time_start'],20)
        self.assertEqual(r['boundary_candidates'][0]['media_onset_s'],19.99)
    def test_empty_not_absence(self):
        r=imp(raw([]));self.assertEqual(r['bundle']['observations'],[])
        self.assertIn('not evidence of absence',r['bundle']['limitations'][-1])
    def test_wrong_shapes(self):
        for x in [[],{}, {'interval':[2,4],'diagnostics':{}}, {'interval':[2,4],'notes':[]},
                  dict(raw(),schema='v2'),dict(raw(),algorithm='unknown'),dict(raw(),notes_json={}),
                  dict(raw(),diagnostics=[]),dict(raw(),interval=[4,2]),dict(raw(),interval=[0,True]),
                  dict(raw(),interval=[-1,2]),dict(raw(),interval=[2,2]),dict(raw(),interval=[0,float('inf')])]:
            with self.subTest(x=x),self.assertRaises(ValueError): imp(x)
    def test_wrong_events(self):
        for row in [note(3,3),note(4,3),note(True,3),note(2,float('nan')),
                    note(2,3,pitch=True),note(2,3,pitch=20),note(2,3,pitch=109),
                    note(2,3,confidence=2),note(2,3,confidence=-.1),note(2,3,confidence=True),
                    note(2,3,slot=0),note(2,3,slot=True),dict(note(2,3),instrument='violin')]:
            with self.subTest(row=row),self.assertRaises(ValueError):imp(raw([row]))
    def test_bad_metadata_and_json(self):
        for kw in [dict(analyzed_audio_sha256='a'),dict(media_ref='/private/file'),dict(media_ref='C:secret'),
                   dict(media_ref='../secret'),dict(media_offset_s=-1),dict(media_offset_s=True),
                   dict(media_offset_s=float('inf')),dict(input_kind='named_stem'),
                   dict(input_kind='mixture',input_label='flute'),dict(input_kind=[]),
                   dict(producer_version=1)]:
            with self.subTest(kw=kw),self.assertRaises(ValueError):imp(**kw)
        for data in [b'',b'\xff',b'{"x":1,"x":2}',b'{"x":1e999}',b'{"x":NaN}',b'[]', b' '*((16<<20)+1)]:
            with self.subTest(n=len(data)),self.assertRaises(ValueError):
                import_engine_note_events(data,analyzed_audio_sha256=H,media_ref='test')
    def test_bridge_does_not_claim_musical_truth(self):
        b=imp()['bundle'];bridge=MusicBridge(MusicCore())
        for c in ['concept:imitation','concept:rhythm','concept:syncopation']:
            r=bridge.align_evidence([c],b)
            self.assertNotEqual(r['alignment_status'],'mapped')
            self.assertEqual(r['claim_conclusion'],'not_assessed')
    def test_cli(self):
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/'raw.json';f.write_bytes(pack(raw()))
            args=[sys.executable,'-B','-m','music_core.engine_note_import',str(f),
                  '--analyzed-audio-sha256',H,'--media-ref','example']
            r=subprocess.run(args,cwd=ROOT,capture_output=True,text=True,check=True)
            self.assertEqual(json.loads(r.stdout)['audit']['raw_count'],6)
            f.write_text('{}');r=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
            self.assertNotEqual(r.returncode,0);self.assertEqual(r.stdout,'')

if __name__=='__main__':unittest.main()
