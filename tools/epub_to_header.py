"""Convert an EPUB into a TinyBook header file.

Reads the book title, author, chapters and text from an EPUB, converts the
text to characters the u8g2 *_tf fonts can draw (Latin-1), word-wraps it to
the screen and writes a C header with:

    BOOK_TITLE, BOOK_AUTHOR
    BOOK_LINE_WIDTH, BOOK_LINES_PER_PAGE
    TEXT_ARRAY_SIZE, TOTAL_PAGE_NUMS, TEXT_ARRAY[]      (one string per screen line)
    CHAPTER_COUNT, CHAPTER_TITLES[], CHAPTER_START_PAGES[]

Each chapter starts with a title page, then its text on the following pages.
Standard library only.

Usage:
    python tools/epub_to_header.py book.epub -o include/book.h
    python tools/epub_to_header.py book.epub --list          # show sections, write nothing

Options:
    --width 25 --lines 6     screen size in characters (5x8 font on 128x64 = 25 x 6)
    --all                    include front/back matter (introduction, notes, ...)
    --indent                 indent paragraphs instead of separating them with a blank line
"""
import argparse
import posixpath
import re
import sys
import textwrap
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from html.parser import HTMLParser
from urllib.parse import unquote

# ---------------------------------------------------------------------------
# Character conversion: u8g2 *_tf fonts contain only U+0020..U+00FF
# ---------------------------------------------------------------------------

REPLACEMENTS = {
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "‟": '"', "″": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-",
    "―": "-", "−": "-", "⸺": "--", "⸻": "---",
    "…": "...", "•": "*", "™": "TM",
    "Œ": "OE", "œ": "oe",
    " ": " ", " ": " ", " ": " ", " ": " ", " ": " ",
    " ": " ",
    # invisible characters: drop
    "­": "", "​": "", "‌": "", "‍": "", "⁠": "",
    "﻿": "",
}


def to_latin1(text, unknown):
    out = []
    for ch in unicodedata.normalize("NFC", text):
        if ch in REPLACEMENTS:
            out.append(REPLACEMENTS[ch])
        elif ord(ch) <= 0xFF:
            out.append(ch)
        else:
            # Try stripping accents (e.g. a with macron -> a), else '?'
            base = "".join(c for c in unicodedata.normalize("NFKD", ch)
                           if not unicodedata.combining(c))
            if base and all(ord(c) <= 0xFF for c in base):
                out.append(base)
            else:
                unknown[ch] = unknown.get(ch, 0) + 1
                out.append("?")
    return "".join(out)


# ---------------------------------------------------------------------------
# EPUB structure
# ---------------------------------------------------------------------------

def local(tag):
    return tag.rsplit("}", 1)[-1]


def resolve(base_dir, href):
    path, _, frag = unquote(href).partition("#")
    return posixpath.normpath(posixpath.join(base_dir, path)) if path else "", frag


class Epub:
    def __init__(self, path):
        self.zip = zipfile.ZipFile(path)
        container = ET.fromstring(self.zip.read("META-INF/container.xml"))
        opf_path = next(e.get("full-path") for e in container.iter()
                        if local(e.tag) == "rootfile")
        self.opf_dir = posixpath.dirname(opf_path)
        opf = ET.fromstring(self.zip.read(opf_path))

        self.title = self.author = ""
        manifest, spine_ids, ncx_id, nav_href = {}, [], None, None
        for e in opf.iter():
            tag = local(e.tag)
            if tag == "title" and not self.title:
                self.title = (e.text or "").strip()
            elif tag == "creator" and not self.author:
                self.author = (e.text or "").strip()
            elif tag == "item":
                manifest[e.get("id")] = e.get("href")
                if "nav" in (e.get("properties") or "").split():
                    nav_href = e.get("href")
            elif tag == "spine":
                ncx_id = e.get("toc")
            elif tag == "itemref" and e.get("linear", "yes") != "no":
                spine_ids.append(e.get("idref"))

        self.spine = [resolve(self.opf_dir, manifest[i])[0] for i in spine_ids if i in manifest]
        if nav_href:
            self.toc = self._read_nav(resolve(self.opf_dir, nav_href)[0])
        elif ncx_id in manifest:
            self.toc = self._read_ncx(resolve(self.opf_dir, manifest[ncx_id])[0])
        else:
            self.toc = []

    def read(self, path):
        return self.zip.read(path).decode("utf-8", errors="replace")

    def _read_nav(self, path):
        """EPUB 3 nav document -> [(file, fragment, title)] in reading order."""
        base = posixpath.dirname(path)
        entries = []

        class Nav(HTMLParser):
            in_toc = depth = 0
            href = None
            text = []

            def handle_starttag(self, tag, attrs):
                a = dict(attrs)
                if tag == "nav":
                    if self.in_toc:
                        self.depth += 1
                    elif "toc" in (a.get("epub:type") or "").split():
                        self.in_toc, self.depth = 1, 1
                elif self.in_toc and tag == "a" and a.get("href"):
                    self.href, self.text = a["href"], []

            def handle_endtag(self, tag):
                if tag == "nav" and self.in_toc:
                    self.depth -= 1
                    if self.depth == 0:
                        self.in_toc = 0
                elif tag == "a" and self.href is not None:
                    f, frag = resolve(base, self.href)
                    entries.append((f, frag, " ".join("".join(self.text).split())))
                    self.href = None

            def handle_data(self, data):
                if self.href is not None:
                    self.text.append(data)

        Nav(convert_charrefs=True).feed(self.read(path))
        return entries

    def _read_ncx(self, path):
        """EPUB 2 toc.ncx -> [(file, fragment, title)] in reading order."""
        base = posixpath.dirname(path)
        entries = []
        root = ET.fromstring(self.zip.read(path))
        for np in root.iter():
            if local(np.tag) != "navPoint":
                continue
            label = next((t.text for t in np.iter() if local(t.tag) == "text"), "") or ""
            content = next((c for c in np if local(c.tag) == "content"), None)
            if content is not None:
                f, frag = resolve(base, content.get("src", ""))
                entries.append((f, frag, " ".join(label.split())))
        return entries


# ---------------------------------------------------------------------------
# XHTML -> paragraphs
# ---------------------------------------------------------------------------

BLOCK_TAGS = {"p", "div", "section", "article", "blockquote", "li", "ul", "ol",
              "h1", "h2", "h3", "h4", "h5", "h6", "header", "footer", "hgroup",
              "table", "tr", "td", "th", "dt", "dd", "figure", "figcaption",
              "pre", "address", "aside", "hr"}
HEADING_TAGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
SKIP_TAGS = {"head", "script", "style", "svg", "math", "img"}
NOTE_TYPES = {"noteref", "footnote", "endnote", "rearnote", "pagebreak"}


class TextExtractor(HTMLParser):
    """Collects blocks of text. Each block is a list of lines (split at <br>).
    Elements whose id is in `anchors` start a new section (for TOC fragments).
    Also reports the body/section epub:type so front/back matter can be detected."""

    def __init__(self, anchors=()):
        super().__init__(convert_charrefs=True)
        self.anchors = set(anchors)
        self.sections = [("", [])]          # (anchor, blocks)
        self.block = [[]]                    # current block: list of line fragments
        self.block_is_heading = False
        self.skip_stack = []                 # tags whose content is skipped
        self.epub_types = set()

    def _flush(self):
        lines = [" ".join("".join(l).split()) for l in self.block]
        lines = [l for l in lines if l]
        if lines:
            self.sections[-1][1].append((self.block_is_heading, lines))
        self.block = [[]]
        self.block_is_heading = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        types = set((a.get("epub:type") or "").split())
        if tag in ("body", "section", "article"):
            self.epub_types |= types
        if self.skip_stack:
            if tag not in ("br", "hr", "img", "meta", "link"):
                self.skip_stack.append(tag)
            return
        if tag in SKIP_TAGS or types & NOTE_TYPES or a.get("hidden") is not None:
            if tag not in ("img",):
                self.skip_stack.append(tag)
            return
        if a.get("id") in self.anchors:
            self._flush()
            self.sections.append((a["id"], []))
        if tag == "br":
            self.block.append([])
        elif tag in BLOCK_TAGS:
            self._flush()
            if tag in HEADING_TAGS:
                self.block_is_heading = True

    def handle_endtag(self, tag):
        if self.skip_stack:
            if self.skip_stack[-1] == tag:
                self.skip_stack.pop()
            return
        if tag in BLOCK_TAGS:
            self._flush()

    def handle_data(self, data):
        if not self.skip_stack:
            self.block[-1].append(data)

    def close(self):
        super().close()
        self._flush()


# ---------------------------------------------------------------------------
# Book assembly
# ---------------------------------------------------------------------------

SKIP_NAMES = re.compile(r"cover|title-?page|half-?title|copyright|imprint|colophon|"
                        r"uncopyright|public-domain|donate|toc|nav|endnotes|loi|lot",
                        re.I)


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def build_chapters(epub, include_all, unknown):
    """Returns [(title, [block_lines, ...])] in reading order."""
    toc_by_file = {}
    for f, frag, title in epub.toc:
        toc_by_file.setdefault(f, []).append((frag, title))

    docs = []
    for path in epub.spine:
        try:
            html = epub.read(path)
        except KeyError:
            continue
        anchors = [frag for frag, _ in toc_by_file.get(path, []) if frag]
        ex = TextExtractor(anchors)
        ex.feed(html)
        ex.close()
        docs.append((path, ex))

    has_markers = any(ex.epub_types & {"bodymatter", "frontmatter", "backmatter"}
                      for _, ex in docs)

    chapters = []
    for path, ex in docs:
        if not include_all:
            if has_markers and "bodymatter" not in ex.epub_types:
                continue
            if not has_markers and SKIP_NAMES.search(posixpath.basename(path)):
                continue
        titles = dict(toc_by_file.get(path, []))
        for anchor, blocks in ex.sections:
            if not any(lines for _, lines in blocks):
                continue
            title = titles.get(anchor) if anchor else titles.get("")
            if title is None and not anchor and titles and not chapters:
                title = next(iter(titles.values()))
            if title is None:
                # No TOC entry: use the first heading, else continue the previous chapter
                heading = next((" ".join(l) for h, l in blocks if h), None)
                if heading is None and chapters:
                    chapters[-1][1].extend(lines for h, lines in blocks)
                    continue
                title = heading or f"Section {len(chapters) + 1}"
            # Drop headings that just repeat the chapter title (it gets its own page)
            body = [lines for is_h, lines in blocks
                    if not (is_h and norm(" ".join(lines)) in norm(title))]
            title = to_latin1(title, unknown)
            body = [[to_latin1(l, unknown) for l in lines] for lines in body]
            chapters.append((title, body))
    return chapters


def paginate(chapters, width, lines_per_page, indent):
    text, starts = [], []

    def pad_page():
        while len(text) % lines_per_page:
            text.append("")

    for title, body in chapters:
        pad_page()
        starts.append(len(text) // lines_per_page)

        # Title page: title centred, wrapped if needed, around the middle
        title_lines = textwrap.wrap(title, width) or [""]
        title_lines = title_lines[:lines_per_page]
        top = (lines_per_page - len(title_lines)) // 2
        page = [""] * lines_per_page
        for i, l in enumerate(title_lines):
            page[top + i] = l.center(width).rstrip()
        text.extend(page)

        for lines in body:
            first = True
            for line in lines:
                prefix = "  " if indent and first else ""
                wrapped = textwrap.wrap(prefix + line, width, drop_whitespace=True,
                                        break_long_words=True, break_on_hyphens=True)
                if indent and first and wrapped:
                    wrapped[0] = prefix + wrapped[0].lstrip()
                for w in wrapped:
                    text.append(w)
                first = False
            if not indent:
                # Blank line between paragraphs, but never at the top of a page
                if len(text) % lines_per_page:
                    text.append("")

        while text and text[-1] == "" and len(text) % lines_per_page:
            text.pop()

    pad_page()
    return text, starts


# ---------------------------------------------------------------------------
# Header output
# ---------------------------------------------------------------------------

def c_string(s):
    """C string literal; non-ASCII written as UTF-8 octal escapes (for drawUTF8)."""
    out = []
    for b in s.encode("utf-8"):
        c = chr(b)
        if c == "\\":
            out.append("\\\\")
        elif c == '"':
            out.append('\\"')
        elif 0x20 <= b < 0x7F:
            out.append(c)
        else:
            out.append("\\%03o" % b)
    return '"' + "".join(out) + '"'


def write_header(path, epub_path, title, author, width, lines_per_page, text, chapters, starts):
    guard = "TINYBOOK_BOOK_H"
    with open(path, "w", encoding="ascii", newline="\n") as f:
        f.write(f"// Generated by tools/epub_to_header.py from {posixpath.basename(epub_path)}\n")
        f.write("// Do not edit by hand; re-run the tool instead.\n")
        f.write(f"#ifndef {guard}\n#define {guard}\n\n")
        f.write(f"#define BOOK_TITLE  {c_string(title)}\n")
        f.write(f"#define BOOK_AUTHOR {c_string(author)}\n\n")
        f.write(f"#define BOOK_LINE_WIDTH     {width}\n")
        f.write(f"#define BOOK_LINES_PER_PAGE {lines_per_page}\n")
        f.write(f"#define TEXT_ARRAY_SIZE     {len(text)}\n")
        f.write(f"#define TOTAL_PAGE_NUMS     {len(text) // lines_per_page}\n")
        f.write(f"#define CHAPTER_COUNT       {len(chapters)}\n\n")
        f.write("const char * const CHAPTER_TITLES[CHAPTER_COUNT] = {\n")
        for t, _ in chapters:
            f.write(f"  {c_string(t)},\n")
        f.write("};\n\n")
        f.write("// First page (0-based) of each chapter; that page shows the chapter title\n")
        f.write("const unsigned int CHAPTER_START_PAGES[CHAPTER_COUNT] = {\n")
        for i in range(0, len(starts), 12):
            f.write("  " + ", ".join(str(s) for s in starts[i:i + 12]) + ",\n")
        f.write("};\n\n")
        f.write("const char * const TEXT_ARRAY[TEXT_ARRAY_SIZE] = {\n")
        for p in range(0, len(text), lines_per_page):
            f.write(f"  // page {p // lines_per_page}\n")
            for line in text[p:p + lines_per_page]:
                f.write(f"  {c_string(line)},\n")
        f.write("};\n\n")
        f.write(f"#endif // {guard}\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("epub")
    ap.add_argument("-o", "--output", default="include/book.h")
    ap.add_argument("--width", type=int, default=25)
    ap.add_argument("--lines", type=int, default=6)
    ap.add_argument("--all", action="store_true", help="include front/back matter")
    ap.add_argument("--indent", action="store_true", help="indent paragraphs instead of blank lines")
    ap.add_argument("--list", action="store_true", help="list chapters and exit")
    a = ap.parse_args()

    epub = Epub(a.epub)
    unknown = {}
    title = to_latin1(epub.title or "Untitled", unknown)
    author = to_latin1(epub.author or "", unknown)
    chapters = build_chapters(epub, a.all, unknown)
    if not chapters:
        sys.exit("No chapters found (try --all)")
    text, starts = paginate(chapters, a.width, a.lines, a.indent)

    print(f"{title} - {author}")
    for (t, body), s in zip(chapters, starts):
        words = sum(len(l.split()) for lines in body for l in lines)
        print(f"  page {s:5d}  {t}  ({words} words)")
    if unknown:
        print("Characters replaced with '?':",
              ", ".join(f"U+{ord(c):04X} x{n}" for c, n in sorted(unknown.items())))
    if a.list:
        return

    write_header(a.output, a.epub, title, author, a.width, a.lines, text, chapters, starts)
    text_bytes = sum(len(l.encode("utf-8")) + 1 for l in set(text))
    approx = text_bytes + 4 * len(text)
    print(f"Wrote {a.output}: {len(chapters)} chapters, {len(text) // a.lines} pages, "
          f"~{approx // 1024} KB of flash")
    if approx > 900 * 1024:
        print("Warning: large book. If the build doesn't fit, add "
              "'board_build.partitions = huge_app.csv' to platformio.ini.")


if __name__ == "__main__":
    main()
