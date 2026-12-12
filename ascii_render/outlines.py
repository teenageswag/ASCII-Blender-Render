"""Clean, single-cell / single-pixel multi-signal outline detector.

Combines perceptual luminance, relative log-depth, surface normals, and
object surface ID (from the shader AOV) without wide blur smearing so
silhouettes stay crisp and 1-cell / 1-pixel thin.
"""


def pass_available(g, image, label):
    """Return 1.0 when a render pass socket supplies an actual image (>1px wide)."""
    info = g.node('CompositorNodeImageInfo', label + ' info')
    g.put(info.inputs[0], image)
    return g.math('GREATER_THAN', g.separate(info.outputs['Dimensions'], label + ' dims')[0], 1.0)


def _vec(g, op, a, b=None, label='Vec'):
    node = g.node('ShaderNodeVectorMath', label)
    node.operation = op
    g.put(node.inputs[0], a)
    if b is not None:
        g.put(node.inputs[1], b)
    return node.outputs['Value' if op in {'DOT_PRODUCT', 'DISTANCE', 'LENGTH'} else 'Vector']


def _soft_cap(g, value, cap=3.0):
    """Smoothly bound an energy scalar so sky infinity cannot blow up edges."""
    # value / (1 + value / cap) -> asymptotically bounded by cap
    return g.math('DIVIDE', value, g.math('ADD', 1.0, g.math('DIVIDE', value, cap)))


def _sample_features(g, inputs, original, u, v, tag, use_nearest_color=False):
    col = g.sample(original, u, v, f'Edge {tag} col', nearest=use_nearest_color)
    lum = g.math('POWER', g.math('MAXIMUM', g.luminance(col, f'Edge {tag} lum'), 0.0), 1.0 / 2.2)

    z = g.luminance(g.sample(inputs['Depth'], u, v, f'Edge {tag} Z', nearest=True), f'Edge {tag} Zv')
    z = g.math('LOGARITHM', g.math('MAXIMUM', g.math('MINIMUM', z, 1e6), 1e-4), 2.718281828)

    n = _vec(g, 'NORMALIZE', g.sample(inputs['Normal'], u, v, f'Edge {tag} N', nearest=True),
             label=f'Edge {tag} Nnorm')

    m = g.node('CompositorNodeSeparateColor', f'Edge {tag} mask')
    g.put(m.inputs[0], g.sample(inputs['Object Mask'], u, v, f'Edge {tag} M', nearest=True))
    cov = g.math('GREATER_THAN', m.outputs['Green'], 0.5)
    key = g.math('DIVIDE', m.outputs['Blue'], g.math('MAXIMUM', m.outputs['Green'], 1e-5))
    return lum, z, n, cov, key


def _tensor_at(g, inputs, original, cu, cv, step_u, step_v, sensitivity, geo_weight, prefix):
    """Compute crisp unoriented structure tensor (xx, yy, xy) around (cu, cv)."""
    has_z = pass_available(g, inputs['Depth'], prefix + ' Z')
    has_n = pass_available(g, inputs['Normal'], prefix + ' N')
    has_m = pass_available(g, inputs['Object Mask'], prefix + ' M')

    w = _sample_features(g, inputs, original, g.math('SUBTRACT', cu, step_u), cv, prefix + 'W')
    e = _sample_features(g, inputs, original, g.math('ADD', cu, step_u), cv, prefix + 'E')
    s = _sample_features(g, inputs, original, cu, g.math('SUBTRACT', cv, step_v), prefix + 'S')
    n = _sample_features(g, inputs, original, cu, g.math('ADD', cv, step_v), prefix + 'N')

    # Sensitivity in [0..1] maps smoothly: higher sensitivity -> lower threshold -> more edges.
    # Base thresholds calibrated for clean, sculptural silhouettes (not noisy interior clutter).
    sens = g.math('MAXIMUM', sensitivity, 0.01)
    # luma threshold ~ 0.08..0.55
    lum_scale = g.math('MULTIPLY', sens, 5.5)
    # log-depth threshold ~ 0.03..0.25 (unit-independent!)
    z_scale = g.math('MULTIPLY', g.math('MULTIPLY', sens, geo_weight), 14.0)
    # normal dot/distance threshold ~ 0.3..1.4
    n_scale = g.math('MULTIPLY', g.math('MULTIPLY', sens, geo_weight), 2.1)
    # object ID / silhouette coverage boundary
    id_scale = g.math('MULTIPLY', g.math('MULTIPLY', sens, geo_weight), 2.4)

    def add_scalar_term(xx, yy, xy, dx, dy, scale, enable=1.0):
        sx = g.math('MULTIPLY', dx, scale)
        sy = g.math('MULTIPLY', dy, scale)
        a = g.math('MULTIPLY', sx, sx)
        b = g.math('MULTIPLY', sy, sy)
        c = g.math('MULTIPLY', sx, sy)
        mag = g.math('ADD', a, b)
        # Smooth saturation per feature so sky depth never overwhelms angle
        cap_ratio = g.math('DIVIDE', _soft_cap(g, mag, 3.5), g.math('MAXIMUM', mag, 1e-6))
        w_f = g.math('MULTIPLY', enable, cap_ratio)
        return (g.math('ADD', xx, g.math('MULTIPLY', a, w_f)),
                g.math('ADD', yy, g.math('MULTIPLY', b, w_f)),
                g.math('ADD', xy, g.math('MULTIPLY', c, w_f)))

    xx, yy, xy = 0.0, 0.0, 0.0

    # 1. Perceptual luminance gradient
    xx, yy, xy = add_scalar_term(
        xx, yy, xy,
        g.math('SUBTRACT', e[0], w[0]),
        g.math('SUBTRACT', n[0], s[0]),
        lum_scale, 1.0,
    )

    # 2. Relative log-depth discontinuity
    xx, yy, xy = add_scalar_term(
        xx, yy, xy,
        g.math('SUBTRACT', e[1], w[1]),
        g.math('SUBTRACT', n[1], s[1]),
        z_scale, has_z,
    )

    # 3. Surface normal crease
    dnx = _vec(g, 'SUBTRACT', e[2], w[2], prefix + ' dNx')
    dny = _vec(g, 'SUBTRACT', n[2], s[2], prefix + ' dNy')
    ns2 = g.math('MULTIPLY', n_scale, n_scale)
    na = g.math('MULTIPLY', _vec(g, 'DOT_PRODUCT', dnx, dnx), ns2)
    nb = g.math('MULTIPLY', _vec(g, 'DOT_PRODUCT', dny, dny), ns2)
    nc = g.math('MULTIPLY', _vec(g, 'DOT_PRODUCT', dnx, dny), ns2)
    nmag = g.math('ADD', na, nb)
    ncap = g.math('MULTIPLY', has_n, g.math('DIVIDE', _soft_cap(g, nmag, 3.0), g.math('MAXIMUM', nmag, 1e-6)))
    xx = g.math('ADD', xx, g.math('MULTIPLY', na, ncap))
    yy = g.math('ADD', yy, g.math('MULTIPLY', nb, ncap))
    xy = g.math('ADD', xy, g.math('MULTIPLY', nc, ncap))

    # 4. Object silhouette coverage + Object ID boundary
    dcx = g.math('SUBTRACT', e[3], w[3])
    dcy = g.math('SUBTRACT', n[3], s[3])
    xx, yy, xy = add_scalar_term(xx, yy, xy, dcx, dcy, id_scale, has_m)

    dkx_raw = g.math('SUBTRACT', e[4], w[4])
    dky_raw = g.math('SUBTRACT', n[4], s[4])
    dkx = g.math('MULTIPLY', g.math('SIGN', dkx_raw), g.math('GREATER_THAN', g.math('ABSOLUTE', dkx_raw), 1e-4))
    dky = g.math('MULTIPLY', g.math('SIGN', dky_raw), g.math('GREATER_THAN', g.math('ABSOLUTE', dky_raw), 1e-4))
    xx, yy, xy = add_scalar_term(xx, yy, xy, dkx, dky, id_scale, has_m)

    return xx, yy, xy


def cell_contours(g, inputs, original, columns, rows, center_u, center_v, sensitivity, geo_weight):
    """Crisp single-cell directional contour (dir_x, dir_y, strength) for ASCII mode.

    Sampling symmetrically at +/-0.48 cell around center_u/center_v produces clean
    1-cell-thin silhouettes without blurring contours into 3-cell bands.
    """
    step_u = g.math('DIVIDE', 0.48, columns)
    step_v = g.math('DIVIDE', 0.48, rows)
    xx, yy, xy = _tensor_at(g, inputs, original, center_u, center_v,
                            step_u, step_v, sensitivity, geo_weight, 'AC')

    diff = g.math('SUBTRACT', xx, yy)
    delta = g.math('SQRT', g.math('ADD', g.math('MULTIPLY', diff, diff),
                                g.math('MULTIPLY', g.math('MULTIPLY', xy, xy), 4.0)))
    trace = g.math('ADD', xx, yy)
    # Principal eigenvalue magnitude & coherence
    lambda1 = g.math('MULTIPLY', g.math('ADD', trace, delta), 0.5)
    coherence = g.math('DIVIDE', delta, g.math('MAXIMUM', trace, 1e-6))
    strength = g.math('MULTIPLY', g.math('SQRT', g.math('MAXIMUM', lambda1, 0.0)),
                      g.math('ADD', 0.35, g.math('MULTIPLY', coherence, 0.65)),
                      label='ASCII contour strength')
    angle = g.math('MULTIPLY', g.math('ARCTAN2', g.math('MULTIPLY', xy, 2.0), diff), 0.5)
    return g.math('COSINE', angle), g.math('SINE', angle), strength


def pixel_outlines(g, inputs, original, dimensions, uv, pixel_size, sensitivity, geo_weight):
    """Crisp 1-pixel (or 1-virtual-pixel) outline mask in [0..1] for Dither mode."""
    # Offset by half a virtual pixel around current virtual pixel center for sharp 1px lines
    step_u = g.math('DIVIDE', g.math('MULTIPLY', pixel_size, 0.65), dimensions[0])
    step_v = g.math('DIVIDE', g.math('MULTIPLY', pixel_size, 0.65), dimensions[1])
    xx, yy, xy = _tensor_at(g, inputs, original, uv[0], uv[1],
                            step_u, step_v, sensitivity, geo_weight, 'DO')

    trace = g.math('ADD', xx, yy)
    mag = g.math('SQRT', g.math('MAXIMUM', trace, 0.0))
    # Smooth clean threshold around 1.0 -> crisp anti-aliased ink line
    mr = g.node('ShaderNodeMapRange', 'Dither outline mask')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.clamp = True
    g.put(mr.inputs['Value'], mag)
    g.put(mr.inputs['From Min'], 0.85)
    g.put(mr.inputs['From Max'], 1.25)
    g.put(mr.inputs['To Min'], 0.0)
    g.put(mr.inputs['To Max'], 1.0)
    return mr.outputs['Result']
