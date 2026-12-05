"""Build a to-scale size comparison of the TinyBook board next to a US quarter.

Takes a top-view KiCad render (transparent background), finds the board edge in
it to work out pixels per mm, and writes an SVG with the render and a
quarter-sized disc (24.26 mm) drawn at the same scale, plus dimension lines.
Standard library only.

Usage:
    kicad-cli pcb render --side top --quality basic --background transparent \
        --width 1600 --height 1200 -o top.png hardware/carrier_v1/carrier.kicad_pcb
    python docs/mockup/make_size_comparison.py top.png --width-mm 40.0 --height-mm 29.7 -o size.svg

Convert the SVG to PNG with any browser, e.g. headless Edge/Chrome:
    msedge --headless --screenshot=docs/images/size_comparison.png --window-size=1800,1000 size.svg
"""
import argparse
import base64
import struct
import zlib

QUARTER_MM = 24.26


def read_png(path):
    data = open(path, "rb").read()
    i, idat = 8, b""
    while i < len(data):
        n, = struct.unpack(">I", data[i:i + 4])
        tag, body = data[i + 4:i + 8], data[i + 8:i + 8 + n]
        i += 12 + n
        if tag == b"IHDR":
            w, h, depth, ctype = struct.unpack(">IIBB", body[:10])
        elif tag == b"IDAT":
            idat += body
    if depth != 8 or ctype not in (2, 6):
        raise SystemExit("expected an 8-bit RGB/RGBA PNG")
    bpp = 4 if ctype == 6 else 3
    raw, stride, rows, prev, o = zlib.decompress(idat), w * bpp, [], bytearray(w * bpp), 0
    for _ in range(h):
        f = raw[o]
        line = bytearray(raw[o + 1:o + 1 + stride])
        o += 1 + stride
        for x in range(stride):
            a = line[x - bpp] if x >= bpp else 0
            b = prev[x]
            c = prev[x - bpp] if x >= bpp else 0
            if f == 1:
                line[x] = (line[x] + a) & 255
            elif f == 2:
                line[x] = (line[x] + b) & 255
            elif f == 3:
                line[x] = (line[x] + ((a + b) >> 1)) & 255
            elif f == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[x] = (line[x] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(line)
        prev = line
    return w, h, bpp, rows


def board_bbox(w, bpp, rows):
    """Bounding box of solder-mask pixels = the board outline.
    Works for dark masks (black, green, blue, purple): opaque, dark pixels.
    Parts that overhang the edge (e.g. a USB-C plug) are light, so they're ignored."""
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    for y, r in enumerate(rows):
        for x in range(w):
            p = r[x * bpp:x * bpp + bpp]
            alpha = p[3] if bpp == 4 else 255
            if alpha > 200 and max(p[0], p[1], p[2]) < 90:
                x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
    if x1 < 0:
        raise SystemExit("couldn't find the board (dark solder mask) in the render")
    return x0, y0, x1 + 1, y1 + 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("render")
    ap.add_argument("--width-mm", type=float, required=True)
    ap.add_argument("--height-mm", type=float, required=True)
    ap.add_argument("-o", "--output", default="size_comparison.svg")
    ap.add_argument("--px-width", type=int, default=1800, help="SVG width in px")
    a = ap.parse_args()

    w, h, bpp, rows = read_png(a.render)
    bx0, by0, bx1, by1 = board_bbox(w, bpp, rows)
    sx, sy = (bx1 - bx0) / a.width_mm, (by1 - by0) / a.height_mm
    scale = (sx + sy) / 2                      # render px per mm
    print(f"board {bx1 - bx0}x{by1 - by0} px, {sx:.2f} / {sy:.2f} px/mm")

    # Layout in mm
    bw, bh = a.width_mm, a.height_mm
    margin, gap = 10.0, 14.0
    board_x, board_y = margin + 4, 6.0
    qr = QUARTER_MM / 2
    qcx, qcy = board_x + bw + gap + qr, board_y + bh / 2
    W = qcx + qr + margin
    H = board_y + bh + 15
    img_x, img_y = board_x - bx0 / scale, board_y - by0 / scale
    img_w, img_h = w / scale, h / scale
    png_b64 = base64.b64encode(open(a.render, "rb").read()).decode()
    px_h = round(a.px_width * H / W)

    font = "font-family='Segoe UI, Helvetica, Arial, sans-serif'"
    dim = "#5b6470"
    dy = board_y + bh + 5.5                     # width dimension line
    dx = board_x - 5                            # height dimension line
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="{a.px_width}" height="{px_h}" viewBox="0 0 {W:.2f} {H:.2f}">
  <defs>
    <radialGradient id="coin" cx="40%" cy="35%" r="70%">
      <stop offset="0" stop-color="#f4f6f8"/>
      <stop offset="0.55" stop-color="#c9ced4"/>
      <stop offset="1" stop-color="#9aa1a9"/>
    </radialGradient>
    <marker id="arrow" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="3" markerHeight="3"
            orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{dim}"/></marker>
  </defs>
  <rect width="100%" height="100%" fill="#f6f7f9"/>

  <image x="{img_x:.3f}" y="{img_y:.3f}" width="{img_w:.3f}" height="{img_h:.3f}"
         xlink:href="data:image/png;base64,{png_b64}"/>

  <!-- width -->
  <g stroke="{dim}" stroke-width="0.25">
    <line x1="{board_x}" y1="{board_y + bh + 1.5}" x2="{board_x}" y2="{dy + 1.5}"/>
    <line x1="{board_x + bw}" y1="{board_y + bh + 1.5}" x2="{board_x + bw}" y2="{dy + 1.5}"/>
    <line x1="{board_x + 0.4}" y1="{dy}" x2="{board_x + bw - 0.4}" y2="{dy}"
          marker-start="url(#arrow)" marker-end="url(#arrow)"/>
  </g>
  <text x="{board_x + bw / 2}" y="{dy + 4.6}" text-anchor="middle" font-size="3.4" fill="#1f2328" {font}>{bw:.1f} mm</text>

  <!-- height -->
  <g stroke="{dim}" stroke-width="0.25">
    <line x1="{board_x - 1.5}" y1="{board_y}" x2="{dx - 1.5}" y2="{board_y}"/>
    <line x1="{board_x - 1.5}" y1="{board_y + bh}" x2="{dx - 1.5}" y2="{board_y + bh}"/>
    <line x1="{dx}" y1="{board_y + 0.4}" x2="{dx}" y2="{board_y + bh - 0.4}"
          marker-start="url(#arrow)" marker-end="url(#arrow)"/>
  </g>
  <text x="{dx - 2}" y="{board_y + bh / 2}" text-anchor="middle" font-size="3.4" fill="#1f2328" {font}
        transform="rotate(-90 {dx - 2} {board_y + bh / 2})">{bh:.1f} mm</text>

  <!-- quarter -->
  <circle cx="{qcx:.3f}" cy="{qcy:.3f}" r="{qr:.3f}" fill="url(#coin)" stroke="#7d848d" stroke-width="0.35"/>
  <circle cx="{qcx:.3f}" cy="{qcy:.3f}" r="{qr - 0.45:.3f}" fill="none" stroke="#8d949c" stroke-width="0.5"
          stroke-dasharray="0.22 0.22"/>
  <circle cx="{qcx:.3f}" cy="{qcy:.3f}" r="{qr - 1.6:.3f}" fill="none" stroke="#aab0b7" stroke-width="0.25"/>
  <text x="{qcx:.3f}" y="{qcy + 1.6:.3f}" text-anchor="middle" font-size="5" fill="#6b727b" {font}>25¢</text>
  <text x="{qcx:.3f}" y="{dy + 4.6}" text-anchor="middle" font-size="3.4" fill="#1f2328" {font}>US quarter · {QUARTER_MM} mm</text>

  <text x="{W - 2.5:.2f}" y="4.2" text-anchor="end" font-size="2.4" fill="{dim}" {font}>Shown to scale</text>
</svg>
"""
    open(a.output, "w", encoding="utf8").write(svg)
    print(f"wrote {a.output} ({a.px_width}x{px_h} px)")


if __name__ == "__main__":
    main()
