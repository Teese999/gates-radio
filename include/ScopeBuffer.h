#pragma once
#include <stdint.h>

// Все значения храним в мВ на самих входах АЦП. Пересчёт в В и мА делает панель.
namespace Scope {
struct Pair { uint16_t u, i; };
struct Range { Pair lo, hi; };
static_assert(sizeof(Pair) == 4 && sizeof(Range) == 8, "Формат файла осциллографа");

enum Mode { Manual, Current, Voltage, Either };
enum Event { None, DeltaI, DeltaU };

struct Buffer {
  static constexpr uint32_t Rate = 20000, Capacity = 2048, Bin = Rate / 10;
  static constexpr uint32_t Limit = 120 * Rate, Post = Capacity / 4;
  Pair samples[Capacity];
  Range overview[Limit / Bin];
  uint32_t total = 0, trigger = 0, low = 0;
  Event event = None;
  bool clipped = false;

  uint32_t size() const { return total < Capacity ? total : Capacity; }
  uint32_t bins() const { return (total + Bin - 1) / Bin; }
  uint32_t first() const { return (total - size()) % Capacity; }
  static int delta(int a, int b) { return a > b ? a-b : b-a; }

  // Два соседних отсчёта по одну сторону порога. Сравнение с уровнем 1 мс назад.
  static bool crossed(int a, int b, int refA, int refB, int threshold) {
    return delta(a,refA) >= threshold && delta(b,refB) >= threshold && (a>refA)==(b>refB);
  }
  bool push(Pair p, Mode mode) {
    if (total >= Limit) return true;
    if (p.u < 150 || p.i < 150 || p.u > 2450 || p.i > 2450) clipped = true;
    auto& r = overview[total/Bin];
    if (total % Bin == 0) r = {p,p};
    if (p.u < r.lo.u) r.lo.u = p.u;
    if (p.u > r.hi.u) r.hi.u = p.u;
    if (p.i < r.lo.i) r.lo.i = p.i;
    if (p.i > r.hi.i) r.hi.i = p.i;

    if (!trigger && mode != Manual) {
      // Не ловим само включение. GPIO32 < 531 мВ означает около 0,7 В на линии.
      if (low >= Rate/10) {
        const auto ref = samples[(total-Rate/1000)%Capacity];
        const auto prev = samples[(total-Rate/1000-1)%Capacity];
        const auto last = samples[(total-1)%Capacity];
        if (mode != Voltage && crossed(p.i,last.i,ref.i,prev.i,100)) event = DeltaI;
        else if (mode != Current && crossed(p.u,last.u,ref.u,prev.u,93)) event = DeltaU;
        if (event != None) trigger = total - 1;
      } else low = p.u < 531 ? low+1 : 0;
    }
    samples[total++ % Capacity] = p;
    return total == Limit || (trigger && total >= trigger + Post);
  }
};
}
