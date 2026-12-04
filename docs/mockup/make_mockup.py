"""Turn render.c output (64 lines of 128 '0'/'1') into a PNG that looks like
the two-colour SSD1306: rows 0-15 yellow, rows 16-63 blue.
Standard library only.

Usage: render.exe 1 87 | python make_mockup.py out.png
"""
import struct
import sys
import zlib

SCALE = 6          # screen pixels -> image pixels
GAP = 1            # dark gap between pixels for a "real OLED" look
BORDER = 24        # bezel around the active area
YELLOW_ROWS = 16   # top band on two-colour modules

YELLOW = (255, 214, 10)
BLUE = (64, 186, 255)
OFF = (18, 22, 28)
BEZEL = (6, 7, 9)


def write_png(path, w, h, rows):
    raw = b"".join(b"\x00" + bytes(r) for r in rows)
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    with open(path, "wb") as f:
        f.write(b"\x89PNG\r\n\x1a\n")
        f.write(chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)))
        f.write(chunk(b"IDAT", zlib.compress(raw, 9)))
        f.write(chunk(b"IEND", b""))


def main():
    bits = [line.strip() for line in sys.stdin if line.strip()]
    assert len(bits) == 64 and all(len(b) == 128 for b in bits), "expected 128x64 bitmap"
    w = 128 * SCALE + 2 * BORDER
    h = 64 * SCALE + 2 * BORDER
    rows = []
    for py in range(h):
        row = bytearray()
        for px in range(w):
            x, y = px - BORDER, py - BORDER
            if not (0 <= x < 128 * SCALE and 0 <= y < 64 * SCALE):
                row += bytes(BEZEL)
                continue
            sx, sy = x // SCALE, y // SCALE
            if x % SCALE >= SCALE - GAP or y % SCALE >= SCALE - GAP:
                row += bytes(BEZEL)
            elif bits[sy][sx] == "1":
                row += bytes(YELLOW if sy < YELLOW_ROWS else BLUE)
            else:
                row += bytes(OFF)
        rows.append(row)
    write_png(sys.argv[1], w, h, rows)


if __name__ == "__main__":
    main()
