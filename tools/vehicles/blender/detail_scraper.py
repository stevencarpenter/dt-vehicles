"""The wheel tractor-scraper's own detailed parts (scraper.py asks for them).

A Cat 631 class single-engine, open-bowl scraper: the tractor with its hood, grille, bumper,
deck, tanks and hitch; the gooseneck and yoke; the draft arms and the rear frame over the rear
axle; the bowl with its cutting edge; the apron and the ejector. Every spec carries the
generator's layout (scraper._layout()); every point here is in the item's frame at rest (+x left,
+y up, +z forward). Pieces on the left are built once and mirrored to the right.
"""

import itertools
import math

from core import Geo
from kit import WHITE, handler
from mathutils import Matrix, Vector

PIN = "#9a968f"  # bare pins and bushes
EDGE = "#8e8a84"  # worn cutting steel
LINE = "#b9bdc2"  # steel hydraulic tubes
CLAMP = "#45464a"
BOLT = "#8d9197"


# ------------------------------------------------------------------------------------ helpers
def V(p):
    return Vector(p)


def cols(x, y, z):
    """The 3x3 whose columns are three vectors."""
    return Matrix((x, y, z)).transposed()


def hull2(pts):
    """The convex hull of 2D points, counter-clockwise."""
    pts = sorted({(round(p[0], 6), round(p[1], 6)) for p in pts})
    if len(pts) < 3:
        return pts

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, hi = [], []
    for p in pts:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], p) <= 0:
            lo.pop()
        lo.append(p)
    for p in reversed(pts):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], p) <= 0:
            hi.pop()
        hi.append(p)
    return lo[:-1] + hi[:-1]


def circle2(c, r, n=16, a0=0.0, a1=2 * math.pi):
    full = abs(a1 - a0 - 2 * math.pi) < 1e-9
    k = n if full else n + 1
    return [
        (c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n))
        for i in range(k)
    ]


def smooth2(pts, k=5):
    """A Catmull-Rom curve through 2D points, k samples per span."""
    p = [pts[0], *pts, pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for j in range(k):
            t = j / k
            t2, t3 = t * t, t * t * t
            out.append(
                tuple(
                    0.5
                    * (
                        2 * p1[d]
                        + (-p0[d] + p2[d]) * t
                        + (2 * p0[d] - 5 * p1[d] + 4 * p2[d] - p3[d]) * t2
                        + (-p0[d] + 3 * p1[d] - 3 * p2[d] + p3[d]) * t3
                    )
                    for d in range(2)
                )
            )
    out.append(tuple(pts[-1]))
    return out


def offset2(path, d):
    """A 2D polyline moved d to its left (the walk direction turned +90 degrees), mitred."""
    out = []
    n = len(path)
    for i in range(n):
        ns = []
        for a, b in ((i - 1, i), (i, i + 1)):
            if a >= 0 and b < n:
                dx, dy = path[b][0] - path[a][0], path[b][1] - path[a][1]
                L = math.hypot(dx, dy) or 1.0
                ns.append((-dy / L, dx / L))
        nx, ny = sum(v[0] for v in ns), sum(v[1] for v in ns)
        L = math.hypot(nx, ny) or 1.0
        nx, ny = nx / L, ny / L
        k = 1.0 / max(0.3, nx * ns[0][0] + ny * ns[0][1])
        out.append((path[i][0] + nx * d * k, path[i][1] + ny * d * k))
    return out


def ribbon2(path, d0, d1):
    """The outline of a band along a 2D path, from offset d0 to offset d1."""
    return offset2(path, d1) + list(reversed(offset2(path, d0)))


def zy(geo, outline, x0, x1):
    """An outline [(z, y)] extruded across x."""
    return geo.prism([tuple(p) for p in outline], "x", min(x0, x1), max(x0, x1))


def xz(geo, outline, y0, y1):
    """An outline [(x, z)] extruded up y."""
    return geo.prism([tuple(p) for p in outline], "y", min(y0, y1), max(y0, y1))


def slab(geo, lo, hi):
    """A box between two corners."""
    lo, hi = V(lo), V(hi)
    return geo.box((lo + hi) / 2, [abs(hi[i] - lo[i]) / 2 for i in range(3)])


def bar(geo, p0, p1, w, t, up=(0.0, 1.0, 0.0)):
    """A flat bar from p0 to p1, w across and t thick along up."""
    p0, p1 = V(p0), V(p1)
    f = (p1 - p0).normalized()
    u = V(up)
    if abs(f.dot(u)) > 0.97:
        u = V((1.0, 0.0, 0.0))
    r = u.cross(f).normalized()
    u = f.cross(r).normalized()
    return geo.box((p0 + p1) / 2, (w / 2, t / 2, (p1 - p0).length / 2), cols(r, u, f))


def hexes(geo, pts, axis, r=0.014, h=0.012):
    """Hex bolt heads at points, standing along axis."""
    a = V(axis).normalized()
    for p in pts:
        p = V(p)
        geo.cyl(p, p + a * h, r, n=6)
    return geo


def row(p0, p1, n):
    p0, p1 = V(p0), V(p1)
    return [p0.lerp(p1, i / max(n - 1, 1)) for i in range(n)]


def pin_x(geo, ret, c, x0, x1, r):
    """A pin along x from x0 to x1 through c, and its retainer plate and bolt at the x1 end."""
    c = V(c)
    s = 1.0 if x1 > x0 else -1.0
    geo.cyl((x0, c.y, c.z), (x1, c.y, c.z), r, n=14)
    geo.cyl((x1, c.y, c.z), (x1 + s * 0.01, c.y, c.z), r * 0.55, n=6)
    xr = x1 - s * 0.004
    ret.box((xr, c.y + r * 0.2, c.z - r * 1.3), (0.006, r * 0.75, r * 2.0))
    hexes(ret, [(xr + s * 0.006, c.y + r * 0.2, c.z - r * 2.6)], (s, 0, 0), r=r * 0.32, h=0.01)
    return geo


def tread(geo, x0, x1, z0, z1, y, pitch=0.08):
    """A tread plate's raised pattern on a flat at height y."""
    nx, nz = max(1, int((x1 - x0) / pitch)), max(1, int((z1 - z0) / pitch))
    for i in range(nx):
        for k in range(nz):
            a = math.radians(45 if (i + k) % 2 else -45)
            c = (x0 + (i + 0.5) * (x1 - x0) / nx, y + 0.003, z0 + (k + 0.5) * (z1 - z0) / nz)
            geo.box(c, (0.022, 0.003, 0.006), Matrix.Rotation(a, 3, "Y"))
    return geo


# ------------------------------------------------------------------------------------ tractor
@handler("scraper.tractor")
def tractor(m, sp):
    part = sp["part"]
    H = sp["hood"]
    hw, hz0, hz1, hy0, hy1 = H["hw"], H["z0"], H["z1"], H["y0"], H["y1"]
    ay, tw = sp["axle_y"], sp["tyre_w"]
    xt = sp["tread"] / 2
    paint, dark, trim = Geo(), Geo(), Geo()
    pins, ret, bolts_ = Geo(), Geo(), Geo()

    # ---- the hood: a sloped nose, chamfered top corners, closed at the cab end
    c = 0.10

    def ring(z, yt, w):
        return [
            V((w, hy0, z)),
            V((w, yt - c, z)),
            V((w - c, yt, z)),
            V((-(w - c), yt, z)),
            V((-w, yt - c, z)),
            V((-w, hy0, z)),
        ]

    nose = 2.62
    hood = Geo().loft([ring(hz0, hy1, hw), ring(2.25, hy1, hw), ring(hz1, nose, hw)])
    hood.bevel(0.012, 2, 25)
    m.add(part, hood, WHITE, "paint")
    # Side doors: three a side, each its own panel with a seam all round, a louvre panel, two
    # hinges on its front edge and a latch on its back edge.
    seams = [0.52, 1.30, 2.08, 2.80]
    door = Geo()
    louv_back, louv = Geo(), Geo()
    hinge = Geo()
    for za, zb in itertools.pairwise(seams):
        za, zb = za + 0.008, zb - 0.008
        zc, hl = (za + zb) / 2, (zb - za) / 2
        door.box((hw + 0.006, 2.06, zc), (0.006, 0.45, hl))
        # louvres in the door's upper half
        louv_back.box((hw + 0.013, 2.27, zc), (0.002, 0.15, hl - 0.09))
        for i in range(6):
            y = 2.15 + i * 0.048
            louv.box(
                (hw + 0.02, y, zc),
                (0.004, 0.02, hl - 0.10),
                Matrix.Rotation(math.radians(-35), 3, "Z"),
            )
        for y0_, y1_ in ((2.10, 2.12), (2.42, 2.44)):
            door.box((hw + 0.018, (y0_ + y1_) / 2, zc), (0.006, 0.01, hl - 0.07))
        for zz in (za + 0.07, zb - 0.07):
            door.box((hw + 0.018, 2.27, zz), (0.006, 0.17, 0.01))
        for y in (1.74, 2.40):
            hinge.cyl(
                (hw + 0.02, y - 0.04, zb - 0.025), (hw + 0.02, y + 0.04, zb - 0.025), 0.012, n=8
            )
            hinge.box((hw + 0.014, y, zb - 0.05), (0.003, 0.03, 0.03))
        hinge.box((hw + 0.016, 1.92, za + 0.05), (0.008, 0.035, 0.016))
        hinge.box((hw + 0.024, 1.92, za + 0.05), (0.004, 0.012, 0.03))
    # the top's seams over the doors' seams and a strip along each top corner
    for z in seams[1:-1]:
        dark.box((0.0, hy1 + 0.003, z), (hw - c - 0.02, 0.003, 0.005))
    for g in (door, louv_back, louv, hinge):
        g.mirror_x()
    m.add(part, door.bevel(0.003, 1, 40), WHITE, "paint")
    m.add(part, louv_back, WHITE, "dark")
    m.add(part, louv, WHITE, "paint")
    m.add(part, hinge, WHITE, "dark")
    # a rocker strip under the doors
    paint.box((0.0, hy0 + 0.04, (hz0 + hz1) / 2), (hw + 0.012, 0.04, (hz1 - hz0) / 2 - 0.04))

    # ---- the radiator grille: a frame, a dark core, angled slats, and a tube guard in front
    gx, gy0, gy1 = 0.62, 1.62, 2.40
    fz = hz1
    slab(dark, (-gx, gy0, fz - 0.004), (gx, gy1, fz + 0.006))
    for i in range(24):
        x = -gx + 0.03 + i * (2 * gx - 0.06) / 23
        dark.box((x, (gy0 + gy1) / 2, fz + 0.012), (0.004, (gy1 - gy0) / 2 - 0.01, 0.008))
    frame = Geo()
    for lo, hi in (
        ((-gx - 0.06, gy1, fz), (gx + 0.06, gy1 + 0.06, fz + 0.05)),
        ((-gx - 0.06, gy0 - 0.06, fz), (gx + 0.06, gy0, fz + 0.05)),
        ((-gx - 0.06, gy0, fz), (-gx, gy1, fz + 0.05)),
        ((gx, gy0, fz), (gx + 0.06, gy1, fz + 0.05)),
        ((-0.02, gy0, fz), (0.02, gy1, fz + 0.045)),
    ):
        slab(frame, lo, hi)
    for i in range(11):
        y = gy0 + 0.045 + i * (gy1 - gy0 - 0.09) / 10
        for s in (-1, 1):
            frame.box(
                (s * (gx + 0.02) / 2, y, fz + 0.03),
                ((gx - 0.02) / 2, 0.005, 0.024),
                Matrix.Rotation(math.radians(38), 3, "X"),
            )
    m.add(part, frame.bevel(0.004, 1, 40), WHITE, "paint")
    guard = Geo()
    gz = fz + 0.10
    for s in (-1, 1):
        guard.sweep(
            [
                (s * 0.40, gy0 - 0.12, fz + 0.02),
                (s * 0.40, gy0 - 0.04, gz),
                (s * 0.40, gy1 - 0.04, gz),
                (s * 0.40, gy1 + 0.02, fz + 0.02),
            ],
            0.022,
            n=10,
            fillet=0.06,
        )
    for y in (1.82, 2.12):
        guard.cyl((-0.40, y, gz), (0.40, y, gz), 0.018, n=10)
    m.add(part, guard, WHITE, "dark")

    # ---- the front bumper: a heavy push block with a tow clevis and a tread plate top
    bz0, bz1 = hz1 - 0.02, 3.35
    bump = zy(
        Geo(),
        [(bz0, 0.82), (3.27, 0.82), (bz1, 0.92), (bz1, 1.50), (3.29, 1.58), (bz0, 1.58)],
        -1.05,
        1.05,
    )
    m.add(part, bump.bevel(0.015, 2, 30), WHITE, "paint", "bumper")
    tread(trim, -0.95, 0.95, 3.00, 3.25, 1.58, 0.085)
    clev = Geo()
    for y in (1.02, 1.15):
        xz(
            clev,
            hull2([(-0.11, bz1 - 0.02), (0.11, bz1 - 0.02), *circle2((0.0, bz1 + 0.1), 0.07, 12)]),
            y,
            y + 0.035,
        )
    m.add(part, clev.bevel(0.004, 1, 40), WHITE, "paint", "bumper")
    pins.cyl((0.0, 0.99, bz1 + 0.10), (0.0, 1.23, bz1 + 0.10), 0.032, n=12)
    hexes(bolts_, row((-0.85, 1.585, 2.97), (0.85, 1.585, 2.97), 8), (0, 1, 0), r=0.016)
    hexes(
        bolts_,
        row((-0.95, 0.90, bz1), (-0.95, 1.50, bz1), 3)
        + row((0.95, 0.90, bz1), (0.95, 1.50, bz1), 3),
        (0, 0, 1),
        r=0.02,
    )

    # ---- frame rails, cross members, engine sump, transmission and the front axle
    for s in (-1, 1):
        slab(paint, (s * 0.30, 1.20, -1.32), (s * 0.44, 1.50, bz0 + 0.02))
        slab(dark, (s * 0.30, 1.21, -0.25), (s * 0.45, 1.24, 0.25))
    for z in (2.55, 1.10, -0.95):
        slab(paint, (-0.30, 1.24, z - 0.06), (0.30, 1.46, z + 0.06))
    slab(dark, (-0.28, 1.10, 0.95), (0.28, 1.50, 2.45))
    dark.lathe(
        [(0.20, -0.95), (0.30, -0.85), (0.30, 0.45), (0.24, 0.60), (0.10, 0.62)],
        (0.0, 1.28, 0.0),
        (0, 0, 1),
        n=20,
    )
    axle = Geo().lathe(
        [
            (0.30, -0.93),
            (0.30, -0.80),
            (0.20, -0.78),
            (0.17, -0.55),
            (0.22, -0.40),
            (0.40, -0.26),
            (0.43, 0.0),
            (0.40, 0.26),
            (0.22, 0.40),
            (0.17, 0.55),
            (0.20, 0.78),
            (0.30, 0.80),
            (0.30, 0.93),
        ],
        (0.0, ay, sp["front_z"]),
        (1, 0, 0),
        n=28,
    )
    m.add(part, axle.bevel(0.006, 1, 40), WHITE, "dark")
    for s in (-1, 1):
        hexes(
            bolts_,
            [
                (s * 0.795, ay + 0.24 * math.cos(a), sp["front_z"] + 0.24 * math.sin(a))
                for a in [i * math.pi / 6 for i in range(12)]
            ],
            (s, 0, 0),
            r=0.016,
            h=0.012,
        )

    # ---- the deck the cab stands on, its walkways, and the fenders over the front tyres
    dy0, dy1 = 2.08, 2.13
    slab(paint, (-1.30, dy0, -1.50), (1.30, dy1, 0.70))
    for s in (-1, 1):
        x0, x1 = xt - tw / 2 - 0.06, xt + tw / 2 + 0.08
        f = Geo()
        slab(f, (1.28, dy0, -1.15), (x1, dy1, 0.70))
        slab(f, (x1 - 0.02, dy0 - 0.08, -1.15), (x1, dy1, 0.70))
        zy(f, ribbon2([(0.62, dy1), (0.98, 2.04), (1.17, 1.87), (1.25, 1.62)], -0.014, 0.0), x0, x1)
        zy(
            f,
            ribbon2([(0.62, dy1), (0.98, 2.04), (1.17, 1.87), (1.25, 1.62)], 0.0, 0.04),
            x1 - 0.02,
            x1,
        )
        f.bevel(0.005, 1, 40)
        if s < 0:
            f.transform(Matrix.Scale(-1.0, 4, V((1, 0, 0))))
        m.add(part, f, WHITE, "paint")
        tread(
            trim, min(s * 1.32, s * (x1 - 0.05)), max(s * 1.32, s * (x1 - 0.05)), -1.10, 0.66, dy1
        )
        # a rubber flap behind the tyre (the left one leaves the ladder clear)
        fx0, fx1 = x0 + 0.03, (1.31 if s > 0 else x1 - 0.03)
        flap = slab(Geo(), (fx0, 1.30, -1.20), (fx1, dy0, -1.17))
        if s < 0:
            flap.transform(Matrix.Scale(-1.0, 4, V((1, 0, 0))))
        m.add(part, flap, WHITE, "rubber")
    # the deck's edge channel and walkways behind the cab and beside the hood
    for lo, hi in (
        ((-1.30, 1.98, -1.52), (1.30, dy1, -1.49)),
        ((-1.32, 1.98, -1.50), (-1.29, dy1, 0.70)),
    ):
        slab(paint, lo, hi)
    tread(trim, -1.26, 1.26, -1.47, -1.24, dy1)
    for s in (-1, 1):
        tread(trim, min(s * 0.80, s * 1.26), max(s * 0.80, s * 1.26), 0.33, 0.66, dy1)

    # ---- the fuel tank, hydraulic tank and battery box on the right of the cab
    tank = Geo().box((-1.03, 2.54, -0.41), (0.24, 0.41, 0.67))
    m.add(part, tank.bevel(0.05, 3, 30), WHITE, "paint")
    htank = Geo().box((-0.505, 2.455, -0.665), (0.245, 0.325, 0.415))
    m.add(part, htank.bevel(0.035, 2, 30), WHITE, "paint")
    bat = Geo().box((-0.505, 2.29, 0.03), (0.245, 0.16, 0.22))
    m.add(part, bat.bevel(0.012, 1, 30), WHITE, "paint", "bumper")
    slab(dark, (-0.75, 2.40, 0.03 - 0.005), (-0.26, 2.455, 0.03 + 0.005))
    for z in (-0.85, 0.05):
        slab(dark, (-1.285, dy1, z - 0.025), (-1.265, 2.96, z + 0.025))
        slab(dark, (-1.285, 2.94, z - 0.025), (-0.78, 2.965, z + 0.025))
    dark.cyl((-1.12, 2.95, 0.10), (-1.12, 3.02, 0.10), 0.05, n=14)
    dark.cyl((-1.12, 3.02, 0.10), (-1.12, 3.05, 0.10), 0.065, n=6)
    dark.cyl((-0.40, 2.78, -0.85), (-0.40, 2.86, -0.85), 0.045, n=12)
    dark.cyl((-0.40, 2.86, -0.85), (-0.40, 2.89, -0.85), 0.06, n=6)
    dark.cyl((-0.62, 2.78, -0.50), (-0.62, 2.84, -0.50), 0.06, n=6)
    slab(dark, (-0.58, 2.25, -1.085), (-0.52, 2.65, -1.075))
    m.add(
        part, slab(Geo(), (-0.57, 2.28, -1.09), (-0.53, 2.62, -1.083)), "#c9a640", "baked", ao=0.3
    )
    dark.cyl((-1.275, 2.70, -0.30), (-1.285, 2.70, -0.30), 0.05, n=16)

    # ---- exhaust: a muffler drum on the hood with the stack and its tip; the air precleaner
    ex = V((-0.40, hy1, 1.0))
    exh = Geo().lathe(
        [(0.10, 0.0), (0.15, 0.02), (0.16, 0.06), (0.16, 0.24), (0.15, 0.28), (0.08, 0.30)],
        ex,
        (0, 1, 0),
        n=20,
    )
    exh.cyl(ex + V((0, 0.28, 0)), ex + V((0, 0.70, 0)), 0.075, n=16)
    exh.cyl(ex + V((0, 0.40, 0)), ex + V((0, 0.43, 0)), 0.09, n=16)
    m.add(part, exh.bevel(0.004, 1, 40), "#3b3a38", "baked")
    for i in range(4):
        y = 0.08 + i * 0.05
        dark.cyl(ex + V((0, y, 0)), ex + V((0, y + 0.012, 0)), 0.168, n=20)
    tip = Geo().lathe([(0.066, 0.70), (0.08, 0.70), (0.08, 0.745)], ex, (0, 1, 0), n=16, cap=False)
    m.add(part, tip, "#2a2725", "baked")
    pc = V((0.40, hy1, 1.40))
    pre = Geo().lathe(
        [
            (0.07, 0.0),
            (0.07, 0.20),
            (0.16, 0.24),
            (0.17, 0.27),
            (0.17, 0.40),
            (0.18, 0.41),
            (0.18, 0.44),
            (0.10, 0.47),
            (0.03, 0.48),
        ],
        pc,
        (0, 1, 0),
        n=20,
    )
    m.add(part, pre.bevel(0.004, 1, 40), WHITE, "dark")
    bowl_ = Geo().lathe(
        [(0.13, 0.275), (0.155, 0.28), (0.155, 0.39), (0.13, 0.395)], pc, (0, 1, 0), n=20
    )
    m.add(part, bowl_, "#a9b3ad", "baked", ao=0.4)

    # ---- the hitch on the tractor's tail: a back plate, the upper and lower ears round the
    # kingpin, the kingpin, and the steering cylinders' clevises
    hz = sp["hitch"][2]
    slab(paint, (-0.55, 0.86, -1.42), (0.55, 1.84, -1.30))
    ear = [
        (0.3, -1.42),
        (0.22, -1.62),
        *circle2((0.0, hz), 0.22, 14, 0.0, -math.pi),
        (-0.22, -1.62),
        (-0.3, -1.42),
    ]
    for y0_, y1_ in ((1.72, 1.84), (0.86, 0.98)):
        xz(paint, [(x, z) for x, z in ear], y0_, y1_)
        paint.cyl((0.0, y0_ - 0.02, hz), (0.0, y1_ + 0.02, hz), 0.14, n=20)
    pins.cyl((0.0, 0.80, hz), (0.0, 1.905, hz), 0.07, n=14)
    slab(ret, (-0.11, 1.86, hz - 0.11), (0.11, 1.885, hz + 0.11))
    hexes(
        bolts_,
        [(a, 1.885, b) for a in (-0.08, 0.08) for b in (hz - 0.08, hz + 0.08)],
        (0, 1, 0),
        r=0.014,
    )
    for s in (-1, 1):
        for y in (0.98, 1.72):
            zy(
                paint,
                [(-1.42, y), (-1.42, y + (0.12 if y > 1 else -0.12)), (-1.62, y)],
                s * 0.20,
                s * 0.23,
            )
    bp = V(sp["steer_pins"][0])
    clv = Geo()
    lobe = hull2([*circle2((bp.z, bp.y), 0.1, 14), (-1.3, bp.y - 0.13), (-1.3, bp.y + 0.13)])
    for xa, xb in ((bp.x - 0.085, bp.x - 0.06), (bp.x + 0.06, bp.x + 0.085)):
        zy(clv, lobe, xa, xb)
    slab(clv, (0.44, bp.y - 0.10, -1.30), (bp.x - 0.06, bp.y + 0.10, -1.12))
    clv.bevel(0.004, 1, 40).mirror_x()
    m.add(part, clv, WHITE, "paint")
    for s in (-1, 1):
        pin_x(pins, ret, (s * bp.x, bp.y, bp.z), s * (bp.x - 0.095), s * (bp.x + 0.095), 0.04)
    # hoses to the kingpin's top, where they turn with the gooseneck's
    hoses = Geo()
    for x in (-0.12, 0.0, 0.12):
        hoses.sweep(
            [(x, 1.84, -1.38), (x * 0.5, 2.00, -1.50), (x * 0.25, 2.05, hz)],
            0.022,
            n=8,
            fillet=0.08,
        )
    m.add(part, hoses, WHITE, "dark")

    m.add(part, paint.bevel(0.006, 1, 40), WHITE, "paint")
    m.add(part, dark, WHITE, "dark")
    m.add(part, trim, WHITE, "trim")
    m.add(part, pins, PIN, "baked")
    m.add(part, ret, "#6f6c67", "baked")
    m.add(part, bolts_, BOLT, "baked")


# ------------------------------------------------------------------------------------ gooseneck
@handler("scraper.gooseneck")
def gooseneck(m, sp):
    part = sp["part"]
    hz = sp["hitch"][2]
    paint, dark, pins, ret, bolts_ = Geo(), Geo(), Geo(), Geo(), Geo()
    lines, clamps = Geo(), Geo()
    # The kingpin boss between the tractor's ears, and the low neck behind it.
    paint.cyl((0.0, 1.0, hz), (0.0, 1.70, hz), 0.16, n=24)
    for y in (1.0, 1.70):
        dark.cyl((0.0, y - 0.005, hz), (0.0, y + 0.005, hz), 0.165, n=24)
    sx, sp_ = sp["steer_pins"][1][0], sp["steer_pins"][1]
    neck = [
        (0.16, hz),
        (0.28, -1.98),
        (0.34, -2.15),
        (0.34, -2.60),
        (-0.34, -2.60),
        (-0.34, -2.15),
        (-0.28, -1.98),
        (-0.16, hz),
    ]
    xz(paint, neck, 1.04, 1.66)
    for y in (1.02, 1.66):
        xz(paint, [(x * 1.05, z) for x, z in neck[1:-1]], y, y + 0.02)
    # the steering cylinders' anchors: an outer ear and the pin
    ear = hull2(
        [
            *circle2((sp_[2], sp_[1]), 0.09, 14),
            (-2.12, 1.06),
            (-2.5, 1.06),
            (-2.5, 1.66),
            (-2.12, 1.66),
        ]
    )
    clv = Geo()
    zy(clv, ear, sx + 0.055, sx + 0.08)
    slab(clv, (0.34, 1.06, -2.50), (sx + 0.055, 1.30, -2.14))
    clv.bevel(0.004, 1, 40).mirror_x()
    m.add(part, clv, WHITE, "paint")
    for s in (-1, 1):
        pin_x(pins, ret, (s * sx, sp_[1], sp_[2]), s * (sx - 0.08), s * (sx + 0.09), 0.035)

    # The arched gooseneck: a welded box of two side plates and flanged top and bottom plates.
    path = smooth2(
        [
            (-2.28, 1.35),
            (-2.42, 2.02),
            (-2.74, 2.74),
            (-3.22, 3.00),
            (-3.70, 2.90),
            (-4.00, 2.62),
            (-4.08, 2.42),
        ],
        5,
    )
    hh = 0.27
    body = zy(Geo(), ribbon2(path, -hh, hh), -0.36, 0.36)
    for d0, d1 in ((hh, hh + 0.024), (-hh - 0.024, -hh)):
        zy(body, ribbon2(path, d0, d1), -0.39, 0.39)
    m.add(part, body.bevel(0.008, 1, 30), WHITE, "paint")
    # Weld lines where the flanges meet the side plates, and a diaphragm's stitch at the knee.
    for d in (hh - 0.004, -hh + 0.004):
        for s in (-1, 1):
            dark.sweep([(s * 0.362, y, z) for z, y in offset2(path, d)], 0.006, n=6)
    # Lifting eyes on the crown.
    eyes = Geo()
    for s in (-1, 1):
        cz, cy = -3.10, 3.0 + hh + 0.024
        zy(eyes, circle2((cz, cy + 0.06), 0.07, 14), s * 0.20, s * 0.23)
    m.add(part, eyes, WHITE, "paint")
    for s in (-1, 1):
        dark.cyl((s * 0.19, 3.33, -3.10), (s * 0.24, 3.33, -3.10), 0.032, n=12)

    # The yoke: a box beam across the bowl's front, its ends forked round the bowl cylinders' pins.
    bp = V(sp["bowl_pins"][0])
    yoke = [
        (-3.86, 2.24),
        (-3.86, 2.56),
        (-3.92, 2.62),
        (-4.24, 2.62),
        (-4.30, 2.56),
        (-4.30, 2.38),
        (-4.17, 2.22),
        (-3.92, 2.20),
    ]
    zy(paint, yoke, -1.63, 1.63)
    slab(paint, (-1.66, 2.62, -4.28), (1.66, 2.645, -3.88))
    slab(paint, (-1.66, 2.175, -4.12), (1.66, 2.20, -3.90))
    for x in (-1.0, -0.40, 0.40, 1.0):
        dark.box((x, 2.41, -3.857), (0.006, 0.17, 0.003))
    fork = Geo()
    plate = hull2(
        [*circle2((bp.z, bp.y), 0.13, 16), (-3.88, 2.62), (-4.32, 2.62), (-4.32, 2.4), (-3.88, 2.4)]
    )
    for xa, xb in ((bp.x - 0.095, bp.x - 0.07), (bp.x + 0.07, bp.x + 0.095)):
        zy(fork, plate, xa, xb)
    slab(fork, (1.62, 2.60, -4.32), (bp.x + 0.095, 2.645, -3.88))
    slab(fork, (1.62, 2.40, -3.89), (bp.x + 0.095, 2.60, -3.86))
    fork.bevel(0.005, 1, 40).mirror_x()
    m.add(part, fork, WHITE, "paint")
    for s in (-1, 1):
        pin_x(pins, ret, (s * bp.x, bp.y, bp.z), s * (bp.x - 0.10), s * (bp.x + 0.11), 0.045)

    # Steel lines down each side of the neck and along the yoke's front to the bowl cylinders.
    for s in (-1, 1):
        paths = []
        for k, d in enumerate((-0.06, -0.11, -0.16)):
            pts = [(s * 0.378, y, z) for z, y in offset2(path, d)][1:-2]
            pts += [(s * 0.55, 2.30 - 0.05 * k, -3.83), (s * 1.50, 2.30 - 0.05 * k, -3.83)]
            paths.append(pts)
        for q in paths:
            lines.sweep(q, 0.012, n=8, fillet=0.10)
        # clamps along the neck: a bar across the three tubes every few samples
        for i in range(2, len(paths[0]) - 3, 4):
            a, b = V(paths[0][i]), V(paths[-1][i])
            f = (V(paths[0][i + 1]) - a).normalized()
            mid = (a + b) / 2 + V((s * 0.006, 0, 0))
            bar(clamps, mid - f * 0.02, mid + f * 0.02, 0.022, (b - a).length + 0.05, (b - a))
        for x in (0.75, 1.10, 1.45):
            clamps.box((s * x, 2.25, -3.82), (0.02, 0.09, 0.022))
        # hoses from the tubes' ends to the bowl cylinder's barrel
        hose = Geo()
        for k in range(2):
            y = 2.30 - 0.05 * k
            hose.sweep(
                [
                    (s * 1.50, y, -3.83),
                    (s * 1.62, y - 0.05, -3.80),
                    (s * (bp.x - 0.02), 2.05 - 0.06 * k, -3.93),
                ],
                0.018,
                n=8,
                fillet=0.06,
            )
        m.add(part, hose, WHITE, "dark")
    # hoses from the kingpin's top back to the neck
    hoses = Geo()
    for x in (-0.12, 0.0, 0.12):
        hoses.sweep(
            [(x * 0.25, 2.05, hz), (x * 0.5, 2.0, -1.98), (x, 1.70, -2.28)], 0.022, n=8, fillet=0.08
        )
    m.add(part, hoses, WHITE, "dark")

    m.add(part, paint.bevel(0.006, 1, 40), WHITE, "paint")
    m.add(part, dark, WHITE, "dark")
    m.add(part, lines, LINE, "baked")
    m.add(part, clamps, CLAMP, "baked")
    m.add(part, pins, PIN, "baked")
    m.add(part, ret, "#6f6c67", "baked")
    if len(bolts_.bm.faces):
        m.add(part, bolts_, BOLT, "baked")


# ------------------------------------------------------------------------------------ rear frame
def _arc(c, r, a0, a1, n):
    return circle2(c, r, n, math.radians(a0), math.radians(a1))


@handler("scraper.rear")
def rear(m, sp):
    part = sp["part"]
    tz, ty = sp["trunnion"][2], sp["trunnion"][1]
    rz, ay, R, tw = sp["rear_z"], sp["axle_y"], sp["tyre_r"], sp["tyre_w"]
    xt = sp["tread"] / 2
    paint, dark, pins, ret, bolts_ = Geo(), Geo(), Geo(), Geo(), Geo()
    lines, clamps = Geo(), Geo()
    left = Geo()  # the left's pieces, mirrored to the right
    # Draft arms: tapered boxes from the yoke's forks back to the trunnion bosses.
    arm = [(-4.22, 2.62), (-4.22, 2.20), (-6.90, 1.06), (-7.08, 1.40)]
    zy(left, arm, 1.72, 1.88)
    top = [(-4.22, 2.62), (-7.08, 1.40)]
    bot = [(-4.22, 2.20), (-6.90, 1.06)]
    zy(left, ribbon2(top, 0.0, 0.022), 1.70, 1.90)
    zy(left, ribbon2(bot, -0.022, 0.0), 1.70, 1.90)
    left.cyl((1.71, ty, tz), (1.90, ty, tz), 0.22, n=28)
    left.cyl((1.90, ty, tz), (1.925, ty, tz), 0.16, n=24)
    for i in range(3):
        f = (i + 1) / 4
        z = -4.22 + (-6.95 + 4.22) * f
        yb = 2.20 + (1.06 - 2.20) * f
        yt = 2.62 + (1.40 - 2.62) * f
        left.box((1.885, (yb + yt) / 2, z), (0.006, (yt - yb) / 2 - 0.02, 0.012))
    hexes(
        bolts_,
        [
            (1.925, ty + 0.11 * math.cos(a), tz + 0.11 * math.sin(a))
            for a in [i * math.pi / 3 for i in range(6)]
        ],
        (1, 0, 0),
        r=0.018,
    )
    # The rear frame: a side member from the trunnion up over the tyre, two cross beams over the
    # axle and behind it, the tail tower on the axle and the fender over each tyre.
    side = smooth2(
        [
            (tz, ty + 0.02),
            (-7.40, 1.98),
            (-7.72, 2.28),
            (-8.40, 2.32),
            (-9.30, 2.32),
            (-9.55, 2.12),
        ],
        4,
    )
    zy(left, ribbon2(side, -0.11, 0.11), 1.80, 1.90)
    zy(left, ribbon2(side[2:], 0.11, 0.13), 1.78, 1.92)
    zy(left, ribbon2(side[2:], -0.13, -0.11), 1.78, 1.92)
    # fender: a shell over the tyre, a lip down its outer edge
    fen = _arc((rz, ay), R + 0.10, 160, 58, 20)
    zy(left, ribbon2(fen, 0.0, 0.014), xt - tw / 2 - 0.06, 1.80)
    zy(left, ribbon2(fen, -0.05, 0.014), 1.78, 1.80)
    # tail tower plates on the axle, up to the cross beam
    zy(
        left,
        [(-8.25, 0.95), (-9.58, 0.95), (-9.58, 2.25), (-8.82, 2.45), (-8.25, 2.45), (-8.25, 1.45)],
        0.55,
        0.60,
    )
    # a lamp bracket out to the tail lamp
    slab(left, (0.60, 1.755, -8.92), (0.90, 1.785, -8.80))
    left.mirror_x()
    m.add(part, left.bevel(0.006, 1, 40), WHITE, "paint")
    zy(
        paint,
        [(-8.42, 2.19), (-8.78, 2.19), (-8.82, 2.25), (-8.82, 2.45), (-8.42, 2.45)],
        -1.90,
        1.90,
    )
    slab(paint, (-1.92, 2.45, -8.84), (1.92, 2.47, -8.40))
    zy(paint, [(-9.38, 1.98), (-9.60, 1.98), (-9.60, 2.24), (-9.38, 2.24)], -1.90, 1.90)
    slab(paint, (-0.60, 0.95, -9.60), (0.60, 2.25, -9.55))
    # the tower's top cover and a stiffener round its sides
    slab(paint, (-0.60, 2.215, -9.55), (0.60, 2.24, -8.80))
    for sx in (-1, 1):
        a, b = sorted((sx * 0.60, sx * 0.64))
        slab(paint, (a, 1.58, -9.55), (b, 1.62, -8.28))
    # lifting eyes on the cross beam
    for s in (-1, 1):
        zy(paint, circle2((-8.60, 2.52), 0.065, 14), s * 0.70, s * 0.73)
        dark.cyl((s * 0.69, 2.52, -8.60), (s * 0.74, 2.52, -8.60), 0.03, n=12)
    # the rear axle: a beam with spindle flanges inside the wheels
    axle = Geo().lathe(
        [
            (0.27, -0.93),
            (0.27, -0.82),
            (0.18, -0.80),
            (0.15, -0.70),
            (0.15, 0.70),
            (0.18, 0.80),
            (0.27, 0.82),
            (0.27, 0.93),
        ],
        (0.0, ay, rz),
        (1, 0, 0),
        n=24,
    )
    m.add(part, axle.bevel(0.005, 1, 40), WHITE, "dark")
    for s in (-1, 1):
        slab(dark, (s * 0.52, ay + 0.12, rz - 0.20), (s * 0.63, ay + 0.17, rz + 0.20))
        hexes(
            bolts_,
            [(s * 0.575, ay + 0.17, rz + d) for d in (-0.15, -0.05, 0.05, 0.15)],
            (0, 1, 0),
            r=0.014,
        )
    # the rear push block: a heavy box with a bare steel face and gussets
    pb = Geo()
    slab(pb, (-0.58, 1.00, -9.80), (0.58, 1.62, -9.58))
    for s in (-1, 1):
        zy(paint, [(-9.58, 1.60), (-9.58, 1.98), (-9.64, 1.98), (-9.78, 1.60)], s * 0.40, s * 0.44)
    zy(paint, [(-9.58, 1.60), (-9.58, 1.98), (-9.64, 1.98), (-9.78, 1.60)], -0.02, 0.02)
    m.add(part, pb.bevel(0.012, 2, 30), WHITE, "paint", "bumper")
    face = slab(Geo(), (-0.62, 0.98, -9.85), (0.62, 1.64, -9.80))
    m.add(part, face.bevel(0.006, 1, 40), EDGE, "baked", wear=0.6)
    hexes(
        bolts_,
        [(x, y, -9.85) for x in (-0.50, -0.17, 0.17, 0.50) for y in (1.06, 1.56)],
        (0, 0, -1),
        r=0.02,
    )
    # steel lines along each arm's inner flank, ending in hoses that drop to the bowl
    for s in (-1, 1):
        paths = []
        for k in range(2):
            y0 = 2.52 - 0.05 * k
            a = V((s * 1.705, y0, -4.35))
            b = V((s * 1.705, 1.55 - 0.05 * k, -6.60))
            paths.append([tuple(a), tuple(b)])
            lines.sweep([a, b], 0.012, n=8)
        for f in (0.2, 0.45, 0.7, 0.92):
            a = V(paths[0][0]).lerp(V(paths[0][1]), f)
            b = V(paths[1][0]).lerp(V(paths[1][1]), f)
            d = (V(paths[0][1]) - V(paths[0][0])).normalized()
            bar(
                clamps,
                (a + b) / 2 - d * 0.02,
                (a + b) / 2 + d * 0.02,
                0.022,
                (b - a).length + 0.05,
                b - a,
            )
        hose = Geo()
        for k in range(2):
            p = V(paths[k][1])
            hose.sweep(
                [p, p + V((-s * 0.02, -0.12, -0.10)), V((s * 1.66, 1.62 - 0.06 * k, -6.78))],
                0.018,
                n=8,
                fillet=0.06,
            )
        m.add(part, hose, WHITE, "dark")

    m.add(part, paint.bevel(0.008, 1, 40), WHITE, "paint")
    m.add(part, dark, WHITE, "dark")
    m.add(part, lines, LINE, "baked")
    m.add(part, clamps, CLAMP, "baked")
    if len(pins.bm.faces):
        m.add(part, pins, PIN, "baked")
    if len(ret.bm.faces):
        m.add(part, ret, "#6f6c67", "baked")
    m.add(part, bolts_, BOLT, "baked")


# ------------------------------------------------------------------------------------ bowl
@handler("scraper.bowl")
def bowl(m, sp):
    part = sp["part"]
    hw, ez, br, top = sp["bowl_hw"], sp["edge_z"], sp["bowl_rear"], sp["side_top"]
    tz, ty = sp["trunnion"][2], sp["trunnion"][1]
    rz, ay, R = sp["rear_z"], sp["axle_y"], sp["tyre_r"]
    hz, hy = sp["apron_hinge"][2], sp["apron_hinge"][1]
    fl = [tuple(p) for p in sp["floor"]]
    xo = hw + 0.06  # the side sheet's outer face
    paint, dark, pins, ret, bolts_ = Geo(), Geo(), Geo(), Geo(), Geo()
    steel = Geo()
    left = Geo()
    # Side sheets: the bowl's sides, cut back round the rear tyre.
    rc = R + 0.07
    cut = []
    for i in range(13):
        yy = top - 0.17 - i * (top - 0.17 - 0.38) / 12
        dz = math.sqrt(max(rc * rc - (yy - ay) ** 2, 0.0))
        cut.append((min(br, rz + dz), yy))
    sheet = [(ez, 0.0), (ez - 0.15, 1.30), (-4.55, top), (br, top), *cut, (-4.25, 0.25)]
    zy(left, sheet, hw, xo)
    # the rolled top rail inside the top edge, and a heavy bar on the sloped front edge
    left.cyl((hw - 0.005, top + 0.005, -4.55), (hw - 0.005, top + 0.005, br), 0.065, n=14)
    zy(
        left,
        ribbon2([(ez - 0.02, 0.45), (ez - 0.15, 1.30), (-4.55, top)], -0.04, 0.04),
        hw - 0.01,
        xo + 0.015,
    )
    # outside: a box rail along the rear of the top, vertical ribs and a belt
    zy(
        left,
        [(-5.55, top - 0.17), (br, top - 0.17), (br, top), (-5.62, top), (-5.62, top - 0.10)],
        xo,
        xo + 0.09,
    )
    for z in (-5.85, -6.65):
        zy(
            left,
            [
                (z + 0.045, 0.33),
                (z + 0.045, top - 0.17),
                (z - 0.045, top - 0.17),
                (z - 0.045, 0.33),
            ],
            xo,
            xo + 0.075,
        )
    zy(left, [(-4.30, 0.92), (-7.30, 0.98), (-7.30, 1.06), (-4.30, 1.00)], xo, xo + 0.05)
    # the trunnion: a round doubler on the sheet and the boss the draft arm turns on
    left.cyl((xo, ty, tz), (xo + 0.02, ty, tz), 0.32, n=28)
    left.cyl((xo + 0.02, ty, tz), (1.705, ty, tz), 0.17, n=24)
    # the bowl cylinder's lower clevis
    ep = V(sp["bowl_pins"][1])
    lug = hull2(
        [*circle2((ep.z, ep.y), 0.11, 14), (ep.z - 0.14, ep.y - 0.24), (ep.z + 0.1, ep.y - 0.24)]
    )
    zy(left, lug, ep.x + 0.06, ep.x + 0.085)
    slab(left, (xo, ep.y - 0.24, ep.z - 0.14), (ep.x + 0.06, ep.y - 0.10, ep.z + 0.10))
    # the apron cylinder's base clevis on the top rail's front end
    ap = V(sp["apron_pins"][0])
    lug2 = hull2(
        [*circle2((ap.z, ap.y), 0.085, 14), (ap.z - 0.18, top - 0.17), (ap.z + 0.06, ap.y - 0.16)]
    )
    zy(left, lug2, ap.x + 0.05, ap.x + 0.07)
    slab(left, (xo, ap.y - 0.20, ap.z - 0.10), (ap.x + 0.05, ap.y - 0.12, ap.z + 0.06))
    # the apron's hinge boss on the inside of the sheet's top corner
    left.cyl((hw - 0.07, hy, hz), (hw, hy, hz), 0.09, n=20)
    # the ejector's guide track under the top rail
    zy(
        left,
        [(-5.0, top - 0.16), (br + 0.02, top - 0.16), (br + 0.02, top - 0.12), (-5.0, top - 0.12)],
        hw - 0.10,
        hw,
    )
    left.mirror_x()
    m.add(part, left.bevel(0.006, 1, 40), WHITE, "paint")
    for s in (-1, 1):
        pin_x(pins, ret, (s * ep.x, ep.y, ep.z), s * xo, s * (ep.x + 0.10), 0.035)
        pin_x(pins, ret, (s * ap.x, ap.y, ap.z), s * xo, s * (ap.x + 0.085), 0.03)
        hexes(
            bolts_,
            [
                (s * 1.705, ty + 0.10 * math.cos(a), tz + 0.10 * math.sin(a))
                for a in [i * math.pi / 3 + 0.5 for i in range(6)]
            ],
            (s, 0, 0),
            r=0.016,
        )

    # The floor: an edge plate sloping down to the cutting edge, the main floor behind it.
    floor = zy(Geo(), ribbon2(list(reversed(fl)), -0.05, 0.0), -hw, hw)
    m.add(part, floor.bevel(0.005, 1, 40), WHITE, "paint", wear=0.35)
    # seams where the edge plate meets the floor and between the floor's plates
    for z, y in ((fl[1][0], fl[1][1]), (-5.90, 0.357)):
        dark.box((0.0, y + 0.002, z), (hw - 0.01, 0.003, 0.008))
    for x in (-0.95, 0.0, 0.95):
        zy(dark, [(-4.35, 0.25), (-7.50, 0.35), (-7.50, 0.29), (-4.35, 0.19)], x - 0.05, x + 0.05)
    # a rear bottom cross member behind the floor, and the top cross bar
    zy(paint, [(br, 0.30), (br, 0.56), (-7.60, 0.56), (-7.60, 0.35)], -xo, xo)
    zy(
        paint,
        [
            (br - 0.05, top - 0.10),
            (br - 0.05, top + 0.04),
            (br + 0.10, top + 0.04),
            (br + 0.10, top - 0.10),
        ],
        -xo,
        xo,
    )
    # The cutting edge: three bolt-on segments lying on the edge plate, the middle one forward.
    E = V((0.0, fl[0][1], fl[0][0]))
    d = (V((0.0, fl[1][1], fl[1][0])) - E).normalized()  # up the slope, rearward
    n = V((0.0, -d.z, d.y)) if d.y > 0 else V((0.0, d.z, -d.y))
    n = n if n.y > 0 else -n

    def seg(x0, x1, ahead):
        pts = []
        for s_, t in ((-ahead, 0.0), (0.30, 0.0), (0.30, 0.04), (-ahead + 0.035, 0.04)):
            p = E + d * s_ + n * t
            pts.append((p.z, max(p.y, 0.0)))
        return zy(steel, pts, x0, x1)

    seg(-0.50, 0.50, 0.07)
    for s in (-1, 1):
        a, b = sorted((s * 0.51, s * hw))
        seg(a, b, 0.03)
    for x in [i * 0.2 - 1.4 for i in range(15)]:
        for s_ in (0.09, 0.22):
            p = E + d * s_ + n * 0.04 + V((x, 0.0, 0.0))
            bolts_.cyl(p, p + n * 0.005, 0.02, n=6)
    # router bits on the sides' lower front corners
    for s in (-1, 1):
        rb = [
            (ez + 0.06, -0.005),
            (ez + 0.02, 0.44),
            (ez - 0.12, 0.44),
            (ez - 0.17, 0.07),
            (ez - 0.10, 0.02),
        ]
        a, b = sorted((s * (hw - 0.02), s * (xo + 0.03)))
        zy(steel, rb, a, b)
        hexes(
            bolts_,
            [(s * (xo + 0.03), y, ez - 0.06) for y in (0.10, 0.22, 0.34)],
            (s, 0, 0),
            r=0.018,
        )
        # a wear strip along the sheet's bottom edge
        a, b = sorted((s * (hw - 0.01), s * (xo + 0.012)))
        zy(steel, ribbon2([(ez - 0.17, 0.07), (-4.25, 0.25), (-7.20, 0.37)], 0.0, 0.07), a, b)
    m.add(part, steel.bevel(0.004, 1, 40), EDGE, "baked", wear=0.9)

    # The ejector's cylinder: its barrel on a strut frame behind the bowl.
    cy, cz0, cz1 = 1.35, br - 0.03, -8.45
    tail = Geo()
    for s in (-1, 1):
        tail.sweep(
            [(s * 0.55, top - 0.03, br), (s * 0.10, cy + 0.10, cz1 + 0.05)], 0.04, n=10, cap=True
        )
        tail.sweep([(s * 0.55, 0.50, br), (s * 0.10, cy - 0.10, cz1 + 0.05)], 0.04, n=10, cap=True)
    slab(tail, (-0.14, cy - 0.15, cz1 - 0.02), (0.14, cy + 0.15, cz1 + 0.08))
    m.add(part, tail.bevel(0.004, 1, 40), WHITE, "paint")
    barrel = Geo().cyl((0.0, cy, cz0), (0.0, cy, cz1 + 0.02), 0.10, n=20)
    barrel.cyl((0.0, cy, cz0 - 0.08), (0.0, cy, cz0 + 0.005), 0.115, n=20)
    barrel.sweep([(0.06, cy + 0.10, cz1 + 0.15), (0.06, cy + 0.10, cz0 - 0.10)], 0.012, n=6)
    m.add(part, barrel.bevel(0.004, 1, 40), WHITE, "paint", "cylinders")
    # the rod's end shows between the barrel and the ejector (the ejector runs off it)
    m.add(part, Geo().cyl((0.0, cy, cz0 + 0.07), (0.0, cy, cz0 - 0.08), 0.05, n=16), WHITE, "steel")

    m.add(part, paint.bevel(0.006, 1, 40), WHITE, "paint")
    m.add(part, dark, WHITE, "dark")
    m.add(part, pins, PIN, "baked")
    m.add(part, ret, "#6f6c67", "baked")
    m.add(part, bolts_, BOLT, "baked")


# ------------------------------------------------------------------------------------ apron
@handler("scraper.apron")
def apron(m, sp):
    part = sp["part"]
    hw = sp["bowl_hw"]
    hz, hy = sp["apron_hinge"][2], sp["apron_hinge"][1]
    prof = [(z, y) for y, z in sp["apron"]]  # (z, y), hinge to lip
    curve = smooth2(prof[1:], 6)  # the gate's sheet, top to lip
    paint, pins, ret, bolts_ = Geo(), Geo(), Geo(), Geo()
    w = hw - 0.03
    # The gate: a curved sheet (its outer face the curve), a top cover back to the hinge line,
    # end plates, ribs down its face and a belt across it.
    zy(paint, ribbon2(curve, 0.0, 0.035), -w, w)
    zy(paint, ribbon2([(hz + 0.12, hy + 0.10), prof[1]], -0.035, 0.0), -w, w)
    zy(paint, ribbon2(curve, 0.0, 0.17), -w - 0.03, -w)
    zy(paint, ribbon2(curve, 0.0, 0.17), w, w + 0.03)
    k0 = 3
    for x in (-1.10, -0.55, 0.0, 0.55, 1.10):
        zy(paint, ribbon2(curve[k0:-2], -0.07, 0.0), x - 0.02, x + 0.02)
    mid = curve[len(curve) // 2]
    i = len(curve) // 2
    tz_, ty_ = curve[i + 1][0] - curve[i - 1][0], curve[i + 1][1] - curve[i - 1][1]
    L = math.hypot(tz_, ty_)
    nz, ny = -ty_ / L, tz_ / L  # left of the walk: outward
    if nz < 0:
        nz, ny = -nz, -ny
    belt = V((0.0, mid[1] + ny * 0.03, mid[0] + nz * 0.03))
    bar(paint, belt - V((w, 0, 0)), belt + V((w, 0, 0)), 0.12, 0.06, (0.0, ny, nz))
    m.add(part, paint.bevel(0.006, 1, 35), WHITE, "paint")
    # The lip: a bare steel bar along the gate's foot.
    lz, ly = curve[-1]
    lip = zy(
        Geo(),
        [
            (lz + 0.06, ly - 0.05),
            (lz - 0.08, ly - 0.06),
            (lz - 0.10, ly + 0.06),
            (lz + 0.07, ly + 0.08),
        ],
        -w,
        w,
    )
    m.add(part, lip.bevel(0.004, 1, 40), EDGE, "baked", wear=0.8)
    hexes(
        bolts_,
        [(x, ly + 0.02, lz + 0.075) for x in [j * 0.3 - 1.35 for j in range(10)]],
        (0, 0, 1),
        r=0.016,
    )
    # Arms outside the bowl's sides, from the hinge down to the gate's corners, with the horn
    # above the hinge that the apron cylinder pulls on.
    cp = V(sp["apron_pins"][1])
    a3 = prof[3]  # the gate's corner the arm holds
    arm = Geo()
    x0, x1 = hw + 0.062, hw + 0.082
    zy(arm, ribbon2([(hz, hy), (a3[0] - 0.05, a3[1])], -0.09, 0.09), x0, x1)
    zy(arm, hull2(circle2((hz, hy), 0.11, 16) + circle2((cp.z, cp.y), 0.075, 12)), x0, x1)
    zy(
        arm,
        hull2(
            [
                *circle2((cp.z, cp.y), 0.075, 12),
                (cp.z + 0.12, cp.y - 0.12),
                (cp.z - 0.05, cp.y - 0.14),
            ]
        ),
        cp.x + 0.04,
        cp.x + 0.06,
    )
    slab(arm, (x0, cp.y - 0.16, cp.z - 0.06), (cp.x + 0.06, cp.y - 0.10, cp.z + 0.12))
    # the corner block joining the arm to the gate, ahead of the sheet's front edge
    slab(arm, (w - 0.02, a3[1] - 0.10, a3[0] - 0.11), (x1, a3[1] + 0.10, a3[0] + 0.03))
    arm.cyl((x0 - 0.005, hy, hz), (x1 + 0.03, hy, hz), 0.085, n=20)
    arm.mirror_x()
    m.add(part, arm.bevel(0.005, 1, 40), WHITE, "paint")
    for s in (-1, 1):
        pin_x(pins, ret, (s * cp.x, cp.y, cp.z), s * x0, s * (cp.x + 0.075), 0.028)
        pins.cyl((s * (x1 + 0.03), hy, hz), (s * (x1 + 0.045), hy, hz), 0.05, n=12)
        hexes(
            bolts_,
            [
                (s * (x1 + 0.045), hy + 0.035 * math.cos(a), hz + 0.035 * math.sin(a))
                for a in (0.3, 2.4, 4.5)
            ],
            (s, 0, 0),
            r=0.01,
            h=0.008,
        )
    m.add(part, pins, PIN, "baked")
    m.add(part, ret, "#6f6c67", "baked")
    m.add(part, bolts_, BOLT, "baked")


# ------------------------------------------------------------------------------------ ejector
@handler("scraper.ejector")
def ejector(m, sp):
    part = sp["part"]
    hw = sp["bowl_hw"]
    ez = sp["ejector_at"][2]
    fl = sp["floor"]
    floor_y = fl[-1][1]
    w = hw - 0.03
    y0, y1 = floor_y + 0.03, 1.99
    paint, dark, pins = Geo(), Geo(), Geo()
    # The pushing wall: a plate with a raked top, a bare steel strip at its foot.
    zy(
        paint,
        [(ez + 0.03, y0 + 0.05), (ez + 0.03, y1 - 0.12), (ez - 0.06, y1), (ez - 0.03, y0)],
        -w,
        w,
    )
    m.add(part, steel_strip(w, y0, ez), EDGE, "baked", wear=0.7)
    # Behind it: a frame of vertical ribs and two cross beams, and the cylinder's boss.
    for x in (-1.15, -0.55, 0.55, 1.15):
        zy(
            paint,
            [
                (ez - 0.03, y0 + 0.04),
                (ez - 0.03, y1 - 0.06),
                (ez - 0.16, y1 - 0.12),
                (ez - 0.16, y0 + 0.10),
            ],
            x - 0.025,
            x + 0.025,
        )
    for yc in (y0 + 0.20, y1 - 0.25):
        paint.box((0.0, yc, ez - 0.10), (w - 0.02, 0.07, 0.07))
    slab(paint, (-0.20, 1.18, ez - 0.30), (0.20, 1.52, ez - 0.03))
    # rollers on the floor and guide rollers in the sides' tracks
    for s in (-1, 1):
        for x in (0.85, 1.25):
            dark.cyl(
                (s * (x - 0.07), y0 + 0.045, ez - 0.12),
                (s * (x + 0.07), y0 + 0.045, ez - 0.12),
                0.05,
                n=14,
            )
            slab(
                paint,
                (s * (x - 0.10), y0 + 0.02, ez - 0.20),
                (s * (x - 0.08), y0 + 0.16, ez - 0.04),
            )
        dark.cyl(
            (s * (hw - 0.09), y1 - 0.11, ez - 0.10),
            (s * (hw - 0.01), y1 - 0.11, ez - 0.10),
            0.045,
            n=14,
        )
        slab(paint, (s * (w - 0.10), y1 - 0.20, ez - 0.16), (s * (w - 0.06), y1 - 0.05, ez - 0.04))
    m.add(part, paint.bevel(0.006, 1, 35), WHITE, "paint")
    m.add(part, dark, WHITE, "dark")
    pins.cyl((-0.24, 1.35, ez - 0.20), (0.24, 1.35, ez - 0.20), 0.035, n=12)
    m.add(part, pins, PIN, "baked")


def steel_strip(w, y0, ez):
    return slab(Geo(), (-w, y0 - 0.005, ez + 0.03), (w, y0 + 0.07, ez + 0.045)).bevel(0.003, 1, 40)
