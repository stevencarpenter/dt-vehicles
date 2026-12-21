"""The tandem dump truck's own detailed parts (dump_truck.py's truck.* specs): a long-hood
conventional 6x4 with a steel dump body, after a Kenworth T800 or a Western Star 4900.

Every spec carries the generator's layout (layout() in dump_truck.py), in the item's frame: +x
left, +y up, +z forward, metres. Each handler builds on the part its spec names, so what it builds
moves with that part: the body and the tailgate tip, the axles and the walking beams follow the
road, the hoist's stages draw out.
"""

import itertools
import math

from core import Geo
from kit import WHITE, V, bolt_row, bolts, handler
from kit_cab import bar, window
from mathutils import Matrix

CAB = "cab"  # paint area: the hood, the fenders and the cab
BODY = "dump_body"  # paint area: the dump body and its gate
CHROME = "#d6d9dc"
ALLOY = "#c3c7cb"
AMBER = "#f08a12"
LAMP = "#f4f1e4"
RED_LAMP = "#c0171b"


# ------------------------------------------------------------------------------------ helpers
def table(rows, t):
    """Piecewise linear lookup in [(t, value)], held flat past the ends."""
    if t <= rows[0][0]:
        return rows[0][1]
    for (t0, v0), (t1, v1) in itertools.pairwise(rows):
        if t <= t1:
            return v0 + (v1 - v0) * (t - t0) / (t1 - t0)
    return rows[-1][1]


def arc(cu, cv, r, a0, a1, n):
    """n + 1 points of a circle about (cu, cv) from a0 to a1 degrees."""
    out = []
    for i in range(n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        out.append((cu + r * math.cos(a), cv + r * math.sin(a)))
    return out


def rrect(u0, u1, v0, v1, r, n=3):
    """A rounded rectangle, counter-clockwise in (u, v), 4 (n + 1) points."""
    pts = []
    pts += arc(u1 - r, v0 + r, r, -90, 0, n)
    pts += arc(u1 - r, v1 - r, r, 0, 90, n)
    pts += arc(u0 + r, v1 - r, r, 90, 180, n)
    pts += arc(u0 + r, v0 + r, r, 180, 270, n)
    return pts


def at_axis(axis, u, v, a):
    """A point of a 2D outline at a along an axis, as Geo.prism maps it."""
    if axis == "x":
        return (a, v, u)
    if axis == "z":
        return (u, v, a)
    return (u, a, v)


def frame_ring(outer, inner, axis, a0, a1):
    """A solid frame between two outlines of the same count, from a0 to a1 along an axis."""
    secs = [
        [at_axis(axis, u, v, a0) for u, v in outer],
        [at_axis(axis, u, v, a1) for u, v in outer],
        [at_axis(axis, u, v, a1) for u, v in inner],
        [at_axis(axis, u, v, a0) for u, v in inner],
    ]
    g = Geo().loft([*secs, secs[0]], cap=False)
    return g.weld(1e-6).fix_normals()


def band(cz, cy, r0, r1, a0, a1, x0, x1, n=12):
    """A curved plate about an axis along x through (cz, cy): radii r0 to r1, a0 to a1 degrees in
    the (z, y) plane, across x from x0 to x1."""
    outline = arc(cz, cy, r1, a0, a1, n) + arc(cz, cy, r0, a1, a0, n)
    return Geo().prism(outline, "x", x0, x1)


def torus(c, axis, R, r, n=16, m=8):
    prof = [
        (R + r * math.cos(2 * math.pi * k / m), r * math.sin(2 * math.pi * k / m)) for k in range(m)
    ]
    return Geo().lathe(prof, c, axis, n=n, closed=True)


def rot_x(deg):
    return Matrix.Rotation(math.radians(deg), 3, "X")


def mirrored(geo):
    """The Geo and its mirror image across x = 0."""
    return geo.mirror_x(keep=True)


# ------------------------------------------------------------------------------------ hood
HOOD_TOP = [(2.30, 1.98), (3.10, 1.97), (4.12, 1.86), (4.30, 1.78), (4.34, 1.74)]
HOOD_CROWN, HOOD_ROLL, HOOD_BOTTOM = 0.035, 0.09, 1.04
FENDER_TOP = [(2.30, 1.42), (3.90, 1.42), (4.15, 1.41), (4.27, 1.40)]
FENDER_XI, FENDER_XO, FENDER_ROLL = 0.46, 1.24, 0.10
ARCH_R = 0.62  # the wheel arch's radius about the steer axle


def hood_hw(z):
    return table([(3.30, 0.57), (4.30, 0.50), (4.34, 0.49)], z)


def hood_ring(z):
    hw, ht = hood_hw(z), table(HOOD_TOP, z)
    ce = HOOD_CROWN * (1 - ((hw - HOOD_ROLL) / hw) ** 2)
    pts = [(hw, HOOD_BOTTOM)]
    pts += arc(hw - HOOD_ROLL, ht + ce - HOOD_ROLL, HOOD_ROLL, 0, 90, 5)
    for i in range(1, 8):
        x = (hw - HOOD_ROLL) * (1 - 2 * i / 8)
        pts.append((x, ht + HOOD_CROWN * (1 - (x / hw) ** 2)))
    pts += arc(-(hw - HOOD_ROLL), ht + ce - HOOD_ROLL, HOOD_ROLL, 90, 180, 5)
    pts.append((-hw, HOOD_BOTTOM))
    return [(x, y, z) for x, y in pts]


def fender_bottom(sp, z):
    base = 1.08 if z < sp["front_z"] else 1.00
    dz = z - sp["front_z"]
    if abs(dz) < ARCH_R:
        return max(base, sp["axle_y"] + math.sqrt(ARCH_R**2 - dz * dz))
    return base


def fender_ring(sp, z):
    yt, yb = table(FENDER_TOP, z), fender_bottom(sp, z)
    xi, xo, rf = FENDER_XI, FENDER_XO, FENDER_ROLL
    pts = [(xi, yb), (xo - 0.03, yb)]
    pts += [(xo, yb + 0.03)]
    pts += arc(xo - rf, yt - rf, rf, 0, 90, 5)
    for i in range(1, 5):
        x = (xo - rf) + (xi - (xo - rf)) * i / 5
        pts.append((x, yt + 0.012 * math.sin(math.pi * i / 5)))
    pts.append((xi, yt))
    return [(x, y, z) for x, y in pts]


def arch_ends(sp):
    """The z where the wheel arch meets the fender's rear and front skirts, and their angles."""
    ay, fz = sp["axle_y"], sp["front_z"]
    out = []
    for base, sgn in ((1.08, -1), (1.00, 1)):
        dz = math.sqrt(ARCH_R**2 - (base - ay) ** 2)
        out.append((fz + sgn * dz, math.degrees(math.atan2(base - ay, sgn * dz))))
    return out


@handler("truck.hood")
def hood(m, sp):
    part = sp["part"]
    fz = sp["front_z"]
    # The hood: a crowned top rolling over into its flanks, narrowing to the grille.
    zs = [2.355, 2.6, 2.9, 3.2, 3.5, 3.8, 4.0, 4.12, 4.20, 4.26, 4.30, 4.33]
    h = Geo().loft([hood_ring(z) for z in zs]).bevel(0.012, 2, 35)
    m.add(part, h, WHITE, "paint", CAB, tag="hood", wear=0.05)
    # The fenders, each a loft along the truck with the wheel arch cut up into its skirt.
    (zr, ar), (zf, af) = arch_ends(sp)
    zl = [2.36, 2.6, zr]
    for i in range(1, 14):
        a = math.radians(ar + (af - ar) * i / 14)
        zl.append(fz + ARCH_R * math.cos(a))
    zl += [zf, 3.8, 4.0, 4.15, 4.27]
    f = Geo().loft([fender_ring(sp, z) for z in zl]).bevel(0.02, 2, 32)
    m.add(part, mirrored(f), WHITE, "paint", CAB, tag="hood", wear=0.05)
    # The arch's lip: a flange standing proud round the opening.
    lip = band(
        fz,
        sp["axle_y"],
        ARCH_R - 0.005,
        ARCH_R + 0.035,
        af - 1,
        ar + 1,
        FENDER_XO - 0.03,
        FENDER_XO + 0.012,
        n=16,
    )
    m.add(part, mirrored(lip.bevel(0.004, 1, 40)), WHITE, "paint", CAB, tag="hood")
    # The inner fender: a black liner up inside the arch, so the tyre turns under a shadow.
    liner = band(
        fz, sp["axle_y"], ARCH_R - 0.03, ARCH_R - 0.005, af, ar, 0.70, FENDER_XO - 0.04, n=16
    )
    m.add(part, mirrored(liner), WHITE, "dark", tag="hood", ao=0.5)
    # Splash flap behind the arch.
    flap = Geo().box((1.0, 0.86, 2.52), (0.17, 0.20, 0.006))
    flap.box((1.0, 1.06, 2.52), (0.18, 0.02, 0.012))
    m.add(part, mirrored(flap.bevel(0.003, 1, 40)), WHITE, "rubber", tag="hood")
    # The hood's centre seam, a raised rib down its crown.
    rib = Geo().sweep(
        [(0.0, table(HOOD_TOP, z) + HOOD_CROWN + 0.003, z) for z in (2.40, 3.10, 3.8, 4.12, 4.26)],
        0.011,
        n=8,
    )
    m.add(part, rib, WHITE, "paint", CAB, tag="hood")
    # Side air intakes: a recessed black panel with louvres on each flank.
    intake = Geo().box((0.572, 1.64, 2.92), (0.006, 0.15, 0.30))
    m.add(part, mirrored(intake), WHITE, "dark", tag="hood", ao=0.6)
    lv = Geo()
    for k in range(7):
        lv.box((0.582, 1.515 + k * 0.042, 2.92), (0.008, 0.008, 0.285))
    lv.box((0.578, 1.64, 2.625), (0.012, 0.16, 0.012))
    lv.box((0.578, 1.64, 3.215), (0.012, 0.16, 0.012))
    m.add(part, mirrored(lv.bevel(0.003, 1, 40)), CHROME, "baked", tag="hood")
    # Rubber hold-down latches at the hood's rear corners.
    latch = Geo()
    for z in (2.46, 3.90):
        hw = hood_hw(z)
        latch.box((hw + 0.008, 1.56, z), (0.008, 0.07, 0.018))
        latch.box((hw + 0.014, 1.495, z), (0.012, 0.012, 0.03))
    m.add(part, mirrored(latch.bevel(0.003, 1, 40)), WHITE, "rubber", tag="hood")
    # The grille: a chrome shell with horizontal bars over a black mesh, a badge on its top.
    outer = rrect(-0.53, 0.53, 0.98, 1.84, 0.06, 3)
    inner = rrect(-0.44, 0.44, 1.07, 1.75, 0.03, 3)
    shell = frame_ring(outer, inner, "z", 4.28, 4.37).bevel(0.012, 2, 30)
    m.add(part, shell, CHROME, "baked", tag="grille")
    back = Geo().box((0.0, 1.41, 4.334), (0.45, 0.35, 0.004))
    m.add(part, back, WHITE, "dark", tag="grille", ao=0.4)
    bars = Geo()
    for k in range(11):
        bars.box((0.0, 1.11 + k * 0.06, 4.345), (0.44, 0.010, 0.018))
    bars.box((0.0, 1.41, 4.35), (0.014, 0.34, 0.016))
    m.add(part, bars.bevel(0.003, 1, 40), CHROME, "baked", tag="grille")
    badge = Geo().box((0.0, 1.795, 4.374), (0.11, 0.024, 0.006)).bevel(0.008, 2, 30)
    m.add(part, badge, "#c4a43a", "baked", tag="grille")
    # Headlamps in the fenders' fronts: a black bucket with two lamps, the turn signal below.
    buck = Geo().box((0.86, 1.27, 4.278), (0.245, 0.085, 0.012)).bevel(0.01, 2, 30)
    buck.box((0.86, 1.115, 4.275), (0.17, 0.033, 0.008))
    m.add(part, mirrored(buck), WHITE, "dark", tag="lamp")
    rims = Geo()
    lens = Geo()
    for x in (0.74, 0.98):
        rims.prism(rrect(x - 0.112, x + 0.112, 1.195, 1.345, 0.02, 2), "z", 4.288, 4.296)
        lens.box((x, 1.27, 4.298), (0.10, 0.065, 0.004))
    m.add(part, mirrored(rims), CHROME, "baked", tag="lamp")
    m.add(part, mirrored(lens), LAMP, "lamp", tag="lamp", ao=0.0)
    turn = Geo().box((0.86, 1.115, 4.285), (0.155, 0.025, 0.004))
    turn.box((FENDER_XO + 0.004, 1.30, 4.02), (0.005, 0.025, 0.06))
    m.add(part, mirrored(turn), AMBER, "lamp", tag="lamp", ao=0.0)


# ------------------------------------------------------------------------------------ bumper
@handler("truck.bumper")
def bumper(m, sp):
    part = sp["part"]
    prof = [
        (4.31, 0.52),
        (4.50, 0.52),
        (4.535, 0.55),
        (4.552, 0.67),
        (4.535, 0.79),
        (4.50, 0.82),
        (4.31, 0.82),
    ]
    secs = []
    for x in (-1.24, -1.20, -0.95, 0.95, 1.20, 1.24):
        back = max(0.0, abs(x) - 0.95) * 0.5
        secs.append([(x, y, z - back) for z, y in prof])
    b = Geo().loft(secs).bevel(0.008, 2, 30)
    m.add(part, b, CHROME, "baked", tag="bumper")
    bo = Geo()
    for s in (-1, 1):
        for x in (0.80, 0.88):
            for y in (0.60, 0.74):
                bo.cyl((s * x, y, 4.548), (s * x, y, 4.562), 0.014, n=6)
    m.add(part, bo, BOLT_C, "baked", tag="bumper")
    # A plate bracket in the middle, and the tow hooks below the bar.
    plate = Geo().box((0.0, 0.67, 4.556), (0.16, 0.085, 0.004)).bevel(0.004, 1, 40)
    m.add(part, plate, "#e4e1d6", "baked", tag="bumper")
    rim = Geo().prism(rrect(-0.17, 0.17, 0.578, 0.762, 0.012, 1), "z", 4.552, 4.556)
    m.add(part, rim, WHITE, "dark", tag="bumper")
    hooks = Geo()
    for s in (-1, 1):
        x = s * 0.62
        hooks.box((x, 0.56, 4.47), (0.035, 0.05, 0.06))
        hooks.sweep([(x, 0.53, 4.44), (x, 0.53, 4.63), (x, 0.64, 4.63)], 0.022, n=10, fillet=0.05)
        hooks.cyl((x, 0.66, 4.63), (x, 0.64, 4.63), 0.026, n=10)
    m.add(part, hooks.bevel(0.004, 1, 40), WHITE, "paint", CAB, tag="bumper")


BOLT_C = "#8d9197"


# ------------------------------------------------------------------------------------ cab
# Horizontal slices of the cab: (y, half width, back z, front z, corner radius).
def cab_slices(sp):
    zb = sp["cab_z0"]
    return [
        (1.32, 1.045, zb + 0.015, 2.335, 0.06),
        (1.35, 1.06, zb, 2.35, 0.07),
        (2.20, 1.06, zb, 2.35, 0.07),
        (2.30, 1.06, zb, 2.18, 0.07),
        (3.02, 1.01, zb, 1.97, 0.07),
        (3.07, 0.99, zb + 0.02, 1.95, 0.07),
        (3.10, 0.95, zb + 0.05, 1.92, 0.06),
    ]


def cab_front(y):
    """The cab's front face, z at a height on the windshield's plane."""
    return 2.18 - (y - 2.30) * (0.21 / 0.72)


def cab_side(y):
    """The cab side's x at a height above the waist (it leans in to the roof)."""
    return 1.06 if y <= 2.30 else 1.06 - (y - 2.30) * (0.05 / 0.72)


SIDE_N = V((0.72, 0.05, 0.0)).normalized()
SCREEN_N = V((0.0, 0.21, 0.72)).normalized()


@handler("truck.cab")
def cab(m, sp):
    part = sp["part"]
    zb = sp["cab_z0"]
    rings = []
    for y, w, z0, z1, r in cab_slices(sp):
        rings.append([(u, y, v) for u, v in rrect(-w, w, z0, z1, r, 4)])
    shell = Geo().loft(rings).bevel(0.014, 2, 30)
    m.add(part, shell, WHITE, "paint", CAB, tag="cab", wear=0.05)
    glass, gasket = Geo(), Geo()
    # Windshield: two flat panes on the raked front, either side of a centre post.
    for s in (-1, 1):
        cs = [
            (s * 0.04, 2.37),
            (s * 0.925, 2.37),
            (s * 0.884, 2.97),
            (s * 0.04, 2.97),
        ]
        pts = [V((x, y, cab_front(y))) + SCREEN_N * 0.006 for x, y in cs]
        window(glass, gasket, pts if s > 0 else pts[::-1], SCREEN_N, gw=0.026, gt=0.018)
    # Door glass, its front edge raked with the pillar.
    for s in (-1, 1):
        n = V((s * SIDE_N.x, SIDE_N.y, 0.0))
        cs = [
            (zb + 0.20, 2.38),
            (cab_front(2.38) - 0.16, 2.38),
            (cab_front(2.95) - 0.16, 2.95),
            (zb + 0.20, 2.95),
        ]
        pts = [V((s * cab_side(y), y, z)) + n * 0.006 for z, y in cs]
        window(glass, gasket, pts, n, gw=0.026, gt=0.018)
    # The back window.
    cs = [(-0.55, 2.42), (0.55, 2.42), (0.55, 2.86), (-0.55, 2.86)]
    window(glass, gasket, [V((x, y, zb - 0.006)) for x, y in cs], V((0, 0, -1)), gw=0.026, gt=0.018)
    m.add(part, glass, WHITE, "glass", tag="cab", ao=0.3)
    m.add(part, gasket, WHITE, "dark", tag="cab")
    # Door seams: a dark groove round each door, with the hinges, the handle and the lock.
    seam = Geo()
    hw_ = Geo()
    chrome = Geo()
    for s in (-1, 1):
        zr, zfr = zb + 0.13, cab_front(2.30) - 0.08
        line = [
            (zr, 1.36),
            (zr, 2.30),
            (zr, 3.00),
            (cab_front(3.0) - 0.08, 3.00),
            (zfr, 2.30),
            (zfr, 1.36),
            (zr, 1.36),
        ]
        pts = []
        for z, y in line:
            pts.append(V((s * (cab_side(y) + 0.001), y, z)))
        for a, b in itertools.pairwise(pts):
            n = V((s, 0, 0)) if max(a.y, b.y) <= 2.301 else V((s * SIDE_N.x, SIDE_N.y, 0))
            d = (b - a).normalized()
            bar(seam, a - d * 0.005, b + d * 0.005, 0.011, 0.006, n)
        x = s * 1.06
        for y in (1.62, 2.12):
            hw_.cyl(
                (x + s * 0.012, y - 0.06, zfr - 0.01),
                (x + s * 0.012, y + 0.06, zfr - 0.01),
                0.016,
                n=10,
            )
            hw_.box((x + s * 0.004, y, zfr - 0.04), (0.006, 0.05, 0.03))
        chrome.box((x + s * 0.012, 2.14, zr + 0.16), (0.010, 0.02, 0.075))
        chrome.cyl((x, 2.20, zr + 0.16), (x + s * 0.012, 2.20, zr + 0.16), 0.012, n=8)
        # The drip rail along the roof's edge.
        hw_.box((s * 1.012, 3.035, (zb + 1.95) / 2), (0.008, 0.008, (1.95 - zb) / 2 - 0.04))
    m.add(part, seam, WHITE, "dark", tag="cab", ao=0.5)
    m.add(part, hw_.bevel(0.003, 1, 40), WHITE, "paint", CAB, tag="cab")
    m.add(part, chrome.bevel(0.003, 1, 40), CHROME, "baked", tag="cab")
    # The cowl's vent: a black panel with slats across the cab's front below the glass.
    cowl = Geo()
    y0 = 2.245
    cowl.box((0.0, y0 + 0.01, 2.268), (0.92, 0.035, 0.008), rot_x(-59))
    m.add(part, cowl, WHITE, "dark", tag="cab", ao=0.6)
    # Sun visor over the windshield, on two brackets, with the marker lamps along its edge.
    R = rot_x(16.5)
    vc = V((0.0, 3.045, 2.07))
    visor = Geo().box(vc, (1.0, 0.012, 0.145), R)
    for s in (-1, 1):
        visor.box(vc + V((s * 0.99, -0.03, 0.0)), (0.012, 0.04, 0.14), R)
    m.add(part, visor.bevel(0.006, 2, 30), WHITE, "paint", CAB, tag="cab")
    up = R @ V((0, 1, 0))
    fwd = R @ V((0, 0, 1))
    base, lens = Geo(), Geo()
    for i in range(5):
        p = vc + V((-0.40 + 0.20 * i, 0.0, 0.0)) + up * 0.012 + fwd * 0.08
        base.cyl(p, p + up * 0.012, 0.034, n=12)
        lens.lathe(
            [(0.03, 0.0), (0.03, 0.012), (0.022, 0.026), (0.0, 0.031)],
            p + up * 0.012,
            up,
            n=12,
            cap=True,
        )
    m.add(part, base, WHITE, "dark", tag="lamp")
    m.add(part, lens, AMBER, "lamp", tag="lamp", ao=0.0)
    # Air horns on the roof, two chrome trumpets on a bracket.
    horn = Geo()
    for x, l0, l1, r in ((-0.38, 1.36, 1.86, 0.05), (-0.50, 1.40, 1.76, 0.04)):
        horn.lathe(
            [(0.018, 0.0), (0.02, 0.6 * (l1 - l0)), (0.03, 0.85 * (l1 - l0)), (r, l1 - l0)],
            (x, 3.16, l0),
            (0, 0, 1),
            n=14,
        )
    m.add(part, horn, WHITE, "steel", tag="cab")
    hb = (
        Geo()
        .box((-0.44, 3.115, 1.55), (0.10, 0.012, 0.05))
        .box((-0.44, 3.14, 1.55), (0.015, 0.02, 0.03))
    )
    m.add(part, hb, WHITE, "dark", tag="cab")
    # The air cleaner on the right, a canister on the fender against the cab with its rain cap.
    ac = V((-0.86, 1.44, 2.56))
    can = Geo().lathe(
        [(0.0, 0.0), (0.15, 0.0), (0.17, 0.03), (0.17, 0.70), (0.15, 0.74), (0.06, 0.75)],
        ac,
        (0, 1, 0),
        n=24,
        cap="end",
    )
    m.add(part, can.bevel(0.004, 1, 40), "#2e3033", "baked", tag="cab")
    bands = Geo()
    for t in (0.18, 0.56):
        bands.lathe(
            [(0.165, t), (0.178, t), (0.178, t + 0.035), (0.165, t + 0.035)],
            ac,
            (0, 1, 0),
            n=24,
            closed=True,
        )
    stack = Geo().cyl(ac + V((0, 0.74, 0)), ac + V((0, 0.92, 0)), 0.055, n=14)
    stack.lathe(
        [(0.0, 0.0), (0.09, 0.0), (0.09, 0.03), (0.05, 0.08), (0.0, 0.09)],
        ac + V((0, 0.90, 0)),
        (0, 1, 0),
        n=16,
    )
    m.add(part, bands, WHITE, "steel", tag="cab")
    m.add(part, stack, WHITE, "steel", tag="cab")
    duct = Geo().sweep(
        [ac + V((0.16, 0.50, 0.0)), ac + V((0.26, 0.47, 0.16)), V((-0.58, 1.86, 2.84))],
        0.06,
        n=12,
        fillet=0.08,
    )
    m.add(part, duct, WHITE, "dark", tag="cab")


# ------------------------------------------------------------------------------------ wipers
@handler("truck.wiper")
def wiper(m, sp):
    part = sp["part"]
    p = V(sp["pivot"])
    t = V((0.0, 0.72, -0.21)).normalized()
    side = V((1, 0, 0))
    g = Geo()
    g.cyl(p - SCREEN_N * 0.012, p + SCREEN_N * 0.012, 0.022, n=12)
    a0 = p + SCREEN_N * 0.012
    tip = a0 + t * 0.40 + side * 0.03
    g.sweep([a0, a0 + t * 0.10 + SCREEN_N * 0.008, tip], 0.007, n=6)
    b0 = tip - t * 0.26 + side * 0.012 - SCREEN_N * 0.006
    b1 = tip + t * 0.22 + side * 0.012 - SCREEN_N * 0.006
    bar(g, b0, b1, 0.016, 0.014, SCREEN_N)
    m.add(part, g, WHITE, "dark", tag="wiper")


# ------------------------------------------------------------------------------------ frame
def channel_x(geo, z, y0, y1, x0, x1, t=0.012, face=1):
    """A C channel across x, its web at z and its flanges toward face (+1 forward, -1 back)."""
    d = 0.10 * face
    outline = [
        (z, y0),
        (z + d, y0),
        (z + d, y0 + t),
        (z + t * face, y0 + t),
        (z + t * face, y1 - t),
        (z + d, y1 - t),
        (z + d, y1),
        (z, y1),
    ]
    return geo.prism(outline, "x", x0, x1)


def leaf_spring(geo, x, zc, z0, z1, y_eye, y_mid, leaves=5, w=0.075, t=0.014):
    """A leaf spring along z: an arched main leaf between its eyes and shorter leaves under it."""
    H = (z1 - z0) / 2
    for k in range(leaves):
        half = H * (1.0 - 0.17 * k)
        pts = []
        for i in range(7):
            z = zc + half * (-1 + 2 * i / 6)
            pts.append(V((x, y_mid + (y_eye - y_mid) * ((z - zc) / H) ** 2 - k * t, z)))
        for a, b in itertools.pairwise(pts):
            bar(geo, a, b, w, t, (0, 1, 0))
    for z in (z0, z1):
        geo.cyl(
            (x - w / 2 - 0.005, y_eye + 0.02, z), (x + w / 2 + 0.005, y_eye + 0.02, z), 0.034, n=12
        )
    return geo


@handler("truck.frame")
def frame(m, sp):
    part = sp["part"]
    rx, y0, y1 = sp["rail_x"], sp["rail_y0"], sp["rail_y1"]
    xo, xi = rx + 0.05, rx - 0.04
    t = 0.016
    dark, steel, bolt = Geo(), Geo(), Geo()
    # The rails: C channels opening inward.
    for s in (-1, 1):
        rail = [
            (xo, y0),
            (xo, y1),
            (xi, y1),
            (xi, y1 - t),
            (xo - t, y1 - t),
            (xo - t, y0 + t),
            (xi, y0 + t),
            (xi, y0),
        ]
        dark.prism([(s * x, y) for x, y in rail], "z", sp["frame_z0"], sp["frame_z1"])
    # Crossmembers, each with a gusset to the rail and bolts through the web.
    for z in (4.0, -0.6, -1.0, -2.3, -3.5, -4.05):
        channel_x(dark, z - 0.05, y0 + 0.06, y1 - 0.06, -(xo - t), xo - t, face=1)
        for s in (-1, 1):
            dark.box((s * (xo - t - 0.008), (y0 + y1) / 2, z), (0.008, 0.13, 0.11))
            for dz in (-0.06, 0.06):
                bolt_row(
                    bolt,
                    (s * xo, y0 + 0.07, z + dz),
                    (s * xo, y1 - 0.07, z + dz),
                    3,
                    (s, 0, 0),
                    r=0.011,
                    h=0.012,
                )
    # The hoist's base cradle between the rails, with its pin's ears.
    hb = V(sp["hoist_base"])
    channel_x(dark, hb.z - 0.06, y0 + 0.18, y1 - 0.02, -(xo - t), xo - t, face=1)
    for s in (-1, 1):
        dark.prism(
            [
                (hb.z - 0.09, y1 - 0.06),
                (hb.z + 0.09, y1 - 0.06),
                (hb.z + 0.07, hb.y + 0.06),
                (hb.z - 0.07, hb.y + 0.06),
            ],
            "x",
            s * 0.13 - 0.012,
            s * 0.13 + 0.012,
        )
    steel.cyl((-0.16, hb.y, hb.z), (0.16, hb.y, hb.z), 0.028, n=12)
    # Engine sump and the gearbox under the cab, the engine's block just seen below the hood.
    dark.box((0.0, 1.30, 3.12), (0.28, 0.36, 0.72))
    dark.box((0.0, 0.84, 3.15), (0.24, 0.14, 0.55))
    box_ = Geo().lathe(
        [
            (0.10, 0.0),
            (0.13, 0.05),
            (0.17, 0.25),
            (0.18, 0.95),
            (0.23, 1.10),
            (0.27, 1.25),
            (0.27, 1.62),
        ],
        (0.0, 0.84, 0.70),
        (0, 0, 1),
        n=20,
    )
    m.add(part, box_.bevel(0.006, 1, 40), "#3a3d40", "baked", tag="frame")
    # Drive shafts with their joints: gearbox to the forward-rear axle, then on to the rear.
    sh, yk = Geo(), Geo()
    mz, rz, ay = sp["mid_z"], sp["rear_z"], sp["axle_y"]
    for a, b in (
        ((0.0, 0.84, 0.66), (0.0, 0.56, mz + 0.40)),
        ((0.0, 0.657, mz - 0.26), (0.0, 0.56, rz + 0.40)),
    ):
        a, b = V(a), V(b)
        d = (b - a).normalized()
        sh.cyl(a + d * 0.06, b - d * 0.06, 0.045, n=12)
        for p in (a + d * 0.03, b - d * 0.03):
            yk.cyl(p - d * 0.03, p + d * 0.03, 0.06, n=10)
        mid = (a + b) / 2
        yk.cyl(mid - d * 0.10, mid + d * 0.10, 0.055, n=12)
    m.add(part, sh, "#55585c", "baked", tag="frame")
    m.add(part, yk, WHITE, "dark", tag="frame")
    # The front springs on their hangers, with the U-bolts down to the steer axle.
    fz = sp["front_z"]
    for s in (-1, 1):
        x = s * rx
        leaf_spring(dark, x, fz, fz - 0.60, fz + 0.60, 0.735, 0.70)
        dark.prism(
            [(fz + 0.56, y0), (fz + 0.70, y0), (fz + 0.66, 0.73), (fz + 0.56, 0.73)],
            "x",
            x - 0.055,
            x + 0.055,
        )
        for dx in (-0.048, 0.048):
            dark.box((x + dx, 0.80, fz - 0.62), (0.008, 0.06, 0.025))
            dark.box((x + dx, 0.82, fz - 0.62), (0.008, 0.02, 0.06))
        for dz in (-0.08, 0.08):
            for dx in (-0.048, 0.048):
                steel.cyl((x + dx, 0.60, fz + dz), (x + dx, 0.735, fz + dz), 0.011, n=6)
            dark.box((x, 0.735, fz + dz), (0.055, 0.008, 0.016))
    # The tandem's hangers, rubber bolsters and torque rods; the cross tube the beams turn on.
    tz = sp["tandem_z"]
    rub = Geo()
    for s in (-1, 1):
        dark.prism(
            [
                (tz - 0.24, y1),
                (tz + 0.24, y1),
                (tz + 0.20, 0.84),
                (tz + 0.12, 0.80),
                (tz - 0.12, 0.80),
                (tz - 0.20, 0.84),
            ],
            "x",
            s * xo if s > 0 else -0.70,
            0.70 if s > 0 else s * xo,
        )
        bolt_row(
            bolt,
            (s * xo, 1.04, tz - 0.18),
            (s * xo, 1.04, tz + 0.18),
            4,
            (s, 0, 0),
            r=0.011,
            h=0.012,
        )
        for dz in (-0.11, 0.11):
            rub.box((s * 0.575, 0.745, tz + dz), (0.05, 0.055, 0.07))
        for az in (mz, rz):
            p0, p1 = (
                V((s * 0.28, 0.86, tz + (0.18 if az > tz else -0.18))),
                V((s * 0.28, ay + 0.14, az)),
            )
            steel_rod = Geo().sweep([p0, p1], 0.028, n=10)
            steel_rod.cyl(p0 - V((0.04, 0, 0)), p0 + V((0.04, 0, 0)), 0.045, n=10)
            steel_rod.cyl(p1 - V((0.04, 0, 0)), p1 + V((0.04, 0, 0)), 0.045, n=10)
            dark.merge(steel_rod)
    for s in (-1, 1):
        dark.cyl(
            (s * 0.40 if s > 0 else -0.62, ay + 0.03, tz),
            (0.62 if s > 0 else -0.40, ay + 0.03, tz),
            0.045,
            n=14,
        )
    m.add(part, rub.bevel(0.01, 2, 30), WHITE, "rubber", tag="frame")
    # The rear: the light bar across the frame's end, the pintle hook, the body's hinge brackets
    # and the gate chains' anchors.
    rz0 = sp["frame_z0"]
    dark.box((0.0, 1.0, rz0 - 0.03), (1.22, 0.06, 0.04))
    for s in (-1, 1):
        dark.prism(
            [(rz0 + 0.20, y1), (rz0, y1), (rz0, 0.94), (rz0 + 0.20, y0 + 0.06)],
            "x",
            s * (xo + 0.012) - 0.01,
            s * (xo + 0.012) + 0.01,
        )
        dark.box((s * 0.59, 0.97, rz0 + 0.05), (0.11, 0.012, 0.06))
    dark.box((0.0, 0.88, rz0 - 0.06), (0.17, 0.15, 0.014))
    bolts(bolt, (0.0, 0.88, rz0 - 0.074), (0, 0, -1), 0.12, 6, r=0.013, h=0.012, phase=0.5)
    hook = Geo().box((0.0, 0.83, rz0 - 0.11), (0.06, 0.07, 0.05))
    hz = sp["hinge"][2]
    hook.sweep(
        [(0.0, 0.80, rz0 - 0.12), (0.0, 0.80, rz0 - 0.24), (0.0, 0.93, rz0 - 0.24)],
        0.032,
        n=10,
        fillet=0.06,
    )
    hook.box((0.0, 0.915, rz0 - 0.18), (0.022, 0.012, 0.055))
    m.add(part, hook.bevel(0.005, 1, 40), "#7c2a1e", "baked", tag="frame")
    hy = sp["hinge"][1]
    for s in (-1, 1):
        for x in (xo + 0.012, xi - 0.04):
            dark.prism(
                [
                    (hz - 0.14, y1 - 0.04),
                    (hz + 0.12, y1 - 0.04),
                    (hz + 0.06, hy + 0.06),
                    (hz - 0.06, hy + 0.06),
                ],
                "x",
                s * x - 0.012,
                s * x + 0.012,
            )
    steel.cyl((-(xo + 0.04), hy, hz), (xo + 0.04, hy, hz), 0.03, n=12)
    ca = V(sp["chain_anchor"])
    for s in (-1, 1):
        dark.box((s * (xo + 0.008), ca.y, ca.z), (0.008, 0.05, 0.06))
        steel.merge(torus((s * (xo + 0.04), ca.y - 0.02, ca.z), (0, 0, 1), 0.035, 0.009, n=12, m=6))
    # Mud flaps behind the rear axle and ahead of the forward one, on hangers off the rails.
    flaps = Geo()
    for s in (-1, 1):
        for z in (rz - 0.58, mz + 0.56):
            fz_ = z
            flaps.box((s * 0.92, 0.43, fz_), (0.30, 0.30, 0.007))
            flaps.box((s * 0.92, 0.155, fz_), (0.30, 0.025, 0.012))
            dark.box((s * 0.85, 0.75, fz_), (0.38, 0.018, 0.02))
            dark.box((s * 0.92, 0.735, fz_), (0.30, 0.012, 0.012))
            for x in (0.70, 0.92, 1.14):
                bolt.cyl((s * x, 0.70, fz_ - 0.012), (s * x, 0.70, fz_ + 0.012), 0.012, n=6)
    m.add(part, flaps.bevel(0.004, 1, 40), WHITE, "rubber", tag="frame")
    # Quarter fenders over the tandem's front quarters, on brackets.
    qf = Geo()
    for s in (-1, 1):
        for az in (mz, rz):
            qf.merge(
                band(
                    az,
                    ay,
                    0.60,
                    0.608,
                    40,
                    110,
                    0.62 if s > 0 else -1.24,
                    1.24 if s > 0 else -0.62,
                    n=12,
                )
            )
            dark.box((s * 0.90, 1.12, az + 0.08), (0.36, 0.01, 0.02))
            dark.box((s * 0.50, 0.98, az + 0.08), (0.02, 0.13, 0.02))
    m.add(part, qf.bevel(0.003, 1, 40), "#1d1e20", "baked", tag="frame")
    m.add(part, dark.bevel(0.004, 1, 40), WHITE, "dark", tag="frame")
    m.add(part, steel, WHITE, "steel", tag="frame")
    m.add(part, bolt, BOLT_C, "baked", tag="frame")


# ------------------------------------------------------------------------------------ tanks
@handler("truck.tanks")
def tanks(m, sp):
    part = sp["part"]
    dark, steel, tread = Geo(), Geo(), Geo()
    # The fuel tank on the left: a polished round tank on two strapped saddles, its filler on top.
    c, L, r = V((0.82, 0.82, 0.56)), 1.14, 0.32
    tank = Geo().lathe(
        [
            (0.0, 0.0),
            (0.24, 0.0),
            (0.30, 0.015),
            (r, 0.05),
            (r, L - 0.05),
            (0.30, L - 0.015),
            (0.24, L),
            (0.0, L),
        ],
        c,
        (0, 0, 1),
        n=32,
    )
    m.add(part, tank, ALLOY, "baked", tag="tanks")
    for t in (0.22, L - 0.22):
        dark.lathe(
            [(r + 0.004, t), (r + 0.012, t + 0.004), (r + 0.012, t + 0.05), (r + 0.004, t + 0.054)],
            c,
            (0, 0, 1),
            n=32,
            cap=False,
        )
        dark.prism(
            [(0.48, 0.48), (0.66, 0.48), (0.60, 0.70), (0.48, 0.72)], "z", c.z + t, c.z + t + 0.05
        )
        dark.box((0.49, 0.95, c.z + t + 0.025), (0.012, 0.13, 0.04))
    fc = c + V((0.12, 0.30, L - 0.30))
    steel.cyl(fc, fc + V((0.04, 0.06, 0)), 0.055, n=16)
    steel.cyl(fc + V((0.04, 0.06, 0)), fc + V((0.045, 0.07, 0)), 0.065, n=16)
    # The battery box on the right: a black box whose ribbed lid is the upper step.
    bb = V((-0.80, 0.82, 1.20))
    dark.box(bb, (0.28, 0.26, 0.42))
    tread.box(bb + V((0, 0.27, 0)), (0.29, 0.012, 0.43))
    for k in range(7):
        dark.box(bb + V((0, 0.285, -0.36 + 0.12 * k)), (0.25, 0.004, 0.012))
    for dz in (-0.2, 0.2):
        steel.box(bb + V((-0.285, 0.12, dz)), (0.008, 0.04, 0.025))
    # The cab steps under each door: a hanger plate each end, a tread at two heights.
    for s in (-1, 1):
        for z in (1.81, 2.25):
            hang = [(0.48, 1.20), (1.06, 1.20), (1.06, 0.66), (0.86, 0.62), (0.48, 0.92)]
            dark.prism([(s * x, y) for x, y in hang], "z", z - 0.008, z + 0.008)
        for y, x0 in ((0.68, 0.74), (1.04, 0.70)):
            tread.box((s * (x0 + 0.17), y, 2.03), (0.17, 0.012, 0.22))
            for k in range(5):
                dark.box((s * (x0 + 0.17), y + 0.013, 1.87 + 0.08 * k), (0.15, 0.003, 0.01))
    # Air tanks along the rails behind the cab, strapped on.
    for s in (-1, 1):
        ac = V((s * 0.62, 0.86, -0.53))
        t2 = Geo().lathe(
            [(0.0, 0.0), (0.09, 0.0), (0.12, 0.04), (0.12, 0.86), (0.09, 0.90), (0.0, 0.90)],
            ac,
            (0, 0, 1),
            n=20,
        )
        m.add(part, t2, "#5c6066", "baked", tag="tanks")
        for t in (0.15, 0.75):
            dark.lathe([(0.124, t), (0.124, t + 0.04)], ac, (0, 0, 1), n=20, cap=False)
            dark.box((s * 0.51, 0.90, ac.z + t + 0.02), (0.03, 0.06, 0.02))
        steel.cyl(ac + V((0, -0.12, 0.45)), ac + V((0, -0.16, 0.45)), 0.012, n=6)
    m.add(part, dark.bevel(0.003, 1, 40), WHITE, "dark", tag="tanks")
    m.add(part, steel, WHITE, "steel", tag="tanks")
    m.add(part, tread.bevel(0.004, 1, 40), ALLOY, "baked", tag="tanks", wear=0.2)


# ------------------------------------------------------------------------------------ exhaust
@handler("truck.exhaust")
def exhaust(m, sp):
    part = sp["part"]
    x, z = -1.0, 0.80
    zb = sp["cab_z0"]
    pipe = Geo().sweep(
        [(x, 1.30, z), (x, 3.62, z), (x, 3.80, z - 0.07)], 0.085, n=18, fillet=0.16, fillet_n=6
    )
    pipe.sweep([(x, 1.32, z), (x, 1.17, z), (-0.62, 1.15, z)], 0.07, n=14, fillet=0.10)
    m.add(part, pipe, CHROME, "baked", tag="exhaust")
    # The heat shield: a ribbed chrome sleeve on clamps.
    prof = [(0.10, 0.0)]
    for k in range(12):
        t = 0.05 + k * 0.1
        prof += [(0.104, t), (0.104, t + 0.06), (0.10, t + 0.07)]
    prof.append((0.10, 1.25))
    shield = Geo().lathe(
        [(0.088, 0.0), *prof, (0.088, 1.25)], (x, 2.0, z), (0, 1, 0), n=20, closed=True
    )
    m.add(part, shield, WHITE, "steel", tag="exhaust")
    clamps = Geo()
    for y in (2.02, 3.18, 1.55):
        clamps.lathe(
            [(0.108 if y > 1.6 else 0.093, -0.02), (0.108 if y > 1.6 else 0.093, 0.02)],
            (x, y, z),
            (0, 1, 0),
            n=20,
            cap=True,
        )
    for y in (2.20, 3.0):
        clamps.sweep(
            [(x + 0.02, y, z + 0.09), (x + 0.04, y, zb - 0.06), (x + 0.04, y, zb)], 0.014, n=8
        )
        clamps.box((x + 0.04, y, zb - 0.006), (0.04, 0.04, 0.006))
    m.add(part, clamps.bevel(0.003, 1, 40), WHITE, "dark", tag="exhaust")


# ------------------------------------------------------------------------------------ axles
@handler("truck.axle")
def axle(m, sp):
    part = sp["part"]
    ax = V(sp["at"])
    dark, steel = Geo(), Geo()
    X = V((1, 0, 0))
    if sp["axle"] == "front":
        # A drop-centre I beam with its spring pads, kingpin bosses, steering arms and tie rod.
        y, z = ax.y, ax.z
        path = [
            (-0.84, y + 0.01),
            (-0.62, y + 0.06),
            (-0.43, y + 0.10),
            (-0.24, y + 0.02),
            (0.24, y + 0.02),
            (0.43, y + 0.10),
            (0.62, y + 0.06),
            (0.84, y + 0.01),
        ]
        for (x0, y0), (x1, y1) in itertools.pairwise(path):
            bar(dark, (x0, y0, z), (x1, y1, z), 0.10, 0.03, (0, 0, 1))
            bar(dark, (x0, y0, z), (x1, y1, z), 0.11, 0.022, (0, 1, 0))
            bar(dark, (x0, y0 + 0.05, z), (x1, y1 + 0.05, z), 0.10, 0.02, (0, 1, 0))
        for s in (-1, 1):
            dark.box((s * 0.43, y + 0.165, z), (0.06, 0.012, 0.11))
            dark.cyl((s * 0.86, y - 0.10, z), (s * 0.86, y + 0.12, z), 0.05, n=14)
            dark.box((s * 0.80, y - 0.04, z - 0.14), (0.03, 0.025, 0.12))
            dark.cyl((s * 0.78, y - 0.06, z - 0.26), (s * 0.78, y - 0.02, z - 0.26), 0.035, n=10)
            dark.cyl((s * 0.58, y + 0.12, z + 0.04), (s * 0.58, y + 0.12, z + 0.26), 0.075, n=14)
        steel.cyl((-0.78, y - 0.04, z - 0.26), (0.78, y - 0.04, z - 0.26), 0.022, n=10)
    else:
        # A banjo housing with its carrier forward, the cover behind, brake chambers and the
        # walking beams' brackets underneath.
        prof = [
            (0.05, -0.80),
            (0.06, -0.74),
            (0.085, -0.70),
            (0.085, -0.62),
            (0.075, -0.58),
            (0.08, -0.30),
            (0.12, -0.22),
            (0.20, -0.16),
            (0.225, -0.09),
            (0.225, 0.09),
            (0.20, 0.16),
            (0.12, 0.22),
            (0.08, 0.30),
            (0.075, 0.58),
            (0.085, 0.62),
            (0.085, 0.70),
            (0.06, 0.74),
            (0.05, 0.80),
        ]
        dark.lathe(prof, ax, X, n=24)
        dark.lathe(
            [(0.20, 0.0), (0.205, 0.06), (0.18, 0.10), (0.13, 0.24), (0.09, 0.30), (0.065, 0.36)],
            ax,
            (0, 0, 1),
            n=22,
        )
        dark.lathe([(0.17, 0.0), (0.15, 0.06), (0.10, 0.10), (0.0, 0.12)], ax, (0, 0, -1), n=22)
        bolts(steel, ax + V((0, 0, 0.06)), (0, 0, 1), 0.19, 12, r=0.012, h=0.01)
        bolts(steel, ax - V((0, 0, 0.005)), (0, 0, -1), 0.16, 10, r=0.01, h=0.01)
        dark.cyl(ax + V((0, 0, 0.36)), ax + V((0, 0, 0.42)), 0.06, n=10)
        if sp["axle"] == "mid":
            dark.box(ax + V((0, 0.17, 0.10)), (0.13, 0.08, 0.15))
            dark.cyl(ax + V((0, 0.13, -0.10)), ax + V((0, 0.13, -0.24)), 0.055, n=10)
        for s in (-1, 1):
            dark.cyl(ax + V((s * 0.42, 0.12, 0.06)), ax + V((s * 0.42, 0.12, 0.30)), 0.085, n=14)
            dark.cyl(ax + V((s * 0.42, 0.12, 0.30)), ax + V((s * 0.42, 0.12, 0.33)), 0.095, n=14)
            steel.cyl(ax + V((s * 0.42, 0.12, 0.06)), ax + V((s * 0.42, 0.08, -0.02)), 0.012, n=6)
            for x in (0.522, 0.628):
                dark.box(ax + V((s * x, -0.06, 0.0)), (0.008, 0.07, 0.07))
            dark.box(ax + V((s * 0.28, 0.10, 0.0)), (0.04, 0.03, 0.05))
    m.add(part, dark.bevel(0.004, 1, 40), WHITE, "dark", tag="axle")
    m.add(part, steel, WHITE, "steel", tag="axle")


@handler("truck.beam")
def beam(m, sp):
    part = sp["part"]
    s = sp["side"]
    mz, rz, tz, ay = sp["mid_z"], sp["rear_z"], sp["tandem_z"], sp["axle_y"]
    py = ay + 0.03
    outline = [
        (rz - 0.07, 0.40),
        (rz - 0.07, 0.48),
        (tz - 0.25, 0.63),
        (tz + 0.25, 0.63),
        (mz + 0.07, 0.48),
        (mz + 0.07, 0.40),
        (tz + 0.20, 0.47),
        (tz - 0.20, 0.47),
    ]
    g = Geo().prism(outline, "x", s * 0.575 - 0.03, s * 0.575 + 0.03)
    x0, x1 = s * 0.575 - 0.045, s * 0.575 + 0.045
    for z in (mz, rz):
        g.cyl((x0, 0.465, z), (x1, 0.465, z), 0.05, n=14)
    g.cyl((x0, py, tz), (x1, py, tz), 0.07, n=16)
    g.box((s * 0.575, 0.66, tz), (0.05, 0.03, 0.19))
    m.add(part, g.bevel(0.006, 1, 35), WHITE, "dark", tag="beam")
    cap = Geo().cyl(
        (x1 if s > 0 else x0, py, tz), ((x1 + 0.012) if s > 0 else (x0 - 0.012), py, tz), 0.05, n=6
    )
    m.add(part, cap, BOLT_C, "baked", tag="beam")


# ------------------------------------------------------------------------------------ dump body
@handler("truck.body")
def body(m, sp):
    part = sp["part"]
    z0, z1 = sp["bed_z0"], sp["bed_z1"]
    yf, yt, hw = sp["bed_floor"], sp["bed_top"], sp["bed_hw"]
    paint, dark = Geo(), Geo()
    # The floor, worn bare by what it carries, on long sills and a row of cross sills underneath.
    floor = Geo().box((0.0, yf - 0.02, (z0 + z1) / 2), (hw + 0.04, 0.02, (z1 - z0) / 2))
    m.add(part, floor.bevel(0.004, 1, 40), WHITE, "paint", BODY, tag="body", wear=0.6)
    for s in (-1, 1):
        dark.box((s * 0.43, 1.22, (z0 + 0.15 + z1) / 2), (0.055, 0.10, (z1 - z0 - 0.15) / 2))
    n = 11
    for i in range(n):
        z = z0 + 0.20 + i * (z1 - z0 - 0.40) / (n - 1)
        channel_x(paint, z - 0.04, yf - 0.12, yf - 0.04, -(hw + 0.05), hw + 0.05, t=0.01, face=1)
    # The sides: a sheet each with a boxed top rail shedding dirt, a bottom rail and stakes.
    for s in (-1, 1):
        sx = s * (hw + 0.03)
        paint.box(
            (sx, (yf + yt) / 2 - 0.01, (z0 + z1) / 2), (0.022, (yt - yf) / 2 - 0.01, (z1 - z0) / 2)
        )
        top = [
            (hw - 0.01, yt - 0.08),
            (hw + 0.10, yt - 0.08),
            (hw + 0.10, yt + 0.02),
            (hw + 0.03, yt + 0.03),
            (hw - 0.01, yt - 0.01),
        ]
        paint.prism([(s * x, y) for x, y in top], "z", z0 + 0.02, z1 - 0.02)
        bot = [
            (hw + 0.02, yf - 0.10),
            (hw + 0.12, yf - 0.10),
            (hw + 0.12, yf + 0.04),
            (hw + 0.05, yf + 0.10),
            (hw + 0.02, yf + 0.10),
        ]
        paint.prism([(s * x, y) for x, y in bot], "z", z0, z1)
        for i in range(6):
            z = z0 + 0.42 + i * (z1 - z0 - 0.75) / 5
            stake = [
                (hw + 0.05, z - 0.07),
                (hw + 0.11, z - 0.04),
                (hw + 0.11, z + 0.04),
                (hw + 0.05, z + 0.07),
            ]
            paint.prism([(s * x, zz) for x, zz in stake], "y", yf + 0.06, yt - 0.07)
        # Rear corner posts, the gate's hinge ears on top of them and its latch pins at the foot.
        post = [
            (hw + 0.02, z0 - 0.02),
            (hw + 0.13, z0 - 0.02),
            (hw + 0.13, z0 + 0.12),
            (hw + 0.02, z0 + 0.12),
        ]
        paint.prism([(s * x, zz) for x, zz in post], "y", yf - 0.10, yt + 0.02)
        gp = V(sp["gate_pivot"])
        dark.prism(
            [
                (gp.z - 0.06, yt + 0.01),
                (gp.z + 0.14, yt + 0.01),
                (gp.z + 0.04, gp.y + 0.05),
                (gp.z - 0.06, gp.y + 0.05),
            ],
            "x",
            s * (hw + 0.065) - 0.015,
            s * (hw + 0.065) + 0.015,
        )
        dark.cyl((s * (hw + 0.04), gp.y, gp.z), (s * (hw + 0.20), gp.y, gp.z), 0.022, n=10)
        dark.cyl(
            (s * (hw + 0.10), yf + 0.02, z0 - 0.05),
            (s * (hw + 0.10), yf + 0.02, z0 - 0.08),
            0.025,
            n=10,
        )
        dark.box((s * (hw + 0.10), yf + 0.02, z0 - 0.015), (0.03, 0.04, 0.025))
    # The headboard with its ribs, and the cab shield over the hoist, on gussets.
    paint.box((0.0, (yf + yt) / 2 + 0.06, z1 - 0.02), (hw + 0.12, (yt - yf) / 2 + 0.08, 0.025))
    for k in range(4):
        y = yf + 0.22 + k * 0.30
        paint.prism(
            [(z1, y - 0.06), (z1 + 0.05, y - 0.04), (z1 + 0.05, y + 0.04), (z1, y + 0.06)],
            "x",
            -(hw + 0.08),
            hw + 0.08,
        )
    for x in (-0.65, 0.65):
        paint.prism(
            [(x - 0.07, z1), (x - 0.04, z1 + 0.05), (x + 0.04, z1 + 0.05), (x + 0.07, z1)],
            "y",
            yf - 0.08,
            yt + 0.10,
        )
    sh0, sh1 = z1, z1 + 0.38
    canopy = [
        (sh0, yt + 0.11),
        (sh1, yt + 0.17),
        (sh1, yt + 0.13),
        (sh1 - 0.03, yt + 0.11),
        (sh0, yt + 0.07),
    ]
    # A notch on the right lets the exhaust stack (x -1.0, z 0.80) stand through the shield.
    nx, nz = -0.86, sh0 + 0.11
    paint.prism(canopy, "x", nx, hw + 0.12)
    short = [(sh0, yt + 0.11), (nz, yt + 0.127), (nz, yt + 0.083), (sh0, yt + 0.07)]
    paint.prism(short, "x", -(hw + 0.12), nx)
    for x, z in (
        (-(hw + 0.10), nz),
        (-0.40, sh1 - 0.04),
        (0.40, sh1 - 0.04),
        (hw + 0.10, sh1 - 0.04),
    ):
        lift = yt + 0.07 + 0.04 * (z - sh0) / (sh1 - 0.03 - sh0)
        paint.prism([(sh0, yt - 0.20), (sh0, yt + 0.07), (z, lift)], "x", x - 0.012, x + 0.012)
    # A tarp roller on the headboard's top, behind the beacon, on a bracket each end.
    tz, ty = sh0 + 0.07, yt + 0.165
    tarp = Geo().cyl((-(hw - 0.05), ty, tz), (hw - 0.05, ty, tz), 0.05, n=16)
    m.add(part, tarp.bevel(0.01, 2, 30), "#2a2c2e", "baked", tag="body")
    for s in (-1, 1):
        x = s * (hw - 0.03)
        dark.prism(
            [
                (tz - 0.07, ty - 0.07),
                (tz + 0.07, ty - 0.06),
                (tz + 0.05, ty + 0.03),
                (tz - 0.05, ty + 0.04),
            ],
            "x",
            x - 0.012,
            x + 0.012,
        )
        dark.cyl((s * (hw - 0.05), ty, tz), (s * (hw - 0.015), ty, tz), 0.028, n=10)
    # The doghouse: two cheeks and a roof out from the headboard round the hoist's top pin.
    ht = V(sp["hoist_top"])
    for s in (-1, 1):
        dark.prism(
            [
                (z1, ht.y - 0.30),
                (z1, ht.y + 0.24),
                (ht.z + 0.08, ht.y + 0.12),
                (ht.z + 0.08, ht.y - 0.08),
            ],
            "x",
            s * 0.17 - 0.012,
            s * 0.17 + 0.012,
        )
    dark.box(
        (0.0, ht.y + 0.19, (z1 + ht.z) / 2 + 0.02),
        (0.182, 0.012, (ht.z - z1) / 2 + 0.06),
        rot_x(-20),
    )
    dark.cyl((-0.20, ht.y, ht.z), (0.20, ht.y, ht.z), 0.035, n=12)
    # The body's hinge brackets at the rear of its long sills.
    hg = V(sp["hinge"])
    for s in (-1, 1):
        dark.prism(
            [
                (hg.z - 0.10, 1.32),
                (hg.z + 0.30, 1.32),
                (hg.z + 0.10, hg.y - 0.02),
                (hg.z - 0.04, hg.y - 0.06),
            ],
            "x",
            s * 0.43 - 0.045,
            s * 0.43 + 0.045,
        )
        dark.cyl((s * 0.38, hg.y, hg.z), (s * 0.48, hg.y, hg.z), 0.05, n=14)
    m.add(part, paint.bevel(0.005, 1, 35), WHITE, "paint", BODY, tag="body")
    m.add(part, dark.bevel(0.004, 1, 40), WHITE, "dark", tag="body")


@handler("truck.gate")
def gate(m, sp):
    part = sp["part"]
    z0, yf, yt, hw = sp["bed_z0"], sp["bed_floor"], sp["bed_top"], sp["bed_hw"]
    gp, ce = V(sp["gate_pivot"]), V(sp["chain_eye"])
    zg = z0 - 0.06
    paint, dark = Geo(), Geo()
    y0, y1 = 1.36, yt
    plate = Geo().box((0.0, (y0 + y1) / 2, zg), (hw + 0.06, (y1 - y0) / 2, 0.015))
    m.add(part, plate.bevel(0.004, 1, 40), WHITE, "paint", BODY, tag="gate", wear=0.25)
    # A boxed frame round the plate's back, and ribs across it.
    zb = zg - 0.015
    for y, h in ((y1 - 0.04, 0.045), (y0 + 0.04, 0.045)):
        paint.box((0.0, y, zb - 0.035), (hw + 0.08, h, 0.035))
    for s in (-1, 1):
        paint.box((s * (hw + 0.035), (y0 + y1) / 2, zb - 0.035), (0.045, (y1 - y0) / 2, 0.035))
    for k in range(3):
        y = 1.66 + k * 0.30
        paint.prism(
            [(zb, y - 0.06), (zb - 0.05, y - 0.035), (zb - 0.05, y + 0.035), (zb, y + 0.06)],
            "x",
            -(hw - 0.01),
            hw - 0.01,
        )
    # The arms: from the gate's top corners up to the pivot, then forward along the top rails to
    # the chain eyes.
    for s in (-1, 1):
        x = s * (hw + 0.13)
        arm = [
            (zg + 0.02, y1 - 0.12),
            (zg - 0.02, y1 - 0.02),
            (gp.z - 0.05, gp.y + 0.06),
            (ce.z - 0.04, gp.y + 0.08),
            (ce.z + 0.06, gp.y + 0.05),
            (ce.z + 0.04, gp.y + 0.0),
            (gp.z + 0.10, gp.y - 0.02),
            (zg + 0.06, y1 - 0.16),
        ]
        paint.prism(arm, "x", x - 0.016, x + 0.016)
        dark.cyl((x - s * 0.03, gp.y, gp.z), (x + s * 0.03, gp.y, gp.z), 0.04, n=14)
        dark.merge(torus((ce.x * s, ce.y - 0.02, ce.z), (1, 0, 0), 0.03, 0.01, n=12, m=6))
        dark.box((s * (hw + 0.10), ce.y + 0.01, ce.z), (0.04, 0.012, 0.03))
        # The latch hooks at the foot, over the body's pins.
        dark.prism(
            [
                (zg + 0.01, yf + 0.10),
                (zg - 0.06, yf + 0.10),
                (zg - 0.06, yf - 0.02),
                (z0 - 0.03, yf - 0.04),
                (zg + 0.01, yf - 0.0),
            ],
            "x",
            s * (hw + 0.10) - 0.012,
            s * (hw + 0.10) + 0.012,
        )
    m.add(part, paint.bevel(0.005, 1, 35), WHITE, "paint", BODY, tag="gate")
    m.add(part, dark.bevel(0.004, 1, 40), WHITE, "dark", tag="gate")


# ------------------------------------------------------------------------------------ hoist
@handler("truck.hoist")
def hoist(m, sp):
    part = sp["part"]
    i, a, u, r, L = sp["stage"], V(sp["at"]), V(sp["axis"]).normalized(), sp["r"], sp["length"]
    if i == 0:
        g = Geo().lathe(
            [
                (0.0, 0.0),
                (r + 0.01, 0.0),
                (r + 0.01, 0.05),
                (r, 0.06),
                (r, L - 0.07),
                (r + 0.018, L - 0.06),
                (r + 0.018, L),
                (r - 0.012, L),
            ],
            a,
            u,
            n=24,
        )
        g.cyl(a - V((0.11, 0, 0)), a + V((0.11, 0, 0)), 0.07, n=16)
        g.cyl(a - V((0.13, 0, 0)), a + V((0.13, 0, 0)), 0.03, n=10)
        bolts(g, a + u * L, u, r + 0.008, 10, r=0.009, h=0.008)
        m.add(part, g.bevel(0.004, 1, 40), "#2b2d30", "baked", tag="hoist")
        return
    g = Geo().lathe(
        [(r, 0.0), (r, L - 0.03), (r + 0.008, L - 0.025), (r + 0.008, L), (r - 0.01, L)], a, u, n=24
    )
    m.add(part, g, WHITE, "steel", tag="hoist")
    if i == 6:
        e = a + u * L
        eye = Geo().cyl(e - V((0.09, 0, 0)), e + V((0.09, 0, 0)), 0.065, n=16)
        eye.cyl(e - u * 0.07, e, r * 0.9, n=16)
        m.add(part, eye.bevel(0.004, 1, 40), "#2b2d30", "baked", tag="hoist")
