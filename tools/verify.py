"""Independently verify exact allRGB coverage from decoded RGB pixels."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image

SIDE = 4096
PIXELS = 1 << 24


def verify(path, expected=None):
    with Image.open(path) as im:
        if im.mode != "RGB" or im.size != (SIDE, SIDE):
            raise ValueError(f"Expected 4096 x 4096 RGB; got {im.size} {im.mode}")
        raw = np.asarray(im, dtype=np.uint8).reshape(-1, 3)
    digest = hashlib.sha256(raw.tobytes()).hexdigest()
    seen = np.zeros(PIXELS, dtype=np.bool_)
    for start in range(0, PIXELS, 262144):
        rgb = raw[start:start + 262144].astype(np.uint32)
        code = (rgb[:, 0] << 16) | (rgb[:, 1] << 8) | rgb[:, 2]
        seen[code] = True
    unique = int(np.count_nonzero(seen))
    if unique != PIXELS:
        raise ValueError(f"Expected {PIXELS:,} colors; found {unique:,}")
    if expected and digest != expected:
        raise ValueError("Decoded RGB SHA-256 does not match manifest")
    return {"pixels": PIXELS, "unique_colors": unique, "decoded_rgb_sha256": digest}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image", type=Path)
    parser.add_argument("--manifest", type=Path)
    args = parser.parse_args()
    expected = None
    if args.manifest:
        expected = json.loads(args.manifest.read_text(encoding="utf-8"))["decoded_rgb_sha256"]
    print(json.dumps(verify(args.image, expected), indent=2))


if __name__ == "__main__":
    main()
