# ASCII & Dither Render

Native **ASCII typography** and **Dither** compositing add-on for Blender. Real-time viewport preview, CPU & GPU parity, per-object masking, keyframe animation, and a built-in **EN / RU** interface — with zero external dependencies.

**Blender 5.2+ / 5.3** · **EEVEE & Cycles** · **GPL-3.0**

[Download 2.1.0](releases/ascii_render-2.1.0.zip?raw=1) · [Русская документация](docs/README.ru.md) · [Demo Scene (.blend)](examples/ps1_alley.blend?raw=1) · [Developer Guide](docs/development.md)

| ASCII Render | Dither Render |
| :---: | :---: |
| ![ASCII Render](docs/images/ascii.png) | ![Dither Render](docs/images/dither.png) |

---

## Install

1. Download [ascii_render-2.1.0.zip](releases/ascii_render-2.1.0.zip?raw=1) (keep it zipped).
2. In Blender: **Edit → Preferences → Add-ons → ▼ → Install from Disk…** → select the ZIP and enable **ASCII & Dither Render**.
3. Open **3D Viewport → `N` → `ASCII`** (or **Render Properties → ASCII & Dither Render**) and click **Add ASCII & Dither Render**.

## Quick Start

1. **Choose Mode**: Switch between **ASCII** and **Dither** at the top of the panel, then pick one of the **6 presets**.
2. **Match Viewport to F12**: Use **Rendered** viewport shading (not *Material Preview*, which replaces your lights with a studio HDRI). If needed, click **Switch to Rendered (matches F12)** right in the panel.
3. **Set Background**: Under **Color & Background → World Background**, use **Clean Color** for isolated objects or **Stylized** for full environments.
4. **Render / Animate**: **`F12`** renders a frame, **`Ctrl+F12`** renders animation, **`I`** over any slider or color inserts a keyframe. Switch language anytime at the bottom (**`Auto | RU | EN`**).

---

## Showcase

### ASCII Styles

| **Cinematic** — Modern Mono SDF, Scene Color | **Full Color** — Foreground + Cell Background |
| :---: | :---: |
| ![ASCII Cinematic](docs/images/v2-ascii-cinematic.png) | ![ASCII Full Color](docs/images/v2-ascii-fullcolor.png) |

| **Dots** — Geometric halftone rings & circles | **Cinematic (PS1 Courtyard)** |
| :---: | :---: |
| ![ASCII Dots](docs/images/v2-ascii-dots.png) | ![PS1 ASCII Cinematic](docs/images/ps1-ascii-cinematic.png) |

| **Terminal** — Retro Pixel 8×12, Bloom & Scanlines | **Blueprint** — Thin technical strokes & 3D edges |
| :---: | :---: |
| ![PS1 ASCII Terminal](docs/images/ps1-ascii-terminal.png) | ![PS1 ASCII Blueprint](docs/images/ps1-ascii-blueprint.png) |

| **Dots (PS1 Courtyard)** | **Typography Detail** |
| :---: | :---: |
| ![PS1 ASCII Dots](docs/images/ps1-ascii-dots.png) | ![Typography detail](docs/images/typography-after.png) |

### Dither Styles

| **Retro PS1** — Bayer 4×4, Quantized RGB, Scanlines | **Obra 1-Bit** — Bayer 8×8, Duotone + 3D Outlines |
| :---: | :---: |
| ![PS1 Dither Retro PS1](docs/images/ps1-dither-ps1.png) | ![PS1 Dither Obra 1-Bit](docs/images/ps1-dither-obra.png) |

| **Game Boy** — Bayer 4×4, 4-color olive palette | |
| :---: | :---: |
| ![PS1 Dither Game Boy](docs/images/ps1-dither-gameboy.png) | Also includes **Blue Noise (64×64)**, **Halftone Dots (Risograph)**, **Engraving Lines**, **Cyber CRT**, and **Custom 3-Tone** palettes. |

---

## Settings Overview

### ASCII Mode
- **Grid & Typography**: `Modern Mono` (vector SDF with live **Stroke Weight**) or `Retro Pixel` (8×12), 8 character sets (`Editorial`, `Standard`, `Minimal`, `Technical`, `Detailed`, `Shade Blocks`, `Halftone Dots`, `Custom` + auto density sort), **Columns** (`16–400`), **Cell Aspect**, **Glyph Size**, **Dynamic Size**.
- **Color & Background**: `Scene Color` (+ optional **Cell Glow Tint**), `Monochrome`, `Duotone`, `Full Terminal (FG+BG)`, `Original Fill`, **Source** (`Lit Render` / `Flat Albedo`), **World Background** (`Clean Color`, `Stylized`, `Original Sky`, `Transparent`).
- **Light & Outlines**: **Exposure**, **Contrast**, **Gamma**, **Invert Tone**, **Smooth Gradients** (Bayer 4×4 anti-banding), **Shadow Cutoff**, **Detail Boost**, **Depth Fade**, and 1-cell directional **Outlines** (`─ │ ╱ ╲`) driven by luminance + 3D depth/normals/object ID.

### Dither Mode
- **Pattern & Resolution**: `Bayer 8×8`, `Bayer 4×4`, `Bayer 2×2`, seamless `Blue Noise (64×64)`, rotated `Halftone Dots`, `Engraving Lines`; **Sizing** (`Fixed Detail` keeps identical density in Viewport, Camera, and F12; or raw `Pixel Size`), **Dither Amount**, **Screen Angle**.
- **Color & Background**: `Duotone (1-Bit)`, `Palette` (7 curated 4-color palettes + `Custom 3-Tone`), `Scene Color (RGB)` (`2–16` steps), `Tinted Luma`, plus **World Background**.
- **Light & Outlines**: **Exposure**, **Contrast**, **Gamma**, **Invert Tone**, and 3D-aware **Ink Outlines** with custom color.

### Finish & Scene Masking (Shared)
- **Finish**: **Glow** (Bloom, bypassed at `0`), **Scanlines** (resolution-independent CRT lines), **Vignette**, **Effect Strength**.
- **Object Masking**: Toggle **Apply to Active Object** or use **Include / Exclude Selected** (also in **Object Properties → ASCII & Dither Render**) to mix stylized and normal 3D objects in one frame. **Clean Silhouette Edge** removes antialiased fringe around masked objects.

---

## How It Works

- **Native Compositor**: Zero Python per-frame image processing. All parameters use Blender drivers (`CPU` & `GPU` parity). Inactive branches (`ASCII` vs `Dither`, `Glow == 0`) are skipped via static lazy evaluation (`GeometryNodeSwitch`).
- **Vector SDF Font**: Printable ASCII (`32–126`), blocks, dots, and contour strokes are analytically baked once into a packed float OpenEXR SDF atlas (`32×48`). **Stroke Weight** shifts the SDF iso-level in real time.
- **Dither & Palettes**: Exact Bayer matrices, toroidal Void-and-Cluster `Blue Noise 64×64`, and a 4-stop Palette LUT are packed in `.blend` and sampled at exact texel centers.
- **Outlines**: Single-cell / single-pixel structure tensor combining perceptual luminance, unit-independent log-depth, normals, and object ID.
- **Masking & Preview**: One lightweight shader AOV (`ASCII_RenderMask`) handles per-object masks without duplicating materials; viewport states restore cleanly when preview is turned off or removed.

---

## Renderer Support

| Feature | EEVEE Viewport | EEVEE F12 | Cycles Viewport | Cycles F12 |
| --- | :---: | :---: | :---: | :---: |
| ASCII, Dither & Finish | Yes | Yes | Yes | Yes |
| 3D Depth / Normal Outlines | Yes | Yes | F12 only* | Yes |
| Object & World Masking | Yes | Yes | F12 only* | Yes |
| Flat Albedo (`Diffuse Color`) | Yes | Yes | F12 only* | Yes |

*\*Blender does not pass Cycles geometry passes or shader AOVs to the live viewport compositor. Click **Render F12** in the panel to preview the exact Cycles output without saving to disk.*

## Troubleshooting

- **Viewport looks different from F12**: Switch viewport shading from *Material Preview* to **Rendered** and check that your scene has lights.
- **Noisy dots on empty background**: Set **World Background → Clean Color** (default) for object scenes, or **Stylized** for full environments.
- **Image too dark or sparse**: Raise **Exposure** (`+0.3` to `+1.0`) under *Light & Outlines* or add a rim light.

---

## Build & Test

```sh
python tools/build.py
blender --background --factory-startup --command extension validate dist/ascii_render-2.1.0.zip
blender --background --factory-startup --python-exit-code 1 --python tests/test_v2_suite.py
```

[GPL-3.0-or-later](LICENSE)
