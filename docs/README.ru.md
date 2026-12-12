# ASCII & Dither Render 2.0

Плагин для **Blender 5.2+ / 5.3** со стилизованным **ASCII** и **Dither** рендерингом. Работает полностью на нативных нодах композитора (CPU и GPU), поддерживает предпросмотр во вьюпорте, выборочное маскирование объектов и анимацию по ключевым кадрам.

[English](../README.md)

| ASCII — Cinematic (Векторный SDF) | ASCII — Full Color (FG + BG) |
| :---: | :---: |
| ![ASCII Cinematic](images/v2-ascii-cinematic.png) | ![ASCII Full Color](images/v2-ascii-fullcolor.png) |

| Dither — Obra 1-Bit (Bayer 8×8) | Dither — Risograph (Halftone Dots) |
| :---: | :---: |
| ![Dither Obra 1-Bit](images/v2-dither-obra.png) | ![Dither Risograph](images/v2-dither-riso.png) |

| Dither — Engraving Lines (Tinted Luma) | Выборочное маскирование объектов |
| :---: | :---: |
| ![Dither Engraving Lines](images/v2-dither-lines.png) | ![Выборочное маскирование](images/v2-selective-dither.png) |

## Установка

1. Собери или возьми архив **dist/ascii_render-2.1.0.zip** (не распаковывая).
2. В Blender открой **Edit → Preferences → Add-ons → ▼ → Install from Disk…**.
3. Выбери ZIP и включи **ASCII & Dither Render**.
4. Открой боковую панель 3D-вида **N → ASCII** (или **Render Properties → ASCII & Dither Render**) и нажми **Add ASCII & Dither Render**.

## Что переработано в 2.0

### Новый движок ASCII
- **Векторный SDF-шрифт (`Modern Mono`)**: чёткие сглаженные символы с регулировкой толщины штриха (**Stroke Weight**) в реальном времени и адаптивным антиалиасингом, плюс чёткий ретро-шрифт **Retro Pixel (8×12)**.
- **Наборы символов**: *Editorial*, *Standard*, *Minimal*, *Technical*, *Detailed*, *Shade Blocks (` ░▒▓█`)*, *Halftone Dots (` ·•◦○◎●`)* и *Custom* с автосортировкой по плотности.
- **Анти-бэндинг дизер и чистые тени**: мягкий упорядоченный Bayer-дизер по ячейкам убирает ступенчатые полосы на градиентах, а **Shadow Cutoff** оставляет тёмный фон чистым.
- **Тонкие контуры в 1 ячейку**: направленные линии (`─ │ ╱ ╲`) по яркости, логарифмической глубине, нормалям и границам объектов.
- **5 цветовых режимов**: *Scene Color* (с подсветкой ячеек *Cell BG Tint*), *Monochrome*, *Duotone*, *Full Terminal (FG+BG)* и *Original Fill*.
- **Динамический размер и глубина**: понятные ползунки *Dynamic Size* и *Depth Fade*.

### Новый эффект Dither (Дизер)
- **6 паттернов**: *Bayer 4×4*, *Bayer 8×8*, *Bayer 2×2*, бесшовный *Blue Noise 64×64* (Void-and-Cluster), *Halftone Dots* (растровые круги с углом поворота) и *Engraving Lines* (гравюрная штриховка).
- **4 цветовых режима**: *Duotone (1-Bit)*, *Palette* (7 готовых 4-цветных палитр + *Custom 3-Tone*), *Scene Color* (квантование RGB под PS1/VGA/CGA) и *Tinted Luma*.
- **Контуры**: опциональная чёткая обводка по 3D-геометрии и яркости поверх любого дизера.
- **Размер сетки**: точный *Pixel Size* или фиксированная виртуальная ширина *Target Width*.

### Удобные пресеты и финишная полировка
- **12 пресетов в один клик**: 6 для ASCII (*Cinematic*, *Terminal*, *Ink Paper*, *Full Color*, *Dots*, *Blueprint*) и 6 для Dither (*Obra 1-Bit*, *Blue Noise*, *Retro PS1*, *Game Boy*, *Risograph*, *Cyber CRT*).
- **Finish**: необязательные *Glow* (свечение Bloom, полностью пропускается при 0), *Scanlines* (ЭЛТ-строки) и *Vignette*.
- **Scene Masking**: включение/исключение отдельных объектов, 4 режима фона мира (*Stylized*, *Original World*, *Solid Color*, *Transparent*) и чистые силуэты.

## Сборка и тестирование

~~~sh
python tools/build.py
blender --background --factory-startup --command extension validate dist/ascii_render-2.1.0.zip
blender --background --factory-startup --python-exit-code 1 --python tests/test_v2_suite.py
~~~
