"""Монтажная схема двух ключей реле. Номиналы и имена деталей берутся из электрической схемы."""
from html import escape


def relay_drivers_svg(parts):
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" width="800" height="312" viewBox="0 0 800 312" role="img" aria-labelledby="title desc">
<title id="title">Два ключа реле на BC337</title>
<desc id="desc">Коллектор каждого BC337 замыкает катушку на минус. GPIO управляет базой через 330 Ом, между базой и эмиттером стоит 47 кОм. У каждого реле диод катодом к +5 В.</desc>
<style>text{font-family:system-ui,sans-serif;fill:#173c36;font-size:13px}.channel{font-size:18px;font-weight:700}.name{font-weight:650}.note{font-size:12px;fill:#45655f}.wire,.symbol{fill:none;stroke:#375a55;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}.symbol{stroke:#153f38}.node{fill:#153f38}.component{fill:#fff;stroke:#153f38;stroke-width:2}</style>
<defs><g id="circuit">
<path class="wire" d="M12 146H54 M94 146H191 M130 146V177 M130 207V231H219 M219 178V239 M219 116V91H295V76 M295 59V32H219V44"/>
<rect class="component" x="54" y="139" width="40" height="14"/><rect class="component" x="123" y="177" width="14" height="30"/>
<path class="symbol" d="M219 44c14 0 14 12 0 12c14 0 14 12 0 12c14 0 14 12 0 12v11 M285 59h20 M295 60l-9 16h18z"/>
<circle class="symbol" cx="203" cy="146" r="29"/><path class="symbol" d="M191 129v34 M191 137l28-21 M191 155l28 23"/>
<path class="node" d="M217 176l-12-4 5-6z"/><path class="symbol" d="M207 239h24m-20 5h16m-12 5h8"/>
<circle class="node" cx="130" cy="146" r="3"/><circle class="node" cx="219" cy="91" r="3"/><circle class="node" cx="219" cy="231" r="3"/>
<text x="215" y="24" class="name">+5 В</text><text x="185" y="111" class="note">1 · C</text><text x="145" y="138" class="note">2 · B</text><text x="228" y="185" class="note">3 · E</text><text x="242" y="246" class="name">GND</text>
</g></defs>
<rect width="800" height="312" rx="12" fill="#eff5f1"/>''']
    gpio_by_net = {net:mark for _,mark,net in parts['U1'][3] if net}
    for i, (direction, x) in enumerate((("Вверх",10), ("Вниз",405)), 1):
        gpio = gpio_by_net[parts[f'R{i}'][3][0][2]]
        labels = {ref: escape(parts[ref][0]).replace("kΩ","кОм").replace("Ω","Ом") for ref in (f"R{i}",f"R{i+3}",f"Q{i}",f"D{i}")}
        svg.append(f'''<g transform="translate({x} 12)">
<rect width="385" height="269" rx="9" fill="#fff" stroke="#bfd3cb"/><text x="13" y="26" class="channel">{direction} · K{i}</text>
<use href="#circuit"/><text x="10" y="129" class="name">{gpio}</text><text x="53" y="129" class="note">R{i} · {labels[f"R{i}"]}</text>
<text x="116" y="196" text-anchor="end" class="note">R{i+3} · {labels[f"R{i+3}"]}</text><text x="209" y="68" text-anchor="end" class="name">K{i}</text>
<text x="311" y="65" class="name">D{i}</text><text x="311" y="83" class="note">{labels[f"D{i}"]}</text><text x="245" y="151" class="name">Q{i} · {labels[f"Q{i}"]}</text>
</g>''')
    svg.append('<text x="23" y="301" class="note">Полоса на корпусах D1 и D2 обращена к +5 В. Плоской гранью BC337 к себе, ножками вниз — C, B, E слева направо.</text></svg>')
    return "\n".join(svg)+"\n"


def direct_drivers_svg(parts):
    """Три канала с открытым коллектором. Кружки на проводах обозначают соединение."""
    gpio = {net: mark for _, mark, net in parts['U1'][3] if net}
    sockets = {net: num for num, _, net in parts['U1'][3] if net}
    perf80 = 'J5' in parts
    block = 'J5' if perf80 else 'J2'
    terminal = {net: f'{block}.{num}' for num, _, net in parts[block][3]}
    revision = 'P80' if perf80 else 'F3'
    power = 'J5' if perf80 else 'J1'
    warning = 'Не соединять J5.3–J5.5 с плюсом питания.' if perf80 else 'Не соединять J2 с плюсом питания.'
    def value(r):
        return f'R{r} · ' + parts[f'R{r}'][0].replace('kΩ','кОм').replace('Ω','Ом')
    def wire(ref, num):
        return parts[ref][3][num-1][2]
    svg = ['''<svg xmlns="http://www.w3.org/2000/svg" class="circuit" width="1080" height="574" viewBox="0 0 1080 574" role="img" aria-labelledby="title description">
<title id="title">Три независимых выхода с открытым коллектором</title>
<desc id="description">Q1, Q2 и Q3 замыкают управляющие входы на GND. Встречную команду блокирует только прошивка ESP32.</desc>
<style>.circuit text{font:14px system-ui,sans-serif;fill:#173c36}.circuit .head{font-size:22px;font-weight:700}.circuit .tag{font-weight:700}.circuit .label{font:600 13px ui-monospace,monospace}.circuit .small{font-size:12px;fill:#42655f}.wire,.symbol{fill:none;stroke:#284f49;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}.circuit .ink{fill:#934711}.node{fill:#173c36}.component{fill:white;stroke:#284f49;stroke-width:2}</style>
<defs><g id="npn">
<path class="wire" d="M16 0H63 M105 0H201 M231 30V88"/>
<rect class="component" x="63" y="-7" width="42" height="14"/>
<circle class="symbol" cx="215" cy="0" r="28"/><path class="symbol" d="M201 -16V16 M201 -9L231 -30 M201 9L231 30"/>
<path class="node" d="M229 29l-13 -4 5 -7z"/><path class="symbol" d="M220 88h22m-18 5h14m-10 5h6"/>
<circle class="node" cx="16" cy="0" r="3"/>
<text x="192" y="-33" class="small">1 · C</text><text x="159" y="-10" class="small">2 · B</text><text x="239" y="40" class="small">3 · E</text><text x="245" y="95" class="small">GND</text>
</g></defs>
<rect class="circuit" width="1080" height="574" rx="14" fill="#eff5f1"/>
'''
           f'''<text x="23" y="34" class="head">BC337-40 · ревизия {revision} · управление по минусу</text><text x="1055" y="33" text-anchor="end" class="tag">{power}.1 +5 В → VIN　 ·　 {power}.2 → GND</text>''']
    def transistor(i):
        command = gpio[wire(f'R{i}',1)]
        return f'''<g transform="translate(0 119)"><use href="#npn"/>
<text x="11" y="-21" class="label">{command}</text><text x="61" y="-21" class="small">{value(i)}</text>
<text x="11" y="36" class="label">U1.{sockets[wire(f'R{i}',1)]} · D{command[2:]}</text>
<text x="11" y="64" class="small">Подтяжка к GND</text><text x="11" y="83" class="small">внутри ESP32</text>
<text x="257" y="6" class="tag">Q{i}</text></g>'''
    details = [
        ('Вверх', f"Q1 удерживает {terminal['UP']} на общем минусе.", 'Пока ворота идут вверх, прошивка', 'отклоняет команду «Вниз».'),
        ('Вниз', f"Q2 удерживает {terminal['DOWN']} на общем минусе.", 'Для смены направления нажмите «Стоп».', 'Через 500 мс подайте новую команду.'),
        ('Свет', f"Q3 удерживает {terminal['LIGHT']} на общем минусе.", 'Свет горит 60 с от последнего старта.', 'Остановка не сбрасывает таймер.'),
    ]
    for i, (label, line1, line2, line3) in enumerate(details, 1):
        output = wire(f'Q{i}',1)
        caption = f"GP{gpio[wire(f'R{i}',1)]} · команда {output}"
        svg.append(f'''<g transform="translate({16+352*(i-1)} 54)"><rect width="344" height="379" rx="10" fill="#fff" stroke="#bfd3cb"/>
<text x="16" y="32" class="head">{label}</text><text x="326" y="31" text-anchor="end" class="label">{terminal[output]} · {output}</text>
<path class="wire" d="M231 89V57H325"/><circle class="node" cx="325" cy="57" r="4"/>
{transistor(i)}
<path d="M18 238H326" stroke="#c4d6ce"/><text x="16" y="271" class="tag">{caption}</text>
<text x="16" y="298">{line1}</text><text x="16" y="331">{line2}</text><text x="16" y="353">{line3}</text></g>''')
    svg.append(f'''<rect x="16" y="447" width="1048" height="70" rx="10" fill="#fff2e3"/>
<text x="32" y="474" class="ink tag">Блокировка направлений только в прошивке ESP32</text>
<text x="32" y="498" class="ink">Если GPIO4 и GPIO2 одновременно выдадут высокий уровень, оба входа движения замкнутся на GND.</text>
<text x="23" y="550" class="tag">Плоской стороной к себе, ножками вниз · 1 коллектор · 2 база · 3 эмиттер</text>
<text x="1055" y="550" text-anchor="end" class="ink tag">{warning}</text></svg>''')
    return '\n'.join(svg)+'\n'
