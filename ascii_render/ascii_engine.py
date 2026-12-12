"""Next-generation native-node ASCII rendering engine.

Features:
- Analytical Vector SDF typography (Modern Mono) with real-time Stroke Weight
  and output-pixel-accurate antialiasing, plus crisp Retro Pixel 8x12 mode.
- Ordered Bayer 4x4 cell dithering to eliminate tonal character banding.
- Clean black-point shadow cutoff (dramatic negative space, zero background clutter).
- Anchored local detail boost that never lifts black shadows to gray noise.
- Crisp single-cell geometry + luminance contours.
- Five expressive color modes: Scene Color (+ Cell BG Tint), Monochrome,
  Duotone, Full Terminal (FG+BG), and Original Fill.
"""

from . import dither, fonts, outlines


def _smoothstep(g, val, edge0, edge1, label='Smoothstep'):
    node = g.node('ShaderNodeMapRange', label)
    node.interpolation_type = 'SMOOTHSTEP'
    node.clamp = True
    g.put(node.inputs['Value'], val)
    g.put(node.inputs['From Min'], edge0)
    g.put(node.inputs['From Max'], edge1)
    g.put(node.inputs['To Min'], 0.0)
    g.put(node.inputs['To Max'], 1.0)
    return node.outputs['Result']


def _index_switch(g, data_type, index_socket, items, label):
    node = g.node('GeometryNodeIndexSwitch', label)
    node.data_type = data_type
    while len(node.index_switch_items) < len(items):
        node.index_switch_items.new()
    g.put(node.inputs['Index'], index_socket)
    for i, val in enumerate(items):
        g.put(node.inputs[str(i)], val)
    return node.outputs[0]


def _adjust_scene_color(g, color, saturation, brightness, min_lift):
    """Vibrant, gamut-safe scene color with subtle dark-ink readability lift."""
    ch = g.node('CompositorNodeSeparateColor', 'ASCII color split')
    g.put(ch.inputs[0], color)
    lum = g.luminance(color, 'ASCII color lum')
    rgb = []
    for cname in ('Red', 'Green', 'Blue'):
        c = ch.outputs[cname]
        sat = g.math('ADD', lum, g.math('MULTIPLY', g.math('SUBTRACT', c, lum), saturation))
        val = g.math('MULTIPLY', g.math('MAXIMUM', sat, 0.0), brightness)
        # Gentle shadow readability floor while preserving hue
        val = g.math('ADD', val, g.math('MULTIPLY', min_lift, 0.04))
        rgb.append(val)
    comb = g.node('CompositorNodeCombineColor', 'ASCII adjusted color')
    g.put(comb.inputs['Red'], rgb[0])
    g.put(comb.inputs['Green'], rgb[1])
    g.put(comb.inputs['Blue'], rgb[2])
    g.put(comb.inputs['Alpha'], 1.0)
    return comb.outputs[0]


def build_ascii(g, inputs, original, dimensions, uv, ramp):
    """Build the complete native-node ASCII rendering branch.

    Returns RGBA color socket.
    """
    n_fill = len(ramp)
    n_total = n_fill + 4  # 4 directional contours appended

    # 1. Character grid construction
    cols_from_px = g.math('DIVIDE', dimensions[0], g.math('MAXIMUM', inputs['Cell Pixels'], 2.0))
    columns = g.mix(inputs['Grid Mode'], inputs['Columns'], cols_from_px)
    columns = g.math('MAXIMUM', g.math('ROUND', columns), 4.0, label='ASCII columns')
    aspect_ratio = g.math('DIVIDE', dimensions[1], g.math('MAXIMUM', dimensions[0], 1.0))
    rows = g.math('MAXIMUM', g.math('ROUND', g.math('DIVIDE',
        g.math('MULTIPLY', columns, aspect_ratio), inputs['Cell Aspect'])), 2.0, label='ASCII rows')

    gx = g.math('MULTIPLY', uv[0], columns)
    gy = g.math('MULTIPLY', uv[1], rows)
    ix = g.math('FLOOR', gx)
    iy = g.math('FLOOR', gy)
    cu = g.math('DIVIDE', g.math('ADD', ix, 0.5), columns)
    cv = g.math('DIVIDE', g.math('ADD', iy, 0.5), rows)
    lu = g.math('FRACT', gx)
    lv = g.math('FRACT', gy)

    cell_px_x = g.math('DIVIDE', dimensions[0], columns)
    cell_px_y = g.math('DIVIDE', dimensions[1], rows)

    # 2. Clean cell color & tone averaging (tight 0.36 radius keeps details sharp)
    cell_blur = g.node('CompositorNodeBlur', 'ASCII cell average')
    cell_blur.inputs['Type'].default_value = 'Gaussian'
    g.put(cell_blur.inputs['Image'], original)
    g.put(cell_blur.inputs['Size'], g.xyz(
        g.math('MULTIPLY', cell_px_x, 0.36),
        g.math('MULTIPLY', cell_px_y, 0.36), 0.0, 'Cell avg radius'))
    sampled = g.sample(cell_blur.outputs[0], cu, cv, 'ASCII cell sample')

    # Color source: Combined or Diffuse Color (with automatic fallback if Albedo pass missing)
    has_albedo = outlines.pass_available(g, inputs['Albedo'], 'ASCII albedo')
    albedo_blur = g.node('CompositorNodeBlur', 'ASCII albedo average')
    albedo_blur.inputs['Type'].default_value = 'Gaussian'
    g.put(albedo_blur.inputs['Image'], inputs['Albedo'])
    g.put(albedo_blur.inputs['Size'], g.xyz(
        g.math('MULTIPLY', cell_px_x, 0.36),
        g.math('MULTIPLY', cell_px_y, 0.36), 0.0, 'Albedo avg radius'))
    sampled_albedo = g.sample(albedo_blur.outputs[0], cu, cv, 'ASCII albedo sample')
    color_sample = g.mix(has_albedo, sampled, sampled_albedo, color=True, label='ASCII color source')

    # 3. Perceptual tone + anchored local detail boost (never lifts pure black shadows!)
    lum = g.luminance(sampled, 'ASCII cell lum')
    exp_mult = g.math('POWER', 2.0, inputs['Exposure'])
    perc = g.math('POWER', g.math('MAXIMUM', g.math('MULTIPLY', lum, exp_mult), 0.0), 1.0 / 2.2)

    # Wide neighborhood blur for anchored local contrast (unsharp-mask style)
    wide_blur = g.node('CompositorNodeBlur', 'ASCII local context')
    wide_blur.inputs['Type'].default_value = 'Gaussian'
    g.put(wide_blur.inputs['Image'], original)
    g.put(wide_blur.inputs['Size'], g.xyz(
        g.math('MULTIPLY', cell_px_x, 1.8),
        g.math('MULTIPLY', cell_px_y, 1.8), 0.0, 'Local context radius'))
    wide_lum = g.luminance(g.sample(wide_blur.outputs[0], cu, cv, 'Local context sample'), 'Wide lum')
    wide_perc = g.math('POWER', g.math('MAXIMUM', g.math('MULTIPLY', wide_lum, exp_mult), 0.0), 1.0 / 2.2)

    # Anchor weight keeps near-black shadows clean (0 below 0.02, full above 0.14)
    shadow_anchor = _smoothstep(g, perc, 0.02, 0.14, 'Detail shadow anchor')
    detail_delta = g.math('MULTIPLY', g.math('SUBTRACT', perc, wide_perc),
                          g.math('MULTIPLY', inputs['Detail Boost'], g.math('MULTIPLY', shadow_anchor, 0.75)))
    tone = g.math('ADD', perc, detail_delta, clamp=True, label='Detail-enhanced tone')
    tone = g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', tone, 0.5), inputs['Contrast']), 0.5, clamp=True)
    tone = g.math('POWER', tone, g.math('DIVIDE', 1.0, inputs['Gamma']), clamp=True)
    tone = g.mix(inputs['Invert'], tone, g.math('SUBTRACT', 1.0, tone), label='ASCII final tone')

    # 4. Clean shadow cutoff (creates crisp negative space instead of dark-area clutter)
    cutoff = inputs['Shadow Cutoff']
    fill_vis = _smoothstep(g, tone, cutoff, g.math('ADD', cutoff, 0.10), 'Shadow visibility')
    # Remap active tone cleanly above cutoff so the full character ramp is used
    remapped_tone = g.math('DIVIDE', g.math('MAXIMUM', g.math('SUBTRACT', tone, cutoff), 0.0),
                           g.math('MAXIMUM', g.math('SUBTRACT', 1.0, cutoff), 0.05), clamp=True)

    # 5. Anti-banding ordered Bayer 4x4 cell dither
    bayer_node = g.node('CompositorNodeImage', 'ASCII tone Bayer 4x4')
    bayer_node.image = dither.bayer_image(2)
    bu = g.math('DIVIDE', g.math('ADD', ix, 0.5), 4.0)
    bv = g.math('DIVIDE', g.math('ADD', iy, 0.5), 4.0)
    bayer_uv = g.node('CompositorNodeMapUV', 'ASCII Bayer sample')
    bayer_uv.inputs['Interpolation'].default_value = 'Nearest'
    bayer_uv.inputs['Extension X'].default_value = 'Repeat'
    bayer_uv.inputs['Extension Y'].default_value = 'Repeat'
    g.put(bayer_uv.inputs['Image'], bayer_node.outputs[0])
    g.put(bayer_uv.inputs['UV'], g.xyz(bu, bv, label='ASCII Bayer UV'))
    bayer_val = g.luminance(bayer_uv.outputs[0], 'ASCII Bayer val')

    # Quantize tone -> fill index in [0 .. n_fill - 1]
    # Exact symmetric dither: floor(t * (N-1) + 0.5 + (bayer - 0.5) * dither_amt)
    dither_offset = g.math('ADD', 0.5, g.math('MULTIPLY', g.math('SUBTRACT', bayer_val, 0.5),
                                              inputs['Tone Dither']))
    fill_pos = g.math('ADD', g.math('MULTIPLY', remapped_tone, float(n_fill - 1), label='Fill ramp scale'),
                      dither_offset)
    fill_index = g.math('MINIMUM', g.math('MAXIMUM', g.math('FLOOR', fill_pos), 0.0),
                        float(n_fill - 1), label='Last fill index')

    # 6. Crisp single-cell directional contours
    cdx, cdy, c_str = outlines.cell_contours(
        g, inputs, original, columns, rows, cu, cv,
        inputs['Edge Sensitivity'], inputs['Geometry Edges'],
    )
    ax, ay = g.math('ABSOLUTE', cdx), g.math('ABSOLUTE', cdy)
    # Tangent perpendicular to gradient (dx, dy):
    # vertical gradient (ay >> ax) -> horizontal bar (0: ─)
    # horizontal gradient (ax >> ay) -> vertical bar (1: │)
    # dx*dy > 0 -> \ (3: ╲), dx*dy < 0 -> / (2: ╱)
    diag = g.mix(g.math('GREATER_THAN', g.math('MULTIPLY', cdx, cdy), 0.0), 2.0, 3.0)
    c_idx = g.mix(g.math('GREATER_THAN', ax, g.math('MULTIPLY', ay, 2.414214)), diag, 1.0)
    c_idx = g.mix(g.math('GREATER_THAN', ay, g.math('MULTIPLY', ax, 2.414214)), c_idx, 0.0)
    contour_index = g.math('ADD', c_idx, float(n_fill), label='Contour atlas offset')

    is_contour = g.math('MULTIPLY', inputs['Outlines'], g.math('GREATER_THAN', c_str, 1.0),
                        label='Active contour gate')
    glyph_index = g.mix(is_contour, fill_index, contour_index, label='Final glyph index')
    # Contours remain visible even over dark surfaces
    visibility = g.mix(is_contour, fill_vis, 1.0, label='Cell visibility')

    # 7. Depth proximity & dynamic glyph scaling
    has_depth = outlines.pass_available(g, inputs['Depth'], 'ASCII depth')
    raw_z = g.luminance(g.sample(inputs['Depth'], cu, cv, 'ASCII cell depth', nearest=True), 'ASCII Z')
    z_clamped = g.math('MINIMUM', g.math('MAXIMUM', raw_z, 0.0), 1e6)
    z_ref = g.math('MAXIMUM', inputs['Depth Range'], 0.01)
    near = g.math('DIVIDE', z_ref, g.math('ADD', z_ref, z_clamped))
    near = g.mix(has_depth, 1.0, near, label='Depth proximity')

    # Dynamic size: dark/distant cells shrink cleanly while bright/near/contours stay bold
    dyn_fill = g.math('MULTIPLY', _smoothstep(g, remapped_tone, 0.0, 1.0, 'Tone size curve'),
                      g.math('ADD', 0.45, g.math('MULTIPLY', g.math('SQRT', near), 0.55)))
    dyn_factor = g.mix(is_contour, g.math('ADD', 0.42, g.math('MULTIPLY', dyn_fill, 0.58)), 0.98)
    eff_scale = g.math('MULTIPLY', inputs['Glyph Scale'],
                       g.mix(inputs['Dynamic Size'], 1.0, dyn_factor))
    eff_scale = g.math('MINIMUM', g.math('MAXIMUM', eff_scale, 0.20), 1.15, label='Effective glyph scale')

    # Contour lines fill the cell seamlessly when Glyph Scale is near 1
    su_scale = g.mix(is_contour, eff_scale, g.math('MAXIMUM', eff_scale, 0.96))
    gu = g.math('ADD', g.math('DIVIDE', g.math('SUBTRACT', lu, 0.5), su_scale), 0.5)
    gv = g.math('ADD', g.math('DIVIDE', g.math('SUBTRACT', lv, 0.5), su_scale), 0.5)
    bounds = g.math('MULTIPLY',
                    g.math('MULTIPLY', g.math('GREATER_THAN', gu, 0.0), g.math('LESS_THAN', gu, 1.0)),
                    g.math('MULTIPLY', g.math('GREATER_THAN', gv, 0.0), g.math('LESS_THAN', gv, 1.0)))

    # 8. Dual Font Rasterization: Analytical SDF (Modern Mono) vs Crisp Pixel (Retro 8x12)
    sdf_img, pix_img = fonts.atlases_for(ramp)

    atlas_u = g.math('DIVIDE', g.math('ADD', glyph_index, gu), float(n_total), label='Atlas U')

    # Modern Mono SDF branch (smooth antialiased vector glyphs + real-time Stroke Weight!)
    sdf_node = g.node('CompositorNodeImage', 'SDF Glyph Atlas')
    sdf_node.image = sdf_img
    sdf_raw = g.luminance(g.sample(sdf_node.outputs[0], atlas_u, gv, 'SDF lookup', nearest=False), 'SDF value')
    # Shift SDF iso-contour for real-time Stroke Weight (0=thin, 0.5=regular, 1.0=bold)
    weight_shift = g.math('MULTIPLY', g.math('SUBTRACT', inputs['Stroke Weight'], 0.5), 0.082)
    sdf_shifted = g.math('ADD', sdf_raw, weight_shift)
    # Output-pixel-accurate antialiasing width in normalized cell units,
    # bounded so strokes remain solid even at very small cell pixel sizes.
    px_cell = g.math('MINIMUM', cell_px_x, cell_px_y)
    aa_half = g.math('MINIMUM',
                     g.math('DIVIDE', 0.55, g.math('MAXIMUM', g.math('MULTIPLY', px_cell, su_scale), 1.2)),
                     0.060)
    sdf_mask = g.math('MULTIPLY',
                      _smoothstep(g, sdf_shifted, g.math('MULTIPLY', aa_half, -1.0), aa_half, 'SDF AA'),
                      bounds)

    # Retro Pixel 8x12 branch (razor-sharp nearest sampling)
    pix_node = g.node('CompositorNodeImage', 'Pixel Glyph Atlas')
    pix_node.image = pix_img
    pix_raw = g.luminance(g.sample(pix_node.outputs[0], atlas_u, gv, 'Pixel lookup', nearest=True), 'Pixel value')
    pix_mask = g.math('MULTIPLY', pix_raw, bounds)

    # Font Style bool switch: False = Modern Mono SDF, True = Retro Pixel
    glyph_mask = g.switch(inputs['Font Style'], sdf_mask, pix_mask, 'Font style switch')
    glyph_mask = g.math('MULTIPLY', glyph_mask, visibility)

    # Respect source alpha
    src_alpha = g.node('CompositorNodeSeparateColor', 'ASCII source alpha')
    g.put(src_alpha.inputs[0], sampled)
    glyph_mask = g.math('MULTIPLY', glyph_mask, src_alpha.outputs['Alpha'], label='Final glyph mask')

    # 9. Five Gorgeous Color Modes
    bg_color = g.mix(inputs['Transparent'], inputs['Background'], (0.0, 0.0, 0.0, 1.0),
                     color=True, label='ASCII background')
    scene_ink = _adjust_scene_color(g, color_sample, inputs['Saturation'], inputs['Color Brightness'], 0.35)

    # Contour highlight boost + shadow-face legibility lift so dark silhouettes never vanish!
    c_boost = g.math('ADD', 1.0, g.math('MULTIPLY', is_contour, inputs['Outline Boost']))
    def _boost_and_fade(ink_col, label, lift_dark_contours=False):
        boosted = g.node('ShaderNodeVectorMath', label + ' boost')
        boosted.operation = 'SCALE'
        g.put(boosted.inputs[0], ink_col)
        g.put(boosted.inputs['Scale'], c_boost)
        col = boosted.outputs['Vector']
        if lift_dark_contours:
            # Ensure outlines on deeply shadowed object faces remain crisp & readable
            lum_c = g.luminance(col, label + ' contour lum')
            dark_edge = g.math('MULTIPLY', is_contour,
                               g.math('SUBTRACT', 1.0, _smoothstep(g, lum_c, 0.03, 0.22, label + ' dark edge')))
            col = g.mix(g.math('MULTIPLY', dark_edge, 0.65), col, (0.38, 0.42, 0.48, 1.0),
                        color=True, label=label + ' contour lift')
        # Depth aerial perspective fade toward background
        fade = g.mix(inputs['Depth Fade'], 1.0, near)
        return g.mix(fade, bg_color, col, color=True, label=label + ' fade')

    # Mode 0: Scene Color (+ optional subtle Cell Background Tint, HDR-clamped so speculars stay crisp!)
    ink_scene = _boost_and_fade(scene_ink, 'Scene ink', lift_dark_contours=True)
    sc_split = g.node('CompositorNodeSeparateColor', 'Cell BG clamp split')
    g.put(sc_split.inputs[0], scene_ink)
    sc_clamp = g.node('CompositorNodeCombineColor', 'Cell BG clamped')
    for cname in ('Red', 'Green', 'Blue'):
        g.put(sc_clamp.inputs[cname], g.math('MINIMUM', g.math('MAXIMUM', sc_split.outputs[cname], 0.0), 1.0))
    g.put(sc_clamp.inputs['Alpha'], 1.0)
    cell_tint_col = g.node('ShaderNodeVectorMath', 'Cell BG tint scale')
    cell_tint_col.operation = 'SCALE'
    g.put(cell_tint_col.inputs[0], sc_clamp.outputs[0])
    g.put(cell_tint_col.inputs['Scale'], 0.22)
    cell_bg_scene = g.mix(g.math('MULTIPLY', inputs['Cell BG Tint'], fill_vis),
                          bg_color, cell_tint_col.outputs['Vector'], color=True, label='Scene cell BG')
    out_scene = g.mix(glyph_mask, cell_bg_scene, ink_scene, color=True, label='Mode Scene Color')

    # Mode 1: Monochrome
    ink_mono = _boost_and_fade(inputs['Foreground'], 'Mono ink')
    out_mono = g.mix(glyph_mask, bg_color, ink_mono, color=True, label='Mode Monochrome')

    # Mode 2: Duotone (Shadow Ink -> Highlight Ink mapped smoothly by tone)
    duo_raw = g.mix(remapped_tone, inputs['Foreground Shadow'], inputs['Foreground'],
                    color=True, label='Duotone ink')
    ink_duo = _boost_and_fade(duo_raw, 'Duotone ink')
    out_duo = g.mix(glyph_mask, bg_color, ink_duo, color=True, label='Mode Duotone')

    # Mode 3: Full Terminal (Harmonized bright FG + deep rich HDR-clamped cell BG)
    term_bg_node = g.node('ShaderNodeVectorMath', 'Terminal cell BG')
    term_bg_node.operation = 'SCALE'
    g.put(term_bg_node.inputs[0], sc_clamp.outputs[0])
    g.put(term_bg_node.inputs['Scale'], g.math('SUBTRACT', 1.0, inputs['Terminal BG Dark'], clamp=True))
    term_bg = g.mix(inputs['Transparent'], term_bg_node.outputs['Vector'], (0.0, 0.0, 0.0, 1.0), color=True)
    ink_term = _boost_and_fade(scene_ink, 'Terminal ink', lift_dark_contours=True)
    out_term = g.mix(glyph_mask, term_bg, ink_term, color=True, label='Mode Full Terminal')

    # Mode 4: Original Fill (raw 3D shading shining directly through crisp SDF glyph cutouts!)
    orig_scaled = g.node('ShaderNodeVectorMath', 'Original fill brightness')
    orig_scaled.operation = 'SCALE'
    g.put(orig_scaled.inputs[0], original)
    g.put(orig_scaled.inputs['Scale'], inputs['Color Brightness'])
    ink_orig = _boost_and_fade(orig_scaled.outputs['Vector'], 'Original fill ink', lift_dark_contours=True)
    out_orig = g.mix(glyph_mask, bg_color, ink_orig, color=True, label='Mode Original Fill')

    ascii_art = _index_switch(
        g, 'RGBA', inputs['Color Mode'],
        (out_scene, out_mono, out_duo, out_term, out_orig),
        'ASCII color mode select',
    )

    # Set output transparency when Transparent Background is enabled
    alpha_node = g.node('CompositorNodeSetAlpha', 'ASCII output alpha')
    alpha_node.inputs['Type'].default_value = 'Replace Alpha'
    g.put(alpha_node.inputs['Image'], ascii_art)
    g.put(alpha_node.inputs['Alpha'], g.mix(inputs['Transparent'], 1.0, glyph_mask))
    return alpha_node.outputs[0]
