"""Render a review sheet of a built machine: four views of its GLB, tiled into one PNG.

    Blender --background --factory-startup --python tools/vehicles/render.py -- <glb> <png> [pose]

Workbench engine, vertex colours, studio light. The views: front left, rear right, left side, top.
"""

import os
import sys

import bpy
import numpy as np
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1 :]
glb, png = args[0], args[1]

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=glb)
objs = [o for o in bpy.context.scene.objects if o.type == "MESH"]
lo = Vector((1e9, 1e9, 1e9))
hi = Vector((-1e9, -1e9, -1e9))
for o in objs:
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        lo = Vector(map(min, lo, w))
        hi = Vector(map(max, hi, w))
centre = (lo + hi) / 2
size = (hi - lo).length

scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
shading = scene.display.shading
shading.light = "STUDIO"
shading.color_type = "VERTEX"
shading.show_cavity = True
shading.cavity_type = "BOTH"
shading.show_shadows = True
shading.shadow_intensity = 0.4
scene.display.render_aa = "16"
scene.render.film_transparent = False
world = bpy.data.worlds.new("w")
scene.world = world
world.color = (0.62, 0.66, 0.70)
W, H = 960, 640
scene.render.resolution_x, scene.render.resolution_y = W, H
scene.render.image_settings.file_format = "PNG"

# A ground plate for scale, 1 m grid.
bpy.ops.mesh.primitive_plane_add(size=size * 2.0, location=(centre.x, centre.y, 0.0))
ground = bpy.context.object
ground.data.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
for d in ground.data.color_attributes["Col"].data:
    d.color = (0.55, 0.50, 0.42, 1.0)

cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
scene.collection.objects.link(cam)
scene.camera = cam
cam.data.lens = 50

# Blender axes after the glTF import: the machine's forward is -Y, its left +X, up +Z.
views = [
    ((1.0, -1.0, 0.55), 1.0),
    ((-1.0, 1.0, 0.5), 1.0),
    ((1.0, 0.0, 0.08), 0.9),
    ((0.0, 0.0001, 1.0), 0.95),
]
tiles = []
for i, (d, zoom) in enumerate(views):
    dv = Vector(d).normalized()
    dist = size * 1.25 / zoom
    cam.location = centre + dv * dist
    cam.rotation_euler = (centre - cam.location).to_track_quat("-Z", "Y").to_euler()
    scene.render.filepath = png + f".{i}.png"
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(scene.render.filepath)
    px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
    tiles.append(px)
top = np.concatenate([tiles[0], tiles[1]], axis=1)
bottom = np.concatenate([tiles[2], tiles[3]], axis=1)
sheet = np.concatenate([bottom, top], axis=0)  # Blender images are stored bottom row first
out = bpy.data.images.new("sheet", 2 * W, 2 * H, alpha=True)
out.pixels[:] = sheet.ravel()
out.filepath_raw = png
out.file_format = "PNG"
out.save()
for i in range(len(views)):
    os.remove(png + f".{i}.png")
print("sheet:", png)
