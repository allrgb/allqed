"""Fetch or import a pinned source, verifying bytes before storing it."""
import argparse
import hashlib
import json
from pathlib import Path
from urllib.request import urlopen


def verify(data, spec):
    if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError("Source does not match pinned size and SHA-256")
    if len(data.splitlines(keepends=True)) != spec["lines"]:
        raise ValueError("Source does not match pinned line count")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("spec", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--local", type=Path, help="Import an already downloaded file")
    args = parser.parse_args()
    spec = json.loads(args.spec.read_text(encoding="utf-8"))
    if args.local:
        data = args.local.read_bytes()
    else:
        with urlopen(spec["url"], timeout=60) as response:
            data = response.read(spec["bytes"] + 1)
    verify(data, spec)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if args.output.exists() and args.output.read_bytes() != data:
        raise ValueError("Refusing to overwrite a different source")
    args.output.write_bytes(data)
    print(f"Verified {len(data):,} bytes: {spec['sha256']}")


if __name__ == "__main__":
    main()
