"""Comprehensive end-to-end test suite for ASCII & Dither Render 2.0.

Run with:
    blender --background --factory-startup --python-exit-code 1 --python tests/test_v2_suite.py
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import ascii_render
from ascii_render import compositor, coverage, dither, fonts, operators

OUT = ROOT / 'build' / 'v2_tests'
OUT.mkdir(parents=True, exist_ok=True)


def _setup_scene():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 4
    scene.cycles.use_denoising = False
    scene.render.resolution_x = 320
    scene.render.resolution_y = 200
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.compositor_device = 'CPU'
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    def mat(name, color):
        m = bpy.data.materials.new(name)
        bsdf = m.node_tree.nodes.get('Principled BSDF')
        bsdf.inputs['Base Color'].default_value = (*color, 1.0)
        bsdf.inputs['Roughness'].default_value = 0.3
        return m

    bpy.ops.mesh.primitive_monkey_add(location=(-0.9, 0.0, 0.8))
    monkey = bpy.context.object
    monkey.name = 'TestMonkey'
    monkey.data.materials.append(mat('Jade', (0.1, 0.7, 0.4)))

    bpy.ops.mesh.primitive_torus_add(location=(0.9, -0.2, 0.8), major_radius=0.6, minor_radius=0.25)
    torus = bpy.context.object
    torus.name = 'TestTorus'
    torus.rotation_euler = (math.radians(55), 0, 0)
    torus.data.materials.append(mat('Coral', (0.9, 0.25, 0.15)))

    light_data = bpy.data.lights.new('Key', type='AREA')
    light_data.energy = 240
    light_data.size = 2.0
    light = bpy.data.objects.new('Key', light_data)
    scene.collection.objects.link(light)
    light.location = (-2.5, -3.0, 3.5)
    light.rotation_euler = (Vector((0, 0, 0.8)) - light.location).to_track_quat('-Z', 'Y').to_euler()

    cam_data = bpy.data.cameras.new('Cam')
    cam = bpy.data.objects.new('Cam', cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0, -4.5, 1.3)
    cam.rotation_euler = (Vector((0, 0, 0.8)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.camera = cam
    return scene, monkey, torus


def _render_array(scene, name):
    path = OUT / f'{name}.png'
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(str(path), check_existing=False)
    arr = np.empty(len(img.pixels), dtype=np.float32)
    img.pixels.foreach_get(arr)
    bpy.data.images.remove(img)
    rgba = arr.reshape(scene.render.resolution_y, scene.render.resolution_x, 4)
    assert np.isfinite(rgba).all(), f'Non-finite pixels in {name}'
    return rgba


def test_registration_and_lifecycle():
    ascii_render.register()
    # Repeated registration must succeed cleanly
    ascii_render.register()
    assert hasattr(bpy.types.Scene, 'ascii_render')
    assert hasattr(bpy.types.Object, 'ascii_render_enabled')

    scene, monkey, torus = _setup_scene()
    bpy.ops.ascii_render.setup()
    node = compositor.effect_node(scene)
    assert node is not None
    assert node.node_tree.get('ascii_schema') == compositor.SCHEMA

    # Unregister must freeze controls without breaking scene
    ascii_render.unregister()
    assert not hasattr(bpy.types.Scene, 'ascii_render')
    ascii_render.register()
    assert compositor.effect_node(scene) is not None
    print('PASS registration_and_lifecycle')
    return scene, monkey, torus


def test_ascii_modes_and_fonts(scene):
    s = scene.ascii_render
    # Verify all ASCII presets render cleanly
    for key in operators.ASCII_PRESETS:
        bpy.ops.ascii_render.preset(preset=key)
        arr = _render_array(scene, key.lower())
        assert arr[:, :, :3].std() > 0.01, f'Flat preset {key}'

    # Verify custom ramp + atlas refresh + font styles + all color modes
    s.effect_mode = 'ASCII'
    s.ascii_charset = 'CUSTOM'
    s.ascii_custom_chars = ' .oO@'
    s.ascii_sort_density = True
    assert fonts.character_ramp(s) == ' .oO@'

    for style in ('MODERN', 'PIXEL'):
        s.ascii_font_style = style
        for cmode in ('SCENE', 'MONO', 'DUOTONE', 'TERMINAL', 'ORIGINAL'):
            s.ascii_color_mode = cmode
            arr = _render_array(scene, f'ascii_{style.lower()}_{cmode.lower()}')
            assert arr[:, :, :3].std() > 0.005, f'Flat ASCII {style}/{cmode}'

    # Verify Blocks & Dots charsets
    for cs in ('BLOCKS', 'DOTS', 'DETAILED'):
        s.ascii_charset = cs
        arr = _render_array(scene, f'ascii_cs_{cs.lower()}')
        assert arr[:, :, :3].std() > 0.005

    # Verify transparent background produces transparent pixels
    bpy.ops.ascii_render.preset(preset='ASCII_CINEMATIC')
    s.transparent_background = True
    arr = _render_array(scene, 'ascii_transparent')
    assert arr[:, :, 3].min() < 0.05 and arr[:, :, 3].max() > 0.95
    s.transparent_background = False
    print('PASS ascii_modes_and_fonts')


def test_dither_modes_and_patterns(scene):
    s = scene.ascii_render
    # Verify all Dither presets
    for key in operators.DITHER_PRESETS:
        bpy.ops.ascii_render.preset(preset=key)
        arr = _render_array(scene, key.lower())
        assert arr[:, :, :3].std() > 0.01, f'Flat preset {key}'

    # Verify all patterns differ meaningfully
    s.effect_mode = 'DITHER'
    s.dither_color_mode = 'DUOTONE'
    s.dither_pixel_size = 2.0
    s.dither_outlines = False
    renders = {}
    for pat in ('BAYER4', 'BAYER8', 'BAYER2', 'BLUENOISE', 'HALFTONE', 'LINES'):
        s.dither_pattern = pat
        renders[pat] = _render_array(scene, f'dither_pat_{pat.lower()}')
        assert renders[pat][:, :, :3].std() > 0.05, f'Flat dither pattern {pat}'

    assert np.abs(renders['BAYER4'] - renders['BLUENOISE']).mean() > 0.02
    assert np.abs(renders['HALFTONE'] - renders['LINES']).mean() > 0.02

    # Verify all color modes including Custom 3-tone palette & Tinted Luma
    s.dither_pattern = 'BAYER4'
    for cmode in ('DUOTONE', 'PALETTE', 'SCENE', 'TINTED'):
        s.dither_color_mode = cmode
        if cmode == 'PALETTE':
            s.dither_palette = 'CUSTOM'
        arr = _render_array(scene, f'dither_cm_{cmode.lower()}')
        assert arr[:, :, :3].std() > 0.02
    print('PASS dither_modes_and_patterns')


def test_selective_masking_and_world(scene, monkey, torus):
    bpy.ops.ascii_render.preset(preset='DITHER_OBRA')
    scene.ascii_render.world_mode = 'TRANSPARENT'
    torus.ascii_render_enabled = False
    arr_sel = _render_array(scene, 'selective_transparent')
    # Transparent world should yield zero alpha in sky pixels
    assert arr_sel[:, :, 3].min() < 0.05
    # Excluded coral torus should keep strong reddish-orange color not present in 1-bit Obra
    red_minus_blue = arr_sel[:, :, 0] - arr_sel[:, :, 2]
    assert red_minus_blue.max() > 0.35, 'Excluded coral torus did not retain original color'
    torus.ascii_render_enabled = True
    scene.ascii_render.world_mode = 'EFFECT'
    print('PASS selective_masking_and_world')


def test_cpu_gpu_parity(scene):
    for key in ('ASCII_CINEMATIC', 'DITHER_BLUENOISE'):
        bpy.ops.ascii_render.preset(preset=key)
        scene.render.compositor_device = 'CPU'
        cpu = _render_array(scene, f'parity_cpu_{key.lower()}')
        scene.render.compositor_device = 'GPU'
        gpu = _render_array(scene, f'parity_gpu_{key.lower()}')
        diff = np.abs(cpu - gpu).mean()
        print(f'PARITY {key}: mean_abs_diff={diff:.5f}')
        assert diff < 0.02, f'CPU/GPU mismatch in {key}: {diff}'
    scene.render.compositor_device = 'CPU'
    print('PASS cpu_gpu_parity')


def test_keyframing_save_reload_and_remove(scene):
    # Keyframe animation without Python frame handlers
    bpy.ops.ascii_render.preset(preset='ASCII_CINEMATIC')
    s = scene.ascii_render
    s.ascii_columns = 60
    scene.keyframe_insert(data_path='ascii_render.ascii_columns', frame=1)
    s.ascii_columns = 140
    scene.keyframe_insert(data_path='ascii_render.ascii_columns', frame=5)

    scene.frame_set(1)
    f1 = _render_array(scene, 'anim_f1')
    scene.frame_set(5)
    f5 = _render_array(scene, 'anim_f5')
    assert np.abs(f1 - f5).mean() > 0.01, 'Keyframed columns did not change output'

    # Save and reload .blend verifying packed atlases and blue noise survive
    blend_path = OUT / 'saved_v2.blend'
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    bpy.ops.wm.open_mainfile(filepath=str(blend_path))
    reloaded = bpy.context.scene
    assert compositor.effect_node(reloaded) is not None
    r_ascii = _render_array(reloaded, 'reloaded_ascii')
    assert r_ascii[:, :, :3].std() > 0.01
    reloaded.ascii_render.effect_mode = 'DITHER'
    reloaded.ascii_render.dither_pattern = 'BLUENOISE'
    r_dither = _render_array(reloaded, 'reloaded_dither')
    assert r_dither[:, :, :3].std() > 0.01

    # Upgrade path from simulated old schema
    node = compositor.effect_node(reloaded)
    node.node_tree['ascii_schema'] = 9
    compositor.upgrade(reloaded)
    assert compositor.effect_node(reloaded).node_tree['ascii_schema'] == compositor.SCHEMA
    assert compositor.effect_node(reloaded).inputs['Image'].is_linked
    assert compositor.effect_node(reloaded).outputs['Image'].is_linked

    # Clean removal
    bpy.ops.ascii_render.remove()
    assert compositor.effect_node(reloaded) is None
    assert not any(m.get(coverage.OWNED) == 'default' for m in bpy.data.materials)
    print('PASS keyframing_save_reload_and_remove')


def main():
    scene, monkey, torus = test_registration_and_lifecycle()
    test_ascii_modes_and_fonts(scene)
    test_dither_modes_and_patterns(scene)
    test_selective_masking_and_world(scene, monkey, torus)
    test_cpu_gpu_parity(scene)
    test_keyframing_save_reload_and_remove(scene)
    print('ALL_V2_TESTS_PASSED')


if __name__ == '__main__':
    main()
