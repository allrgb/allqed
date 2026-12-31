"""One red-channel value per eight-bit membership class; exact area glyphs."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from PIL import Image
from verify import verify

TILE=256
SIDE=4096
UNIT=16


def gray(i):
    return i ^ (i >> 1)


def tile_positions():
    return [(gray(x) | (gray(y)<<4), x, y) for y in range(16) for x in range(16)]


def ordering():
    y,x=np.indices((TILE,TILE),dtype=np.int32)
    # Integer squared distance to the half-pixel center, deterministic ties.
    radial=(2*x-(TILE-1))**2+(2*y-(TILE-1))**2
    circle=np.argsort(radial.ravel(),kind="stable")
    diagonal=np.argsort((x+y).ravel(),kind="stable")
    g,b=np.indices((256,256),dtype=np.uint16)
    luma=183*g+19*b
    colors=np.stack((g,b),axis=-1).reshape(-1,2).astype(np.uint8)
    return circle,diagonal,colors[np.argsort(luma.ravel(),kind="stable")]


def tile(mask, counts, order):
    circle,diagonal,palette=order
    n_project,n_boundary,n_unreached=(counts[k]*UNIT for k in ("project","boundary","unreached"))
    total=n_project+n_boundary+n_unreached
    if min(n_project,n_boundary,n_unreached)<0 or total>len(circle):
        raise ValueError("Invalid area or glyph exceeds tile")
    if n_unreached and (mask!=0 or n_project or n_boundary):
        raise ValueError("Unreached declarations belong only to mask zero")
    if mask==0 and (n_project or n_boundary):
        raise ValueError("Mask zero cannot contain reached declarations")
    gb=np.empty((TILE*TILE,2),dtype=np.uint8)
    # Bright inner disk = project; dark outer annulus = library boundary.
    # Mask zero: dark disk = not reached by any selected root.
    if n_project:
        gb[circle[:n_project]]=palette[-n_project:][::-1]
    low=n_boundary+n_unreached
    if low:
        gb[circle[n_project:total]]=palette[:low]
    keep=np.ones(TILE*TILE,dtype=bool)
    keep[circle[:total]]=False
    remain=diagonal[keep[diagonal]]
    gb[remain]=palette[low:len(palette)-n_project]
    rgb=np.empty((TILE*TILE,3),dtype=np.uint8)
    rgb[:,0]=mask
    rgb[:,1:]=gb
    return rgb.reshape(TILE,TILE,3)


def render(report):
    bins=report["bins"]
    if [v["mask"] for v in bins]!=list(range(256)):
        raise ValueError("Expected 256 ordered masks")
    if sum(sum(b[k] for k in ("project","boundary","unreached")) for b in bins)!=report["stats"]["declarations"]:
        raise ValueError("Membership partition mismatch")
    pixels=np.empty((SIDE,SIDE,3),dtype=np.uint8)
    order=ordering()
    for mask,x,y in tile_positions():
        pixels[y*TILE:(y+1)*TILE,x*TILE:(x+1)*TILE]=tile(mask,bins[mask],order)
    return pixels


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("membership",type=Path)
    parser.add_argument("output",type=Path)
    args=parser.parse_args()
    raw=args.membership.read_bytes()
    report=json.loads(raw)
    manifest=args.output.with_suffix(".json")
    if args.output.exists() or manifest.exists() or args.output.suffix.lower()!=".png":
        parser.error("Choose a fresh PNG filename")
    pixels=render(report)
    args.output.parent.mkdir(exist_ok=True,parents=True)
    Image.fromarray(pixels,"RGB").save(args.output)
    result={"algorithm":"statement-membership-gray-grid-v1","membership_sha256":hashlib.sha256(raw).hexdigest(),
            "upstream_commit":report["source"]["upstream_commit"],"stats":report["stats"],
            "checks":report["checked"],"dimensions":[SIDE,SIDE],"pixels_per_declaration":UNIT,
            "verification":verify(args.output),"png_sha256":hashlib.sha256(args.output.read_bytes()).hexdigest()}
    manifest.write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
