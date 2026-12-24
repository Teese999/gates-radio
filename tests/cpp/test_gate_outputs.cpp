// Проверяем порядок вызовов драйвера ESP-IDF с настоящим GateControl.cpp.
// Поведение физических выводов до setup() проверяется отдельно на стенде.
#include <cassert>
#include <cstdint>
#include <initializer_list>

namespace {
uint32_t nowMs;
uint32_t millis() { return nowMs; }
using portMUX_TYPE = int;
constexpr int portMUX_INITIALIZER_UNLOCKED = 0;
void portENTER_CRITICAL(portMUX_TYPE*) {}
void portEXIT_CRITICAL(portMUX_TYPE*) {}

using gpio_num_t = int;
constexpr int ESP_OK = 0, GPIO_MODE_OUTPUT = 2, GPIO_PULLUP_DISABLE = 0,
              GPIO_PULLDOWN_ENABLE = 1, GPIO_INTR_DISABLE = 0;
struct gpio_config_t {
  uint64_t pin_bit_mask;
  int mode, pull_up_en, pull_down_en, intr_type;
};
constexpr uint64_t mask = (1ULL << 4) | (1ULL << 2) | (1ULL << 12);
uint64_t initialized;
bool enabled, high[40];
enum class Failure { None, Level, Config, TimerCreate, TimerStart };
Failure failure;

int gpio_set_level(gpio_num_t pin, int value) {
  assert(pin == 4 || pin == 2 || pin == 12);
  if (!enabled) assert(value == 0);
  if (failure == Failure::Level && pin == 2) return -1;
  initialized |= 1ULL << pin;
  high[pin] = value;
  assert(!(high[4] && high[2]));
  return ESP_OK;
}

int gpio_config(const gpio_config_t* pins) {
  assert(initialized == mask && pins->pin_bit_mask == mask);
  assert(pins->mode == GPIO_MODE_OUTPUT && pins->intr_type == GPIO_INTR_DISABLE);
  assert(pins->pull_up_en == GPIO_PULLUP_DISABLE && pins->pull_down_en == GPIO_PULLDOWN_ENABLE);
  if (failure == Failure::Config) return -1;
  enabled = true;
  return ESP_OK;
}

using esp_timer_handle_t = void (*)(void*);
struct esp_timer_create_args_t { esp_timer_handle_t callback; const char* name; };
esp_timer_handle_t tick;
int esp_timer_create(const esp_timer_create_args_t* args, esp_timer_handle_t* handle) {
  assert(enabled);
  if (failure == Failure::TimerCreate) return -1;
  *handle = args->callback;
  return ESP_OK;
}
int esp_timer_start_periodic(esp_timer_handle_t handle, uint64_t period) {
  assert(handle && period == 10000);
  if (failure == Failure::TimerStart) return -1;
  tick = handle;
  return ESP_OK;
}
void esp_timer_delete(esp_timer_handle_t) { tick = nullptr; }
}

#include "../../src/GateControl.cpp"

int main() {
  using namespace GateControl;
#ifdef GATE_PERF80
  constexpr int up = 2, down = 4;
#else
  constexpr int up = 4, down = 2;
#endif
  for (auto fault : {Failure::Level, Failure::Config, Failure::TimerCreate, Failure::TimerStart}) {
    initialized = 0;
    enabled = false;
    failure = fault;
    assert(!init() && !status().ready && !tick);
    assert(!command(Command::Up, 3000, 3000));
    assert(!high[up] && !high[down] && !high[12]);
  }
  failure = Failure::None;
  initialized = 0;
  enabled = false;
  assert(init() && status().ready && tick);
  assert(!high[up] && !high[down] && !high[12]);
  assert(command(Command::Up, 3000, 3000));
  assert(!command(Command::Down, 3000, 3000));
  assert(high[up] && !high[down] && high[12]);
  assert(command(Command::Stop, 3000, 3000));
  assert(!high[up] && !high[down] && high[12]);
  nowMs = 499;
  assert(!command(Command::Down, 3000, 3000));
  nowMs = 500;
  assert(command(Command::Down, 3000, 3000));
  assert(!high[up] && high[down] && high[12]);
  nowMs = 3500;
  tick(nullptr);
  assert(!high[up] && !high[down] && high[12]);
  nowMs = 60499;
  tick(nullptr);
  assert(high[12]);
  nowMs = 60500;
  tick(nullptr);
  assert(!high[up] && !high[down] && !high[12]);

  // Пульт запускает выход UP, останавливает его и включает только DOWN.
  nowMs = 70000;
  assert(command(Command::Step, 10000, 10000));
  assert(high[up] && !high[down] && high[12]);
  nowMs = 78000;
  assert(command(Command::Step, 10000, 10000));
  assert(!high[up] && !high[down] && high[12]);
  assert(status().lastRunMs == 8000 && status().next == Direction::Down);
  nowMs = 79000;
  assert(command(Command::Step, 10000, 10000));
  assert(!high[up] && high[down] && high[12] && status().plannedMs == 10000);
  nowMs = 88990;
  tick(nullptr);
  assert(!high[up] && high[down] && high[12]);
  nowMs = 89000;
  tick(nullptr);
  assert(!high[up] && !high[down] && high[12]);
  assert(status().lastRunMs == 10000 && status().reason == StopReason::Timeout);
  nowMs = 139000;
  tick(nullptr);
  assert(!high[up] && !high[down] && !high[12]);
}
