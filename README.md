# ASCII & Dither Render 2.0

Stylized **ASCII typography** and **Dither** rendering for Blender, running natively in Blender's CPU & GPU compositor with live viewport preview, per-object masking, and animation support.

**Blender 5.2+ / 5.3** · **EEVEE & Cycles** · **GPL-3.0**

[Русская документация](docs/README.ru.md)

| ASCII — Cinematic (Vector SDF) | ASCII — Full Terminal Color |
| :---: | :---: |
| ![ASCII Cinematic](docs/images/v2-ascii-cinematic.png) | ![ASCII Full Color](docs/images/v2-ascii-fullcolor.png) |

| Dither — Obra 1-Bit (Bayer 8×8) | Dither — Risograph (Halftone Dots) |
| :---: | :---: |
| ![Dither Obra 1-Bit](docs/images/v2-dither-obra.png) | ![Dither Risograph](docs/images/v2-dither-riso.png) |

| Dither — Engraving Lines (Tinted Luma) | Selective Object Masking |
| :---: | :---: |
| ![Dither Engraving Lines](docs/images/v2-dither-lines.png) | ![Selective Dither Masking](docs/images/v2-selective-dither.png) |

## Install

1. Build or download **dist/ascii_render-2.0.0.zip** (keep it zipped).
2. In Blender: **Edit → Preferences → Add-ons → ▼ → Install from Disk…**
3. Select the ZIP and enable **ASCII & Dither Render**.
4. Open **N → ASCII** in the 3D Viewport (or **Render Properties → ASCII & Dither Render**) and click **Add ASCII & Dither Render**.

## What's New in 2.0

### Rebuilt ASCII Engine
- **Analytical Vector SDF Typography (`Modern Mono`)**: Crisp, smooth geometric monospace font with real-time **Stroke Weight** and output-pixel-accurate antialiasing, plus a sharp **Retro Pixel (8×12)** mode.
- **Curated Character Sets**: *Editorial*, *Standard*, *Minimal*, *Technical*, *Detailed*, *Shade Blocks (` ░▒▓█`)*, *Halftone Dots (` ·•◦○◎●`)*, and *Custom* with automatic ink-density sorting.
- **Anti-Banding Cell Dither & Clean Shadows**: Subtle Bayer 4×4 cell dithering removes flat character bands on smooth 3D gradients, while **Shadow Cutoff** creates clean negative space.
- **Single-Cell Geometry Outlines**: Sharp 1-cell directional strokes (`─ │ ╱ ╲`) combining luminance, relative log-depth, surface normals, and object boundaries.
- **Five Color Modes**: *Scene Color* (with HDR-safe *Cell BG Tint*), *Monochrome*, *Duotone*, *Full Terminal (FG+BG)*, and *Original Fill*.
- **Dynamic Sizing & Depth Fade**: Simple, intuitive sliders without conflicting scale parameters.

### New First-Class Dither Effect
- **Six Patterns**: *Bayer 4×4*, *Bayer 8×8*, *Bayer 2×2*, seamless 64×64 Void-and-Cluster *Blue Noise*, smooth rotated *Halftone Dots*, and *Engraving Lines*.
- **Four Color Modes**: *Duotone (1-Bit)*, *Palette* (7 curated 4-tone palettes + *Custom 3-Tone*), *Scene Color* (quantized RGB for PS1/VGA/CGA), and *Tinted Luma*.
- **Crisp Ink Outlines**: Optional 1-pixel geometry & luminance outlines over any dither pattern.
- **Flexible Resolution**: Direct *Pixel Size* or resolution-independent *Target Width*.

### Shared Polish & Clean Workflow
- **12 One-Click Presets**: 6 for ASCII (*Cinematic*, *Terminal*, *Ink Paper*, *Full Color*, *Dots*, *Blueprint*) and 6 for Dither (*Obra 1-Bit*, *Blue Noise*, *Retro PS1*, *Game Boy*, *Risograph*, *Cyber CRT*).
- **Optional Finish**: Phosphor *Glow* (statically bypassed at 0), CRT *Scanlines*, and *Vignette*.
- **Scene Masking**: Per-object include/exclude, 4 World Background modes (*Stylized*, *Original*, *Solid Color*, *Transparent*), and clean silhouette edges.
- **Zero External Dependencies**: Pure native Blender compositor nodes with static lazy evaluation and CPU/GPU parity.

## Build & Test

~~~sh
python tools/build.py
blender --background --factory-startup --command extension validate dist/ascii_render-2.0.0.zip
blender --background --factory-startup --python-exit-code 1 --python tests/test_v2_suite.py
~~~
