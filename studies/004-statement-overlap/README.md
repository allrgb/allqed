# 004 — Eight statements, 256 memberships

This study uses a **kernel-derived statement layer** of the pinned GL(n) solution,
not source-text guesses and not full theorem proof bodies.

The published [clean-room v5 release](https://github.com/LostInIntrospection/lean4export-dag/releases/tag/gln-2e2c0bfdd88e-stmt-v5)
from LostInIntrospection was extracted from Andrew V. Sutherland's
[MIT solution export](https://math.mit.edu/~drew/gln/). It covers all 29 headline
theorems, because its roots are the 3,858 comparator targets. The release
describes traversal through project/challenge declarations and immediate
Mathlib/Lean-core boundary references. Theorems contribute type references
only; definitions and inductive structures contribute statement-defining
references. The release's depth bound and scope classification are upstream
choices, not independently established by this study.

The pinned source and checksums are in
[sources/gln/statements-v5.json](../../sources/gln/statements-v5.json).
GL(n) itself is Apache-2.0; the extraction code is MIT. The original CSVs are
not redistributed here. The derived counts and shared declaration names are
attributed to that release.

## Eight selected headline results

The bit order is intentional, chosen to explore a mix of mathematical topics
with potentially overlapping statement definitions. These are headline
bundles, not eight independently named classical conjectures.

| Bit | Headline | Project cone | Immediate library boundary |
|---:|---|---:|---:|
| 0 | Results.words | 2,916 | 1,958 |
| 1 | Results.ramanujan_selberg | 818 | 1,130 |
| 2 | Results.grandRiemann | 1,604 | 1,456 |
| 3 | Results.weight_monodromy_theorem | 1,939 | 1,626 |
| 4 | Results.hasse_weil_smooth_proper | 2,598 | 2,031 |
| 5 | Results.section_conjecture_theorem | 1,827 | 1,814 |
| 6 | Results.p_curvature_theorem | 92 | 424 |
| 7 | Results.shtukas_definition | 1,783 | 1,198 |

Of 13,861 declarations in the published snapshot, 10,750 are reached by
at least one of these eight (7,545 project/challenge and 3,205 immediate
library boundary). 4,761 are reached by multiple selected roots; 176 by all
eight. The 3,111 others belong to mask zero. The report includes all 256
buckets, the pairwise overlap matrix, all 29 count comparisons with the
published metrics, and exact names of the declarations shared by all eight.
The 434,232 role-labelled reference rows represent 373,269 distinct ordered
pairs.

## Exact-color image

A 16 × 16 grid of 256 × 256 tiles. For tile coordinate (x,y), the red channel
is the membership mask:

```
gray(i) = i XOR (i >> 1)
R = gray(x) OR (gray(y) << 4)
```

Horizontally or vertically neighboring tiles differ by exactly one membership
bit. Every tile contains every pair of green/blue values once. Therefore
the entire 4096 × 4096 image contains every RGB color once.

Each declaration occupies exactly 16 pixels of glyph area:

- bright central disk: project/challenge declarations;
- dark surrounding annulus: immediate Mathlib/Lean-core boundary declarations;
- mask zero dark disk: snapshot declarations not reached by the eight targets;
- no disk: no declarations of that membership class.

The circular ordering uses squared pixel distance from the tile center with
stable row-major tie-breaking. The brightest palette ranks (weighted G/B
luminance) go to the central disk, the darkest to the annulus. The remaining
palette fills the background in diagonal rank order. The background gradient
does not encode counts. Boundaries of each discrete disk are pixelated by
design; area, rather than diameter, is proportional to the count.

## Verification and reproduction

```sh
python -m pip install -r requirements.txt
python tools/statement_membership.py sources/gln/statements-v5.json sources/gln/cache/statement-v5 output/statement-membership.json
python -m unittest discover -s tests -v
python tools/render_membership.py studies/004-statement-overlap/membership.json output/statement-overlap-004.png
python tools/verify.py output/statement-overlap-004.png
```

The importer verifies the release files' exact SHA-256 digests, row counts,
canonical scope labels, unique edge rows, endpoint existence and the absence
of theorem-body edges. The traversal reproduces all 29 published reference
count pairs; a separate monotone bit-propagation fixed point produces the same
eight-root memberships. This cross-check verifies our traversal of a shared
input, not the upstream extractor's correctness. See
[manifest.json](manifest.json) for the pixel checksum. The committed summary
allows offline rendering without downloading the source CSVs.

These counts describe shared **statement definitions and immediate boundary
references**, not shared proofs, mathematical equivalence or validity.
A full proof-dependency atlas still requires the actual value-layer
declaration graph or a compact raw export, and a suitably scalable reader.
