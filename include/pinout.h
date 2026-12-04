#ifndef PIN_OUT_H
#define PIN_OUT_H


// Breadboard debug button on D6. Enabled with -DDEBUG_BREADBOARD in platformio.ini.
// Not connected on the carrier board (J4 pin 7 is unconnected).
#ifdef DEBUG_BREADBOARD
#define BUTTON GPIO_NUM_21
#endif

// Carrier board (see hardware/carrier_v1 schematic, J4)
#define SCROLL_DOWN_BUTTON GPIO_NUM_3   // D1
#define SCROLL_UP_BUTTON   GPIO_NUM_2   // D0
#define MENU_BACK_BUTTON   GPIO_NUM_5   // D3
#define BATTERY_LEVEL_AI   A2

#endif