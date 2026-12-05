# TinyBook

A pocket-sized e-reader built around a Seeed Studio XIAO ESP32-C3 and a 0.96" 128×64 OLED.
Books are converted from EPUB on your computer into a header file and flashed with the firmware.

<p align="center">
  <img src="docs/images/pcb_3d.png" alt="TinyBook carrier board, 3D render" width="640">
</p>

## Screen

The display is a two-colour SSD1306: the top 16 rows are yellow, the rest blue. The banner
shows the battery level and page number; the text area fits 6 lines of 25 characters
using the `u8g2_font_5x8_tf` font.

| Chapter title page | Text page |
|:---:|:---:|
| <img src="docs/screen_page1.png" alt="Chapter title page" width="400"> | <img src="docs/screen_page2.png" alt="Text page" width="400"> |

These are pixel-exact renders made with the real U8g2 library (see [docs/mockup](docs/mockup)).

## Features

- Reads a whole novel from flash (Frankenstein: 29 chapters, 3,215 pages, ~480 KB)
- Page up / page down buttons, plus a Menu/Back button (menu not implemented yet)
- Battery percentage from a LiPo voltage divider
- Chapter table (titles and start pages) generated alongside the text, ready for a chapter menu
- EPUB to header converter that runs on your computer, no extra Python packages needed

## Hardware

| Top | Bottom |
|:---:|:---:|
| <img src="docs/images/pcb_top.png" alt="PCB top" width="400"> | <img src="docs/images/pcb_bottom.png" alt="PCB bottom" width="400"> |

<p align="center">
  <img src="docs/images/size_comparison.png" alt="TinyBook board (40.0 x 29.7 mm) next to a US quarter (24.26 mm), to scale" width="640">
</p>

The board is 40.0 × 29.7 mm, a little bigger than a US quarter.

The carrier board (KiCad 9, [hardware/carrier_v1](hardware/carrier_v1)) holds:

- **U1** Seeed Studio XIAO ESP32-C3, surface-mounted on the back
- **J6** 4-pin header for a 0.96" SSD1306 I2C OLED module (GND, VCC, SCL, SDA)
- **SW1, SW2, SW4** tactile buttons: Scroll Up, Scroll Down, Menu/Back. Each has a 10k pull-up,
  10k series resistor and 0.1 µF to ground
- **J1** JST-PH 2-pin LiPo connector
- **J7** 2-pin header for wire leads from the XIAO's battery pads (BAT+ / BAT− on its underside).
  The XIAO charges the LiPo through those pads, so they need to reach the battery somehow.
  Running short wires to J7 kept the board as low-profile as possible (and, honestly, it was
  the lazy option)
- **R1, R2** 1M / 1M divider that halves the battery voltage for the ADC, filtered by **C4**
- **TP1–TP3** test points for GND, 3V3 and battery

### Pin map

| Signal | XIAO pin | GPIO | Firmware (`include/pinout.h`) |
|---|---|---|---|
| Scroll Up button | D0 | 2 | `SCROLL_UP_BUTTON` |
| Scroll Down button | D1 | 3 | `SCROLL_DOWN_BUTTON` |
| Battery level (÷2) | D2 / A2 | 4 | `BATTERY_LEVEL_AI` |
| Menu/Back button | D3 | 5 | `MENU_BACK_BUTTON` |
| OLED SDA | D4 | 6 | default `Wire` SDA |
| OLED SCL | D5 | 7 | default `Wire` SCL |
| Debug button (breadboard only) | D6 | 21 | `BUTTON` |

Buttons are active-low. GPIO2–5 can also wake the ESP32-C3 from deep sleep.

## Firmware

Built with [PlatformIO](https://platformio.org/) (Arduino framework, U8g2).

```sh
pio run                 # build
pio run -t upload       # flash (hold BOOT while plugging in if the port isn't found)
pio device monitor      # serial log at 115200 baud
```

### Breadboard vs. carrier board

`platformio.ini` sets `-DDEBUG_BREADBOARD`, which turns on a single page-turn button on D6
(GPIO21) for breadboard testing. Remove that flag when building for the carrier board.

### Controls

| Button | Action |
|---|---|
| Scroll Down | Next page |
| Scroll Up | Previous page |
| Menu/Back | Not implemented yet (prints to serial) |

After 20 s without a button press the display turns off and the ESP32-C3 goes to deep sleep;
any button wakes it on the same page. (The breadboard build uses light sleep instead, since
GPIO21 can't wake deep sleep.) Settings like the timeout are in `include/config.h`.

While asleep the USB serial port disappears, so press a button to wake the board before
uploading, or hold BOOT while plugging it in.

## Loading a book

`tools/epub_to_header.py` converts an EPUB into `include/book.h`:

```sh
python tools/epub_to_header.py epubs/book.epub -o include/book.h
python tools/epub_to_header.py epubs/book.epub --list    # preview chapters only
```

It reads the title, author and table of contents, keeps the main text (use `--all` to include
introductions, notes, etc.), replaces characters the font can't draw (curly quotes, dashes),
wraps the text to 25 × 6 and gives each chapter its own title page. `--indent` indents
paragraphs instead of separating them with blank lines.

The firmware checks at compile time that `book.h` was generated for the screen's line width
and line count. Books much larger than Frankenstein may need a bigger app partition: add
`board_build.partitions = huge_app.csv` to `platformio.ini`.

See [tools/README.md](tools/README.md) for all options, the output format and troubleshooting.

The included book is *Frankenstein* by Mary Shelley, from [Standard Ebooks](https://standardebooks.org/ebooks/mary-shelley/frankenstein) (public domain).

## Repository layout

```
src/main.cpp            buttons, battery, page navigation, sleep
include/config.h        firmware settings (timings, sleep timeout)
include/display_u8g2.h  screen layout and drawing
include/pinout.h        pin assignments
include/book.h          generated book text and chapter table
tools/                  epub_to_header.py (EPUB converter), rewrap_text.py
epubs/                  source EPUB files
docs/                   screen mockups and PCB renders
hardware/carrier_v1/    KiCad project (schematic and PCB)
hardware/lib/           custom XIAO footprints
hardware/3d models/     STEP models used by the PCB
```

## Regenerating the images

Screen mockups (needs a native `gcc`; see [docs/mockup/README.md](docs/mockup/README.md)):

```sh
U=.pio/libdeps/seeed_xiao_esp32c3/U8g2/src/clib
gcc -O1 -w -I$U docs/mockup/render.c $U/*.c -o render.exe
./render.exe 0 87 | python docs/mockup/make_mockup.py docs/screen_page1.png
./render.exe 1 87 | python docs/mockup/make_mockup.py docs/screen_page2.png
```

PCB renders (KiCad 9):

```sh
P=hardware/carrier_v1/carrier.kicad_pcb
kicad-cli pcb render --side top    --quality basic --background opaque -o docs/images/pcb_top.png    $P
kicad-cli pcb render --side bottom --quality basic --background opaque -o docs/images/pcb_bottom.png $P
kicad-cli pcb render --rotate " -45,0,30" --perspective --quality high --background opaque -o docs/images/pcb_3d.png $P
```

Size comparison (top render with a transparent background, then SVG to PNG with a browser):

```sh
kicad-cli pcb render --side top --quality basic --background transparent --width 1600 --height 1200 -o top.png $P
python docs/mockup/make_size_comparison.py top.png --width-mm 40.0 --height-mm 29.7 -o size.svg
msedge --headless=new --screenshot=docs/images/size_comparison.png --window-size=1800,892 size.svg
```

## Roadmap

- Menu: cover → chapter list → chapter text
- Restore the saved bookmark on boot (currently always starts at page 1)
- Page number within the current chapter

## Credits

- Frankenstein graphic on the back of the PCB by **Rheo Gauthier**, from
  [PublicDomainPictures.net](https://www.publicdomainpictures.net/en/view-image.php?image=240871&picture=frankenstein)
  (CC0 Public Domain). Thank you!
- *Frankenstein* text from [Standard Ebooks](https://standardebooks.org/ebooks/mary-shelley/frankenstein).

## License

[MIT](LICENSE), covering the firmware, tools and hardware design files. The included book text
(*Frankenstein*) and the Frankenstein graphic on the PCB are public domain, and the third-party 3D models and XIAO symbol library keep
their original licenses.
