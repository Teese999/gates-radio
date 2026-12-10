#!/bin/bash
# Формирование OTA-файлов: прошивка и образ SPIFFS (веб-интерфейс).
# Результат складывается в ota/ с датой в имени — эти файлы заливаются
# через страницу «Настройки → Обновление ПО» без провода.
set -e
cd "$(dirname "$0")"

STAMP=$(date +%Y-%m-%d_%H%M)
mkdir -p ota

echo "🔨 Сборка прошивки..."
platformio run
cp .pio/build/esp32dev/firmware.bin "ota/gate-5v-firmware-$STAMP.bin"

echo "⚛️  Сборка веб-интерфейса..."
(cd smart-gate-frontend && npm run build)
echo "📦 Сборка образа SPIFFS..."
platformio run --target buildfs
cp .pio/build/esp32dev/spiffs.bin "ota/gate-5v-spiffs-$STAMP.bin"

echo ""
echo "✅ Готово:"
echo "   ota/gate-5v-firmware-$STAMP.bin  → «Настройки → Обновление ПО → Прошивка»"
echo "   ota/gate-5v-spiffs-$STAMP.bin    → «Настройки → Обновление ПО → Веб-интерфейс»"
