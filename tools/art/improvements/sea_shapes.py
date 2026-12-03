"""Shapes the map resource (bonus) models share: convex solids from point clouds, and the surfacing and diving whales.

They lived with the procedural water improvements, which are now modelled in Blender (tools/art/improvements_blender/water.py).
"""
from scipy.spatial import ConvexHull

from .kit import *  # noqa: F401,F403
from .kit import Part

WHALE = srgb(0x464B52)
WHALE_LIGHT = srgb(0x5E646C)


def solid(part, points, colour, top=None, at=(0, 0, 0), yaw=0.0, top_cut=0.8):
    """A convex solid around any point cloud; faces facing up more than top_cut take the top colour."""
    pts = np.array(place(points, at, yaw))
    hull = ConvexHull(pts)
    centre = pts.mean(axis=0)
    for (i, j, k), eq in zip(hull.simplices, hull.equations):
        colour_ = top if top is not None and eq[1] > top_cut else colour
        part.tri(pts[i], pts[j], pts[k], colour_, centre)


def whale_back(name, rng):
    """A surfacing whale, head at +X: a low dark back breaking the surface over a long body that shows faintly
    under the water, a small dorsal fin, flippers and a spout."""
    p = Part(name)
    pts = []
    for x, top, bottom, rz in ((-0.1, -0.022, -0.032, 0.008), (-0.06, -0.004, -0.04, 0.02),
                               (-0.01, 0.008, -0.046, 0.032), (0.04, 0.012, -0.044, 0.034),
                               (0.085, 0.004, -0.036, 0.026), (0.11, -0.012, -0.03, 0.014)):
        mid, half = (top + bottom) / 2, (top - bottom) / 2
        for i in range(8):
            a = i * math.tau / 8
            pts.append((x, mid + half * math.sin(a), rz * math.cos(a)))
    solid(p, pts, WHALE, WHALE_LIGHT, top_cut=0.95)
    solid(p, [(-0.045, 0.0, -0.005), (-0.045, 0.0, 0.005), (-0.015, 0.006, -0.007), (-0.015, 0.006, 0.007),
              (-0.04, 0.026, 0.0)], WHALE)  # dorsal fin
    for sz in (-1, 1):  # flippers, just under the surface
        solid(p, [(0.05, -0.02, sz * 0.026), (0.07, -0.02, sz * 0.026), (0.04, -0.03, sz * 0.07),
                  (0.05, -0.024, sz * 0.026), (0.065, -0.024, sz * 0.026)], WHALE_LIGHT)
    # tail flukes trailing flat under the surface
    for sz in (-1, 1):
        solid(p, [(-0.095, -0.025, 0.0), (-0.1, -0.03, 0.0), (-0.135, -0.028, sz * 0.04), (-0.125, -0.026, sz * 0.045),
                  (-0.1, -0.026, sz * 0.012)], WHALE)
    # spout: a few pale droplets above the blowhole
    spray = srgb(0xDDEFF2)
    for dx, dy, dz, r in ((0.075, 0.035, 0.0, 0.008), (0.07, 0.058, 0.008, 0.009), (0.082, 0.056, -0.008, 0.009),
                          (0.076, 0.08, 0.0, 0.01), (0.065, 0.075, -0.01, 0.007), (0.088, 0.074, 0.01, 0.007)):
        cylinder(p, r, dy - r, dy + r, spray, at=(dx, 0, dz), n=5, phase=rng.random())
    return p


def whale_tail(name):
    """A second whale diving: its tail stock and broad two-lobed fluke raised out of the water."""
    p = Part(name)
    solid(p, [(-0.018, -0.05, -0.016), (0.018, -0.05, -0.016), (-0.018, -0.05, 0.016), (0.018, -0.05, 0.016),
              (-0.006, 0.075, -0.005), (0.006, 0.075, -0.005), (-0.006, 0.075, 0.005), (0.006, 0.075, 0.005)],
          WHALE)
    for sx in (-1, 1):
        lobe = [(0.0, 0.068, 0.0), (sx * 0.008, 0.086, 0.0), (sx * 0.07, 0.118, 0.0), (sx * 0.075, 0.106, 0.0),
                (sx * 0.04, 0.08, 0.0)]
        solid(p, lobe + [(x, y, 0.007) for x, y, _ in lobe], WHALE, WHALE_LIGHT, top_cut=0.95)
    # white water where the tail leaves the surface
    for i in range(5):
        a = i * math.tau / 5
        cylinder(p, 0.008, -0.004, 0.006, srgb(0xDDEFF2), at=(math.cos(a) * 0.024, 0, math.sin(a) * 0.024), n=5)
    return p
