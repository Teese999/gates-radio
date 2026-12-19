export interface Status {
  state: 'idle' | 'starting' | 'recording' | 'armed' | 'ready' | 'failed';
  id: number;
  rate: number;
  total: number;
  mode: number;
  size: number;
  bin: number;
  trigger: number;
  event: number;
  clipped: boolean;
  error?: string;
  uMv?: number;
  iMv?: number;
}
export interface Sample {
  time: number;
  u: number;
  i: number;
  uMax: number;
  iMax: number;
}
export interface Trace { detail: Sample[]; overview: Sample[] }

// GPIO32 — 22 кОм к линии, 15 кОм к GND, 100 кОм к 3V3.
// GPIO33 — INA181A2, шунт 1 Ом, номинальное смещение 300 мВ.
export const volts = (mv: number) => (403 * mv - 33 * 3300) / 150000;
export const milliamps = (mv: number) => (mv - 300) / 50;

export function decode(s: Status, bytes: ArrayBuffer): Trace {
  const count = Math.ceil(s.total / s.bin);
  if (!s.size || s.size > s.total || bytes.byteLength !== s.size*4 + count*8) {
    throw Error('Запись получена не полностью. Загрузите её ещё раз.');
  }
  const view = new DataView(bytes);
  let offset = 0;
  function read() {
    const value = view.getUint16(offset, true);
    offset += 2;
    return value;
  }
  function point(index: number, range: boolean) {
    const u = volts(read()), i = milliamps(read());
    return { time: index*1000/s.rate, u, i, uMax: range ? volts(read()) : u, iMax: range ? milliamps(read()) : i };
  }
  return {
    detail: Array.from({length: s.size}, (_, i) => point(s.total-s.size+i, false)),
    overview: Array.from({length: count}, (_, i) => point(i*s.bin, true))
  };
}

export function asCsv(trace: Trace) {
  const rows = ['series,time_ms,U_min_V,I_min_mA,U_max_V,I_max_mA'];
  for (const series of ['detail','overview'] as const) {
    for (const p of trace[series]) {
      rows.push([series,p.time.toFixed(3),p.u.toFixed(4),p.i.toFixed(2),p.uMax.toFixed(4),p.iMax.toFixed(2)].join(','));
    }
  }
  return rows.join('\n');
}
