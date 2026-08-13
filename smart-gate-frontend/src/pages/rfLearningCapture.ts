export interface SignalEvent {
  code?: number;
  rssi: number;
  snr?: number;
  protocol: string;
  bitLength: number;
  timestamp: number;
}

export interface LearningCapture {
  outcome: 'saved' | 'known';
  signal: SignalEvent;
}

export type LearningReception = 'continue' | 'known' | 'stopped';

const CAPTURE_ASSOCIATION_WINDOW_MS = 750;

export const associateCapturePacket = (
  capture: LearningCapture | null,
  packet: SignalEvent,
  now: number,
): LearningCapture | null => {
  if (!capture || capture.outcome !== 'saved') return capture;
  if (!capture.signal.code || capture.signal.code !== packet.code) return capture;
  if (now - capture.signal.timestamp > CAPTURE_ASSOCIATION_WINDOW_MS) return capture;

  return { ...capture, signal: packet };
};

export const resolveLearningReception = (
  firmwareStillLearning: boolean,
  matchesKnownKey: boolean,
): LearningReception => {
  if (firmwareStillLearning) return 'continue';
  return matchesKnownKey ? 'known' : 'stopped';
};
