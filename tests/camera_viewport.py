"""Real GPU camera viewport probe; run in an isolated Blender without -b.

Reads native Image Info and grid outputs through a Raw-view screenshot. Tests
camera zoom as well as render-engine pass availability, then exits automatically.
"""
from pathlib import Path
import json
import sys
import traceback

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ascii_render
from ascii_render import compositor, spatial

ascii_render.register()
bpy.ops.wm.open_mainfile(filepath=str(ROOT / 'build/spatial-scene/surface-demo.blend'))
scene = bpy.context.scene
scene.ascii_render.columns = 240
scene.view_settings.view_transform = 'Raw'
scene.render.dither_intensity = 0
scene.cycles.preview_samples = 1
node = compositor.effect_node(scene)
g = compositor.Graph(node.node_tree)
diagnostic = g.xyz(g.math('DIVIDE', node.node_tree.nodes['Effective columns'].outputs[0], 600),
    g.math('MULTIPLY', spatial.available(g, node.node_tree.nodes['Settings'].outputs['Depth'], 'Probe Z'),
           spatial.available(g, node.node_tree.nodes['Settings'].outputs['Normal'], 'Probe N')),
    spatial.available(g, node.node_tree.nodes['Settings'].outputs['Object Mask'], 'Probe mask'))
output = next(n for n in node.node_tree.nodes if n.type == 'GROUP_OUTPUT')
node.node_tree.links.new(diagnostic, output.inputs['Image'])
out = ROOT / 'build/camera-viewport'
out.mkdir(parents=True, exist_ok=True)
records = []


def run():
    try:
        window = bpy.context.window_manager.windows[0]
        area = next(a for a in window.screen.areas if a.type == 'VIEW_3D')
        region = next(r for r in area.regions if r.type == 'WINDOW')
        space = area.spaces.active
        space.show_region_ui = False
        space.show_region_toolbar = False
        space.overlay.show_overlays = False
        space.shading.type = 'RENDERED'
        space.shading.use_compositor = 'CAMERA'
        space.region_3d.view_perspective = 'CAMERA'
        with bpy.context.temp_override(window=window, area=area, region=region):
            for engine in ('BLENDER_EEVEE', 'CYCLES'):
                scene.render.engine = engine
                for zoom in (0, 20):
                    space.region_3d.view_camera_zoom = zoom
                    area.tag_redraw()
                    bpy.ops.wm.redraw_timer(type='DRAW_WIN_SWAP', iterations=5)
                    path = out / f'{engine}-{zoom}.png'
                    bpy.ops.screen.screenshot(filepath=str(path))
                    image = bpy.data.images.load(str(path), check_existing=False)
                    # The center of the viewport is always inside the camera.
                    x = region.x + region.width // 2
                    y = region.y + region.height // 2
                    offset = (y * image.size[0] + x) * 4
                    values = list(image.pixels[offset:offset+4])
                    bpy.data.images.remove(image)
                    assert abs(values[0] - 0.4) < 0.015, ('Camera changed grid density', engine, zoom, values)
                    expected = 1 if engine == 'BLENDER_EEVEE' else 0
                    assert abs(values[1] - expected) < 0.015, ('Depth/normal availability', engine, values)
                    assert abs(values[2] - expected) < 0.015, ('Mask availability', engine, values)
                    records.append(dict(engine=engine, zoom=zoom, rgb=values[:3], columns=240))
        (out / 'validation.json').write_text(json.dumps(records, indent=2), encoding='utf-8')
        print('ALL_CAMERA_VIEWPORT_TESTS_PASSED', records, flush=True)
    except Exception:
        traceback.print_exc()
        sys.stdout.flush()
        sys.stderr.flush()
        import os
        os._exit(1)
    bpy.ops.wm.quit_blender()


bpy.app.timers.register(run, first_interval=3)
