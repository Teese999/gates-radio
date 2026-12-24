"""Монтаж на покупной плате 60 × 80 мм. Адреса всегда со стороны деталей."""
import csv
import io
import json
from pathlib import Path

from breadboard import C1_DIAMETER, C1_HEIGHT, C3_DIAMETER, C3_DEPTH
from footprints import assemble, templates
from layout import DIRECT_STAGES, GROUPS, topology, measurements, length_mm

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


def model():
    poses = {ref:[LETTERS.index(a[0])+1,int(a[1:]),turn] for ref,(a,turn) in POSES.items()}
    source = {c['ref']:c for c in templates('direct')}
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
    for p in parts['U1']['pins']:
        if p['net'] in ('FB_A','FB_B'):
            p['net'] = None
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
    nets = topology(components, BOARD)
    # Сохраняем номера соединений 05–12 на уже распечатанных листах.
    order = ['Q1','Q2','Q3','J5','U1.B2','U1.A2','U2','C3']
    def ground_order(wire):
        ref,pin = wire['ends'][1]
        return order.index(f'{ref}.{pin}' if ref=='U1' else ref)
    nets['GND']['paths'].sort(key=ground_order)
    for n in nets.values():
        for wire in n['paths']:
            wire['length_mm'] = round(length_mm(wire),3)
    radio = next(c for c in components if c['ref']=='U2')
    offset = radio['center'][0]-BOARD['width']
    stages = DIRECT_STAGES[:3]
    stages[0] = ('Клеммник и питание',['J5','C1'],block['about']+' '+parts['C1']['about'])
    stages[1] = ('Контроллер и радио',['U1','U2','C3'],parts['U2']['about'])
    return dict(board=BOARD, components=components, nets=nets, stages=stages,
                groups={k:v for k,v in GROUPS.items() if k!='sense'}, variant='perf80',
                title='F3 · 60 × 80 · CC1101 наружу', metrics=measurements(nets),
                overhang=dict(module=round(offset+radio['size'][0]/2,1), sma=round(offset+21.2,1)))


def exports(plan):
    from assembly import steps
    groups = [g for g in steps(plan) if g['wires']]
    comments = [
        'J5.1 (D26) подаёт +5 В через плюс C1 на VIN. J5.2 (F26) подключим к GND на листе 03. Радио питается от 3V3.',
        'В ряду 19 соедините минус C1 и три эмиттера. Зачистите провод только в точках E19, I19, L19 и O19. Между ними проходят выводы баз и коллекторов.',
        'Соедините оба GND на ESP32. Из отверстия D13 (GND у 3V3) ведите провод к GND радио. Q15 и Q17 можно соединить ножкой 104.',
        'Штырьки модуля входят в гнездо сверху. На этом виде со стороны пайки VCC слева от GND. Сверьте распиновку по листу 08.',
        'Резисторы идут к GPIO4, GPIO2 и GPIO12. Клеммы J5.3–J5.5 идут к коллекторам. Внешние +5 В подключаются только к J5.1.',
        'Загните вывод каждого резистора 330 Ом из ряда 18 к базе в соседнем ряду 19 в том же столбце. Проверьте, что припой не попал на коллектор или эмиттер.',
    ]
    assert len(groups) == len(comments)
    out = io.StringIO()
    csvout = csv.writer(out,lineterminator='\n')
    csvout.writerow(['wire','sheet','net','from','hole','to','destination','length_mm','lead'])
    for sheet,(g,note) in enumerate(zip(groups,comments),2):
        g['note'] = note
        for w in g['wires']:
            a,b = w['a'],w['b']
            csvout.writerow([w['id'],sheet,w['net'],a[0],address(a[1:]),b[0],address(b[1:]),w['mm'],int(w['lead'])])
    payload = dict(groups=groups,parts={c['ref']:c for c in plan['components']},
                   board=plan['board'],overhang=plan['overhang'])
    template = (HERE/'perfboard-template.html').read_text(encoding='utf-8')
    data = json.dumps(payload,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')
    return {'perfboard.html':template.replace('@DATA@',data),'perfboard.csv':out.getvalue()}
