# 003 — Declaration calibration: Nat.mod_lt

**This is Lean core, not GL(n).** It is a calibration step toward actual GL(n)
kernel-level reference cones, using a public Lean `Init.Prelude` export
rather than inventing or inferring proof dependencies from source text.

The pinned input is the [susz test corpus](https://github.com/jasisz/susz/blob/6fe162396ac32cb9905705f435cb7e6982dc30c9/tests/corpus/README.md),
an export of Lean 4.34.1 (5045d0056413266e57c625dcd7c365b10e377c52) with
lean4export 3.1.0. The declarations originate from Lean 4, Apache-2.0.
See [source specification](../../sources/lean/prelude.json) for the hash.
The raw export is not vendored.

The full corpus has 2,106 declarations, 54,799 expression nodes and 11,728
distinct ordered declaration-reference pairs. The artwork selects the full
reachable cone of `Nat.mod_lt` (209 declarations, 1,251 pairs).
The same extraction supports other unambiguous exact declaration names.

## Mapping

Rows represent referring declarations; columns represent referenced
declarations. Both axes use export order restricted to the selected cone.
Every nonempty cell represents one ordered pair; the cell's role bit mask is
represented by the dominant channels in its assigned colors:

- Red: a definition/theorem/opaque value or a recursor rule expression.
- Blue: a declaration's type expression.
- Green: explicit inductive constructor/parent or recursor group/rule
  constructor associations.
- Additive combinations: more than one of those categories.

The graph JSON distinguishes `value` from `rec_rule`, though the artwork
combines them. Cells use unique light/dark accents from disjoint RGB cube
regions defined by the role bits. The colored background is an independent
bijective gradient (high eight bits of x and y mapped to R and G, respective
low four bits combined into B). Colors reserved for cells are exchanged with
old cell colors not otherwise reserved; this introduces some displaced
background pixels. Background hue does not encode reference roles; refer to
the matrix cell coordinates and graph for rigorous interpretation. The final
pixel set is verified independently.

References come from traversing expression children and collecting constant
names and projection type names. Type, value, recursor-rule and structural
roles are kept separate. Typed Lean name components preserve numeric/string
identity. Inductives and recursors include structural links, which can create
cycles (and self references); a DAG is not assumed. This is a graph of explicit
exported references, not a proof-minimal dependency graph. It does not account
for every implicit kernel primitive dependency, perform reduction, or validate
proofs. The reader rejects missing declarations and unsupported expression
forms, but is not a full export format validator or kernel checker.

## Reproduce

From the repository root:

```sh
python tools/declaration_graph.py sources/lean/prelude.json sources/lean/cache/init-prelude.ndjson.gz output/prelude-graph.json
python -m unittest discover -s tests -v
python tools/render_declarations.py studies/003-declaration-calibration/graph.json output/nat-mod-lt-003.png --target Nat.mod_lt
python tools/verify.py output/nat-mod-lt-003.png
```

The graph is checked in for offline rendering. Tests compare all typed
declaration names and all role-labelled pairs from the actual pinned export
against a second, bottom-up reference implementation when the source is cached.
The test skips explicitly if the source is absent. See [manifest.json](manifest.json)
for the reference image and graph checksums.

## Scaling to GL(n)

The small-export reader deliberately limits expression and record counts.
The full GL(n) archive needs a streaming, disk-backed reader, such as
[lean4export-dag](https://github.com/LostInIntrospection/lean4export-dag).
The published benchmark reports about 100 GB uncompressed; do not run the
small reader on that archive. Obtain the actual compact Riemann export (not
merely the module list or audit certificate), pin its bytes, cross-check the
edge extraction and record the precise edge roles. The matrix renderer also
has explicit dimension and palette capacity limits; aggregation or alternative
layouts are necessary for larger cones.
