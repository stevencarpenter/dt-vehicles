"""The crawler dozers' own parts: the hull's sheet metal and fittings, the push frame, the blade
and the ripper. Each handler replaces the blockout crawler_dozer.py tags with its spec's kind.
"""

import itertools
import math

from core import Geo
from kit import WHITE, V, bolt_row, bolts, handler
from mathutils import Matrix

EDGE_STEEL = "#6c6a67"  # a cutting edge: through-hardened steel, polished where the soil rubs
STACK = "#3a3431"  # an exhaust stack, burnt
MAT = "#26272a"  # the anti-slip coat on a deck


def rrect(cx, cy, hx, hy, r, n=4, top_only=False):
    """A rectangle's outline with rounded corners, anticlockwise from the bottom left; with
    top_only the bottom corners stay square."""
    out = []
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        if top_only and sy < 0:
            out.append((cx + sx * hx, cy + sy * hy))
            continue
        a0 = math.pi + i * math.pi / 2
        for k in range(n + 1):
            a = a0 + k / n * math.pi / 2
            out.append((cx + sx * (hx - r) + r * math.cos(a), cy + sy * (hy - r) + r * math.sin(a)))
    return out


def rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)


def lug_pair(geo, at, gap, r, toward, reach, t=0.028):
    """Two cheek plates either side (along x) of a pin at 'at', each a round lug with a web
    reaching 'reach' along 'toward' to what carries it, and the pin through them."""
    at, d = V(at), V(toward).normalized()
    up = V((1, 0, 0)).cross(d).normalized()
    for s in (-1, 1):
        x = V((s * (gap / 2 + t / 2), 0, 0))
        geo.cyl(at + x - V((t / 2, 0, 0)), at + x + V((t / 2, 0, 0)), r, n=16)
        geo.box(
            at + x + d * reach / 2,
            (t / 2, r, reach / 2),
            Matrix((V((1, 0, 0)), up, d)).transposed(),
        )
    w = gap / 2 + t
    geo.cyl(at - V((w + 0.012, 0, 0)), at + V((w + 0.012, 0, 0)), r * 0.42, n=10)
    return geo


def cylinders(m, prefix=""):
    """The machine's cylinder specs whose name begins with a prefix."""
    return [s for s in m.specs if s["kind"] == "cylinder" and s["prefix"].startswith(prefix)]


def profile_curve(points, cuts=4):
    """A smooth curve through a profile's points (Catmull-Rom), cuts pieces to a span."""
    p = [V((a, b, 0.0)) for a, b in points]
    p = [2 * p[0] - p[1], *p, 2 * p[-1] - p[-2]]
    out = []
    for i in range(1, len(p) - 2):
        for k in range(cuts):
            t = k / cuts
            a, b, c, d = p[i - 1], p[i], p[i + 1], p[i + 2]
            q = 0.5 * (
                (2 * b)
                + (-a + c) * t
                + (2 * a - 5 * b + 4 * c - d) * t * t
                + (-a + 3 * b - 3 * c + d) * t**3
            )
            out.append((q.x, q.y))
    out.append(points[-1])
    return out


# ------------------------------------------------------------------------------------ the hull
@handler("dozer.hull")
def hull(m, sp):
    part = sp["part"]
    zf, zr, hw, fhw = sp["zf"], sp["zr"], sp["hw"], sp["frame_hw"]
    by, hy0, hy1 = sp["belly_y"], sp["hy0"], sp["hy1"]
    cz1, fy, ff = sp["cab_z1"], sp["fender_y"], sp["fender_front"]
    k = hw / 0.62  # the size of a fitting against the large dozer's
    tag = "hull"

    def add(geo, colour=WHITE, slot="paint", area="hood", **kw):
        return m.add(part, geo, colour, slot, area if slot == "paint" else None, tag=tag, **kw)

    # The main frame between the tracks, its belly guards, the sump guard and the rear case.
    frame = Geo().box((0, by + 0.25, (zf + zr) / 2), (fhw, 0.25, (zf - zr) / 2 - 0.05))
    frame.prism(
        [
            (zf - 0.02, by + 0.02),
            (zf + 0.10, by + 0.30),
            (zf + 0.10, hy0 + 0.02),
            (zf - 0.02, hy0 + 0.02),
        ],
        "x",
        -fhw,
        fhw,
    )
    frame.box((0, by + 0.45, zr + 0.06), (fhw, 0.35, 0.12))
    add(frame.bevel(0.02, 2), slot="dark")
    guard = Geo()
    n = 3
    gl = (zf - zr - 0.5) / n
    for i in range(n):
        z = zr + 0.3 + (i + 0.5) * gl
        guard.box((0, by - 0.005, z), (fhw - 0.05, 0.018, gl / 2 - 0.015))
        for s in (-1, 1):
            bolt_row(
                guard,
                (s * (fhw - 0.10), by - 0.023, z - gl / 2 + 0.06),
                (s * (fhw - 0.10), by - 0.023, z + gl / 2 - 0.06),
                4,
                (0, -1, 0),
                r=0.016,
            )
    add(guard.bevel(0.006, 1), slot="dark")
    hook = Geo().sweep(
        [
            (-0.07, by + 0.16, zf + 0.09),
            (-0.07, by + 0.16, zf + 0.21),
            (0.07, by + 0.16, zf + 0.21),
            (0.07, by + 0.16, zf + 0.09),
        ],
        0.022 * k,
        n=8,
        fillet=0.05,
    )
    add(hook, slot="dark")
    rear = Geo().lathe(
        [(0.20 * k, 0.0), (0.20 * k, 0.03), (0.15 * k, 0.05), (0.06 * k, 0.05)],
        (0, by + 0.48, zr - 0.06),
        (0, 0, -1),
        n=20,
    )
    bolts(rear, (0, by + 0.48, zr - 0.085), (0, 0, -1), 0.175 * k, 8, r=0.014, h=0.012)
    add(rear, slot="dark")
    # The platform the cab stands on, between the fenders.
    plat = Geo().box(
        (0, (hy0 + fy + 0.04) / 2, (zr + 0.05 + cz1 + 0.05) / 2),
        (hw, (fy + 0.04 - hy0) / 2, (cz1 - zr) / 2),
    )
    add(plat.bevel(0.012, 2), area="rear")
    # The hood: a crowned box from the cab to the radiator guard.
    rr = 0.085 * k
    h0 = cz1 + 0.05
    hood = Geo().prism(
        rrect(0, (hy0 + hy1) / 2, hw, (hy1 - hy0) / 2, rr, 4, top_only=True), "z", h0, zf
    )
    add(hood)
    # Its side doors: raised panels with hinges at the top, a latch, and louvres on the tall one.
    doors, dark, bright = Geo(), Geo(), Geo()
    spans = [(h0 + 0.08, min(ff - 0.06, zf - 0.10), fy + 0.07), (ff + 0.05, zf - 0.07, hy0 + 0.10)]
    for z0, z1, y0 in spans:
        y1 = hy1 - rr - 0.03
        if z1 - z0 < 0.30 or y1 - y0 < 0.20:
            continue
        cuts = max(1, round((z1 - z0) / (1.0 * k)))
        for i in range(cuts):
            a, b = z0 + (z1 - z0) * i / cuts + 0.012, z0 + (z1 - z0) * (i + 1) / cuts - 0.012
            for s in (-1, 1):
                x = s * (hw + 0.005)
                doors.box((x, (y0 + y1) / 2, (a + b) / 2), (0.006, (y1 - y0) / 2, (b - a) / 2))
                for zz in (a + 0.10, b - 0.10):
                    dark.cyl(
                        (x + s * 0.012, y1 - 0.015, zz - 0.045),
                        (x + s * 0.012, y1 - 0.015, zz + 0.045),
                        0.012,
                        n=8,
                    )
                dark.box((x + s * 0.008, y0 + 0.07, (a + b) / 2), (0.004, 0.028, 0.045))
                bright.box((x + s * 0.016, y0 + 0.07, (a + b) / 2), (0.006, 0.008, 0.03))
                if y1 - y0 > 0.55:  # louvres: slats over a dark recess
                    lh, lz = min(0.42, (y1 - y0) * 0.45), (b - a) / 2 - 0.10
                    ly = y1 - 0.09 - lh / 2
                    dark.box((x + s * 0.004, ly, (a + b) / 2), (0.004, lh / 2, lz))
                    rows = int(lh / 0.05)
                    for r_ in range(rows):
                        yy = ly - lh / 2 + (r_ + 0.5) * lh / rows
                        doors.box(
                            (x + s * 0.012, yy, (a + b) / 2),
                            (0.003, 0.021, lz - 0.01),
                            rot("Z", -s * 38),
                        )
    add(doors.bevel(0.003, 1, 40))
    add(dark, slot="dark")
    add(bright, "#b9bdc2", "baked")
    # The radiator guard: a heavy frame at the front with a louvred door in it.
    gh = (hy1 - hy0) / 2 + 0.05
    gc = (hy0 + hy1) / 2
    nose = Geo().prism(rrect(0, gc, hw + 0.045, gh, 0.07 * k, 4), "z", zf - 0.02, zf + 0.11)
    add(nose.bevel(0.012, 2))
    gy0, gy1 = hy0 + 0.10, hy1 - 0.22
    gw = hw - 0.09
    back = Geo().box((0, (gy0 + gy1) / 2, zf + 0.112), (gw, (gy1 - gy0) / 2, 0.004))
    add(back, slot="dark", ao=0.5)
    slats = Geo()
    rows = int((gy1 - gy0) / (0.075 * k))
    for i in range(rows):
        y = gy0 + (i + 0.5) * (gy1 - gy0) / rows
        slats.box((0, y, zf + 0.128), (gw - 0.01, 0.006, 0.024), rot("X", 32))
    for x in (-gw / 3, gw / 3):
        slats.box((x, (gy0 + gy1) / 2, zf + 0.132), (0.012, (gy1 - gy0) / 2, 0.02))
    add(slats.bevel(0.002, 1, 40), slot="dark")
    rim = Geo()
    for y in (gy0 - 0.012, gy1 + 0.012):
        rim.box((0, y, zf + 0.125), (gw + 0.024, 0.012, 0.03))
    for s in (-1, 1):
        rim.box((s * (gw + 0.012), (gy0 + gy1) / 2, zf + 0.125), (0.012, (gy1 - gy0) / 2, 0.03))
    add(rim.bevel(0.005, 1))
    fit = Geo()
    for y in (gy0 + 0.12, (gy0 + gy1) / 2, gy1 - 0.12):
        fit.cyl((gw + 0.03, y - 0.05, zf + 0.158), (gw + 0.03, y + 0.05, zf + 0.158), 0.014, n=8)
    fit.box((-gw - 0.02, (gy0 + gy1) / 2, zf + 0.158), (0.012, 0.07, 0.012))
    add(fit, slot="dark")
    # The lift cylinders' yokes, each on a beam out of the hood's side.
    yoke = Geo()
    for c in cylinders(m, prefix="blade_lift"):
        a = V(c["base_at"])
        s = 1 if a.x > 0 else -1
        ew = c["bore"] * 0.85
        r = c["bore"] * 0.80
        lug_pair(yoke, a, ew + 0.012, r, (0, -0.15, -1), r * 2.1)
        back_at = a + V((0, -0.15, -1)).normalized() * r * 2.3
        x1 = a.x + s * (ew / 2 + 0.05)
        yoke.box(
            ((s * (hw - 0.03) + x1) / 2, back_at.y, back_at.z),
            (abs(x1 - s * (hw - 0.03)) / 2, r * 1.05, r * 0.55),
        )
    add(yoke.bevel(0.008, 2), area="push_frame")
    # The air precleaner and the exhaust stack.
    sr = sp["stack_r"]
    ix, ex, iz = hw * 0.55, -hw * 0.55, zf - 0.75
    pre = Geo().lathe(
        [
            (sr * 1.5, 0.0),
            (sr * 1.5, 0.02),
            (sr * 1.25, 0.03),
            (sr * 1.25, 0.26),
            (sr * 2.0, 0.29),
            (sr * 2.0, 0.40),
            (sr * 1.7, 0.45),
            (sr * 0.5, 0.47),
        ],
        (ix, hy1 - 0.005, iz),
        (0, 1, 0),
        n=20,
        cap="end",
    )
    pre.lathe([(sr * 2.05, 0.33), (sr * 2.05, 0.355)], (ix, hy1 - 0.005, iz), (0, 1, 0), n=20)
    add(pre, slot="dark")
    sh = sp["stack_h"]
    ez = iz + 0.35
    stack = Geo().lathe(
        [(sr * 1.5, 0.0), (sr * 1.5, 0.02), (sr * 1.05, 0.035)],
        (ex, hy1 - 0.005, ez),
        (0, 1, 0),
        n=16,
        cap=False,
    )
    stack.sweep(
        [(ex, hy1, ez), (ex, hy1 + sh - 0.02, ez), (ex, hy1 + sh + sr * 1.3, ez - sr * 1.6)],
        sr,
        n=14,
        fillet=sr * 2.2,
    )
    stack.lathe([(sr * 1.08, 0.0), (sr * 1.08, 0.04)], (ex, hy1 + sh * 0.55, ez), (0, 1, 0), n=14)
    add(stack, STACK, "baked")
    eye = Geo().sweep(
        [
            (0, hy1 - 0.01, zf - 0.33),
            (0, hy1 + 0.06, zf - 0.33),
            (0, hy1 + 0.06, zf - 0.23),
            (0, hy1 - 0.01, zf - 0.23),
        ],
        0.012,
        n=8,
        fillet=0.03,
    )
    add(eye, slot="dark")
    _fenders(sp, add, k)
    _tank(sp, add, k)


def _fenders(sp, add, k):
    hw, chw = sp["hw"], sp["cab_hw"]
    zr, cz1 = sp["zr"], sp["cab_z1"]
    fy, ff, fx0, fx1 = sp["fender_y"], sp["fender_front"], sp["fx0"], sp["fx1"]
    fz0 = zr + 0.05
    deck, mat, lugs = Geo(), Geo(), Geo()
    for s in (-1, 1):
        xm, xh = s * (fx0 + fx1) / 2, (fx1 - fx0) / 2
        deck.box((xm, fy, (fz0 + ff) / 2), (xh, 0.03, (ff - fz0) / 2))
        deck.box((s * (fx1 - 0.012), fy - 0.07, (fz0 + ff) / 2), (0.012, 0.07, (ff - fz0) / 2))
        # The front of the fender turns down over the track.
        a = fx0 - 0.02 if s > 0 else -fx1
        deck.prism(
            [
                (ff - 0.01, fy - 0.03),
                (ff + 0.20, fy - 0.16),
                (ff + 0.20, fy - 0.12),
                (ff - 0.01, fy + 0.03),
            ],
            "x",
            a,
            a + fx1 - fx0 + 0.02,
        )
        # The anti-slip coat and its lugs where a boot lands: beside the cab and ahead of it.
        for x0, x1, z0, z1 in (
            (chw + 0.05, fx1 - 0.05, fz0 + 0.05, ff - 0.04),
            (hw + 0.06, chw + 0.05, cz1 + 0.10, ff - 0.04),
        ):
            if x1 - x0 < 0.10 or z1 - z0 < 0.2:
                continue
            mat.box(
                (s * (x0 + x1) / 2, fy + 0.032, (z0 + z1) / 2),
                ((x1 - x0) / 2, 0.003, (z1 - z0) / 2),
            )
            rows, cols = int((z1 - z0) / 0.11), max(1, int((x1 - x0) / 0.13))
            for i in range(rows):
                for j in range(cols):
                    c = (
                        s * (x0 + (j + 0.5) * (x1 - x0) / cols),
                        fy + 0.038,
                        z0 + (i + 0.5) * (z1 - z0) / rows,
                    )
                    lugs.box(c, (0.04, 0.004, 0.008), rot("Y", 32 if (i + j) % 2 else -32))
    add(deck.bevel(0.012, 2), area="fenders")
    add(mat, MAT, "baked")
    add(lugs, MAT, "baked", ao=0.4)
    # A tank on the right fender ahead of the cab and a tool box on the left.
    z0, z1 = cz1 + 0.12, ff - 0.12
    if z1 - z0 > 0.35:
        x0, x1 = max(hw, chw - 0.30) + 0.05, fx1 - 0.10
        th = min(0.50 * k, sp["hy1"] - fy - 0.02)
        tank = Geo().prism(
            rrect(
                -(x0 + x1) / 2,
                fy + 0.03 + th / 2,
                (x1 - x0) / 2,
                th / 2,
                0.05 * k,
                3,
                top_only=True,
            ),
            "z",
            z0,
            z1,
        )
        add(tank.bevel(0.01, 2), area="fenders")
        cap = Geo().lathe(
            [(0.055 * k, 0.0), (0.055 * k, 0.03), (0.04 * k, 0.04)],
            (-(x0 + x1) / 2, fy + 0.03 + th, z1 - 0.15),
            (0, 1, 0),
            n=12,
        )
        cap.box((-x1 - 0.004, fy + 0.03 + th * 0.5, z0 + 0.12), (0.004, th * 0.25, 0.015))
        add(cap, slot="dark")
        bh = 0.26 * k
        box = Geo().box(
            ((x0 + x1) / 2, fy + 0.03 + bh / 2, (z0 + z1) / 2),
            ((x1 - x0) / 2, bh / 2, (z1 - z0) / 2),
        )
        add(box.bevel(0.012, 2), area="fenders")
        lid = Geo().box(
            ((x0 + x1) / 2, fy + 0.03 + bh + 0.008, (z0 + z1) / 2),
            ((x1 - x0) / 2 + 0.008, 0.01, (z1 - z0) / 2 + 0.008),
        )
        add(lid.bevel(0.004, 1), area="fenders")
        lat = Geo()
        for z in (z0 + 0.12, z1 - 0.12):
            lat.box((x1 + 0.006, fy + 0.03 + bh - 0.04, z), (0.006, 0.03, 0.02))
        add(lat, slot="dark")


def _tank(sp, add, k):
    """The fuel tank across the rear, its top sloped away for a view of the ripper."""
    chw, zr, fy = sp["cab_hw"], sp["zr"], sp["fender_y"]
    tz = zr + 0.25
    y0, y1 = fy - 0.02, fy + 0.62
    tank = Geo().prism(
        [
            (tz - 0.22, y0),
            (tz + 0.22, y0),
            (tz + 0.22, y1),
            (tz - 0.02, y1),
            (tz - 0.22, y1 - 0.26),
        ],
        "x",
        -chw + 0.02,
        chw - 0.02,
    )
    add(tank.bevel(0.03, 3), area="rear")
    fit = Geo().lathe(
        [(0.065 * k, 0.0), (0.065 * k, 0.035), (0.045 * k, 0.05)],
        (chw * 0.55, y1 - 0.004, tz + 0.10),
        (0, 1, 0),
        n=12,
    )
    for x in (-chw * 0.5, chw * 0.5):
        fit.box((x, (y0 + y1) / 2 + 0.01, tz + 0.224), (0.02, (y1 - y0) / 2 - 0.02, 0.004))
        fit.box((x, y1 + 0.004, tz + 0.10), (0.02, 0.004, 0.12))
    add(fit, slot="dark")


# ------------------------------------------------------------------------------------ push frame
@handler("dozer.push_frame")
def push_frame(m, sp):
    part = sp["part"]
    ax, (_, y0, z0), gy, gz = sp["arm_x"], sp["lift_at"], sp["gy"], sp["gz"]
    k = sp.get("scale", 1.0)
    arms, dark = Geo(), Geo()
    d = V((0, gy - y0, gz - z0)).normalized()
    up = V((1, 0, 0)).cross(d)
    for s in (-1, 1):
        a, b = V((s * ax, y0, z0)), V((s * ax, gy, gz))
        # The arm: a box section deeper at the trunnion, with flange plates top and bottom.
        secs = []
        for t, hh in ((0.0, 0.17 * k), (0.25, 0.15 * k), (1.0, 0.115 * k)):
            c = a.lerp(b, t)
            secs.append(
                [
                    c + V((dx, 0, 0)) + up * dy
                    for dx, dy in (
                        (-0.06 * k, -hh),
                        (0.06 * k, -hh),
                        (0.06 * k, hh),
                        (-0.06 * k, hh),
                    )
                ]
            )
        arms.loft(secs)
        for sg, hh0, hh1 in ((1, 0.17 * k, 0.115 * k), (-1, 0.17 * k, 0.115 * k)):
            p0, p1 = a + up * sg * hh0 + d * 0.05, b + up * sg * hh1 - d * 0.02
            dd = (p1 - p0).normalized()
            uu = V((1, 0, 0)).cross(dd)
            arms.box(
                (p0 + p1) / 2,
                (0.075 * k, 0.012, (p1 - p0).length / 2),
                Matrix((V((1, 0, 0)), uu, dd)).transposed(),
            )
        # The trunnion: a ball's cap bolted over the arm's end, on the track frame.
        arms.cyl(a - V((0.075 * k, 0, 0)), a + V((0.075 * k, 0, 0)), 0.20 * k, n=20)
        cap = Geo().lathe(
            [(0.17 * k, 0.0), (0.17 * k, 0.03), (0.11 * k, 0.05), (0.04 * k, 0.05)],
            a + V((s * 0.075 * k, 0, 0)),
            (s, 0, 0),
            n=16,
        )
        bolts(
            cap, a + V((s * (0.075 * k + 0.03), 0, 0)), (s, 0, 0), 0.14 * k, 6, r=0.016 * k, h=0.012
        )
        dark.merge(cap)
        dark.cyl(
            a - V((s * 0.075 * k, 0, 0)), a - V((s * (0.075 * k + 0.16), 0, 0)), 0.10 * k, n=14
        )
        # The fork at the blade.
        arms.cyl(b - V((0.085 * k, 0, 0)), b + V((0.085 * k, 0, 0)), 0.135 * k, n=16)
        dark.cyl(b - V((0.10 * k, 0, 0)), b + V((0.10 * k, 0, 0)), 0.05 * k, n=10)
    if sp["six_way"]:
        # The C-frame: a bow from arm to arm, the blade's ball socket on a tower at its middle.
        bow = Geo().box((0, gy, gz - 0.02), (ax + 0.06 * k, 0.10, 0.09))
        arms.merge(bow)
        arms.prism(
            [
                (gz - 0.11, gy + 0.09),
                (gz + 0.07, gy + 0.09),
                (gz + 0.10, gy + 0.30),
                (gz - 0.04, gy + 0.30),
            ],
            "x",
            -0.16,
            0.16,
        )
        dark.lathe([(0.12, 0.0), (0.12, 0.05), (0.07, 0.09)], (0, gy, gz + 0.07), (0, 0, 1), n=16)
    lugs = Geo()
    for c in cylinders(m):
        if c["base_part"] == part:
            at = V(c["base_at"])
            r = c["bore"] * 0.80
            # down to the arm or the bow below the pin
            lug_pair(
                lugs,
                at,
                c["bore"] * 0.85 + 0.012,
                r,
                (0, -1, 0),
                max(0.06, min(0.35, at.y - (y0 + (gy - y0) * (at.z - z0) / (gz - z0)) - 0.10 * k)),
            )
    arms.merge(lugs)
    m.add(part, arms.bevel(0.008, 2), WHITE, "paint", "push_frame", tag="push_frame")
    m.add(part, dark, WHITE, "dark", tag="push_frame")


# ------------------------------------------------------------------------------------ the blade
@handler("dozer.blade")
def blade(m, sp):
    part = sp["part"]
    W, wing = sp["width"], sp["wing"]
    k = W / 3.94
    pts = profile_curve(sp["profile"])  # (y, z) up the face
    H = pts[-1][0]
    T = 0.05 * (0.6 + 0.4 * k)
    # The face and the back of the moldboard, up the curve.
    front, back = [], []
    for i, (y, z) in enumerate(pts):
        a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
        t = V((0, b[0] - a[0], b[1] - a[1])).normalized()
        nrm = V((0, t.z, -t.y))  # out of the back
        if nrm.z > 0:
            nrm = -nrm
        front.append(V((0, y, z)))
        back.append(V((0, y, z)) + nrm * T)

    def zb(y):
        """The back's z at a height."""
        for a, b in itertools.pairwise(back):
            if a.y <= y <= b.y:
                return a.z + (b.z - a.z) * (y - a.y) / max(b.y - a.y, 1e-6)
        return back[0].z if y < back[0].y else back[-1].z

    zmin = min(p.z for p in back)
    xe = W / 2 - 0.04
    ww = (
        wing / math.tan(math.radians(25)) if wing else 0.0
    )  # a semi-U's wings turn 25 degrees forward
    xs = (
        [(-xe, wing), (-xe + ww, 0.0), (xe - ww, 0.0), (xe, wing)]
        if wing
        else [(-xe, 0.0), (xe, 0.0)]
    )
    ring = front + back[::-1]
    mold = Geo().loft([[p + V((x, 0, dz)) for p in ring] for x, dz in xs])
    mold.sharp_deg = 30.0
    m.add(part, mold, WHITE, "paint", "blade", tag="blade", wear=0.25)
    xc = xe - ww  # the straight middle's half width
    st = Geo()
    # A rolled top rail, a box beam across the back and a lower beam behind the edge.
    top = back[-1]
    st.box((0, H - 0.05 * k, top.z - 0.045 * k), (xc, 0.05 * k, 0.05 * k))
    st.box((0, H * 0.50, zmin - 0.065 * k), (xc - 0.10, H * 0.13, 0.07 * k))
    st.box((0, H * 0.14, zb(H * 0.14) - 0.05 * k), (xc - 0.05, H * 0.07, 0.05 * k))
    # Ribs from the lower beam to the top rail.
    n = max(5, round(2 * xc / 0.55))
    rz = zmin - 0.135 * k
    for i in range(n):
        x = -xc + 0.12 + i * (2 * xc - 0.24) / (n - 1)
        out = [(p.z, p.y) for p in back if 0.10 <= p.y <= H - 0.06]
        out = [
            *out,
            (rz + 0.03, out[-1][1]),
            (rz, out[-1][1] - 0.10),
            (rz, out[0][1] + 0.10),
            (rz + 0.03, out[0][1]),
        ]
        st.prism(out, "x", x - 0.014, x + 0.014)
    # The end plates.
    zfw = max(p.z for p in front) + wing
    for s in (-1, 1):
        x = s * (W / 2 - 0.02)
        out = [
            (zfw + 0.04, 0.03),
            (zfw - 0.02, H * 0.55),
            (top.z + wing + 0.02, H),
            (zmin + wing - 0.02, H),
            (zmin + wing - 0.02, 0.06),
        ]
        st.prism(out, "x", x - 0.02, x + 0.02)
    # Ears for the push arms' pins and for each cylinder's rod.
    arm = sp.get("arm")
    if arm:
        for s in (-1, 1):
            at = V((s * arm[0], arm[1], arm[2]))
            dz = wing * min(1.0, max(0.0, (arm[0] - xc) / ww)) if wing else 0.0
            lug_pair(
                st,
                at,
                0.19 * k,
                0.15 * k,
                (0, 0, 1),
                max(0.06, zb(arm[1]) + dz - arm[2] + 0.015),
                t=0.035,
            )
    for c in cylinders(m):
        if c["end_part"] == part:
            at = V(c["end_at"])
            dz = (
                wing * min(1.0, max(0.0, (abs(at.x) - xc) / ww)) if wing else 0.0
            )  # the wing's turn there
            lug_pair(
                st,
                at,
                c["rod"] * 1.25 + 0.012,
                c["bore"] * 0.72,
                (0, 0, 1),
                max(0.05, zb(at.y) + dz - at.z + 0.015),
            )
    if sp["six_way"]:
        st.box((0, sp["gimbal"][1], zmin - 0.03), (0.22, 0.20, 0.05))
        st.lathe(
            [(0.13, 0.0), (0.13, 0.06), (0.09, 0.10)],
            (0, sp["gimbal"][1], zmin - 0.06),
            (0, 0, -1),
            n=16,
        )
    for x in (-xc * 0.45, xc * 0.45):  # lifting eyes on the top rail
        st.sweep(
            [
                (x - 0.05, H - 0.01, top.z - 0.045 * k),
                (x - 0.05, H + 0.06, top.z - 0.045 * k),
                (x + 0.05, H + 0.06, top.z - 0.045 * k),
                (x + 0.05, H - 0.01, top.z - 0.045 * k),
            ],
            0.014,
            n=8,
            fillet=0.035,
        )
    m.add(part, st.bevel(0.008, 2), WHITE, "paint", "blade", tag="blade")
    # The cutting edge in bolted segments, and the end bits.
    t0 = (front[1] - front[0]).normalized()
    lean = math.degrees(math.atan2(t0.z, t0.y))  # the face's lean at its foot
    eh = 0.095 * (0.5 + 0.5 * k)
    edge, heads = Geo(), Geo()
    segs = []
    nseg = max(2, round(2 * xc / 1.0))
    for i in range(nseg):
        segs.append((-xc + (i + 0.5) * 2 * xc / nseg, xc / nseg, 0.0, 0.0))
    if wing:
        for s in (-1, 1):
            segs.append(
                (s * (xc + ww / 2), ww / 2 / math.cos(math.radians(25)), wing / 2, -s * 25.0)
            )
    else:
        segs[0] = (segs[0][0] - 0.02, segs[0][1] + 0.02, 0.0, 0.0)
        segs[-1] = (segs[-1][0] + 0.02, segs[-1][1] + 0.02, 0.0, 0.0)
    for x, hx, dz, yaw in segs:
        R = rot("Y", yaw) @ rot("X", lean)
        c = front[0] + V((x, eh - 0.035, dz)) + (R @ V((0, 0, 0.022)))
        c += t0 * 0.0
        edge.box(c, (hx - 0.004, eh, 0.02), R)
        nb = max(2, round(2 * hx / 0.16))
        for j in range(nb):
            p = c + (R @ V(((j + 0.5) * 2 * hx / nb - hx, eh * 0.35, 0.02)))
            heads.cyl(p, p + (R @ V((0, 0, 0.008))), 0.017, n=8)
    m.add(part, edge.bevel(0.004, 1), EDGE_STEEL, "baked", tag="blade", wear=1.0)
    m.add(part, heads, EDGE_STEEL, "baked", tag="blade", wear=0.6)


# ------------------------------------------------------------------------------------ the ripper
@handler("dozer.ripper")
def ripper(m, sp):
    part = sp["part"]
    rz, (_, rtop, _z), tip_y = sp["rip_z"], sp["rip_at"], sp["tip_y"]
    hz, by = sp["hull_rear"], sp["belly_y"]
    g, dark = Geo(), Geo()
    # The beam across the back, the links down to the hull's brackets, and the shank's pocket.
    g.box((0, rtop, rz + 0.15), (0.64, 0.14, 0.20))
    for s in (-1, 1):
        a, b = V((s * 0.48, by + 0.55, hz - 0.15)), V((s * 0.48, rtop - 0.02, rz + 0.33))
        d = (b - a).normalized()
        up = V((1, 0, 0)).cross(d)
        g.box(
            (a + b) / 2,
            (0.06, 0.11, (b - a).length / 2),
            Matrix((V((1, 0, 0)), up, d)).transposed(),
        )
        g.cyl(a - V((0.075, 0, 0)), a + V((0.075, 0, 0)), 0.15, n=16)
        dark.cyl(a - V((0.16, 0, 0)), a + V((0.16, 0, 0)), 0.055, n=10)
        g.box((s * 0.66, rtop, rz + 0.15), (0.012, 0.15, 0.21))
    g.box((0, rtop - 0.04, rz), (0.115, 0.25, 0.17))
    for c in cylinders(m, prefix="rip_cyl"):
        at = V(c["end_at"])
        lug_pair(g, at, c["rod"] * 1.25 + 0.012, c["bore"] * 0.72, (0, -1, 0.3), 0.10)
    m.add(part, g.bevel(0.012, 2), WHITE, "paint", "ripper", tag="ripper")
    for y in (rtop - 0.20, rtop + 0.02):
        dark.cyl((-0.125, y, rz), (0.125, y, rz), 0.035, n=10)
    dark.cyl((0, rtop + 0.21, rz), (0, rtop + 0.30, rz), 0.05, n=10)  # the pin puller
    m.add(part, dark, WHITE, "dark", tag="ripper")
    # The shank, curved forward at its foot, its guard and its tip.
    out = [
        (rz - 0.115, rtop + 0.20),
        (rz - 0.115, 0.58),
        (rz - 0.09, 0.40),
        (rz - 0.02, 0.27),
        (rz + 0.09, 0.19),
        (rz + 0.17, 0.30),
        (rz + 0.125, 0.44),
        (rz + 0.115, 0.60),
        (rz + 0.115, rtop + 0.20),
    ]
    shank = Geo().prism(out, "x", -0.05, 0.05)
    m.add(part, shank.bevel(0.01, 2), WHITE, "paint", "ripper", tag="ripper", wear=0.5)
    steel = Geo().prism(
        [(rz + 0.118, 0.47), (rz + 0.145, 0.47), (rz + 0.145, 0.95), (rz + 0.118, 0.95)],
        "x",
        -0.056,
        0.056,
    )
    steel.prism(
        [
            (rz + 0.33, tip_y),
            (rz + 0.20, 0.34),
            (rz + 0.11, 0.30),
            (rz + 0.02, 0.17),
            (rz + 0.10, 0.12),
        ],
        "x",
        -0.058,
        0.058,
    )
    m.add(part, steel.bevel(0.006, 1), EDGE_STEEL, "baked", tag="ripper", wear=1.0)
    # On the hull: the brackets the links pin to.
    hb = Geo()
    for s in (-1, 1):
        a = V((s * 0.48, by + 0.55, hz - 0.15))
        lug_pair(hb, a, 0.165, 0.17, (0, 0.1, 1), 0.20, t=0.04)
    m.add("hull", hb.bevel(0.008, 2), WHITE, "dark", tag="ripper")
    yk = Geo()
    for c in cylinders(m, prefix="rip_cyl"):
        a = V(c["base_at"])
        lug_pair(yk, a, c["bore"] * 0.85 + 0.012, c["bore"] * 0.8, (0, 0, 1), 0.16)
    m.add("hull", yk.bevel(0.008, 2), WHITE, "paint", "rear", tag="ripper")
