"""Reproducibly extract a source-module import cone from the pinned GLN atlas."""
import argparse
from collections import defaultdict, deque, Counter
import csv
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen


def checked_file(path, spec):
    if path.stat().st_size != spec["bytes"]:
        raise ValueError(f"{path.name}: wrong size")
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != spec["sha256"]:
        raise ValueError(f"{path.name}: wrong SHA256")


def fetch(spec, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, metadata in spec["files"].items():
        path = directory / name
        if not path.exists():
            with urlopen(metadata["url"], timeout=60) as stream:
                data = stream.read(metadata["bytes"] + 1)
            if len(data) != metadata["bytes"] or hashlib.sha256(data).hexdigest() != metadata["sha256"]:
                raise ValueError(f"{name}: downloaded bytes do not match specification")
            path.write_bytes(data)
        checked_file(path, metadata)


def load_index(directory):
    with gzip.open(directory / "modules.tsv.gz", "rt", encoding="utf-8", newline="") as stream:
        modules = {}
        for row in csv.DictReader(stream, delimiter="\t"):
            if row["module"] in modules:
                raise ValueError("Duplicate module")
            modules[row["module"]] = row["path"]
    imports = defaultdict(set)
    with gzip.open(directory / "imports.tsv.gz", "rt", encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            if row["module"] not in modules:
                raise ValueError("Unknown importing module")
            imports[row["module"]].add(row["imports"])
    return modules, imports


def extract_cone(modules, imports, root):
    if root not in modules:
        raise ValueError("Unknown root")
    depth = {root: 0}
    stack = deque([root])
    while stack:
        src = stack.popleft()
        for dst in sorted(imports.get(src, ())):
            if dst in modules and dst not in depth:
                depth[dst] = depth[src] + 1
                stack.append(dst)
    edges = [(src, dst) for src in sorted(depth) for dst in sorted(imports.get(src, ())) if dst in depth]
    externals = [(src, dst) for src in sorted(depth) for dst in sorted(imports.get(src, ())) if dst not in modules]
    # Kahn's algorithm in dependency-first order.  Depth from leaves is longest path.
    counts = Counter(src for src, _ in edges)
    callers = defaultdict(list)
    for src, dst in edges:
        callers[dst].append(src)
    leaves = deque(sorted(node for node in depth if not counts[node]))
    height = {node: 0 for node in leaves}
    done = []
    while leaves:
        node = leaves.popleft()
        done.append(node)
        for src in callers[node]:
            height[src] = max(height.get(src, 0), height[node] + 1)
            counts[src] -= 1
            if counts[src] == 0:
                leaves.append(src)
    if len(done) != len(depth):
        raise ValueError("Internal import graph is cyclic")
    return {
        "root": root,
        "nodes": [{"module": m, "path": modules[m], "root_distance": depth[m], "dependency_height": height[m]}
                  for m in sorted(depth)],
        "edges": edges,
        "external_edges": externals,
        "stats": {"nodes": len(depth), "edges": len(edges), "external_edges": len(externals),
                  "max_root_distance": max(depth.values()), "longest_path_edges": max(height.values())},
    }


def audit_cone(graph, spec, directory):
    published = json.loads((directory / "GLN_MINIMAL_CONES_AND_LINEAGE.json").read_text(encoding="utf-8"))
    audit = published["cones"]["gln_riemann_pure_mathlib"]
    matched = {n["path"] for n in graph["nodes"]} == set(audit["files"])
    stats_pass = (graph["stats"]["nodes"] == audit["file_count"]
                  and graph["stats"]["max_root_distance"] == audit["bfs_max_depth"]
                  and graph["stats"]["longest_path_edges"] == audit["dag_longest_path_edges"]
                  and dict(Counter(x[1] for x in graph["external_edges"])) == audit["external_import_roots"])
    root_pass = sorted(dst for src, dst in graph["edges"] if src == graph["root"]) == sorted(spec["root_source_imports"])
    if not (matched and stats_pass and root_pass):
        raise ValueError(f"Cross-check failed: path set={matched}, stats={stats_pass}, root imports={root_pass}")
    return {"independent_audit_exact_file_set": matched, "independent_audit_stats": stats_pass,
            "root_direct_imports_match_pinned_source": root_pass}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    fetch(spec, args.directory)
    modules, imports = load_index(args.directory)
    graph = extract_cone(modules, imports, spec["root_module"])
    graph["checks"] = audit_cone(graph, spec, args.directory)
    graph["provenance"] = {"upstream_commit": spec["upstream_commit"], "index_commit": spec["index_commit"],
                           "audit_commit": spec["audit_commit"], "source_sha256": {k:v["sha256"] for k,v in spec["files"].items()}}
    args.output.parent.mkdir(exist_ok=True, parents=True)
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.write_text(json.dumps(graph, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"stats": graph["stats"], "checks":graph["checks"]}, indent=2))


if __name__ == "__main__":
    main()
