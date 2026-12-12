import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1]))
from witness.cli import pack, verify

class WitnessTest(unittest.TestCase):
    def test_pack_redacts_and_verify_rejects_invention(self):
        with tempfile.TemporaryDirectory() as d:
            r=Path(d); (r/'a.py').write_text('x = 1\npassword = "nope"\n'); (r/'b.py').write_text('y = x + 1\n')
            corpus, manifest = pack(r, [])
            self.assertNotIn('nope', corpus); self.assertEqual(len(manifest),2)
            data={'findings':[
              {'title':'ok','evidence':[{'path':'a.py','line':1,'quote':'x = 1'},{'path':'b.py','line':1,'quote':'y = x + 1'}]},
              {'title':'fake','evidence':[{'path':'a.py','line':1,'quote':'x = 999'},{'path':'b.py','line':1,'quote':'y = x + 1'}]}]}
            out=verify(r,data); self.assertEqual(out['counts']['accepted'],1); self.assertEqual(out['counts']['rejected'],1)
if __name__=='__main__': unittest.main()
