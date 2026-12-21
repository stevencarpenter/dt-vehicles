"""Crawler excavators: a 36 t class machine with a 6.5 m boom, 3.2 m stick and a 1.9 m3 bucket, and a
5.5 t mini excavator on rubber tracks with a backfill blade and a zero tail swing house.

Figures, with their basis (published spec sheets of the 36 t and 5.5 t size classes; generic, not
one maker's machine):
- Large: operating mass 36 t (undercarriage 12.3 t, house with 6.9 t counterweight 17 t, boom
  3.3 t, stick 1.7 t, bucket 1.7 t); net power 232 kW; track gauge 2.59 m, 600 mm shoes, 4.0 m
  on the ground; tail swing radius 3.5 m; swing speed 9.5 rpm; travel 3.0 and 4.8 km/h; drawbar
  pull 300 kN; bucket breakout about 200 kN, stick 160 kN.
- Mini: operating mass 5.5 t; net power 33 kW; track gauge 1.55 m with 400 mm rubber tracks;
  overall width 1.96 m; house radius 0.98 m (zero tail swing); swing speed 9 rpm; travel 2.8 and
  4.5 km/h; bucket 0.60 m wide.
- The house slews endlessly (joint 'turns') with a swing brake, as the staging3 build allows.
- There is no quick coupler yet, so each bucket is fixed to its stick.
- The bucket linkage is drawn as one cylinder from the stick to the bucket, without the rocker
  and link.
"""
# pyright: reportAttributeAccessIssue=false

import math
from typing import ClassVar

import geom as g
import parts as P
import undercarriage as U
import voices as V
from geom import block, box, cylinder, lathe, plate, side_prism

YELLOW = "#e0a812"
DARK = "#1f2022"
FRAME_DARK = "#2b2c2e"
EDGE = "#3a3b3e"
CW = "#2c2d30"


def _pt(base, ang_deg, L):
    """(y, z) point L from base at an elevation of ang_deg (0 forward along +z, 90 up)."""
    a = math.radians(ang_deg)
    return (base[0] + L * math.sin(a), base[1] + L * math.cos(a))


def _beam(x, p0, p1, hw, hh0, hh1):
    """A box-section member across x = x +- hw, from (y, z) p0 to p1, hh0 and hh1 its half depths."""
    dy, dz = p1[0] - p0[0], p1[1] - p0[1]
    L = math.hypot(dy, dz)
    ny, nz = dz / L, -dy / L  # the side normal in (y, z)
    pts = []
    for (py, pz), hh in ((p0, hh0), (p1, hh1)):
        for s in (-1, 1):
            for dx in (-hw, hw):
                pts.append((x + dx, py + s * hh * ny, pz + s * hh * nz))
    return block(pts, chamfer=0.01)


def _elev(p0, p1):
    return math.degrees(math.atan2(p1[0] - p0[0], p1[1] - p0[1]))


class Excavator:
    VERSION = 2
    # The undercarriage in black and the bucket in the body colour, as the 36 t class is sold.
    PAINT_AREAS: ClassVar[dict[str, list[float]]] = {
        "track_frames": [0.13, 0.13, 0.14],
        "track_wheels": [0.15, 0.15, 0.16],
        "carbody": [0.13, 0.13, 0.14],
    }

    # Spec values, set from the keyword arguments of each instance below.
    MOD_ID: str
    ITEM_ID: str
    NAME: str
    MOD_NAME: str
    scale: float
    gauge: float
    shoe_w: float
    pitch: float
    shoe_t: float
    grouser: float
    roller_r: float
    stations: int
    spacing: float
    idler: tuple[float, float]
    sprocket: tuple[float, float]
    carriers: tuple[tuple[float, ...], ...]
    track_len: float
    shoe_colour: str
    keyed: float
    wear: int
    long_friction: float
    car_len: float
    ring_r: float
    slew_at: tuple[float, float, float]
    house_hw: float
    house_rear: float
    house_front: float
    deck_h: float
    cw_h: float
    hood_h: float
    tank_h: float
    cab_z0: float
    cab_z1: float
    cab_h: float
    cab_hw: float
    stack_r: float
    stack_h: float
    foot: tuple[float, float, float]
    boom1: tuple[float, float]
    boom2: tuple[float, float]
    stick: tuple[float, float]
    bucket: tuple[float, float]
    stick_tail: float
    boom_hw: float
    boom_hh: float
    stick_hw: float
    bucket_w: float
    teeth: int
    boom_bore: float
    boom_barrel: float
    boom_cyl_base_dz: float
    stick_bore: float
    stick_barrel: float
    bucket_bore: float
    bucket_barrel: float
    boom_stops: tuple[int, int]
    stick_stops: tuple[int, int]
    bucket_stops: tuple[int, int]
    base_mass: int
    house_mass: int
    boom_mass: int
    stick_mass: int
    bucket_mass: int
    swing_rate: float
    swing_relief: int
    boom_rate: float
    boom_relief: int
    stick_rate: float
    stick_relief: int
    bucket_rate: float
    bucket_relief: int
    blade: bool
    track_style: str
    power: int
    idle_rpm: int
    rated_rpm: int
    ranges: list[float]
    rimpull: int
    top_speed: float
    paint: list[float]
    blade_mass: int
    blade_at: tuple[float, float, float]
    blade_w: float
    blade_h: float
    blade_z: float
    blade_relief: int

    def __init__(self, **k):
        self.__dict__.update(k)
        self.MESH = self.ITEM_ID + ".mesh"
        self.RIG = self.ITEM_ID + "_rig.toml"
        yb = self.roller_bottom
        n, s = self.stations, self.spacing
        rollers = [((n - 1) / 2 * s - i * s, self.station_y, self.roller_r) for i in range(n)]
        zi, ri = self.idler
        zs, rs = self.sprocket
        carriers = [(z, 0.0, r) for z, r in self.carriers]
        carriers = [(z, yb + 0.01 + (ri + rs) - r - 0.005, r) for z, _, r in carriers]
        self.track = U.Track(
            x=self.gauge / 2,
            shoe_w=self.shoe_w,
            pitch=self.pitch,
            shoe_t=self.shoe_t,
            grouser=self.grouser,
            sprocket=(zs, yb + rs + 0.01, rs),
            idler=(zi, yb + ri + 0.01, ri),
            rollers=rollers,
            carriers=carriers,
            shoe_colour=self.shoe_colour,
        )
        self._cyl = []
        # The arm's pins at rest, in (y, z).
        F = (self.foot[1], self.foot[2])
        K = _pt(F, self.boom1[1], self.boom1[0])
        S = _pt(K, self.boom2[1], self.boom2[0])
        B = _pt(S, self.stick[1], self.stick[0])
        T = _pt(B, self.bucket[1], self.bucket[0])
        self.F, self.K, self.S, self.B, self.T = F, K, S, B, T
        # The cylinders' pins at rest, in (y, z).
        bh = self.boom_hh
        self.tail = _pt(S, self.stick[1] + 180, self.stick_tail)
        n1 = math.radians(self.boom1[1] - 90)  # below the boom's line
        ob = _pt(F, self.boom1[1], self.boom1[0] * 0.62)
        self.on_boom = (ob[0] + bh * 1.2 * math.sin(n1), ob[1] + bh * 1.2 * math.cos(n1))
        self.boom_cyl_base = (
            self.slew_at[1] + self.deck_h * 0.55,
            self.foot[2] + self.boom_cyl_base_dz,
        )
        self.top_k = (K[0] + bh * 1.6, K[1] - bh * 0.4)
        sp = _pt(S, self.stick[1], self.stick[0] * 0.22)
        ny = math.radians(self.stick[1] + 90)
        self.sb = (sp[0] + bh * 0.9 * math.sin(ny), sp[1] + bh * 0.9 * math.cos(ny))
        self.lug = _pt(B, self.bucket[1] + 100, self.bucket[0] * 0.30)

    @property
    def station_y(self):
        return self.roller_r + self.shoe_t / 2 + self.shoe_t * 0.25 + self.grouser

    @property
    def roller_bottom(self):
        return self.station_y - self.roller_r

    def p3(self, yz, x=None):
        return (self.foot[0] if x is None else x, yz[0], yz[1])

    def layout(self):
        """The measures the Blender pass's excavator parts are built to (blender/
        detail_excavator.py), in the item's frame: pins as (y, z), x the boom's middle."""
        y0, hw, zr = self.slew_at[1], self.house_hw, self.house_rear
        pts, (cy, cz), r = self.bucket_profile()
        d = math.radians(self.bucket[1])
        tip = (math.sin(d), math.cos(d))
        back = ((pts[4][0] - cy) / r, (pts[4][1] - cz) / r)
        zs, rs = self.sprocket
        zi, ri = self.idler
        out = {
            "scale": self.scale,
            "fx": self.foot[0],
            "F": self.F,
            "K": self.K,
            "S": self.S,
            "B": self.B,
            "T": self.T,
            "tail": self.tail,
            "on_boom": self.on_boom,
            "top_k": self.top_k,
            "sb": self.sb,
            "lug": self.lug,
            "boom_cyl_base": self.boom_cyl_base,
            "boom_hw": self.boom_hw,
            "boom_hh": self.boom_hh,
            "stick_hw": self.stick_hw,
            "boom_bore": self.boom_bore,
            "stick_bore": self.stick_bore,
            "bucket_bore": self.bucket_bore,
            "bucket_w": self.bucket_w,
            "bucket_c": (cy, cz),
            "bucket_r": r,
            "bucket_tip": tip,
            "bucket_back": back,
            "teeth": self.teeth,
            "y0": y0,
            "deck": y0 + self.deck_h,
            "hw": hw,
            "zr": zr,
            "zf": self.house_front,
            "cw_h": self.cw_h,
            "hood_h": self.hood_h,
            "tank_h": self.tank_h,
            "ez0": zr * 0.80 + 0.05,
            "ez1": self.cab_z0 - 0.05,
            "rx0": -hw + 0.03,
            "rx1": self.foot[0] - self.boom_hw - 0.12,
            "cab_x": hw - self.cab_hw - 0.03,
            "cab_hw": self.cab_hw,
            "cab_z0": self.cab_z0,
            "cab_z1": self.cab_z1,
            "cab_h": self.cab_h,
            "stack": (-hw * 0.5, y0 + self.deck_h + self.hood_h, zr * 0.80 + 0.5),
            "stack_r": self.stack_r,
            "stack_h": self.stack_h,
            "car_y0": self.roller_bottom + 0.16,
            "car_hw": self.gauge / 2 - self.shoe_w / 2 - 0.04,
            "car_len": self.car_len,
            "ring_r": self.ring_r,
            "gauge": self.gauge,
            "shoe_w": self.shoe_w,
            "sprocket": (zs, self.roller_bottom + rs + 0.01, rs),
            "idler": (zi, self.roller_bottom + ri + 0.01, ri),
            "blade": self.blade,
        }
        if self.blade:
            out.update(
                blade_at=self.blade_at,
                blade_w=self.blade_w,
                blade_h=self.blade_h,
                blade_z=self.blade_z,
                blade_cyl_base=(self.blade_at[1] + 0.20, self.blade_at[2] - 0.15),
                blade_cyl_end=(self.blade_h * 0.75, self.blade_z - 0.10),
            )
        return out

    # ------------------------------------------------------------------------------- model
    def model(self):
        m = g.Model(self.ITEM_ID)
        base = m.part("base", (0.0, 0.0, 0.0))
        self._carbody(base)
        self._rig, _L, _n, _pitch = U.build(
            m, self.track, "base", prefix="uc", style=self.track_style
        )
        house = m.part("house", self.slew_at, "base")
        self._house(m, house)
        self._arm(m)
        if self.blade:
            self._blade(m)
        return m

    def _carbody(self, p):
        y0 = self.roller_bottom + 0.16
        hw = self.gauge / 2 - self.shoe_w / 2 - 0.04
        # The car body between the track frames and the swing bearing on top.
        p.spec("excavator.carbody", **self.layout())
        with g.tagged("excavator.carbody"):
            p.add(
                side_prism(
                    [
                        (-self.car_len, y0 + 0.05),
                        (-self.car_len - 0.15, y0 + 0.30),
                        (-self.car_len, self.slew_at[1] - 0.10),
                        (self.car_len, self.slew_at[1] - 0.10),
                        (self.car_len + 0.15, y0 + 0.30),
                        (self.car_len, y0 + 0.05),
                    ],
                    -hw,
                    hw,
                ),
                FRAME_DARK,
            )
            p.add(
                lathe(
                    [(self.ring_r, self.slew_at[1] - 0.10), (self.ring_r, self.slew_at[1] - 0.01)],
                    (0.0, 0.0, 0.0),
                    "y",
                    40,
                ),
                DARK,
            )

    def _cab_at(self, part, dx, z0, z1, y0, y1, hw):
        P.rops_cab(
            part,
            z0,
            z1,
            y0,
            y1,
            hw,
            YELLOW,
            front_rake=0.10,
            roof_overhang=0.03,
            dx=dx,
            controls="joysticks",
        )

    def _house(self, m, p):
        y0 = self.slew_at[1]
        hw, zr, zf = self.house_hw, self.house_rear, self.house_front
        deck = y0 + self.deck_h
        # Upper frame and deck.
        p.spec("excavator.deck", **self.layout())
        with g.tagged("excavator.deck"):
            p.add(
                box(
                    (hw - 0.05, self.deck_h / 2, (zf - zr) / 2 - 0.25),
                    (0.0, y0 + self.deck_h / 2, (zf + zr) / 2 + 0.1),
                    chamfer=0.02,
                ),
                YELLOW,
                "paint",
            )
        # Counterweight: a heavy curved casting at the rear, rounded in plan.
        p.spec("excavator.counterweight", **self.layout())
        with g.tagged("excavator.counterweight"):
            cw_r = -zr
            span = math.degrees(math.asin(min(1.0, (hw - 0.02) / cw_r)))
            segs = 18
            for i in range(segs):
                a0, a1 = (
                    math.radians(-span + 2 * span * i / segs),
                    math.radians(-span + 2 * span * (i + 1) / segs),
                )
                quad = []
                for a in (a0, a1):
                    for r, y in (
                        (cw_r * 0.80, y0 + 0.05),
                        (cw_r * 0.80, deck + self.cw_h),
                        (cw_r, deck + self.cw_h),
                        (cw_r, y0 + 0.05),
                    ):
                        quad.append((r * math.sin(a), y, -r * math.cos(a)))
                p.add(g.hull(quad), CW, "dark")
        # Engine hood behind the cab, and the right-hand tank and pump housings ahead of it.
        ez0, ez1 = zr * 0.80 + 0.05, self.cab_z0 - 0.05
        p.spec("excavator.hood", **self.layout())
        with g.tagged("excavator.hood"):
            p.add(
                box(
                    (hw - 0.06, self.hood_h / 2, (ez1 - ez0) / 2),
                    (0.0, deck + self.hood_h / 2, (ez0 + ez1) / 2),
                    chamfer=0.03,
                ),
                YELLOW,
                "paint",
            )
            for i in range(4):
                p.add(
                    box(
                        (0.30, 0.005, 0.012),
                        (-hw * 0.4, deck + self.hood_h + 0.005, ez0 + 0.25 + i * 0.12),
                    ),
                    DARK,
                )
        rx0, rx1 = -hw + 0.03, self.foot[0] - self.boom_hw - 0.12
        p.spec("excavator.tanks", **self.layout())
        with g.tagged("excavator.tanks"):
            p.add(
                box(
                    ((rx1 - rx0) / 2, self.tank_h / 2, (zf - 0.05 - ez1) / 2),
                    ((rx0 + rx1) / 2, deck + self.tank_h / 2, (zf - 0.05 + ez1) / 2),
                    chamfer=0.03,
                ),
                YELLOW,
                "paint",
            )
        P.handrail(
            p,
            [
                (rx0 + 0.04, deck + self.tank_h, zf - 0.15),
                (rx0 + 0.04, deck + self.tank_h + 0.45, zf - 0.15),
                (rx0 + 0.04, deck + self.tank_h + 0.45, ez1 + 0.2),
                (rx0 + 0.04, deck + self.tank_h, ez1 + 0.2),
            ],
            colour=DARK,
        )
        # Exhaust stack and the air cleaner on the hood.
        ex = (-hw * 0.5, deck + self.hood_h, ez0 + 0.45)
        p.spec("excavator.stack", **self.layout())
        with g.tagged("excavator.stack"):
            p.add(cylinder(ex, (ex[0], ex[1] + self.stack_h, ex[2]), self.stack_r, 14), DARK)
        # The cab, on the left front.
        cx = hw - self.cab_hw - 0.03
        self._cab_at(p, cx, self.cab_z0, self.cab_z1, deck, deck + self.cab_h, self.cab_hw)
        # The boom foot's bracket.
        fx, fy, fz = self.foot
        p.spec("excavator.foot", **self.layout())
        with g.tagged("excavator.foot"):
            for s in (-1, 1):
                p.add(
                    side_prism(
                        [
                            (fz - 0.9, y0 + 0.05),
                            (fz + 0.25, y0 + 0.05),
                            (fz + 0.25, fy + 0.15),
                            (fz - 0.25, fy + 0.25),
                            (fz - 0.9, deck),
                        ],
                        fx + s * (self.boom_hw + 0.02) - 0.03,
                        fx + s * (self.boom_hw + 0.02) + 0.03,
                    ),
                    FRAME_DARK,
                )
        # Lamps: on the house front by the boom and on the cab roof.
        P.lamp_box(p, (rx1 - 0.15, deck + self.tank_h + 0.05, zf - 0.08), (0.07, 0.05, 0.03))
        P.lamp_box(p, (cx, deck + self.cab_h + 0.07, self.cab_z1 - 0.05), (0.08, 0.05, 0.04))
        P.beacon(
            p, (cx - self.cab_hw + 0.2, deck + self.cab_h + 0.06, (self.cab_z0 + self.cab_z1) / 2)
        )
        P.mirror(
            p,
            (hw - 0.02, deck + self.tank_h * 0.5, zf - 0.2),
            (hw + 0.10, deck + self.tank_h + 0.35, zf - 0.15),
        )

    def _arm(self, m):
        fx = self.foot[0]
        F, K, S, B = self.F, self.K, self.S, self.B
        bh = self.boom_hh
        boom = m.part("boom", self.p3(F), "house")
        boom.spec("excavator.boom", **self.layout())
        with g.tagged("excavator.boom"):
            boom.add(_beam(fx, F, K, self.boom_hw, bh * 0.8, bh * 1.15), YELLOW, "paint")
            boom.add(_beam(fx, K, S, self.boom_hw * 0.92, bh * 1.15, bh * 0.70), YELLOW, "paint")
            boom.add(
                lathe(
                    [(bh * 0.7, -self.boom_hw - 0.02), (bh * 0.7, self.boom_hw + 0.02)],
                    self.p3(F),
                    "x",
                    20,
                ),
                FRAME_DARK,
            )
            boom.add(
                lathe(
                    [(bh * 0.5, -self.boom_hw - 0.04), (bh * 0.5, self.boom_hw + 0.04)],
                    self.p3(S),
                    "x",
                    20,
                ),
                FRAME_DARK,
            )
        P.lamp_box(
            boom,
            (fx + self.boom_hw + 0.06, K[0] - 0.2, K[1] - 0.25),
            (0.03, 0.06, 0.06),
            aim=(0, 0, 1),
        )
        stick = m.part("stick", self.p3(S), "boom")
        stick.spec("excavator.stick", **self.layout())
        with g.tagged("excavator.stick"):
            stick.add(_beam(fx, self.tail, B, self.stick_hw, bh * 0.65, bh * 0.45), YELLOW, "paint")
            stick.add(
                lathe(
                    [(bh * 0.40, -self.stick_hw - 0.03), (bh * 0.40, self.stick_hw + 0.03)],
                    self.p3(B),
                    "x",
                    18,
                ),
                FRAME_DARK,
            )
        self._bucket(m)
        # Cylinders: boom pair, stick and bucket.
        cy = []
        on_boom, base, top_k, tail = self.on_boom, self.boom_cyl_base, self.top_k, self.tail
        for s in (-1, 1):
            tag = "l" if s > 0 else "r"
            x = fx + s * (self.boom_hw + self.boom_bore * 0.6)
            cy.append(
                (
                    f"boom_cyl_{tag}",
                    (x, *base),
                    (x, *on_boom),
                    "house",
                    "boom",
                    self.boom_bore,
                    self.boom_bore * 0.6,
                    self.boom_barrel,
                )
            )
        cy.append(
            (
                "stick_cyl",
                (fx, *top_k),
                (fx, *tail),
                "boom",
                "stick",
                self.stick_bore,
                self.stick_bore * 0.6,
                self.stick_barrel,
            )
        )
        cy.append(
            (
                "bucket_cyl",
                (fx, *self.sb),
                (fx, *self.lug),
                "stick",
                "bucket",
                self.bucket_bore,
                self.bucket_bore * 0.6,
                self.bucket_barrel,
            )
        )
        for name, a, b, pa, pb, bore, rod, barrel in cy:
            self._cyl.append(P.cylinder_parts(m, name, a, b, pa, pb, bore, rod, barrel))

    def bucket_profile(self):
        """The shell from the tip round its back to the heel, (y, z) points."""
        B = self.B
        d = math.radians(self.bucket[1])
        dy, dz = math.sin(d), math.cos(d)
        ny, nz = -dz, dy  # the shell's back side, turned from the tip line
        if ny < 0:
            ny, nz = -ny, -nz
        # Back side faces away from the machine: the side with +z when the tip points down.
        ny, nz = (dz, -dy) if dz * 0 + (-dy) > 0 else (-dz, dy)
        r = self.bucket[0] * 0.5
        cy, cz = B[0] + dy * r * 1.02, B[1] + dz * r * 1.02
        pts = []
        for i in range(9):
            phi = math.radians(180 * i / 8)
            pts.append(
                (
                    cy + r * (math.cos(phi) * dy + math.sin(phi) * ny),
                    cz + r * (math.cos(phi) * dz + math.sin(phi) * nz),
                )
            )
        return pts, (cy, cz), r

    def _bucket(self, m):
        fx = self.foot[0]
        b = m.part("bucket", self.p3(self.B), "stick")
        b.spec("excavator.bucket", **self.layout())
        with g.tagged("excavator.bucket"):
            W = self.bucket_w
            pts, (_cy, _cz), _r = self.bucket_profile()
            b.add(
                plate([(z, y) for y, z in pts], fx - W / 2 + 0.02, fx + W / 2 - 0.02, 0.03),
                YELLOW,
                "paint",
            )
            b.add(
                plate(
                    [(z, y) for y, z in reversed(pts)], fx - W / 2 + 0.02, fx + W / 2 - 0.02, 0.03
                ),
                FRAME_DARK,
            )
            for s in (-1, 1):
                x = fx + s * (W / 2 - 0.01)
                b.add(side_prism([(z, y) for y, z in pts], x - 0.012, x + 0.012), YELLOW, "paint")
            # The hinge ears and the lip with its teeth.
            b.add(
                lathe(
                    [
                        (0.10 * self.scale, -self.stick_hw - 0.06),
                        (0.10 * self.scale, self.stick_hw + 0.06),
                    ],
                    self.p3(self.B),
                    "x",
                    16,
                ),
                FRAME_DARK,
            )
            ty, tz = pts[0]
            d = math.radians(self.bucket[1])
            dy, dz = math.sin(d), math.cos(d)
            b.add(
                box((W / 2 - 0.02, 0.02 * self.scale, 0.05 * self.scale), (fx, ty, tz)),
                EDGE,
                "steel",
            )
            for i in range(self.teeth):
                x = fx - W / 2 + 0.08 * self.scale + i * (W - 0.16 * self.scale) / (self.teeth - 1)
                L = 0.17 * self.scale
                tip = (ty + dy * L, tz + dz * L)
                qs = []
                for (py, pz), w, h in (
                    ((ty, tz), 0.045 * self.scale, 0.035 * self.scale),
                    (tip, 0.02 * self.scale, 0.008),
                ):
                    for sx in (-1, 1):
                        for sh in (-1, 1):
                            qs.append((x + sx * w, py + sh * h * dz, pz - sh * h * dy))
                b.add(g.hull(qs), EDGE, "steel")
        self.tip_out = (ty + dy * 0.17 * self.scale, tz + dz * 0.17 * self.scale)

    def _blade(self, m):
        bl = m.part("blade", self.blade_at, "base")
        bl.spec("excavator.blade", **self.layout())
        with g.tagged("excavator.blade"):
            W, H, z = self.blade_w, self.blade_h, self.blade_z
            prof = [(0.0, z + 0.06), (H * 0.25, z), (H * 0.65, z - 0.01), (H, z + 0.04)]
            bl.add(plate([(zz, y) for y, zz in prof], -W / 2, W / 2, 0.025), YELLOW, "paint")
            bl.add(box((W / 2 - 0.02, 0.025, 0.012), (0.0, 0.03, z + 0.05)), EDGE, "steel")
            for s in (-1, 1):
                bl.add(
                    _beam(
                        s * 0.45,
                        (self.blade_at[1], self.blade_at[2]),
                        (H * 0.5, z - 0.05),
                        0.04,
                        0.06,
                        0.08,
                    ),
                    YELLOW,
                    "paint",
                )
        self._cyl.append(
            P.cylinder_parts(
                m,
                "blade_cyl",
                (0.0, self.blade_at[1] + 0.20, self.blade_at[2] - 0.15),
                (0.0, H * 0.75, z - 0.10),
                "base",
                "blade",
                0.07,
                0.04,
                0.22,
            )
        )

    # ------------------------------------------------------------------------------- item
    def item(self):
        fx = self.foot[0]
        F, K, S, B = self.F, self.K, self.S, self.B
        y0 = self.slew_at[1]
        hw, zr, zf = self.house_hw, self.house_rear, self.house_front
        deck = y0 + self.deck_h
        pts, (cy, cz), r = self.bucket_profile()

        def seg_box(p0, p1, hw_, hh):
            L = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            return {
                "box": [hw_, hh, round(L / 2, 3)],
                "at": [fx, round((p0[0] + p1[0]) / 2, 3), round((p0[1] + p1[1]) / 2, 3)],
                "rot_deg": [round(-_elev(p0, p1), 2), 0.0, 0.0],
            }

        tail = _pt(S, self.stick[1] + 180, self.stick_tail)
        cab_x = hw - self.cab_hw - 0.03
        bodies = [
            {
                "#": "The undercarriage: track frames, car body and the swing bearing's outer race. The tracks stand under it.",
                "name": "base",
                "part": "base",
                "mass": self.base_mass,
                "center_of_mass": [0.0, round(self.station_y + 0.2, 3), 0.0],
                "inertia_box": [self.gauge / 2 + self.shoe_w / 2, 0.45, self.track_len / 2],
                "shape": [
                    {
                        "box": [
                            self.gauge / 2 - self.shoe_w / 2 - 0.04,
                            round((y0 - self.roller_bottom - 0.25) / 2, 3),
                            self.car_len,
                        ],
                        "at": [0.0, round((y0 + self.roller_bottom + 0.15) / 2, 3), 0.0],
                    }
                ],
            },
            {
                "#": "The house on its swing bearing: frame, counterweight, engine, tanks and cab.",
                "name": "house",
                "origin": list(self.slew_at),
                "part": "house",
                "mass": self.house_mass,
                "center_of_mass": [0.0, round(deck + 0.1, 3), round(zr * 0.45, 3)],
                "shape": [
                    {
                        "box": [
                            hw - 0.05,
                            round(self.deck_h / 2 + self.hood_h / 2, 3),
                            round((zf - zr) / 2, 3),
                        ],
                        "at": [
                            0.0,
                            round(y0 + (self.deck_h + self.hood_h) / 2, 3),
                            round((zf + zr) / 2, 3),
                        ],
                    },
                    {
                        "box": [
                            self.cab_hw,
                            round(self.cab_h / 2, 3),
                            round((self.cab_z1 - self.cab_z0) / 2, 3),
                        ],
                        "at": [
                            round(cab_x, 3),
                            round(deck + self.cab_h / 2, 3),
                            round((self.cab_z0 + self.cab_z1) / 2, 3),
                        ],
                    },
                ],
            },
            {
                "name": "boom",
                "origin": list(self.p3(F)),
                "part": "boom",
                "mass": self.boom_mass,
                "shape": [
                    seg_box(F, K, self.boom_hw, round(self.boom_hh, 3)),
                    seg_box(K, S, self.boom_hw, round(self.boom_hh * 0.9, 3)),
                ],
            },
            {
                "name": "stick",
                "origin": list(self.p3(S)),
                "part": "stick",
                "mass": self.stick_mass,
                "shape": [seg_box(tail, B, self.stick_hw, round(self.boom_hh * 0.55, 3))],
            },
            {
                "#": "The bucket: its curved shell and side plates cut and hold the dirt, its lip the mouth.",
                "name": "bucket",
                "origin": list(self.p3(B)),
                "part": "bucket",
                "mass": self.bucket_mass,
                "cut": {
                    "sharpness": 0.02,
                    "face": {
                        "width": self.bucket_w,
                        "height": round(self.bucket[0] * 0.9, 3),
                        "thickness": 0.06,
                        "at": [fx, round(cy, 3), round(cz, 3)],
                    },
                },
                "shape": [
                    {
                        "profile": [[round(y - B[0], 4), round(z - B[1], 4)] for y, z in pts],
                        "width": self.bucket_w,
                        "thickness": 0.04,
                        "at": list(self.p3(B)),
                        "grains": True,
                    }
                ]
                + [
                    {
                        "box": [0.02, round(r * 0.75, 3), round(r * 0.75, 3)],
                        "at": [
                            round(fx + s * (self.bucket_w / 2 - 0.02), 3),
                            round(cy, 3),
                            round(cz, 3),
                        ],
                        "rot_deg": [round(-self.bucket[1], 2), 0.0, 0.0],
                        "grains": True,
                    }
                    for s in (-1, 1)
                ]
                + [
                    {
                        "box": [
                            round(self.bucket_w / 2 - 0.02, 3),
                            0.03,
                            round(0.09 * self.scale + 0.02, 3),
                        ],
                        "at": [fx, round(pts[0][0], 3), round(pts[0][1], 3)],
                        "rot_deg": [round(-self.bucket[1], 2), 0.0, 0.0],
                        "mouth": True,
                        "grains": True,
                    }
                ],
            },
        ]
        joints = [
            {
                "name": "swing",
                "kind": "hinge",
                "parent": "base",
                "child": "house",
                "at": list(self.slew_at),
                "axis": [0.0, 1.0, 0.0],
                "turns": True,
            },
            {
                "name": "boom",
                "kind": "hinge",
                "parent": "house",
                "child": "boom",
                "at": list(self.p3(F)),
                "axis": [-1.0, 0.0, 0.0],
                "min_deg": self.boom_stops[0],
                "max_deg": self.boom_stops[1],
            },
            {
                "name": "stick",
                "kind": "hinge",
                "parent": "boom",
                "child": "stick",
                "at": list(self.p3(S)),
                "axis": [-1.0, 0.0, 0.0],
                "min_deg": self.stick_stops[0],
                "max_deg": self.stick_stops[1],
            },
            {
                "name": "bucket",
                "kind": "hinge",
                "parent": "stick",
                "child": "bucket",
                "at": list(self.p3(B)),
                "axis": [-1.0, 0.0, 0.0],
                "min_deg": self.bucket_stops[0],
                "max_deg": self.bucket_stops[1],
            },
        ]
        rams = [
            {
                "name": "swing_ram",
                "joint": "swing",
                "pump": "pump",
                "ask": "swing.value",
                "rate_deg": self.swing_rate,
                "relief": self.swing_relief,
                "#": "Let go, the swing brake stops the house and holds it; the swing has its own pump circuit.",
                "brake": self.swing_relief * 8,
                "own_flow": True,
            },
            {
                "name": "boom_ram",
                "joint": "boom",
                "pump": "pump",
                "ask": "boom.value",
                "rate_deg": self.boom_rate,
                "relief": self.boom_relief,
                "rise_s": 0.25,
            },
            {
                "name": "stick_ram",
                "joint": "stick",
                "pump": "pump",
                "ask": "stick.value",
                "rate_deg": self.stick_rate,
                "relief": self.stick_relief,
                "rise_s": 0.25,
            },
            {
                "name": "bucket_ram",
                "joint": "bucket",
                "pump": "pump",
                "ask": "bucket.value",
                "rate_deg": self.bucket_rate,
                "relief": self.bucket_relief,
                "rise_s": 0.25,
            },
        ]
        controls = [
            {
                "name": "throttle",
                "label": "Travel",
                "kind": "axis",
                "ends": ["reverse", "forward"],
                "key": "W / S",
                "pad": "RT / LT",
            },
            {
                "name": "steer",
                "label": "Travel steer",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "A / D",
                "pad": "LB / RB",
            },
            {"name": "brake", "label": "Travel brake", "kind": "hold", "key": "Space", "pad": "A"},
            {"name": "range", "kind": "select", "positions": self.ranges, "start": 0},
            {
                "name": "swing",
                "label": "Swing",
                "kind": "axis",
                "ends": ["right", "left"],
                "key": "Q / E",
                "pad": "-LS x",
            },
            {
                "name": "boom",
                "label": "Boom",
                "kind": "axis",
                "ends": ["lower", "raise"],
                "key": "Up / Down",
                "pad": "RS y",
            },
            {
                "name": "stick",
                "label": "Stick",
                "kind": "axis",
                "ends": ["in", "out"],
                "key": "Right / Left",
                "pad": "-LS y",
            },
            {
                "name": "bucket",
                "label": "Bucket",
                "kind": "axis",
                "ends": ["curl", "dump"],
                "key": "F / R",
                "pad": "-RS x",
            },
        ]
        if self.blade:
            bodies.append(
                {
                    "#": "The backfill blade on its arms from the track frame.",
                    "name": "blade",
                    "origin": list(self.blade_at),
                    "part": "blade",
                    "mass": self.blade_mass,
                    "cut": {"sharpness": 0.02},
                    "shape": [
                        {
                            "profile": [
                                [round(y - self.blade_at[1], 4), round(z - self.blade_at[2], 4)]
                                for y, z in [
                                    (0.0, self.blade_z + 0.06),
                                    (self.blade_h * 0.25, self.blade_z),
                                    (self.blade_h * 0.65, self.blade_z - 0.01),
                                    (self.blade_h, self.blade_z + 0.04),
                                ]
                            ],
                            "width": self.blade_w,
                            "thickness": 0.04,
                            "at": list(self.blade_at),
                            "grains": True,
                        }
                    ],
                }
            )
            joints.append(
                {
                    "name": "blade_lift",
                    "kind": "hinge",
                    "parent": "base",
                    "child": "blade",
                    "at": list(self.blade_at),
                    "axis": [-1.0, 0.0, 0.0],
                    "min_deg": -9,
                    "max_deg": 22,
                }
            )
            rams.append(
                {
                    "name": "blade_ram",
                    "joint": "blade_lift",
                    "pump": "pump",
                    "ask": "blade.value",
                    "rate_deg": 20.0,
                    "relief": self.blade_relief,
                }
            )
            controls.append(
                {
                    "name": "blade",
                    "label": "Blade",
                    "kind": "axis",
                    "ends": ["lower", "raise"],
                    "key": "PageUp / PageDown",
                    "pad": "d-pad up / d-pad down",
                }
            )
        return {
            "name": self.NAME,
            "body": bodies,
            "joint": joints,
            "seat": [
                {
                    "name": "cab",
                    "body": "house",
                    "eye": [
                        round(cab_x, 3),
                        round(deck + max(self.cab_h * 0.62, 1.21), 3),  # a sitting driver's eye
                        round((self.cab_z0 + self.cab_z1) / 2 + 0.15, 3),
                    ],
                    "fov_deg": 75,
                }
            ],
            "engine": [
                {
                    "name": "engine",
                    "seat": "cab",
                    "start_s": 1.0,
                    "idle_rpm": self.idle_rpm,
                    "rated_rpm": self.rated_rpm,
                    "power": self.power,
                }
            ],
            "control": controls,
            "filter": [{"name": "travel", "throttle": "throttle.value", "steer": "steer.value"}],
            "pump": [
                {
                    "#": "Boom, stick and bucket share the main pumps' power; the levers hold the engine off idle.",
                    "name": "pump",
                    "engine": "engine",
                    "drive": "drive",
                    "relief_load": 2.0,
                    "power": round(self.power * 0.4),
                    "swash_s": 0.3,
                }
            ],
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
                    "keyed": self.keyed,
                    "shear_gain": 1,
                    "wear": self.wear,
                    "flat_length": self.spacing,
                    "longitudinal_friction": self.long_friction,
                    "lateral_friction": 1.0,
                    "rolling_resistance": 0.05,
                    "compact_depth": 0.6,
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
                    "stroke_s": 0.6,
                    "brake_rise_s": 0.1,
                    "pivot_speed": 0.5,
                    "turn_speed": 0.5,
                    "load_sense": 0.5,
                    "auto_idle_s": 4.0,
                }
            ],
            "recovery": [
                {
                    "body": "base",
                    "side": "front",
                    "at": [0.0, round(self.roller_bottom + 0.35, 3), round(self.car_len + 0.1, 3)],
                    "drawn": False,
                },
                {
                    "body": "base",
                    "side": "rear",
                    "at": [0.0, round(self.roller_bottom + 0.35, 3), round(-self.car_len - 0.1, 3)],
                    "drawn": False,
                },
            ],
            **V.crawler(
                "excavator",
                bangs=["boom", "stick", "bucket"],
                gain_scale=1.0 if self.scale >= 1 else 0.8,
                horn_pitch=0.972 if self.scale >= 1 else 1.05,
            ),
            "model": {"file": self.MESH, "rig": self.RIG, "color": self.paint},
            "lamp": [
                {
                    "part": "house",
                    "at": [
                        round(self.foot[0] - self.boom_hw - 0.27, 3),
                        round(deck + self.tank_h + 0.05, 3),
                        round(zf - 0.04, 3),
                    ],
                    "aim": [0.0, -0.2, 1.0],
                },
                {
                    "part": "house",
                    "at": [
                        round(cab_x, 3),
                        round(deck + self.cab_h + 0.07, 3),
                        round(self.cab_z1 - 0.01, 3),
                    ],
                    "aim": [0.0, -0.3, 1.0],
                },
                {
                    "part": "boom",
                    "at": [
                        round(fx + self.boom_hw + 0.06, 3),
                        round(K[0] - 0.2, 3),
                        round(K[1] - 0.21, 3),
                    ],
                    "aim": [0.0, -0.4, 1.0],
                },
            ],
            "exhaust": {
                "part": "house",
                "at": [
                    round(-hw * 0.5, 3),
                    round(deck + self.hood_h + self.stack_h + 0.03, 3),
                    round(zr * 0.80 + 0.5, 3),
                ],
                "aim": [0.0, 1.0, 0.0],
            },
            "warning_light": {
                "part": "house",
                "at": [
                    round(cab_x - self.cab_hw + 0.2, 3),
                    round(deck + self.cab_h + 0.14, 3),
                    round((self.cab_z0 + self.cab_z1) / 2, 3),
                ],
            },
        }

    def rig(self):
        r = dict(self._rig)
        r["cylinder"] = self._cyl
        return r


LARGE = Excavator(
    MOD_ID="dtv_excavator_large",
    ITEM_ID="dtv_excavator_large",
    NAME="Large excavator",
    MOD_NAME="Large crawler excavator (36 t)",
    scale=1.0,
    gauge=2.59,
    shoe_w=0.60,
    pitch=0.216,
    shoe_t=0.14,
    grouser=0.04,
    roller_r=0.20,
    stations=8,
    spacing=0.557,
    idler=(2.30, 0.40),
    sprocket=(-2.30, 0.40),
    carriers=((0.85, 0.13), (-0.85, 0.13)),
    track_len=4.94,
    shoe_colour="#3a3b3d",
    track_style="single",
    keyed=1.0,
    wear=3,
    long_friction=2.0,
    car_len=1.05,
    ring_r=1.05,
    slew_at=(0.0, 1.22, 0.0),
    house_hw=1.50,
    house_rear=-3.45,
    house_front=1.95,
    deck_h=0.85,
    cw_h=0.45,
    hood_h=0.55,
    tank_h=0.95,
    cab_z0=-0.35,
    cab_z1=1.75,
    cab_h=1.95,
    cab_hw=0.50,
    stack_r=0.07,
    stack_h=0.45,
    foot=(-0.15, 2.00, 1.45),
    boom1=(3.80, 50.0),
    boom2=(3.40, -15.0),
    stick=(3.20, -50.0),
    bucket=(1.55, -110.0),
    stick_tail=0.75,
    boom_hw=0.30,
    boom_hh=0.38,
    stick_hw=0.22,
    bucket_w=1.50,
    teeth=5,
    boom_bore=0.17,
    boom_barrel=1.45,
    boom_cyl_base_dz=0.55,
    stick_bore=0.19,
    stick_barrel=1.75,
    bucket_bore=0.16,
    bucket_barrel=1.50,
    boom_stops=(-42, 24),
    stick_stops=(-100, 45),
    bucket_stops=(-75, 95),
    base_mass=12300,
    house_mass=17000,
    boom_mass=3300,
    stick_mass=1700,
    bucket_mass=1700,
    swing_rate=57.0,
    swing_relief=110000,
    boom_rate=16.0,
    boom_relief=1300000,
    stick_rate=22.0,
    stick_relief=600000,
    bucket_rate=40.0,
    bucket_relief=330000,
    blade=False,
    power=232000,
    idle_rpm=900,
    rated_rpm=1800,
    ranges=[0.62, 1.0],
    rimpull=300000,
    top_speed=1.33,
    paint=[0.86, 0.60, 0.04],
)

MINI = Excavator(
    MOD_ID="dtv_excavator_mini",
    ITEM_ID="dtv_excavator_mini",
    NAME="Mini excavator",
    MOD_NAME="Mini excavator (5.5 t, rubber tracks)",
    scale=0.45,
    gauge=1.56,
    shoe_w=0.40,
    pitch=0.11,
    shoe_t=0.07,
    grouser=0.025,
    roller_r=0.09,
    stations=5,
    spacing=0.44,
    idler=(1.18, 0.22),
    sprocket=(-1.18, 0.24),
    carriers=((0.0, 0.06),),
    track_len=2.50,
    shoe_colour="#222326",
    track_style="rubber",
    keyed=0.0,
    wear=1,
    long_friction=1.6,
    car_len=0.62,
    ring_r=0.55,
    slew_at=(0.0, 0.62, 0.0),
    house_hw=0.97,
    house_rear=-0.97,
    house_front=0.78,
    deck_h=0.30,
    cw_h=0.30,
    hood_h=0.48,
    tank_h=0.55,
    cab_z0=-0.75,
    cab_z1=0.55,
    cab_h=1.62,
    cab_hw=0.45,
    stack_r=0.035,
    stack_h=0.22,
    foot=(-0.08, 0.95, 0.95),
    boom1=(1.60, 55.0),
    boom2=(1.40, -10.0),
    stick=(1.55, -55.0),
    bucket=(0.78, -110.0),
    stick_tail=0.35,
    boom_hw=0.11,
    boom_hh=0.15,
    stick_hw=0.08,
    bucket_w=0.60,
    teeth=4,
    boom_bore=0.09,
    boom_barrel=0.75,
    boom_cyl_base_dz=0.18,
    stick_bore=0.085,
    stick_barrel=0.85,
    bucket_bore=0.075,
    bucket_barrel=0.70,
    boom_stops=(-45, 22),
    stick_stops=(-100, 45),
    bucket_stops=(-75, 95),
    base_mass=1700,
    house_mass=2900,
    boom_mass=380,
    stick_mass=200,
    bucket_mass=140,
    blade_mass=220,
    swing_rate=54.0,
    swing_relief=9000,
    boom_rate=22.0,
    boom_relief=70000,
    stick_rate=28.0,
    stick_relief=35000,
    bucket_rate=50.0,
    bucket_relief=25000,
    blade=True,
    blade_at=(0.0, 0.32, 1.05),
    blade_w=1.96,
    blade_h=0.38,
    blade_z=1.62,
    blade_relief=30000,
    power=33000,
    idle_rpm=1100,
    rated_rpm=2400,
    ranges=[0.62, 1.0],
    rimpull=50000,
    top_speed=1.25,
    paint=[0.86, 0.60, 0.04],
)


def machines():
    return [LARGE, MINI]
