"""A crawler undercarriage: track frames, rollers, idler, sprocket and belt shoes on a rig path.

The belt's loop is the outline of the convex hull of its wheels (each grown by half a shoe), seen
from the side in the model's (forward, up) plane. Shoes are spaced one pitch apart along it, each
a part at its rest place, its +z along the loop and its +y out of it, so the rig's [[track]] rows
carry them round by the belt's travel. The loop runs clockwise seen from the left (+x): forward
along the top, back along the bottom, the way a belt moves while the machine drives forward.
"""

import math

import geom as g
from geom import box


class Track:
    """Undercarriage layout. Positions are (z, y) in the item's frame; x is the belt's middle."""

    def __init__(
        self,
        x,
        shoe_w,
        pitch,
        shoe_t,
        grouser,
        sprocket,
        idler,
        rollers,
        carriers=(),
        frame_colour="#2b2c2e",
        shoe_colour="#3a3b3d",
        wheel_colour="#3d3f42",
    ):
        self.x, self.shoe_w, self.pitch, self.shoe_t, self.grouser = (
            x,
            shoe_w,
            pitch,
            shoe_t,
            grouser,
        )
        self.sprocket = sprocket  # (z, y, r)
        self.idler = idler  # (z, y, r)
        self.rollers = rollers  # [(z, y, r)] bottom rollers
        self.carriers = carriers  # [(z, y, r)] top rollers
        self.frame_colour, self.shoe_colour, self.wheel_colour = (
            frame_colour,
            shoe_colour,
            wheel_colour,
        )

    def loop(self):
        """The pin line: (z, y) points, clockwise seen from +x, and its length."""
        pts = []
        grow = self.shoe_t / 2
        for z, y, r in [self.sprocket, self.idler, *self.rollers, *self.carriers]:
            for i in range(96):
                a = 2 * math.pi * i / 96
                pts.append((z + (r + grow) * math.cos(a), y + (r + grow) * math.sin(a)))
        hull = _hull2(pts)  # CCW in (z, y)
        # Seen from +x (looking toward -x) the z axis points left, so CCW in (z, y) reads clockwise
        # in (forward, up) on the page; the game's (forward, up) is (z, y). We want: top run toward
        # +z, bottom toward -z. CCW in (z, y) goes +z along the bottom, so reverse it.
        hull.reverse()
        # Drop near-duplicate points on straight runs, keeping the arcs.
        out = []
        for p in hull:
            if not out or math.hypot(p[0] - out[-1][0], p[1] - out[-1][1]) > 0.02:
                out.append(p)
        if math.hypot(out[0][0] - out[-1][0], out[0][1] - out[-1][1]) < 0.02:
            out.pop()
        L = sum(
            math.hypot(
                out[(i + 1) % len(out)][0] - out[i][0], out[(i + 1) % len(out)][1] - out[i][1]
            )
            for i in range(len(out))
        )
        return out, L

    def at(self, loop, s):
        """Point and unit tangent at arclength s along the loop."""
        L = 0.0
        n = len(loop)
        for i in range(n):
            a, b = loop[i], loop[(i + 1) % n]
            seg = math.hypot(b[0] - a[0], b[1] - a[1])
            if L + seg >= s:
                t = (s - L) / seg
                return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), (
                    (b[0] - a[0]) / seg,
                    (b[1] - a[1]) / seg,
                )
            L += seg
        return loop[0], (1.0, 0.0)


def _hull2(pts):
    pts = sorted(set((round(x, 5), round(y, 5)) for x, y in pts))

    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and cross(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and cross(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def build(
    model,
    t,
    hull_part="body",
    frame_points=None,
    roller_guard=True,
    sprocket_teeth=22,
    prefix="uc",
    style="single",
):
    """Add both sides' frames, wheels and shoes to the model. Returns the rig rows (path, track,
    wheel) and the loop's length. style names the shoe the Blender pass builds: "single" grouser,
    "triple" grouser or "rubber" pad."""
    loop, L = t.loop()
    n = max(8, round(L / t.pitch))
    pitch = L / n
    body = model[hull_part]
    body.spec(
        "track",
        prefix=prefix,
        x=t.x,
        shoe_w=t.shoe_w,
        pitch=pitch,
        shoe_t=t.shoe_t,
        grouser=t.grouser,
        sprocket=t.sprocket,
        idler=t.idler,
        rollers=t.rollers,
        carriers=t.carriers,
        teeth=sprocket_teeth,
        shoes=n,
        style=style,
        roller_guard=roller_guard,
        frame_points=frame_points,
        frame_colour=t.frame_colour,
        shoe_colour=t.shoe_colour,
        wheel_colour=t.wheel_colour,
    )
    with g.tagged("track"):
        rig_track, rig_wheel = _blockout(
            model, t, hull_part, frame_points, roller_guard, sprocket_teeth, prefix, loop, n, pitch
        )
    rig = {
        "path": {"points": [[round(z, 5), round(y, 5)] for z, y in loop]},
        "track": rig_track,
        "wheel": rig_wheel,
    }
    return rig, L, n, pitch


def _blockout(
    model, t, hull_part, frame_points, roller_guard, sprocket_teeth, prefix, loop, n, pitch
):
    body = model[hull_part]
    rig_track, rig_wheel = [], []
    for side in (1, -1):
        tag = "l" if side > 0 else "r"
        x = side * t.x
        # Track roller frame: a box beam inside the belt between the idler and the sprocket.
        zf, zr = t.idler[0], t.rollers[-1][0] if t.rollers else t.sprocket[0]
        ybot = min(y for _, y, _ in t.rollers) if t.rollers else t.idler[1]
        frame_pts = frame_points or [
            (zf - 0.1, t.idler[1] + 0.05),
            (zf - 0.1, ybot + 0.02),
            (zr, ybot + 0.02),
            (zr, t.idler[1] + 0.12),
        ]
        body.add(g.side_prism(frame_pts, x - t.shoe_w * 0.32, x + t.shoe_w * 0.32), t.frame_colour)
        if roller_guard and t.rollers:
            body.add(
                box(
                    (0.012, 0.09, (t.rollers[0][0] - t.rollers[-1][0]) / 2 + 0.12),
                    (
                        x + side * (t.shoe_w * 0.36),
                        ybot + 0.06,
                        (t.rollers[0][0] + t.rollers[-1][0]) / 2,
                    ),
                ),
                t.frame_colour,
            )
        # Wheels: each its own part, spun by the rig.
        wheels = [("sprocket", t.sprocket, True), ("idler", t.idler, False)]
        wheels += [(f"roller{i + 1}", r, False) for i, r in enumerate(t.rollers)]
        wheels += [(f"carrier{i + 1}", r, False) for i, r in enumerate(t.carriers)]
        for nm, (z, y, r), sprocket in wheels:
            name = f"{prefix}_{nm}_{tag}"
            wp = model.part(name, (x, y, z), hull_part)
            if sprocket:
                hub = g.lathe(
                    [(r * 0.62, -t.shoe_w * 0.45), (r * 0.62, t.shoe_w * 0.45)], (x, y, z), "x", 24
                )
                wp.add(hub, t.wheel_colour)
                for k in range(sprocket_teeth):
                    a = 2 * math.pi * k / sprocket_teeth
                    s = math.sin(a)
                    pts = []
                    for rr, half in ((r * 0.80, 0.55), (r * 1.02, 0.25)):
                        for dw in (-1, 1):
                            aa = a + dw * half * math.pi / sprocket_teeth
                            for dx in (-0.06, 0.06):
                                pts.append((x + dx, y + rr * math.sin(aa), z + rr * math.cos(aa)))
                    wp.add(g.hull(pts), "#222325")
                # The final drive housing behind it, on the hull side.
                body.add(
                    g.lathe(
                        [(r * 0.75, -0.25), (r * 0.75, 0.0)],
                        (x - side * (t.shoe_w * 0.5 + 0.0), y, z),
                        "x",
                        24,
                    )
                    if side > 0
                    else g.lathe(
                        [(r * 0.75, 0.0), (r * 0.75, 0.25)], (x + t.shoe_w * 0.5, y, z), "x", 24
                    ),
                    "#2a2b2d",
                )
            else:
                prof = [
                    (r * 0.55, -t.shoe_w * 0.42),
                    (r * 0.98, -t.shoe_w * 0.40),
                    (r, -t.shoe_w * 0.30),
                    (r * 0.80, -t.shoe_w * 0.22),
                    (r * 0.80, t.shoe_w * 0.22),
                    (r, t.shoe_w * 0.30),
                    (r * 0.98, t.shoe_w * 0.40),
                    (r * 0.55, t.shoe_w * 0.42),
                ]
                wp.add(g.lathe(prof, (x, y, z), "x", 24, smooth=False), t.wheel_colour)
            rig_wheel.append(
                {
                    "node": name,
                    "side": side,
                    "radius_m": round(r + t.shoe_t / 2, 4),
                    "carrier": nm.startswith("carrier"),
                }
            )
        # Shoes.
        for i in range(n):
            s = i * pitch
            (pz, py), (tz, ty) = t.at(loop, s)
            name = f"{prefix}_shoe_{tag}{i:02d}"
            # Frame: +z along the loop (tz, ty), +y out of the loop (to the right of travel seen from +x).
            fz = (0.0, ty, tz)
            # The loop is clockwise with z to the right and y up, so its outside is on the left of
            # the travel: the tangent (tz, ty) turned +90 degrees, (z, y) = (-ty, tz).
            outward = (0.0, tz, -ty)
            xa = g.cross(outward, fz)
            rot = (
                (xa[0], outward[0], fz[0]),
                (xa[1], outward[1], fz[1]),
                (xa[2], outward[2], fz[2]),
            )
            sp = model.part(name, (x, py, pz), hull_part, rot=rot)
            hw = t.shoe_w / 2
            plate = box((hw, t.shoe_t * 0.25, pitch * 0.47), (0, 0, 0))
            grouser = box(
                (hw, t.grouser / 2, 0.022),
                (0, t.shoe_t * 0.25 + t.grouser / 2, -pitch * 0.18),
                chamfer=0.006,
            )
            link = box((0.045, t.shoe_t * 0.35, pitch * 0.5), (0, -t.shoe_t * 0.4, 0))
            mesh = (
                plate
                + grouser
                + link.moved((t.shoe_w * 0.22, 0, 0))
                + link.moved((-t.shoe_w * 0.22, 0, 0))
            )
            sp.add(mesh.turned(rot).moved((x, py, pz)), t.shoe_colour)
            rig_track.append({"node": name, "side": side, "phase_m": round(s, 5)})
    return rig_track, rig_wheel
