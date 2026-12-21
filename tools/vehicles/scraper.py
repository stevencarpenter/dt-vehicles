"""Wheel tractor-scraper: a single-engine, open-bowl scraper of the 621 size class, 15 m3 heaped.

Figures, with their basis (published spec sheets of the 621 class; generic, not one maker's
machine):
- Empty mass about 33 t: tractor 17.5 t, gooseneck and rear frame 6.5 t, bowl 7 t, apron 1.1 t,
  ejector 1.1 t. Net power 303 kW at 2,000 rpm.
- Wheelbase 8.6 m; tread 2.70 m; 33.25R29 tyres, 2.06 m outside diameter.
- Bowl 3.02 m cutting width, 4.1 m long inside; cut depth about 0.28 m and 0.56 m raised clear
  of the ground; the ejector travels 2.5 m.
- Eight forward ratios to 55 km/h, through a torque converter. Steering 85 degrees each way on
  the articulated hitch (the real hitch reaches 90).
- The bowl is not a game [[container]]: the game's container needs a hopper body, so the bowl's
  load is not counted or sold. Loading by cutting into the bowl needs a check in play.
"""

import math

import geom as g
import parts as P
import voices as V
from geom import block, box, cylinder, lathe, plate, side_prism

MOD_ID = "dtv_scraper"
ITEM_ID = "dtv_scraper"
NAME = "Wheel tractor-scraper"
MOD_NAME = "Wheel tractor-scraper (621 class, 15 m3)"
VERSION = 2
MESH = ITEM_ID + ".mesh"
RIG = ITEM_ID + "_rig.toml"

YELLOW = "#e0a812"
DARK = "#1f2022"
FRAME_DARK = "#2b2c2e"
EDGE = "#3a3b3e"

TYRE_R, TYRE_W, RIM_R = 1.03, 0.84, 0.42
AXLE_Y = TYRE_R
TREAD = 2.70
FRONT_Z, REAR_Z = 0.0, -8.60
HITCH = (0.0, 1.35, -1.75)
TRUNNION = (0.0, 1.25, -7.00)  # the bowl's pivot on the draft arms
APRON_HINGE = (0.0, 2.05, -4.65)
EJECTOR_AT = (0.0, 1.21, -7.55)
BOWL_HW = 1.51  # inside half width: 3.02 m cutting width
ARM_X = 1.80
EDGE_Z = -3.75
BOWL_REAR = -7.90
SIDE_TOP = 2.05
FLOOR = [(EDGE_Z, 0.03), (-4.25, 0.30), (-7.60, 0.40)]  # (z, y): the cutting edge, the floor
APRON = [
    (2.05, -4.65),
    (2.22, -4.25),
    (1.95, -3.88),
    (1.25, -3.70),
    (0.42, -3.86),
]  # (y, z), hinge to lip
GOOSENECK = [(-1.75, 1.45), (-2.10, 2.30), (-2.70, 2.95), (-3.70, 2.85), (-4.10, 2.40)]  # (z, y)
CAB = dict(x0=0.20, x1=1.28, z0=-1.20, z1=0.30, y0=2.10, y1=3.60)
HOOD = dict(z0=0.35, z1=2.95, y0=1.50, y1=2.70, hw=0.75)
# Cylinder pins on the left (x > 0); the right's mirror them. (base, end)
STEER_PINS = ((0.55, 1.35, -1.05), (0.42, 1.55, -2.30))
BOWL_PINS = (
    (ARM_X - 0.05, GOOSENECK[-1][1] - 0.05, GOOSENECK[-1][0] + 0.05),
    (BOWL_HW + 0.12, 1.05, -4.30),
)
APRON_PINS = ((BOWL_HW + 0.12, SIDE_TOP - 0.10, -5.40), (BOWL_HW + 0.12, 2.30, -4.25))
# The paint areas of the detailed model (blender/detail_scraper.py), display sRGB.
PAINT_AREAS = {"bumper": [0.17, 0.17, 0.18], "roof": [0.93, 0.92, 0.88]}


def _layout():
    """The measures the Blender detail pass (blender/detail_scraper.py) builds from."""
    return dict(
        tyre_r=TYRE_R,
        tyre_w=TYRE_W,
        rim_r=RIM_R,
        axle_y=AXLE_Y,
        tread=TREAD,
        front_z=FRONT_Z,
        rear_z=REAR_Z,
        hitch=HITCH,
        trunnion=TRUNNION,
        apron_hinge=APRON_HINGE,
        ejector_at=EJECTOR_AT,
        bowl_hw=BOWL_HW,
        arm_x=ARM_X,
        edge_z=EDGE_Z,
        bowl_rear=BOWL_REAR,
        side_top=SIDE_TOP,
        floor=FLOOR,
        apron=APRON,
        gooseneck=GOOSENECK,
        cab=CAB,
        hood=HOOD,
        steer_pins=STEER_PINS,
        bowl_pins=BOWL_PINS,
        apron_pins=APRON_PINS,
    )


def _beam(x, p0, p1, hw, hh):
    (z0, y0), (z1, y1) = p0, p1
    L = math.hypot(z1 - z0, y1 - y0)
    ny, nz = (z1 - z0) / L, -(y1 - y0) / L
    pts = [
        (x + dx, y + s * hh * ny, z + s * hh * nz)
        for (z, y) in (p0, p1)
        for s in (-1, 1)
        for dx in (-hw, hw)
    ]
    return block(pts, chamfer=0.015)


_CYL = []


def model():
    _CYL.clear()
    m = g.Model(ITEM_ID)
    t = m.part("tractor", (0.0, 0.0, 0.0))
    _tractor(m, t)
    f = m.part("scraper_frame", HITCH, "tractor")
    _frame(m, f)
    _bowl(m)
    for s in (-1, 1):
        _CYL.append(
            P.cylinder_parts(
                m,
                f"steer_cyl_{'l' if s > 0 else 'r'}",
                (s * STEER_PINS[0][0], *STEER_PINS[0][1:]),
                (s * STEER_PINS[1][0], *STEER_PINS[1][1:]),
                "tractor",
                "scraper_frame",
                0.14,
                0.08,
                0.60,
            )
        )
    return m


def _tractor(m, p):
    p.spec("scraper.tractor", **_layout())
    with g.tagged("scraper.tractor"):
        h = HOOD
        # Frame, front counterweight and bumper, the engine hood with its radiator.
        p.add(box((0.45, 0.25, 2.30), (0.0, 1.20, 0.55)), FRAME_DARK)
        p.add(box((1.05, 0.38, 0.20), (0.0, 1.20, 3.15), chamfer=0.04), YELLOW, "paint")
        p.add(
            box(
                (h["hw"], (h["y1"] - h["y0"]) / 2, (h["z1"] - h["z0"]) / 2),
                (0.0, (h["y0"] + h["y1"]) / 2, (h["z0"] + h["z1"]) / 2),
                chamfer=0.06,
            ),
            YELLOW,
            "paint",
        )
        p.add(
            box(
                (h["hw"] - 0.10, (h["y1"] - h["y0"]) / 2 - 0.12, 0.02),
                (0.0, (h["y0"] + h["y1"]) / 2, h["z1"] + 0.01),
            ),
            DARK,
        )
        for i in range(12):
            p.add(
                box(
                    (0.012, (h["y1"] - h["y0"]) / 2 - 0.14, 0.02),
                    (
                        -h["hw"] + 0.18 + i * (2 * h["hw"] - 0.36) / 11,
                        (h["y0"] + h["y1"]) / 2,
                        h["z1"] + 0.03,
                    ),
                ),
                FRAME_DARK,
            )
        for s in (-1, 1):
            for zz in (0.8, 1.5, 2.2):
                for i in range(5):
                    p.add(
                        box(
                            (0.006, 0.012, 0.25),
                            (s * (h["hw"] + 0.006), h["y1"] - 0.25 - i * 0.08, zz),
                        ),
                        DARK,
                    )
        p.add(cylinder((-0.40, h["y1"], 1.0), (-0.40, h["y1"] + 0.70, 1.0), 0.09, 14), DARK)
        p.add(cylinder((0.40, h["y1"], 1.4), (0.40, h["y1"] + 0.35, 1.4), 0.13, 16), DARK)
        # Fenders over the front tyres, with their lamps.
        for s in (-1, 1):
            x = s * TREAD / 2
            p.add(
                side_prism(
                    [
                        (-1.20, 2.05),
                        (-0.95, 2.25),
                        (0.95, 2.25),
                        (1.30, 1.95),
                        (1.30, 1.85),
                        (-1.20, 1.95),
                    ],
                    x - TYRE_W / 2 - 0.06,
                    x + TYRE_W / 2 + 0.06,
                ),
                YELLOW,
                "paint",
            )
            P.lamp_box(p, (s * 0.55, h["y1"] - 0.15, h["z1"] + 0.04), (0.09, 0.06, 0.03))
            P.wheel(
                m,
                f"wheel_f{'l' if s > 0 else 'r'}",
                (x, AXLE_Y, FRONT_Z),
                s,
                TYRE_R,
                TYRE_W,
                RIM_R,
                parent="tractor",
                lugs=20,
                lug_depth=0.06,
            )
        p.add(
            cylinder(
                (-TREAD / 2 + 0.3, AXLE_Y, FRONT_Z), (TREAD / 2 - 0.3, AXLE_Y, FRONT_Z), 0.16, 16
            ),
            FRAME_DARK,
        )
        p.add(lathe([(0.42, -0.40), (0.42, 0.40)], (0.0, AXLE_Y, FRONT_Z), "x", 24), FRAME_DARK)
        # The cab on the left, behind the engine over the axle; tanks on the right.
        c = CAB
        cx, hw = (c["x0"] + c["x1"]) / 2, (c["x1"] - c["x0"]) / 2
        P.rops_cab(
            p,
            c["z0"],
            c["z1"],
            c["y0"],
            c["y1"],
            hw,
            YELLOW,
            front_rake=0.08,
            dx=cx,
            controls="wheel",
        )
        p.add(box((1.30, 0.08, 1.10), (0.0, 2.04, -0.40)), YELLOW, "paint")
        p.add(box((0.55, 0.45, 0.70), (-0.75, 2.55, -0.40), chamfer=0.04), YELLOW, "paint")
        P.handrail(
            p,
            [(-1.28, 2.12, -1.40), (-1.28, 2.90, -1.40), (-1.28, 2.90, 0.50), (-1.28, 2.12, 0.50)],
            colour=DARK,
        )
        P.handrail(p, [(1.32, 2.12, -1.40), (1.32, 2.90, -1.40)], colour=DARK)
        P.ladder(p, 1.36, -1.30, 0.50, 2.05, half_w=0.20, rungs=5, facing=1)
        P.mirror(p, (1.28, 3.20, 0.25), (1.55, 3.05, 0.45))
        P.mirror(p, (-1.25, 2.40, 0.25), (-1.55, 2.80, 0.55))
        P.beacon(p, (cx, c["y1"] + 0.06, (c["z0"] + c["z1"]) / 2))
        P.lamp_box(p, (cx, c["y1"] + 0.08, c["z1"] + 0.02), (0.08, 0.05, 0.04))
        # The hitch's kingpin housing.
        p.add(box((0.50, 0.40, 0.25), (0.0, 1.35, -1.55)), FRAME_DARK)


def _frame(m, p):
    p.spec("scraper.gooseneck", **_layout())
    p.spec("scraper.rear", **_layout())
    with g.tagged("scraper.gooseneck"):
        # The gooseneck, from the hitch up over the bowl's front to the yoke.
        for i in range(len(GOOSENECK) - 1):
            p.add(_beam(0.0, GOOSENECK[i], GOOSENECK[i + 1], 0.35, 0.28), YELLOW, "paint")
        for z, y in GOOSENECK[1:-1]:
            p.add(lathe([(0.28, -0.35), (0.28, 0.35)], (0.0, y, z), "x", 20), YELLOW, "paint")
        yz, yy = GOOSENECK[-1]
        p.add(box((ARM_X + 0.10, 0.22, 0.25), (0.0, yy, yz), chamfer=0.03), YELLOW, "paint")
    with g.tagged("scraper.rear"):
        # Draft arms down the bowl's outsides to the trunnions.
        for s in (-1, 1):
            x = s * ARM_X
            p.add(
                _beam(x, (yz, yy), (TRUNNION[2] + 0.2, TRUNNION[1] + 0.1), 0.09, 0.18),
                YELLOW,
                "paint",
            )
            p.add(
                lathe([(0.16, -0.12), (0.16, 0.12)], (x, TRUNNION[1], TRUNNION[2]), "x", 18),
                FRAME_DARK,
            )
            # Rear frame from the trunnion back over the rear wheels.
            p.add(
                _beam(x, (TRUNNION[2], TRUNNION[1] + 0.25), (REAR_Z + 0.2, 1.75), 0.09, 0.16),
                YELLOW,
                "paint",
            )
            P.wheel(
                m,
                f"wheel_r{'l' if s > 0 else 'r'}",
                (s * TREAD / 2, AXLE_Y, REAR_Z),
                s,
                TYRE_R,
                TYRE_W,
                RIM_R,
                parent="scraper_frame",
                lugs=20,
                lug_depth=0.06,
            )
            p.add(
                side_prism(
                    [
                        (REAR_Z - 1.15, 2.05),
                        (REAR_Z - 0.95, 2.25),
                        (REAR_Z + 0.95, 2.25),
                        (REAR_Z + 1.15, 2.05),
                        (REAR_Z + 1.15, 1.95),
                        (REAR_Z - 1.15, 1.95),
                    ],
                    s * TREAD / 2 - TYRE_W / 2 - 0.06,
                    s * TREAD / 2 + TYRE_W / 2 + 0.06,
                ),
                YELLOW,
                "paint",
            )
        p.add(box((ARM_X + 0.05, 0.20, 0.20), (0.0, 1.70, REAR_Z + 0.25)), YELLOW, "paint")
        p.add(
            cylinder(
                (-TREAD / 2 + 0.3, AXLE_Y, REAR_Z), (TREAD / 2 - 0.3, AXLE_Y, REAR_Z), 0.15, 16
            ),
            FRAME_DARK,
        )
        # The rear push block, and the tail lamps beside it.
        p.add(box((0.55, 0.30, 0.45), (0.0, 1.30, REAR_Z - 0.75), chamfer=0.04), FRAME_DARK)
        p.add(box((0.60, 0.33, 0.05), (0.0, 1.30, REAR_Z - 1.22)), DARK)
        for s in (-1, 1):
            P.lamp_box(
                p,
                (s * 0.95, 1.85, REAR_Z - 0.25),
                (0.08, 0.06, 0.02),
                lens=P.RED_LAMP,
                aim=(0, 0, -1),
            )


def _bowl(m):
    b = m.part("bowl", TRUNNION, "scraper_frame")
    b.spec("scraper.bowl", **_layout())
    with g.tagged("scraper.bowl"):
        # Floor and cutting edge.
        b.add(plate(list(reversed(FLOOR)), -BOWL_HW, BOWL_HW, 0.05), YELLOW, "paint")
        b.add(box((BOWL_HW, 0.03, 0.10), (0.0, 0.05, EDGE_Z - 0.04)), EDGE, "steel")
        for s in (-1, 1):
            x = s * (BOWL_HW + 0.03)
            b.add(
                side_prism(
                    [
                        (EDGE_Z, 0.0),
                        (EDGE_Z - 0.15, 1.30),
                        (-4.55, SIDE_TOP),
                        (BOWL_REAR, SIDE_TOP),
                        (BOWL_REAR, 0.38),
                        (-4.25, 0.25),
                    ],
                    x - 0.03,
                    x + 0.03,
                ),
                YELLOW,
                "paint",
            )
            b.add(
                box(
                    (0.06, 0.06, (EDGE_Z - BOWL_REAR) / 2 - 0.5),
                    (x, SIDE_TOP, (EDGE_Z + BOWL_REAR) / 2 - 0.4),
                ),
                YELLOW,
                "paint",
            )
            for zz in (-5.2, -6.2, -7.2):
                b.add(box((0.04, 0.85, 0.06), (x + s * 0.06, 1.15, zz)), YELLOW, "paint")
            b.add(
                lathe(
                    [(0.15, -0.08), (0.15, 0.08)],
                    (s * (ARM_X - 0.17), TRUNNION[1], TRUNNION[2]),
                    "x",
                    16,
                ),
                FRAME_DARK,
            )
            b.add(
                box((0.10, 0.10, 0.10), (s * (BOWL_HW + 0.12), TRUNNION[1], TRUNNION[2])),
                FRAME_DARK,
            )
        b.add(box((BOWL_HW + 0.06, 0.06, 0.06), (0.0, SIDE_TOP, BOWL_REAR + 0.03)), YELLOW, "paint")
    with g.tagged("scraper.apron"):
        # The apron, hung from the bowl's side tops, closing the bowl's mouth.
        a = m.part("apron", APRON_HINGE, "bowl")
        a.spec("scraper.apron", **_layout())
        a.add(
            plate([(z, y) for y, z in APRON], -BOWL_HW + 0.03, BOWL_HW - 0.03, 0.04),
            YELLOW,
            "paint",
        )
        for s in (-1, 1):
            x = s * (BOWL_HW + 0.12)
            a.add(
                _beam(
                    x,
                    (APRON_HINGE[2], APRON_HINGE[1]),
                    (APRON[3][1] - 0.05, APRON[3][0]),
                    0.05,
                    0.10,
                ),
                YELLOW,
                "paint",
            )
            a.add(
                box((0.10, 0.06, 0.06), (s * (BOWL_HW + 0.06), APRON[3][0], APRON[3][1] - 0.05)),
                YELLOW,
                "paint",
            )
    with g.tagged("scraper.ejector"):
        # The ejector: a plate at the bowl's back, slid forward to push the load out.
        e = m.part("ejector", EJECTOR_AT, "bowl")
        e.spec("scraper.ejector", **_layout())
        e.add(box((BOWL_HW - 0.03, 0.78, 0.03), EJECTOR_AT), YELLOW, "paint")
        for i in range(4):
            e.add(
                box(
                    (0.03, 0.70, 0.10),
                    (
                        -BOWL_HW + 0.4 + i * (2 * BOWL_HW - 0.8) / 3,
                        EJECTOR_AT[1],
                        EJECTOR_AT[2] - 0.10,
                    ),
                ),
                YELLOW,
                "paint",
            )
        e.add(box((0.25, 0.25, 0.15), (0.0, EJECTOR_AT[1], EJECTOR_AT[2] - 0.15)), FRAME_DARK)
    # Cylinders: bowl lift from the yoke, apron from the bowl's sides.
    for s in (-1, 1):
        tag = "l" if s > 0 else "r"
        _CYL.append(
            P.cylinder_parts(
                m,
                f"bowl_cyl_{tag}",
                (s * BOWL_PINS[0][0], *BOWL_PINS[0][1:]),
                (s * BOWL_PINS[1][0], *BOWL_PINS[1][1:]),
                "scraper_frame",
                "bowl",
                0.16,
                0.09,
                0.75,
            )
        )
        _CYL.append(
            P.cylinder_parts(
                m,
                f"apron_cyl_{tag}",
                (s * APRON_PINS[0][0], *APRON_PINS[0][1:]),
                (s * APRON_PINS[1][0], *APRON_PINS[1][1:]),
                "bowl",
                "apron",
                0.11,
                0.06,
                0.55,
            )
        )


def item():
    yz, yy = GOOSENECK[-1]
    yz, yy = GOOSENECK[-1]
    goose = []
    for i in range(len(GOOSENECK) - 1):
        (z0, y0), (z1, y1) = GOOSENECK[i], GOOSENECK[i + 1]
        L = math.hypot(z1 - z0, y1 - y0)
        goose.append(
            {
                "box": [0.35, 0.28, round(L / 2, 3)],
                "at": [0.0, round((y0 + y1) / 2, 3), round((z0 + z1) / 2, 3)],
                "rot_deg": [round(-math.degrees(math.atan2(y1 - y0, z1 - z0)), 2), 0.0, 0.0],
            }
        )
    arm_len = math.hypot(yz - TRUNNION[2], yy - TRUNNION[1])
    arm_ang = -math.degrees(math.atan2(TRUNNION[1] - yy, TRUNNION[2] - yz))
    edge_ang = -math.degrees(math.atan2(FLOOR[1][1] - FLOOR[0][1], FLOOR[1][0] - FLOOR[0][0]))
    edge_len = math.hypot(FLOOR[1][1] - FLOOR[0][1], FLOOR[1][0] - FLOOR[0][0])
    h, c = HOOD, CAB
    return {
        "name": NAME,
        "body": [
            {
                "#": "The tractor: engine, cab and the driven front axle.",
                "name": "tractor",
                "part": "tractor",
                "mass": 17500,
                "center_of_mass": [0.0, 1.45, 0.55],
                "inertia_box": [
                    {"box": [1.0, 0.7, 1.8], "at": [0.0, 1.6, 0.8]},
                    {"box": [1.6, 0.5, 0.5], "at": [0.0, 1.03, 0.0]},
                ],
                "shape": [
                    {
                        "box": [
                            h["hw"],
                            round((h["y1"] - h["y0"]) / 2, 3),
                            round((h["z1"] - h["z0"]) / 2, 3),
                        ],
                        "at": [
                            0.0,
                            round((h["y0"] + h["y1"]) / 2, 3),
                            round((h["z0"] + h["z1"]) / 2, 3),
                        ],
                    },
                    {"box": [1.05, 0.38, 0.20], "at": [0.0, 1.20, 3.15]},
                    {
                        "box": [
                            1.30,
                            round((c["y1"] - 2.0) / 2, 3),
                            round((c["z1"] - c["z0"]) / 2, 3),
                        ],
                        "at": [
                            0.0,
                            round((c["y1"] + 2.0) / 2, 3),
                            round((c["z0"] + c["z1"]) / 2, 3),
                        ],
                    },
                    {"box": [0.45, 0.25, 0.9], "at": [0.0, 1.30, -0.9]},
                ],
            },
            {
                "#": "The gooseneck, draft arms, rear frame and rear axle.",
                "name": "scraper_frame",
                "origin": list(HITCH),
                "part": "scraper_frame",
                "mass": 6500,
                "shape": goose
                + [{"box": [ARM_X + 0.10, 0.22, 0.25], "at": [0.0, yy, yz]}]
                + [
                    {
                        "box": [0.09, 0.18, round(arm_len / 2, 3)],
                        "at": [
                            s * ARM_X,
                            round((yy + TRUNNION[1]) / 2, 3),
                            round((yz + TRUNNION[2]) / 2, 3),
                        ],
                        "rot_deg": [round(arm_ang, 2), 0.0, 0.0],
                    }
                    for s in (-1, 1)
                ]
                + [
                    {"box": [ARM_X + 0.05, 0.20, 0.20], "at": [0.0, 1.70, REAR_Z + 0.25]},
                    {"box": [0.55, 0.30, 0.45], "at": [0.0, 1.30, REAR_Z - 0.75]},
                ],
            },
            {
                "#": "The bowl: its cutting edge cuts, its floor and sides hold the load. It wears paint, not tool dirt.",
                "name": "bowl",
                "origin": list(TRUNNION),
                "part": "bowl",
                "tool_coat": False,
                "mass": 7000,
                "cut": {
                    "sharpness": 0.02,
                    "face": {
                        "width": BOWL_HW * 2,
                        "height": 0.45,
                        "thickness": 0.06,
                        "at": [0.0, 0.25, EDGE_Z - 0.05],
                    },
                },
                "shape": [
                    {
                        "box": [BOWL_HW, 0.03, round(edge_len / 2, 3)],
                        "at": [
                            0.0,
                            round((FLOOR[0][1] + FLOOR[1][1]) / 2, 3),
                            round((FLOOR[0][0] + FLOOR[1][0]) / 2, 3),
                        ],
                        "rot_deg": [round(edge_ang, 2), 0.0, 0.0],
                        "grains": True,
                    },
                    {
                        "box": [BOWL_HW, 0.03, round((FLOOR[1][0] - FLOOR[2][0]) / 2, 3)],
                        "at": [0.0, 0.35, round((FLOOR[1][0] + FLOOR[2][0]) / 2, 3)],
                        "ground": False,
                        "grains": True,
                    },
                ]
                + [
                    {
                        "box": [0.03, round(SIDE_TOP / 2, 3), round((EDGE_Z - BOWL_REAR) / 2, 3)],
                        "at": [
                            s * (BOWL_HW + 0.03),
                            round(SIDE_TOP / 2 + 0.05, 3),
                            round((EDGE_Z + BOWL_REAR) / 2, 3),
                        ],
                        "ground": False,
                        "grains": True,
                    }
                    for s in (-1, 1)
                ],
            },
            {
                "#": "The apron, closing the bowl's mouth.",
                "name": "apron",
                "origin": list(APRON_HINGE),
                "part": "apron",
                "mass": 1100,
                "shape": [
                    {
                        "profile": [
                            [round(y - APRON_HINGE[1], 4), round(z - APRON_HINGE[2], 4)]
                            for y, z in APRON
                        ],
                        "width": BOWL_HW * 2 - 0.06,
                        "thickness": 0.05,
                        "at": list(APRON_HINGE),
                        "ground": False,
                        "grains": True,
                    }
                ],
            },
            {
                "#": "The ejector, the bowl's moving back wall.",
                "name": "ejector",
                "origin": list(EJECTOR_AT),
                "part": "ejector",
                "mass": 1100,
                "shape": [
                    {
                        "box": [BOWL_HW - 0.03, 0.78, 0.04],
                        "at": list(EJECTOR_AT),
                        "ground": False,
                        "grains": True,
                    }
                ],
            },
        ],
        "joint": [
            {
                "name": "hitch",
                "kind": "articulation",
                "parent": "tractor",
                "child": "scraper_frame",
                "at": list(HITCH),
                "axes": [
                    {"name": "roll", "axis": [0.0, 0.0, 1.0], "min_deg": -15, "max_deg": 15},
                    {
                        "name": "steer",
                        "axis": [0.0, 1.0, 0.0],
                        "min_deg": -85,
                        "max_deg": 85,
                        "hz": 4.0,
                        "damping": 1.0,
                    },
                ],
            },
            {
                "name": "bowl_lift",
                "kind": "hinge",
                "parent": "scraper_frame",
                "child": "bowl",
                "at": list(TRUNNION),
                "axis": [-1.0, 0.0, 0.0],
                "min_deg": -5,
                "max_deg": 10,
            },
            {
                "name": "apron_lift",
                "kind": "hinge",
                "parent": "bowl",
                "child": "apron",
                "at": list(APRON_HINGE),
                "axis": [-1.0, 0.0, 0.0],
                "min_deg": 0,
                "max_deg": 70,
            },
            {
                "name": "eject",
                "kind": "slider",
                "parent": "bowl",
                "child": "ejector",
                "at": list(EJECTOR_AT),
                "axis": [0.0, 0.0, 1.0],
                "min": 0.0,
                "max": 2.5,
            },
        ],
        "steer": [
            {
                "name": "steering",
                "joint": "hitch.steer",
                "engine": "engine",
                "ask": "steer.value",
                "held": True,
                "torque": 450000,
                "rate_deg": 30.0,
            }
        ],
        "roll_spring": [
            {
                "name": "roll_spring",
                "joint": "hitch.roll",
                "body": "tractor",
                "axle": "front_axle",
                "k": 10.0,
                "from_deg": 0.5,
                "to_deg": 3,
                "max": 0.3,
            }
        ],
        "seat": [
            {
                "name": "cab",
                "body": "tractor",
                "eye": [round((c["x0"] + c["x1"]) / 2, 3), 3.05, -0.35],
                "fov_deg": 75,
                "chase_set": "drive",
            }
        ],
        "engine": [
            {
                "name": "engine",
                "seat": "cab",
                "start_s": 1.2,
                "idle_rpm": 700,
                "rated_rpm": 2000,
                "power": 303000,
            }
        ],
        "control": [
            {
                "name": "throttle",
                "label": "Throttle",
                "kind": "axis",
                "ends": ["reverse", "forward"],
                "key": "W / S",
                "pad": "RT / LT",
            },
            {
                "name": "steer",
                "label": "Steer",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "A / D",
                "pad": "-LS x",
            },
            {"name": "brake", "label": "Brake", "kind": "hold", "key": "Space", "pad": "A"},
            {"name": "park", "label": "Parking brake", "kind": "press", "key": "P", "pad": "Y"},
            {
                "name": "bowl",
                "label": "Bowl",
                "kind": "axis",
                "ends": ["lower", "raise"],
                "key": "R / F",
                "pad": "RS y",
            },
            {
                "name": "apron",
                "label": "Apron",
                "kind": "axis",
                "ends": ["close", "open"],
                "key": "T / G",
                "pad": "-RS x",
            },
            {
                "name": "ejector",
                "label": "Ejector",
                "kind": "axis",
                "ends": ["back", "forward"],
                "key": "Y / H",
                "pad": "d-pad up / d-pad down",
            },
        ],
        "pump": [{"name": "pump", "engine": "engine"}],
        "ram": [
            {
                "name": "bowl_ram",
                "joint": "bowl_lift",
                "pump": "pump",
                "ask": "bowl.value",
                "rate_deg": 4.0,
                "relief": 900000,
            },
            {
                "name": "apron_ram",
                "joint": "apron_lift",
                "pump": "pump",
                "ask": "apron.value",
                "rate_deg": 18.0,
                "relief": 120000,
            },
            {
                "name": "ejector_ram",
                "joint": "eject",
                "pump": "pump",
                "ask": "ejector.value",
                "rate": 0.35,
                "relief": 450000,
            },
        ],
        "wheels": {
            "radius": TYRE_R,
            "width": TYRE_W,
            "mass": 1100,
            "rim_radius": RIM_R,
            "tyre_freq": 2.0,
            "tyre_damping": 0.6,
            "friction": 1.0,
            "longitudinal_friction": 1.0,
            "lateral_friction": 1.0,
            "wear": 4,
            "tyre_pressure": 325,
            "shear_gain": 1,
            "color": [0.12, 0.12, 0.13],
            "rolling_resistance": 0.03,
            "compact_depth": 0.6,
        },
        "axle": [
            {
                "name": "front_axle",
                "body": "tractor",
                "z": FRONT_Z,
                "y": AXLE_Y,
                "track": TREAD,
                "mount": "tyre",
            },
            {
                "name": "rear_axle",
                "body": "scraper_frame",
                "z": REAR_Z,
                "y": AXLE_Y,
                "track": TREAD,
                "mount": "tyre",
            },
        ],
        "wheel_drive": [
            {
                "name": "drive",
                "engine": "engine",
                "axles": ["front_axle"],
                "throttle": "throttle.value",
                "brake": "brake.value",
                "park": "park.value",
                "rimpull": 300000,
                "top_speed": 15.3,
                "rise_s": 0.5,
                "brake_rise_s": 0.1,
                "climb_boost": 2.0,
                "engine_drag": 60000,
                "engine_drag_speed": 2.0,
                "engine_drag_downshift": 0.4,
                "shuttle_brake": 0.7,
                "stall_rpm": 1700,
                "gear_ratios": [6.0, 4.3, 3.1, 2.25, 1.62, 1.17, 0.85, 0.62],
                "reverse_ratios": [-5.0],
                "differential_ratio": 22.6,
            }
        ],
        "recovery": [
            {"body": "tractor", "side": "front", "at": [0.0, 1.10, 3.36], "drawn": False},
            {
                "body": "scraper_frame",
                "side": "rear",
                "at": [0.0, 1.30, round(REAR_Z - 1.27, 3)],
                "drawn": False,
            },
        ],
        **V.wheeled("hauler", horn_take="horn_1", horn_pitch=0.92),
        "ram_voice": [V.ram_voice("bowl_ram")],
        "klonk": [
            {
                "name": "klonk",
                "files": V.KLONKS["dozer"],
                "gain": 1.5,
                "pitch": 0.2,
                "spread": 0.35,
                "bangs": ["bowl"],
            }
        ],
        "model": {"file": MESH, "rig": RIG, "color": [0.86, 0.60, 0.04]},
        "lamp": [
            {
                "part": "tractor",
                "at": [0.55, round(HOOD["y1"] - 0.15, 3), round(HOOD["z1"] + 0.08, 3)],
                "aim": [0.0, -0.1, 1.0],
            },
            {
                "part": "tractor",
                "at": [-0.55, round(HOOD["y1"] - 0.15, 3), round(HOOD["z1"] + 0.08, 3)],
                "aim": [0.0, -0.1, 1.0],
            },
            {
                "part": "tractor",
                "at": [
                    round((c["x0"] + c["x1"]) / 2, 3),
                    round(c["y1"] + 0.08, 3),
                    round(c["z1"] + 0.07, 3),
                ],
                "aim": [0.0, -0.3, 1.0],
            },
            {
                "part": "scraper_frame",
                "kind": "tail",
                "at": [0.95, 1.85, round(REAR_Z - 0.28, 3)],
                "aim": [0.0, 0.0, -1.0],
            },
            {
                "part": "scraper_frame",
                "kind": "tail",
                "at": [-0.95, 1.85, round(REAR_Z - 0.28, 3)],
                "aim": [0.0, 0.0, -1.0],
            },
        ],
        "exhaust": {
            "part": "tractor",
            "at": [-0.40, round(HOOD["y1"] + 0.73, 3), 1.0],
            "aim": [0.0, 1.0, 0.0],
        },
        "warning_light": {
            "part": "tractor",
            "at": [
                round((c["x0"] + c["x1"]) / 2, 3),
                round(c["y1"] + 0.14, 3),
                round((c["z0"] + c["z1"]) / 2, 3),
            ],
        },
    }


def rig():
    hubs = [("wheel_fr", 0), ("wheel_fl", 1), ("wheel_rr", 2), ("wheel_rl", 3)]
    return {"road_wheel": [{"part": p, "wheel": w} for p, w in hubs], "cylinder": list(_CYL)}
