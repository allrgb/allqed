"""Small independent bottom-up oracle and reference graph regression tests."""
import gzip
import hashlib
import io
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from declaration_graph import read_export
from render_declarations import focus, role_mask


def oracle(stream):
    # Independently fold sets for every expression in export order. This does
    # not share the production reader's expression traversal or declaration ids.
    expr, declared, expected = {}, set(), set()
    def decl(d, kind, structural=(), rules=()):
        n = d["name"]
        declared.add(n)
        for t in expr[d["type"]]:
            expected.add((n,t,"type"))
        if kind in {"thm","def","opaque"}:
            for t in expr[d["value"]]:
                expected.add((n,t,"value"))
        for t in structural:
            expected.add((n,t,"structural"))
        for rule in rules:
            for t in expr[rule["rhs"]]:
                expected.add((n,t,"rec_rule"))
    # Name ids assigned separately (typed path components).
    names = {0: ()}
    for l in stream:
        r = json.loads(l)
        if "in" in r:
            d = r.get("str",r.get("num"))
            names[r["in"]] = names[d["pre"]] + (
                ("str",d["str"]) if "str" in r else ("num",d["i"]),)
        elif "ie" in r:
            refs = set()
            if "const" in r:
                refs.add(r["const"]["name"])
            if "proj" in r:
                refs.add(r["proj"]["typeName"])
                refs |= expr[r["proj"]["struct"]]
            for k, fields in [("app",("fn","arg")), ("lam",("type","body")),
                              ("forallE",("type","body")), ("letE",("type","value","body")),
                              ("mdata",("expr",))]:
                if k in r:
                    for field in fields:
                        refs |= expr[r[k][field]]
            expr[r["ie"]] = refs
        elif "inductive" in r:
            d = r["inductive"]
            for t in d["types"]:
                decl(t,"inductive",t["ctors"])
            for c in d["ctors"]:
                decl(c,"ctor",[c["induct"]])
            for rec in d["recs"]:
                decl(rec,"rec",rec["all"]+[rule["ctor"] for rule in rec["rules"]],rec["rules"])
        else:
            for k in ("thm","def","opaque","axiom","quot"):
                if k in r:
                    decl(r[k],k)
    return ({names[n] for n in declared},
            {(names[s],names[t],role) for s,t,role in expected})


def edge_set(graph):
    names = [tuple(map(tuple,n["name"])) for n in graph["nodes"]]
    return set(names), {(names[s],names[t],r) for s,t,roles in graph["edges"] for r in roles}


class DeclarationTests(unittest.TestCase):
    def fixture(self):
        return [
            {"meta":{"format":{"version":"3.1.0"}}},
            {"in":1,"str":{"pre":0,"str":"A"}},
            {"in":2,"str":{"pre":0,"str":"B"}},
            {"in":3,"num":{"pre":2,"i":1}},
            {"in":4,"str":{"pre":2,"str":"1"}},
            {"ie":0,"sort":0},
            {"ie":1,"const":{"name":1,"us":[]}},
            {"ie":2,"proj":{"typeName":3,"struct":1}},
            {"ie":3,"letE":{"type":0,"value":2,"body":1}},
            {"axiom":{"name":1,"type":0}},
            {"def":{"name":3,"type":0,"value":1}},
            {"thm":{"name":4,"type":1,"value":3}},
        ]
    def stream(self, rows):
        return io.StringIO("\n".join(map(json.dumps,rows)))
    def test_roles_and_numeric_name_identity(self):
        rows = self.fixture()
        graph = read_export(self.stream(rows))
        self.assertEqual(edge_set(graph),oracle(self.stream(rows)))
        self.assertEqual(graph["edges"],[[1,0,["value"]],[2,0,["type","value"]],[2,1,["value"]]])
        self.assertNotEqual(graph["nodes"][1]["name"],graph["nodes"][2]["name"])
    def test_fail_closed(self):
        rows = self.fixture()
        with self.assertRaisesRegex(ValueError,"Missing declarations"):
            read_export(self.stream(rows[:-2]+rows[-1:]))
        with self.assertRaisesRegex(ValueError,"Unknown expression"):
            read_export(self.stream(rows[:5]+[{"ie":8,"unknown":0}]+rows[5:]))
        with self.assertRaisesRegex(ValueError,"Expression limit"):
            read_export(self.stream(rows),max_expr=1)
    def test_focus_cycles_and_mask(self):
        graph={"nodes":[{"name":[["str",n]]} for n in ("A","B","C")],
               "edges":[[0,1,["type"]],[1,0,["structural"]],[1,1,["value"]],[2,0,["value"]]]}
        cone=focus(graph,"A")
        self.assertEqual(len(cone["nodes"]),2)
        self.assertEqual(len(cone["edges"]),3)
        mask=role_mask(cone,side=4)
        self.assertEqual(mask.tolist(),[[0,0,4,4],[0,0,4,4],[2,2,1,1],[2,2,1,1]])
    def test_reference_graph(self):
        study = ROOT / "studies/003-declaration-calibration"
        raw = (study/"graph.json").read_bytes()
        manifest = json.loads((study/"manifest.json").read_bytes())
        graph = json.loads(raw)
        self.assertEqual(hashlib.sha256(raw).hexdigest(),manifest["graph_sha256"])
        self.assertEqual(graph["stats"]["nodes"],2106)
        self.assertEqual(graph["stats"]["edges"],11728)
        cone = focus(graph,"Nat.mod_lt")
        self.assertEqual((len(cone["nodes"]),len(cone["edges"])),(209,1251))
    @unittest.skipUnless((ROOT/"sources/lean/cache/init-prelude.ndjson.gz").exists(),
                         "Pinned export not downloaded")
    def test_prelude_full_oracle(self):
        file=ROOT/"sources/lean/cache/init-prelude.ndjson.gz"
        spec=json.loads((ROOT/"sources/lean/prelude.json").read_bytes())
        self.assertEqual(hashlib.sha256(file.read_bytes()).hexdigest(),spec["sha256"])
        with gzip.open(file,"rt",encoding="utf-8") as f:
            graph=read_export(f)
        with gzip.open(file,"rt",encoding="utf-8") as f:
            self.assertEqual(edge_set(graph),oracle(f))
        checked=json.loads((ROOT/"studies/003-declaration-calibration/graph.json").read_bytes())
        self.assertEqual(edge_set(graph),edge_set(checked))


if __name__ == "__main__":
    unittest.main()
