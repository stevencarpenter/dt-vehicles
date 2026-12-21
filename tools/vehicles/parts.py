"""Shared machine parts built from geom.py: wheels, lamps, mirrors, rails, hydraulic cylinders.

Every function takes positions in the item's frame (+x left, +y up, +z forward, metres) and adds
meshes to a part of the model. Colours are sRGB hex.
"""

import math

from geom import (
    Part,
    add,
    block,
    box,
    cylinder,
    disc_x,
    flat_poly,
    lathe,
    length,
    look_matrix,
    mul,
    norm,
    rail,
    rim,
    sub,
    tagged,
    tyre,
)

BLACK = "#1b1c1e"
TYRE = "#1f2023"
STEEL = "#4a4d52"
DARK_STEEL = "#2c2e31"
CHROME = "#b8bcc2"
GLASS = "#25323d"
LAMP = "#f4f1e4"
AMBER = "#f08a12"
RED_LAMP = "#c0171b"
HYD_ROD = "#d9dcdf"


def wheel(
    model,
    name,
    center,
    side,
    radius,
    width,
    rim_radius,
    parent="body",
    dual=False,
    lugs=22,
    lug_depth=0.035,
    rim_colour="#c9c9c4",
    hub_colour=DARK_STEEL,
    dual_gap=0.03,
    style="earthmover",
):
    """A road wheel part: tyre (or a dual pair), rim and hub, its pivot at the wheel's centre.
    side is +1 for a left wheel (dish facing +x), -1 for a right one. style names the tread the
    Blender pass cuts: "earthmover", "traction", "steer" or "drive"."""
    p = model.part(name, center, parent)
    p.spec(
        "wheel",
        center=center,
        side=side,
        radius=radius,
        width=width,
        rim_radius=rim_radius,
        dual=dual,
        dual_gap=dual_gap,
        lugs=lugs,
        lug_depth=lug_depth,
        rim_colour=rim_colour,
        hub_colour=hub_colour,
        style=style,
    )
    with tagged("wheel"):
        _wheel_blockout(
            p,
            center,
            side,
            radius,
            width,
            rim_radius,
            dual,
            lugs,
            lug_depth,
            rim_colour,
            hub_colour,
            dual_gap,
        )
    return p


def _wheel_blockout(
    p,
    center,
    side,
    radius,
    width,
    rim_radius,
    dual,
    lugs,
    lug_depth,
    rim_colour,
    hub_colour,
    dual_gap,
):
    cx, cy, cz = center
    tyres = [cx]
    tw = width
    if dual:
        tw = (width - dual_gap) / 2
        tyres = [cx - (tw + dual_gap) / 2, cx + (tw + dual_gap) / 2]
    for tx in tyres:
        p.add(
            tyre((tx, cy, cz), radius, tw, rim_radius, lugs=lugs, lug_depth=lug_depth),
            TYRE,
            "rubber",
        )
        p.add(rim((tx, cy, cz), rim_radius, tw * 0.96, side), rim_colour, "baked")
    # The hub, its cap and the wheel nuts on the outer face.
    face = cx + side * width * 0.5 * 0.55
    p.add(
        lathe(
            [
                (rim_radius * 0.36, face - side * 0.02 if side < 0 else face - 0.02),
                (rim_radius * 0.36, face + 0.02),
            ]
            if side > 0
            else [(rim_radius * 0.36, face - 0.02), (rim_radius * 0.36, face + 0.02)],
            (0, cy, cz),
            "x",
            20,
            smooth=False,
        ),
        hub_colour,
    )
    cap_t0, cap_t1 = (face, face + 0.09) if side > 0 else (face - 0.09, face)
    p.add(
        lathe(
            [(rim_radius * 0.20, cap_t0), (rim_radius * 0.16, cap_t1)],
            (0, cy, cz),
            "x",
            16,
            smooth=True,
        ),
        hub_colour,
    )
    for i in range(10):
        a = 2 * math.pi * i / 10
        y, z = cy + rim_radius * 0.27 * math.cos(a), cz + rim_radius * 0.27 * math.sin(a)
        t0, t1 = (face + 0.02, face + 0.05) if side > 0 else (face - 0.05, face - 0.02)
        p.add(disc_x((0.5 * (t0 + t1), y, z), 0.018, t1 - t0, 6, smooth=False), CHROME)
    return p


def lamp_round(part, center, aim, r=0.09, depth=0.06, lens=LAMP, slot="lamp", body=BLACK):
    """A round lamp: a housing and a lens facing aim."""
    aim = norm(aim)
    back = sub(center, mul(aim, depth))
    part.spec(
        "lamp_round", center=center, aim=aim, r=r, depth=depth, lens=lens, slot=slot, body=body
    )
    with tagged("lamp_round"):
        part.add(cylinder(back, center, r * 1.12, 16, smooth=False), body)
        part.add(cylinder(center, add(center, mul(aim, 0.012)), r, 16, smooth=True), lens, slot)


def lamp_box(part, center, half, lens=LAMP, slot="lamp", body=BLACK, aim=(0, 0, 1)):
    """A rectangular lamp: a black housing with a lens on the aim side (aim along an axis)."""
    part.spec("lamp_box", center=center, half=half, aim=aim, lens=lens, slot=slot, body=body)
    ax = max(range(3), key=lambda i: abs(aim[i]))
    sgn = 1 if aim[ax] > 0 else -1
    lh = list(half)
    lh[ax] = 0.006
    lc = list(center)
    lc[ax] += sgn * (half[ax] + 0.004)
    lh = [v * 0.85 if i != ax else v for i, v in enumerate(lh)]
    with tagged("lamp_box"):
        part.add(box(half, center, chamfer=0.006), body)
        part.add(box(tuple(lh), tuple(lc)), lens, slot)


def mirror(part, arm_from, head, half=(0.03, 0.2, 0.11), facing=(0, 0, -1)):
    """A west-coast mirror: a bracket bar from the cab to a black head with mirror glass."""
    part.spec("mirror", arm_from=arm_from, head=head, half=half, facing=facing)
    hx, hy, hz = half
    if abs(facing[2]) > 0.5:
        glass = box((hx * 0.8, hy * 0.88, 0.004), add(head, (0, 0, facing[2] * (hz + 0.003))))
    else:
        glass = box((0.004, hy * 0.88, hz * 0.8), add(head, (facing[0] * (hx + 0.003), 0, 0)))
    with tagged("mirror"):
        part.add(rail([arm_from, head], 0.014, 8), BLACK)
        part.add(box(half, head, chamfer=0.01), BLACK)
        part.add(glass, "#9fb4c4", "mirror")


def handrail(part, points, r=0.016, colour="#e6b31e"):
    part.spec("handrail", points=points, r=r, colour=colour)
    part.add(rail(points, r, 8), colour, tag="handrail")


def ladder(part, x, z, y0, y1, half_w=0.22, rungs=4, colour=BLACK, facing=1):
    """A step ladder at x, z from y0 to y1, its rungs across z."""
    part.spec(
        "ladder", x=x, z=z, y0=y0, y1=y1, half_w=half_w, rungs=rungs, colour=colour, facing=facing
    )
    with tagged("ladder"):
        for side in (-1, 1):
            part.add(
                box((0.012, (y1 - y0) / 2, 0.025), (x, (y0 + y1) / 2, z + side * half_w)), colour
            )
        for i in range(rungs):
            y = y0 + (y1 - y0) * (i + 0.5) / rungs
            part.add(box((0.10, 0.012, half_w), (x + facing * 0.08, y, z), chamfer=0.003), colour)
            part.add(box((0.012, 0.012, half_w), (x, y, z)), colour)


def cylinder_parts(
    model,
    prefix,
    base_at,
    end_at,
    base_parent,
    end_parent,
    bore,
    rod,
    barrel_len,
    colour=DARK_STEEL,
    rod_colour=HYD_ROD,
):
    """The four parts of a rig [[cylinder]]: empties at the two pins, a barrel modelled along its
    own +z from the base pin and a shaft along its own +z from the end pin, both turned to their
    rest line so the GLB shows them in place. Returns the rig row."""
    model.part(prefix + "_base", base_at, base_parent)
    model.part(prefix + "_end", end_at, end_parent)
    d = sub(end_at, base_at)
    L = length(d)
    to_end = look_matrix(d)
    to_base = look_matrix(mul(d, -1.0))
    b = model.part(prefix + "_barrel", base_at, prefix + "_base", rot=to_end)
    s = model.part(prefix + "_shaft", end_at, prefix + "_end", rot=to_base)
    # Modelled in the item's frame at rest along the real line (the packer stores them in the
    # parts' turned frames, so in the part's own frame they run along +z).
    u = norm(d)
    eye = bore * 0.55
    shaft_len = max(L - barrel_len * 0.6, 0.15)
    b.spec(
        "cylinder",
        prefix=prefix,
        base_at=base_at,
        end_at=end_at,
        base_part=base_parent,
        end_part=end_parent,
        bore=bore,
        rod=rod,
        barrel_len=barrel_len,
        shaft_len=shaft_len,
        colour=colour,
        rod_colour=rod_colour,
    )
    with tagged("cylinder"):
        b.add(cylinder(base_at, add(base_at, mul(u, barrel_len)), bore / 2, 16), colour)
        b.add(
            cylinder(
                add(base_at, mul(u, barrel_len - 0.03)),
                add(base_at, mul(u, barrel_len)),
                bore / 2 * 1.12,
                16,
            ),
            colour,
        )
        b.add(_eye(base_at, eye, bore * 0.9), colour)
        s.add(cylinder(end_at, sub(end_at, mul(u, shaft_len)), rod / 2, 12), rod_colour)
        s.add(_eye(end_at, eye, rod * 1.2), colour)
    return {
        "base": prefix + "_base",
        "end": prefix + "_end",
        "barrel": prefix + "_barrel",
        "shaft": prefix + "_shaft",
        "barrel_length_m": round(barrel_len, 4),
        "pin_axis": [1.0, 0.0, 0.0],
    }


def _eye(at, r, width):
    return disc_x(at, r, width, 12, smooth=False)


def beacon(part, at, r=0.075, h=0.12):
    part.spec("beacon", at=at, r=r, h=h)
    with tagged("beacon"):
        part.add(cylinder(at, add(at, (0, 0.03, 0)), r * 1.15, 16, smooth=False), BLACK)
        part.add(
            lathe([(r, 0.03), (r * 0.9, h), (r * 0.25, h + 0.02)], at, "y", 16, smooth=True),
            AMBER,
            "beacon",
        )


def rops_cab(
    part,
    z0,
    z1,
    y0,
    y1,
    hw,
    colour,
    glass=GLASS,
    post=0.06,
    slot="paint",
    front_rake=0.0,
    roof_overhang=0.06,
    dx=0.0,
    controls="levers",
    door=1,
):
    """A ROPS cab: four posts, a roof with a small overhang, dark glass on every side and a floor
    plate. z0 is the rear, z1 the front; front_rake moves the front glass's top back by that much;
    dx moves the whole cab across. controls ("levers", "wheel" or "joysticks") and door (+1 left,
    -1 right) tell the Blender pass what to build inside it and where its door is."""
    part.spec(
        "rops_cab",
        z0=z0,
        z1=z1,
        y0=y0,
        y1=y1,
        hw=hw,
        colour=colour,
        slot=slot,
        front_rake=front_rake,
        roof_overhang=roof_overhang,
        dx=dx,
        controls=controls,
        door=door,
    )
    tmp = Part("tmp", (0.0, 0.0, 0.0), None)
    _cab_blockout(tmp, z0, z1, y0, y1, hw, colour, glass, post, slot, front_rake, roof_overhang)
    for (pslot, area, _tag), lst in tmp.prims.items():
        for mesh, col in lst:
            part.add(mesh.moved((dx, 0.0, 0.0)), col, pslot, area, "rops_cab")


def _cab_blockout(part, z0, z1, y0, y1, hw, colour, glass, post, slot, front_rake, roof_overhang):
    part.add(box((hw + 0.02, 0.03, (z1 - z0) / 2 + 0.02), (0.0, y0, (z0 + z1) / 2)), "#2a2b2d")
    for sx in (-1, 1):
        for zz, rake in ((z0, 0.0), (z1, front_rake)):
            a = (sx * (hw - post), y0, zz - (post if zz == z1 else -post))
            b = (sx * (hw - post), y1 - 0.08, zz - (post if zz == z1 else -post) - rake)
            part.add(
                block(
                    [add(a, (dx, 0, dz)) for dx in (-post, post) for dz in (-post, post)]
                    + [add(b, (dx, 0, dz)) for dx in (-post, post) for dz in (-post, post)]
                ),
                colour,
                slot,
            )
    part.add(
        box(
            (hw + roof_overhang, 0.06, (z1 - z0) / 2 + roof_overhang + 0.02),
            (0.0, y1 - 0.02, (z0 + z1) / 2 - front_rake / 2),
            chamfer=0.03,
        ),
        colour,
        slot,
    )
    part.add(
        box(
            (hw - 0.03, 0.012, (z1 - z0) / 2 - 0.03),
            (0.0, y1 + 0.045, (z0 + z1) / 2 - front_rake / 2),
        ),
        "#1f2022",
    )
    # Glass: the sides, the rear and the raked front, each an opaque dark pane inset from the posts.
    gy0, gy1 = y0 + 0.12, y1 - 0.12
    for sx in (-1, 1):
        x = sx * (hw - post)
        pane = [
            (x, gy0, z0 + post * 2),
            (x, gy1, z0 + post * 2),
            (x, gy1, z1 - post * 2 - front_rake * 0.9),
            (x, gy0, z1 - post * 2),
        ]
        if sx < 0:
            pane.reverse()
        part.add(flat_poly(pane), glass)
        # The inside face, so the cab reads as glass from both sides.
        inner = [(p[0] - sx * 0.01, p[1], p[2]) for p in reversed(pane)]
        part.add(flat_poly(inner), glass)
    for zz, sgn, rake in ((z0 + post * 0.5, -1, 0.0), (z1 - post * 0.5, 1, front_rake)):
        pane = [
            (-(hw - post * 2), gy0, zz),
            (hw - post * 2, gy0, zz),
            (hw - post * 2, gy1, zz - rake),
            (-(hw - post * 2), gy1, zz - rake),
        ]
        if sgn < 0:
            pane.reverse()
        part.add(flat_poly(pane), glass)
        part.add(flat_poly([(p[0], p[1], p[2] - sgn * 0.01) for p in reversed(pane)]), glass)
    # Door handle and grab rails on the left (entry) side.
    part.add(box((0.012, 0.015, 0.10), (hw + 0.012, (y0 + y1) / 2, (z0 + z1) / 2)), "#bbbbbb")
    part.add(
        rail([(hw + 0.04, y0 + 0.2, z0 + 0.15), (hw + 0.04, y1 - 0.4, z0 + 0.15)], 0.016, 8),
        "#1d1e20",
    )
