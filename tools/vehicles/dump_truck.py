"""Tandem-axle dump truck: a 6x4 conventional chassis with an 18 yd3 steel body and a front-mount
telescopic hoist, the class of truck that hauls on every road and site job.

Figures, with their basis:
- Wheelbase 5.50 m and tandem spread 1.37 m (54 in): typical of a vocational 6x4 with a 16 ft
  body (manufacturer body-builder guides list 200 to 230 in wheelbases). Inference, not one model.
- Tyres 11R22.5, 1.054 m outside diameter: the common steer and drive size (tyre data books).
- Empty mass 14.1 t (chassis and cab 10.8 t, body and hoist 3.0 t, tailgate 0.35 t), with about
  5.4 t on the steer axle: within the range body builders publish for this class. Inference.
- Engine 13 L class, 2,500 N m peak torque, 2,100 rpm governed: the published range for 12.8 to
  13 L vocational diesels (455 to 505 hp ratings).
- Six forward ratios spanning 7.5 to 1.0 with a 4.10 final drive: a simplification of an 18-speed
  box to the six the game's road drive shifts by speed. Top speed 105 km/h at 2,000 rpm.
- Body 4.65 m long inside, 2.30 m wide, 1.30 m sides: 13.9 m3 struck (18 yd3).
"""

import geom as g
import parts as P
import voices as V
from geom import add, box, cylinder, lathe, side_prism

MOD_ID = "dtv_dump_truck"
ITEM_ID = "dtv_tandem_dump"
NAME = "Tandem dump truck"
MESH = "dtv_tandem_dump.mesh"
RIG = "dtv_tandem_dump_rig.toml"

# --- layout (item frame, metres)
TYRE_R, TYRE_W, RIM_R = 0.527, 0.28, 0.286
FRONT_Z, MID_Z, REAR_Z = 3.20, -1.615, -2.985
TANDEM_Z = 0.5 * (MID_Z + REAR_Z)
TRACK = 2.04  # wheel centres; the duals' pair centre on the rear axles
DUAL_W = 0.60
AXLE_Y = TYRE_R
RAIL_X, RAIL_Y0, RAIL_Y1 = 0.43, 0.80, 1.10
FRAME_Z0, FRAME_Z1 = -4.15, 4.30
CAB_Z0, CAB_Z1 = 1.08, 2.35  # the cab's back stands clear of the hoist
BED_Z0, BED_Z1 = -4.10, 0.55  # rear, front of the dump body
BED_FLOOR, BED_TOP, BED_HW = 1.38, 2.68, 1.15
HINGE = (0.0, 1.20, -4.05)  # the body's tip hinge, on the frame's rear end
GATE_PIVOT = (0.0, 2.74, -4.12)  # the tailgate's arms turn here, on the body's top rails
CHAIN_EYE = (1.22, 2.80, -3.35)  # on the +x arm; the -x side is mirrored
CHAIN_ANCHOR = (0.50, 1.02, -3.40)  # on the chassis frame rail
# The hoist's pins. The top pin stands on a bracket 0.35 m ahead of the headboard, low enough that
# the ram stays clear of the body's front edge through the whole tip (checked at every degree to
# 50 with about 0.12 m to spare), as a front-mount hoist's doghouse bracket does.
HOIST_BASE = (0.0, 1.15, 0.80)
HOIST_TOP = (0.0, 1.90, 0.92)
HOIST_BARREL = 0.72  # each stage's length: the closed ram is 0.76 m, fully drawn out 4.9 m

PAINT = "#a3121a"  # the cab and hood, drawn by the paint slot in [model] color
BED = "#c7c9c8"
FRAME = "#18191b"

# The paint areas the Blender pass draws: a red cab and hood over a black frame, and a light grey
# steel body, a common fleet scheme.
PAINT_AREAS = {"cab": [0.64, 0.07, 0.10], "dump_body": [0.66, 0.67, 0.66]}


def layout():
    """The measures every truck.* spec carries: the Blender pass (blender/detail_truck.py) builds
    the detailed parts from these, in the item's frame."""
    return {
        "tyre_r": TYRE_R,
        "front_z": FRONT_Z,
        "mid_z": MID_Z,
        "rear_z": REAR_Z,
        "tandem_z": TANDEM_Z,
        "axle_y": AXLE_Y,
        "rail_x": RAIL_X,
        "rail_y0": RAIL_Y0,
        "rail_y1": RAIL_Y1,
        "frame_z0": FRAME_Z0,
        "frame_z1": FRAME_Z1,
        "cab_z0": CAB_Z0,
        "cab_z1": CAB_Z1,
        "bed_z0": BED_Z0,
        "bed_z1": BED_Z1,
        "bed_floor": BED_FLOOR,
        "bed_top": BED_TOP,
        "bed_hw": BED_HW,
        "hinge": list(HINGE),
        "gate_pivot": list(GATE_PIVOT),
        "chain_eye": list(CHAIN_EYE),
        "chain_anchor": list(CHAIN_ANCHOR),
        "hoist_base": list(HOIST_BASE),
        "hoist_top": list(HOIST_TOP),
    }


def model():
    m = g.Model(ITEM_ID)
    body = m.part("body", (0.0, 0.0, 0.0))
    _chassis(m, body)
    _cab(m, body)
    # wheels: front singles with a rib steer tread, rear duals with a block drive tread
    for nm, x, side in (("wheel_fl", TRACK / 2, 1), ("wheel_fr", -TRACK / 2, -1)):
        P.wheel(
            m, nm, (x, AXLE_Y, FRONT_Z), side, TYRE_R, TYRE_W, RIM_R, lug_depth=0.016, style="steer"
        )
    for tag, z in (("m", MID_Z), ("r", REAR_Z)):
        for side, sfx in ((1, "l"), (-1, "r")):
            P.wheel(
                m,
                f"wheel_{tag}{sfx}",
                (side * 0.92, AXLE_Y, z),
                side,
                TYRE_R,
                DUAL_W,
                RIM_R,
                dual=True,
                lugs=20,
                lug_depth=0.02,
                style="drive",
            )
    _axles(m)
    _bed(m)
    _hoist(m)
    return m


def _chassis(m, p):
    lay = layout()
    # Frame rails, a C channel each side, with crossmembers; the front springs and the tandem's
    # hangers; the engine's sump and the gearbox; the drive shafts; the rear light bar, pintle hook,
    # mud flaps and quarter fenders.
    p.spec("truck.frame", **lay)
    with g.tagged("truck.frame"):
        for s in (-1, 1):
            x = s * RAIL_X
            p.add(
                box(
                    (0.05, 0.15, (FRAME_Z1 - FRAME_Z0) / 2),
                    (x, (RAIL_Y0 + RAIL_Y1) / 2, (FRAME_Z1 + FRAME_Z0) / 2),
                    chamfer=0.01,
                ),
                FRAME,
            )
        for z in (4.0, 2.4, 0.9, -0.6, -1.0, -2.3, -3.5, -4.05):
            p.add(box((RAIL_X - 0.05, 0.10, 0.06), (0.0, 0.95, z)), FRAME)
        for s in (-1, 1):
            p.add(box((0.05, 0.05, 0.70), (s * RAIL_X, 0.72, FRONT_Z)), P.DARK_STEEL)
            p.add(box((0.08, 0.20, 0.18), (s * RAIL_X, 0.70, TANDEM_Z)), P.DARK_STEEL)
        p.add(box((1.20, 0.08, 0.05), (0.0, 1.0, -4.18)), FRAME)
        for s in (-1, 1):
            p.add(box((0.30, 0.32, 0.01), (s * 0.92, 0.42, -3.55)), "#111213")
            p.add(box((0.30, 0.32, 0.01), (s * 0.92, 0.42, -1.05)), "#111213")
        p.add(box((0.14, 0.12, 0.06), (0.0, 0.85, -4.24), chamfer=0.01), FRAME)
        p.add(g.lathe([(0.05, -0.05), (0.05, 0.05)], (0.0, 0.85, -4.32), "y", 12), FRAME)
        for s in (-1, 1):
            for z in (MID_Z, REAR_Z):
                p.add(
                    g.plate(
                        [(z + 0.62, 1.05), (z + 0.45, 1.16), (z + 0.15, 1.20)],
                        s * 0.62 if s > 0 else -1.24,
                        1.24 if s > 0 else -0.62,
                        0.006,
                    ),
                    "#1d1e20",
                )
    for s in (-1, 1):
        P.lamp_box(p, (s * 0.95, 1.0, -4.24), (0.11, 0.05, 0.02), lens=P.RED_LAMP, aim=(0, 0, -1))
        P.lamp_box(p, (s * 0.65, 1.0, -4.24), (0.06, 0.05, 0.02), lens=P.LAMP, aim=(0, 0, -1))
    # The front bumper with its tow hooks.
    p.spec("truck.bumper", **lay)
    with g.tagged("truck.bumper"):
        p.add(box((1.24, 0.16, 0.11), (0.0, 0.66, 4.42), chamfer=0.03), "#d0d3d6", "steel")
        for s in (-1, 1):
            p.add(g.lathe([(0.03, -0.04), (0.03, 0.04)], (s * 0.62, 0.55, 4.52), "x", 10), FRAME)
            p.add(box((0.04, 0.07, 0.06), (s * 0.62, 0.55, 4.50)), FRAME)
    # Fuel tank (left), battery box (right), the cab steps and the air tanks.
    p.spec("truck.tanks", **lay)
    with g.tagged("truck.tanks"):
        p.add(lathe([(0.32, 0.0), (0.32, 1.10)], (0.82, 0.82, 0.62), "z", 28), "#c9ced3", "steel")
        p.add(box((0.28, 0.27, 0.42), (-0.80, 0.82, 1.20), chamfer=0.02), "#2a2c2f")
        for s in (-1, 1):
            for k, y in enumerate((0.70, 1.05)):
                p.add(
                    box((0.16, 0.015, 0.22), (s * (0.90 - 0.04 * k), y, 2.03)), "#c9ced3", "steel"
                )
        for s in (-1, 1):
            p.add(
                g.lathe([(0.12, -0.45), (0.12, 0.45)], (s * 0.62, 0.86, -0.08), "z", 18), "#2a2c2f"
            )
    # Exhaust stack behind the cab on the right, with its heat shield and a curved tip.
    p.spec("truck.exhaust", **lay)
    with g.tagged("truck.exhaust"):
        sx, sz = -1.0, 0.80
        p.add(cylinder((sx, 1.30, sz), (sx, 3.75, sz), 0.085, 18), "#c7cbd0", "steel")
        p.add(cylinder((sx, 2.0, sz), (sx, 3.2, sz), 0.10, 18, cap=False), "#9aa0a6", "steel")
        p.add(cylinder((sx, 3.75, sz), (sx, 3.80, sz - 0.05), 0.085, 18), "#c7cbd0", "steel")


def _cab(m, p):
    lay = layout()
    # Hood: a tilting one-piece hood and fenders narrowing to the grille, the headlamps in the
    # fenders' fronts.
    p.spec("truck.hood", **lay)
    with g.tagged("truck.hood"):
        hood = [
            (CAB_Z1, 1.35),
            (CAB_Z1, 1.98),
            (3.10, 1.97),
            (4.12, 1.86),
            (4.30, 1.78),
            (4.33, 1.02),
            (4.10, 0.98),
            (2.35, 1.02),
        ]
        p.add(side_prism(hood, -0.56, 0.56), PAINT, "paint")
        for s in (-1, 1):
            x0, x1 = (0.56, 1.24) if s > 0 else (-1.24, -0.56)
            fender = [
                (CAB_Z1, 1.08),
                (CAB_Z1, 1.42),
                (4.20, 1.40),
                (4.27, 1.00),
                (3.60, 1.00),
                (3.20, 1.15),
                (2.92, 1.08),
            ]
            p.add(side_prism(fender, x0, x1), PAINT, "paint")
        p.add(box((0.50, 0.40, 0.02), (0.0, 1.42, 4.335)), P.CHROME, "steel")
    # Cab: a day cab with a raked windshield, its glass, doors, roof fittings, steps and air cleaner.
    p.spec("truck.cab", **lay)
    with g.tagged("truck.cab"):
        side = [
            (CAB_Z0, 1.32),
            (CAB_Z0, 3.10),
            (1.95, 3.10),
            (2.18, 2.30),
            (CAB_Z1, 2.20),
            (CAB_Z1, 1.32),
        ]
        p.add(side_prism(side, -1.06, 1.06), PAINT, "paint")
        p.add(
            g.flat_poly(
                [(-0.98, 2.32, 2.185), (0.98, 2.32, 2.185), (0.98, 3.0, 1.985), (-0.98, 3.0, 1.985)]
            ).moved((0, 0, 0.004)),
            P.GLASS,
        )
        p.add(box((1.02, 0.04, 0.12), (0.0, 3.06, 2.06), rot=(-15, 0, 0)), "#111213")
    for s in (-1, 1):
        P.mirror(p, (s * 1.05, 2.55, 2.05), (s * 1.42, 2.55, 2.10), facing=(0, 0, -1))
        P.mirror(
            p,
            (s * 1.06, 2.0, 2.15),
            (s * 1.30, 2.05, 2.30),
            half=(0.02, 0.07, 0.07),
            facing=(0, 0, -1),
        )
        P.handrail(
            p,
            [
                (s * 1.055, 1.62, 1.20),
                (s * 1.11, 1.66, 1.20),
                (s * 1.11, 2.30, 1.20),
                (s * 1.055, 2.34, 1.20),
            ],
            colour="#c7cbd0",
        )
    # The wipers turn about their own origin; each has an _axis mark along the turn's axis.
    for s, nm in ((1, "wiper_l"), (-1, "wiper_r")):
        piv = (s * 0.48 - 0.25, 2.34, 2.19)
        w = m.part(nm, piv, "body")
        w.spec("truck.wiper", pivot=list(piv), **lay)
        with g.tagged("truck.wiper"):
            w.add(
                box((0.012, 0.36, 0.01), add(piv, (0.0, 0.36, -0.10)), rot=(-15, 0, 0)), "#0e0f10"
            )
        m.part(nm + "_axis", add(piv, (0.0, 0.10, 0.30)), nm)


def _axles(m):
    # Axle housings, drawn by the rig between their hubs; the walking beams of the tandem.
    lay = layout()
    fa = m.part("axle_front", (0.0, AXLE_Y, FRONT_Z), "body")
    fa.spec("truck.axle", at=[0.0, AXLE_Y, FRONT_Z], axle="front", **lay)
    with g.tagged("truck.axle"):
        fa.add(box((0.85, 0.07, 0.06), (0.0, AXLE_Y + 0.05, FRONT_Z)), P.DARK_STEEL)
    for tag, z in (("mid", MID_Z), ("rear", REAR_Z)):
        a = m.part(f"axle_{tag}", (0.0, AXLE_Y, z), "body")
        a.spec("truck.axle", at=[0.0, AXLE_Y, z], axle=tag, **lay)
        with g.tagged("truck.axle"):
            a.add(cylinder((-0.80, AXLE_Y, z), (0.80, AXLE_Y, z), 0.075, 14), P.DARK_STEEL)
            a.add(g.lathe([(0.22, -0.18), (0.22, 0.18)], (0.0, AXLE_Y, z), "x", 20), P.DARK_STEEL)
    for s, nm in ((-1, "beam_r"), (1, "beam_l")):
        b = m.part(nm, (s * 0.62, AXLE_Y + 0.03, TANDEM_Z), "body")
        b.spec("truck.beam", side=s, **lay)
        with g.tagged("truck.beam"):
            b.add(
                box(
                    (0.05, 0.09, (MID_Z - REAR_Z) / 2 + 0.20),
                    (s * 0.62, AXLE_Y + 0.03, TANDEM_Z),
                    chamfer=0.02,
                ),
                P.DARK_STEEL,
            )


def _bed(m):
    lay = layout()
    bed = m.part("bed", HINGE, "body")
    zc, hl = (BED_Z0 + BED_Z1) / 2, (BED_Z1 - BED_Z0) / 2
    bed.spec("truck.body", **lay)
    with g.tagged("truck.body"):
        bed.add(
            box((BED_HW + 0.08, 0.04, hl), (0.0, BED_FLOOR - 0.04, zc), chamfer=0.01), BED, "steel"
        )
        for s in (-1, 1):
            x = s * (BED_HW + 0.04)
            bed.add(
                box(
                    (0.03, (BED_TOP - BED_FLOOR) / 2, hl),
                    (x, (BED_TOP + BED_FLOOR) / 2, zc),
                    chamfer=0.008,
                ),
                BED,
                "steel",
            )
            bed.add(
                box((0.06, 0.06, hl + 0.02), (s * (BED_HW + 0.06), BED_TOP - 0.03, zc)),
                BED,
                "steel",
            )
        bed.add(
            box(
                (BED_HW + 0.10, (BED_TOP - BED_FLOOR) / 2 + 0.06, 0.04),
                (0.0, (BED_TOP + BED_FLOOR) / 2 + 0.06, BED_Z1),
                chamfer=0.01,
            ),
            BED,
            "steel",
        )
        bed.add(
            side_prism(
                [
                    (BED_Z1, BED_TOP + 0.04),
                    (BED_Z1, BED_TOP + 0.14),
                    (BED_Z1 + 0.38, BED_TOP + 0.16),
                    (BED_Z1 + 0.38, BED_TOP + 0.10),
                ],
                -(BED_HW + 0.10),
                BED_HW + 0.10,
            ),
            BED,
            "steel",
        )
        # The doghouse bracket from the headboard out to the hoist's top pin.
        reach = HOIST_TOP[2] - BED_Z1
        bed.add(box((0.16, 0.10, reach / 2), (0.0, HOIST_TOP[1], BED_Z1 + reach / 2)), FRAME)
    P.beacon(bed, (0.0, BED_TOP + 0.16, BED_Z1 + 0.30))
    # The tailgate: hung by two arms from the top rails, lifted off the lip by chains as the body tips.
    gate = m.part("tailgate", GATE_PIVOT, "bed")
    gate.spec("truck.gate", **lay)
    with g.tagged("truck.gate"):
        gate.add(
            box(
                (BED_HW + 0.09, (BED_TOP - 1.36) / 2, 0.03),
                (0.0, (BED_TOP + 1.36) / 2, BED_Z0 - 0.06),
                chamfer=0.008,
            ),
            BED,
            "steel",
        )
        for s in (-1, 1):
            gate.add(
                box(
                    (0.04, 0.05, (CHAIN_EYE[2] - GATE_PIVOT[2]) / 2 + 0.05),
                    (s * (BED_HW + 0.13), GATE_PIVOT[1] + 0.03, (CHAIN_EYE[2] + GATE_PIVOT[2]) / 2),
                ),
                FRAME,
            )


HOIST_STAGES = 7


def _hoist(m):
    # The body hoist, a front-mount telescopic ram between a frame crossmember and the headboard:
    # five nested stages, the largest at the base. The rig's [[telescope]] row spreads them along
    # the line between the two pins as the body tips; at rest they are spread the same way.
    global HOIST_ROW
    d = g.sub(HOIST_TOP, HOIST_BASE)
    span = g.length(d)
    u = g.norm(d)
    turn = g.look_matrix(d)
    step = (span - HOIST_BARREL) / (HOIST_STAGES - 1)
    names = []
    lay = layout()
    for i in range(HOIST_STAGES):
        name = f"hoist_stage{i}"
        at = g.add(HOIST_BASE, g.mul(u, i * step))
        stage = m.part(name, at, "body", rot=turn)
        r = 0.12 - i * 0.011
        stage.spec(
            "truck.hoist", stage=i, at=list(at), axis=list(u), r=r, length=HOIST_BARREL, **lay
        )
        with g.tagged("truck.hoist"):
            colour = "#2b2d30" if i == 0 else P.HYD_ROD
            stage.add(cylinder(at, g.add(at, g.mul(u, HOIST_BARREL)), r, 18), colour, "steel")
        names.append(name)
    HOIST_ROW = {"parts": names, "from": 2, "to": 3, "stage_len": HOIST_BARREL}


HOIST_ROW = None


# ------------------------------------------------------------------------------- the item file
def item():
    load_reach = abs(((BED_Z0 + BED_Z1) / 2) - HINGE[2])
    return {
        "name": NAME,
        "body": [
            {
                "#": "The chassis and cab. Its centre of mass puts about 5.4 t of the empty 14.1 t on the steer axle.",
                "name": "chassis",
                "part": "body",
                "mass": 10800,
                "center_of_mass": [0.0, 1.0, 0.30],
                "inertia_box": [
                    {"box": [0.5, 0.25, 4.2], "at": [0.0, 0.95, 0.10]},
                    {"box": [1.05, 0.85, 0.70], "at": [0.0, 2.2, 1.65]},
                    {"box": [0.55, 0.45, 1.0], "at": [0.0, 1.45, 3.30]},
                ],
                "shape": [
                    {"box": [0.48, 0.16, 4.22], "at": [0.0, 0.95, 0.075]},
                    {"box": [1.06, 0.89, 0.70], "at": [0.0, 2.21, 1.65]},
                    {"box": [0.56, 0.48, 0.98], "at": [0.0, 1.50, 3.33]},
                    {"box": [1.24, 0.17, 0.11], "at": [0.0, 0.66, 4.42]},
                    {"box": [0.33, 0.33, 0.55], "at": [0.82, 0.82, 1.17]},
                ],
            },
            {
                "#": "The dump body, on its tip hinge at the frame's rear: a steel hopper that bears on what it tips onto.",
                "name": "bed",
                "origin": list(HINGE),
                "part": "bed",
                "mass": 3350,
                "bears": True,
                "grains": True,
                "shape": [
                    {
                        "hopper": {
                            "floor_half_width": BED_HW - 0.06,
                            "rail_half_width": BED_HW,
                            "floor_y": BED_FLOOR,
                            "knee_y": BED_FLOOR + 0.10,
                            "rail_y": BED_TOP,
                            "front_z": BED_Z1,
                            "chute_z": BED_Z0 + 0.40,
                            "lip_z": BED_Z0,
                            "lip_rise": 0.06,
                            "front_lean_deg": 0.0,
                            "thickness": 0.06,
                        }
                    },
                    {
                        "box": [BED_HW + 0.12, 0.05, 0.22],
                        "at": [0.0, BED_TOP + 0.11, BED_Z1 + 0.21],
                    },
                ],
            },
        ],
        "joint": [
            {
                "name": "dump",
                "kind": "hinge",
                "parent": "chassis",
                "child": "bed",
                "at": list(HINGE),
                "axis": [-1.0, 0.0, 0.0],
                "min_deg": 0,
                "max_deg": 50,
            },
        ],
        "seat": [
            {
                "name": "cab",
                "body": "chassis",
                "eye": [0.50, 2.62, 1.50],
                "spring": {"hz": 1.4, "damping": 0.45, "travel": 0.05},
                "fov_deg": 72,
                "chase_set": "drive",
                "chase_speed_full": 25,
                "chase_distance_scale": 1.35,
            }
        ],
        "engine": [
            {"name": "engine", "seat": "cab", "start_s": 1.1, "idle_rpm": 650, "rated_rpm": 2100}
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
                "name": "dump_ctl",
                "label": "Dump body",
                "kind": "axis",
                "ends": ["lower", "raise"],
                "key": "R / F",
                "pad": "d-pad up / d-pad down",
            },
            {
                "name": "hitch_ctl",
                "label": "Hitch",
                "kind": "press",
                "key": "H",
                "pad": "d-pad left",
            },
        ],
        "pump": [{"name": "pump", "engine": "engine"}],
        "ram": [
            {
                "#": "The hoist. About 17 s from down to full tip, as a body hoist on a PTO pump.",
                "name": "hoist",
                "joint": "dump",
                "pump": "pump",
                "ask": "dump_ctl.value",
                "rate_deg": 3.0,
                "relief": 1500000,
                "load": {"container": "box", "reach": round(load_reach, 3)},
            }
        ],
        "wheels": {
            "radius": TYRE_R,
            "width": 0.50,
            "mass": 160,
            "suspension_min": 0.0,
            "suspension_max": 0.10,
            "suspension_freq": 1.7,
            "suspension_damping": 0.55,
            "rim_radius": RIM_R,
            "friction": 1.0,
            "longitudinal_friction": 0.8,
            "lateral_friction": 0.8,
            "tyre_pressure": 760,
            "shear_gain": 2.0,
            "slide_shear": 0.8,
            "wear": 2,
            "color": [0.12, 0.12, 0.13],
            "rolling_resistance": 0.012,
            "compact_depth": 0.35,
        },
        "axle": [
            {"name": "front_axle", "body": "chassis", "z": FRONT_Z, "y": AXLE_Y, "track": TRACK},
            {"name": "mid_axle", "body": "chassis", "z": MID_Z, "y": AXLE_Y, "track": 1.84},
            {"name": "rear_axle", "body": "chassis", "z": REAR_Z, "y": AXLE_Y, "track": 1.84},
        ],
        "bogie": [
            {"name": "tandem", "axles": ["mid_axle", "rear_axle"], "pitch_max_deg": 9, "rate": 0.8}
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
                "steer_max_deg": 40,
                "steer_rate": 0.9,
                "brake_torque": 14000,
                "max_speed": 29.0,
                "limited_slip": 1.6,
                "engine_torque": 2500,
                "torque_curve": [0.62, 1.0, 0.78],
                "torque_peak_at": 0.45,
                "shift_up_frac": 0.90,
                "shift_down_idle": 1.7,
                "engine_inertia": 3.5,
                "gear_ratios": [7.5, 4.6, 3.0, 1.9, 1.32, 1.0],
                "reverse_ratios": [-7.0],
                "differential_ratio": 4.10,
            }
        ],
        "hitch": [
            {
                "name": "hitch",
                "body": "chassis",
                "at": [0.0, 0.85, -4.32],
                "couple": "hitch_ctl.value",
                "brake": "drive.brake",
                "unseated": "brake",
            }
        ],
        "container": [
            {
                "name": "box",
                "body": "bed",
                "crown": 0.55,
                "load_rise": 0.30,
                "metal": True,
                "tip": "dump",
                "sells": True,
            }
        ],
        "tailgate": [
            {
                "#": "A top-hung gate, lifted off the lip by its chains once the body tips past their slack.",
                "name": "gate",
                "container": "box",
                "pivot": list(GATE_PIVOT),
                "foot": [0.0, BED_FLOOR - 0.02, BED_Z0 - 0.06],
                "bend": [0.0, BED_FLOOR + 0.30, BED_Z0 - 0.06],
                "top": [0.0, BED_TOP, BED_Z0 - 0.06],
                "half_width": BED_HW + 0.08,
                "thickness": 0.05,
                "open_deg": 3,
                "chain_eye": list(CHAIN_EYE),
                "chain_slack": 0.30,
                "chain_anchor": {"body": "chassis", "at": list(CHAIN_ANCHOR)},
                "part": "tailgate",
            }
        ],
        "recovery": [
            {"body": "chassis", "side": "front", "at": [0.62, 0.55, 4.55], "drawn": False},
            {"body": "chassis", "side": "front", "at": [-0.62, 0.55, 4.55], "drawn": False},
            {"body": "chassis", "side": "rear", "at": [0.0, 0.85, -4.32], "drawn": False},
        ],
        **V.wheeled("truck", horn_take="horn_1", horn_pitch=1.0),
        "bed_voice": [V.bed("box")],
        "jolt_voice": [V.jolt(["chassis"])],
        "model": {
            "file": MESH,
            "rig": RIG,
            "color": [0.64, 0.07, 0.10],
            "frames": [
                {"body": "chassis", "at": [0.0, 0.0, 0.0]},
                {"tailgate": "gate"},
                {"body": "chassis", "at": list(HOIST_BASE)},
                {"body": "bed", "at": list(HOIST_TOP)},
            ],
        },
        "lamp": [
            {"part": "body", "at": [0.86, 1.30, 4.27], "aim": [0.0, -0.05, 1.0]},
            {"part": "body", "at": [-0.86, 1.30, 4.27], "aim": [0.0, -0.05, 1.0]},
            {"part": "body", "kind": "tail", "at": [0.95, 1.0, -4.27], "aim": [0.0, 0.0, -1.0]},
            {"part": "body", "kind": "tail", "at": [-0.95, 1.0, -4.27], "aim": [0.0, 0.0, -1.0]},
            {"part": "body", "kind": "backup", "at": [0.65, 1.0, -4.27], "aim": [0.0, -0.2, -1.0]},
            {"part": "body", "kind": "backup", "at": [-0.65, 1.0, -4.27], "aim": [0.0, -0.2, -1.0]},
            {"part": "body", "kind": "marker", "at": [0.0, 3.14, 1.95], "aim": [0.0, 0.0, 1.0]},
        ],
        "wipers": {"sweep_deg": 85, "period_s": 1.4},
        "exhaust": {"part": "body", "at": [-1.0, 3.80, 0.74], "aim": [0.0, 1.0, -0.2]},
        "warning_light": {"part": "bed", "at": [0.0, BED_TOP + 0.24, BED_Z1 + 0.30]},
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
        "rigid_axle": [
            {"part": "axle_front", "wheels": [0, 1], "frame": 0},
            {"part": "axle_mid", "wheels": [2, 3], "frame": 0},
            {"part": "axle_rear", "wheels": [4, 5], "frame": 0},
        ],
        "beam": [
            {
                "part": "beam_r",
                "frame": 0,
                "at": [-0.62, AXLE_Y + 0.03, TANDEM_Z],
                "axis": [1.0, 0.0, 0.0],
                "angle": 0,
            },
            {
                "part": "beam_l",
                "frame": 0,
                "at": [0.62, AXLE_Y + 0.03, TANDEM_Z],
                "axis": [1.0, 0.0, 0.0],
                "angle": 1,
            },
        ],
        "telescope": [HOIST_ROW],
        "posed": [{"part": "tailgate", "frame": 1}],
    }
