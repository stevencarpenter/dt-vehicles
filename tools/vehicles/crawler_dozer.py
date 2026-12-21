"""Crawler dozers: a 38 t high-drive dozer with a semi-U blade and a single-shank ripper, and an
8 t hydrostatic dozer with a six-way (power angle and tilt) blade.

Figures, with their basis (manufacturer spec sheets for the D8 and D3 size classes; the model is
generic, not one maker's machine):
- Large dozer: operating mass 38.5 t; net power 259 kW at 1,850 rpm; track gauge 2.08 m; 560 mm
  shoes on a 216 mm pitch, 44 a side; 3.2 m of track on the ground; semi-U blade 3.94 m wide and
  1.69 m high; forward speeds 3.4, 6.1 and 10.6 km/h; single-shank ripper, 0.95 m below ground.
- Small dozer: operating mass 8.05 t; net power 77 kW at 2,200 rpm; track gauge 1.65 m; 460 mm
  shoes on a 154 mm pitch; 2.24 m on the ground; six-way blade 2.92 m wide and 0.95 m high, angled
  25 degrees either way; hydrostatic, 9 km/h top speed.
- The game drives every crawler through its hydrostatic drive, so the large dozer's powershift
  and differential steer are modelled as the three speed ranges of a hydrostatic drive.
- Rimpull is scaled from the game's own crawler dozer by net power. Inference.
"""
# pyright: reportAttributeAccessIssue=false

import geom as g
import parts as P
import undercarriage as U
import voices as V
from geom import block, box, cylinder, lathe, plate, side_prism, tagged

YELLOW = "#e0a812"
DARK = "#1f2022"
FRAME_DARK = "#2b2c2e"
EDGE = "#3a3b3e"


class Dozer:
    VERSION = 2

    # Spec values, set from the keyword arguments of each instance below.
    MOD_ID: str
    ITEM_ID: str
    NAME: str
    MOD_NAME: str
    gauge: float
    shoe_w: float
    pitch: float
    shoe_t: float
    grouser: float
    roller_r: float
    stations: int
    spacing: float
    idler: tuple[float, float, float] | None
    sprocket: tuple[float, float, float]
    carriers: tuple[tuple[float, ...], ...]
    track_len: float
    belly_y: float
    hood_front: float
    hull_rear: float
    hood_hw: float
    hood_top: float
    cab_z0: float
    cab_z1: float
    cab_top: float
    cab_hw: float
    fender_y: float
    fender_front: float
    stack_r: float
    stack_h: float
    lift_at: tuple[float, float, float]
    arm_x: float
    gimbal: tuple[float, float, float]
    six_way: bool
    blade_w: float
    blade_profile: list[tuple[float, float]]
    wing: float
    lift_x: float
    lift_base_y: float
    lift_base_z: float
    lift_bore: float
    lift_barrel: float
    lift_min: int
    lift_max: int
    lift_rate: float
    lift_relief: int
    tilt_deg: int
    tilt_relief: int
    ripper: bool
    rip_at: tuple[float, float, float]
    rip_z: float
    rip_tip_y: float
    rip_depth: float
    hull_mass: int
    frame_mass: int
    blade_mass: int
    ripper_mass: int
    com_y: float
    com_z: float
    power: int
    idle_rpm: int
    rated_rpm: int
    range_rpm: list[int]
    ranges: list[float]
    rimpull: int
    top_speed: float
    turn_speed: float
    wear: int
    compact_depth: float
    paint: list[float]
    angle_deg: int

    def __init__(self, **k):
        self.__dict__.update(k)
        self.MESH = self.ITEM_ID + ".mesh"
        self.RIG = self.ITEM_ID + "_rig.toml"
        self.track = U.Track(
            x=self.gauge / 2,
            shoe_w=self.shoe_w,
            pitch=self.pitch,
            shoe_t=self.shoe_t,
            grouser=self.grouser,
            sprocket=self.sprocket,
            idler=self.idler,
            rollers=self.rollers(),
            carriers=self.carriers,
        )
        self._rig: dict = {}
        self._cyl = []

    # The station rollers stand where the track pair's stations stand: spacing apart about z = 0.
    def rollers(self):
        n, s = self.stations, self.spacing
        return [((n - 1) / 2 * s - i * s, self.station_y, self.roller_r) for i in range(n)]

    @property
    def station_y(self):
        return self.roller_r + self.shoe_t / 2 + self.shoe_t * 0.25 + self.grouser

    # ------------------------------------------------------------------------------- model
    def model(self):
        m = g.Model(self.ITEM_ID)
        hull = m.part("hull", (0.0, 0.0, 0.0))
        with tagged("dozer.hull"):
            self._hull(m, hull)
        self._rig, L, n, pitch = U.build(m, self.track, "hull", prefix="uc")
        self.loop_len, self.shoes, self.shoe_pitch = L, n, pitch
        with tagged("dozer.push_frame"):
            self._push_frame(m)
        self._blade(m)
        if self.ripper:
            self._ripper(m)
        self._specs(m)
        return m

    def _specs(self, m):
        """What the Blender pass builds in place of the tagged blockout (blender/detail_dozer.py)."""
        m.spec(
            "dozer.hull",
            "hull",
            zf=self.hood_front,
            zr=self.hull_rear,
            hw=self.hood_hw,
            frame_hw=self.gauge / 2 - self.shoe_w / 2 - 0.08,
            belly_y=self.belly_y,
            hy0=self.belly_y + 0.45,
            hy1=self.hood_top,
            cab_z0=self.cab_z0,
            cab_z1=self.cab_z1,
            cab_hw=self.cab_hw,
            fender_y=self.fender_y,
            fender_front=self.fender_front,
            fx0=self.hood_hw + 0.02,
            fx1=self.gauge / 2 + self.shoe_w / 2 + 0.03,
            stack_r=self.stack_r,
            stack_h=self.stack_h,
        )
        gy, gz = self.gimbal[1], self.gimbal[2] - 0.12
        m.spec(
            "dozer.push_frame",
            "push_frame",
            arm_x=self.arm_x,
            lift_at=self.lift_at,
            gy=gy,
            gz=gz,
            six_way=self.six_way,
            scale=self.blade_w / 3.94,
        )
        m.spec(
            "dozer.blade",
            "blade",
            width=self.blade_w,
            profile=self.blade_profile,
            wing=self.wing,
            six_way=self.six_way,
            gimbal=self.gimbal,
            arm=None if self.six_way else (self.arm_x, gy, gz),
        )
        if self.ripper:
            m.spec(
                "dozer.ripper",
                "ripper",
                rip_at=self.rip_at,
                rip_z=self.rip_z,
                tip_y=self.rip_tip_y,
                hull_rear=self.hull_rear,
                belly_y=self.belly_y,
            )

    def _hull(self, m, p):
        zf, zr, hw = self.hood_front, self.hull_rear, self.hood_hw
        frame_hw = self.gauge / 2 - self.shoe_w / 2 - 0.08
        # Main frame and belly guard, between the tracks.
        p.add(
            box((frame_hw, 0.25, (zf - zr) / 2 - 0.05), (0.0, self.belly_y + 0.25, (zf + zr) / 2)),
            FRAME_DARK,
        )
        p.add(
            box(
                (frame_hw - 0.04, 0.03, (zf - zr) / 2 - 0.20),
                (0.0, self.belly_y + 0.01, (zf + zr) / 2 + 0.1),
            ),
            DARK,
        )
        # Engine hood with its side doors' seams and the radiator at the front.
        hy0, hy1 = self.belly_y + 0.45, self.hood_top
        p.add(
            side_prism(
                [
                    (zf, hy0),
                    (zf, hy1 - 0.08),
                    (zf - 0.12, hy1),
                    (self.cab_z1 + 0.05, hy1),
                    (self.cab_z1 + 0.05, hy0),
                ],
                -hw,
                hw,
            ),
            YELLOW,
            "paint",
        )
        for z in [zf - 0.35 - i * (zf - self.cab_z1 - 0.5) / 3 for i in range(4)]:
            p.add(
                box((hw + 0.004, (hy1 - hy0) / 2 - 0.12, 0.006), (0.0, (hy0 + hy1) / 2 - 0.02, z)),
                DARK,
            )
        for s in (-1, 1):
            for i in range(5):
                p.add(
                    box((0.006, 0.012, 0.18), (s * (hw + 0.006), hy1 - 0.22 - i * 0.07, zf - 0.55)),
                    DARK,
                )
        # Radiator guard: a heavy frame round the grille, with a bottom guard under it.
        p.add(
            box(
                (hw + 0.04, (hy1 - hy0) / 2 + 0.05, 0.05),
                (0.0, (hy0 + hy1) / 2, zf + 0.05),
                chamfer=0.01,
            ),
            YELLOW,
            "paint",
        )
        p.add(
            box((hw - 0.08, (hy1 - hy0) / 2 - 0.10, 0.02), (0.0, (hy0 + hy1) / 2, zf + 0.105)), DARK
        )
        for i in range(9):
            p.add(
                box(
                    (0.012, (hy1 - hy0) / 2 - 0.12, 0.02),
                    (-hw + 0.14 + i * (2 * hw - 0.28) / 8, (hy0 + hy1) / 2, zf + 0.12),
                ),
                FRAME_DARK,
            )
        p.add(box((frame_hw, 0.10, 0.30), (0.0, self.belly_y + 0.10, zf - 0.15)), DARK)
        # Air intake precleaner and exhaust stack on the hood.
        ix, ex, iz = hw * 0.55, -hw * 0.55, zf - 0.75
        p.add(cylinder((ix, hy1, iz), (ix, hy1 + 0.30, iz), self.stack_r * 1.3, 16), DARK)
        p.add(
            cylinder((ix, hy1 + 0.30, iz), (ix, hy1 + 0.42, iz), self.stack_r * 1.9, 16), FRAME_DARK
        )
        p.add(
            cylinder((ex, hy1, iz + 0.35), (ex, hy1 + self.stack_h, iz + 0.35), self.stack_r, 16),
            DARK,
        )
        p.add(
            cylinder(
                (ex, hy1 + self.stack_h, iz + 0.35),
                (ex, hy1 + self.stack_h + 0.06, iz + 0.35),
                self.stack_r * 1.15,
                16,
            ),
            DARK,
        )
        # Fenders over the tracks, a deck each side, with walkway tread.
        fx0, fx1 = hw + 0.02, self.gauge / 2 + self.shoe_w / 2 + 0.03
        fz0, fz1 = self.hull_rear + 0.05, self.fender_front
        for s in (-1, 1):
            xm, xh = s * (fx0 + fx1) / 2, (fx1 - fx0) / 2
            p.add(
                box(
                    (xh, 0.035, (fz1 - fz0) / 2), (xm, self.fender_y, (fz0 + fz1) / 2), chamfer=0.01
                ),
                YELLOW,
                "paint",
            )
            p.add(
                box(
                    (0.02, 0.12, (fz1 - fz0) / 2), (s * fx1, self.fender_y - 0.08, (fz0 + fz1) / 2)
                ),
                YELLOW,
                "paint",
            )
            for i in range(int((fz1 - fz0) / 0.35)):
                p.add(
                    box(
                        (xh - 0.06, 0.004, 0.04), (xm, self.fender_y + 0.037, fz0 + 0.2 + i * 0.35)
                    ),
                    DARK,
                )
            P.handrail(
                p,
                [
                    (s * (fx1 - 0.03), self.fender_y + 0.04, self.cab_z0 + 0.1),
                    (s * (fx1 - 0.03), self.fender_y + 0.75, self.cab_z0 + 0.1),
                    (s * (fx1 - 0.03), self.fender_y + 0.75, self.cab_z0 + 0.6),
                ],
                colour=DARK,
            )
        # The cab, on the deck behind the hood.
        P.rops_cab(
            p,
            self.cab_z0,
            self.cab_z1,
            self.fender_y + 0.04,
            self.cab_top,
            self.cab_hw,
            YELLOW,
            front_rake=0.06,
        )
        # Fuel tank and the rear frame behind the cab.
        tz = self.hull_rear + 0.25
        p.add(
            box((self.cab_hw - 0.02, 0.32, 0.22), (0.0, self.fender_y + 0.30, tz), chamfer=0.03),
            YELLOW,
            "paint",
        )
        p.add(lathe([(0.06, 0.0), (0.06, 0.05)], (0.45, self.fender_y + 0.62, tz), "y", 12), DARK)
        p.add(
            box((frame_hw, 0.35, 0.12), (0.0, self.belly_y + 0.45, self.hull_rear + 0.06)),
            FRAME_DARK,
        )
        # Lamps: two on the radiator guard, two front and two rear on the cab roof.
        for s in (-1, 1):
            P.lamp_box(p, (s * (hw - 0.12), hy1 - 0.10, zf + 0.13), (0.07, 0.05, 0.03))
            P.lamp_box(
                p,
                (s * (self.cab_hw - 0.18), self.cab_top + 0.08, self.cab_z1 + 0.04),
                (0.07, 0.05, 0.04),
            )
            P.lamp_box(
                p,
                (s * (self.cab_hw - 0.18), self.cab_top + 0.08, self.cab_z0 - 0.04),
                (0.07, 0.05, 0.04),
                aim=(0, 0, -1),
            )
        P.beacon(p, (self.cab_hw - 0.25, self.cab_top + 0.06, (self.cab_z0 + self.cab_z1) / 2))
        # Lift cylinder brackets on the radiator guard's sides.
        for s in (-1, 1):
            a = self.lift_base(s)
            p.add(box((0.06, 0.10, 0.10), (a[0] + s * 0.02, a[1], a[2])), FRAME_DARK)

    def lift_base(self, s):
        return (s * self.lift_x, self.lift_base_y, self.lift_base_z)

    def _push_frame(self, m):
        f = m.part("push_frame", self.lift_at, "hull")
        ax = self.arm_x
        y0, z0 = self.lift_at[1], self.lift_at[2]
        gy, gz = self.gimbal[1], self.gimbal[2] - 0.12
        for s in (-1, 1):
            x = s * ax
            pts = [
                (x + dx, y + dy, z)
                for dx in (-0.07, 0.07)
                for (y, z) in ((y0, z0), (gy, gz))
                for dy in (-0.12, 0.12)
            ]
            f.add(block(pts, chamfer=0.01), YELLOW, "paint")
            f.add(lathe([(0.16, -0.10), (0.16, 0.10)], (x, y0, z0), "x", 20), FRAME_DARK)
        if self.six_way:
            # The C-frame: a bow across the front from arm to arm, the blade's ball socket at its middle.
            f.add(box((ax, 0.10, 0.10), (0.0, gy, gz - 0.05)), YELLOW, "paint")
            f.add(box((0.18, 0.18, 0.12), (0.0, gy, gz + 0.04)), FRAME_DARK)
        else:
            f.add(box((0.10, 0.10, 0.10), (ax - 0.03, gy, gz + 0.06)), FRAME_DARK)
            f.add(box((0.10, 0.10, 0.10), (-ax + 0.03, gy, gz + 0.06)), FRAME_DARK)

    def _blade(self, m):
        b = m.part("blade", self.gimbal, "push_frame")
        W, prof = self.blade_w, self.blade_profile
        with tagged("dozer.blade"):
            self._blade_blockout(b, W, prof)
        # Cylinders to the blade.
        for name, base_at, end_at, bp, bore, rod, barrel in self.cylinders():
            self._cyl.append(
                P.cylinder_parts(
                    m,
                    name,
                    base_at,
                    end_at,
                    bp,
                    "blade" if name.startswith("blade_") else bp,
                    bore,
                    rod,
                    barrel,
                )
            )

    def _blade_blockout(self, b, W, prof):
        face = [(z, y) for (y, z) in prof]
        b.add(plate(face, -W / 2 + 0.04, W / 2 - 0.04, 0.05), YELLOW, "paint")
        # Back plates and ribs behind the moldboard.
        back_z = min(z for _, z in prof) - 0.05
        H = prof[-1][0]
        b.add(box((W / 2 - 0.15, H * 0.30, 0.06), (0.0, H * 0.48, back_z - 0.04)), YELLOW, "paint")
        for i in range(7):
            x = -W / 2 + 0.25 + i * (W - 0.5) / 6
            b.add(box((0.025, H * 0.42, 0.08), (x, H * 0.48, back_z - 0.10)), YELLOW, "paint")
        # End plates, the SU blade's wings turned forward.
        for s in (-1, 1):
            x = s * (W / 2 - 0.02)
            zf = max(z for _, z in prof) + self.wing
            pts = [(zf, 0.02), (zf - 0.05, H), (back_z, H), (back_z, 0.05)]
            b.add(side_prism(pts, x - 0.02, x + 0.02), YELLOW, "paint")
        # Cutting edge and end bits.
        ez = prof[0][1]
        b.add(box((W / 2 - 0.30, 0.09, 0.025), (0.0, 0.09, ez - 0.01)), EDGE, "steel")
        for s in (-1, 1):
            b.add(box((0.15, 0.10, 0.03), (s * (W / 2 - 0.15), 0.10, ez - 0.01)), EDGE, "steel")

    def _ripper(self, m):
        r = m.part("ripper", self.rip_at, "hull")
        with tagged("dozer.ripper"):
            self._ripper_blockout(m, r)
        rz, rtop, hz = self.rip_z, self.rip_at[1], self.hull_rear
        for s in (-1, 1):
            self._cyl.append(
                P.cylinder_parts(
                    m,
                    f"rip_cyl_{'l' if s > 0 else 'r'}",
                    (s * 0.40, self.fender_y + 0.05, hz + 0.08),
                    (s * 0.40, rtop + 0.05, rz + 0.25),
                    "hull",
                    "ripper",
                    0.20,
                    0.11,
                    0.55,
                )
            )

    def _ripper_blockout(self, m, r):
        rz, rtop = self.rip_z, self.rip_at[1]
        # Mounting frame on the hull's rear and the beam the shank pocket hangs from.
        hz = self.hull_rear
        for s in (-1, 1):
            m["hull"].add(
                box((0.07, 0.30, 0.12), (s * 0.48, self.belly_y + 0.55, hz - 0.08)), FRAME_DARK
            )
        r.add(box((0.62, 0.13, 0.20), (0.0, rtop, rz + 0.15)), YELLOW, "paint")
        for s in (-1, 1):
            pts = [
                (s * 0.48 + dx, y, z)
                for dx in (-0.06, 0.06)
                for (y, z) in ((self.belly_y + 0.55, hz - 0.15), (rtop, rz + 0.30))
                for dy in (0,)
                for y in (y - 0.10, y + 0.10)
            ]
            r.add(block(pts), YELLOW, "paint")
        # The shank, raked back at its foot, and its replaceable tip.
        r.add(
            box((0.055, (rtop - 0.30) / 2, 0.11), (0.0, (rtop + 0.30) / 2 - 0.05, rz)),
            YELLOW,
            "paint",
        )
        r.add(
            block(
                [(dx, 0.10, rz + 0.05) for dx in (-0.055, 0.055)]
                + [(dx, 0.36, rz + 0.12) for dx in (-0.055, 0.055)]
                + [(dx, 0.36, rz - 0.11) for dx in (-0.055, 0.055)]
                + [(dx, 0.10, rz - 0.06) for dx in (-0.055, 0.055)]
            ),
            YELLOW,
            "paint",
        )
        r.add(
            block(
                [(dx, self.rip_tip_y, rz + 0.30) for dx in (-0.045, 0.045)]
                + [(dx, self.rip_tip_y + 0.12, rz + 0.06) for dx in (-0.05, 0.05)]
                + [(dx, self.rip_tip_y + 0.02, rz + 0.04) for dx in (-0.05, 0.05)]
            ),
            EDGE,
            "steel",
        )

    # The cylinders between the hull, the push frame and the blade: (name, base, end, base part, bore, rod, barrel).
    def cylinders(self):
        out = []
        H = self.blade_profile[-1][0]
        bz = min(z for _, z in self.blade_profile) - 0.12
        for s in (-1, 1):
            tag = "l" if s > 0 else "r"
            out.append(
                (
                    f"blade_lift_{tag}",
                    self.lift_base(s),
                    (s * self.lift_x, H * 0.80, bz),
                    "hull",
                    self.lift_bore,
                    self.lift_bore * 0.55,
                    self.lift_barrel,
                )
            )
        ax = self.arm_x
        if self.six_way:
            for s in (-1, 1):
                tag = "l" if s > 0 else "r"
                out.append(
                    (
                        f"blade_angle_{tag}",
                        (s * (ax - 0.05), self.gimbal[1] + 0.05, self.gimbal[2] - 0.75),
                        (s * (ax + 0.05), self.gimbal[1] + 0.10, bz - 0.02),
                        "push_frame",
                        0.10,
                        0.06,
                        0.38,
                    )
                )
            out.append(
                (
                    "blade_tilt",
                    (-0.20, self.gimbal[1] + 0.20, self.gimbal[2] - 0.22),
                    (-0.75, H * 0.78, bz - 0.02),
                    "push_frame",
                    0.09,
                    0.05,
                    0.30,
                )
            )
        else:
            for s in (-1, 1):
                tag = "l" if s > 0 else "r"
                out.append(
                    (
                        f"blade_brace_{tag}",
                        (s * ax, self.lift_at[1] + 0.35, self.gimbal[2] - 1.05),
                        (s * ax, H * 0.85, bz - 0.02),
                        "push_frame",
                        0.20,
                        0.11,
                        0.55,
                    )
                )
        return out

    # ------------------------------------------------------------------------------- item
    def item(self):
        W, H = self.blade_w, self.blade_profile[-1][0]
        _gx, gy, gz = self.gimbal
        face_z = sum(z for _, z in self.blade_profile) / len(self.blade_profile)
        profile = [[round(y - gy, 4), round(z - gz, 4)] for (y, z) in self.blade_profile]
        zf, zr = self.hood_front, self.hull_rear
        hull_shapes = [
            {
                "box": [self.gauge / 2 - self.shoe_w / 2 - 0.10, 0.30, (zf - zr) / 2],
                "at": [0.0, self.belly_y + 0.32, (zf + zr) / 2],
            },
            {
                "box": [
                    self.hood_hw,
                    (self.hood_top - self.belly_y - 0.62) / 2,
                    (zf - self.cab_z1) / 2,
                ],
                "at": [0.0, (self.hood_top + self.belly_y + 0.62) / 2, (zf + self.cab_z1) / 2],
            },
            {
                "box": [
                    self.cab_hw,
                    (self.cab_top - self.fender_y) / 2,
                    (self.cab_z1 - self.cab_z0) / 2,
                ],
                "at": [0.0, (self.cab_top + self.fender_y) / 2, (self.cab_z1 + self.cab_z0) / 2],
            },
        ]
        for s in (-1, 1):
            fx0, fx1 = self.hood_hw + 0.02, self.gauge / 2 + self.shoe_w / 2 + 0.03
            hull_shapes.append(
                {
                    "box": [(fx1 - fx0) / 2, 0.06, (self.fender_front - zr) / 2 - 0.05],
                    "at": [s * (fx0 + fx1) / 2, self.fender_y - 0.02, (self.fender_front + zr) / 2],
                }
            )
        bodies = [
            {
                "#": "The hull: frame, engine, cab and undercarriage, the tracks under it.",
                "name": "hull",
                "part": "hull",
                "mass": self.hull_mass,
                "center_of_mass": [0.0, self.com_y, self.com_z],
                "inertia_box": [
                    {
                        "box": [self.gauge / 2 + self.shoe_w / 2, 0.55, self.track_len / 2 + 0.4],
                        "at": [0.0, 0.55, 0.0],
                    },
                    {
                        "box": [self.hood_hw, 0.55, (zf - zr) / 2],
                        "at": [0.0, self.belly_y + 0.9, (zf + zr) / 2],
                    },
                ],
                "shape": hull_shapes,
            },
            {
                "#": "The push frame (push arms or C-frame), on its trunnions beside the tracks. It rides over the ground.",
                "name": "push_frame",
                "origin": list(self.lift_at),
                "part": "push_frame",
                "mass": self.frame_mass,
                "shape": [
                    {
                        "box": [0.08, 0.13, (gz - self.lift_at[2]) / 2],
                        "at": [
                            s * self.arm_x,
                            (self.lift_at[1] + gy) / 2,
                            (gz + self.lift_at[2]) / 2,
                        ],
                        "ground": False,
                    }
                    for s in (-1, 1)
                ],
            },
            {
                "#": "The blade: a curved moldboard that cuts, its wings holding the load.",
                "name": "blade",
                "origin": list(self.gimbal),
                "part": "blade",
                "mass": self.blade_mass,
                "cut": {
                    "sharpness": 0.02,
                    "face": {
                        "width": W,
                        "height": H,
                        "thickness": 0.10,
                        "at": [0.0, round(H / 2, 3), round(face_z, 3)],
                    },
                },
                "shape": [
                    {
                        "profile": profile,
                        "width": W,
                        "thickness": 0.10,
                        "at": list(self.gimbal),
                        "grains": True,
                    }
                ]
                + [
                    {
                        "box": [0.03, round(H / 2, 3), 0.25],
                        "at": [
                            s * (W / 2 - 0.03),
                            round(H / 2, 3),
                            round(face_z + self.wing / 2, 3),
                        ],
                        "grains": True,
                    }
                    for s in (-1, 1)
                ],
            },
        ]
        joints = [
            {
                "name": "lift",
                "kind": "hinge",
                "parent": "hull",
                "child": "push_frame",
                "at": list(self.lift_at),
                "axis": [-1.0, 0.0, 0.0],
                "min_deg": self.lift_min,
                "max_deg": self.lift_max,
            },
        ]
        rams = [
            {
                "name": "lift_ram",
                "joint": "lift",
                "pump": "pump",
                "ask": "blade_lift.value",
                "rate_deg": self.lift_rate,
                "relief": self.lift_relief,
            }
        ]
        if self.six_way:
            joints.append(
                {
                    "name": "blade_mount",
                    "kind": "gimbal",
                    "parent": "push_frame",
                    "child": "blade",
                    "at": list(self.gimbal),
                    "axes": [
                        {
                            "name": "angle",
                            "axis": [0.0, 1.0, 0.0],
                            "min_deg": -self.angle_deg,
                            "max_deg": self.angle_deg,
                        },
                        {
                            "name": "tilt",
                            "axis": [0.0, 0.0, -1.0],
                            "min_deg": -self.tilt_deg,
                            "max_deg": self.tilt_deg,
                        },
                    ],
                }
            )
            rams += [
                {
                    "name": "angle_ram",
                    "joint": "blade_mount.angle",
                    "pump": "pump",
                    "ask": "blade_angle.value",
                    "rate_deg": 12.0,
                    "relief": self.tilt_relief,
                },
                {
                    "name": "tilt_ram",
                    "joint": "blade_mount.tilt",
                    "pump": "pump",
                    "ask": "blade_tilt.value",
                    "rate_deg": 7.0,
                    "relief": self.tilt_relief,
                },
            ]
        else:
            joints.append(
                {
                    "name": "blade_mount",
                    "kind": "gimbal",
                    "parent": "push_frame",
                    "child": "blade",
                    "at": list(self.gimbal),
                    "axes": [
                        {
                            "name": "tilt",
                            "axis": [0.0, 0.0, -1.0],
                            "min_deg": -self.tilt_deg,
                            "max_deg": self.tilt_deg,
                        },
                        {"name": "pitch", "axis": [-1.0, 0.0, 0.0], "min_deg": -5, "max_deg": 5},
                    ],
                }
            )
            rams += [
                {
                    "name": "tilt_ram",
                    "joint": "blade_mount.tilt",
                    "pump": "pump",
                    "ask": "blade_tilt.value",
                    "rate_deg": 6.0,
                    "relief": self.tilt_relief,
                },
                {
                    "name": "pitch_ram",
                    "joint": "blade_mount.pitch",
                    "pump": "pump",
                    "ask": "blade_pitch.value",
                    "rate_deg": 3.5,
                    "relief": self.tilt_relief,
                },
            ]
        controls = [
            {
                "name": "throttle",
                "label": "Travel",
                "kind": "axis",
                "ends": ["reverse", "forward"],
                "key": "W / S",
                "pad": "-LS y",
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
            {"name": "range", "kind": "select", "positions": self.ranges, "start": 0},
            {
                "name": "blade_lift",
                "label": "Blade lift",
                "kind": "axis",
                "ends": ["lower", "raise"],
                "key": "Down / Up",
                "pad": "LB + RS y",
            },
            {
                "name": "blade_tilt",
                "label": "Blade tilt",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "Left / Right",
                "pad": "LB + RS x",
            },
        ]
        if self.six_way:
            controls.append(
                {
                    "name": "blade_angle",
                    "label": "Blade angle",
                    "kind": "axis",
                    "ends": ["right", "left"],
                    "key": "Z / X",
                    "pad": "RB + RS x",
                }
            )
        else:
            controls.append(
                {
                    "name": "blade_pitch",
                    "label": "Blade pitch",
                    "kind": "axis",
                    "ends": ["back", "forward"],
                    "key": "E / Q",
                    "pad": "RB + RS x",
                }
            )
        if self.ripper:
            bodies.append(
                {
                    "#": "The ripper: a shank in its pocket on a beam that the two cylinders raise and lower, kept upright as the real parallelogram keeps it.",
                    "name": "ripper",
                    "origin": list(self.rip_at),
                    "part": "ripper",
                    "mass": self.ripper_mass,
                    "cut": {"sharpness": 0.012},
                    "shape": [
                        {
                            "box": [0.62, 0.13, 0.20],
                            "at": [0.0, self.rip_at[1], self.rip_z + 0.15],
                            "ground": False,
                        },
                        {
                            "box": [0.055, round((self.rip_at[1] - 0.30) / 2, 3), 0.11],
                            "at": [0.0, round((self.rip_at[1] + 0.30) / 2 - 0.05, 3), self.rip_z],
                        },
                        {
                            "box": [0.05, 0.12, 0.14],
                            "at": [0.0, self.rip_tip_y + 0.12, self.rip_z + 0.08],
                        },
                    ],
                }
            )
            joints.append(
                {
                    "name": "ripper_lift",
                    "kind": "slider",
                    "parent": "hull",
                    "child": "ripper",
                    "at": list(self.rip_at),
                    "axis": [0.0, 1.0, 0.0],
                    "min": -self.rip_depth,
                    "max": 0.30,
                    "start": 0.25,
                }
            )
            rams.append(
                {
                    "name": "ripper_ram",
                    "joint": "ripper_lift",
                    "pump": "pump",
                    "ask": "ripper.value",
                    "rate": 0.28,
                    "relief": 320000,
                }
            )
            controls.append(
                {
                    "name": "ripper",
                    "label": "Ripper",
                    "kind": "axis",
                    "ends": ["lower", "raise"],
                    "key": "R / F",
                    "pad": "d-pad up / d-pad down",
                }
            )
        zl = self.cab_z1 + 0.05
        lamps = []
        for s in (-1, 1):
            lamps += [
                {
                    "part": "hull",
                    "at": [s * (self.hood_hw - 0.12), self.hood_top - 0.10, zf + 0.16],
                    "aim": [0.0, -0.15, 1.0],
                },
                {
                    "part": "hull",
                    "at": [s * (self.cab_hw - 0.18), self.cab_top + 0.08, zl],
                    "aim": [0.0, -0.3, 1.0],
                },
                {
                    "part": "hull",
                    "kind": "backup",
                    "at": [s * (self.cab_hw - 0.18), self.cab_top + 0.08, self.cab_z0 - 0.08],
                    "aim": [0.0, -0.3, -1.0],
                },
            ]
        return {
            "name": self.NAME,
            "body": bodies,
            "joint": joints,
            "seat": [
                {
                    "name": "cab",
                    "body": "hull",
                    "eye": [
                        0.0,
                        round(self.fender_y + 1.25, 3),
                        round((self.cab_z0 + self.cab_z1) / 2 + 0.05, 3),
                    ],
                    "fov_deg": 72,
                }
            ],
            "engine": [
                {
                    "name": "engine",
                    "seat": "cab",
                    "start_s": 1.2,
                    "idle_rpm": self.idle_rpm,
                    "rated_rpm": self.rated_rpm,
                    "power": self.power,
                    "governor": {
                        "range": "range.position",
                        "range_rpm": self.range_rpm,
                        "load_rpm": self.rated_rpm - max(self.range_rpm),
                        "demand": "drive.push",
                        "demand_free": 0.3,
                        "demand_full": 0.75,
                    }
                    if max(self.range_rpm) < self.rated_rpm
                    else {"range": "range.position", "range_rpm": self.range_rpm},
                }
            ],
            "control": controls,
            "filter": [{"name": "travel", "throttle": "throttle.value", "steer": "steer.value"}],
            "pump": [{"name": "pump", "engine": "engine"}],
            "ram": rams,
            "track_pair": [
                {
                    "name": "tracks",
                    "x": self.gauge / 2,
                    "axle_y": round(self.station_y, 4),
                    "stations": self.stations,
                    "spacing": self.spacing,
                    "radius": round(self.station_y, 4),
                    "width": self.shoe_w,
                    "seat": 0.002,
                    "friction": 1.0,
                    "keyed": 1.0,
                    "shear_gain": 1,
                    "wear": self.wear,
                    "flat_length": self.spacing,
                    "longitudinal_friction": 2.25,
                    "lateral_friction": 1.0,
                    "rolling_resistance": 0.05,
                    "compact_depth": self.compact_depth,
                }
            ],
            "hydrostatic_drive": [
                {
                    "name": "drive",
                    "engine": "engine",
                    "tracks": "tracks",
                    "left": "travel.left",
                    "right": "travel.right",
                    "brake": "brake.value",
                    "range": {"share": "range.value"},
                    "rimpull": self.rimpull,
                    "top_speed": self.top_speed,
                    "stroke_s": 0.5,
                    "brake_rise_s": 0.1,
                    "pivot_speed": 0.44,
                    "turn_speed": self.turn_speed,
                    "load_sense": 1.0,
                }
            ],
            "recovery": [
                {
                    "body": "hull",
                    "side": "front",
                    "at": [0.0, self.belly_y + 0.15, zf + 0.10],
                    "drawn": False,
                },
                {
                    "body": "hull",
                    "side": "rear",
                    "at": [0.0, self.belly_y + 0.25, zr - 0.05],
                    "drawn": False,
                },
            ],
            **V.crawler(
                "dozer",
                bangs=["blade", "ripper"] if self.ripper else ["blade"],
                gain_scale=1.0 if self.power > 150000 else 0.8,
                horn_pitch=0.954 if self.power > 150000 else 1.05,
            ),
            "model": {"file": self.MESH, "rig": self.RIG, "color": self.paint},
            "lamp": lamps,
            "exhaust": {
                "part": "hull",
                "at": [
                    round(-self.hood_hw * 0.55, 3),
                    round(self.hood_top + self.stack_h + 0.05, 3),
                    round(zf - 0.40, 3),
                ],
                "aim": [0.0, 1.0, 0.0],
            },
            "warning_light": {
                "part": "hull",
                "at": [
                    round(self.cab_hw - 0.25, 3),
                    round(self.cab_top + 0.14, 3),
                    round((self.cab_z0 + self.cab_z1) / 2, 3),
                ],
            },
        }

    def rig(self):
        r = dict(self._rig)
        r["cylinder"] = self._cyl
        return r


LARGE = Dozer(
    MOD_ID="dtv_dozer_large",
    ITEM_ID="dtv_dozer_large",
    NAME="Large crawler dozer",
    MOD_NAME="Large crawler dozer (38 t, SU blade, ripper)",
    gauge=2.08,
    shoe_w=0.56,
    pitch=0.216,
    shoe_t=0.14,
    grouser=0.07,
    roller_r=0.20,
    stations=8,
    spacing=0.4571,
    idler=None,
    sprocket=(-1.25, 1.18, 0.50),
    carriers=(),
    track_len=3.2,
    belly_y=0.55,
    hood_front=2.30,
    hull_rear=-2.25,
    hood_hw=0.62,
    hood_top=2.28,
    cab_z0=-1.90,
    cab_z1=-0.40,
    cab_top=3.50,
    cab_hw=0.86,
    fender_y=1.78,
    fender_front=0.90,
    stack_r=0.085,
    stack_h=0.55,
    lift_at=(0.0, 0.66, 0.05),
    arm_x=1.45,
    gimbal=(0.0, 0.78, 2.92),
    six_way=False,
    blade_w=3.94,
    blade_profile=[
        (0.0, 3.30),
        (0.18, 3.17),
        (0.55, 3.04),
        (1.00, 3.02),
        (1.40, 3.09),
        (1.69, 3.24),
    ],
    wing=0.30,
    lift_x=0.80,
    lift_base_y=2.05,
    lift_base_z=1.55,
    lift_bore=0.18,
    lift_barrel=0.95,
    lift_min=-11,
    lift_max=25,
    lift_rate=11.0,
    lift_relief=520000,
    tilt_deg=12,
    tilt_relief=450000,
    ripper=True,
    rip_at=(0.0, 1.30, -3.20),
    rip_z=-3.45,
    rip_tip_y=0.12,
    rip_depth=1.05,
    hull_mass=27600,
    frame_mass=2600,
    blade_mass=4000,
    ripper_mass=4300,
    com_y=1.05,
    com_z=-0.25,
    power=259000,
    idle_rpm=700,
    rated_rpm=1850,
    range_rpm=[1850, 1850, 1850],
    ranges=[0.32, 0.58, 1.0],
    rimpull=670000,
    top_speed=2.94,
    turn_speed=0.28,
    wear=4,
    compact_depth=0.7,
    paint=[0.86, 0.60, 0.04],
)
LARGE.idler = None


def _large_layout(d):
    # High drive: front and rear idlers on the roller frame, the sprocket raised behind the cab.
    yb = d.station_y - d.roller_r  # roller bottoms
    d.idler = (1.93, yb + 0.40 + 0.04, 0.40)
    d.track = U.Track(
        x=d.gauge / 2,
        shoe_w=d.shoe_w,
        pitch=d.pitch,
        shoe_t=d.shoe_t,
        grouser=d.grouser,
        sprocket=d.sprocket,
        idler=d.idler,
        rollers=[*d.rollers(), (-1.93, yb + 0.44, 0.4)],
        carriers=(),
    )
    return d


SMALL = Dozer(
    MOD_ID="dtv_dozer_small",
    ITEM_ID="dtv_dozer_small",
    NAME="Small six-way dozer",
    MOD_NAME="Small crawler dozer (8 t, six-way blade)",
    gauge=1.65,
    shoe_w=0.46,
    pitch=0.154,
    shoe_t=0.10,
    grouser=0.045,
    roller_r=0.15,
    stations=6,
    spacing=0.448,
    idler=(1.32, 0.42, 0.30),
    sprocket=(-1.32, 0.50, 0.36),
    carriers=((0.0, 0.70, 0.10),),
    track_len=2.24,
    belly_y=0.40,
    hood_front=1.95,
    hull_rear=-1.70,
    hood_hw=0.42,
    hood_top=1.62,
    cab_z0=-1.45,
    cab_z1=0.00,
    cab_top=2.82,
    cab_hw=0.66,
    fender_y=0.98,
    fender_front=1.35,
    stack_r=0.05,
    stack_h=0.35,
    lift_at=(0.0, 0.45, -0.10),
    arm_x=1.12,
    gimbal=(0.0, 0.48, 2.42),
    six_way=True,
    blade_w=2.92,
    blade_profile=[(0.0, 2.70), (0.12, 2.61), (0.36, 2.53), (0.65, 2.52), (0.95, 2.60)],
    wing=0.0,
    lift_x=0.50,
    lift_base_y=1.40,
    lift_base_z=1.75,
    lift_bore=0.10,
    lift_barrel=0.45,
    lift_min=-10,
    lift_max=24,
    lift_rate=14.0,
    lift_relief=90000,
    angle_deg=25,
    tilt_deg=9,
    tilt_relief=60000,
    ripper=False,
    hull_mass=6500,
    frame_mass=700,
    blade_mass=850,
    com_y=0.80,
    com_z=-0.15,
    power=77000,
    idle_rpm=900,
    rated_rpm=2200,
    range_rpm=[2000, 2200, 2200],
    ranges=[0.45, 0.75, 1.0],
    rimpull=200000,
    top_speed=2.5,
    turn_speed=0.5,
    wear=3,
    compact_depth=0.6,
    paint=[0.86, 0.60, 0.04],
)
_large_layout(LARGE)


def machines():
    return [LARGE, SMALL]
