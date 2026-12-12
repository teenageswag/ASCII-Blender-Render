# Development — ASCII & Dither Render 2.1

Targets Blender 5.2+ / 5.3 native `CompositorNodeTree` API (`GeometryNodeSwitch`, `GeometryNodeIndexSwitch`, `CompositorNodeMapUV`, `CompositorNodeGlare`, `CompositorNodeImageCoordinates`, `CompositorNodeImageInfo`).

## Modules (`ascii_render/`)

| File | Role |
| --- | --- |
| `__init__.py` | Registration, reload safety, rollback, deferred migration. |
| `fonts.py` | Analytical vector SDF atlas (`Modern Mono`, 32×48 OpenEXR), `Retro Pixel` (8×12), character ramps & density sort. |
| `dither.py` | Bayer (`2×2`, `4×4`, `8×8`), Void-and-Cluster `Blue Noise 64×64`, Palette LUT, native Dither branch. |
| `outlines.py` | Multi-signal structure tensor (`Luma + Log-Depth + Normal + Surface ID`) for ASCII and Dither outlines. |
| `ascii_engine.py` | Native ASCII branch: cell averaging, Bayer 4×4 anti-banding, dynamic sizing, SDF/Pixel switch, 5 color modes. |
| `compositor.py` | Top-level node group (schema 11), lazy ASCII/Dither & Bloom switches, Finish pass, masking, drivers, upgrade & cleanup. |
| `coverage.py` | Shader AOV (`ASCII_RenderMask`) and render pass (`Depth`, `Normal`, `Diffuse Color`) lifecycle. |
| `viewport.py` | Reversible viewport preview bookmarks stored on Screen ID properties. |
| `i18n.py` | Bilingual `EN` / `RU` lookup, locale auto-detect, GC-safe dynamic enum callbacks. |
| `properties.py` | `ASCII_RenderSettings` PropertyGroup and enum integer map. |
| `operators.py` | Setup, 1-click `Switch to Rendered`, Remove, Camera Preview, Object Masking, 12 presets. |
| `ui.py` | Bilingual panels (`VIEW_3D` N-panel, Render Properties, Object Properties). |

## Commands

```sh
# Build installable extension ZIP -> dist/ascii_render-2.1.0.zip
python tools/build.py

# Validate extension archive
blender --background --factory-startup --command extension validate dist/ascii_render-2.1.0.zip

# Run end-to-end test suite (CPU/GPU parity, all presets/modes, masks, keyframes, save/reload, upgrade, remove)
blender --background --factory-startup --python-exit-code 1 --python tests/test_v2_suite.py

# Regenerate examples/ps1_alley.blend and PS1 showcase renders
blender --background --factory-startup --python-exit-code 1 --python tools/make_ps1_scene.py
```
