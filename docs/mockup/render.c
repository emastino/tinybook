/*
 * Renders TinyBook screens on the PC using the real U8g2 library, with the
 * same font and coordinates as include/display_u8g2.h.
 * Output: 64 lines of 128 '0'/'1' characters per page (see make_mockup.py).
 *
 * Usage: render <page_num (0-based)> <battery_percent>
 */
#include <stdio.h>
#include <stdlib.h>
#include "u8g2.h"
#include "../../include/book.h"

/* keep in sync with display_u8g2.h */
#define BANNER_HEIGHT_PX   16
#define DIVIDER_HEIGHT_PX   2
#define BANNER_MARGIN_PX    5
#define BANNER_BASELINE_Y  11
#define TEXT_TOP_Y        16
#define LINE_HEIGHT_PX      8
#define FONT_ASCENT_PX      6
#define LINES_PER_PAGE      6

int main(int argc, char **argv) {
  unsigned page = argc > 1 ? (unsigned)atoi(argv[1]) : 0;
  unsigned batt = argc > 2 ? (unsigned)atoi(argv[2]) : 87;
  u8g2_t u8g2;
  char buf[16];

  u8g2_Setup_ssd1306_128x64_noname_f(&u8g2, U8G2_R0, u8x8_byte_empty, u8x8_dummy_cb);
  u8g2_ClearBuffer(&u8g2);
  u8g2_SetFont(&u8g2, u8g2_font_5x8_tf);

  /* display_banner() */
  snprintf(buf, sizeof(buf), "%u%%", batt);
  u8g2_DrawUTF8(&u8g2, BANNER_MARGIN_PX, BANNER_BASELINE_Y, buf);
  snprintf(buf, sizeof(buf), "%u/%u", page + 1, TOTAL_PAGE_NUMS);
  u8g2_DrawUTF8(&u8g2, 128 - BANNER_MARGIN_PX - u8g2_GetUTF8Width(&u8g2, buf), BANNER_BASELINE_Y, buf);
  u8g2_DrawBox(&u8g2, 0, BANNER_HEIGHT_PX - DIVIDER_HEIGHT_PX, 128, DIVIDER_HEIGHT_PX);

  /* display_page() */
  for (int i = 0; i < LINES_PER_PAGE; i++)
    u8g2_DrawUTF8(&u8g2, 0, TEXT_TOP_Y + i * LINE_HEIGHT_PX + FONT_ASCENT_PX,
                  TEXT_ARRAY[i + page * LINES_PER_PAGE]);

  /* SSD1306 buffer: 8 pages of 128 bytes, each byte = 8 vertical pixels, LSB on top */
  uint8_t *b = u8g2_GetBufferPtr(&u8g2);
  for (int y = 0; y < 64; y++) {
    for (int x = 0; x < 128; x++)
      putchar((b[(y / 8) * 128 + x] >> (y % 8)) & 1 ? '1' : '0');
    putchar('\n');
  }
  return 0;
}
