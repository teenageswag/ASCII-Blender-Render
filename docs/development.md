# Development

The extension lives in **ascii_render/**. It targets Blender 5.2's compositor API:
scene-level compositing node groups, modern math/mix nodes and image-coordinate nodes.

## Build

Run **python tools/build.py** with Python 3.11 or newer.
The version comes from **ascii_render/blender_manifest.toml**.
The script creates an installable ZIP in **dist/**.
The copy in **releases/** is the downloadable package committed with this release.

Validate the archive with Blender:

~~~sh
blender --background --factory-startup --command extension validate dist/ascii_render-1.4.0.zip
~~~

## Checks

Run from the repository root:

~~~sh
blender --background --factory-startup --python-exit-code 1 --python tests/render_smoke.py
blender --background --factory-startup --python-exit-code 1 --python tests/selective_render.py
blender --background --factory-startup --python-exit-code 1 --python tests/lifecycle.py
blender --background --factory-startup --python-exit-code 1 --python tests/gpu_smoke.py
blender --background --factory-startup --python-exit-code 1 --python tests/migration.py
blender --background --factory-startup --python-exit-code 1 --python tests/registration.py
blender --background --factory-startup --python-exit-code 1 --python tests/upgrade_registration.py
~~~

- **render_smoke:** ordinary renders, color, contours, custom characters, transparency and a three-frame animation.
- **selective_render:** shared materials, native excluded objects, world preservation/replacement, EEVEE and cleanup. Pixel comparisons use a 32-bit EXR mask so PNG rounding cannot turn antialiased edge pixels into fully covered pixels.
- **lifecycle:** existing compositor connections, drivers, presets, shared node trees and extension re-registration.
- **gpu_smoke:** GPU compositing and reloading the demo produced by render_smoke.
- **migration:** compositor upgrade and preservation of the source connection in a saved demo. To check a 1.0 project, place that project at build/verification/ascii_demo.blend before running it.
- **registration:** repeated/partial registration, rollback on failure, namespace collisions, Preferences enable/disable and deferred scene initialization.
- **upgrade_registration:** upgrade the shipped 1.2.1 archive to the current code without restarting Blender or clearing Python's module cache.

## Selective rendering

One color AOV, **ASCII_RenderMask**, carries exclusion in red, surface coverage in green
and Object Info Random in blue. Four tagged nodes are added to local materials:
Object Attribute, Object Info, Combine XYZ and AOV Output. Old three-node masks
are upgraded in place. Identity is divided by coverage before comparison.
They leave the existing surface shader connections intact.
Objects can share a material and still have different ASCII toggles.

Mask setup runs when filtering changes, after loading a scene, before rendering, and after new object/material assignments in the UI.
Numeric image controls use native drivers; they do not need per-frame Python updates.
Remove ASCII Effect reconnects the original compositor output and removes owned mask data when no other scene uses it.

## Reproduce the images

**tests/selective_render.py** creates the cube/cylinder scene in build/selective.
**tests/render_smoke.py** creates the Suzanne/torus examples in build/verification.
**tools/export_example.py** saves the selective scene to examples/selective.blend with a relative output path.
**tools/ui_selective_preview.py** opens an isolated EEVEE preview for visual checks.

The example contains procedural materials and a packed glyph atlas; it has no external texture dependencies.

## 1.2.0 verification

See [validation-1.2.0.md](validation-1.2.0.md) for measured 1080p viewport timings,
pass availability and the native input-size diagnostic.

~~~sh
blender --background --factory-startup --python-exit-code 1 --python tests/smart_render.py
blender --background --factory-startup --python-exit-code 1 --python tests/smart_nodes.py
blender --background --factory-startup --python-exit-code 1 --python tests/edge_render.py
blender --background --factory-startup --python-exit-code 1 --python tests/viewport_preview.py
~~~

Smart stores six features per glyph in two packed data images, plus a 256-entry
coverage-to-rank lookup. Repeated Custom characters are deduplicated only for Smart
search. Image creation and density sorting run only on atlas changes. The graph
compares five coverage-neighbor candidates, independent of ramp length/order.
A boolean Group Input wired directly to modern Switch nodes allows Blender 5.2's
[static lazy evaluation](https://projects.blender.org/blender/blender/commit/cdb3b4455ea0fa177d3b478a2d22ea539c63e5c1)
to omit Smart analysis in Classic; a float condition or a Mix does not do that.

Preview bookmarks live on Screen ID properties because SpaceView3D does not support
custom ID properties. RNA paths survive serialization; live pointers track area
reordering. Split geometry and copied Screen bookmarks preserve parent state.
Per-space backups on the Scene survive deletion of temporary fullscreen Screens;
these are removed along with Screen bookmarks when preview is restored.
The watcher observes topology only, every 0.75 seconds while preview is active.
No Python image processing or redraw/depsgraph preview handler is installed.

To repeat the UI benchmark after smart_render creates build/smart/benchmark.blend:

~~~sh
blender --factory-startup --window-geometry 0 0 1920 1080 --python tools/benchmark_viewport.py -- --baseline
blender --factory-startup --window-geometry 0 0 1920 1080 --python tools/benchmark_viewport.py
~~~

These commands launch isolated Blender instances and quit automatically. The
baseline is staged from releases/ascii_render-1.1.1.zip. JSON results go to build/.
The current-code run also draws the Render Properties panel and probes Image Info
through a Raw-view diagnostic screenshot in the actual free viewport.

`blender --factory-startup --python tests/viewport_ui.py` checks real main windows,
independent scenes, workspaces and fullscreen transitions in an isolated UI session.
It quits automatically; do not run it inside an existing user session.

## 1.2.1 migration repair

Group-interface identifiers change when sockets are inserted. Migration now clears
retargeted input links, restores image/mask inputs and all captured output targets
by semantic name, and repairs an unlinked active Group Output left by 1.2.0.
Scene-driven control sockets cannot retain a shader-AOV connection.

`tests/upgrade_registration.py` upgrades a real 1.2.1 selective graph with both
Group Output and Viewer attached. `tests/migration_render.py` saves and reloads
a broken schema-6 scene and checks visible Smart glyphs in CPU and GPU compositors.

## 1.3.0 surface pipeline

Schema 8 uses the existing `SMART` enum value for the new Surface algorithm.
New scenes default to it. When upgrading an older graph, an unset `match_mode`
is explicitly stored as Classic, preserving the previous implicit default.
The other settings, drivers, source and output connections retain their values.
The upgrade test now uses the shipped 1.2.1 ZIP.

`spatial.py` builds joint bilateral reconstruction with relative linear depth,
normal-vector distance and surface ownership. Each visible surface in a cell
selects its own anchor from the center and six fixed taps. A surface missed by
all taps falls back to its visible pixel. Neighborhood tone and ink color use
the same ownership tests; no mixed color is blurred across geometry boundaries.
This is spatial reconstruction, not temporal accumulation.

Contours integrate a multi-feature structure tensor of central differences:
perceptual luminance, logarithmic depth, signed normals, coverage and surface key.
Per-feature energy is bounded before Gaussian integration in cell units. Its
principal eigenvector selects the tangent glyph, while coherence rejects
isotropic noise. Signed cross terms survive packing and CPU/GPU evaluation.
The six-feature/five-candidate glyph matcher remains unchanged.

Depth and Normal passes are enabled when Surface analysis first needs them;
ownership records distinguish passes enabled by the extension from preexisting
settings. Removal restores owned settings after the last scene using analysis.
EEVEE supplies these passes to live compositing. Cycles supplies them only to
final rendering; the native Render Camera Preview operator uses that path.
No Python draw handler or render-result image processing is used by the add-on.

`tests/spatial_render.py` measures equal-color depth/normal/identity boundaries,
scene-unit invariance, signed normals, subcell geometry, color leakage, CPU/GPU
parity, image-only fallback and the requested grid at two input resolutions.
`tests/spatial_scene.py` renders real overlapping objects with shared material
in EEVEE and Cycles, and saves a demonstration scene.
`tests/camera_viewport.py` probes actual GPU camera views at two zoom levels in
both engines. Run it without `--background` in an isolated Blender; it quits.

Research and validation: [rendering-1.3.0.md](rendering-1.3.0.md).

## 1.4.0 expressive typography

Schema 9 adds continuous glyph sizing, a packed signed-distance atlas and
tone/depth styling in `typography.py`. Atlas creation runs only when the ramp
changes; rendering remains native CPU/GPU compositing. The float OpenEXR atlas
preserves signed distances through .blend packing and reloading.

Existing graphs keep the old implicit size defaults and have Expressive
Typography disabled until explicitly enabled. New scenes use it by default;
Cinematic and Ink also apply a complete set of typography controls.

~~~sh
blender --background --factory-startup --python-exit-code 1 --python tests/typography_render.py
blender --background --factory-startup --python-exit-code 1 --python tests/typography_scene.py
~~~

The scene test uses the demo created by `tests/render_smoke.py`, then writes a
portable packed example to `build/typography/cinematic.blend`. Both visual modes,
keyframing, CPU/GPU agreement and a real save/reload are checked. The numerical
test measures actual pixel heights, fractional-size coverage, depth response,
custom ramps and missing-pass fallback.

Research and measurements: [typography-1.4.0.md](typography-1.4.0.md).
