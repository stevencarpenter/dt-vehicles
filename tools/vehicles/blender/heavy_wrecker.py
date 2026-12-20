"""Build the heavy off-road wrecker's model in Blender, and export it as the game's GLB.

    Blender --background --factory-startup --python tools/vehicles/blender/heavy_wrecker.py -- <out.glb>

Run inside a live Blender (exec with __file__ set), it builds the model in the collection
dtv_heavy_wrecker and exports nothing. Every point here is in the item frame (+x left, +y up,
+z forward); to_bl() turns it to Blender's (+x, -y forward, +z up), which the glTF exporter's
+Y-up conversion turns back, so the GLB's frame is the item's.
"""

import importlib
import math
import os
import sys

import bmesh
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import wrecker_layout as L  # noqa: E402

importlib.reload(L)

COLL = "dtv_heavy_wrecker"

YELLOW = "#f2b10a"
BLACK = "#1b1c1e"
FRAME = "#202124"
STEEL = "#b9bec4"
RUST = "#4b3d33"
RS = "#5a4232"  # raw, rusted steel: the boom, pedestal and rack
RED = "#b01e1e"
RUBBER = "#1d1d1e"
GLASS = "#55636e"
LAMP = "#f4f1e6"
AMBER = "#f08a00"


def to_bl(v):
    return Vector((v[0], -v[2], v[1]))


def rgba(hexs):
    h = hexs.lstrip("#")
    return (int(h[0:2], 16) / 255, int(h[2:4], 16) / 255, int(h[4:6], 16) / 255, 1.0)


def rot_x(deg):
    return Matrix.Rotation(math.radians(deg), 3, "X")


# --- primitives: (verts, faces) in the item frame


def box(c, h, R=None):
    c = Vector(c)
    vs = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                d = Vector((sx * h[0], sy * h[1], sz * h[2]))
                vs.append(c + (R @ d if R else d))
    faces = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return vs, faces


def frustum(p0, p1, r0, r1=None, n=24):
    """A capped cone or cylinder from p0 to p1."""
    r1 = r0 if r1 is None else r1
    p0, p1 = Vector(p0), Vector(p1)
    ax = (p1 - p0).normalized()
    u = ax.orthogonal().normalized()
    w = ax.cross(u)
    vs = []
    for p, r in ((p0, r0), (p1, r1)):
        for i in range(n):
            a = 2 * math.pi * i / n
            vs.append(p + r * (math.cos(a) * u + math.sin(a) * w))
    faces: list[tuple[int, ...]] = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    faces.append(tuple(range(n)))
    faces.append(tuple(range(2 * n - 1, n - 1, -1)))
    return vs, faces


def lathe(profile, c, axis="x", n=32):
    """A closed solid of revolution: profile [(radius, t)] along the axis from c, both ends capped."""
    c = Vector(c)
    ax = {"x": Vector((1, 0, 0)), "y": Vector((0, 1, 0)), "z": Vector((0, 0, 1))}[axis]
    u = ax.orthogonal().normalized()
    w = ax.cross(u)
    vs = []
    for r, t in profile:
        for i in range(n):
            a = 2 * math.pi * i / n
            vs.append(c + t * ax + r * (math.cos(a) * u + math.sin(a) * w))
    m = len(profile)
    faces: list[tuple[int, ...]] = []
    for k in range(m - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    faces.append(tuple(range(n)))
    faces.append(tuple(range(m * n - 1, (m - 1) * n - 1, -1)))
    return vs, faces


def prism(poly, axis, a0, a1):
    """A polygon extruded along an axis: poly [(u, v)] in the other two axes, from a0 to a1."""

    def pt(u, v, a):
        if axis == "x":
            return Vector((a, v, u))  # poly is (z, y)
        if axis == "z":
            return Vector((u, v, a))  # poly is (x, y)
        return Vector((u, a, v))  # axis y: poly is (x, z)

    n = len(poly)
    vs = [pt(u, v, a0) for u, v in poly] + [pt(u, v, a1) for u, v in poly]
    faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
    faces += [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return vs, faces


def arc_band(cz, cy, r0, r1, a0, a1, x0, x1, n=18):
    """A curved band about the x line through (cz, cy), angles from +z toward +y, x0 to x1."""
    vs = []
    for x in (x0, x1):
        for r in (r0, r1):
            for i in range(n + 1):
                a = math.radians(a0 + (a1 - a0) * i / n)
                vs.append(Vector((x, cy + r * math.sin(a), cz + r * math.cos(a))))
    m = n + 1

    def idx(xi, ri, i):
        return (xi * 2 + ri) * m + i

    faces = []
    for i in range(n):
        faces.append((idx(0, 0, i), idx(0, 0, i + 1), idx(0, 1, i + 1), idx(0, 1, i)))
        faces.append((idx(1, 0, i), idx(1, 1, i), idx(1, 1, i + 1), idx(1, 0, i + 1)))
        faces.append((idx(0, 0, i), idx(1, 0, i), idx(1, 0, i + 1), idx(0, 0, i + 1)))
        faces.append((idx(0, 1, i), idx(0, 1, i + 1), idx(1, 1, i + 1), idx(1, 1, i)))
    for i in (0, n):
        faces.append((idx(0, 0, i), idx(0, 1, i), idx(1, 1, i), idx(1, 0, i)))
    return vs, faces


def loft(sections, n=16):
    """A closed solid through cross-sections along z: [(z, half_width, bottom, top, exponent)], each a
    flat-bottomed superellipse arch, so sheet metal reads rounded at its crown and corners."""
    vs = []
    for z, hw, y0, y1, e in sections:
        for i in range(n + 1):
            a = math.pi * i / n
            c, s = math.cos(a), math.sin(a)
            x = hw * math.copysign(abs(c) ** (2 / e), c)
            vs.append(Vector((x, y0 + (y1 - y0) * abs(s) ** (2 / e), z)))
    m = n + 1
    faces: list[tuple[int, ...]] = []
    for k in range(len(sections) - 1):
        a, b = k * m, (k + 1) * m
        for i in range(n):
            faces.append((a + i, a + i + 1, b + i + 1, b + i))
        faces.append((a + n, a, b, b + n))
    faces.append(tuple(range(m)))
    last = (len(sections) - 1) * m
    faces.append(tuple(range(last + m - 1, last - 1, -1)))
    return vs, faces


def tube(p0, p1, r, n=12):
    return frustum(p0, p1, r, n=n)


def beam(p0, p1, hw, hh, up=(0.0, 1.0, 0.0)):
    """A rectangular bar from p0 to p1, hw across and hh up (half sizes), up as near the given way."""
    p0, p1 = Vector(p0), Vector(p1)
    ax = p1 - p0
    ln = ax.length
    ax.normalize()
    side = Vector(up).cross(ax)
    if side.length < 1e-6:
        side = ax.orthogonal()
    side.normalize()
    upv = ax.cross(side)
    R = Matrix((side, upv, ax)).transposed()
    return box((p0 + p1) / 2, (hw, hh, ln / 2), R)


def ring_faces(m, n):
    faces: list[tuple[int, ...]] = []
    for k in range(m - 1):
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
    faces.append(tuple(range(n)))
    faces.append(tuple(range(m * n - 1, (m - 1) * n - 1, -1)))
    return faces


def helix(p0, p1, R, r, pitch, n=6, seg=14):
    """A coil spring of wire radius r, coil radius R, from p0 to p1."""
    p0, p1 = Vector(p0), Vector(p1)
    ax = p1 - p0
    h = ax.length
    ax.normalize()
    u = ax.orthogonal().normalized()
    w = ax.cross(u)
    turns = max(1.0, h / pitch)
    m = int(turns * seg) + 1
    vs = []
    for k in range(m):
        t = k / (m - 1)
        a = 2 * math.pi * turns * t
        rad = math.cos(a) * u + math.sin(a) * w
        c = p0 + ax * (h * t) + rad * R
        tang = (-math.sin(a) * u + math.cos(a) * w) * (2 * math.pi * R * turns) + ax * h
        b = tang.cross(rad).normalized()
        for i in range(n):
            q = 2 * math.pi * i / n
            vs.append(c + r * (math.cos(q) * rad + math.sin(q) * b))
    return vs, ring_faces(m, n)


def arc(c, u, w, R, r, a0, a1, seg=12, n=8):
    """A bent bar of radius r along the arc of radius R about c, in the plane of u and w, from a0 to a1
    degrees (0 along u, 90 along w): a shackle's bow, a hook."""
    c, u, w = Vector(c), Vector(u).normalized(), Vector(w).normalized()
    nrm = u.cross(w)
    vs = []
    for k in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * k / seg)
        rad = math.cos(a) * u + math.sin(a) * w
        ck = c + R * rad
        for i in range(n):
            q = 2 * math.pi * i / n
            vs.append(ck + r * (math.cos(q) * rad + math.sin(q) * nrm))
    return vs, ring_faces(seg + 1, n)


def cyl_block(c, u0, u1, span0, span1, r0, r1):
    """A block on a wheel turning about the x line through c: x from c.x + u0 to c.x + u1, covering the
    angles span0 (radians, from +z toward +y) at u0 and span1 at u1, radii r0 to r1."""
    vs = []
    for u, span in ((u0, span0), (u1, span1)):
        for a in span:
            for rr in (r0, r1):
                vs.append(Vector((c[0] + u, c[1] + rr * math.sin(a), c[2] + rr * math.cos(a))))
    return vs, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def revolve(profile, c, n=48):
    """A ring about the x line through c: the closed profile [(radius, x offset)] turned round it, with
    no caps, so a tyre or a wheel is hollow through its middle."""
    c = Vector(c)
    m = len(profile)
    vs = []
    for r, u in profile:
        for i in range(n):
            a = 2 * math.pi * i / n
            vs.append(Vector((c.x + u, c.y + r * math.sin(a), c.z + r * math.cos(a))))
    faces: list[tuple[int, ...]] = []
    for k in range(m):
        k2 = (k + 1) % m
        for i in range(n):
            j = (i + 1) % n
            faces.append((k * n + i, k * n + j, k2 * n + j, k2 * n + i))
    return vs, faces


def lug(c, cuts):
    """A tread lug on a wheel turning about the x line through c, swept along the tyre's section: cuts
    [(r0, u0, r1, u1, a0, a1)], each a cut across the lug from its foot (radius r0, x offset u0) to its
    top (r1, u1), between the angles a0 and a1 (radians, from +z toward +y)."""
    vs = []
    for r0, u0, r1, u1, a0, a1 in cuts:
        for r, u, a in ((r0, u0, a0), (r0, u0, a1), (r1, u1, a1), (r1, u1, a0)):
            vs.append(Vector((c[0] + u, c[1] + r * math.sin(a), c[2] + r * math.cos(a))))
    return vs, ring_faces(len(cuts), 4)


def shackle(part, c, fwd, across, color=RED):
    """A D-ring shackle at c: its bow standing out along fwd, its pin along across."""
    fwd, across = Vector(fwd).normalized(), Vector(across).normalized()
    c = Vector(c)
    part.add(arc(c, across, fwd, 0.05, 0.014, -90, 90, 12, 8), color, "steel", smooth=True)
    for s in (-1, 1):
        part.add(
            tube(c + across * (0.05 * s), c + across * (0.05 * s) - fwd * 0.03, 0.014, 8),
            color,
            "steel",
        )
    part.add(
        tube(c - fwd * 0.03 - across * 0.075, c - fwd * 0.03 + across * 0.075, 0.012, 8),
        STEEL,
        "steel",
    )


# --- parts


class Part:
    def __init__(self, name, origin=(0.0, 0.0, 0.0), parent=None):
        self.name = name
        self.origin = Vector(origin)
        self.parent = parent
        self.bm = bmesh.new()
        self.col = self.bm.loops.layers.color.new("Col")
        self.slots = []

    def add(self, geo, color, slot="paint", bevel=0.0, smooth=False, recalc=True):
        verts, faces = geo
        vs = [self.bm.verts.new(to_bl(Vector(v) - self.origin)) for v in verts]
        if slot not in self.slots:
            self.slots.append(slot)
        mi = self.slots.index(slot)
        c = rgba(color)
        new = []
        for f in faces:
            face = self.bm.faces.new([vs[i] for i in f])
            face.material_index = mi
            face.smooth = smooth
            for lp in face.loops:
                lp[self.col] = c
            new.append(face)
        if recalc:
            bmesh.ops.recalc_face_normals(self.bm, faces=new)
        if bevel > 0:
            edges = list({e for f in new for e in f.edges})
            res = bmesh.ops.bevel(
                self.bm,
                geom=edges,
                offset=bevel,
                segments=2,
                affect="EDGES",
                profile=0.5,
                clamp_overlap=True,
            )
            made = res.get("faces", [])
            for f in made:
                f.material_index = mi
                f.smooth = True
                for lp in f.loops:
                    lp[self.col] = c
            live = [f for f in new if f.is_valid] + [f for f in made if f.is_valid]
            bmesh.ops.recalc_face_normals(self.bm, faces=live)
        return self


PARTS = []


def part(name, origin=(0.0, 0.0, 0.0), parent=None):
    p = Part(name, origin, parent)
    PARTS.append(p)
    return p


def material(name):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    return m


def realise(coll):
    objs = {}
    for p in PARTS:
        me = bpy.data.meshes.new(p.name)
        p.bm.to_mesh(me)
        p.bm.free()
        for s in p.slots:
            me.materials.append(material(s))
        if me.color_attributes.get("Col"):
            me.color_attributes.active_color = me.color_attributes["Col"]
        ob = bpy.data.objects.new(p.name, me)
        coll.objects.link(ob)
        objs[p.name] = ob
        if p.parent:
            ob.parent = objs[p.parent.name]
            ob.location = to_bl(p.origin - p.parent.origin)
        else:
            ob.location = to_bl(p.origin)
    return objs


# --- the machine


def chassis(body):
    # Boxed frame rails with flanges and lightening holes, round crossmembers between them.
    ym = (L.RAIL_Y0 + L.RAIL_Y1) / 2
    hh = (L.RAIL_Y1 - L.RAIL_Y0) / 2
    zc, hz = (L.FRAME_Z0 + L.FRAME_Z1) / 2, (L.FRAME_Z1 - L.FRAME_Z0) / 2
    for s in (-1, 1):
        x = s * L.RAIL_X
        body.add(box((x, ym, zc), (0.045, hh - 0.012, hz)), FRAME, "dark")
        for y in (L.RAIL_Y0 + 0.008, L.RAIL_Y1 - 0.008):
            body.add(box((x, y, zc), (0.06, 0.008, hz)), FRAME, "dark")
        z = L.FRAME_Z0 + 0.30
        while z < L.FRAME_Z1 - 0.15:
            if abs(abs(z) - abs(L.FRONT_Z)) > 0.30:
                body.add(
                    frustum(
                        (s * (L.RAIL_X + 0.045), ym, z), (s * (L.RAIL_X + 0.048), ym, z), 0.05, n=14
                    ),
                    "#0c0c0d",
                    "dark",
                )
            z += 0.34
        # The link brackets under the rail.
        for nm, a, _b, _k in L.links():
            if nm.startswith("lower") and a[0] * s > 0:
                body.add(box((a[0], a[1] + 0.05, a[2]), (0.035, 0.06, 0.06)), RUST, "steel")
    for z in (2.10, 1.19, 0.55, -0.55, -1.19, -2.20):
        body.add(tube((-L.RAIL_X, ym, z), (L.RAIL_X, ym, z), 0.05, 14), FRAME, "dark", smooth=True)
    for nm, a, _b, _k in L.links():
        if nm.startswith("upper"):
            body.add(box((a[0], a[1] + 0.03, a[2]), (0.035, 0.05, 0.05)), RUST, "steel")
        if nm.startswith("track"):
            body.add(box((a[0], a[1] + 0.06, a[2]), (0.04, 0.08, 0.05)), RUST, "steel")
    # Transmission and transfer case under the cab.
    body.add(
        frustum((0.0, 1.02, 0.52), (0.0, 0.98, 0.30), 0.22, 0.17, 20),
        "#4a4c50",
        "steel",
        smooth=True,
    )
    body.add(box((0.0, 0.96, 0.02), (0.15, 0.13, 0.28)), "#4a4c50", "steel", bevel=0.03)
    body.add(box((-0.06, 0.78, -0.42), (0.18, 0.15, 0.13)), "#4a4c50", "steel", bevel=0.03)
    # Front bumper: a plate box narrow enough to stand inside the tyres' sweep, the winch in a cradle on it.
    bz, by = 2.26, 1.08
    prof = [
        (bz - 0.11, by - 0.16),
        (bz + 0.08, by - 0.16),
        (bz + 0.12, by - 0.06),
        (bz + 0.12, by + 0.16),
        (bz - 0.11, by + 0.16),
    ]
    body.add(prism(prof, "x", -L.BUMPER_HW, L.BUMPER_HW), RUST, "steel", bevel=0.01)
    for s in (-1, 1):
        for k in range(3):  # lightening holes in its face
            hx = s * (0.10 + k * 0.10)
            body.add(
                frustum((hx, by - 0.02, bz + 0.121), (hx, by - 0.02, bz + 0.124), 0.035, n=12),
                "#101010",
                "dark",
            )
        # The shackle tabs and their D-rings.
        body.add(box((s * 0.28, by + 0.20, bz + 0.06), (0.015, 0.05, 0.06)), RUST, "steel")
    # The skid under the bumper: a plate sloping back and down from its front edge.
    body.add(
        beam((0.0, by - 0.165, bz + 0.08), (0.0, by - 0.24, bz - 0.14), L.BUMPER_HW - 0.02, 0.008),
        RS,
        "steel",
    )
    wy, wz = by + 0.27, bz - 0.02
    body.add(
        lathe([(0.09, -0.21), (0.09, 0.21)], (0.0, wy, wz), "x", 24), "#2a2a2a", "dark", smooth=True
    )
    body.add(
        lathe([(0.105, -0.20), (0.105, 0.20)], (0.0, wy, wz), "x", 24),
        "#e3c400",
        "rubber",
        smooth=True,
    )
    for x in (-0.215, 0.215):  # the drum's end plates
        body.add(
            lathe([(0.13, -0.01), (0.13, 0.01)], (x, wy, wz), "x", 24), BLACK, "dark", smooth=True
        )
    body.add(
        lathe([(0.11, 0.225), (0.11, 0.37), (0.08, 0.41)], (0.0, wy, wz), "x", 24),
        BLACK,
        "dark",
        smooth=True,
    )
    body.add(box((-0.29, wy, wz), (0.065, 0.11, 0.11)), BLACK, "dark", bevel=0.02)  # the gearbox
    for a in (40, 140):  # the tie bars between the ends
        ty, tz = wy + 0.125 * math.sin(math.radians(a)), wz + 0.125 * math.cos(math.radians(a))
        body.add(tube((-0.23, ty, tz), (0.23, ty, tz), 0.012, 8), "#3a3b3e", "steel")
    body.add(
        box((0.0, wy + 0.15, wz - 0.02), (0.10, 0.04, 0.07)), BLACK, "dark", bevel=0.01
    )  # control box
    body.add(
        box((0.0, by + 0.20, bz + 0.13), (0.15, 0.06, 0.012)), "#c8ccd0", "steel", bevel=0.006
    )  # hawse
    body.add(box((0.0, by + 0.20, bz + 0.143), (0.08, 0.018, 0.004)), "#101010", "dark")
    # The rear coil-overs' towers: two plates off each rail, a cap over them.
    cz = L.REAR_Z - 0.04
    for s in (-1, 1):
        xi, xo = L.RAIL_X + 0.05, L.COIL_X + 0.06
        for dz in (-0.11, 0.11):
            plate = [(s * xi, L.RAIL_Y1), (s * xi, 1.57), (s * xo, 1.57), (s * xo, 1.42)]
            body.add(prism(plate, "z", cz + dz - 0.006, cz + dz + 0.006), RUST, "steel")
        body.add(
            box((s * (xi + xo) / 2, 1.575, cz), ((xo - xi) / 2 + 0.01, 0.012, 0.122)), RUST, "steel"
        )
    # Rear bumper, the truck's last part: a plate box with its lamps, D-rings and the hitch's receiver.
    rz = -2.84
    body.add(box((0.0, 0.95, rz), (0.78, 0.13, 0.07)), RUST, "steel", bevel=0.01)
    for s in (-1, 1):
        body.add(box((s * 0.62, 1.00, rz - 0.072), (0.12, 0.06, 0.004)), BLACK, "dark")
        body.add(box((s * 0.66, 1.00, rz - 0.078), (0.055, 0.04, 0.004)), "#c01818", "lamp")
        body.add(box((s * 0.545, 1.00, rz - 0.078), (0.035, 0.04, 0.004)), "#d06000", "lamp")
        body.add(box((s * 0.34, 0.90, rz - 0.09), (0.015, 0.05, 0.03)), RUST, "steel")
    body.add(box((0.0, L.HITCH[1], L.HITCH[2] - 0.05), (0.065, 0.065, 0.07)), BLACK, "dark")
    body.add(box((0.0, L.HITCH[1], L.HITCH[2] - 0.121), (0.045, 0.045, 0.002)), "#050505", "dark")


def skids(body):
    """The belly skid: a plate under the engine's pan, the transmission and the transfer case, below the
    two driveshafts, turned up at each end and hung from the rails on three straps a side."""
    y0 = 0.60
    z0, z1 = -0.60, 1.40
    hw = L.RAIL_X - 0.02
    body.add(box((0.0, y0 + 0.006, (z0 + z1) / 2), (hw, 0.006, (z1 - z0) / 2)), RS, "steel")
    body.add(beam((0.0, y0 + 0.006, z1), (0.0, y0 + 0.045, z1 + 0.07), hw, 0.006), RS, "steel")
    body.add(beam((0.0, y0 + 0.006, z0), (0.0, y0 + 0.06, z0 - 0.07), hw, 0.006), RS, "steel")
    for s in (-1, 1):
        for z in (-0.45, 0.10, 0.65):
            strap = [
                (s * (hw - 0.01), y0),
                (s * (hw + 0.01), y0),
                (s * (L.RAIL_X + 0.03), L.RAIL_Y0),
                (s * (L.RAIL_X + 0.01), L.RAIL_Y0),
            ]
            body.add(prism(strap, "z", z - 0.05, z + 0.05), RS, "steel")
            body.add(
                frustum((s * 0.21, y0, z), (s * 0.21, y0 - 0.008, z), 0.014, n=6), STEEL, "steel"
            )
        for k in range(7):  # drain holes
            z = z0 + 0.20 + k * 0.27
            body.add(
                frustum((s * 0.11, y0, z), (s * 0.11, y0 - 0.003, z), 0.035, n=12),
                "#0c0c0c",
                "dark",
            )


def front(body):
    """What shows under the cab and hood: the engine and its exhaust, and the front coil-overs' lamps."""
    y0 = L.HOOD_Y0
    body.add(box((0.0, 1.06, 1.05), (0.22, 0.24, 0.55)), "#3a3532", "dark", bevel=0.03)  # the block
    body.add(
        box((0.0, 0.80, 1.05), (0.18, 0.06, 0.45)), "#2a2725", "dark", bevel=0.02
    )  # the oil pan
    for s in (-1, 1):
        body.add(
            box((s * 0.26, 1.34, 1.05), (0.10, 0.06, 0.45)), "#8a8f94", "steel", bevel=0.02
        )  # valve covers
        for k in range(4):  # the headers, out of the block's side and down
            z = 0.75 + k * 0.20
            body.add(
                tube((s * 0.22, 1.12, z), (s * 0.40, 0.95, z - 0.04), 0.025, 8), "#7a6a5a", "steel"
            )
        body.add(tube((s * 0.40, 0.95, 1.40), (s * 0.40, 0.95, 0.62), 0.04, 10), "#7a6a5a", "steel")
        hz = L.HOOD_Z1 - 0.02
        x, ly = s * L.HEADLAMP_X, L.HEADLAMP_Y
        body.add(
            box((s * L.COIL_X, y0 - 0.02, L.FRONT_Z + 0.04), (0.08, 0.03, 0.08)), RUST, "steel"
        )
        body.add(  # the lamp's stalk off the hood's side
            tube((s * (L.HEADLAMP_X - 0.16), ly - 0.04, hz - 0.06), (x, ly, hz - 0.06), 0.02, 8),
            BLACK,
            "dark",
        )
        body.add(
            lathe([(0.0, -0.12), (0.115, -0.10), (0.125, 0.02)], (x, ly, hz), "z", 24),
            BLACK,
            "dark",
            smooth=True,
        )
        body.add(
            lathe([(0.105, 0.02), (0.0, 0.045)], (x, ly, hz), "z", 24),
            LAMP,
            "lamp",
            smooth=True,
        )
        # The rock slider under the door: a tube on two legs off the rail.
        sx = s * 0.74
        body.add(
            tube((sx, 0.80, L.CAB_Z1 + 0.15), (sx, 0.80, L.CAB_Z0 - 0.10), 0.04, 12),
            RUST,
            "steel",
            smooth=True,
        )
        for z in (L.CAB_Z1 - 0.05, L.CAB_Z0 + 0.10):
            body.add(tube((s * L.RAIL_X, 0.90, z), (sx, 0.80, z), 0.03, 10), RUST, "steel")
    body.add(
        box((0.0, 1.46, 1.05), (0.12, 0.06, 0.40)), "#5a5e62", "steel", bevel=0.02
    )  # the intake
    body.add(
        lathe([(0.07, -0.06), (0.07, 0.06)], (0.24, 1.30, 1.62), "z", 16),
        "#9aa0a6",
        "steel",
        smooth=True,
    )
    body.add(box((0.0, 1.20, 1.93), (0.40, 0.30, 0.04)), "#151617", "dark")  # the radiator
    body.add(
        lathe([(0.26, -0.01), (0.26, 0.01)], (0.0, 1.12, 1.80), "z", 24), "#26272a", "dark"
    )  # the fan
    # The exhaust: a pipe from the right header back under the cab to its muffler and tail pipe.
    ex = -0.40
    body.add(tube((ex, 0.95, 0.62), (-0.56, 0.76, 0.30), 0.04, 10), "#7a6a5a", "steel")
    body.add(tube((-0.56, 0.76, 0.30), (-0.56, 0.76, 0.05), 0.04, 10), "#7a6a5a", "steel")
    body.add(
        lathe(
            [(0.09, 0.0), (0.10, 0.04), (0.10, 0.46), (0.09, 0.50)], (-0.56, 0.76, -0.45), "z", 18
        ),
        "#6a6d70",
        "steel",
        smooth=True,
    )
    body.add(tube((-0.56, 0.76, -0.45), (-0.56, 0.78, -0.72), 0.04, 10), "#7a6a5a", "steel")
    body.add(tube((-0.56, 0.78, -0.72), (-0.64, 0.80, -0.75), 0.045, 10), "#5a5d60", "steel")


# The cab and hood come from a third-party model of a 1952 International R190 (see CAB_SOURCE): its
# fenders, chassis, wheels, bumper, dump body and badges are cut away, and what is left is scaled
# onto this chassis. Faces are kept or dropped by where they sit in the source model's own frame
# (metres, +Y forward, +Z up).
CAB_SOURCE = os.path.join(HERE, "..", "..", "..", "vendor", "ih_r190", "r190_snowplow.glb")
CAB_ROOT = "Component#58"  # the node holding the truck itself, apart from the plow and dump body
CAB_SCALE = 0.95  # so cab back to hood front measures what the photos do
CAB_SHIFT = (
    0.0,
    L.CAB_ROOF - 0.95 * 2.49,
    L.HOOD_Z1 - 0.95 * 2.52,
)  # roof and hood front onto the layout's
CAB_LOOK = {  # source material: (colour, slot), None to drop it
    "[0046_Gold]": (YELLOW, "paint:cab"),
    "[Color_C01]": (YELLOW, "paint:cab"),
    "[0024_OrangeRed]": (AMBER, "lamp"),
    "[0131_Silver]": (STEEL, "steel"),
    "[0130_Gainsboro]": (STEEL, "steel"),
    "[Translucent_Glass_Gray]": (GLASS, "glass"),
    "[0022_Maroon]": (RUST, "steel"),
    "[0078_DarkSlateGray]": (RUST, "steel"),
    "[Color_B16]": (RUST, "steel"),
    "[0021_DarkRed]": ("#a01010", "lamp"),
    "[0136_Charcoal]": ("#2b2c2e", "dark"),
    "[0137_Black]": (BLACK, "dark"),
    "[0135_DarkGray]": ("#3a3b3e", "trim"),
    "[0133_Gray]": ("#55575a", "trim"),
    "[0132_LightGray]": ("#8a8d90", "trim"),
}


def cab_keeps(c):
    """Whether a source face, by its centre, belongs to the cab and hood the wrecker keeps."""
    x, y, z = c
    if y < -0.25 or y > 2.62 or z < 0.88:
        return False  # the dump body behind, the plow mount ahead, the chassis below
    # Not the front fenders, with the headlamps in them.
    return not (abs(x) > 0.62 and y > 0.95 and z < 1.45)


# Badges to cut away: (source material, box low corner, box high corner), in the source frame.
CAB_CUT = [
    ("[0131_Silver]", (-0.08, 2.47, 1.54), (0.08, 2.55, 1.73)),  # the IH badge on the nose
]


def cab_cut(name, c):
    return any(name == m and all(lo[i] <= c[i] <= hi[i] for i in range(3)) for m, lo, hi in CAB_CUT)


def ih_cab(body):
    if not os.path.isfile(CAB_SOURCE):
        raise RuntimeError(f"{CAB_SOURCE} is missing: run 'just fetch-cab'")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=CAB_SOURCE)
    new = [o for o in bpy.data.objects if o not in before]
    roots = [o for o in new if o.name.split(".")[0] == CAB_ROOT]
    if not roots:
        raise RuntimeError(f"{os.path.basename(CAB_SOURCE)}: no node {CAB_ROOT}")
    root = roots[0]
    groups: dict[str, tuple[list, list]] = {}
    for o in root.children_recursive:
        if o.type != "MESH":
            continue
        mw = o.matrix_world
        me = o.data
        for p in me.polygons:
            m = me.materials[p.material_index] if p.material_index < len(me.materials) else None
            name = m.name.split(".")[0] if m else ""
            look = CAB_LOOK.get(name)
            c = mw @ p.center
            if look is None or not cab_keeps(c) or cab_cut(name, c):
                continue
            ws = [mw @ me.vertices[i].co for i in p.vertices]
            if any(w.y < -0.30 or w.y > 2.66 or w.z < 0.84 for w in ws):
                continue  # a long face reaching out of the cab, such as a frame rail's
            pts = [
                Vector((-w.x * CAB_SCALE, w.z * CAB_SCALE, w.y * CAB_SCALE)) + Vector(CAB_SHIFT)
                for w in ws
            ]
            mid = sum(pts, Vector()) / len(pts)
            wide = max(abs(q.x) for q in pts)
            if wide > 0.40 and mid.y < L.HOOD_Y0 - 0.01 and mid.z > L.CAB_Z1:
                continue  # what hangs under the hood's side where a front tyre turns
            vs, fs = groups.setdefault(name, ([], []))
            base = len(vs)
            vs.extend(pts)
            fs.append(tuple(range(base, base + len(p.vertices))))
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    lo, hi = [9.0] * 3, [-9.0] * 3
    for name, (vs, fs) in groups.items():
        color, slot = CAB_LOOK[name]
        body.add((vs, fs), color, slot, recalc=False)
        for v in vs:
            for i in range(3):
                lo[i], hi[i] = min(lo[i], v[i]), max(hi[i], v[i])
    return [round(v, 3) for v in lo + hi]


def deck(body):
    mid, half = (L.DECK_Z0 + L.DECK_Z1) / 2, (L.DECK_Z1 - L.DECK_Z0) / 2
    # The deck plate over the rails, rub rails along its edges.
    body.add(box((0.0, L.DECK_Y - 0.025, mid), (L.DECK_HW, 0.025, half)), "#2c2d2f", "dark")
    for s in (-1, 1):
        body.add(
            box((s * (L.DECK_HW + 0.015), L.DECK_Y - 0.05, mid), (0.02, 0.05, half)), RUST, "steel"
        )
    # The toolboxes behind the cab, each on two braces out from the rail; a red case on the left one.
    for s in (-1, 1):
        x, y, z = s * 0.66, L.DECK_Y + 0.32, L.TOOLBOX_Z
        hz = L.TOOLBOX_HZ
        body.add(box((x, y, z), (0.28, 0.32, hz)), BLACK, "trim", bevel=0.012)
        body.add(
            box((x, y + 0.20, z), (0.285, 0.005, hz + 0.005)), "#0a0a0a", "dark"
        )  # the lid's seam
        body.add(
            box((x + s * 0.283, y - 0.14, z), (0.004, 0.16, hz - 0.03)), "#5b5e62", "steel"
        )  # tread plate
        for dz in (-0.14, 0.14):
            body.add(box((x + s * 0.284, y + 0.12, z + dz), (0.004, 0.035, 0.05)), STEEL, "steel")
            body.add(
                beam(
                    (s * (L.RAIL_X + 0.06), L.RAIL_Y0 + 0.02, z + dz),
                    (s * 0.92, L.DECK_Y - 0.01, z + dz),
                    0.02,
                    0.02,
                ),
                RUST,
                "steel",
            )
        body.add(box((x, y + 0.326, z), (0.20, 0.006, 0.012)), "#0a0a0a", "dark")  # the lid's hinge
    body.add(
        box((0.66, L.DECK_Y + 0.73, L.TOOLBOX_Z), (0.22, 0.09, 0.18)),
        RED,
        "paint:cases",
        bevel=0.015,
    )
    # The boom's pedestal: a perforated plate each side of each rail, from the deck up to the pivot.
    _, py, pz = L.BOOM_PIVOT
    rx = L.BOOM_RAIL_X
    ped = [
        (pz + 0.40, L.DECK_Y),
        (pz - 0.44, L.DECK_Y),
        (pz - 0.14, py + 0.11),
        (pz + 0.14, py + 0.11),
    ]
    for s in (-1, 1):
        for xa, xb in ((rx + 0.05, rx + 0.07), (rx - 0.07, rx - 0.05)):
            body.add(prism(ped, "x", min(s * xa, s * xb), max(s * xa, s * xb)), RS, "steel")
        for hy in (L.DECK_Y + 0.08, L.DECK_Y + 0.19):
            for k in range(-3, 4):
                hz = pz + k * 0.10
                if hy > L.DECK_Y + 0.15 and abs(k) > 2:
                    continue
                body.add(
                    frustum((s * (rx + 0.07), hy, hz), (s * (rx + 0.073), hy, hz), 0.03, n=10),
                    "#0c0c0c",
                    "dark",
                )
        body.add(
            box((s * L.RAM_X, L.RAM_BASE_Y - 0.03, L.RAM_BASE_Z), (0.07, 0.06, 0.08)), RS, "steel"
        )
        for xa in (L.RAM_X - 0.075, L.RAM_X + 0.06):  # the rams' base lugs
            body.add(
                box((s * (xa + 0.0075), L.RAM_BASE_Y, L.RAM_BASE_Z), (0.0075, 0.07, 0.07)),
                RS,
                "steel",
            )
    # The headache rack: two posts behind the cab, a belt rail, a top bar with its lamps and beacons,
    # flat bars across the back window, and two braces from its top back down to the boom's pedestal.
    for s in (-1, 1):
        body.add(
            box(
                (s * L.RACK_X, (L.RAIL_Y1 + L.RACK_TOP) / 2, L.RACK_Z),
                (0.05, (L.RACK_TOP - L.RAIL_Y1) / 2, 0.05),
            ),
            RS,
            "steel",
            bevel=0.006,
        )
        body.add(
            prism(
                [
                    (L.RACK_Z + 0.05, L.DECK_Y),
                    (L.RACK_Z - 0.30, L.DECK_Y),
                    (L.RACK_Z - 0.05, L.DECK_Y + 0.35),
                    (L.RACK_Z + 0.05, L.DECK_Y + 0.35),
                ],
                "x",
                min(s * 0.74, s * 0.76),
                max(s * 0.74, s * 0.76),
            ),
            RS,
            "steel",
        )
        body.add(
            box((s * 0.62, L.RACK_TOP + 0.08, L.RACK_Z + 0.02), (0.07, 0.05, 0.04)),
            BLACK,
            "dark",
            bevel=0.008,
        )
        for dz in (0.042, -0.042):
            body.add(
                box((s * 0.62, L.RACK_TOP + 0.08, L.RACK_Z + 0.02 + dz), (0.055, 0.038, 0.004)),
                LAMP,
                "lamp",
            )
        body.add(
            lathe(
                [(0.045, 0.0), (0.045, 0.08), (0.03, 0.11)],
                (s * 0.76, L.RACK_TOP + 0.05, L.RACK_Z),
                "y",
                16,
            ),
            AMBER,
            "beacon",
            smooth=True,
        )
        body.add(
            tube(
                (s * 0.66, L.RACK_TOP - 0.03, L.RACK_Z - 0.05),
                (s * (rx + 0.08), py + 0.06, pz + 0.12),
                0.032,
                12,
            ),
            "#8a8f94",
            "steel",
            smooth=True,
        )
    body.add(
        box((0.0, L.RACK_TOP, L.RACK_Z), (L.RACK_X + 0.05, 0.05, 0.06)), RS, "steel", bevel=0.006
    )
    body.add(box((0.0, L.CAB_BELT, L.RACK_Z), (L.RACK_X, 0.035, 0.035)), RS, "steel")
    body.add(  # the sill the posts stand on, across the rails
        box((0.0, L.RAIL_Y1 + 0.03, L.RACK_Z), (L.RACK_X + 0.05, 0.03, 0.05)),
        RS,
        "steel",
        bevel=0.006,
    )
    for x in (-0.40, -0.13, 0.13, 0.40):
        body.add(
            box(
                (x, (L.CAB_BELT + L.RACK_TOP) / 2, L.RACK_Z),
                (0.012, (L.RACK_TOP - L.CAB_BELT) / 2, 0.02),
            ),
            RS,
            "steel",
        )
    # The recovery winch across the rack's top, its lines running back to the boom's head: a tan
    # drum cover between two flanges, the hydraulic motor on its left end, two saddles under it.
    dx, dy, dz = L.DRUM
    body.add(
        lathe(
            [(0.115, -0.36), (0.125, -0.33), (0.125, 0.33), (0.115, 0.36)], (dx, dy, dz), "x", 28
        ),
        "#c9b27a",
        "steel",
        smooth=True,
    )
    for t in (-0.38, 0.38):
        body.add(
            lathe([(0.155, -0.015), (0.155, 0.015)], (t, dy, dz), "x", 28), RS, "steel", smooth=True
        )
        body.add(
            box((t, (dy + L.RACK_TOP) / 2, dz), (0.03, (dy - L.RACK_TOP) / 2, 0.10)), RS, "steel"
        )
    body.add(
        lathe([(0.10, 0.40), (0.10, 0.50), (0.07, 0.58)], (dx, dy, dz), "x", 20),
        BLACK,
        "dark",
        smooth=True,
    )
    body.add(
        lathe([(0.09, -0.40), (0.09, -0.47)], (dx, dy, dz), "x", 20), BLACK, "dark", smooth=True
    )
    body.add(
        lathe(
            [(0.06, 0.0), (0.06, 0.10), (0.04, 0.13)],
            (0.0, L.RACK_TOP + 0.05, L.RACK_Z + 0.12),
            "y",
            16,
        ),
        AMBER,
        "beacon",
        smooth=True,
    )


def boom_geo(boom):
    """The boom as on the truck, built straight along item -z from its pivot and turned up by REST_DEG:
    two box rails with a perforated web, perforated gussets at the pivot, the head's ear plates and
    sheave shafts, and the rams' lugs under the rails."""
    R = rot_x(L.REST_DEG)  # turns -z up toward +y
    P = Vector(L.BOOM_PIVOT)

    def at(v):
        return P + R @ Vector(v)

    def moved(geo):
        return [at(v) for v in geo[0]], geo[1]

    def hole(c, normal, r):
        c, normal = Vector(c), Vector(normal)
        return moved(frustum(c, c + normal * 0.003, r, n=12))

    bl = L.BOOM_L
    rx = L.BOOM_RAIL_X
    d = L.RAM_END_D
    for s in (-1, 1):
        x = s * rx
        boom.add(
            moved(box((x, 0.0, -bl / 2 + 0.02), (0.045, 0.08, bl / 2 + 0.12))),
            RS,
            "steel",
            bevel=0.006,
        )
        boom.add(
            lathe([(0.085, -0.055), (0.085, 0.055)], tuple(at((x, 0.0, 0.0))), "x", 20),
            RS,
            "steel",
            smooth=True,
        )
        xo = (rx + 0.045, rx + 0.062)
        # The perforated gusset over the pivot end of the rail.
        gus = [(0.10, -0.08), (0.10, 0.20), (-0.22, 0.20), (-0.65, 0.07), (-0.65, -0.08)]
        boom.add(
            moved(prism(gus, "x", min(s * xo[0], s * xo[1]), max(s * xo[0], s * xo[1]))),
            RS,
            "steel",
        )
        for hy, z0, z1 in ((-0.03, 0.02, -0.60), (0.07, 0.02, -0.45), (0.15, 0.02, -0.18)):
            z = z0
            while z >= z1:
                boom.add(hole((s * (rx + 0.062), hy, z), (s, 0, 0), 0.026), "#0c0c0c", "dark")
                z -= 0.105
        # The rams' lugs under the rail.
        lug = [(-d + 0.11, -0.08), (-d - 0.11, -0.08), (-d - 0.04, -0.19), (-d + 0.04, -0.19)]
        for xa, xb in ((rx - 0.06, rx - 0.045), (rx + 0.045, rx + 0.06)):
            boom.add(moved(prism(lug, "x", min(s * xa, s * xb), max(s * xa, s * xb))), RS, "steel")
        # The head's ear plates, outside and inside the rail, with their lightening holes.
        ear = [
            (-bl + 0.38, -0.08),
            (-bl + 0.38, 0.08),
            (-bl + 0.08, 0.38),
            (-bl - 0.08, 0.41),
            (-bl - 0.18, 0.25),
            (-bl - 0.16, -0.04),
            (-bl - 0.05, -0.21),
            (-bl + 0.18, -0.15),
        ]
        for xa, xb in (xo, (rx - 0.062, rx - 0.045)):
            boom.add(
                moved(prism(ear, "x", min(s * xa, s * xb), max(s * xa, s * xb))),
                RS,
                "steel",
                bevel=0.004,
            )
        for hy, hz, r in (
            (0.03, -bl + 0.22, 0.055),
            (0.20, -bl - 0.01, 0.06),
            (-0.08, -bl + 0.03, 0.04),
        ):
            boom.add(hole((s * (rx + 0.062), hy, hz), (s, 0, 0), r), "#0c0c0c", "dark")
            boom.add(hole((s * (rx - 0.062), hy, hz), (-s, 0, 0), r), "#0c0c0c", "dark")
    # The perforated web across the rails' tops, a cross tube at the pivot end and a plate under the head.
    boom.add(moved(box((0.0, 0.072, -0.725), (rx - 0.045, 0.008, 0.475))), RS, "steel")
    k = 0
    while 0.35 + k * 0.125 <= 1.15:
        for hx in (-0.09, 0.0, 0.09):
            boom.add(hole((hx, 0.080, -(0.35 + k * 0.125)), (0, 1, 0), 0.026), "#0c0c0c", "dark")
        k += 1
    boom.add(moved(tube((-rx, -0.03, 0.06), (rx, -0.03, 0.06), 0.04, 14)), RS, "steel", smooth=True)
    boom.add(moved(box((0.0, -0.088, -bl + 0.22), (rx - 0.045, 0.008, 0.18))), RS, "steel")
    boom.add(lathe([(0.04, -0.33), (0.04, 0.33)], tuple(P), "x", 12), STEEL, "steel", smooth=True)
    # The head's sheave shafts: two sheaves on the upper, the winch lines' turn, two on the lower.
    for hy, hz, r, rs in ((0.32, -bl - 0.06, 0.035, 0.11), (-0.13, -bl - 0.05, 0.03, 0.08)):
        c = at((0.0, hy, hz))
        boom.add(
            lathe([(r, -(rx + 0.09)), (r, rx + 0.09)], tuple(c), "x", 12),
            STEEL,
            "steel",
            smooth=True,
        )
        for t in (-0.07, 0.07):
            boom.add(
                lathe(
                    [
                        (rs, t - 0.022),
                        (rs - 0.02, t - 0.006),
                        (rs - 0.02, t + 0.006),
                        (rs, t + 0.022),
                    ],
                    tuple(c),
                    "x",
                    24,
                ),
                "#9aa0a6",
                "steel",
                smooth=True,
            )
        for t in (-(rx + 0.09), rx + 0.09):
            boom.add(
                lathe([(0.05, -0.015), (0.05, 0.015)], tuple(c + Vector((t, 0, 0))), "x", 6),
                "#3a3b3e",
                "steel",
            )


def ext_geo(ext):
    R = rot_x(L.REST_DEG)
    P = Vector(L.BOOM_PIVOT)

    def at(v):
        return P + R @ Vector(v)

    def moved(geo):
        return [at(v) for v in geo[0]], geo[1]

    bl = L.BOOM_L
    tip = -bl + 0.55 - L.EXT_L
    # The inner boom: a box between the rails with a row of pin holes, its yellow head out past the ears.
    ext.add(
        moved(box((0.0, 0.0, -bl + 0.55 - L.EXT_L / 2), (0.085, 0.065, L.EXT_L / 2))),
        "#5a4a3c",
        "steel",
        bevel=0.006,
    )
    for s in (-1, 1):
        for k in range(5):
            z = -bl + 0.45 - k * 0.15
            ext.add(
                moved(frustum((s * 0.085, 0.0, z), (s * 0.088, 0.0, z), 0.022, n=10)),
                "#0c0c0c",
                "dark",
            )
    ext.add(
        moved(box((0.0, 0.0, tip - 0.05), (0.11, 0.09, 0.07))), YELLOW, "paint:hook", bevel=0.01
    )
    for s in (-1, 1):  # the tip's sheave cheeks
        ext.add(
            moved(box((s * 0.07, -0.13, tip - 0.10), (0.012, 0.10, 0.08))), YELLOW, "paint:hook"
        )
    shv = at((0.0, -0.15, tip - 0.12))
    ext.add(
        lathe([(0.065, -0.03), (0.065, 0.03)], tuple(shv), "x", 20), "#9aa0a6", "steel", smooth=True
    )
    # The hook block under the tip, and the hook under it; the line to it is a hose the game draws.
    blk = at((0.0, -0.30, tip - 0.08))
    ext.add(
        box(tuple(blk + Vector((0.0, 0.05, 0.0))), (0.05, 0.07, 0.05)),
        YELLOW,
        "paint:hook",
        bevel=0.01,
    )
    ext.add(
        arc(blk + Vector((0.0, -0.08, 0.0)), (0, -1, 0), (0, 0, 1), 0.055, 0.014, -20, 220, 14, 8),
        STEEL,
        "steel",
        smooth=True,
    )


def links(body, axles):
    """The links, track bars, coil-overs and driveshafts, each a barrel on the frame and a rod on its axle
    that the rig's [[pinned_ram]] rows draw between their pins; each built along +z from its own pin."""
    for name, a, b, kind in L.links():
        axle_part = axles[name.split("_")[1][0]]
        d = (Vector(a) - Vector(b)).length
        bar = part(f"{name}_b", a, body)
        rod = part(f"{name}_r", b, axle_part)
        for p, o, lead in ((bar, Vector(a), True), (rod, Vector(b), False)):
            z = Vector((0.0, 0.0, 1.0))
            if kind == "link":
                r = 0.032 if lead else 0.026
                p.add(tube(o, o + z * (0.58 * d), r, 12), "#3b3631", "steel", smooth=True)
                p.add(
                    lathe([(0.045, -0.035), (0.045, 0.035)], tuple(o), "x", 12),
                    "#9aa0a6",
                    "steel",
                    smooth=True,
                )
            elif kind == "shaft":
                r = 0.042 if lead else 0.034
                p.add(tube(o + z * 0.06, o + z * (0.62 * d), r, 14), "#2b2c2e", "dark", smooth=True)
                p.add(box(tuple(o + z * 0.03), (0.05, 0.05, 0.03)), "#55585c", "steel")
            else:  # a coil-over: the shock's body and the spring's top half above, its shaft and lower half below
                R = 0.085 if name.startswith("coil_f") else 0.095
                p.add(
                    lathe([(0.03, -0.04), (0.03, 0.04)], tuple(o), "x", 12),
                    "#9aa0a6",
                    "steel",
                    smooth=True,
                )
                if lead:
                    p.add(tube(o, o + z * (0.60 * d), 0.05, 16), "#c9cdd1", "steel", smooth=True)
                    p.add(
                        tube(
                            o + Vector((0.075, 0.0, 0.02)),
                            o + Vector((0.075, 0.0, 0.30 * d)),
                            0.032,
                            12,
                        ),
                        "#c9cdd1",
                        "steel",
                        smooth=True,
                    )
                    p.add(
                        lathe([(R + 0.02, 0.0), (R + 0.02, 0.016)], tuple(o + z * 0.05), "z", 20),
                        "#2a5db0",
                        "paint:shocks",
                        smooth=True,
                    )
                    p.add(
                        helix(o + z * 0.06, o + z * (0.56 * d), R, 0.016, 0.055),
                        "#2a5db0",
                        "paint:shocks",
                        smooth=True,
                    )
                else:
                    p.add(tube(o, o + z * (0.80 * d), 0.022, 12), "#e0e3e6", "steel", smooth=True)
                    p.add(
                        lathe([(R + 0.025, 0.0), (R + 0.025, 0.016)], tuple(o + z * 0.05), "z", 20),
                        "#2a5db0",
                        "paint:shocks",
                        smooth=True,
                    )
                    p.add(
                        helix(o + z * 0.06, o + z * (0.52 * d), R + 0.006, 0.016, 0.055),
                        "#2a5db0",
                        "paint:shocks",
                        smooth=True,
                    )


def wheel(name, x, z, side):
    """A 54 in bias-ply mud tyre run soft on a 20 in double-beadlock wheel, as on the truck in 2026: a
    round section with no square shoulder, long and short lugs in turn that wrap down onto the sidewall,
    a bolted ring on each bead, ten wheel nuts and the hub's cover."""
    p = part(name, (x, L.AXLE_Y, z))
    c = (x, L.AXLE_Y, z)
    y = L.AXLE_Y
    R, rr, rg, rw = L.TYRE_R, L.RIM_R, L.RING_R, L.RIM_HW
    hw = L.TYRE_W / 2
    o = float(side)
    # The carcass, crown to bead: a round crown, the widest point half way down, clamped under the ring.
    sec = [
        (R - 0.022, 0.0),
        (R - 0.024, 0.045),
        (R - 0.032, 0.095),
        (R - 0.048, 0.150),
        (R - 0.074, hw - 0.030),
        (R - 0.108, hw + 0.006),
        (R - 0.151, hw + 0.028),
        (0.480, hw + 0.034),
        (0.420, hw + 0.022),
        (0.360, hw - 0.002),
        (rg + 0.012, rw + 0.020),
        (rr + 0.004, rw - 0.012),
    ]
    prof = [(r, -u) for r, u in reversed(sec[1:])] + sec
    p.add(revolve(prof, c, 64), RUBBER, "rubber", smooth=True)

    # Where s metres from the crown along the section lies, and the way out of the rubber there.
    lens = [0.0]
    for i in range(len(sec) - 1):
        lens.append(lens[-1] + math.hypot(sec[i + 1][0] - sec[i][0], sec[i + 1][1] - sec[i][1]))

    def at(s):
        k = max(i for i in range(len(sec) - 1) if lens[i] <= s)
        t = (s - lens[k]) / (lens[k + 1] - lens[k])
        (r0, u0), (r1, u1) = sec[k], sec[k + 1]
        return r0 + (r1 - r0) * t, u0 + (u1 - u0) * t

    def out(s):
        (ra, ua), (rb, ub) = at(max(s - 0.02, 0.0)), at(s + 0.02)
        dr, du = rb - ra, ub - ua
        n = math.hypot(dr, du)
        return du / n, -dr / n  # the tangent turned a quarter, away from the axle

    # The tread: 36 lugs a side, long and short in turn, the long ones meeting at the crown, each
    # canted so its crown end leads and tapering out on the sidewall; a long lug faces a short one.
    TREAD = "#262627"
    n = 36
    P = 2 * math.pi / n
    end = 0.33
    for i in range(n):
        for su in (-1, 1):
            long = (i % 2 == 0) == (su > 0)
            s0 = 0.006 if long else 0.105
            cuts = []
            k = 0
            while True:
                s = min(s0 + k * 0.042, end)
                r, u = at(s)
                nr, nu = out(s)
                h = 0.022 + 0.012 * min(s / 0.20, 1.0) - 0.012 * max(s - 0.20, 0.0) / (end - 0.20)
                a = i * P + 0.22 * P * (1.0 - s / end)
                w = (0.052 + 0.018 * min(s / 0.20, 1.0)) / r
                cuts.append(
                    (
                        r - 0.012 * nr,
                        su * (u - 0.012 * nu),
                        r + h * nr,
                        su * (u + h * nu),
                        a - w / 2,
                        a + w / 2,
                    )
                )
                if s >= end:
                    break
                k += 1
            p.add(lug(c, cuts), TREAD, "rubber")
    # The wheel: the barrel and its dished disc, hollow behind the disc for the axle's hub.
    WH = "#2c2e31"
    body = [
        (rr, -rw),
        (rr, rw),
        (rr - 0.03, rw),
        (rr - 0.05, rw - 0.045),
        (0.13, rw - 0.05),
        (0.13, rw - 0.065),
        (rr - 0.022, rw - 0.065),
        (rr - 0.012, -rw),
    ]
    p.add(revolve([(r, u * o) for r, u in body], c, 40), WH, "trim")
    # A beadlock ring on each bead, the outer one first, each with its ring of bolts and nuts.
    for sgn, r_in in ((o, rr - 0.03), (-o, rr - 0.012)):
        ring = [
            (r_in, rw),
            (rg, rw),
            (rg, rw + 0.018),
            (rg - 0.008, rw + 0.026),
            (r_in + 0.008, rw + 0.026),
            (r_in, rw + 0.018),
        ]
        p.add(revolve([(r, u * sgn) for r, u in ring], c, 48), "#34363a", "trim")
        rb = (r_in + rg) / 2 + 0.004
        for k in range(24):
            a = 2 * math.pi * (k + 0.5) / 24
            bc = Vector((x + sgn * (rw + 0.026), y + rb * math.sin(a), z + rb * math.cos(a)))
            p.add(frustum(bc, bc + Vector((0.012 * sgn, 0, 0)), 0.011, n=6), "#55585c", "trim")
            p.add(frustum(bc, bc + Vector((0.020 * sgn, 0, 0)), 0.005, n=6), "#6a6d71", "steel")
    # Ten wheel nuts on their studs, a 335 mm circle, round the hub and its bolted cover.
    fx = x + o * (rw - 0.05)
    for k in range(10):
        a = 2 * math.pi * k / 10
        bc = Vector((fx, y + 0.1675 * math.sin(a), z + 0.1675 * math.cos(a)))
        p.add(frustum(bc, bc + Vector((0.035 * o, 0, 0)), 0.019, n=6), "#8d9094", "steel")
        p.add(frustum(bc, bc + Vector((0.050 * o, 0, 0)), 0.009, n=6), "#6a6d71", "steel")
    hub = [
        (0.135, rw - 0.05),
        (0.135, rw - 0.025),
        (0.118, rw + 0.01),
        (0.118, rw + 0.035),
        (0.106, rw + 0.046),
    ]
    p.add(lathe([(r, t * o) for r, t in hub], c, "x", 28), "#2b2c2e", "paint:hubs", smooth=True)
    cx = x + o * (rw + 0.046)
    for k in range(6):
        a = 2 * math.pi * k / 6
        bc = Vector((cx, y + 0.075 * math.sin(a), z + 0.075 * math.cos(a)))
        p.add(frustum(bc, bc + Vector((0.008 * o, 0, 0)), 0.011, n=6), "#6a6d71", "steel")
    p.add(frustum((cx, y, z), (cx + 0.010 * o, y, z), 0.03, n=12), "#3a3c40", "trim")
    # The hub's barrel back to the axle, and the valve stem.
    p.add(
        frustum((x + o * (rw - 0.065), y, z), (x - o * 0.02, y, z), 0.115, n=20),
        "#2a2b2d",
        "dark",
        smooth=True,
    )
    # The joint's ball about the point the wheel steers on, so it looks the same at any lock.
    ball = [
        (0.11 * math.sin(math.pi * k / 10), -0.11 * math.cos(math.pi * k / 10)) for k in range(11)
    ]
    p.add(lathe(ball, c, "x", 20), "#2a2b2d", "dark", smooth=True)
    va = 0.31
    vc = Vector((fx, y + 0.205 * math.sin(va), z + 0.205 * math.cos(va)))
    p.add(frustum(vc, vc + Vector((0.04 * o, 0, 0)), 0.006, n=6), STEEL, "steel")
    return p


def axle(name, z):
    """A rigid axle: tubes and truss, the pumpkin, the knuckles and steering, and the brackets its links,
    track bar and coil-overs hang from."""
    p = part(name, (0.0, L.AXLE_Y, z))
    y = L.AXLE_Y
    front = z > 0
    d = -1.0 if front else 1.0  # toward the machine's middle
    half = 0.60  # the tubes end short of where a wheel's inner ring comes round at full lock
    AX = "#2a2b2d"
    p.add(lathe([(0.075, -half), (0.075, half)], (0.0, y, z), "x", 16), AX, "dark", smooth=True)
    stub = L.TRACK / 2 - 0.09  # the stub shafts on into the wheels' hubs
    p.add(
        lathe([(0.032, -stub), (0.032, stub)], (0.0, y, z), "x", 12),
        "#55585c",
        "steel",
        smooth=True,
    )
    p.add(box((0.0, y + 0.095, z), (0.60, 0.018, 0.04)), RUST, "steel")  # the truss
    # The axle's armour, as on the truck: a boxed skid along its outer side with holes in its face, a
    # plate under the housing, and a ramp under the pinion.
    o = -d  # away from the machine's middle
    w = 0.42  # inside where a tyre at full lock comes round
    nose = [
        (z + o * 0.08, y - 0.01),
        (z + o * 0.27, y - 0.01),
        (z + o * 0.27, y - 0.15),
        (z + o * 0.19, y - 0.235),
        (z + o * 0.08, y - 0.235),
    ]
    p.add(prism(nose, "x", -w, w), RS, "steel", bevel=0.006)
    p.add(box((0.0, y - 0.225, z - o * 0.03), (w, 0.010, 0.11)), RS, "steel")
    for s in (-1, 1):
        for k in range(3):
            hx = s * (0.12 + k * 0.12)
            p.add(
                frustum((hx, y - 0.08, z + o * 0.27), (hx, y - 0.08, z + o * 0.274), 0.032, n=12),
                "#0c0c0c",
                "dark",
            )
    ramp = [
        (z - o * 0.14, y - 0.235),
        (z - o * 0.14, y - 0.215),
        (z - o * 0.31, y - 0.085),
        (z - o * 0.31, y - 0.105),
    ]
    p.add(prism(ramp, "x", L.PINION_X - 0.22, L.PINION_X + 0.22), RS, "steel")
    prof = [
        (0.0, -0.20),
        (0.15, -0.19),
        (0.21, -0.07),
        (0.205, 0.05),
        (0.12, 0.15),
        (0.075, 0.22),
        (0.0, 0.27),
    ]
    p.add(
        lathe([(r, t * d) for r, t in prof], (L.PINION_X, y, z), "z", 24), AX, "dark", smooth=True
    )
    for k in range(10):  # the cover's bolts
        a = 2 * math.pi * k / 10
        bc = Vector((L.PINION_X + 0.15 * math.cos(a), y + 0.15 * math.sin(a), z - d * 0.19))
        p.add(frustum(bc, bc - Vector((0, 0, 0.02 * d)), 0.012, n=6), STEEL, "steel")
    p.add(
        box((L.PINION_X, y, z + d * 0.28), (0.05, 0.05, 0.02)), "#55585c", "steel"
    )  # the pinion yoke
    # The steering knuckles, their arms, the tie rod and the steering ram, on both axles as on the truck
    # (the game steers the front one alone), all inboard of where a wheel at full lock turns.
    kx = 0.58
    for s in (-1, 1):
        p.add(
            lathe(
                [(0.0, -0.16), (0.05, -0.15), (0.055, 0.15), (0.0, 0.16)], (s * kx, y, z), "y", 16
            ),
            AX,
            "dark",
            smooth=True,
        )
        p.add(box((s * (kx - 0.04), y + 0.04, z + d * 0.08), (0.022, 0.025, 0.05)), AX, "dark")
    p.add(
        tube(
            (-(kx - 0.04), y + 0.04, z + d * 0.13), (kx - 0.04, y + 0.04, z + d * 0.13), 0.026, 12
        ),
        "#9aa0a6",
        "steel",
        smooth=True,
    )
    p.add(
        tube((-0.42, y + 0.12, z + d * 0.20), (0.18, y + 0.12, z + d * 0.20), 0.04, 14),
        "#c9cdd1",
        "steel",
        smooth=True,
    )
    for nm, _a, b, kind in L.links():
        if not nm.split("_")[1].startswith("f" if front else "r"):
            continue
        if nm.startswith("lower"):
            p.add(box((b[0], b[1] + 0.05, b[2]), (0.04, 0.07, 0.06)), RUST, "steel")
        elif nm.startswith("upper"):
            p.add(
                box((b[0], (b[1] + y) / 2, b[2]), (0.035, (b[1] - y) / 2 + 0.03, 0.05)),
                RUST,
                "steel",
            )
        elif nm.startswith("track"):
            p.add(
                box((b[0], (b[1] + y) / 2, b[2]), (0.04, (b[1] - y) / 2 + 0.04, 0.05)),
                RUST,
                "steel",
            )
        elif kind == "coil":
            p.add(
                box((b[0], (b[1] + y) / 2, b[2]), (0.05, (b[1] - y) / 2 + 0.03, 0.06)),
                RUST,
                "steel",
            )
    return p


def rams(body, boom):
    """The boom's two lift rams under its rails, four parts a side, for the rig's [[cylinder]] rows."""
    end = Vector(L.boom_point(L.RAM_END_D, L.RAM_END_UP))
    for tag, s in (("l", 1), ("r", -1)):
        b = (s * L.RAM_X, L.RAM_BASE_Y, L.RAM_BASE_Z)
        base = part(f"ram_base_{tag}", b, body)
        base.add(lathe([(0.035, -0.07), (0.035, 0.07)], b, "x", 12), STEEL, "steel")
        e = (s * L.RAM_X, end.y, end.z)
        tip = part(f"ram_end_{tag}", e, boom)
        tip.add(lathe([(0.035, -0.07), (0.035, 0.07)], e, "x", 12), STEEL, "steel")
        bar = part(f"ram_barrel_{tag}", b, body)
        o = Vector(b)
        bar.add(lathe([(0.05, -0.05), (0.05, 0.05)], tuple(o), "x", 14), BLACK, "dark", smooth=True)
        bar.add(
            frustum(o + Vector((0, 0, 0.04)), o + Vector((0, 0, L.RAM_BARREL)), 0.065, n=20),
            BLACK,
            "paint:rams",
            smooth=True,
        )
        for t in (0.06, L.RAM_BARREL - 0.05):
            bar.add(
                frustum(o + Vector((0, 0, t)), o + Vector((0, 0, t + 0.05)), 0.075, n=20),
                "#2a2b2d",
                "dark",
                smooth=True,
            )
        sh = part(f"ram_shaft_{tag}", e, body)
        o = Vector(e)
        sh.add(
            frustum(o + Vector((0, 0, 0.04)), o + Vector((0, 0, 1.05)), 0.034, n=16),
            "#d9dde1",
            "steel",
            smooth=True,
        )
        sh.add(lathe([(0.045, -0.045), (0.045, 0.045)], tuple(o), "x", 12), BLACK, "dark")


def chain_points(body, boom):
    """A D-ring shackle on its boss at every point a chain hooks on, as the item's [[recovery]] rows
    name them."""
    parts = {"chassis": body, "boom": boom}
    for where, _side, _name, c, bow, pin in L.chain_points():
        p = parts[where]
        c, bow = Vector(c), Vector(bow)
        p.add(tube(c - bow * 0.09, c - bow * 0.03, 0.028, 10), RUST, "steel")
        shackle(p, c, bow, pin)
    for s in (-1, 1):  # the bar the toolbox's two braces end on, which carries its side's shackle
        body.add(
            beam(
                (s * 0.92, L.DECK_Y - 0.035, L.TOOLBOX_Z - 0.17),
                (s * 0.92, L.DECK_Y - 0.035, L.TOOLBOX_Z + 0.17),
                0.02,
                0.025,
            ),
            RUST,
            "steel",
        )


def build():
    PARTS.clear()
    old = bpy.data.collections.get(COLL)
    if old:
        for ob in list(old.objects):
            me = ob.data
            bpy.data.objects.remove(ob)
            if me and me.users == 0:
                bpy.data.meshes.remove(me)
        bpy.data.collections.remove(old)
    coll = bpy.data.collections.new(COLL)
    bpy.context.scene.collection.children.link(coll)

    body = part("body")
    chassis(body)
    skids(body)
    front(body)
    ih_cab(body)
    deck(body)
    boom = part("boom", L.BOOM_PIVOT, body)
    boom_geo(boom)
    ext = part("boom_ext", L.boom_point(L.BOOM_L), boom)
    ext_geo(ext)
    chain_points(body, boom)
    rams(body, boom)
    hx = L.TRACK / 2
    wheel("wheel_fr", -hx, L.FRONT_Z, -1)
    wheel("wheel_fl", hx, L.FRONT_Z, 1)
    wheel("wheel_rr", -hx, L.REAR_Z, -1)
    wheel("wheel_rl", hx, L.REAR_Z, 1)
    axles = {"f": axle("axle_front", L.FRONT_Z), "r": axle("axle_rear", L.REAR_Z)}
    links(body, axles)
    return realise(coll)


def export(path):
    coll = bpy.data.collections[COLL]
    bpy.ops.object.select_all(action="DESELECT")
    for ob in coll.objects:
        ob.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=path,
        export_format="GLB",
        use_selection=True,
        export_yup=True,
        export_apply=False,
        export_vertex_color="ACTIVE",
        export_all_vertex_colors=False,
        export_materials="EXPORT",
        export_image_format="NONE",
        export_texcoords=False,
        export_tangents=False,
        export_normals=True,
        export_animations=False,
        export_skins=False,
        export_morph=False,
        export_cameras=False,
        export_lights=False,
        export_extras=False,
    )


if __name__ == "__main__" and "--" in sys.argv:
    out = sys.argv[sys.argv.index("--") + 1]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build()
    export(out)
    print("glb:", out)
