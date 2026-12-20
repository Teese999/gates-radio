#include "GateMotion.h"
#include "GateTimings.h"
#include "RfCommandDebouncer.h"
#include <cassert>
#include <cstdint>

using namespace GateControl;

int main() {
  // При установке поверх стендовой версии в userdata уже есть старые лимиты.
  auto migrated = Timings::load(0, 3, 3);
  assert(migrated.open == 17 && migrated.close == 14);
  assert(Timings::load(0, 1, 1).close == 14);
  assert(Timings::load(Timings::Profile, 17, 13).close == 13);
  assert(Timings::load(Timings::Profile, 4, 9).open == 4);
  assert(Timings::load(Timings::Profile, -1, 61).open == 17);

  // Три нажатия пульта, повторы внутри каждого и длинная пауза после стопа.
  Motion partial;
  partial.enable();
  RfCommandDebouncer remote(500);
  auto press = [&](uint32_t t) {
    return remote.accept(42, t) && partial.command(Command::Step, t, 17000, 14000);
  };
  assert(press(1000));
  assert(!press(1130) && !press(1200));
  assert(partial.status().drive == Direction::Up);
  assert(press(9000) && !press(9100));
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Down);
  partial.tick(100000);
  assert(!partial.status().light && partial.status().drive == Direction::Off);
  assert(press(101000));
  assert(partial.status().drive == Direction::Down);
  partial.tick(107587);
  assert(partial.status().drive == Direction::Down);
  partial.tick(107588);
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Up);
  assert(partial.status().reason == StopReason::Timeout);
  assert(press(109000));
  partial.tick(125999);
  assert(partial.status().drive == Direction::Up);
  partial.tick(126000);
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Down);
  assert(press(127000));
  partial.tick(140999);
  assert(partial.status().drive == Direction::Down);
  partial.tick(141000);
  assert(partial.status().drive == Direction::Off && partial.status().next == Direction::Up);

  // Открыли половину, вернули четверть, оставшиеся 75% вверх занимают 12,75 с.
  Motion repeats;
  repeats.enable();
  assert(repeats.command(Command::Step, 0, 17000, 14000));
  assert(repeats.command(Command::Stop, 8500, 17000, 14000));
  assert(!repeats.command(Command::Step, 8999, 17000, 14000));
  assert(repeats.command(Command::Step, 9000, 17000, 14000));
  assert(repeats.status().drive == Direction::Down);
  assert(repeats.command(Command::Step, 12500, 17000, 14000));
  assert(repeats.status().drive == Direction::Off && repeats.status().next == Direction::Up);
  assert(repeats.command(Command::Step, 13000, 17000, 14000));
  repeats.tick(25749);
  assert(repeats.status().drive == Direction::Up);
  repeats.tick(25750);
  assert(repeats.status().drive == Direction::Off);

  // Первая команда с панели вниз, затем «Стоп» и шаг в обратную сторону.
  Motion fromTop;
  fromTop.enable();
  assert(fromTop.command(Command::Down, 0, 17000, 14000));
  assert(fromTop.command(Command::Stop, 7000, 17000, 14000));
  assert(fromTop.command(Command::Step, 8000, 17000, 14000));
  assert(fromTop.status().drive == Direction::Up);
  fromTop.tick(16499);
  assert(fromTop.status().drive == Direction::Up);
  fromTop.tick(16500);
  assert(fromTop.status().drive == Direction::Off);

  // Переполнение millis и изменение таймингов во время движения не искажают
  // пройденную долю. Новый лимит применяется при следующем запуске.
  Motion calibrated;
  calibrated.enable();
  const uint32_t base = UINT32_MAX - 100;
  assert(calibrated.command(Command::Step, base, 17000, 14000));
  assert(calibrated.command(Command::Stop, base + 8500, 13000, 13000));
  assert(calibrated.command(Command::Step, base + 9000, 13000, 13000));
  assert(calibrated.status().plannedMs == 6500);
  calibrated.tick(base + 15500);
  assert(calibrated.status().drive == Direction::Off);
  assert(calibrated.command(Command::Step, base + 16000, 13000, 13000));
  assert(calibrated.command(Command::Stop, base + 16000, 13000, 13000));
  assert(calibrated.command(Command::Step, base + 17000, 13000, 13000));
  assert(calibrated.status().drive == Direction::Up);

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
  m.tick(63599);
  assert(m.status().drive == Direction::Down);
  m.tick(63600);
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
    assert(!drive.command(start, 1299, 3000, 3000));
    assert(drive.status().drive == Direction::Off);
    assert(drive.command(start, 1300, 3000, 3000));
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
