# allQED

Mathematical proofs expressed through every 24-bit RGB color exactly once.

allQED is an experimental allRGB project for visualizing formal mathematics, beginning with the anonymous GL(n) library at [constantterm/gln](https://github.com/constantterm/gln).

Each full-scale artwork is a 4096 × 4096 RGB image containing exactly 16,777,216 different colors. Source versions, mapping algorithms and verification results must be reproducible. A source-inspired artifact is not a mathematical proof or evidence that a conjecture has been resolved.

## Studies

[001 — Challenge source](studies/001-challenge-source/README.md) maps the 37,779 lines of the pinned GL(n) challenge file to a Hilbert curve using byte-weighted allocations and a bijective Morton-order RGB palette. Its output is a source atlas, not a proof-dependency atlas.

[002 — Riemann import cone](studies/002-riemann-imports/README.md) maps 649 source modules and 1,195 internal import edges using a radial, hue-partitioned allRGB composition. Its module set and graph statistics are cross-checked against the independent audit. It is not a kernel-level proof graph.

[003 — Declaration calibration](studies/003-declaration-calibration/README.md) extracts real expression references from Lean core and maps a 209-declaration cone of `Nat.mod_lt` as a role-colored adjacency matrix. This is a calibration step, not a GL(n) proof export.

[004 — Eight statements, 256 memberships](studies/004-statement-overlap/README.md) uses a compact kernel-derived GL(n) statement reference snapshot to encode eight selected headline cones in the red channel, with exact count glyphs for each membership class. It does not contain theorem proof-body dependencies.

[005 — Statement and full dependency comparison (calibration)](studies/005-proof-overlap/README.md) implements a matched all-level statement/full dependency membership pair. The small real Lean calibration is complete; the GL(n) proof-body dataset is still needed.

## Reproduce

Python 3.12 is recommended; the initial run used Python 3.12.16. Use your preferred virtual environment.

```sh
python -m pip install -r requirements-proof.txt
python -m unittest discover -s tests -v
python tools/extract.py sources/gln/source.json sources/gln/cache/Challenge.lean
python tools/analyze.py sources/gln/cache/Challenge.lean
python tools/render.py sources/gln/cache/Challenge.lean output/challenge.png
python tools/verify.py output/challenge.png --manifest output/challenge.json
```

If network access is unavailable, supply an independently obtained copy of the exact source to `extract.py` using `--local /path/to/Challenge.lean`. The source must match the pinned SHA-256, byte count and line count.

The original upstream file is not vendored; downloaded sources and generated renders are ignored by Git. The source repository is Apache-2.0 licensed; see its license. A license for this project's own code and artwork has not yet been selected.

## Next steps

See [TODO.md](TODO.md) and [docs/methodology.md](docs/methodology.md).
