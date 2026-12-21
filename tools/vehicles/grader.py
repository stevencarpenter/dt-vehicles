"""Motor grader: a 17 t articulated grader with a 3.66 m (12 ft) moldboard, the 140 size class.

Figures, with their basis (published spec sheets of the 140 class; generic, not one maker's
machine):
- Operating mass about 16 t: rear frame with engine, cab and tandem 10 t, front frame 3.2 t,
  drawbar 0.9 t, circle 0.7 t, moldboard 1.2 t.
- Wheelbase 6.1 m from the front axle to the tandem's middle; tandem spread 1.52 m; tread 2.10 m;
  14.00R24 tyres, 1.40 m outside diameter.
- Moldboard 3.66 m by 0.61 m; blade lift above ground about 0.45 m; cutting depth about 0.4 m;
  circle side shift and moldboard side shift 0.7 m each way.
- Engine 9 L class, about 1,100 N m peak torque, 2,000 rpm rated. Eight forward ratios from
  3.9 to 47 km/h, a simplification of the powershift's 8F/6R.
- Front wheel steer 47 degrees each way and frame articulation 22 degrees each way.
- The game's road drive steers the front axle; the articulation has its own control.
- The front wheels' lean is not modelled.
"""

import math

import geom as g
import parts as P
import voices as V
from geom import block, box, cylinder, lathe, plate, tagged

MOD_ID = "dtv_motor_grader"
ITEM_ID = "dtv_motor_grader"
NAME = "Motor grader"
MOD_NAME = "Motor grader (140 class, 12 ft moldboard)"
VERSION = 2
MESH = ITEM_ID + ".mesh"
RIG = ITEM_ID + "_rig.toml"

YELLOW = "#e0a812"
DARK = "#1f2022"
FRAME_DARK = "#2b2c2e"
EDGE = "#3a3b3e"

TYRE_R, TYRE_W, RIM_R = 0.70, 0.37, 0.33
AXLE_Y = TYRE_R
TANDEM = 0.76  # each tandem axle's distance from the tandem's middle at z = 0
FRONT_Z = 6.10
TREAD = 2.10
CASE_X = 0.80  # the tandem cases' middles
ARTIC = (0.0, 1.00, 2.10)
BALL = (0.0, 0.95, 5.95)  # the drawbar's ball under the front frame's nose
CIRCLE = (0.0, 0.62, 3.55)
CIRCLE_R = 0.80
MB_AT = (0.0, 0.30, 3.30)  # the moldboard's side-shift slider
MB_W = 3.66
MB_PROFILE = [(0.0, 3.42), (0.10, 3.33), (0.25, 3.27), (0.42, 3.27), (0.61, 3.35)]  # (y, z)
CAB = dict(z0=0.55, z1=2.00, y0=1.55, y1=3.30, hw=0.72)
ENGINE = dict(z0=-2.55, z1=0.45, y0=1.00, y1=2.25, hw=0.62)
FRONT_BEAM = [
    (2.10, 1.25),
    (3.00, 1.62),
    (5.40, 1.64),
    (6.00, 1.22),
    (6.75, 1.02),
]  # (z, y) of the frame's top line
LIFT_BASE = (0.50, 2.05, 4.10)
LIFT_END = (0.85, 0.80, 3.85)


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
    return block(pts, chamfer=0.01)


def _rod(a, b, hw):
    """A square bar from point a to point b."""
    d = g.sub(b, a)
    m = g.look_matrix(d)
    L = g.length(d)
    return box((hw, hw, L / 2), (0.0, 0.0, 0.0)).turned(m).moved(g.mul(g.add(a, b), 0.5))


_CYL = []


def model():
    _CYL.clear()
    m = g.Model(ITEM_ID)
    rf = m.part("rear_frame", (0.0, 0.0, 0.0))
    _rear(m, rf)
    ff = m.part("front_frame", ARTIC, "rear_frame")
    _front(m, ff)
    _drawbar(m)
    # Articulation cylinders, between the rear frame and the front frame.
    for s in (-1, 1):
        _CYL.append(
            P.cylinder_parts(
                m,
                f"artic_cyl_{'l' if s > 0 else 'r'}",
                (s * 0.45, 1.10, 1.55),
                (s * 0.30, 1.28, 2.85),
                "rear_frame",
                "front_frame",
                0.10,
                0.06,
                0.55,
            )
        )
    return m


def _rear(m, p):
    e = ENGINE
    c = CAB
    p.spec(
        "grader.rear_frame",
        artic=ARTIC,
        rail_x=0.42,
        rail_y=(0.90, 1.20),
        rail_z=(-2.62, 1.70),
        bumper=dict(hw=1.10, y=(0.77, 1.13), z=(-2.85, -2.65)),
        pedestal=dict(hw=c["hw"], y=(1.20, c["y0"]), z=(c["z0"] - 0.05, 1.75)),
        engine=e,
        tandem=TANDEM,
        case_x=CASE_X,
        axle_y=AXLE_Y,
        tread=TREAD,
        tyre=(TYRE_R, TYRE_W),
        artic_base=[(s * 0.45, 1.10, 1.55) for s in (-1, 1)],
    )
    with tagged("grader.rear_frame"):
        # Rear frame rails from the articulation back to the bumper.
        for s in (-1, 1):
            p.add(box((0.10, 0.16, 2.45), (s * 0.42, 1.05, -0.30)), FRAME_DARK)
        p.add(box((0.55, 0.16, 0.30), (0.0, 1.05, 1.85)), FRAME_DARK)
        # Rear bumper and hitch plate.
        p.add(box((1.10, 0.18, 0.10), (0.0, 0.95, -2.75), chamfer=0.02), YELLOW, "paint")
        # The cab's pedestal on the rear frame's front.
        p.add(
            box(
                (c["hw"], 0.20, (c["z1"] - c["z0"]) / 2),
                (0.0, c["y0"] - 0.20, (c["z0"] + c["z1"]) / 2),
            ),
            YELLOW,
            "paint",
        )
    p.spec(
        "grader.hood",
        engine=e,
        exhaust=(-0.35, -1.6, e["y1"] + 0.55),
        intake=(0.35, -1.2, e["y1"] + 0.40),
    )
    with tagged("grader.hood"):
        # Engine enclosure with louvred side doors, the radiator grille at the rear.
        p.add(
            box(
                (e["hw"], (e["y1"] - e["y0"]) / 2, (e["z1"] - e["z0"]) / 2),
                (0.0, (e["y0"] + e["y1"]) / 2, (e["z0"] + e["z1"]) / 2),
                chamfer=0.04,
            ),
            YELLOW,
            "paint",
        )
        for s in (-1, 1):
            for zz in (-2.0, -1.2, -0.4):
                for i in range(6):
                    p.add(
                        box(
                            (0.006, 0.012, 0.30),
                            (s * (e["hw"] + 0.006), e["y1"] - 0.25 - i * 0.08, zz),
                        ),
                        DARK,
                    )
        p.add(
            box(
                (e["hw"] - 0.08, (e["y1"] - e["y0"]) / 2 - 0.12, 0.02),
                (0.0, (e["y0"] + e["y1"]) / 2, e["z0"] - 0.02),
            ),
            DARK,
        )
        for i in range(10):
            p.add(
                box(
                    (e["hw"] - 0.10, 0.008, 0.02), (0.0, e["y0"] + 0.18 + i * 0.09, e["z0"] - 0.04)
                ),
                FRAME_DARK,
            )
        # Exhaust and air intake on the enclosure.
        p.add(cylinder((-0.35, e["y1"], -1.6), (-0.35, e["y1"] + 0.55, -1.6), 0.065, 14), DARK)
        p.add(cylinder((0.35, e["y1"], -1.2), (0.35, e["y1"] + 0.30, -1.2), 0.11, 16), DARK)
        p.add(
            cylinder((0.35, e["y1"] + 0.30, -1.2), (0.35, e["y1"] + 0.40, -1.2), 0.15, 16),
            FRAME_DARK,
        )
    for s in (-1, 1):
        P.lamp_box(p, (s * 0.85, 1.02, -2.86), (0.08, 0.06, 0.02), lens=P.RED_LAMP, aim=(0, 0, -1))
    # Fenders over the tandem.
    p.spec(
        "grader.fenders",
        x=(TREAD / 2 - 0.20, TREAD / 2 + 0.31),
        y=TYRE_R * 2 + 0.10,
        z=(-1.35, 1.35),
        tandem=TANDEM,
        tyre=TYRE_R,
        axle_y=AXLE_Y,
        hood_hw=e["hw"],
    )
    with tagged("grader.fenders"):
        for s in (-1, 1):
            p.add(
                box((0.25, 0.02, 1.35), (s * (TREAD / 2 + 0.05), TYRE_R * 2 + 0.10, 0.0)),
                YELLOW,
                "paint",
            )
            p.add(
                box((0.02, 0.10, 1.35), (s * (TREAD / 2 + 0.29), TYRE_R * 2 + 0.03, 0.0)),
                YELLOW,
                "paint",
            )
    for s in (-1, 1):
        P.handrail(p, [(s * 0.68, 1.30, 0.30), (s * 0.68, 2.80, 0.30)], colour=DARK)
        P.ladder(p, s * (CAB["hw"] + 0.05), 0.40, 0.55, 1.50, half_w=0.18, rungs=3, facing=s)
    P.rops_cab(p, c["z0"], c["z1"], c["y0"], c["y1"], c["hw"], YELLOW, front_rake=-0.10)
    for s in (-1, 1):
        P.lamp_box(p, (s * (c["hw"] - 0.15), c["y1"] + 0.08, c["z1"] + 0.02), (0.08, 0.05, 0.04))
        P.lamp_box(
            p,
            (s * (c["hw"] - 0.15), c["y1"] + 0.08, c["z0"] - 0.02),
            (0.08, 0.05, 0.04),
            aim=(0, 0, -1),
        )
        P.mirror(
            p,
            (s * c["hw"], c["y1"] - 0.25, c["z1"] - 0.05),
            (s * (c["hw"] + 0.25), c["y1"] - 0.35, c["z1"] + 0.05),
        )
    P.beacon(p, (0.0, c["y1"] + 0.06, (c["z0"] + c["z1"]) / 2))
    # Tandem cases and their wheels.
    for s, tag in ((-1, "r"), (1, "l")):
        case = m.part(f"beam_{tag}", (s * CASE_X, AXLE_Y, 0.0), "rear_frame")
        case.spec(
            "grader.tandem",
            side=s,
            pivot=(s * CASE_X, AXLE_Y, 0.0),
            tandem=TANDEM,
            x=(0.675, 0.845),
            wheel_x=TREAD / 2,
            tyre_w=TYRE_W,
        )
        with tagged("grader.tandem"):
            case.add(
                box((0.10, 0.22, TANDEM + 0.30), (s * CASE_X, AXLE_Y, 0.0), chamfer=0.05),
                FRAME_DARK,
            )
        for nm, z in (("m", TANDEM), ("r", -TANDEM)):
            P.wheel(
                m,
                f"wheel_{nm}{tag}",
                (s * TREAD / 2, AXLE_Y, z),
                s,
                TYRE_R,
                TYRE_W,
                RIM_R,
                parent="rear_frame",
                lugs=18,
                lug_depth=0.045,
            )


def _front(m, p):
    pts = FRONT_BEAM
    p.spec(
        "grader.front_frame",
        artic=ARTIC,
        ball=BALL,
        front_z=FRONT_Z,
        axle_y=AXLE_Y,
        tread=TREAD,
        tyre=TYRE_R,
        hw=0.20,
        lift_base=[(s * LIFT_BASE[0], LIFT_BASE[1], LIFT_BASE[2]) for s in (-1, 1)],
        shift_base=(-0.45, 1.80, 4.35),
        artic_end=[(s * 0.30, 1.28, 2.85) for s in (-1, 1)],
        push=dict(hw=0.95, y=(0.55, 1.15), z=(6.89, 7.01)),
        lamp_bar=dict(y=2.0, z=6.80, hw=0.55),
    )
    with tagged("grader.front_frame"):
        for i in range(len(pts) - 1):
            p.add(_beam(0.0, pts[i], pts[i + 1], 0.20, 0.21), YELLOW, "paint")
        # The articulation hinge's forks, the lift cylinders' saddle and the front axle bolster.
        p.add(box((0.30, 0.18, 0.20), (0.0, 1.05, 2.15)), FRAME_DARK)
        p.add(box((0.62, 0.14, 0.14), (0.0, 1.88, 4.10)), FRAME_DARK)
        p.add(box((0.24, 0.20, 0.25), (0.0, 1.00, FRONT_Z)), FRAME_DARK)
        p.add(box((0.30, 0.12, 0.18), (0.0, 1.00, BALL[2])), FRAME_DARK)
        # Front push plate with a lamp bar over it.
        p.add(box((0.95, 0.30, 0.06), (0.0, 0.85, 6.95), chamfer=0.02), YELLOW, "paint")
        for s in (-1, 1):
            p.add(_rod((s * 0.25, 1.40, 6.55), (s * 0.25, 2.05, 6.80), 0.025), DARK)
        p.add(box((0.55, 0.025, 0.025), (0.0, 2.05, 6.80)), DARK)
        for s in (-1, 1):
            p.add(
                box((0.22, 0.02, 0.50), (s * (TREAD / 2 + 0.02), TYRE_R * 2 + 0.08, FRONT_Z)),
                YELLOW,
                "paint",
            )
    for s in (-1, 1):
        P.lamp_box(p, (s * 0.40, 2.10, 6.82), (0.09, 0.06, 0.04))
    # The front axle, oscillating on its pin, and the steered wheels.
    ax = m.part("axle_front", (0.0, AXLE_Y, FRONT_Z), "front_frame")
    ax.spec("grader.front_axle", axle_y=AXLE_Y, front_z=FRONT_Z, tread=TREAD, tyre_w=TYRE_W)
    with tagged("grader.front_axle"):
        ax.add(box((0.88, 0.09, 0.09), (0.0, AXLE_Y + 0.10, FRONT_Z), chamfer=0.02), FRAME_DARK)
    for s, tag in ((-1, "r"), (1, "l")):
        P.wheel(
            m,
            f"wheel_f{tag}",
            (s * TREAD / 2, AXLE_Y, FRONT_Z),
            s,
            TYRE_R,
            TYRE_W,
            RIM_R,
            parent="front_frame",
            lugs=18,
            lug_depth=0.045,
        )


def _drawbar(m):
    d = m.part("drawbar", BALL, "front_frame")
    lift_end = [(s * LIFT_END[0], LIFT_END[1], LIFT_END[2]) for s in (-1, 1)]
    shift_end = (0.70, CIRCLE[1] + 0.12, 4.05)
    d.spec(
        "grader.drawbar",
        ball=BALL,
        circle=CIRCLE,
        circle_r=CIRCLE_R,
        lift_end=lift_end,
        shift_end=shift_end,
    )
    with tagged("grader.drawbar"):
        for s in (-1, 1):
            d.add(
                _rod(
                    (s * 0.12, BALL[1], BALL[2] - 0.15),
                    (s * (CIRCLE_R + 0.05), CIRCLE[1] + 0.08, CIRCLE[2]),
                    0.08,
                ),
                YELLOW,
                "paint",
            )
        d.add(
            box((CIRCLE_R + 0.10, 0.08, 0.10), (0.0, CIRCLE[1] + 0.08, CIRCLE[2] + 0.35)),
            YELLOW,
            "paint",
        )
        d.add(lathe([(0.14, -0.10), (0.14, 0.10)], BALL, "z", 16), FRAME_DARK)
    c = m.part("circle", CIRCLE, "drawbar")
    ss_base = (-0.70, MB_AT[1] + 0.12, MB_PROFILE[2][1] - 0.20)
    ss_end = (0.30, MB_AT[1] + 0.12, MB_PROFILE[2][1] - 0.20)
    c.spec(
        "grader.circle",
        circle=CIRCLE,
        circle_r=CIRCLE_R,
        mb_at=MB_AT,
        mb_profile=MB_PROFILE,
        mb_w=MB_W,
        sideshift_base=ss_base,
    )
    with tagged("grader.circle"):
        for i in range(32):
            a = 2 * math.pi * (i + 0.5) / 32
            seg = box((0.05, 0.045, CIRCLE_R * math.pi / 32 + 0.005), (0.0, 0.0, 0.0)).turned(
                g.axis_matrix((0, 1, 0), math.degrees(a) + 90)
            )
            c.add(
                seg.moved(
                    (
                        CIRCLE[0] + (CIRCLE_R - 0.05) * math.cos(a),
                        CIRCLE[1],
                        CIRCLE[2] + (CIRCLE_R - 0.05) * math.sin(a),
                    )
                ),
                FRAME_DARK,
            )
        for s in (-1, 1):
            c.add(
                _rod(
                    (s * 0.95, CIRCLE[1], CIRCLE[2] - 0.10),
                    (s * 0.95, MB_AT[1] + 0.10, MB_PROFILE[2][1] - 0.12),
                    0.06,
                ),
                YELLOW,
                "paint",
            )
        c.add(box((1.05, 0.06, 0.06), (0.0, MB_AT[1] + 0.12, MB_PROFILE[2][1] - 0.12)), FRAME_DARK)
    mb = m.part("moldboard", MB_AT, "circle")
    mb.spec("grader.moldboard", mb_at=MB_AT, mb_profile=MB_PROFILE, mb_w=MB_W, sideshift_end=ss_end)
    with tagged("grader.moldboard"):
        face = [(z, y) for y, z in MB_PROFILE]
        mb.add(plate(face, -MB_W / 2, MB_W / 2, 0.03), YELLOW, "paint")
        mb.add(box((MB_W / 2 - 0.05, 0.04, 0.03), (0.0, 0.42, MB_PROFILE[3][1] - 0.06)), FRAME_DARK)
        mb.add(box((MB_W / 2 - 0.05, 0.04, 0.03), (0.0, 0.15, MB_PROFILE[2][1] - 0.04)), FRAME_DARK)
        mb.add(
            box((MB_W / 2 - 0.25, 0.07, 0.015), (0.0, 0.07, MB_PROFILE[0][1] - 0.03)),
            EDGE,
            "steel",
        )
        for s in (-1, 1):
            mb.add(
                box((0.15, 0.10, 0.02), (s * (MB_W / 2 - 0.15), 0.10, MB_PROFILE[0][1] - 0.03)),
                EDGE,
                "steel",
            )
    # Cylinders: blade lift pair and the circle side shift from the saddle, the moldboard's side shift.
    for s in (-1, 1):
        tag = "l" if s > 0 else "r"
        _CYL.append(
            P.cylinder_parts(
                m,
                f"lift_cyl_{tag}",
                (s * LIFT_BASE[0], LIFT_BASE[1], LIFT_BASE[2]),
                (s * LIFT_END[0], LIFT_END[1], LIFT_END[2]),
                "front_frame",
                "drawbar",
                0.12,
                0.07,
                0.85,
            )
        )
    _CYL.append(
        P.cylinder_parts(
            m,
            "shift_cyl",
            (-0.45, 1.80, 4.35),
            shift_end,
            "front_frame",
            "drawbar",
            0.10,
            0.06,
            0.90,
        )
    )
    _CYL.append(
        P.cylinder_parts(
            m,
            "sideshift_cyl",
            ss_base,
            ss_end,
            "circle",
            "moldboard",
            0.08,
            0.05,
            0.70,
        )
    )


def item():
    face_z = sum(z for _, z in MB_PROFILE) / len(MB_PROFILE)
    H = MB_PROFILE[-1][0]
    beam_shapes = []
    for i in range(len(FRONT_BEAM) - 1):
        (z0, y0), (z1, y1) = FRONT_BEAM[i], FRONT_BEAM[i + 1]
        L = math.hypot(z1 - z0, y1 - y0)
        beam_shapes.append(
            {
                "box": [0.20, 0.21, round(L / 2, 3)],
                "at": [0.0, round((y0 + y1) / 2 - 0.21, 3), round((z0 + z1) / 2, 3)],
                "rot_deg": [round(-math.degrees(math.atan2(y1 - y0, z1 - z0)), 2), 0.0, 0.0],
            }
        )
    e, c = ENGINE, CAB
    return {
        "name": NAME,
        "body": [
            {
                "#": "The rear frame: engine, cab and the tandem drive.",
                "name": "rear_frame",
                "part": "rear_frame",
                "mass": 10000,
                "center_of_mass": [0.0, 1.05, -0.45],
                "inertia_box": [
                    {"box": [0.65, 0.65, 1.7], "at": [0.0, 1.30, -0.80]},
                    {"box": [1.15, 0.35, 1.2], "at": [0.0, 0.70, 0.0]},
                ],
                "shape": [
                    {
                        "box": [
                            e["hw"],
                            round((e["y1"] - e["y0"]) / 2, 3),
                            round((e["z1"] - e["z0"]) / 2, 3),
                        ],
                        "at": [
                            0.0,
                            round((e["y0"] + e["y1"]) / 2, 3),
                            round((e["z0"] + e["z1"]) / 2, 3),
                        ],
                    },
                    {
                        "box": [
                            c["hw"],
                            round((c["y1"] - c["y0"] + 0.4) / 2, 3),
                            round((c["z1"] - c["z0"]) / 2, 3),
                        ],
                        "at": [
                            0.0,
                            round((c["y1"] + c["y0"] - 0.4) / 2, 3),
                            round((c["z0"] + c["z1"]) / 2, 3),
                        ],
                    },
                    {"box": [1.10, 0.18, 0.10], "at": [0.0, 0.95, -2.75]},
                ],
            },
            {
                "#": "The front frame: the arched main frame from the articulation to the front axle.",
                "name": "front_frame",
                "origin": list(ARTIC),
                "part": "front_frame",
                "mass": 3200,
                "shape": [*beam_shapes, {"box": [0.95, 0.3, 0.06], "at": [0.0, 0.85, 6.95]}],
            },
            {
                "name": "drawbar",
                "origin": list(BALL),
                "part": "drawbar",
                "mass": 900,
                "shape": [
                    {
                        "box": [0.08, 0.10, 1.25],
                        "at": [
                            s * 0.5,
                            round((BALL[1] + CIRCLE[1]) / 2, 3),
                            round((BALL[2] + CIRCLE[2]) / 2, 3),
                        ],
                        "rot_deg": [0.0, round(-s * math.degrees(math.atan2(0.75, 2.3)), 2), 0.0],
                        "ground": False,
                    }
                    for s in (-1, 1)
                ],
            },
            {
                "name": "circle",
                "origin": list(CIRCLE),
                "part": "circle",
                "mass": 700,
                "shape": [{"box": [CIRCLE_R, 0.05, CIRCLE_R], "at": list(CIRCLE), "ground": False}],
            },
            {
                "#": "The moldboard: a curved blade that cuts and carries a windrow along its face.",
                "name": "moldboard",
                "origin": list(MB_AT),
                "part": "moldboard",
                "mass": 1200,
                "cut": {
                    "sharpness": 0.015,
                    "face": {
                        "width": MB_W,
                        "height": H,
                        "thickness": 0.06,
                        "at": [0.0, round(H / 2, 3), round(face_z, 3)],
                    },
                },
                "shape": [
                    {
                        "profile": [
                            [round(y - MB_AT[1], 4), round(z - MB_AT[2], 4)] for y, z in MB_PROFILE
                        ],
                        "width": MB_W,
                        "thickness": 0.06,
                        "at": list(MB_AT),
                        "grains": True,
                    }
                ],
            },
        ],
        "joint": [
            {
                "name": "artic",
                "kind": "articulation",
                "parent": "rear_frame",
                "child": "front_frame",
                "at": list(ARTIC),
                "axes": [
                    {"name": "roll", "axis": [0.0, 0.0, 1.0], "min_deg": 0, "max_deg": 0},
                    {
                        "name": "steer",
                        "axis": [0.0, 1.0, 0.0],
                        "min_deg": -22,
                        "max_deg": 22,
                        "hz": 4.0,
                        "damping": 1.0,
                    },
                ],
            },
            {
                "name": "drawbar",
                "kind": "gimbal",
                "parent": "front_frame",
                "child": "drawbar",
                "at": list(BALL),
                "axes": [
                    {"name": "shift", "axis": [0.0, 1.0, 0.0], "min_deg": -22, "max_deg": 22},
                    {"name": "tilt", "axis": [0.0, 0.0, 1.0], "min_deg": -10, "max_deg": 10},
                    {"name": "lift", "axis": [1.0, 0.0, 0.0], "min_deg": -9, "max_deg": 16},
                ],
            },
            {
                "name": "circle",
                "kind": "hinge",
                "parent": "drawbar",
                "child": "circle",
                "at": list(CIRCLE),
                "axis": [0.0, 1.0, 0.0],
                "min_deg": -170,
                "max_deg": 170,
            },
            {
                "name": "sideshift",
                "kind": "slider",
                "parent": "circle",
                "child": "moldboard",
                "at": list(MB_AT),
                "axis": [1.0, 0.0, 0.0],
                "min": -0.7,
                "max": 0.7,
            },
        ],
        "steer": [
            {
                "name": "artic_steer",
                "joint": "artic.steer",
                "engine": "engine",
                "ask": "articulate.value",
                "torque": 150000,
                "rate_deg": 12.0,
            }
        ],
        "seat": [{"name": "cab", "body": "rear_frame", "eye": [0.0, 2.70, 1.30], "fov_deg": 75}],
        "engine": [
            {"name": "engine", "seat": "cab", "start_s": 1.0, "idle_rpm": 800, "rated_rpm": 2000}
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
                "name": "articulate",
                "label": "Articulation",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "Z / X",
                "pad": "LB / RB",
            },
            {
                "name": "blade_lift",
                "label": "Blade lift",
                "kind": "axis",
                "ends": ["lower", "raise"],
                "key": "R / F",
                "pad": "RS y",
            },
            {
                "name": "blade_tilt",
                "label": "Blade tilt",
                "kind": "axis",
                "ends": ["right down", "left down"],
                "key": "T / G",
                "pad": "-RS x",
            },
            {
                "name": "circle_turn",
                "label": "Circle turn",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "Q / E",
                "pad": "d-pad left / d-pad right",
            },
            {
                "name": "drawbar_shift",
                "label": "Circle side shift",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "N / M",
            },
            {
                "name": "blade_shift",
                "label": "Moldboard side shift",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "C / V",
                "pad": "d-pad up / d-pad down",
            },
        ],
        "pump": [{"name": "pump", "engine": "engine"}],
        "ram": [
            {
                "name": "shift_ram",
                "joint": "drawbar.shift",
                "pump": "pump",
                "ask": "drawbar_shift.value",
                "rate_deg": 6.0,
                "relief": 100000,
            },
            {
                "name": "tilt_ram",
                "joint": "drawbar.tilt",
                "pump": "pump",
                "ask": "blade_tilt.value",
                "rate_deg": 5.0,
                "relief": 150000,
            },
            {
                "name": "lift_ram",
                "joint": "drawbar.lift",
                "pump": "pump",
                "ask": "blade_lift.value",
                "rate_deg": 6.0,
                "relief": 250000,
            },
            {
                "name": "circle_ram",
                "joint": "circle",
                "pump": "pump",
                "ask": "circle_turn.value",
                "rate_deg": 9.0,
                "relief": 60000,
            },
            {
                "name": "sideshift_ram",
                "joint": "sideshift",
                "pump": "pump",
                "ask": "blade_shift.value",
                "rate": 0.25,
                "relief": 80000,
            },
        ],
        "wheels": {
            "radius": TYRE_R,
            "width": TYRE_W,
            "mass": 250,
            "rim_radius": RIM_R,
            "tyre_freq": 2.2,
            "tyre_damping": 0.6,
            "friction": 1.0,
            "longitudinal_friction": 1.0,
            "lateral_friction": 1.0,
            "wear": 3,
            "tyre_pressure": 300,
            "shear_gain": 1,
            "color": [0.12, 0.12, 0.13],
            "rolling_resistance": 0.03,
            "compact_depth": 0.5,
        },
        "axle": [
            {
                "name": "front_axle",
                "body": "front_frame",
                "z": FRONT_Z,
                "y": AXLE_Y,
                "track": TREAD,
                "mount": "tyre",
                "oscillate": {"pivot_y": 1.0, "roll_max_deg": 16, "roll_rate": 1.0},
            },
            {
                "name": "mid_axle",
                "body": "rear_frame",
                "z": TANDEM,
                "y": AXLE_Y,
                "track": TREAD,
                "mount": "tyre",
            },
            {
                "name": "rear_axle",
                "body": "rear_frame",
                "z": -TANDEM,
                "y": AXLE_Y,
                "track": TREAD,
                "mount": "tyre",
            },
        ],
        "bogie": [
            {"name": "tandem", "axles": ["mid_axle", "rear_axle"], "pitch_max_deg": 15, "rate": 0.6}
        ],
        "road_drive": [
            {
                "name": "drive",
                "engine": "engine",
                "axles": ["front_axle", "mid_axle", "rear_axle"],
                "throttle": "throttle.value",
                "brake": "brake.value",
                "park": "park.value",
                "steer": "steer.value",
                "steer_max_deg": 47,
                "steer_rate": 1.0,
                "brake_torque": 9000,
                "max_speed": 13.0,
                "limited_slip": 3.0,
                "engine_torque": 1100,
                "torque_curve": [0.7, 1.0, 0.82],
                "torque_peak_at": 0.45,
                "shift_up_frac": 0.92,
                "shift_down_idle": 1.6,
                "engine_inertia": 3.0,
                "gear_ratios": [12.0, 8.6, 6.2, 4.4, 3.2, 2.3, 1.45, 1.0],
                "reverse_ratios": [-9.2],
                "differential_ratio": 11.3,
            }
        ],
        "recovery": [
            {"body": "front_frame", "side": "front", "at": [0.0, 0.85, 7.02], "drawn": False},
            {"body": "rear_frame", "side": "rear", "at": [0.0, 0.95, -2.86], "drawn": False},
        ],
        **V.wheeled("loader", horn_take="horn_1", horn_pitch=1.0),
        "ram_voice": [V.ram_voice("lift_ram")],
        "klonk": [
            {
                "name": "klonk",
                "files": V.KLONKS["dozer"],
                "gain": 1.2,
                "pitch": 0.2,
                "spread": 0.35,
                "bangs": ["moldboard"],
            }
        ],
        "model": {
            "file": MESH,
            "rig": RIG,
            "color": [0.86, 0.60, 0.04],
            "frames": [
                {"body": "rear_frame", "at": [0.0, 0.0, 0.0]},
                {"body": "front_frame", "at": [0.0, 0.0, 0.0]},
            ],
        },
        "lamp": [
            {"part": "front_frame", "at": [0.40, 2.10, 6.87], "aim": [0.0, -0.1, 1.0]},
            {"part": "front_frame", "at": [-0.40, 2.10, 6.87], "aim": [0.0, -0.1, 1.0]},
            {"part": "rear_frame", "at": [0.57, 3.38, 2.04], "aim": [0.0, -0.4, 1.0]},
            {"part": "rear_frame", "at": [-0.57, 3.38, 2.04], "aim": [0.0, -0.4, 1.0]},
            {
                "part": "rear_frame",
                "kind": "tail",
                "at": [0.85, 1.02, -2.89],
                "aim": [0.0, 0.0, -1.0],
            },
            {
                "part": "rear_frame",
                "kind": "tail",
                "at": [-0.85, 1.02, -2.89],
                "aim": [0.0, 0.0, -1.0],
            },
            {
                "part": "rear_frame",
                "kind": "backup",
                "at": [0.57, 3.38, 0.51],
                "aim": [0.0, -0.4, -1.0],
            },
        ],
        "exhaust": {
            "part": "rear_frame",
            "at": [-0.35, round(ENGINE["y1"] + 0.58, 3), -1.6],
            "aim": [0.0, 1.0, 0.0],
        },
        "warning_light": {
            "part": "rear_frame",
            "at": [0.0, round(CAB["y1"] + 0.14, 3), round((CAB["z0"] + CAB["z1"]) / 2, 3)],
        },
    }


def rig():
    hubs = [
        ("wheel_fr", 0),
        ("wheel_fl", 1),
        ("wheel_mr", 2),
        ("wheel_ml", 3),
        ("wheel_rr", 4),
        ("wheel_rl", 5),
    ]
    return {
        "road_wheel": [{"part": p, "wheel": w} for p, w in hubs],
        "rigid_axle": [{"part": "axle_front", "wheels": [0, 1], "frame": 1}],
        "beam": [
            {
                "part": "beam_r",
                "frame": 0,
                "at": [-CASE_X, AXLE_Y, 0.0],
                "axis": [1.0, 0.0, 0.0],
                "angle": 0,
            },
            {
                "part": "beam_l",
                "frame": 0,
                "at": [CASE_X, AXLE_Y, 0.0],
                "axis": [1.0, 0.0, 0.0],
                "angle": 1,
            },
        ],
        "cylinder": list(_CYL),
    }
