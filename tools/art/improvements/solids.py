"""A shape the map resource (bonus) models share: a convex solid from a point cloud."""
from scipy.spatial import ConvexHull

from .kit import *  # noqa: F401,F403
from .kit import Part


def solid(part, points, colour, top=None, at=(0, 0, 0), yaw=0.0, top_cut=0.8):
    """A convex solid around any point cloud; faces facing up more than top_cut take the top colour."""
    pts = np.array(place(points, at, yaw))
    hull = ConvexHull(pts)
    centre = pts.mean(axis=0)
    for (i, j, k), eq in zip(hull.simplices, hull.equations):
        colour_ = top if top is not None and eq[1] > top_cut else colour
        part.tri(pts[i], pts[j], pts[k], colour_, centre)
