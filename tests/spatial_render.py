"""Native CPU/GPU regressions for depth, normals, occlusion and grid invariance.

Synthetic G-buffers isolate errors that a pretty scene can hide. All assertions
measure Blender's actual compositor output, not a Python copy of the algorithm.
"""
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
scene.render.resolution_x, scene.render.resolution_y = 192, 128
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'OPEN_EXR'
scene.render.image_settings.color_depth = '32'
scene.render.compositor_precision = 'FULL'
scene.render.compositor_device = 'CPU'
out = ROOT / 'build/spatial'
out.mkdir(parents=True, exist_ok=True)
settings = scene.ascii_render
settings.cinematic = False  # Isolate the spatial reconstruction from artistic tone/size.
assert settings.match_mode == 'SMART'
settings.columns = 12
settings.cell_aspect = 1
settings.glyph_scale = 1
settings.scale_strength = 0
settings.adaptive_strength = 0
settings.shape_strength = 0
settings.background = (0, 0, 0, 1)
settings.foreground = (1, 1, 1, 1)
node = compositor.install(scene)
assert all(node.inputs[name].is_linked for name in ('Depth', 'Normal', 'Object Mask'))
assert scene.view_layers[0].use_pass_z and scene.view_layers[0].use_pass_normal
# Synthetic pass wiring must not be replaced by render_pre's real-scene sync.
coverage.unregister_handlers()
tree = scene.compositing_node_group
output = next(n for n in tree.nodes if n.type == 'GROUP_OUTPUT')


def image(name, values):
    data = bpy.data.images.new(name, width=values.shape[1], height=values.shape[0], alpha=True, float_buffer=True)
    data.colorspace_settings.name = 'Non-Color'
    data.alpha_mode = 'CHANNEL_PACKED'
    data.pixels.foreach_set(np.asarray(values, dtype=np.float32).ravel())
    data.update()
    source = tree.nodes.new('CompositorNodeImage')
    source.image = data
    return source.outputs['Image']


def buffer(rgb):
    data = np.ones((128, 192, 4), dtype=np.float32)
    data[:, :, :3] = rgb
    return data


def attach(name, values):
    tree.links.new(image(name, values), node.inputs[name])


def render(name):
    path = out / f'{name}.exr'
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    data = bpy.data.images.load(str(path), check_existing=False)
    pixels = np.array(data.pixels[:]).reshape(data.size[1], data.size[0], 4)
    bpy.data.images.remove(data)
    assert np.isfinite(pixels).all(), name
    return pixels


attach('Image', buffer((0.22, 0.22, 0.22)))
mask = buffer((0, 1, 0.25))
attach('Object Mask', mask)
attach('Normal', buffer((0, 0, 1)))
attach('Depth', buffer((2, 2, 2)))
flat = render('flat')
depth = buffer((2, 2, 2))
depth[:, 93:, :3] = 6
attach('Depth', depth)
depth_edges = render('depth-edges')
delta_depth = np.abs(flat[:, 72:120, :3] - depth_edges[:, 72:120, :3]).mean()
assert delta_depth > 0.01, ('Equal-color depth boundary disappeared', delta_depth)
scene.render.compositor_device = 'GPU'
depth_gpu = render('depth-edges-gpu')
assert np.abs(depth_edges - depth_gpu).max() < 0.003, 'Contour tensor differs on GPU'
scene.render.compositor_device = 'CPU'
attach('Depth', depth * np.array((100, 100, 100, 1), dtype=np.float32))
rescaled = render('depth-rescaled')
assert np.abs(rescaled - depth_edges).max() < 1e-5, 'Depth contours depend on scene units'

# Depth alone must work: there is no object-ID or brightness discontinuity.
attach('Depth', buffer((2, 2, 2)))
normals = buffer((0, 0, 1))
normals[:, 93:, :3] = (1, 0, 0)
attach('Normal', normals)
normal_edges = render('normal-edges')
delta_normal = np.abs(flat[:, 72:120, :3] - normal_edges[:, 72:120, :3]).mean()
assert delta_normal > 0.01, ('Equal-color crease disappeared', delta_normal)
normals[:, :, :3] *= -1
attach('Normal', normals)
negative_normals = render('negative-normals')
assert np.abs(negative_normals - normal_edges).max() < 1e-5, 'Signed normal components were lost'

# Different objects at the same depth still have a visible boundary.
attach('Normal', buffer((0, 0, 1)))
mask[:, 93:, 2] = 0.8
attach('Object Mask', mask)
identity_edges = render('identity-edges')
assert np.abs(flat[:, 72:120, :3] - identity_edges[:, 72:120, :3]).mean() > 0.01

# A red foreground must never borrow blue ink from the background, even when
# the object boundary cuts straight through a character cell.
colors = buffer((0.7, 0, 0))
colors[:, 93:, :3] = (0, 0, 0.7)
attach('Image', colors)
settings.color_mode = 'COLOR'
settings.color_gain = 1
settings.min_contrast = 0
settings.saturation = 1
settings.contours = False
color = render('surface-colors')
assert color[:, :93, 2].max() < 1e-5, 'Blue ink leaked onto red foreground'
assert color[:, 93:, 0].max() < 1e-5, 'Red ink leaked onto blue background'
assert color[:, :80, 0].max() > 0.5 and color[:, 110:, 2].max() > 0.5

scene.render.compositor_device = 'GPU'
gpu = render('surface-colors-gpu')
gpu_error = np.abs(color - gpu).max()
assert gpu_error < 0.003, ('CPU/GPU mismatch', gpu_error)

# A surface smaller than the sampling lattice must still get its own ink,
# rather than being erased because all fixed taps belong to its background.
scene.render.compositor_device = 'CPU'
thin_colors = buffer((0, 0, 0.7))
thin_colors[:, 38:39, :3] = (0.7, 0, 0)
thin_mask = buffer((0, 1, 0.8))
thin_mask[:, 38:39, 2] = 0.25
attach('Image', thin_colors)
attach('Object Mask', thin_mask)
settings.character_set = 'CUSTOM'
settings.custom_characters = '@'
thin = render('subcell-surface')
assert thin[:, 38, 0].max() > 0.5, 'Lost a surface without any fixed subcell taps'
assert thin[:, 38, 2].max() < 1e-5, 'Background ink crossed thin foreground'
settings.character_set = 'CLASSIC'
attach('Image', colors)

# Read the actual effective-grid node from the native graph. Smart must not
# silently lower the requested density on a small camera preview.
scene.render.compositor_device = 'CPU'
settings.columns = 64  # Only 3 pixels per cell at this input resolution.
effect = node.node_tree
effect_output = next(n for n in effect.nodes if n.type == 'GROUP_OUTPUT')
saved = effect_output.inputs['Image'].links[0].from_socket
effect.links.new(effect.nodes['Effective columns'].outputs[0], effect_output.inputs['Image'])
small = render('grid-small')
scene.render.resolution_x, scene.render.resolution_y = 384, 256
attach('Image', np.repeat(np.repeat(colors, 2, axis=0), 2, axis=1))
large = render('grid-large')
assert abs(small[0, 0, 0] - 64) < 1e-5 and abs(large[0, 0, 0] - 64) < 1e-5
effect.links.new(saved, effect_output.inputs['Image'])

# No geometry inputs is a supported image-only fallback, with finite output.
for name in ('Depth', 'Normal', 'Object Mask'):
    for link in list(node.inputs[name].links):
        tree.links.remove(link)
settings.color_mode = 'MONO'
fallback = render('image-only')
assert fallback[:, :, :3].std() > 0.01

compositor.remove(scene)
assert not scene.view_layers[0].use_pass_normal
assert not scene.get(coverage.GEOMETRY_LAYERS)
report = dict(depth_boundary_change=float(delta_depth), normal_boundary_change=float(delta_normal),
              cpu_gpu_max_error=float(gpu_error), finite_fallback=True, grid_columns=64)
(out / 'validation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('ALL_SPATIAL_RENDER_TESTS_PASSED', report, flush=True)
