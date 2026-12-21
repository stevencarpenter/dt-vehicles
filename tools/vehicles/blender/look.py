"""Review pictures of a finished machine, rendered in Blender.

    Blender --background --factory-startup --python tools/vehicles/blender/look.py -- \
        <item id> <out.png> [view ...]

Runs the finish pass on the item's base model and specs in tools/vehicles/out/<item id>/ (written
by build.py), colours the slots as the item's file in mods/ does, and renders one PNG for each
view, "<out>.N.png". A view is "dx,dy,dz[,zoom]": the direction from the machine to the camera in
the item's frame (+x left, +y up, +z forward). "@x,y,z,span" after it looks at that point of the
item's frame and frames about half that many metres across, for a close view:
"1,0.4,1@0,2.5,-1,6". With no view, the front left and the rear right are rendered.
"""

import glob
import os
import sys
import tomllib

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import core  # noqa: E402
import finish  # noqa: E402


def colours(item):
    """The slot colours the item's file gives its model."""
    for path in glob.glob(os.path.join(ROOT, "mods", "*", item + ".toml")):
        with open(path, "rb") as f:
            doc = tomllib.load(f)
        model = doc.get("model", {})
        wheels = doc.get("wheels", {})
        rubber = wheels.get("color") if isinstance(wheels, dict) else None
        return model.get("color"), model.get("trim"), rubber, model.get("paint", {})
    return None, None, None, {}


def main(args):
    import bpy

    item, png = args[0], args[1]
    out = os.path.join(ROOT, "tools", "vehicles", "out", item)
    base = glob.glob(os.path.join(out, "*.base.glb"))
    assert base, f"no base model in {out}: run build.py first"
    bpy.ops.wm.read_factory_settings(use_empty=True)
    m = finish.run(base[0], base[0].replace(".base.glb", ".kit.json"))
    paint, trim, rubber, areas = colours(item)
    core.look(paint=paint, trim=trim, rubber=rubber, areas=areas)
    print("look:", m.stats())
    if len(args) < 3:
        core.review(m, png)
        return
    for i, view in enumerate(args[2:]):
        way, _, at = view.partition("@")
        d = [float(v) for v in way.split(",")]
        focus = None
        if at:
            f = [float(v) for v in at.split(",")]
            focus = (tuple(f[:3]), f[3])
        tmp = png.replace(".png", ".view.png")
        made = core.review(m, tmp, views=[(tuple(d[:3]), d[3] if len(d) > 3 else 1.0)], focus=focus)
        os.replace(made[0], png.replace(".png", f".{i}.png"))


if __name__ == "__main__" and "--" in sys.argv:
    main(sys.argv[sys.argv.index("--") + 1 :])
