"""Subpixel edge measurement for the same sector intersections.
No global pose constraints. Each ring and each diameter is remeasured separately.
The initial H sets local coordinate scale and crop only.
"""

from one import CODE, RADII, D, RAYS, NORM, proj, estimate, intersect, vec, pi, np
from scipy.optimize import least_squares


def coverage(d, n):
    """Fraction of a unit image pixel on the inside of a straight edge."""
    a = np.maximum(abs(n[:, 0]), abs(n[:, 1])) + 1e-12
    b = np.minimum(abs(n[:, 0]), abs(n[:, 1])) + 1e-12
    z = np.maximum(0.5 * (a + b) - np.abs(d), 0)
    tail = np.where(z < b, z * z / (2 * a * b), (z - b / 2) / a)
    return np.where(d > 0, tail, 1.0 - tail)


def measure_sub(img, H):
    extent = proj(H, vec(np.linspace(0, 2 * pi, 100)) * 1.04)
    x0, y0 = np.floor(extent.min(0)).astype(int)
    x1, y1 = np.ceil(extent.max(0)).astype(int)
    if min(x0, y0) < 0 or x1 > img.shape[1] or y1 > img.shape[0]:
        raise ValueError("anchor at image edge")
    v, u = np.mgrid[y0:y1, x0:x1]
    pixels = np.c_[u.ravel() + 0.5, v.ravel() + 0.5]
    ink = np.clip((255.0 - img[v, u].ravel()) / 243.0, 0, 1)
    inv = np.linalg.inv(H)
    L = proj(inv, pixels)
    # Differential of the image-to-local mapping.
    den = pixels @ inv[2, :2] + inv[2, 2]
    J = (inv[:2, :2] - L[:, :, None] * inv[2, :2]) / den[:, None, None]
    rho = np.linalg.norm(L, axis=1)
    ang = np.arctan2(L[:, 0], -L[:, 1]) % (2 * pi)
    field = ang / D
    idx = np.floor(field).astype(int) % 10
    mid = np.abs(field % 1 - 0.5) < 0.315
    rings = []
    for j, r in enumerate(RADII):
        # White sectors visibly delimit both edges of the printed ring.
        keep = mid & (np.abs(rho - r) < 0.078) & (CODE[idx] == 0)
        x, y = L[keep].T
        diff = J[keep]
        obs = ink[keep]

        def ring_error(par):
            a, b, c, u, v = par
            x1 = x - u
            y1 = y - v
            g = x1 * a + y1 * b
            h = x1 * b + y1 * c
            rad = np.sqrt(np.maximum(g * x1 + h * y1, 1e-9))
            normal = (g[:, None] * diff[:, 0, :] + h[:, None] * diff[:, 1, :]) / rad[
                :, None
            ]
            outer = coverage(rad - r - 0.013, normal)
            inner = coverage(rad - r + 0.013, normal)
            return outer * (1 - inner) - obs

        fit = least_squares(
            ring_error, [1.0, 0, 1.0, 0, 0], loss="soft_l1", f_scale=0.08, max_nfev=15
        )
        a, b, c, u, v = fit.x
        S = np.array([[1, 0, -u], [0, 1, -v], [0, 0, 1.0]])
        rings.append(S.T @ np.array([[a, b, 0], [b, c, 0], [0, 0, -r * r]]) @ S)
    lines = []
    for k in range(5):
        x = L @ RAYS[k]
        y = L @ NORM[k]
        mask = (abs(x) > 0.565) & (abs(x) < 0.777) & (abs(y) < 0.094)
        rot = np.sign(x[mask])
        ind = np.where(rot > 0, k, k + 5)
        prev = CODE[ind - 1]
        nxt = CODE[ind]
        X = x[mask]
        Y = y[mask]
        obs = ink[mask]
        ww = (prev == 0) & (nxt == 0)
        bb = (prev == 1) & (nxt == 1)
        width = np.where(bb, 0.0105, 0.0115)
        gx = RAYS[k] @ J[mask]
        gy = NORM[k] @ J[mask]

        def line_error(par):
            slope, offset = par
            normal = gy - slope * gx
            val = (Y - slope * X - offset) * rot
            plus = coverage(val - width, normal)
            minus = coverage(val + width, normal)
            intensity = np.where(
                ww,
                plus - minus,
                np.where(
                    bb,
                    1 - (plus - minus) * (225 / 243),
                    np.where(prev, plus, 1 - minus),
                ),
            )
            return intensity - obs

        out = least_squares(
            line_error, [0.0, 0.0], loss="soft_l1", f_scale=0.09, max_nfev=18
        )
        lines.append(out.x)

    def seg(k, sign):
        a, b = lines[k]
        return np.array([[0.56, 0.56 * a + sign * b], [0.78, 0.78 * a + sign * b]])

    strokes = [seg(k, 1) for k in range(5)] + [seg(k, -1) for k in range(5)]
    intersections = intersect(rings, strokes)
    return proj(H, intersections)


def polish(img, H, c, B, passes=2):
    for _ in range(passes):
        uv = measure_sub(img, H)
        xy = (uv - c) @ np.linalg.inv(B).T
        H = estimate(c, B, xy)
    return H, uv
