# Tools

Scripts that run on your computer (not on the TinyBook) to prepare books for the firmware.
Both need only Python 3, no `pip install`. Run them from the project root.

| Script | What it does |
|---|---|
| [`epub_to_header.py`](epub_to_header.py) | Converts an EPUB into `include/book.h`. **This is the one you normally want.** |
| [`rewrap_text.py`](rewrap_text.py) | Re-wraps an existing book header to a new line width. |

## epub_to_header.py

Turns an EPUB into the header file the firmware reads its book from.

### Quick start

1. Put the EPUB in the `epubs/` folder.
2. Preview what the tool finds:
   ```sh
   python tools/epub_to_header.py epubs/mybook.epub --list
   ```
3. Generate the header:
   ```sh
   python tools/epub_to_header.py epubs/mybook.epub
   ```
4. Build and upload the firmware as usual (`pio run -t upload`).

The output defaults to `include/book.h`, which is the file the firmware includes. Writing it
anywhere else won't change the book on the device unless you also change
`#include "book.h"` in `include/display_u8g2.h`.

### Options

| Option | Default | Meaning |
|---|---|---|
| `-o`, `--output` | `include/book.h` | Header file to write |
| `--list` | | Print the title, author and chapters with their start pages; write nothing |
| `--all` | off | Include front and back matter (introduction, preface, notes, ...) |
| `--indent` | off | Start paragraphs with an indent instead of a blank line between them (fits more text per page) |
| `--width` | `25` | Characters per line |
| `--lines` | `6` | Lines per page |

`--width` and `--lines` match the screen layout in `include/display_u8g2.h` (the 5x8 font on a
128x64 display). Only change them if you change the layout; the firmware won't compile if
they don't match.

### What it does

1. **Reads the EPUB structure:** book title and author from the metadata, reading order from
   the spine, and chapter names from the table of contents (EPUB 3 `nav` or EPUB 2 `toc.ncx`).
2. **Picks the main text:** if the EPUB marks sections as front/body/back matter, only the
   body is kept. Otherwise it skips files that look like covers, title pages, copyright pages,
   tables of contents and endnotes. `--all` keeps everything.
3. **Cleans the text:** footnote markers are dropped, and headings that repeat the chapter
   title are removed (the title gets its own page instead).
4. **Converts characters:** the screen font only has Latin-1 characters (`U+0020`-`U+00FF`).
   Curly quotes become `'` and `"`, dashes become `-`, `…` becomes `...`, invisible characters
   are removed, and accented letters outside Latin-1 lose their accent. Accented letters that
   are in Latin-1 (é, ü, ñ, ...) are kept. Anything else becomes `?` and is reported.
5. **Paginates:** wraps the text to 25 characters x 6 lines. Each chapter starts with a page
   showing its title, centred.

### Output

Example run:

```
Frankenstein - Mary Shelley
  page     0  Letter I  (1197 words)
  page    53  Letter II  (1310 words)
  ...
Wrote include/book.h: 29 chapters, 3215 pages, ~484 KB of flash
```

The header contains:

| Name | Contents |
|---|---|
| `BOOK_TITLE`, `BOOK_AUTHOR` | Strings from the EPUB metadata |
| `BOOK_LINE_WIDTH`, `BOOK_LINES_PER_PAGE` | The `--width` / `--lines` used |
| `TEXT_ARRAY[]`, `TEXT_ARRAY_SIZE` | One string per screen line; page `n` is lines `n*6` to `n*6+5` |
| `TOTAL_PAGE_NUMS` | Number of pages |
| `CHAPTER_TITLES[]`, `CHAPTER_START_PAGES[]`, `CHAPTER_COUNT` | Chapter table (start pages are 0-based and point at the chapter's title page) |

Don't edit `book.h` by hand; re-run the tool instead.

### Troubleshooting

| Message | What to do |
|---|---|
| `No chapters found (try --all)` | The EPUB has no sections marked as body text. Run with `--all`. |
| `Characters replaced with '?': U+XXXX ...` | The book uses characters the font can't draw. Add them to `REPLACEMENTS` at the top of the script if you want a better substitute. |
| `Warning: large book...` | The book may not fit in the default 1.25 MB app partition. Add `board_build.partitions = huge_app.csv` to `platformio.ini` (3 MB). |
| Compile error `book.h was generated for a different number of lines` / `lines are too wide` | Re-run the tool with `--width` and `--lines` matching `include/display_u8g2.h`. |
| Chapter names look wrong or a section is missing | Check `--list`. The tool relies on the EPUB's table of contents; poorly made EPUBs may need `--all`. |

Tested with [Standard Ebooks](https://standardebooks.org/) EPUBs; files from other sources
should work but may have rough edges.

## rewrap_text.py

Re-wraps a book header in the older format (just `TEXT_ARRAY`, `TEXT_ARRAY_SIZE` and
`TOTAL_PAGE_NUMS`, with no chapter table) to a new line width, e.g. after changing the font.
Paragraphs are re-flowed, indented lines are treated as chapter headings and given their own
page, and characters the font can't draw are replaced.

```sh
python tools/rewrap_text.py include/old_book.h --width 25 --lines 6 -o include/old_book.h
```

| Option | Default | Meaning |
|---|---|---|
| `-o`, `--output` | overwrite the input | Header file to write |
| `--width` | `25` | Characters per line |
| `--lines` | `6` | Lines per page |

For new books, use `epub_to_header.py` instead: it works from the original EPUB, so it keeps
chapter titles and builds the chapter table. To re-wrap a book you made with
`epub_to_header.py`, just run that again with the new `--width` / `--lines`.

## Other scripts

The scripts that generate the screen mockups and the size comparison image live in
[`docs/mockup`](../docs/mockup) (see its [README](../docs/mockup/README.md)).
