# Screen mockups

`render.c` draws a page with the real U8g2 library, using the same font and
coordinates as `include/display_u8g2.h`. `make_mockup.py` turns that into a
PNG coloured like the two-colour SSD1306: the top 16 rows are yellow and the rest is blue.

If you change the layout in `display_u8g2.h`, update `render.c` to match.

Regenerate (from the project root, after one `pio run` so U8g2 is downloaded):

```sh
U=.pio/libdeps/seeed_xiao_esp32c3/U8g2/src/clib
gcc -O1 -w -I$U docs/mockup/render.c $U/*.c -o render.exe
./render.exe 0 87 | python docs/mockup/make_mockup.py docs/screen_page1.png
./render.exe 1 87 | python docs/mockup/make_mockup.py docs/screen_page2.png
```

Arguments: `<page index, 0-based> <battery percent>`.
