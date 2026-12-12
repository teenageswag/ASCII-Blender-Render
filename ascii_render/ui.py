"""Clean, contextual, artist-friendly UI panels for ASCII & Dither Render 2.0."""

import bpy

from .compositor import effect_node
from .coverage import needs_geometry, needs_mask
from .fonts import is_supported_char


def _section(layout, identifier, title, *, closed=False, icon='NONE'):
    header, body = layout.panel(identifier, default_closed=closed)
    header.label(text=title, icon=icon)
    return body


def _draw_preset_grid(layout, rows):
    col = layout.column(align=True)
    for pair in rows:
        row = col.row(align=True)
        for key, label in pair:
            row.operator('ascii_render.preset', text=label).preset = key


def _draw_ascii_sections(layout, context, settings):
    # 1. Style & Grid
    box = _section(layout, 'ascii2_style', 'Style & Grid', icon='FONT_DATA')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'ascii_font_style', expand=True)
        box.prop(settings, 'ascii_charset')
        if settings.ascii_charset == 'CUSTOM':
            box.prop(settings, 'ascii_custom_chars', text='Ramp')
            box.prop(settings, 'ascii_sort_density')
            if not any(is_supported_char(c) for c in settings.ascii_custom_chars):
                box.label(text='Empty ramp: using Editorial set.', icon='INFO')

        box.separator(factor=0.5)
        box.prop(settings, 'ascii_grid_mode')
        if settings.ascii_grid_mode == 'COLUMNS':
            box.prop(settings, 'ascii_columns')
        else:
            box.prop(settings, 'ascii_cell_pixels')
        box.prop(settings, 'ascii_cell_aspect')

        box.separator(factor=0.5)
        box.prop(settings, 'ascii_glyph_scale', slider=True)
        if settings.ascii_font_style == 'MODERN':
            box.prop(settings, 'ascii_stroke_weight', slider=True)
        box.prop(settings, 'ascii_dynamic_size', slider=True)

    # 2. Color
    box = _section(layout, 'ascii2_color', 'Color', icon='COLOR')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'ascii_color_mode')
        mode = settings.ascii_color_mode
        if mode == 'SCENE':
            box.prop(settings, 'ascii_color_brightness')
            box.prop(settings, 'ascii_saturation')
            box.prop(settings, 'ascii_cell_bg_tint', slider=True)
            box.prop(settings, 'ascii_color_source')
        elif mode == 'MONO':
            box.prop(settings, 'ascii_foreground', text='Ink')
        elif mode == 'DUOTONE':
            box.prop(settings, 'ascii_foreground', text='Highlight Ink')
            box.prop(settings, 'ascii_foreground_shadow', text='Shadow Ink')
        elif mode == 'TERMINAL':
            box.prop(settings, 'ascii_color_brightness')
            box.prop(settings, 'ascii_saturation')
            box.prop(settings, 'ascii_terminal_bg_dark', slider=True)
            box.prop(settings, 'ascii_color_source')
        elif mode == 'ORIGINAL':
            box.prop(settings, 'ascii_color_brightness')

        if mode != 'TERMINAL':
            bg_row = box.row()
            bg_row.active = not settings.transparent_background
            bg_row.prop(settings, 'ascii_background')
        box.prop(settings, 'transparent_background', text='Transparent')

        if (mode in {'SCENE', 'TERMINAL'} and settings.ascii_color_source == 'DIFFUSE'
                and context.scene.render.engine == 'CYCLES'):
            box.label(text='Cycles live uses Lit; F12 uses Albedo.', icon='INFO')

    # 3. Tone, Depth & Outlines
    box = _section(layout, 'ascii2_tone', 'Tone & Outlines', closed=True, icon='MOD_OUTLINE')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'ascii_exposure')
        box.prop(settings, 'ascii_contrast')
        box.prop(settings, 'ascii_gamma')
        box.prop(settings, 'ascii_invert')
        box.separator(factor=0.5)
        box.prop(settings, 'ascii_shadow_cutoff', slider=True)
        box.prop(settings, 'ascii_tone_dither', slider=True)
        box.prop(settings, 'ascii_detail', slider=True)
        box.separator(factor=0.5)
        box.prop(settings, 'ascii_depth_fade', slider=True)
        if settings.ascii_depth_fade > 0.001 or settings.ascii_dynamic_size > 0.001:
            box.prop(settings, 'ascii_depth_range')
        box.separator(factor=0.5)
        box.prop(settings, 'ascii_outlines')
        if settings.ascii_outlines:
            sub = box.column(align=True)
            sub.prop(settings, 'ascii_edge_sensitivity')
            sub.prop(settings, 'ascii_geo_edges', slider=True)
            sub.prop(settings, 'ascii_outline_boost', slider=True)


def _draw_dither_sections(layout, context, settings):
    # 1. Pattern & Grid
    box = _section(layout, 'dither2_pattern', 'Pattern & Grid', icon='TEXTURE')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'dither_pattern')
        box.prop(settings, 'dither_res_mode')
        if settings.dither_res_mode == 'PIXELS':
            box.prop(settings, 'dither_pixel_size')
        else:
            box.prop(settings, 'dither_target_width')
        box.prop(settings, 'dither_spread', slider=True)
        if settings.dither_pattern in {'HALFTONE', 'LINES'}:
            box.prop(settings, 'dither_angle')

    # 2. Color & Palette
    box = _section(layout, 'dither2_color', 'Color & Palette', icon='COLOR')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'dither_color_mode')
        mode = settings.dither_color_mode
        if mode == 'DUOTONE':
            box.prop(settings, 'dither_light_color')
            box.prop(settings, 'dither_dark_color')
        elif mode == 'PALETTE':
            box.prop(settings, 'dither_palette')
            if settings.dither_palette == 'CUSTOM':
                box.prop(settings, 'dither_light_color', text='Light')
                box.prop(settings, 'dither_mid_color', text='Midtone')
                box.prop(settings, 'dither_dark_color', text='Dark')
        elif mode == 'SCENE':
            box.prop(settings, 'dither_levels')
            box.prop(settings, 'dither_brightness')
            box.prop(settings, 'dither_saturation')
        elif mode == 'TINTED':
            box.prop(settings, 'dither_levels', text='Tone Steps')
            box.prop(settings, 'dither_brightness')
            box.prop(settings, 'dither_saturation')
            box.prop(settings, 'dither_dark_color', text='Shadow Color')
        box.prop(settings, 'transparent_background', text='Transparent')

    # 3. Tone & Outlines
    box = _section(layout, 'dither2_tone', 'Tone & Outlines', closed=True, icon='MOD_OUTLINE')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'dither_exposure')
        box.prop(settings, 'dither_contrast')
        box.prop(settings, 'dither_gamma')
        box.prop(settings, 'dither_invert')
        box.separator(factor=0.5)
        box.prop(settings, 'dither_outlines')
        if settings.dither_outlines:
            sub = box.column(align=True)
            sub.prop(settings, 'dither_edge_sensitivity')
            sub.prop(settings, 'dither_geo_edges', slider=True)
            sub.prop(settings, 'dither_outline_color')


def draw_panel(layout, context):
    scene = context.scene
    settings = scene.ascii_render
    layout.use_property_split = True
    layout.use_property_decorate = True

    if effect_node(scene) is None:
        col = layout.column(align=True)
        col.label(text='Stylized ASCII & Dither rendering', icon='SHADERFX')
        col.separator(factor=0.5)
        row = col.row()
        row.scale_y = 1.35
        row.operator('ascii_render.setup', icon='ADD')
        col.separator(factor=0.5)
        col.label(text='F12: frame  ·  Ctrl+F12: animation')
        return

    # --- Top Bar: Enable + Viewport Preview ---
    top = layout.row(align=True)
    top.use_property_split = False
    top.prop(settings, 'enabled', toggle=True, icon='CHECKMARK' if settings.enabled else 'BLANK1')
    top.prop(settings, 'preview_in_viewport', toggle=True, icon='HIDE_OFF' if settings.preview_in_viewport else 'HIDE_ON')

    if settings.preview_in_viewport:
        sub = layout.row(align=True)
        sub.use_property_split = False
        sub.prop(settings, 'preview_mode', expand=True)
        sub.operator('ascii_render.camera_preview', text='', icon='RENDER_STILL')
        space = context.space_data
        if space and space.type == 'VIEW_3D' and space.shading.type not in {'RENDERED', 'MATERIAL'}:
            layout.label(text='Switch to Rendered or Material Preview.', icon='INFO')
        if settings.preview_mode == 'CAMERA':
            layout.label(text='Enter camera view with Numpad 0.', icon='INFO')

    if not scene.render.use_compositing:
        warn = layout.box()
        warn.label(text='Render Compositing is disabled.', icon='ERROR')
        warn.prop(scene.render, 'use_compositing', text='Enable Compositing')

    # --- Primary Effect Switcher ---
    mode_row = layout.row(align=True)
    mode_row.scale_y = 1.25
    mode_row.use_property_split = False
    mode_row.prop(settings, 'effect_mode', expand=True)

    # --- Contextual Presets ---
    if settings.effect_mode == 'ASCII':
        _draw_preset_grid(layout, (
            (('ASCII_CINEMATIC', 'Cinematic'), ('ASCII_TERMINAL', 'Terminal'), ('ASCII_EDITORIAL', 'Ink Paper')),
            (('ASCII_FULLCOLOR', 'Full Color'), ('ASCII_DOTS', 'Dots'), ('ASCII_BLUEPRINT', 'Blueprint')),
        ))
    else:
        _draw_preset_grid(layout, (
            (('DITHER_OBRA', 'Obra 1-Bit'), ('DITHER_BLUENOISE', 'Blue Noise'), ('DITHER_PS1', 'Retro PS1')),
            (('DITHER_GAMEBOY', 'Game Boy'), ('DITHER_RISO', 'Risograph'), ('DITHER_CYBER', 'Cyber CRT')),
        ))

    if scene.render.engine == 'CYCLES' and needs_geometry(scene):
        layout.label(text='Cycles live: image-only. F12 uses 3D passes.', icon='INFO')

    # --- Effect-Specific Sections ---
    if settings.effect_mode == 'ASCII':
        _draw_ascii_sections(layout, context, settings)
    else:
        _draw_dither_sections(layout, context, settings)

    # --- Shared Finish Polish ---
    box = _section(layout, 'ascii2_finish', 'Finish', closed=True, icon='LIGHT_SUN')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'finish_glow', slider=True)
        box.prop(settings, 'finish_scanlines', slider=True)
        box.prop(settings, 'finish_vignette', slider=True)

    # --- Shared Scene Masking ---
    box = _section(layout, 'ascii2_masking', 'Scene Masking', closed=True, icon='MOD_MASK')
    if box:
        box.active = settings.enabled
        if context.object:
            row = box.row()
            row.enabled = context.object.is_editable
            row.use_property_split = False
            row.prop(context.object, 'ascii_render_enabled', text='Apply to Active Object')
        row = box.row(align=True)
        row.operator('ascii_render.selected', text='Include Selected').enabled = True
        row.operator('ascii_render.selected', text='Exclude Selected').enabled = False
        box.prop(settings, 'world_mode', text='World')
        box.prop(settings, 'clean_silhouette')
        if needs_mask(scene) or needs_geometry(scene):
            box.prop_search(settings, 'mask_view_layer', scene, 'view_layers', text='Pass Layer')
        if scene.render.engine == 'CYCLES':
            box.label(text='Cycles masks appear in F12 renders.', icon='INFO')

    # --- Footer ---
    layout.separator(factor=0.5)
    layout.prop(settings, 'strength', slider=True)
    row = layout.row(align=True)
    row.operator('ascii_render.camera_preview', text='Preview F12', icon='RENDER_STILL')
    row.operator('ascii_render.remove', text='Remove', icon='X')


class ASCII_PT_render(bpy.types.Panel):
    bl_label = 'ASCII & Dither Render'
    bl_idname = 'ASCII_PT_render'
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'render'

    def draw(self, context):
        draw_panel(self.layout, context)


class ASCII_PT_viewport(bpy.types.Panel):
    bl_label = 'ASCII & Dither'
    bl_idname = 'ASCII_PT_viewport'
    bl_space_type = 'VIEW_3D'
    bl_region_type = 'UI'
    bl_category = 'ASCII'

    def draw(self, context):
        draw_panel(self.layout, context)


class ASCII_PT_object(bpy.types.Panel):
    bl_label = 'ASCII & Dither Render'
    bl_idname = 'ASCII_PT_object'
    bl_space_type = 'PROPERTIES'
    bl_region_type = 'WINDOW'
    bl_context = 'object'

    @classmethod
    def poll(cls, context):
        return context.object is not None

    def draw(self, context):
        self.layout.enabled = context.object.is_editable
        self.layout.prop(context.object, 'ascii_render_enabled')


CLASSES = (ASCII_PT_render, ASCII_PT_viewport, ASCII_PT_object)
