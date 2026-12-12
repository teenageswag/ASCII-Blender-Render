"""Actual geometry integration scene, comparison images and reusable .blend."""
from pathlib import Path
import json
import sys
import time

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ascii_render
from ascii_render import compositor

ascii_render.register()
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 32
scene.render.resolution_x, scene.render.resolution_y = 960, 640
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.compositor_device = 'CPU'
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.render.dither_intensity = 0
bpy.ops.object.select_all(action='SELECT')
bpy.ops.object.delete(use_global=False)
out = ROOT / 'build/spatial-scene'
out.mkdir(parents=True, exist_ok=True)


def material(name, color, unlit=False):
    mat = bpy.data.materials.new(name)
    if unlit:
        shader = mat.node_tree.nodes.new('ShaderNodeEmission')
        shader.inputs['Color'].default_value = (*color, 1)
        mat.node_tree.links.new(shader.outputs[0], mat.node_tree.nodes['Material Output'].inputs['Surface'])
    else:
        shader = mat.node_tree.nodes['Principled BSDF']
        shader.inputs['Base Color'].default_value = (*color, 1)
        shader.inputs['Roughness'].default_value = 0.65
    return mat


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


gray = material('Same color, different depth', (0.22, 0.22, 0.22), unlit=True)
bpy.ops.mesh.primitive_cube_add(location=(-1.15, 0.5, 1.0), scale=(1.15, 0.8, 1.0))
bpy.context.object.data.materials.append(gray)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.92, location=(-0.9, -0.9, 1.05))
front = bpy.context.object
front.data.materials.append(gray)
for p in front.data.polygons:
    p.use_smooth = True
bpy.ops.mesh.primitive_monkey_add(location=(1.35, 0, 1.05))
monkey = bpy.context.object
monkey.data.materials.append(material('Copper', (0.8, 0.25, 0.06)))
mod = monkey.modifiers.new('Smooth', 'SUBSURF')
mod.levels = mod.render_levels = 1
for p in monkey.data.polygons:
    p.use_smooth = True
for x in (-2.5, 2.6):
    bpy.ops.mesh.primitive_cylinder_add(vertices=16, radius=0.035, depth=2.8, location=(x, -0.3, 1.4))
    bpy.context.object.data.materials.append(material('Thin bright detail', (0.1, 0.65, 0.8)))
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(material('Floor', (0.035, 0.055, 0.075)))
bpy.ops.object.camera_add(location=(3.2, -12, 5.5))
scene.camera = bpy.context.object
scene.camera.data.type = 'ORTHO'
scene.camera.data.ortho_scale = 6.6
aim(scene.camera, (0, 0, 0.9))
for location, energy in (((-3, -4, 7), 1400), ((4, 1, 5), 1000)):
    bpy.ops.object.light_add(type='AREA', location=location)
    bpy.context.object.data.energy = energy
    bpy.context.object.data.size = 4
    aim(bpy.context.object, (0, 0, 1))
scene.world.color = (0.025, 0.025, 0.025)
settings = scene.ascii_render
settings.columns = 96
settings.color_mode = 'COLOR'
settings.character_set = 'DETAILED'
settings.scale_strength = 0.25
settings.adaptive_strength = 0.35
settings.background = (0.003, 0.005, 0.008, 1)
node = compositor.install(scene)
timings = {}


def render(name):
    path = out / f'{name}.png'
    scene.render.filepath = str(path)
    start = time.perf_counter()
    bpy.ops.render.render(write_still=True)
    timings[name] = time.perf_counter() - start
    image = bpy.data.images.load(str(path), check_existing=False)
    data = np.array(image.pixels[:]).reshape(640, 960, 4)
    bpy.data.images.remove(image)
    assert np.isfinite(data).all()
    return data


settings.enabled = False
original = render('original')
settings.enabled = True
settings.match_mode = 'CLASSIC'
classic = render('classic')
settings.match_mode = 'SMART'
surface = render('surface')
assert np.abs(surface - classic).mean() > 0.005
assert surface[:, :, :3].std() > 0.05
scene.render.compositor_device = 'GPU'
gpu = render('surface-gpu')
assert np.abs(gpu - surface).mean() < 0.002
scene.render.engine = 'CYCLES'
scene.cycles.samples = 8
cycles = render('surface-cycles')
assert cycles[:, :, :3].std() > 0.05
scene.render.engine = 'BLENDER_EEVEE'
scene.render.compositor_device = 'GPU'
settings.preview_in_viewport = True
settings.preview_mode = 'CAMERA'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.type = 'RENDERED'
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'surface-demo.blend'))
last_file = Path(scene.render.filepath)
last_written = last_file.stat().st_mtime_ns
assert bpy.ops.ascii_render.camera_preview() == {'FINISHED'}
assert last_file.stat().st_mtime_ns == last_written, 'Camera preview overwrote an output frame'
(out / 'timings.json').write_text(json.dumps(timings, indent=2), encoding='utf-8')
print('ALL_SPATIAL_SCENE_TESTS_PASSED', timings, flush=True)
