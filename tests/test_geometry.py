"""Fast, dataset-independent geometry checks."""

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "recon"))
from circles import decode_cct, detect, warp
from solve import triang, SHIFT


class GeometryTests(unittest.TestCase):
    def test_rotation(self):
        for k in range(1, 50, 2):
            code = f"{k:010b}"
            for offset in range(10):
                self.assertEqual(decode_cct(code[offset:] + code[:offset]), k)
        for bad in ("01", "abcdefghij", "101010101010"):
            with self.assertRaises(ValueError):
                decode_cct(bad)

    def test_blank(self):
        P = np.array([[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 0, 1]], float)
        self.assertEqual(detect(np.full((120, 160), 255, np.uint8), P), [])

    def test_homography(self):
        H = np.array([[120, 5, 70], [15, 60, 13], [0.05, 0.3, 1.0]])
        pts = np.array([[0.12, 0.5], [0.61, 0.05], [1.04, 0.95]])
        np.testing.assert_allclose(
            warp(np.linalg.inv(H), warp(H, pts)), pts, atol=1e-12
        )

    def test_no_fixed_z_in_triangulation(self):
        X = np.array([-0.4, 0.35, 0.23])
        track = []
        for x in (-1.0, 0.2, 0.7):
            P = np.array([[800, 0, 320, -800 * x], [0, 800, 200, 0], [0, 0, 1, 2]])
            p = P @ np.r_[X, 1]
            track.append((P, p[:2] / p[2]))
        xyz, e = triang(track)
        np.testing.assert_allclose(xyz, SHIFT + X, atol=1e-9)
        self.assertLess(max(e), 1e-8)
        with self.assertRaises(ValueError):
            triang(track[:1])
