import hashlib
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from analyze import category, inspect
from extract import verify
from render import allocate, hilbert, palette_starts, rgb_cube


class StudyTests(unittest.TestCase):
    def test_source(self):
        data = b"def example := 0\n\n"
        spec = {"bytes": len(data), "lines": 2, "sha256": hashlib.sha256(data).hexdigest()}
        verify(data, spec)
        with self.assertRaises(ValueError):
            verify(data.replace(b"0", b"1"), spec)
        self.assertEqual(inspect(data)["line_categories"]["declaration-prefix"]["lines"], 1)
        self.assertEqual(category(b"  private theorem T"), "declaration-prefix")

    def test_allocation_and_palette(self):
        lines = [b"a\n", b"", b"def a\n", b"b\n"]
        spatial = allocate(lines, 64)
        starts = palette_starts(lines, spatial)
        ranks = [int(starts[i]) + j for i in range(len(lines))
                 for j in range(int(spatial[i + 1] - spatial[i]))]
        self.assertEqual(sorted(ranks), list(range(64)))

    def test_hilbert_all_positions_and_adjacency(self):
        for side in (2, 4, 8, 32):
            x, y = hilbert(np.arange(side * side), side)
            self.assertEqual(len(set(zip(x.tolist(), y.tolist()))), side * side)
            self.assertEqual(int(max(x.max(), y.max())), side - 1)
            steps = np.abs(np.diff(x.astype(int))) + np.abs(np.diff(y.astype(int)))
            self.assertTrue(np.all(steps == 1))
        x, y = hilbert(np.arange(4), 2)
        self.assertEqual(list(zip(x, y)), [(0, 0), (0, 1), (1, 1), (1, 0)])

    def test_rgb_cube(self):
        self.assertEqual(rgb_cube(np.array([0, 1, 2, 4, 0xffffff])).tolist(),
                         [[0, 0, 0], [0, 0, 1], [0, 1, 0], [1, 0, 0], [255, 255, 255]])
        self.assertEqual(len(set(map(tuple, rgb_cube(np.arange(4096)).tolist()))), 4096)


if __name__ == "__main__":
    unittest.main()
