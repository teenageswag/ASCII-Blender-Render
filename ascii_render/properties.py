"""Clean, artist-friendly scene settings for ASCII & Dither Render 2.0."""

import math
import bpy
from bpy.props import (
    BoolProperty,
    EnumProperty,
    FloatProperty,
    FloatVectorProperty,
    IntProperty,
    StringProperty,
)

from . import compositor, dither


def _refresh_atlas(self, context):
    compositor.refresh_atlas(self.id_data)


def _refresh_passes(self, context):
    from .coverage import sync_scene
    sync_scene(self.id_data)


def _refresh_preview(self, context):
    from .viewport import sync_all
    sync_all()


def object_ascii_get(obj):
    from .coverage import EXCLUDE_KEY
    return not bool(obj.get(EXCLUDE_KEY, 0))


def object_ascii_set(obj, value):
    from .coverage import EXCLUDE_KEY, sync_scene
    obj[EXCLUDE_KEY] = float(not value)
    obj.update_tag()
    for scene in obj.users_scene:
        sync_scene(scene)


_PALETTE_ITEMS = [
    (key, label, f'Curated 4-tone {label} palette', idx)
    for idx, (key, label, _) in enumerate(dither.PALETTE_DEFS)
] + [
    ('CUSTOM', 'Custom 3-Tone', 'Pick your own Dark, Mid, and Light colors', len(dither.PALETTE_DEFS)),
]


class ASCII_RenderSettings(bpy.types.PropertyGroup):
    # --- Top-Level Controls ---
    enabled: BoolProperty(
        name='Enable Effect',
        default=True,
        description='Apply the stylized effect to the scene compositor output',
        update=_refresh_preview,
    )
    effect_mode: EnumProperty(
        name='Effect',
        default='ASCII',
        items=[
            ('ASCII', 'ASCII', 'Render the frame with crisp typography, blocks, or halftone dots', 'FONT_DATA', 0),
            ('DITHER', 'Dither', 'Render the frame with Bayer, Blue Noise, Halftone, or Line dithering', 'TEXTURE', 1),
        ],
        update=_refresh_passes,
    )
    strength: FloatProperty(
        name='Strength',
        default=1.0,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Blend between the original render and the stylized effect',
    )

    # --- Viewport Preview ---
    preview_in_viewport: BoolProperty(
        name='Viewport Preview',
        default=False,
        options=set(),
        description='Show live effect preview in 3D viewports (use Rendered or Material Preview shading)',
        update=_refresh_preview,
    )
    preview_mode: EnumProperty(
        name='Preview Area',
        default='ALWAYS',
        options=set(),
        items=[
            ('ALWAYS', 'Whole Viewport', 'Preview in both free navigation and camera view'),
            ('CAMERA', 'Camera Only', 'Preview only inside the camera frame (Numpad 0)'),
        ],
        update=_refresh_preview,
    )

    # =========================================================================
    # ASCII ENGINE SETTINGS
    # =========================================================================
    ascii_grid_mode: EnumProperty(
        name='Grid Sizing',
        default='COLUMNS',
        items=[
            ('COLUMNS', 'Columns', 'Keep the same character count across viewport and final render', 0),
            ('PIXELS', 'Cell Pixels', 'Keep fixed cell pixel width (character count changes with resolution)', 1),
        ],
    )
    ascii_columns: IntProperty(
        name='Columns',
        default=120,
        min=12,
        max=480,
        soft_min=32,
        soft_max=220,
        description='Number of character columns across the frame; more columns = finer detail',
    )
    ascii_cell_pixels: FloatProperty(
        name='Cell Width',
        default=10.0,
        min=4.0,
        max=64.0,
        subtype='PIXEL',
        description='Width of each character cell in pixels',
    )
    ascii_cell_aspect: FloatProperty(
        name='Cell Aspect',
        default=1.5,
        min=0.6,
        max=2.5,
        description='Height-to-width ratio of each character cell (1.5 matches standard monospace)',
    )
    ascii_font_style: EnumProperty(
        name='Font Style',
        default='MODERN',
        items=[
            ('MODERN', 'Modern Mono', 'Smooth analytical vector SDF typography with adjustable stroke weight', 0),
            ('PIXEL', 'Retro Pixel', 'Crisp hard-edged 8x12 terminal pixel font', 1),
        ],
    )
    ascii_charset: EnumProperty(
        name='Characters',
        default='EDITORIAL',
        options=set(),
        items=[
            ('EDITORIAL', 'Editorial', 'Balanced modern ramp ( .,:;i1tfLCG08@)'),
            ('STANDARD', 'Standard', 'Classic 10-character ASCII ramp ( .:-=+*#%@)'),
            ('MINIMAL', 'Minimal', 'Clean bold 7-character ramp ( .:+xX#)'),
            ('TECHNICAL', 'Technical', 'Geometric engineering symbols ( .-+*/=#@)'),
            ('DETAILED', 'Detailed', 'Extended 68-character full ASCII density ramp'),
            ('BLOCKS', 'Shade Blocks', 'Geometric stipple & solid blocks ( ░▒▓█)'),
            ('DOTS', 'Halftone Dots', 'Circular rings & dots ( ·•◦○◎●)'),
            ('CUSTOM', 'Custom', 'Type your own character sequence'),
        ],
        update=_refresh_atlas,
    )
    ascii_custom_chars: StringProperty(
        name='Custom Ramp',
        default=' .,:;i1tfLCG08@',
        maxlen=128,
        options=set(),
        description='Characters ordered from dark to bright (include a leading space for empty shadows)',
        update=_refresh_atlas,
    )
    ascii_sort_density: BoolProperty(
        name='Auto-Sort by Density',
        default=True,
        options=set(),
        description='Sort custom characters automatically from lightest to darkest ink coverage',
        update=_refresh_atlas,
    )
    ascii_glyph_scale: FloatProperty(
        name='Glyph Size',
        default=0.92,
        min=0.30,
        max=1.15,
        subtype='FACTOR',
        description='Size of each glyph inside its cell',
    )
    ascii_stroke_weight: FloatProperty(
        name='Stroke Weight',
        default=0.52,
        min=0.10,
        max=1.0,
        subtype='FACTOR',
        description='Line thickness of Modern Mono vector glyphs (thin editorial to bold)',
    )
    ascii_dynamic_size: FloatProperty(
        name='Dynamic Size',
        default=0.45,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Shrink darker and distant glyphs while keeping highlights and silhouettes bold',
        update=_refresh_passes,
    )

    # --- ASCII Color ---
    ascii_color_mode: EnumProperty(
        name='Color Mode',
        default='SCENE',
        items=[
            ('SCENE', 'Scene Color', 'Vibrant scene colors on background with optional cell tint', 0),
            ('MONO', 'Monochrome', 'Single ink color over background', 1),
            ('DUOTONE', 'Duotone', 'Blend smoothly between Shadow Ink and Highlight Ink', 2),
            ('TERMINAL', 'Full Terminal', 'Both glyph ink and cell background use harmonized scene colors', 3),
            ('ORIGINAL', 'Original Fill', 'Mask the original 3D shaded render directly through the glyph shapes', 4),
        ],
        update=_refresh_passes,
    )
    ascii_color_source: EnumProperty(
        name='Color Source',
        default='COMBINED',
        options=set(),
        items=[
            ('COMBINED', 'Lit Render', 'Use final shaded & lit scene colors'),
            ('DIFFUSE', 'Flat Albedo', 'Use unlit diffuse base color (EEVEE live & Cycles F12)'),
        ],
        update=_refresh_passes,
    )
    ascii_foreground: FloatVectorProperty(
        name='Ink Color',
        subtype='COLOR',
        size=4,
        default=(0.82, 0.96, 0.88, 1.0),
        min=0.0,
        max=1.0,
        description='Primary glyph ink color (or highlight color in Duotone mode)',
    )
    ascii_foreground_shadow: FloatVectorProperty(
        name='Shadow Ink',
        subtype='COLOR',
        size=4,
        default=(0.14, 0.28, 0.62, 1.0),
        min=0.0,
        max=1.0,
        description='Dark-tone glyph ink color in Duotone mode',
    )
    ascii_background: FloatVectorProperty(
        name='Background',
        subtype='COLOR',
        size=4,
        default=(0.005, 0.008, 0.014, 1.0),
        min=0.0,
        max=1.0,
        description='Canvas background color behind the characters',
    )
    ascii_color_brightness: FloatProperty(
        name='Brightness',
        default=1.45,
        min=0.1,
        max=5.0,
        soft_max=3.0,
        description='Brightness multiplier for scene-colored glyphs',
    )
    ascii_saturation: FloatProperty(
        name='Saturation',
        default=1.05,
        min=0.0,
        max=2.5,
        soft_max=2.0,
        description='Color saturation of scene-colored glyphs',
    )
    ascii_cell_bg_tint: FloatProperty(
        name='Cell BG Tint',
        default=0.18,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Subtly tint each character cell background with the scene color for richer depth',
    )
    ascii_terminal_bg_dark: FloatProperty(
        name='BG Darkness',
        default=0.78,
        min=0.2,
        max=0.98,
        subtype='FACTOR',
        description='How dark the cell background stays relative to the foreground glyph in Full Terminal mode',
    )
    transparent_background: BoolProperty(
        name='Transparent Background',
        default=False,
        description='Output transparent background (alpha channel) for compositing',
    )

    # --- ASCII Tone, Depth & Outlines ---
    ascii_exposure: FloatProperty(
        name='Exposure',
        default=0.0,
        min=-6.0,
        max=6.0,
        soft_min=-3.0,
        soft_max=3.0,
        description='Exposure adjustment in stops for character density selection',
    )
    ascii_contrast: FloatProperty(
        name='Contrast',
        default=1.12,
        min=0.1,
        max=4.0,
        soft_max=2.5,
        description='Tonal contrast of the character ramp',
    )
    ascii_gamma: FloatProperty(
        name='Gamma',
        default=1.0,
        min=0.2,
        max=4.0,
        soft_max=2.5,
        description='Midtone curve adjustment',
    )
    ascii_invert: BoolProperty(
        name='Invert Tone',
        default=False,
        description='Use dense characters in shadows and light characters in highlights (great for light paper backgrounds)',
    )
    ascii_shadow_cutoff: FloatProperty(
        name='Shadow Cutoff',
        default=0.06,
        min=0.0,
        max=0.60,
        subtype='FACTOR',
        description='Leave dark shadows cleanly empty for crisp negative space',
    )
    ascii_tone_dither: FloatProperty(
        name='Anti-Banding Dither',
        default=0.38,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Subtle Bayer dithering across cells to eliminate flat character bands on smooth gradients',
    )
    ascii_detail: FloatProperty(
        name='Detail Boost',
        default=0.25,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Enhance local midtone shading detail without lifting dark shadows',
    )
    ascii_depth_fade: FloatProperty(
        name='Depth Fade',
        default=0.25,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Fade distant characters gently toward the background for aerial depth',
        update=_refresh_passes,
    )
    ascii_depth_range: FloatProperty(
        name='Depth Range',
        default=12.0,
        min=0.1,
        max=500.0,
        soft_max=60.0,
        subtype='DISTANCE',
        description='Scene distance where depth sizing and fade reach their midpoint',
    )
    ascii_outlines: BoolProperty(
        name='Directional Outlines',
        default=True,
        description='Draw crisp directional strokes (─ │ ╱ ╲) along object silhouettes and creases',
        update=_refresh_passes,
    )
    ascii_edge_sensitivity: FloatProperty(
        name='Sensitivity',
        default=0.42,
        min=0.05,
        max=1.5,
        soft_max=1.0,
        description='Higher values detect finer edges; lower values keep only strong silhouettes',
    )
    ascii_geo_edges: FloatProperty(
        name='Geometry Edges',
        default=0.75,
        min=0.0,
        max=1.5,
        subtype='FACTOR',
        description='Weight of 3D depth, normal creases, and object boundaries (0 = brightness edges only)',
        update=_refresh_passes,
    )
    ascii_outline_boost: FloatProperty(
        name='Outline Boost',
        default=0.20,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Subtle brightness boost on outline strokes so silhouettes pop clearly',
    )

    # =========================================================================
    # DITHER ENGINE SETTINGS
    # =========================================================================
    dither_pattern: EnumProperty(
        name='Pattern',
        default='BAYER8',
        items=[
            ('BAYER4', 'Bayer 4×4', 'Classic crisp 16-level ordered pixel dither', 0),
            ('BAYER8', 'Bayer 8×8', 'Fine 64-level ordered dither for rich retro gradients', 1),
            ('BAYER2', 'Bayer 2×2', 'Chunky graphic 4-level cross-hatch dither', 2),
            ('BLUENOISE', 'Blue Noise', 'Organic, film-like seamless stipple with zero grid artifacts', 3),
            ('HALFTONE', 'Halftone Dots', 'Smooth circular print / comic / risograph halftone screen', 4),
            ('LINES', 'Engraving Lines', 'Smooth angled parallel line-screen shading', 5),
        ],
    )
    dither_res_mode: EnumProperty(
        name='Grid Sizing',
        default='PIXELS',
        items=[
            ('PIXELS', 'Pixel Size', 'Set dither dot/pixel size directly in pixels', 0),
            ('WIDTH', 'Target Width', 'Keep a fixed virtual pixel width across viewport and final render', 1),
        ],
    )
    dither_pixel_size: FloatProperty(
        name='Pixel Size',
        default=2.0,
        min=1.0,
        max=24.0,
        soft_max=12.0,
        subtype='PIXEL',
        description='Size of each dither pixel (1 px = native crispness; 2-4 px = retro pixel art)',
    )
    dither_target_width: IntProperty(
        name='Target Width',
        default=480,
        min=64,
        max=1920,
        soft_min=160,
        soft_max=960,
        description='Fixed virtual horizontal resolution for consistent dither density',
    )
    dither_spread: FloatProperty(
        name='Dither Amount',
        default=1.0,
        min=0.0,
        max=1.5,
        subtype='FACTOR',
        description='0 = hard posterized bands; 1 = full balanced dithering',
    )
    dither_angle: FloatProperty(
        name='Screen Angle',
        default=math.radians(45.0),
        min=-math.pi,
        max=math.pi,
        subtype='ANGLE',
        description='Rotation angle for Halftone Dots and Engraving Lines',
    )

    # --- Dither Color & Palette ---
    dither_color_mode: EnumProperty(
        name='Color Mode',
        default='DUOTONE',
        items=[
            ('DUOTONE', 'Duotone (1-Bit)', 'Classic 2-color ink & paper dithering', 0),
            ('PALETTE', 'Palette', 'Curated 4-color retro/print palettes or Custom 3-Tone', 1),
            ('SCENE', 'Scene Color', 'Full RGB quantized retro dithering (PS1 / VGA / CGA)', 2),
            ('TINTED', 'Tinted Luma', 'Clean dithered luminance preserving smooth scene hue', 3),
        ],
    )
    dither_palette: EnumProperty(
        name='Palette',
        default='OBRA',
        items=_PALETTE_ITEMS,
        description='Choose a curated 4-stop color palette or Custom 3-Tone',
    )
    dither_light_color: FloatVectorProperty(
        name='Light Color',
        subtype='COLOR',
        size=4,
        default=(0.86, 0.78, 0.62, 1.0),
        min=0.0,
        max=1.0,
        description='Highlight / paper color',
    )
    dither_mid_color: FloatVectorProperty(
        name='Mid Color',
        subtype='COLOR',
        size=4,
        default=(0.45, 0.30, 0.20, 1.0),
        min=0.0,
        max=1.0,
        description='Midtone color (used in Custom 3-Tone palette)',
    )
    dither_dark_color: FloatVectorProperty(
        name='Dark Color',
        subtype='COLOR',
        size=4,
        default=(0.012, 0.010, 0.008, 1.0),
        min=0.0,
        max=1.0,
        description='Shadow / ink color',
    )
    dither_levels: IntProperty(
        name='Color Steps',
        default=5,
        min=2,
        max=16,
        description='Number of quantized tone levels per channel (2 = 8-color CGA, 5-6 = PS1 retro)',
    )
    dither_saturation: FloatProperty(
        name='Saturation',
        default=1.10,
        min=0.0,
        max=2.5,
        soft_max=2.0,
        description='Color saturation before dithering',
    )
    dither_brightness: FloatProperty(
        name='Brightness',
        default=1.10,
        min=0.1,
        max=4.0,
        soft_max=2.5,
        description='Color brightness multiplier before dithering',
    )

    # --- Dither Tone & Outlines ---
    dither_exposure: FloatProperty(
        name='Exposure',
        default=0.0,
        min=-6.0,
        max=6.0,
        soft_min=-3.0,
        soft_max=3.0,
        description='Exposure adjustment in stops before dithering',
    )
    dither_contrast: FloatProperty(
        name='Contrast',
        default=1.10,
        min=0.1,
        max=4.0,
        soft_max=2.5,
        description='Tonal contrast before dithering',
    )
    dither_gamma: FloatProperty(
        name='Gamma',
        default=1.0,
        min=0.2,
        max=4.0,
        soft_max=2.5,
        description='Midtone gamma curve before dithering',
    )
    dither_invert: BoolProperty(
        name='Invert Tone',
        default=False,
        description='Invert light and dark tones before dithering',
    )
    dither_outlines: BoolProperty(
        name='Ink Outlines',
        default=True,
        description='Overlay crisp 3D geometry & luminance silhouettes over the dithered image',
        update=_refresh_passes,
    )
    dither_edge_sensitivity: FloatProperty(
        name='Sensitivity',
        default=0.45,
        min=0.05,
        max=1.5,
        soft_max=1.0,
        description='Outline detection sensitivity',
    )
    dither_geo_edges: FloatProperty(
        name='Geometry Edges',
        default=0.85,
        min=0.0,
        max=1.5,
        subtype='FACTOR',
        description='Weight of 3D depth, normal creases, and object boundaries',
        update=_refresh_passes,
    )
    dither_outline_color: FloatVectorProperty(
        name='Outline Color',
        subtype='COLOR',
        size=4,
        default=(0.012, 0.010, 0.008, 1.0),
        min=0.0,
        max=1.0,
        description='Color of the ink outlines in Dither mode',
    )

    # =========================================================================
    # SHARED FINISH POLISH
    # =========================================================================
    finish_glow: FloatProperty(
        name='Glow',
        default=0.0,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Add phosphor bloom glow to bright glyphs or highlights (bypassed at 0)',
    )
    finish_scanlines: FloatProperty(
        name='Scanlines',
        default=0.0,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Subtle horizontal CRT scanline texture',
    )
    finish_vignette: FloatProperty(
        name='Vignette',
        default=0.12,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        description='Subtle cinematic edge darkening',
    )

    # =========================================================================
    # SHARED SCENE MASKING
    # =========================================================================
    world_mode: EnumProperty(
        name='World Background',
        default='EFFECT',
        options=set(),
        items=[
            ('EFFECT', 'Stylized', 'Apply the effect to the world background too', 0),
            ('ORIGINAL', 'Original World', 'Keep the original world sky or compositor background', 1),
            ('SOLID', 'Solid Color', 'Replace the world with the solid background color', 2),
            ('TRANSPARENT', 'Transparent', 'Remove the world background cleanly', 3),
        ],
        update=_refresh_passes,
    )
    clean_silhouette: BoolProperty(
        name='Clean Silhouette Edge',
        default=True,
        description='Remove original shaded antialiasing fringe around masked stylized objects',
    )
    mask_view_layer: StringProperty(
        name='Pass View Layer',
        default='',
        options=set(),
        description='View layer supplying Depth, Normal, and Object Mask passes (empty = active Render Layers)',
        update=_refresh_passes,
    )


CLASSES = (ASCII_RenderSettings,)
