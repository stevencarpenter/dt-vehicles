"""The motor grader's own parts (a 140 class machine): the rear frame and engine enclosure, the
tandem cases, the arched front frame with its saddle and nose, the front axle, the drawbar, the
toothed circle and the moldboard. Each handler replaces the blockout grader.py tags with its
spec's kind. Every point is in the item's frame at rest: +x left, +y up, +z forward, metres.
"""

import itertools
import math

import bmesh
from core import Geo
from kit import BOLT, WHITE, V, bolt_row, bolts, handler
from mathutils import Matrix

EDGE_STEEL = "#6c6a67"  # a cutting edge: through-hardened steel, polished where the soil rubs
TOOTH = "#77736d"  # the circle's machined teeth, unpainted
STACK = "#3a3431"  # the exhaust stack, burnt
MAT = "#26272a"  # the anti-slip coat on a walkway or a step
LINE = "#a4a8ad"  # a steel hydraulic line
GRILLE = "#121314"  # the dark behind a grille or a louvre
LENS_DIM = "#8d9197"


# ------------------------------------------------------------------------------------ helpers
def bx(geo, a, b, R=None):
    """A box between two corners."""
    lo = V([min(a[i], b[i]) for i in range(3)])
    hi = V([max(a[i], b[i]) for i in range(3)])
    return geo.box((lo + hi) / 2, (hi - lo) / 2, R)


def solid(geo, verts, faces):
    """Faces of a closed piece, wound outward."""
    new = geo.poly(verts, faces)
    bmesh.ops.recalc_face_normals(geo.bm, faces=new)
    return geo


def arc(cu, cv, r, a0, a1, n):
    """Points of a circular arc in a plane, from angle a0 to a1 (degrees)."""
    return [
        (
            cu + r * math.cos(math.radians(a0 + (a1 - a0) * k / n)),
            cv + r * math.sin(math.radians(a0 + (a1 - a0) * k / n)),
        )
        for k in range(n + 1)
    ]


def fillet(pts, f, n=6):
    """A 2D polyline with its corners bent to about radius f."""
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        a, b, c = pts[i - 1], pts[i], pts[i + 1]
        d0 = (a[0] - b[0], a[1] - b[1])
        d1 = (c[0] - b[0], c[1] - b[1])
        l0, l1 = math.hypot(*d0), math.hypot(*d1)
        r = min(f, l0 * 0.45, l1 * 0.45)
        p0 = (b[0] + d0[0] / l0 * r, b[1] + d0[1] / l0 * r)
        p1 = (b[0] + d1[0] / l1 * r, b[1] + d1[1] / l1 * r)
        for k in range(n + 1):
            t = k / n
            out.append(
                (
                    (1 - t) ** 2 * p0[0] + 2 * t * (1 - t) * b[0] + t * t * p1[0],
                    (1 - t) ** 2 * p0[1] + 2 * t * (1 - t) * b[1] + t * t * p1[1],
                )
            )
    out.append(pts[-1])
    return out


def interp(line, u):
    """The second coordinate of a polyline [(u, v)] (u rising) at u."""
    if u <= line[0][0]:
        return line[0][1]
    for (u0, v0), (u1, v1) in itertools.pairwise(line):
        if u <= u1:
            t = (u - u0) / max(u1 - u0, 1e-9)
            return v0 + (v1 - v0) * t
    return line[-1][1]


def spline(pts, n):
    """A Catmull-Rom curve through 2D points, n samples per span."""
    out = []
    p = [pts[0], *pts, pts[-1]]
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for k in range(n):
            t = k / n
            out.append(
                tuple(
                    0.5
                    * (
                        2 * p1[j]
                        + (-p0[j] + p2[j]) * t
                        + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                        + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t**3
                    )
                    for j in range(2)
                )
            )
    out.append(pts[-1])
    return out


def normals(line):
    """Unit normals of a polyline [(z, y)]: the tangent turned a quarter clockwise, so a line
    rising in y has its normal toward +z and a line running along +z has it toward -y."""
    out = []
    for i in range(len(line)):
        a = line[max(i - 1, 0)]
        b = line[min(i + 1, len(line) - 1)]
        tz, ty = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tz, ty) or 1.0
        out.append((ty / ln, -tz / ln))
    return out


def strip(geo, line, a, b, x0, x1):
    """A plate across x from x0 to x1 along a polyline [(z, y)]: its faces offset a and b along
    the line's normals (see normals())."""
    secs = []
    for (z, y), (nz, ny) in zip(line, normals(line), strict=True):
        f = (z + nz * a, y + ny * a)
        k = (z + nz * b, y + ny * b)
        secs.append(
            [V((x0, f[1], f[0])), V((x1, f[1], f[0])), V((x1, k[1], k[0])), V((x0, k[1], k[0]))]
        )
    return geo.loft(secs)


def gear_ring(geo, c, r_in, r_root, r_tip, teeth, y0, y1):
    """A flat ring about the vertical through c, its outer edge cut into teeth."""
    cx, cz = c[0], c[2]
    outer, angs = [], []
    da = 2 * math.pi / teeth
    for k in range(teeth):
        for off, r in ((-0.32, r_root), (-0.16, r_tip), (0.16, r_tip), (0.32, r_root)):
            a = (k + off) * da
            outer.append(r)
            angs.append(a)
    n = len(angs)
    verts = []
    for y in (y0, y1):
        verts += [
            (cx + r * math.cos(a), y, cz + r * math.sin(a))
            for r, a in zip(outer, angs, strict=True)
        ]
        verts += [(cx + r_in * math.cos(a), y, cz + r_in * math.sin(a)) for a in angs]
    bo, bi, to, ti = 0, n, 2 * n, 3 * n
    faces = []
    for i in range(n):
        j = (i + 1) % n
        faces.append((bo + i, bo + j, to + j, to + i))
        faces.append((bi + j, bi + i, ti + i, ti + j))
        faces.append((to + i, to + j, ti + j, ti + i))
        faces.append((bo + j, bo + i, bi + i, bi + j))
    return solid(geo, verts, faces)


def annulus(geo, c, r0, r1, y0, y1, n=64):
    """A flat ring about the vertical through c."""
    return geo.lathe(
        [(r0, 0.0), (r1, 0.0), (r1, y1 - y0), (r0, y1 - y0)],
        V((c[0], y0, c[2])),
        (0, 1, 0),
        n=n,
        closed=True,
    )


def tab_x(geo, x0, x1, cz, cy, r, base, toward="down", n=8):
    """A plate across x with a round end about (cz, cy): its straight sides run from the round
    end to the line y = base (toward "down" or "up") or z = base ("back" or "front")."""
    if toward == "down":
        pts = [*arc(cz, cy, r, 0, 180, n), (cz - r, base), (cz + r, base)]
    elif toward == "up":
        pts = [*arc(cz, cy, r, 180, 360, n), (cz + r, base), (cz - r, base)]
    elif toward == "back":
        pts = [*arc(cz, cy, r, -90, 90, n), (base, cy + r), (base, cy - r)]
    else:
        pts = [*arc(cz, cy, r, 90, 270, n), (base, cy - r), (base, cy + r)]
    return geo.prism(pts, "x", x0, x1)


def pin_x(geo, cz, cy, x0, x1, r, head=True):
    """A pin across x with a head at x1's end and a retainer bolt at x0's."""
    geo.cyl((x0, cy, cz), (x1, cy, cz), r, n=12)
    if head:
        s = 1 if x1 > x0 else -1
        geo.cyl((x1, cy, cz), (x1 + s * 0.012, cy, cz), r * 1.55, n=12)
        bx(geo, (x1, cy - r * 1.1, cz + r * 1.7), (x1 + s * 0.01, cy + r * 1.1, cz + r * 3.0))
        geo.cyl((x1 + s * 0.01, cy, cz + r * 2.4), (x1 + s * 0.02, cy, cz + r * 2.4), r * 0.55, n=6)
    return geo


def tread(geo, x0, x1, z0, z1, y, pitch=0.055):
    """Raised anti-slip bars on a walkway, crossing each other."""
    nx, nz = max(1, int((x1 - x0) / pitch)), max(1, int((z1 - z0) / pitch))
    for i in range(nx):
        for k in range(nz):
            c = V((x0 + (i + 0.5) * (x1 - x0) / nx, y + 0.003, z0 + (k + 0.5) * (z1 - z0) / nz))
            R = Matrix.Rotation(math.radians(45 if (i + k) % 2 else -45), 3, "Y")
            geo.box(c, (0.014, 0.003, 0.004), R)
    return geo


def hose(geo, pts, r=0.013, n=8, fillet_r=0.08):
    return geo.sweep([V(p) for p in pts], r, n=n, fillet=fillet_r, fillet_n=4)


# ------------------------------------------------------------------------------------ rear frame
@handler("grader.rear_frame")
def rear_frame(m, sp):
    part = sp["part"]
    rx = sp["rail_x"]
    ry0, ry1 = sp["rail_y"]
    rz0, _rz1 = sp["rail_z"]
    az = sp["artic"][2]
    frame = Geo()
    for s in (-1, 1):
        # The rails: box beams back to the bumper, bent in toward the hitch at the front.
        bx(frame, (s * (rx - 0.09), ry0, rz0), (s * (rx + 0.09), ry1, 0.95))
        frame.prism(
            [(s * (rx - 0.09), 0.95), (s * (rx + 0.09), 0.95), (s * 0.30, 1.50), (s * 0.14, 1.50)],
            "y",
            ry0,
            ry1,
        )
    # The hitch: a box between the rails' ends holding the articulation's two ears.
    bx(frame, (-0.27, 0.72, 1.40), (0.27, 1.32, 1.92))
    for y0, y1 in ((0.72, 0.79), (1.29, 1.36)):
        pts = [(-0.18, 1.8), (0.18, 1.8), *arc(0.0, az, 0.18, 0, 180, 10)]
        frame.prism(pts, "y", y0, y1)
    # A cross member under the radiator, and one ahead of the engine.
    bx(frame, (-rx, 0.92, rz0), (rx, 1.16, rz0 + 0.16))
    bx(frame, (-rx, 0.93, 0.55), (rx, 1.17, 0.75))
    frame.bevel(0.012, 2, 30)
    m.add(part, frame, WHITE, "dark", tag="grader.frame", wear=0.1)
    # The articulation pin's caps, and the cylinders' clevises on the rails.
    pins = Geo()
    for y, d in ((1.36, 1), (0.72, -1)):
        pins.cyl((0, y, az), (0, y + d * 0.03, az), 0.08, n=20)
        bolts(pins, (0, y + d * 0.03, az), (0, d, 0), 0.055, 4, r=0.011, h=0.008)
    clev = Geo()
    for bz in sp["artic_base"]:
        s = 1 if bz[0] > 0 else -1
        x, y, z = bz
        for xa, xb in ((x - s * 0.088, x - s * 0.066), (x + s * 0.066, x + s * 0.088)):
            tab_x(clev, min(xa, xb), max(xa, xb), z, y, 0.07, z - 0.16, "back")
        bx(clev, (s * 0.28, y - 0.07, z - 0.20), (x + s * 0.088, y + 0.07, z - 0.12))
        pin_x(pins, z, y, x - s * 0.10, x + s * 0.10, 0.022)
    m.add(part, clev.bevel(0.004, 1, 40), WHITE, "dark", tag="grader.frame")
    m.add(part, pins.bevel(0.002, 1, 40), "#7d8186", "baked", tag="grader.frame")

    # The cab's pedestal: a box with a service panel each side and a step plate.
    pd = sp["pedestal"]
    ped = Geo()
    bx(ped, (-pd["hw"], pd["y"][0], pd["z"][0]), (pd["hw"], pd["y"][1] - 0.012, pd["z"][1]))
    ped.bevel(0.02, 2, 30)
    m.add(part, ped, WHITE, "paint", tag="grader.cab_base")
    pan = Geo()
    lat = Geo()
    for s in (-1, 1):
        x = s * (pd["hw"] + 0.006)
        bx(
            pan,
            (x - 0.006, pd["y"][0] + 0.06, pd["z"][0] + 0.20),
            (x + 0.006, pd["y"][1] - 0.07, pd["z"][1] - 0.12),
        )
        bx(
            lat,
            (x + s * 0.006 - 0.004, 1.37, pd["z"][1] - 0.24),
            (x + s * 0.006 + 0.004, 1.40, pd["z"][1] - 0.16),
        )
        for zz in (pd["z"][0] + 0.26, pd["z"][1] - 0.30):
            lat.cyl(
                (x + s * 0.008, pd["y"][1] - 0.07, zz),
                (x + s * 0.008, pd["y"][1] - 0.13, zz),
                0.01,
                n=8,
            )
    m.add(part, pan.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.cab_base")
    m.add(part, lat, WHITE, "dark", tag="grader.cab_base")

    # The bumper: a deep plate with chamfered corners, a hitch in its middle and the plates a
    # ripper bolts to.
    bp = sp["bumper"]
    bz0, bz1 = bp["z"]
    by0, by1 = bp["y"]
    bum = Geo().prism(
        [
            (bz1, by0),
            (bz1, by1),
            (bz0 + 0.04, by1),
            (bz0, by1 - 0.05),
            (bz0, by0 + 0.05),
            (bz0 + 0.04, by0),
        ],
        "x",
        -bp["hw"],
        bp["hw"],
    )
    # Ripper mounting plates, a pair each side, with their pin bosses.
    for s in (-1, 1):
        for dx in (-0.045, 0.045):
            xc = s * 0.42 + dx
            bum.prism(
                [
                    (bz0 + 0.03, by0 - 0.06),
                    (bz0 - 0.03, by0 - 0.02),
                    (bz0 - 0.03, by1 - 0.02),
                    (bz0 + 0.03, by1),
                ],
                "x",
                xc - 0.016,
                xc + 0.016,
            )
        for yy in (by0 + 0.0, by1 - 0.10):
            bum.cyl(
                (s * 0.42 - 0.075, yy, bz0 - 0.005),
                (s * 0.42 + 0.075, yy, bz0 - 0.005),
                0.026,
                n=12,
            )
    bum.bevel(0.01, 2, 30)
    m.add(part, bum, WHITE, "paint", tag="grader.bumper", wear=0.12)
    hitch = Geo()
    hz = bz0 + 0.015
    for y in (0.84, 0.97):
        hitch.prism(
            [*arc(0.0, hz, 0.045, 180, 360, 8), (0.045, bz0 + 0.05), (-0.045, bz0 + 0.05)],
            "y",
            y,
            y + 0.025,
        )
    hitch.cyl((0, 0.81, hz), (0, 1.03, hz), 0.02, n=12)
    hitch.lathe([(0.03, 0.0), (0.03, 0.012)], V((0, 1.03, hz)), (0, 1, 0), n=12)
    hitch.sweep(
        [V((0, 1.042, hz)), V((0, 1.09, hz)), V((0, 1.09, hz + 0.05)), V((0, 1.06, hz + 0.05))],
        0.007,
        n=6,
        fillet=0.02,
    )
    bolt_row(
        hitch, (-0.85, by1 - 0.03, bz0), (0.85, by1 - 0.03, bz0), 9, (0, 0, -1), r=0.012, h=0.008
    )
    m.add(part, hitch.bevel(0.003, 1, 40), "#6f7378", "baked", tag="grader.bumper", wear=0.3)
    step = Geo()
    bx(step, (-0.55, by1, bz0 + 0.03), (0.55, by1 + 0.006, bz1 - 0.02))
    tread(step, -0.53, 0.53, bz0 + 0.04, bz1 - 0.03, by1 + 0.006)
    m.add(part, step, MAT, "baked", tag="grader.bumper")

    # Under the engine: the transmission, the oil pan, the tandem drive's housing and the two
    # final drive drums the tandem cases turn on.
    dr = Geo()
    bx(dr, (-0.27, 0.56, -0.55), (0.27, 0.93, 0.85)).bevel(0.03, 2, 30)
    m.add(part, dr, WHITE, "dark", tag="grader.drive")
    dr2 = Geo()
    bx(dr2, (-0.25, 0.74, -2.15), (0.25, 0.95, -0.62))
    for i in range(7):
        z = -2.05 + i * 0.2
        bx(dr2, (-0.255, 0.75, z), (0.255, 0.93, z + 0.025))
    m.add(part, dr2.bevel(0.006, 1, 40), WHITE, "dark", tag="grader.drive")
    ay = sp["axle_y"]
    hub = Geo()
    hub.cyl((-0.52, ay, 0.0), (0.52, ay, 0.0), 0.23, n=32)
    for s in (-1, 1):
        hub.lathe(
            [(0.23, s * 0.40), (0.29, s * 0.46), (0.29, s * 0.60), (0.25, s * 0.62)][
                :: 1 if s > 0 else -1
            ],
            V((0, ay, 0)),
            (1, 0, 0),
            n=36,
        )
        bolts(hub, (s * 0.46, ay, 0.0), (-s, 0, 0), 0.26, 12, r=0.013, h=0.01)
    m.add(part, hub.bevel(0.006, 1, 40), WHITE, "paint", tag="grader.drive")

    # The fuel tank under the radiator, strapped up, with its filler and the engine steps.
    tz0, tz1 = rz0 + 0.02, -1.66
    tank = Geo()
    bx(tank, (-0.55, 0.46, tz0), (0.55, 0.89, tz1)).bevel(0.05, 3, 30)
    m.add(part, tank, WHITE, "paint", tag="grader.tank")
    straps = Geo()
    for z in (tz0 + 0.22, tz1 - 0.22):
        bx(straps, (-0.556, 0.455, z - 0.025), (0.556, 0.895, z + 0.025))
    straps.bevel(0.006, 1, 40)
    straps.cyl((-0.50, 0.80, tz0 + 0.45), (-0.60, 0.92, tz0 + 0.45), 0.045, n=14)
    m.add(part, straps, WHITE, "dark", tag="grader.tank")
    cap = Geo().lathe(
        [(0.062, 0.0), (0.062, 0.025), (0.05, 0.035), (0.02, 0.038)],
        V((-0.60, 0.92, tz0 + 0.45)),
        V((-0.10, 0.12, 0)).normalized(),
        n=16,
    )
    m.add(part, cap, "#8d9197", "baked", tag="grader.tank")
    steps = Geo()
    for s in (-1, 1):
        x0, x1 = s * 0.56, s * 0.76
        sz0, sz1 = tz0 + 0.08, tz0 + 0.40
        for x in (x0, x1):
            bx(steps, (x - 0.008, 0.57, sz0), (x + 0.008, 0.62, sz1))
        for zz in (sz0, sz1):
            bx(steps, (x0, 0.57, zz - 0.008), (x1, 0.62, zz + 0.008))
        for k in range(1, 6):
            zz = sz0 + k * (sz1 - sz0) / 6
            bx(steps, (x0, 0.585, zz - 0.006), (x1, 0.62, zz + 0.006))
        # The hanger up to the rail.
        bx(steps, (s * 0.52, 0.57, sz0 + 0.12), (s * 0.565, 0.92, sz0 + 0.20))
    m.add(part, steps.bevel(0.002, 1, 40), WHITE, "dark", tag="grader.tank")
    # The battery box (right) and the tool box (left) on hangers off the rails.
    box_ = Geo()
    lids = Geo()
    for s in (-1, 1):
        x0, x1 = s * 0.63, s * 0.90
        z0, z1 = -2.12, -1.58
        bx(box_, (x0, 0.86, z0), (x1, 1.20, z1))
        bx(box_, (s * 0.50, 1.02, z0 + 0.10), (x0, 1.08, z1 - 0.10))
        bx(lids, (x1, 0.90, z0 + 0.03), (x1 + s * 0.008, 1.16, z1 - 0.03))
        for zz in (z0 + 0.12, z1 - 0.12):
            bx(lids, (x1 + s * 0.008, 1.10, zz - 0.025), (x1 + s * 0.02, 1.13, zz + 0.025))
    m.add(part, box_.bevel(0.012, 2, 30), WHITE, "paint", tag="grader.boxes")
    m.add(part, lids.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.boxes")


# ------------------------------------------------------------------------------------ hood
def _hood_top(e):
    return [
        (e["z1"], e["y1"]),
        (-0.30, e["y1"]),
        (-2.20, e["y1"] - 0.22),
        (-2.44, e["y1"] - 0.32),
        (e["z0"] + 0.05, e["y1"] - 0.45),
    ]


@handler("grader.hood")
def hood(m, sp):
    part = sp["part"]
    e = sp["engine"]
    hw = e["hw"]
    zr = e["z0"] + 0.05  # the shell's rear face; the grille's frame stands behind it
    top = _hood_top(e)
    top_inc = sorted(top)

    def ytop(z):
        return interp(top_inc, z)

    shell = Geo().prism(
        [
            (e["z1"], e["y0"]),
            (e["z1"], e["y1"]),
            (-0.30, e["y1"]),
            (-2.20, e["y1"] - 0.22),
            (-2.44, e["y1"] - 0.32),
            (zr, e["y1"] - 0.45),
            (zr, e["y0"]),
        ],
        "x",
        -(hw - 0.018),
        hw - 0.018,
    )
    shell.bevel(0.05, 3, 25)
    m.add(part, shell, WHITE, "paint", tag="grader.hood")

    # Side doors: each a frame round a louvre, hinged at its front edge, latched at its back.
    doors = [(-2.42, -1.66), (-1.62, -0.86), (-0.82, e["z1"] - 0.10)]
    dgeo, dark, slats, fit = Geo(), Geo(), Geo(), Geo()
    yb = e["y0"] + 0.06
    for s in (-1, 1):
        xa, xb = s * (hw - 0.018), s * hw
        lo_, hi_ = min(xa, xb), max(xa, xb)
        for za, zb in doors:
            ta, tb = ytop(za) - 0.11, ytop(zb) - 0.11
            # The opening of the louvre.
            oz0, oz1 = za + 0.08, zb - 0.08
            oy0, oy1 = yb + 0.36, min(ta, tb) - 0.08
            dgeo.prism([(za, yb), (zb, yb), (zb, oy0), (za, oy0)], "x", lo_, hi_)
            dgeo.prism([(za, oy1), (zb, oy1), (zb, tb), (za, ta)], "x", lo_, hi_)
            dgeo.prism([(za, oy0), (oz0, oy0), (oz0, oy1), (za, oy1)], "x", lo_, hi_)
            dgeo.prism([(oz1, oy0), (zb, oy0), (zb, oy1), (oz1, oy1)], "x", lo_, hi_)
            bx(dark, (s * (hw - 0.03), oy0, oz0), (s * (hw - 0.006), oy1, oz1))
            k = 0
            y = oy0 + 0.03
            while y < oy1 - 0.015:
                R = Matrix.Rotation(math.radians(s * 38), 3, "Z")
                slats.box(
                    V((s * (hw - 0.012), y, (oz0 + oz1) / 2)), (0.003, 0.02, (oz1 - oz0) / 2), R
                )
                y += 0.042
                k += 1
            # Hinges at the front edge, a latch and its lock at the back.
            for yy in (yb + 0.16, oy1 - 0.05):
                fit.cyl(
                    (s * (hw + 0.012), yy - 0.05, zb - 0.012),
                    (s * (hw + 0.012), yy + 0.05, zb - 0.012),
                    0.011,
                    n=8,
                )
                bx(fit, (s * hw, yy - 0.04, zb - 0.05), (s * (hw + 0.006), yy + 0.04, zb - 0.012))
            bx(fit, (s * hw, yb + 0.18, za + 0.04), (s * (hw + 0.014), yb + 0.22, za + 0.14))
            fit.cyl(
                (s * hw, yb + 0.26, za + 0.09), (s * (hw + 0.008), yb + 0.26, za + 0.09), 0.012, n=8
            )
    m.add(part, dgeo.bevel(0.005, 1, 40), WHITE, "paint", tag="grader.hood")
    m.add(part, dark, GRILLE, "baked", tag="grader.hood", ao=0.3)
    m.add(part, slats, WHITE, "paint", tag="grader.hood")
    m.add(part, fit, WHITE, "dark", tag="grader.hood")

    # The top: an access cover, lifting eyes, a grab rail at the back.
    tp = Geo()
    z0c, z1c = -1.05, -0.35
    tp.prism(
        [(z0c, ytop(z0c)), (z1c, ytop(z1c)), (z1c, ytop(z1c) + 0.008), (z0c, ytop(z0c) + 0.008)],
        "x",
        -0.34,
        0.34,
    )
    eyes = Geo()
    for s in (-1, 1):
        for zz in (e["z1"] - 0.25, -2.0):
            yy = ytop(zz)
            tab_x(eyes, s * 0.40 - 0.012, s * 0.40 + 0.012, zz, yy + 0.05, 0.04, yy - 0.01, "down")
    bolts_top = Geo()
    for xx in (-0.30, 0.30):
        for zz in (z0c + 0.04, z1c - 0.04):
            bolts_top.cyl((xx, ytop(zz) + 0.008, zz), (xx, ytop(zz) + 0.016, zz), 0.012, n=6)
    m.add(part, tp.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.hood")
    m.add(part, eyes.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.hood")
    m.add(part, bolts_top, BOLT, "baked", tag="grader.hood")

    # The rear: the radiator grille in a frame, with a guard of bars over it.
    gy0, gy1 = e["y0"] + 0.10, e["y1"] - 0.58
    gx = hw - 0.10
    fr = Geo()
    zf0, zf1 = e["z0"] - 0.01, zr + 0.01
    bx(fr, (-hw + 0.018, e["y0"], zf0), (-gx, e["y1"] - 0.46, zf1))
    bx(fr, (gx, e["y0"], zf0), (hw - 0.018, e["y1"] - 0.46, zf1))
    bx(fr, (-gx, gy1, zf0), (gx, e["y1"] - 0.46, zf1))
    bx(fr, (-gx, e["y0"], zf0), (gx, gy0, zf1))
    m.add(part, fr.bevel(0.01, 2, 30), WHITE, "paint", tag="grader.hood")
    gr = Geo()
    bx(gr, (-gx, gy0, zr - 0.03), (gx, gy1, zr))
    m.add(part, gr, GRILLE, "baked", tag="grader.hood", ao=0.3)
    gs = Geo()
    y = gy0 + 0.02
    while y < gy1 - 0.01:
        gs.box(
            V((0.0, y, zr - 0.035)), (gx, 0.012, 0.003), Matrix.Rotation(math.radians(-35), 3, "X")
        )
        y += 0.03
    m.add(part, gs, WHITE, "dark", tag="grader.hood")
    guard = Geo()
    for i in range(7):
        xx = -gx + 0.06 + i * (2 * gx - 0.12) / 6
        bx(
            guard,
            (xx - 0.012, gy0 - 0.04, e["z0"] - 0.035),
            (xx + 0.012, gy1 + 0.04, e["z0"] - 0.012),
        )
    for yy in (gy0 + 0.10, (gy0 + gy1) / 2, gy1 - 0.10):
        bx(guard, (-gx - 0.04, yy - 0.012, e["z0"] - 0.05), (gx + 0.04, yy + 0.012, e["z0"] - 0.03))
    for xx in (-gx - 0.02, gx + 0.02):
        for yy in (gy0 + 0.10, gy1 - 0.10):
            guard.cyl((xx, yy, e["z0"] - 0.05), (xx, yy, e["z0"] - 0.058), 0.014, n=6)
    m.add(part, guard.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.hood")

    # The exhaust stack: a flange and boot on the hood, the pipe, a clamp and a slanted tip.
    ex, ez, ey = sp["exhaust"]
    yh = ytop(ez)
    st = Geo()
    st.cyl((ex, yh - 0.02, ez), (ex, yh + 0.02, ez), 0.105, n=20)
    st.lathe(
        [(0.09, yh + 0.02), (0.08, yh + 0.10), (0.068, yh + 0.14)], V((ex, 0, ez)), (0, 1, 0), n=20
    )
    rings = []
    for k, yy in enumerate((yh + 0.13, ey - 0.12, ey)):
        ring = []
        for i in range(20):
            a = 2 * math.pi * i / 20
            dx, dz = 0.065 * math.cos(a), 0.065 * math.sin(a)
            ring.append(V((ex + dx, yy + (dz * 0.8 if k == 2 else 0.0), ez + dz)))
        rings.append(ring)
    st.loft(rings)
    st.cyl((ex, ey - 0.30, ez), (ex, ey - 0.26, ez), 0.072, n=20)
    m.add(part, st.bevel(0.003, 1, 40), STACK, "baked", tag="grader.hood")
    soot = Geo()
    sr = []
    for lift in (0.0, 0.004):
        ring = []
        for i in range(20):
            a = 2 * math.pi * i / 20
            dx, dz = 0.052 * math.cos(a), 0.052 * math.sin(a)
            ring.append(V((ex + dx, ey + dz * 0.8 - 0.004 + lift, ez + dz)))
        sr.append(ring)
    soot.loft(sr)
    m.add(part, soot, "#0d0d0e", "baked", tag="grader.hood", ao=0.0)

    # The air precleaner: an intake pipe up to a finned bowl under a cap.
    ix, iz, iy = sp["intake"]
    iy -= 0.12
    yh = ytop(iz)
    pc = Geo()
    pc.cyl((ix, yh - 0.02, iz), (ix, yh + 0.02, iz), 0.09, n=20)
    pc.cyl((ix, yh, iz), (ix, iy, iz), 0.058, n=20)
    pc.lathe(
        [
            (0.06, iy - 0.01),
            (0.12, iy + 0.03),
            (0.14, iy + 0.06),
            (0.14, iy + 0.17),
            (0.12, iy + 0.20),
            (0.05, iy + 0.22),
            (0.01, iy + 0.225),
        ],
        V((ix, 0, iz)),
        (0, 1, 0),
        n=24,
    )
    pc.cyl((ix, iy + 0.10, iz), (ix, iy + 0.12, iz), 0.15, n=24)
    for i in range(12):
        a = 2 * math.pi * i / 12
        c = V((ix + 0.142 * math.cos(a), iy + 0.115, iz + 0.142 * math.sin(a)))
        pc.box(c, (0.004, 0.05, 0.012), Matrix.Rotation(-a, 3, "Y"))
    m.add(part, pc.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.hood")
    clamp = Geo()
    for yy in (yh + 0.10, iy - 0.06):
        clamp.cyl((ix, yy, iz), (ix, yy + 0.025, iz), 0.064, n=20)
    m.add(part, clamp, BOLT, "baked", tag="grader.hood")


# ------------------------------------------------------------------------------------ fenders
@handler("grader.fenders")
def fenders(m, sp):
    part = sp["part"]
    y = sp["y"]
    x_in, x_out = 0.94, sp["x"][1] + 0.05
    line = fillet([(-1.40, y - 0.20), (-1.02, y), (1.02, y), (1.40, y - 0.20)], 0.30, 5)
    shell, lip, mat, br = Geo(), Geo(), Geo(), Geo()
    for s in (-1, 1):
        a, b = sorted((s * x_in, s * x_out))
        strip(shell, line, 0.0, 0.012, a, b)
        c, d = sorted((s * x_out, s * (x_out + 0.014)))
        strip(lip, line, -0.004, 0.11, c, d)
        a2, b2 = sorted((s * (x_in + 0.04), s * (x_out - 0.04)))
        bx(mat, (a2, y, -0.95), (b2, y + 0.004, 0.95))
        tread(mat, a2 + 0.01, b2 - 0.01, -0.93, 0.93, y + 0.004, 0.06)
        for zz in (-1.10, 0.0, 1.10):
            xi = 0.62 if zz < 0.45 else 0.72
            br.prism(
                [(s * xi, y - 0.30), (s * xi, y - 0.012), (s * (x_in + 0.05), y - 0.012)],
                "z",
                zz - 0.012,
                zz + 0.012,
            )
    m.add(part, shell.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.fenders")
    m.add(part, lip.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.fenders")
    m.add(part, mat, MAT, "baked", tag="grader.fenders")
    m.add(part, br.bevel(0.003, 1, 40), WHITE, "paint", tag="grader.fenders")


# ------------------------------------------------------------------------------------ tandem
@handler("grader.tandem")
def tandem(m, sp):
    part, s = sp["part"], sp["side"]
    _, ay, _ = sp["pivot"]
    T = sp["tandem"]
    xi, xo = s * sp["x"][0], s * sp["x"][1]
    lo_, hi_ = sorted((xi, xo))
    R = 0.25
    out = arc(T, ay, R, -90, 90, 12) + arc(-T, ay, R, 90, 270, 12)
    case = Geo().prism(out, "x", lo_, hi_)
    # A raised rib round the outer face.
    case.bevel(0.02, 2, 30)
    m.add(part, case, WHITE, "paint", tag="grader.tandem", wear=0.1)
    det = Geo()
    a, b = sorted((xo, xo + s * 0.012))
    for zc in (-0.38, 0.38):
        bx(det, (a, ay - 0.14, zc - 0.16), (b, ay + 0.14, zc + 0.16))
    # The spindle housings' flanges at each axle, and the pivot ring inboard.
    for zc in (-T, T):
        det.cyl((xo, ay, zc), (xo + s * 0.018, ay, zc), 0.20, n=32)
        det.cyl((xo, ay, zc), (xo + s * 0.04, ay, zc), 0.15, n=28)
    det.cyl((xi, ay, 0.0), (xi - s * 0.02, ay, 0.0), 0.31, n=40)
    det.cyl((xi, ay, 0.0), (xi - s * 0.05, ay, 0.0), 0.22, n=32)
    m.add(part, det.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.tandem", wear=0.1)
    bl = Geo()
    for zc in (-0.38, 0.38):
        for dz in (-0.13, 0.0, 0.13):
            for dy in (-0.115, 0.115):
                p = V((b if s > 0 else a, ay + dy, zc + dz))
                bl.cyl(p, p + V((s * 0.009, 0, 0)), 0.011, n=6)
        for dy in (-0.06, 0.06):
            p = V((b if s > 0 else a, ay + dy, zc + s * 0.0 + (0.145 if zc > 0 else -0.145)))
            bl.cyl(p, p + V((s * 0.009, 0, 0)), 0.011, n=6)
    for zc in (-T, T):
        bolts(bl, (xo + s * 0.018, ay, zc), (s, 0, 0), 0.177, 10, r=0.012, h=0.009)
    bolts(bl, (xi - s * 0.02, ay, 0.0), (-s, 0, 0), 0.27, 16, r=0.013, h=0.01)
    # Drain and level plugs.
    for zc, yc in ((-0.10, ay - 0.20), (0.10, ay - 0.20), (0.0, ay + 0.17)):
        p = V((xo, yc, zc))
        bl.cyl(p, p + V((s * 0.015, 0, 0)), 0.016, n=6)
    m.add(part, bl, BOLT, "baked", tag="grader.tandem")


# ------------------------------------------------------------------------------------ front frame
FF_TOP = [(2.20, 1.27), (2.42, 1.30), (3.05, 1.64), (5.30, 1.66), (5.95, 1.32), (6.72, 1.22)]
FF_BOT = [(2.20, 0.82), (2.42, 0.84), (3.20, 1.22), (5.20, 1.24), (5.80, 1.02), (6.72, 0.98)]


def _ff_lines():
    return fillet(FF_TOP, 0.45, 8), fillet(FF_BOT, 0.45, 8)


@handler("grader.front_frame")
def front_frame(m, sp):
    part = sp["part"]
    hw = sp["hw"] - 0.01
    top, bot = _ff_lines()
    az = sp["artic"][2]
    zs = [2.10 + i * 0.075 for i in range(int((6.72 - 2.10) / 0.075) + 1)]
    if zs[-1] < 6.72:
        zs.append(6.72)

    def yt(z):
        return interp(top, z)

    def yb(z):
        return interp(bot, z)

    # The box section: two webs, and a top and a bottom plate standing out past them.
    web = Geo().loft(
        [
            [
                V((-hw, yb(z) + 0.02, z)),
                V((hw, yb(z) + 0.02, z)),
                V((hw, yt(z) - 0.02, z)),
                V((-hw, yt(z) - 0.02, z)),
            ]
            for z in zs
        ]
    )
    fl = Geo()
    for f0, f1 in ((lambda z: yt(z) - 0.026, yt), (yb, lambda z: yb(z) + 0.026)):
        fl.loft(
            [
                [
                    V((-hw - 0.014, f0(z), z)),
                    V((hw + 0.014, f0(z), z)),
                    V((hw + 0.014, f1(z), z)),
                    V((-hw - 0.014, f1(z), z)),
                ]
                for z in zs
            ]
        )
    # The hinge's boss at the articulation, and the nose block over the front axle.
    boss = Geo().cyl((0, 0.80, az), (0, 1.285, az), 0.13, n=32)
    bx(boss, (-hw, 0.96, 6.55), (hw, 1.20, 6.88))
    m.add(part, web.bevel(0.012, 2, 30), WHITE, "paint", tag="grader.front_frame")
    m.add(part, fl.bevel(0.006, 1, 30), WHITE, "paint", tag="grader.front_frame")
    m.add(part, boss.bevel(0.01, 2, 30), WHITE, "paint", tag="grader.front_frame")
    # Doubler plates on the arch's webs at the saddle, and weld beads along the plates.
    dbl, weld = Geo(), Geo()
    dz = [3.55 + i * 0.1 for i in range(13)]
    for s in (-1, 1):
        a, b = sorted((s * hw, s * (hw + 0.012)))
        pts = [(z, yt(z) - 0.06) for z in dz] + [(z, yb(z) + 0.06) for z in reversed(dz)]
        dbl.prism(pts, "x", a, b)
        for f in (lambda z: yt(z) - 0.026, lambda z: yb(z) + 0.026):
            weld.sweep([V((s * (hw + 0.002), f(z), z)) for z in zs[2:-2:2]], 0.006, n=5)
    m.add(part, dbl.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.front_frame")
    m.add(part, weld, WHITE, "paint", tag="grader.front_frame")

    # The saddle: a collar round the arch, a link bar across with its holes and lock pin, and
    # yokes for the lift cylinders' heads; an arm out to the side shift cylinder's head.
    sad, hole, pin = Geo(), Geo(), Geo()
    lb = sp["lift_base"]
    zc = lb[0][2]
    bx(sad, (-0.25, yb(zc) - 0.03, zc - 0.15), (0.25, yt(zc) + 0.07, zc + 0.15))
    ylb = yt(zc) + 0.07
    bx(sad, (-0.44, ylb, zc - 0.11), (0.44, ylb + 0.12, zc + 0.11))
    for i in range(5):
        xx = -0.20 + i * 0.10
        hole.cyl((xx, ylb + 0.12, zc), (xx, ylb + 0.123, zc), 0.022, n=12)
    pin.cyl((0.10, ylb + 0.12, zc), (0.10, ylb + 0.17, zc), 0.016, n=10)
    pin.cyl((0.10, ylb + 0.17, zc), (0.10, ylb + 0.18, zc), 0.028, n=10)
    pin.sweep(
        [
            V((0.10, ylb + 0.175, zc)),
            V((0.10, ylb + 0.175, zc + 0.06)),
            V((0.10, ylb + 0.13, zc + 0.06)),
        ],
        0.005,
        n=6,
        fillet=0.015,
    )
    for x, y, z in lb:
        s = 1 if x > 0 else -1
        a, b = sorted((s * 0.405, s * 0.435))
        tab_x(sad, a, b, z, y, 0.10, ylb, "down")
        c, d = sorted((s * 0.565, s * 0.59))
        tab_x(sad, c, d, z, y, 0.10, y - 0.02, "down")
        e0, e1 = sorted((s * 0.405, s * 0.59))
        bx(sad, (e0, y + 0.085, z - 0.09), (e1, y + 0.115, z + 0.09))
        pin_x(pin, z, y, s * 0.39, s * 0.61, 0.028)
    x, y, z = sp["shift_base"]
    s = 1 if x > 0 else -1
    a, b = sorted((x + s * 0.06, x + s * 0.085))
    tab_x(sad, a, b, z, y, 0.07, zc + 0.10, "back")
    bx(sad, (x + s * 0.085, y + 0.04, zc + 0.08), (s * 0.25, y + 0.10, zc + 0.17))
    pin_x(pin, z, y, x - s * 0.06, x + s * 0.10, 0.022)
    m.add(part, sad.bevel(0.006, 1, 40), WHITE, "paint", tag="grader.saddle")
    m.add(part, hole, GRILLE, "baked", tag="grader.saddle", ao=0.0)
    m.add(part, pin.bevel(0.002, 1, 40), "#9a9ea3", "baked", tag="grader.saddle")

    # The articulation cylinders' clevises on the webs.
    cl = Geo()
    for x, y, z in sp["artic_end"]:
        s = 1 if x > 0 else -1
        a, b = sorted((x + s * 0.05, x + s * 0.075))
        tab_x(cl, a, b, z, y, 0.07, y + 0.14, "up")
        a2, b2 = sorted((s * hw, x + s * 0.075))
        bx(cl, (a2, y + 0.10, z - 0.07), (b2, y + 0.15, z + 0.07))
        pin_x(cl, z, y, s * hw, x + s * 0.09, 0.02)
    m.add(part, cl.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.frame_fit")

    # The drawbar's ball socket under the nose.
    b0 = sp["ball"]
    sock = Geo().lathe(
        [(0.15, 0.0), (0.15, 0.03), (0.13, 0.07), (0.09, 0.095), (0.03, 0.10)],
        V((b0[0], yb(b0[2]) + 0.01, b0[2])),
        (0, -1, 0),
        n=28,
    )
    bolts(sock, (b0[0], yb(b0[2]) - 0.02, b0[2]), (0, -1, 0), 0.135, 8, r=0.012, h=0.01)
    m.add(part, sock.bevel(0.004, 1, 40), WHITE, "dark", tag="grader.frame_fit")

    # The front axle's pivot ear and its pin cap.
    fz = sp["front_z"]
    ear = Geo()
    ear.prism(
        [*arc(0.0, 0.9, 0.11, 180, 360, 10), (0.11, 1.0), (-0.11, 1.0)], "z", fz + 0.105, fz + 0.14
    )
    ear.cyl((0, 0.90, fz + 0.14), (0, 0.90, fz + 0.165), 0.05, n=16)
    m.add(part, ear.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.frame_fit")

    # The push block: a heavy plate with chamfered faces, gussets back to the nose, a tow clevis
    # in a pocket, and lifting eyes on top.
    pu = sp["push"]
    pz0, pz1 = pu["z"]
    py0, py1 = pu["y"]
    pb = Geo().prism(
        [
            (pz0 - 0.03, py0),
            (pz1 - 0.02, py0),
            (pz1, py0 + 0.06),
            (pz1, py1 - 0.08),
            (pz1 - 0.04, py1),
            (pz0 - 0.03, py1),
        ],
        "x",
        -pu["hw"],
        pu["hw"],
    )
    for xx in (-0.55, -0.20, 0.20, 0.55):
        pb.prism([(6.70, 1.12), (pz0 - 0.03, 1.12), (pz0 - 0.03, 0.66)], "x", xx - 0.02, xx + 0.02)
    for s in (-1, 1):
        tab_x(
            pb,
            s * 0.75 - 0.015,
            s * 0.75 + 0.015,
            (pz0 + pz1) / 2 - 0.02,
            py1 + 0.03,
            0.045,
            py1 - 0.01,
            "down",
        )
    m.add(part, pb.bevel(0.012, 2, 30), WHITE, "paint", tag="grader.push", wear=0.15)
    rib = Geo()
    for yy in (py0 + 0.14, py1 - 0.17):
        for x0, x1 in ((-pu["hw"] + 0.08, -0.16), (0.16, pu["hw"] - 0.08)):
            bx(rib, (x0, yy - 0.02, pz1 - 0.01), (x1, yy + 0.02, pz1 + 0.008))
    m.add(part, rib.bevel(0.006, 2, 30), WHITE, "paint", tag="grader.push", wear=0.2)
    pf = Geo()
    bx(pf, (-0.12, 0.70, pz1 - 0.004), (0.12, 0.92, pz1 + 0.001))
    m.add(part, pf, GRILLE, "baked", tag="grader.push", ao=0.0)
    tow = Geo()
    tz_ = pz1 - 0.045
    for yy in (0.72, 0.86):
        tow.prism(
            [*arc(0.0, tz_, 0.055, 0, 180, 8), (-0.055, pz1 - 0.1), (0.055, pz1 - 0.1)],
            "y",
            yy,
            yy + 0.03,
        )
    tow.cyl((0, 0.70, tz_), (0, 0.92, tz_), 0.022, n=12)
    tow.cyl((0, 0.92, tz_), (0, 0.935, tz_), 0.034, n=12)
    for s in (-1, 1):
        for xx in (0.30, 0.62):
            for yy in (py1 - 0.06, (py0 + py1) / 2 - 0.04, py0 + 0.06):
                tow.cyl((s * xx, yy, pz1), (s * xx, yy, pz1 + 0.008), 0.022, n=6)
    m.add(part, tow.bevel(0.003, 1, 40), "#5d6166", "baked", tag="grader.push", wear=0.4)

    # The lamp bar: two posts off the nose and a cross tube the lamps sit on.
    lb_ = sp["lamp_bar"]
    lbar = Geo()
    for s in (-1, 1):
        y0 = yt(6.62)
        a, b = V((s * 0.15, y0, 6.62)), V((s * 0.15, lb_["y"], lb_["z"]))
        lbar.cyl(a, b + V((0, 0.03, 0)), 0.024, n=12)
        lbar.cyl(a.lerp(b, 0.35), V((s * 0.15, y0, 6.80)), 0.016, n=10)
        bx(lbar, (s * 0.15 - 0.05, y0 - 0.005, 6.56), (s * 0.15 + 0.05, y0 + 0.012, 6.68))
    lbar.cyl(
        (-lb_["hw"] - 0.03, lb_["y"], lb_["z"]), (lb_["hw"] + 0.03, lb_["y"], lb_["z"]), 0.025, n=12
    )
    m.add(part, lbar.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.lamp_bar")

    # The front fenders over the steered wheels, on tube struts off the frame.
    tr, ty, ay = sp["tread"], sp["tyre"], sp["axle_y"]
    fen, struts = Geo(), Geo()
    line = [
        (fz + (ty + 0.10) * math.cos(math.radians(a)), ay + (ty + 0.10) * math.sin(math.radians(a)))
        for a in range(130, 49, -8)
    ]
    for s in (-1, 1):
        a, b = sorted((s * 0.86, s * (tr / 2 + 0.26)))
        strip(fen, line, 0.0, 0.012, a, b)
        c, d = sorted((s * (tr / 2 + 0.26), s * (tr / 2 + 0.274)))
        strip(fen, line, -0.004, 0.07, c, d)
        y0 = yt(fz)
        struts.sweep(
            [
                V((s * hw, y0 - 0.06, fz)),
                V((s * 0.42, ay + ty + 0.07, fz)),
                V((s * 1.00, ay + ty + 0.07, fz)),
            ],
            0.028,
            n=10,
            fillet=0.10,
        )
        bx(struts, (s * hw, y0 - 0.12, fz - 0.07), (s * (hw + 0.015), y0 - 0.0, fz + 0.07))
    m.add(part, fen.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.front_fenders")
    m.add(part, struts.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.front_fenders")

    # Hydraulic lines: steel tubes along each web from the cab to the saddle and on to the
    # nose, clamped every half metre, and hose loops up to the cylinders' heads.
    lines, clamps, hoses = Geo(), Geo(), Geo()
    for s in (-1, 1):
        xo = s * (hw + 0.026)
        for k in range(3):
            off = 0.09 + k * 0.032
            path = [V((xo, yt(z) - off, z)) for z in zs if 2.45 <= z <= 5.70]
            lines.sweep(path, 0.010, n=6)
        for z in (2.6, 3.1, 3.6, 4.5, 5.0, 5.5):
            bx(
                clamps,
                (xo - s * 0.014, yt(z) - 0.20, z - 0.02),
                (xo + s * 0.016, yt(z) - 0.065, z + 0.02),
            )
        # Up from the lines at the saddle to the lift cylinder's head.
        x, y, z = next(p for p in lb if (p[0] > 0) == (s > 0))
        for k, dzz in enumerate((-0.12, -0.08)):
            p0 = V((xo, yt(z + dzz) - 0.09 - k * 0.032, z + dzz))
            hoses.sweep(
                [
                    p0,
                    p0 + V((s * 0.12, 0.05, 0)),
                    V((x - s * 0.02, y - 0.17, z + dzz)),
                    V((x, y - 0.10, z - 0.04)),
                ],
                0.014,
                n=8,
                fillet=0.06,
            )
        # Down at the nose to the drawbar's lines by the ball.
        for k in range(2):
            p0 = V((xo, yt(5.70) - 0.09 - k * 0.032, 5.70))
            hoses.sweep(
                [
                    p0,
                    V((s * 0.20, yb(5.62) - 0.02, 5.62)),
                    V((s * (0.10 + 0.03 * k), b0[1] + 0.02, 5.66)),
                ],
                0.014,
                n=8,
                fillet=0.05,
            )
    m.add(part, lines, LINE, "baked", tag="grader.lines")
    m.add(part, clamps.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.lines")
    m.add(part, hoses, WHITE, "dark", tag="grader.lines")


# ------------------------------------------------------------------------------------ front axle
@handler("grader.front_axle")
def front_axle(m, sp):
    part = sp["part"]
    ay, fz = sp["axle_y"], sp["front_z"]
    kx = 0.82
    beam = Geo().prism(
        [
            (-0.78, ay + 0.01),
            (0.78, ay + 0.01),
            (0.78, ay + 0.15),
            (0.38, ay + 0.19),
            (-0.38, ay + 0.19),
            (-0.78, ay + 0.15),
        ],
        "z",
        fz - 0.08,
        fz + 0.08,
    )
    beam.cyl((0, ay + 0.20, fz - 0.06), (0, ay + 0.20, fz + 0.10), 0.075, n=24)
    for s in (-1, 1):
        for y0, y1 in ((ay - 0.14, ay - 0.09), (ay + 0.15, ay + 0.20)):
            a, b = sorted((s * 0.74, s * 0.885))
            bx(beam, (a, y0, fz - 0.07), (b, y1, fz + 0.07))
        a, b = sorted((s * 0.74, s * 0.78))
        bx(beam, (a, ay - 0.14, fz - 0.07), (b, ay + 0.20, fz + 0.07))
        # Steering cylinder's anchor on the beam.
        bx(beam, (s * 0.30 - 0.03, ay + 0.02, fz - 0.14), (s * 0.30 + 0.03, ay + 0.12, fz - 0.08))
    m.add(part, beam.bevel(0.01, 2, 30), WHITE, "paint", tag="grader.front_axle", wear=0.1)
    kn = Geo()
    for s in (-1, 1):
        kn.cyl((s * kx, ay - 0.09, fz), (s * kx, ay + 0.15, fz), 0.055, n=16)
        kn.cyl((s * kx, ay, fz), (s * 0.885, ay, fz), 0.075, n=20)
        for y, d in ((ay + 0.20, 1), (ay - 0.14, -1)):
            kn.cyl((s * kx, y, fz), (s * kx, y + d * 0.018, fz), 0.05, n=16)
        # The steering arm back to the tie rod, and the steering cylinder.
        kn.prism(
            [
                (fz + 0.02, ay - 0.07),
                (fz - 0.25, ay - 0.10),
                (fz - 0.25, ay - 0.04),
                (fz + 0.02, ay - 0.01),
            ],
            "x",
            s * kx - 0.03,
            s * kx + 0.03,
        )
    m.add(part, kn.bevel(0.004, 1, 40), WHITE, "dark", tag="grader.front_axle")
    tie = Geo()
    tie.cyl((-kx, ay - 0.07, fz - 0.23), (kx, ay - 0.07, fz - 0.23), 0.024, n=12)
    for s in (-1, 1):
        tie.cyl((s * kx, ay - 0.10, fz - 0.23), (s * kx, ay - 0.04, fz - 0.23), 0.038, n=12)
        tie.cyl(
            (s * (kx - 0.06), ay - 0.07, fz - 0.23),
            (s * (kx - 0.20), ay - 0.07, fz - 0.23),
            0.03,
            n=6,
        )
    m.add(part, tie.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.front_axle")
    st, rod = Geo(), Geo()
    for s in (-1, 1):
        a = V((s * 0.30, ay + 0.07, fz - 0.11))
        b = V((s * (kx - 0.04), ay - 0.04, fz - 0.20))
        u = (b - a).normalized()
        st.cyl(a, a + u * 0.30, 0.038, n=14)
        st.cyl(a - V((0.0, 0.0, 0.0)), a + u * 0.03, 0.044, n=14)
        rod.cyl(a + u * 0.29, b, 0.018, n=10)
    m.add(part, st.bevel(0.003, 1, 40), WHITE, "paint", tag="grader.front_axle")
    m.add(part, rod, WHITE, "steel", tag="grader.front_axle")
    # The wheel lean bar across the front, its arms back to the kingpins' tops.
    lean = Geo()
    lz = fz + 0.22
    lean.cyl((-0.78, ay + 0.23, lz), (0.78, ay + 0.23, lz), 0.03, n=14)
    for s in (-1, 1):
        lean.sweep(
            [
                V((s * 0.78, ay + 0.23, lz)),
                V((s * kx, ay + 0.23, fz + 0.05)),
                V((s * kx, ay + 0.22, fz)),
            ],
            0.022,
            n=8,
            fillet=0.05,
        )
        lean.cyl((s * 0.78, ay + 0.23, lz), (s * 0.80, ay + 0.23, lz), 0.04, n=12)
    m.add(part, lean.bevel(0.003, 1, 40), WHITE, "paint", tag="grader.front_axle")


# ------------------------------------------------------------------------------------ drawbar
@handler("grader.drawbar")
def drawbar(m, sp):
    part = sp["part"]
    bxp, byp, bzp = sp["ball"]
    cx, cy, cz = sp["circle"]
    yplate = cy + 0.035  # the drawbar's underside, on the circle's wear strip
    db = Geo()
    # The yoke round the ball, the arms back to the front cross member, the side plates over
    # the ring, the rear cross member.
    bx(db, (-0.15, byp - 0.13, bzp - 0.20), (0.15, byp - 0.005, bzp - 0.02))
    for s in (-1, 1):
        a0 = V((s * 0.10, byp - 0.07, bzp - 0.12))
        a1 = V((s * 0.70, yplate + 0.07, cz + 0.88))
        secs = []
        for t in (0.0, 1.0):
            p = a0.lerp(a1, t)
            w, h = 0.075 + 0.015 * t, 0.075 - 0.005 * t
            secs.append(
                [p + V((-w, -h, 0)), p + V((w, -h, 0)), p + V((w, h, 0)), p + V((-w, h, 0))]
            )
        db.loft(secs)
        a, b = sorted((s * 0.62, s * 0.80))
        bx(db, (a, yplate, cz - 0.50), (b, yplate + 0.035, cz + 0.97))
    bx(db, (-0.80, yplate, cz + 0.70), (0.80, yplate + 0.14, cz + 0.97))
    bx(db, (-0.66, yplate, cz - 0.69), (0.66, yplate + 0.06, cz - 0.50))
    m.add(part, db.bevel(0.01, 2, 30), WHITE, "paint", tag="grader.drawbar", wear=0.08)
    # The ball.
    ball = Geo().lathe(
        [(0.01, -0.088)]
        + [
            (0.088 * math.cos(math.radians(a)), 0.088 * math.sin(math.radians(a)))
            for a in range(-75, 90, 15)
        ]
        + [(0.01, 0.088)],
        V((bxp, byp, bzp)),
        (0, 1, 0),
        n=20,
    )
    m.add(part, ball, WHITE, "steel", tag="grader.drawbar")
    # The lift cylinders' clevises on the side plates, and the side shift cylinder's.
    cl, pins = Geo(), Geo()
    for x, y, z in sp["lift_end"]:
        s = 1 if x > 0 else -1
        a, b = sorted((x + s * 0.055, x + s * 0.08))
        tab_x(cl, a, b, z, y, 0.075, yplate + 0.03, "down")
        a2, b2 = sorted((s * 0.78, x + s * 0.08))
        bx(cl, (a2, yplate + 0.03, z - 0.10), (b2, yplate + 0.065, z + 0.10))
        pin_x(pins, z, y, x - s * 0.04, x + s * 0.095, 0.022)
    x, y, z = sp["shift_end"]
    s = 1 if x > 0 else -1
    a, b = sorted((x + s * 0.05, x + s * 0.075))
    tab_x(cl, a, b, z, y, 0.07, yplate + 0.03, "down")
    pin_x(pins, z, y, x - s * 0.03, x + s * 0.09, 0.02)
    m.add(part, cl.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.drawbar")
    m.add(part, pins.bevel(0.002, 1, 40), "#9a9ea3", "baked", tag="grader.drawbar")
    # The circle drive: a worm gearbox on the front cross member, the hydraulic motor on it,
    # the pinion's housing down in front of the ring and the pinion in mesh with the teeth.
    yt = yplate + 0.14
    gb = Geo()
    bx(gb, (-0.17, yt, cz + 0.72), (0.17, yt + 0.13, cz + 0.96))
    gb.cyl((-0.21, yt + 0.065, cz + 0.84), (0.21, yt + 0.065, cz + 0.84), 0.06, n=16)
    bx(gb, (-0.10, cy - 0.07, cz + 0.84), (0.10, yplate, cz + 0.96))
    m.add(part, gb.bevel(0.006, 1, 40), WHITE, "paint", tag="grader.circle_drive")
    mo = Geo()
    mo.cyl((0.0, yt + 0.13, cz + 0.84), (0.0, yt + 0.16, cz + 0.84), 0.09, n=20)
    mo.cyl((0.0, yt + 0.16, cz + 0.84), (0.0, yt + 0.30, cz + 0.84), 0.07, n=20)
    bolts(mo, (0.0, yt + 0.16, cz + 0.84), (0, 1, 0), 0.08, 4, r=0.011, h=0.01, phase=0.4)
    for s in (-1, 1):
        mo.cyl((s * 0.07, yt + 0.24, cz + 0.84), (s * 0.10, yt + 0.24, cz + 0.84), 0.018, n=6)
    m.add(part, mo.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.circle_drive")
    pn = Geo()
    gear_ring(pn, (0.0, 0.0, cz + 0.85), 0.012, 0.045, 0.06, 10, cy - 0.03, cy + 0.03)
    m.add(part, pn, "#7d7a75", "baked", tag="grader.circle_drive", wear=0.5)
    # The wear shoes that hold the ring from inside, two each side.
    sh = Geo()
    for ang in (20, 160, 200, 340):
        a = math.radians(ang)
        u, w = V((math.cos(a), 0, math.sin(a))), V((-math.sin(a), 0, math.cos(a)))
        c = V((cx, 0, cz))
        R = Matrix((u, V((0, 1, 0)), w)).transposed()
        sh.box(
            c + u * 0.595 + V((0, (cy - 0.045 + yplate + 0.03) / 2, 0)),
            (0.03, (yplate + 0.03 - cy + 0.045) / 2, 0.08),
            R,
        )
        sh.box(c + u * 0.66 + V((0, cy - 0.04, 0)), (0.09, 0.01, 0.08), R)
        sh.box(c + u * 0.70 + V((0, yplate + 0.04, 0)), (0.12, 0.01, 0.08), R)
        bolts(
            sh,
            c + u * 0.70 + V((0, yplate + 0.05, 0)),
            (0, 1, 0),
            0.04,
            4,
            r=0.01,
            h=0.008,
            phase=0.78,
        )
    m.add(part, sh.bevel(0.003, 1, 40), WHITE, "dark", tag="grader.drawbar")
    # Hoses from the circle drive motor forward along the right arm to the ball.
    hs = Geo()
    for k, s in enumerate((-1, 1)):
        a1 = V((-0.70, yplate + 0.07, cz + 0.88))
        a0 = V((-0.10, byp - 0.07, bzp - 0.12))
        p = [
            V((s * 0.10, yt + 0.24, cz + 0.84)),
            V((-0.15 - 0.03 * k, yt + 0.20, cz + 0.92)),
            a1.lerp(a0, 0.15) + V((0.02 + 0.03 * k, 0.10, 0)),
            a1.lerp(a0, 0.85) + V((0.02 + 0.03 * k, 0.10, 0)),
            V((-0.10 - 0.03 * k, byp + 0.02, bzp - 0.29)),
        ]
        hose(hs, p, 0.014)
    m.add(part, hs, WHITE, "dark", tag="grader.drawbar")


# ------------------------------------------------------------------------------------ circle
def _rails(sp):
    """The moldboard's two slide rails: (y, z) of the upper round rail's axis and the lower
    flat rail's middle, in the item's frame at rest."""
    at = sp["mb_at"]
    return (at[1] + 0.12, 3.18), (at[1] - 0.14, 3.19)


@handler("grader.circle")
def circle(m, sp):
    part = sp["part"]
    c = sp["circle"]
    _cx, cy, cz = c
    ring = Geo()
    annulus(ring, c, 0.64, 0.765, cy - 0.025, cy + 0.025, n=72)
    m.add(part, ring.bevel(0.004, 1, 40), WHITE, "paint", tag="grader.circle", wear=0.1)
    teeth = gear_ring(Geo(), c, 0.755, 0.77, 0.80, 72, cy - 0.022, cy + 0.022)
    m.add(part, teeth, TOOTH, "baked", tag="grader.circle", wear=0.5)
    ws = Geo()
    annulus(ws, c, 0.66, 0.76, cy + 0.025, cy + 0.034, n=72)
    m.add(part, ws, WHITE, "dark", tag="grader.circle")
    (ty, tz), (by, _bz) = _rails(sp)
    arms, guides = Geo(), Geo()
    for s in (-1, 1):
        # An arm down from the ring's underside to the guides, tapering as it goes.
        top = [
            V((s * 0.64, cy - 0.025, cz - 0.20)),
            V((s * 0.79, cy - 0.025, cz - 0.20)),
            V((s * 0.79, cy - 0.025, cz + 0.18)),
            V((s * 0.64, cy - 0.025, cz + 0.18)),
        ]
        mid = [
            V((s * 0.80, ty + 0.10, tz - 0.21)),
            V((s * 0.97, ty + 0.10, tz - 0.21)),
            V((s * 0.97, ty + 0.10, tz - 0.06)),
            V((s * 0.80, ty + 0.10, tz - 0.06)),
        ]
        bot = [
            V((s * 0.86, ty + 0.04, tz - 0.17)),
            V((s * 1.02, ty + 0.04, tz - 0.17)),
            V((s * 1.02, ty + 0.04, tz - 0.08)),
            V((s * 0.86, ty + 0.04, tz - 0.08)),
        ]
        arms.loft([top, mid, bot])
        # The guides: a plate behind the rails with lips over and under each.
        a, b = sorted((s * 0.85, s * 1.05))
        bx(guides, (a, by - 0.07, tz - 0.17), (b, ty + 0.08, tz - 0.08))
        for y0, y1 in (
            (ty + 0.045, ty + 0.075),
            (ty - 0.075, ty - 0.045),
            (by + 0.035, by + 0.06),
            (by - 0.06, by - 0.035),
        ):
            bx(guides, (a, y0, tz - 0.10), (b, y1, tz + 0.025))
    # The tilt frame's cross member between the arms, under the ring.
    bx(arms, (-0.92, ty + 0.06, tz - 0.20), (0.92, ty + 0.16, tz - 0.08))
    m.add(part, arms.bevel(0.01, 2, 30), WHITE, "paint", tag="grader.circle", wear=0.08)
    m.add(part, guides.bevel(0.004, 1, 40), WHITE, "dark", tag="grader.circle", wear=0.2)
    gb = Geo()
    for s in (-1, 1):
        a = s * 1.05
        for yy in (ty + 0.06, ty - 0.06, by + 0.047, by - 0.047):
            bolt_row(gb, (a, yy, tz - 0.07), (a, yy, tz + 0.0), 2, (s, 0, 0), r=0.01, h=0.008)
    m.add(part, gb, BOLT, "baked", tag="grader.circle")
    # The side shift cylinder's lug off the cross member.
    x, y, z = sp["sideshift_base"]
    s = 1 if x > 0 else -1
    lug = Geo()
    a, b = sorted((x + s * 0.05, x + s * 0.09))
    tab_x(lug, a, b, z, y, 0.05, ty + 0.10, "up")
    pin_x(lug, z, y, x - s * 0.03, x + s * 0.10, 0.018)
    m.add(part, lug.bevel(0.003, 1, 40), WHITE, "paint", tag="grader.circle")


# ------------------------------------------------------------------------------------ moldboard
@handler("grader.moldboard")
def moldboard(m, sp):
    part = sp["part"]
    W = sp["mb_w"] / 2
    prof = [(z, y) for y, z in sp["mb_profile"]]
    face = spline(prof, 5)  # (z, y), rising

    def sub(y0, y1):
        """The face line between two heights."""
        pts = [p for p in face if y0 < p[1] < y1]
        return [
            (interp([(p[1], p[0]) for p in face], y0), y0),
            *pts,
            (interp([(p[1], p[0]) for p in face], y1), y1),
        ]

    def zf(y):
        return interp([(p[1], p[0]) for p in face], y)

    sheet = Geo()
    strip(sheet, sub(0.11, face[-1][1]), 0.0, -0.025, -W + 0.015, W - 0.015)
    # The rolled bead along the top, and the end plates.
    ytop = face[-1][1]
    sheet.cyl(
        (-W + 0.015, ytop - 0.005, zf(ytop) - 0.012),
        (W - 0.015, ytop - 0.005, zf(ytop) - 0.012),
        0.02,
        n=12,
    )
    for s in (-1, 1):
        a, b = sorted((s * (W - 0.015), s * W))
        strip(sheet, sub(0.05, ytop), 0.004, -0.11, a, b)
    m.add(part, sheet.bevel(0.006, 2, 30), WHITE, "paint", tag="grader.moldboard", wear=0.12)
    # The back: the upper round rail and the lower flat rail on their webs, ribs between them.
    (ty, tz), (by, bz) = _rails(sp)
    back = Geo()
    back.cyl((-W + 0.12, ty, tz), (W - 0.12, ty, tz), 0.032, n=16)
    bx(back, (-W + 0.12, ty - 0.015, tz), (W - 0.12, ty + 0.015, zf(ty) - 0.02))
    bx(back, (-W + 0.12, by - 0.03, bz - 0.02), (W - 0.12, by + 0.03, bz + 0.02))
    bx(back, (-W + 0.12, by - 0.012, bz), (W - 0.12, by + 0.012, zf(by) - 0.02))
    for xx in (-1.45, -0.80, -0.15, 0.55, 1.20):
        yy0, yy1 = by + 0.065, ty - 0.08
        back.prism(
            [(tz - 0.01, yy0), (zf(yy0) - 0.02, yy0), (zf(yy1) - 0.02, yy1), (tz - 0.01, yy1)],
            "x",
            xx - 0.01,
            xx + 0.01,
        )
        yy0, yy1 = ty + 0.08, ytop - 0.04
        back.prism(
            [(tz - 0.01, yy0), (zf(yy0) - 0.02, yy0), (zf(yy1) - 0.02, yy1), (tz + 0.04, yy1)],
            "x",
            xx - 0.01,
            xx + 0.01,
        )
    # End stops on the upper rail.
    for s in (-1, 1):
        a, b = sorted((s * (W - 0.14), s * (W - 0.10)))
        bx(back, (a, ty - 0.05, tz - 0.05), (b, ty + 0.05, zf(ty) - 0.02))
    m.add(part, back.bevel(0.005, 1, 40), WHITE, "paint", tag="grader.moldboard", wear=0.1)
    # The side shift cylinder's lug on the upper rail's web.
    x, y, z = sp["sideshift_end"]
    s = 1 if x > 0 else -1
    lug = Geo()
    a, b = sorted((x + s * 0.045, x + s * 0.085))
    lug.prism([*arc(z, y, 0.05, 90, 270, 8), (tz, y - 0.05), (tz, y + 0.05)], "x", a, b)
    pin_x(lug, z, y, x - s * 0.03, x + s * 0.10, 0.016)
    m.add(part, lug.bevel(0.003, 1, 40), WHITE, "paint", tag="grader.moldboard")
    # The cutting edge in three bolted segments, and an end bit at each end.
    edge, bit, bolt = Geo(), Geo(), Geo()
    el = sub(0.0, 0.17)
    for x0, x1 in ((-1.525, -0.51), (-0.50, 0.50), (0.51, 1.525)):
        strip(edge, el, 0.016, -0.026, x0, x1)
        for i in range(7):
            xx = x0 + (i + 0.5) * (x1 - x0) / 7
            yy = 0.10
            nz, ny = normals([(zf(yy - 0.01), yy - 0.01), (zf(yy + 0.01), yy + 0.01)])[0]
            p = V((xx, yy + ny * 0.016, zf(yy) + nz * 0.016))
            bolt.cyl(p, p + V((0, ny, nz)) * 0.004, 0.015, n=6)
    for s in (-1, 1):
        a, b = sorted((s * 1.535, s * W))
        strip(bit, sub(0.0, 0.23), 0.024, -0.026, a, b)
        for xx in (s * 1.61, s * 1.75):
            yy = 0.12
            nz, ny = normals([(zf(yy - 0.01), yy - 0.01), (zf(yy + 0.01), yy + 0.01)])[0]
            p = V((xx, yy + ny * 0.024, zf(yy) + nz * 0.024))
            bolt.cyl(p, p + V((0, ny, nz)) * 0.004, 0.017, n=6)
    m.add(part, edge.bevel(0.004, 1, 40), EDGE_STEEL, "baked", tag="grader.edge", wear=0.9)
    m.add(part, bit.bevel(0.006, 2, 30), EDGE_STEEL, "baked", tag="grader.edge", wear=0.9)
    m.add(part, bolt, "#2c2d2f", "baked", tag="grader.edge")
