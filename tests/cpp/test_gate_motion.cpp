#include "GateMotion.h"
#include "GateTimings.h"
#include "RfCommandDebouncer.h"
#include <cassert>
#include <cstdint>
#include <initializer_list>

using namespace GateControl;

int main() {
  // Обновление со стендовой и пропорциональной версий. Новые настройки сохраняются.
  for (int profile : {0, 1}) {
    const auto migrated = Timings::load(profile, 17, 14);
    assert(migrated.open == 10 && migrated.close == 10);
  }
  assert(Timings::load(0, 3, 3).close == 10);
  assert(Timings::load(1, 13, 9).open == 10);
  const auto custom = Timings::load(Timings::Profile, 12, 9);
  assert(custom.open == 12 && custom.close == 9);
  assert(Timings::load(Timings::Profile, -1, 61).open == 10);
  assert(Timings::load(Timings::Profile, 60, 61).close == 10);

  // Пульт и повторы одного нажатия. Каждый реверс получает весь лимит.
  Motion partial;
  partial.enable();
  RfCommandDebouncer remote(500);
  auto press = [&](uint32_t t) {
    return remote.accept(42, t) && partial.command(Command::Step, t, 10000, 10000);
  };
  assert(press(1000));
  assert(!press(1130) && !press(1200));
  assert(partial.status().drive == Direction::Up && partial.status().plannedMs == 10000);
  assert(press(9000) && !press(9100));
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Down);
  assert(partial.status().lastRunMs == 8000);
  partial.tick(100000);
  assert(!partial.status().light && partial.status().drive == Direction::Off);
  assert(press(101000));
  assert(partial.status().drive == Direction::Down && partial.status().plannedMs == 10000);
  assert(press(103000));
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Up);
  assert(press(104000));
  partial.tick(113999);
  assert(partial.status().drive == Direction::Up);
  partial.tick(114000);
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Down);
  assert(partial.status().reason == StopReason::Timeout);
  assert(press(115000));
  partial.tick(124999);
  assert(partial.status().drive == Direction::Down);
  partial.tick(125000);
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Up);

  // Даже короткие включения и остановки без измеримого хода меняют направление.
  Motion repeats;
  repeats.enable();
  for (uint32_t i = 0; i < 6; ++i) {
    const uint32_t t = i * 1000;
    assert(repeats.command(Command::Step, t, 12000, 9000));
    assert(repeats.status().drive == (i % 2 ? Direction::Down : Direction::Up));
    assert(repeats.status().plannedMs == (i % 2 ? 9000u : 12000u));
    assert(repeats.command(Command::Step, t + i, 12000, 9000));
    assert(repeats.status().drive == Direction::Off);
    assert(!repeats.command(Command::Step, t + i + 499, 12000, 9000));
  }

  // Кнопка направления в панели работает даже после тайм-аута того же выхода.
  Motion webStart;
  webStart.enable();
  assert(webStart.command(Command::Down, 0, 12000, 9000));
  webStart.tick(9000);
  assert(webStart.command(Command::Down, 9500, 12000, 9000));
  assert(webStart.command(Command::Stop, 10000, 12000, 9000));
  assert(webStart.command(Command::Step, 10500, 12000, 9000));
  assert(webStart.status().drive == Direction::Up && webStart.status().plannedMs == 12000);
  webStart.tick(22499);
  assert(webStart.status().drive == Direction::Up);
  webStart.tick(22500);
  assert(webStart.status().drive == Direction::Off);

  // Лимит фиксируется при старте. Повтор и смена настроек не меняют его.
  Motion calibrated;
  calibrated.enable();
  const uint32_t base = UINT32_MAX - 100;
  assert(calibrated.command(Command::Step, base, 10000, 10000));
  assert(calibrated.command(Command::Up, base + 3000, 4000, 13000));
  assert(calibrated.status().plannedMs == 10000);
  assert(calibrated.command(Command::Stop, base + 8500, 4000, 13000));
  assert(calibrated.status().lastRunMs == 8500);
  assert(calibrated.command(Command::Step, base + 9000, 4000, 13000));
  assert(calibrated.status().plannedMs == 13000);
  calibrated.tick(base + 21999);
  assert(calibrated.status().drive == Direction::Down);
  calibrated.tick(base + 22000);
  assert(calibrated.status().drive == Direction::Off);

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
    assert(!drive.command(start, 800, 3000, 3000));
    assert(!drive.command(start, 3699, 3000, 3000));
    assert(drive.status().drive == opposite);
    drive.tick(3700);
    assert(drive.status().drive == Direction::Off);
    assert(!drive.command(start, 4199, 3000, 3000));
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
