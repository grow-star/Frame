
""

from __future__ import annotations

from typing import Sequence, Tuple

import numpy as np

Point3 = Tuple[float, float, float]


def facet_fall_xy(points3d: Sequence[Point3]) -> Tuple[float, float]:
    ""
    
    pp = [np.array(p, dtype=float) for p in points3d]
    nrm = np.zeros(3, dtype=float)
    for i in range(len(pp)):
        nrm += np.cross(pp[i], pp[(i + 1) % len(pp)])
    nrm /= np.linalg.norm(nrm)
    if nrm[2] < 0:
        nrm = -nrm
    g = np.array([0.0, 0.0, -1.0])
    fall = g - np.dot(g, nrm) * nrm
    return (float(fall[0]), float(fall[1]))


def facet_frame_axes(points3d_order: Sequence[Point3], eave_a: Point3, eave_b: Point3):
    ""














    pp = [np.array(p, dtype=float) for p in points3d_order]
    nrm = np.zeros(3)
    for i in range(len(pp)):
        nrm += np.cross(pp[i], pp[(i + 1) % len(pp)])
    nrm /= np.linalg.norm(nrm)
    if nrm[2] < 0:
        nrm = -nrm
    g = np.array([0.0, 0.0, -1.0])
    fall = g - np.dot(g, nrm) * nrm
    er = np.array(eave_b, dtype=float) - np.array(eave_a, dtype=float)
    if np.linalg.norm(fall) < 1e-9:                   
        x_axis = er / np.linalg.norm(er)
        up = np.cross(nrm, x_axis)
    else:
        fall /= np.linalg.norm(fall)
        up = -fall
        x_axis = np.cross(up, nrm)
        x_axis /= np.linalg.norm(x_axis)
        if np.dot(x_axis, er) < 0:
            x_axis = -x_axis
    return pp[0], x_axis, up
