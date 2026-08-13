export interface RssiSummary {
  current: number | null;
  peak: number | null;
  noiseFloor: number | null;
  signalAboveNoise: number | null;
}

export const summarizeRssi = (history: number[]): RssiSummary => {
  const samples = history.filter(Number.isFinite);
  if (samples.length === 0) {
    return { current: null, peak: null, noiseFloor: null, signalAboveNoise: null };
  }

  const sorted = [...samples].sort((a, b) => a - b);
  const noiseFloorIndex = Math.floor((sorted.length - 1) * 0.3);
  const noiseFloor = sorted[noiseFloorIndex];
  const current = samples[samples.length - 1];
  const peak = sorted[sorted.length - 1];

  return {
    current,
    peak,
    noiseFloor,
    signalAboveNoise: peak - noiseFloor,
  };
};

export const describeRssi = (rssi: number | null): string => {
  if (rssi === null) return 'Нет данных';
  if (rssi >= -60) return 'Сильный сигнал';
  if (rssi >= -75) return 'Уверенный сигнал';
  if (rssi >= -90) return 'Слабый сигнал';
  return 'Фоновый шум';
};
