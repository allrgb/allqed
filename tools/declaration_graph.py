"""Extract explicit declaration references from a small Lean 4 NDJSON 3.1.0 export.

This is not a kernel checker. Use a disk-backed extractor for large archives.
"""
import argparse
from collections import Counter
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen


def read_export(stream, max_expr=250_000, max_records=500_000):
    names = {0: ()}
    exprs = {}
    decls = {}
    meta = None
    def add(d, kind, structural=(), rules=()):
        n = d["name"]
        if n == 0 or n in decls:
            raise ValueError(f"Duplicate or anonymous declaration: {n}")
        roots = {"type": [d["type"]]}
        if kind in {"def", "thm", "opaque"}:
            roots["value"] = [d["value"]]
        if rules:
            roots["rec_rule"] = list(rules)
        decls[n] = {"kind": kind, "roots": roots, "structural": set(structural)}
    for line_no, line in enumerate(stream, 1):
        if line_no > max_records:
            raise ValueError("Record limit exceeded; use disk-backed extractor")
        o = json.loads(line)
        if line_no == 1:
            meta = o["meta"]
            if meta["format"]["version"] != "3.1.0":
                raise ValueError("Unsupported export format")
        elif "in" in o:
            n = o["in"]
            if n in names:
                raise ValueError("Duplicate name index")
            if "str" in o:
                d = o["str"]
                part = ("str", d["str"])
            elif "num" in o:
                d = o["num"]
                part = ("num", d["i"])
            else:
                raise ValueError("Unknown name form")
            names[n] = names[d["pre"]] + (part,)
        elif "il" in o:
            # Universe levels do not contain declaration references.
            continue
        elif "ie" in o:
            n = o["ie"]
            if n in exprs:
                raise ValueError("Duplicate expression index")
            if len(exprs) >= max_expr:
                raise ValueError("Expression limit exceeded; use disk-backed extractor")
            keys = set(o) - {"ie"}
            if len(keys) != 1:
                raise ValueError("Ambiguous expression")
            k = next(iter(keys))
            d = o[k]
            children, refs = (), ()
            if k == "const":
                refs = (d["name"],)
            elif k == "proj":
                refs, children = (d["typeName"],), (d["struct"],)
            elif k == "app":
                children = (d["fn"], d["arg"])
            elif k in {"lam", "forallE"}:
                children = (d["type"], d["body"])
            elif k == "letE":
                children = (d["type"], d["value"], d["body"])
            elif k == "mdata":
                children = (d["expr"],)
            elif k not in {"bvar", "sort", "natVal", "strVal"}:
                raise ValueError(f"Unknown expression form: {k}")
            if any(c not in exprs for c in children) or any(r not in names for r in refs):
                raise ValueError("Unresolved expression child or name")
            exprs[n] = children, refs
        elif len(o) == 1:
            k, d = next(iter(o.items()))
            if k in {"axiom", "def", "thm", "opaque", "quot"}:
                add(d, k)
            elif k == "inductive":
                for t in d["types"]:
                    add(t, "inductive", structural=t["ctors"])
                for c in d["ctors"]:
                    add(c, "ctor", structural=[c["induct"]])
                for r in d["recs"]:
                    add(r, "rec", structural=[rule["ctor"] for rule in r["rules"]] + r["all"],
                        rules=[rule["rhs"] for rule in r["rules"]])
            else:
                raise ValueError(f"Unknown declaration form: {k}")
        else:
            raise ValueError("Unknown record")
    if meta is None:
        raise ValueError("Missing metadata")

    def walk(roots):
        todo = list(roots)
        seen, refs = set(), set()
        while todo:
            i = todo.pop()
            if i in seen:
                continue
            seen.add(i)
            children, direct = exprs[i]
            todo.extend(children)
            refs.update(direct)
        return refs

    # Numeric ids preserve exact typed names, including numeric name components.
    ordered = list(decls)
    lookup = {name: i for i, name in enumerate(ordered)}
    nodes, edges = [], []
    missing = set()
    for n in ordered:
        d = decls[n]
        nodes.append({"name": names[n], "kind": d["kind"]})
        by_dst = {}
        for role, roots in d["roots"].items():
            for dst in walk(roots):
                by_dst.setdefault(dst, set()).add(role)
        for dst in d["structural"]:
            by_dst.setdefault(dst, set()).add("structural")
        for dst, roles in sorted(by_dst.items()):
            if dst not in lookup:
                missing.add(dst)
            else:
                edges.append([lookup[n], lookup[dst], sorted(roles)])
    if missing:
        raise ValueError(f"Missing declarations: {len(missing)} (first ids: {sorted(missing)[:10]})")
    counts = Counter(role for _, _, roles in edges for role in roles)
    return {"meta": meta, "nodes": nodes, "edges": edges,
            "stats": {"nodes": len(nodes), "edges": len(edges),
                      "expressions": len(exprs), "names": len(names)-1,
                      "kinds": dict(sorted(Counter(n["kind"] for n in nodes).items())),
                      "roles": dict(sorted(counts.items())),
                      "self_edges": sum(src == dst for src, dst, _ in edges)}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec", type=Path)
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    a = p.parse_args()
    spec = json.loads(a.spec.read_text(encoding="utf-8"))
    a.source.parent.mkdir(parents=True, exist_ok=True)
    if not a.source.exists():
        with urlopen(spec["url"], timeout=60) as f:
            data = f.read(spec["bytes"] + 1)
        if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
            raise ValueError("Downloaded bytes do not match specification")
        a.source.write_bytes(data)
    with a.source.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    if digest != spec["sha256"] or a.source.stat().st_size != spec["bytes"]:
        raise ValueError("Input hash/size mismatch")
    with gzip.open(a.source, "rt", encoding="utf-8") as f:
        graph = read_export(f)
    graph["source"] = spec
    a.output.parent.mkdir(exist_ok=True, parents=True)
    with a.output.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(graph, f, ensure_ascii=False, separators=(",", ":"))
        f.write("\n")
    print(json.dumps(graph["stats"], indent=2))


if __name__ == "__main__":
    main()
