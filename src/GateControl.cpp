#include <Arduino.h>
#include <driver/gpio.h>
#include <esp_timer.h>
#include "BoardPins.h"
#include "GateControl.h"

namespace GateControl {
namespace {
Motion motion;
portMUX_TYPE lock = portMUX_INITIALIZER_UNLOCKED;
esp_timer_handle_t timer;

// Короткие записи в регистры GPIO. Отпускаем неактивное направление первым.
void writeOutputs() {
  const auto& s = motion.status();
  const auto up = static_cast<gpio_num_t>(BoardPins::Up);
  const auto down = static_cast<gpio_num_t>(BoardPins::Down);
  if (s.drive != Direction::Up) gpio_set_level(up, 0);
  if (s.drive != Direction::Down) gpio_set_level(down, 0);
  if (s.drive == Direction::Up) gpio_set_level(up, 1);
  if (s.drive == Direction::Down) gpio_set_level(down, 1);
  gpio_set_level(static_cast<gpio_num_t>(BoardPins::Light), s.light);
}

void service(void*) {
  portENTER_CRITICAL(&lock);
  motion.tick(millis());
  writeOutputs();
  portEXIT_CRITICAL(&lock);
}
}

bool init() {
  for (int pin : {BoardPins::Up, BoardPins::Down, BoardPins::Light}) {
    gpio_set_level(static_cast<gpio_num_t>(pin), 0);
    pinMode(pin, OUTPUT);
  }
  // Таймер работает в отдельной задаче ESP-IDF, в том числе при Wi-Fi scan/HTTP.
  esp_timer_create_args_t args = {};
  args.callback = service;
  args.name = "gate-outputs";
  if (esp_timer_create(&args, &timer) != ESP_OK) return false;
  if (esp_timer_start_periodic(timer, 10000) != ESP_OK) {
    esp_timer_delete(timer);
    return false;
  }
  portENTER_CRITICAL(&lock);
  motion.enable();
  portEXIT_CRITICAL(&lock);
  return true;
}

bool command(Command cmd, uint32_t upLimitMs, uint32_t downLimitMs) {
  portENTER_CRITICAL(&lock);
  const bool accepted = motion.command(cmd, millis(), upLimitMs, downLimitMs);
  writeOutputs();
  portEXIT_CRITICAL(&lock);
  return accepted;
}

Status status() {
  portENTER_CRITICAL(&lock);
  Status copy = motion.status();
  portEXIT_CRITICAL(&lock);
  return copy;
}
}
