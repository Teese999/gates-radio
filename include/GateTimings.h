#pragma once

namespace GateControl {
// До версии 1 в userdata лежали короткие стендовые лимиты (в том числе 3/3).
struct Timings {
  enum { Profile = 1, OpenSec = 17, CloseSec = 14 };
  int open, close;

  static Timings load(int profile, int up, int down) {
    if (profile != Profile) return {OpenSec, CloseSec};
    return {up >= 1 && up <= 60 ? up : OpenSec,
            down >= 1 && down <= 60 ? down : CloseSec};
  }
};
}
