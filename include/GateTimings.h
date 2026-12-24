#pragma once

namespace GateControl {
// Профиль 0 — стенд, 1 — расчёт пути по времени, 2 — внешние концевики.
struct Timings {
  enum { Profile = 2, OpenSec = 10, CloseSec = 10 };
  int open, close;

  static Timings load(int profile, int up, int down) {
    if (profile != Profile) return {OpenSec, CloseSec};
    return {up >= 1 && up <= 60 ? up : OpenSec,
            down >= 1 && down <= 60 ? down : CloseSec};
  }
};
}
