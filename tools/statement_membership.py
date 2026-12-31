"""Read the pinned GL(n) statement-only kernel-derived snapshot; compute overlaps."""
import argparse
from collections import defaultdict, Counter
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import urlopen

import zstandard


def checked_inputs(spec, directory):
    directory.mkdir(parents=True, exist_ok=True)
    for name, md in spec["files"].items():
        p = directory / name
        if not p.exists():
            with urlopen(spec["download_base"] + name, timeout=60) as f:
                data = f.read(md["bytes"] + 1)
            if len(data) != md["bytes"] or hashlib.sha256(data).hexdigest() != md["sha256"]:
                raise ValueError(f"{name}: downloaded bytes mismatch")
            p.write_bytes(data)
        with p.open("rb") as f:
            if p.stat().st_size != md["bytes"] or hashlib.file_digest(f, "sha256").hexdigest() != md["sha256"]:
                raise ValueError(f"{name}: checksum mismatch")


def csv_rows(path, columns):
    with path.open("rb") as f, zstandard.ZstdDecompressor().stream_reader(f) as stream:
        with io.TextIOWrapper(stream, encoding="utf-8", newline="") as t:
            reader = csv.DictReader(t)
            if reader.fieldnames != columns:
                raise ValueError(f"Unexpected columns: {path}")
            yield from reader


def read_snapshot(directory, spec):
    manifest = json.loads((directory / "MANIFEST.json").read_text(encoding="utf-8"))
    upstream = manifest["upstream"]
    if upstream["commit"] != spec["upstream_commit"] or upstream["mit_export"]["uncompressed_sha256"] != spec["solution_uncompressed_sha256"]:
        raise ValueError("Manifest provenance mismatch")
    artifacts = {a["filename"]: a for a in manifest["artifacts"]}
    for name, artifact in artifacts.items():
        if artifact["sha256"] != spec["files"][name]["sha256"] or artifact["compressed_bytes"] != spec["files"][name]["bytes"]:
            raise ValueError("Manifest artifact mismatch")
    declfile, edgefile = "declarations_stmt.csv.zst", "dep_edges_stmt.csv.zst"
    declarations = {}
    for r in csv_rows(directory / declfile, artifacts[declfile]["columns"]):
        n = r["decl_id"]
        if not n or n in declarations or r["safety"] != "safe":
            raise ValueError("Unexpected declaration row")
        declarations[n] = r["kind"]
    adj = defaultdict(set)
    scopes = {}
    roles = Counter()
    seen_rows = set()
    for r in csv_rows(directory / edgefile, artifacts[edgefile]["columns"]):
        s,t,role,scope = (r[k] for k in artifacts[edgefile]["columns"])
        if s not in declarations or t not in declarations:
            raise ValueError("Dangling reference")
        if scope not in {"challenge","gln","mathlib","lean_core"} or scopes.setdefault(t,scope) != scope:
            raise ValueError("Invalid/conflicting target scope")
        if role not in {"type","value","ctor","inductive_type","rec_rule","quot"}:
            raise ValueError("Invalid edge role")
        if declarations[s] == "theorem" and role != "type":
            raise ValueError("Theorem body edge in statement-only dataset")
        key = s,t,role,scope
        if key in seen_rows:
            raise ValueError("Duplicate reference row")
        seen_rows.add(key)
        adj[s].add(t)
        roles[role] += 1
    if len(declarations) != artifacts[declfile]["row_count"] or len(seen_rows) != artifacts[edgefile]["row_count"]:
        raise ValueError("Manifest row count mismatch")
    return declarations, adj, scopes, dict(roles)


PROJECT = {"challenge","gln"}


def cone(root, adj, scopes):
    """Traverse project nodes; include but do not traverse library-boundary nodes."""
    inside, boundary, todo = {root}, set(), [root]
    while todo:
        for t in adj.get(todo.pop(), ()):
            if scopes[t] in PROJECT:
                if t not in inside:
                    inside.add(t)
                    todo.append(t)
            else:
                boundary.add(t)
    return inside,boundary


def propagate(roots, adj, scopes):
    """Alternative fixed-point calculation: bitwise membership propagation."""
    membership = defaultdict(int)
    for i, root in enumerate(roots):
        membership[root] |= 1 << i
    while True:
        changed = False
        for s, targets in adj.items():
            value = membership.get(s, 0)
            if not value or (s not in roots and scopes.get(s) not in PROJECT):
                continue
            for t in targets:
                old = membership.get(t, 0)
                new = old | value
                if old != new:
                    membership[t] = new
                    changed = True
        if not changed:
            return dict(membership)


def summarize(declarations, adj, scopes, roles, spec):
    selected = spec["selected"]
    if len(selected) != 8 or len(set(selected)) != 8:
        raise ValueError("Exactly eight distinct roots required")
    all_roots = {n for n, kind in declarations.items() if n.startswith("Results.") and kind == "theorem"}
    if all_roots != set(spec["reference_cones"]) or not set(selected) <= all_roots:
        raise ValueError("Headline theorem set mismatch")
    cones = {n: cone(n, adj, scopes) for n in spec["reference_cones"]}
    counts = {n: [len(a),len(b)] for n,(a,b) in cones.items()}
    if counts != spec["reference_cones"]:
        raise ValueError("Published cone counts mismatch")
    masks = defaultdict(int)
    inside_union, boundary_union = set(),set()
    for i,n in enumerate(selected):
        a,b = cones[n]
        inside_union |= a
        boundary_union |= b
        for t in a | b:
            masks[t] |= 1 << i
    if inside_union & boundary_union or dict(masks) != propagate(selected, adj, scopes):
        raise ValueError("Membership fixed-point cross-check failed")
    bins = [{"mask":i,"project":0,"boundary":0,"unreached":0} for i in range(256)]
    for n in declarations:
        mask = masks.get(n,0)
        key = "project" if n in inside_union else "boundary" if n in boundary_union else "unreached"
        bins[mask][key] += 1
    pairs = [[sum(1 for m in masks.values() if m & (1<<i) and m & (1<<j)) for j in range(8)] for i in range(8)]
    return {"scope":"statement layer only; immediate library boundary, no theorem proof bodies",
            "source":spec,"stats":{"declarations":len(declarations),"role_rows":sum(roles.values()),
            "distinct_pairs":sum(len(v) for v in adj.values()),"roles":roles,"selected_union":len(masks),
            "project_union":len(inside_union),"boundary_union":len(boundary_union),
            "shared_by_all":sum(m == 255 for m in masks.values()),
            "multiple_memberships":sum(m.bit_count() > 1 for m in masks.values()),
            "nonempty_masks":sum(any(b[k] for k in ("project","boundary","unreached")) for b in bins)},
            "checked":{"all_29_published_cone_counts_match":True,"eight_mask_fixed_point_matches":True},
            "headline_counts":counts,"bins":bins,"pairwise":pairs,
            "shared_by_all_names":{"project":sorted(n for n in inside_union if masks[n]==255),
                                   "boundary":sorted(n for n in boundary_union if masks[n]==255)}}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec",type=Path)
    p.add_argument("cache",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    spec=json.loads(a.spec.read_text(encoding="utf-8"))
    checked_inputs(spec,a.cache)
    report=summarize(*read_snapshot(a.cache,spec),spec)
    a.output.parent.mkdir(exist_ok=True,parents=True)
    with a.output.open("x",encoding="utf-8",newline="\n") as f:
        json.dump(report,f,indent=2,ensure_ascii=False)
        f.write("\n")
    print(json.dumps({"stats":report["stats"],"checked":report["checked"]},indent=2))


if __name__=="__main__":
    main()
