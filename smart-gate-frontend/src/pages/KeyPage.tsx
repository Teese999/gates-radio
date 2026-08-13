import React, { useState, useEffect, useCallback, useRef } from 'react';
import { useApp } from '../App';
import {
  IconKey, IconRadio, IconPlus, IconPencil, IconTrash, IconCheck, IconAlert,
} from '../Icons';
import RFLearningPanel from './RFLearningPanel';
import {
  associateCapturePacket,
  LearningCapture,
  resolveLearningReception,
  SignalEvent,
} from './rfLearningCapture';

interface Key {
  code: number;
  name: string;
  enabled: boolean;
  bitLength: number;
  protocol: string;
  te: number;
  frequency: number;
  modulation: string;
  rssi: number;
  timestamp: number;
}

const FREQ_PRESETS = [
  { label: '315.00', value: 315.0 },
  { label: '390.00', value: 390.0 },
  { label: '433.92', value: 433.92 },
  { label: '434.42', value: 434.42 },
  { label: '868.35', value: 868.35 },
  { label: '915.00', value: 915.0 },
];

// Детерминированный цвет протокола: hash имени → hue.
// Одно имя протокола всегда подсвечено одинаково — легче сканировать список.
const protoHue = (p: string) => {
  let h = 0;
  for (let i = 0; i < p.length; i++) h = (h * 31 + p.charCodeAt(i)) % 360;
  return h;
};

const ProtoBadge: React.FC<{ protocol: string }> = ({ protocol }) => {
  const hue = protoHue(protocol);
  return (
    <span
      className="badge"
      style={{
        color: `hsl(${hue}, 70%, 68%)`,
        background: `hsla(${hue}, 70%, 60%, 0.13)`,
      }}
    >
      {protocol}
    </span>
  );
};

const RSSI_HISTORY_LEN = 160;

// --- Main component ---
const KeyPage: React.FC = () => {
  const { apiCall, addLog, subscribe, refreshKeyCount } = useApp();
  const [keys, setKeys] = useState<Key[]>([]);
  const [loading, setLoading] = useState(true);
  const [learning, setLearning] = useState(false);
  const [deleteTarget, setDeleteTarget] = useState<number | null>(null);
  const [editTarget, setEditTarget] = useState<number | null>(null);
  const [editName, setEditName] = useState('');
  const [signals, setSignals] = useState<SignalEvent[]>([]);
  const [rssiHistory, setRssiHistory] = useState<number[]>([]);
  const [learningStartedAt, setLearningStartedAt] = useState<number | null>(null);
  const [learningElapsed, setLearningElapsed] = useState(0);
  const [capture, setCapture] = useState<LearningCapture | null>(null);
  const [frequency, setFrequency] = useState(433.92);
  const [freqInput, setFreqInput] = useState('');
  const [changingFreq, setChangingFreq] = useState(false);
  const lastSignalRef = useRef<SignalEvent | null>(null);
  const learningRef = useRef(false);
  const keysRef = useRef<Key[]>([]);
  const successTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  // Load keys & frequency
  const loadKeys = useCallback(async () => {
    try {
      const data = await apiCall('/api/keys');
      if (Array.isArray(data)) setKeys(data);
    } catch {
      addLog('Ошибка загрузки ключей', 'error');
    } finally {
      setLoading(false);
    }
  }, [apiCall, addLog]);

  const loadFrequency = useCallback(async () => {
    try {
      const data = await apiCall('/api/frequency');
      if (data.frequency) {
        setFrequency(data.frequency);
        setFreqInput(String(data.frequency));
      }
    } catch {}
  }, [apiCall]);

  const checkStatus = useCallback(async () => {
    try {
      const data = await apiCall('/api/keys/status');
      setLearning(data.learningMode === true);
    } catch {}
  }, [apiCall]);

  useEffect(() => {
    loadKeys();
    checkStatus();
    loadFrequency();
  }, [loadKeys, checkStatus, loadFrequency]);

  useEffect(() => {
    keysRef.current = keys;
  }, [keys]);

  useEffect(() => {
    learningRef.current = learning;
    if (!learning) return;
    setLearningStartedAt(startedAt => startedAt || Date.now());
  }, [learning]);

  useEffect(() => {
    if (!learning || learningStartedAt === null) return;
    const updateElapsed = () => setLearningElapsed(Math.floor((Date.now() - learningStartedAt) / 1000));
    updateElapsed();
    const interval = setInterval(updateElapsed, 1000);
    return () => clearInterval(interval);
  }, [learning, learningStartedAt]);

  useEffect(() => () => {
    if (successTimerRef.current) clearTimeout(successTimerRef.current);
  }, []);

  const scheduleCaptureDismiss = useCallback(() => {
    if (successTimerRef.current) clearTimeout(successTimerRef.current);
    successTimerRef.current = setTimeout(() => {
      setCapture(null);
      setLearningStartedAt(null);
      setLearningElapsed(0);
    }, 4200);
  }, []);

  // WS events
  useEffect(() => {
    const unsubs = [
      subscribe('key_added', (data: any) => {
        learningRef.current = false;
        setLearning(false);
        setCapture({
          outcome: 'saved',
          signal: {
            code: typeof data.code === 'number' ? data.code : undefined,
            rssi: typeof data.rssi === 'number' ? data.rssi : lastSignalRef.current?.rssi || -70,
            snr: typeof data.snr === 'number' ? data.snr : lastSignalRef.current?.snr,
            protocol: data.protocol || lastSignalRef.current?.protocol || 'Неизвестный протокол',
            bitLength: data.bitLength || lastSignalRef.current?.bitLength || 0,
            timestamp: Date.now(),
          },
        });
        loadKeys();
        scheduleCaptureDismiss();
      }),
      subscribe('key_received', (data: any) => {
        const signal: SignalEvent = {
          code: typeof data.code === 'number' ? data.code : undefined,
          rssi: typeof data.rssi === 'number' ? data.rssi : -70,
          snr: typeof data.snr === 'number' ? data.snr : undefined,
          protocol: data.protocol || 'RAW',
          bitLength: data.bitLength || 0,
          timestamp: Date.now(),
        };
        lastSignalRef.current = signal;
        setSignals(prev => [...prev, signal].slice(-20));
        setCapture(current => associateCapturePacket(current, signal, Date.now()));
        if (learningRef.current) {
          apiCall('/api/keys/status').then(status => {
            if (!learningRef.current) return;
            const matchesKnownKey = signal.code !== undefined && keysRef.current.some(key => key.code === signal.code);
            const outcome = resolveLearningReception(status.learningMode === true, matchesKnownKey);
            if (outcome === 'continue') return;

            learningRef.current = false;
            setLearning(false);
            if (outcome === 'known') {
              setCapture({ outcome: 'known', signal });
              scheduleCaptureDismiss();
              return;
            }
            setCapture(null);
          }).catch(() => {});
        }
      }),
      subscribe('rssi', (data: any) => {
        // Real-time RSSI from CC1101 (streamed every 200ms in learning mode)
        if (typeof data.rssi === 'number') {
          setRssiHistory(prev => [...prev.slice(-(RSSI_HISTORY_LEN - 1)), data.rssi]);
        }
      }),
    ];
    return () => unsubs.forEach(fn => fn());
  }, [subscribe, loadKeys, apiCall, scheduleCaptureDismiss]);

  // Cleanup old signals
  useEffect(() => {
    const interval = setInterval(() => {
      setSignals(prev => prev.filter(s => Date.now() - s.timestamp < 10000));
    }, 2000);
    return () => clearInterval(interval);
  }, []);

  const changeFrequency = async (freq: number) => {
    setChangingFreq(true);
    try {
      const result = await apiCall('/api/frequency/set', 'POST', { frequency: freq });
      if (result.success) {
        setFrequency(freq);
        setFreqInput(String(freq));
        addLog(`Частота: ${freq} МГц`, 'success');
      } else {
        addLog(`Ошибка: ${result.error}`, 'error');
      }
    } catch {
      addLog('Ошибка смены частоты', 'error');
    } finally {
      setChangingFreq(false);
    }
  };

  const startLearning = async () => {
    try {
      await apiCall('/api/keys/learn', 'POST');
      learningRef.current = true;
      setLearning(true);
      setSignals([]);
      setRssiHistory([]);
      setCapture(null);
      setLearningStartedAt(Date.now());
      setLearningElapsed(0);
      lastSignalRef.current = null;
      addLog('Режим обучения активирован', 'info');
    } catch {
      addLog('Ошибка активации обучения', 'error');
    }
  };

  const stopLearning = async () => {
    try {
      await apiCall('/api/keys/stop', 'POST');
      learningRef.current = false;
      setLearning(false);
      setLearningStartedAt(null);
      setLearningElapsed(0);
      addLog('Режим обучения остановлен', 'warning');
    } catch {
      addLog('Ошибка остановки обучения', 'error');
    }
  };

  const toggleKey = async (code: number, enabled: boolean) => {
    try {
      await apiCall('/api/keys/update', 'PUT', { code, enabled });
      setKeys(prev => prev.map(k => k.code === code ? { ...k, enabled } : k));
    } catch {
      addLog('Ошибка обновления ключа', 'error');
    }
  };

  const deleteKey = async (code: number) => {
    try {
      await apiCall('/api/keys/delete', 'POST', { code });
      setKeys(prev => prev.filter(k => k.code !== code));
      refreshKeyCount(); // счётчик на главной обновляем из реального состояния
      addLog('Ключ удалён', 'success');
    } catch {
      addLog('Ошибка удаления ключа', 'error');
    } finally {
      setDeleteTarget(null);
    }
  };

  const renameKey = async () => {
    if (!editTarget || !editName.trim()) return;
    try {
      await apiCall('/api/keys/update', 'PUT', { code: editTarget, name: editName.trim() });
      setKeys(prev => prev.map(k => k.code === editTarget ? { ...k, name: editName.trim() } : k));
      addLog('Имя ключа обновлено', 'success');
    } catch {
      addLog('Ошибка переименования', 'error');
    } finally {
      setEditTarget(null);
      setEditName('');
    }
  };

  const commitFreqInput = () => {
    const v = parseFloat(freqInput);
    if (v >= 300 && v <= 928) changeFrequency(v);
  };

  return (
    <div>
      <div className="page-title"><IconKey size={22} /> Ключи</div>

      {/* Частота приёма */}
      <div className="section">
        <div className="section-header">
          <IconRadio size={14} />
          Частота приёма
          <span className="section-header-aux">
            <span className="badge badge--accent">{frequency} МГц</span>
          </span>
        </div>
        <div className="section-pad">
          <div className="seg" style={{ marginBottom: 8 }}>
            {FREQ_PRESETS.map(p => (
              <button
                key={p.value}
                className={`seg-btn ${frequency === p.value ? 'seg-btn--active' : ''}`}
                onClick={() => changeFrequency(p.value)}
                disabled={changingFreq}
              >
                {p.label}
              </button>
            ))}
          </div>
          <div style={{ display: 'flex', gap: 8 }}>
            <div className="igroup">
              <input
                className="input input--mono"
                type="number"
                value={freqInput}
                onChange={e => setFreqInput(e.target.value)}
                onKeyDown={e => { if (e.key === 'Enter') commitFreqInput(); }}
                placeholder="Своя частота"
                min={300} max={928} step={0.01}
                disabled={changingFreq}
                aria-label="Частота, МГц"
              />
              <span className="igroup-suffix">МГц</span>
            </div>
            <button
              className="btn btn--primary"
              onClick={commitFreqInput}
              disabled={changingFreq || !freqInput}
              aria-label="Установить частоту"
            >
              <IconCheck size={16} />
            </button>
          </div>
        </div>
      </div>

      {/* Режим обучения */}
      {!learning && !capture ? (
        <button className="btn btn--primary btn--full mb-12" onClick={startLearning} disabled={loading}>
          <IconPlus size={18} />
          Обучить новый ключ
        </button>
      ) : (
        <RFLearningPanel
          rssiHistory={rssiHistory}
          signals={signals}
          frequency={frequency}
          elapsedSeconds={learningElapsed}
          capture={capture}
          onStop={stopLearning}
        />
      )}

      {/* Список ключей */}
      {loading ? (
        <div className="section">
          <div className="empty"><div className="empty-title">Загрузка...</div></div>
        </div>
      ) : keys.length === 0 ? (
        <div className="section">
          <div className="empty">
            <div className="empty-icon"><IconKey size={24} /></div>
            <div className="empty-title">Нет сохранённых ключей</div>
            <div className="empty-sub">Нажмите «Обучить новый ключ» и нажмите кнопку на пульте рядом с устройством</div>
          </div>
        </div>
      ) : (
        <div className="section">
          <div className="section-header">
            <IconKey size={14} />
            Сохранённые ключи
            <span className="section-header-aux">
              <span className="badge badge--muted">{keys.length}</span>
            </span>
          </div>
          {keys.map(key => {
            const hue = protoHue(key.protocol);
            return (
              <div key={key.code} className="list-item" style={{ opacity: key.enabled ? 1 : 0.45 }}>
                <span
                  className="list-icon"
                  style={{ color: `hsl(${hue}, 70%, 68%)`, background: `hsla(${hue}, 70%, 60%, 0.12)` }}
                >
                  <IconKey size={18} />
                </span>
                <div className="list-item-body">
                  <div className="list-item-title">{key.name}</div>
                  <div className="list-item-sub">
                    <ProtoBadge protocol={key.protocol} />
                    <span className="list-item-meta">
                      {key.bitLength} бит · {key.frequency} МГц · {key.rssi} dBm
                    </span>
                  </div>
                </div>
                <div className="list-actions">
                  <label className="toggle" title={key.enabled ? 'Выключить ключ' : 'Включить ключ'}>
                    <input
                      type="checkbox"
                      checked={key.enabled}
                      onChange={() => toggleKey(key.code, !key.enabled)}
                      aria-label={`Ключ ${key.name}: ${key.enabled ? 'включён' : 'выключен'}`}
                    />
                    <span className="toggle-track" />
                  </label>
                  <button
                    className="icon-btn icon-btn--accent"
                    onClick={() => { setEditTarget(key.code); setEditName(key.name); }}
                    aria-label={`Переименовать ключ ${key.name}`}
                  >
                    <IconPencil size={15} />
                  </button>
                  <button
                    className="icon-btn icon-btn--danger"
                    onClick={() => setDeleteTarget(key.code)}
                    aria-label={`Удалить ключ ${key.name}`}
                  >
                    <IconTrash size={15} />
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {/* Delete modal */}
      {deleteTarget !== null && (
        <div className="modal-overlay" onClick={() => setDeleteTarget(null)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-head">
              <span className="modal-head-icon modal-head-icon--danger"><IconAlert size={18} /></span>
              <div className="modal-title">Удалить ключ?</div>
            </div>
            <div className="modal-text">
              «{keys.find(k => k.code === deleteTarget)?.name || 'Ключ'}» будет удалён безвозвратно —
              пульт перестанет открывать ворота.
            </div>
            <div className="modal-actions">
              <button className="btn btn--ghost" onClick={() => setDeleteTarget(null)}>Отмена</button>
              <button className="btn btn--danger" onClick={() => deleteKey(deleteTarget)}>
                <IconTrash size={15} />
                Удалить
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Rename modal */}
      {editTarget !== null && (
        <div className="modal-overlay" onClick={() => setEditTarget(null)}>
          <div className="modal" onClick={e => e.stopPropagation()}>
            <div className="modal-head">
              <span className="modal-head-icon"><IconPencil size={17} /></span>
              <div className="modal-title">Переименовать ключ</div>
            </div>
            <input
              className="input"
              value={editName}
              onChange={e => setEditName(e.target.value)}
              onKeyDown={e => e.key === 'Enter' && renameKey()}
              autoFocus
              placeholder="Название ключа"
              style={{ marginBottom: 16 }}
            />
            <div className="modal-actions">
              <button className="btn btn--ghost" onClick={() => setEditTarget(null)}>Отмена</button>
              <button className="btn btn--primary" onClick={renameKey} disabled={!editName.trim()}>
                Сохранить
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default KeyPage;
