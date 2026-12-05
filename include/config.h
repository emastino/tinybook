#ifndef TINYBOOK_CONFIG_H
#define TINYBOOK_CONFIG_H

// Firmware settings. Pin assignments are in pinout.h, screen layout in display_u8g2.h.

// Serial
#define SERIAL_BAUD           115200

// Timing
#define LOOP_PERIOD_MS        20      // Button poll rate (buttons have RC debounce on the carrier)
#define BATTERY_PERIOD_MS     10000   // How often to sample the battery

// Battery divider: R1 = R2 = 1M, so the ADC sees half the battery voltage
#define BATTERY_DIVIDER_RATIO 2

// Sleep after this long with no button input.
// Carrier board: deep sleep, woken by Scroll Up/Down or Menu/Back.
// DEBUG_BREADBOARD: light sleep, also woken by the debug button (GPIO21 can't wake deep sleep).
#define SLEEP_TIMEOUT_MS      20000

#endif
