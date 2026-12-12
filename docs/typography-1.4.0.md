# Expressive typography — 1.4.0

The old Surface renderer changed glyph scale only within a narrow range and
sampled a small bitmap with nearest interpolation. Its padding limited actual
ink to 10×14 pixels inside a 16×24 atlas cell. Local adaptation also pushed flat
dark regions toward middle gray, producing an unnecessarily busy background.

The new renderer uses a signed-distance atlas generated from the boundary of
each glyph's bitmap shape. Internal shared edges are removed before measuring
distance, so adjoining squares do not produce seams. The packed atlas uses
floating-point OpenEXR to retain negative distances after saving a .blend.
Only atlas creation uses Blender's bundled NumPy; rendering uses native nodes.

## Controls

Start with **Cinematic** (scene color) or **Ink** (monochrome). Both enable
Surface matching and Expressive Typography without changing object exclusions,
World mode, scene lighting or the scene's view transform.

![Ink preset with variable-size monochrome glyphs](images/typography-ink.png)

| Control | Effect |
| --- | --- |
| Expressive Typography | Enable the new sizing, rasterization and tone treatment |
| Minimum / Maximum Scale | Smallest/largest fill body relative to the cell |
| Scale Variation | Blend between uniform sizing and the computed per-surface sizes |
| Size by Depth | Reduce distant fill size independently of its color |
| Depth Reference | Scene distance where proximity reaches its midpoint |
| Contour Size | Keep outlines readable independently of fill brightness |
| Shadow Cutoff / Transition | Fade low-density fill smoothly to empty space |
| Distance Fade | Reduce distant ink contrast against Background |

The scale applies to the 10×14 font body; punctuation naturally has a smaller
ink bounding box than a full-height letter. Glyphs remain on a stable lattice
and inside their own cells. Variable letter sizes do not change cell spacing.
The maximum body size leaves a small gap between neighboring characters.

Size is driven by smoothly mapped tone and a bounded proximity function
`reference / (reference + depth)`. No automatic scene normalization or random
per-frame size variation is used. Contours have their own size response.
Shadow adaptation adds local contrast around the original tone rather than
lifting every low-contrast region toward gray. Antialiasing width follows the
output pixel footprint in font coordinates.

At fixed Columns, absolute pixel size scales with output resolution while the
composition remains consistent. Cell Pixels is available for fixed input-pixel
spacing. A literal height can be obtained from cell height × Glyph Scale with
Scale Variation off; for example a 32-pixel cell at scale 0.375 gives a 12-pixel
full-height glyph. This was measured on actual compositor output.

The Minimum Contrast control is applied before Distance Fade and shadow
visibility. Their artistic attenuation can reduce the final contrast below it.
When depth is unavailable (notably Cycles live compositing), tone sizing and
antialiasing still work; depth sizing/fade take a neutral fallback. Use Render
Camera Preview for the complete result. The technique retains the original
pixel-font shapes; it does not load a new external typeface or recover details
below the final output pixel resolution.

## Evidence

Blender 5.2.3 LTS, CPU and GPU compositors:

- Full-height test letters measured exactly **12 px** and **10 px**.
- At **10.5 px**, ink area falls strictly between the 10 px and 12 px results,
  and edge pixels have fractional coverage.
- Equal-color letters at increasing distances measured **26, 22, 18 px**.
- Maximum CPU/GPU difference in the float raster fixture: approximately 0.00185.
- Real scene comparison uses identical geometry, lighting, camera and 96 columns.
- Verified keyframed depth-size changes, custom ramps, missing depth, bitmap
  fallback, actual .blend save/reload, silhouettes, transparency and excluded objects.
- Verified old installation upgrade and resource/driver lifecycle.

Run `tests/typography_render.py` for the numerical checks and
`tests/typography_scene.py` for the visual scene (after `tests/render_smoke.py`
has created its source scene). Outputs and measurements are in `build/typography/`.

## Research

[Chris Green / Valve, SIGGRAPH 2007](https://steamcdn-a.akamaihd.net/apps/valve/2007/SIGGRAPH2007_AlphaTestedMagnification.pdf)
describes reconstruction of magnified glyph edges using signed distances. This
implementation computes distances from the add-on's own font geometry and uses
the technique for continuous small letter sizes and output-dependent antialiasing.

The inspected [Acerola implementation](https://github.com/GarrettGunnell/AcerolaFX/blob/main/Shaders/AcerolaFX_ASCII.fx)
uses an 8×8 character grid, geometry-aware edges and depth falloff. Variable
letter sizing here is an extension requested for this add-on; it is not claimed
to reproduce the video's renderer exactly. Scene art and lighting also affect
the final appearance.
