"""Write a Model as the game's packed model (.mesh, DIGM version 2) and as a GLB.

The .mesh layout (little-endian), as the community tools document it (dt_mesh.py, dt_glb.py in
github.com/veilednet/DirtTownModLoader, MIT):

    header 24 bytes: "DIGM", u32 version (2), u32 parts, u32 ranges, u32 vertices, u32 indices
    part 64 bytes:   char[32] name, i32 parent (-1 none), f32[3] translation from the parent,
                     f32[4] rotation quaternion x, y, z, w relative to the parent
    range 20 bytes:  u32 part, u32 material slot, u32 first index, u32 index count, u32 vertex base
    vertex 28 bytes: f32[3] position in the part's frame, f32[3] normal, u8[4] sRGB colour
    indices:         u32, triangles wound counter-clockwise seen from outside

The GLB has the same node tree, one primitive per (part, slot), each material named for its slot,
and the vertex colour in COLOR_0 (linear), so the official packer (tools/mod_build.py in the
developer's example zip) can pack it as well.
"""

import json
import struct

from geom import apply, hexrgb, quat_of, sub, transpose

SLOT_NUMBER = {
    "paint": 0,
    "trim": 1,
    "rubber": 2,
    "steel": 3,
    "dark": 4,
    "glass": 5,
    "lamp": 6,
    "beacon": 7,
    "baked": 10,
    "mirror": 11,
}
HEAD = struct.Struct("<4sIIIII")
PART = struct.Struct("<32si7f")
RANGE = struct.Struct("<5I")
VERT = struct.Struct("<3f3f4B")


def _prims(model):
    """Per part, per slot: (positions, normals, colours, indices) in the part's own frame."""
    out = []
    for p in model.ordered():
        inv = transpose(p.rot) if p.rot else None
        prims = []
        for (slot, area, tag), meshes in sorted(
            p.prims.items(), key=lambda kv: (SLOT_NUMBER[kv[0][0]], kv[0][1] or "", kv[0][2] or "")
        ):
            weld, pos, nrm, col, idx = {}, [], [], [], []
            for mesh, colour in meshes:
                rgb = hexrgb(colour)
                for t in mesh.tris:
                    for k in range(3):
                        q = sub(t[k], p.pivot)
                        n = t[3 + k]
                        if inv:
                            q, n = apply(inv, q), apply(inv, n)
                        key = (
                            round(q[0], 5),
                            round(q[1], 5),
                            round(q[2], 5),
                            round(n[0], 3),
                            round(n[1], 3),
                            round(n[2], 3),
                            rgb,
                        )
                        if key not in weld:
                            weld[key] = len(pos)
                            pos.append(q)
                            nrm.append(n)
                            col.append(rgb)
                        idx.append(weld[key])
            if idx:
                prims.append((slot, area, tag, pos, nrm, col, idx))
        out.append((p, prims))
    return out


def write_mesh(model, path):
    names = [p.name for p in model.ordered()]
    parts, ranges, vbuf, ibuf = bytearray(), [], bytearray(), bytearray()
    nverts = nidx = 0
    for pi, (p, prims) in enumerate(_prims(model)):
        t, r = model.local(p.name)
        parent = names.index(p.parent) if p.parent else -1
        parts += PART.pack(p.name.encode().ljust(32, b"\0"), parent, *t, *quat_of(r))
        for slot, _area, _tag, pos, nrm, col, idx in prims:
            ranges.append((pi, SLOT_NUMBER[slot], nidx, len(idx), nverts))
            for q, n, c in zip(pos, nrm, col, strict=True):
                vbuf += VERT.pack(*q, *n, *c, 255)
            ibuf += struct.pack(f"<{len(idx)}I", *idx)
            nverts += len(pos)
            nidx += len(idx)
    out = bytearray(HEAD.pack(b"DIGM", 2, len(names), len(ranges), nverts, nidx))
    out += parts
    for rg in ranges:
        out += RANGE.pack(*rg)
    out += vbuf + ibuf
    with open(path, "wb") as f:
        f.write(out)
    return len(out), nidx // 3


def read_mesh(path):
    with open(path, "rb") as f:
        d = f.read()
    magic, ver, nparts, nranges, nverts, nidx = HEAD.unpack_from(d, 0)
    assert magic == b"DIGM", f"{path}: not a packed mesh"
    o = HEAD.size
    parts = []
    for _ in range(nparts):
        name, parent, *f = PART.unpack_from(d, o)
        parts.append(
            {"name": name.split(b"\0")[0].decode(), "parent": parent, "t": f[:3], "q": f[3:]}
        )
        o += PART.size
    ranges = [RANGE.unpack_from(d, o + RANGE.size * i) for i in range(nranges)]
    o += RANGE.size * nranges
    verts = [VERT.unpack_from(d, o + VERT.size * i) for i in range(nverts)]
    o += VERT.size * nverts
    idx = struct.unpack_from(f"<{nidx}I", d, o)
    return {
        "version": ver,
        "parts": parts,
        "ranges": ranges,
        "verts": verts,
        "idx": idx,
        "size": len(d),
    }


def _linear(c):
    c /= 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def write_glb(model, path):
    names = [p.name for p in model.ordered()]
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

    def accessor(data, ctype, count, kind, target, **extra):
        accessors.append(
            {
                "bufferView": view(data, target),
                "componentType": ctype,
                "count": count,
                "type": kind,
                **extra,
            }
        )
        return len(accessors) - 1

    for p, prims in _prims(model):
        t, r = model.local(p.name)
        node = {"name": p.name}
        if any(abs(v) > 1e-9 for v in t):
            node["translation"] = [round(v, 6) for v in t]
        q = quat_of(r)
        if abs(q[3] - 1.0) > 1e-9:
            node["rotation"] = [round(v, 7) for v in q]
        if prims:
            gprims = []
            for slot, area, tag, pos, nrm, col, idx in prims:
                mname = (f"{slot}:{area}" if area else slot) + (f"#{tag}" if tag else "")
                if mname not in materials:
                    materials[mname] = len(materials)
                lo = [min(v[i] for v in pos) for i in range(3)]
                hi = [max(v[i] for v in pos) for i in range(3)]
                pa = accessor(
                    struct.pack(f"<{3 * len(pos)}f", *[c for v in pos for c in v]),
                    5126,
                    len(pos),
                    "VEC3",
                    34962,
                    min=lo,
                    max=hi,
                )
                na = accessor(
                    struct.pack(f"<{3 * len(nrm)}f", *[c for v in nrm for c in v]),
                    5126,
                    len(nrm),
                    "VEC3",
                    34962,
                )
                ca = accessor(
                    struct.pack(
                        f"<{4 * len(col)}f",
                        *[x for c in col for x in (*(_linear(v) for v in c), 1.0)],
                    ),
                    5126,
                    len(col),
                    "VEC4",
                    34962,
                )
                ia = accessor(struct.pack(f"<{len(idx)}I", *idx), 5125, len(idx), "SCALAR", 34963)
                gprims.append(
                    {
                        "attributes": {"POSITION": pa, "NORMAL": na, "COLOR_0": ca},
                        "indices": ia,
                        "material": materials[mname],
                    }
                )
            meshes.append({"name": p.name, "primitives": gprims})
            node["mesh"] = len(meshes) - 1
        nodes.append(node)
    for i, p in enumerate(model.ordered()):
        if p.parent:
            nodes[names.index(p.parent)].setdefault("children", []).append(i)
    while len(blob) % 4:
        blob.append(0)
    gltf = {
        "asset": {"version": "2.0", "generator": "dt-vehicles"},
        "scene": 0,
        "scenes": [{"nodes": [i for i, p in enumerate(model.ordered()) if not p.parent]}],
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
    while len(js) % 4:
        js += b" "
    out = struct.pack("<III", 0x46546C67, 2, 12 + 8 + len(js) + 8 + len(blob))
    out += (
        struct.pack("<I4s", len(js), b"JSON")
        + js
        + struct.pack("<I4s", len(blob), b"BIN\0")
        + bytes(blob)
    )
    with open(path, "wb") as f:
        f.write(out)
    return len(out)


def check_closed_outward(model):
    """Each closed mesh (every edge shared by two triangles) must have a positive signed volume,
    wound outward as the game's packer requires. Open surfaces are not checked."""
    bad = []
    for p in model.ordered():
        for (slot, _area, _tag), meshes in p.prims.items():
            for mesh, _ in meshes:
                edges = {}
                for a, b, c, *_ in mesh.tris:
                    for e in ((a, b), (b, c), (c, a)):
                        k = (tuple(round(v, 5) for v in e[0]), tuple(round(v, 5) for v in e[1]))
                        k = k if k[0] <= k[1] else (k[1], k[0])
                        edges[k] = edges.get(k, 0) + 1
                if any(n != 2 for n in edges.values()):
                    continue
                vol = 0.0
                for a, b, c, *_ in mesh.tris:
                    vol += (
                        a[0] * (b[1] * c[2] - b[2] * c[1])
                        - a[1] * (b[0] * c[2] - b[2] * c[0])
                        + a[2] * (b[0] * c[1] - b[1] * c[0])
                    )
                if vol < -1e-9:
                    bad.append(f"{p.name}/{slot}: a piece has negative volume {vol / 6:.4f} m3")
    return bad
