"""The crawler excavators' own parts (excavator.py): the house with its counterweight, hood,
tanks, stack and boom foot, the car body with the swing bearing, the welded boom and stick, the
bucket and the mini's backfill blade.

Each handler gets the generator's layout (Excavator.layout()): pins as (y, z) points in the item's
frame, x the boom's middle (fx). Everything is built at rest in the item's frame and added to the
part that carries it, so it moves with that part.
"""

import math

from core import Geo
from kit import BOLT, RAW_STEEL, WHITE, Matrix_cols, V, bolt_row, bolts, handler

TOOTH = "#4a4845"  # cast tooth steel
PIN = "#a9acb0"  # bright pin ends
PIPE = "#b9bdc2"  # steel hydraulic lines
HOSE = "#1d1e20"
EXHAUST = "#3a3936"
SHIELD = "#77736e"
TAIL_LAMP = "#c0171b"


# ------------------------------------------------------------------------------------ 2D helpers
# A point in the arm's plane is (y, z), as in the generator; Geo.prism along "x" takes (z, y).
def add2(a, b):
    return (a[0] + b[0], a[1] + b[1])


def sub2(a, b):
    return (a[0] - b[0], a[1] - b[1])


def mul2(a, s):
    return (a[0] * s, a[1] * s)


def len2(a):
    return math.hypot(a[0], a[1])


def unit2(a):
    n = len2(a) or 1.0
    return (a[0] / n, a[1] / n)


def dot2(a, b):
    return a[0] * b[0] + a[1] * b[1]


def top_of(d):
    """The side 'above' a member running along d, turned +90 degrees as the generator turns it."""
    return (d[1], -d[0])


def lerp2(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def circ(c, r, n=16, a0=0.0, a1=2 * math.pi):
    full = abs(a1 - a0 - 2 * math.pi) < 1e-9
    k = n if full else n + 1
    return [
        (c[0] + r * math.cos(a0 + (a1 - a0) * i / n), c[1] + r * math.sin(a0 + (a1 - a0) * i / n))
        for i in range(k)
    ]


def hull2(pts):
    """The convex hull of 2D points, counter-clockwise."""
    p = sorted(set((round(a, 6), round(b, 6)) for a, b in pts))
    if len(p) < 3:
        return p

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lo, hi = [], []
    for q in p:
        while len(lo) >= 2 and cross(lo[-2], lo[-1], q) <= 0:
            lo.pop()
        lo.append(q)
    for q in reversed(p):
        while len(hi) >= 2 and cross(hi[-2], hi[-1], q) <= 0:
            hi.pop()
        hi.append(q)
    return lo[:-1] + hi[:-1]


def off_disc(poly, c, r, step=0.03):
    """A closed outline with every point inside the disc about c of radius r pushed out onto its
    rim: a plate's outline trimmed to stand outside a curved shell."""
    out = []
    for i in range(len(poly)):
        a, b = poly[i], poly[(i + 1) % len(poly)]
        k = max(1, int(len2(sub2(b, a)) / step))
        for j in range(k):
            p = lerp2(a, b, j / k)
            d = sub2(p, c)
            if len2(d) < r:
                p = add2(c, mul2(unit2(d), r))
            if not out or len2(sub2(out[-1], p)) > 1e-4:
                out.append(p)
    return out


def zy(pts):
    return [(p[1], p[0]) for p in pts]


def plate_x(geo, pts_yz, x0, x1):
    """A plate across x from x0 to x1 with an outline of (y, z) points."""
    geo.prism(zy(pts_yz), "x", min(x0, x1), max(x0, x1))
    return geo


def P3(x, p):
    return V((x, p[0], p[1]))


def frame_yz(d):
    """The turn whose columns are x, the 'top' side and the direction d, for a box in the plane."""
    n = top_of(d)
    return Matrix_cols(V((1, 0, 0)), V((0, n[0], n[1])), V((0, d[0], d[1])))


def polyline(keys, vals, round_frac=0.3, n=6):
    """A dense line through key (y, z) points with each inner corner rounded, and a value along
    it from the key values: [(point, value)]."""
    out = [(keys[0], vals[0])]
    for i in range(1, len(keys) - 1):
        a, b, c = keys[i - 1], keys[i], keys[i + 1]
        p0, p1 = lerp2(b, a, round_frac), lerp2(b, c, round_frac)
        v0 = vals[i] + (vals[i - 1] - vals[i]) * round_frac
        v1 = vals[i] + (vals[i + 1] - vals[i]) * round_frac
        for k in range(n + 1):
            t = k / n
            q = add2(add2(mul2(p0, (1 - t) ** 2), mul2(b, 2 * t * (1 - t))), mul2(p1, t * t))
            v = (1 - t) * v0 + t * v1 if k not in (0, n) else (v0 if k == 0 else v1)
            out.append((q, v))
    out.append((keys[-1], vals[-1]))
    return out


def offsets(line, extra=0.0):
    """Top and bottom edges of a member along a dense line of (point, half depth)."""
    tops, bots = [], []
    pts = [p for p, _ in line]
    for i, (p, h) in enumerate(line):
        a = pts[max(i - 1, 0)]
        b = pts[min(i + 1, len(pts) - 1)]
        n = top_of(unit2(sub2(b, a)))
        hh = h + extra
        tops.append(add2(p, mul2(n, hh)))
        bots.append(sub2(p, mul2(n, hh)))
    return tops, bots


def along(line, s):
    """The point and direction at a distance s along a dense line of (point, value)."""
    pts = [p for p, _ in line]
    for i in range(len(pts) - 1):
        seg = len2(sub2(pts[i + 1], pts[i]))
        if s <= seg or i == len(pts) - 2:
            d = unit2(sub2(pts[i + 1], pts[i]))
            return add2(pts[i], mul2(d, min(s, seg))), d
        s -= seg
    return pts[-1], unit2(sub2(pts[-1], pts[-2]))


def cut_line(line, s0, s1):
    """The part of a dense line from s0 to s1 along it, as (point, value) pairs."""
    pts = [p for p, _ in line]
    cum = [0.0]
    for i in range(len(pts) - 1):
        cum.append(cum[-1] + len2(sub2(pts[i + 1], pts[i])))
    s1 = min(s1, cum[-1])

    def at(s):
        for i in range(len(pts) - 1):
            if s <= cum[i + 1] or i == len(pts) - 2:
                t = (s - cum[i]) / max(cum[i + 1] - cum[i], 1e-9)
                return lerp2(pts[i], pts[i + 1], t), line[i][1] + (line[i + 1][1] - line[i][1]) * t
        return line[-1]

    out = [at(s0)]
    out += [line[i] for i in range(len(pts)) if s0 + 1e-6 < cum[i] < s1 - 1e-6]
    out.append(at(s1))
    return out


def line_len(line):
    return sum(len2(sub2(line[i + 1][0], line[i][0])) for i in range(len(line) - 1))


# ------------------------------------------------------------------------------------ fittings
def pin_end(steel, dark, c, out, r, sc, up=(0.0, 1.0, 0.0)):
    """A pin's end on a face at c looking along out: the pin's head, and a retainer plate held
    by two bolts across it."""
    c, out = V(c), V(out).normalized()
    h = max(0.006, 0.014 * sc)
    steel.cyl(c - out * 0.004, c + out * h, r, n=16)
    u = V(up)
    u = (u - out * u.dot(out)).normalized()
    w = out.cross(u)
    t = max(0.005, 0.012 * sc)
    pc = c + out * (h + t / 2) + u * r * 0.15
    dark.box(pc, (r * 1.55, r * 0.34, t / 2), Matrix_cols(w, u, out))
    for s in (-1, 1):
        p = pc + w * s * r * 1.15 + out * t / 2
        dark.cyl(p - out * 0.002, p + out * max(0.006, 0.014 * sc), max(0.007, r * 0.22), n=6)


def tread(geo, c, half_x, half_z, y, step=0.07):
    """A tread plate on a flat top at height y: the plate and its raised diamond pattern."""
    geo.box((c[0], y + 0.003, c[1]), (half_x, 0.003, half_z))
    nx, nz = max(1, int(half_x * 2 / step)), max(1, int(half_z * 2 / step))
    for i in range(nx):
        for k in range(nz):
            x = c[0] - half_x + (i + 0.5) * 2 * half_x / nx
            z = c[1] - half_z + (k + 0.5) * 2 * half_z / nz
            ang = math.radians(45 if (i + k) % 2 else -45)
            R = Matrix_cols(
                V((math.cos(ang), 0, -math.sin(ang))),
                V((0, 1, 0)),
                V((math.sin(ang), 0, math.cos(ang))),
            )
            geo.box((x, y + 0.008, z), (0.004, 0.0025, step * 0.28), R)
    return geo


def louvres(back, slats, c, normal, half_w, half_h, along_axis, n, depth=0.02):
    """A louvre panel on a face: a dark recess and n slanted slats across it. along_axis is the
    slats' long direction (in the face), normal the face's outward normal."""
    nrm, a = V(normal).normalized(), V(along_axis).normalized()
    u = nrm.cross(a).normalized()  # across the slats, in the face
    if u.y < 0:
        u = -u
    c = V(c)
    R = Matrix_cols(a, u, nrm) if a.cross(u).dot(nrm) > 0 else Matrix_cols(-a, u, nrm)
    back.box(c + nrm * 0.003, (half_w, half_h, 0.004), R)
    for i in range(n):
        p = c + u * (-half_h + (i + 0.5) * 2 * half_h / n) + nrm * 0.008
        q = (u * math.cos(math.radians(55)) + nrm * math.sin(math.radians(55))).normalized()
        Rs = Matrix_cols(a, q, a.cross(q))
        slats.box(p, (half_w * 0.97, depth * 0.5, 0.003), Rs)


def louvre_panel(m, part, c, normal, half_w, half_h, along_axis, n, area=None):
    back, slats = Geo(), Geo()
    louvres(back, slats, c, normal, half_w, half_h, along_axis, n)
    m.add(part, back, WHITE, "dark", tag="excavator")
    m.add(part, slats.bevel(0.0015, 1, 40), WHITE, "paint", area, tag="excavator")


def latch(geo, c, normal, sc=1.0):
    """A door latch: a small plate and a T handle on a face."""
    c, n = V(c), V(normal).normalized()
    a = V((0, 1, 0)) if abs(n.y) < 0.7 else V((1, 0, 0))
    b = n.cross(a)
    R = Matrix_cols(b, a, n) if b.cross(a).dot(n) > 0 else Matrix_cols(-b, a, n)
    geo.box(c + n * 0.004, (0.025 * sc, 0.035 * sc, 0.004), R)
    geo.cyl(c + n * 0.006, c + n * 0.022 * sc, 0.008 * sc, n=8)
    geo.cyl(
        c + n * 0.022 * sc - b * 0.028 * sc, c + n * 0.022 * sc + b * 0.028 * sc, 0.006 * sc, n=8
    )


def hinge(geo, p0, p1, r, count=2):
    """Hinge knuckles along a door's edge from p0 to p1."""
    p0, p1 = V(p0), V(p1)
    d = (p1 - p0).normalized()
    L = (p1 - p0).length
    k = L / (count * 2 + 1)
    for i in range(count):
        a = p0 + d * k * (1 + 2 * i)
        geo.cyl(a, a + d * k, r, n=10)


def doors_x(m, part, x, normal_x, y0, y1, z0, z1, panels, sc, area=None, louvre=(), gap=0.012):
    """Door panels on a side face at x (facing normal_x): raised panels with the seam between
    them, hinges at the top edge and a latch at the bottom of each. louvre lists the panels that
    get a louvre panel."""
    pan, fit = Geo(), Geo()
    L = (z1 - z0) / panels
    t = 0.008
    for i in range(panels):
        a, b = z0 + i * L + gap / 2, z0 + (i + 1) * L - gap / 2
        pan.box(
            (x + normal_x * t / 2, (y0 + y1) / 2, (a + b) / 2), (t / 2, (y1 - y0) / 2, (b - a) / 2)
        )
        hinge(
            fit,
            (x + normal_x * (t + 0.006), y1 - 0.02, a + 0.05),
            (x + normal_x * (t + 0.006), y1 - 0.02, b - 0.05),
            0.008 * max(sc, 0.6),
        )
        latch(
            fit,
            (x + normal_x * t, y0 + 0.07 * max(sc, 0.6), b - 0.08 * max(sc, 0.6)),
            (normal_x, 0, 0),
            max(sc, 0.6),
        )
        if i in louvre:
            hh = (y1 - y0) * 0.32
            louvre_panel(
                m,
                part,
                (x + normal_x * t, (y0 + y1) / 2 + 0.02, (a + b) / 2),
                (normal_x, 0, 0),
                (b - a) / 2 - 0.06,
                hh,
                (0, 0, 1),
                max(4, int(hh * 2 / 0.045)),
                area,
            )
    m.add(part, pan.bevel(0.003, 1, 40), WHITE, "paint", area, tag="excavator")
    m.add(part, fit.bevel(0.0015, 1, 40), WHITE, "dark", tag="excavator")


# ------------------------------------------------------------------------------------ car body
@handler("excavator.carbody")
def carbody(m, L):
    part = "base"
    sc = max(L["scale"], 0.45)
    yb, ys = L["car_y0"], L["y0"]
    R = L["ring_r"]
    xf = L["gauge"] / 2 - 0.30 * 0.52 * L["shoe_w"]  # the track frame's inner face
    cl = L["car_len"]
    body = Geo()
    # The centre drum under the swing bearing and its top plate.
    body.lathe([(0.78 * R, yb + 0.10 * sc), (0.80 * R, ys - 0.17 * sc)], (0, 0, 0), (0, 1, 0), n=16)
    body.lathe(
        [(R + 0.04 * sc, ys - 0.17 * sc), (R + 0.04 * sc, ys - 0.10 * sc)],
        (0, 0, 0),
        (0, 1, 0),
        n=48,
    )
    # The X frame: four box legs from the drum out to the track frames.
    for sx in (-1, 1):
        for sz in (-1, 1):
            a = math.atan2(cl * 0.85, xf)
            ca, sa = math.cos(a), math.sin(a)
            # Inner section at the drum, outer at the track frame.
            secs = []
            for (cx, cz), hwid, y0_, y1_ in (
                ((0.35 * R * ca, 0.35 * R * sa), 0.34 * R, yb + 0.06 * sc, ys - 0.20 * sc),
                ((xf - 0.02, cl * 0.85), 0.26 * R, yb + 0.02 * sc, yb + 0.42 * sc),
            ):
                px, pz = -sa, ca  # across the leg in plan
                ring_ = [
                    V((sx * (cx + px * s * hwid), y, sz * (cz + pz * s * hwid)))
                    for s, y in ((-1, y0_), (1, y0_), (1, y1_), (-1, y1_))
                ]
                secs.append(ring_)
            body.loft(secs)
    # A pad on each track frame's inner face where the legs land.
    for sx in (-1, 1):
        body.box((sx * (xf - 0.03), yb + 0.24 * sc, 0.0), (0.035, 0.22 * sc, cl * 1.08))
    m.add(part, body.bevel(0.012 * sc, 2, 30), WHITE, "paint", "carbody", tag="excavator")
    # The swing bearing: the outer race bolted to the car body, the inner race under the house.
    race = Geo().lathe(
        [
            (R, ys - 0.10 * sc),
            (R, ys - 0.045 * sc),
            (R - 0.10 * sc, ys - 0.045 * sc),
            (R - 0.10 * sc, ys - 0.10 * sc),
        ],
        (0, 0, 0),
        (0, 1, 0),
        n=64,
        closed=True,
    )
    bolts(
        race,
        (0, ys - 0.045 * sc, 0),
        (0, 1, 0),
        R - 0.045 * sc,
        40 if sc > 0.6 else 24,
        r=0.014 * sc,
        h=0.012 * sc,
    )
    m.add(part, race.bevel(0.003, 1, 40), WHITE, "dark", tag="excavator")
    inner = Geo().lathe(
        [
            (R - 0.065 * sc, ys - 0.045 * sc),
            (R - 0.065 * sc, ys - 0.004),
            (R - 0.20 * sc, ys - 0.004),
            (R - 0.20 * sc, ys - 0.045 * sc),
        ],
        (0, 0, 0),
        (0, 1, 0),
        n=64,
        closed=True,
    )
    m.add("house", inner.bevel(0.003, 1, 40), "#56585c", "baked", tag="excavator")
    # Travel motor guards: a bent cover over each motor and its hoses, inboard of the sprocket.
    zs, y_s, rs = L["sprocket"]
    zs_dir = 1.0 if zs > 0 else -1.0
    guard = Geo()
    w = 0.42 * L["shoe_w"] + 0.10 * sc
    for sx in (-1, 1):
        x1 = sx * xf
        x0 = sx * (xf - w)
        out = [
            (zs - zs_dir * 0.62 * rs, y_s - 0.30 * rs),
            (zs - zs_dir * 0.62 * rs, y_s + 0.55 * rs),
            (zs - zs_dir * 0.30 * rs, y_s + 0.78 * rs),
            (zs + zs_dir * 0.75 * rs, y_s + 0.78 * rs),
            (zs + zs_dir * 1.05 * rs, y_s + 0.45 * rs),
            (zs + zs_dir * 1.05 * rs, y_s - 0.30 * rs),
        ]
        guard.prism(out, "x", min(x0, x1), max(x0, x1))
        bolt_row(
            guard,
            (x0 + sx * 0.03, y_s + 0.78 * rs, zs - zs_dir * 0.15 * rs),
            (x0 + sx * 0.03, y_s + 0.78 * rs, zs + zs_dir * 0.6 * rs),
            3,
            (0, 1, 0),
            r=0.012 * sc,
            h=0.008 * sc,
        )
    m.add(part, guard.bevel(0.008 * sc, 2, 30), WHITE, "paint", "carbody", tag="excavator")
    if L.get("blade"):
        _blade_mounts(m, L, sc)


def _blade_mounts(m, L, sc):
    """The mini's blade mounts on the car body's front: the arms' pivot lugs and the lift
    cylinder's base lugs."""
    part = "base"
    _bx, by, bz = L["blade_at"]
    cyl = L["blade_cyl_base"]
    cl = L["car_len"]
    g, pins, dark = Geo(), Geo(), Geo()
    # A cross beam on the car body's front.
    z0 = cl - 0.10
    g.box((0, by + 0.02, z0 + 0.12), (0.56, 0.11, 0.13))
    for x in (-0.45, 0.45):
        for s in (-1, 1):
            xa = x + s * 0.048
            plate_x(
                g,
                hull2(
                    [
                        *circ((by, bz), 0.055, 12),
                        (by - 0.09, z0 + 0.12),
                        (by + 0.12, z0 + 0.12),
                        (by + 0.12, z0),
                    ]
                ),
                xa - 0.008,
                xa + 0.008,
            )
        pins.cyl((x - 0.062, by, bz), (x + 0.062, by, bz), 0.022, n=12)
        for s in (-1, 1):
            pin_end(pins, dark, (x + s * 0.056, by, bz), (s, 0, 0), 0.022, sc)
    # The lift cylinder's base: a pair of lugs, the cylinder's cap eye between them.
    ew = 0.07 * 0.85 / 2 + 0.004
    for s in (-1, 1):
        plate_x(
            g,
            hull2(
                [
                    *circ(cyl, 0.05, 12),
                    (by + 0.12, z0 + 0.2),
                    (by - 0.05, z0 + 0.22),
                    (by + 0.12, z0 + 0.02),
                ]
            ),
            s * ew,
            s * (ew + 0.018),
        )
        pin_end(pins, dark, (s * (ew + 0.018), cyl[0], cyl[1]), (s, 0, 0), 0.018, sc)
    pins.cyl((-(ew + 0.02), cyl[0], cyl[1]), (ew + 0.02, cyl[0], cyl[1]), 0.016, n=10)
    m.add(part, g.bevel(0.004, 1, 40), WHITE, "paint", "carbody", tag="excavator")
    m.add(part, pins, PIN, "baked", tag="excavator")
    m.add(part, dark, WHITE, "dark", tag="excavator")


# ------------------------------------------------------------------------------------ house
def _sc(L):
    return max(L["scale"], 0.45)


def plan_outline(xh, z0, z1, rc, n=10):
    """A house's plan, [(x, z)]: x +- xh from z0 to z1, its rear corners cut round by a circle of
    radius rc about the slew axis, so nothing reaches past the tail swing's circle."""
    if math.hypot(xh, z0) <= rc:
        return [(xh, z1), (xh, z0), (-xh, z0), (-xh, z1)]
    zc = -math.sqrt(max(rc * rc - xh * xh, 0.0))
    xc = math.sqrt(max(rc * rc - z0 * z0, 0.0))
    a0, a1 = math.atan2(zc, xh), math.atan2(z0, xc)
    arc = [
        (rc * math.cos(a0 + (a1 - a0) * i / n), rc * math.sin(a0 + (a1 - a0) * i / n))
        for i in range(n + 1)
    ]
    return [(xh, z1), *arc, *[(-x, z) for x, z in reversed(arc)], (-xh, z1)]


def side_start(x, z0, rc):
    """Where a side face at x begins, from the rear, on a plan cut round by plan_outline."""
    if abs(x) >= rc:
        return z0
    return max(z0, -math.sqrt(rc * rc - x * x))


@handler("excavator.deck")
def deck(m, L):
    part = "house"
    sc = _sc(L)
    y0, dk, hw, zr, zf = L["y0"], L["deck"], L["hw"], L["zr"], L["zf"]
    dh = dk - y0
    zb = zr * 0.80 + 0.04  # behind this the counterweight
    ylow = y0 + 0.14 * dh
    # The skirt: the house's sides from the frame up to the deck, its corners rounded.
    rc = -zr - 0.012  # inside the counterweight's rear face
    skirt = Geo().prism(plan_outline(hw - 0.05, zb, zf - 0.05, rc), "y", ylow, dk)
    m.add(part, skirt.bevel(0.025 * sc, 3, 30), WHITE, "paint", tag="excavator")
    # The revolving frame under it, in black.
    frame = Geo().prism(
        plan_outline(hw - 0.14, zb - 0.1, zf - 0.2, -zr - 0.09 * sc), "y", y0 + 0.004, ylow + 0.01
    )
    m.add(part, frame.bevel(0.01, 1, 30), WHITE, "dark", tag="excavator")
    # Door panels down both sides, with louvres where the pumps and radiator breathe.
    zd = side_start(hw - 0.05, zb, rc) + 0.06
    n = max(2, round((zf - 0.10 - zd) / (0.95 * sc)))
    yd0, yd1 = ylow + 0.03 * sc, dk - 0.04 * sc
    doors_x(m, part, hw - 0.05, 1, yd0, yd1, zd, zf - 0.12, n, sc, louvre=(0,))
    doors_x(
        m,
        part,
        -(hw - 0.05),
        -1,
        yd0,
        yd1,
        zd,
        zf - 0.12,
        n,
        sc,
        louvre=(0, 1) if n > 2 else (0,),
    )
    # The deck's edge: a dark angle along both top edges, and a rub strip at the frame line.
    edge = Geo()
    for s in (-1, 1):
        for x, y, h, z0 in (
            (hw - 0.045, dk + 0.006, (0.018, 0.008), side_start(hw - 0.027, zb, rc) + 0.04),
            (hw - 0.04, ylow + 0.012, (0.012, 0.012), side_start(hw - 0.028, zb, rc) + 0.05),
        ):
            edge.box((s * x, y, (z0 + zf) / 2), (h[0], h[1], (zf - z0) / 2 - 0.02))
    m.add(part, edge.bevel(0.003, 1, 40), WHITE, "dark", tag="excavator")
    # Tread plate on the deck that shows: between the boom and the cab, and ahead of the cab.
    tp = Geo()
    fx, bw = L["fx"], L["boom_hw"]
    cx, chw = L["cab_x"], L["cab_hw"]
    xa, xb = fx + bw + 0.08 * sc, cx - chw - 0.01
    if xb - xa > 0.08:
        tread(
            tp,
            ((xa + xb) / 2, (L["cab_z0"] + zf) / 2),
            (xb - xa) / 2,
            (zf - 0.08 - L["cab_z0"]) / 2,
            dk,
            0.07 * sc,
        )
    if zf - L["cab_z1"] > 0.10:
        tread(
            tp,
            (cx, (L["cab_z1"] + zf - 0.06) / 2),
            chw,
            (zf - 0.06 - L["cab_z1"]) / 2,
            dk,
            0.07 * sc,
        )
    if len(tp.bm.faces):
        m.add(part, tp, "#6f7276", "baked", tag="excavator", wear=0.3)
    # Steps up the right front corner, onto the tanks.
    st = Geo()
    sx = L["rx0"] + 0.22 * sc
    for y, dz in ((y0 + 0.45 * dh, 0.20 * sc), (dk + 0.45 * L["tank_h"], 0.16 * sc)):
        st.box((sx, y - 0.03 * sc, zf + dz / 2 - 0.02), (0.18 * sc, 0.03 * sc, dz / 2 + 0.02))
    m.add(part, st.bevel(0.004, 1, 40), WHITE, "dark", tag="excavator")
    tt = Geo()
    for y, dz in ((y0 + 0.45 * dh, 0.20 * sc), (dk + 0.45 * L["tank_h"], 0.16 * sc)):
        tread(tt, (sx, zf + dz / 2 - 0.01), 0.17 * sc, dz / 2, y, 0.05 * sc)
    m.add(part, tt, "#6f7276", "baked", tag="excavator", wear=0.3)
    # The tool box under the right front, with its lid's latch (no room on a mini's skirt).
    if L["ez1"] - L["ez0"] < 0.15:
        return
    tb = Geo()
    tz = zf - 0.55 * sc
    tb.box((-(hw - 0.01), ylow + 0.30 * dh, tz), (0.04, 0.25 * dh, 0.30 * sc))
    m.add(part, tb.bevel(0.006, 2, 30), WHITE, "paint", tag="excavator")
    fit = Geo()
    latch(fit, (-(hw + 0.03), ylow + 0.40 * dh, tz), (-1, 0, 0), sc)
    m.add(part, fit, WHITE, "dark", tag="excavator")


@handler("excavator.counterweight")
def counterweight(m, L):
    part = "house"
    sc = _sc(L)
    y0, dk, hw, zr = L["y0"], L["deck"], L["hw"], L["zr"]
    Rr = -zr
    ri = 0.80 * Rr
    yb, yt = y0 + 0.05, dk + L["cw_h"]
    span = math.asin(min(1.0, (hw - 0.02) / Rr))
    if -Rr * math.cos(span) > zr * 0.80 + 0.04:
        # A zero tail swing casting wraps on along the sides: end it inside the skirts.
        span = math.asin(min(1.0, (hw - 0.065) / (Rr + 0.02 * sc)))
    prof = [
        (ri, yb),
        (Rr - 0.07 * sc, yb),
        (Rr - 0.01 * sc, yb + 0.10 * sc),
        (Rr + 0.015 * sc, (yb + yt) / 2 - 0.05 * sc),
        (Rr, yt - 0.16 * sc),
        (Rr - 0.06 * sc, yt - 0.04 * sc),
        (Rr - 0.16 * sc, yt),
        (ri, yt),
    ]
    na = 30
    rings = []
    for i in range(na + 1):
        a = -span + 2 * span * i / na
        rings.append([V((r * math.sin(a), y, -r * math.cos(a))) for r, y in prof])
    cw = Geo().loft(rings)
    m.add(part, cw.bevel(0.02 * sc, 2, 30), WHITE, "paint", "counterweight", tag="excavator")
    # The joint to the frame: a dark band under the casting.
    band = Geo()
    rings = []
    for i in range(na + 1):
        a = -span * 0.97 + 2 * span * 0.97 * i / na
        rings.append(
            [
                V((r * math.sin(a), y, -r * math.cos(a)))
                for r, y in (
                    (ri + 0.02, y0 + 0.01),
                    (Rr - 0.09 * sc, y0 + 0.01),
                    (Rr - 0.09 * sc, yb + 0.01),
                    (ri + 0.02, yb + 0.01),
                )
            ]
        )
    band.loft(rings)
    m.add(part, band, WHITE, "dark", tag="excavator")
    # Lifting eyes on top, and the recesses of the bolts that hold it to the frame.
    fit, dark = Geo(), Geo()
    rm = (ri + Rr) / 2 - 0.04 * sc
    for s in (-1, 1):
        a = s * span * 0.55
        c = V((rm * math.sin(a), yt + 0.035 * sc, -rm * math.cos(a)))
        tang = V((math.cos(a), 0, math.sin(a)))
        fit.lathe(
            [
                (0.075 * sc, -0.022 * sc),
                (0.075 * sc, 0.022 * sc),
                (0.038 * sc, 0.022 * sc),
                (0.038 * sc, -0.022 * sc),
            ],
            c,
            tang,
            n=16,
            closed=True,
        )
        fit.box(
            c - V((0, 0.04 * sc, 0)),
            (0.06 * sc, 0.012 * sc, 0.06 * sc),
            Matrix_cols(tang, V((0, 1, 0)), tang.cross(V((0, 1, 0)))),
        )
    for a in (-0.75 * span, -0.25 * span, 0.25 * span, 0.75 * span):
        c = V((rm * math.sin(a), yt, -rm * math.cos(a)))
        dark.cyl(c - V((0, 0.006, 0)), c + V((0, 0.002, 0)), 0.045 * sc, n=12)
        fit.cyl(c, c + V((0, 0.014 * sc, 0)), 0.022 * sc, n=6)
    m.add(part, fit.bevel(0.002, 1, 40), WHITE, "paint", "counterweight", tag="excavator")
    m.add(part, dark, WHITE, "dark", tag="excavator")
    # Tail lamps in the rear face.
    lamps, rims = Geo(), Geo()
    for s in (-1, 1):
        a = s * span * 0.72
        rr = Rr + 0.012 * sc
        c = V((rr * math.sin(a), (yb + yt) / 2 + 0.05 * sc, -rr * math.cos(a)))
        o = V((math.sin(a), 0, -math.cos(a)))
        rims.cyl(c - o * 0.02, c + o * 0.012, 0.05 * sc, n=16)
        lamps.cyl(c + o * 0.012, c + o * 0.018, 0.04 * sc, n=16)
    m.add(part, rims, WHITE, "dark", tag="excavator")
    m.add(part, lamps, TAIL_LAMP, "lamp", tag="excavator", ao=0.0)


@handler("excavator.hood")
def hood(m, L):
    part = "house"
    sc = _sc(L)
    dk, hw, hh = L["deck"], L["hw"], L["hood_h"]
    z0, z1 = L["ez0"], L["ez1"]
    if z1 - z0 < 0.15:
        return  # a zero tail swing house has no hood behind the cab: the engine is under the tanks'
    xw = hw - 0.07
    core = Geo().box(
        (0, dk + (hh - 0.012) / 2, (z0 + z1) / 2), (xw, (hh - 0.012) / 2, (z1 - z0) / 2)
    )
    m.add(part, core.bevel(0.035 * sc, 3, 30), WHITE, "paint", tag="excavator")
    # The two lids on top, split down the middle, each with its hinges and a latch.
    lid, fit = Geo(), Geo()
    for s in (-1, 1):
        xa, xb = s * 0.008, s * (xw - 0.03)
        lid.box(
            ((xa + xb) / 2, dk + hh - 0.008, (z0 + z1) / 2),
            (abs(xb - xa) / 2, 0.008, (z1 - z0) / 2 - 0.03),
        )
        hinge(
            fit,
            (xb - s * 0.01, dk + hh + 0.006, z0 + 0.06),
            (xb - s * 0.01, dk + hh + 0.006, z1 - 0.06),
            0.009 * sc,
            2,
        )
        latch(fit, (s * 0.06 * sc, dk + hh, z1 - 0.12 * sc), (0, 1, 0), sc)
    m.add(part, lid.bevel(0.004, 1, 40), WHITE, "paint", tag="excavator")
    # Side doors on both sides, the left's louvred over the radiator, the right's over the engine.
    for s in (-1, 1):
        doors_x(
            m,
            part,
            s * xw,
            s,
            dk + 0.04 * sc,
            dk + hh - 0.06 * sc,
            z0 + 0.04,
            z1 - 0.04,
            2,
            sc,
            louvre=(0, 1) if s > 0 else (0,),
        )
    # The engine's top grille behind the stack.
    gx0, gx1 = -xw * 0.80, -xw * 0.08
    louvre_panel(
        m,
        part,
        ((gx0 + gx1) / 2, dk + hh, z0 + (z1 - z0) * 0.62),
        (0, 1, 0),
        (z1 - z0) * 0.18,
        (gx1 - gx0) / 2,
        (0, 0, 1),
        8,
    )
    m.add(part, fit.bevel(0.0015, 1, 40), WHITE, "dark", tag="excavator")
    _precleaner(m, part, (-xw * 0.35, dk + hh, z1 - 0.30 * sc), sc)


def _precleaner(m, part, base, sc):
    """The air intake's precleaner: a stub, a bowl and a domed cap."""
    b = V(base)
    up = V((0, 1, 0))
    g = Geo().lathe(
        [
            (0.035 * sc, 0.0),
            (0.035 * sc, 0.10 * sc),
            (0.075 * sc, 0.11 * sc),
            (0.08 * sc, 0.20 * sc),
            (0.07 * sc, 0.23 * sc),
            (0.03 * sc, 0.245 * sc),
        ],
        b,
        up,
        n=20,
    )
    m.add(part, g.bevel(0.002, 1, 40), WHITE, "dark", tag="excavator")
    bowl = Geo().lathe([(0.083 * sc, 0.125 * sc), (0.083 * sc, 0.165 * sc)], b, up, n=20)
    m.add(part, bowl, "#5a6a74", "baked", tag="excavator")


@handler("excavator.tanks")
def tanks(m, L):
    part = "house"
    sc = _sc(L)
    dk, th = L["deck"], L["tank_h"]
    x0, x1 = L["rx0"], L["rx1"]
    z0, z1 = L["ez1"], L["zf"] - 0.05
    compact = L["ez1"] - L["ez0"] < 0.15
    Lz = z1 - z0
    gap = 0.014
    # Rear to front: on the large house the hydraulic tank, the fuel tank and the storage box;
    # on the zero tail swing house the engine cover and the tanks' cover.
    cuts = [0.0, 0.46, 1.0] if compact else [0.0, 0.36, 0.70, 1.0]
    body, fit, dark = Geo(), Geo(), Geo()
    for i in range(len(cuts) - 1):
        a, b = z0 + cuts[i] * Lz + (gap / 2 if i else 0), z0 + cuts[i + 1] * Lz - gap / 2
        top = dk + th - (0.0 if i == len(cuts) - 2 or compact else 0.02 * sc)
        body.box(
            ((x0 + x1) / 2, (dk + top) / 2, (a + b) / 2),
            ((x1 - x0) / 2, (top - dk) / 2, (b - a) / 2),
        )
    m.add(part, body.bevel(0.03 * sc, 3, 30), WHITE, "paint", tag="excavator")
    # Catwalk tread on top of every section.
    tp = Geo()
    for i in range(len(cuts) - 1):
        a, b = z0 + cuts[i] * Lz + 0.05, z0 + cuts[i + 1] * Lz - 0.05
        if compact and i == 0:
            continue
        top = dk + th - (0.0 if i == len(cuts) - 2 or compact else 0.02 * sc)
        tread(
            tp,
            ((x0 + x1) / 2 + 0.03, (a + b) / 2),
            (x1 - x0) / 2 - 0.08,
            (b - a) / 2,
            top,
            0.075 * sc,
        )
    m.add(part, tp, "#6f7276", "baked", tag="excavator", wear=0.3)
    xo = x0  # the outer (right) face
    if compact:
        # The engine cover: louvres on its side and top, the radiator's grille at its rear.
        a, b = z0, z0 + cuts[1] * Lz - gap / 2
        louvre_panel(
            m,
            part,
            (xo, dk + th * 0.55, (a + b) / 2),
            (-1, 0, 0),
            (b - a) / 2 - 0.08,
            th * 0.28,
            (0, 0, 1),
            7,
        )
        louvre_panel(
            m,
            part,
            ((x0 + x1) / 2 + 0.05, dk + th, (a + b) / 2 + 0.04),
            (0, 1, 0),
            (b - a) / 2 - 0.12,
            (x1 - x0) / 2 - 0.12,
            (0, 0, 1),
            7,
        )
        hinge(
            fit,
            (xo - 0.012, dk + th - 0.04, a + 0.05),
            (xo - 0.012, dk + th - 0.04, b - 0.05),
            0.008,
        )
        latch(fit, (xo, dk + 0.08, b - 0.08), (-1, 0, 0), sc)
        _precleaner(m, part, (x1 - 0.12, dk + th, a + 0.14), sc)
        # The tanks' cover: its fuel cap and the hydraulic tank's sight gauge.
        a, b = z0 + cuts[1] * Lz + gap / 2, z1
        _cap(fit, dark, ((x0 + x1) / 2 - 0.06, dk + th, b - 0.15), sc)
        _gauge(dark, (xo, dk + th * 0.5, a + 0.12), sc)
        latch(fit, (xo, dk + 0.08, b - 0.10), (-1, 0, 0), sc)
        hinge(
            fit,
            (xo - 0.012, dk + th - 0.04, a + 0.05),
            (xo - 0.012, dk + th - 0.04, b - 0.05),
            0.008,
        )
    else:
        hyd = (z0, z0 + cuts[1] * Lz)
        fuel = (z0 + cuts[1] * Lz, z0 + cuts[2] * Lz)
        box_ = (z0 + cuts[2] * Lz, z1)
        _cap(fit, dark, ((x0 + x1) / 2 - 0.05, dk + th - 0.02 * sc, (fuel[0] + fuel[1]) / 2), sc)
        _cap(
            fit,
            dark,
            ((x0 + x1) / 2 + 0.12, dk + th - 0.02 * sc, (hyd[0] + hyd[1]) / 2 + 0.15),
            sc * 0.8,
        )
        # The hydraulic tank's breather and sight gauge, the fuel level gauge.
        fit.cyl(
            ((x0 + x1) / 2 - 0.15, dk + th - 0.02 * sc, hyd[0] + 0.2),
            ((x0 + x1) / 2 - 0.15, dk + th + 0.09 * sc, hyd[0] + 0.2),
            0.035 * sc,
            n=12,
        )
        _gauge(dark, (xo, dk + th * 0.5, (hyd[0] + hyd[1]) / 2), sc)
        _gauge(dark, (xo, dk + th * 0.55, fuel[0] + 0.2), sc * 0.7)
        # The storage box's door, the battery box's under it.
        pan = Geo()
        for (a, b), (ya, yb) in (
            ((box_[0] + 0.06, box_[1] - 0.06), (dk + th * 0.38, dk + th - 0.08)),
            ((box_[0] + 0.06, box_[1] - 0.06), (dk + 0.05, dk + th * 0.38 - 0.02)),
        ):
            pan.box((xo - 0.004, (ya + yb) / 2, (a + b) / 2), (0.004, (yb - ya) / 2, (b - a) / 2))
            latch(fit, (xo - 0.008, ya + 0.08, b - 0.10), (-1, 0, 0), sc)
            hinge(fit, (xo - 0.014, yb - 0.02, a + 0.05), (xo - 0.014, yb - 0.02, b - 0.05), 0.008)
        m.add(part, pan.bevel(0.003, 1, 40), WHITE, "paint", tag="excavator")
    m.add(part, fit.bevel(0.0015, 1, 40), WHITE, "dark", tag="excavator")
    m.add(part, dark, WHITE, "dark", tag="excavator")


def _cap(fit, dark, c, sc):
    """A filler cap: a neck, a knurled cap and its tether."""
    c = V(c)
    dark.cyl(c, c + V((0, 0.02 * sc, 0)), 0.065 * sc, n=16)
    fit.cyl(c + V((0, 0.02 * sc, 0)), c + V((0, 0.06 * sc, 0)), 0.05 * sc, n=12)
    fit.box(c + V((0, 0.07 * sc, 0)), (0.045 * sc, 0.01 * sc, 0.008 * sc))


def _gauge(dark, c, sc):
    """A sight gauge on a tank's right face: a dark frame round an amber window."""
    c = V(c)
    dark.box(c + V((-0.006, 0, 0)), (0.006, 0.09 * sc, 0.03 * sc))
    dark.box(c + V((-0.012, 0, 0)), (0.004, 0.07 * sc, 0.014 * sc))


@handler("excavator.stack")
def stack(m, L):
    part = "house"
    sc = _sc(L)
    x, y, z = L["stack"]
    r, h = L["stack_r"], L["stack_h"]
    top = y + h
    compact = L["ez1"] - L["ez0"] < 0.15
    if compact:
        y = L["deck"] + L["tank_h"]
    base = V((x, y, z))
    flange = Geo().cyl(base - V((0, 0.005, 0)), base + V((0, 0.018 * sc, 0)), r * 1.7, n=16)
    m.add(part, flange.bevel(0.003, 1, 40), WHITE, "dark", tag="excavator")
    # The pipe, a slight bend at its top and the tip cut on a slant.
    pipe = Geo().lathe([(r, -0.002), (r, top - y - 0.04 * sc)], base, V((0, 1, 0)), n=16, cap=True)
    t0 = V((x, top - 0.04 * sc, z))
    pipe.cyl(t0, t0 + V((0, 0.06 * sc, 0.015 * sc)), r * 1.05, n=16)
    m.add(part, pipe.bevel(0.002, 1, 40), EXHAUST, "baked", tag="excavator")
    # The heat shield round the lower pipe, with its slots, and the rain cap's flap.
    shield = Geo().lathe(
        [(r * 1.45, 0.02 * sc), (r * 1.45, (top - y) * 0.62)], base, V((0, 1, 0)), n=16, cap=True
    )
    m.add(part, shield.bevel(0.003, 1, 40), SHIELD, "baked", tag="excavator")
    slots = Geo()
    for k in range(8):
        a = 2 * math.pi * k / 8
        for j in range(3):
            yy = y + 0.05 * sc + j * ((top - y) * 0.62 - 0.08 * sc) / 3
            p = V((x + math.cos(a) * r * 1.45, yy + 0.02 * sc, z + math.sin(a) * r * 1.45))
            o = V((math.cos(a), 0, math.sin(a)))
            slots.box(
                p,
                (0.003, 0.018 * sc, r * 0.22),
                Matrix_cols(o, V((0, 1, 0)), o.cross(V((0, 1, 0)))),
            )
    m.add(part, slots, WHITE, "dark", tag="excavator")
    cap = Geo()
    ct = V((x, top + 0.025 * sc, z + 0.016 * sc))
    cap.cyl(ct, ct + V((0, 0.006, 0)), r * 1.1, n=16)
    cap.turn((1, 0, 0), -25, ct - V((0, 0, r)))
    m.add(part, cap, WHITE, "dark", tag="excavator")


@handler("excavator.foot")
def foot(m, L):
    """The boom foot's bracket on the house front, and the boom cylinders' base lugs."""
    part = "house"
    sc = _sc(L)
    fx, F, bh, bw = L["fx"], L["F"], L["boom_hh"], L["boom_hw"]
    y0, dk = L["y0"], L["deck"]
    bore = L["boom_bore"]
    cb = L["boom_cyl_base"]
    eye_c = bw + bore * 0.6  # the cylinders' middles from fx
    eye_in, eye_out = eye_c - bore * 0.425, eye_c + bore * 0.425
    tp = max(0.014, 0.034 * sc)
    tin = min(tp, eye_in - bw - 0.008)
    fy, fz = F
    g, steel, dark = Geo(), Geo(), Geo()
    zb = fz - 0.9 * max(L["scale"], 0.6)
    back = [(y0 + 0.05, zb), (dk, zb)]
    rf = 0.62 * bh + 0.05 * sc
    rc = bore * 0.62 + 0.02 * sc
    inner = hull2(circ(F, rf, 20) + circ(cb, rc, 16) + back + [(y0 + 0.05, cb[1])])
    outer = hull2(
        [
            *circ(cb, rc, 16),
            (y0 + 0.05, cb[1] - 0.25 * sc),
            (y0 + 0.05, cb[1]),
            (cb[0] + rc, cb[1] - 0.3 * sc),
        ]
    )
    for s in (-1, 1):
        plate_x(g, inner, fx + s * (bw + 0.005), fx + s * (bw + 0.005 + tin))
        plate_x(g, outer, fx + s * (eye_out + 0.004), fx + s * (eye_out + 0.004 + tp))
    # The block between them under the foot, clear of the boom's swing about its pin.
    ytop = min(fy - 0.8 * bh - 0.03, cb[0] - rc * 0.5)
    if ytop > y0 + 0.08:
        g.box(
            (fx, (y0 + 0.03 + ytop) / 2, (fz - 0.6 * L["scale"] + cb[1]) / 2),
            (bw + 0.005, (ytop - y0 - 0.03) / 2, (cb[1] - fz + 0.6 * L["scale"]) / 2),
        )
    # A floor plate tying the cylinder lugs, under the pins.
    yp = cb[0] - rc - 0.01
    g.box(
        (fx, yp - 0.035 * sc, cb[1] - 0.05 * sc), (eye_out + 0.004 + tp, 0.035 * sc, 0.06 * sc + rc)
    )
    m.add(part, g.bevel(0.006 * sc, 2, 30), WHITE, "paint", tag="excavator")
    # Pins and their retainers.
    xe = bw + 0.005 + tin
    steel.cyl(P3(fx - xe - 0.004, F), P3(fx + xe + 0.004, F), 0.30 * bh, n=16)
    xo = eye_out + 0.004 + tp
    for s in (-1, 1):
        pin_end(steel, dark, P3(fx + s * xe, F), (s, 0, 0), 0.30 * bh, sc)
        pin_end(steel, dark, P3(fx + s * xo, cb), (s, 0, 0), bore * 0.27, sc)
        steel.cyl(
            P3(fx + s * (eye_in - 0.002), cb), P3(fx + s * (xo + 0.002), cb), bore * 0.27, n=12
        )
    m.add(part, steel, PIN, "baked", tag="excavator")
    m.add(part, dark.bevel(0.0015, 1, 40), WHITE, "dark", tag="excavator")


# ------------------------------------------------------------------------------------ boom
def _member(m, part, line, hw, t, inset, x0, sc, area=None, s_end=None):
    """A welded box member along a dense line of (point, half depth): two side plates over the
    full depth, and between them the top and bottom plates set in by inset. s_end, if given,
    stops the top and bottom plates (the core) there."""
    tops, bots = offsets(line)
    outline = tops + bots[::-1]
    sides = Geo()
    for s in (-1, 1):
        plate_x(sides, outline, x0 + s * (hw - t), x0 + s * hw)
    core_line = cut_line(line, 0.0, s_end) if s_end else line
    ct, cbm = offsets(core_line, -inset)
    core = Geo()
    plate_x(core, ct + cbm[::-1], x0 - (hw - t) - 0.001, x0 + (hw - t) + 0.001)
    m.add(part, sides.bevel(0.004 * sc, 1, 40), WHITE, "paint", area, tag="excavator")
    m.add(part, core.bevel(0.006 * sc, 2, 30), WHITE, "paint", area, tag="excavator")
    return tops, bots


def _lugs(geo, pin, base_line, r, x0, xa, xb, reach):
    """A pair of lugs at x0 +- [xa, xb] from a member's edge line up to a pin: the hull of the
    pin's boss and a stretch of the edge either side of the nearest point."""
    pts = [p for p, _ in base_line]
    best = min(range(len(pts)), key=lambda i: len2(sub2(pts[i], pin)))
    d = unit2(sub2(pts[min(best + 1, len(pts) - 1)], pts[max(best - 1, 0)]))
    c = pts[best]
    inward = unit2(sub2(c, pin))
    foot = [add2(add2(c, mul2(d, s * reach)), mul2(inward, 0.04)) for s in (-1, 1)]
    outline = hull2(circ(pin, r, 18) + foot + [add2(c, mul2(inward, 0.04))])
    for s in (-1, 1):
        plate_x(geo, outline, x0 + s * xa, x0 + s * xb)


def _lines(m, part, rail, x_list, r, clamp_every, sc, start=0.0, end=None):
    """Steel lines along a member's top edge line, held by clamps; returns their two end points
    for each x."""
    end = end if end is not None else line_len(rail)
    seg = cut_line(rail, start, end)
    pipes, clamps = Geo(), Geo()
    ends = []
    for x in x_list:
        path = []
        for i, (p, _v) in enumerate(seg):
            a = seg[max(i - 1, 0)][0]
            b = seg[min(i + 1, len(seg) - 1)][0]
            n = top_of(unit2(sub2(b, a)))
            path.append(P3(x, add2(p, mul2(n, r + 0.012 * sc))))
        pipes.sweep(path, r, n=8)
        ends.append((path[0], path[-1]))
    L = line_len(seg)
    k = max(2, int(L / clamp_every) + 1)
    xs = sorted(x_list)
    for i in range(k):
        s = start + (end - start) * (i + 0.5) / k
        p, d = along(rail, s)
        n = top_of(d)
        c = add2(p, mul2(n, r + 0.012 * sc))
        xm = (xs[0] + xs[-1]) / 2
        R = frame_yz(d)
        clamps.box(P3(xm, c), ((xs[-1] - xs[0]) / 2 + r * 1.6, r * 1.25, 0.022 * sc), R)
        clamps.box(
            P3(xm, add2(c, mul2(n, -r - 0.008 * sc))),
            ((xs[-1] - xs[0]) / 2 + r * 2.2, 0.006 * sc, 0.03 * sc),
            R,
        )
        for x in (xs[0] - r * 1.9, xs[-1] + r * 1.9):
            q = P3(x, add2(c, mul2(n, r * 1.25)))
            clamps.cyl(q, q + V((0, n[0], n[1])) * 0.012 * sc, 0.008 * sc, n=6)
    m.add(part, pipes, PIPE, "baked", tag="excavator")
    m.add(part, clamps.bevel(0.002, 1, 40), WHITE, "dark", tag="excavator")
    return ends


def _hose(m, part, pts, r):
    g = Geo().sweep([V(p) for p in pts], r, n=8, fillet=0.12)
    m.add(part, g, HOSE, "baked", tag="excavator")


@handler("excavator.boom")
def boom(m, L):
    part = "boom"
    sc = L["scale"]
    s2 = _sc(L)
    fx, F, K, S = L["fx"], L["F"], L["K"], L["S"]
    bh, hw, sw = L["boom_hh"], L["boom_hw"], L["stick_hw"]
    t = max(0.010, 0.026 * sc)
    inset = max(0.005, 0.012 * sc)
    keys = [F, K, S]
    line = polyline(keys, [bh * 0.80, bh * 1.15, bh * 0.66], 0.35, 8)
    # The foot: the line runs back past the pin so the member's end wraps round it.
    dF = unit2(sub2(line[1][0], F))
    line = [(sub2(F, mul2(dF, bh * 0.25)), bh * 0.62), *line]
    Ltot = line_len(line)
    # The nose: the stick hangs between two cheeks; the box stops short of the stick's swing.
    tail = L["tail"]
    reach = math.hypot(len2(sub2(tail, S)), bh * 0.65) + 0.04 * s2
    s_end = Ltot - reach
    tops, bots = _member(m, part, cut_line(line, 0.0, s_end + 0.05), hw, t, inset, fx, s2)
    nose = cut_line(line, s_end - 0.05, Ltot)
    nt, nb = offsets(nose)
    cheek = hull2(nt + nb + circ(S, bh * 0.55, 20))
    g = Geo()
    for s in (-1, 1):
        plate_x(g, cheek, fx + s * (sw + 0.008), fx + s * hw)
    # The box's end plate where the core stops.
    p, d = along(line, s_end)
    h = cut_line(line, s_end, s_end + 0.01)[0][1]
    g.box(P3(fx, p), (hw - t, h - inset, 0.012 * s2), frame_yz(d))
    m.add(part, g.bevel(0.006 * s2, 2, 30), WHITE, "paint", tag="excavator")
    # The cast foot: a boss round the foot pin across the boom.
    cast = Geo()
    cast.cyl(P3(fx - hw, F), P3(fx + hw, F), bh * 0.58, n=24)
    # The bosses at the nose's cheeks.
    for s in (-1, 1):
        cast.cyl(P3(fx + s * (sw + 0.008), S), P3(fx + s * (hw + 0.022 * s2), S), bh * 0.50, n=24)
    m.add(part, cast.bevel(0.006 * s2, 2, 30), WHITE, "paint", tag="excavator")
    steel, dark = Geo(), Geo()
    for s in (-1, 1):
        pin_end(steel, dark, P3(fx + s * (hw + 0.022 * s2), S), (s, 0, 0), bh * 0.27, s2)
    # The boom cylinders' rod-end bracket under the boom.
    bore = L["boom_bore"]
    ob = L["on_boom"]
    br = Geo()
    _lugs(br, ob, [(q, 0) for q in bots], bore * 0.42, fx, 0.0, hw - 0.002, 0.30 * s2)
    eo = hw + bore * 0.975
    br.cyl(P3(fx - hw - bore * 0.225, ob), P3(fx + hw + bore * 0.225, ob), bore * 0.44, n=18)
    m.add(part, br.bevel(0.005 * s2, 2, 30), WHITE, "paint", tag="excavator")
    steel.cyl(P3(fx - eo - 0.004, ob), P3(fx + eo + 0.004, ob), bore * 0.27, n=12)
    for s in (-1, 1):
        pin_end(steel, dark, P3(fx + s * (eo + 0.004), ob), (s, 0, 0), bore * 0.27, s2)
    # The stick cylinder's base lugs on the boom's top.
    sb_ = L["stick_bore"]
    tk = L["top_k"]
    ein = sb_ * 0.425 + 0.004
    lt = max(0.012, 0.04 * sc)
    lg = Geo()
    _lugs(lg, tk, [(q, 0) for q in tops], sb_ * 0.62 + 0.03 * s2, fx, ein, ein + lt, 0.45 * s2)
    m.add(part, lg.bevel(0.005 * s2, 2, 30), WHITE, "paint", tag="excavator")
    steel.cyl(P3(fx - ein - lt - 0.004, tk), P3(fx + ein + lt + 0.004, tk), sb_ * 0.27, n=12)
    for s in (-1, 1):
        pin_end(steel, dark, P3(fx + s * (ein + lt + 0.004), tk), (s, 0, 0), sb_ * 0.27, s2)
    m.add(part, steel, PIN, "baked", tag="excavator")
    m.add(part, dark.bevel(0.0015, 1, 40), WHITE, "dark", tag="excavator")
    # Steel lines along the top, two each side of the lugs, and their hoses at both ends.
    rail = [(q, 0) for q in offsets(line, -inset)[0]]
    r = max(0.008, 0.018 * sc)
    x_l = [ein + lt + 0.03 * s2 + r, ein + lt + 0.03 * s2 + r * 3.4]
    x_l = [x for x in x_l if x < hw - t - r]
    xs = [fx + x for x in x_l] + [fx - x for x in x_l]
    ends = _lines(m, part, rail, xs, r, 0.75 * s2, s2, start=0.35 * s2, end=s_end - 0.05)
    up = V((0, 1, 0))
    for a, b in ends:
        # At the foot, down round the boom's end to the house's valves.
        dF3 = V((0, dF[0], dF[1]))
        _hose(
            m,
            part,
            [
                a,
                a - dF3 * 0.20 * s2,
                a - dF3 * 0.32 * s2 - up * 0.22 * s2,
                P3(a.x, F) - dF3 * bh * 0.9 - up * bh * 0.4,
            ],
            r * 1.35,
        )
        # At the nose, over the stick's pin to the stick.
        dS = P3(b.x, S) - b
        dS.x = 0
        _hose(
            m,
            part,
            [
                b,
                b + dS * 0.35 + up * 0.10 * s2,
                P3(b.x, S) + up * bh * 0.85,
                P3(b.x, S) + up * bh * 0.6 + V((0, 0, 0.12 * s2)),
            ],
            r * 1.35,
        )


# ------------------------------------------------------------------------------------ stick
@handler("excavator.stick")
def stick(m, L):
    part = "stick"
    sc = L["scale"]
    s2 = _sc(L)
    fx, S, B, tail = L["fx"], L["S"], L["B"], L["tail"]
    bh, sw = L["boom_hh"], L["stick_hw"]
    t = max(0.009, 0.022 * sc)
    inset = max(0.004, 0.010 * sc)
    rod_b = L["stick_bore"] * 0.6
    eye_r = L["stick_bore"] * 0.62
    d = unit2(sub2(B, tail))
    # The member from behind the tail's lugs to the nose, deepest at the boom's pin.
    t0 = add2(tail, mul2(d, eye_r + 0.06 * s2))
    line = polyline([t0, S, B], [bh * 0.40, bh * 0.62, bh * 0.40], 0.25, 6)
    dB = unit2(sub2(B, S))
    line = [*line[:-1], (B, bh * 0.38), (add2(B, mul2(dB, bh * 0.22)), bh * 0.3)]
    tops, bots = _member(m, part, line, sw, t, inset, fx, s2)
    g = Geo()
    # The boom pin's boss through the stick, inside the boom's cheeks.
    g.cyl(P3(fx - sw, S), P3(fx + sw, S), bh * 0.42, n=24)
    # The nose's boss for the bucket pin, inside the bucket's ears.
    g.cyl(P3(fx - sw, B), P3(fx + sw, B), bh * 0.36, n=24)
    m.add(part, g.bevel(0.006 * s2, 2, 30), WHITE, "paint", tag="excavator")
    # The tail: two lugs for the stick cylinder's rod eye.
    ein = rod_b * 0.625 + 0.004
    lt = max(0.012, 0.035 * sc)
    tl = Geo()
    outline = hull2([*circ(tail, eye_r + 0.02 * s2, 18), tops[1], bots[1], tops[3], bots[3]])
    for s in (-1, 1):
        plate_x(tl, outline, fx + s * ein, fx + s * min(ein + lt, sw))
    if ein + lt < sw:
        for s in (-1, 1):
            plate_x(
                tl, hull2([tops[0], bots[0], tops[4], bots[4]]), fx + s * (ein + lt), fx + s * sw
            )
    m.add(part, tl.bevel(0.005 * s2, 2, 30), WHITE, "paint", tag="excavator")
    steel, dark = Geo(), Geo()
    xe = min(ein + lt, sw)
    steel.cyl(P3(fx - xe - 0.004, tail), P3(fx + xe + 0.004, tail), rod_b * 0.45, n=12)
    for s in (-1, 1):
        pin_end(steel, dark, P3(fx + s * (xe + 0.004), tail), (s, 0, 0), rod_b * 0.45, s2)
    # The bucket cylinder's base lugs on the stick's top.
    bb = L["bucket_bore"]
    ein2 = bb * 0.425 + 0.004
    lg = Geo()
    _lugs(
        lg,
        L["sb"],
        [(q, 0) for q in tops],
        bb * 0.62 + 0.03 * s2,
        fx,
        ein2,
        ein2 + lt,
        0.38 * s2,
    )
    m.add(part, lg.bevel(0.005 * s2, 2, 30), WHITE, "paint", tag="excavator")
    steel.cyl(
        P3(fx - ein2 - lt - 0.004, L["sb"]), P3(fx + ein2 + lt + 0.004, L["sb"]), bb * 0.27, n=12
    )
    for s in (-1, 1):
        pin_end(steel, dark, P3(fx + s * (ein2 + lt + 0.004), L["sb"]), (s, 0, 0), bb * 0.27, s2)
    m.add(part, steel, PIN, "baked", tag="excavator")
    m.add(part, dark.bevel(0.0015, 1, 40), WHITE, "dark", tag="excavator")
    # Wear strips under the nose.
    ws = Geo()
    Ln = line_len(line)
    for s in (-1, 1):
        seg = cut_line([(q, 0) for q in offsets(line, -inset)[1]], Ln * 0.55, Ln * 0.93)
        pts = [p for p, _ in seg]
        outer = []
        for i, p in enumerate(pts):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            n = top_of(unit2(sub2(b, a)))
            outer.append(sub2(p, mul2(n, 0.012 * s2)))
        plate_x(ws, pts + outer[::-1], fx + s * (sw * 0.25), fx + s * (sw * 0.65))
    m.add(part, ws.bevel(0.002, 1, 40), RAW_STEEL, "baked", tag="excavator", wear=0.6)
    # The bucket cylinder's lines from the stick's root to its ports.
    rail = [(q, 0) for q in offsets(line, -inset)[0]]
    r = max(0.007, 0.016 * sc)
    sS = line_len(cut_line(line, 0, 0.0001)) + len2(sub2(S, t0)) * 0.95
    sB = sS + len2(sub2(L["sb"], S)) * 0.65
    xs = [fx + ein2 + lt + 0.02 * s2 + r, fx - ein2 - lt - 0.02 * s2 - r]
    xs = [x for x in xs if abs(x - fx) < sw - t - r]
    if xs:
        _lines(m, part, rail, xs, r, 0.6 * s2, s2, start=sS - 0.15 * s2, end=sB)


# ------------------------------------------------------------------------------------ bucket
@handler("excavator.bucket")
def bucket(m, L):
    part = "bucket"
    sc = L["scale"]
    s2 = _sc(L)
    fx, B, W = L["fx"], L["B"], L["bucket_w"]
    c, r = L["bucket_c"], L["bucket_r"]
    tip, back = L["bucket_tip"], L["bucket_back"]
    sw = L["stick_hw"]
    tsh = max(0.010, 0.024 * sc)
    ts = max(0.010, 0.022 * sc)

    def P(phi, rr):
        return add2(c, add2(mul2(tip, rr * math.cos(phi)), mul2(back, rr * math.sin(phi))))

    n = 24
    phis = [math.pi * i / n for i in range(n + 1)]
    outer = [P(p, r) for p in phis]
    inner = [P(p, r - tsh) for p in phis]
    shell = Geo()
    plate_x(shell, outer + inner[::-1], fx - W / 2 + ts, fx + W / 2 - ts)
    m.add(part, shell.bevel(0.004 * s2, 1, 40), WHITE, "paint", tag="excavator", wear=0.2)
    # Side plates with their side cutters along the mouth's lower edge.
    side = Geo()
    so = [P(p, r + 0.004) for p in phis]
    for s in (-1, 1):
        plate_x(side, so, fx + s * (W / 2 - ts), fx + s * W / 2)
    # A doubler round each side plate's curved edge, standing proud of its face.
    rim = [P(p, r + 0.004) for p in phis[2:]]
    rim_in = [P(p, r - 0.07 * s2) for p in phis[2:]]
    for s in (-1, 1):
        plate_x(side, rim + rim_in[::-1], fx + s * (W / 2 - 0.002), fx + s * (W / 2 + 0.012 * s2))
    m.add(part, side.bevel(0.004 * s2, 1, 40), WHITE, "paint", tag="excavator", wear=0.15)
    td = unit2(
        add2(tip, mul2(back, -0.35))
    )  # the teeth point out along the lip, curled in a little
    tipP = outer[0]
    heel = outer[-1]
    chord = unit2(sub2(heel, tipP))
    cn = unit2(sub2(c, add2(tipP, mul2(chord, dot2(sub2(c, tipP), chord)))))  # into the shell
    cut = Geo()
    cl = len2(sub2(heel, tipP)) * 0.45
    hc = 0.05 * s2
    cut_pts = [
        add2(tipP, mul2(td, 0.03 * s2)),
        add2(tipP, mul2(chord, cl)),
        add2(add2(tipP, mul2(chord, cl)), mul2(cn, hc * 0.6)),
        add2(tipP, mul2(cn, hc)),
    ]
    for s in (-1, 1):
        plate_x(cut, cut_pts, fx + s * (W / 2 - ts * 0.5), fx + s * (W / 2 + 0.016 * s2))
        for k in range(3):
            p = lerp2(
                add2(tipP, mul2(cn, hc * 0.5)),
                add2(add2(tipP, mul2(chord, cl)), mul2(cn, hc * 0.3)),
                (k + 0.5) / 3,
            )
            q = P3(fx + s * (W / 2 + 0.016 * s2), p)
            cut.cyl(q, q + V((s * 0.01 * s2, 0, 0)), 0.012 * s2, n=6)
    m.add(part, cut.bevel(0.003, 1, 40), RAW_STEEL, "baked", tag="excavator", wear=0.8)
    # The lip: a thick edge plate at the shell's tip, the full width.
    lt = 0.05 * s2
    ll = 0.07 * s2
    lip_pts = [
        P(0.16, r),
        add2(tipP, mul2(td, ll)),
        add2(add2(tipP, mul2(td, ll)), mul2(cn, lt * 0.5)),
        P(0.30, r - tsh - lt * 0.3),
    ]
    lip = Geo()
    plate_x(lip, hull2([*lip_pts, tipP, inner[0]]), fx - W / 2, fx + W / 2)
    m.add(part, lip.bevel(0.004 * s2, 2, 30), RAW_STEEL, "baked", tag="excavator", wear=0.9)
    # Tooth adapters straddling the lip, and the teeth in them.
    ad, teeth = Geo(), Geo()
    front = add2(tipP, mul2(td, ll))
    mid = add2(front, mul2(cn, lt * 0.25))
    tn = top_of(td)
    if dot2(tn, cn) < 0:
        tn = mul2(tn, -1)
    for i in range(L["teeth"]):
        x = fx - W / 2 + 0.08 * sc + i * (W - 0.16 * sc) / (L["teeth"] - 1)
        secs = []
        for a, w, h in ((-0.10, 0.045, 0.024), (0.0, 0.048, 0.042), (0.06, 0.042, 0.038)):
            p = add2(mid, mul2(td, a * s2))
            secs.append(
                [
                    P3(x + sx * w * s2, add2(p, mul2(tn, sy * h * s2)))
                    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
            )
        ad.loft(secs)
        ad.cyl(
            P3(x - 0.05 * s2, add2(mid, mul2(td, 0.03 * s2))),
            P3(x + 0.05 * s2, add2(mid, mul2(td, 0.03 * s2))),
            0.012 * s2,
            n=8,
        )
        secs = []
        for a, w, h in ((0.055, 0.038, 0.032), (0.12, 0.034, 0.022), (0.19, 0.030, 0.006)):
            p = add2(mid, mul2(td, a * s2))
            secs.append(
                [
                    P3(x + sx * w * s2, add2(p, mul2(tn, sy * h * s2 - 0.004 * s2)))
                    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))
                ]
            )
        teeth.loft(secs)
    m.add(part, ad.bevel(0.003, 1, 40), TOOTH, "baked", tag="excavator", wear=0.7)
    m.add(part, teeth.bevel(0.002, 1, 40), TOOTH, "baked", tag="excavator", wear=0.95)
    # Wear strips round the bottom.
    ws = Geo()
    k = 4 if W > 1.0 else 2
    for i in range(k):
        x = fx - W / 2 + W * (i + 0.5) / k
        a = [P(p, r + 0.014 * s2) for p in [0.2 + 1.3 * j / 10 for j in range(11)]]
        b = [P(p, r - 0.002) for p in [0.2 + 1.3 * j / 10 for j in range(11)]]
        plate_x(ws, a + b[::-1], x - 0.03 * s2, x + 0.03 * s2)
    m.add(part, ws.bevel(0.003, 1, 40), RAW_STEEL, "baked", tag="excavator", wear=0.7)
    # The top: a reinforcing beam across the mouth's upper edge.
    tb = Geo()
    hp = P(math.pi - 0.10, r - 0.02 * s2)
    dtop = unit2(sub2(P(math.pi, r), P(math.pi - 0.2, r)))
    tb.box(P3(fx, hp), (W / 2 - ts, 0.045 * s2, 0.07 * s2), frame_yz(dtop))
    m.add(part, tb.bevel(0.01 * s2, 2, 30), WHITE, "paint", tag="excavator")
    # The ears: the outer pair round the stick's nose pin, the inner pair (the link's) round
    # the bucket cylinder's pin, both welded down the shell's back.
    lug = L["lug"]
    rb = 0.13 * sc + 0.02
    rl = L["bucket_bore"] * 0.55 + 0.02 * s2
    te = max(0.012, 0.035 * sc)
    back_pts = [P(p, r - 0.01) for p in (math.pi * 0.62, math.pi * 0.75, math.pi * 0.9, math.pi)]
    ears = Geo()
    outer_ear = hull2(circ(B, rb, 20) + back_pts)
    for s in (-1, 1):
        plate_x(ears, outer_ear, fx + s * (sw + 0.006), fx + s * (sw + 0.006 + te))
    ein = L["bucket_bore"] * 0.6 * 0.625 + 0.004
    link = hull2(circ(lug, rl, 18) + [P(p, r - 0.01) for p in (math.pi * 0.62, math.pi * 0.80)])
    for s in (-1, 1):
        plate_x(ears, link, fx + s * ein, fx + s * (ein + te))
    # Trimmed to stand on the shell's back, not inside the bowl.
    ears.cut(Geo().cyl(P3(fx - W, c), P3(fx + W, c), r - 0.012, n=48))
    # The H-link's cross tube between the inner plates, below the pin.
    hub = lerp2(lug, P(math.pi * 0.7, r), 0.55)
    ears.cyl(P3(fx - ein, hub), P3(fx + ein, hub), rl * 0.5, n=12)
    m.add(part, ears.bevel(0.005 * s2, 2, 30), WHITE, "paint", tag="excavator")
    steel, dark = Geo(), Geo()
    xo = sw + 0.006 + te
    steel.cyl(P3(fx - xo - 0.004, B), P3(fx + xo + 0.004, B), bh_pin(L), n=16)
    xl = ein + te
    steel.cyl(P3(fx - xl - 0.004, lug), P3(fx + xl + 0.004, lug), L["bucket_bore"] * 0.25, n=12)
    for s in (-1, 1):
        pin_end(steel, dark, P3(fx + s * (xo + 0.004), B), (s, 0, 0), bh_pin(L), s2)
        pin_end(steel, dark, P3(fx + s * (xl + 0.004), lug), (s, 0, 0), L["bucket_bore"] * 0.25, s2)
    m.add(part, steel, PIN, "baked", tag="excavator")
    m.add(part, dark.bevel(0.0015, 1, 40), WHITE, "dark", tag="excavator")


def bh_pin(L):
    return L["boom_hh"] * 0.22


# ------------------------------------------------------------------------------------ blade
@handler("excavator.blade")
def blade(m, L):
    part = "blade"
    W, H, z = L["blade_w"], L["blade_h"], L["blade_z"]
    _bx, by, bz = L["blade_at"]
    keys = [(0.0, z + 0.06), (H * 0.25, z), (H * 0.65, z - 0.01), (H, z + 0.04)]
    # The moldboard's face: a smooth curve through the generator's points.
    face = []
    for i in range(len(keys) - 1):
        a, b = keys[i], keys[i + 1]
        p0, p3 = keys[max(i - 1, 0)], keys[min(i + 2, len(keys) - 1)]
        for k in range(4):
            t = k / 4
            t2, t3 = t * t, t * t * t
            face.append(
                (
                    0.5
                    * (
                        (2 * a[0])
                        + (-p0[0] + b[0]) * t
                        + (2 * p0[0] - 5 * a[0] + 4 * b[0] - p3[0]) * t2
                        + (-p0[0] + 3 * a[0] - 3 * b[0] + p3[0]) * t3
                    ),
                    0.5
                    * (
                        (2 * a[1])
                        + (-p0[1] + b[1]) * t
                        + (2 * p0[1] - 5 * a[1] + 4 * b[1] - p3[1]) * t2
                        + (-p0[1] + 3 * a[1] - 3 * b[1] + p3[1]) * t3
                    ),
                )
            )
    face.append(keys[-1])
    th = 0.018
    back = [(y, zz - th) for y, zz in face]
    mb = Geo()
    plate_x(mb, face + back[::-1], -W / 2 + 0.012, W / 2 - 0.012)
    m.add(part, mb.bevel(0.003, 1, 40), WHITE, "paint", tag="excavator")
    # The top's bent-back lip and the end plates.
    g = Geo()
    yt, zt = face[-1]
    g.box((0, yt - 0.006, zt - 0.05), (W / 2, 0.008, 0.06))
    zmin = min(zz for _, zz in back)
    for s in (-1, 1):
        end = [(0.03, face[0][1]), (yt, zt), (yt - 0.01, zmin - 0.09), (0.05, zmin - 0.07)]
        plate_x(g, hull2(end + face), s * (W / 2 - 0.012), s * W / 2)
    # Ribs behind the face, and the back beam the arms hold.
    ribs = 6
    for i in range(ribs):
        x = -W / 2 + W * (i + 0.5) / ribs
        rib = [
            *[(y, zz - 0.004) for y, zz in back[2:-2]][::-1],
            (0.08, zmin - 0.07),
            (H * 0.78, zmin - 0.08),
        ]
        plate_x(g, rib, x - 0.006, x + 0.006)
    beam_y = H * 0.5
    g.box((0, beam_y, zmin - 0.07), (W / 2 - 0.012, 0.045, 0.035))
    m.add(part, g.bevel(0.004, 1, 40), WHITE, "paint", tag="excavator")
    # The cutting edge bolted to the face's foot, and its bolts.
    ce = Geo()
    _y0, z0_ = face[0]
    ce.box((0, 0.035, z0_ + 0.006), (W / 2, 0.035, 0.008))
    bolts_ = Geo()
    for i in range(9):
        x = -W / 2 + W * (i + 0.5) / 9
        bolts_.cyl((x, 0.045, z0_ + 0.012), (x, 0.045, z0_ + 0.02), 0.01, n=6)
    m.add(part, ce.bevel(0.003, 1, 40), RAW_STEEL, "baked", tag="excavator", wear=0.9)
    m.add(part, bolts_, BOLT, "baked", tag="excavator")
    # The arms: tapered box arms from the pivots to the back beam.
    arms, steel, dark = Geo(), Geo(), Geo()
    for x in (-0.45, 0.45):
        a, b = (by, bz), (beam_y, zmin - 0.07)
        d = unit2(sub2(b, a))
        n = top_of(d)
        out = [
            add2(a, mul2(n, 0.05)),
            add2(b, mul2(n, 0.07)),
            add2(b, mul2(n, -0.06)),
            add2(a, mul2(n, -0.045)),
        ]
        out = hull2(out + circ(a, 0.055, 12))
        plate_x(arms, out, x - 0.04, x + 0.04)
        steel.cyl((x - 0.062, by, bz), (x + 0.062, by, bz), 0.022, n=12)
    # The lift cylinder's rod-end lugs on the beam.
    ce_ = L["blade_cyl_end"]
    ein = 0.04 * 0.625 + 0.004
    for s in (-1, 1):
        plate_x(
            arms,
            hull2(
                [
                    *circ(ce_, 0.04, 12),
                    (beam_y - 0.04, zmin - 0.04),
                    (beam_y + 0.04, zmin - 0.05),
                    (beam_y - 0.03, zmin - 0.1),
                ]
            ),
            s * ein,
            s * (ein + 0.016),
        )
        pin_end(steel, dark, (s * (ein + 0.016), ce_[0], ce_[1]), (s, 0, 0), 0.014, 0.45)
    steel.cyl((-(ein + 0.02), ce_[0], ce_[1]), (ein + 0.02, ce_[0], ce_[1]), 0.014, n=10)
    m.add(part, arms.bevel(0.006, 2, 30), WHITE, "paint", tag="excavator")
    m.add(part, steel, PIN, "baked", tag="excavator")
    m.add(part, dark, WHITE, "dark", tag="excavator")
