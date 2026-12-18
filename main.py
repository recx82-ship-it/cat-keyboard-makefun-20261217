"""Draw the entry picture: a cat caught on the keyboard, denying it.

Pure standard library. Shapes are rasterised on a 2x supersampled
canvas (scanline ellipse/polygon fills, stamped thick lines) and box
downscaled to 1024x1024, which gives clean anti-aliased edges without
any imaging dependency. The screen shows gibberish blocks, never text.
"""

import math
import os
import struct
import zlib

SS = 2            # supersampling factor
W = H = 1024
OUT = (38, 34, 54)  # dark outline used for the main silhouettes


class Canvas:
    def __init__(self):
        self.w = W * SS
        self.h = H * SS
        self.px = bytearray(self.w * self.h * 3)

    def _blend_row(self, y, x0, x1, color, alpha):
        x0 = max(0, x0)
        x1 = min(self.w, x1)
        if x1 <= x0 or y < 0 or y >= self.h:
            return
        base = (y * self.w + x0) * 3
        n = x1 - x0
        if alpha >= 255:
            self.px[base:base + n * 3] = bytes(color) * n
        else:
            inv = 255 - alpha
            r, g, b = color
            px = self.px
            for i in range(base, base + n * 3, 3):
                px[i] = (r * alpha + px[i] * inv) // 255
                px[i + 1] = (g * alpha + px[i + 1] * inv) // 255
                px[i + 2] = (b * alpha + px[i + 2] * inv) // 255

    def gradient(self, top, bottom):
        for y in range(self.h):
            t = y / self.h
            color = tuple(int(top[i] + (bottom[i] - top[i]) * t) for i in range(3))
            self._blend_row(y, 0, self.w, color, 255)

    def rect(self, x, y, w, h, color, alpha=255):
        for yy in range(int(y * SS), int((y + h) * SS)):
            self._blend_row(yy, int(x * SS), int((x + w) * SS), color, alpha)

    def ellipse(self, cx, cy, rx, ry, color, alpha=255):
        cy2, ry2 = cy * SS, ry * SS
        for yy in range(int(cy2 - ry2), int(cy2 + ry2) + 1):
            t = (yy - cy2) / ry2
            if abs(t) > 1:
                continue
            dx = rx * SS * math.sqrt(1 - t * t)
            self._blend_row(yy, int(cx * SS - dx), int(cx * SS + dx), color, alpha)

    def circle(self, cx, cy, r, color, alpha=255):
        self.ellipse(cx, cy, r, r, color, alpha)

    def polygon(self, points, color, alpha=255):
        pts = [(x * SS, y * SS) for x, y in points]
        ys = [p[1] for p in pts]
        for yy in range(int(min(ys)), int(max(ys)) + 1):
            nodes = []
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                if (y1 <= yy < y2) or (y2 <= yy < y1):
                    nodes.append(x1 + (yy - y1) * (x2 - x1) / (y2 - y1))
            nodes.sort()
            for i in range(0, len(nodes) - 1, 2):
                self._blend_row(yy, int(nodes[i]), int(nodes[i + 1]), color, alpha)

    def line(self, x1, y1, x2, y2, width, color, alpha=255):
        dist = math.hypot(x2 - x1, y2 - y1)
        steps = max(1, int(dist * SS))
        for i in range(steps + 1):
            t = i / steps
            self.circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                        width / 2, color, alpha)

    def arc(self, cx, cy, rx, ry, start_deg, end_deg, width, color, alpha=255):
        steps = max(8, int(abs(end_deg - start_deg) * SS))
        for i in range(steps + 1):
            a = math.radians(start_deg + (end_deg - start_deg) * i / steps)
            self.circle(cx + rx * math.cos(a), cy + ry * math.sin(a),
                        width / 2, color, alpha)

    def rrect(self, x, y, w, h, r, color, alpha=255):
        self.rect(x + r, y, w - 2 * r, h, color, alpha)
        self.rect(x, y + r, w, h - 2 * r, color, alpha)
        for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                       (x + r, y + h - r), (x + w - r, y + h - r)):
            self.circle(cx, cy, r, color, alpha)

    def downscale_png(self):
        raw = bytearray()
        px, w = self.px, self.w
        for y in range(H):
            raw.append(0)
            r0 = (2 * y) * w * 3
            r1 = r0 + w * 3
            for x in range(W):
                i = r0 + x * 6
                j = r1 + x * 6
                raw.append((px[i] + px[i + 3] + px[j] + px[j + 3]) >> 2)
                raw.append((px[i + 1] + px[i + 4] + px[j + 1] + px[j + 4]) >> 2)
                raw.append((px[i + 2] + px[i + 5] + px[j + 2] + px[j + 5]) >> 2)

        def chunk(kind, data):
            body = kind + data
            return (struct.pack(">I", len(data)) + body +
                    struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))

        ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
                chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
                chunk(b"IEND", b""))


def draw(c):
    # Dark room, desk, and the glowing monitor full of gibberish.
    c.gradient((26, 30, 58), (52, 56, 96))
    c.rect(0, 716, 1024, 308, (110, 74, 50))
    c.rect(0, 716, 1024, 12, (84, 54, 36))
    c.rrect(78, 40, 868, 452, 34, OUT)
    c.rrect(78, 40, 868, 452, 34, (34, 38, 60))
    c.rrect(104, 66, 816, 400, 22, (16, 52, 62))
    c.circle(512, 54, 7, (120, 220, 160))
    # Gibberish: rows of glowing blocks and squiggles, no letters.
    palette = [(94, 234, 180), (110, 210, 250), (250, 220, 110),
               (160, 250, 200), (250, 150, 170)]
    widths = [86, 42, 128, 58, 96, 36, 150, 64, 44, 110, 72, 52,
              132, 48, 88, 40, 118, 66, 54, 142, 46, 98, 60, 80,
              38, 124, 70, 50, 104, 44, 136, 62, 84, 56, 116, 42]
    wi = 0
    for row in range(7):
        x = 140 + (row % 3) * 34
        y = 104 + row * 48
        while x < 820:
            w = widths[wi % len(widths)]
            wi += 1
            if x + w > 884:
                break
            c.rrect(x, y, w, 22, 6, palette[(row + wi) % len(palette)],
                    alpha=225)
            x += w + 26
    # One furious red squiggle under the last line, and a block cursor.
    pts = [(150 + i * 26, 442 + (12 if i % 2 else -6)) for i in range(18)]
    for i in range(len(pts) - 1):
        c.line(*pts[i], *pts[i + 1], 8, (250, 92, 92))
    c.rect(640, 424, 30, 34, (240, 255, 240))
    # Blank sticky notes on the monitor corners.
    c.polygon([(856, 420), (946, 404), (958, 492), (868, 508)], (250, 224, 110))
    c.polygon([(66, 96), (150, 82), (160, 164), (76, 178)], (250, 190, 220))
    # Monitor stand behind the cat.
    c.rect(472, 492, 80, 120, (34, 38, 60))
    c.ellipse(512, 626, 150, 26, (34, 38, 60))

    grey = (128, 142, 168)
    dark_grey = (96, 110, 138)
    cream = (250, 240, 224)

    # Tail curling out to the right, mid coffee-knock.
    c.arc(742, 760, 190, 120, -70, 96, 46, OUT)
    c.arc(742, 760, 190, 120, -70, 96, 36, grey)
    for a in (-30, 8, 46, 80):
        x = 742 + 190 * math.cos(math.radians(a))
        y = 760 + 120 * math.sin(math.radians(a))
        c.line(x - 14, y - 10, x + 14, y + 10, 13, dark_grey)

    # The keyboard, huge in the foreground.
    c.polygon([(58, 1024), (168, 692), (856, 692), (966, 1024)], OUT)
    c.polygon([(74, 1024), (180, 704), (844, 704), (950, 1024)], (58, 64, 92))
    key_rows = [(726, 40, 196, 828), (788, 48, 172, 852),
                (858, 56, 146, 878), (936, 64, 118, 906)]
    for row, (y, kh, x0, x1) in enumerate(key_rows):
        n = 9
        gap = 12
        kw = (x1 - x0 - gap * (n - 1)) / n
        for i in range(n):
            x = x0 + i * (kw + gap) + (row % 2) * 10
            color = (196, 204, 222)
            if row == 3 and 3 <= i <= 5:
                color = (250, 220, 110)
            c.rrect(x, y, kw, kh, 10, (40, 44, 68))
            c.rrect(x, y - 5, kw, kh, 10, color)
    # Space bar.
    c.rrect(330, 936, 364, 58, 12, (40, 44, 68))
    c.rrect(330, 930, 364, 58, 12, (214, 220, 234))

    # The cat, sitting squarely on the keys.
    c.ellipse(512, 742, 238, 208, OUT)
    c.ellipse(512, 736, 230, 200, grey)
    c.ellipse(512, 800, 142, 122, cream)
    c.polygon([(356, 372), (384, 210), (492, 320)], OUT)
    c.polygon([(368, 356), (394, 242), (474, 322)], grey)
    c.polygon([(396, 330), (408, 272), (452, 318)], (250, 168, 184))
    c.polygon([(668, 372), (640, 210), (532, 320)], OUT)
    c.polygon([(656, 356), (630, 242), (550, 322)], grey)
    c.polygon([(628, 330), (616, 272), (572, 318)], (250, 168, 184))
    c.circle(512, 448, 196, OUT)
    c.circle(512, 442, 188, grey)
    c.ellipse(512, 536, 118, 82, cream)
    for x in (432, 512, 592):
        c.line(x, 272, x, 318, 15, dark_grey)
    # Innocent denying face: huge eyes looking up and away, brows raised.
    c.arc(428, 356, 52, 30, 190, 335, 12, OUT)
    c.arc(596, 356, 52, 30, 205, 350, 12, OUT)
    c.ellipse(432, 430, 52, 62, OUT)
    c.ellipse(432, 430, 46, 56, (255, 255, 255))
    c.ellipse(592, 430, 52, 62, OUT)
    c.ellipse(592, 430, 46, 56, (255, 255, 255))
    c.circle(412, 402, 17, OUT)
    c.circle(572, 402, 17, OUT)
    c.circle(406, 394, 6, (255, 255, 255))
    c.circle(566, 394, 6, (255, 255, 255))
    c.polygon([(492, 512), (532, 512), (512, 538)], (232, 96, 120))
    c.ellipse(512, 576, 21, 16, OUT)
    c.ellipse(512, 576, 15, 11, (122, 52, 66))
    c.ellipse(392, 532, 36, 19, (250, 150, 160), alpha=150)
    c.ellipse(632, 532, 36, 19, (250, 150, 160), alpha=150)
    for x1, y1, x2, y2 in ((410, 516, 306, 496), (410, 540, 314, 552),
                           (614, 516, 718, 496), (614, 540, 710, 552)):
        c.line(x1, y1, x2, y2, 7, (255, 250, 238))
    # Left paw raised in a shrug: "who, me?"
    c.line(330, 700, 238, 596, 54, OUT)
    c.line(330, 700, 238, 596, 42, grey)
    c.ellipse(226, 574, 58, 66, OUT)
    c.ellipse(226, 574, 51, 59, grey)
    c.ellipse(226, 592, 26, 30, (250, 168, 184))
    for cx, cy in ((192, 540), (226, 526), (260, 540)):
        c.circle(cx, cy, 13, (250, 168, 184))
    # Right paw planted on the keys, keys glowing under it.
    c.line(676, 724, 724, 856, 58, OUT)
    c.line(676, 724, 724, 856, 46, grey)
    for cx, cy in ((664, 918), (728, 934), (792, 918)):
        c.ellipse(cx, cy, 52, 34, (250, 110, 110), alpha=120)
    c.ellipse(728, 900, 92, 58, OUT)
    c.ellipse(728, 894, 85, 52, grey)
    for x in (678, 728, 778):
        c.line(x, 856, x, 894, 9, dark_grey)
        c.circle(x, 918, 15, (250, 168, 184))
    c.ellipse(728, 884, 30, 20, (250, 168, 184))
    # Press lines around the planted paw.
    for x1, y1, x2, y2 in ((620, 962, 592, 986), (836, 962, 864, 986)):
        c.line(x1, y1, x2, y2, 10, (250, 220, 110))
    # Coffee mug tipped by the tail, spill spreading.
    c.ellipse(902, 884, 92, 30, (96, 56, 34))
    c.ellipse(872, 872, 56, 20, (122, 76, 44))
    c.polygon([(856, 760), (936, 788), (916, 856), (836, 828)], OUT)
    c.polygon([(864, 772), (926, 794), (910, 846), (848, 824)], (240, 244, 250))
    c.ellipse(896, 780, 40, 16, (96, 56, 34))
    c.arc(948, 812, 30, 30, -80, 110, 12, (240, 244, 250))
    for cx, cy, r in ((820, 900, 10), (958, 916, 8), (902, 936, 7)):
        c.circle(cx, cy, r, (96, 56, 34))
    # Mouse abandoned on the left, cord trailing.
    c.arc(120, 856, 90, 60, 180, 330, 7, (160, 168, 190))
    c.ellipse(118, 892, 52, 68, OUT)
    c.ellipse(118, 892, 46, 62, (170, 178, 198))
    c.line(118, 838, 118, 892, 7, (110, 118, 140))
    c.circle(118, 866, 9, (250, 110, 110))


def main():
    canvas = Canvas()
    draw(canvas)
    png = canvas.downscale_png()
    try:
        os.makedirs("/output", exist_ok=True)
        path = "/output/entry.png"
    except OSError:
        path = "entry.png"
    with open(path, "wb") as fh:
        fh.write(png)


if __name__ == "__main__":
    main()
