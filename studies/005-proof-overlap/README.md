# 005 — Statement and full dependency comparison (calibration)

**Status: calibration complete; GL(n) full result not generated.** The eight
GL(n) roots and their red-channel bit order are unchanged from Study 004.
This method requires the complete Stage 2 kernel-reference graph, not the
compact statement-only snapshot. "Full" means all reference roles (including
theorem values), not a kernel recheck or a proof-only edge set.

## Two comparable views

Both modes descend into Mathlib and Lean core without a depth limit. The
statement mode omits theorem value edges, follows type edges from theorems,
and follows all roles for other declarations. The full mode follows every
role, including theorem proof bodies and structural links. This is a
syntactic dependency relation, not necessity/minimality of a proof.
The universe is the union of the eight full cones, so the statement mode's
zero class consists of declarations reached only after adding proof bodies.
Per-declaration membership can only gain bits; the transition table preserves
the exact 256 x 256 mapping. This is intentionally a different scope from
Study 004 (immediate library boundary), so counts must not be interpreted
as a pure value-layer delta from Study 004 itself. Compare the paired views.

Both images preserve the 16 x 16 Gray-code tile layout and R membership bitmask.
Within each tile the G/B palette appears exactly once. Bright disk area
represents the tile count; mask zero is a dark disk. The same linear scaling
factor applies to both images: min(16, 65536 / largest class in either view)
pixels per declaration, with integer half-up rounding. Very small classes
can round to zero pixels; the report retains their exact counts.
Unlike Study 004, brightness does not distinguish project from library
declarations, avoiding reliance on heuristic scope classification.

## Real small calibration

Using the pinned Init.Prelude graph from Study 003 and eight Nat theorems:
246 distinct declarations in the full union, 28 shared by all eight full
cones and 6 shared by all eight statement cones. The two rendered PNGs pass
exact 16,777,216-color verification. The graph traversal agrees with an
independent set-closure algorithm. The Parquet adapter is exercised on the
same real small graph converted locally to the Stage 2 schema, not on the
monolithic GL(n) files.

## Reproduce GL(n) on a larger machine

The full [MIT export](https://math.mit.edu/~drew/gln/exports/Results-solution.ndjson.zst)
is 12,186,304,173 compressed bytes; SHA-256
`257599ce1ff67123c6f83d8e811325f8a4a8e78fc0b979e37ea6f631adcb9594`.
Its 99.7 GB expanded stream need not be written to disk. The pinned
[lean4export-dag](https://github.com/LostInIntrospection/lean4export-dag/tree/002909aa74adc3db4c7ef456e6c66fb1af228ebe)
extractor reports roughly 14.45 GB of intermediate DAG data plus Stage 2
Parquet, several GB peak RAM per worker, and tens of minutes processing.
Allow ample disk (at least 60 GB as a planning estimate, not a measured
requirement) and RAM (32 GB recommended). The actual full-scale pipeline
has not been benchmarked here. An existing complete Stage 2 Parquet export
with its extraction report avoids repeating the expensive upstream work.

Install the external extractor from its exact pinned revision in its own
environment; consult its README. Run its Stage 1 and 2 only, with fresh paths,
the full export hash, and no truncation:

```sh
lean4export-dag --zst-path /data/Results-solution.ndjson.zst \
  --dag-dir /data/gln-dag --parquet-dir /data/gln-parquet \
  --db-path /data/gln-unused.duckdb --report-path /data/gln-extractor.json \
  --expected-sha256 c3072ccce91fe4e6e9cd4019a5508ec39d721cca6058f24f0f20f2fb586dc5c7 \
  --skip-duckdb --workers 2
```

With a fresh separate allQED environment:

```sh
python -m pip install -r requirements-proof.txt
python tools/proof_membership.py sources/gln/statements-v5.json output/gln-proof-membership.json \
  --parquet /data/gln-parquet --extractor-report /data/gln-extractor.json \
  --workdir /data/gln-sort-tmp
python tools/render_proof_membership.py output/gln-proof-membership.json output/gln-proof-005
```

The adapter uses integer CSR adjacency, sorted in a disk-spilling DuckDB
query, so Python never needs hundreds of millions of string tuples in RAM.
It rejects missing endpoints, duplicate declarations, incomplete reports,
unexpected roles and row-count mismatches, and records the Parquet hashes.
It trusts the upstream report-to-file association; it does not independently
re-extract expression references or prove the raw export correct.

Calibration commands:

```sh
python tools/proof_membership.py studies/005-proof-overlap/calibration-roots.json output/calibration-membership.json \
  --calibration-graph studies/003-declaration-calibration/graph.json
python tools/render_proof_membership.py output/calibration-membership.json output/proof-calibration
python -m unittest discover -s tests -v
```
