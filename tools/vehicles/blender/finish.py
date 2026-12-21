"""Turn a generator's base model into the finished one, in Blender.

    Blender --background --factory-startup --python tools/vehicles/blender/finish.py -- \
        <base.glb> <kit.json> <out.glb> [review.png]

Reads the generator's GLB and its specs, builds each spec's detailed part, rounds what is left
of the blockout, shades every piece, and writes the GLB the official packer reads. In a live
Blender, run(base, kit) builds the machine in a collection of its name and writes nothing.

A spec's kind names its handler: a plain kind ("track", "wheel", "rops_cab") one of the kit's,
shared by every machine (kit.py, kit_cab.py); a kind with a dot ("grader.circle") one of a
machine's own, in the module detail_<the name before the dot>.py beside this file. The
generator's shapes tagged with a spec's kind are the blockout that spec's handler replaces.
"""

import importlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import core  # noqa: E402
import kit  # noqa: E402

KIT = ["kit_cab"]  # the kit's other modules, each registering handlers of plain kinds
BLOCKOUT_BEVEL = 0.006  # the round on the edges of what no handler replaced


def run(base, kit_json, name=None, shade=True):
    with open(kit_json) as f:
        specs = json.load(f)
    kinds = {s["kind"] for s in specs}
    for mod in (core, kit):
        importlib.reload(mod)
    for d in KIT + sorted({"detail_" + k.partition(".")[0] for k in kinds if "." in k}):
        importlib.reload(importlib.import_module(d))
    missing = sorted(kinds - set(kit.HANDLERS))
    if missing:
        raise SystemExit(f"finish: no handler for the spec kind(s) {missing}")
    name = name or os.path.basename(base).split(".")[0]
    m = core.Machine(name)
    m.load_base(base)
    for kind in kinds:
        m.remove(m.tagged(kind))
    for ob in m.pieces:  # what no handler replaced
        slot = ob.data.materials[0].name.partition(":")[0]
        # The game multiplies a slot's colour by the vertex colour. A generator's blockout carries
        # the colour it means, so it is made white under a slot that has a colour of its own; a
        # model made in Blender keeps the tints its maker gave the other slots.
        if slot in (("paint", "trim", "rubber", "steel", "dark") if m.blockout else ("paint",)):
            core.fill(ob.data, (1.0, 1.0, 1.0))
        if not m.blockout:  # and the edges its maker gave it
            continue
        b = ob.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = BLOCKOUT_BEVEL, 2
        b.limit_method, b.angle_limit = "ANGLE", 0.52
    m.specs = specs
    for s in specs:
        fn = kit.HANDLERS.get(s["kind"])
        if fn:
            fn(m, s)
    m.finish()
    if shade:
        m.shade()
    return m


if __name__ == "__main__" and "--" in sys.argv:
    import bpy

    args = sys.argv[sys.argv.index("--") + 1 :]
    bpy.ops.wm.read_factory_settings(use_empty=True)
    machine = run(args[0], args[1])
    machine.write_glb(args[2], srgb_bytes=True)
    print("finish:", json.dumps(machine.stats()))
    if len(args) > 3:
        core.review(machine, args[3])
