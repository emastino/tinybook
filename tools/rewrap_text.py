"""Rewrap a TinyBook text header (e.g. include/test.h) for a new line width.

- Paragraphs (separated by "" entries) are re-flowed to --width characters.
- Indented lines (chapter headings) get a page of their own, centred.
- Characters the u8g2 *_tf fonts can't draw are replaced with ASCII.
- Output keeps the TEXT_ARRAY_SIZE / TOTAL_PAGE_NUMS / TEXT_ARRAY format.

Usage: python tools/rewrap_text.py include/test.h [--width 25] [--lines 6] [-o out.h]
"""
import argparse
import re
import textwrap

# Glyphs missing from u8g2 *_tf fonts (Latin-1 only)
REPLACEMENTS = {
    "\u2014": "-",   # em dash
    "\u2013": "-",   # en dash
    "\u2019": "'",   # right single quote
    "\u2018": "'",   # left single quote
    "\u201c": '"',   # left double quote
    "\u201d": '"',   # right double quote
    "\u2026": "...", # ellipsis
}

STRING_RE = re.compile(r'"((?:[^"\\]|\\.)*)"')


def read_lines(path):
    text = open(path, encoding="utf8").read()
    body = text[text.index("{") + 1 : text.rindex("}")]
    lines = []
    for m in STRING_RE.finditer(body):
        s = m.group(1).replace('\\"', '"').replace("\\\\", "\\")
        for bad, good in REPLACEMENTS.items():
            s = s.replace(bad, good)
        lines.append(s)
    return lines


def rewrap(lines, width, lines_per_page):
    out = []

    def pad_page():
        while len(out) % lines_per_page:
            out.append("")

    para = []

    def flush():
        if para:
            out.extend(textwrap.wrap(" ".join(para), width,
                                     break_long_words=True, break_on_hyphens=True))
            out.append("")
            para.clear()

    for line in lines:
        if line.startswith(" ") and line.strip():      # chapter heading
            flush()
            pad_page()
            heading = line.strip()[:width].center(width).rstrip()
            mid = lines_per_page // 2 - 1
            page = [""] * lines_per_page
            page[mid] = heading
            out.extend(page)
        elif line.strip() == "":
            flush()
        else:
            para.append(line.strip())
    flush()

    while out and out[-1] == "":                        # drop trailing blanks
        out.pop()
    pad_page()
    return out


def write_header(path, lines, lines_per_page):
    def esc(s):
        return s.replace("\\", "\\\\").replace('"', '\\"')
    with open(path, "w", encoding="utf8", newline="\n") as f:
        f.write(f"#define TEXT_ARRAY_SIZE {len(lines)}\n")
        f.write(f"#define TOTAL_PAGE_NUMS  {len(lines) // lines_per_page}\n")
        f.write("const char * const TEXT_ARRAY[] = {\n")
        for s in lines:
            f.write(f'"{esc(s)}", \n')
        f.write("};\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("header")
    ap.add_argument("--width", type=int, default=25)
    ap.add_argument("--lines", type=int, default=6)
    ap.add_argument("-o", "--output")
    a = ap.parse_args()
    lines = rewrap(read_lines(a.header), a.width, a.lines)
    write_header(a.output or a.header, lines, a.lines)
    print(f"{len(lines)} lines, {len(lines) // a.lines} pages, "
          f"longest {max(map(len, lines))} chars")


if __name__ == "__main__":
    main()
