"""Detailed parts for the machines, built in Blender from the generators' specs.

A generator's helper (parts.py, undercarriage.py) adds a plain blockout of a part under a tag and
records a spec: the part's kind, the model part it is on and its measures in the item's frame.
For each spec, the handler here of that kind builds the detailed part; finish.py removes the
blockout. A handler is handler(machine, spec).

What the game draws (from its shaders): every slot's colour is the slot's own colour times the
vertex colour, so a piece in the paint, trim, rubber, steel, dark or glass slot is white here and
only shaded, and a piece with a colour of its own is in the baked slot. Lighting is a three-band
cel ramp with an ink line on every hard edge, so a rounded edge reads as rounded only where its
normals are smooth.
"""

import math

from core import Geo, rgb
from mathutils import Matrix, Vector

HANDLERS = {}
WHITE = "#ffffff"
BLACK = "#1b1c1e"
FRAME = "#2b2c2e"
BOLT = "#8d9197"
RAW_STEEL = "#8e8a84"  # worn, unpainted steel: track shoes, cutting edges, pins


def handler(kind):
    def register(fn):
        HANDLERS[kind] = fn
        return fn

    return register


def V(p):
    return Vector(p)


def ring(n, r, phase=0.0):
    """n points of a circle of radius r as (cos, sin) pairs scaled by r."""
    return [
        (r * math.cos(phase + 2 * math.pi * i / n), r * math.sin(phase + 2 * math.pi * i / n))
        for i in range(n)
    ]


def bolts(geo, centre, axis, radius, count, r=0.012, h=0.01, phase=0.0, n=6):
    """A circle of hex bolt heads about an axis, standing along it from the centre's plane."""
    a = V(axis).normalized()
    u = a.orthogonal().normalized()
    w = a.cross(u)
    c = V(centre)
    for cu, cw in ring(count, radius, phase):
        p = c + cu * u + cw * w
        geo.cyl(p, p + a * h, r, n=n)
    return geo


def bolt_row(geo, p0, p1, count, axis, r=0.012, h=0.01):
    """Hex bolt heads from p0 to p1, standing along axis."""
    p0, p1, a = V(p0), V(p1), V(axis).normalized()
    for i in range(count):
        p = p0.lerp(p1, i / max(count - 1, 1))
        geo.cyl(p, p + a * h, r, n=6)
    return geo


def slot_of(colour, paint=None):
    """The slot and vertex colour for a part of a stated colour: the dark slot for the blacks,
    the paint slot for the machine's own body colour, the baked slot for anything else."""
    r, g, b = rgb(colour)
    if paint and colour.lower() == paint.lower():
        return "paint", WHITE
    if max(r, g, b) < 0.045:
        return "dark", WHITE
    return "baked", colour


def frame_of(direction, up=(0.0, 1.0, 0.0)):
    """Unit vectors (across, up, along) with along the direction and up near the given up."""
    f = V(direction).normalized()
    u = V(up)
    if abs(f.dot(u)) > 0.97:
        u = V((0.0, 0.0, 1.0))
    r = u.cross(f).normalized()
    return r, f.cross(r).normalized(), f


# ------------------------------------------------------------------------------------ tracks
def _shoe(sp):
    """One track shoe in its part's frame: +x across, +y out of the loop, +z along the travel.
    Returns the plate's Geo and the chain link's."""
    W, p, T, G = sp["shoe_w"], sp["pitch"], sp["shoe_t"], sp["grouser"]
    style = sp.get("style", "single")
    b = 0.25 * T
    plate = Geo()
    if style == "single":
        outline = [
            (-0.49 * p, -b),
            (0.49 * p, -b),
            (0.49 * p, 0.2 * b),
            (0.34 * p, b),
            (-0.07 * p, b),
            (-0.11 * p, b + G),
            (-0.21 * p, b + G),
            (-0.28 * p, b),
            (-0.49 * p, b),
        ]
        plate.prism(outline, "x", -W / 2, W / 2)
    elif style == "triple":
        outline = [(-0.49 * p, -b), (0.49 * p, -b), (0.49 * p, b)]
        for c in (0.34, 0.02, -0.30):
            outline += [
                ((c + 0.10) * p, b),
                ((c + 0.07) * p, b + G),
                ((c - 0.03) * p, b + G),
                ((c - 0.07) * p, b),
            ]
        outline += [(-0.49 * p, b)]
        plate.prism(outline, "x", -W / 2, W / 2)
    else:  # a rubber pad with two lugs
        plate.prism(
            [(-0.5 * p, -b), (0.5 * p, -b), (0.5 * p, b), (-0.5 * p, b)], "x", -W / 2, W / 2
        )
        for s in (-1, 1):
            plate.prism(
                [
                    (-0.36 * p, b),
                    (0.30 * p, b),
                    (0.20 * p, b + G),
                    (-0.26 * p, b + G),
                ],
                "x",
                s * 0.04 * W if s > 0 else -0.48 * W,
                0.48 * W if s > 0 else -0.04 * W,
            )
    plate.bevel(min(0.006, G * 0.2), 1, 35)
    link = Geo()
    if style != "rubber":
        br = 0.085 * p
        for sx in (-1, 1):
            for dz in (-0.2, 0.2):
                for dx in (-0.055, 0.055):
                    q = V((sx * 0.2 * W + dx * W, b, dz * p))
                    link.cyl(q, q + V((0, 0.5 * br, 0)), br, n=6)
    rail = [
        (-0.52 * p, -0.50 * T),
        (-0.40 * p, -0.26 * T),
        (0.40 * p, -0.26 * T),
        (0.52 * p, -0.50 * T),
        (0.40 * p, -0.78 * T),
        (-0.40 * p, -0.78 * T),
    ]
    for sx in (-1, 1):
        c = sx * 0.2 * W
        link.prism(rail, "x", c - 0.035 * W, c + 0.035 * W)
    link.cyl((-0.25 * W, -0.5 * T, 0.5 * p), (0.25 * W, -0.5 * T, 0.5 * p), 0.2 * T, n=12)
    return plate, link


def _wheel_profile(kind, r, w):
    if kind == "idler":
        return [
            (0.16 * r, -0.36 * w),
            (0.30 * r, -0.36 * w),
            (0.34 * r, -0.22 * w),
            (0.76 * r, -0.17 * w),
            (0.90 * r, -0.30 * w),
            (0.90 * r, -0.10 * w),
            (1.0 * r, -0.07 * w),
            (1.0 * r, 0.07 * w),
            (0.90 * r, 0.10 * w),
            (0.90 * r, 0.30 * w),
            (0.76 * r, 0.17 * w),
            (0.34 * r, 0.22 * w),
            (0.30 * r, 0.36 * w),
            (0.16 * r, 0.36 * w),
        ]
    return [  # a double-flange roller
        (0.34 * r, -0.44 * w),
        (0.58 * r, -0.44 * w),
        (0.60 * r, -0.34 * w),
        (1.0 * r, -0.31 * w),
        (1.0 * r, -0.17 * w),
        (0.80 * r, -0.14 * w),
        (0.80 * r, 0.14 * w),
        (1.0 * r, 0.17 * w),
        (1.0 * r, 0.31 * w),
        (0.60 * r, 0.34 * w),
        (0.58 * r, 0.44 * w),
        (0.34 * r, 0.44 * w),
    ]


@handler("track")
def track(m, sp):
    hull, pre = sp["part"], sp["prefix"]
    W = sp["shoe_w"]
    wl = 0.52 * W  # the chain's width, which the wheels run in
    paint = sp.get("paint", True)  # frames and wheels in the body colour, or dark
    fslot, farea = ("paint", "track_frames") if paint else ("dark", None)
    wslot, warea = ("paint", "track_wheels") if paint else ("dark", None)
    rubber = sp.get("style") == "rubber"
    first = None
    for side, tag in ((1, "l"), (-1, "r")):
        x = side * sp["x"]
        out = V((side, 0, 0))
        # Shoes: one mesh, drawn on every shoe part.
        for i in range(sp["shoes"]):
            name = f"{pre}_shoe_{tag}{i:02d}"
            if first is None:
                first = name
                plate, link = _shoe(sp)
                if rubber:
                    m.add(name, plate, "#262628", "rubber", tag="shoe", local=True)
                    m.add(name, link, "#3a3b3d", "dark", tag="shoe", local=True)
                else:
                    m.add(name, plate, RAW_STEEL, "baked", tag="shoe", local=True, wear=0.9)
                    m.add(name, link, "#5b5853", "baked", tag="shoe", local=True)
            else:
                m.instance(name, first)
        # Sprocket: a toothed ring bolted to a hub.
        sz, sy, sr = sp["sprocket"]
        c = V((x, sy, sz))
        n = sp["teeth"]
        da = 2 * math.pi / n
        star = []
        for k in range(n):
            a = k * da
            for off, rr in ((-0.32, 0.84), (-0.13, 1.04), (0.13, 1.04), (0.32, 0.84)):
                star.append(
                    (sz + sr * rr * math.cos(a + off * da), sy + sr * rr * math.sin(a + off * da))
                )
        g = Geo().prism(star, "x", x - 0.085 * W, x + 0.085 * W).bevel(0.004, 1, 40)
        m.add(f"{pre}_sprocket_{tag}", g, RAW_STEEL, "baked", tag="sprocket", wear=0.8)
        hub = Geo().lathe(
            [
                (0.80 * sr, -0.12 * W),
                (0.80 * sr, 0.09 * W),
                (0.66 * sr, 0.11 * W),
                (0.62 * sr, 0.22 * W),
                (0.40 * sr, 0.27 * W),
                (0.36 * sr, 0.31 * W),
                (0.20 * sr, 0.33 * W),
            ],
            c,
            out,
            n=40,
        )
        bolts(
            hub,
            c + out * 0.09 * W,
            out,
            0.73 * sr,
            n if n <= 16 else n // 2,
            r=0.035 * sr,
            h=0.03 * sr,
        )
        bolts(hub, c + out * 0.27 * W, out, 0.50 * sr, 10, r=0.03 * sr, h=0.025 * sr, phase=0.3)
        hub.bevel(0.004, 1, 40)
        m.add(f"{pre}_sprocket_{tag}", hub, WHITE, wslot, warea, tag="sprocket")
        # The final drive's case, on the hull behind the sprocket.
        case = Geo().lathe(
            [
                (0.50 * sr, 0.0),
                (0.74 * sr, 0.03),
                (0.74 * sr, 0.36 * W + 0.10),
                (0.60 * sr, 0.42 * W + 0.12),
            ],
            c - out * 0.10 * W,
            -out,
            n=36,
        )
        m.add(hull, case.bevel(0.006, 1, 40), WHITE, fslot, farea, tag="track_frame")
        # Idler, rollers and carriers.
        wheels = [("idler", sp["idler"], "idler")]
        wheels += [(f"roller{i + 1}", r, "roller") for i, r in enumerate(sp["rollers"])]
        wheels += [(f"carrier{i + 1}", r, "roller") for i, r in enumerate(sp["carriers"])]
        for nm, (wz, wy, wr), kind in wheels:
            wc = V((x, wy, wz))
            g = Geo().lathe(
                _wheel_profile(kind, wr, wl * (1.0 if kind == "idler" else 1.15)), wc, out, n=36
            )
            if kind == "idler":
                bolts(g, wc + out * 0.22 * wl, out, 0.55 * wr, 8, r=0.03 * wr, h=0.02 * wr)
            g.bevel(0.004, 1, 40)
            m.add(f"{pre}_{nm}_{tag}", g, WHITE, wslot, warea, tag="track_wheel", wear=0.25)
            # The shaft's end collar on the frame's outer face.
            if kind == "roller":
                collar = Geo().cyl(
                    wc + out * 0.45 * wl, wc + out * (0.45 * wl + 0.035), 0.40 * wr, n=16
                )
                collar.cyl(
                    wc + out * (0.45 * wl + 0.035), wc + out * (0.45 * wl + 0.05), 0.2 * wr, n=6
                )
                m.add(hull, collar, WHITE, fslot, farea, tag="track_frame")
        # The track roller frame: a box beam between the idler and the rear roller, with a
        # guard plate down each side, the idler's yoke and the recoil spring's tube.
        iz, iy, ir = sp["idler"]
        rol = sp["rollers"]
        zr = rol[-1][0] if rol else sz
        ybot = min(r[1] for r in rol) if rol else iy
        rr = rol[0][2] if rol else ir * 0.4
        pts = sp.get("frame_points") or [
            (iz - 0.05, iy + 0.06),
            (iz - 0.05, ybot + 0.02),
            (zr - 0.05, ybot + 0.02),
            (zr - 0.05, iy + 0.02),
            (zr + 0.30, iy + 0.14),
        ]
        beam = (
            Geo()
            .prism([tuple(q) for q in pts], "x", x - 0.30 * wl, x + 0.30 * wl)
            .bevel(0.012, 2, 30)
        )
        m.add(hull, beam, WHITE, fslot, farea, tag="track_frame")
        if rol and sp.get("roller_guard", True):
            z0, z1 = rol[-1][0] - rr * 1.1, rol[0][0] + rr * 1.1
            for s2 in (-1, 1):
                gx = x + s2 * (0.47 * wl + 0.012)
                guard = Geo().prism(
                    [
                        (z0, ybot + rr * 0.15),
                        (z0 + 0.06, ybot - rr * 0.45),
                        (z1 - 0.06, ybot - rr * 0.45),
                        (z1, ybot + rr * 0.15),
                        (z1, ybot + rr * 0.75),
                        (z0, ybot + rr * 0.75),
                    ],
                    "x",
                    gx - 0.012,
                    gx + 0.012,
                )
                if s2 * side > 0:
                    bolt_row(
                        guard,
                        (gx + side * 0.012, ybot + rr * 0.55, z0 + 0.08),
                        (gx + side * 0.012, ybot + rr * 0.55, z1 - 0.08),
                        max(2, len(rol)),
                        out,
                        r=0.014,
                        h=0.01,
                    )
                m.add(hull, guard.bevel(0.004, 1, 40), WHITE, fslot, farea, tag="track_frame")
        # Idler yoke and recoil spring.
        yoke = Geo()
        for s2 in (-1, 1):
            yx = x + s2 * 0.40 * wl
            yoke.prism(
                [
                    (iz + ir * 0.25, iy - ir * 0.22),
                    (iz - ir * 0.95, iy - ir * 0.30),
                    (iz - ir * 1.25, iy - ir * 0.12),
                    (iz - ir * 1.25, iy + ir * 0.12),
                    (iz - ir * 0.95, iy + ir * 0.30),
                    (iz + ir * 0.25, iy + ir * 0.22),
                ],
                "x",
                yx - 0.02,
                yx + 0.02,
            )
            yoke.cyl((yx - s2 * 0.02, iy, iz), (yx + s2 * 0.05, iy, iz), ir * 0.24, n=16)
        m.add(hull, yoke.bevel(0.005, 1, 40), WHITE, fslot, farea, tag="track_frame")
        spring = Geo().cyl(
            (x, iy, iz - ir * 1.2),
            (x, iy, iz - ir * 1.2 - min(0.9, abs(iz - zr) * 0.4)),
            0.13 * W,
            n=20,
        )
        m.add(hull, spring.bevel(0.006, 1, 40), WHITE, fslot, farea, tag="track_frame")


# ------------------------------------------------------------------------------------ cylinders
@handler("cylinder")
def cylinder(m, sp):
    """A hydraulic cylinder between its pins: a barrel with its cap eye, head gland, ports and a
    steel line along it, and a chromed rod with its eye."""
    pre = sp["prefix"]
    a, b = V(sp["base_at"]), V(sp["end_at"])
    u = (b - a).normalized()
    bore, rod, L = sp["bore"], sp["rod"], sp["barrel_len"]
    R = bore / 2
    # The barrel's own frame, as parts.cylinder_parts turns it (geom.look_matrix): +y is the side
    # the ports are on, and build.py lays the hoses' ends there.
    side = (V((0, 1, 0)) if abs(u.y) < 0.99 else V((1, 0, 0))).cross(u).normalized()
    up = u.cross(side)
    pin = V((1, 0, 0))
    eye_r, eye_w = bore * 0.62, bore * 0.85
    barrel = Geo()
    barrel.cyl(a + u * eye_r * 0.7, a + u * (L - 0.07), R, n=24)
    barrel.cyl(a + u * (L - 0.075), a + u * (L - 0.01), R * 1.13, n=24)  # the head
    barrel.cyl(a + u * (L - 0.012), a + u * (L + 0.015), rod / 2 * 1.35, n=20)  # the wiper seal
    barrel.cyl(a + u * eye_r * 0.5, a + u * (eye_r * 0.7 + 0.05), R * 1.08, n=24)  # the cap
    barrel.cyl(a - pin * eye_w / 2, a + pin * eye_w / 2, eye_r, n=20)
    barrel.cyl(a - pin * (eye_w / 2 + 0.012), a + pin * (eye_w / 2 + 0.012), eye_r * 0.5, n=12)
    bolts(barrel, a + u * (L - 0.01), u, R * 0.88, 8, r=R * 0.11, h=0.012)
    barrel.bevel(min(0.006, R * 0.08), 1, 40)
    slot, col = slot_of(sp.get("colour", BLACK))
    m.add(
        pre + "_barrel",
        barrel,
        WHITE if slot == "dark" else col,
        "paint" if slot == "dark" else slot,
        "cylinders" if slot == "dark" else None,
        tag="cylinder",
    )
    # Ports and the hard line between them, on the side away from the ground.
    line = Geo()
    p0, p1 = a + u * (eye_r * 0.7 + 0.09), a + u * (L - 0.13)
    lr = max(0.008, R * 0.11)
    for p in (p0, p1):
        line.box(p + up * R, (R * 0.26, R * 0.2, R * 0.3), Matrix_cols(side, up, u))
    off = up * (R + R * 0.2 + lr)
    line.sweep([p0 + off, p1 + off], lr, n=8)
    line.cyl(p1 + off, p1 + off + u * 0.03, lr * 1.6, n=6)
    line.cyl(p0 + off - u * 0.03, p0 + off, lr * 1.6, n=6)
    m.add(pre + "_barrel", line, "#b9bdc2", "baked", tag="cylinder")
    shaft = Geo().cyl(b - u * sp["shaft_len"], b - u * eye_r * 0.6, rod / 2, n=20)
    m.add(pre + "_shaft", shaft, WHITE, "steel", tag="cylinder")
    eye = Geo()
    ew = rod * 1.25
    eye.cyl(b - pin * ew / 2, b + pin * ew / 2, eye_r * 0.92, n=20)
    eye.cyl(b - pin * (ew / 2 + 0.012), b + pin * (ew / 2 + 0.012), eye_r * 0.46, n=12)
    eye.cyl(b - u * (eye_r * 0.6 + 0.06), b - u * eye_r * 0.5, rod / 2 * 1.3, n=16)
    eye.bevel(min(0.006, R * 0.08), 1, 40)
    m.add(pre + "_shaft", eye, WHITE, "paint", "cylinders", tag="cylinder")


def Matrix_cols(x, y, z):
    """The 3x3 whose columns are the three vectors: the turn that carries the axes onto them."""
    return Matrix((x, y, z)).transposed()


# ------------------------------------------------------------------------------------ wheels
def _tyre(c, out, R, w, Rb, style, lugs, depth):
    """A tyre about the axle through c: the carcass and its tread, +out the wheel's outer side."""
    h = w / 2
    Rt = R - depth
    H = Rt - Rb
    half = [
        (Rb, 0.80),
        (Rb + 0.08 * H, 0.93),
        (Rb + 0.28 * H, 1.0),
        (Rb + 0.55 * H, 1.0),
        (Rb + 0.80 * H, 0.95),
        (Rb + 0.93 * H, 0.87),
        (Rb + 0.99 * H, 0.74),
    ]
    prof = [(r, -t * h) for r, t in half]
    if style == "steer":  # ribs round the tyre
        edges = [-0.74, -0.52, -0.44, -0.20, -0.12, 0.12, 0.20, 0.44, 0.52, 0.74]
        for i, e in enumerate(edges[1:-1], 1):
            top = i % 2 == 1  # after an odd edge the surface is a groove's floor
            prof += [(Rt + (depth if top else 0.0), e * h), (Rt + (0.0 if top else depth), e * h)]
        prof = (
            [(r, -t * h) for r, t in half]
            + [(Rt + depth, -0.74 * h)]
            + prof[len(half) :]
            + [(Rt + depth, 0.74 * h)]
        )
    else:
        prof += [(Rt, 0.0)]
    prof += [(r, t * h) for r, t in reversed(half)]
    car = Geo().lathe(prof, c, out, n=64, cap=False)
    car.sharp_deg = 50.0
    tread = Geo()
    a, u, v = out.normalized(), None, None
    u = a.orthogonal().normalized()
    v = a.cross(u)

    def P(ang, x, r):
        return c + a * x + r * (math.cos(ang) * u + math.sin(ang) * v)

    da = 2 * math.pi / lugs
    if style in ("earthmover", "traction"):
        # Bars from the middle out over the shoulder, each side half a pitch from the other.
        lw = 0.40 if style == "earthmover" else 0.30
        sweep = 0.55 if style == "earthmover" else 0.9
        for i in range(lugs):
            for s in (-1, 1):
                a0 = i * da + (da / 2 if s > 0 else 0.0)
                secs = []
                for x, r0, r1, t in (
                    (0.03, Rt - 0.004, R, 0.0),
                    (0.45, Rt - 0.004, R, 0.45),
                    (0.80, Rt - 0.03 * H, R - 0.01, 0.85),
                    (0.99, Rb + 0.72 * H, Rb + 0.80 * H, 1.0),
                ):
                    am = a0 + sweep * da * t * 0.8
                    wd = da * lw * (1.0 + 0.5 * t)
                    xx = s * x * h * (1.0 if x < 0.9 else 1.02)
                    q = [
                        P(am - wd / 2, xx, r0),
                        P(am + wd / 2, xx, r0),
                        P(am + wd * 0.42, xx, r1),
                        P(am - wd * 0.42, xx, r1),
                    ]
                    secs.append(q if s > 0 else q[::-1])
                tread.loft(secs)
    elif style == "drive":
        # A centre rib and two rows of blocks each side.
        for i in range(lugs * 2):
            a0 = i * da / 2
            for x0, x1, ph in (
                (-0.12, 0.12, 0.0),
                (0.20, 0.50, 0.25),
                (0.58, 0.90, 0.0),
                (-0.50, -0.20, 0.25),
                (-0.90, -0.58, 0.0),
            ):
                am = a0 + ph * da
                wd = da * 0.36
                r_edge = Rt - (0.04 * H if abs(x1) > 0.8 or abs(x0) > 0.8 else 0.0)
                secs = []
                for x, rb in (
                    (x0, Rt - 0.004 if abs(x0) < 0.8 else r_edge),
                    (x1, Rt - 0.004 if abs(x1) < 0.8 else r_edge),
                ):
                    secs.append(
                        [
                            P(am - wd / 2, x * h, rb - 0.01),
                            P(am + wd / 2, x * h, rb - 0.01),
                            P(am + wd * 0.45, x * h, rb + depth),
                            P(am - wd * 0.45, x * h, rb + depth),
                        ]
                    )
                tread.loft(secs)
    return car, tread


def _rim(c, out, Rr, w, style, inner=False):
    """A wheel's steel: the rim's lip, the well inside it, the disc and the hub, facing +out."""
    n = 48
    if style in ("earthmover", "traction"):
        d = 0.10 * w  # the disc stands this far out of the wheel's middle
        prof = [
            (1.07 * Rr, 0.36 * w),
            (1.07 * Rr, 0.47 * w),
            (0.99 * Rr, 0.485 * w),
            (0.94 * Rr, 0.44 * w),
            (0.91 * Rr, d + 0.03),
            (0.86 * Rr, d),
            (0.52 * Rr, d),
            (0.50 * Rr, d + 0.05 * w),
            (0.44 * Rr, d + 0.22 * w),
            (0.30 * Rr, d + 0.27 * w),
            (0.12 * Rr, d + 0.28 * w),
        ]
        nuts = (0.69 * Rr, 16 if Rr > 0.5 else 12, 0.05 * Rr)
    elif style == "steer":
        d = 0.30 * w  # a front wheel's disc bulges out to the hub
        prof = [
            (1.06 * Rr, 0.36 * w),
            (1.06 * Rr, 0.47 * w),
            (0.98 * Rr, 0.485 * w),
            (0.93 * Rr, 0.42 * w),
            (0.90 * Rr, 0.20 * w),
            (0.80 * Rr, 0.16 * w),
            (0.56 * Rr, d),
            (0.40 * Rr, d + 0.02),
            (0.36 * Rr, d + 0.10 * w),
            (0.22 * Rr, d + 0.16 * w),
            (0.08 * Rr, d + 0.17 * w),
        ]
        nuts = (0.47 * Rr, 10, 0.055 * Rr)
    else:  # a drive wheel: the disc deep in the rim, the axle's hub standing out of it
        d = -0.16 * w
        prof = [
            (1.06 * Rr, 0.36 * w),
            (1.06 * Rr, 0.47 * w),
            (0.98 * Rr, 0.485 * w),
            (0.93 * Rr, 0.42 * w),
            (0.90 * Rr, d + 0.04),
            (0.84 * Rr, d),
            (0.50 * Rr, d),
            (0.46 * Rr, d + 0.04),
            (0.40 * Rr, d + 0.30 * w),
            (0.30 * Rr, d + 0.42 * w),
            (0.26 * Rr, d + 0.50 * w),
            (0.08 * Rr, d + 0.52 * w),
        ]
        nuts = (0.62 * Rr, 10, 0.055 * Rr)
    rim = Geo().lathe(prof, c, out, n=n, cap="end")
    # The inboard side: the rim's other lip and a brake drum, so nothing shows through.
    rim.lathe(
        [(0.99 * Rr, -0.485 * w), (1.07 * Rr, -0.47 * w), (1.07 * Rr, -0.36 * w)],
        c,
        out,
        n=n,
        cap=False,
    )
    drum = Geo().lathe(
        [(0.97 * Rr, -0.48 * w), (0.80 * Rr, -0.44 * w), (0.30 * Rr, -0.44 * w)][::-1],
        c,
        out,
        n=32,
        cap="start",
    )
    det = Geo()
    if not inner:
        nr, cnt, br = nuts
        bolts(det, c + out * (d - 0.002), out, nr, cnt, r=br, h=br * 1.5)
        if style in ("steer", "drive"):
            bolts(det, c + out * (prof[-1][1] - 0.004), out, 0.16 * Rr, 6, r=0.03 * Rr, h=0.012)
        else:
            bolts(
                det,
                c + out * (prof[-2][1] - 0.004),
                out,
                0.36 * Rr,
                12,
                r=0.035 * Rr,
                h=0.02,
                phase=0.2,
            )
    return rim, drum, det, d


@handler("wheel")
def wheel(m, sp):
    part = sp["part"]
    c0 = V(sp["center"])
    side = sp["side"]
    out = V((side, 0, 0))
    R, w, Rr = sp["radius"], sp["width"], sp["rim_radius"]
    style = sp.get("style", "earthmover")
    key = ("wheel", side, R, w, Rr, style, sp["dual"])
    seen = m.cache.get(key)
    if seen:
        m.instance(part, seen)
        return
    m.cache[key] = part
    tw = w
    centres = [c0]
    if sp["dual"]:
        tw = (w - sp["dual_gap"]) / 2
        centres = [c0 + out * (tw + sp["dual_gap"]) / 2, c0 - out * (tw + sp["dual_gap"]) / 2]
    rslot, rcol = slot_of(sp.get("rim_colour", "#c9c9c4"))
    for i, c in enumerate(centres):
        car, tread = _tyre(c, out, R, tw, Rr, style, sp["lugs"], sp["lug_depth"])
        m.add(part, car, WHITE, "rubber", tag="tyre")
        if len(tread.bm.faces):
            m.add(part, tread, WHITE, "rubber", tag="tyre", wear=0.0)
        rim, drum, det, _d = _rim(
            c, out, Rr, tw, style if not (sp["dual"] and i == 1) else "drive", inner=i == 1
        )
        rim.sharp_deg = 30.0
        m.add(part, rim, rcol, rslot, "rims" if rslot == "paint" else None, tag="rim")
        m.add(part, drum, WHITE, "dark", tag="rim")
        if len(det.bm.faces):
            m.add(part, det, "#aeb2b7", "baked", tag="rim")
    # The valve stem.
    stem = Geo().cyl(
        c0 + out * (0.40 * tw) + V((0, 0.93 * Rr, 0)),
        c0 + out * (0.40 * tw + 0.04) + V((0, 0.88 * Rr, 0)),
        0.008,
        n=6,
    )
    m.add(part, stem, WHITE, "dark", tag="rim")


# ------------------------------------------------------------------------------------ fittings
@handler("lamp_box")
def lamp_box(m, sp):
    c, half, aim = V(sp["center"]), sp["half"], V(sp["aim"]).normalized()
    ax = max(range(3), key=lambda i: abs(aim[i]))
    sgn = 1.0 if aim[ax] > 0 else -1.0
    f = V([sgn if i == ax else 0.0 for i in range(3)])
    body = Geo().box(c, half).bevel(min(half) * 0.35, 2, 30)
    m.add(sp["part"], body, WHITE, "dark", tag="lamp")
    lh = [half[i] * 0.82 if i != ax else 0.004 for i in range(3)]
    lens = Geo().box(c + f * (half[ax] + 0.003), lh)
    m.add(sp["part"], lens, sp.get("lens", "#f4f1e4"), sp.get("slot", "lamp"), tag="lamp", ao=0.0)
    # A bezel round the lens, and a stalk down to what the lamp stands on.
    bez = Geo()
    o = [i for i in range(3) if i != ax]
    for i, j in ((o[0], o[1]), (o[1], o[0])):
        for s in (-1, 1):
            hh = [0.0, 0.0, 0.0]
            hh[ax], hh[i], hh[j] = 0.006, half[i] * 0.92, half[j] * 0.07
            d = V([0.0, 0.0, 0.0])
            d[j] = s * half[j] * 0.88
            bez.box(c + f * (half[ax] + 0.004) + d, hh)
    m.add(sp["part"], bez, "#9a9ea3", "baked", tag="lamp")
    if ax != 1:
        stalk = Geo().cyl(
            c - V((0, half[1], 0)), c - V((0, half[1] + 0.05, 0)), min(half[0], half[2]) * 0.3, n=10
        )
        stalk.box(
            c - V((0, half[1] + 0.055, 0)),
            (half[0] * 0.5 if ax != 0 else 0.03, 0.006, half[2] * 0.5 if ax != 2 else 0.03),
        )
        m.add(sp["part"], stalk, WHITE, "dark", tag="lamp")


@handler("lamp_round")
def lamp_round(m, sp):
    c, aim, r, depth = V(sp["center"]), V(sp["aim"]).normalized(), sp["r"], sp["depth"]
    body = Geo().lathe(
        [
            (r * 0.5, -depth * 1.25),
            (r * 0.95, -depth * 0.9),
            (r * 1.12, -depth * 0.3),
            (r * 1.12, 0.0),
        ],
        c,
        aim,
        n=24,
    )
    m.add(sp["part"], body, WHITE, "dark", tag="lamp")
    ring_ = Geo().lathe(
        [(r * 1.16, -0.012), (r * 1.16, 0.006), (r * 0.98, 0.008)], c, aim, n=24, cap=False
    )
    m.add(sp["part"], ring_, "#b9bdc2", "baked", tag="lamp")
    lens = Geo().lathe(
        [(r, 0.0), (r * 0.8, 0.012), (r * 0.4, 0.02), (0.01, 0.022)], c, aim, n=24, cap="end"
    )
    m.add(sp["part"], lens, sp.get("lens", "#f4f1e4"), sp.get("slot", "lamp"), tag="lamp", ao=0.0)


@handler("beacon")
def beacon(m, sp):
    at, r, h = V(sp["at"]), sp["r"], sp["h"]
    up = V((0, 1, 0))
    base = Geo().lathe([(r * 1.25, 0.0), (r * 1.25, 0.02), (r * 1.08, 0.032)], at, up, n=24)
    m.add(sp["part"], base, WHITE, "dark", tag="beacon")
    dome = Geo().lathe(
        [
            (r, 0.03),
            (r, h * 0.55),
            (r * 0.94, h * 0.8),
            (r * 0.72, h * 0.97),
            (r * 0.36, h * 1.08),
            (0.01, h * 1.1),
        ],
        at,
        up,
        n=24,
        cap="end",
    )
    m.add(sp["part"], dome, "#f08a12", "beacon", tag="beacon", ao=0.0)


@handler("mirror")
def mirror(m, sp):
    a, hd = V(sp["arm_from"]), V(sp["head"])
    hx, hy, hz = sp["half"]
    fc = V(sp["facing"])
    arm = Geo()
    out = hd - a
    for dy in (hy * 0.75, -hy * 0.75):
        knee = a + V((out.x, 0, 0)) + V((0, dy, 0)) * 0.0
        arm.sweep(
            [a + V((0, dy * 0.6, 0)), V((knee.x, a.y + dy * 0.6, a.z)), hd + V((0, dy, 0))],
            0.011,
            n=8,
            fillet=0.05,
        )
    m.add(sp["part"], arm, WHITE, "dark", tag="mirror")
    head = Geo().box(hd, (hx, hy, hz)).bevel(min(hx, hz) * 0.5, 2, 30)
    m.add(sp["part"], head, WHITE, "dark", tag="mirror")
    if abs(fc.z) > 0.5:
        g = Geo().box(hd + V((0, 0, fc.z * (hz + 0.002))), (hx * 0.82, hy * 0.90, 0.002))
    else:
        g = Geo().box(hd + V((fc.x * (hx + 0.002), 0, 0)), (0.002, hy * 0.90, hz * 0.82))
    m.add(sp["part"], g, "#c8d4dc", "mirror", tag="mirror", ao=0.0)


@handler("handrail")
def handrail(m, sp):
    pts = [V(p) for p in sp["points"]]
    r = sp["r"]
    g = Geo().sweep(pts, r, n=10, fillet=0.06)
    for p, q in ((pts[0], pts[1]), (pts[-1], pts[-2])):
        d = (q - p).normalized()
        g.cyl(p - d * 0.004, p + d * 0.012, r * 2.1, n=12)
    slot, col = slot_of(sp["colour"])
    m.add(sp["part"], g, col, slot, tag="handrail")


@handler("ladder")
def ladder(m, sp):
    x, z, y0, y1, hw, f = sp["x"], sp["z"], sp["y0"], sp["y1"], sp["half_w"], sp["facing"]
    g = Geo()
    for s in (-1, 1):
        g.box((x, (y0 + y1) / 2, z + s * hw), (0.008, (y1 - y0) / 2, 0.03))
    for i in range(sp["rungs"]):
        y = y0 + (y1 - y0) * (i + 0.5) / sp["rungs"]
        # A step: a channel with a toothed tread.
        g.box((x + f * 0.07, y, z), (0.09, 0.006, hw))
        g.box((x + f * 0.155, y - 0.012, z), (0.005, 0.018, hw))
        g.box((x - f * 0.015, y - 0.012, z), (0.005, 0.018, hw))
        for k in range(7):
            zz = z - hw + (k + 0.5) * 2 * hw / 7
            g.box((x + f * 0.07, y + 0.009, zz), (0.085, 0.004, hw / 7 * 0.35))
    slot, col = slot_of(sp["colour"])
    m.add(sp["part"], g.bevel(0.002, 1, 40), col, slot, tag="ladder")
