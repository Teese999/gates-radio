"""Предложенная расстановка на макетной плате. Координаты отверстий от 1, вид сверху."""
from __future__ import annotations

import heapq
import math
import json
import sys
from itertools import count
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import esp32_devkit30 as devkit
from export_schematic import parts as relay_parts, direct_parts

BOARD = dict(width=100, depth=70, thickness=1.6, pitch=2.54, cols=37, rows=25,
             mounts=[[3.3, 3.3], [96.7, 3.3], [96.7, 66.7], [3.3, 66.7]])
GROUPS = {
    'power': ['Питание', '#f1a94d'], 'return': ['Общий минус', '#9cabb8'],
    'radio': ['Радиомодуль', '#5bc3ef'], 'drive': ['Управление', '#e795a8'],
    'sense': ['Обратная связь', '#b69bef'],
}
STAGES = [
    ('Ввод питания', ['J1', 'C1', 'C2'], 'J1 принимает стабилизированные 5 В и общий минус от внешней платы.'),
    ('Контроллер и радио', ['U1', 'U2', 'C3', 'C4'], 'Две гребёнки держат ESP32. Радиомодуль получает 3,3 В. Разъём SMA обращён к краю платы.'),
    ('Ключи выходов', ['Q1', 'Q2', 'Q3', 'R1', 'R2', 'R3', 'R4', 'R5', 'R6'], 'Два выводных BC337 включают катушки реле. Отдельный AO3400A на Q3 замыкает провод света на минус.'),
    ('Реле движения', ['K1', 'K2', 'D1', 'D2'], 'Два реле с катушками 5 В и двумя группами контактов удерживают направление. У каждой катушки свой защитный диод.'),
    ('Внешние провода', ['J2', 'J3', 'R7', 'R8'], 'На J2 выходят три команды. J3 оставлен для будущего датчика. На R7 и R8 показаны только пустые площадки.'),
]


DIRECT_STAGES = [
    ('Ввод питания', ['J1','C1'], 'C1 · 100 мкФ. Плюс к J1.1 (+5 В), полоса минуса к J1.2 (GND).'),
    ('Контроллер и радио', ['U1','U2','C3'], '3,3 В с U1.B1 на VCC радио. C3 · 100 нФ между VCC и GND у гребёнки CC1101.'),
    ('Выходы на минус', ['Q1','Q2','Q3','R1','R2','R3'],
     'Вверх — GPIO4, вниз — GPIO2, свет — GPIO12. Три резистора по 330 Ом, подтяжки внутри ESP32. Встречные команды блокирует только прошивка.'),
    ('Клеммы команд', ['J2'], '1 — вверх, 2 — вниз, 3 — свет. На эти клеммы не подают питание.'),
    ('Резерв датчика', ['J3','R7','R8'], 'Показаны только будущие соединения. До выбора датчика оставьте этот узел пустым.'),
]


def category(net):
    if net.startswith('+'): return 'power'
    if net == 'GND': return 'return'
    if net.startswith('RF_'): return 'radio'
    if net.startswith('FB_'): return 'sense'
    return 'drive'


def mm(hole):
    return [round((BOARD[w] - (BOARD[n] - 1) * BOARD['pitch']) / 2 + (v - 1) * BOARD['pitch'], 3)
            for w, n, v in zip(('width', 'depth'), ('cols', 'rows'), hole)]


def placement(direct=False):
    schematic = direct_parts if direct else relay_parts
    result = []
    def add(ref, kind, center, size, holes, title, about, extra=None):
        value, _, _, pins = schematic[ref]
        functions = {str(n): (f, net) for n, f, net in pins}
        if not functions.keys() <= holes.keys():
            raise ValueError(f'{ref}: нет места для выводов {functions.keys() - holes.keys()}')
        pads = []
        for number, hole in holes.items():
            f, net = functions.get(number, ((extra or {}).get(number, number), None))
            pads.append(dict(id=number, name=f, net=net, hole=list(hole)))
        result.append(dict(ref=ref, kind=kind, center=mm(center), size=size, pins=pads, title=title,
                           value=value, about=about, populated=ref not in ('R7', 'R8')))
    row_gap = round(devkit.ROW_SPAN_MM / BOARD['pitch'])
    if not math.isclose(devkit.PIN_PITCH_MM, BOARD['pitch']) or not math.isclose(row_gap*BOARD['pitch'],devkit.ROW_SPAN_MM):
        raise ValueError('Гребёнки ESP32 не попадают в выбранную сетку платы')
    holes={f'{row}{i}':(i+2,3+(row=='B')*row_gap) for row,marks in devkit.ROWS.items() for i in range(1,len(marks)+1)}
    add('U1','esp',(10,3+row_gap/2),[*devkit.BODY_MM,12],holes,'ESP32 DevKit V1 · 30 выводов',
        'Два гнезда 1×15, CP2102, USB-C слева. A1 (VIN) и B1 (3V3) у USB. A2 и B2 — GND. '
        'Шаг 2,54 мм. Для модели между центрами рядов принято 25,4 мм, проверьте на своём экземпляре.')
    for pad in result[-1]['pins']:
        pin=pad['id'];pad['mark']=devkit.ROWS[pin[0]][int(pin[1:])-1]
    radio = {key:(26+i%2,5+i//2) for i,key in enumerate(('GND','VCC','GDO0','CSN','SCK','MOSI','MISO','GDO2'))}
    add('U2','radio',(30.3,6.5),[26.5,14,9],radio,'Приёмник CC1101','Гнездо 2×4 и SMA справа. Порядок выводов взят из модели модуля исходного проекта. Сверить маркировку своего CC1101.')
    if direct:
        # Обе тройки деталей сохраняют порядок J2, второй вывод резистора рядом с базой.
        for i, (role,target) in enumerate([('Вверх','UP'),('Вниз','DOWN'),('Свет','LIGHT')],1):
            col,row=9+3*i,20
            net=schematic[f'R{i}'][3][0][2]
            gpio=next(mark for _,mark,n in schematic['U1'][3] if n==net)
            add(f'Q{i}','npn',(col,row),[4.8,3.8,7.6],{str(k):(col+k-2,row) for k in (1,2,3)},
                f'BC337-40 · {role}', f'Плоской гранью к клеммам. Коллектор (1) — J2.{i} / {target}, база (2) через R{i} к {gpio}, эмиттер (3) на GND.')
            add(f'R{i}','res',(col+1.5,row-5),[7.62,2.15,2.6],{'1':(col,row-5),'2':(col+3,row-5)},
                'Резистор базы',f'От {gpio} к базе Q{i}. Подтяжка к минусу внутри ESP32.')
    else:
        for i,c in enumerate((3,13),1):
            # Вид сверху. В паспорте G5V-2 выводы изображены со стороны пайки.
            pins={str(n):(c+dx,row) for dx,a,b in [(0,1,16),(3,4,13),(5,6,11),(7,8,9)] for n,row in [(a,20),(b,17)]}
            direction='вверх' if i==1 else 'вниз'
            add(f'K{i}','relay',(c+3.5,18.5),[20.5,10.1,11.5],pins,'Реле '+direction,
                f'Удерживает команду «{direction}» на общем минусе. Вторая группа контактов блокирует противоположное направление.')
            add(f'D{i}','diode',(c+3.5,15),[10.16,2.7,3.8],{'1':(c+1,15),'2':(c+6,15)},
                'Диод катушки',f'Полоса у катода. Катод подключён к +5 В, анод к коллектору Q{i}.')
        for i,c in enumerate((24,29,34),1):
            role=('ключ реле вверх','ключ реле вниз','ключ света')[i-1]
            holes = {'1':(c-1,15),'2':(c,15),'3':(c+1,15)}
            if i < 3:
                control_net=schematic[f'R{i}'][3][0][2]
                gpio=next(mark for _,mark,net in schematic['U1'][3] if net==control_net)
                add(f'Q{i}','npn',(c,15),[4.8,3.8,7.6],holes,'BC337 · '+role,
                    f'Держите TO-92 плоской гранью к себе и ножками вниз. Слева коллектор (1) к K{i}, в центре база (2) через R{i} к {gpio}, справа эмиттер (3) на GND. Крайние ножки разведены под шаг 2,54 мм.')
            else:
                add('Q3','mos',(c,14),[8.0,7.5,4.0],holes,'AO3400A · '+role,
                    'SOT-23 на переходнике G/S/D с шагом 2,54 мм. Перед подключением проверить напряжение и ток LIGHT и распиновку переходника.')
            a=c-1
            contact='базы' if i<3 else 'затвора'
            series='Ограничивает ток базы BC337.' if i<3 else 'Последовательно между IO27 и затвором Q3.'
            bias='Между базой и эмиттером BC337. Удерживает реле выключенным при сбросе ESP32.' if i<3 else 'Между затвором и истоком Q3. Удерживает свет выключенным при сбросе ESP32.'
            for ri,row,desc,about in ((i,18,'Резистор '+contact,series),(i+3,20,'Подтяжка '+contact,bias)):
                add(f'R{ri}','res',(a+1.5,row),[7.62,2.15,2.6],{'1':(a,row),'2':(a+3,row)},desc,
                    about)
    for i,row in ((7,23),(8,25)):
        add(f'R{i}','empty',(33.5,row),[7.62,2.15,0],{'1':(32,row),'2':(35,row)},
            'Место под подтяжку','Оставлено пустым до выбора датчика. Предусмотрена подтяжка входа к 3,3 В.')
    for i,(cx,row,kind,size) in enumerate([(8.5,23,'electro',[6.3,6.3,9]),(10.5,25,'ceramic',[4.2,2,4.4]),
                                            (25.5,3,'ceramic',[4.2,2,4.4]),(29.5,3,'ceramic',[4.5,2.4,5.5])],1):
        if f'C{i}' not in schematic:
            continue
        add(f'C{i}',kind,(cx,row),size,{'1':(int(cx),row),'2':(int(cx)+1,row)},'Фильтр питания' if i<=2 else 'Развязка радио',
            'У входа питания 5 В.' if i<=2 else 'У гребёнки CC1101, между 3,3 В и общим минусом.')
    for ref,kind,cols,sz,title,about in [
        ('J1','terminal',[3,5],[10.16,8.5,9.3],'Питание 5 В','Вход от готовой платы. Контакт 1 принимает +5 В, контакт 2 — общий минус.'),
        ('J2','terminal',[13,15,17],[15.24,8.5,9.3],'Команды привода','1 — вверх, 2 — вниз, 3 — свет. Все три провода управляются замыканием на минус.'),
        ('J3','header',[26,27,28],[7.62,2.54,6.0],'Резерв датчика','1 — GND, 2 — FB_A (IO32), 3 — FB_B (IO33). Датчик и его полярность пока не выбраны.')]:
        add(ref,kind,(sum(cols)/len(cols),24),sz,{str(i):(c,24) for i,c in enumerate(cols,1)},title,about)
    assert {c['ref'] for c in result} == set(schematic)
    return result


def topology(components):
    # Изолированные перемычки под платой. Разные высоты на пересечениях.
    nets = {}
    pads = {}
    offsets = {}
    # В новой версии резерв можно пропустить целиком, не прерывая питание CC1101.
    direct = not any(c['kind']=='relay' for c in components)
    optional = set(DIRECT_STAGES[-1][1]) if direct else set()
    for c in components:
        for p in c['pins']:
            pos=tuple(2*(i-1) for i in p['hole'])
            if pos in pads: raise ValueError(f"Дублирование площадки {pos}")
            pads[pos]=p['net']
            if 'drillOffset' in p: offsets[pos]=p['drillOffset']
            if p['net']: nets.setdefault(p['net'],[]).append((c['ref'],p['id'],pos))
    board_edge=(2*(BOARD['cols']-1),2*(BOARD['rows']-1))
    occupied={}
    # Крепёж и шайба свободны со стороны пайки при любом положении компонентов.
    blocked={(x,y) for x in range(board_edge[0]+1) for y in range(board_edge[1]+1)
             if min(math.dist(mm((1+x/2,1+y/2)),m) for m in BOARD['mounts'])<=3.2}
    def path(a,b,net):
        seq=count(); todo=[]; prev={}; score={}
        for layer in range(3):
            s=(*a,layer);score[s]=layer;prev[s]=None
            heapq.heappush(todo,(0,next(seq),s))
        while todo:
            _,_,s=heapq.heappop(todo);x,z,k=s
            if (x,z)==b:
                route=[]
                while s is not None:
                    route.append(s);s=prev[s]
                return route[::-1]
            for dx,dz,dk in ((1,0,0),(-1,0,0),(0,1,0),(0,-1,0),(0,0,1),(0,0,-1)):
                t=(x+dx,z+dz,k+dk);u,v,l=t
                if not (0<=u<=board_edge[0] and 0<=v<=board_edge[1] and 0<=l<3):continue
                if (u,v) in pads and (u,v) not in (a,b):continue
                if (u,v) in blocked:continue
                if t in occupied and not ((u,v) in (a,b) and occupied[t]==net):continue
                cost=score[s]+(5 if dk else (1 if (dx and k==0 or dz and k==1) else 1.18))+(0.10 if k==2 else 0)
                if cost>=score.get(t,1e99):continue
                score[t]=cost;prev[t]=s
                heapq.heappush(todo,(cost+abs(u-b[0])+abs(v-b[1]),next(seq),t))
        raise ValueError(f'Нет пути {net} {a} {b}')
    result={}
    for net,ends in sorted(nets.items(),key=lambda item:(len(item[1]),item[0])):
        ends=sorted(ends,key=lambda e:(e[0] in optional,e));linked=[ends[0]];free=ends[1:];paths=[]
        # На F2 ведём минус радио прямо к GND рядом с 3V3 на DevKit.
        # Иначе кратчайший остов отправляет обратный ток через все три эмиттера.
        sources = {('U2','GND'):('U1','B2'), ('C3','2'):('U2','GND')} if direct and net=='GND' else {}
        while free:
            _,_,a,b=min((b[0] in optional,abs(a[2][0]-b[2][0])+abs(a[2][1]-b[2][1]),a,b)
                        for a in linked for b in free if sources.get(b[:2],a[:2])==a[:2])
            route=path(a[2],b[2],net)
            for s in route:occupied[s]=net
            reduced=[route[0]]
            for p,q,r in zip(route,route[1:],route[2:]):
                if tuple(q[i]-p[i] for i in range(3))!=tuple(r[i]-q[i] for i in range(3)):reduced.append(q)
            reduced.append(route[-1]); wire=dict(ends=[list(a[:2]),list(b[:2])],points=reduced)
            if b[0] in optional: wire['optional']=True
            if a[2] in offsets or b[2] in offsets: wire['offsets']=[offsets.get(t,[0,0]) for t in (a[2],b[2])]
            paths.append(wire)
            linked.append(b);free.remove(b)
        result[net]=dict(group=category(net),ends=[list(e[:2]) for e in ends],paths=paths)
    return result


def length_mm(wire):
    p=wire['points']; pitch=BOARD['pitch']/2
    return (sum(pitch*(abs(x-u)+abs(y-v))+1.35*abs(z-w) for (x,y,z),(u,v,w) in zip(p,p[1:]))
            + 2*.92 + 1.35*(p[0][2]+p[-1][2]) + sum(math.hypot(*v) for v in wire.get('offsets',[])))


def adjacent_bridge(wire):
    p=wire['points']
    return len(p)==2 and p[0][2]==p[1][2]==0 and sum(abs(a-b) for a,b in zip(*p))==2 and not wire.get('offsets')


def measurements(nets):
    wires=[length_mm(w) for n in nets.values() for w in n['paths']]
    return dict(count=len(wires),total_mm=round(sum(wires),3),max_mm=round(max(wires),3),over50=sum(v>50 for v in wires),
                adjacent=sum(adjacent_bridge(w) for n in nets.values() for w in n['paths']))


def model(variant='direct'):
    from footprints import RELAYS, assemble, templates
    if variant=='original':
        comp=placement(); name='Исходная · Omron'; trials=None
    else:
        trials=json.loads(Path(__file__).with_name('placements.json').read_text())[variant]
        comp=assemble(templates(variant),trials['poses']); name='F2 · без реле · C1 и C3' if variant=='direct' else RELAYS[variant][0]
    nets=topology(comp)
    for n in nets.values():
        for wire in n['paths']:wire['length_mm']=round(length_mm(wire),3)
    return dict(board=BOARD, components=comp, nets=nets, groups=GROUPS, stages=DIRECT_STAGES if variant=='direct' else STAGES,
                variant=variant,title=name,metrics=measurements(nets),trials=trials and trials['routed'],
                seeds=trials and trials['seeds'])

def without_reserve(direct):
    """Те же отверстия и маршруты, что на монтажном листе до установки датчика."""
    from copy import deepcopy
    board = deepcopy(direct)
    _, reserve, _ = board['stages'].pop()
    board['components'] = [c for c in board['components'] if c['ref'] not in reserve]
    for net in board['nets'].values():
        net['ends'] = [e for e in net['ends'] if e[0] not in reserve]
        net['paths'] = [w for w in net['paths'] if not w.get('optional')]
    board['nets'] = {name:n for name,n in board['nets'].items() if n['paths']}
    board['groups'].pop('sense')
    for part in board['components']:
        for pin in part['pins']:
            if pin['net'] not in board['nets']:
                pin['net'] = None
    board['metrics'] = measurements(board['nets'])
    return board
