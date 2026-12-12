# Surface rendering, 1.3.0

The old renderer could not distinguish two equally lit objects by depth. Its
Gaussian color averaging also mixed different surfaces inside one character
cell. A separate Smart limit of eight input pixels per cell silently reduced
the requested column count in smaller viewports.

The new Surface mode replaces image-only analysis with geometry-guided spatial
reconstruction. Classic remains available, and migration preserves its implicit
default in scenes saved with older versions.

## Research and design decisions

- [The supplied Acerola video](https://www.youtube.com/watch?v=gg40RWiaHRY)
  could not be fetched directly. The author's public
  [ASCII shader](https://github.com/GarrettGunnell/AcerolaFX/blob/main/Shaders/AcerolaFX_ASCII.fx)
  was inspected instead. It combines luminance preprocessing with depth and
  normal edges, then selects a directional character per tile. This supports
  using actual geometry boundaries rather than relying on brightness alone.
- [Steven Sell's outline implementation](https://www.vertexfragment.com/ramblings/unity-postprocessing-sobel-outline/)
  explains separate depth and vector-normal edge signals. Here, depth is
  relative/logarithmic rather than an absolute world-unit difference.
- [Joint bilateral filtering](https://web.stanford.edu/class/ee367/reading/A%20gentle%20introduction%20to%20bilateral%20filtering%20and%20its%20applications.pdf)
  separates the signal being smoothed from the guidance that preserves edges.
  This implementation uses geometry to guide RGB and tone reconstruction.
- [Blender's Render Layers documentation](https://docs.blender.org/manual/en/latest/compositing/types/input/scene/render_layers.html)
  explicitly limits live render-pass support to EEVEE. Cycles live cannot supply
  the information required by this algorithm. Render Camera Preview therefore
  uses the actual final render path with no frame-file write.

This is an independent native-node implementation. It does not copy Acerola's
shader or implement his DoG pipeline verbatim. The structure tensor, per-surface
anchors and bilateral reconstruction are the approach chosen for this add-on.

## Pipeline

1. Acquire Combined, optional Diffuse Color, Z, signed normals and shader AOV.
   The AOV stores exclusion, coverage and the Object Info Random surface key.
2. Construct the normalized character grid. Columns is never reduced based on
   input resolution. Cell Pixels deliberately depends on resolution.
3. For each visible surface in a cell, prefer the center if it belongs to that
   surface, otherwise use a fixed subcell order. If all taps miss a thin object,
   use its visible pixel. Anchor choice is deterministic and has no frame history.
4. Reject other surface keys and weight the remaining samples with relative Z
   and normal differences. Normalize accepted color and tone samples. Apply
   local adaptation only within the same surface neighborhood.
5. Integrate the structure tensor of luminance, log depth, normals, coverage and
   surface-key gradients. Bound each feature's energy before filtering. This
   avoids an infinite sky depth producing an excessively wide outline.
6. Use tensor coherence and the principal direction for contour strength and
   tangent selection. Opposite edge directions add energy instead of cancelling.
7. Match the fill glyph using the existing 2×3 descriptors and five neighboring
   ink-density candidates. Apply readable ink color, scale, visible alpha and
   object/world selection. The same native graph runs in CPU/GPU compositors.

## Validation

Verified with Blender 5.2.3 LTS on Windows, including actual GPU camera viewports.
The tests create images under `build/` and fail on numerical assertions.

| Check | Result |
| --- | --- |
| Equal-color boundary, depth only | Detected, mean RGB change 0.03125 in the boundary strip |
| Equal-color boundary, normals only | Detected, mean RGB change 0.03125 in the boundary strip |
| Separate objects at equal depth/color | Surface-key boundary detected |
| Scene distances multiplied by 100 | Same contour pixels within 1e-5 |
| All normal vectors negated | Same contour pixels within 1e-5 |
| Red/blue surfaces cutting through one cell | Cross-surface ink below 1e-5 |
| Foreground thinner than the subcell lattice | Visible ink retained without background-color leakage |
| CPU/GPU colored output | Maximum difference 5.96e-8 in the synthetic fixture |
| CPU/GPU contour tensor | Maximum output difference below 0.003 |
| Requested 64 columns, 192/384-pixel inputs | 64 in both native graph evaluations |
| Camera zoom 0/20, EEVEE and Cycles | Requested 240 columns retained in all four GPU viewport probes |
| Live depth/normals/mask availability | Present in EEVEE, absent in Cycles, confirmed through GPU screenshots |
| No geometry passes | Finite, visible image-only fallback |
| Actual EEVEE/Cycles scenes | Finite, nonempty rendered output |
| Legacy selective rendering and alpha edges | Pixel comparisons pass in both engines |
| ZIP upgrade from 1.2.1 | Connections and settings retained, implicit Classic default preserved |
| Camera Preview operator | Runs final render without overwriting the output frame |

Additional regression coverage includes stills, animation, diffuse-color mode,
glyph changes, keyframed controls, registration/reload, damaged schema-6 graphs
and viewport state restoration. See the scripts in `tests/`.

## Practical limits

Compare live EEVEE using Rendered shading, camera view, scene lights/world and
matching aspect ratio. Material Preview may use studio lighting and EEVEE while
the final scene uses Cycles. Render Camera Preview uses final settings and can
take as long as F12; it is an exact still check, not an interactive Cycles pass.

Tiny glyphs still alias when the preview has too few pixels. Increasing preview
resolution improves rasterization without changing Columns. Threshold crossings
can change symbols during animation; there is no temporal filtering.

Surface keys are random floating-point values, not cryptographic object IDs;
close keys can coincide at compositor precision. Z and normals add independent
separation signals. Reflections, transmission, volumes and layered transparency
do not provide independent visible-surface IDs through this AOV. Raw geometry
passes also do not reproduce every effect in Combined, including some depth of
field/motion blur cases. A compositor that distorts Combined must transform its
geometry passes consistently. These cases are not claimed to be solved.
