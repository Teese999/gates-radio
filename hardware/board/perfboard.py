"""Монтаж на покупной плате 60 × 80 мм. Адреса всегда со стороны деталей."""
import csv
import io
import json
from pathlib import Path

from breadboard import C1_DIAMETER, C1_HEIGHT, C3_DIAMETER, C3_DEPTH
from footprints import assemble, templates
from layout import DIRECT_STAGES, GROUPS, topology, measurements, length_mm
from esp32_devkit30 import PERF80_PINS

HERE = Path(__file__).resolve().parent
LETTERS = 'ABCDEFGHIJKLMNOPQRSTUV'
# По фото видны 22 × 27 сквозных отверстий. Овалы сверху и снизу в сетку не входят.
BOARD = dict(width=60, depth=80, thickness=1.6, pitch=2.54, cols=len(LETTERS), rows=27,
             letters=LETTERS, mounts=[[2.2,2.2],[57.8,2.2],[2.2,77.8],[57.8,77.8]],
             mountRadius=1.1, edgePads=20)
POSES = {
    'U1': ('C3',0), 'U2': ('Q17',0), 'C1': ('C19',0), 'C3': ('S15',0),
    'R1': ('H15',1), 'R2': ('K15',1), 'R3': ('N15',1),
    'Q1': ('G19',0), 'Q2': ('J19',0), 'Q3': ('M19',0),
    'J5': ('D26',0),
}


def address(hole):
    col,row = hole
    return LETTERS[col-1] + str(row)


def fixed_routes():
    """На обороте три изолированных провода огибают гнездо. У J3 проходим над светом."""
    def route(path, level=0, sleeved=False):
        holes=path.split()
        points=[(2*LETTERS.index(h[0]),2*(int(h[1:])-1),level) for h in holes]
        return dict(points=points,via=' '.join(holes[1:-1]),sleeved=sleeved)
    routes=[
        route('J3 J4 T4 T18 R18',1),
        route('I3 I2 U2 U19 R19'),
        route('H3 H1 V1 V20 R20'),
        route('H15 F13',-.45,True),
        route('K15 H14 G13',-.45,True),
        # Сохраняем старые изгибы у Q18–Q20 и обе пайки R17.
        # Шаг координат — половина шага сетки от A1, третье число — высота.
        dict(points=[(22,24,1),(22,33,1),(32,33,1),(32,34,1)]),
        dict(points=[(18,24,1),(18,35,1),(31,35,1),(31,38,1),(32,38,1)]),
        dict(points=[(20,24,1),(20,27,1),(21,27,1),(21,33,1),(21,33,0),(31,33,0),(31,36,0),(32,36,0)]),
        dict(points=[(36,28,1),(36,32,1),(34,32,1)]),
        dict(points=[(34,32,1),(34,29,1),(31,29,1),(31,29,0),(4,29,0),(4,24,0)]),
    ]
    return {(r['points'][0][:2],r['points'][-1][:2]):r for r in routes}


def ground_bus(components):
    """Лужёная жила на стороне пайки. Один изгиб, пять прямых отводов."""
    pads={c['ref']+'.'+p['id']:p['hole'] for c in components for p in c['pins']}
    occupied={address(p['hole']):p['net'] for c in components for p in c['pins']}
    taps={}
    paths=[]
    rail=set()
    def bare(pin, destination, via=None):
        start=pads[pin]
        end=[LETTERS.index(destination[0])+1,int(destination[1:])]
        taps[destination]=end
        route=[start,via,end] if via else [start,end]
        touched=set()
        for (x,y),(u,v) in zip(route,route[1:]):
            if x!=u and y!=v:
                raise ValueError('Ответвление должно быть прямым')
            for col in range(min(x,u),max(x,u)+1):
                for row in range(min(y,v),max(y,v)+1):
                    pad=address((col,row))
                    if pad in occupied and occupied[pad]!='GND':
                        raise ValueError('Замыкание шины на '+pad)
                    touched.add(pad)
        if via:
            rail.update(touched)
        elif (touched & rail)!={destination}:
            raise ValueError('Неверное подключение отвода '+pin)
        # Уровень прилегает к пятачкам, ниже изоляции остальных проводов.
        paths.append(dict(ends=[pin.split('.'),['BUS',destination]],bare=True,
            points=[[2*(x-1),2*(y-1),-.5] for x,y in route]))
    bare('U1.B2','O21',via=[4,21])
    bare('C1.2','D19')
    bare('J5.2','F21')
    for i,col in enumerate('ILO',1):
        bare(f'Q{i}.3',col+'21')
    paths[0]['via']='D19 D21 F21 I21 L21'
    solder_pads=sorted([[LETTERS.index(key[0])+1,int(key[1:])] for key in rail])
    return dict(paths=paths,taps=taps,solderPads=solder_pads)


def model():
    poses = {ref:[LETTERS.index(a[0])+1,int(a[1:]),turn] for ref,(a,turn) in POSES.items()}
    source = {c['ref']:c for c in templates('direct',pinout=PERF80_PINS)}
    parts = {ref:c for ref,c in source.items() if ref in poses}
    # На плате 60 × 80 мм J1 и J2 принципиальной схемы собраны в одном корпусе.
    block = source['J1']
    block['pins'].extend(source['J2']['pins'])
    for i,pin in enumerate(block['pins']):
        pin.update(id=str(i+1), offset=[2*i,0], name=pin['net'])
    block.update(ref='J5', title='Клеммник · 5 контактов', value='1×5 · шаг 5,08 мм',
        centerOffset=[4,0], size=[10*BOARD['pitch'],8.5,9.3],
        about='Вводы проводов к нижнему краю. При USB слева идут +5 В, GND, вверх, вниз, свет. Клеммы 1–2 соответствуют J1, клеммы 3–5 — J2 на общей схеме.')
    parts['J5'] = block
    # Оба контакта физически остаются GND на DevKit. На этой основе
    # проводим общий минус только к B2 рядом с выходом 3V3.
    parts['U1']['about'] += ' На плате 60 × 80 мм подключите к шине только B2 (D13) рядом с 3V3. A2 (D3) оставьте без перемычки.'
    parts['U2'].update(title='CC1101 · 3,3 В', mounts=[[7.9,z,1.32] for z in (-4.65,4.65)],
        about='Штырьки в гнездо 2×4, чип сверху, SMA справа. Сверьте контакт 1 GND и контакт 2 VCC до включения. Поддерживайте модуль при установке антенны.')
    parts['C1'].update(value='1000 µF / 25 V', size=[C1_DIAMETER,C1_DIAMETER,C1_HEIGHT],
        sleeve='#215497',title='Электролит 1000 мкФ · 25 В',
        about='Плюс к +5 В, полоса минуса к GND. Примерьте корпус, в модели принят Ø12,5 × 20 мм.')
    parts['C3'].update(size=[C3_DIAMETER,C3_DEPTH,C3_DIAMETER+1.5],title='Керамика 104 · 100 нФ',
        about='Без полярности. У питания CC1101, между ножками одно свободное отверстие.')
    for ref,sign in [('C1',1),('C3',-1)]:
        parts[ref]['pins'][1]['offset'] = [2*sign,0]
        parts[ref]['centerOffset'] = [sign,0]
    for i,role in enumerate(('вверх','вниз','свет'),1):
        parts[f'R{i}']['title'] = f'330 Ом · {role}'
        parts[f'Q{i}']['about'] = parts[f'Q{i}']['about'].replace(f'J2.{i}',f'J5.{i+2}')
    components = assemble(list(parts.values()), poses, BOARD)
    for c in components:
        for p in c['pins']:
            p['address'] = address(p['hole'])
    nets = topology(components, BOARD, ground_bus=ground_bus(components),fixed_routes=fixed_routes())
    for n in nets.values():
        for wire in n['paths']:
            wire['length_mm'] = round(length_mm(wire),3)
    radio = next(c for c in components if c['ref']=='U2')
    offset = radio['center'][0]-BOARD['width']
    stages = DIRECT_STAGES[:3]
    stages[0] = ('Клеммник и питание',['J5','C1'],block['about']+' Шина GND на обороте идёт от D13 рядом с 3V3 до D21, затем до O21.')
    stages[1] = ('Контроллер и радио',['U1','U2','C3'],parts['U2']['about'])
    stages[2] = ('Выходы на минус',DIRECT_STAGES[2][1],
        'Прошивка P80. Вверх — GPIO2, вниз — GPIO4, свет — GPIO12. По 330 Ом на базу. Выводы R1 и R2 до ESP32 закройте изоляцией.')
    return dict(board=BOARD, components=components, nets=nets, stages=stages,
                groups={k:v for k,v in GROUPS.items() if k!='sense'}, variant='perf80',
                title='P80 · 60 × 80 · шина GND · SMA вправо', metrics=measurements(nets),
                overhang=dict(module=round(offset+radio['size'][0]/2,1), sma=round(offset+21.2,1)))


def exports(plan):
    from assembly import steps
    groups = [g for g in steps(plan) if g['wires']]
    comments = [
        'Сначала пропаяйте шину на листе 03. Изолированные провода питания уложите поверх неё. J5.1 (D26) подаёт +5 В через плюс C1 на VIN. Радио питается от 3V3.',
        'Начните с GND рядом с 3V3 (B2, отверстие D13). Ведите жилу до D21 и согните к O21. Припаяйте к каждой площадке. Минус C1 (E19) соедините с D19, минус J5 (F26) с F21.',
        'Загните ножки эмиттеров из ряда 19 к шине в ряду 21 или возьмите три коротких отрезка. Из D13 ведите отдельный изолированный провод к Q17. Соедините Q17 с Q15 выводом C3.',
        'R17 остаётся на 3,3 В. Ведите три изолированных провода рядом по краю. Провод 13 уложите поверх провода света 21 у J3 и K4. Оставьте запас на изгибы.',
        'Прошивка P80. Вверх GPIO2, вниз GPIO4, свет GPIO12. На выводы R1 и R2 наденьте изоляцию. H15 → F13 напрямую, K15 → G13 с изгибом у H14. Пайка только на концах. Свет N15 → F3 отдельным проводом.',
        'Загните вывод каждого резистора 330 Ом из ряда 18 к базе в соседнем ряду 19 в том же столбце. Проверьте, что припой не попал на коллектор или эмиттер.',
    ]
    assert len(groups) == len(comments)
    out = io.StringIO()
    csvout = csv.writer(out,lineterminator='\n')
    csvout.writerow(['wire','sheet','net','from','hole','to','destination','length_mm','lead','bare','via'])
    for sheet,(g,note) in enumerate(zip(groups,comments),2):
        g['note'] = note
        for w in g['wires']:
            a,b = w['a'],w['b']
            csvout.writerow([w['id'],sheet,w['net'],a[0],address(a[1:]),b[0],address(b[1:]),w['mm'],int(w['lead']),int(w.get('bare',False)),w.get('via','')])
    payload = dict(groups=groups,parts={c['ref']:c for c in plan['components']},
                   board=plan['board'],overhang=plan['overhang'],solderPads=plan['nets']['GND']['solderPads'])
    template = (HERE/'perfboard-template.html').read_text(encoding='utf-8')
    data = json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    return {'perfboard.html':template.replace('@DATA@',data),'perfboard.csv':out.getvalue()}
