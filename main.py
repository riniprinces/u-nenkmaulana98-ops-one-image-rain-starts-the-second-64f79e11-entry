#!/usr/bin/env python3
"""One image: rain starts the second the laundry goes out.

A single flat-illustration frame, drawn with a tiny built-in rasterizer.
Pure Python standard library only; renders at 2x and box-downscales to
a 1024x1024 PNG.

Usage: python3 main.py [output_path]   (default /output/entry.png)
"""
import math
import struct
import sys
import zlib

SS = 2
SIZE = 1024
SW = SH = SIZE * SS
pixels = bytearray(SW * SH * 3)


def rgb(hexstr):
    h = hexstr.lstrip('#')
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


INK = rgb('#1c2733')
WHITE = rgb('#ffffff')


def blend(x, y, col, alpha):
    if 0 <= x < SW and 0 <= y < SH:
        i = (y * SW + x) * 3
        if alpha >= 1.0:
            pixels[i:i + 3] = bytes(col)
        else:
            keep = 1.0 - alpha
            pixels[i] = int(pixels[i] * keep + col[0] * alpha)
            pixels[i + 1] = int(pixels[i + 1] * keep + col[1] * alpha)
            pixels[i + 2] = int(pixels[i + 2] * keep + col[2] * alpha)


def rect(x, y, w, h, col, alpha=1.0):
    for yy in range(max(0, int(y * SS)), min(SH, int((y + h) * SS))):
        for xx in range(max(0, int(x * SS)), min(SW, int((x + w) * SS))):
            blend(xx, yy, col, alpha)


def poly(points, col, alpha=1.0):
    pts = [(x * SS, y * SS) for x, y in points]
    top = max(0, int(min(p[1] for p in pts)))
    bottom = min(SH - 1, int(max(p[1] for p in pts)))
    count = len(pts)
    for yy in range(top, bottom + 1):
        crossings = []
        for i in range(count):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % count]
            if (y1 <= yy < y2) or (y2 <= yy < y1):
                crossings.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
        crossings.sort()
        for i in range(0, len(crossings) - 1, 2):
            lo = max(0, int(crossings[i]))
            hi = min(SW - 1, int(crossings[i + 1]))
            for xx in range(lo, hi + 1):
                blend(xx, yy, col, alpha)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
    for yy in range(max(0, int(cy - ry)), min(SH - 1, int(cy + ry)) + 1):
        t = (yy - cy) / ry
        if abs(t) <= 1.0:
            dx = rx * math.sqrt(1.0 - t * t)
            for xx in range(max(0, int(cx - dx)), min(SW - 1, int(cx + dx)) + 1):
                blend(xx, yy, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def seg(x1, y1, x2, y2, width, col, alpha=1.0):
    dx, dy = x2 - x1, y2 - y1
    length = max(1.0, math.hypot(dx, dy))
    nx = -dy / length * width / 2
    ny = dx / length * width / 2
    poly([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
          (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, alpha)
    circle(x1, y1, width / 2, col, alpha)
    circle(x2, y2, width / 2, col, alpha)


def chain(points, width, col, alpha=1.0):
    for a, b in zip(points, points[1:]):
        seg(a[0], a[1], b[0], b[1], width, col, alpha)


def outline(points, width, col=INK, alpha=1.0):
    chain(points + [points[0]], width, col, alpha)


def arc(cx, cy, rx, ry, width, col, a0, a1, alpha=1.0):
    steps = 56
    pts = [(cx + rx * math.cos(a0 + (a1 - a0) * i / steps),
            cy + ry * math.sin(a0 + (a1 - a0) * i / steps))
           for i in range(steps + 1)]
    chain(pts, width, col, alpha)


def ring(cx, cy, rx, ry, width, col, alpha=1.0):
    arc(cx, cy, rx, ry, width, col, 0.0, 2 * math.pi, alpha)


def rrect(x, y, w, h, r, col, alpha=1.0):
    rect(x + r, y, w - 2 * r, h, col, alpha)
    rect(x, y + r, w, h - 2 * r, col, alpha)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col, alpha)


def teardrop(cx, cy, size, col, alpha=1.0):
    """Fat raindrop: pointed tip, round belly."""
    belly_cy = cy + size * 0.32
    radius = size * 0.64
    pts = [(cx, cy - size)]
    for i in range(29):
        a = math.radians(-52 + 284 * i / 28)   # sweep round the belly
        pts.append((cx + radius * math.cos(a), belly_cy + radius * math.sin(a)))
    poly(pts, col, alpha)
    circle(cx - size * 0.24, cy + size * 0.34, size * 0.15, WHITE, 0.8 * alpha)


def splash(x, y, scale=1.0):
    for ang in (-0.95, -0.5, 0.0, 0.5, 0.95):
        seg(x, y, x + 30 * scale * math.sin(ang),
            y - 28 * scale * math.cos(ang), 6 * scale, rgb('#2f9bff'))
        circle(x + 36 * scale * math.sin(ang),
               y - 34 * scale * math.cos(ang), 5 * scale, rgb('#2f9bff'))


def mix(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


# --------------------------------------------------------------- backdrop
def backdrop():
    sky_top, sky_low = rgb('#38b0ff'), rgb('#cdf3ff')
    for y in range(0, 824, 4):
        rect(0, y, SIZE, 4, mix(sky_top, sky_low, y / 824))
    # the storm half: a hard diagonal the sky clearly waited to draw
    poly([(452, 0), (1024, 0), (1024, 824), (828, 824), (612, 420), (500, 130)],
         rgb('#5b6b82'), 0.95)
    poly([(452, 0), (540, 0), (612, 420), (828, 824), (762, 824),
          (548, 420), (478, 130)], rgb('#8496ad'), 0.5)


def sun():
    cx, cy = 148, 146
    for i in range(12):
        a = i * math.pi / 6 + 0.26
        seg(cx + 94 * math.cos(a), cy + 94 * math.sin(a),
            cx + 130 * math.cos(a), cy + 130 * math.sin(a), 13, rgb('#ffb020'))
    circle(cx, cy, 87, INK)
    circle(cx, cy, 79, rgb('#ffd93b'))
    circle(cx - 28, cy - 12, 8, INK)
    circle(cx + 28, cy - 12, 8, INK)
    arc(cx, cy + 6, 34, 28, 7, INK, 0.3, math.pi - 0.3)
    circle(cx - 49, cy + 15, 13, rgb('#ff9d5c'), 0.85)
    circle(cx + 49, cy + 15, 13, rgb('#ff9d5c'), 0.85)


def storm_cloud():
    blobs = [(598, 208, 148, 94), (732, 138, 204, 124), (898, 186, 162, 114),
             (758, 242, 268, 94), (968, 272, 108, 78)]
    for cx, cy, rx, ry in blobs:
        ellipse(cx, cy + 8, rx + 8, ry + 8, INK)
    for cx, cy, rx, ry in blobs:
        ellipse(cx, cy, rx, ry, rgb('#2f3d52'))
    ellipse(698, 112, 148, 68, rgb('#46586f'))
    ellipse(878, 148, 108, 58, rgb('#46586f'))
    ellipse(560, 252, 92, 52, rgb('#3a4a61'))
    # smug: it waited for the last sock
    for ex in (714, 804):
        ellipse(ex, 204, 30, 37, WHITE)
        circle(ex + 5, 222, 13, INK)
        circle(ex + 10, 216, 4, WHITE)
    seg(676, 156, 744, 176, 11, INK)
    seg(846, 156, 780, 176, 11, INK)
    arc(762, 232, 54, 36, 9, rgb('#e2e8f0'), 0.12, math.pi * 0.78)


def yard():
    for i, x in enumerate(range(-8, 1030, 86)):
        col = rgb('#dda96c') if i % 2 == 0 else rgb('#cf9757')
        rect(x, 622, 82, 200, col)
        poly([(x, 622), (x + 41, 592), (x + 82, 622)], col)
        seg(x + 82, 604, x + 82, 822, 5, rgb('#9a6a35'))
    rect(0, 670, SIZE, 20, rgb('#b57f45'))
    rect(0, 764, SIZE, 20, rgb('#b57f45'))
    poly([(648, 592), (1024, 592), (1024, 822), (812, 822)], rgb('#2f3d52'), 0.32)
    rect(0, 814, SIZE, 210, rgb('#37b24d'))
    poly([(700, 814), (1024, 814), (1024, 1024), (806, 1024)], rgb('#1e6b34'), 0.42)
    for i in range(76):
        x = (i * 149) % 1024
        y = 848 + (i * 67) % 158
        seg(x, y, x - 6, y - 24, 5,
            rgb('#2f9e44') if x < 660 else rgb('#1e7a38'))
    for i, (x, y) in enumerate([(58, 908), (148, 958), (338, 928),
                                (428, 978), (88, 862), (382, 862)]):
        for k in range(5):
            a = k * 2 * math.pi / 5
            circle(x + 11 * math.cos(a), y + 11 * math.sin(a), 9,
                   rgb('#ff6b9d') if i % 2 else WHITE)
        circle(x, y, 7, rgb('#ffd93b'))


# ---------------------------------------------------------------- laundry
def line_y(x):
    return 364 - (x - 68) * 80 / 890


def clothespin(x):
    y = line_y(x)
    rrect(x - 7, y - 17, 14, 36, 5, rgb('#ffd93b'))
    seg(x, y - 15, x, y + 17, 3, rgb('#b8860b'))


def wet_blob(cx, cy, r):
    for dx, dy, rr in ((0, 0, 1.0), (-0.55, 0.25, 0.62), (0.55, 0.2, 0.58),
                       (0.1, -0.5, 0.55), (-0.15, 0.55, 0.5)):
        ellipse(cx + dx * r, cy + dy * r, rr * r, rr * r * 0.8,
                rgb('#7fa8cc'), 0.9)
    ellipse(cx, cy, r * 0.5, r * 0.4, rgb('#4f7fae'), 0.85)


def laundry():
    seg(68, 342, 68, 848, 20, rgb('#8a5a2b'))
    seg(958, 262, 958, 848, 20, rgb('#8a5a2b'))
    seg(68, line_y(68), 958, line_y(958), 6, INK)

    # striped towel, still dry and smug about it
    tx, tw = 428, 104
    ty = line_y(tx + tw / 2)
    towel = [(tx, ty), (tx + tw, ty - 9), (tx + tw - 4, ty + 208),
             (tx + tw / 2, ty + 190), (tx + 4, ty + 210)]
    poly(towel, WHITE)
    for i, col in enumerate(('#ff5964', '#ffffff', '#35a7ff', '#ffffff', '#ff5964')):
        yy = ty + 16 + i * 39
        poly([(tx + 3, yy), (tx + tw - 3, yy - 8),
              (tx + tw - 4, yy + 23), (tx + 4, yy + 31)], rgb(col))
    outline(towel, 7)
    wet_blob(tx + tw - 16, ty + 52, 15)

    # hero white shirt, first wet spots blooming
    sx = 548
    sy = line_y(sx + 80)
    shirt = [(sx + 36, sy), (sx + 126, sy - 7), (sx + 178, sy + 54),
             (sx + 144, sy + 104), (sx + 142, sy + 242), (sx + 20, sy + 250),
             (sx + 18, sy + 106), (sx - 16, sy + 56)]
    poly(shirt, WHITE)
    poly([(sx + 20, sy + 106), (sx + 142, sy + 98),
          (sx + 142, sy + 242), (sx + 20, sy + 250)], rgb('#edf3fa'))
    outline(shirt, 8)
    arc(sx + 81, sy - 5, 39, 30, 8, INK, 0.1, math.pi - 0.1)
    seg(sx + 20, sy + 222, sx + 142, sy + 215, 5, rgb('#c3d2e4'))
    wet_blob(sx + 60, sy + 82, 30)
    wet_blob(sx + 112, sy + 148, 23)
    wet_blob(sx + 52, sy + 188, 18)
    wet_blob(sx + 122, sy + 58, 14)
    teardrop(sx + 81, sy + 290, 20, rgb('#35a7ff'))   # drip off the hem

    # polka-dot underpants
    ux, uw = 722, 104
    uy = line_y(ux + uw / 2)
    pants = [(ux, uy), (ux + uw, uy - 9), (ux + uw - 6, uy + 116),
             (ux + uw * 0.62, uy + 90), (ux + uw * 0.38, uy + 90),
             (ux + 6, uy + 116)]
    poly(pants, rgb('#ff6b9d'))
    rect(ux, uy - 2, uw, 24, WHITE)
    for i in range(9):
        circle(ux + 18 + (i % 3) * 35, uy + 47 + (i // 3) * 29, 10, WHITE)
    outline(pants, 7)
    seg(ux, uy + 22, ux + uw, uy + 13, 5, INK)

    # red socks, already speckled
    for ox in (848, 898):
        oy = line_y(ox)
        sock = [(ox, oy), (ox + 34, oy - 3), (ox + 34, oy + 76),
                (ox + 58, oy + 102), (ox + 52, oy + 130), (ox + 8, oy + 126),
                (ox, oy + 94)]
        poly(sock, rgb('#e63946'))
        rect(ox, oy - 2, 34, 20, WHITE)
        outline(sock, 6)
        circle(ox + 17, oy + 58, 9, rgb('#8f1d2c'), 0.8)

    for x in (438, 522, 586, 676, 732, 816, 855, 905):
        clothespin(x)


def first_rain():
    # sparse: these are the FIRST drops, not a downpour (yet)
    for i in range(24):
        x = 512 + (i * 167) % 492
        y = 352 + (i * 211) % 428
        seg(x, y, x - 13, y + 54, 6, rgb('#a8dcff'), 0.8)
    for i in range(14):
        x = 528 + (i * 149) % 462
        y = 366 + (i * 181) % 372
        teardrop(x, y, 19 + (i % 3) * 5, rgb('#2f9bff'))
    splash(608, 398, 0.9)      # crown splash on the shirt's shoulder
    splash(770, 452, 0.7)
    splash(918, 806, 0.8)


# ------------------------------------------------------------------ owner
def owner():
    skin, hair, dress = rgb('#ffc79a'), rgb('#5b3a1e'), rgb('#0aa6a6')
    # dress
    body = [(142, 1024), (160, 716), (218, 672), (300, 702), (348, 1024)]
    poly(body, dress)
    outline(body, 8)
    poly([(198, 768), (296, 768), (316, 1024), (182, 1024)], WHITE, 0.94)
    seg(198, 768, 182, 1024, 6, rgb('#c3d2e4'))
    seg(296, 768, 316, 1024, 6, rgb('#c3d2e4'))
    rrect(222, 838, 52, 44, 8, rgb('#ffe3ec'))
    ring(248, 860, 26, 22, 4, rgb('#e8a7bd'))
    arc(232, 700, 42, 30, 9, WHITE, 0.15, math.pi - 0.15)   # collar
    # arm flying to her cheek
    seg(176, 728, 124, 660, 54, INK)
    seg(176, 728, 124, 660, 45, dress)
    seg(124, 660, 136, 602, 42, INK)
    seg(124, 660, 136, 602, 33, skin)
    circle(138, 594, 24, skin)
    ring(138, 594, 24, 24, 6, INK)
    # raised arm, clear of her head, hand still on the last pin
    seg(302, 706, 378, 548, 60, INK)
    seg(302, 706, 378, 548, 50, dress)
    seg(378, 548, 400, 392, 46, INK)
    seg(378, 548, 400, 392, 37, skin)
    # the last sock, pinned a heartbeat ago
    sock = [(384, 402), (418, 398), (418, 456), (442, 480), (436, 506),
            (394, 502), (384, 472)]
    poly(sock, rgb('#ffd93b'))
    rect(384, 400, 34, 18, WHITE)
    outline(sock, 6)
    circle(401, 380, 25, skin)
    ring(401, 380, 25, 25, 6, INK)
    clothespin(401)
    # head
    circle(118, 466, 47, hair)
    ring(118, 466, 47, 47, 7, INK)
    circle(118, 466, 15, rgb('#ff5964'))
    ellipse(224, 510, 118, 108, hair)
    ellipse(224, 548, 103, 99, skin)
    ellipse(224, 476, 103, 52, hair)
    arc(224, 548, 103, 99, 7, INK, 0.12, math.pi - 0.12)
    # eyes wide, locked on the cloud
    for ex in (189, 261):
        ellipse(ex, 546, 25, 32, WHITE)
        ring(ex, 546, 25, 32, 5, INK)
        circle(ex + 10, 529, 11, INK)
        circle(ex + 14, 524, 4, WHITE)
    arc(189, 508, 31, 19, 8, INK, math.pi * 1.1, math.pi * 1.9)
    arc(261, 508, 31, 19, 8, INK, math.pi * 1.1, math.pi * 1.9)
    seg(233, 562, 225, 590, 6, rgb('#e08a52'))
    ellipse(231, 626, 19, 25, INK)                    # the O of betrayal
    ellipse(231, 637, 11, 13, rgb('#c94f6d'))
    circle(161, 604, 17, rgb('#ff9d9d'), 0.75)
    circle(299, 604, 17, rgb('#ff9d9d'), 0.75)
    teardrop(306, 470, 16, rgb('#2f9bff'))            # first drop, on her hair
    splash(306, 492, 0.55)


# ------------------------------------------------------- basket, cat, etc
def foreground():
    # empty basket, knocked on its side
    body = [(452, 884), (572, 856), (596, 946), (478, 978)]
    poly(body, rgb('#e3ac60'))
    for i in range(4):
        seg(478 + i * 30, 878 - i * 7, 502 + i * 30, 964 - i * 8,
            5, rgb('#b57f45'))
    seg(458, 922, 584, 900, 6, rgb('#b57f45'))
    seg(466, 952, 590, 928, 6, rgb('#b57f45'))
    outline(body, 7)
    ellipse(452, 932, 30, 50, rgb('#8a5a2b'))
    ring(452, 932, 30, 50, 7, INK)
    ellipse(452, 932, 17, 34, rgb('#5f3c18'))
    arc(522, 884, 58, 42, 9, rgb('#8a5a2b'), math.pi * 1.02, math.pi * 1.98)
    # one sock escaped onto the grass
    seg(612, 972, 652, 958, 24, rgb('#ffd93b'))
    seg(652, 958, 668, 982, 24, rgb('#ffd93b'))
    # puddle just starting under the shirt
    ellipse(630, 950, 108, 26, rgb('#4db8ff'))
    ring(630, 950, 108, 26, 5, rgb('#1d6fb8'))
    ring(612, 948, 44, 11, 4, rgb('#cdf3ff'))
    ring(672, 954, 27, 7, 4, rgb('#cdf3ff'))
    teardrop(630, 904, 16, rgb('#2f9bff'))
    # wet paw prints trailing out of the rain
    for x, y in ((724, 964), (756, 940), (784, 968), (812, 944)):
        ellipse(x, y, 13, 9, rgb('#1e5c2e'), 0.85)
        for k in (-1, 0, 1):
            circle(x + k * 11, y - 13, 5, rgb('#1e5c2e'), 0.85)
    # cat, already leaving
    cat = rgb('#ff8c42')
    for i, y in enumerate((856, 886, 916)):
        seg(736 - i * 16, y, 798, y, 8, WHITE, 0.9)
    chain([(818, 864), (782, 830), (758, 796)], 20, cat)
    circle(758, 796, 12, rgb('#d96a1e'))
    ellipse(866, 888, 78, 44, cat)
    ring(866, 888, 78, 44, 6, INK)
    for x, y in ((822, 920), (856, 930), (908, 924), (932, 910)):
        seg(x, y - 16, x - 16, y + 22, 17, cat)
        circle(x - 18, y + 24, 11, cat)
    circle(948, 860, 42, cat)
    ring(948, 860, 42, 42, 6, INK)
    for ear in ([(920, 830), (926, 796), (946, 822)],
                [(952, 822), (974, 796), (978, 832)]):
        poly(ear, cat)
        outline(ear, 5)
    ellipse(960, 854, 11, 14, WHITE)
    circle(964, 848, 6, INK)
    seg(974, 876, 988, 882, 5, INK)
    for x in (838, 866, 892):
        seg(x, 852, x - 6, 882, 8, rgb('#d96a1e'))
    teardrop(902, 796, 15, rgb('#2f9bff'))   # drop chasing the cat


def draw():
    backdrop()
    sun()
    storm_cloud()
    yard()
    laundry()
    first_rain()
    owner()
    foreground()
    for x, y, s in ((706, 648, 24), (884, 566, 28), (646, 762, 22)):
        teardrop(x, y, s, rgb('#2f9bff'))


def save_png(path):
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)
        for x in range(SIZE):
            r = g = b = 0
            for dy in range(SS):
                base = ((y * SS + dy) * SW + x * SS) * 3
                for dx in range(SS):
                    i = base + dx * 3
                    r += pixels[i]
                    g += pixels[i + 1]
                    b += pixels[i + 2]
            n = SS * SS
            raw += bytes((r // n, g // n, b // n))

    def chunk(tag, data):
        return (struct.pack('>I', len(data)) + tag + data +
                struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff))

    png = (b'\x89PNG\r\n\x1a\n' +
           chunk(b'IHDR', struct.pack('>IIBBBBB', SIZE, SIZE, 8, 2, 0, 0, 0)) +
           chunk(b'IDAT', zlib.compress(bytes(raw), 9)) +
           chunk(b'IEND', b''))
    with open(path, 'wb') as fh:
        fh.write(png)


if __name__ == '__main__':
    draw()
    save_png(sys.argv[1] if len(sys.argv) > 1 else '/output/entry.png')
