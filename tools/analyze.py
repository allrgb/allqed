"""Describe source lines using explicitly lexical, not mathematical, features."""
import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

CATEGORIES = ("blank", "comment-prefix", "environment-prefix", "declaration-prefix",
              "proof-prefix", "other")
ENVIRONMENT = {b"import", b"open", b"namespace", b"section", b"end", b"variable",
               b"set_option", b"attribute", b"new_file", b"universe"}
DECLARATION = {b"theorem", b"lemma", b"def", b"abbrev", b"structure", b"class",
               b"instance", b"inductive", b"axiom", b"opaque"}
MODIFIERS = {b"private", b"protected", b"noncomputable", b"local", b"scoped",
             b"unsafe", b"partial"}
PROOF = {b"by", b"exact", b"apply", b"have", b"let", b"intro", b"simp", b"rw",
         b"refine", b"constructor", b"rfl", b"show", b"obtain", b"rcases", b"cases",
         b"induction", b"calc", b"fun", b"match", b"sorry"}


def category(line):
    stripped = line.strip()
    if not stripped:
        return CATEGORIES[0]
    if stripped.startswith((b"--", b"/-", b"-/")):
        return CATEGORIES[1]
    words = stripped.split()
    while words and words[0] in MODIFIERS:
        words = words[1:]
    word = words[0] if words else b""
    if word in ENVIRONMENT:
        return CATEGORIES[2]
    if word in DECLARATION:
        return CATEGORIES[3]
    if word in PROOF or stripped.startswith(("·".encode("utf-8"), b"|")):
        return CATEGORIES[4]
    return CATEGORIES[5]


def inspect(data):
    lines = data.splitlines(keepends=True)
    categories = Counter()
    category_bytes = Counter()
    for line in lines:
        label = category(line)
        categories[label] += 1
        category_bytes[label] += len(line)
    return {
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "lines": len(lines),
        "line_categories": {name: {"lines": categories[name], "bytes": category_bytes[name]}
                            for name in CATEGORIES},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(json.dumps(inspect(args.source.read_bytes()), indent=2))


if __name__ == "__main__":
    main()
