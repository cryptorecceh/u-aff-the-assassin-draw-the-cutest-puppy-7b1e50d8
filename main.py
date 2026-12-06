#!/usr/bin/env python3
"""Draw the Cutest Puppy -- one cute puppy image, drawn with code.

Pure Python standard library only (no Pillow, no numpy, no network).
Writes a single 800x800 PNG to /output/entry.png.

How it works
------------
* A tiny software rasterizer draws filled ellipses, rotated blobs,
  polygons and bezier strokes into an RGB buffer at 2x resolution,
  then box-downsamples to 800x800 for smooth anti-aliased edges.
* A hand-written PNG encoder (struct + zlib, stdlib only) writes the
  file. No third-party imports anywhere.
* The picture is fully deterministic: same code, same bytes, every run.

The puppy
---------
A big-headed golden puppy, drawn to read as cute at first glance:
oversized glossy eyes, floppy chocolate ears, a big cream muzzle,
pink blush, a tiny tongue peeking out, a coral bandana, and a soft
warm background with a halo, hearts and paw prints.
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas

SIZE = 800          # final image, square
SS = 2              # supersampling factor (render at 1600x1600)
W = SIZE * SS
OUT = "/output/entry.png"


def rgb(hexstr):
    """'#RRGGBB' -> (r, g, b)."""
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


class Canvas:
    def __init__(self):
        self.buf = bytearray(W * W * 3)

    def _span(self, y, x0, x1, color, alpha=1.0):
        """Fill one horizontal run of pixels on row y (2x space)."""
        if y < 0 or y >= W:
            return
        x0 = max(0, int(math.ceil(x0)))
        x1 = min(W - 1, int(math.floor(x1)))
        if x1 < x0:
            return
        base = (y * W + x0) * 3
        if alpha >= 1.0:
            r, g, b = color
            n = x1 - x0 + 1
            self.buf[base:base + n * 3] = bytes((r, g, b)) * n
        else:
            r, g, b = color
            ia = 1.0 - alpha
            for x in range(x0, x1 + 1):
                i = (y * W + x) * 3
                self.buf[i] = int(r * alpha + self.buf[i] * ia)
                self.buf[i + 1] = int(g * alpha + self.buf[i + 1] * ia)
                self.buf[i + 2] = int(b * alpha + self.buf[i + 2] * ia)

    def ellipse(self, cx, cy, rx, ry, color, alpha=1.0):
        """Filled ellipse, centre/radii given in 800-space."""
        cx, cy, rx, ry = cx * SS, cy * SS, rx * SS, ry * SS
        y0 = int(math.ceil(cy - ry))
        y1 = int(math.floor(cy + ry))
        for y in range(max(0, y0), min(W - 1, y1) + 1):
            t = (y - cy) / ry
            if abs(t) > 1.0:
                continue
            dx = rx * math.sqrt(max(0.0, 1.0 - t * t))
            self._span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color, alpha=1.0):
        self.ellipse(cx, cy, r, r, color, alpha)

    def blob(self, cx, cy, rx, ry, tilt_deg, color, alpha=1.0, n=48):
        """Filled rotated ellipse, approximated as a polygon."""
        tilt = math.radians(tilt_deg)
        ct, st = math.cos(tilt), math.sin(tilt)
        pts = []
        for i in range(n):
            a = 2.0 * math.pi * i / n
            x = rx * math.cos(a)
            y = ry * math.sin(a)
            pts.append((cx + x * ct - y * st, cy + x * st + y * ct))
        self.polygon(pts, color, alpha)

    def polygon(self, pts, color, alpha=1.0):
        """Filled polygon, points in 800-space (scanline, even-odd)."""
        pts = [(x * SS, y * SS) for x, y in pts]
        ys = [p[1] for p in pts]
        y0 = int(math.ceil(min(ys)))
        y1 = int(math.floor(max(ys)))
        n = len(pts)
        for y in range(max(0, y0), min(W - 1, y1) + 1):
            xs = []
            for i in range(n):
                x1, y1p = pts[i]
                x2, y2p = pts[(i + 1) % n]
                if (y1p <= y < y2p) or (y2p <= y < y1p):
                    t = (y - y1p) / (y2p - y1p)
                    xs.append(x1 + t * (x2 - x1))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self._span(y, xs[k], xs[k + 1], color, alpha)

    def stamp(self, cx, cy, r, color, alpha=1.0):
        self.circle(cx, cy, r, color, alpha)

    def thick_line(self, x0, y0, x1, y1, width, color, alpha=1.0):
        """Round-capped stroke from (x0,y0) to (x1,y1), 800-space."""
        steps = max(2, int(math.hypot(x1 - x0, y1 - y0)))
        for i in range(steps + 1):
            t = i / steps
            self.stamp(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t,
                       width / 2.0, color, alpha)

    def quad_curve(self, x0, y0, cx, cy, x1, y1, width, color, alpha=1.0):
        """Quadratic bezier stroke, stamped as small circles."""
        steps = 24
        for i in range(steps + 1):
            t = i / steps
            mt = 1.0 - t
            x = mt * mt * x0 + 2 * mt * t * cx + t * t * x1
            y = mt * mt * y0 + 2 * mt * t * cy + t * t * y1
            self.stamp(x, y, width / 2.0, color, alpha)

    def vgrad(self, top, bottom):
        """Vertical background gradient, top colour -> bottom colour."""
        for y in range(W):
            t = y / (W - 1)
            c = tuple(int(top[i] + (bottom[i] - top[i]) * t)
                      for i in range(3))
            self._span(y, 0, W - 1, c)

    def downsample(self):
        """Box-average the 2x buffer down to SIZE x SIZE RGB bytes."""
        out = bytearray(SIZE * SIZE * 3)
        for y in range(SIZE):
            for x in range(SIZE):
                sx, sy = x * SS, y * SS
                acc = [0, 0, 0]
                for dy in range(SS):
                    base = ((sy + dy) * W + sx) * 3
                    for dx in range(SS):
                        i = base + dx * 3
                        acc[0] += self.buf[i]
                        acc[1] += self.buf[i + 1]
                        acc[2] += self.buf[i + 2]
                o = (y * SIZE + x) * 3
                n = SS * SS
                out[o] = acc[0] // n
                out[o + 1] = acc[1] // n
                out[o + 2] = acc[2] // n
        return bytes(out)


# ---------------------------------------------------------------- png

def write_png(path, pixels, size):
    """Encode raw RGB bytes as a PNG (filter 0 rows, zlib level 9)."""
    def chunk(kind, data):
        c = struct.pack(">I", len(data)) + kind + data
        return c + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = size * 3
    for y in range(size):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", zlib.compress(bytes(raw), 9)))
        f.write(chunk(b"IEND", b""))


# ---------------------------------------------------------------- puppy

GOLD = rgb("#F2BE78")      # main fur
GOLD_DARK = rgb("#E5A558")  # shading fur
GOLD_LIGHT = rgb("#F8D193")  # forehead tuft / highlights
CREAM = rgb("#FDEFD4")     # muzzle, chest
BROWN = rgb("#8A5A33")     # floppy ears
BROWN_DARK = rgb("#5A3A22")  # nose, mouth, eyes
BROWN_MID = rgb("#A9743F")  # inner ear
PINK = rgb("#F27D8A")      # bandana, hearts, tongue
PINK_SOFT = rgb("#F5A3A3")  # blush
DARK = rgb("#3A2A1E")      # eye pupils


def paw_print(c, cx, cy, s, color, alpha=1.0):
    """One tiny paw print: big pad + three toes."""
    c.ellipse(cx, cy + 6 * s, 11 * s, 8 * s, color, alpha)
    for dx, dy in ((-13, -6), (0, -10), (13, -6)):
        c.ellipse(cx + dx * s, cy + dy * s, 5 * s, 6.5 * s, color, alpha)


def heart(c, cx, cy, s, color, alpha=1.0):
    """Small heart from two circles and a triangle."""
    c.circle(cx - 6 * s, cy - 2 * s, 7 * s, color, alpha)
    c.circle(cx + 6 * s, cy - 2 * s, 7 * s, color, alpha)
    c.polygon([(cx - 12.5 * s, cy - 1 * s), (cx + 12.5 * s, cy - 1 * s),
               (cx, cy + 12 * s)], color, alpha)


def draw():
    c = Canvas()

    # -- background: warm cream gradient + soft halo behind the puppy
    c.vgrad(rgb("#FFF7EA"), rgb("#FFE9C9"))
    c.circle(400, 380, 310, rgb("#FFD9A0"), alpha=0.28)
    c.circle(400, 380, 250, rgb("#FFE3B8"), alpha=0.30)

    # -- faint background decor: paw prints + hearts in the corners
    paw_print(c, 120, 130, 0.9, rgb("#F3D9B8"), alpha=0.55)
    paw_print(c, 690, 620, 0.8, rgb("#F3D9B8"), alpha=0.5)
    paw_print(c, 110, 640, 0.7, rgb("#F3D9B8"), alpha=0.45)
    heart(c, 660, 140, 1.0, rgb("#F6C6C6"), alpha=0.75)
    heart(c, 150, 250, 0.7, rgb("#F6C6C6"), alpha=0.6)

    # -- soft ground shadow
    c.ellipse(400, 712, 215, 30, rgb("#B98A5A"), alpha=0.20)

    # -- tail (behind the body, right side, small and tucked away)
    c.blob(540, 616, 16, 44, 42, GOLD_DARK)

    # -- body: sitting puppy, small under the big head
    c.ellipse(400, 648, 150, 92, GOLD)
    c.ellipse(400, 660, 95, 60, CREAM)          # chest patch
    c.ellipse(278, 668, 46, 30, GOLD_DARK)      # hind paw, left
    c.ellipse(522, 668, 46, 30, GOLD_DARK)      # hind paw, right

    # -- coral bandana around the neck, knot + two tails
    c.polygon([(296, 540), (504, 540), (492, 586), (308, 586)], PINK)
    c.circle(400, 572, 19, rgb("#D84F5F"))
    c.polygon([(388, 584), (412, 584), (424, 646), (400, 632), (376, 646)],
              rgb("#E85D5D"))
    c.circle(400, 560, 7, rgb("#FFFFFF"), alpha=0.85)  # knot shine
    heart(c, 400, 556, 0.45, rgb("#FFFFFF"), alpha=0.9)  # tiny heart

    # -- floppy ears (drawn before the head so roots tuck under it)
    c.blob(232, 402, 64, 132, -16, BROWN)
    c.blob(568, 402, 64, 132, 16, BROWN)
    c.blob(238, 408, 38, 92, -16, BROWN_MID)
    c.blob(562, 408, 38, 92, 16, BROWN_MID)

    # -- head: big circle with a slightly darker rim, forehead tuft
    c.circle(400, 378, 196, rgb("#D99A4E"))
    c.circle(400, 378, 190, GOLD)
    c.polygon([(372, 200), (388, 168), (398, 200)], GOLD_LIGHT)
    c.polygon([(396, 196), (412, 162), (424, 198)], GOLD_LIGHT)
    c.polygon([(420, 200), (438, 172), (444, 202)], GOLD_LIGHT)

    # -- cream muzzle patch
    c.ellipse(400, 452, 120, 82, CREAM)

    # -- big glossy eyes (the "aww" centrepiece)
    for ex in (330, 470):
        c.ellipse(ex, 352, 37, 39, DARK)
        c.circle(ex - 13, 337, 13, rgb("#FFFFFF"))
        c.circle(ex + 13, 366, 5, rgb("#FFFFFF"), alpha=0.9)
    # eyelashes, outer corners
    c.thick_line(296, 318, 284, 306, 5, DARK)
    c.thick_line(504, 318, 516, 306, 5, DARK)
    # soft eyebrows
    c.quad_curve(306, 306, 330, 292, 354, 304, 7, rgb("#C98F4E"))
    c.quad_curve(446, 304, 470, 292, 494, 306, 7, rgb("#C98F4E"))

    # -- blush cheeks
    c.ellipse(286, 448, 30, 16, PINK_SOFT, alpha=0.55)
    c.ellipse(514, 448, 30, 16, PINK_SOFT, alpha=0.55)

    # -- nose: rounded triangle + shine
    c.polygon([(372, 418), (428, 418), (400, 452)], BROWN_DARK)
    c.circle(382, 420, 9, BROWN_DARK)
    c.circle(418, 420, 9, BROWN_DARK)
    c.ellipse(388, 424, 9, 5, rgb("#FFFFFF"), alpha=0.75)

    # -- mouth: philtrum + two curves, tongue peeking out
    c.thick_line(400, 452, 400, 468, 5, BROWN_DARK)
    c.quad_curve(400, 468, 378, 490, 358, 472, 5, BROWN_DARK)
    c.quad_curve(400, 468, 422, 490, 442, 472, 5, BROWN_DARK)
    c.ellipse(400, 496, 24, 15, rgb("#F28CA0"))
    c.thick_line(400, 486, 400, 506, 3, rgb("#D96A80"))

    # -- whisker dots on the muzzle
    for dx in (-88, -70, 70, 88):
        c.circle(400 + dx, 452, 2.5, BROWN_DARK, alpha=0.35)

    # -- front paws, tucked at the bottom, with toe lines
    # (golden, so they read as paws against the cream chest)
    for px in (335, 465):
        c.ellipse(px, 700, 44, 30, GOLD_LIGHT)
        c.thick_line(px - 12, 684, px - 12, 706, 3, GOLD_DARK, alpha=0.8)
        c.thick_line(px + 12, 684, px + 12, 706, 3, GOLD_DARK, alpha=0.8)

    # -- one last floating heart, top right of the head
    heart(c, 628, 196, 0.9, PINK, alpha=0.9)

    return c.downsample()


def main():
    pixels = draw()
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    write_png(OUT, pixels, SIZE)
    print("wrote", OUT, os.path.getsize(OUT), "bytes")


if __name__ == "__main__":
    main()
