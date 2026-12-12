"""Build a volumetric, sculptural PS1-style 3D Courtyard scene and render all effects.

Designed specifically to showcase rich 3D form, chiaroscuro shading gradients,
depth layering, and crisp low-poly PS1 silhouettes in both ASCII and Dither modes.

Usage:
    blender --background --factory-startup --python-exit-code 1 --python tools/make_ps1_scene.py
    blender --background --factory-startup --python-exit-code 1 --python tools/make_ps1_scene.py -- --check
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

DOCS_IMG = ROOT / 'docs' / 'images'
EXAMPLES = ROOT / 'examples'
DOCS_IMG.mkdir(parents=True, exist_ok=True)
EXAMPLES.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Crisp Low-Res PS1 Nearest-Neighbor Procedural Textures (100% self-contained)
# ---------------------------------------------------------------------------
def _make_pixel_image(name, arr_rgb):
    """Store sRGB pixel values directly (Blender decodes sRGB->linear automatically)."""
    h, w, _ = arr_rgb.shape
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = np.clip(arr_rgb, 0.0, 1.0)
    img = bpy.data.images.new(name, width=w, height=h, alpha=False)
    img.colorspace_settings.name = 'sRGB'
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    img.pack()
    return img


def _tex_stone_tiles():
    """Weathered PS1 plaza flagstones with subtle mossy crevices."""
    rng = np.random.default_rng(11)
    h, w = 64, 64
    arr = np.full((h, w, 3), [0.34, 0.36, 0.40], dtype=np.float32)
    for row in range(4):
        for col in range(4):
            y0, x0 = row * 16, col * 16
            tint = rng.uniform(0.86, 1.12)
            tile = np.array([0.36, 0.38, 0.42], dtype=np.float32) * tint
            tile[1] *= rng.uniform(0.96, 1.06)
            arr[y0 + 1:y0 + 15, x0 + 1:x0 + 15] = tile
    grain = rng.uniform(0.90, 1.10, (h, w, 1)).astype(np.float32)
    arr *= grain
    for i in range(0, 64, 16):
        arr[i, :] *= 0.48
        arr[:, i] *= 0.48
        arr[(i + 1) % 64, :] *= 1.12
        arr[:, (i + 1) % 64] *= 1.12
    return _make_pixel_image('PS1_PlazaStone', np.clip(arr, 0.0, 1.0))


def _tex_carved_stone():
    """Mottled low-res PS1 marble/limestone for columns and arches."""
    rng = np.random.default_rng(23)
    h, w = 64, 64
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    vein = 0.5 + 0.5 * np.sin(xx * 0.25 + np.sin(yy * 0.18) * 2.2)
    base = np.array([0.56, 0.54, 0.50], dtype=np.float32)
    arr = base[None, None, :] * (0.86 + 0.18 * vein[:, :, None])
    arr *= rng.uniform(0.90, 1.10, (h, w, 1)).astype(np.float32)
    # Subtle horizontal masonry courses
    for y in (0, 21, 42):
        arr[y, :] *= 0.65
    return _make_pixel_image('PS1_CarvedStone', np.clip(arr, 0.0, 1.0))


def _tex_patina_bronze():
    """Low-res verdigris bronze for the centerpiece monument bust."""
    rng = np.random.default_rng(37)
    h, w = 64, 64
    yy, xx = np.mgrid[:h, :w].astype(np.float32)
    patina = 0.5 + 0.5 * np.cos(xx * 0.22 + yy * 0.16)
    bronze = np.array([0.32, 0.74, 0.62], dtype=np.float32)
    warm = np.array([0.56, 0.78, 0.54], dtype=np.float32)
    arr = bronze[None, None, :] * (1.0 - 0.35 * patina[:, :, None]) + warm[None, None, :] * (0.35 * patina[:, :, None])
    arr *= rng.uniform(0.88, 1.12, (h, w, 1)).astype(np.float32)
    return _make_pixel_image('PS1_PatinaBronze', np.clip(arr, 0.0, 1.0))


def _tex_terracotta():
    """Warm weathered PS1 terracotta/rust texture for urns & crates."""
    rng = np.random.default_rng(51)
    h, w = 32, 32
    arr = np.full((h, w, 3), [0.74, 0.36, 0.22], dtype=np.float32)
    for y in range(h):
        band = 0.90 + 0.16 * math.sin(y * 0.4)
        arr[y, :] *= band
    arr *= rng.uniform(0.88, 1.12, (h, w, 1)).astype(np.float32)
    return _make_pixel_image('PS1_Terracotta', np.clip(arr, 0.0, 1.0))


def _tex_crate():
    rng = np.random.default_rng(77)
    h, w = 32, 32
    arr = np.full((h, w, 3), [0.66, 0.46, 0.26], dtype=np.float32)
    arr *= rng.uniform(0.88, 1.12, (h, w, 1)).astype(np.float32)
    for y in (0, 8, 16, 24):
        arr[y, :] *= 0.48
    frame = np.array([0.48, 0.31, 0.17], dtype=np.float32)
    arr[:3, :] = frame
    arr[-3:, :] = frame
    arr[:, :3] = frame
    arr[:, -3:] = frame
    for i in range(3, 29):
        arr[i, np.clip(i, 3, 28)] = frame
        arr[i, np.clip(i - 1, 3, 28)] = frame
    return _make_pixel_image('PS1_Crate', np.clip(arr, 0.0, 1.0))


def _tex_crt():
    h, w = 32, 40
    arr = np.full((h, w, 3), [0.03, 0.12, 0.10], dtype=np.float32)
    arr[1, 1:-1] = [0.22, 0.85, 0.65]
    arr[-2, 1:-1] = [0.22, 0.85, 0.65]
    arr[1:-1, 1] = [0.22, 0.85, 0.65]
    arr[1:-1, -2] = [0.22, 0.85, 0.65]
    for r, ln in ((23, 22), (19, 16), (15, 26), (11, 18)):
        arr[r:r + 2, 4:4 + ln] = [0.35, 0.96, 0.72]
    yy, xx = np.mgrid[:h, :w]
    d = np.hypot(xx - 30, yy - 10)
    arr[(d > 4.0) & (d < 5.5)] = [0.30, 0.92, 0.98]
    return _make_pixel_image('PS1_CRTFace', np.clip(arr, 0.0, 1.0))


# ---------------------------------------------------------------------------
# Material & Geometry Helpers
# ---------------------------------------------------------------------------
def _mat_solid(name, color, roughness=0.55, metallic=0.0, emission=None, emission_strength=0.0):
    mat = bpy.data.materials.new(name)
    bsdf = mat.node_tree.nodes['Principled BSDF']
    bsdf.inputs['Base Color'].default_value = (*color, 1.0)
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic
    if emission is not None and emission_strength > 0:
        bsdf.inputs['Emission Color'].default_value = (*emission, 1.0)
        bsdf.inputs['Emission Strength'].default_value = emission_strength
    return mat


def _mat_tex(name, image, roughness=0.58, metallic=0.0, scale=(1.0, 1.0, 1.0),
             emission_strength=0.0, use_box=False):
    mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    bsdf = nt.nodes['Principled BSDF']
    bsdf.inputs['Roughness'].default_value = roughness
    bsdf.inputs['Metallic'].default_value = metallic

    tex = nt.nodes.new('ShaderNodeTexImage')
    tex.image = image
    tex.interpolation = 'Closest'  # Authentic crisp PS1 nearest-neighbor pixels
    if use_box:
        tex.projection = 'BOX'
        tex.projection_blend = 0.0

    coord = nt.nodes.new('ShaderNodeTexCoord')
    mapping = nt.nodes.new('ShaderNodeMapping')
    mapping.inputs['Scale'].default_value = scale
    nt.links.new(coord.outputs['Generated' if use_box else 'UV'], mapping.inputs['Vector'])
    nt.links.new(mapping.outputs['Vector'], tex.inputs['Vector'])
    nt.links.new(tex.outputs['Color'], bsdf.inputs['Base Color'])

    if emission_strength > 0:
        nt.links.new(tex.outputs['Color'], bsdf.inputs['Emission Color'])
        bsdf.inputs['Emission Strength'].default_value = emission_strength
    return mat


def _aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat('-Z', 'Y').to_euler()


def _box(name, loc, size, mat, rot=(0, 0, 0), bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    obj.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        mod = obj.modifiers.new('Bevel', 'BEVEL')
        mod.width = bevel
        mod.segments = 1
    obj.data.materials.append(mat)
    return obj


def _cyl(name, loc, radius, depth, verts, mat, rot=(0, 0, 0), smooth=False):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth,
                                        location=loc, rotation=rot)
    obj = bpy.context.active_object
    obj.name = name
    if smooth:
        for p in obj.data.polygons:
            p.use_smooth = True
    obj.data.materials.append(mat)
    return obj


def _add_column(name, x, y, height, mat_stone):
    """Low-poly PS1 classical fluted column with stepped plinth & capital."""
    _box(f'{name}_Base1', (x, y, 0.14), (1.05, 1.05, 0.28), mat_stone, bevel=0.03)
    _cyl(f'{name}_Base2', (x, y, 0.36), 0.44, 0.18, 12, mat_stone)
    _cyl(f'{name}_Shaft', (x, y, 0.45 + height * 0.5), 0.34, height, 12, mat_stone, smooth=True)
    _cyl(f'{name}_Neck', (x, y, 0.45 + height + 0.10), 0.44, 0.20, 12, mat_stone)
    _box(f'{name}_Cap', (x, y, 0.45 + height + 0.30), (1.08, 1.08, 0.22), mat_stone, bevel=0.03)


# ---------------------------------------------------------------------------
# Scene Assembly: PS1 Moonlight Sanctuary Courtyard
# ---------------------------------------------------------------------------
def build_ps1_scene():
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = 16
    scene.cycles.use_denoising = True
    scene.render.resolution_x = 1120
    scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.compositor_device = 'CPU'
    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'

    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete(use_global=False)

    # Rich dark twilight sky (keeps strong contrast without flattening highlights)
    world = scene.world
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.012, 0.020, 0.048, 1.0)
    bg.inputs['Strength'].default_value = 0.65

    # Materials (restrained, tactile PS1 roughness & rich color separation)
    m_plaza = _mat_tex('PlazaStone', _tex_stone_tiles(), roughness=0.55, scale=(5.0, 5.0, 1.0), use_box=True)
    m_stone = _mat_tex('CarvedStone', _tex_carved_stone(), roughness=0.62, scale=(2.5, 2.5, 2.5), use_box=True)
    m_bronze = _mat_tex('PatinaBronze', _tex_patina_bronze(), roughness=0.32, metallic=0.25,
                        scale=(2.0, 2.0, 2.0), use_box=True)
    m_terra = _mat_tex('Terracotta', _tex_terracotta(), roughness=0.45, scale=(2.0, 2.0, 2.0), use_box=True)
    m_crate = _mat_tex('CrateWood', _tex_crate(), roughness=0.72)
    m_gold = _mat_solid('RelicGold', (0.94, 0.68, 0.22), roughness=0.25, metallic=0.65)
    m_orb = _mat_solid('MysticOrb', (0.94, 0.34, 0.16), roughness=0.26, metallic=0.18)
    m_iron = _mat_solid('WroughtIron', (0.14, 0.16, 0.20), roughness=0.42, metallic=0.65)
    m_lantern = _mat_solid('LanternFlame', (1.0, 0.72, 0.32), roughness=0.2,
                           emission=(1.0, 0.72, 0.30), emission_strength=4.2)
    m_crt_case = _mat_solid('CRTCase', (0.62, 0.58, 0.50), roughness=0.48)
    m_crt_face = _mat_tex('CRTFace', _tex_crt(), roughness=0.18, emission_strength=1.4)
    m_foliage = _mat_solid('LowPolyPine', (0.12, 0.38, 0.24), roughness=0.75)
    m_trunk = _mat_solid('PineTrunk', (0.28, 0.18, 0.12), roughness=0.85)
    m_moon = _mat_solid('PS1Moon', (0.95, 0.90, 0.76), roughness=0.3,
                        emission=(0.95, 0.90, 0.76), emission_strength=1.8)

    # 1. Courtyard Flagstone Plaza & Stepped Central Dais
    _box('PlazaFloor', (0.0, 1.5, -0.15), (18.0, 16.0, 0.30), m_plaza)
    # Octagonal stepped stone platform for the centerpiece monument
    _cyl('DaisStep1', (0.0, 0.6, 0.12), 2.15, 0.24, 8, m_stone)
    _cyl('DaisStep2', (0.0, 0.6, 0.34), 1.65, 0.20, 8, m_stone)
    _cyl('PedestalShaft', (0.0, 0.6, 0.92), 0.72, 0.96, 8, m_stone)
    _cyl('PedestalCap', (0.0, 0.6, 1.48), 0.88, 0.18, 8, m_stone)

    # 2. CENTERPIECE HERO: Sculptural Low-Poly Patina-Bronze Bust (Suzanne) + Floating Gold Halo Ring
    # (tagged for Selective Object Masking showcase!)
    hero_parts = []
    bpy.ops.mesh.primitive_monkey_add(size=1.55, location=(0.0, 0.55, 2.28),
                                      rotation=(math.radians(6), 0, math.radians(-24)))
    bust = bpy.context.active_object
    bust.name = 'MonumentBust'
    sub = bust.modifiers.new('LowPolySmooth', 'SUBSURF')
    sub.levels = sub.render_levels = 1  # Crisp faceted PS1 sculptural look!
    for p in bust.data.polygons:
        p.use_smooth = True
    bust.data.materials.append(m_bronze)
    hero_parts.append(bust)

    # Floating low-poly Relic Halo Torus framing the statue!
    bpy.ops.mesh.primitive_torus_add(
        location=(0.0, 0.92, 2.45),
        rotation=(math.radians(82), math.radians(-12), math.radians(-18)),
        major_radius=1.22, minor_radius=0.11,
        major_segments=24, minor_segments=10,
    )
    halo = bpy.context.active_object
    halo.name = 'RelicHalo'
    for p in halo.data.polygons:
        p.use_smooth = True
    halo.data.materials.append(m_gold)
    hero_parts.append(halo)

    # 3. Left Foreground (angled 3/4): Low-Poly Wooden Crates + Chunky 90s CRT Monitor!
    _box('CrateMain', (-2.45, -0.55, 0.44), (0.96, 0.96, 0.88), m_crate,
         rot=(0, 0, math.radians(28)), bevel=0.025)
    _box('CrateSmall', (-3.25, 0.25, 0.34), (0.72, 0.72, 0.68), m_crate,
         rot=(0, 0, math.radians(-15)), bevel=0.02)

    crt_ang = math.radians(32)
    cx, cy = -2.42, -0.52
    _box('CRTBase', (cx, cy, 0.94), (0.46, 0.42, 0.12), m_crt_case, rot=(0, 0, crt_ang))
    _box('CRTBody', (cx, cy, 1.30), (0.78, 0.46, 0.62), m_crt_case, rot=(0, 0, crt_ang), bevel=0.035)
    _box('CRTBack', (cx - 0.26 * math.sin(crt_ang), cy + 0.26 * math.cos(crt_ang), 1.30),
         (0.52, 0.38, 0.44), m_crt_case, rot=(0, 0, crt_ang), bevel=0.03)
    bpy.ops.mesh.primitive_plane_add(
        size=1.0,
        location=(cx + 0.235 * math.sin(crt_ang), cy - 0.235 * math.cos(crt_ang), 1.32),
        rotation=(math.radians(90), 0, crt_ang),
    )
    scr = bpy.context.active_object
    scr.name = 'CRTScreen'
    scr.scale = (0.60, 0.44, 1.0)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    scr.data.materials.append(m_crt_face)

    # 4. Right Foreground: Sculpted Terracotta Amphora/Urn + Glowing Coral Relic Sphere on Pedestal!
    _cyl('RightPlinth', (2.35, -0.45, 0.42), 0.56, 0.84, 8, m_stone)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=10, radius=0.52,
                                         location=(2.35, -0.45, 1.36))
    orb = bpy.context.active_object
    orb.name = 'CoralSphere'
    for p in orb.data.polygons:
        p.use_smooth = True
    orb.data.materials.append(m_orb)
    hero_parts.append(orb)

    # Low-poly terracotta barrel/urn beside right plinth
    _cyl('TerraUrnBase', (3.20, 0.35, 0.45), 0.38, 0.90, 10, m_terra, smooth=True)
    _cyl('TerraUrnRim', (3.20, 0.35, 0.94), 0.43, 0.12, 10, m_terra, smooth=True)

    # 5. Architectural Depth Layer: Low-Poly Classical Colonade & Lintels (incredible cylindrical shading!)
    _add_column('ColLeftFront', -3.4, 2.8, 3.3, m_stone)
    _add_column('ColLeftBack', -1.8, 4.4, 3.3, m_stone)
    _add_column('ColRightBack', 1.8, 4.4, 3.3, m_stone)
    _add_column('ColRightFront', 3.4, 2.8, 3.3, m_stone)
    # Stone beam lintel across back two columns
    _box('ArchLintel', (0.0, 4.4, 4.35), (4.8, 0.95, 0.55), m_stone, bevel=0.04)
    # Low perimeter courtyard wall
    _box('CourtyardWallL', (-4.2, 3.6, 0.65), (2.2, 0.55, 1.30), m_stone,
         rot=(0, 0, math.radians(-38)), bevel=0.03)
    _box('CourtyardWallR', (4.2, 3.6, 0.65), (2.2, 0.55, 1.30), m_stone,
         rot=(0, 0, math.radians(38)), bevel=0.03)

    # 6. Classic PS1 Iron Street Lantern (left-midground) + Stylized Low-Poly Pine Tree (right-back)
    _cyl('LanternPost', (-3.15, 0.95, 1.65), 0.08, 3.30, 8, m_iron)
    _cyl('LanternBase', (-3.15, 0.95, 0.25), 0.18, 0.50, 8, m_iron)
    _box('LanternArm', (-2.65, 0.95, 3.15), (1.05, 0.09, 0.09), m_iron)
    _cyl('LanternCap', (-2.15, 0.95, 3.05), 0.26, 0.12, 6, m_iron)
    _cyl('LanternGlass', (-2.15, 0.95, 2.84), 0.18, 0.32, 6, m_lantern)

    # Low-poly terraced PS1 Pine Tree in right background
    _cyl('PineTrunk', (4.6, 5.2, 1.2), 0.22, 2.4, 7, m_trunk)
    for tier_z, tier_r, tier_h in ((2.1, 1.45, 1.6), (3.1, 1.15, 1.5), (4.0, 0.80, 1.3)):
        bpy.ops.mesh.primitive_cone_add(vertices=7, radius1=tier_r, radius2=0.08, depth=tier_h,
                                        location=(4.6, 5.2, tier_z))
        cone = bpy.context.active_object
        cone.name = f'PineTier_{tier_z}'
        cone.data.materials.append(m_foliage)

    # Subtle textured low-poly Moon in upper-left/right twilight sky (cleanly framed!)
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.72, location=(4.2, 13.5, 4.9))
    moon = bpy.context.active_object
    moon.name = 'PS1Moon'
    moon.data.materials.append(m_moon)

    # 7. Chiaroscuro 3/4 Sculptural Lighting (THE SECRET TO BREATHTAKING ASCII VOLUME!)
    def add_spot(name, loc, target, energy, color, spot_deg=68, blend=0.45, radius=0.35):
        data = bpy.data.lights.new(name, type='SPOT')
        data.energy = energy
        data.color = color
        data.spot_size = math.radians(spot_deg)
        data.spot_blend = blend
        data.shadow_soft_size = radius
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = loc
        _aim(obj, target)

    def add_area(name, loc, target, energy, color, size=2.4):
        data = bpy.data.lights.new(name, type='AREA')
        data.energy = energy
        data.color = color
        data.size = size
        obj = bpy.data.objects.new(name, data)
        scene.collection.objects.link(obj)
        obj.location = loc
        _aim(obj, target)

    # Strong warm amber 3/4 side key light from left-front (carves deep volume across bust, columns, sphere & crates!)
    add_spot('WarmKeyLight', (-4.6, -3.4, 4.8), (0.2, 0.8, 1.4),
             energy=1850, color=(1.0, 0.80, 0.52), spot_deg=86, blend=0.52, radius=0.45)
    # Cool moonlight rim from back-right (separates dark sides & silhouettes cleanly!)
    add_area('CoolMoonRim', (5.4, 3.8, 5.2), (-0.4, 0.5, 1.5),
             energy=480, color=(0.38, 0.68, 1.0), size=3.2)
    # Gentle low shadow-fill from right-front so shadowed sides keep rich readable mid-dark tone
    add_area('SoftBounceFill', (4.5, -4.5, 1.8), (-0.5, 1.0, 1.4),
             energy=95, color=(0.50, 0.68, 1.0), size=4.0)

    # 8. Dramatic 3/4 Camera Perspective
    cam_data = bpy.data.cameras.new('Camera')
    cam_data.lens = 34
    cam = bpy.data.objects.new('Camera', cam_data)
    scene.collection.objects.link(cam)
    cam.location = (0.45, -6.45, 2.45)
    _aim(cam, (-0.05, 1.15, 1.62))
    scene.camera = cam

    return scene, hero_parts


def main():
    check_only = '--check' in sys.argv
    ascii_render.register()
    scene, hero_parts = build_ps1_scene()

    # 1. Clean original PS1 render
    scene.render.filepath = str(DOCS_IMG / 'ps1-original.png')
    bpy.ops.render.render(write_still=True)
    print('SAVED ps1-original.png')

    # 2. Install ASCII & Dither 2.1.0 effect
    bpy.ops.ascii_render.setup()

    if check_only:
        for preset, fname in (('ASCII_CINEMATIC', 'ps1-ascii-cinematic.png'),
                              ('ASCII_FULLCOLOR', 'ps1-ascii-fullcolor.png'),
                              ('DITHER_PS1', 'ps1-dither-ps1.png')):
            bpy.ops.ascii_render.preset(preset=preset)
            scene.ascii_render.world_mode = 'EFFECT'
            scene.render.filepath = str(DOCS_IMG / fname)
            bpy.ops.render.render(write_still=True)
            print('CHECK SAVED', fname)
        return

    # Save self-contained demo .blend (defaulting to Retro PS1 Dither!)
    bpy.ops.ascii_render.preset(preset='DITHER_PS1')
    scene.ascii_render.world_mode = 'EFFECT'
    bpy.ops.wm.save_as_mainfile(filepath=str(EXAMPLES / 'ps1_alley.blend'))
    print('SAVED examples/ps1_alley.blend')

    # Render all 6 ASCII presets
    ascii_jobs = (
        ('ASCII_CINEMATIC', 'ps1-ascii-cinematic.png', {}),
        ('ASCII_TERMINAL', 'ps1-ascii-terminal.png', {}),
        ('ASCII_EDITORIAL', 'ps1-ascii-ink.png', {}),
        ('ASCII_FULLCOLOR', 'ps1-ascii-fullcolor.png', {}),
        ('ASCII_DOTS', 'ps1-ascii-dots.png', {}),
        ('ASCII_BLUEPRINT', 'ps1-ascii-blueprint.png', {}),
    )
    for preset, filename, overrides in ascii_jobs:
        bpy.ops.ascii_render.preset(preset=preset)
        scene.ascii_render.world_mode = 'EFFECT'
        for k, v in overrides.items():
            setattr(scene.ascii_render, k, v)
        scene.render.filepath = str(DOCS_IMG / filename)
        bpy.ops.render.render(write_still=True)
        print('SAVED', filename)

    # Render all 6 Dither presets + Engraving Lines Tinted Luma
    dither_jobs = (
        ('DITHER_PS1', 'ps1-dither-ps1.png', {}),
        ('DITHER_OBRA', 'ps1-dither-obra.png', {}),
        ('DITHER_BLUENOISE', 'ps1-dither-bluenoise.png', {}),
        ('DITHER_GAMEBOY', 'ps1-dither-gameboy.png', {}),
        ('DITHER_RISO', 'ps1-dither-riso.png', {}),
        ('DITHER_CYBER', 'ps1-dither-cyber.png', {}),
        ('DITHER_RISO', 'ps1-dither-lines.png', dict(
            dither_pattern='LINES',
            dither_color_mode='TINTED',
            dither_target_width=460,
            dither_levels=5,
            dither_angle=math.radians(35.0),
            dither_dark_color=(0.010, 0.012, 0.022, 1.0),
            dither_outline_color=(0.008, 0.010, 0.018, 1.0),
        )),
    )
    for preset, filename, overrides in dither_jobs:
        bpy.ops.ascii_render.preset(preset=preset)
        scene.ascii_render.world_mode = 'EFFECT'
        for k, v in overrides.items():
            setattr(scene.ascii_render, k, v)
        scene.render.filepath = str(DOCS_IMG / filename)
        bpy.ops.render.render(write_still=True)
        print('SAVED', filename)

    # Selective Object Masking showcase: keep Monument Bust, Gold Halo & Coral Sphere in original 3D
    # while the entire stone courtyard, columns, lantern, CRT, and night sky are rendered in Obra 1-Bit Dither!
    bpy.ops.ascii_render.preset(preset='DITHER_OBRA')
    scene.ascii_render.world_mode = 'EFFECT'
    for obj in hero_parts:
        obj.ascii_render_enabled = False
    scene.render.filepath = str(DOCS_IMG / 'ps1-selective.png')
    bpy.ops.render.render(write_still=True)
    print('SAVED ps1-selective.png')

    print('PS1_ALL_RENDERS_COMPLETE')


if __name__ == '__main__':
    main()
