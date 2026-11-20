"""Register the adopted portrait to a continuous UV chart on the actual face."""

from io import BytesIO

import numpy as np
from PIL import Image


def smooth(a, b, value):
    t = np.clip((value - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def pixels(triangle, width, height):
    """Integer pixels of a triangle and the corresponding barycentric weights."""
    lo = np.maximum(np.floor(triangle.min(0)).astype(int), 0)
    hi = np.minimum(np.ceil(triangle.max(0)).astype(int), [width - 1, height - 1])
    if np.any(lo > hi):
        return None
    a, b, c = triangle
    ab, ac = b - a, c - a
    det = ab[0] * ac[1] - ab[1] * ac[0]
    if abs(det) < 1e-7:
        return None
    y, x = np.mgrid[lo[1]:hi[1] + 1, lo[0]:hi[0] + 1]
    v = ((x - a[0]) * ac[1] - (y - a[1]) * ac[0]) / det
    w = (ab[0] * (y - a[1]) - ab[1] * (x - a[0])) / det
    u = 1 - v - w
    valid = (u >= 0) & (v >= 0) & (w >= 0)
    return y[valid], x[valid], np.column_stack([u[valid], v[valid], w[valid]])


def bilinear(image, x, y):
    h, w = image.shape[:2]
    x, y = np.clip(x, 0, w - 1.001), np.clip(y, 0, h - 1.001)
    ix, iy = x.astype(int), y.astype(int)
    tx, ty = (x - ix)[:, None], (y - iy)[:, None]
    return ((1 - ty) * ((1 - tx) * image[iy, ix] + tx * image[iy, ix + 1])
            + ty * ((1 - tx) * image[iy + 1, ix] + tx * image[iy + 1, ix + 1]))


def main_surface(points, triangles):
    """Weld UV seams for connectivity. The long fringe is a separate surface."""
    _, welded = np.unique(np.round(points, 5), axis=0, return_inverse=True)
    parents = np.arange(welded.max() + 1)

    def root(i):
        while parents[i] != i:
            parents[i] = parents[parents[i]]
            i = parents[i]
        return i

    for a, b, c in welded[triangles]:
        a = root(a)
        parents[root(b)] = a
        parents[root(c)] = a
    components = np.array([root(i) for i in welded])
    return components == np.bincount(components).argmax()


def register_portrait(body, original, painting):
    points, normals, uv, indices = body
    # A cropped, orthographic frontal registration in the body's unit-height space.
    front = np.column_stack([(points[:, 0] + .086) * 3600, (1.018 - points[:, 1]) * 3600])
    triangles = indices.reshape(-1, 3)
    face_center = front[triangles].mean(axis=1)
    selected = (main_surface(points, triangles)[triangles[:, 0]]
                & (np.abs(face_center[:, 0] - 320) < 202)
                & (face_center[:, 1] > 239) & (face_center[:, 1] < 570)
                & (points[triangles, 2].mean(1) > .012)
                & (normals[triangles, 2].mean(1) > .05))
    faces = triangles[selected]
    height, width = 660, 620
    depth = np.full((height, width), -np.inf)
    # Crown, brow, pupils, nose tip, mouth, chin and collar registration marks.
    model_rows = [60, 118, 244, 296, 339, 414, 458, 503, 535, 569]
    art_rows = [21, 40, 94, 113, 132, 160, 181, 201, 212, 227]
    art = np.asarray(Image.open(painting).convert("RGB"), dtype=float)
    old = np.asarray(Image.open(BytesIO(original)).convert("RGB"))
    atlas = np.zeros((height, width, 3))
    for face in faces:
        sample = pixels(front[face], width, height)
        if sample is None:
            continue
        fy, fx, weights = sample
        z = weights @ points[face, 2]
        keep = z > depth[fy, fx]
        fy, fx, weights = fy[keep], fx[keep], weights[keep]
        depth[fy, fx] = z[keep]
        old_uv = weights @ uv[face]
        base = bilinear(old, old_uv[:, 0] * old.shape[1] - .5, old_uv[:, 1] * old.shape[0] - .5)
        alpha = (smooth(284, 327, fy) * (1 - smooth(487, 530, fy))
                 * (1 - smooth(108, 151, np.abs(fx - 320)))
                 * smooth(.15, .59, weights @ normals[face, 2]))
        art_x = 524 + (fx - 319) * np.interp(fy, [120, 339, 418, 535], [.39, .36, .39, .40])
        art_y = np.interp(fy, model_rows, art_rows)
        paint = bilinear(art, art_x, art_y) * .98 + [5, 7, 6]
        alpha = alpha[:, None]
        atlas[fy, fx] = base * (1 - alpha) + paint * alpha

    # Pad the chart into unused texels for filtered sampling along its boundary.
    filled = np.isfinite(depth)
    for _ in range(5):
        for axis, offset in ((0, 1), (0, -1), (1, 1), (1, -1)):
            edge = np.roll(filled, offset, axis=axis) & ~filled
            atlas[edge] = np.roll(atlas, offset, axis=axis)[edge]
            filled |= edge
    out = BytesIO()
    Image.fromarray(np.uint8(np.clip(atlas, 0, 255))).save(out, format="JPEG", quality=96, subsampling=0)
    vertices, face_indices = np.unique(faces.ravel(), return_inverse=True)
    face_uv = (front[vertices] + .5) / [width, height]
    face_part = points[vertices], normals[vertices], face_uv, face_indices
    return (points, normals, uv, triangles[~selected].ravel()), face_part, out.getvalue()
