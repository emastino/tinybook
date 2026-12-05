#include "Arduino.h"
#include "config.h"
#include "display_u8g2.h"
#include "pinout.h"
#include <Preferences.h>
#include "esp_sleep.h"
#include "driver/gpio.h"


// Vars
unsigned int current_page_num = 0;
unsigned long last_battery_ms = 0;
unsigned long last_activity_ms = 0;
uint32_t battery_mv = 0;
uint8_t battery_percent = 0;

// Kept in RTC memory, which survives deep sleep (but not a reset or power loss),
// so waking up returns to the same page.
RTC_DATA_ATTR unsigned int rtc_page_num = 0;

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

Button *buttons[] = {
  &scroll_down_btn, &scroll_up_btn, &menu_back_btn,
#ifdef DEBUG_BREADBOARD
  &debug_btn,
#endif
};
const int BUTTON_COUNT = sizeof(buttons) / sizeof(buttons[0]);

// TODO: Add a menu system: Cover -> Chapter List -> Chapter Text

// Funcs
bool button_pressed(Button &btn);
bool any_button_held();
void sync_button_states();
void next_page();
void prev_page();
void go_to_page(unsigned int page);
uint32_t read_battery_mv();
uint8_t battery_mv_to_percent(uint32_t mv);
void go_to_sleep();

void setup() {

  // Serial Init
  Serial.begin(SERIAL_BAUD);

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

  // Woken from deep sleep by a button: return to the page we were on
  bool woke_from_sleep = esp_sleep_get_wakeup_cause() == ESP_SLEEP_WAKEUP_GPIO;
  if (woke_from_sleep && rtc_page_num < TOTAL_PAGE_NUMS) {
    current_page_num = rtc_page_num;
  }
  rtc_page_num = current_page_num;

  Serial.printf("%s, page %u (saved bookmark %u)\n",
                woke_from_sleep ? "Woke from sleep" : "Boot",
                current_page_num, current_page_num_flash);

  display_init(current_page_num);

  battery_mv = read_battery_mv();
  battery_percent = battery_mv_to_percent(battery_mv);
  last_battery_ms = millis();
  Serial.printf("Battery: %lu mV (%u%%)\n", (unsigned long)battery_mv, battery_percent);

  display_update(current_page_num, battery_percent);

  // The button that woke us may still be held: don't count it as a page turn
  sync_button_states();
  last_activity_ms = millis();
}

void loop() {

  // Page navigation
  bool activity = false;
  if (button_pressed(scroll_down_btn)) {
    next_page();
    activity = true;
  }
  if (button_pressed(scroll_up_btn)) {
    prev_page();
    activity = true;
  }
  if (button_pressed(menu_back_btn)) {
    // TODO: open menu once the menu system exists
    Serial.println("Menu/Back pressed");
    activity = true;
  }

#ifdef DEBUG_BREADBOARD
  if (button_pressed(debug_btn)) {
    next_page();
    activity = true;
  }
#endif

  // A held button also counts as activity (and would wake us straight back up)
  if (activity || any_button_held()) {
    last_activity_ms = millis();
  }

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

  // Sleep after SLEEP_TIMEOUT_MS without input
  if (millis() - last_activity_ms >= SLEEP_TIMEOUT_MS) {
    go_to_sleep();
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

bool any_button_held() {
  for (int i = 0; i < BUTTON_COUNT; i++) {
    if (digitalRead(buttons[i]->pin) == LOW) return true;
  }
  return false;
}

// Make the current pin levels the "previous" state, so nothing reads as a new press
void sync_button_states() {
  for (int i = 0; i < BUTTON_COUNT; i++) {
    buttons[i]->prev_state = digitalRead(buttons[i]->pin);
  }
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
  rtc_page_num = page;
  preferences.putUInt("bookmark", current_page_num);
  display_update(current_page_num, battery_percent);
}

// Turn the display off and sleep until a button is pressed.
void go_to_sleep() {
  Serial.printf("No input for %u s, going to sleep\n", SLEEP_TIMEOUT_MS / 1000);
  Serial.flush();
  display_sleep();

#ifdef DEBUG_BREADBOARD
  // Light sleep: any GPIO can wake it and RAM is kept, so we carry on from here.
  for (int i = 0; i < BUTTON_COUNT; i++) {
    gpio_wakeup_enable(buttons[i]->pin, GPIO_INTR_LOW_LEVEL);
  }
  esp_sleep_enable_gpio_wakeup();
  esp_light_sleep_start();

  for (int i = 0; i < BUTTON_COUNT; i++) {
    gpio_wakeup_disable(buttons[i]->pin);
  }
  display_wake();
  sync_button_states();             // the wake-up press doesn't turn the page
  last_activity_ms = millis();
  Serial.println("Woke from light sleep");
#else
  // Deep sleep: only GPIO0-5 can wake the ESP32-C3. The carrier's buttons are on
  // GPIO2, 3 and 5 with external pull-ups, so they hold the pins high while asleep.
  // Waking restarts the firmware; setup() restores the page from RTC memory.
  const uint64_t wake_mask = (1ULL << SCROLL_UP_BUTTON) |
                             (1ULL << SCROLL_DOWN_BUTTON) |
                             (1ULL << MENU_BACK_BUTTON);
  esp_deep_sleep_enable_gpio_wakeup(wake_mask, ESP_GPIO_WAKEUP_GPIO_LOW);
  esp_deep_sleep_start();
#endif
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
