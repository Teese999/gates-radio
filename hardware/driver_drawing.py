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
