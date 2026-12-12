"""Clean, logical, bilingual (RU/EN) UI panels for ASCII & Dither Render."""

import bpy

from .compositor import effect_node
from .coverage import needs_geometry, needs_mask
from .fonts import is_supported_char
from .i18n import tr


def _section(layout, identifier, title, *, closed=False, icon='NONE'):
    header, body = layout.panel(identifier, default_closed=closed)
    header.label(text=title, icon=icon)
    return body


def _draw_preset_grid(layout, settings, rows):
    col = layout.column(align=True)
    for group in rows:
        row = col.row(align=True)
        for key in group:
            row.operator('ascii_render.preset', text=tr(f'pre_{key}', settings)).preset = key


def _draw_ascii_sections(layout, context, settings):
    # 1. Grid & Typography
    box = _section(layout, 'ascii21_grid', tr('sec_ascii_grid', settings), closed=False, icon='FONT_DATA')
    if box:
        box.active = settings.enabled
        # Full-width Font Style switcher (never stacks awkwardly)
        font_row = box.row(align=True)
        font_row.use_property_split = False
        font_row.prop(settings, 'ascii_font_style', expand=True)

        box.prop(settings, 'ascii_charset', text=tr('lbl_chars', settings))
        if settings.ascii_charset == 'CUSTOM':
            box.prop(settings, 'ascii_custom_chars', text=tr('lbl_custom_ramp', settings))
            box.prop(settings, 'ascii_sort_density', text=tr('lbl_sort_density', settings))
            if not any(is_supported_char(c) for c in settings.ascii_custom_chars):
                box.label(text=tr('warn_empty_ramp', settings), icon='INFO')

        box.prop(settings, 'ascii_columns', text=tr('lbl_columns', settings))
        box.prop(settings, 'ascii_cell_aspect', text=tr('lbl_cell_aspect', settings))
        box.prop(settings, 'ascii_glyph_scale', text=tr('lbl_glyph_scale', settings), slider=True)
        if settings.ascii_font_style == 'MODERN':
            box.prop(settings, 'ascii_stroke_weight', text=tr('lbl_stroke_weight', settings), slider=True)
        box.prop(settings, 'ascii_dynamic_size', text=tr('lbl_dynamic_size', settings), slider=True)

    # 2. Color & Background (World mode right here!)
    box = _section(layout, 'ascii21_color', tr('sec_color', settings), closed=False, icon='COLOR')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'ascii_color_mode', text=tr('lbl_color_mode', settings))
        mode = settings.ascii_color_mode
        if mode == 'SCENE':
            box.prop(settings, 'ascii_color_brightness', text=tr('lbl_brightness', settings))
            box.prop(settings, 'ascii_saturation', text=tr('lbl_saturation', settings))
            box.prop(settings, 'ascii_cell_bg_tint', text=tr('lbl_cell_bg_tint', settings), slider=True)
            box.prop(settings, 'ascii_color_source', text=tr('lbl_color_source', settings))
        elif mode == 'MONO':
            box.prop(settings, 'ascii_foreground', text=tr('lbl_ink', settings))
        elif mode == 'DUOTONE':
            box.prop(settings, 'ascii_foreground', text=tr('lbl_ink_highlight', settings))
            box.prop(settings, 'ascii_foreground_shadow', text=tr('lbl_ink_shadow', settings))
        elif mode == 'TERMINAL':
            box.prop(settings, 'ascii_color_brightness', text=tr('lbl_brightness', settings))
            box.prop(settings, 'ascii_saturation', text=tr('lbl_saturation', settings))
            box.prop(settings, 'ascii_terminal_bg_dark', text=tr('lbl_term_bg_dark', settings), slider=True)
            box.prop(settings, 'ascii_color_source', text=tr('lbl_color_source', settings))
        elif mode == 'ORIGINAL':
            box.prop(settings, 'ascii_color_brightness', text=tr('lbl_brightness', settings))

        box.separator(factor=0.4)
        box.prop(settings, 'world_mode', text=tr('lbl_world', settings))
        if settings.world_mode != 'TRANSPARENT':
            box.prop(settings, 'ascii_background', text=tr('lbl_background', settings))

        if (mode in {'SCENE', 'TERMINAL'} and settings.ascii_color_source == 'DIFFUSE'
                and context.scene.render.engine == 'CYCLES'):
            box.label(text=tr('warn_cycles_albedo', settings), icon='INFO')

    # 3. Light & Outlines (OPEN by default so user immediately controls tone & edges!)
    box = _section(layout, 'ascii21_tone', tr('sec_tone', settings), closed=False, icon='MOD_OUTLINE')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'ascii_exposure', text=tr('lbl_exposure', settings))
        box.prop(settings, 'ascii_contrast', text=tr('lbl_contrast', settings))
        box.prop(settings, 'ascii_gamma', text=tr('lbl_gamma', settings))
        box.prop(settings, 'ascii_invert', text=tr('lbl_invert', settings))
        box.separator(factor=0.4)
        box.prop(settings, 'ascii_tone_dither', text=tr('lbl_tone_dither', settings), slider=True)
        box.prop(settings, 'ascii_shadow_cutoff', text=tr('lbl_shadow_cutoff', settings), slider=True)
        box.prop(settings, 'ascii_detail', text=tr('lbl_detail', settings), slider=True)
        box.prop(settings, 'ascii_depth_fade', text=tr('lbl_depth_fade', settings), slider=True)
        if settings.ascii_depth_fade > 0.001 or settings.ascii_dynamic_size > 0.001:
            box.prop(settings, 'ascii_depth_range', text=tr('lbl_depth_range', settings))

        box.separator(factor=0.4)
        box.prop(settings, 'ascii_outlines', text=tr('lbl_outlines', settings))
        if settings.ascii_outlines:
            sub = box.column(align=True)
            sub.prop(settings, 'ascii_edge_sensitivity', text=tr('lbl_sensitivity', settings))
            sub.prop(settings, 'ascii_geo_edges', text=tr('lbl_geo_edges', settings), slider=True)
            sub.prop(settings, 'ascii_outline_boost', text=tr('lbl_outline_boost', settings), slider=True)


def _draw_dither_sections(layout, context, settings):
    # 1. Pattern & Resolution
    box = _section(layout, 'dither21_grid', tr('sec_dither_grid', settings), closed=False, icon='TEXTURE')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'dither_pattern', text=tr('lbl_pattern', settings))
        box.prop(settings, 'dither_res_mode', text=tr('lbl_dither_res_mode', settings))
        if settings.dither_res_mode == 'WIDTH':
            box.prop(settings, 'dither_target_width', text=tr('lbl_dither_width', settings))
        else:
            box.prop(settings, 'dither_pixel_size', text=tr('lbl_dither_px', settings))
        box.prop(settings, 'dither_spread', text=tr('lbl_dither_spread', settings), slider=True)
        if settings.dither_pattern in {'HALFTONE', 'LINES'}:
            box.prop(settings, 'dither_angle', text=tr('lbl_dither_angle', settings))

    # 2. Color & Background
    box = _section(layout, 'dither21_color', tr('sec_color', settings), closed=False, icon='COLOR')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'dither_color_mode', text=tr('lbl_color_mode', settings))
        mode = settings.dither_color_mode
        if mode == 'DUOTONE':
            box.prop(settings, 'dither_light_color', text=tr('lbl_light_color', settings))
            box.prop(settings, 'dither_dark_color', text=tr('lbl_dark_color', settings))
        elif mode == 'PALETTE':
            box.prop(settings, 'dither_palette', text=tr('lbl_palette', settings))
            if settings.dither_palette == 'CUSTOM':
                box.prop(settings, 'dither_light_color', text=tr('lbl_light_color', settings))
                box.prop(settings, 'dither_mid_color', text=tr('lbl_mid_color', settings))
                box.prop(settings, 'dither_dark_color', text=tr('lbl_dark_color', settings))
        elif mode == 'SCENE':
            box.prop(settings, 'dither_levels', text=tr('lbl_levels', settings))
            box.prop(settings, 'dither_brightness', text=tr('lbl_brightness', settings))
            box.prop(settings, 'dither_saturation', text=tr('lbl_saturation', settings))
        elif mode == 'TINTED':
            box.prop(settings, 'dither_levels', text=tr('lbl_tone_steps', settings))
            box.prop(settings, 'dither_brightness', text=tr('lbl_brightness', settings))
            box.prop(settings, 'dither_saturation', text=tr('lbl_saturation', settings))
            box.prop(settings, 'dither_dark_color', text=tr('lbl_shadow_color', settings))

        box.separator(factor=0.4)
        box.prop(settings, 'world_mode', text=tr('lbl_world', settings))
        if settings.world_mode == 'SOLID' and mode not in {'DUOTONE', 'TINTED'}:
            box.prop(settings, 'dither_dark_color', text=tr('lbl_background', settings))

    # 3. Light & Outlines (OPEN by default!)
    box = _section(layout, 'dither21_tone', tr('sec_tone', settings), closed=False, icon='MOD_OUTLINE')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'dither_exposure', text=tr('lbl_exposure', settings))
        box.prop(settings, 'dither_contrast', text=tr('lbl_contrast', settings))
        box.prop(settings, 'dither_gamma', text=tr('lbl_gamma', settings))
        box.prop(settings, 'dither_invert', text=tr('lbl_invert', settings))
        box.separator(factor=0.4)
        box.prop(settings, 'dither_outlines', text=tr('lbl_outlines', settings))
        if settings.dither_outlines:
            sub = box.column(align=True)
            sub.prop(settings, 'dither_edge_sensitivity', text=tr('lbl_sensitivity', settings))
            sub.prop(settings, 'dither_geo_edges', text=tr('lbl_geo_edges', settings), slider=True)
            sub.prop(settings, 'dither_outline_color', text=tr('lbl_outline_color', settings))


def draw_panel(layout, context):
    scene = context.scene
    settings = scene.ascii_render
    layout.use_property_split = True
    layout.use_property_decorate = True

    if effect_node(scene) is None:
        col = layout.column(align=True)
        col.label(text=tr('welcome_title', settings), icon='SHADERFX')
        col.separator(factor=0.5)
        row = col.row()
        row.scale_y = 1.35
        row.operator('ascii_render.setup', text=tr('btn_setup', settings), icon='ADD')
        col.separator(factor=0.5)
        col.label(text=tr('hint_f12', settings))
        col.separator(factor=0.5)
        lang_row = col.row(align=True)
        lang_row.use_property_split = False
        lang_row.prop(settings, 'ui_language', expand=True)
        return

    # --- Top Control Bar ---
    top = layout.row(align=True)
    top.use_property_split = False
    top.prop(settings, 'enabled', text=tr('btn_enabled', settings), toggle=True,
             icon='CHECKMARK' if settings.enabled else 'BLANK1')
    top.prop(settings, 'preview_in_viewport', text=tr('btn_preview', settings), toggle=True,
             icon='HIDE_OFF' if settings.preview_in_viewport else 'HIDE_ON')
    top.operator('ascii_render.camera_preview', text=tr('btn_f12_preview', settings), icon='RENDER_STILL')

    if settings.preview_in_viewport:
        sub = layout.row(align=True)
        sub.use_property_split = False
        sub.prop(settings, 'preview_mode', expand=True)

        space = context.space_data
        if space and space.type == 'VIEW_3D':
            shading = space.shading.type
            if shading == 'SOLID':
                warn = layout.box()
                warn.label(text=tr('warn_solid', settings), icon='ERROR')
                warn.operator('ascii_render.use_rendered', text=tr('btn_use_rendered', settings), icon='SHADING_RENDERED')
            elif shading == 'MATERIAL':
                warn = layout.box()
                warn.label(text=tr('warn_material', settings), icon='INFO')
                warn.operator('ascii_render.use_rendered', text=tr('btn_use_rendered', settings), icon='SHADING_RENDERED')
        if settings.preview_mode == 'CAMERA':
            layout.label(text=tr('warn_camera_hint', settings), icon='INFO')

    if not scene.render.use_compositing:
        warn = layout.box()
        warn.label(text=tr('warn_compositing', settings), icon='ERROR')
        warn.prop(scene.render, 'use_compositing', text=tr('btn_enable_comp', settings))

    # --- Primary Effect Switcher ---
    mode_row = layout.row(align=True)
    mode_row.scale_y = 1.25
    mode_row.use_property_split = False
    mode_row.prop(settings, 'effect_mode', expand=True)

    # --- Contextual Presets ---
    if settings.effect_mode == 'ASCII':
        _draw_preset_grid(layout, settings, (
            ('ASCII_CINEMATIC', 'ASCII_TERMINAL', 'ASCII_EDITORIAL'),
            ('ASCII_FULLCOLOR', 'ASCII_DOTS', 'ASCII_BLUEPRINT'),
        ))
    else:
        _draw_preset_grid(layout, settings, (
            ('DITHER_OBRA', 'DITHER_BLUENOISE', 'DITHER_PS1'),
            ('DITHER_GAMEBOY', 'DITHER_RISO', 'DITHER_CYBER'),
        ))

    if scene.render.engine == 'CYCLES' and (needs_geometry(scene) or needs_mask(scene)):
        layout.label(text=tr('warn_cycles_live', settings), icon='INFO')

    # --- Main Effect Sections (All open and logically grouped) ---
    if settings.effect_mode == 'ASCII':
        _draw_ascii_sections(layout, context, settings)
    else:
        _draw_dither_sections(layout, context, settings)

    # --- Finish & Objects ---
    box = _section(layout, 'ascii21_finish', tr('sec_finish', settings), closed=False, icon='LIGHT_SUN')
    if box:
        box.active = settings.enabled
        box.prop(settings, 'finish_glow', text=tr('lbl_glow', settings), slider=True)
        box.prop(settings, 'finish_scanlines', text=tr('lbl_scanlines', settings), slider=True)
        box.prop(settings, 'finish_vignette', text=tr('lbl_vignette', settings), slider=True)
        box.prop(settings, 'strength', text=tr('lbl_strength', settings), slider=True)

        box.separator(factor=0.5)
        if context.object:
            row = box.row()
            row.enabled = context.object.is_editable
            row.use_property_split = False
            row.prop(context.object, 'ascii_render_enabled', text=tr('lbl_active_obj', settings))
        row = box.row(align=True)
        row.operator('ascii_render.selected', text=tr('btn_include_sel', settings)).enabled = True
        row.operator('ascii_render.selected', text=tr('btn_exclude_sel', settings)).enabled = False
        box.prop(settings, 'clean_silhouette', text=tr('lbl_clean_edge', settings))
        if needs_mask(scene) or needs_geometry(scene):
            box.prop_search(settings, 'mask_view_layer', scene, 'view_layers', text=tr('lbl_pass_layer', settings))

    # --- Footer: Language Switch & Remove ---
    layout.separator(factor=0.5)
    foot = layout.row(align=True)
    foot.use_property_split = False
    foot.prop(settings, 'ui_language', expand=True)
    foot.separator()
    foot.operator('ascii_render.remove', text=tr('btn_remove', settings), icon='X')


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
        settings = context.scene.ascii_render
        self.layout.enabled = context.object.is_editable
        self.layout.prop(context.object, 'ascii_render_enabled', text=tr('lbl_active_obj', settings))


CLASSES = (ASCII_PT_render, ASCII_PT_viewport, ASCII_PT_object)
