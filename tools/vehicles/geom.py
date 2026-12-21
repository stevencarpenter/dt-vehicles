"""Mesh building for the machine models, in pure Python (3.11+, no packages).

Every position is in the item's frame of Dirt Town's mod format: metres, +x the machine's left,
+y up, +z forward, the ground at y = 0 under the machine at rest. A Model is a tree of named parts;
each part has a pivot (its origin in the item's frame) and holds triangles in the item's frame.
The packer and the GLB writer put each part's vertices into its own frame (relative to its pivot).

Colours are sRGB hex strings. Each primitive goes in one of the game's material slots:
paint (coloured by [model] color), trim, rubber, steel, dark, glass (the closed cab volume),
lamp, beacon, baked (the vertex colour as it is) and mirror.
"""

import math

SLOTS = ("paint", "trim", "rubber", "steel", "dark", "glass", "lamp", "beacon", "baked", "mirror")


# ------------------------------------------------------------------------------------- vectors
def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def mul(a, s):
    return (a[0] * s, a[1] * s, a[2] * s)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def length(a):
    return math.sqrt(dot(a, a))


def norm(a):
    n = length(a)
    return (0.0, 1.0, 0.0) if n < 1e-12 else (a[0] / n, a[1] / n, a[2] / n)


def lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t)


def rot_matrix(deg):
    """Rotation about x, then y, then z (degrees), as the mod format's rot_deg turns a box."""
    rx, ry, rz = (math.radians(d) for d in deg)
    cx, sx, cy, sy, cz, sz = (
        math.cos(rx),
        math.sin(rx),
        math.cos(ry),
        math.sin(ry),
        math.cos(rz),
        math.sin(rz),
    )
    mx = ((1, 0, 0), (0, cx, -sx), (0, sx, cx))
    my = ((cy, 0, sy), (0, 1, 0), (-sy, 0, cy))
    mz = ((cz, -sz, 0), (sz, cz, 0), (0, 0, 1))
    return matmul(mz, matmul(my, mx))


def matmul(a, b):
    return tuple(
        tuple(sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)) for i in range(3)
    )


def apply(m, v):
    return (dot(m[0], v), dot(m[1], v), dot(m[2], v))


def axis_matrix(axis, deg):
    """Rotation of deg degrees about a unit axis (right-handed)."""
    x, y, z = norm(axis)
    a = math.radians(deg)
    c, s, t = math.cos(a), math.sin(a), 1 - math.cos(a)
    return (
        (t * x * x + c, t * x * y - s * z, t * x * z + s * y),
        (t * x * y + s * z, t * y * y + c, t * y * z - s * x),
        (t * x * z - s * y, t * y * z + s * x, t * z * z + c),
    )


def look_matrix(direction):
    """A rotation that turns +z onto direction, keeping +y as near up as it can."""
    f = norm(direction)
    up = (0.0, 1.0, 0.0) if abs(f[1]) < 0.99 else (1.0, 0.0, 0.0)
    x = norm(cross(up, f))
    y = cross(f, x)
    return ((x[0], y[0], f[0]), (x[1], y[1], f[1]), (x[2], y[2], f[2]))


def quat_of(m):
    """Unit quaternion (x, y, z, w) of a rotation matrix."""
    t = m[0][0] + m[1][1] + m[2][2]
    if t > 0:
        s = math.sqrt(t + 1.0) * 2
        return ((m[2][1] - m[1][2]) / s, (m[0][2] - m[2][0]) / s, (m[1][0] - m[0][1]) / s, 0.25 * s)
    if m[0][0] > m[1][1] and m[0][0] > m[2][2]:
        s = math.sqrt(1.0 + m[0][0] - m[1][1] - m[2][2]) * 2
        return (0.25 * s, (m[0][1] + m[1][0]) / s, (m[0][2] + m[2][0]) / s, (m[2][1] - m[1][2]) / s)
    if m[1][1] > m[2][2]:
        s = math.sqrt(1.0 + m[1][1] - m[0][0] - m[2][2]) * 2
        return ((m[0][1] + m[1][0]) / s, 0.25 * s, (m[1][2] + m[2][1]) / s, (m[0][2] - m[2][0]) / s)
    s = math.sqrt(1.0 + m[2][2] - m[0][0] - m[1][1]) * 2
    return ((m[0][2] + m[2][0]) / s, (m[1][2] + m[2][1]) / s, 0.25 * s, (m[1][0] - m[0][1]) / s)


def transpose(m):
    return tuple(tuple(m[j][i] for j in range(3)) for i in range(3))


# ----------------------------------------------------------------------------------------- mesh
class Mesh:
    """Triangles with a normal at each corner: [(p0, p1, p2, n0, n1, n2)], wound CCW from outside."""

    def __init__(self, tris=None):
        self.tris = tris or []

    def __iadd__(self, other):
        self.tris.extend(other.tris)
        return self

    def __add__(self, other):
        return Mesh(self.tris + other.tris)

    def map(self, fp, fn=None):
        fn = fn or (lambda n: n)
        return Mesh(
            [(fp(a), fp(b), fp(c), fn(na), fn(nb), fn(nc)) for a, b, c, na, nb, nc in self.tris]
        )

    def moved(self, d):
        return self.map(lambda p: add(p, d))

    def turned(self, m, about=(0.0, 0.0, 0.0)):
        return self.map(lambda p: add(apply(m, sub(p, about)), about), lambda n: apply(m, n))

    def mirrored_x(self):
        """The mesh mirrored across x = 0, its winding kept outward."""
        return Mesh(
            [
                (
                    (-a[0], a[1], a[2]),
                    (-c[0], c[1], c[2]),
                    (-b[0], b[1], b[2]),
                    (-na[0], na[1], na[2]),
                    (-nc[0], nc[1], nc[2]),
                    (-nb[0], nb[1], nb[2]),
                )
                for a, b, c, na, nb, nc in self.tris
            ]
        )

    def bounds(self):
        pts = [p for t in self.tris for p in t[:3]]
        return tuple(min(p[i] for p in pts) for i in range(3)), tuple(
            max(p[i] for p in pts) for i in range(3)
        )


def flat_poly(pts):
    """A flat convex or simple polygon (CCW seen from outside) as a fan of triangles."""
    n = norm(newell(pts))
    return Mesh([(pts[0], pts[i], pts[i + 1], n, n, n) for i in range(1, len(pts) - 1)])


def newell(pts):
    nx = ny = nz = 0.0
    for i, a in enumerate(pts):
        b = pts[(i + 1) % len(pts)]
        nx += (a[1] - b[1]) * (a[2] + b[2])
        ny += (a[2] - b[2]) * (a[0] + b[0])
        nz += (a[0] - b[0]) * (a[1] + b[1])
    return (nx, ny, nz)


# --------------------------------------------------------------------------------------- hulls
def hull(points, smooth=False):
    """The convex hull of a few points (up to about 80) as flat faces. With smooth, normals point
    from the hull's middle, for round-looking blocks."""
    pts = []
    for p in points:
        if all(length(sub(p, q)) > 1e-6 for q in pts):
            pts.append(tuple(p))
    c = mul(fold(pts), 1.0 / len(pts))
    planes = []
    n = len(pts)
    eps = 1e-6 * max(1.0, max(abs(v) for p in pts for v in p))
    for i in range(n):
        for j in range(i + 1, n):
            for k in range(j + 1, n):
                nrm = cross(sub(pts[j], pts[i]), sub(pts[k], pts[i]))
                if length(nrm) < 1e-10:
                    continue
                nrm = norm(nrm)
                d = dot(nrm, pts[i])
                side = [dot(nrm, p) - d for p in pts]
                if all(s <= eps for s in side):
                    pass
                elif all(s >= -eps for s in side):
                    nrm, d = mul(nrm, -1.0), -d
                else:
                    continue
                if any(dot(nrm, q) > 1 - 1e-6 and abs(dq - d) < eps * 10 for q, dq in planes):
                    continue
                planes.append((nrm, d))
    out = Mesh()
    for nrm, d in planes:
        face = [p for p in pts if abs(dot(nrm, p) - d) < eps * 10]
        fc = mul(fold(face), 1.0 / len(face))
        u = norm(sub(face[0], fc))
        v = cross(nrm, u)
        face.sort(key=lambda p: math.atan2(dot(sub(p, fc), v), dot(sub(p, fc), u)))
        for i in range(1, len(face) - 1):
            a, b, cc = face[0], face[i], face[i + 1]
            if smooth:
                out.tris.append((a, b, cc, norm(sub(a, c)), norm(sub(b, c)), norm(sub(cc, c))))
            else:
                out.tris.append((a, b, cc, nrm, nrm, nrm))
    return out


def fold(pts):
    s = (0.0, 0.0, 0.0)
    for p in pts:
        s = add(s, p)
    return s


def box(half, at=(0.0, 0.0, 0.0), rot=None, chamfer=0.0):
    """A box of half extents half centred on at, turned by rot (degrees about x, y, z), with its
    edges chamfered by chamfer metres."""
    hx, hy, hz = half
    e = min(chamfer, 0.45 * min(half))
    pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                if e > 0:
                    pts += [
                        (sx * hx, sy * (hy - e), sz * (hz - e)),
                        (sx * (hx - e), sy * hy, sz * (hz - e)),
                        (sx * (hx - e), sy * (hy - e), sz * hz),
                    ]
                else:
                    pts.append((sx * hx, sy * hy, sz * hz))
    m = hull(pts)
    if rot:
        m = m.turned(rot_matrix(rot))
    return m.moved(at)


def block(points, chamfer=0.0):
    """The convex hull of points; with chamfer, each corner is cut back toward the middle."""
    if chamfer <= 0:
        return hull(points)
    pts = []
    for i, p in enumerate(points):
        for j, q in enumerate(points):
            if i != j:
                d = sub(q, p)
                if length(d) > 1e-6:
                    pts.append(add(p, mul(norm(d), min(chamfer, 0.4 * length(d)))))
    return hull(pts) if len(pts) <= 90 else hull(points)


# ------------------------------------------------------------------------------------ extrusion
def ear_clip(poly):
    """Triangles (index triples, CCW) of a simple 2D polygon given CCW."""
    idx = list(range(len(poly)))
    out = []

    def area2(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        for k in range(len(idx)):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % len(idx)]
            a, b, c = poly[i0], poly[i1], poly[i2]
            if area2(a, b, c) <= 1e-12:
                continue
            if any(
                area2(a, b, poly[j]) >= 0
                and area2(b, c, poly[j]) >= 0
                and area2(c, a, poly[j]) >= 0
                for j in idx
                if j not in (i0, i1, i2)
            ):
                continue
            out.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            break
    if len(idx) == 3:
        out.append(tuple(idx))
    return out


def signed_area(poly):
    return 0.5 * sum(
        poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1]
        for i in range(len(poly))
    )


def side_prism(profile, x0, x1):
    """A side profile [(z, y), ...] (any simple polygon) extruded across x from x0 to x1 (x0 < x1).
    The flat sides face -x and +x."""
    prof = list(profile)
    if signed_area(prof) < 0:
        prof.reverse()  # CCW in (z, y)
    out = Mesh()
    tris = ear_clip(prof)
    # Seen from +x looking toward -x, (z, y) CCW maps to... +x face wants CCW seen from +x.
    for i, j, k in tris:
        a, b, c = prof[i], prof[j], prof[k]
        # In the (z, y) plane, +x = cross(z, y)?  z x y = -x, so CCW in (z, y) faces -x.
        out.tris.append(
            (
                (x0, a[1], a[0]),
                (x0, b[1], b[0]),
                (x0, c[1], c[0]),
                (-1, 0, 0),
                (-1, 0, 0),
                (-1, 0, 0),
            )
        )
        out.tris.append(
            ((x1, a[1], a[0]), (x1, c[1], c[0]), (x1, b[1], b[0]), (1, 0, 0), (1, 0, 0), (1, 0, 0))
        )
    for i in range(len(prof)):
        a, b = prof[i], prof[(i + 1) % len(prof)]
        q = [(x0, a[1], a[0]), (x1, a[1], a[0]), (x1, b[1], b[0]), (x0, b[1], b[0])]
        n = norm(newell(q))
        # Outward for a CCW (z, y) polygon: the edge's right-hand normal in (z, y).
        out_dir = (0.0, -(b[0] - a[0]), (b[1] - a[1]))
        if dot(n, out_dir) < 0:
            q.reverse()
            n = mul(n, -1.0)
        out.tris.append((q[0], q[1], q[2], n, n, n))
        out.tris.append((q[0], q[2], q[3], n, n, n))
    return out


def plate(profile, x0, x1, thickness):
    """A bent plate across x: the polyline profile [(z, y), ...] is its front face, offset back by
    thickness (to the right of the walk direction, seen from +x). Each panel is its own block."""
    out = Mesh()
    for i in range(len(profile) - 1):
        (z0, y0), (z1, y1) = profile[i], profile[i + 1]
        dz, dy = z1 - z0, y1 - y0
        L = math.hypot(dz, dy)
        if L < 1e-6:
            continue
        nz, ny = dy / L * thickness, -dz / L * thickness
        quad = [(z0, y0), (z1, y1), (z1 + nz, y1 + ny), (z0 + nz, y0 + ny)]
        out += side_prism(quad, x0, x1)
    return out


# ------------------------------------------------------------------------------------- revolved
def lathe(profile, center, axis="x", segs=32, smooth=True, cap=True, phase=0.0):
    """A body of revolution: profile [(r, t), ...] (radius, distance along the axis) turned about a
    line through center along axis 'x', 'y' or 'z'. Profile runs in increasing t along the outside;
    with cap, the first and last points are closed with flat discs where r > 0."""

    def place(r, t, a):
        c, s = math.cos(a), math.sin(a)
        if axis == "x":
            return (center[0] + t, center[1] + r * c, center[2] + r * s)
        if axis == "y":
            return (center[0] + r * s, center[1] + t, center[2] + r * c)
        return (center[0] + r * c, center[1] + r * s, center[2] + t)

    def radial(a):
        c, s = math.cos(a), math.sin(a)
        return {"x": (0.0, c, s), "y": (s, 0.0, c), "z": (c, s, 0.0)}[axis]

    ax = {"x": (1.0, 0.0, 0.0), "y": (0.0, 1.0, 0.0), "z": (0.0, 0.0, 1.0)}[axis]
    out = Mesh()
    angles = [phase + 2 * math.pi * i / segs for i in range(segs + 1)]
    for k in range(len(profile) - 1):
        (r0, t0), (r1, t1) = profile[k], profile[k + 1]
        # Profile normal in (r, t): perpendicular to the segment, pointing outward (+r side).
        dt, dr = t1 - t0, r1 - r0
        L = math.hypot(dt, dr) or 1.0
        nr, nt = dt / L, -dr / L
        for i in range(segs):
            a0, a1 = angles[i], angles[i + 1]
            p00, p01 = place(r0, t0, a0), place(r0, t0, a1)
            p10, p11 = place(r1, t1, a0), place(r1, t1, a1)
            if smooth:
                n0 = norm(add(mul(radial(a0), nr), mul(ax, nt)))
                n1 = norm(add(mul(radial(a1), nr), mul(ax, nt)))
            else:
                am = 0.5 * (a0 + a1)
                n0 = n1 = norm(add(mul(radial(am), nr), mul(ax, nt)))
            tri_a = (p00, p10, p11, n0, n0, n1)
            tri_b = (p00, p11, p01, n0, n1, n1)
            for tri in (tri_a, tri_b):
                # Keep the winding outward whatever the axis's handedness.
                fn = cross(sub(tri[1], tri[0]), sub(tri[2], tri[0]))
                if length(fn) < 1e-14:
                    continue
                if dot(fn, add(tri[3], add(tri[4], tri[5]))) < 0:
                    tri = (tri[0], tri[2], tri[1], tri[3], tri[5], tri[4])
                out.tris.append(tri)
    if cap:
        for (r, t), sign in ((profile[0], -1.0), (profile[-1], 1.0)):
            if r <= 1e-6:
                continue
            ring = [place(r, t, a) for a in angles[:-1]]
            n = mul(ax, sign)
            cpt = place(0.0, t, 0.0)
            for i in range(segs):
                a, b = ring[i], ring[(i + 1) % segs]
                tri = (cpt, a, b, n, n, n)
                if dot(cross(sub(a, cpt), sub(b, cpt)), n) < 0:
                    tri = (cpt, b, a, n, n, n)
                out.tris.append(tri)
    return out


def cylinder(a, b, r, segs=24, r2=None, smooth=True, cap=True):
    """A cylinder (a cone frustum with r2) from point a to point b."""
    a, b = tuple(a), tuple(b)
    L = length(sub(b, a))
    m = lathe([(r, 0.0), (r if r2 is None else r2, L)], (0.0, 0.0, 0.0), "z", segs, smooth, cap)
    return m.turned(look_matrix(sub(b, a))).moved(a)


def disc_x(center, r, width, segs=32, smooth=True):
    """A cylinder along x centred on center."""
    return lathe([(r, -width / 2), (r, width / 2)], center, "x", segs, smooth)


def rail(points, r, segs=10):
    """A round bar along a polyline, with a ball at each bend."""
    out = Mesh()
    for i in range(len(points) - 1):
        out += cylinder(points[i], points[i + 1], r, segs)
    return out


# ---------------------------------------------------------------------------------------- tyres
def tyre(center, radius, width, rim_radius, lugs=24, lug_depth=0.04, segs=48):
    """An earthmover or truck tyre about x: a rounded carcass with chevron tread lugs. Returns the
    rubber mesh (the rim and hub are separate)."""
    half = width / 2
    shoulder = radius - lug_depth
    bead = rim_radius
    # The carcass section, from the inner bead over the shoulder to the outer bead.
    prof = [
        (bead, -half * 0.92),
        (shoulder - 0.35 * (shoulder - bead), -half),
        (shoulder - 0.06 * (shoulder - bead), -half * 0.9),
        (shoulder, -half * 0.7),
        (shoulder, half * 0.7),
        (shoulder - 0.06 * (shoulder - bead), half * 0.9),
        (shoulder - 0.35 * (shoulder - bead), half),
        (bead, half * 0.92),
    ]
    out = lathe(prof, center, "x", segs, smooth=True, cap=False)
    # Chevron lugs: two blocks per pitch, offset across the tread.
    for i in range(lugs):
        a = 2 * math.pi * i / lugs
        for side in (-1, 1):
            a2 = a + (math.pi / lugs if side > 0 else 0.0)
            # A lug runs from near the centre line out to the shoulder, swept back.
            x_in, x_out = side * width * 0.04, side * width * 0.48
            sweep = 0.35 * (2 * math.pi / lugs)
            pts = []
            for xx, da in ((x_in, 0.0), (x_out, sweep)):
                for dw in (-0.5, 0.5):
                    aa = a2 + da + dw * (2 * math.pi / lugs) * 0.38
                    cc, ss = math.cos(aa), math.sin(aa)
                    for rr in (shoulder - 0.01, radius):
                        pts.append((center[0] + xx, center[1] + rr * cc, center[2] + rr * ss))
            out += hull(pts)
    return out


def rim(center, rim_radius, width, side, segs=32):
    """A steel wheel rim about x, its dish facing side (+1 left, -1 right)."""
    half = width / 2
    r = rim_radius
    prof = [
        (r * 0.98, -half),
        (r * 1.06, -half * 0.96),
        (r * 1.06, -half * 0.86),
        (r * 0.98, -half * 0.8),
        (r * 0.98, half * 0.8),
        (r * 1.06, half * 0.86),
        (r * 1.06, half * 0.96),
        (r * 0.98, half),
    ]
    out = lathe(prof, center, "x", segs, smooth=False, cap=False)
    # The inside of the rim, wound inward-facing (seen from the hub).
    inner = lathe([(r * 0.93, half), (r * 0.93, -half)], center, "x", segs, smooth=False, cap=False)
    out += inner
    # The disc and hub on the dish side.
    face_t = side * half * 0.25
    out += lathe(
        [(r * 0.94, face_t - 0.02), (r * 0.94, face_t + 0.02)], center, "x", segs, smooth=False
    )
    out += (
        lathe([(r * 0.34, face_t), (r * 0.30, face_t + side * 0.08)], center, "x", 16, smooth=False)
        if side > 0
        else lathe([(r * 0.30, face_t - 0.08), (r * 0.34, face_t)], center, "x", 16, smooth=False)
    )
    return out


# ---------------------------------------------------------------------------------------- model
_TAGS: list[str] = []


class tagged:
    """Mark every mesh added inside the block with a tag. The Blender detail pass finds the
    tagged meshes, and can replace them with a detailed part (see blender/finish.py)."""

    def __init__(self, tag):
        self.tag = tag

    def __enter__(self):
        _TAGS.append(self.tag)
        return self

    def __exit__(self, *exc):
        _TAGS.pop()


class Part:
    def __init__(self, name, pivot, parent, rot=None):
        assert len(name.encode()) <= 31, f"part name {name!r} is over 31 bytes"
        self.name, self.pivot, self.parent = name, tuple(pivot), parent
        self.rot = rot  # None, or a rotation matrix: the part's frame in the item's
        self.model: Model | None = None  # the Model the part belongs to, None for a loose part
        self.prims = {}  # (slot, area or None, tag or None) -> list of (Mesh, colour)

    def add(self, mesh, colour, slot="baked", area=None, tag=None):
        assert slot in SLOTS, slot
        tag = tag or (_TAGS[-1] if _TAGS else None)
        self.prims.setdefault((slot, area, tag), []).append((mesh, colour))
        return self

    def spec(self, kind, **params):
        """Ask the Blender detail pass for a detailed part of this kind on this part."""
        if self.model is not None:
            self.model.spec(kind, self.name, **params)

    def tri_count(self):
        return sum(len(m.tris) for ms in self.prims.values() for m, _ in ms)


class Model:
    def __init__(self, name):
        self.name = name
        self.parts = {}
        self.specs = []  # detailed parts for the Blender pass to build: {"kind", "part", ...}

    def spec(self, kind, part, **params):
        """Ask the Blender detail pass for a detailed part of this kind on a part of the model.
        Points and lengths are in the item's frame, as everywhere in the generators."""
        self.specs.append({"kind": kind, "part": part, **params})

    def part(self, name, pivot=(0.0, 0.0, 0.0), parent=None, rot=None):
        assert name not in self.parts, f"part {name} twice"
        assert parent is None or parent in self.parts, f"parent {parent} of {name} not made yet"
        p = Part(name, pivot, parent, rot)
        p.model = self
        self.parts[name] = p
        return p

    def __getitem__(self, name):
        return self.parts[name]

    def tri_count(self):
        return sum(p.tri_count() for p in self.parts.values())

    def bounds(self):
        lo, hi = [1e9] * 3, [-1e9] * 3
        for p in self.parts.values():
            for ms in p.prims.values():
                for m, _ in ms:
                    if m.tris:
                        a, b = m.bounds()
                        lo = [min(lo[i], a[i]) for i in range(3)]
                        hi = [max(hi[i], b[i]) for i in range(3)]
        return lo, hi

    def local(self, part):
        """(translation from the parent's origin in the parent's frame, rotation matrix relative to
        the parent) of a part."""
        p = self.parts[part]
        rot = p.rot or ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        if p.parent is None:
            return p.pivot, rot
        q = self.parts[p.parent]
        qrot = q.rot or ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        inv = transpose(qrot)
        return apply(inv, sub(p.pivot, q.pivot)), matmul(inv, rot)

    def ordered(self):
        """Parts with every parent before its children, in creation order otherwise."""
        return list(self.parts.values())


def hexrgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) for i in (0, 2, 4))
