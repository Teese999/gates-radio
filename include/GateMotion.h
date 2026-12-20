#pragma once

#include <stdint.h>

namespace GateControl {
enum class Direction { Off, Up, Down };
enum class Command { Step, Up, Down, Stop };
enum class StopReason { Boot, Command, Timeout };

struct Status {
  Direction drive = Direction::Off;
  Direction next = Direction::Up;
  StopReason reason = StopReason::Boot;
  bool light = false;
  bool ready = false;
  uint32_t plannedMs = 0;
  uint32_t lastRunMs = 0;
  bool operator==(const Status& rhs) const {
    return drive == rhs.drive && next == rhs.next && reason == rhs.reason
        && light == rhs.light && ready == rhs.ready
        && plannedMs == rhs.plannedMs && lastRunMs == rhs.lastRunMs;
  }
};

// Описывает команды на клеммах. Датчика положения пока нет.
class Motion {
public:
  static constexpr uint32_t LightMs = 60000;
  static constexpr uint32_t ReverseGuardMs = 500;

  const Status& status() const { return state; }
  void enable() { state.ready = true; }

  void tick(uint32_t now) {
    if (state.light && now - started >= LightMs) state.light = false;
    if (state.drive != Direction::Off && now - started >= state.plannedMs) stop(now, StopReason::Timeout);
    if (guard && now - stopped >= ReverseGuardMs) guard = false;
  }

  // Во время защитной паузы команда игнорируется без постановки в очередь.
  bool command(Command cmd, uint32_t now, uint32_t upLimit, uint32_t downLimit) {
    tick(now);
    if (!state.ready) return false;
    if (cmd == Command::Stop || (cmd == Command::Step && state.drive != Direction::Off)) {
      if (state.drive == Direction::Off) return true;
      stop(now, StopReason::Command);
      return true;
    }
    if (guard) return false;
    const Direction requested = cmd == Command::Step ? state.next
                              : cmd == Command::Up ? Direction::Up : Direction::Down;
    if (state.drive != Direction::Off) return state.drive == requested;
    const uint32_t full = requested == Direction::Up ? upLimit : downLimit;
    if (!full || full > 60000) return false;

    // После загрузки положение неизвестно. Первая команда получает полный ход.
    // Время паузы и изменение настроек во время хода не сдвигают оценку.
    if (!estimated) position = requested == Direction::Up ? 0 : Travel;
    const uint32_t remaining = requested == Direction::Up ? Travel - position : position;
    if (!remaining) return false;
    fullMs = full;
    state.plannedMs = scale(remaining, full, Travel);
    if (!state.plannedMs) state.plannedMs = 1;
    state.drive = requested;
    state.next = opposite(requested);
    started = now;
    state.light = true;
    return true;
  }

private:
  // Доля хода в миллионных. Целочисленная арифметика без float в задаче таймера.
  static constexpr uint32_t Travel = 1000000;
  static uint32_t scale(uint32_t value, uint32_t factor, uint32_t divisor) {
    return (uint64_t(value) * factor + divisor / 2) / divisor;
  }
  static Direction opposite(Direction dir) {
    return dir == Direction::Up ? Direction::Down : Direction::Up;
  }

  void stop(uint32_t now, StopReason why) {
    const bool up = state.drive == Direction::Up;
    state.lastRunMs = now - started;
    if (why == StopReason::Timeout) {
      position = up ? Travel : 0;
    } else {
      const uint32_t delta = scale(state.lastRunMs, Travel, fullMs);
      if (up) position = delta >= Travel - position ? Travel : position + delta;
      else position = delta >= position ? 0 : position - delta;
    }
    if (state.lastRunMs) estimated = true;
    // Фиксируем реверс по фактически включённому выходу до его отпускания.
    state.next = opposite(state.drive);
    // Две команды за одну миллисекунду не дают измеримого хода. На краю
    // следующий шаг должен вести от края, иначе можно застрять на нулевом ходе.
    if (!state.lastRunMs && (position == 0 || position == Travel)) {
      state.next = position == 0 ? Direction::Up : Direction::Down;
    }
    state.drive = Direction::Off;
    state.reason = why;
    stopped = now;
    guard = true;
  }
  Status state;
  uint32_t started = 0, stopped = 0, fullMs = 0, position = 0;
  bool estimated = false;
  bool guard = false;
};
}
