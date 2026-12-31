"""Paint source-line allocations along a Hilbert curve using a bijective RGB cube."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

from analyze import CATEGORIES, category, inspect

VERSION = "challenge-source-v1"
SIDE = 4096
PIXELS = SIDE * SIDE


def allocate(lines, pixels):
    """Integer spans by byte weight, using cumulative-floor apportionment."""
    total = sum(map(len, lines))
    if not total:
        raise ValueError("Empty source")
    ends = []
    offset = 0
    for line in lines:
        offset += len(line)
        ends.append(offset * pixels // total)
    return np.array([0, *ends], dtype=np.int64)


def palette_starts(lines, spatial):
    """Reorder equal-size spans by lexical category and stripped UTF-8 bytes."""
    order = sorted(range(len(lines)),
                   key=lambda i: (CATEGORIES.index(category(lines[i])), lines[i].strip(), i))
    starts = np.zeros(len(lines), dtype=np.int64)
    offset = 0
    for i in order:
        starts[i] = offset
        offset += int(spatial[i + 1] - spatial[i])
    assert offset == spatial[-1]
    return starts


def hilbert(distance, side):
    """Standard Hilbert d-to-(x,y) mapping; vectorized over uint32 distances."""
    t = np.asarray(distance, dtype=np.uint32).copy()
    x = np.zeros_like(t)
    y = np.zeros_like(t)
    s = 1
    while s < side:
        rx = (t >> 1) & 1
        ry = (t ^ rx) & 1
        rotate = ry == 0
        reflect = rotate & (rx == 1)
        x = np.where(reflect, s - 1 - x, x)
        y = np.where(reflect, s - 1 - y, y)
        x, y = np.where(rotate, y, x), np.where(rotate, x, y)
        x += s * rx
        y += s * ry
        t >>= 2
        s <<= 1
    return x, y


def rgb_cube(rank):
    """Deinterleave a 24-bit Morton index into R, G, B; exact permutation."""
    rank = np.asarray(rank, dtype=np.uint32)
    rgb = np.zeros((rank.size, 3), dtype=np.uint8)
    for channel in range(3):
        for bit in range(8):
            rgb[:, channel] |= (((rank >> (3 * bit + 2 - channel)) & 1) << bit).astype(np.uint8)
    return rgb


def paint(data, chunk=262144):
    if chunk < 1:
        raise ValueError("Chunk must be positive")
    lines = data.splitlines(keepends=True)
    spatial = allocate(lines, PIXELS)
    colors = palette_starts(lines, spatial)
    image = np.empty((SIDE, SIDE, 3), dtype=np.uint8)
    for first in range(0, PIXELS, chunk):
        d = np.arange(first, min(first + chunk, PIXELS), dtype=np.uint32)
        line = np.searchsorted(spatial[1:], d, side="right")
        rank = colors[line] + d.astype(np.int64) - spatial[line]
        x, y = hilbert(d, SIDE)
        image[y, x] = rgb_cube(rank)
    return image, spatial, colors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path, help="Output PNG")
    parser.add_argument("--chunk", type=int, default=262144)
    args = parser.parse_args()
    if args.output.suffix.lower() != ".png":
        parser.error("Output must be PNG")
    manifest = args.output.with_suffix(".json")
    if args.output.exists() or manifest.exists():
        parser.error("Output already exists; choose a fresh filename")
    data = args.source.read_bytes()
    image, spatial, colors = paint(data, args.chunk)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(image, "RGB").save(args.output, compress_level=6)
    report = {
        "algorithm": VERSION, "source": inspect(data),
        "dimensions": [SIDE, SIDE], "pixels": PIXELS,
        "decoded_rgb_sha256": hashlib.sha256(image.tobytes()).hexdigest(),
        "png_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
        "allocated_lines": int(np.count_nonzero(np.diff(spatial))),
        "spatial_intervals": "source order, cumulative byte weights, Hilbert distance",
        "palette_intervals": "lexical category, stripped line bytes, original line index; Morton RGB",
    }
    manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
