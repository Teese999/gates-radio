import React, { useEffect, useMemo, useRef } from 'react';
import { describeRssi, summarizeRssi } from './rfLearningMetrics';
import { LearningCapture, SignalEvent } from './rfLearningCapture';

interface RFLearningPanelProps {
  rssiHistory: number[];
  signals: SignalEvent[];
  frequency: number;
  elapsedSeconds: number;
  capture?: LearningCapture | null;
  onStop: () => void;
}

const RSSI_MIN = -110;
const RSSI_MAX = -30;
const RSSI_HISTORY_SECONDS = 32;

const formatElapsed = (seconds: number): string => {
  const minutes = Math.floor(seconds / 60).toString().padStart(2, '0');
  const remainder = Math.floor(seconds % 60).toString().padStart(2, '0');
  return `${minutes}:${remainder}`;
};

const formatDbm = (value: number | null): string => value === null ? '—' : String(value);
const formatDelta = (value: number | null): string => value === null ? '—' : `+${value}`;

const RssiChart: React.FC<{
  history: number[];
  signals: SignalEvent[];
  current: number | null;
}> = ({ history, signals, current }) => {
  const canvasRef = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const context = canvas.getContext('2d');
    if (!context) return;

    let frame = 0;
    const draw = () => {
      const bounds = canvas.getBoundingClientRect();
      if (bounds.width === 0 || bounds.height === 0) return;

      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      canvas.width = Math.round(bounds.width * ratio);
      canvas.height = Math.round(bounds.height * ratio);
      context.setTransform(ratio, 0, 0, ratio, 0, 0);

      const width = bounds.width;
      const height = bounds.height;
      const chart = { left: 38, right: width - 14, top: 18, bottom: height - 24 };
      const plotWidth = Math.max(1, chart.right - chart.left);
      const plotHeight = Math.max(1, chart.bottom - chart.top);
      const rssiToY = (rssi: number) => {
        const clamped = Math.max(RSSI_MIN, Math.min(RSSI_MAX, rssi));
        return chart.bottom - ((clamped - RSSI_MIN) / (RSSI_MAX - RSSI_MIN)) * plotHeight;
      };

      context.clearRect(0, 0, width, height);
      context.font = '10px ui-monospace, SFMono-Regular, Menlo, monospace';
      context.textAlign = 'right';
      context.textBaseline = 'middle';

      [-110, -90, -70, -50].forEach((level) => {
        const y = rssiToY(level);
        context.strokeStyle = level === -90 ? 'rgba(123, 138, 176, 0.28)' : 'rgba(123, 138, 176, 0.12)';
        context.setLineDash(level === -90 ? [4, 5] : []);
        context.beginPath();
        context.moveTo(chart.left, y);
        context.lineTo(chart.right, y);
        context.stroke();
        context.fillStyle = 'rgba(163, 170, 191, 0.72)';
        context.fillText(String(level), chart.left - 7, y);
      });
      context.setLineDash([]);

      const samples = history.filter(Number.isFinite).slice(-160);
      if (samples.length > 0) {
        const step = plotWidth / 159;
        const startX = chart.right - (samples.length - 1) * step;

        context.beginPath();
        samples.forEach((sample, index) => {
          const x = startX + index * step;
          const y = rssiToY(sample);
          if (index === 0) context.moveTo(x, y);
          else context.lineTo(x, y);
        });
        context.lineTo(chart.right, chart.bottom);
        context.lineTo(startX, chart.bottom);
        context.closePath();
        const fill = context.createLinearGradient(0, chart.top, 0, chart.bottom);
        fill.addColorStop(0, 'rgba(79, 140, 255, 0.30)');
        fill.addColorStop(1, 'rgba(79, 140, 255, 0.015)');
        context.fillStyle = fill;
        context.fill();

        context.beginPath();
        samples.forEach((sample, index) => {
          const x = startX + index * step;
          const y = rssiToY(sample);
          if (index === 0) context.moveTo(x, y);
          else context.lineTo(x, y);
        });
        context.strokeStyle = '#5f98ff';
        context.lineWidth = 1.6;
        context.lineJoin = 'round';
        context.stroke();

        const currentY = rssiToY(samples[samples.length - 1]);
        context.fillStyle = '#eef0f6';
        context.beginPath();
        context.arc(chart.right, currentY, 2.8, 0, Math.PI * 2);
        context.fill();
      }

      const now = Date.now();
      signals.slice(-8).forEach((signal) => {
        const ageSeconds = Math.max(0, (now - signal.timestamp) / 1000);
        if (ageSeconds > RSSI_HISTORY_SECONDS) return;
        const x = chart.right - (ageSeconds / RSSI_HISTORY_SECONDS) * plotWidth;
        const y = rssiToY(signal.rssi);
        context.strokeStyle = 'rgba(52, 211, 153, 0.95)';
        context.lineWidth = 1.5;
        context.beginPath();
        context.moveTo(x, y - 6);
        context.lineTo(x, y + 6);
        context.stroke();
        context.fillStyle = '#34d399';
        context.beginPath();
        context.arc(x, y, 2.5, 0, Math.PI * 2);
        context.fill();
      });
    };

    const scheduleDraw = () => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(draw);
    };
    scheduleDraw();

    const observer = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(scheduleDraw);
    observer?.observe(canvas);
    return () => {
      cancelAnimationFrame(frame);
      observer?.disconnect();
    };
  }, [history, signals]);

  const label = current === null
    ? 'График RSSI: ожидаются данные приёмника'
    : `График RSSI, текущий уровень ${current} dBm`;

  return (
    <div className="rf-chart-shell">
      <canvas ref={canvasRef} className="rf-chart" role="img" aria-label={label}>
        {label}
      </canvas>
      <div className="rf-chart-scan" aria-hidden="true" />
      <div className="rf-chart-axis" aria-hidden="true">
        <span>32 сек</span>
        <span>сейчас</span>
      </div>
    </div>
  );
};

const RFLearningPanel: React.FC<RFLearningPanelProps> = ({
  rssiHistory,
  signals,
  frequency,
  elapsedSeconds,
  capture = null,
  onStop,
}) => {
  const summary = useMemo(() => summarizeRssi(rssiHistory), [rssiHistory]);
  const latestSignal = capture?.signal || signals[signals.length - 1] || null;
  const captured = capture !== null;
  const known = capture?.outcome === 'known';
  const primaryRssi = capture?.signal.rssi ?? summary.current;
  const captureTitle = known ? 'Пульт уже сохранён' : 'Пульт записан';
  const captureDescription = known
    ? 'Этот пульт уже есть в списке сохранённых ключей.'
    : 'Сигнал распознан и сохранён в памяти устройства.';

  return (
    <section
      className={`rf-learning-panel ${captured ? 'rf-learning-panel--captured' : ''} ${known ? 'rf-learning-panel--known' : ''}`}
      aria-label="RF-сканер обучения пульта"
    >
      <div className="rf-learning-head">
        <div className="rf-learning-title-group">
          <span className={`rf-live-indicator ${captured ? 'rf-live-indicator--captured' : ''} ${known ? 'rf-live-indicator--known' : ''}`} aria-hidden="true">
            <span />
          </span>
          <div role="status" aria-live="polite">
            <div className="rf-learning-kicker">RF-сканер</div>
            <h2>{captured ? captureTitle : 'Слушаем эфир'}</h2>
          </div>
        </div>
        <span className="rf-frequency-pill">{frequency.toFixed(2)} МГц</span>
      </div>

      <div className="rf-learning-main">
        <div className="rf-reading">
          <span className="rf-reading-label">RSSI сейчас</span>
          <div className="rf-reading-value">
            <strong>{formatDbm(primaryRssi)}</strong>
            <span>dBm</span>
          </div>
          <span className="rf-reading-quality">{describeRssi(primaryRssi)}</span>
          <p>
            {captured ? captureDescription : 'Поднесите пульт к устройству и нажмите любую кнопку.'}
          </p>
        </div>

        <RssiChart history={rssiHistory} signals={signals} current={summary.current} />
      </div>

      <div className="rf-metrics" aria-label="Метрики приёмника">
        <div className="rf-metric">
          <span>Пик</span>
          <strong>{formatDbm(summary.peak)} <small>dBm</small></strong>
        </div>
        <div className="rf-metric">
          <span>Шумовой пол</span>
          <strong>{formatDbm(summary.noiseFloor)} <small>dBm</small></strong>
        </div>
        <div className="rf-metric">
          <span>Над шумом</span>
          <strong>{formatDelta(summary.signalAboveNoise)} <small>dB</small></strong>
        </div>
        <div className="rf-metric">
          <span>Поиск</span>
          <strong>{formatElapsed(elapsedSeconds)}</strong>
        </div>
      </div>

      <div className={`rf-packet ${latestSignal ? 'rf-packet--decoded' : ''}`}>
        <div className="rf-packet-state" aria-hidden="true">
          <span /><span /><span />
        </div>
        <div className="rf-packet-copy">
          <span>{latestSignal ? 'Последний декод' : 'Декодер готов'}</span>
          <strong>{latestSignal ? latestSignal.protocol : 'Ожидаем структуру пакета'}</strong>
        </div>
        {latestSignal && (
          <div className="rf-packet-data">
            <span>{latestSignal.bitLength} бит</span>
            <span>{latestSignal.rssi} dBm</span>
            {typeof latestSignal.snr === 'number' && <span>{latestSignal.snr >= 0 ? '+' : ''}{latestSignal.snr} dB SNR</span>}
          </div>
        )}
      </div>

      {!captured && (
        <div className="rf-learning-foot">
          <span>Приём активен · данные обновляются каждые 200 мс</span>
          <button type="button" className="rf-stop-button" onClick={onStop}>Остановить</button>
        </div>
      )}
    </section>
  );
};

export default RFLearningPanel;
