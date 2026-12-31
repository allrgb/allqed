import hashlib
import json
from pathlib import Path
import sys
import unittest
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from statement_membership import cone,propagate,checked_inputs,read_snapshot,summarize
from render_membership import tile,tile_positions,ordering,UNIT


class StatementTests(unittest.TestCase):
    def test_boundary_and_cycles(self):
        adj={"A":{"B","L"},"B":{"A","C"},"C":{"L"},"L":{"X"}}
        scopes={"A":"challenge","B":"gln","C":"gln","L":"mathlib","X":"lean_core"}
        self.assertEqual(cone("A",adj,scopes),({"A","B","C"},{"L"}))
        self.assertEqual(cone("C",adj,scopes),({"C"},{"L"}))
        self.assertEqual(propagate(["A","C"],adj,scopes),{"A":1,"B":1,"C":3,"L":3})

    def test_gray_grid(self):
        positions=tile_positions()
        self.assertEqual(sorted(m for m,_,_ in positions),list(range(256)))
        by_xy={(x,y):m for m,x,y in positions}
        for (x,y),m in by_xy.items():
            for dx,dy in [(1,0),(0,1)]:
                if (x+dx,y+dy) in by_xy:
                    self.assertEqual((m^by_xy[x+dx,y+dy]).bit_count(),1)

    def test_role_area_and_tile_palette(self):
        order=ordering()
        pix=tile(37,{"project":3,"boundary":2,"unreached":0},order).reshape(-1,3)
        self.assertTrue(np.all(pix[:,0]==37))
        codes=pix[:,1].astype(np.uint32)*256+pix[:,2]
        self.assertEqual(len(np.unique(codes)),65536)
        circle,_,pal=order
        np.testing.assert_array_equal(pix[circle[:3*UNIT],1:],pal[-3*UNIT:][::-1])
        np.testing.assert_array_equal(pix[circle[3*UNIT:5*UNIT],1:],pal[:2*UNIT])

    def test_reference_summary(self):
        p=ROOT/"studies/004-statement-overlap"
        raw=(p/"membership.json").read_bytes()
        manifest=json.loads((p/"manifest.json").read_bytes())
        report=json.loads(raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),manifest["membership_sha256"])
        self.assertEqual(report["stats"]["selected_union"],10750)
        self.assertEqual(report["stats"]["shared_by_all"],176)
        self.assertEqual(report["bins"][0]["unreached"],3111)
        self.assertEqual(sum(sum(b[k] for k in ("project","boundary","unreached")) for b in report["bins"]),13861)

    @unittest.skipUnless((ROOT/"sources/gln/cache/statement-v5/dep_edges_stmt.csv.zst").exists(),
                         "Pinned snapshot not downloaded")
    def test_full_snapshot(self):
        spec=json.loads((ROOT/"sources/gln/statements-v5.json").read_bytes())
        cache=ROOT/"sources/gln/cache/statement-v5"
        checked_inputs(spec,cache)
        result=summarize(*read_snapshot(cache,spec),spec)
        expected=json.loads((ROOT/"studies/004-statement-overlap/membership.json").read_bytes())
        self.assertEqual(result,expected)


if __name__=="__main__":
    unittest.main()
