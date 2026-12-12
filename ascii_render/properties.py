"""Clean, bilingual, artist-friendly scene settings for ASCII & Dither Render."""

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

from . import compositor, dither, i18n


def _refresh_atlas(self, context):
    compositor.refresh_atlas(self.id_data)


def _refresh_passes(self, context):
    from .coverage import sync_scene
    sync_scene(self.id_data)


def _refresh_preview(self, context):
    from .viewport import sync_all
    sync_all()


def _refresh_ui(self, context):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            area.tag_redraw()


def object_ascii_get(obj):
    from .coverage import EXCLUDE_KEY
    return not bool(obj.get(EXCLUDE_KEY, 0))


def object_ascii_set(obj, value):
    from .coverage import EXCLUDE_KEY, sync_scene
    obj[EXCLUDE_KEY] = float(not value)
    obj.update_tag()
    for scene in obj.users_scene:
        sync_scene(scene)


# Bilingual enum specifications: (id, EN, RU, EN_desc, RU_desc, [icon], int_value)
_SPEC_EFFECT_MODE = (
    ('ASCII', 'ASCII', 'ASCII', 'Stylized ASCII typography, blocks, or halftone dots',
     'Стилизованный ASCII-рендер (шрифты, блоки, точки)', 'FONT_DATA', 0),
    ('DITHER', 'Dither', 'Dither (Дизер)', 'Stylized Bayer, Blue Noise, Halftone, or Line dithering',
     'Дизеринг: Bayer, Blue Noise, растровые точки и гравюра', 'TEXTURE', 1),
)
_SPEC_PREVIEW_MODE = (
    ('ALWAYS', 'Whole View', 'Весь вид', 'Preview in free navigation and camera view',
     'Предпросмотр и в свободном виде, и в камере', 0),
    ('CAMERA', 'Camera Only', 'Только камера', 'Preview only inside the camera frame (Numpad 0)',
     'Предпросмотр только внутри рамки камеры (Numpad 0)', 1),
)
_SPEC_GRID_MODE = (
    ('COLUMNS', 'Columns', 'Колонки', 'Same character count in viewport and final render',
     'Одинаковое число символов во вьюпорте и на рендере', 0),
    ('PIXELS', 'Cell Pixels', 'Пиксели', 'Fixed cell pixel width',
     'Фиксированная ширина ячейки в пикселях', 1),
)
_SPEC_FONT_STYLE = (
    ('MODERN', 'Modern Mono', 'Modern Mono', 'Smooth vector SDF font with adjustable stroke weight',
     'Гладкий векторный SDF-шрифт с настройкой толщины линий', 0),
    ('PIXEL', 'Retro Pixel', 'Ретро Пиксель', 'Crisp hard-edged 8x12 terminal pixel font',
     'Чёткий пиксельный шрифт 8×12 в стиле терминала', 1),
)
_SPEC_CHARSET = (
    ('EDITORIAL', 'Editorial', 'Editorial (Чистый)', 'Balanced modern ramp ( .,:;i1tfLCG08@)',
     'Сбалансированный современный набор ( .,:;i1tfLCG08@)', 0),
    ('STANDARD', 'Standard', 'Стандартный', 'Classic 10-character ASCII ramp ( .:-=+*#%@)',
     'Классический ASCII-набор ( .:-=+*#%@)', 1),
    ('MINIMAL', 'Minimal', 'Минимализм', 'Clean bold 7-character ramp ( .:+xX#)',
     'Лаконичный набор из 7 символов ( .:+xX#)', 2),
    ('TECHNICAL', 'Technical', 'Технический', 'Geometric engineering symbols ( .-+*/=#@)',
     'Геометрические символы для чертежей ( .-+*/=#@)', 3),
    ('DETAILED', 'Detailed', 'Детальный', 'Extended 68-character full ASCII ramp',
     'Расширенный набор из 68 символов ASCII', 4),
    ('BLOCKS', 'Shade Blocks', 'Блоки (░▒▓█)', 'Geometric stipple & solid blocks ( ░▒▓█)',
     'Геометрические блоки плотности ( ░▒▓█)', 5),
    ('DOTS', 'Halftone Dots', 'Точки (·•◦○◎●)', 'Circular rings & dots ( ·•◦○◎●)',
     'Круги и кольца разного размера ( ·•◦○◎●)', 6),
    ('CUSTOM', 'Custom', 'Свои символы', 'Type your own character sequence',
     'Задать собственный набор символов', 7),
)
_SPEC_ASCII_COLOR = (
    ('SCENE', 'Scene Color', 'Цвет сцены', 'Vibrant scene colors on background',
     'Цвета сцены на выбранном фоне', 0),
    ('MONO', 'Monochrome', 'Монохром', 'Single ink color over background',
     'Один цвет символов на фоне', 1),
    ('DUOTONE', 'Duotone', 'Дуотон', 'Blend between Shadow Ink and Highlight Ink',
     'Плавный градиент от тёмного цвета к светлому', 2),
    ('TERMINAL', 'Full Terminal', 'Полный цвет (FG+BG)', 'Both glyph ink and cell background use scene colors',
     'Цвета сцены и на символах, и на фоне каждой ячейки', 3),
    ('ORIGINAL', 'Original Fill', 'Оригинал в маске', 'Show original 3D shading through glyph cutouts',
     'Оригинальный 3D-рендер внутри контура символов', 4),
)
_SPEC_COLOR_SOURCE = (
    ('COMBINED', 'Lit Render', 'С освещением', 'Use final shaded & lit scene colors',
     'Использовать итоговые цвета со светом и тенями', 0),
    ('DIFFUSE', 'Flat Albedo', 'Чистый цвет (Albedo)', 'Use unlit diffuse color (EEVEE live & Cycles F12)',
     'Плоский цвет материалов без теней', 1),
)
_SPEC_DITHER_PATTERN = (
    ('BAYER4', 'Bayer 4×4', 'Bayer 4×4', 'Classic crisp 16-level ordered pixel dither',
     'Классический чёткий пиксельный дизер 4×4', 0),
    ('BAYER8', 'Bayer 8×8', 'Bayer 8×8', 'Fine 64-level ordered dither for smooth gradients',
     'Детальный упорядоченный дизер 8×8 (как Obra Dinn)', 1),
    ('BAYER2', 'Bayer 2×2', 'Bayer 2×2', 'Chunky graphic 4-level cross-hatch dither',
     'Крупная графичная сетка 2×2', 2),
    ('BLUENOISE', 'Blue Noise', 'Blue Noise (Зерно)', 'Organic seamless stipple with zero grid pattern',
     'Органичное зерно без повторяющейся решётки', 3),
    ('HALFTONE', 'Halftone Dots', 'Растровые точки', 'Smooth circular print / comic / risograph dots',
     'Гладкие круглые точки как в печати и комиксах', 4),
    ('LINES', 'Engraving Lines', 'Гравюра (Линии)', 'Smooth angled parallel engraving lines',
     'Параллельная гравюрная штриховка под углом', 5),
)
_SPEC_DITHER_RES = (
    ('PIXELS', 'Pixel Size', 'В пикселях', 'Set size in raw pixels (varies with output resolution)',
     'Размер в сырых пикселях (зависит от разрешения)', 0),
    ('WIDTH', 'Fixed Detail', 'Одинаково везде', 'Consistent visual scale in Viewport, Camera, and F12',
     'Одинаковый масштаб во вьюпорте, камере и на F12', 1),
)
_SPEC_DITHER_COLOR = (
    ('DUOTONE', 'Duotone (1-Bit)', 'Дуотон (1-Bit)', 'Classic 2-color ink & paper dithering',
     'Классический двухцветный дизер (светлый + тёмный)', 0),
    ('PALETTE', 'Palette', 'Палитра', 'Curated 4-color palettes or Custom 3-Tone',
     'Готовые 4-цветные палитры или своя 3-цветная', 1),
    ('SCENE', 'Scene Color (RGB)', 'Цвет сцены (RGB)', 'Quantized RGB retro dithering (PS1 / VGA)',
     'Полноцветное ретро-квантование RGB (PS1 / VGA)', 2),
    ('TINTED', 'Tinted Luma', 'Цветной тон', 'Dithered luminance preserving clean scene colors',
     'Дизеринг яркости с сохранением чистых цветов сцены', 3),
)
_SPEC_PALETTE = tuple(
    (key, label, label, f'Curated 4-tone {label} palette', f'Готовая 4-цветная палитра {label}', idx)
    for idx, (key, label, _) in enumerate(dither.PALETTE_DEFS)
) + (
    ('CUSTOM', 'Custom 3-Tone', 'Своя (3 цвета)', 'Pick Dark, Mid, and Light colors',
     'Выбрать тёмный, средний и светлый цвета вручную', len(dither.PALETTE_DEFS)),
)
_SPEC_WORLD = (
    ('EFFECT', 'Stylized', 'Как эффект', 'Apply the effect to the world background too',
     'Применять эффект и к фону мира', 0),
    ('ORIGINAL', 'Original Sky', 'Оригинальный фон', 'Keep the original world sky or compositor background',
     'Оставить исходный фон мира без эффекта', 1),
    ('SOLID', 'Clean Color', 'Чистый цвет фона', 'Clean solid background color behind 3D objects',
     'Ровный чистый цвет фона за 3D-объектами (без шума)', 2),
    ('TRANSPARENT', 'Transparent', 'Прозрачный', 'Remove the world background cleanly (RGBA)',
     'Убрать фон мира (прозрачность для PNG/EXR)', 3),
)

ENUM_VALUE_MAP = {}
for _prop_name, _spec in (
    ('effect_mode', _SPEC_EFFECT_MODE),
    ('preview_mode', _SPEC_PREVIEW_MODE),
    ('ascii_grid_mode', _SPEC_GRID_MODE),
    ('ascii_font_style', _SPEC_FONT_STYLE),
    ('ascii_charset', _SPEC_CHARSET),
    ('ascii_color_mode', _SPEC_ASCII_COLOR),
    ('ascii_color_source', _SPEC_COLOR_SOURCE),
    ('dither_pattern', _SPEC_DITHER_PATTERN),
    ('dither_res_mode', _SPEC_DITHER_RES),
    ('dither_color_mode', _SPEC_DITHER_COLOR),
    ('dither_palette', _SPEC_PALETTE),
    ('world_mode', _SPEC_WORLD),
):
    ENUM_VALUE_MAP[_prop_name] = {entry[0]: entry[-1] for entry in _spec}


def enum_int_value(settings, prop_name):
    """Safely return integer enum index for static or dynamic EnumProperty."""
    val = getattr(settings, prop_name)
    mapping = ENUM_VALUE_MAP.get(prop_name)
    if mapping is not None and val in mapping:
        return mapping[val]
    rna_prop = settings.bl_rna.properties[prop_name]
    for item in rna_prop.enum_items:
        if item.identifier == val:
            return item.value
    return 0


class ASCII_RenderSettings(bpy.types.PropertyGroup):
    # --- Language & Top-Level ---
    ui_language: EnumProperty(
        name='Language',
        default='AUTO',
        options=set(),
        items=[
            ('AUTO', 'Auto', 'Follow Blender UI language automatically'),
            ('RU', 'RU', 'Интерфейс на русском языке'),
            ('EN', 'EN', 'English interface'),
        ],
        update=_refresh_ui,
    )
    enabled: BoolProperty(
        name='Enable Effect',
        default=True,
        description='Apply the stylized effect to the scene compositor output',
        update=_refresh_preview,
    )
    effect_mode: EnumProperty(
        name='Effect',
        default=0,
        items=i18n.make_enum_callback('effect_mode', _SPEC_EFFECT_MODE),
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
        description='Show live effect preview in 3D viewports (use Rendered shading to match F12)',
        update=_refresh_preview,
    )
    preview_mode: EnumProperty(
        name='Preview Area',
        default=0,
        options=set(),
        items=i18n.make_enum_callback('preview_mode', _SPEC_PREVIEW_MODE),
        update=_refresh_preview,
    )

    # =========================================================================
    # ASCII ENGINE SETTINGS
    # =========================================================================
    ascii_grid_mode: EnumProperty(
        name='Grid Sizing',
        default=0,
        items=i18n.make_enum_callback('ascii_grid_mode', _SPEC_GRID_MODE),
    )
    ascii_columns: IntProperty(
        name='Columns',
        default=120,
        min=16,
        max=400,
        soft_min=36,
        soft_max=220,
        description='Character columns across the frame (more columns = finer detail)',
    )
    ascii_cell_pixels: FloatProperty(
        name='Cell Width',
        default=10.0,
        min=4.0,
        max=64.0,
        subtype='PIXEL',
    )
    ascii_cell_aspect: FloatProperty(
        name='Cell Aspect',
        default=1.5,
        min=0.6,
        max=2.5,
        description='Height-to-width ratio of each cell (1.5 for letters, 1.0 for square dots)',
    )
    ascii_font_style: EnumProperty(
        name='Font Style',
        default=0,
        items=i18n.make_enum_callback('ascii_font_style', _SPEC_FONT_STYLE),
    )
    ascii_charset: EnumProperty(
        name='Characters',
        default=0,
        options=set(),
        items=i18n.make_enum_callback('ascii_charset', _SPEC_CHARSET),
        update=_refresh_atlas,
    )
    ascii_custom_chars: StringProperty(
        name='Custom Ramp',
        default=' .,:;i1tfLCG08@',
        maxlen=128,
        options=set(),
        update=_refresh_atlas,
    )
    ascii_sort_density: BoolProperty(
        name='Auto-Sort by Density',
        default=True,
        options=set(),
        update=_refresh_atlas,
    )
    ascii_glyph_scale: FloatProperty(
        name='Glyph Size',
        default=0.92,
        min=0.35,
        max=1.12,
        subtype='FACTOR',
    )
    ascii_stroke_weight: FloatProperty(
        name='Stroke Weight',
        default=0.54,
        min=0.12,
        max=1.0,
        subtype='FACTOR',
    )
    ascii_dynamic_size: FloatProperty(
        name='Dynamic Size',
        default=0.35,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        update=_refresh_passes,
    )

    # --- ASCII Color ---
    ascii_color_mode: EnumProperty(
        name='Color Mode',
        default=0,
        items=i18n.make_enum_callback('ascii_color_mode', _SPEC_ASCII_COLOR),
        update=_refresh_passes,
    )
    ascii_color_source: EnumProperty(
        name='Color Source',
        default=0,
        options=set(),
        items=i18n.make_enum_callback('ascii_color_source', _SPEC_COLOR_SOURCE),
        update=_refresh_passes,
    )
    ascii_foreground: FloatVectorProperty(
        name='Ink Color',
        subtype='COLOR',
        size=4,
        default=(0.82, 0.96, 0.88, 1.0),
        min=0.0,
        max=1.0,
    )
    ascii_foreground_shadow: FloatVectorProperty(
        name='Shadow Ink',
        subtype='COLOR',
        size=4,
        default=(0.14, 0.28, 0.62, 1.0),
        min=0.0,
        max=1.0,
    )
    ascii_background: FloatVectorProperty(
        name='Background',
        subtype='COLOR',
        size=4,
        default=(0.006, 0.009, 0.015, 1.0),
        min=0.0,
        max=1.0,
    )
    ascii_color_brightness: FloatProperty(
        name='Brightness',
        default=1.55,
        min=0.1,
        max=5.0,
        soft_max=3.0,
    )
    ascii_saturation: FloatProperty(
        name='Saturation',
        default=1.08,
        min=0.0,
        max=2.5,
        soft_max=2.0,
    )
    ascii_cell_bg_tint: FloatProperty(
        name='Cell Glow Tint',
        default=0.0,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
    )
    ascii_terminal_bg_dark: FloatProperty(
        name='BG Darkness',
        default=0.76,
        min=0.2,
        max=0.98,
        subtype='FACTOR',
    )
    transparent_background: BoolProperty(
        name='Transparent Background',
        default=False,
    )

    # --- ASCII Tone, Depth & Outlines ---
    ascii_exposure: FloatProperty(
        name='Exposure',
        default=0.30,
        min=-6.0,
        max=6.0,
        soft_min=-3.0,
        soft_max=3.0,
    )
    ascii_contrast: FloatProperty(
        name='Contrast',
        default=1.10,
        min=0.1,
        max=4.0,
        soft_max=2.5,
    )
    ascii_gamma: FloatProperty(
        name='Gamma',
        default=1.10,
        min=0.2,
        max=4.0,
        soft_max=2.5,
    )
    ascii_invert: BoolProperty(
        name='Invert Tone',
        default=False,
    )
    ascii_shadow_cutoff: FloatProperty(
        name='Shadow Cutoff',
        default=0.01,
        min=0.0,
        max=0.60,
        subtype='FACTOR',
    )
    ascii_tone_dither: FloatProperty(
        name='Smooth Gradients',
        default=0.35,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
    )
    ascii_detail: FloatProperty(
        name='Detail Boost',
        default=0.22,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
    )
    ascii_depth_fade: FloatProperty(
        name='Depth Fade',
        default=0.15,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
        update=_refresh_passes,
    )
    ascii_depth_range: FloatProperty(
        name='Depth Distance',
        default=14.0,
        min=0.1,
        max=500.0,
        soft_max=60.0,
        subtype='DISTANCE',
    )
    ascii_outlines: BoolProperty(
        name='Outlines',
        default=True,
        update=_refresh_passes,
    )
    ascii_edge_sensitivity: FloatProperty(
        name='Sensitivity',
        default=0.45,
        min=0.05,
        max=1.5,
        soft_max=1.0,
    )
    ascii_geo_edges: FloatProperty(
        name='3D Geometry Edges',
        default=0.80,
        min=0.0,
        max=1.5,
        subtype='FACTOR',
        update=_refresh_passes,
    )
    ascii_outline_boost: FloatProperty(
        name='Outline Highlight',
        default=0.22,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
    )

    # =========================================================================
    # DITHER ENGINE SETTINGS
    # =========================================================================
    dither_pattern: EnumProperty(
        name='Pattern',
        default=1,  # BAYER8
        items=i18n.make_enum_callback('dither_pattern', _SPEC_DITHER_PATTERN),
    )
    dither_res_mode: EnumProperty(
        name='Sizing',
        default=1,  # WIDTH (resolution-independent WYSIWYG across Viewport/Camera/F12!)
        items=i18n.make_enum_callback('dither_res_mode', _SPEC_DITHER_RES),
    )
    dither_pixel_size: FloatProperty(
        name='Pixel Size',
        default=2.0,
        min=1.0,
        max=24.0,
        soft_max=12.0,
        subtype='PIXEL',
    )
    dither_target_width: IntProperty(
        name='Detail Width',
        default=480,
        min=80,
        max=1920,
        soft_min=160,
        soft_max=960,
        description='Virtual horizontal resolution — identical density in Viewport, Camera, and F12',
    )
    dither_spread: FloatProperty(
        name='Dither Amount',
        default=1.0,
        min=0.0,
        max=1.5,
        subtype='FACTOR',
    )
    dither_angle: FloatProperty(
        name='Screen Angle',
        default=math.radians(45.0),
        min=-math.pi,
        max=math.pi,
        subtype='ANGLE',
    )

    # --- Dither Color & Palette ---
    dither_color_mode: EnumProperty(
        name='Color Mode',
        default=0,  # DUOTONE
        items=i18n.make_enum_callback('dither_color_mode', _SPEC_DITHER_COLOR),
    )
    dither_palette: EnumProperty(
        name='Palette',
        default=1,  # OBRA
        items=i18n.make_enum_callback('dither_palette', _SPEC_PALETTE),
    )
    dither_light_color: FloatVectorProperty(
        name='Light Color',
        subtype='COLOR',
        size=4,
        default=(0.92, 0.84, 0.68, 1.0),
        min=0.0,
        max=1.0,
    )
    dither_mid_color: FloatVectorProperty(
        name='Mid Color',
        subtype='COLOR',
        size=4,
        default=(0.45, 0.30, 0.20, 1.0),
        min=0.0,
        max=1.0,
    )
    dither_dark_color: FloatVectorProperty(
        name='Dark Color',
        subtype='COLOR',
        size=4,
        default=(0.008, 0.007, 0.006, 1.0),
        min=0.0,
        max=1.0,
    )
    dither_levels: IntProperty(
        name='Color Steps',
        default=5,
        min=2,
        max=16,
    )
    dither_saturation: FloatProperty(
        name='Saturation',
        default=1.12,
        min=0.0,
        max=2.5,
        soft_max=2.0,
    )
    dither_brightness: FloatProperty(
        name='Brightness',
        default=1.15,
        min=0.1,
        max=4.0,
        soft_max=2.5,
    )

    # --- Dither Tone & Outlines ---
    dither_exposure: FloatProperty(
        name='Exposure',
        default=0.10,
        min=-6.0,
        max=6.0,
        soft_min=-3.0,
        soft_max=3.0,
    )
    dither_contrast: FloatProperty(
        name='Contrast',
        default=1.15,
        min=0.1,
        max=4.0,
        soft_max=2.5,
    )
    dither_gamma: FloatProperty(
        name='Gamma',
        default=1.05,
        min=0.2,
        max=4.0,
        soft_max=2.5,
    )
    dither_invert: BoolProperty(
        name='Invert Tone',
        default=False,
    )
    dither_outlines: BoolProperty(
        name='Outlines',
        default=True,
        update=_refresh_passes,
    )
    dither_edge_sensitivity: FloatProperty(
        name='Sensitivity',
        default=0.45,
        min=0.05,
        max=1.5,
        soft_max=1.0,
    )
    dither_geo_edges: FloatProperty(
        name='3D Geometry Edges',
        default=0.88,
        min=0.0,
        max=1.5,
        subtype='FACTOR',
        update=_refresh_passes,
    )
    dither_outline_color: FloatVectorProperty(
        name='Outline Color',
        subtype='COLOR',
        size=4,
        default=(0.008, 0.007, 0.006, 1.0),
        min=0.0,
        max=1.0,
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
    )
    finish_scanlines: FloatProperty(
        name='Scanlines',
        default=0.0,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
    )
    finish_vignette: FloatProperty(
        name='Vignette',
        default=0.12,
        min=0.0,
        max=1.0,
        subtype='FACTOR',
    )

    # =========================================================================
    # SHARED SCENE MASKING
    # =========================================================================
    world_mode: EnumProperty(
        name='World Background',
        default=2,  # SOLID (clean background behind objects by default — no grey sky clutter!)
        options=set(),
        items=i18n.make_enum_callback('world_mode', _SPEC_WORLD),
        update=_refresh_passes,
    )
    clean_silhouette: BoolProperty(
        name='Clean Silhouette Edge',
        default=True,
    )
    mask_view_layer: StringProperty(
        name='Pass View Layer',
        default='',
        options=set(),
        update=_refresh_passes,
    )


CLASSES = (ASCII_RenderSettings,)
