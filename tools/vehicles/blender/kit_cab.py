"""The ROPS cab the generators' parts.rops_cab() asks for: a frame of posts and rails with a
roof, glass in gaskets, a door, and an inside with the seat and the controls the driver holds.

The inside is its own parts, every name beginning "cab_", so an item's [model] can say
inside = ["cab_"] and see = true: the game draws them in the cab view and through the glass.
The seat is the part cab_seat_sprung, the levers cab_lever_l and cab_lever_r with the marks a
[[driver]] row's hands look for (<part>_grip, _grip_up, _grip_back, _grip_thumb). They stand
about the driver's eye where the game's own dozer has its seat, tiller and blade stick, so the
game's sitting figure reaches them.
"""

from core import Geo
from kit import WHITE, Matrix_cols, V, bolt_row, frame_of, handler

FABRIC = "#30333a"
PLASTIC = "#3c3f45"
SCREEN = "#182630"


def bar(geo, p0, p1, w, t, up=(0.0, 1.0, 0.0)):
    """A flat bar from p0 to p1, w across and t thick along up."""
    p0, p1 = V(p0), V(p1)
    r, u, f = frame_of(p1 - p0, up)
    geo.box((p0 + p1) / 2, (w / 2, t / 2, (p1 - p0).length / 2), Matrix_cols(r, u, f))
    return geo


def window(glass, gasket, corners, normal, t=0.008, gw=0.022, gt=0.016):
    """A pane between four corners (in order round it) with a gasket round its edge."""
    n = V(normal).normalized()
    c = [V(p) for p in corners]
    lo = [p - n * t / 2 for p in c]
    hi = [p + n * t / 2 for p in c]
    glass.loft([lo, hi])
    for i in range(4):
        a, b = c[i], c[(i + 1) % 4]
        d = (b - a).normalized()
        bar(gasket, a - d * gw / 2, b + d * gw / 2, gw, gt, n)


@handler("rops_cab")
def rops_cab(m, sp):
    part, cx = sp["part"], sp.get("dx", 0.0)
    z0, z1, y0, y1, hw = sp["z0"], sp["z1"], sp["y0"], sp["y1"], sp["hw"]
    rake, o, door = sp["front_rake"], sp["roof_overhang"], sp.get("door", 1)
    H, L = y1 - y0, z1 - z0
    post = 0.045
    yr = y1 - 0.09  # the roof's underside
    yb = y0 + 0.30 * H  # the waist: panels below, glass above

    def zf(y):
        return z1 - rake * (y - y0) / (yr - y0)

    def X(x):
        return cx + x

    body = Geo()
    # The floor's sill and the panels below the waist.
    sill = Geo().box((cx, y0 + 0.01, (z0 + z1) / 2), (hw + 0.012, 0.035, L / 2 + 0.012))
    m.add(part, sill.bevel(0.01, 2, 30), WHITE, "dark", tag="cab")
    for s in (-1, 1):
        body.prism(
            [(z0, y0 + 0.04), (zf(y0), y0 + 0.04), (zf(yb), yb), (z0, yb)],
            "x",
            X(s * hw - 0.035) if s > 0 else X(-hw),
            X(hw) if s > 0 else X(-hw + 0.035),
        )
    body.prism(
        [(z0, y0 + 0.04), (z0 + 0.035, y0 + 0.04), (z0 + 0.035, yb), (z0, yb)],
        "x",
        X(-hw + 0.03),
        X(hw - 0.03),
    )
    body.prism(
        [(zf(y0) - 0.035, y0 + 0.04), (zf(y0), y0 + 0.04), (zf(yb), yb), (zf(yb) - 0.035, yb)],
        "x",
        X(-hw + 0.03),
        X(hw - 0.03),
    )
    # The belt rail round the waist.
    for s in (-1, 1):
        bar(
            body,
            (X(s * (hw + 0.004)), yb, z0 - 0.004),
            (X(s * (hw + 0.004)), yb, zf(yb) + 0.004),
            0.05,
            0.02,
            (s, 0, 0),
        )
    bar(body, (X(-hw), yb, z0 - 0.004), (X(hw), yb, z0 - 0.004), 0.05, 0.02, (0, 0, -1))
    bar(body, (X(-hw), yb, zf(yb) + 0.004), (X(hw), yb, zf(yb) + 0.004), 0.05, 0.02, (0, 0, 1))
    # The four posts.
    for s in (-1, 1):
        for rear in (True, False):

            def at(y, s=s, rear=rear):
                return V((X(s * (hw - post)), y, z0 + post if rear else zf(y) - post))

            secs = []
            for y in (yb, yr):
                c = at(y)
                secs.append(
                    [
                        c + V((dx, 0, dz))
                        for dx, dz in ((-post, -post), (post, -post), (post, post), (-post, post))
                    ]
                )
            body.loft(secs)
    m.add(part, body.bevel(0.012, 2, 30), WHITE, sp.get("slot", "paint"), "cab", tag="cab")
    # The roof: a slab with a visor over the windscreen.
    zt = zf(yr)
    roof = Geo().prism(
        [
            (z0 - o, yr),
            (zt + o + 0.07, yr),
            (zt + o + 0.09, yr + 0.03),
            (zt - 0.10, y1),
            (z0 + 0.08, y1),
            (z0 - o, yr + 0.05),
        ],
        "x",
        X(-hw - o),
        X(hw + o),
    )
    m.add(part, roof.bevel(0.018, 2, 30), WHITE, sp.get("slot", "paint"), "roof", tag="cab")
    top = Geo().box((cx, y1 + 0.008, (z0 + zt) / 2), (hw - 0.10, 0.012, (zt - z0) / 2 - 0.16))
    top.box(
        (cx, y1 + 0.045, z0 + 0.30 * (zt - z0)), (hw * 0.55, 0.045, (zt - z0) * 0.22)
    )  # the air conditioner
    m.add(part, top.bevel(0.012, 2, 30), WHITE, "dark", tag="cab")
    liner = Geo().box(
        (cx, yr - 0.012, (z0 + zt) / 2), (hw - 2 * post, 0.012, (zt - z0) / 2 - 2 * post)
    )
    m.add(part, liner, "#c9c6bd", "baked", tag="cab")
    # Glass and gaskets.
    glass, gasket = Geo(), Geo()
    ga, gb = yb + 0.035, yr - 0.03
    for s in (-1, 1):
        x = X(s * (hw - post))
        cs = [
            (x, ga, z0 + 2 * post),
            (x, ga, zf(ga) - 2 * post),
            (x, gb, zf(gb) - 2 * post),
            (x, gb, z0 + 2 * post),
        ]
        window(glass, gasket, cs if s > 0 else cs[::-1], (s, 0, 0))
    xs = hw - 2 * post
    window(
        glass,
        gasket,
        [
            (X(-xs), ga, z0 + post),
            (X(xs), ga, z0 + post),
            (X(xs), gb, z0 + post),
            (X(-xs), gb, z0 + post),
        ][::-1],
        (0, 0, -1),
    )
    fn = V((0, rake, yr - y0)).normalized()
    window(
        glass,
        gasket,
        [
            (X(-xs), ga, zf(ga) - post),
            (X(xs), ga, zf(ga) - post),
            (X(xs), gb, zf(gb) - post),
            (X(-xs), gb, zf(gb) - post),
        ],
        fn,
    )
    m.add(part, glass, WHITE, "glass", tag="cab", ao=0.3)
    m.add(part, gasket, WHITE, "dark", tag="cab")
    # The door: its seams, hinges, handle and the bar across its glass; grab handles beside it.
    d = door
    xd = X(d * (hw + 0.002))
    zd0, zd1 = z0 + 2 * post + 0.02, zf(yb) - 2 * post - 0.02
    trim = Geo()
    for z in (zd0, zd1):
        bar(trim, (xd, y0 + 0.07, z), (xd, yb - 0.03, z), 0.008, 0.006, (d, 0, 0))
    bar(trim, (xd, y0 + 0.07, zd0), (xd, y0 + 0.07, zd1), 0.008, 0.006, (d, 0, 0))
    ym = ga + 0.42 * (gb - ga)
    bar(
        trim,
        (X(d * (hw - post + 0.01)), ym, z0 + 2 * post),
        (X(d * (hw - post + 0.01)), ym, zf(ym) - 2 * post),
        0.035,
        0.02,
        (d, 0, 0),
    )
    for y in (yb + 0.22 * (yr - yb), yb + 0.80 * (yr - yb), y0 + 0.5 * (yb - y0)):
        trim.cyl(
            (X(d * (hw + 0.02)), y - 0.05, z0 + 0.03),
            (X(d * (hw + 0.02)), y + 0.05, z0 + 0.03),
            0.016,
            n=10,
        )
    for z in (z0 + post, zf(ym) - post):
        trim.sweep(
            [
                (X(d * (hw - 0.01)), yb + 0.12, z),
                (X(d * (hw + 0.06)), yb + 0.12, z),
                (X(d * (hw + 0.06)), yb + 0.62, z),
                (X(d * (hw - 0.01)), yb + 0.62, z),
            ],
            0.012,
            n=8,
            fillet=0.04,
        )
    # The wiper, parked across the windscreen's foot.
    wy = ga + 0.05
    trim.sweep(
        [
            (X(0.0), ga - 0.03, zf(ga) - post + 0.03),
            (X(0.0), wy + 0.02, zf(wy) - post + 0.035),
            (X(xs * 0.75), wy + 0.06, zf(wy) - post + 0.03),
        ],
        0.006,
        n=6,
    )
    bar(
        trim,
        (X(xs * 0.30), wy + 0.045, zf(wy) - post + 0.02),
        (X(xs * 0.95), wy + 0.07, zf(wy) - post + 0.02),
        0.02,
        0.012,
        fn,
    )
    m.add(part, trim.bevel(0.002, 1, 40), WHITE, "dark", tag="cab")
    handle = Geo()
    bar(
        handle,
        (X(d * (hw + 0.022)), yb - 0.09, zd1 - 0.16),
        (X(d * (hw + 0.022)), yb - 0.09, zd1 - 0.04),
        0.03,
        0.016,
        (d, 0, 0),
    )
    bolt_row(
        handle,
        (X(d * (hw + 0.004)), yb - 0.09, zd1 - 0.17),
        (X(d * (hw + 0.004)), yb - 0.09, zd1 - 0.03),
        2,
        (d, 0, 0),
        r=0.012,
        h=0.014,
    )
    m.add(part, handle.bevel(0.004, 1, 40), "#b9bdc2", "baked", tag="cab")
    _inside(m, sp, cx, z0, zf, y0, yb, yr, hw, post)


def _inside(m, sp, cx, z0, zf, y0, yb, yr, hw, post):
    """The floor, the seat and the controls, about the driver's eye."""
    part = sp["part"]
    eye = V(sp.get("eye") or (cx, y0 + 1.21, z0 + 0.53 * (zf(y0) - z0)))
    ex, ey, ez = eye
    m.part("cab_inside", (0.0, 0.0, 0.0), part)
    fy = max(y0 + 0.03, ey - 1.15)  # where the sitting figure's heels rest
    floor = Geo().box(
        (cx, (y0 + fy) / 2 + 0.02, (z0 + zf(y0)) / 2),
        (hw - 0.05, (fy - y0) / 2 + 0.02, (zf(y0) - z0) / 2 - 0.05),
    )
    m.add("cab_inside", floor.bevel(0.006, 1, 30), WHITE, "dark", tag="cab_inside")
    # The seat: its pedestal stands on the floor, the rest rides the seat's spring.
    seat_y = ey - 0.80  # the cushion's top
    sz = ez - 0.02
    ped = Geo().box(
        (ex, (fy + seat_y - 0.16) / 2, sz), (0.19, max(0.01, (seat_y - 0.16 - fy) / 2), 0.20)
    )
    for i in range(4):
        y = seat_y - 0.15 + i * 0.025
        ped.box((ex, y, sz), (0.205 - 0.01 * (i % 2), 0.01, 0.215 - 0.01 * (i % 2)))
    m.add("cab_inside", ped.bevel(0.006, 1, 30), WHITE, "dark", tag="cab_inside")
    m.part("cab_seat_sprung", (ex, ey - 0.91, ez + 0.08), part)
    seat = Geo().box((ex, seat_y - 0.05, sz + 0.03), (0.245, 0.05, 0.25))
    back = (
        Geo()
        .box((ex, seat_y + 0.30, ez - 0.27), (0.235, 0.30, 0.05))
        .turn((1, 0, 0), -7, (ex, seat_y, ez - 0.27))
    )
    head = Geo().box((ex, ey - 0.02, ez - 0.31), (0.13, 0.085, 0.04))
    for g in (seat, back, head):
        g.bevel(0.035, 3, 30)
    seat.merge(back).merge(head)
    m.add("cab_seat_sprung", seat, FABRIC, "baked", tag="cab_inside")
    arms = Geo()
    for s in (-1, 1):
        arms.box((ex + s * 0.285, seat_y + 0.20, sz + 0.02), (0.035, 0.022, 0.17))
        arms.box((ex + s * 0.285, seat_y + 0.09, ez - 0.20), (0.02, 0.11, 0.03))
        arms.cyl(
            (ex + s * 0.07, seat_y + 0.57, ez - 0.31),
            (ex + s * 0.07, ey - 0.10, ez - 0.31),
            0.008,
            n=8,
        )
    m.add("cab_seat_sprung", arms.bevel(0.012, 2, 30), WHITE, "dark", tag="cab_inside")
    # The consoles beside the seat and the dash at the windscreen's foot.
    con = Geo()
    wall = hw - 0.045  # inside the side panels, which a narrow cab has nearer than the consoles
    for s in (-1, 1):
        con.prism(
            [
                (ez - 0.30, fy),
                (ez + 0.50, fy),
                (ez + 0.50, ey - 0.62),
                (ez + 0.36, ey - 0.56),
                (ez - 0.30, ey - 0.66),
            ],
            "x",
            ex + 0.27 if s > 0 else max(ex - 0.45, cx - wall),
            min(ex + 0.45, cx + wall) if s > 0 else ex - 0.27,
        )
    zd = zf(yb) - 2 * post
    con.prism(
        [
            (zd - 0.22, fy),
            (zd, fy),
            (zd, yb - 0.02),
            (zd - 0.10, yb + 0.02),
            (zd - 0.22, yb - 0.18),
        ],
        "x",
        ex - 0.24,
        ex + 0.24,
    )
    m.add("cab_inside", con.bevel(0.015, 2, 30), PLASTIC, "baked", tag="cab_inside")
    # A monitor on the right front post and the gauges on the dash.
    mon = (
        Geo()
        .box((ex - hw + post + 0.14, ey - 0.28, zd - 0.06), (0.11, 0.075, 0.015))
        .turn((0, 1, 0), 28, (ex - hw + post + 0.14, ey - 0.28, zd - 0.06))
    )
    mon.cyl(
        (ex - hw + post + 0.14, ey - 0.36, zd - 0.05),
        (ex - hw + post + 0.14, yb - 0.02, zd - 0.05),
        0.012,
        n=8,
    )
    m.add("cab_inside", mon.bevel(0.006, 1, 30), WHITE, "dark", tag="cab_inside")
    scr = (
        Geo()
        .box((ex - hw + post + 0.14, ey - 0.28, zd - 0.077), (0.095, 0.06, 0.002))
        .turn((0, 1, 0), 28, (ex - hw + post + 0.14, ey - 0.28, zd - 0.06))
    )
    scr.box((ex, yb - 0.085, zd - 0.168), (0.18, 0.06, 0.003)).turn((1, 0, 0), 0, (0, 0, 0))
    m.add("cab_inside", scr, SCREEN, "baked", tag="cab_inside", ao=0.2)
    # Pedals on the floor ahead of the seat.
    ped2 = Geo()
    for dx in (-0.17, 0.05):
        ped2.box((ex + dx, fy + 0.08, ez + 0.76), (0.045, 0.006, 0.075)).turn(
            (1, 0, 0), 0, (0, 0, 0)
        )
        ped2.cyl((ex + dx, fy, ez + 0.80), (ex + dx, fy + 0.08, ez + 0.78), 0.01, n=6)
    m.add("cab_inside", ped2, WHITE, "dark", tag="cab_inside")
    kind = sp.get("controls", "levers")
    # The levers the driver's hands hold. The pivots and the marks are the game's dozer's tiller
    # and blade stick, laid off its eye (the example pack's dozer.mesh and crawler_dozer.toml).
    holds = {
        "cab_lever_l": (
            (0.36, -0.542, 0.298),
            {
                "grip": (0.0, 0.113, 0.009),
                "grip_back": (0.091, 0.121, -0.032),
                "grip_thumb": (0.011, 0.172, -0.001),
                "grip_up": (0.0, 0.212, 0.027),
            },
        ),
        "cab_lever_r": (
            (-0.36, -0.542, 0.258),
            {
                "grip": (-0.01, 0.117, 0.012),
                "grip_back": (-0.1, 0.114, -0.032),
                "grip_thumb": (-0.028, 0.174, 0.003),
                "grip_up": (-0.024, 0.214, 0.032),
            },
        ),
    }
    for name, (off, marks) in holds.items():
        p = eye + V(off)
        m.part(name, p, part)
        lever = Geo().cyl(p - V((0, 0.03, 0)), p + V((0, 0.075, 0)), 0.011, n=10)
        lever.lathe(
            [(0.026, 0.0), (0.03, 0.012), (0.03, 0.03), (0.018, 0.04)],
            p - V((0, 0.03, 0)),
            (0, 1, 0),
            n=14,
        )  # the boot
        m.add(name, lever, WHITE, "dark", tag="cab_inside")
        g = V(marks["grip"])
        up = (V(marks["grip_up"]) - g).normalized()
        grip = Geo().lathe(
            [
                (0.014, -0.05),
                (0.02, -0.04),
                (0.021, 0.03),
                (0.024, 0.045),
                (0.022, 0.07),
                (0.012, 0.082),
            ],
            p + g,
            up,
            n=14,
        )
        if kind == "joysticks":
            grip.box(p + g + up * 0.06 + V((0, 0, 0.012)), (0.012, 0.012, 0.008))
        m.add(name, grip, "#26282c", "baked", tag="cab_inside")
        for mark, q in marks.items():
            m.part(f"{name}_{mark}", p + V(q), name)
    if kind == "wheel":
        # A steering column and wheel ahead of the seat.
        hub = V((ex, ey - 0.42, ez + 0.48))
        ax = V((0, 0.55, -0.83)).normalized()
        col = Geo().cyl(hub - ax * 0.55, hub, 0.03, n=12)
        col.box(hub - ax * 0.10, (0.05, 0.035, 0.07))
        m.add("cab_inside", col, WHITE, "dark", tag="cab_inside")
        m.part("cab_wheel", hub, part)
        rim_r = 0.20
        wheel = Geo()
        r, u, _f = frame_of(ax)
        import math

        ringp = [
            hub + rim_r * (math.cos(a) * r + math.sin(a) * u)
            for a in [2 * math.pi * i / 28 for i in range(29)]
        ]
        wheel.sweep(ringp, 0.014, n=8, cap=False)
        for a in (math.radians(90), math.radians(210), math.radians(330)):
            wheel.sweep(
                [hub + ax * 0.0, hub + rim_r * (math.cos(a) * r + math.sin(a) * u)], 0.011, n=6
            )
        wheel.cyl(hub - ax * 0.02, hub + ax * 0.025, 0.045, n=14)
        m.add("cab_wheel", wheel, "#26282c", "baked", tag="cab_inside")
        m.part("cab_wheel_axis", hub + ax * 0.1, "cab_wheel")
