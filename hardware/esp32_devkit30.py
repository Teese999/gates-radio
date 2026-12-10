"""U1 в ревизии 5 В. Вид сверху, USB-C слева, номера каждого ряда идут от USB."""
NAME = 'ESP32 DevKit V1 30P · CP2102 USB-C'
BODY_MM = (51.0, 28.0)         # Номинал платы этого типа, экземпляр не измерен.
PIN_PITCH_MM = 2.54
ROW_SPAN_MM = 25.40            # Рабочее допущение для гнёзд. Проверить на своей плате.
# Надписи на плате. Ряд A сверху, B снизу при USB слева.
ROWS = {
    'A': 'VIN GND D13 D12 D14 D27 D26 D25 D33 D32 D35 D34 VN VP EN'.split(),
    'B': '3V3 GND D15 D2 D4 RX2 TX2 D5 D18 D19 D21 RX0 TX0 D22 D23'.split(),
}
NET_BY_MARK = {
    'VIN': '+5V', '3V3': '+3V3', 'GND': 'GND',
    'D25': 'UP_EN', 'D26': 'DOWN_EN', 'D27': 'LIGHT_EN', 'D32': 'FB_A', 'D33': 'FB_B',
    'D21': 'RF_CSN', 'D19': 'RF_GDO0', 'D23': 'RF_GDO2', 'D18': 'RF_SCK',
    'D5': 'RF_MISO', 'D22': 'RF_MOSI',
}

def function(mark):
    return 'IO'+mark[1:] if mark.startswith('D') and mark[1:].isdigit() else mark

PINS = [(f'{row}{i}', function(mark), NET_BY_MARK.get(mark))
        for row, marks in ROWS.items() for i, mark in enumerate(marks, 1)]
