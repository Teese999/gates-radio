"""Данные для объёмного вида. Контакты и цвета берём из беспаечной схемы."""
from breadboard import (PINS, LINKS, RADIO, COLOR, check, grid_point, addr,
                        C1_DIAMETER, C1_HEIGHT, C1_OFFSET, C3_DIAMETER, C3_DEPTH)
from layout import BOARD, placement, mm


def model():
    nets = check()
    pitch = BOARD['pitch']
    board = dict(width=175, depth=85, pitch=pitch, cols=65, rows=30)
    templates = {c['ref']:c for c in placement(direct=True)}
    # Корпуса для беспаечного стенда отличаются от варианта под пайку.
    templates['C1'].update(value='1000 µF / 25 V',size=[C1_DIAMETER,C1_DIAMETER,C1_HEIGHT])
    templates['C3'].update(size=[C3_DIAMETER,C3_DEPTH,C3_DIAMETER+1.5])
    parts = []

    def point(h):
        return dict(address=addr(h), hole=grid_point(h))

    def add(ref, title, caption, about, labels=None):
        src = templates[ref]
        pins = []
        for i, p in enumerate(src['pins']):
            key = ref+'.'+p['id']
            pins.append(dict(id=p['id'], name=p['name'], mark=p.get('mark',p['name']),
                             label=labels[i] if labels else p.get('mark',p['name']),
                             net=nets.get(key), **point(PINS[key])))
        # Модуль U2 находится над подложкой. Его координаты задают проекцию, а не гнёзда.
        col,row = pins[0]['hole']
        if ref in ('U1','U2'):
            dx,dz = (a-b for a,b in zip(src['center'],mm(src['pins'][0]['hole'])))
            if ref=='U2':
                # От первого контакта до центра при перевороте вокруг оси SMA.
                dz = -dz
        else:
            dx,dz = ((b-a)*pitch/2 for a,b in zip(pins[0]['hole'], pins[-1]['hole']))
        center = [round(board['width']/2+(col-33)*pitch+dx,4),
                  round(board['depth']/2+(row-14.5)*pitch+dz,4)]
        parts.append(dict(ref=ref,kind=src['kind'],value=src['value'],size=src['size'],
                          center=center,populated=True,pins=pins,title=title,caption=caption,about=about))

    channels = [('вверх','UP'),('вниз','DOWN'),('свет','LIGHT')]
    for i,(name,signal) in enumerate(channels,1):
        add(f'R{i}','Резистор 330 Ом',name,
            f'От ESP32 к базе Q{i} ({signal}). Полосы — оранжевая, оранжевая, коричневая, золотая. Ставьте поперёк паза любой стороной.',
            ['К ESP32',f'К базе Q{i}'])
    for i,(name,signal) in enumerate(channels,1):
        add(f'Q{i}','Транзистор BC337-40',name,
            f'Замыкает {signal} на общий минус. На виде сверху плоская грань обращена к нижнему краю макетки.',
            ['C · коллектор','B · база','E · эмиттер'])
    add('C1','Электролит 1000 мкФ · 25 В','вход 5 В',
        'Плюс в f14, полоса минуса к f16. Пропустите f15. Отведите корпус к пазу, освободив ряд g. Размер модели Ø12,5 × 20 мм условный.',
        ['+ · плюс','− · минус'])
    parts[-1].update(offset=C1_OFFSET, sleeve='#215497')
    add('C3','Керамика 104 · 100 нФ','3,3 В',
        'Рядом с CC1101. Пропустите h41 между выводами, шаг 5,08 мм. Полярности нет.',
        ['3,3 В','GND'])
    add('U1','ESP32 DevKit V1','30 pin',
        'USB-C слева. Верхняя гребёнка в ряду b верхней макетки, нижняя в h нижней. Между рядами принято 25,4 мм. Проверьте посадку без усилия.')
    add('U2','Радиомодуль CC1101','3,3 В',
        'Штырьки к вам, чип снизу, разъём антенны справа. Сверьте GND и VCC с маркировкой модуля до подачи питания. Наденьте восемь проводов по одному.',
        [f'{i} · {name}' for i,name in enumerate(RADIO,1)])
    # Две металлизированные проушины у SMA. Размеры на рисунке условные.
    parts[-1]['mounts'] = [(7.9,z,1.32) for z in (-4.65,4.65)]

    wires = []
    for i,(_,net,a,b,desc,_) in enumerate(LINKS,1):
        ref = f'{i:02d}'
        radio = b.startswith('U2.')
        target = f'CC1101 · {RADIO.index(b[3:])+1} {b[3:]}' if radio else addr(b)
        wires.append(dict(ref=ref,kind='jumper',color=COLOR[net],net=net,title=desc,caption=target,
                          about='CC1101 штырьками вверх, SMA справа. Наденьте гнездо «мама» на подписанный контакт.' if radio else 'Перемычка «папа–папа».',
                          pins=[dict(label='Начало', **point(a)),dict(label='Конец', **point(b))]))
    for key,name,role,color in [
        ('J1.1','+5 В','Вход питания',COLOR['+5V']),('J1.2','GND','Общий минус',COLOR['GND']),
        ('J2.1','UP','Вверх','#15775d'),('J2.2','DOWN','Вниз','#09658b'),('J2.3','LIGHT','Свет','#845198')]:
        wires.append(dict(ref=key,kind='external',color=color,net=nets[key],title=name,caption=role,
                          about='Отдельный провод внешней платы. До проверки отключите привод.',
                          pins=[dict(label=name, **point(PINS[key]))]))
    return dict(board=board, parts=parts, wires=wires)
