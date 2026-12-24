# API Документация - Умные Ворота с CC1101

## Обзор
Система управления воротами с использованием CC1101 радиомодуля через библиотеку RadioLib.

---

## 🔧 Конфигурация CC1101

### Получить текущую частоту
```
GET /api/frequency
```

**Ответ:**
```json
{
  "frequency": 433.92,
  "rssi": -85
}
```

### Установить частоту
```
POST /api/frequency/set
Content-Type: application/json

{
  "frequency": 433.92
}
```

**Параметры:**
- `frequency` (float): Частота в МГц (диапазон: 300-928 МГц)

**Ответ:**
```json
{
  "success": true,
  "frequency": 433.92
}
```

### Получить конфигурацию CC1101
```
GET /api/cc1101/config
```

**Ответ:**
```json
{
  "frequency": 433.92,
  "rssi": -85,
  "status": "active"
}
```

---

## 🔑 Управление ключами

### Получить список ключей
```
GET /api/keys
```

**Ответ:**
```json
[
  {
    "code": 123456,
    "name": "Ключ 0x1E240",
    "enabled": true,
    "rawData": "1e2403ff",
    "rssi": -75,
    "frequency": 433.92,
    "protocol": "RAW/Custom",
    "modulation": "ASK/OOK",
    "timestamp": 1234567890
  }
]
```

### Активировать режим обучения
```
POST /api/keys/learn
```

**Ответ:**
```json
{
  "success": true,
  "message": "Нажмите кнопку на брелке"
}
```

### Остановить режим обучения
```
POST /api/keys/stop
```

**Ответ:**
```json
{
  "success": true,
  "message": "Режим обучения остановлен"
}
```

### Получить статус режима обучения
```
GET /api/keys/status
```

**Ответ:**
```json
{
  "learningMode": false,
  "keyCount": 5
}
```

### Удалить ключ
```
POST /api/keys/delete
Content-Type: application/json

{
  "code": 123456
}
```

**Ответ:**
```json
{
  "success": true
}
```

### Обновить настройки ключа
```
PUT /api/keys/update
Content-Type: application/json

{
  "code": 123456,
  "name": "Новое имя",
  "enabled": true
}
```

**Ответ:**
```json
{
  "success": true
}
```

---

## Управление приводом 5 В

| Запрос | Действие |
|---|---|
| `POST /api/gate/trigger` | Веб-панель передаёт JSON с полем `command`, значения `up`, `down` и `stop`. Пустое тело сохраняет пошаговую команду брелока |
| `GET /api/gate/status` | Состояние выходов UP, DOWN и LIGHT. Такое же сообщение приходит в событии WebSocket `gate_status` |
| `GET /api/gate/config` | Лимиты `openDuration` и `closeDuration` (по умолчанию по 10 с) и фиксированное `lightSeconds` (60) |
| `POST /api/gate/config` | Сохраняет пределы удержания `openDuration` и `closeDuration` в секундах от 1 до 60 |

Пример статуса после сброса с работающим таймером

```json
{"phase":"stopped","next":"open","position":null,"plannedMs":0,"lastRunMs":0,"light":false,"ready":true,"stopReason":"boot"}
```

`opening` и `closing` означают активный выход. Внешние концевики прерывают соответствующую цепь у привода. ESP32 не видит срабатывание, поэтому `position` остаётся `null`. При отключённых выходах движения поле `stopReason` принимает `boot`, `command` или `timeout`.

Начиная с v1.2.0, `plannedMs` хранит полный лимит последней команды направления на момент старта, `lastRunMs` — время удержания выхода в последней завершённой команде. Оба значения указаны в миллисекундах. Пошаговая команда при активном выходе останавливает его. После остановки кнопкой или по таймеру следующая пошаговая команда включает противоположное направление с полным лимитом. Защитная пауза после остановки составляет 500 мс.

`stop` идемпотентен. Повтор той же команды направления не продлевает движение или свет. Попытка реверса без остановки, запуск во время защитной паузы и недоступность таймера возвращают HTTP 409. Неверное тело команды возвращает 400. Автозакрытия и телефонных маршрутов в этой версии нет.

## 📡 WiFi

### Сканировать сети
```
GET /api/wifi/scan
```

**Ответ:**
```json
[
  {
    "ssid": "MyNetwork",
    "rssi": -65,
    "encryption": 1
  }
]
```

### Подключиться к сети
```
POST /api/wifi/connect
Content-Type: application/json

{
  "ssid": "MyNetwork",
  "password": "password123"
}
```

**Ответ:**
```json
{
  "success": true,
  "ip": "192.168.1.100",
  "ssid": "MyNetwork",
  "rssi": -65
}
```

---

## 🔌 WebSocket Events

### Подключение
```
ws://192.168.4.1:81
```

### События

#### Лог сообщения
```json
{
  "event": "log",
  "data": {
    "message": "Система запущена",
    "type": "success"
  }
}
```

#### Ключ принят
```json
{
  "event": "key_received",
  "data": {
    "code": 123456,
    "rawData": "1e2403ff",
    "rssi": -75,
    "snr": 10.5,
    "frequency": 433.92,
    "protocol": "RAW/Custom",
    "modulation": "ASK/OOK",
    "timestamp": 1234567890
  }
}
```

#### Ключ добавлен
```json
{
  "event": "key_added",
  "data": {
    "code": 123456,
    "name": "Ключ 0x1E240",
    "enabled": true,
    "rawData": "1e2403ff",
    "rssi": -75,
    "frequency": 433.92,
    "protocol": "RAW/Custom",
    "modulation": "ASK/OOK",
    "timestamp": 1234567890
  }
}
```

#### Статус WiFi
```json
{
  "event": "wifi_status",
  "data": {
    "status": "connected",
    "ssid": "MyNetwork",
    "rssi": -65,
    "ip": "192.168.1.100"
  }
}
```

---

## 📊 Информация о принятом ключе в Serial

При обнаружении RF ключа в Serial выводится подробная информация:

```
╔════════════════════════════════════════════════════════════╗
║           ОБНАРУЖЕН RF КЛЮЧ (CC1101)                      ║
╠════════════════════════════════════════════════════════════╣
║ Код (uint32):     123456                                   ║
║ Код (HEX):        0x1E240                                  ║
║ Raw данные:       1e2403ff                                 ║
║ Длина данных:     4                                        ║
║ Протокол:         RAW/Custom                               ║
║ Модуляция:        ASK/OOK                                  ║
║ Частота:          433.92 МГц                               ║
║ RSSI:             -75 dBm                                  ║
║ SNR:              10.50 dB                                 ║
║ Частотная ошибка: 0.15 кГц                                ║
║ Время:            1234567890 мс                            ║
╚════════════════════════════════════════════════════════════╝
```

---

## 🔧 Настройки CC1101

### Пины (по умолчанию для ESP32):
- **CS (CSN)**: GPIO5
- **GDO0**: GPIO4
- **GDO2**: GPIO2
- **SCK**: GPIO18 (SPI)
- **MISO**: GPIO19 (SPI)
- **MOSI**: GPIO23 (SPI)

### Параметры модуляции:
- **Модуляция**: ASK/OOK
- **Битрейт**: 3.79 kbps
- **Ширина полосы RX**: 58 кГц
- **Девиация частоты**: 5.2 кГц
- **Выходная мощность**: 10 dBm

### Поддерживаемые частоты:
- 300-348 МГц
- 387-464 МГц
- 779-928 МГц

**Дефолтная частота**: 433.92 МГц

