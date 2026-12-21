"""The Blender side of the machine build: the scene model, GLB in and out, finishing and shading.

A machine in Blender is a collection: a root empty that turns the item's frame (+x left, +y up,
+z forward) into Blender's (+x, -y forward, +z up), under it one empty per part of the model in
the node tree the game binds (a body's part, a rig row's part), and under each part its pieces,
mesh objects in the part's own frame. Everything the modelling code states is in the item's
frame at rest, as in the generators; Machine.add() moves it into the part's frame.

A piece has one material, named for its slot ("paint", "baked", "paint:hood"), and a base colour
in the corner attribute "Col". finish() applies the pieces' modifiers and their normals, shade()
multiplies ambient occlusion and wear into "Col", and write_glb() writes the GLB the official
packer reads: no textures, the colour in COLOR_0.
"""

import contextlib
import json
import math
import struct
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from mathutils.bvhtree import BVHTree

SLOTS = ("paint", "trim", "rubber", "steel", "dark", "glass", "lamp", "beacon", "baked", "mirror")
ITEM_TO_BL = Matrix.Rotation(math.radians(90.0), 4, "X")  # item (x, y, z) -> Blender (x, -z, y)
SHARP_DEG = 38.0  # edges sharper than this stay hard
TESSELLATE = 0.2  # no edge longer than this, in metres, when a piece is shaded


# ------------------------------------------------------------------------------------ colour
def srgb_to_linear(c):
    c = np.asarray(c, dtype=np.float64)
    return np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)


def linear_to_srgb(c):
    c = np.clip(np.asarray(c, dtype=np.float64), 0.0, 1.0)
    return np.where(c <= 0.0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - 0.055)


def rgb(colour):
    """A colour as linear RGB: "#rrggbb" (sRGB) or three sRGB floats."""
    if isinstance(colour, str):
        h = colour.lstrip("#")
        colour = [int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4)]
    return tuple(float(v) for v in srgb_to_linear(colour[:3]))


def fill(me, linear_rgb):
    """Set a mesh's base colour, the corner attribute "Col", to one linear colour."""
    attr = me.color_attributes.get("Col") or me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
    attr.data.foreach_set("color", np.tile([*linear_rgb, 1.0], len(me.loops)).astype(np.float32))


# ------------------------------------------------------------------------------------ materials
# slot: (the slot's own colour, roughness, metallic) for the review renders. The colours are the
# game's (its look.toml [machine]); paint, trim and rubber are the item's, set by look().
SLOT_LOOK = {
    "paint": ((0.86, 0.60, 0.04), 0.45, 0.0),
    "trim": ((0.33, 0.34, 0.37), 0.55, 0.0),
    "rubber": ((0.10, 0.10, 0.11), 0.92, 0.0),
    "steel": ((0.62, 0.65, 0.68), 0.40, 0.6),
    "dark": ((0.16, 0.17, 0.19), 0.7, 0.0),
    "glass": ((0.20, 0.26, 0.34), 0.08, 0.0),
    "lamp": ((1.0, 0.97, 0.88), 0.2, 0.0),
    "beacon": ((1.0, 0.55, 0.05), 0.2, 0.0),
    "baked": ((1, 1, 1), 0.6, 0.0),
    "mirror": ((0.75, 0.80, 0.85), 0.03, 1.0),
}


def look(paint=None, trim=None, rubber=None, areas=None):
    """Set the review materials' colours to an item's: [model] color, trim, [wheels] color and
    [model.paint]'s areas, each three sRGB floats."""
    for m in bpy.data.materials:
        slot, _, area = m.name.partition(":")
        c = {"paint": (areas or {}).get(area) or paint, "trim": trim, "rubber": rubber}.get(slot)
        tint = m.node_tree.nodes.get("tint") if m.use_nodes else None
        if c and tint:
            tint.inputs[6].default_value = (*srgb_to_linear(c), 1.0)


def material(name):
    """The review material of a slot (or slot:area): the vertex colour, lit."""
    m = bpy.data.materials.get(name)
    if m:
        return m
    slot = name.partition(":")[0]
    assert slot in SLOTS, name
    tint, rough, metal = SLOT_LOOK[slot]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    vcol = nt.nodes.new("ShaderNodeVertexColor")
    vcol.layer_name = "Col"
    mix = nt.nodes.new("ShaderNodeMix")
    mix.name = "tint"
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs[0].default_value = 1.0
    mix.inputs[6].default_value = (*srgb_to_linear(tint), 1.0)
    nt.links.new(vcol.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if slot == "glass":
        bsdf.inputs["Alpha"].default_value = 0.35
        m.surface_render_method = "BLENDED"
    if slot in ("lamp", "beacon"):
        nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.6
    return m


# ------------------------------------------------------------------------------------ geometry
def _basis(axis):
    """Two unit vectors across an axis."""
    a = Vector(axis).normalized()
    u = a.orthogonal().normalized()
    return a, u, a.cross(u)


class Geo:
    """Geometry under construction, in the item's frame: a bmesh with builders that return self."""

    def __init__(self):
        self.bm = bmesh.new()
        self.mods = []  # modifiers the piece gets: (type, {property: value})
        self.smooth = True
        self.sharp_deg = SHARP_DEG

    # ---- raw
    def poly(self, verts, faces):
        vs = [self.bm.verts.new(Vector(v)) for v in verts]
        new = []
        for f in faces:
            if len(set(f)) >= 3:
                with contextlib.suppress(ValueError):  # a face that is there already
                    new.append(self.bm.faces.new([vs[i] for i in f]))
        return new

    def merge(self, other):
        """Take another Geo's geometry."""
        me = bpy.data.meshes.new("tmp")
        other.bm.to_mesh(me)
        self.bm.from_mesh(me)
        bpy.data.meshes.remove(me)
        self.mods += [m for m in other.mods if m not in self.mods]
        return self

    def copy(self):
        g = Geo()
        g.bm.free()
        g.bm = self.bm.copy()
        g.mods = list(self.mods)
        g.smooth, g.sharp_deg = self.smooth, self.sharp_deg
        return g

    # ---- primitives
    def box(self, c, h, R=None):
        """A box about c with half sizes h, turned by the 3x3 R."""
        c = Vector(c)
        vs = []
        for sx in (-1, 1):
            for sy in (-1, 1):
                for sz in (-1, 1):
                    d = Vector((sx * h[0], sy * h[1], sz * h[2]))
                    vs.append(c + (R @ d if R else d))
        new = self.poly(
            vs, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        )
        if (R is not None and R.determinant() < 0) != (
            h[0] * h[1] * h[2] < 0
        ):  # mirrored: wound inward
            bmesh.ops.reverse_faces(self.bm, faces=new)
        return self

    def cyl(self, p0, p1, r0, r1=None, n=24, cap=True):
        """A cylinder or cone from p0 to p1."""
        r1 = r0 if r1 is None else r1
        p0, p1 = Vector(p0), Vector(p1)
        _a, u, w = _basis(p1 - p0)
        vs = []
        for p, r in ((p0, r0), (p1, r1)):
            for i in range(n):
                t = 2 * math.pi * i / n
                vs.append(p + r * (math.cos(t) * u + math.sin(t) * w))
        faces: list[tuple[int, ...]] = [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
        if cap:
            faces += [tuple(range(n - 1, -1, -1)), tuple(range(n, 2 * n))]
        self.poly(vs, faces)
        return self

    def lathe(self, profile, c, axis=(1, 0, 0), n=32, cap: bool | str = True, closed=False):
        """A solid of revolution: profile [(radius, t)] along the axis from c. A face looks out
        from the axis where the profile runs along +axis, and along +axis where it runs toward
        the axis. cap closes both ends, or only the "start" or the "end". With closed the
        profile joins its end to its start (a ring section)."""
        c = Vector(c)
        a, u, w = _basis(axis)
        vs = []
        for r, t in profile:
            for i in range(n):
                ang = 2 * math.pi * i / n
                vs.append(c + t * a + r * (math.cos(ang) * u + math.sin(ang) * w))
        m = len(profile)
        faces = []
        for k in range(m if closed else m - 1):
            k2 = (k + 1) % m
            for i in range(n):
                j = (i + 1) % n
                faces.append((k * n + i, k * n + j, k2 * n + j, k2 * n + i))
        if cap and not closed:
            if profile[0][0] > 1e-6 and cap in (True, "start"):
                faces.append(tuple(range(n - 1, -1, -1)))
            if profile[-1][0] > 1e-6 and cap in (True, "end"):
                faces.append(tuple(range((m - 1) * n, m * n)))
        self.poly(vs, faces)
        return self

    def prism(self, outline, axis, a0, a1):
        """A polygon extruded along an axis ("x", "y" or "z") from a0 to a1. With "x" the outline
        is [(z, y)], with "z" [(x, y)], with "y" [(x, z)]."""

        def pt(u, v, a):
            if axis == "x":
                return (a, v, u)
            if axis == "z":
                return (u, v, a)
            return (u, a, v)

        n = len(outline)
        vs = [pt(u, v, a0) for u, v in outline] + [pt(u, v, a1) for u, v in outline]
        faces = [tuple(range(n)), tuple(range(2 * n - 1, n - 1, -1))]
        faces += [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)]
        new = self.poly(vs, faces)
        bmesh.ops.recalc_face_normals(self.bm, faces=new)
        return self

    def sweep(self, path, r, n=10, fillet=0.0, fillet_n=5, cap=True):
        """A round bar along a polyline, its corners bent to the fillet radius."""
        pts = [Vector(p) for p in path]
        if fillet > 0 and len(pts) > 2:
            out = [pts[0]]
            for i in range(1, len(pts) - 1):
                a, b, c = pts[i - 1], pts[i], pts[i + 1]
                d0, d1 = (a - b), (c - b)
                f = min(fillet, d0.length * 0.45, d1.length * 0.45)
                p0, p1 = b + d0.normalized() * f, b + d1.normalized() * f
                for k in range(fillet_n + 1):
                    t = k / fillet_n
                    out.append((1 - t) ** 2 * p0 + 2 * t * (1 - t) * b + t * t * p1)
            out.append(pts[-1])
            pts = out
        tang = []
        for i in range(len(pts)):
            d = pts[min(i + 1, len(pts) - 1)] - pts[max(i - 1, 0)]
            tang.append(d.normalized())
        u = tang[0].orthogonal().normalized()
        vs = []
        for p, t in zip(pts, tang, strict=True):
            u = (u - u.dot(t) * t).normalized()
            w = t.cross(u)
            for k in range(n):
                ang = 2 * math.pi * k / n
                vs.append(p + r * (math.cos(ang) * u + math.sin(ang) * w))
        m = len(pts)
        faces: list[tuple[int, ...]] = []
        for i in range(m - 1):
            for k in range(n):
                j = (k + 1) % n
                faces.append((i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k))
        if cap:
            faces += [tuple(range(n - 1, -1, -1)), tuple(range((m - 1) * n, m * n))]
        self.poly(vs, faces)
        return self

    def loft(self, sections, cap=True, closed=True):
        """Skin rings of the same point count, each a list of points; closed joins each ring."""
        n = len(sections[0])
        vs = [p for s in sections for p in s]
        faces: list[tuple[int, ...]] = []
        for k in range(len(sections) - 1):
            for i in range(n if closed else n - 1):
                j = (i + 1) % n
                faces.append((k * n + i, k * n + j, (k + 1) * n + j, (k + 1) * n + i))
        if cap:
            faces += [tuple(range(n - 1, -1, -1)), tuple(range(len(vs) - n, len(vs)))]
        new = self.poly(vs, faces)
        bmesh.ops.recalc_face_normals(self.bm, faces=new)
        return self

    # ---- operations on everything built so far
    def weld(self, dist=1e-5):
        bmesh.ops.remove_doubles(self.bm, verts=self.bm.verts, dist=dist)
        return self

    def fix_normals(self):
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        return self

    def flip(self):
        bmesh.ops.reverse_faces(self.bm, faces=self.bm.faces)
        return self

    def transform(self, matrix):
        self.bm.transform(matrix)
        if matrix.determinant() < 0:
            self.flip()
        return self

    def move(self, d):
        return self.transform(Matrix.Translation(Vector(d)))

    def turn(self, axis, deg, about=(0.0, 0.0, 0.0)):
        t = Matrix.Translation(Vector(about))
        return self.transform(
            t @ Matrix.Rotation(math.radians(deg), 4, Vector(axis)) @ t.inverted()
        )

    def mirror_x(self, keep=True):
        """Add the mirror image across x = 0 (or become it, with keep off)."""
        other = self.copy().transform(Matrix.Scale(-1.0, 4, Vector((1, 0, 0))))
        if not keep:
            self.bm.free()
            self.bm = other.bm
            return self
        return self.merge(other)

    def bevel(self, width=0.008, segments=2, deg=30.0):
        """Round every edge sharper than deg. Applied with the piece's other modifiers."""
        self.mods.append(
            (
                "BEVEL",
                {
                    "width": width,
                    "segments": segments,
                    "limit_method": "ANGLE",
                    "angle_limit": math.radians(deg),
                    "use_clamp_overlap": True,
                    "harden_normals": False,
                    "miter_outer": "MITER_ARC",
                },
            )
        )
        return self

    def solidify(self, thickness, offset=-1.0):
        self.mods.append(
            ("SOLIDIFY", {"thickness": thickness, "offset": offset, "use_even_offset": True})
        )
        return self

    def subsurf(self, levels=1):
        self.mods.append(("SUBSURF", {"levels": levels, "render_levels": levels}))
        return self

    def cut(self, other, solver="EXACT"):
        """Cut another Geo's volume out of this one, now."""
        a, b = self._temp_object("cut_a"), other._temp_object("cut_b")
        mod = a.modifiers.new("cut", "BOOLEAN")
        mod.operation = "DIFFERENCE"
        mod.object = b
        mod.solver = solver
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        me = bpy.data.meshes.new_from_object(a.evaluated_get(dg), depsgraph=dg)
        self.bm.free()
        self.bm = bmesh.new()
        self.bm.from_mesh(me)
        for ob in (a, b):
            data = ob.data
            bpy.data.objects.remove(ob)
            bpy.data.meshes.remove(data)
        bpy.data.meshes.remove(me)
        return self

    def _temp_object(self, name):
        me = bpy.data.meshes.new(name)
        self.bm.to_mesh(me)
        ob = bpy.data.objects.new(name, me)
        bpy.context.scene.collection.objects.link(ob)
        return ob

    def subdivide(self, longest=0.2):
        """Cut every edge longer than longest, so the vertex shading has somewhere to go."""
        for _ in range(4):
            long = [e for e in self.bm.edges if e.calc_length() > longest]
            if not long:
                break
            bmesh.ops.subdivide_edges(self.bm, edges=long, cuts=1, use_grid_fill=True)
        return self

    def bounds(self):
        lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
        for v in self.bm.verts:
            lo = Vector(map(min, lo, v.co))
            hi = Vector(map(max, hi, v.co))
        return lo, hi


# ------------------------------------------------------------------------------------ the machine
class Machine:
    def __init__(self, name):
        self.name = name
        old = bpy.data.collections.get(name)
        if old:
            for ob in list(old.all_objects):
                data = ob.data
                bpy.data.objects.remove(ob)
                if data and data.users == 0:
                    bpy.data.meshes.remove(data)
            bpy.data.collections.remove(old)
        self.coll = bpy.data.collections.new(name)
        bpy.context.scene.collection.children.link(self.coll)
        self.root = bpy.data.objects.new(name + "_root", None)
        self.root.matrix_world = ITEM_TO_BL
        self.coll.objects.link(self.root)
        self.parts = {}  # name -> the part's empty
        self.rest = {}  # name -> the part's frame in the item's, a 4x4
        self.pieces = []
        self.instances = []  # (part, source part): the source's pieces, drawn again on the part
        self.cache = {}  # what a handler built already, by its measures: the part to draw again
        self.specs = []
        self.blockout = True
        for mat in list(bpy.data.materials):  # the review materials, made again with this build
            if mat.name.partition(":")[0] in SLOTS and mat.users == 0:
                bpy.data.materials.remove(mat)

    # ---- parts
    def part(self, name, pivot=(0.0, 0.0, 0.0), parent=None, rot=None):
        assert name not in self.parts, f"part {name} twice"
        assert len(name.encode()) <= 31, f"part name {name!r} is over 31 bytes"
        ob = bpy.data.objects.new(name, None)
        ob.empty_display_size = 0.08
        ob["dtv_part"] = True
        self.coll.objects.link(ob)
        rest = Matrix.Translation(Vector(pivot)) @ (
            Matrix(rot).to_4x4() if rot else Matrix.Identity(4)
        )
        ob.parent = self.parts[parent] if parent else self.root
        base = self.rest[parent] if parent else Matrix.Identity(4)
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob.matrix_basis = base.inverted() @ rest
        self.parts[name], self.rest[name] = ob, rest
        return ob

    def add(
        self,
        part,
        geo,
        colour,
        slot="baked",
        area=None,
        tag=None,
        name=None,
        local=False,
        wear=0.0,
        ao=1.0,
        dirt=0.0,
    ):
        """Make a piece of a part from a Geo in the item's frame at rest (or the part's own, with
        local). colour is its base colour; wear, ao and dirt scale what shade() does to it. The
        game lays its own mud and dust on a machine, so dirt is for a stain that never leaves."""
        assert slot in SLOTS, slot
        bm = geo.bm
        if not local:
            bm.transform(self.rest[part].inverted())
        me = bpy.data.meshes.new(name or f"{part}.{tag or slot}")
        bm.to_mesh(me)
        bm.free()
        return self._piece(part, me, slot, area, tag, colour, geo, wear, ao, dirt)

    def _piece(self, part, me, slot, area, tag, colour, geo=None, wear=0.0, ao=1.0, dirt=0.0):
        me.materials.append(material(f"{slot}:{area}" if area else slot))
        if colour is not None:
            attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
            attr.data.foreach_set("color", np.tile([*rgb(colour), 1.0], len(me.loops)))
        me.polygons.foreach_set(
            "use_smooth", np.full(len(me.polygons), geo.smooth if geo else True)
        )
        ob = bpy.data.objects.new(me.name, me)
        self.coll.objects.link(ob)
        ob.parent = self.parts[part]
        ob.matrix_parent_inverse = Matrix.Identity(4)
        ob["dtv_tag"] = tag or ""
        ob["dtv_sharp"] = geo.sharp_deg if geo else SHARP_DEG
        ob["dtv_wear"], ob["dtv_ao"], ob["dtv_dirt"] = wear, ao, dirt
        for kind, props in geo.mods if geo else ():
            mod = ob.modifiers.new(kind.lower(), kind)
            for k, v in props.items():
                setattr(mod, k, v)
        self.pieces.append(ob)
        return ob

    def instance(self, part, source):
        """Draw a source part's pieces on another part too, sharing their meshes."""
        self.instances.append((part, source))

    def pieces_of(self, part, tag=None):
        return [
            ob
            for ob in self.pieces
            if ob.parent == self.parts[part] and (tag is None or ob["dtv_tag"] == tag)
        ]

    def tagged(self, tag):
        return [ob for ob in self.pieces if ob["dtv_tag"] == tag]

    def remove(self, pieces):
        for ob in list(pieces):
            self.pieces.remove(ob)
            me = ob.data
            bpy.data.objects.remove(ob)
            if me.users == 0:
                bpy.data.meshes.remove(me)

    def tag_bounds(self, tag, part=None):
        """The item-frame bounds of the pieces of a tag, (lo, hi), or None."""
        lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
        found = False
        for ob in self.tagged(tag):
            if part and ob.parent != self.parts[part]:
                continue
            m = self.rest[ob.parent.name]
            for v in ob.data.vertices:
                w = m @ v.co
                lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
                found = True
        return (lo, hi) if found else None

    # ---- the base model, from the generator
    def load_base(self, path):
        """Read the generator's GLB: its parts, and each primitive as a piece tagged by its
        material's "#tag". The colours come in COLOR_0, linear."""
        doc, blob = read_glb(path)
        self.blockout = (
            doc.get("asset", {}).get("generator") == "dt-vehicles"
        )  # not a finished model
        nodes = doc["nodes"]
        parent = {}
        for i, n in enumerate(nodes):
            for c in n.get("children", []):
                parent[c] = i

        def rest_of(i):
            n = nodes[i]
            t = Matrix.Translation(Vector(n.get("translation", (0, 0, 0))))
            q = n.get("rotation", (0, 0, 0, 1))
            r = Quaternion((q[3], q[0], q[1], q[2])).to_matrix().to_4x4()
            m = t @ r
            return rest_of(parent[i]) @ m if i in parent else m

        order = []

        def visit(i):
            order.append(i)
            for c in nodes[i].get("children", []):
                visit(c)

        for i in doc["scenes"][doc.get("scene", 0)]["nodes"]:
            visit(i)
        for i in order:
            n = nodes[i]
            rest = rest_of(i)
            ob = self.part(n["name"], parent=nodes[parent[i]]["name"] if i in parent else None)
            self.rest[n["name"]] = rest
            base = self.rest[nodes[parent[i]]["name"]] if i in parent else Matrix.Identity(4)
            ob.matrix_basis = base.inverted() @ rest
            if "mesh" not in n:
                continue
            for prim in doc["meshes"][n["mesh"]]["primitives"]:
                mname = doc["materials"][prim["material"]]["name"]
                mat, _, tag = mname.partition("#")
                slot, _, area = mat.partition(":")
                pos = accessor(doc, blob, prim["attributes"]["POSITION"])
                ci = prim["attributes"].get("COLOR_0")
                if ci is None:  # no colour is white, as the packer has it
                    col = np.ones((len(pos), 4))
                else:
                    kind = doc["accessors"][ci]["componentType"]
                    col = accessor(doc, blob, ci) / {5121: 255.0, 5123: 65535.0}.get(kind, 1.0)
                    if col.shape[1] == 3:
                        col = np.concatenate([col, np.ones((len(col), 1))], axis=1)
                idx = accessor(doc, blob, prim["indices"]).reshape(-1, 3)
                me = bpy.data.meshes.new(f"{n['name']}.{tag or slot}")
                me.vertices.add(len(pos))
                me.vertices.foreach_set("co", pos.ravel())
                me.loops.add(idx.size)
                me.loops.foreach_set("vertex_index", idx.ravel().astype(np.int32))
                me.polygons.add(len(idx))
                me.polygons.foreach_set("loop_start", np.arange(0, idx.size, 3, dtype=np.int32))
                me.polygons.foreach_set("loop_total", np.full(len(idx), 3, dtype=np.int32))
                me.update(calc_edges=True)
                attr = me.color_attributes.new("Col", "FLOAT_COLOR", "CORNER")
                attr.data.foreach_set("color", col[idx.ravel()].astype(np.float32).ravel())
                # Weld the hard edges' doubled vertices, so the edges can be bevelled.
                bm = bmesh.new()
                bm.from_mesh(me)
                bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=2e-5)
                bmesh.ops.dissolve_limit(
                    bm,
                    angle_limit=math.radians(0.5),
                    verts=bm.verts,
                    edges=bm.edges,
                    delimit={"NORMAL"},
                )
                bm.to_mesh(me)
                bm.free()
                self._piece(n["name"], me, slot, area or None, tag or None, None)
        return self

    # ---- finishing
    def finish(self):
        """Apply every piece's modifiers and give it its normals: hard past the sharp angle,
        weighted by face area elsewhere, so a flat panel stays flat beside a rounded edge."""
        for ob in self.pieces:
            me = ob.data
            if me.users > 1:
                continue
            _tessellate(me, TESSELLATE)
            me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
            me.set_sharp_from_angle(angle=math.radians(ob["dtv_sharp"]))
            wn = ob.modifiers.new("normals", "WEIGHTED_NORMAL")
            wn.keep_sharp = True
            wn.weight = 100
        dg = bpy.context.evaluated_depsgraph_get()
        dg.update()
        for ob in self.pieces:
            if not ob.modifiers:
                continue
            old = ob.data
            me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), depsgraph=dg)
            me.name = old.name
            ob.modifiers.clear()
            ob.data = me
            if old.users == 0:
                bpy.data.meshes.remove(old)
        for part, source in self.instances:
            for src in self.pieces_of(source):
                ob = bpy.data.objects.new(src.name, src.data)
                self.coll.objects.link(ob)
                ob.parent = self.parts[part]
                ob.matrix_parent_inverse = Matrix.Identity(4)
                for k in ("dtv_tag", "dtv_sharp", "dtv_wear", "dtv_ao", "dtv_dirt"):
                    ob[k] = src[k]
                self.pieces.append(ob)
        self.instances.clear()
        return self

    # ---- shading
    def shade(self, ao_strength=0.75, reach=1.2, dust=(0.36, 0.31, 0.25), ground=None, dirs=40):
        """Multiply ambient occlusion into every piece's colour, a part at a time, and lay dust in
        the creases and wear on the exposed edges. A mesh several parts share is shaded once."""
        sphere = _sphere_dirs(dirs)
        done = set()
        for part, pob in self.parts.items():
            pieces = [ob for ob in self.pieces if ob.parent == pob]
            fresh = [ob for ob in pieces if ob.data.name not in done]
            if not fresh:
                continue
            verts, tris = [], []
            for ob in pieces:
                me = ob.data
                co = np.empty(len(me.vertices) * 3, dtype=np.float32)
                me.vertices.foreach_get("co", co)
                me.calc_loop_triangles()
                tv = np.empty(len(me.loop_triangles) * 3, dtype=np.int32)
                me.loop_triangles.foreach_get("vertices", tv)
                base = sum(len(v) for v in verts)
                verts.append(co.reshape(-1, 3))
                tris.append(tv.reshape(-1, 3) + base)
            allv = np.concatenate(verts)
            bvh = BVHTree.FromPolygons(allv.tolist(), np.concatenate(tris).tolist(), epsilon=0.0)
            rest = self.rest[part]
            up_local = (rest.inverted().to_3x3() @ Vector((0, 1, 0))).normalized()
            for ob in fresh:
                done.add(ob.data.name)
                _shade_mesh(ob, bvh, sphere, ao_strength, reach, dust, up_local, rest, ground)
        return self

    # ---- out
    def write_glb(self, path, srgb_bytes=True):
        write_glb(self, path, srgb_bytes)

    def stats(self):
        tris = 0
        for ob in self.pieces:
            ob.data.calc_loop_triangles()
            tris += len(ob.data.loop_triangles)
        areas = {
            ob.data.materials[0].name.partition("#")[0].partition(":")[2] for ob in self.pieces
        }
        return {
            "parts": len(self.parts),
            "pieces": len(self.pieces),
            "tris": tris,
            "areas": sorted(areas - {""}),
            "inside": any(n.startswith("cab_") for n in self.parts),
        }


def _tessellate(me, longest):
    """Cut a mesh's long edges, so the colour a vertex carries has somewhere to change: the
    shading is by vertex, and a long face would smear one dark corner along its whole length."""
    bm = bmesh.new()
    bm.from_mesh(me)
    for _ in range(5):
        long = [e for e in bm.edges if e.calc_length() > longest]
        if not long:
            break
        bmesh.ops.subdivide_edges(bm, edges=long, cuts=1, use_grid_fill=True)
    bm.to_mesh(me)
    bm.free()


def _sphere_dirs(n):
    out = []
    g = math.pi * (3.0 - math.sqrt(5.0))
    for i in range(n):
        y = 1 - 2 * (i + 0.5) / n
        r = math.sqrt(1 - y * y)
        out.append((math.cos(g * i) * r, y, math.sin(g * i) * r))
    return np.array(out)


def _shade_mesh(ob, bvh, sphere, strength, reach, dust, up, rest, ground):
    me = ob.data
    nl = len(me.loops)
    lv = np.empty(nl, dtype=np.int32)
    me.loops.foreach_get("vertex_index", lv)
    co = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    cn = np.empty(nl * 3, dtype=np.float32)
    me.corner_normals.foreach_get("vector", cn)
    cn = cn.reshape(-1, 3)
    attr = me.color_attributes["Col"]
    col = np.empty(nl * 4, dtype=np.float32)
    attr.data.foreach_get("color", col)
    col = col.reshape(-1, 4)
    # One sample for each vertex and normal a corner uses.
    key = np.concatenate([lv[:, None].astype(np.float64), np.round(cn * 8.0)], axis=1)
    _, first, inverse = np.unique(key, axis=0, return_index=True, return_inverse=True)
    inverse = inverse.ravel()
    sp, sn = co[lv[first]], cn[first]
    occ = np.zeros(len(first))
    ray = bvh.ray_cast
    weights = sn @ sphere.T  # cosine of each direction at each sample
    for i in range(len(first)):
        w = weights[i]
        use = np.nonzero(w > 0.08)[0]
        o = Vector(sp[i] + sn[i] * 0.004)
        total = hit = 0.0
        for k in use:
            wk = w[k]
            total += wk
            h = ray(o, Vector(sphere[k]), reach)
            if h[0] is not None:
                f = 1.0 - h[3] / reach
                hit += wk * f * f
        occ[i] = hit / total if total else 0.0
    ao_k, wear_k, dirt_k = ob["dtv_ao"], ob["dtv_wear"], ob["dtv_dirt"]
    light = 1.0 - strength * ao_k * np.clip(occ * 1.35, 0.0, 1.0)
    out = col[:, :3] * light[inverse][:, None]
    slot = me.materials[0].name.partition(":")[0]
    if slot in ("baked", "paint", "trim", "dark") and dirt_k > 0:
        # Dust settles in the creases and on what faces up near the ground.
        height = (np.einsum("ij,j->i", sp, np.array(rest.to_3x3().row[1])) + rest.translation[1])[
            inverse
        ]
        low = np.clip(1.0 - (height - (ground or 0.0)) / 1.1, 0.0, 1.0) ** 2
        k = np.clip(0.55 * occ[inverse] ** 1.5 + 0.22 * low, 0.0, 0.6) * dirt_k
        out = (
            out * (1 - k[:, None]) + np.array(dust)[None, :] * k[:, None] * light[inverse][:, None]
        )
    if wear_k > 0:
        # Bare, polished steel where a working edge is exposed: the convex corners with nothing near.
        expo = np.clip(1.0 - occ * 3.0, 0.0, 1.0)[inverse] * _convexity(me, lv, co)
        k = np.clip(expo * wear_k, 0.0, 0.85)[:, None]
        out = out * (1 - k) + np.array((0.42, 0.43, 0.45))[None, :] * k
    col[:, :3] = np.clip(out, 0.0, 1.0)
    attr.data.foreach_set("color", col.ravel())
    me.update()


def _convexity(me, lv, co):
    """Per corner, 1 where the corner's vertex sits on a convex edge or tip, 0 on flats."""
    vn = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("normal", vn)
    vn = vn.reshape(-1, 3)
    ne = len(me.edges)
    ev = np.empty(ne * 2, dtype=np.int32)
    me.edges.foreach_get("vertices", ev)
    ev = ev.reshape(-1, 2)
    d = co[ev[:, 1]] - co[ev[:, 0]]
    ln = np.linalg.norm(d, axis=1) + 1e-9
    # A neighbour below the vertex's tangent plane means the surface falls away: convex.
    c0 = -np.einsum("ij,ij->i", d, vn[ev[:, 0]]) / ln
    c1 = np.einsum("ij,ij->i", d, vn[ev[:, 1]]) / ln
    acc = np.zeros(len(co))
    cnt = np.zeros(len(co))
    np.add.at(acc, ev[:, 0], c0)
    np.add.at(acc, ev[:, 1], c1)
    np.add.at(cnt, ev[:, 0], 1)
    np.add.at(cnt, ev[:, 1], 1)
    conv = np.clip(acc / np.maximum(cnt, 1) * 2.2, 0.0, 1.0)
    return conv[lv]


# ------------------------------------------------------------------------------------ GLB
_COMP = {5121: ("u1", 1), 5123: ("<u2", 2), 5125: ("<u4", 4), 5126: ("<f4", 4)}
_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}


def read_glb(path):
    data = Path(path).read_bytes()
    magic, version, total = struct.unpack_from("<4sII", data, 0)
    assert magic == b"glTF" and version == 2, f"{path} is not a version 2 GLB"
    doc, blob = {}, b""
    off = 12
    while off + 8 <= total:
        length, kind = struct.unpack_from("<I4s", data, off)
        body = data[off + 8 : off + 8 + length]
        if kind == b"JSON":
            doc = json.loads(body.decode())
        elif kind[:3] == b"BIN":
            blob = body
        off += 8 + length
    assert doc and blob, f"{path} has no JSON or no BIN chunk"
    return doc, blob


def accessor(doc, blob, index):
    acc = doc["accessors"][index]
    dtype, size = _COMP[acc["componentType"]]
    n = _COUNT[acc["type"]]
    view = doc["bufferViews"][acc["bufferView"]]
    base = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    assert not view.get("byteStride") or view["byteStride"] == n * size
    a = np.frombuffer(blob, dtype=dtype, count=acc["count"] * n, offset=base)
    return a.reshape(-1, n) if n > 1 else a


def write_glb(machine, path, srgb_bytes=True):
    """Write the machine as the game's asset GLB: each part a node in its parent's frame, one
    primitive for each material of its pieces, the colour in COLOR_0. With srgb_bytes the colour
    is written sRGB-encoded and not linear as glTF has it: the packer copies the numbers to the
    mesh's bytes, and the game lights them as display values (its last pass begins by raising
    the picture to the power 2.2)."""
    blob = bytearray()
    views, accessors, meshes, nodes, materials = [], [], [], [], {}

    def view(data, target):
        while len(blob) % 4:
            blob.append(0)
        views.append(
            {"buffer": 0, "byteOffset": len(blob), "byteLength": len(data), "target": target}
        )
        blob.extend(data)
        return len(views) - 1

    def acc(arr, ctype, kind, target, **extra):
        accessors.append(
            {
                "bufferView": view(arr.tobytes(), target),
                "componentType": ctype,
                "count": len(arr),
                "type": kind,
                **extra,
            }
        )
        return len(accessors) - 1

    names = list(machine.parts)
    for name in names:
        pob = machine.parts[name]
        m = pob.matrix_basis
        node = {"name": name}
        t = m.translation
        if t.length > 1e-9:
            node["translation"] = [round(v, 6) for v in t]
        q = m.to_quaternion()
        if abs(abs(q.w) - 1.0) > 1e-9:
            node["rotation"] = [round(v, 7) for v in (q.x, q.y, q.z, q.w)]
        by_mat = {}
        for ob in machine.pieces:
            if ob.parent != pob:
                continue
            me = ob.data
            me.calc_loop_triangles()
            nt = len(me.loop_triangles)
            if not nt:
                continue
            tl = np.empty(nt * 3, dtype=np.int32)
            me.loop_triangles.foreach_get("loops", tl)
            lv = np.empty(len(me.loops), dtype=np.int32)
            me.loops.foreach_get("vertex_index", lv)
            co = np.empty(len(me.vertices) * 3, dtype=np.float32)
            me.vertices.foreach_get("co", co)
            cn = np.empty(len(me.loops) * 3, dtype=np.float32)
            me.corner_normals.foreach_get("vector", cn)
            col = np.empty(len(me.loops) * 4, dtype=np.float32)
            me.color_attributes["Col"].data.foreach_get("color", col)
            P = co.reshape(-1, 3)[lv[tl]]
            N = cn.reshape(-1, 3)[tl]
            C = col.reshape(-1, 4)[tl]
            ml = ob.matrix_basis
            if ml != Matrix.Identity(4):
                R = np.array(ml.to_3x3())
                P = P @ R.T + np.array(ml.translation)
                N = N @ R.T
            by_mat.setdefault(me.materials[0].name, []).append((P, N, C))
        if by_mat:
            gprims = []
            for mname in sorted(by_mat, key=lambda s: (SLOTS.index(s.partition(":")[0]), s)):
                P = np.concatenate([x[0] for x in by_mat[mname]]).astype(np.float32)
                N = np.concatenate([x[1] for x in by_mat[mname]]).astype(np.float32)
                C = np.concatenate([x[2] for x in by_mat[mname]]).astype(np.float64)
                N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
                rgbv = linear_to_srgb(C[:, :3]) if srgb_bytes else np.clip(C[:, :3], 0, 1)
                c8 = np.round(rgbv * 255.0).astype(np.int64)
                key = np.concatenate([np.round(P * 1e5), np.round(N * 1e3), c8], axis=1)
                _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
                pos = P[first]
                nrm = N[first]
                colf = np.concatenate([c8[first] / 255.0, np.ones((len(first), 1))], axis=1).astype(
                    np.float32
                )
                idx = inv.ravel().astype(np.uint32)
                # Drop triangles that welded to nothing.
                tri = idx.reshape(-1, 3)
                ok = (tri[:, 0] != tri[:, 1]) & (tri[:, 1] != tri[:, 2]) & (tri[:, 0] != tri[:, 2])
                idx = tri[ok].ravel()
                if mname not in materials:
                    materials[mname] = len(materials)
                gprims.append(
                    {
                        "attributes": {
                            "POSITION": acc(
                                pos,
                                5126,
                                "VEC3",
                                34962,
                                min=pos.min(0).tolist(),
                                max=pos.max(0).tolist(),
                            ),
                            "NORMAL": acc(nrm, 5126, "VEC3", 34962),
                            "COLOR_0": acc(colf, 5126, "VEC4", 34962),
                        },
                        "indices": acc(idx, 5125, "SCALAR", 34963),
                        "material": materials[mname],
                    }
                )
            meshes.append({"name": name, "primitives": gprims})
            node["mesh"] = len(meshes) - 1
        nodes.append(node)
    roots = []
    for i, name in enumerate(names):
        par = machine.parts[name].parent
        if par == machine.root:
            roots.append(i)
        else:
            nodes[names.index(par.name)].setdefault("children", []).append(i)
    while len(blob) % 4:
        blob.append(0)
    gltf = {
        "asset": {"version": "2.0", "generator": "dt-vehicles"},
        "scene": 0,
        "scenes": [{"nodes": roots}],
        "nodes": nodes,
        "meshes": meshes,
        "materials": [
            {
                "name": n,
                "pbrMetallicRoughness": {
                    "baseColorFactor": [1, 1, 1, 1],
                    "metallicFactor": 0.0,
                    "roughnessFactor": 0.7,
                },
            }
            for n in materials
        ],
        "accessors": accessors,
        "bufferViews": views,
        "buffers": [{"byteLength": len(blob)}],
    }
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    with open(path, "wb") as f:
        f.write(struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob)))
        f.write(struct.pack("<I4s", len(js), b"JSON") + js)
        f.write(struct.pack("<I4s", len(blob), b"BIN\0") + bytes(blob))


# ------------------------------------------------------------------------------------ review
def review(machine, png, views=None, size=(1100, 720), ground=True, focus=None):
    """Render review pictures of the machine with a sun and a sky: one PNG for each view,
    png with ".N" before its suffix. A view is (direction to the camera in the item's frame, zoom)."""
    scene = bpy.context.scene
    lo, hi = Vector((1e9,) * 3), Vector((-1e9,) * 3)
    for ob in machine.pieces:
        mw = ob.matrix_world
        for c in ob.bound_box:
            w = mw @ Vector(c)
            lo, hi = Vector(map(min, lo, w)), Vector(map(max, hi, w))
    if focus:  # (centre in the item's frame, span)
        centre, span = ITEM_TO_BL @ Vector(focus[0]), focus[1]
    else:
        centre, span = (lo + hi) / 2, (hi - lo).length
    made = []
    if ground:
        me = bpy.data.meshes.new("review_ground")
        s = 40.0
        me.from_pydata(
            [(-s, -s, lo.z), (s, -s, lo.z), (s, s, lo.z), (-s, s, lo.z)], [], [(0, 1, 2, 3)]
        )
        mat = bpy.data.materials.new("review_ground")
        mat.diffuse_color = (0.55, 0.47, 0.33, 1)
        mat.use_nodes = True
        mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (
            0.52,
            0.44,
            0.30,
            1,
        )
        mat.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.95
        me.materials.append(mat)
        gob = bpy.data.objects.new("review_ground", me)
        scene.collection.objects.link(gob)
        made += [gob]
    sun = bpy.data.objects.new("review_sun", bpy.data.lights.new("review_sun", "SUN"))
    sun.data.energy = 3.0
    sun.data.angle = math.radians(2.0)
    sun.rotation_euler = (math.radians(50), 0, math.radians(35))
    scene.collection.objects.link(sun)
    cam = bpy.data.objects.new("review_cam", bpy.data.cameras.new("review_cam"))
    cam.data.lens = 55
    scene.collection.objects.link(cam)
    made += [sun, cam]
    world = scene.world or bpy.data.worlds.new("review_world")
    scene.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.55, 0.68, 0.86, 1)
        bg.inputs[1].default_value = 0.6
    old = (
        scene.camera,
        scene.render.engine,
        scene.render.resolution_x,
        scene.render.resolution_y,
        scene.render.filepath,
    )
    scene.camera = cam
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x, scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.view_settings.view_transform = "AgX"
    views = views or [((1.0, 0.55, 1.0), 1.0), ((-1.0, 0.5, -1.0), 1.0)]
    out = []
    for i, (d, zoom) in enumerate(views):
        dv = (ITEM_TO_BL.to_3x3() @ Vector(d)).normalized()
        cam.location = centre + dv * span * 1.35 / zoom
        cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
        scene.render.filepath = png.replace(".png", f".{i}.png")
        bpy.ops.render.render(write_still=True)
        out.append(scene.render.filepath)
    (
        scene.camera,
        scene.render.engine,
        scene.render.resolution_x,
        scene.render.resolution_y,
        scene.render.filepath,
    ) = old
    for ob in made:
        data = ob.data
        bpy.data.objects.remove(ob)
        if isinstance(data, bpy.types.Mesh):
            bpy.data.meshes.remove(data)
    return out
