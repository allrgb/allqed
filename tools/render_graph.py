"""Render a module-import cone as a deterministic, exact-allRGB radial graph."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from verify import verify

SIDE = 4096
PIXELS = SIDE * SIDE
SECTORS = 12
ALGORITHM = "riemann-import-radial-v1"


def layout(graph, side=SIDE):
    """Shortest-path radius; angle within a namespace sector shared by all rings."""
    nodes = graph["nodes"]
    by_group = defaultdict(list)
    for n in nodes:
        if n["module"] != graph["root"]:
            by_group[n["module"].split(".")[2]].append(n)
    total = sum(len(v) for v in by_group.values())
    if not total:
        raise ValueError("Graph must have non-root nodes")
    max_dist = max(n["root_distance"] for n in nodes)
    center = (side - 1) / 2
    pos = {graph["root"]: (center, center)}
    start = -math.pi / 2
    for group in sorted(by_group):
        group_nodes = by_group[group]
        span = 2 * math.pi * len(group_nodes) / total
        rings = defaultdict(list)
        for node in group_nodes:
            rings[node["root_distance"]].append(node["module"])
        for d, names in sorted(rings.items()):
            radius = (side * .46) * d / max_dist
            for i, name in enumerate(sorted(names)):
                angle = start + span * (i + .5) / len(names)
                pos[name] = (center + radius * math.cos(angle), center + radius * math.sin(angle))
        start += span
    if len(pos) != len(nodes):
        raise ValueError("Layout omitted nodes")
    return pos


def geometry(graph):
    """Score field, not a finished RGB image: edges, nodes and distance halos."""
    pos = layout(graph)
    edge_image = Image.new("L", (SIDE, SIDE))
    edge_draw = ImageDraw.Draw(edge_image)
    for src, dst in graph["edges"]:
        edge_draw.line((pos[src], pos[dst]), fill=255, width=5)
    node_image = Image.new("L", (SIDE, SIDE))
    node_draw = ImageDraw.Draw(node_image)
    callers = Counter(dst for _, dst in graph["edges"])
    for name in sorted(pos):
        x, y = pos[name]
        r = 6 + int(math.sqrt(callers[name]) * 2.5)
        if name == graph["root"]:
            r = 20
        node_draw.ellipse((x-r, y-r, x+r, y+r), fill=255)
    y, x = np.ogrid[:SIDE, :SIDE]
    center = (SIDE - 1) / 2
    # More luminous near center; distance and edge halos define the contrast.
    radial = np.sqrt((x-center)**2 + (y-center)**2)
    score = np.clip(10000 * (1 - radial / (SIDE * .71)), 0, 10000).astype(np.uint16)
    halo = np.asarray(edge_image.filter(ImageFilter.GaussianBlur(radius=10)), dtype=np.uint16)
    score += halo * 100
    score += (np.asarray(edge_image, dtype=np.uint16) > 0).astype(np.uint16) * 25000
    # Highest ranks belong to actual nodes, not background or edge halos.
    node_mask = np.asarray(node_image) > 0
    score[node_mask] = 65535
    theta = (np.arctan2(y-center, x-center) + math.pi) / (2 * math.pi)
    sectors = np.minimum((SECTORS * theta).astype(np.uint8), SECTORS - 1)
    return score, sectors, pos


def hue_keys(rgb):
    """Integer HSV hue approximation, 6 x 1024 bins, neutral colors at zero."""
    r, g, b = [v.astype(np.int32) for v in rgb.T]
    high = np.maximum(np.maximum(r, g), b)
    low = np.minimum(np.minimum(r, g), b)
    delta = np.maximum(high - low, 1)
    key = np.where(high == r, ((g-b)*1024)//delta,
                   np.where(high == g, 2048 + ((b-r)*1024)//delta,
                            4096 + ((r-g)*1024)//delta))
    return (key % 6144).astype(np.uint16)


def colorize(score, sectors):
    """Rank-match each angular sector to a disjoint hue interval of the RGB cube."""
    if score.shape != (SIDE, SIDE) or sectors.shape != score.shape:
        raise ValueError("Invalid score field dimensions")
    codes = np.arange(PIXELS, dtype=np.uint32)
    palette = np.stack((codes >> 16, (codes >> 8) & 255, codes & 255), axis=1).astype(np.uint8)
    del codes
    hue = hue_keys(palette)
    hue_order = np.argsort(hue, kind="stable")
    del hue
    palette = palette[hue_order]
    del hue_order
    result = np.empty((PIXELS, 3), dtype=np.uint8)
    flat_score = score.ravel()
    sector_values = sectors.ravel()
    offset = 0
    for sector in range(SECTORS):
        pixel_indices = np.flatnonzero(sector_values == sector)
        n = len(pixel_indices)
        colors = palette[offset:offset+n]
        luma = (54 * colors[:, 0].astype(np.uint16)
                + 183 * colors[:, 1].astype(np.uint16)
                + 19 * colors[:, 2].astype(np.uint16))
        color_order = np.argsort(luma, kind="stable")
        pixel_order = np.argsort(flat_score[pixel_indices], kind="stable")
        result[pixel_indices[pixel_order]] = colors[color_order]
        offset += n
    if offset != PIXELS:
        raise ValueError("Sector partition incomplete")
    return result.reshape(SIDE, SIDE, 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("graph", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    graph_bytes = args.graph.read_bytes()
    graph = json.loads(graph_bytes)
    manifest = args.output.with_suffix(".json")
    if args.output.exists() or manifest.exists() or args.output.suffix.lower() != ".png":
        parser.error("Choose a fresh PNG filename")
    score, sectors, pos = geometry(graph)
    pixels = colorize(score, sectors)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    Image.fromarray(pixels, "RGB").save(args.output, compress_level=6)
    report = {
        "algorithm": ALGORITHM,
        "graph_sha256": hashlib.sha256(graph_bytes).hexdigest(),
        "stats": graph["stats"], "checks": graph["checks"],
        "provenance": graph["provenance"],
        "dimensions": [SIDE, SIDE],
        "layout": "radius = shortest import distance from root; angle = namespace sector and lexicographic position",
        "color": "unique RGB cube, angular hue partition, score/luminance rank matching",
        "scope": "internal module-import edges only; external Mathlib imports counted but not drawn",
        "verification": verify(args.output),
        "png_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
    }
    manifest.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
