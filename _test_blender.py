# -*- coding: utf-8 -*-
"""فحص وظيفي لـBlender بلا واجهة.

الاستعمال:  blender -b --python _test_blender.py -- <مجلد_الخرج> [closed|hole]
  closed = مكعّب مجوّف مغلق (الحالة الطبيعية)
  hole   = نفس المكعّب مع ثقب في وجه (اختبار إغلاق الثقوب)
كل حالة تُشغَّل في عملية Blender منفصلة لتفادي تلوّث الحالة.
"""
import os
import sys

import bpy

args = [a for a in sys.argv[sys.argv.index("--") + 1:]] if "--" in sys.argv else []
OUT = args[0] if args and os.path.isdir(args[0]) else os.environ.get("TEMP", ".")
MODE = args[1] if len(args) > 1 else "closed"


def log(msg):
    print("[DZ-TEST] " + str(msg), flush=True)


def build(size=30.0, cavity=10.0, punch_hole=False):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=size)
    obj = bpy.context.active_object
    bpy.ops.mesh.primitive_cube_add(size=cavity)
    inner = bpy.context.active_object
    mod = obj.modifiers.new("cut", "BOOLEAN")
    mod.operation = "DIFFERENCE"
    mod.object = inner
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier="cut")
    bpy.data.objects.remove(inner, do_unlink=True)
    if punch_hole:
        me = obj.data
        bm_face = me.polygons[0].index
        me.polygons[bm_face].select = True
        # حذف الوجه عبر bmesh (أكثر ثباتاً من bpy.ops في وضع التحرير داخل سكربت)
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.faces.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[bm.faces[bm_face]], context="FACES")
        bm.to_mesh(me)
        bm.free()
        me.update()
    return obj


log("Blender " + bpy.app.version_string + " · الحالة: " + MODE)
obj = build(punch_hole=(MODE == "hole"))
log("أوجه قبل الترميم: %d" % len(obj.data.polygons))

# الترميم
obj.data.remesh_voxel_size = 1.0
obj.data.remesh_voxel_adaptivity = 0.0
bpy.ops.object.select_all(action="DESELECT")
obj.select_set(True)
bpy.context.view_layer.objects.active = obj
if bpy.context.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
bpy.ops.object.voxel_remesh()
log("أوجه بعد الترميم: %d" % len(obj.data.polygons))

# التصدير
stl = os.path.join(OUT, MODE + ".stl")
glb = os.path.join(OUT, MODE + ".glb")
bpy.ops.wm.stl_export(filepath=stl, export_selected_objects=False, global_scale=1.0)
bpy.ops.export_scene.gltf(filepath=glb, export_format="GLB", use_selection=False)
log("STL %d بايت · GLB %d بايت" % (os.path.getsize(stl), os.path.getsize(glb)))

# تصيير صورة منتج
cam_data = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cam_data)
bpy.context.collection.objects.link(cam)
cam.location = (70, -70, 55)
cam.rotation_euler = (1.05, 0.0, 0.78)
bpy.context.scene.camera = cam
light_data = bpy.data.lights.new("key", "AREA")
light_data.energy = 60000
light = bpy.data.objects.new("key", light_data)
light.location = (50, -40, 90)
bpy.context.collection.objects.link(light)

scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 24
scene.render.resolution_x = 480
scene.render.resolution_y = 360
scene.render.film_transparent = True
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = os.path.join(OUT, MODE + ".png")
bpy.ops.render.render(write_still=True)
log("PNG %d بايت" % os.path.getsize(scene.render.filepath))
log("انتهى: " + MODE)
