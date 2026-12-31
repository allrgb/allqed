import hashlib
import json
import sys
import unittest
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from module_graph import extract_cone
from render_graph import hue_keys, layout


class ModuleGraphTests(unittest.TestCase):
    def test_cone_deduplication_and_distances(self):
        modules = {n: n + ".lean" for n in ("A.B.R", "A.B.X", "A.B.Y", "A.B.Z", "A.B.U")}
        imports = {"A.B.R": {"A.B.X", "A.B.Y"}, "A.B.X": {"A.B.Y", "A.B.Z"},
                   "A.B.Y": {"A.B.Z", "Mathlib"}, "A.B.U": {"A.B.R"}}
        graph = extract_cone(modules, imports, "A.B.R")
        self.assertEqual(graph["stats"], {"nodes": 4, "edges": 5, "external_edges": 1,
                                          "max_root_distance": 2, "longest_path_edges": 3})
        self.assertEqual(graph["external_edges"], [("A.B.Y", "Mathlib")])
        self.assertEqual({n["module"]: n["root_distance"] for n in graph["nodes"]},
                         {"A.B.R": 0, "A.B.X": 1, "A.B.Y": 1, "A.B.Z": 2})
        self.assertEqual(len(layout(graph)), 4)

    def test_cycle_rejected(self):
        with self.assertRaisesRegex(ValueError, "cyclic"):
            extract_cone({"a": "a", "b": "b"}, {"a": {"b"}, "b": {"a"}}, "a")

    def test_integer_hues(self):
        rgb = np.array([[255,0,0], [255,255,0], [0,255,0], [0,255,255],
                        [0,0,255], [255,0,255], [128,128,128]], dtype=np.uint8)
        self.assertEqual(hue_keys(rgb).tolist(), [0,1024,2048,3072,4096,5120,0])

    def test_reference_graph(self):
        study = ROOT / "studies/002-riemann-imports"
        raw = (study / "graph.json").read_bytes()
        manifest = json.loads((study / "manifest.json").read_bytes())
        graph = json.loads(raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(), manifest["graph_sha256"])
        modules = {n["module"]: n["path"] for n in graph["nodes"]}
        imports = {}
        for src, dst in graph["edges"] + graph["external_edges"]:
            imports.setdefault(src, set()).add(dst)
        reconstructed = extract_cone(modules, imports, graph["root"])
        for key in ("nodes", "edges", "external_edges", "stats"):
            self.assertEqual(json.loads(json.dumps(reconstructed[key])), graph[key])
        self.assertEqual(len(layout(graph)), 649)


if __name__ == "__main__":
    unittest.main()
