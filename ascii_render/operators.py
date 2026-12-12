"""Operators and artist-curated WYSIWYG presets for ASCII & Dither Render."""

import math
import bpy
from bpy.props import BoolProperty, EnumProperty

from . import compositor


def _viewport_spaces(context):
    for window in context.window_manager.windows:
        if window.scene == context.scene:
            for area in window.screen.areas:
                if area.type == 'VIEW_3D':
                    yield area.spaces.active


def start_preview(context):
    context.scene.ascii_render.preview_in_viewport = True
    from .viewport import sync_all
    sync_all()
    return any(_viewport_spaces(context))


class ASCII_OT_setup(bpy.types.Operator):
    bl_idname = 'ascii_render.setup'
    bl_label = 'Add ASCII & Dither Render'
    bl_description = 'Add the ASCII & Dither compositor effect and start live viewport preview'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        try:
            compositor.install(context.scene)
            start_preview(context)
            # If the user is in Solid mode (where compositor cannot show), switch to Rendered
            # so the viewport immediately matches F12.
            for space in _viewport_spaces(context):
                if space.shading.type == 'SOLID':
                    space.shading.type = 'RENDERED'
        except Exception as exc:
            self.report({'ERROR'}, str(exc))
            return {'CANCELLED'}
        self.report({'INFO'}, 'ASCII & Dither Render added. F12: frame; Ctrl+F12: animation.')
        return {'FINISHED'}


class ASCII_OT_use_rendered(bpy.types.Operator):
    bl_idname = 'ascii_render.use_rendered'
    bl_label = 'Switch Viewport to Rendered'
    bl_description = 'Switch 3D Viewport shading to Rendered so live preview matches F12 lighting'

    def execute(self, context):
        switched = 0
        for space in _viewport_spaces(context):
            if space.shading.type != 'RENDERED':
                space.shading.type = 'RENDERED'
                switched += 1
        if switched == 0 and context.space_data and context.space_data.type == 'VIEW_3D':
            context.space_data.shading.type = 'RENDERED'
        return {'FINISHED'}


class ASCII_OT_remove(bpy.types.Operator):
    bl_idname = 'ascii_render.remove'
    bl_label = 'Remove Effect'
    bl_description = 'Remove the compositor node and restore the original image connection'
    bl_options = {'REGISTER', 'UNDO'}

    def execute(self, context):
        compositor.remove(context.scene)
        return {'FINISHED'}


class ASCII_OT_preview(bpy.types.Operator):
    bl_idname = 'ascii_render.preview'
    bl_label = 'Live Preview'
    bl_description = 'Enable live compositor preview in 3D viewports'

    def execute(self, context):
        if context.scene.ascii_render.preview_mode == 'CAMERA' and context.scene.camera is None:
            self.report({'WARNING'}, 'Add a camera or choose Whole View')
            return {'CANCELLED'}
        if not start_preview(context):
            self.report({'WARNING'}, 'Open a 3D Viewport to use live preview')
            return {'CANCELLED'}
        return {'FINISHED'}


class ASCII_OT_stop_preview(bpy.types.Operator):
    bl_idname = 'ascii_render.stop_preview'
    bl_label = 'Hide Preview'
    bl_description = 'Restore previous viewport compositor settings; F12 renders still use the effect'

    def execute(self, context):
        context.scene.ascii_render.preview_in_viewport = False
        return {'FINISHED'}


class ASCII_OT_camera_preview(bpy.types.Operator):
    bl_idname = 'ascii_render.camera_preview'
    bl_label = 'Render Camera Preview'
    bl_description = 'Render the active camera with final settings and full geometry passes (without saving to disk)'

    @classmethod
    def poll(cls, context):
        return context.scene.camera is not None and not bpy.app.is_job_running('RENDER')

    def execute(self, context):
        from .coverage import sync_scene
        sync_scene(context.scene)
        return bpy.ops.render.render('INVOKE_DEFAULT', write_still=False)


ASCII_PRESETS = {
    'ASCII_CINEMATIC': dict(
        effect_mode='ASCII',
        ascii_grid_mode='COLUMNS',
        ascii_columns=120,
        ascii_cell_aspect=1.5,
        ascii_font_style='MODERN',
        ascii_charset='EDITORIAL',
        ascii_glyph_scale=0.92,
        ascii_stroke_weight=0.54,
        ascii_dynamic_size=0.35,
        ascii_color_mode='SCENE',
        ascii_color_source='COMBINED',
        ascii_background=(0.006, 0.009, 0.015, 1.0),
        ascii_color_brightness=1.55,
        ascii_saturation=1.08,
        ascii_cell_bg_tint=0.0,
        ascii_exposure=0.30,
        ascii_contrast=1.10,
        ascii_gamma=1.10,
        ascii_invert=False,
        ascii_shadow_cutoff=0.01,
        ascii_tone_dither=0.35,
        ascii_detail=0.22,
        ascii_depth_fade=0.15,
        ascii_depth_range=14.0,
        ascii_outlines=True,
        ascii_edge_sensitivity=0.45,
        ascii_geo_edges=0.80,
        ascii_outline_boost=0.22,
        finish_glow=0.0,
        finish_scanlines=0.0,
        finish_vignette=0.12,
    ),
    'ASCII_TERMINAL': dict(
        effect_mode='ASCII',
        ascii_grid_mode='COLUMNS',
        ascii_columns=116,
        ascii_cell_aspect=1.5,
        ascii_font_style='PIXEL',
        ascii_charset='STANDARD',
        ascii_glyph_scale=0.92,
        ascii_stroke_weight=0.54,
        ascii_dynamic_size=0.0,
        ascii_color_mode='MONO',
        ascii_foreground=(0.14, 0.96, 0.34, 1.0),
        ascii_background=(0.002, 0.008, 0.004, 1.0),
        ascii_exposure=0.25,
        ascii_contrast=1.15,
        ascii_gamma=1.10,
        ascii_invert=False,
        ascii_shadow_cutoff=0.02,
        ascii_tone_dither=0.35,
        ascii_detail=0.20,
        ascii_depth_fade=0.15,
        ascii_outlines=True,
        ascii_edge_sensitivity=0.45,
        ascii_geo_edges=0.80,
        ascii_outline_boost=0.30,
        finish_glow=0.30,
        finish_scanlines=0.35,
        finish_vignette=0.25,
    ),
    'ASCII_EDITORIAL': dict(
        effect_mode='ASCII',
        ascii_grid_mode='COLUMNS',
        ascii_columns=124,
        ascii_cell_aspect=1.5,
        ascii_font_style='MODERN',
        ascii_charset='EDITORIAL',
        ascii_glyph_scale=0.92,
        ascii_stroke_weight=0.64,
        ascii_dynamic_size=0.30,
        ascii_color_mode='MONO',
        ascii_foreground=(0.002, 0.002, 0.002, 1.0),
        ascii_background=(1.0, 0.95, 0.84, 1.0),
        ascii_exposure=0.10,
        ascii_contrast=1.22,
        ascii_gamma=1.0,
        ascii_invert=True,
        ascii_shadow_cutoff=0.02,
        ascii_tone_dither=0.40,
        ascii_detail=0.24,
        ascii_depth_fade=0.0,
        ascii_outlines=True,
        ascii_edge_sensitivity=0.44,
        ascii_geo_edges=0.85,
        ascii_outline_boost=0.0,
        finish_glow=0.0,
        finish_scanlines=0.0,
        finish_vignette=0.08,
    ),
    'ASCII_FULLCOLOR': dict(
        effect_mode='ASCII',
        ascii_grid_mode='COLUMNS',
        ascii_columns=110,
        ascii_cell_aspect=1.5,
        ascii_font_style='MODERN',
        ascii_charset='EDITORIAL',
        ascii_glyph_scale=0.92,
        ascii_stroke_weight=0.56,
        ascii_dynamic_size=0.20,
        ascii_color_mode='TERMINAL',
        ascii_color_source='COMBINED',
        ascii_background=(0.006, 0.009, 0.015, 1.0),
        ascii_color_brightness=1.60,
        ascii_saturation=1.18,
        ascii_terminal_bg_dark=0.74,
        ascii_exposure=0.30,
        ascii_contrast=1.10,
        ascii_gamma=1.10,
        ascii_invert=False,
        ascii_shadow_cutoff=0.01,
        ascii_tone_dither=0.40,
        ascii_detail=0.20,
        ascii_depth_fade=0.0,
        ascii_outlines=True,
        ascii_edge_sensitivity=0.42,
        ascii_geo_edges=0.75,
        ascii_outline_boost=0.25,
        finish_glow=0.08,
        finish_scanlines=0.0,
        finish_vignette=0.12,
    ),
    'ASCII_DOTS': dict(
        effect_mode='ASCII',
        ascii_grid_mode='COLUMNS',
        ascii_columns=96,
        ascii_cell_aspect=1.0,
        ascii_font_style='MODERN',
        ascii_charset='DOTS',
        ascii_glyph_scale=0.94,
        ascii_stroke_weight=0.52,
        ascii_dynamic_size=0.68,
        ascii_color_mode='SCENE',
        ascii_color_source='COMBINED',
        ascii_background=(0.008, 0.008, 0.012, 1.0),
        ascii_color_brightness=1.55,
        ascii_saturation=1.12,
        ascii_cell_bg_tint=0.0,
        ascii_exposure=0.30,
        ascii_contrast=1.15,
        ascii_gamma=1.10,
        ascii_invert=False,
        ascii_shadow_cutoff=0.02,
        ascii_tone_dither=0.35,
        ascii_detail=0.18,
        ascii_depth_fade=0.15,
        ascii_outlines=False,
        finish_glow=0.10,
        finish_scanlines=0.0,
        finish_vignette=0.14,
    ),
    'ASCII_BLUEPRINT': dict(
        effect_mode='ASCII',
        ascii_grid_mode='COLUMNS',
        ascii_columns=128,
        ascii_cell_aspect=1.5,
        ascii_font_style='MODERN',
        ascii_charset='TECHNICAL',
        ascii_glyph_scale=0.92,
        ascii_stroke_weight=0.38,
        ascii_dynamic_size=0.25,
        ascii_color_mode='DUOTONE',
        ascii_foreground=(0.76, 0.94, 1.0, 1.0),
        ascii_foreground_shadow=(0.14, 0.42, 0.78, 1.0),
        ascii_background=(0.008, 0.026, 0.075, 1.0),
        ascii_exposure=0.25,
        ascii_contrast=1.15,
        ascii_gamma=1.08,
        ascii_invert=False,
        ascii_shadow_cutoff=0.02,
        ascii_tone_dither=0.30,
        ascii_detail=0.25,
        ascii_depth_fade=0.22,
        ascii_outlines=True,
        ascii_edge_sensitivity=0.52,
        ascii_geo_edges=1.0,
        ascii_outline_boost=0.35,
        finish_glow=0.16,
        finish_scanlines=0.12,
        finish_vignette=0.20,
    ),
}

# All Dither presets use Fixed Detail (dither_res_mode='WIDTH') so Camera Viewport == F12 Render!
DITHER_PRESETS = {
    'DITHER_OBRA': dict(
        effect_mode='DITHER',
        dither_pattern='BAYER8',
        dither_res_mode='WIDTH',
        dither_target_width=480,
        dither_spread=1.0,
        dither_color_mode='DUOTONE',
        dither_light_color=(0.92, 0.84, 0.68, 1.0),
        dither_dark_color=(0.008, 0.007, 0.006, 1.0),
        dither_exposure=0.10,
        dither_contrast=1.18,
        dither_gamma=1.05,
        dither_invert=False,
        dither_outlines=True,
        dither_edge_sensitivity=0.45,
        dither_geo_edges=0.90,
        dither_outline_color=(0.008, 0.007, 0.006, 1.0),
        finish_glow=0.0,
        finish_scanlines=0.0,
        finish_vignette=0.14,
    ),
    'DITHER_BLUENOISE': dict(
        effect_mode='DITHER',
        dither_pattern='BLUENOISE',
        dither_res_mode='WIDTH',
        dither_target_width=640,
        dither_spread=1.0,
        dither_color_mode='DUOTONE',
        dither_light_color=(0.96, 0.93, 0.87, 1.0),
        dither_dark_color=(0.010, 0.012, 0.018, 1.0),
        dither_exposure=0.10,
        dither_contrast=1.18,
        dither_gamma=1.05,
        dither_invert=False,
        dither_outlines=True,
        dither_edge_sensitivity=0.42,
        dither_geo_edges=0.85,
        dither_outline_color=(0.010, 0.012, 0.018, 1.0),
        finish_glow=0.0,
        finish_scanlines=0.0,
        finish_vignette=0.12,
    ),
    'DITHER_PS1': dict(
        effect_mode='DITHER',
        dither_pattern='BAYER4',
        dither_res_mode='WIDTH',
        dither_target_width=320,
        dither_spread=0.95,
        dither_color_mode='SCENE',
        dither_dark_color=(0.008, 0.010, 0.014, 1.0),
        dither_levels=6,
        dither_saturation=1.12,
        dither_brightness=1.15,
        dither_exposure=0.15,
        dither_contrast=1.08,
        dither_gamma=1.05,
        dither_invert=False,
        dither_outlines=False,
        finish_glow=0.0,
        finish_scanlines=0.22,
        finish_vignette=0.16,
    ),
    'DITHER_GAMEBOY': dict(
        effect_mode='DITHER',
        dither_pattern='BAYER4',
        dither_res_mode='WIDTH',
        dither_target_width=320,
        dither_spread=1.0,
        dither_color_mode='PALETTE',
        dither_palette='GAMEBOY',
        dither_dark_color=(0.005, 0.04, 0.005, 1.0),
        dither_exposure=0.15,
        dither_contrast=1.15,
        dither_gamma=1.05,
        dither_invert=False,
        dither_outlines=True,
        dither_edge_sensitivity=0.40,
        dither_geo_edges=0.85,
        dither_outline_color=(0.005, 0.04, 0.005, 1.0),
        finish_glow=0.0,
        finish_scanlines=0.16,
        finish_vignette=0.12,
    ),
    'DITHER_RISO': dict(
        effect_mode='DITHER',
        dither_pattern='HALFTONE',
        dither_res_mode='WIDTH',
        dither_target_width=400,
        dither_spread=1.0,
        dither_angle=math.radians(45.0),
        dither_color_mode='PALETTE',
        dither_palette='RISO',
        dither_dark_color=(0.006, 0.045, 0.068, 1.0),
        dither_exposure=0.15,
        dither_contrast=1.10,
        dither_gamma=1.05,
        dither_invert=False,
        dither_outlines=True,
        dither_edge_sensitivity=0.42,
        dither_geo_edges=0.85,
        dither_outline_color=(0.006, 0.045, 0.068, 1.0),
        finish_glow=0.0,
        finish_scanlines=0.0,
        finish_vignette=0.10,
    ),
    'DITHER_CYBER': dict(
        effect_mode='DITHER',
        dither_pattern='BLUENOISE',
        dither_res_mode='WIDTH',
        dither_target_width=480,
        dither_spread=1.0,
        dither_color_mode='PALETTE',
        dither_palette='CYBER',
        dither_dark_color=(0.004, 0.002, 0.015, 1.0),
        dither_exposure=0.15,
        dither_contrast=1.15,
        dither_gamma=1.05,
        dither_invert=False,
        dither_outlines=True,
        dither_edge_sensitivity=0.46,
        dither_geo_edges=0.85,
        dither_outline_color=(0.004, 0.002, 0.015, 1.0),
        finish_glow=0.28,
        finish_scanlines=0.28,
        finish_vignette=0.22,
    ),
}

ALL_PRESETS = {**ASCII_PRESETS, **DITHER_PRESETS}


class ASCII_OT_preset(bpy.types.Operator):
    bl_idname = 'ascii_render.preset'
    bl_label = 'Apply Style Preset'
    bl_description = 'Apply a ready-made visual style (preserves object exclusions and world mode)'
    bl_options = {'REGISTER', 'UNDO'}

    preset: EnumProperty(
        items=[(key, key, '') for key in ALL_PRESETS],
    )

    def execute(self, context):
        settings = context.scene.ascii_render
        for name, value in ALL_PRESETS[self.preset].items():
            setattr(settings, name, value)
        settings.transparent_background = False
        settings.strength = 1.0
        settings.enabled = True
        return {'FINISHED'}


class ASCII_OT_selected(bpy.types.Operator):
    bl_idname = 'ascii_render.selected'
    bl_label = 'Set Effect on Selected Objects'
    bl_description = 'Choose whether selected objects use the stylized effect or stay normally shaded'
    bl_options = {'REGISTER', 'UNDO'}

    enabled: BoolProperty(default=True)

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):
        count = 0
        for obj in context.selected_objects:
            if obj.is_editable:
                obj.ascii_render_enabled = self.enabled
                count += 1
        self.report({'INFO'}, f'Effect {"enabled" if self.enabled else "disabled"} for {count} object(s)')
        return {'FINISHED'}


CLASSES = (
    ASCII_OT_setup,
    ASCII_OT_use_rendered,
    ASCII_OT_remove,
    ASCII_OT_preview,
    ASCII_OT_stop_preview,
    ASCII_OT_preset,
    ASCII_OT_selected,
    ASCII_OT_camera_preview,
)
