import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from proof_membership import small_graph,stage2_graph
from render_proof_membership import render_pair
import numpy as np


class ProofMembershipTests(unittest.TestCase):
    def setUp(self):
        self.path=ROOT/"studies/003-declaration-calibration/graph.json"
        self.graph=json.loads(self.path.read_bytes())
        self.roots=json.loads((ROOT/"studies/005-proof-overlap/calibration-roots.json").read_bytes())["selected"]
        self.expected=json.loads((ROOT/"studies/005-proof-overlap/calibration-membership.json").read_bytes())

    def test_independent_sets(self):
        names=[".".join(str(p[1]) for p in n["name"]) for n in self.graph["nodes"]]
        ids={n:i for i,n in enumerate(names)}
        def walk(root,statement):
            seen={root}
            while True:
                extended=seen|{b for a,b,roles in self.graph["edges"] if a in seen and
                     (not statement or self.graph["nodes"][a]["kind"]!="thm" or "type" in roles)}
                if extended==seen: return seen
                seen=extended
        f=[walk(ids[n],False) for n in self.roots]
        s=[walk(ids[n],True) for n in self.roots]
        universe=set.union(*f)
        for key,cones in (("full",f),("statement",s)):
            counts=[0]*256
            for n in universe: counts[sum(1<<i for i,c in enumerate(cones) if n in c)]+=1
            self.assertEqual(counts,self.expected[key]["counts"])
        self.assertEqual(small_graph(self.path,self.roots),self.expected)
        self.assertEqual((self.expected["universe"],self.expected["full"]["shared_by_all"],self.expected["statement"]["shared_by_all"]),(246,28,6))

    def test_stage2_adapter(self):
        import pyarrow as pa
        import pyarrow.parquet as pq
        names=[".".join(str(p[1]) for p in n["name"]) for n in self.graph["nodes"]]
        decls=[{"decl_id":n,"kind":"theorem" if d["kind"]=="thm" else d["kind"]} for n,d in zip(names,self.graph["nodes"])]
        edges=[{"src_decl_id":names[a],"dst_decl_id":names[b],"edge_role":r,"edge_source":"stage2_kernel_ndjson"} for a,b,roles in self.graph["edges"] for r in roles]
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            for name,rows in (("declarations_stage2",decls),("dep_edges_stage2",edges)):
                (base/name).mkdir()
                pq.write_table(pa.Table.from_pylist(rows),base/name/"part_0.parquet")
            spec={"selected":self.roots,"solution_uncompressed_sha256":"fixture","upstream_commit":"fixture","extractor_commit":"fixture"}
            rpt={"whole_file_axioms_ok":True,"pass1_flat_dag":{"uncompressed_sha256":"fixture","uncompressed_sha256_verified":True,"declarations_extracted":len(decls)},
                 "pass2_mmap_dfs":{"declarations_resolved":len(decls),"kernel_edges_emitted":len(edges),"ie_lookup_misses":0}}
            report=base/"report.json"
            report.write_text(json.dumps(rpt))
            result=stage2_graph(base,report,spec,base/"tmp")
            self.assertEqual({k:v for k,v in result.items() if k!="source"},{k:v for k,v in self.expected.items() if k!="source"})
            rpt["pass1_flat_dag"]["uncompressed_sha256_verified"]=False
            report.write_text(json.dumps(rpt))
            with self.assertRaisesRegex(ValueError,"Incomplete"):
                stage2_graph(base,report,spec,base/"tmp")

    def test_render_small(self):
        images,scale=render_pair(self.expected)
        self.assertEqual(scale["numerator"]/scale["denominator"],16)
        for image in images:
            self.assertEqual(image.shape,(4096,4096,3))
            codes=image[:,:,0].astype(np.uint32)*65536+image[:,:,1].astype(np.uint32)*256+image[:,:,2]
            self.assertEqual(len(np.unique(codes)),2**24)
        self.assertFalse(np.array_equal(*images))

if __name__=="__main__":
    unittest.main()
