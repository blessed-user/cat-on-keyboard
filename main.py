"""Deny Everything: the cat on the keyboard.

A picture-bounty entry: writes one square 1024x1024 image to /output/entry.png.
The shipped picture (picture.jpg beside this file) is the final render: an
innocent orange cat caught sitting on a laptop keyboard, paw on the glowing
Enter key, a halo over its head, and an email to the boss on screen reading
"I DENY EVERYTHING!" followed by keyboard gibberish and a red SENT button.

If the picture file is missing, a small pure-stdlib painter draws the same
scene from scratch so the entrypoint still produces a valid image.
"""
import math
import os
import struct
import sys
import zlib

W = 1024
H = 1024
PICTURE_NAMES = ("picture.jpg", "picture.png")

# 5x7 block font for the procedural fallback
FONT = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["11111", "00100", "00100", "00100", "00100", "00100", "11111"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    ":": ["00000", "00100", "00100", "00000", "00100", "00100", "00000"],
    "!": ["00100", "00100", "00100", "00100", "00100", "00000", "00100"],
    ";": ["00000", "00100", "00100", "00000", "00100", "00100", "01000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}

PIX = None


def new_canvas():
    global PIX
    PIX = bytearray(W * H * 3)
    return PIX


def put(x, y, col, a=1.0):
    if x < 0 or y < 0 or x >= W or y >= H:
        return
    i = (y * W + x) * 3
    if a >= 1.0:
        PIX[i] = col[0]
        PIX[i + 1] = col[1]
        PIX[i + 2] = col[2]
    else:
        k = 1.0 - a
        PIX[i] = int(PIX[i] * k + col[0] * a)
        PIX[i + 1] = int(PIX[i + 1] * k + col[1] * a)
        PIX[i + 2] = int(PIX[i + 2] * k + col[2] * a)


def rect(x0, y0, x1, y1, col, a=1.0):
    for y in range(int(y0), int(y1)):
        for x in range(int(x0), int(x1)):
            put(x, y, col, a)


def ellipse(cx, cy, rx, ry, col, a=1.0):
    for y in range(int(cy - ry), int(cy + ry) + 1):
        for x in range(int(cx - rx), int(cx + rx) + 1):
            dx = (x - cx) / rx
            dy = (y - cy) / ry
            if dx * dx + dy * dy <= 1.0:
                put(x, y, col, a)


def text(s, x, y, scale, col):
    cx = x
    for ch in s.upper():
        g = FONT.get(ch, FONT[" "])
        for gy, row in enumerate(g):
            for gx, bit in enumerate(row):
                if bit == "1":
                    rect(cx + gx * scale, y + gy * scale,
                         cx + (gx + 1) * scale, y + (gy + 1) * scale, col)
        cx += 6 * scale
    return cx


def paint_fallback():
    new_canvas()
    # dim cozy room gradient
    for y in range(H):
        t = y / H
        r = int(34 + 28 * t)
        g = int(26 + 22 * t)
        b = int(46 + 34 * t)
        for x in range(W):
            put(x, y, (r, g, b))
    # laptop screen (dark UI) with an email being sent
    rect(120, 60, 904, 520, (28, 34, 58))
    rect(132, 72, 892, 508, (40, 52, 86))
    rect(160, 100, 420, 140, (60, 78, 120))
    text("TO: BOSS", 175, 108, 5, (235, 242, 255))
    rect(160, 170, 860, 250, (74, 132, 220))
    text("I DENY EVERYTHING!", 184, 186, 9, (255, 255, 255))
    text("ADFGHJKL; QWERTY!!", 164, 290, 7, (210, 222, 250))
    rect(660, 380, 860, 450, (214, 48, 48))
    text("SENT", 690, 392, 8, (255, 255, 255))
    # laptop keyboard deck
    rect(120, 700, 904, 1000, (58, 62, 78))
    for row in range(4):
        for col_i in range(12):
            kx = 150 + col_i * 62
            ky = 730 + row * 46
            rect(kx, ky, kx + 50, ky + 34, (30, 33, 46))
    # glowing ENTER key
    rect(650, 868, 880, 912, (90, 230, 160))
    text("ENTER", 676, 878, 4, (12, 40, 28))
    # the cat sitting on the keyboard: body, head, ears, eyes, halo
    orange = (240, 150, 70)
    dark = (150, 80, 30)
    ellipse(512, 760, 230, 170, orange)
    ellipse(512, 560, 190, 150, orange)
    ellipse(372, 420, 62, 90, orange)
    ellipse(652, 420, 62, 90, orange)
    ellipse(372, 440, 30, 52, (250, 190, 180))
    ellipse(652, 440, 30, 52, (250, 190, 180))
    ellipse(440, 560, 46, 56, (255, 255, 255))
    ellipse(584, 560, 46, 56, (255, 255, 255))
    ellipse(444, 566, 26, 34, (60, 160, 90))
    ellipse(588, 566, 26, 34, (60, 160, 90))
    ellipse(444, 566, 10, 16, (15, 20, 25))
    ellipse(588, 566, 10, 16, (15, 20, 25))
    ellipse(512, 640, 26, 18, (250, 170, 170))
    ellipse(440, 690, 26, 14, (255, 190, 170))
    ellipse(584, 690, 26, 14, (255, 190, 170))
    # a paw pressed down on the glowing Enter key
    ellipse(700, 860, 60, 44, orange)
    ellipse(716, 852, 20, 14, (250, 170, 170))
    # whiskers on both cheeks
    for k in (-1, 0, 1):
        rect(300, 650 + k * 22, 400, 654 + k * 22, (250, 240, 230), 0.85)
        rect(624, 650 + k * 22, 724, 654 + k * 22, (250, 240, 230), 0.85)
    # halo
    for i in range(360):
        ang = math.radians(i)
        hx = 512 + int(120 * math.cos(ang))
        hy = 350 + int(30 * math.sin(ang))
        ellipse(hx, hy, 14, 11, (255, 236, 140), 0.35)
        ellipse(hx, hy, 9, 7, (255, 244, 170))
    return PIX


def write_png(path, pixels):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw += pixels[y * W * 3:(y + 1) * W * 3]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff))

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    comp = zlib.compress(bytes(raw), 9)
    with open(path, "wb") as f:
        f.write(sig)
        f.write(chunk(b"IHDR", ihdr))
        f.write(chunk(b"IDAT", comp))
        f.write(chunk(b"IEND", b""))


def output_dir():
    if os.name == "nt":
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    return "/output"


def ship_picture(out_dir):
    here = os.path.dirname(os.path.abspath(__file__))
    for name in PICTURE_NAMES:
        src = os.path.join(here, name)
        if os.path.isfile(src):
            with open(src, "rb") as f:
                data = f.read()
            path = os.path.join(out_dir, "entry.png")
            with open(path, "wb") as f:
                f.write(data)
            try:
                os.chmod(path, 0o644)
            except OSError:
                pass
            return path, len(data)
    return None


def main():
    out = output_dir()
    os.makedirs(out, exist_ok=True)
    shipped = ship_picture(out)
    if shipped is not None:
        path, size = shipped
        sys.stdout.write("wrote %s (%d bytes, shipped picture)\n" % (path, size))
        return
    pixels = paint_fallback()
    path = os.path.join(out, "entry.png")
    write_png(path, pixels)
    try:
        os.chmod(path, 0o644)
    except OSError:
        pass
    sys.stdout.write("wrote %s (%d bytes, painted fallback)\n" % (path, os.path.getsize(path)))


if __name__ == "__main__":
    main()
