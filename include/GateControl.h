#pragma once

#include "GateMotion.h"

namespace GateControl {
bool init();
bool command(Command cmd, uint32_t upLimitMs, uint32_t downLimitMs);
Status status();
}
