"""Сводка и маршрутные ведомости из тех же координат, что и автономная 3D-модель."""
import csv
import io
from html import escape
from layout import adjacent_bridge, length_mm, mm
from devkit_drawing import pinout_svg
from assembly import exports
from driver_drawing import direct_drivers_svg
from export_schematic import direct_parts

ORDER=('direct','hongfa','omron','afe','original')

def fmt(value, digits): return f'{value:.{digits}f}'.replace('.',',')

def cutlist(bundle):
    out=io.StringIO(); w=csv.writer(out,lineterminator='\n'); w.writerow(['layout','net','from','from_col','from_row','to','to_col','to_row','length_mm','adjacent_bridge'])
    for key in ORDER:
        m=bundle['variants'][key]; pads={(c['ref'],p['id']):p['hole'] for c in m['components'] for p in c['pins']}
        for net,n in m['nets'].items():
            for path in n['paths']:
                a,b=(tuple(e) for e in path['ends']); w.writerow([key,net,'.'.join(a),*pads[a],'.'.join(b),*pads[b],f'{length_mm(path):.3f}',int(adjacent_bridge(path))])
    return out.getvalue()

def drawings(bundle):
    a=['<svg xmlns="http://www.w3.org/2000/svg" width="1080" height="998" viewBox="0 0 1080 998" role="img" aria-labelledby="title desc">',
       '<title id="title">Компоновка контроллера ворот 5 В</title><desc id="desc">Основная плата и четыре архивных варианта. В каждой паре слева компоненты, справа изолированные перемычки со стороны пайки.</desc>',
       '<style>text{font-family:system-ui,sans-serif;fill:#183b38}.small{font-size:13px;fill:#506864}.value{font-weight:700;font-size:19px}.ref{fill:#fff;text-anchor:middle;dominant-baseline:central;font:700 3px monospace}</style>',
       '<rect width="1080" height="998" fill="#eff5f1"/><text x="28" y="42" font-size="29" font-weight="700">Где короче перемычки</text>',
       '<text x="29" y="68" class="small">ESP32 DevKit V1 · 30 выводов · плата 100 × 70 мм · длина перемычек без монтажного запаса</text>']
    colors={'esp':'#304a56','radio':'#516f68','terminal':'#32765a','header':'#66766e','relay':'#e7bd77','npn':'#20262b','mos':'#567b9b','diode':'#37474b','res':'#af8e64','empty':'#dae4dc','electro':'#586873','ceramic':'#be9866'}
    netcolors={'power':'#d48211','return':'#9eacb4','radio':'#3294b6','drive':'#a05d84','sense':'#8479c1'}
    for i,k in enumerate(ORDER):
        x=24+((i+1)%2)*526 if i else 24;y=87+((i+1)//2)*294;m=bundle['variants'][k];v=m['metrics']; diff=(bundle['variants']['original']['metrics']['total_mm']-v['total_mm'])/10
        a.extend([f'<g transform="translate({x} {y})"><rect x="0.5" y="0.5" width="507" height="280" rx="13" fill="#fff" stroke="#c5d5cd"/>',
                  f'<text x="18" y="33" font-weight="650" font-size="20">{escape(m["title"])}</text>',
                  f'<text x="489" y="33" text-anchor="end" class="value">{fmt(v["total_mm"]/1000,2)} м</text>',
                  '<text x="18" y="58" class="small">Компоненты · сверху</text><text x="267" y="58" class="small">Перемычки · снизу, зеркально</text>'])
        for bottom in (False,True):
            a.append(f'<g transform="translate({267 if bottom else 18} 71) scale(2.2)"><rect width="100" height="70" rx="2" fill="{("#e9eee8" if bottom else "#386655")}"/>')
            for x0,y0 in m['board']['mounts']:a.append(f'<circle cx="{x0}" cy="{y0}" r="1.7" fill="white" stroke="#96aa9a" stroke-width=".4"/>')
            if bottom:
                for name,n in m['nets'].items():
                    for w in n['paths']:
                        pts=[mm([1+u/2,1+v/2]) for u,v,h in w['points']]; pts=[(100-u,v) for u,v in pts]
                        path=' '.join(f'{u:.2f},{v:.2f}' for u,v in pts);color=netcolors[n['group']]
                        a.append(f'<polyline points="{path}" fill="none" stroke="{color}" stroke-width=".59" opacity=".91"><title>{escape(name)}</title></polyline>')
                        for px,py in (pts[0],pts[-1]):a.append(f'<circle cx="{px:.2f}" cy="{py:.2f}" r=".53" fill="{color}"/>')
            else:
                for c in m['components']:
                    cx,cy=c['center'];w,d,_=c.get('bounds',c['size']);ref=c['ref'];kind=c['kind']
                    if kind=='npn':
                        w0,d0=(v/2 for v in c['size'][:2])
                        a.append(f'<path transform="translate({cx:.2f} {cy:.2f}) rotate({90*c.get("turn",0)})" d="M {-w0} 0 A {w0} {d0} 0 0 1 {w0} 0 L {w0*.81} {d0} H {-w0*.81} Z" fill="{colors[kind]}" stroke="#d5ded2" stroke-width=".16"><title>{ref} · BC337 · TO-92</title></path>')
                    else:
                        a.append(f'<rect x="{cx-w/2:.2f}" y="{cy-d/2:.2f}" width="{w:.2f}" height="{d:.2f}" fill="{colors[kind]}" rx=".5" stroke="#d5ded2" stroke-width=".16"><title>{escape(ref+" · "+c["value"])}</title></rect>')
                    if kind in ('esp','radio','terminal','relay','npn','mos'):
                        label=ref if kind!='esp' else 'ESP32'; lab='CC1101' if kind=='radio' else label
                        a.append(f'<text x="{cx:.2f}" y="{cy:.2f}" class="ref" style="fill:{"#503815" if kind=="relay" else "white"}">{lab}</text>')
            a.append('</g>')
        a.append(f'<text x="18" y="250" class="small">Длиннее 5 см — {v["over50"]} из {v["count"]} · самая длинная — {fmt(v["max_mm"]/10,1)} см</text>')
        note=('Требует своего рисунка отверстий под реле.' if k=='afe' else 'Исходная расстановка для сравнения.' if k=='original' else f'Экономия {fmt(diff,1)} см относительно исходной платы.')
        a.append(f'<text x="18" y="269" class="small">{note}</text></g>')
    a.append('''<g transform="translate(550 87)"><rect width="507" height="280" rx="13" fill="#163e37"/>
<g style="font-size:16px"><text x="26" y="46" style="fill:#9ee3c9;font-weight:650">ДЛЯ СБОРКИ · РЕВИЗИЯ F2</text>
<text x="26" y="89" style="fill:white;font-size:26px;font-weight:700">Три выхода без реле</text>
<text x="26" y="132" style="fill:white">Q1, Q2 и Q3 замыкают UP, DOWN и LIGHT на GND.</text>
<text x="26" y="161" style="fill:white">На плате направление выбирает прошивка F.</text>
<text x="26" y="190" style="fill:white">Вверх GPIO4　·　Вниз GPIO2　·　Свет GPIO12.</text>
<text x="26" y="217" style="fill:white">C1 · 100 мкФ у J1　/　C3 · 100 нФ у CC1101.</text>
<text x="26" y="251" style="fill:#9ee3c9">Ниже — четыре прежних варианта с реле.</text></g></g>''')
    a.append('<text x="28" y="985"  class="small">Клеммы J1 и J2 остаются на передней кромке. Точные цепи, номера выводов и длины доступны в 3D и в таблице перемычек.</text></svg>');return '\n'.join(a)+'\n'

def comparison(bundle):
    rows=[]; ms=bundle['variants']; winner=ms[bundle['default']]
    for k in ORDER:
        m=ms[k];v=m['metrics'];rows.append(f'| {m["title"]} | {fmt(v["total_mm"]/1000,3)} м | {fmt(v["max_mm"]/10,1)} см | {v["over50"]} | {v["adjacent"]} |')
    counts=', '.join(f'{ms[k]["title"]} — {ms[k]["trials"]}' for k in ('direct','omron','hongfa','afe'))
    return f'''# Сравнение компоновок платы 5 В

**Для сборки — [монтажный лист без реле](assembly.html)** · [PDF для печати](assembly.pdf) · [Схема KiCad](../gate-5v-direct.kicad_sch). Вариант direct открывается первым в 3D. В ревизии F2 используются GPIO4, GPIO2 и GPIO12, три BC337-40 и три резистора по 330 Ом. Выбор направления и паузу 500 мс после остановки обеспечивает прошивка. Внешние +5 В идут на VIN, CC1101 питается от 3V3. В четырёх прежних вариантах движение включали реле, свет — AO3400A. Архивные варианты сохранили свои GPIO25/26/27 и несовместимы с прошивкой F.

![Сравнение размещения деталей и проводов с двух сторон платы](comparison.svg)

| Компоновка | Всего провода | Самая длинная перемычка | Длиннее 5 см | Между соседними площадками¹ |
|---|---:|---:|---:|---:|
{chr(10).join(rows)}

¹ Для сравнения в таблице учтены все соединения с резервом датчика. У direct их {winner['metrics']['count']}, у каждой релейной платы {ms['omron']['metrics']['count']}. Число перемычек для основной сборки direct в 3D и на монтажном листе — {bundle['working']['metrics']['count']} ({fmt(bundle['working']['metrics']['total_mm']/1000,3)} м). Семь перемычек резерва можно отложить без разрыва питания радио. В последнем столбце указаны короткие прямые перемычки на один шаг 2,54 мм без обходов. На плате с изолированными площадками их удобно сделать обрезком вывода детали. Число электрических соединений при этом сохраняется.

[Открыть 3D-модель](index.html) · [Скачать ведомость перемычек CSV](jumpers.csv). В 3D выберите деталь и нажмите **Снизу**. В CSV `from_col`, `from_row`, `to_col` и `to_row` задают столбец и ряд от 1, отсчёт слева сверху **при взгляде со стороны компонентов**. Вид со стороны пайки зеркальный. В поле layout выберите direct для текущей платы. Длины в мм округлены до 0,001 мм для воспроизводимости расчёта. Это расчётная геометрия, для нарезки нужен запас на изгиб, зачистку и пайку. Внешний жгут не входит в итог.

Строка «Исходная» сохраняет прежние места реле Omron и остальных периферийных деталей. В неё также установлен 30-контактный DevKit, и её перемычки заново проведены с теми же правилами, что и у остальных вариантов.

## Что менялось при поиске

ESP32 закреплён разъёмом USB налево. Радиомодуль можно двигать вдоль правой кромки, сохраняя выход SMA наружу. В компоновке direct все BC337-40 обращены плоской гранью к J1/J2, три резистора закреплены в ряд напротив баз. В F2 оставлены C1 у J1 и C3 у гребёнки CC1101. Оба вывода C3 находятся в двух шагах сетки от контактов питания радио. От U1.B2 до U2.GND идёт отдельный провод. Контролировались пересечения корпусов, доступ к монтажным отверстиям и свободные площадки. Для всех пяти раскладок использован общий алгоритм с ограничениями для каждой схемы. Перемычки обходят чужие площадки. В местах пересечения используются разные высоты. Провода могут соприкасаться только в общей точке пайки.

При закреплённых выходных каскадах direct и свободном размещении реле в прежних вариантах для каждой оптимизируемой раскладки выполнено {ms['omron']['seeds']} запусков поиска со смещением и поворотом компонентов. Полностью разведённые расстановки, прошедшие проверку, распределились так — {counts}. Для каждого корпуса выбрана наименьшая общая длина среди найденных вариантов. Глобальный минимум не доказан. Формула длины учитывает горизонтальные участки, переходы по высоте и подход к двум площадкам.

## Архивные варианты с реле

- **Omron G5V-2-H1 DC5.** Номера выводов совпадают со [схемой Omron в KiCad](../gate-5v.kicad_sch). [Габариты и контакты Omron, с. 4](https://omronfs.omron.com/en_US/ecb/products/pdf/en-g5v2.pdf#page=4).
- **Hongfa HFD3/5.** Показано моностабильное выводное исполнение 2Z с двумя переключающими группами. В [схеме Hongfa в KiCad](../gate-5v-hongfa.kicad_sch) и в модели плюс катушки на выводе 1, коллектор BC337 — на 12. Для первой группы COM/NC/NO — 4/3/5, для второй — 9/10/8. У исполнения 2H другая контактная схема. [Размеры и распиновка Hongfa, с. 5–6](https://source.hongfa.com/Uploads/Product/PDF/HFD3_en.pdf#page=5).
- **AFE BPM2-SS-205L.** Сравнивается модель на **5 В**. У BPM2-SS-212L из карточки Ozon катушка на **12 В**. Для AFE показана плата тех же габаритов с изменёнными отверстиями реле. Между колонками 15,2 / 5 / 5 мм, между рядами 7,6 мм, контактные выводы имеют сечение 1 × 0,3 мм. Это не готовая посадка на обычной сетке 2,54 мм. В паспорте нет номеров выводов, в ведомости даны условные обозначения A1/A2, COM, NC, NO. [Чертёж и расшифровка AFE, с. 2](https://afe-relay.com/file/pdf/afe%20relay/datasheet/AFE%20BPM2%20Relay%20Specification.pdf#page=2).

Корпуса DevKit, радиоплаты, клемм и переходника Q3 нужно сверить со своими деталями. На Q1/Q2 плоская сторона BC337 задаёт порядок C–B–E. Перед подключением привода на отключённых от него выходах прозвоните пары контактов в покое и при включении каждой катушки. Проверьте, что при двух одновременно включённых катушках ни UP, ни DOWN не соединены с GND. Макет физически не собирался.
'''

def write_reports(bundle,root):
    for name,value in exports(bundle['variants']['direct'],direct_drivers_svg(direct_parts)).items():
        (root/name).write_text(value,encoding='utf-8')
    for name,value in [('jumpers.csv',cutlist(bundle)),('comparison.svg',drawings(bundle)),('comparison.md',comparison(bundle)),('esp32-30pin.svg',pinout_svg())]:
        (root/name).write_text(value,encoding='utf-8')
