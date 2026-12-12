"""Lightweight bilingual (EN / RU) UI localization with auto-detection and manual override."""

import locale
import bpy

# Module-level cache prevents Python GC from invalidating dynamic EnumProperty C strings.
_ENUM_CACHE = {}


def active_lang(settings=None):
    """Return 'RU' or 'EN' based on user override or Blender's UI language."""
    choice = 'AUTO'
    if settings is not None:
        choice = getattr(settings, 'ui_language', 'AUTO')
    else:
        try:
            scene = bpy.context.scene
            if scene and hasattr(scene, 'ascii_render'):
                choice = scene.ascii_render.ui_language
        except Exception:
            pass

    if choice in {'RU', 'EN'}:
        return choice

    try:
        bl_lang = bpy.context.preferences.view.language or ''
        if bl_lang.lower().startswith('ru'):
            return 'RU'
        if bl_lang in {'', 'DEFAULT'}:
            sys_loc = (locale.getlocale()[0] or '').lower()
            if sys_loc.startswith('ru') or 'russian' in sys_loc:
                return 'RU'
    except Exception:
        pass
    return 'EN'


# Format: key -> (English, Russian)
STRINGS = {
    # Setup / Welcome
    'welcome_title': ('Stylized ASCII & Dither rendering', 'Стилизованный ASCII и Dither рендер'),
    'btn_setup': ('Add ASCII & Dither Render', 'Добавить эффект рендера'),
    'hint_f12': ('F12: frame  ·  Ctrl+F12: animation', 'F12: кадр  ·  Ctrl+F12: анимация'),

    # Top controls
    'btn_enabled': ('On', 'Вкл'),
    'btn_preview': ('Viewport', 'Вьюпорт'),
    'btn_f12_preview': ('Render F12', 'Рендер F12'),
    'btn_remove': ('Remove', 'Удалить'),
    'btn_use_rendered': ('Switch to Rendered (matches F12)', 'Включить Rendered (как на F12)'),
    'warn_solid': ('Solid mode cannot show the effect.', 'В режиме Solid эффект не отображается.'),
    'warn_material': ('Material Preview uses studio HDRI lighting and differs from F12.',
                      'Material Preview использует студийный свет — вид отличается от F12.'),
    'warn_camera_hint': ('Press Numpad 0 to enter Camera View.', 'Нажмите Numpad 0 для вида из камеры.'),
    'warn_compositing': ('Render Compositing is disabled.', 'Композитинг рендера выключен.'),
    'btn_enable_comp': ('Enable Compositing', 'Включить композитинг'),
    'warn_cycles_live': ('Cycles viewport has no 3D passes (F12 has full outlines & world mask).',
                         'Во вьюпорте Cycles нет 3D-проходов (на F12 контуры и фон работают полностью).'),
    'warn_empty_ramp': ('Empty custom ramp: using Editorial.', 'Пустой набор: используется Editorial.'),
    'warn_cycles_albedo': ('Cycles viewport uses Lit; F12 uses Flat Albedo.',
                           'Во вьюпорте Cycles: свет сцены; на F12: плоский цвет.'),

    # Section Headers
    'sec_ascii_grid': ('Grid & Typography', 'Сетка и шрифт'),
    'sec_dither_grid': ('Pattern & Resolution', 'Паттерн и детализация'),
    'sec_color': ('Color & Background', 'Цвет и фон'),
    'sec_tone': ('Light & Outlines', 'Свет и контуры'),
    'sec_finish': ('Finish & Objects', 'Финиш и объекты'),

    # Labels (Property overrides)
    'lbl_font': ('Font', 'Шрифт'),
    'lbl_chars': ('Characters', 'Символы'),
    'lbl_custom_ramp': ('Custom Ramp', 'Свои символы'),
    'lbl_sort_density': ('Auto-Sort by Density', 'Сортировать по плотности'),
    'lbl_columns': ('Columns', 'Колонки (детализация)'),
    'lbl_cell_aspect': ('Cell Aspect', 'Пропорция ячейки'),
    'lbl_glyph_scale': ('Glyph Size', 'Размер символов'),
    'lbl_stroke_weight': ('Stroke Weight', 'Толщина линий'),
    'lbl_dynamic_size': ('Dynamic Size', 'Динамический размер'),

    'lbl_pattern': ('Pattern', 'Паттерн'),
    'lbl_dither_width': ('Detail Width', 'Детализация (ширина)'),
    'lbl_dither_px': ('Pixel Size', 'Размер пикселя'),
    'lbl_dither_res_mode': ('Sizing', 'Масштаб сетки'),
    'lbl_dither_spread': ('Dither Amount', 'Сила дизера'),
    'lbl_dither_angle': ('Screen Angle', 'Угол растра'),

    'lbl_color_mode': ('Color Mode', 'Режим цвета'),
    'lbl_color_source': ('Source', 'Источник цвета'),
    'lbl_brightness': ('Brightness', 'Яркость цвета'),
    'lbl_saturation': ('Saturation', 'Насыщенность'),
    'lbl_cell_bg_tint': ('Cell Glow Tint', 'Подсветка фона ячеек'),
    'lbl_term_bg_dark': ('Cell BG Darkness', 'Затемнение фона ячеек'),
    'lbl_ink': ('Ink Color', 'Цвет символов'),
    'lbl_ink_highlight': ('Highlight Ink', 'Светлый цвет'),
    'lbl_ink_shadow': ('Shadow Ink', 'Тёмный цвет'),
    'lbl_background': ('Background', 'Цвет фона'),
    'lbl_world': ('World Background', 'Фон мира'),
    'lbl_palette': ('Palette', 'Палитра'),
    'lbl_light_color': ('Light Color', 'Светлый цвет'),
    'lbl_mid_color': ('Midtone Color', 'Средний цвет'),
    'lbl_dark_color': ('Dark Color', 'Тёмный цвет'),
    'lbl_shadow_color': ('Shadow Color', 'Цвет теней'),
    'lbl_levels': ('Color Steps', 'Уровни цвета'),
    'lbl_tone_steps': ('Tone Steps', 'Ступени тона'),

    'lbl_exposure': ('Exposure', 'Экспозиция'),
    'lbl_contrast': ('Contrast', 'Контраст'),
    'lbl_gamma': ('Gamma', 'Гамма'),
    'lbl_invert': ('Invert Tone', 'Инвертировать тон'),
    'lbl_shadow_cutoff': ('Shadow Cutoff', 'Отсечение теней'),
    'lbl_tone_dither': ('Smooth Gradients', 'Сгладить переходы'),
    'lbl_detail': ('Detail Boost', 'Усиление деталей'),
    'lbl_depth_fade': ('Depth Fade', 'Туман по глубине'),
    'lbl_depth_range': ('Depth Distance', 'Дальность глубины'),
    'lbl_outlines': ('Outlines', 'Контуры'),
    'lbl_sensitivity': ('Sensitivity', 'Чувствительность'),
    'lbl_geo_edges': ('3D Geometry Edges', '3D-геометрия (грани)'),
    'lbl_outline_boost': ('Outline Highlight', 'Яркость контуров'),
    'lbl_outline_color': ('Outline Color', 'Цвет контуров'),

    'lbl_glow': ('Glow', 'Свечение (Bloom)'),
    'lbl_scanlines': ('Scanlines', 'Сканлайны (CRT)'),
    'lbl_vignette': ('Vignette', 'Виньетка'),
    'lbl_strength': ('Effect Strength', 'Сила эффекта'),
    'lbl_active_obj': ('Apply to Active Object', 'Применять к активному объекту'),
    'btn_include_sel': ('Include Selected', 'Включить выделенные'),
    'btn_exclude_sel': ('Exclude Selected', 'Исключить выделенные'),
    'lbl_clean_edge': ('Clean Silhouette Edge', 'Чистые края силуэта'),
    'lbl_pass_layer': ('Pass View Layer', 'Слой проходов'),
    'lbl_language': ('Language', 'Язык'),

    # Presets (ASCII)
    'pre_ASCII_CINEMATIC': ('Cinematic', 'Кино'),
    'pre_ASCII_TERMINAL': ('Terminal', 'Терминал'),
    'pre_ASCII_EDITORIAL': ('Ink Paper', 'Бумага'),
    'pre_ASCII_FULLCOLOR': ('Full Color', 'Полный цвет'),
    'pre_ASCII_DOTS': ('Dots', 'Точки'),
    'pre_ASCII_BLUEPRINT': ('Blueprint', 'Чертёж'),

    # Presets (Dither)
    'pre_DITHER_OBRA': ('Obra 1-Bit', 'Obra 1-Bit'),
    'pre_DITHER_BLUENOISE': ('Blue Noise', 'Blue Noise'),
    'pre_DITHER_PS1': ('Retro PS1', 'Ретро PS1'),
    'pre_DITHER_GAMEBOY': ('Game Boy', 'Game Boy'),
    'pre_DITHER_RISO': ('Risograph', 'Ризограф'),
    'pre_DITHER_CYBER': ('Cyber CRT', 'Кибер CRT'),
}


def tr(key, settings=None):
    pair = STRINGS.get(key)
    if pair is None:
        return key
    return pair[1] if active_lang(settings) == 'RU' else pair[0]


def make_enum_callback(group_key, spec):
    """Build a dynamic EnumProperty items callback with safe C-string caching.

    spec: tuple of (identifier, en_name, ru_name, en_desc, ru_desc, icon, number)
          or 6-tuple without icon.
    """
    def _items(self, context):
        lang = active_lang(self if hasattr(self, 'ui_language') else None)
        cache_key = (group_key, lang)
        cached = _ENUM_CACHE.get(cache_key)
        if cached is not None:
            return cached
        is_ru = (lang == 'RU')
        result = []
        for entry in spec:
            if len(entry) == 7:
                ident, en_n, ru_n, en_d, ru_d, icon, num = entry
                result.append((ident, ru_n if is_ru else en_n, ru_d if is_ru else en_d, icon, num))
            else:
                ident, en_n, ru_n, en_d, ru_d, num = entry
                result.append((ident, ru_n if is_ru else en_n, ru_d if is_ru else en_d, num))
        _ENUM_CACHE[cache_key] = result
        return result
    return _items
