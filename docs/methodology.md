# Methodology and scientific boundaries

## Sources

Every study records its upstream URL, exact Git commit, SHA-256, and relevant license. Source acquisition and validation are separate from rendering. Do not execute code from an untrusted source repository simply to visualize it.

The GL(n) challenge file is the statement specification used by the independent verification procedure documented by Andrew V. Sutherland: https://math.mit.edu/~drew/gln/

The file contains placeholder proofs as part of the comparator challenge. The actual implementations are in the solution library, not in this file. The first study is a lexical visualization of the statement specification. It must not be presented as a verified mathematical dependency graph or a proof of the named conjectures.

## Exact-color design

Let P = 4096² = 2²⁴ and B be the source size in bytes. Split the raw source into consecutive lines while preserving their terminators. For line i, let b_i be the total number of bytes through that line. Its pixel span is the half-open interval [floor(P b_(i-1)/B), floor(P b_i/B)) in Hilbert distance. All spans partition the integer range [0,P). The area approximates the relative line byte length with less than one pixel of absolute rounding error per line.

Reorder the spans (without changing lengths) by the lexical category of the line, followed by its stripped raw bytes and its original index. This partitions the same integer range a second time. Every pixel at offset k into a spatial line span receives the color at offset k into that line's new palette span.

The palette maps the 24 bits of its rank onto the 8 bits of each RGB channel by deinterleaving a Morton bit index. This is a bijection. The standard Hilbert mapping is also a bijection between distances and coordinates. Combined with the two partitions, the result must be an allRGB image.

The verifier separately decodes the final image and counts exact RGB codes in a 2²⁴-entry boolean array. As there are exactly 2²⁴ pixels, seeing every code proves each occurs once. The decoded RGB hash is the reproducibility fingerprint; compressed PNG hashes may depend on compression library versions.

## Interpretation

The classification examines only the leading tokens of individual lines, using a fixed set of prefixes. It is not a Lean parser: it does not resolve definitions, scopes, multiline comments, tactics or semantic meaning. The map is faithful to the source bytes and these declared heuristics only.

For a real dependency atlas, extract declaration references from the exported, elaborated proof expressions rather than guessing from textual identifiers. Define which kinds of references count, deduplicate nodes and edges, record the export checksum, and validate the construction on small known examples. Keep verification and mathematical fidelity as separate questions.

## Intermediate graph: source-module imports

Study 002 separates module-level reachability from declaration-level proof
dependencies. It uses a pinned static source index, constructs the induced
reachable import DAG, rejects cycles and compares its module paths and several
statistics with a separately published audit. The edges are source import
relationships, not expression references. See the [study](../studies/002-riemann-imports/README.md)
for the limitations, attribution and exact mapping.

The radial renderer uses two complete partitions: pixels by angular sector,
and the RGB cube by hue-sorted intervals of matching cardinality. Within each
sector, matching ranks of pixel scores and color luminances is bijective,
including ties (resolved by stable ordering). Thus the complete render uses
each RGB code once, independently of the shape or interpretation of the graph.
