import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { describe, expect, test } from '@jest/globals';
import RFLearningPanel from './RFLearningPanel';
import { SignalEvent } from './rfLearningCapture';

const decodedSignal: SignalEvent = {
  rssi: -57,
  snr: 12,
  protocol: 'CAME',
  bitLength: 24,
  timestamp: 1_723_000_000,
};

describe('RFLearningPanel', () => {
  test('exposes real receiver metrics and the latest decoded packet as text', () => {
    const markup = renderToStaticMarkup(
      <RFLearningPanel
        rssiHistory={[-98, -97, -99, -96, -57]}
        signals={[decodedSignal]}
        frequency={433.92}
        elapsedSeconds={12}
        onStop={() => {}}
      />
    );

    expect(markup).toContain('RF-сканер');
    expect(markup).toContain('433.92 МГц');
    expect(markup).toContain('-57');
    expect(markup).toContain('-98');
    expect(markup).toContain('+41');
    expect(markup).toContain('00:12');
    expect(markup).toContain('CAME');
    expect(markup).toContain('24 бит');
    expect(markup).toContain('+12 dB');
  });

  test('announces a captured remote instead of continuing the scanning copy', () => {
    const markup = renderToStaticMarkup(
      <RFLearningPanel
        rssiHistory={[-96, -57]}
        signals={[decodedSignal]}
        frequency={433.92}
        elapsedSeconds={3}
        capture={{ outcome: 'saved', signal: decodedSignal }}
        onStop={() => {}}
      />
    );

    expect(markup).toContain('Пульт записан');
    expect(markup).toContain('CAME');
    expect(markup).not.toContain('Нажмите кнопку на пульте');
  });

  test('does not claim that an already known remote was saved again', () => {
    const markup = renderToStaticMarkup(
      <RFLearningPanel
        rssiHistory={[-96, -57]}
        signals={[decodedSignal]}
        frequency={433.92}
        elapsedSeconds={3}
        capture={{ outcome: 'known', signal: decodedSignal }}
        onStop={() => {}}
      />
    );

    expect(markup).toContain('Пульт уже сохранён');
    expect(markup).toContain('уже есть в списке');
    expect(markup).not.toContain('Пульт записан');
  });

  test('does not announce the entire 5 Hz metric stream as a live region', () => {
    const markup = renderToStaticMarkup(
      <RFLearningPanel
        rssiHistory={[-96, -82]}
        signals={[]}
        frequency={433.92}
        elapsedSeconds={1}
        onStop={() => {}}
      />
    );
    const panelOpeningTag = markup.match(/<section[^>]+>/)?.[0];

    expect(panelOpeningTag).toBeDefined();
    expect(panelOpeningTag).not.toContain('aria-live');
    expect(markup).toContain('role="status"');
  });
});
