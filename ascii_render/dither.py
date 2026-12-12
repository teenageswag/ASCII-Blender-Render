"""Native compositor Dithering engine: Bayer, Blue Noise, Halftone, Lines, and Palettes.

All textures are generated deterministically in Python + NumPy and packed into
the .blend. Runtime evaluation uses pure native compositor nodes (CPU & GPU).
"""

import math

import bpy
import numpy as np

OWNER = 'ascii_render_owned'


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def _hex_to_linear(hex_str):
    h = hex_str.lstrip('#')
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b), 1.0)


# Curated 4-stop palettes (darkest -> lightest), stored in scene-linear RGBA.
PALETTE_DEFS = (
    ('GAMEBOY', 'Game Boy', ('#0f380f', '#306230', '#8bac0f', '#9bbc0f')),
    ('OBRA', 'Obra Sepia', ('#1c1815', '#524438', '#a89680', '#efe4cf')),
    ('AMBER', 'Amber CRT', ('#100904', '#6b2d0c', '#d97a16', '#ffd26b')),
    ('CYBER', 'Cyber Neon', ('#0d061c', '#7a1c6e', '#19c2d8', '#f0fcff')),
    ('RISO', 'Risograph', ('#123c4a', '#c9433d', '#eb9c7a', '#f7efe1')),
    ('ARCTIC', 'Arctic Ink', ('#0b1626', '#2a4d6e', '#7bb3cf', '#edf6fc')),
    ('SUNSET', 'Sunset Print', ('#1d0c24', '#8f2442', '#e07a3f', '#fcedc7')),
)


def _bayer_matrix(order):
    """Recursive exact Bayer threshold matrix of size 2^order x 2^order in (0, 1)."""
    m = np.array([[0]], dtype=np.int32)
    for _ in range(order):
        m = np.block([[4 * m, 4 * m + 2], [4 * m + 3, 4 * m + 1]])
    n = m.shape[0]
    return (m.astype(np.float32) + 0.5) / float(n * n)


def bayer_image(order):
    """Return packed float Bayer threshold image (2x2, 4x4, or 8x8)."""
    size = 1 << order
    name = f'.ASCII2 Bayer {size}x{size}'
    existing = bpy.data.images.get(name)
    if existing is not None and existing.size[0] == size and existing.size[1] == size:
        return existing

    mat = _bayer_matrix(order)
    pixels = np.ones((size, size, 4), dtype=np.float32)
    pixels[:, :, :3] = mat[:, :, None]

    image = bpy.data.images.new(name, width=size, height=size, alpha=True, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.file_format = 'OPEN_EXR'
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image[OWNER] = True
    image.pack()
    return image


def _generate_blue_noise(size=64, sigma=1.9, seed=1337):
    """Fast deterministic Ulichney Void-and-Cluster toroidal blue noise in (0, 1)."""
    rng = np.random.default_rng(seed)
    total = size * size

    # Precompute tiled toroidal Gaussian kernel so rolling to (y, x) is a fast slice.
    coords = np.arange(size, dtype=np.float32)
    dist = np.minimum(coords, size - coords)
    dy2, dx2 = np.meshgrid(dist * dist, dist * dist, indexing='ij')
    kernel = np.exp(-(dx2 + dy2) / (2.0 * sigma * sigma)).astype(np.float32)
    tiled = np.tile(kernel, (2, 2))

    def stamp(y, x):
        return tiled[size - y:2 * size - y, size - x:2 * size - x]

    # Phase 0: Initial binary pattern (~10% minority pixels), relaxed to remove clusters.
    n_init = max(1, total // 10)
    flat_idx = rng.choice(total, size=n_init, replace=False)
    pattern = np.zeros((size, size), dtype=bool)
    energy = np.zeros((size, size), dtype=np.float32)
    for idx in flat_idx:
        y, x = divmod(int(idx), size)
        pattern[y, x] = True
        energy += stamp(y, x)

    for _ in range(n_init * 2):
        # Tightest cluster among active pixels
        cy, cx = np.unravel_index(np.argmax(np.where(pattern, energy, -1.0)), (size, size))
        pattern[cy, cx] = False
        energy -= stamp(cy, cx)
        # Largest void among empty pixels
        vy, vx = np.unravel_index(np.argmin(np.where(pattern, 1e9, energy)), (size, size))
        pattern[vy, vx] = True
        energy += stamp(vy, vx)
        if cy == vy and cx == vx:
            break

    ranks = np.empty((size, size), dtype=np.int32)

    # Phase 1: Remove initial minority pixels from tightest clusters down to rank 0.
    p1 = pattern.copy()
    e1 = energy.copy()
    for rank in range(n_init - 1, -1, -1):
        cy, cx = np.unravel_index(np.argmax(np.where(p1, e1, -1.0)), (size, size))
        p1[cy, cx] = False
        e1 -= stamp(cy, cx)
        ranks[cy, cx] = rank

    # Phase 2: Fill voids up to half density.
    p2 = pattern.copy()
    e2 = energy.copy()
    half = total // 2
    for rank in range(n_init, half):
        vy, vx = np.unravel_index(np.argmin(np.where(p2, 1e9, e2)), (size, size))
        p2[vy, vx] = True
        e2 += stamp(vy, vx)
        ranks[vy, vx] = rank

    # Phase 3: Invert and track clusters of remaining zeros for high-density symmetry.
    inv_p = ~p2
    inv_e = np.zeros((size, size), dtype=np.float32)
    ys, xs = np.nonzero(inv_p)
    for y, x in zip(ys, xs):
        inv_e += stamp(int(y), int(x))
    for rank in range(half, total):
        cy, cx = np.unravel_index(np.argmax(np.where(inv_p, inv_e, -1.0)), (size, size))
        inv_p[cy, cx] = False
        inv_e -= stamp(cy, cx)
        ranks[cy, cx] = rank

    return (ranks.astype(np.float32) + 0.5) / float(total)


def blue_noise_image(size=64):
    """Return packed float 64x64 seamless tileable Blue Noise threshold image."""
    name = f'.ASCII2 BlueNoise {size}'
    existing = bpy.data.images.get(name)
    if existing is not None and existing.size[0] == size and existing.size[1] == size:
        return existing

    noise = _generate_blue_noise(size=size)
    pixels = np.ones((size, size, 4), dtype=np.float32)
    pixels[:, :, :3] = noise[:, :, None]

    image = bpy.data.images.new(name, width=size, height=size, alpha=True, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.file_format = 'OPEN_EXR'
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image[OWNER] = True
    image.pack()
    return image


def palette_lut_image():
    """Return packed 4xN float RGBA LUT containing all curated 4-stop palettes."""
    rows = len(PALETTE_DEFS)
    name = f'.ASCII2 Palettes 4x{rows}'
    existing = bpy.data.images.get(name)
    if existing is not None and existing.size[0] == 4 and existing.size[1] == rows:
        return existing

    pixels = np.ones((rows, 4, 4), dtype=np.float32)
    for row, (_, _, hexes) in enumerate(PALETTE_DEFS):
        for col, hx in enumerate(hexes):
            pixels[row, col] = _hex_to_linear(hx)

    image = bpy.data.images.new(name, width=4, height=rows, alpha=True, float_buffer=True)
    image.colorspace_settings.name = 'Non-Color'
    image.alpha_mode = 'CHANNEL_PACKED'
    image.file_format = 'OPEN_EXR'
    image.pixels.foreach_set(pixels.ravel())
    image.update()
    image[OWNER] = True
    image.pack()
    return image


def _sample_repeat(g, img_socket, u, v, label, nearest=True):
    node = g.node('CompositorNodeMapUV', label)
    node.inputs['Interpolation'].default_value = 'Nearest' if nearest else 'Bilinear'
    node.inputs['Extension X'].default_value = 'Repeat'
    node.inputs['Extension Y'].default_value = 'Repeat'
    g.put(node.inputs['Image'], img_socket)
    g.put(node.inputs['UV'], g.xyz(u, v, label=label + ' UV'))
    return node.outputs[0]


def _apply_tone(g, value, inputs, prefix='Dither'):
    exposed = g.math('MULTIPLY', value, g.math('POWER', 2.0, inputs['Dither Exposure']))
    perc = g.math('POWER', g.math('MAXIMUM', exposed, 0.0), 1.0 / 2.2)
    contrasted = g.math('ADD', g.math('MULTIPLY', g.math('SUBTRACT', perc, 0.5),
                                      inputs['Dither Contrast']), 0.5, clamp=True)
    gammaed = g.math('POWER', contrasted, g.math('DIVIDE', 1.0, inputs['Dither Gamma']), clamp=True)
    return g.mix(inputs['Dither Invert'], gammaed, g.math('SUBTRACT', 1.0, gammaed),
                 label=f'{prefix} tone')


def _index_switch(g, data_type, index_socket, items, label):
    node = g.node('GeometryNodeIndexSwitch', label)
    node.data_type = data_type
    while len(node.index_switch_items) < len(items):
        node.index_switch_items.new()
    g.put(node.inputs['Index'], index_socket)
    for i, val in enumerate(items):
        g.put(node.inputs[str(i)], val)
    return node.outputs[0]


def build_dither(g, inputs, original, dimensions, uv, outlines_mask):
    """Build the complete native-node Dither rendering branch.

    Returns RGBA color socket.
    """
    # 1. Virtual pixel grid (Pixel Size or fixed Target Width)
    pixel_size_by_width = g.math('DIVIDE', dimensions[0],
                                 g.math('MAXIMUM', inputs['Dither Target Width'], 16.0))
    cell_px = g.mix(inputs['Dither Res Mode'], inputs['Dither Pixel Size'], pixel_size_by_width)
    cell_px = g.math('MAXIMUM', cell_px, 1.0, label='Dither pixel size')

    grid_w = g.math('MAXIMUM', g.math('DIVIDE', dimensions[0], cell_px), 1.0)
    grid_h = g.math('MAXIMUM', g.math('DIVIDE', dimensions[1], cell_px), 1.0)

    gx = g.math('MULTIPLY', uv[0], grid_w)
    gy = g.math('MULTIPLY', uv[1], grid_h)
    vx = g.math('FLOOR', gx)
    vy = g.math('FLOOR', gy)
    cu = g.math('DIVIDE', g.math('ADD', vx, 0.5), grid_w)
    cv = g.math('DIVIDE', g.math('ADD', vy, 0.5), grid_h)

    # Gentle anti-aliasing pre-filter only when cell_px > 1 (zero blur at 1px!)
    blur_rad = g.math('MULTIPLY', g.math('MAXIMUM', g.math('SUBTRACT', cell_px, 1.0), 0.0), 0.38)
    prefilter = g.node('CompositorNodeBlur', 'Dither prefilter')
    prefilter.inputs['Type'].default_value = 'Gaussian'
    g.put(prefilter.inputs['Image'], original)
    g.put(prefilter.inputs['Size'], g.xyz(blur_rad, blur_rad, 0.0, 'Dither prefilter radius'))
    sampled = g.sample(prefilter.outputs[0], cu, cv, 'Dither cell sample')

    # 2. Threshold patterns:
    # 0: Bayer 4x4, 1: Bayer 8x8, 2: Bayer 2x2, 3: Blue Noise, 4: Halftone Dots, 5: Lines
    def _tex_threshold(image_datablock, size, label):
        img_node = g.node('CompositorNodeImage', label)
        img_node.image = image_datablock
        tu = g.math('DIVIDE', g.math('ADD', vx, 0.5), float(size))
        tv = g.math('DIVIDE', g.math('ADD', vy, 0.5), float(size))
        return g.luminance(_sample_repeat(g, img_node.outputs[0], tu, tv, label + ' sample', nearest=True),
                           label + ' val')

    t_bayer4 = _tex_threshold(bayer_image(2), 4, 'Bayer 4x4')
    t_bayer8 = _tex_threshold(bayer_image(3), 8, 'Bayer 8x8')
    t_bayer2 = _tex_threshold(bayer_image(1), 2, 'Bayer 2x2')
    t_blue = _tex_threshold(blue_noise_image(64), 64, 'Blue Noise 64')

    # Continuous rotated coordinates for crisp smooth Halftone Dots & Lines
    px_x = g.math('MULTIPLY', uv[0], dimensions[0])
    px_y = g.math('MULTIPLY', uv[1], dimensions[1])
    # Period scales smoothly with virtual pixel size (minimum 4px so circles/lines look crisp)
    period = g.math('MAXIMUM', g.math('MULTIPLY', cell_px, 2.5), 4.0)
    ang = inputs['Dither Angle']
    ca = g.math('COSINE', ang)
    sa = g.math('SINE', ang)
    ru = g.math('DIVIDE', g.math('SUBTRACT', g.math('MULTIPLY', px_x, ca), g.math('MULTIPLY', px_y, sa)), period)
    rv = g.math('DIVIDE', g.math('ADD', g.math('MULTIPLY', px_x, sa), g.math('MULTIPLY', px_y, ca)), period)

    du = g.math('SUBTRACT', g.math('FRACT', ru), 0.5)
    dv = g.math('SUBTRACT', g.math('FRACT', rv), 0.5)
    r2 = g.math('ADD', g.math('MULTIPLY', du, du), g.math('MULTIPLY', dv, dv))
    # Area-balanced circular halftone threshold: 2 * r^2 * 1.45 maps [0..0.5] radius nicely across [0..1]
    t_halftone = g.math('MULTIPLY', r2, 2.85, clamp=True, label='Halftone dot threshold')

    # Triangle wave for clean parallel engraving lines
    t_lines = g.math('ABSOLUTE', g.math('SUBTRACT', g.math('MULTIPLY', g.math('FRACT', ru), 2.0), 1.0),
                     label='Lines threshold')

    threshold = _index_switch(
        g, 'FLOAT', inputs['Dither Pattern'],
        (t_bayer4, t_bayer8, t_bayer2, t_blue, t_halftone, t_lines),
        'Dither pattern select',
    )

    # Spread blends between flat posterization (0.5) and full pattern threshold (T)
    spread = inputs['Dither Spread']
    thresh_adj = g.math('ADD', 0.5, g.math('MULTIPLY', g.math('SUBTRACT', threshold, 0.5), spread),
                        clamp=True, label='Adjusted dither threshold')

    # Smooth AA softness for Halftone / Lines (patterns 4 & 5), crisp hard step for Bayer / Blue Noise
    is_analytic = g.math('GREATER_THAN', inputs['Dither Pattern'], 3.5)
    aa_width = g.mix(is_analytic, 0.0005, 0.055)

    # For analytic Halftone/Lines, sample continuous tone smoothly at output pixel or cell
    tone_src = g.mix(is_analytic, sampled, original, color=True, label='Tone source')
    lum = g.luminance(tone_src, 'Dither luminance')
    tone = _apply_tone(g, lum, inputs, 'Dither')

    # --- Mode 0: DUOTONE (1-Bit) ---
    diff = g.math('SUBTRACT', tone, thresh_adj)
    mr = g.node('ShaderNodeMapRange', 'Duotone edge AA')
    mr.interpolation_type = 'SMOOTHSTEP'
    mr.clamp = True
    g.put(mr.inputs['Value'], diff)
    g.put(mr.inputs['From Min'], g.math('MULTIPLY', aa_width, -1.0))
    g.put(mr.inputs['From Max'], aa_width)
    g.put(mr.inputs['To Min'], 0.0)
    g.put(mr.inputs['To Max'], 1.0)
    duotone_out = g.mix(mr.outputs['Result'], inputs['Dither Dark'], inputs['Dither Light'],
                        color=True, label='Duotone output')

    # --- Mode 1: PALETTE (7 curated 4-stop palettes + Custom 3-tone) ---
    lut_node = g.node('CompositorNodeImage', 'Dither Palette LUT')
    lut_node.image = palette_lut_image()
    n_palettes = float(len(PALETTE_DEFS))
    # 4-stop dithered index in {0, 1, 2, 3}
    pal_pos = g.math('ADD', g.math('MULTIPLY', tone, 3.0),
                     g.math('SUBTRACT', 1.0, thresh_adj))
    pal_idx = g.math('MINIMUM', g.math('MAXIMUM', g.math('FLOOR', pal_pos), 0.0), 3.0)
    lut_u = g.math('DIVIDE', g.math('ADD', pal_idx, 0.5), 4.0)
    lut_v = g.math('DIVIDE', g.math('ADD', inputs['Dither Palette'], 0.5), n_palettes)
    curated_pal = g.sample(lut_node.outputs[0], lut_u, lut_v, 'Curated palette color', nearest=True)

    # Custom 3-tone (index == len(PALETTE_DEFS))
    cust_pos = g.math('ADD', g.math('MULTIPLY', tone, 2.0),
                      g.math('SUBTRACT', 1.0, thresh_adj))
    cust_idx = g.math('MINIMUM', g.math('MAXIMUM', g.math('FLOOR', cust_pos), 0.0), 2.0)
    cust_c01 = g.mix(g.math('GREATER_THAN', cust_idx, 0.5),
                     inputs['Dither Dark'], inputs['Dither Mid'], color=True)
    custom_pal = g.mix(g.math('GREATER_THAN', cust_idx, 1.5),
                       cust_c01, inputs['Dither Light'], color=True, label='Custom 3-tone palette')
    is_custom_pal = g.math('GREATER_THAN', inputs['Dither Palette'], n_palettes - 0.5)
    palette_out = g.mix(is_custom_pal, curated_pal, custom_pal, color=True, label='Palette output')

    # --- Mode 2: SCENE COLOR (Quantized RGB in perceptual space) ---
    src_ch = g.node('CompositorNodeSeparateColor', 'Dither scene RGB')
    g.put(src_ch.inputs[0], tone_src)
    src_l = g.luminance(tone_src, 'Dither scene luma')
    steps_rgb = g.math('MAXIMUM', g.math('SUBTRACT', inputs['Dither Levels'], 1.0), 1.0)
    bias_t = g.math('SUBTRACT', 1.0, thresh_adj)
    q_rgb = []
    for cname in ('Red', 'Green', 'Blue'):
        c = src_ch.outputs[cname]
        # Saturation + Brightness before perceptual quantization
        c = g.math('ADD', src_l, g.math('MULTIPLY', g.math('SUBTRACT', c, src_l), inputs['Dither Saturation']))
        c = g.math('MULTIPLY', g.math('MAXIMUM', c, 0.0), inputs['Dither Brightness'])
        cp = _apply_tone(g, c, inputs, f'Dither {cname}')
        q = g.math('DIVIDE',
                   g.math('MINIMUM', g.math('MAXIMUM', g.math('FLOOR', g.math('ADD',
                       g.math('MULTIPLY', cp, steps_rgb), bias_t)), 0.0), steps_rgb),
                   steps_rgb)
        q_rgb.append(g.math('POWER', q, 2.2, clamp=True))
    comb_rgb = g.node('CompositorNodeCombineColor', 'Quantized scene color')
    g.put(comb_rgb.inputs['Red'], q_rgb[0])
    g.put(comb_rgb.inputs['Green'], q_rgb[1])
    g.put(comb_rgb.inputs['Blue'], q_rgb[2])
    g.put(comb_rgb.inputs['Alpha'], 1.0)
    scene_color_out = comb_rgb.outputs[0]

    # --- Mode 3: TINTED LUMA (Dithered luminance + clean scene hue) ---
    q_luma = g.math('DIVIDE',
                    g.math('MINIMUM', g.math('MAXIMUM', g.math('FLOOR', g.math('ADD',
                        g.math('MULTIPLY', tone, steps_rgb), bias_t)), 0.0), steps_rgb),
                    steps_rgb)
    q_lin = g.math('POWER', q_luma, 2.2, clamp=True)
    inv_l = g.math('DIVIDE', 1.0, g.math('MAXIMUM', src_l, 0.02))
    tint_rgb = []
    for cname in ('Red', 'Green', 'Blue'):
        c = src_ch.outputs[cname]
        c = g.math('ADD', src_l, g.math('MULTIPLY', g.math('SUBTRACT', c, src_l), inputs['Dither Saturation']))
        # Normalize chroma safely so highlights/midtones stay rich without exploding darks
        norm_c = g.math('MINIMUM', g.math('MULTIPLY', g.math('MAXIMUM', c, 0.0), inv_l), 2.5)
        scaled = g.math('MULTIPLY', g.math('MULTIPLY', norm_c, q_lin), inputs['Dither Brightness'])
        tint_rgb.append(scaled)
    comb_tint = g.node('CompositorNodeCombineColor', 'Tinted luma color')
    g.put(comb_tint.inputs['Red'], tint_rgb[0])
    g.put(comb_tint.inputs['Green'], tint_rgb[1])
    g.put(comb_tint.inputs['Blue'], tint_rgb[2])
    g.put(comb_tint.inputs['Alpha'], 1.0)
    # Blend dark shadow level cleanly toward Dither Dark
    tinted_out = g.mix(g.math('GREATER_THAN', q_luma, 0.01),
                       inputs['Dither Dark'], comb_tint.outputs[0], color=True, label='Tinted luma output')

    # Select active Dither color mode
    dither_col = _index_switch(
        g, 'RGBA', inputs['Dither Color Mode'],
        (duotone_out, palette_out, scene_color_out, tinted_out),
        'Dither color mode select',
    )

    # Composite crisp geometry/luminance outlines when enabled
    outline_amt = g.math('MULTIPLY', inputs['Dither Outlines'], outlines_mask, clamp=True)
    dither_col = g.mix(outline_amt, dither_col, inputs['Dither Outline Color'],
                       color=True, label='Dither outlines')

    # Preserve source alpha cleanly if transparent background is requested
    src_alpha = g.node('CompositorNodeSeparateColor', 'Dither source alpha')
    g.put(src_alpha.inputs[0], original)
    out_alpha = g.node('CompositorNodeSetAlpha', 'Dither output alpha')
    out_alpha.inputs['Type'].default_value = 'Replace Alpha'
    g.put(out_alpha.inputs['Image'], dither_col)
    g.put(out_alpha.inputs['Alpha'], g.mix(inputs['Transparent'], 1.0, src_alpha.outputs['Alpha']))
    return out_alpha.outputs[0]
