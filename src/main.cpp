#include "Arduino.h"
#include "display_u8g2.h"
#include "pinout.h"
#include <Preferences.h>


// Timing
#define LOOP_PERIOD_MS        20      // Button poll rate (buttons have RC debounce on the carrier)
#define BATTERY_PERIOD_MS     10000   // How often to sample the battery

// Battery divider: R1 = R2 = 1M, so the ADC sees half the battery voltage
#define BATTERY_DIVIDER_RATIO 2

// Vars
unsigned int current_page_num = 0;
unsigned long last_battery_ms = 0;
uint32_t battery_mv = 0;
uint8_t battery_percent = 0;

// Flash read obj
Preferences preferences;

// Buttons are active-low (pressed = LOW). A press is a HIGH -> LOW transition.
struct Button {
  gpio_num_t pin;
  bool prev_state;
};

Button scroll_down_btn = { SCROLL_DOWN_BUTTON, HIGH };
Button scroll_up_btn   = { SCROLL_UP_BUTTON,   HIGH };
Button menu_back_btn   = { MENU_BACK_BUTTON,   HIGH };
#ifdef DEBUG_BREADBOARD
Button debug_btn       = { BUTTON,             HIGH };
#endif

// TODO: Add a menu system: Cover -> Chapter List -> Chapter Text

// Funcs
bool button_pressed(Button &btn);
void next_page();
void prev_page();
void go_to_page(unsigned int page);
uint32_t read_battery_mv();
uint8_t battery_mv_to_percent(uint32_t mv);

void setup() {

  // Serial Init
  Serial.begin(115200);

  // Button
#ifdef DEBUG_BREADBOARD
  pinMode(BUTTON, INPUT_PULLUP);
#endif
  pinMode(SCROLL_DOWN_BUTTON, INPUT_PULLUP);
  pinMode(SCROLL_UP_BUTTON, INPUT_PULLUP);
  pinMode(MENU_BACK_BUTTON, INPUT_PULLUP);
  pinMode(BATTERY_LEVEL_AI, ANALOG);

  // Bookmark
  preferences.begin("bookmark", false);
  unsigned int current_page_num_flash = preferences.getUInt("bookmark", 0);

  // Dont save, start at 0 Uncomment when or use when system is reset
  current_page_num = current_page_num_flash;
  current_page_num = 0;

  Serial.printf("Current page is %u\n",current_page_num_flash);

  display_init(current_page_num);

  battery_mv = read_battery_mv();
  battery_percent = battery_mv_to_percent(battery_mv);
  last_battery_ms = millis();
  Serial.printf("Battery: %lu mV (%u%%)\n", (unsigned long)battery_mv, battery_percent);

  display_update(current_page_num, battery_percent);

}

void loop() {

  // Page navigation
  if (button_pressed(scroll_down_btn)) {
    next_page();
  }
  if (button_pressed(scroll_up_btn)) {
    prev_page();
  }
  if (button_pressed(menu_back_btn)) {
    // TODO: open menu once the menu system exists
    Serial.println("Menu/Back pressed");
  }

#ifdef DEBUG_BREADBOARD
  if (button_pressed(debug_btn)) {
    next_page();
  }
#endif

  // Battery
  if (millis() - last_battery_ms >= BATTERY_PERIOD_MS) {
    last_battery_ms = millis();
    battery_mv = read_battery_mv();
    uint8_t new_percent = battery_mv_to_percent(battery_mv);
    Serial.printf("Battery: %lu mV (%u%%)\n", (unsigned long)battery_mv, new_percent);

    // Only redraw when the displayed value changes
    if (new_percent != battery_percent) {
      battery_percent = new_percent;
      display_update(current_page_num, battery_percent);
    }
  }

  delay(LOOP_PERIOD_MS);
}

// Returns true once per press (on the HIGH -> LOW edge)
bool button_pressed(Button &btn) {
  bool state = digitalRead(btn.pin);
  bool pressed = (btn.prev_state == HIGH && state == LOW);
  btn.prev_state = state;
  return pressed;
}

void next_page() {
  if (current_page_num >= TOTAL_PAGE_NUMS - 1) {
    go_to_page(0);
  } else {
    go_to_page(current_page_num + 1);
  }
}

void prev_page() {
  if (current_page_num == 0) {
    go_to_page(TOTAL_PAGE_NUMS - 1);
  } else {
    go_to_page(current_page_num - 1);
  }
}

void go_to_page(unsigned int page) {
  current_page_num = page;
  preferences.putUInt("bookmark", current_page_num);
  display_update(current_page_num, battery_percent);
}

// Battery voltage in mV. analogReadMilliVolts uses the factory ADC calibration.
uint32_t read_battery_mv() {
  const int samples = 8;
  uint32_t sum = 0;
  for (int i = 0; i < samples; i++) {
    sum += analogReadMilliVolts(BATTERY_LEVEL_AI);
  }
  return (sum / samples) * BATTERY_DIVIDER_RATIO;
}

// Approximate single-cell LiPo discharge curve (resting voltage -> percent).
// The curve is flat in the middle, so the percentage is an estimate.
uint8_t battery_mv_to_percent(uint32_t mv) {
  static const struct { uint16_t mv; uint8_t pct; } curve[] = {
    { 4200, 100 },
    { 4100,  90 },
    { 4000,  80 },
    { 3900,  65 },
    { 3800,  45 },
    { 3750,  30 },
    { 3700,  15 },
    { 3600,   5 },
    { 3300,   0 },
  };
  const int n = sizeof(curve) / sizeof(curve[0]);

  if (mv >= curve[0].mv) return 100;
  if (mv <= curve[n - 1].mv) return 0;

  // Linear interpolation between the two surrounding points
  for (int i = 1; i < n; i++) {
    if (mv >= curve[i].mv) {
      uint32_t span_mv  = curve[i - 1].mv  - curve[i].mv;
      uint32_t span_pct = curve[i - 1].pct - curve[i].pct;
      return curve[i].pct + (mv - curve[i].mv) * span_pct / span_mv;
    }
  }
  return 0;
}
