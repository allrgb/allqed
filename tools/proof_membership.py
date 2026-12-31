"""Eight-root membership from a complete, role-labelled kernel graph.

The statement comparator here follows *all library levels*, unlike Study 004.
A theorem contributes type edges only in statement mode; all other roles
are followed from other declarations. Full mode follows every edge.
"""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import breadth_first_order

ROLES = ("type", "value", "inductive_type", "ctor", "rec_rule", "quot", "structural")


def file_hash(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def summarize(names, roots, full, statement, source):
    if len(roots) != 8 or len(set(roots)) != 8:
        raise ValueError("Exactly eight distinct roots required")
    lookup = {name: i for i, name in enumerate(names)}
    if len(lookup) != len(names) or not all(n in lookup for n in roots):
        raise ValueError("Duplicate declaration names or missing root")
    def masks(graph):
        if graph.shape != (len(names), len(names)):
            raise ValueError("Graph size mismatch")
        out = np.zeros(len(names), dtype=np.uint8)
        for i, root in enumerate(roots):
            reached = breadth_first_order(graph, lookup[root], directed=True, return_predecessors=False)
            out[reached] |= 1 << i
        return out
    f, s = masks(full), masks(statement)
    if np.any(s & ~f):
        raise ValueError("Statement reachability must be a subset of full reachability")
    # Shared universe: precisely the union of the eight full cones.
    # Mask zero in statement mode represents proof-added declarations.
    selected = f != 0
    f, s = f[selected], s[selected]
    hist = lambda m: np.bincount(m, minlength=256).astype(int).tolist()
    cross = np.bincount(s.astype(np.int32)*256+f, minlength=65536).reshape(256,256)
    def stats(m):
        return {"counts":hist(m), "per_root":[int(np.count_nonzero(m & (1<<i))) for i in range(8)],
                "shared_by_all":int(np.count_nonzero(m==255)),
                "multiple_memberships":int(np.count_nonzero((m != 0) & ((m & (m-1)) != 0)))}
    return {"source":source, "selected":roots,
            "scope":"all-level declaration reachability; all roles vs theorem types only",
            "graph_declarations":len(names), "universe":int(len(f)),
            "full":stats(f), "statement":stats(s),
            "transitions":[[int(i),int(j),int(cross[i,j])] for i,j in zip(*np.nonzero(cross))],
            "added_per_root":[int(np.count_nonzero((f & (1<<i)) & ~(s & (1<<i)))) for i in range(8)],
            "checked":{"statement_subset_per_declaration":True}}


def small_graph(path, roots):
    raw = json.loads(path.read_bytes())
    # JSON serialization retains typed components even if dotted names collide.
    def dotted(n):
        return ".".join(str(p[1]) for p in n["name"])
    names = [dotted(n) for n in raw["nodes"]]
    if len(set(names)) != len(names):
        raise ValueError("Ambiguous display names")
    if any(n not in names or raw["nodes"][names.index(n)]["kind"] != "thm" for n in roots):
        raise ValueError("Missing or non-theorem root")
    pairs, stmt = [], []
    for a,b,roles in raw["edges"]:
        if not (0 <= a < len(names) and 0 <= b < len(names)) or not roles or not set(roles) <= set(ROLES):
            raise ValueError("Malformed edge")
        pairs.append((a,b))
        if raw["nodes"][a]["kind"] != "thm" or "type" in roles:
            stmt.append((a,b))
    def matrix(edges):
        a,b = zip(*edges) if edges else ([],[])
        return csr_matrix((np.ones(len(edges),dtype=np.bool_), (a,b)), shape=(len(names),len(names)))
    return summarize(names,roots,matrix(pairs),matrix(stmt),
                     {"kind":"small kernel graph calibration","graph_sha256":file_hash(path)})


def stage2_graph(directory, report_path, spec, workdir, memory="2GB"):
    """Build compact CSR arrays via external-sort-capable DuckDB joins.

    Input is pinned extractor's *complete* stage-2 Parquet output, not its
    statement CSV release. Scope labels are deliberately not used.
    """
    import duckdb
    report = json.loads(report_path.read_bytes())
    p1,p2 = report["pass1_flat_dag"],report["pass2_mmap_dfs"]
    if (p1["uncompressed_sha256"] != spec["solution_uncompressed_sha256"]
            or p1["uncompressed_sha256_verified"] is not True
            or report["whole_file_axioms_ok"] is not True
            or p2["ie_lookup_misses"] != 0
            or p1["declarations_extracted"] != p2["declarations_resolved"]):
        raise ValueError("Incomplete or unverified upstream extraction report")
    decls = sorted((directory/"declarations_stage2").glob("*.parquet"))
    edges = sorted((directory/"dep_edges_stage2").glob("*.parquet"))
    if not decls or not edges:
        raise ValueError("Missing stage-2 parquet partitions")
    workdir.mkdir(parents=True,exist_ok=True)
    db = duckdb.connect()
    try:
        db.execute("SET memory_limit = ?", [memory])
        db.execute("SET temp_directory = ?", [str(workdir.resolve())])
        db.execute("SET threads = 2")
        db.from_parquet([str(p) for p in decls]).create_view("raw_decls")
        db.from_parquet([str(p) for p in edges]).create_view("raw_edges")
        db.execute("CREATE TABLE decls AS SELECT decl_id, kind, (row_number() OVER (ORDER BY decl_id)-1)::INTEGER AS id FROM raw_decls")
        n,unique,valid = db.execute("SELECT count(*), count(DISTINCT decl_id), count(kind) FROM decls").fetchone()
        if n != unique or n != valid or n != p2["declarations_resolved"]:
            raise ValueError("Declaration count or identity mismatch")
        names = [r[0] for r in db.execute("SELECT decl_id FROM decls ORDER BY id").fetchall()]
        roots = spec["selected"]
        for root in roots:
            if db.execute("SELECT kind FROM decls WHERE decl_id=?", [root]).fetchone() != ("theorem",):
                raise ValueError(f"Missing/non-theorem root: {root}")
        edge_total = db.execute("SELECT count(*) FROM raw_edges").fetchone()[0]
        if edge_total != p2["kernel_edges_emitted"] or edge_total >= 2**31:
            raise ValueError("Edge row count/index limit mismatch")
        if db.execute("SELECT count(*) FROM raw_edges WHERE edge_source IS DISTINCT FROM 'stage2_kernel_ndjson' OR edge_role IS NULL OR edge_role NOT IN (SELECT unnest(?))", [list(ROLES)]).fetchone()[0]:
            raise ValueError("Unexpected edge source or role")
        # A sorted single stream. Duplicates across roles are harmless for BFS.
        # Keep per-source counts for both modes and fill integer index arrays.
        all_idx = np.empty(edge_total,dtype=np.int32)
        stmt_idx = np.empty(edge_total,dtype=np.int32)
        full_deg,stmt_deg = np.zeros(n,dtype=np.int64),np.zeros(n,dtype=np.int64)
        query = """SELECT a.id AS src, b.id AS dst,
                    (a.kind <> 'theorem' OR e.edge_role = 'type') AS stmt
                    FROM raw_edges e LEFT JOIN decls a ON e.src_decl_id=a.decl_id
                    LEFT JOIN decls b ON e.dst_decl_id=b.decl_id ORDER BY a.id,b.id"""
        pos = spos = 0
        for batch in db.execute(query).fetch_record_batch(250_000):
            if any(col.null_count for col in batch.columns):
                raise ValueError("Dangling or malformed edge")
            a,b,eligible = (col.to_numpy(zero_copy_only=False) for col in batch.columns)
            k = len(a)
            all_idx[pos:pos+k] = b
            full_deg += np.bincount(a,minlength=n)
            pos += k
            m = int(eligible.sum())
            stmt_idx[spos:spos+m] = b[eligible]
            stmt_deg += np.bincount(a[eligible],minlength=n)
            spos += m
        if pos != edge_total:
            raise ValueError("Incomplete edge stream")
    finally:
        db.close()
    def csr(idx,deg):
        ptr = np.concatenate(([0],np.cumsum(deg))).astype(np.int32)
        return csr_matrix((np.ones(len(idx),dtype=np.bool_),idx,ptr),shape=(n,n))
    result = summarize(names,roots,csr(all_idx,full_deg),csr(stmt_idx[:spos],stmt_deg),
        {"kind":"complete stage-2 kernel graph (upstream extraction)",
         "upstream_commit":spec["upstream_commit"],"solution_uncompressed_sha256":p1["uncompressed_sha256"],
         "extractor_commit":spec["extractor_commit"],"extractor_report_sha256":file_hash(report_path),
         "parquet_files":{str(p.relative_to(directory)):file_hash(p) for p in decls+edges},
         "edge_role_rows":edge_total,"statement_edge_role_rows":spos})
    return result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("spec",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--calibration-graph",type=Path)
    p.add_argument("--parquet",type=Path)
    p.add_argument("--extractor-report",type=Path)
    p.add_argument("--workdir",type=Path,default=Path("output/proof-tmp"))
    a=p.parse_args()
    spec=json.loads(a.spec.read_bytes())
    if a.calibration_graph and not (a.parquet or a.extractor_report):
        result=small_graph(a.calibration_graph,spec["selected"])
    elif a.parquet and a.extractor_report and not a.calibration_graph:
        result=stage2_graph(a.parquet,a.extractor_report,spec,a.workdir)
    else:
        p.error("Supply calibration graph OR complete Parquet and extractor report")
    a.output.parent.mkdir(exist_ok=True,parents=True)
    with a.output.open("x",encoding="utf-8") as f:
        json.dump(result,f,indent=2); f.write("\n")


if __name__=="__main__":
    main()
