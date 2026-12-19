#include "ScopeBuffer.h"
#include <cassert>
#include <cstdio>
#include <initializer_list>

using namespace Scope;
int main() {
  const Pair idle{2130,300}, on{310,550}, spike{310,660};
  Buffer b;
  for (int j=0; j<12000; ++j) assert(!b.push(j<8000?idle:on,Either));
  assert(b.event==None);
  // Один выброс не должен вызвать запуск и тогда, когда попадёт в опорную пару.
  assert(!b.push(spike,Either));
  for (int j=0;j<100;++j) assert(!b.push(on,Either));
  assert(!b.trigger && b.event==None);
  const uint32_t t=b.total;
  for (unsigned j=0;j<Buffer::Post;++j)
    assert(b.push(j<20?spike:on,Either)==(j+1==Buffer::Post));
  assert(b.trigger==t && b.event==DeltaI);
  assert(b.size()==2048 && b.total==t+512);
  for(unsigned k=0;k<b.size();++k) {
    auto p=b.samples[(b.first()+k)%Buffer::Capacity];
    assert(p.i==((k==1435 || (k>=1536 && k<1556))?660:550));
  }
  assert(b.bins()==7 && b.overview[6].hi.i==660 && b.overview[6].lo.i==550);
  for (const Mode mode:{Manual, Voltage, Current, Either}) {
    Buffer test;
    for(int j=0;j<3000;++j) assert(!test.push(on,mode));
    for(int j=0;j<2;++j) assert(!test.push({1100,550},mode));
    if (mode==Voltage || mode==Either) assert(test.event==DeltaU && test.trigger==3000);
    else assert(test.event==None);
  }
  Buffer longRun;
  for(unsigned j=0;j<Buffer::Limit;++j){
    const Pair p{uint16_t(300+j%1500),uint16_t(400+j%700)};
    assert(longRun.push(p,Manual)==(j==Buffer::Limit-1));
  }
  assert(longRun.size()==2048 && longRun.bins()==1200 && !longRun.clipped);
  assert(longRun.samples[longRun.first()].u==300+(longRun.total-2048)%1500);
  assert(longRun.overview[1199].hi.u==1799 && longRun.overview[1199].lo.u==300);
  Buffer release;
  for(int j=0;j<2400;++j) release.push(on,Either);
  for(int j=0;j<2;++j) release.push(idle,Either);
  assert(release.trigger==2400); // Снятие команды тоже видно, вывод о конце хода не делается.
  Buffer clipped;
  clipped.push({148,2500},Manual);
  assert(clipped.clipped && clipped.size()==1 && clipped.first()==0);
  printf("ADC1 · ΔI на %u, %u отсчётов, обзор 120 с, буфер %zu байт\n", t,b.size(),sizeof(b));
}
