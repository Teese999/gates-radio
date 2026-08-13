import { describe, expect, test } from '@jest/globals';
import { describeRssi, summarizeRssi } from './rfLearningMetrics';

describe('summarizeRssi', () => {
  test('returns an empty summary before the first receiver sample', () => {
    expect(summarizeRssi([])).toEqual({
      current: null,
      peak: null,
      noiseFloor: null,
      signalAboveNoise: null,
    });
  });

  test('keeps a burst out of the estimated noise floor', () => {
    const summary = summarizeRssi([-98, -97, -99, -96, -98, -61, -57]);

    expect(summary.current).toBe(-57);
    expect(summary.peak).toBe(-57);
    expect(summary.noiseFloor).toBe(-98);
    expect(summary.signalAboveNoise).toBe(41);
  });

  test('ignores invalid receiver samples', () => {
    const summary = summarizeRssi([-91, Number.NaN, Number.POSITIVE_INFINITY, -72]);

    expect(summary.current).toBe(-72);
    expect(summary.peak).toBe(-72);
    expect(summary.noiseFloor).toBe(-91);
  });
});

describe('describeRssi', () => {
  test.each([
    [null, 'Нет данных'],
    [-96, 'Фоновый шум'],
    [-84, 'Слабый сигнал'],
    [-69, 'Уверенный сигнал'],
    [-51, 'Сильный сигнал'],
  ])('describes %s dBm as %s', (rssi, label) => {
    expect(describeRssi(rssi)).toBe(label);
  });
});
