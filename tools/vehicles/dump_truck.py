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
from geom import add, box, cylinder, lathe, rail, side_prism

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
CAB_Z0, CAB_Z1 = 0.95, 2.35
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


def model():
    m = g.Model(ITEM_ID)
    body = m.part("body", (0.0, 0.0, 0.0))
    _chassis(body)
    _cab(m, body)
    # wheels: front singles, rear duals
    P.wheel(m, "wheel_fl", (TRACK / 2, AXLE_Y, FRONT_Z), 1, TYRE_R, TYRE_W, RIM_R)
    P.wheel(m, "wheel_fr", (-TRACK / 2, AXLE_Y, FRONT_Z), -1, TYRE_R, TYRE_W, RIM_R)
    for tag, z in (("m", MID_Z), ("r", REAR_Z)):
        P.wheel(m, f"wheel_{tag}l", (0.92, AXLE_Y, z), 1, TYRE_R, DUAL_W, RIM_R, dual=True)
        P.wheel(m, f"wheel_{tag}r", (-0.92, AXLE_Y, z), -1, TYRE_R, DUAL_W, RIM_R, dual=True)
    _axles(m)
    _bed(m)
    _hoist(m)
    return m


def _chassis(p):
    # Frame rails, a C channel each side, with crossmembers.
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
    # Front bumper, tow hooks and the steel bumper's face.
    p.add(box((1.24, 0.16, 0.11), (0.0, 0.66, 4.42), chamfer=0.03), "#d0d3d6", "steel")
    for s in (-1, 1):
        p.add(g.lathe([(0.03, -0.04), (0.03, 0.04)], (s * 0.62, 0.55, 4.52), "x", 10), FRAME)
        p.add(box((0.04, 0.07, 0.06), (s * 0.62, 0.55, 4.50)), FRAME)
    # Front springs and steer axle beam; rear suspension hangers.
    for s in (-1, 1):
        p.add(box((0.05, 0.05, 0.70), (s * RAIL_X, 0.72, FRONT_Z)), DARK := P.DARK_STEEL)
        p.add(box((0.08, 0.20, 0.18), (s * RAIL_X, 0.70, TANDEM_Z)), DARK)
    # Fuel tank (left), battery box and step (right), air tanks under the frame.
    p.add(lathe([(0.32, 0.0), (0.32, 1.10)], (0.82, 0.82, 0.62), "z", 28), "#c9ced3", "steel")
    p.add(
        lathe([(0.30, -0.01), (0.30, 1.12)], (0.82, 0.82, 0.62), "z", 28, cap=False),
        "#c9ced3",
        "steel",
    )
    for zz in (0.85, 1.55):
        p.add(box((0.33, 0.03, 0.03), (0.82, 0.82, zz)).moved((0, 0, 0)), FRAME)
    p.add(box((0.28, 0.27, 0.42), (-0.80, 0.82, 1.20), chamfer=0.02), "#2a2c2f")
    for zz in (0.95, 1.45):
        p.add(box((0.20, 0.015, 0.16), (-1.0, 0.62 + (zz - 0.95) * 0.6, zz)), "#c9ced3", "steel")
    for zz in (-0.25, -0.85):
        p.add(g.lathe([(0.13, -0.30), (0.13, 0.30)], (0.0, 0.62, zz), "x", 18), "#2a2c2f")
    # Exhaust stack behind the cab on the right, with its heat shield and a curved cap.
    sx, sz = -1.0, 0.80
    p.add(cylinder((sx, 1.30, sz), (sx, 3.75, sz), 0.085, 18), "#c7cbd0", "steel")
    p.add(cylinder((sx, 2.0, sz), (sx, 3.2, sz), 0.10, 18, cap=False), "#9aa0a6", "steel")
    p.add(cylinder((sx, 3.75, sz), (sx, 3.80, sz - 0.05), 0.085, 18), "#c7cbd0", "steel")
    p.add(rail([(sx, 2.2, sz + 0.02), (sx + 0.06, 2.2, CAB_Z0 + 0.02)], 0.012), FRAME)
    p.add(rail([(sx, 3.0, sz + 0.02), (sx + 0.06, 3.0, CAB_Z0 + 0.02)], 0.012), FRAME)
    # Rear: the light bar, mud flaps, the pintle plate.
    p.add(box((1.20, 0.08, 0.05), (0.0, 1.0, -4.18)), FRAME)
    for s in (-1, 1):
        p.add(box((0.30, 0.32, 0.01), (s * 0.92, 0.42, -3.55)), "#111213")
        p.add(box((0.30, 0.32, 0.01), (s * 0.92, 0.42, -1.05)), "#111213")
        P.lamp_box(p, (s * 0.95, 1.0, -4.24), (0.11, 0.05, 0.02), lens=P.RED_LAMP, aim=(0, 0, -1))
        P.lamp_box(p, (s * 0.65, 1.0, -4.24), (0.06, 0.05, 0.02), lens=P.LAMP, aim=(0, 0, -1))
    p.add(box((0.14, 0.12, 0.06), (0.0, 0.85, -4.24), chamfer=0.01), FRAME)
    p.add(g.lathe([(0.05, -0.05), (0.05, 0.05)], (0.0, 0.85, -4.32), "y", 12), FRAME)
    # Rear fenders over the tandem (quarter fenders) and the tandem's walking beam pivots.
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


def _cab(m, p):
    # Hood: a tilting fibreglass hood narrowing to the grille, the fenders wrapping the steer tyres.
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
            (CAB_Z1, 1.40),
            (2.70, 1.42),
            (3.20, 1.38),
            (3.80, 1.30),
            (4.20, 1.12),
            (4.25, 1.00),
            (3.82, 1.02),
            (3.60, 1.17),
            (3.20, 1.22),
            (2.80, 1.17),
            (2.60, 1.08),
        ]
        p.add(side_prism(fender, x0, x1), PAINT, "paint")
        # The hood's side air intake grille and the hood's flank between hood and fender.
        p.add(box((0.01, 0.16, 0.40), (s * 0.565, 1.62, 2.95), chamfer=0.004), "#202224")
        P.lamp_box(p, (s * 0.86, 1.30, 4.22), (0.20, 0.06, 0.04), aim=(0, 0, 1))
        P.lamp_box(p, (s * 1.22, 1.30, 3.30), (0.02, 0.04, 0.06), lens=P.AMBER, aim=(s, 0, 0))
    # Grille: chrome surround, dark bars.
    p.add(box((0.50, 0.40, 0.02), (0.0, 1.42, 4.335)), P.CHROME, "steel")
    for i in range(8):
        p.add(box((0.46, 0.012, 0.012), (0.0, 1.10 + i * 0.09, 4.355)), "#151617")
    p.add(box((0.13, 0.03, 0.01), (0.0, 1.76, 4.345)), "#d6d6d6")
    # Cab: a day cab with a raked windshield.
    side = [
        (CAB_Z0, 1.32),
        (CAB_Z0, 3.10),
        (1.95, 3.10),
        (2.18, 2.30),
        (CAB_Z1, 2.20),
        (CAB_Z1, 1.32),
    ]
    p.add(side_prism(side, -1.06, 1.06), PAINT, "paint")
    # Windshield, side and back windows (opaque dark glass), the door seams, sun visor and markers.
    p.add(
        g.flat_poly(
            [(-0.98, 2.32, 2.185), (0.98, 2.32, 2.185), (0.98, 3.0, 1.985), (-0.98, 3.0, 1.985)]
        ).moved((0, 0, 0.004)),
        P.GLASS,
    )
    p.add(
        g.flat_poly(
            [(-0.02, 2.31, 2.19), (0.02, 2.31, 2.19), (0.02, 3.01, 1.99), (-0.02, 3.01, 1.99)]
        ).moved((0, 0, 0.007)),
        PAINT,
        "paint",
    )
    for s in (-1, 1):
        x = s * 1.063
        win = [(x, 2.32, 1.28), (x, 3.0, 1.28), (x, 3.0, 1.90), (x, 2.32, 2.08)]
        if s < 0:
            win = [win[0], win[3], win[2], win[1]]
        p.add(g.flat_poly(win), P.GLASS)
        p.add(box((0.006, 0.80, 0.006), (s * 1.064, 1.85, 1.22)), "#5a0a0e")
        p.add(box((0.012, 0.02, 0.14), (s * 1.07, 2.05, 1.95)), "#bcbcbc")  # door handle
        P.mirror(p, (s * 1.06, 2.55, 2.05), (s * 1.42, 2.55, 2.10), facing=(0, 0, -1))
        P.mirror(
            p,
            (s * 1.06, 2.0, 2.15),
            (s * 1.30, 2.05, 2.30),
            half=(0.02, 0.07, 0.07),
            facing=(0, 0, -1),
        )
        P.handrail(p, [(s * 1.08, 1.55, 1.10), (s * 1.10, 2.35, 1.10)], colour="#c7cbd0")
        # Steps under the door.
        for k, y in enumerate((0.70, 1.05)):
            p.add(box((0.16, 0.015, 0.22), (s * (1.02 - 0.08 * k), y, 1.70)), "#c9ced3", "steel")
    p.add(
        g.flat_poly(
            [(0.95, 2.35, 0.948), (-0.95, 2.35, 0.948), (-0.95, 2.95, 0.948), (0.95, 2.95, 0.948)]
        ),
        P.GLASS,
    )
    p.add(box((1.02, 0.04, 0.12), (0.0, 3.06, 2.06), rot=(-15, 0, 0)), "#111213")
    for i in range(5):
        P.lamp_box(
            p, (-0.30 + i * 0.15, 3.12, 1.92), (0.04, 0.02, 0.025), lens=P.AMBER, aim=(0, 0, 1)
        )
    # The wipers turn about their own origin; each has an _axis mark along the turn's axis.
    for s, nm in ((1, "wiper_l"), (-1, "wiper_r")):
        piv = (s * 0.48 - 0.25, 2.34, 2.19)
        w = m.part(nm, piv, "body")
        w.add(box((0.012, 0.36, 0.01), add(piv, (0.0, 0.36, -0.10)), rot=(-15, 0, 0)), "#0e0f10")
        m.part(nm + "_axis", add(piv, (0.0, 0.10, 0.30)), nm)


def _axles(m):
    # Axle housings, drawn by the rig between their hubs; the walking beams of the tandem.
    fa = m.part("axle_front", (0.0, AXLE_Y, FRONT_Z), "body")
    fa.add(box((0.85, 0.07, 0.06), (0.0, AXLE_Y + 0.05, FRONT_Z)), P.DARK_STEEL)
    for tag, z in (("mid", MID_Z), ("rear", REAR_Z)):
        a = m.part(f"axle_{tag}", (0.0, AXLE_Y, z), "body")
        a.add(cylinder((-0.80, AXLE_Y, z), (0.80, AXLE_Y, z), 0.075, 14), P.DARK_STEEL)
        a.add(g.lathe([(0.22, -0.18), (0.22, 0.18)], (0.0, AXLE_Y, z), "x", 20), P.DARK_STEEL)
    for s, nm in ((-1, "beam_r"), (1, "beam_l")):
        b = m.part(nm, (s * 0.62, AXLE_Y + 0.03, TANDEM_Z), "body")
        b.add(
            box(
                (0.05, 0.09, (MID_Z - REAR_Z) / 2 + 0.20),
                (s * 0.62, AXLE_Y + 0.03, TANDEM_Z),
                chamfer=0.02,
            ),
            P.DARK_STEEL,
        )


def _bed(m):
    bed = m.part("bed", HINGE, "body")
    zc, hl = (BED_Z0 + BED_Z1) / 2, (BED_Z1 - BED_Z0) / 2
    # Longitudinals and the floor.
    for s in (-1, 1):
        bed.add(box((0.06, 0.08, hl), (s * 0.43, 1.20, zc)), FRAME)
    bed.add(box((BED_HW + 0.08, 0.04, hl), (0.0, BED_FLOOR - 0.04, zc), chamfer=0.01), BED, "steel")
    # Sides: each a sheet with a top rail and vertical stakes.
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
            box((0.06, 0.06, hl + 0.02), (s * (BED_HW + 0.06), BED_TOP - 0.03, zc), chamfer=0.01),
            BED,
            "steel",
        )
        for i in range(6):
            z = BED_Z0 + 0.35 + i * (BED_Z1 - BED_Z0 - 0.6) / 5
            bed.add(
                box(
                    (0.035, (BED_TOP - BED_FLOOR - 0.1) / 2, 0.05),
                    (s * (BED_HW + 0.09), (BED_TOP + BED_FLOOR) / 2 - 0.03, z),
                    chamfer=0.01,
                ),
                BED,
                "steel",
            )
        bed.add(box((0.05, 0.08, hl), (s * (BED_HW + 0.08), BED_FLOOR + 0.02, zc)), BED, "steel")
        # Corner posts at the rear and the tailgate's hinge ears.
        bed.add(
            box(
                (0.07, (BED_TOP - BED_FLOOR) / 2 + 0.03, 0.06),
                (s * (BED_HW + 0.07), (BED_TOP + BED_FLOOR) / 2, BED_Z0 + 0.02),
                chamfer=0.01,
            ),
            BED,
            "steel",
        )
        bed.add(
            box((0.04, 0.10, 0.10), (s * (BED_HW + 0.10), GATE_PIVOT[1], GATE_PIVOT[2] + 0.04)),
            BED,
            "steel",
        )
    # Headboard and the cab protector (a short canopy over the hoist).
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
                (BED_Z1 + 0.42, BED_TOP + 0.16),
                (BED_Z1 + 0.42, BED_TOP + 0.10),
            ],
            -(BED_HW + 0.10),
            BED_HW + 0.10,
        ),
        BED,
        "steel",
    )
    for i in range(4):
        bed.add(
            box((BED_HW + 0.06, 0.03, 0.025), (0.0, BED_FLOOR + 0.25 + i * 0.28, BED_Z1 + 0.05)),
            BED,
            "steel",
        )
    # Hinge brackets at the rear and the body's rear tail lamps.
    for s in (-1, 1):
        bed.add(box((0.05, 0.10, 0.12), (s * 0.43, 1.18, HINGE[2])), FRAME)
    P.beacon(bed, (0.0, BED_TOP + 0.16, BED_Z1 + 0.30))
    # The tailgate: hung by two arms from the top rails, lifted off the lip by chains as the body tips.
    gate = m.part("tailgate", GATE_PIVOT, "bed")
    gate.add(
        box(
            (BED_HW + 0.09, (BED_TOP - 1.36) / 2, 0.03),
            (0.0, (BED_TOP + 1.36) / 2, BED_Z0 - 0.06),
            chamfer=0.008,
        ),
        BED,
        "steel",
    )
    for i in range(3):
        gate.add(
            box((BED_HW + 0.06, 0.035, 0.03), (0.0, 1.62 + i * 0.36, BED_Z0 - 0.11)), BED, "steel"
        )
    for s in (-1, 1):
        gate.add(
            box(
                (0.04, 0.05, (CHAIN_EYE[2] - GATE_PIVOT[2]) / 2 + 0.05),
                (s * (BED_HW + 0.13), GATE_PIVOT[1] + 0.03, (CHAIN_EYE[2] + GATE_PIVOT[2]) / 2),
            ),
            FRAME,
        )
        gate.add(
            box((0.05, 0.05, 0.05), (s * (BED_HW + 0.13), GATE_PIVOT[1], GATE_PIVOT[2])), FRAME
        )
        gate.add(
            box(
                (0.04, (BED_TOP - 1.36) / 2, 0.035),
                (s * (BED_HW + 0.08), (BED_TOP + 1.36) / 2, BED_Z0 - 0.11),
            ),
            BED,
            "steel",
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
    for i in range(HOIST_STAGES):
        name = f"hoist_stage{i}"
        at = g.add(HOIST_BASE, g.mul(u, i * step))
        stage = m.part(name, at, "body", rot=turn)
        r = 0.12 - i * 0.011
        colour = "#2b2d30" if i == 0 else P.HYD_ROD
        stage.add(cylinder(at, g.add(at, g.mul(u, HOIST_BARREL)), r, 18), colour, "steel")
        stage.add(
            cylinder(
                g.add(at, g.mul(u, HOIST_BARREL - 0.04)),
                g.add(at, g.mul(u, HOIST_BARREL)),
                r + 0.012,
                18,
            ),
            "#2b2d30",
            "steel",
        )
        names.append(name)
    HOIST_ROW = {"parts": names, "from": 2, "to": 3, "stage_len": HOIST_BARREL}
    m["body"].add(box((0.16, 0.06, 0.10), (0.0, HOIST_BASE[1] - 0.05, HOIST_BASE[2])), FRAME)
    # The doghouse bracket from the headboard out to the top pin.
    reach = HOIST_TOP[2] - BED_Z1
    m["bed"].add(box((0.16, 0.10, reach / 2), (0.0, HOIST_TOP[1], BED_Z1 + reach / 2)), FRAME)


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
