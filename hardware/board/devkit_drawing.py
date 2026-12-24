"""Памятка для монтажа. Номера и цепи берутся из описания U1."""
from html import escape
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from esp32_devkit30 import NET_BY_MARK, ROWS


def pinout_svg(perf80=None):
    if perf80:
        pins=next(c['pins'] for c in perf80['components'] if c['ref']=='U1')
        pads={p['id']:p for p in pins}
        version='прошивка P80 · 60 × 80 мм'
        rows='Ряд 3 сверху, ряд 13 снизу.'
        legend='Над выводом указан адрес отверстия, под ним цепь. Прочерк означает, что перемычка не нужна.'
        power='C3 (VIN) — вход 5 В. C13 (3V3) — питание CC1101. Шина GND идёт к D13. На D3 оставьте GND без перемычки.'
    else:
        version='ревизия F3'
        rows='Ряд A сверху от VIN до EN, ряд B снизу от 3V3 до D23.'
        legend='Отсчёт в каждом ряду — от USB-C к антенне. Под надписью вывода указана цепь блока ворот.'
        power='A1 (VIN) — вход +5 В. B1 (3V3) — выход питания CC1101. A2 и B2 — общий минус.'
    out=[f'''<svg xmlns="http://www.w3.org/2000/svg" width="1060" height="394" viewBox="0 0 1060 394" role="img" aria-labelledby="title desc">
<title id="title">ESP32 DevKit V1 · 30 выводов · {version}</title><desc id="desc">Вид со стороны компонентов. USB-C слева, антенна справа. {rows} У каждого вывода подписана цепь проекта.</desc>
'''
         '''<style>text{font-family:system-ui,sans-serif;fill:#173b35}.pin,.net,.id{text-anchor:middle;font-family:ui-monospace,monospace}.pin{font-size:15px;font-weight:700}.net,.id{font-size:10px}.id{fill:#63776f} .white{fill:#e2eee7;font-weight:600}.sub{fill:#4b675c;font-size:15px}</style>
'''
         f'''<rect width="1060" height="394" rx="12" fill="#eff5f1"/><text x="28" y="39" font-size="26" font-weight="680">ESP32 DevKit V1 · 30 выводов · {version}</text><text x="28" y="66" class="sub">Вид сверху. {legend}</text>
<rect x="55" y="142" width="953" height="101" rx="12" fill="#325d50"/><rect x="35" y="173" width="69" height="41" rx="13" fill="#c0ced0"/><rect x="36" y="181" width="9" height="25" rx="4" fill="#25434a"/>
<text x="115" y="200" class="white">USB-C</text><rect x="256" y="170" width="90" height="47" rx="4" fill="#283b3c"/><text x="271" y="199" class="white">CP2102</text>
<rect x="566" y="158" width="214" height="68" rx="5" fill="#abc0b9"/><text x="606" y="198" font-size="17" font-weight="650">ESP-WROOM-32</text>
<path d="M811 175h14v34h16v-34h15v34h16v-34h16v34h16v-34h18" fill="none" stroke="#d8ac5a" stroke-width="4"/><text x="935" y="198" class="white" font-size="12">ANT</text>''']
    for row,marks in ROWS.items():
        top=row=='A'; base=83 if top else 256; pad_y=152 if top else 234
        row_label=('3' if top else '13') if perf80 else row
        align=' text-anchor="end"' if perf80 else ''
        out.append(f'<text x="28" y="{base+32}" font-size="18" font-weight="700"{align}>{row_label}</text>')
        for i,mark in enumerate(marks,1):
            label=f'{row}{i}'
            net=NET_BY_MARK.get(mark)
            if perf80:
                pin=pads[label]
                label=pin['address']
                net=pin['net']
            x=68+(i-1)*65.8; text=net or '—';color=('#edc169' if net=='+5V' else '#c2da9a' if net=='+3V3' else '#a7b6ba' if net=='GND' else '#afd4e1' if net and net.startswith('RF_') else '#dac8e8' if net and net.startswith('FB_') else '#a8cfb4' if net else '#dfe9e3')
            out.extend([f'<rect x="{x-28:.1f}" y="{base}" width="56" height="47" rx="5" fill="{color}"/>',
                        f'<text class="id" x="{x:.1f}" y="{base+11}">{label}</text><text class="pin" x="{x:.1f}" y="{base+28}">{mark}</text><text class="net" x="{x:.1f}" y="{base+41}">{escape(text)}</text>',
                        f'<circle cx="{x:.1f}" cy="{pad_y}" r="4" fill="#e2ac5d"/>'])
    out.append(f'''<text x="28" y="341" font-size="15" font-weight="650">{power}</text>
<text x="28" y="368" class="sub">Шаг 2,54 мм. Между осями рядов в модели 25,4 мм. До пайки примерьте свой модуль. Рисунок без масштаба.</text></svg>''')
    return '\n'.join(out)+'\n'
