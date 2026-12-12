"""Native Blender 5.2+ compositor graph for ASCII & Dither effects.

Evaluated identically by CPU and GPU compositors with zero per-frame Python hooks.
Static lazy evaluation skips inactive effect branches and disabled post-glow.
"""

import math

import bpy

from . import ascii_engine, dither, fonts, outlines

OWNER = 'ascii_render_owned'
SCHEMA = 11

# Group inputs driven from Scene.ascii_render.
# Tuple format: (Socket Name, Socket Type, Property Name, Driver Expression)
CONTROLS = (
    # Core & Effect Mode
    ('Enabled', 'NodeSocketFloat', 'enabled', 'value'),
    ('Strength', 'NodeSocketFloat', 'strength', 'value'),
    ('Is Dither', 'NodeSocketBool', 'effect_mode', 'value == 1'),

    # ASCII Grid & Typography
    ('Grid Mode', 'NodeSocketFloat', 'ascii_grid_mode', 'value'),
    ('Columns', 'NodeSocketFloat', 'ascii_columns', 'value'),
    ('Cell Pixels', 'NodeSocketFloat', 'ascii_cell_pixels', 'value'),
    ('Cell Aspect', 'NodeSocketFloat', 'ascii_cell_aspect', 'value'),
    ('Font Style', 'NodeSocketBool', 'ascii_font_style', 'value == 1'),
    ('Glyph Scale', 'NodeSocketFloat', 'ascii_glyph_scale', 'value'),
    ('Stroke Weight', 'NodeSocketFloat', 'ascii_stroke_weight', 'value'),
    ('Dynamic Size', 'NodeSocketFloat', 'ascii_dynamic_size', 'value'),

    # ASCII Color
    ('Color Mode', 'NodeSocketInt', 'ascii_color_mode', 'int(value)'),
    ('Foreground', 'NodeSocketColor', 'ascii_foreground', 'value'),
    ('Foreground Shadow', 'NodeSocketColor', 'ascii_foreground_shadow', 'value'),
    ('Background', 'NodeSocketColor', 'ascii_background', 'value'),
    ('Color Brightness', 'NodeSocketFloat', 'ascii_color_brightness', 'value'),
    ('Saturation', 'NodeSocketFloat', 'ascii_saturation', 'value'),
    ('Cell BG Tint', 'NodeSocketFloat', 'ascii_cell_bg_tint', 'value'),
    ('Terminal BG Dark', 'NodeSocketFloat', 'ascii_terminal_bg_dark', 'value'),
    ('Transparent', 'NodeSocketFloat', 'transparent_background', 'value'),

    # ASCII Tone, Depth & Outlines
    ('Exposure', 'NodeSocketFloat', 'ascii_exposure', 'value'),
    ('Contrast', 'NodeSocketFloat', 'ascii_contrast', 'value'),
    ('Gamma', 'NodeSocketFloat', 'ascii_gamma', 'value'),
    ('Invert', 'NodeSocketFloat', 'ascii_invert', 'value'),
    ('Shadow Cutoff', 'NodeSocketFloat', 'ascii_shadow_cutoff', 'value'),
    ('Tone Dither', 'NodeSocketFloat', 'ascii_tone_dither', 'value'),
    ('Detail Boost', 'NodeSocketFloat', 'ascii_detail', 'value'),
    ('Depth Fade', 'NodeSocketFloat', 'ascii_depth_fade', 'value'),
    ('Depth Range', 'NodeSocketFloat', 'ascii_depth_range', 'value'),
    ('Outlines', 'NodeSocketFloat', 'ascii_outlines', 'value'),
    ('Edge Sensitivity', 'NodeSocketFloat', 'ascii_edge_sensitivity', 'value'),
    ('Geometry Edges', 'NodeSocketFloat', 'ascii_geo_edges', 'value'),
    ('Outline Boost', 'NodeSocketFloat', 'ascii_outline_boost', 'value'),

    # Dither Pattern & Grid
    ('Dither Pattern', 'NodeSocketInt', 'dither_pattern', 'int(value)'),
    ('Dither Res Mode', 'NodeSocketFloat', 'dither_res_mode', 'value'),
    ('Dither Pixel Size', 'NodeSocketFloat', 'dither_pixel_size', 'value'),
    ('Dither Target Width', 'NodeSocketFloat', 'dither_target_width', 'value'),
    ('Dither Spread', 'NodeSocketFloat', 'dither_spread', 'value'),
    ('Dither Angle', 'NodeSocketFloat', 'dither_angle', 'value'),

    # Dither Color & Palette
    ('Dither Color Mode', 'NodeSocketInt', 'dither_color_mode', 'int(value)'),
    ('Dither Palette', 'NodeSocketFloat', 'dither_palette', 'value'),
    ('Dither Light', 'NodeSocketColor', 'dither_light_color', 'value'),
    ('Dither Mid', 'NodeSocketColor', 'dither_mid_color', 'value'),
    ('Dither Dark', 'NodeSocketColor', 'dither_dark_color', 'value'),
    ('Dither Levels', 'NodeSocketFloat', 'dither_levels', 'value'),
    ('Dither Saturation', 'NodeSocketFloat', 'dither_saturation', 'value'),
    ('Dither Brightness', 'NodeSocketFloat', 'dither_brightness', 'value'),

    # Dither Tone & Outlines
    ('Dither Exposure', 'NodeSocketFloat', 'dither_exposure', 'value'),
    ('Dither Contrast', 'NodeSocketFloat', 'dither_contrast', 'value'),
    ('Dither Gamma', 'NodeSocketFloat', 'dither_gamma', 'value'),
    ('Dither Invert', 'NodeSocketFloat', 'dither_invert', 'value'),
    ('Dither Outlines', 'NodeSocketFloat', 'dither_outlines', 'value'),
    ('Dither Edge Sensitivity', 'NodeSocketFloat', 'dither_edge_sensitivity', 'value'),
    ('Dither Geometry Edges', 'NodeSocketFloat', 'dither_geo_edges', 'value'),
    ('Dither Outline Color', 'NodeSocketColor', 'dither_outline_color', 'value'),

    # Shared Finish Polish
    ('Use Glow', 'NodeSocketBool', 'finish_glow', 'value > 0.001'),
    ('Finish Glow', 'NodeSocketFloat', 'finish_glow', 'value'),
    ('Finish Scanlines', 'NodeSocketFloat', 'finish_scanlines', 'value'),
    ('Finish Vignette', 'NodeSocketFloat', 'finish_vignette', 'value'),

    # Shared Scene Masking
    ('World Mode', 'NodeSocketFloat', 'world_mode', 'value'),
    ('Clean Silhouette', 'NodeSocketFloat', 'clean_silhouette', 'value'),
)


class Graph:
    """Ergonomic builder for Blender 5.2+ CompositorNodeTree graphs."""

    def __init__(self, tree):
        self.tree = tree
        self.count = 0

    def node(self, kind, label):
        node = self.tree.nodes.new(kind)
        node.label = label
        node.name = label
        node.location = ((self.count % 12) * 200, -(self.count // 12) * 190)
        self.count += 1
        return node

    def put(self, socket, value):
        if isinstance(value, bpy.types.NodeSocket):
            self.tree.links.new(value, socket)
        else:
            socket.default_value = value

    def math(self, operation, a, b=None, label=None, clamp=False):
        node = self.node('ShaderNodeMath', label or operation.title())
        node.operation = operation
        node.use_clamp = clamp
        self.put(node.inputs[0], a)
        if b is not None:
            self.put(node.inputs[1], b)
        return node.outputs[0]

    def xyz(self, x, y, z=1.0, label='Combine XYZ'):
        node = self.node('ShaderNodeCombineXYZ', label)
        for socket, value in zip(node.inputs, (x, y, z)):
            self.put(socket, value)
        return node.outputs[0]

    def separate(self, vector, label):
        node = self.node('ShaderNodeSeparateXYZ', label)
        self.put(node.inputs[0], vector)
        return node.outputs

    def mix(self, factor, a, b, color=False, label='Mix'):
        node = self.node('ShaderNodeMix', label)
        node.data_type = 'RGBA' if color else 'FLOAT'
        node.clamp_factor = True
        self.put(node.inputs[0], factor)
        self.put(node.inputs[6 if color else 2], a)
        self.put(node.inputs[7 if color else 3], b)
        return node.outputs[2 if color else 0]

    def sample(self, image, u, v, label, nearest=False):
        node = self.node('CompositorNodeMapUV', label)
        node.inputs['Interpolation'].default_value = 'Nearest' if nearest else 'Bilinear'
        node.inputs['Extension X'].default_value = 'Extend'
        node.inputs['Extension Y'].default_value = 'Extend'
        self.put(node.inputs['Image'], image)
        self.put(node.inputs['UV'], self.xyz(u, v, label=label + ' UV'))
        return node.outputs[0]

    def switch(self, condition, off, on, label, color=False):
        node = self.node('GeometryNodeSwitch', label)
        node.input_type = 'RGBA' if color else 'FLOAT'
        self.put(node.inputs['Switch'], condition)
        self.put(node.inputs['False'], off)
        self.put(node.inputs['True'], on)
        return node.outputs[0]

    def luminance(self, image, label):
        node = self.node('CompositorNodeRGBToBW', label)
        self.put(node.inputs[0], image)
        return node.outputs[0]


def _apply_finish(g, inputs, image, dimensions, uv):
    """Apply optional Bloom Glow, subtle CRT Scanlines, and cinematic Vignette."""
    # 1. Phosphor Bloom Glow (statically bypassed when Finish Glow == 0)
    glare = g.node('CompositorNodeGlare', 'Finish Bloom')
    glare.inputs['Type'].default_value = 'Bloom'
    glare.inputs['Quality'].default_value = 'Medium'
    glare.inputs['Threshold'].default_value = 0.42
    glare.inputs['Smoothness'].default_value = 0.25
    glare.inputs['Size'].default_value = 0.55
    g.put(glare.inputs['Image'], image)
    g.put(glare.inputs['Strength'], g.math('MULTIPLY', inputs['Finish Glow'], 0.85))
    glowed = g.switch(inputs['Use Glow'], image, glare.outputs['Image'], 'Finish glow switch', color=True)

    # Preserve original alpha after Glare
    src_a = g.node('CompositorNodeSeparateColor', 'Finish alpha preserve')
    g.put(src_a.inputs[0], image)

    # 2. Resolution-independent horizontal Scanlines (240 virtual CRT lines across height)
    wave = g.math('MULTIPLY', g.math('SUBTRACT', 1.0,
                  g.math('COSINE', g.math('MULTIPLY', uv[1], 240.0 * 2.0 * math.pi))), 0.5)
    scan_mult = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', inputs['Finish Scanlines'], g.math('MULTIPLY', wave, 0.28)))

    # 3. Cinematic Radial Vignette
    dx = g.math('MULTIPLY', g.math('SUBTRACT', uv[0], 0.5), 2.0)
    dy = g.math('MULTIPLY', g.math('SUBTRACT', uv[1], 0.5), 2.0)
    r = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', dx, dx), g.math('MULTIPLY', dy, dy)))
    vig_mr = g.node('ShaderNodeMapRange', 'Vignette curve')
    vig_mr.interpolation_type = 'SMOOTHSTEP'
    vig_mr.clamp = True
    g.put(vig_mr.inputs['Value'], r)
    g.put(vig_mr.inputs['From Min'], 0.42)
    g.put(vig_mr.inputs['From Max'], 1.25)
    g.put(vig_mr.inputs['To Min'], 0.0)
    g.put(vig_mr.inputs['To Max'], 1.0)
    vig_mult = g.math('SUBTRACT', 1.0, g.math('MULTIPLY', inputs['Finish Vignette'],
                                             g.math('MULTIPLY', vig_mr.outputs['Result'], 0.62)))

    total_mult = g.math('MULTIPLY', scan_mult, vig_mult)
    scaled = g.node('ShaderNodeVectorMath', 'Finish scale')
    scaled.operation = 'SCALE'
    g.put(scaled.inputs[0], glowed)
    g.put(scaled.inputs['Scale'], total_mult)

    out = g.node('CompositorNodeSetAlpha', 'Finish output alpha')
    out.inputs['Type'].default_value = 'Replace Alpha'
    g.put(out.inputs['Image'], scaled.outputs['Vector'])
    g.put(out.inputs['Alpha'], src_a.outputs['Alpha'])
    return out.outputs[0]


def build_effect(settings):
    """Build the complete ASCII & Dither CompositorNodeTree group."""
    tree = bpy.data.node_groups.new('ASCII Render • Effect', 'CompositorNodeTree')
    tree[OWNER] = True
    tree['ascii_schema'] = SCHEMA

    tree.interface.new_socket(name='Image', in_out='INPUT', socket_type='NodeSocketColor')
    for name, socket_type, _, _ in CONTROLS:
        tree.interface.new_socket(name=name, in_out='INPUT', socket_type=socket_type)
    tree.interface.new_socket(name='Object Mask', in_out='INPUT', socket_type='NodeSocketColor')
    tree.interface.new_socket(name='Use Object Mask', in_out='INPUT', socket_type='NodeSocketFloat')
    tree.interface.new_socket(name='Albedo', in_out='INPUT', socket_type='NodeSocketColor')
    tree.interface.new_socket(name='Depth', in_out='INPUT', socket_type='NodeSocketFloat')
    tree.interface.new_socket(name='Normal', in_out='INPUT', socket_type='NodeSocketVector')
    tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')

    g = Graph(tree)
    inputs = g.node('NodeGroupInput', 'Settings').outputs
    original = inputs['Image']

    info = g.node('CompositorNodeImageInfo', 'Image size')
    g.put(info.inputs[0], original)
    dimensions = g.separate(info.outputs['Dimensions'], 'Image dimensions')

    coords = g.node('CompositorNodeImageCoordinates', 'Image coordinates')
    g.put(coords.inputs[0], original)
    uv = g.separate(coords.outputs['Normalized'], 'Normalized coordinates')

    # --- Branch 0: Rebuilt ASCII Engine ---
    ramp = fonts.character_ramp(settings)
    ascii_out = ascii_engine.build_ascii(g, inputs, original, dimensions, (uv[0], uv[1]), ramp)

    # --- Branch 1: First-Class Dither Engine ---
    # Compute Dither virtual pixel size for outline sampling step
    dither_px_by_w = g.math('DIVIDE', dimensions[0], g.math('MAXIMUM', inputs['Dither Target Width'], 16.0))
    dither_step_px = g.math('MAXIMUM', g.mix(inputs['Dither Res Mode'], inputs['Dither Pixel Size'], dither_px_by_w), 1.0)
    dither_outline_mask = outlines.pixel_outlines(
        g, inputs, original, dimensions, (uv[0], uv[1]),
        dither_step_px, inputs['Dither Edge Sensitivity'], inputs['Dither Geometry Edges'],
    )
    dither_out = dither.build_dither(g, inputs, original, dimensions, (uv[0], uv[1]), dither_outline_mask)

    # Static lazy switch between ASCII (False) and Dither (True)
    effect_art = g.switch(inputs['Is Dither'], ascii_out, dither_out, 'ASCII or Dither effect', color=True)

    # Shared post-polish (Glow, Scanlines, Vignette)
    effect_art = _apply_finish(g, inputs, effect_art, dimensions, (uv[0], uv[1]))

    # --- Shared Scene Masking (Per-Object Exclusion & World Background Mode) ---
    channels = g.node('CompositorNodeSeparateColor', 'Object and world coverage')
    g.put(channels.inputs[0], inputs['Object Mask'])
    excluded = g.math('MULTIPLY', channels.outputs['Red'], 1.0, clamp=True)
    surface = g.math('MULTIPLY', channels.outputs['Green'], 1.0, clamp=True)

    world_effect = g.math('COMPARE', inputs['World Mode'], 0.0)
    world_solid = g.math('COMPARE', inputs['World Mode'], 2.0)
    world_transparent = g.math('COMPARE', inputs['World Mode'], 3.0)
    world_replaced = g.math('ADD', world_solid, world_transparent)

    solid_world_bg = g.switch(inputs['Is Dither'], inputs['Background'], inputs['Dither Dark'],
                              'Solid world color', color=True)
    world_color = g.mix(world_transparent, solid_world_bg, (0.0, 0.0, 0.0, 0.0),
                        color=True, label='World replacement')
    world_base = g.mix(surface, world_color, original, color=True, label='Preserve native surfaces')
    base = g.mix(world_replaced, original, world_base, color=True, label='Original or replaced world')

    coverage = g.mix(world_effect, surface, 1.0, label='Include world in effect')
    coverage = g.math('SUBTRACT', coverage, excluded, clamp=True)

    included = g.math('SUBTRACT', surface, excluded, clamp=True)
    edge_cov = g.math('GREATER_THAN', included, 0.01)
    coverage = g.mix(g.math('MULTIPLY', inputs['Clean Silhouette'], edge_cov),
                     coverage, 1.0, label='Clean silhouette edge')

    selective = g.mix(coverage, base, effect_art, color=True, label='Object and world selection')
    mask_avail = outlines.pass_available(g, inputs['Object Mask'], 'Mask image')
    selected_art = g.mix(g.math('MULTIPLY', inputs['Use Object Mask'], mask_avail),
                         effect_art, selective, color=True, label='Selective or full-frame')

    result = g.mix(g.math('MULTIPLY', inputs['Strength'], inputs['Enabled']),
                   original, selected_art, color=True, label='Effect strength')

    output = g.node('NodeGroupOutput', 'Effect output')
    g.put(output.inputs['Image'], result)
    return tree


def effect_node(scene):
    tree = scene.compositing_node_group
    if tree:
        return next((node for node in tree.nodes if node.get(OWNER) and node.type == 'GROUP'), None)
    return None


def bind_controls(node, scene):
    from .properties import enum_int_value
    settings = scene.ascii_render
    for name, socket_type, prop, expression in CONTROLS:
        socket = node.inputs[name]
        rna_prop = settings.bl_rna.properties[prop]
        if rna_prop.type == 'ENUM':
            value = enum_int_value(settings, prop)
        else:
            value = getattr(settings, prop)
        if socket_type == 'NodeSocketBool':
            socket.default_value = bool(eval(expression, {'__builtins__': {}}, {'value': value}))
        elif socket_type == 'NodeSocketInt':
            socket.default_value = int(value)
        else:
            socket.default_value = value

        components = range(4) if socket_type == 'NodeSocketColor' else (None,)
        for component in components:
            fcurve = (socket.driver_add('default_value') if component is None
                      else socket.driver_add('default_value', component))
            driver = fcurve.driver
            driver.type = 'SCRIPTED'
            for old_var in list(driver.variables):
                driver.variables.remove(old_var)
            var = driver.variables.new()
            var.name = 'value'
            var.type = 'SINGLE_PROP'
            target = var.targets[0]
            target.id_type = 'SCENE'
            target.id = scene
            target.data_path = f'ascii_render.{prop}' + ('' if component is None else f'[{component}]')
            driver.expression = expression


def freeze_controls(node):
    """Keep the native effect usable when this extension is disabled."""
    for name, socket_type, _, _ in CONTROLS:
        socket = node.inputs.get(name)
        if socket is None:
            continue
        value = tuple(socket.default_value) if socket_type == 'NodeSocketColor' else socket.default_value
        socket.driver_remove('default_value')
        socket.default_value = value


def upgrade(scene):
    node = effect_node(scene)
    if node is None or node.node_tree.get('ascii_schema', 0) >= SCHEMA:
        return
    old = node.node_tree
    tree = scene.compositing_node_group
    controls = {name for name, _, _, _ in CONTROLS}
    links = [(socket.name, socket.links[0].from_socket) for socket in node.inputs
             if socket.is_linked and socket.name not in controls]
    destinations = [(socket.name, link.to_socket) for socket in node.outputs for link in socket.links]
    if not destinations:
        output = next((n for n in tree.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output), None)
        image = next((s for s in output.inputs if s.type == 'RGBA'), None) if output else None
        if image is not None and not image.is_linked:
            destinations.append(('Image', image))
    freeze_controls(node)
    # Remove any legacy drivers left from older schema inputs
    for socket in node.inputs:
        try:
            socket.driver_remove('default_value')
        except Exception:
            pass
    node.node_tree = build_effect(scene.ascii_render)
    for socket in node.inputs:
        for link in list(socket.links):
            tree.links.remove(link)
    for name, source in links:
        if name in node.inputs:
            tree.links.new(source, node.inputs[name])
    for name, target in destinations:
        if name in node.outputs:
            tree.links.new(node.outputs[name], target)
    bind_controls(node, scene)
    if old.users == 0:
        images = list(dict.fromkeys(n.image for n in old.nodes if n.type == 'IMAGE' and n.image))
        bpy.data.node_groups.remove(old)
        for img in images:
            if img.users == 0 and img.get(OWNER):
                bpy.data.images.remove(img)


def install(scene):
    existing = effect_node(scene)
    if existing:
        upgrade(scene)
        from .coverage import sync_scene
        sync_scene(scene)
        return existing

    tree = scene.compositing_node_group
    if tree is None:
        tree = bpy.data.node_groups.new(f'{scene.name} • Compositor', 'CompositorNodeTree')
        tree.interface.new_socket(name='Image', in_out='OUTPUT', socket_type='NodeSocketColor')
        scene.compositing_node_group = tree
        source = tree.nodes.new('CompositorNodeRLayers')
        source.location = (0, 0)
        output = tree.nodes.new('NodeGroupOutput')
        output.location = (600, 0)
        tree.links.new(source.outputs['Image'], output.inputs['Image'])
    elif tree.library:
        raise RuntimeError('Make the scene compositor local before adding ASCII & Dither Render')
    elif tree.users > 1:
        tree = tree.copy()
        scene.compositing_node_group = tree

    output = next((n for n in tree.nodes if n.type == 'GROUP_OUTPUT' and n.is_active_output), None)
    if output is None:
        raise RuntimeError('The scene compositor needs an active Group Output node')
    image_input = next((s for s in output.inputs if s.type == 'RGBA'), None)
    if image_input is None:
        raise RuntimeError('The compositor Group Output needs a Color image socket')

    original_source = image_input.links[0].from_socket if image_input.is_linked else None
    effect = build_effect(scene.ascii_render)
    node = tree.nodes.new('CompositorNodeGroup')
    node.node_tree = effect
    node.name = 'ASCII & Dither Render'
    node.label = 'ASCII & Dither Render'
    node[OWNER] = True
    node.use_custom_color = True
    node.color = (0.10, 0.28, 0.24)
    node.location = (output.location.x - 260, output.location.y)
    node.width = 230

    try:
        bind_controls(node, scene)
        if original_source:
            tree.links.new(original_source, node.inputs['Image'])
            for viewer in tree.nodes:
                if (viewer.type == 'VIEWER' and viewer.inputs[0].is_linked
                        and viewer.inputs[0].links[0].from_socket == original_source):
                    tree.links.new(node.outputs['Image'], viewer.inputs[0])
        else:
            node.inputs['Image'].default_value = tuple(image_input.default_value)
        tree.links.new(node.outputs['Image'], image_input)
    except Exception:
        tree.nodes.remove(node)
        bpy.data.node_groups.remove(effect)
        raise

    scene.render.use_compositing = True
    from .coverage import sync_scene
    sync_scene(scene)
    return node


def refresh_atlas(scene):
    """Update SDF and Pixel glyph atlases in place when the character ramp changes."""
    node = effect_node(scene)
    if node is None:
        return
    if node.node_tree.get('ascii_schema', 0) < SCHEMA:
        upgrade(scene)
        node = effect_node(scene)
    ramp = fonts.character_ramp(scene.ascii_render)
    n_fill = len(ramp)
    n_total = n_fill + 4
    tree = node.node_tree

    old_images = list(dict.fromkeys(
        tree.nodes[name].image for name in ('SDF Glyph Atlas', 'Pixel Glyph Atlas')
        if name in tree.nodes and tree.nodes[name].image))

    sdf_img, pix_img = fonts.atlases_for(ramp)
    tree.nodes['SDF Glyph Atlas'].image = sdf_img
    tree.nodes['Pixel Glyph Atlas'].image = pix_img
    tree.nodes['Fill ramp scale'].inputs[1].default_value = float(n_fill - 1)
    tree.nodes['Last fill index'].inputs[1].default_value = float(n_fill - 1)
    tree.nodes['Contour atlas offset'].inputs[1].default_value = float(n_fill)
    tree.nodes['Atlas U'].inputs[1].default_value = float(n_total)

    for old in old_images:
        if old.users == 0 and old.get(OWNER):
            bpy.data.images.remove(old)


def remove(scene):
    from .viewport import restore
    restore(scene)
    node = effect_node(scene)
    if node is None:
        return
    tree = scene.compositing_node_group
    source = node.inputs['Image'].links[0].from_socket if node.inputs['Image'].is_linked else None
    value = tuple(node.inputs['Image'].default_value)
    destinations = [link.to_socket for link in node.outputs['Image'].links]
    effect = node.node_tree

    for socket in node.inputs:
        try:
            socket.driver_remove('default_value')
        except Exception:
            pass
    tree.nodes.remove(node)

    from .coverage import OWNED, cleanup_unused
    for helper in list(tree.nodes):
        if helper.get(OWNED) == 'source':
            tree.nodes.remove(helper)

    for socket in destinations:
        if source:
            tree.links.new(source, socket)
        else:
            socket.default_value = value

    if effect.users == 0:
        images = list(dict.fromkeys(n.image for n in effect.nodes if n.type == 'IMAGE' and n.image))
        bpy.data.node_groups.remove(effect)
        for image in images:
            if image.users == 0 and image.get(OWNER):
                bpy.data.images.remove(image)
    cleanup_unused()
