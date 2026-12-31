# 002 — Riemann import cone

A radial image of the transitive source-module imports of
`GaussianModel.Foundations.RiemannHypothesisAndCodes`, at the pinned GL(n) revision.

- 649 internal modules, including the root.
- 1,195 distinct directed internal import edges.
- 32 external import edges, counted but not drawn.
- 13 maximum shortest-path steps from the root; 32 edges on the longest DAG path.

The root is at the center. Radius expresses shortest import distance from the
root; angular spans correspond to the number of modules in each namespace group,
with alphabetical module order within each ring. Edges connect importing and
imported modules; their direction is not indicated by arrowheads. Node size
increases with the number of internal importers, with the root highlighted.
Overlapping lines and nodes may be visually indistinguishable.

The RGB cube is sorted by integer HSV hue, then partitioned into twelve angular
sectors in proportion to their pixel counts. Each disjoint sector's colors are
ranked by integer luminance and matched to its geometry score (radial background,
edge halos, edges, nodes). Hue communicates angular position, not theorem type.
Every color occurs exactly once.

## What this graph does and does not show

The inputs are a static source index from
[gln-atlas](https://github.com/KokunoYumeto/gln-atlas) (CC0-1.0) and the
[independent audit](https://github.com/mathadoor-labs/gln-independent-audit)
(Apache-2.0). Their exact revisions and file hashes are in
[sources/gln/atlas.json](../../sources/gln/atlas.json).
The atlas uses a textual import extractor limited to the first 200 lines,
not Lean's parser. The reachable file set, maximum shortest-path distance,
longest path and external import counts agree with the separate audit report.
The root's five direct imports were also manually checked against the pinned
upstream source; the extraction script compares them to the recorded list.

This is a source-module import cone, **not** a per-theorem kernel dependency
cone, a minimal proof graph, or independent verification of the Riemann
hypothesis. The root module contains several results, and modules may import
material that a particular proof never uses. Cross-checking the index is not
equivalent to checking every edge against Lean.

## Reproduce

From the repository root, after installing requirements:

```sh
python tools/module_graph.py sources/gln/atlas.json sources/gln/cache output/riemann-imports.json
python tools/render_graph.py studies/002-riemann-imports/graph.json output/riemann-radial-002.png
python tools/verify.py output/riemann-radial-002.png
```

The first command downloads and validates three inputs, or reuses exact cached
copies. Its output should match the checked-in graph byte for byte. The second
command requires only the checked-in graph, not network access. The render and
manifest are written to fresh filenames. See [manifest.json](manifest.json)
for the reference hashes and verification. PNG compression may vary across
platforms; compare decoded pixel hashes for pixel reproducibility.
