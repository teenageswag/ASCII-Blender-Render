"""Measure actual rasterized letter sizes, AA, depth response and CPU/GPU parity."""
from pathlib import Path
import json
import sys
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ascii_render
from ascii_render import compositor, coverage

ascii_render.register()
scene = bpy.context.scene
scene.render.engine = 'BLENDER_EEVEE'
scene.eevee.taa_render_samples = 1
scene.render.resolution_x, scene.render.resolution_y = 384, 192
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_depth = '32'
scene.render.compositor_device = 'CPU'
scene.render.compositor_precision = 'FULL'
s = scene.ascii_render
s.cinematic = True
s.columns = 12
s.cell_aspect = 1
s.scale_strength = 0
s.depth_fade = 0
s.contours = False
s.adaptive_strength = 0
s.shape_strength = 0
s.shadow_cutoff = 0
s.shadow_softness = 0.01
s.foreground = (1, 1, 1, 1)
s.background = (0, 0, 0, 1)
s.min_contrast = 0
s.character_set = 'CUSTOM'
s.custom_characters = '@'
node = compositor.install(scene)
coverage.unregister_handlers()
tree = scene.compositing_node_group
out = ROOT / 'build/typography'
out.mkdir(parents=True, exist_ok=True)


def attach(name, rgb):
    data = np.ones((192, 384, 4), dtype=np.float32)
    data[:, :, :3] = rgb
    image = bpy.data.images.new(name, width=384, height=192, alpha=True, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.pixels.foreach_set(data.ravel())
    image.update()
    source = tree.nodes.new('CompositorNodeImage')
    source.image = image
    tree.links.new(source.outputs['Image'], node.inputs[name])


def render(name):
    path = out / f'{name}.exr'
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(str(path), check_existing=False)
    data = np.array(image.pixels[:]).reshape(192, 384, 4)
    bpy.data.images.remove(image)
    assert np.isfinite(data).all()
    return data


def height(data, col):
    ink = data[64:96, col*32:(col+1)*32, 0] > 0.5
    ys = np.flatnonzero(ink.any(axis=1))
    return int(ys[-1]-ys[0]+1) if len(ys) else 0


attach('Image', (0.5, 0.5, 0.5))
attach('Object Mask', (0, 1, 0.5))
attach('Normal', (0, 0, 1))
attach('Depth', (2, 2, 2))
s.glyph_scale = 12/32
twelve = render('12px')
s.glyph_scale = 10/32
ten = render('10px')
measured = (height(twelve, 3), height(ten, 3))
assert measured == (12, 10), measured
s.glyph_scale = 10.5/32
fractional = render('10_5px')
areas = [float(a[64:96, 96:128, 0].sum()) for a in (ten, fractional, twelve)]
assert areas[0] < areas[1] < areas[2], areas
assert ((fractional[:, :, 0] > 0.01) & (fractional[:, :, 0] < 0.99)).any()

depth = np.full((192, 384, 3), 2, dtype=np.float32)
depth[:, 128:256] = 12
depth[:, 256:] = 40
attach('Depth', depth)
s.glyph_scale = 1
s.scale_strength = 1
s.min_scale, s.max_scale = 0.35, 0.95
s.depth_size = 1
depth_result = render('depth-sizes')
sizes = [height(depth_result, col) for col in (2, 6, 10)]
assert sizes[0] > sizes[1] > sizes[2], sizes
scene.render.compositor_device = 'GPU'
gpu = render('depth-sizes-gpu')
error = float(np.abs(gpu-depth_result).max())
assert error < 0.005, error
# Density-independent contour scale, fallback and frame-order stability.
scene.render.compositor_device = 'CPU'
for link in list(node.inputs['Depth'].links):
    tree.links.remove(link)
fallback = render('no-depth')
assert height(fallback, 2) == height(fallback, 10)
s.custom_characters = ' .o@'
assert node.node_tree.nodes['Distance glyph atlas'].image.packed_file
render('custom-sdf')
s.cinematic = False
render('bitmap-fallback')
report = dict(measured_pixels=measured, fractional_ink_areas=areas,
              depth_sizes=sizes, cpu_gpu_max_error=error)
(out / 'raster-validation.json').write_text(json.dumps(report, indent=2))
print('TYPOGRAPHY_RASTER_PASSED', report, flush=True)
