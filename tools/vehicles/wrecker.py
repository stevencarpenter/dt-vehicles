"""Heavy off-road wrecker: a 4x4 on 54 in tyres with a twin-plate boom, a front winch and a pin
hitch, after the giant off-road wreckers that recovery crews build to reach stuck machines.

Its model is built in Blender (blender/heavy_wrecker.py) and packed by the official packer. Its
layout and the figures' basis are in wrecker_layout.py.

Figures, with their basis (the drive's are inference unless stated):
- Mass 6,555 kg (14,450 lb), the builder's spec sheet: chassis 5,300 kg, boom 550 kg, inner boom
  150 kg, four wheels 140 kg each.
- Engine an 8.1 L petrol V8 (the builder's description): 600 N m peak (the 8.1 L's published
  440 lb ft), 5,000 rpm rated.
- Gears: a four-speed automatic's 3.06, 1.63, 1.00 and 0.75 with a 2.72 low range on the first
  two, given as the six ratios the road drive shifts through by speed; 6.72 axle ratio, as on
  2.5-ton military axles.
- Front steer only: the game's road drive steers its first axle alone (its README, "Limits").
- Handling, tuned after a first drive on a gamepad (inference, not measured off the truck):
  - The chassis' centre of mass 0.90 m up: the axles, their armour and the driveline are a large
    share of its mass and sit at or under the rails.
  - The tyres' grip across their roll 0.5, the game's own truck's, so the truck slides before it tips.
  - Struts at 1.5 Hz on 0.19 m of travel, damped at 0.6 of critical, to hold the body flatter.
  - The flywheel 0.4 kg m2: through the low gears a heavier one more than doubled what the engine
    and the brakes had to move.
  - Each brake 15,000 N m: the same share of the machine's weight as the game's truck's brakes.
- Gamepad: the pedal on the triggers, either one the brake while held against the roll (forward, the
  seat's reverse assist; backing, the step script), the boom on the right stick with LB held, the
  winch on the d-pad's up and down. The step script also lessens the lock a full stick asks as the
  truck speeds up, to 5 m/s2 across it.
"""

import math

import voices as V
import wrecker_layout as L

MOD_ID = "dtv_heavy_wrecker"
ITEM_ID = "dtv_heavy_wrecker"
NAME = "Heavy off-road wrecker"
MESH = "dtv_heavy_wrecker.mesh"
RIG = "dtv_heavy_wrecker_rig.toml"
BLENDER = "heavy_wrecker.py"
SCRIPT = "dtv_heavy_wrecker.luau"

YELLOW = [0.95, 0.69, 0.04]

# The struts: their travel, their spring, and where an [[axle]] row stands so that the wheels at rest
# are where the model draws them. A strut at rest has sagged g / (2 pi f)^2 from full droop.
SUSP_MIN, SUSP_MAX, SUSP_HZ = 0.05, 0.24, 1.5
AXLE_ROW_Y = round(L.AXLE_Y + SUSP_MAX - 9.81 / (2 * math.pi * SUSP_HZ) ** 2, 4)


def _r(v):
    return [round(x, 4) for x in v]


def _chain_rows():
    """A [[recovery]] row for every shackle the model draws, the hook inside its bow."""
    rows = []
    for body, side, name, c, bow, pin in L.chain_points():
        row = {
            "body": body,
            "side": side,
            "at": _r([c[i] + 0.04 * bow[i] for i in range(3)]),
            "drawn": False,
        }
        through = [
            bow[1] * pin[2] - bow[2] * pin[1],
            bow[2] * pin[0] - bow[0] * pin[2],
            bow[0] * pin[1] - bow[1] * pin[0],
        ]
        if abs(abs(through[1]) - 1.0) > 1e-6:  # not upright, the default
            row["through"] = _r(through)
        if name:
            row["name"] = name
            row["face"] = _r(bow)
        rows.append(row)
    return rows


def item():
    ext_mid = L.boom_point(L.BOOM_L - 0.55 + L.EXT_L / 2)
    hook = L.boom_point(L.BOOM_L - 0.55 + L.EXT_L + 0.08, -0.30)
    boom_mid = L.boom_point(L.BOOM_L / 2)
    tilt = [L.REST_DEG, 0.0, 0.0]
    return {
        "name": NAME,
        "scripts": {"step": SCRIPT},
        "tune": {
            "#": "The step script's figures: see scripts/" + SCRIPT + ".",
            "shuttle_from": {"value": 0.15, "min": 0.0, "max": 2.0},
            "shuttle_fade": {"value": 0.6, "min": 0.05, "max": 5.0},
            "steer_accel": {"value": 5.0, "min": 1.0, "max": 15.0},
            "steer_lock_deg": {"value": float(L.STEER_DEG), "min": 1.0, "max": 60.0},
            "wheelbase": {"value": round(L.FRONT_Z - L.REAR_Z, 4), "min": 1.0, "max": 10.0},
        },
        "value": [{"name": "service"}, {"name": "wheel"}],
        "body": [
            {
                "#": "The chassis, cab, hood, deck and toolboxes, the engine's weight forward over the front axle.",
                "name": "chassis",
                "part": "body",
                "mass": 5300,
                "center_of_mass": [0.0, 0.90, 0.20],
                "damping": {"linear": 0.05, "angular": 0.2},
                "inertia_box": [
                    {"box": [L.RAIL_X + 0.06, 0.12, 2.50], "at": [0.0, 0.93, -0.30]},
                    {"box": [0.88, 0.77, 0.53], "at": [0.0, 1.63, -0.15]},
                    {"box": [0.80, 0.24, 0.85], "at": [0.0, 1.60, 1.20]},
                ],
                "grains": True,
                "shape": [
                    {"box": [L.RAIL_X + 0.06, 0.09, 2.50], "at": [0.0, 0.93, -0.30]},
                    {"box": [0.88, 0.77, 0.53], "at": [0.0, 1.63, -0.15]},
                    {"box": [0.80, 0.24, 0.85], "at": [0.0, 1.60, 1.20]},
                    {"box": [L.BUMPER_HW, 0.17, 0.10], "at": [0.0, 1.00, 2.16]},
                    {"box": [L.DECK_HW + 0.03, 0.05, 1.03], "at": [0.0, 1.03, -1.75]},
                    {"box": [0.28, 0.32, L.TOOLBOX_HZ], "at": [0.66, 1.38, L.TOOLBOX_Z]},
                    {"box": [0.28, 0.32, L.TOOLBOX_HZ], "at": [-0.66, 1.38, L.TOOLBOX_Z]},
                ],
            },
            {
                "#": "The outer boom on its pivot behind the cab.",
                "name": "boom",
                "origin": list(L.BOOM_PIVOT),
                "part": "boom",
                "mass": 550,
                "shape": [{"box": [0.30, 0.22, L.BOOM_L / 2], "at": _r(boom_mid), "rot_deg": tilt}],
            },
            {
                "#": "The inner boom, sliding out of the outer's head, the hook block under its end.",
                "name": "boom_ext",
                "origin": _r(L.boom_point(L.BOOM_L)),
                "part": "boom_ext",
                "mass": 150,
                "shape": [{"box": [0.16, 0.14, L.EXT_L / 2], "at": _r(ext_mid), "rot_deg": tilt}],
            },
        ],
        "joint": [
            {
                "name": "boom_lift",
                "kind": "hinge",
                "parent": "chassis",
                "child": "boom",
                "at": list(L.BOOM_PIVOT),
                "axis": [1.0, 0.0, 0.0],
                "min_deg": L.BOOM_MIN_DEG,
                "max_deg": L.BOOM_MAX_DEG,
            },
            {
                "name": "boom_out",
                "kind": "slider",
                "parent": "boom",
                "child": "boom_ext",
                "at": _r(L.boom_point(L.BOOM_L)),
                "axis": _r(L.boom_axis()),
                "min": 0.0,
                "max": L.EXT_OUT,
            },
        ],
        "wheels": {
            "radius": L.TYRE_R,
            "width": L.TYRE_W,
            "mass": 140,
            "rim_radius": L.RIM_R,
            "suspension_min": SUSP_MIN,
            "suspension_max": SUSP_MAX,
            "suspension_freq": SUSP_HZ,
            "suspension_damping": 0.6,
            "ride_damping": 0.3,
            "tyre_freq": 1.8,
            "friction": 1.1,
            "longitudinal_friction": 0.9,
            "lateral_friction": 0.5,
            "slide_shear": 1.0,
            "wear": 2,
            "tyre_pressure": L.TYRE_KPA,
            "shear_gain": 3,
            "color": [0.11, 0.11, 0.12],
            "rolling_resistance": 0.02,
            "compact_depth": 0.5,
        },
        "axle": [
            {
                "name": "front_axle",
                "body": "chassis",
                "z": L.FRONT_Z,
                "y": AXLE_ROW_Y,
                "track": L.TRACK,
            },
            {
                "name": "rear_axle",
                "body": "chassis",
                "z": L.REAR_Z,
                "y": AXLE_ROW_Y,
                "track": L.TRACK,
            },
        ],
        "seat": [
            {
                "name": "cab",
                "body": "chassis",
                "eye": [0.42, 1.92, -0.25],
                "spring": {"hz": 1.5, "damping": 0.4, "travel": 0.04},
                "fov_deg": 78,
                "chase_focus": {"body": "chassis", "at": [0.0, 1.4, 0.0]},
                "chase_set": "drive",
                "chase_speed_full": 25,
                "chase_distance_scale": 1.3,
            }
        ],
        "passenger_seat": [{"body": "chassis", "at": [-0.42, 1.30, -0.25], "sill": True}],
        "control": [
            {
                "name": "throttle",
                "label": "Drive",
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
            {
                "name": "handbrake",
                "label": "Brake / handbrake",
                "kind": "hold",
                "key": "Space",
                "pad": "d-pad left",
            },
            {
                "name": "boom",
                "label": "Boom",
                "kind": "axis",
                "ends": ["lower", "raise"],
                "key": "F / R",
                "pad": "LB + -RS y",
            },
            {
                "name": "boom_ext",
                "label": "Boom extend",
                "kind": "axis",
                "ends": ["in", "out"],
                "key": "G / Y",
                "pad": "LB + RS x",
            },
            {"name": "attach", "label": "Hitch", "kind": "press", "key": "T", "pad": "B"},
            {
                "name": "winch",
                "label": "Winch",
                "kind": "axis",
                "ends": ["out", "in"],
                "key": "X / Z",
                "pad": "d-pad down / d-pad up",
            },
        ],
        "engine": [
            {"name": "engine", "seat": "cab", "start_s": 1.2, "idle_rpm": 650, "rated_rpm": 5000}
        ],
        "road_drive": [
            {
                "name": "drive",
                "engine": "engine",
                "axles": ["front_axle", "rear_axle"],
                "throttle": "throttle.value",
                "brake": "service.value",
                "park": "handbrake.value",
                "steer": "wheel.value",
                "engine_torque": 600,
                "gear_ratios": [8.32, 4.43, 3.06, 1.63, 1.0, 0.75],
                "reverse_ratios": [-8.0],
                "differential_ratio": 6.72,
                "four_wheel_drive": True,
                "limited_slip": 1.4,
                "steer_max_deg": L.STEER_DEG,
                "steer_rate": 1.2,
                "brake_torque": 15000,
                "max_speed": 25,
                "torque_curve": [0.75, 1.0, 0.8],
                "torque_peak_at": 0.64,
                "shift_up_frac": 0.95,
                "shift_down_idle": 1.6,
                "engine_inertia": 0.4,
            }
        ],
        "pump": [{"name": "pump", "engine": "engine"}],
        "ram": [
            {
                "#": "The boom's two rams as one: about 7 s from lowest to highest.",
                "name": "boom_ram",
                "joint": "boom_lift",
                "pump": "pump",
                "ask": "boom.value",
                "rate_deg": 6.0,
                "relief": 260000,
                "rise_s": 0.2,
            },
            {
                "name": "ext_ram",
                "joint": "boom_out",
                "pump": "pump",
                "ask": "boom_ext.value",
                "rate": 0.25,
                "relief": 90000,
                "rise_s": 0.2,
            },
        ],
        "hitch": [
            {
                "name": "pin",
                "body": "chassis",
                "at": list(L.HITCH),
                "couple": "attach.value",
                "brake": "drive.brake",
                "unseated": "brake",
            }
        ],
        "winch": {
            "#": "On the front bumper. The rating is an inference: a heavy recovery winch's class.",
            "mount": list(L.WINCH_MOUNT),
            "rated": 90000,
            "rate": 0.40,
            "free_rate": 2.4,
            "max_length": 45,
            "rope_radius": 0.0125,
            "remote_mount": [0.95, 1.30, 0.10],
            "lever": "winch.value",
        },
        "recovery": [
            *_chain_rows(),
            {"body": "boom_ext", "side": "rear", "at": _r(hook), "name": "hook", "drawn": False},
            {
                "body": "chassis",
                "side": "rear",
                "at": list(L.HITCH),
                "through": [1.0, 0.0, 0.0],
                "name": "hitch",
                "drawn": False,
            },
        ],
        "model": {
            "file": MESH,
            "rig": RIG,
            "color": YELLOW,
            "trim": [0.12, 0.12, 0.13],
            "paint": {
                "cab": YELLOW,
                "cases": [0.69, 0.12, 0.12],
                "hook": YELLOW,
                "rams": [0.11, 0.11, 0.12],
                "shocks": [0.16, 0.36, 0.69],
                "hubs": [0.17, 0.17, 0.18],
            },
            "frames": [{"body": "chassis", "at": [0.0, 0.0, 0.0]}],
        },
        "lamp": [
            {"part": "body", "at": [L.HEADLAMP_X, L.HEADLAMP_Y, 2.08], "aim": [0.0, -0.08, 1.0]},
            {"part": "body", "at": [-L.HEADLAMP_X, L.HEADLAMP_Y, 2.08], "aim": [0.0, -0.08, 1.0]},
            {"part": "body", "at": [0.55, 2.44, -0.75], "aim": [0.0, -0.4, 1.0]},
            {"part": "body", "at": [-0.55, 2.44, -0.75], "aim": [0.0, -0.4, 1.0]},
            {"part": "body", "kind": "tail", "at": [0.66, 1.00, -2.93], "aim": [0.0, -0.1, -1.0]},
            {"part": "body", "kind": "tail", "at": [-0.66, 1.00, -2.93], "aim": [0.0, -0.1, -1.0]},
        ],
        "warning_light": {"part": "body", "at": [0.0, round(L.RACK_TOP + 0.16, 3), L.RACK_Z]},
        "exhaust": {"part": "body", "at": [-0.62, 0.80, -0.75], "aim": [-1.0, -0.3, 0.0]},
        **V.wheeled(
            "v8", horn_take="horn_2", horn_pitch=0.9, park="detonator_click.wav", air=False
        ),
        "hose_look": {"radius": 0.016, "pitch": 0, "handle": 0.3, "color": [0.07, 0.07, 0.075]},
        "hose": hoses(),
        "ram_voice": [V.ram_voice("boom_ram")],
        "jolt_voice": [V.jolt(["chassis"])],
    }


def hoses():
    """The winch's two lines from its drum on the rack back over the head's upper sheaves and down to the
    hook block, and each lift ram's two hoses from the deck."""
    _, py, pz = L.BOOM_PIVOT

    def on_boom(d, up, x):
        p = L.boom_point(d, up)
        return _r([x, p[1] - py, p[2] - pz])

    blk = L.boom_point(L.BOOM_L - 0.55 + L.EXT_L + 0.08, -0.30 + 0.12)
    ext0 = L.boom_point(L.BOOM_L)
    out = []
    for s in (-1.0, 1.0):
        out.append(
            {
                "from": "body",
                "at": _r([s * 0.07, L.DRUM[1] - 0.10, L.DRUM[2] - 0.06]),
                "out": [0.0, -0.1, -1.0],
                "to": "boom",
                "to_at": on_boom(L.BOOM_L + 0.06, 0.43, s * 0.07),
                "to_out": _r(L.boom_axis()),
                "length": 1.0,
                "radius": 0.009,
            }
        )
        out.append(
            {
                "from": "boom",
                "at": on_boom(L.BOOM_L + 0.17, 0.32, s * 0.07),
                "out": [0.0, -1.0, 0.0],
                "to": "boom_ext",
                "to_at": _r([s * 0.03, blk[1] - ext0[1], blk[2] - ext0[2]]),
                "to_out": [0.0, 1.0, 0.0],
                "length": 0.3,
                "radius": 0.009,
            }
        )
    for tag, s in (("l", 1.0), ("r", -1.0)):
        for zt, ln in ((0.10, 0.45), (0.85, 1.10)):
            out.append(
                {
                    "from": "body",
                    "at": [s * (L.RAM_X + 0.12), L.DECK_Y + 0.02, L.RAM_BASE_Z - 0.30],
                    "out": [0.0, 1.0, 0.0],
                    "to": f"ram_barrel_{tag}",
                    "to_at": [0.0, 0.07, zt],
                    "to_out": [0.0, 1.0, 0.0],
                    "length": ln,
                }
            )
    return out


def rig():
    def ram(tag):
        return {
            "base": f"ram_base_{tag}",
            "end": f"ram_end_{tag}",
            "barrel": f"ram_barrel_{tag}",
            "shaft": f"ram_shaft_{tag}",
            "barrel_length_m": L.RAM_BARREL,
            "pin_axis": [1.0, 0.0, 0.0],
        }

    return {
        "road_wheel": [
            {"part": "wheel_fr", "wheel": 0},
            {"part": "wheel_fl", "wheel": 1},
            {"part": "wheel_rr", "wheel": 2},
            {"part": "wheel_rl", "wheel": 3},
        ],
        "rigid_axle": [
            {"part": "axle_front", "wheels": [0, 1], "frame": 0},
            {"part": "axle_rear", "wheels": [2, 3], "frame": 0},
        ],
        "cylinder": [ram("l"), ram("r")],
        "pinned_ram": [
            {"barrel": f"{n}_b", "rod": f"{n}_r", "frame": 0, "up": "z" if k == "coil" else "y"}
            for n, _a, _b, k in L.links()
        ],
    }


assert math.isclose(sum(x * x for x in L.boom_axis()), 1.0)
