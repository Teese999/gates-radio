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
  bool operator==(const Status& rhs) const {
    return drive == rhs.drive && next == rhs.next && reason == rhs.reason
        && light == rhs.light && ready == rhs.ready;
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
    if (state.drive != Direction::Off && now - started >= limit) stop(now, StopReason::Timeout);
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
    limit = requested == Direction::Up ? upLimit : downLimit;
    if (!limit || limit > 60000) return false;
    state.drive = requested;
    state.next = state.drive == Direction::Up ? Direction::Down : Direction::Up;
    started = now;
    state.light = true;
    return true;
  }

private:
  void stop(uint32_t now, StopReason why) {
    state.drive = Direction::Off;
    state.reason = why;
    stopped = now;
    guard = true;
  }
  Status state;
  uint32_t started = 0, stopped = 0, limit = 0;
  bool guard = false;
};
}
