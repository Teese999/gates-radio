import { describe, expect, test } from '@jest/globals';
import {
  associateCapturePacket,
  resolveLearningReception,
  LearningCapture,
  SignalEvent,
} from './rfLearningCapture';

const savedCapture: LearningCapture = {
  outcome: 'saved',
  signal: {
    code: 16614699,
    rssi: -55,
    protocol: 'CAME',
    bitLength: 24,
    timestamp: 1000,
  },
};

const packet = (overrides: Partial<SignalEvent> = {}): SignalEvent => ({
  code: 16614699,
  rssi: -56,
  snr: 13,
  protocol: 'CAME',
  bitLength: 24,
  timestamp: 1060,
  ...overrides,
});

describe('associateCapturePacket', () => {
  test('adds SNR from the matching follow-up packet', () => {
    expect(associateCapturePacket(savedCapture, packet(), 1060)?.signal.snr).toBe(13);
  });

  test('does not replace confirmation with another remote', () => {
    expect(associateCapturePacket(savedCapture, packet({ code: 999 }), 1060)).toEqual(savedCapture);
  });

  test('does not merge a stale packet with the same code', () => {
    expect(associateCapturePacket(savedCapture, packet({ timestamp: 1900 }), 1900)).toEqual(savedCapture);
  });
});

describe('resolveLearningReception', () => {
  test('continues scanning while firmware remains in learning mode', () => {
    expect(resolveLearningReception(true, false)).toBe('continue');
  });

  test('reports an existing remote only after firmware leaves learning mode', () => {
    expect(resolveLearningReception(false, true)).toBe('known');
  });

  test('never treats key_received alone as a successful save', () => {
    expect(resolveLearningReception(false, false)).toBe('stopped');
  });
});
