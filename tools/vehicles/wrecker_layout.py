"""Layout of the heavy off-road wrecker, shared by its Blender model and its item generator.

Item frame: +x the machine's left, +y up, +z forward, metres, y = 0 the ground at rest.

Figures, with their basis:
- Wheelbase 155 in (3.937 m), length 240 in (6.096 m), width 96 in (2.438 m), 54 in tyres
  (1.372 m), 4x4, 14,450 lb (6,555 kg): the builder's published spec sheet.
- 20 in double-beadlock rims, the tyres run at 8 to 10 psi: this repository's owner's account of the
  builder's tyre-change video. The captions of the builder's two mid-2026 shop videos were searched
  and do not state either figure; one states the 54 in tyre again.
- The tyre and wheel as drawn: stills of the builder's July 2026 hub-service video, the wheels off the
  truck. A rounded bias-ply mud tyre, long and short lugs in turn that wrap onto the sidewall; a dark
  steel wheel, a bolted beadlock ring, ten wheel nuts round a dark hub cover. The wheel with its ring
  is 0.36 to 0.45 of the tyre across in those stills, which a 20 in rim fits.
- The beadlock ring's radius, the rim's width, the lug count and the section's shape: inference from
  those stills.
- Tyre width 0.44 m and the track 1.99 m between tyre centres: the 96 in width less one tyre.
  Inference.
- Cab, hood, rack, boom and deck: scaled off near side-on video stills against the 54 in tyre
  and the 155 in wheelbase (the builder's channel). Inference, within about 0.1 m.
"""

TYRE_R, TYRE_W, RIM_R = 0.686, 0.46, 0.254
RING_R, RIM_HW = 0.29, 0.17  # the beadlock rings' outer radius, and half the rim's width
TYRE_KPA = 62  # 9 psi, the middle of 8 to 10
FRONT_Z, REAR_Z = 1.9685, -1.9685  # 3.937 m wheelbase about the origin
TRACK = 1.99  # tyre centre to tyre centre: 2.438 m overall less one tyre width
AXLE_Y = TYRE_R
LENGTH_Z0, LENGTH_Z1 = -3.048, 3.048  # 6.096 m overall

# The rails stand close together so a tyre at full lock, front or rear, turns clear of them.
RAIL_X, RAIL_Y0, RAIL_Y1 = 0.30, 0.84, 1.02
# What every part near a tyre is kept clear of: the tyre turned this far either way about its hub on
# either axle (the item's lock is STEER_DEG; the rear axle does not steer yet), and lifted this far
# over its height at rest (the struts' travel over rest is 0.08 m).
STEER_DEG, CLEAR_DEG, CLEAR_BUMP = 32, 35, 0.10
COIL_X = 0.45  # the coil-overs, inboard of the tyres' sweep
HEADLAMP_X, HEADLAMP_Y = 0.60, 1.62  # over the tyres' tops at full bump
BUMPER_HW = 0.36  # the front bumper's half width, inside the tyres' sweep
TOOLBOX_Z, TOOLBOX_HZ = -1.03, 0.23  # clear ahead of the rear tyres turned
FRAME_Z0, FRAME_Z1 = -2.80, 2.20

# A 1950s International cab and hood, set low between the tyres; no fenders over the front tyres.
HOOD_Z0, HOOD_Z1 = 0.36, 2.05
HOOD_Y0, HOOD_Y1 = 1.34, 1.86
HOOD_HW = 0.80
CAB_Z0, CAB_Z1 = -0.68, 0.38
CAB_FLOOR, CAB_BELT, CAB_ROOF = 0.86, 1.86, 2.40
CAB_HW = 0.88

DECK_Y = 1.06
DECK_Z0, DECK_Z1 = -2.78, -0.72
DECK_HW = 0.36  # between the rear tyres turned
RACK_Z, RACK_X, RACK_TOP = -0.80, 0.78, 2.36  # the headache rack's two posts behind the cab

# The boom, as on the truck: two box rails with a perforated web between them, pivoted on a pedestal
# behind the toolboxes, pointing back and up, its head two large ear plates with holes and two sheave
# shafts, pushed up by two long rams from low in the pedestal to under the rails near the head. An inner boom slides out between the rails.
# The winch lines run from a drum across the headache rack's top back to the head's upper sheaves.
# Pivot, length and angle: scaled off side-on stills against the 155 in wheelbase. Inference.
BOOM_PIVOT = (0.0, 1.60, -1.12)
BOOM_L = 1.62  # pivot to the head's sheave shaft
REST_DEG = 36.0
BOOM_MIN_DEG, BOOM_MAX_DEG = -20.0, 22.0  # from rest: 16 to 58 degrees over level
BOOM_RAIL_X = 0.19  # the rails' middles either side
EXT_L = 1.05  # the inner boom's length
EXT_OUT = 0.50  # how far the inner boom slides out
RAM_BASE_Z, RAM_BASE_Y = -1.02, 1.14  # the rams' base pins, low in the pedestal
RAM_END_D, RAM_END_UP = 1.35, -0.13  # the rams' rod pins, under the rails near the head
RAM_X = BOOM_RAIL_X
RAM_BARREL = 1.00
DRUM = (0.0, RACK_TOP + 0.14, RACK_Z - 0.06)  # the winch drum across the rack's top
WINCH_MOUNT = (0.0, 1.08, 2.36)
HITCH = (0.0, 0.88, -2.86)


def boom_point(d, up=0.0):
    """The point d metres along the boom from its pivot, up metres square above its line, at rest."""
    import math

    a = math.radians(REST_DEG)
    return (
        0.0,
        BOOM_PIVOT[1] + d * math.sin(a) + up * math.cos(a),
        BOOM_PIVOT[2] - d * math.cos(a) + up * math.sin(a),
    )


def boom_axis():
    import math

    a = math.radians(REST_DEG)
    return (0.0, math.sin(a), -math.cos(a))


def chain_points():
    """Where a tow chain or a winch line hooks on, each drawn on the model as a D-ring shackle:
    (body, side, name, centre, bow, pin). The bow stands out along `bow`, the pin lies along `pin`, and a
    hook goes at the centre plus 0.04 m along the bow. A pair on each bumper, a pair under the boom's
    head, and three each side: the rock slider, the toolbox's mount
    and the rear bumper's end. The side points' places are this model's own."""
    import math

    a = math.radians(REST_DEG)
    down = (0.0, -math.cos(a), -math.sin(a))  # square to the boom, under it
    _, hy, hz = boom_point(BOOM_L + 0.05, -0.25)
    x, z = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)
    pts = []
    for s, side in ((1, "left"), (-1, "right")):
        out = (float(s), 0.0, 0.0)
        pts += [
            ("chassis", "front", None, (s * 0.28, 1.30, 2.38), z, x),
            ("chassis", "rear", None, (s * 0.34, 0.90, -2.96), (0.0, 0.0, -1.0), x),
            ("boom", "rear", "boom eye", (s * BOOM_RAIL_X, hy, hz), down, x),
            ("chassis", side, None, (s * 0.80, 0.80, -0.12), out, z),
            ("chassis", side, None, (s * 0.97, 1.02, TOOLBOX_Z), out, z),
            ("chassis", side, None, (s * 0.80, 0.95, -2.84), out, z),
        ]
    return pts


PINION_X = (
    -0.12
)  # the axles' pumpkins, offset right of the middle as the transfer case's outputs are


def links():
    """What is drawn between the frame and an axle, each as a pinned ram whose barrel rides the frame and
    whose rod rides the axle, so it follows the axle as it moves: (name, frame point, axle point, kind),
    kind "link", "coil" or "shaft". Four links, a track bar, two coil-overs and a driveshaft an axle."""
    out = []
    for ax, z, d in (("f", FRONT_Z, -1.0), ("r", REAR_Z, 1.0)):  # d: toward the machine's middle
        for s, t in ((1.0, "l"), (-1.0, "r")):
            out.append(
                (
                    f"lower_{ax}{t}",
                    (s * RAIL_X, RAIL_Y0 - 0.05, z + d * 1.10),
                    (s * 0.36, AXLE_Y - 0.12, z + d * 0.03),
                    "link",
                )
            )
            out.append(
                (
                    f"upper_{ax}{t}",
                    (s * 0.18, RAIL_Y0 + 0.04, z + d * 0.78),
                    (s * 0.18, AXLE_Y + 0.20, z + d * 0.10),
                    "link",
                )
            )
            if ax == "f":  # up under the hood's sides
                top, bot = (
                    (s * COIL_X, HOOD_Y0 - 0.02, z + 0.04),
                    (s * COIL_X, AXLE_Y + 0.13, z + 0.04),
                )
            else:
                top, bot = (s * COIL_X, 1.50, z - 0.04), (s * COIL_X, AXLE_Y + 0.13, z - 0.04)
            out.append((f"coil_{ax}{t}", top, bot, "coil"))
        out.append(
            (
                f"track_{ax}",
                (RAIL_X + 0.02, RAIL_Y0, z + d * 0.18),
                (-0.42, AXLE_Y + 0.12, z + d * 0.18),
                "link",
            )
        )
        tz = -0.28 if ax == "f" else -0.56  # the transfer case's outputs
        out.append((f"shaft_{ax}", (PINION_X, 0.72, tz), (PINION_X, AXLE_Y, z + d * 0.29), "shaft"))
    return out
