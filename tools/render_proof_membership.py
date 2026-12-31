"""Render matched allRGB membership grids with a shared linear area scale."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image
from render_membership import SIDE,TILE,ordering,tile_positions
from verify import verify


def render_pair(report):
    full, stmt = (report[k]["counts"] for k in ("full","statement"))
    if any(len(counts)!=256 or sum(counts)!=report["universe"] or
           any(type(n)!=int or n<0 for n in counts) for counts in (full,stmt)):
        raise ValueError("Invalid membership counts")
    if full[0]!=0 or report["universe"]<=0:
        raise ValueError("Full-cone union must be nonempty and have no zero mask")
    maximum=max(max(full),max(stmt))
    # Rational scale, rounded half-up, same across both images.
    num,den=min(16*maximum,TILE*TILE),maximum
    circle,diagonal,palette=ordering()
    images=[]
    for counts in (full,stmt):
        image=np.empty((SIDE,SIDE,3),dtype=np.uint8)
        for mask,x,y in tile_positions():
            area=(2*counts[mask]*num+den)//(2*den)
            gb=np.empty((TILE*TILE,2),dtype=np.uint8)
            lo,hi=(area,0) if mask==0 else (0,area)
            if lo: gb[circle[:lo]]=palette[:lo]
            if hi: gb[circle[:hi]]=palette[-hi:][::-1]
            keep=np.ones(TILE*TILE,dtype=bool)
            keep[circle[:area]]=False
            gb[diagonal[keep[diagonal]]]=palette[lo:len(palette)-hi]
            view=image[y*TILE:(y+1)*TILE,x*TILE:(x+1)*TILE]
            view[:,:,0]=mask
            view[:,:,1:]=gb.reshape(TILE,TILE,2)
        images.append(image)
    return images, {"numerator":num,"denominator":den}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("report",type=Path)
    p.add_argument("prefix",type=Path)
    a=p.parse_args()
    report=json.loads(a.report.read_bytes())
    files=[Path(str(a.prefix)+s) for s in ("-full.png","-statement.png",".json")]
    if any(f.exists() for f in files): p.error("Choose a fresh prefix")
    images,scale=render_pair(report)
    a.prefix.parent.mkdir(parents=True,exist_ok=True)
    result={"algorithm":"proof-membership-gray-grid-v1","source":report["source"],
            "report_sha256":hashlib.sha256(a.report.read_bytes()).hexdigest(),
            "pixels_per_declaration":scale,"images":{}}
    for path,pixels in zip(files,images):
        Image.fromarray(pixels,"RGB").save(path)
        result["images"][path.name]={"verification":verify(path),
                "png_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}
    files[-1].write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
