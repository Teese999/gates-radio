"""Данные для объёмного вида. Контакты и цвета берём из беспаечной схемы."""
from breadboard import PINS, LINKS, RADIO, COLOR, check, grid_point, addr
from layout import BOARD, placement, mm


def model(scope=False):
    import breadboard_scope as probe
    pins_by_ref,links,nets = (probe.PINS,probe.LINKS,probe.check()) if scope else (PINS,LINKS,check())
    pitch = BOARD['pitch']
    board = dict(width=175, depth=85, pitch=pitch, cols=65, rows=30)
    templates = {c['ref']:c for c in placement(direct=True)}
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
                             net=nets.get(key), **point(pins_by_ref[key])))
        # Модуль U2 находится над подложкой. Его координаты задают проекцию, а не гнёзда.
        col,row = pins[0]['hole']
        if ref in ('U1','U2'):
            dx,dz = (a-b for a,b in zip(src['center'],mm(src['pins'][0]['hole'])))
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
    add('C1','Конденсатор 100 мкФ','5 В',
        'Электролит от 10 В. Полоса на корпусе со стороны минуса. Отведите корпус к пазу, чтобы освободить ряд g.',
        ['+ · плюс','− · минус'])
    add('C3','Конденсатор 100 нФ','3,3 В',
        'Керамический конденсатор с маркировкой 104 у радио. Полярности нет.',
        ['3,3 В','GND'])
    add('U1','ESP32 DevKit V1','30 pin',
        'USB-C слева. Верхняя гребёнка в ряду b верхней макетки, нижняя в h нижней. Между рядами принято 25,4 мм. Проверьте посадку без усилия.')
    add('U2','Радиомодуль CC1101','3,3 В',
        'SMA справа. Модуль лежит на изолирующей подложке. Сверьте маркировку гребёнки 2 × 4. Подключайте отдельными проводами, не вставляйте её в макетку.',
        [f'{i} · {name}' for i,name in enumerate(RADIO,1)])

    if scope:
        for ref,(value,caption,role,holes,_,code) in probe.PARTS.items():
            title,labels=probe.details(ref)
            kind={'R':'res','C':'ceramic','U':'amp'}[ref[0]]
            pins=[dict(id=str(i),name=name,label=f'{i} · {name}',net=nets[f'{ref}.{i}'],**point(h))
                  for i,(name,h) in enumerate(zip(labels,holes.split()),1)]
            x,z=[sum(p['hole'][i] for p in pins)/len(pins) for i in [0,1]]
            center=[board['width']/2+(x-33)*pitch,board['depth']/2+(z-14.5)*pitch]
            size={'res':[6.3,2.1,2.6],'ceramic':[4.2 if ref!='C6' else 6.2,1.8,5.2],
                  'amp':[7.6,10.1,5.4]}[kind]
            parts.append(dict(ref=ref,kind=kind,value=value,size=size,center=center,populated=True,
                              pins=pins,title=title,caption=caption,about=role,scope=True,
                              bands=probe.bands(code) if kind=='res' else None))
        parts.sort(key=lambda c:not c.get('scope'))
    wires = []
    for i,(_,net,a,b,desc,_) in enumerate(links,1):
        ref = f'{i:02d}'
        radio = b.startswith('U2.')
        target = f'CC1101 · {RADIO.index(b[3:])+1} {b[3:]}' if radio else addr(b)
        wires.append(dict(ref=ref,kind='jumper',color=COLOR[net],net=net,title=desc,caption=target,
                          about='К штырьку CC1101 подключите гнездо «мама».' if radio else 'Перемычка «папа–папа».',
                          pins=[dict(label='Начало', **point(a)),dict(label='Конец', **point(b))]))
    for key,name,role,color in [
        ('J1.1','+5 В','Вход питания',COLOR['+5V']),('J1.2','GND','Общий минус',COLOR['GND']),
        ('J2.1','UP','Вход шунта' if scope else 'Вверх','#15775d'),('J2.2','DOWN','Вниз','#09658b'),('J2.3','LIGHT','Свет','#845198')]:
        wires.append(dict(ref=key,kind='external',color=color,net=nets[key],title=name,caption=role,
                          about='Отдельный провод внешней платы. До проверки отключите привод.',
                          pins=[dict(label=name, **point(pins_by_ref[key]))]))
    return dict(board=board, parts=parts, wires=wires)
