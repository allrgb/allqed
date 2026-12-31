"""Render a declaration-reference matrix with a bijective 24-bit RGB palette."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from verify import verify

SIDE = 4096
BITS = {"type": 4, "value": 1, "rec_rule": 1, "structural": 2}


def focus(graph, target):
    """Include the full reachable explicit/structural cone, in export order."""
    matches = [i for i,n in enumerate(graph["nodes"]) if
               ".".join(str(part[1]) for part in n["name"]) == target]
    if len(matches) != 1:
        raise ValueError("Target name missing or ambiguous")
    adj = defaultdict(set)
    for src,dst,_ in graph["edges"]:
        adj[src].add(dst)
    seen, todo = {matches[0]}, [matches[0]]
    while todo:
        for dst in adj[todo.pop()] - seen:
            seen.add(dst)
            todo.append(dst)
    order = sorted(seen)
    index = {n:i for i,n in enumerate(order)}
    return {"nodes":[graph["nodes"][i] for i in order],
            "edges":[[index[s],index[d],r] for s,d,r in graph["edges"] if s in seen],
            "target":target}

def role_mask(graph, side=SIDE):
    n = len(graph["nodes"])
    if not 0 < n <= side:
        raise ValueError("This unaggregated matrix needs 1..4096 declarations")
    bounds = np.arange(n+1, dtype=np.int64)*side//n
    mask = np.zeros((side, side), dtype=np.uint8)
    for src, dst, roles in graph["edges"]:
        if not (0 <= src < n and 0 <= dst < n) or not roles:
            raise ValueError("Invalid edge")
        bits = 0
        for role in roles:
            bits |= BITS[role]
        mask[bounds[src]:bounds[src+1], bounds[dst]:bounds[dst+1]] |= bits
    return mask


def assign_codes(mask):
    """Reserve distinct role colors; swap displaced colors into the background."""
    if mask.shape != (SIDE, SIDE):
        raise ValueError("Invalid mask dimensions")
    y,x = np.ogrid[:SIDE, :SIDE]
    # The unmodified base is a bijection: 8 high bits of x/y plus 8 low bits.
    base = (((x >> 4) << 16) | ((y >> 4) << 8) | ((x & 15) << 4) | (y & 15)).astype(np.uint32)
    base = base.ravel()
    mask = mask.ravel()
    codes = base.copy()
    used = np.zeros(SIDE*SIDE, dtype=bool)
    # RGB roles: red=value/rule, green=structural, blue=type.
    # Split each disjoint cube corner into dark and bright accents.
    for role in range(1,8):
        positions = np.flatnonzero(mask == role)
        if not len(positions):
            continue
        for bright, group in [(False, positions[::2]), (True, positions[1::2])]:
            lo = np.arange(0, 64, dtype=np.uint32)
            hi = np.arange(64 if not bright else 192, 128 if not bright else 256, dtype=np.uint32)
            channels = [hi if role & bit else lo for bit in (1,2,4)]
            r,g,b = np.ix_(*channels)
            pool = ((r << 16) | (g << 8) | b).ravel()
            if len(group) > len(pool):
                raise ValueError("Role pixel capacity exceeded; use an aggregated renderer")
            # Spread samples across the entire reserved cube, not a narrow strip.
            selected = pool[np.arange(len(group),dtype=np.int64)*len(pool)//max(len(group),1)]
            if used[selected].any():
                raise ValueError("Palette reservation overlap")
            codes[group] = selected
            used[selected] = True
    # Keep untouched background pixels exactly as in the original bijection.
    # If a reserved color was in a background pixel, replace it with a displaced
    # edge pixel's old color which was not reserved. These sets have equal size.
    background = np.flatnonzero((mask == 0) & used[base])
    displaced = base[(mask != 0) & ~used[base]]
    if len(background) != len(displaced):
        raise ValueError("Palette partition mismatch")
    codes[background] = np.sort(displaced)
    rgb = np.stack((codes>>16, (codes>>8)&255, codes&255),axis=1).astype(np.uint8)
    return rgb.reshape((SIDE,SIDE,3))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("graph", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--target", help="Render a transitive declaration cone")
    a = p.parse_args()
    raw = a.graph.read_bytes()
    graph = json.loads(raw)
    manifest = a.output.with_suffix(".json")
    if a.output.exists() or manifest.exists() or a.output.suffix.lower() != ".png":
        p.error("Choose a fresh PNG filename")
    selected = focus(graph, a.target) if a.target else graph
    mask = role_mask(selected)
    rgb = assign_codes(mask)
    a.output.parent.mkdir(exist_ok=True, parents=True)
    Image.fromarray(rgb,"RGB").save(a.output)
    result = {"algorithm":"declaration-matrix-v1", "graph_sha256":hashlib.sha256(raw).hexdigest(),
              "stats":graph["stats"], "source":graph["source"], "dimensions":[SIDE,SIDE],
              "target":a.target, "rendered_nodes":len(selected["nodes"]), "rendered_edges":len(selected["edges"]),
              "role_pixels":{str(i):int(n) for i,n in enumerate(np.bincount(mask.ravel(),minlength=8))},
              "verification":verify(a.output), "png_sha256":hashlib.sha256(a.output.read_bytes()).hexdigest()}
    manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__ == "__main__":
    main()
