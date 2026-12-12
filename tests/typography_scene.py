"""Visual A/B with identical camera, lighting and grid; CPU/GPU and animation."""
from pathlib import Path
import sys
import json

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ascii_render
from ascii_render import compositor

ascii_render.register()
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'build/verification/ascii_demo.blend'))
scene = bpy.context.scene
scene.animation_data_clear()
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 32
scene.render.resolution_x, scene.render.resolution_y = 1200, 800
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGBA'
scene.render.compositor_device = 'CPU'
scene.render.compositor_precision = 'FULL'
scene.render.dither_intensity = 0
scene.view_settings.view_transform = 'Standard'
scene.view_settings.look = 'None'
scene.frame_set(1)
settings = scene.ascii_render
settings.match_mode = 'SMART'
settings.cinematic = False
settings.columns = 96
settings.color_mode = 'COLOR'
settings.scale_strength = 0.6
settings.min_scale, settings.max_scale = 0.65, 1
settings.character_set = 'DETAILED'
settings.world_mode = 'SOLID'
out = ROOT / 'build/typography'
out.mkdir(parents=True, exist_ok=True)


def render(name):
    path = out / (name + '.png')
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(path), check_existing=False)
    data = np.array(image.pixels[:]).reshape(800, 1200, 4)
    bpy.data.images.remove(image)
    assert np.isfinite(data).all()
    return data


before = render('before')
bpy.ops.ascii_render.preset(preset='CINEMATIC')
settings.columns = 96  # Keep exactly the same grid for A/B.
after = render('cinematic')
assert np.abs(after - before).mean() > 0.01
scene.render.compositor_device = 'GPU'
gpu = render('cinematic-gpu')
error = float(np.abs(gpu - after).mean())
assert error < 0.002, error
settings.depth_size = 0.2
settings.keyframe_insert('depth_size', frame=1)
settings.depth_size = 0.9
settings.keyframe_insert('depth_size', frame=3)
scene.frame_set(3)
assert abs(compositor.effect_node(scene).inputs['Depth Size'].default_value - 0.9) < 1e-5
render('animated-size')
scene.animation_data_clear()
bpy.ops.ascii_render.preset(preset='INK')
settings.columns = 96
render('ink')
bpy.ops.ascii_render.preset(preset='CINEMATIC')
settings.columns = 96
scene.frame_set(1)
settings.preview_in_viewport = True
settings.preview_mode = 'CAMERA'
for screen in bpy.data.screens:
    for area in screen.areas:
        if area.type == 'VIEW_3D':
            area.spaces.active.shading.type = 'RENDERED'
            area.spaces.active.region_3d.view_perspective = 'CAMERA'
scene.render.filepath = '//renders/cinematic_'
bpy.ops.wm.save_as_mainfile(filepath=str(out / 'cinematic.blend'), compress=True)
# Ensure packed signed distances survive a real .blend reload, including all
# negative exterior texels; a clamped image would render solid character boxes.
bpy.ops.wm.open_mainfile(filepath=str(out / 'cinematic.blend'))
scene = bpy.context.scene
reloaded = render('reloaded')
assert np.abs(reloaded - gpu).mean() < 0.002, 'Packed SDF changed after reload'
(out / 'scene-validation.json').write_text(json.dumps(dict(cpu_gpu_mean_error=error), indent=2))
print('TYPOGRAPHY_SCENE_PASSED', error, flush=True)
