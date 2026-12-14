#include "GateMotion.h"
#include <cassert>
#include <cstdint>

using namespace GateControl;

int main() {
  Motion m;
  assert(!m.status().ready && !m.status().light && m.status().drive == Direction::Off);
  assert(!m.command(Command::Step, 0, 3000, 8000));
  m.enable();
  assert(!m.command(Command::Step, 0, 0, 8000));
  assert(!m.command(Command::Step, 0, 60001, 8000));
  assert(m.command(Command::Step, 100, 3000, 8000));
  assert(m.status().drive == Direction::Up && m.status().light);
  assert(m.command(Command::Step, 700, 3000, 8000));
  assert(m.status().drive == Direction::Off && m.status().reason == StopReason::Command);
  assert(!m.command(Command::Step, 1199, 3000, 8000));
  m.tick(1200);
  assert(m.status().drive == Direction::Off);  // нет отложенного реверса
  m.tick(60099);
  assert(m.status().light);
  m.tick(60100);
  assert(!m.status().light);  // отсчёт от старта, а не от остановки

  assert(m.command(Command::Step, 62000, 3000, 8000));
  assert(m.status().drive == Direction::Down && m.status().light);
  m.tick(69999);
  assert(m.status().drive == Direction::Down);
  m.tick(70000);
  assert(m.status().drive == Direction::Off && m.status().reason == StopReason::Timeout);
  m.tick(71000);
  assert(m.status().drive == Direction::Off && m.status().next == Direction::Up);
  assert(m.command(Command::Step, 72000, 3000, 8000));  // пока свет горит, начинаем новые 60 с
  assert(!m.command(Command::Step, 75000, 3000, 8000));  // команда ровно на границе лимита
  assert(m.status().drive == Direction::Off && m.status().reason == StopReason::Timeout);
  m.tick(122000);
  assert(m.status().light);
  m.tick(131999);
  assert(m.status().light);
  m.tick(132000);
  assert(!m.status().light);
  m.tick(1000000000);
  assert(m.status().drive == Direction::Off);  // никаких движений без команды

  // Отдельный веб-стоп не запускает привод даже с устаревшего экрана.
  Motion web;
  web.enable();
  assert(web.command(Command::Stop, 0, 1000, 2000) && !web.status().light);
  assert(web.command(Command::Down, 1, 1000, 2000));
  assert(web.status().drive == Direction::Down);
  assert(!web.command(Command::Up, 300, 1000, 2000));
  assert(web.command(Command::Down, 1900, 1000, 2000)); // повтор не продлевает
  web.tick(2001);
  assert(web.status().drive == Direction::Off);
  assert(web.command(Command::Stop, 4000, 1000, 2000));
  assert(web.status().drive == Direction::Off);
  web.tick(60001);
  assert(!web.status().light);

  // Без аппаратной блокировки встречные команды отбрасываются в обоих направлениях.
  for (int first = 0; first < 2; ++first) {
    Motion drive;
    drive.enable();
    const auto start = first ? Command::Down : Command::Up;
    const auto reverse = first ? Command::Up : Command::Down;
    const auto active = first ? Direction::Down : Direction::Up;
    const auto opposite = first ? Direction::Up : Direction::Down;
    assert(drive.command(start, 100, 3000, 3000));
    assert(!drive.command(reverse, 100, 3000, 3000));
    assert(!drive.command(reverse, 101, 3000, 3000));
    assert(drive.status().drive == active);
    assert(drive.command(Command::Stop, 200, 3000, 3000));
    assert(!drive.command(reverse, 699, 3000, 3000));
    drive.tick(700);
    assert(drive.status().drive == Direction::Off);
    assert(drive.command(reverse, 700, 3000, 3000));
    assert(drive.status().drive == opposite);
    assert(!drive.command(start, 3700, 3000, 3000));
    assert(!drive.command(start, 4199, 3000, 3000));
    assert(drive.status().drive == Direction::Off);
    assert(drive.command(start, 4200, 3000, 3000));
  }

  Motion wrap;
  wrap.enable();
  const uint32_t t = UINT32_MAX - 1000;
  assert(wrap.command(Command::Step, t, 3000, 3500));
  wrap.tick(t + 2999u);
  assert(wrap.status().drive == Direction::Up);
  wrap.tick(t + 3000u);
  assert(wrap.status().drive == Direction::Off && wrap.status().light);
  assert(!wrap.command(Command::Step, t + 3499u, 3000, 3500));
  assert(wrap.command(Command::Step, t + 3500u, 3000, 3500));
  wrap.tick(t + 63499u);
  assert(wrap.status().light);
  wrap.tick(t + 63500u);
  assert(!wrap.status().light && wrap.status().drive == Direction::Off);
}
