"""Две беспаечные макетки из legacy-main/breadboard-dump.md, схема F3."""
import csv
import io
import sys
from pathlib import Path
from html import escape

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from esp32_devkit30 import ROWS, NET_BY_MARK

# В = верхняя плата, Н = нижняя. Номер отверстия всегда с лицевой стороны.
START = 22
# Большой синий электролит владельца. Габариты корпусов условные, выводы через одно гнездо.
C1_DIAMETER, C1_HEIGHT = 12.5, 20
C1_OFFSET = 7.0  # мм от ряда f к пазу, проводам у ряда g оставляем место
C3_DIAMETER, C3_DEPTH = 7.5, 2.5

PINS = {f'U1.{row}{idx+1}': f'{bank}{idx+START}'
        for row, bank in [('A','Вb'), ('B','Нh')] for idx in range(len(ROWS[row]))}
PINS.update({
    'C1.1':'Вf14', 'C1.2':'Вf16', 'C3.1':'Нh42', 'C3.2':'Нh40',
    'J1.1':'Вh14', 'J1.2':'Вh16',
    'J2.1':'Нa26', 'J2.2':'Нa23', 'J2.3':'Вj24',
    'R1.1':'Нf26', 'R1.2':'Нe27', 'R2.1':'Нf25', 'R2.2':'Нe24',
    'R3.1':'Вe25', 'R3.2':'Вf25',
})
for n,bank in enumerate(('Нc26','Нc23','Вh24'),1):
    for pin in range(3):
        PINS[f'Q{n}.{pin+1}'] = bank[:2]+str(int(bank[2:])+pin)

# Нумерация контактов неизменна. На беспаечном стенде смотрим на штырьки
# с обратной стороны. SMA справа в обоих видах, меняем только порядок рядов.
RADIO = ('GND','VCC','GDO0','CSN','SCK','MOSI','MISO','GDO2')
RADIO_ROWS = tuple(range(6, -1, -2))

def header_pos(name):
    n = RADIO.index(name)
    return n % 2, RADIO_ROWS.index(n - n % 2)

PINS.update({f'U2.{name}':f'U2.{name}' for name in RADIO})

# Номер листа, цепь, концы, назначение, изгибы на рисунке в шагах сетки.
LINKS = [
    (2, '+5V', 'Вg14','Вd22','VIN', [(14,3.54),(20.8,3.54),(20.8,8)]),
    (2, 'GND', 'Вg16','Вd23','GND · A2', [(21.5,3),(21.5,7.4),(23,7.4)]),
    (2, 'GND', 'Вi16','Нf23','GND · B2', [(16,1.35),(8.5,1.35),(8.5,22)]),
    (2, '+3V3','Нg22','Нj42','3V3 → C3', [(22,22.84),(43.2,22.84),(43.2,18)]),
    (2, 'GND', 'Нg23','Нj40','GND → C3', [(23,21.5),(38.4,21.5),(38.4,18)]),
    (3, 'GND', 'Вe23','Вg26','Эмиттер Q3', [(22.5,7),(22.5,3)]),
    (3, 'GND', 'Вj16','Нb25','Эмиттер Q2', [(7.5,0),(7.5,28)]),
    (3, 'GND', 'Нd25','Нd28','Q2 → Q1', []),
    (4, 'GND', 'Нf40','U2.GND','GND', [(40,26)]),
    (4, '+3V3','Нf42','U2.VCC','VCC', [(42,27.5),(47,27.5)]),
    (4, 'RF_GDO0','Нg31','U2.GDO0','D19', [(31,25)]),
    (4, 'RF_CSN','Нg32','U2.CSN','D21', [(32,24.5),(48,24.5),(48,25)]),
    (4, 'RF_SCK','Нg30','U2.SCK','D18', [(30,24)]),
    (4, 'RF_MOSI','Нg35','U2.MOSI','D22', [(35,23.5),(48.4,23.5),(48.4,24)]),
    (4, 'RF_MISO','Нg29','U2.MISO','D5', [(29,23.1),(44.8,23.1)]),
    (4, 'RF_GDO2','Нg36','U2.GDO2','D23', [(36,20.95),(47,20.95)]),
]

def node(hole):
    """Пружина объединяет пять отверстий столбца только на одной стороне канала."""
    if hole.startswith('U2.'):
        assert hole[3:] in RADIO
        return hole
    bank,row,col = hole[0],hole[1],int(hole[2:])
    assert bank in 'ВН' and row in 'jihgfedcba' and 1 <= col <= 65, hole
    return (bank, row in 'abcde', col)

def check():
    # Независимая сверка с экспортом электрической схемы, включая свободные GPIO.
    with (HERE.parent/'wiring-direct.csv').open(encoding='utf-8') as src:
        nets = {r['ref']+'.'+r['pin']:r['net'] for r in csv.DictReader(src)
                if r['ref'] not in {'J3','R7','R8'} and r['net'] not in {'FB_A','FB_B'}}
    assert set(nets) <= PINS.keys()
    assert {p for p in PINS if not p.startswith('U1.')} == {p for p in nets if not p.startswith('U1.')}
    for row in 'AB':
        for i,mark in enumerate(ROWS[row],1):
            if mark not in ('D32','D33'):
                assert nets.get(f'U1.{row}{i}') == NET_BY_MARK.get(mark), mark
    holes = [h for h in PINS.values() if not h.startswith('U2.')]
    holes += [h for _,_,a,b,_,_ in LINKS for h in [a,b] if not h.startswith('U2.')]
    assert len(set(holes))==len(holes), 'Две ножки или перемычки в одном отверстии'
    for h in holes:
        node(h)
        if START<=int(h[2:])<START+15 and h[:2] in ('Вa','Нi','Нj'):
            raise ValueError('Под корпусом ESP32: '+h)
    # Отдельный узел для каждого свободного вывода, даже при отсутствии цепи.
    labels = {}
    paths = {}
    def mark(h,net):
        n = node(h)
        assert labels.setdefault(n,net)==net, (h,net,labels[n])
        paths.setdefault(n,set())
    for pin,hole in PINS.items():
        mark(hole,nets.get(pin,pin))
    for _,net,a,b,_,_ in LINKS:
        assert node(a)!=node(b), (a,b)
        mark(a,net); mark(b,net)
        paths[node(a)].add(node(b)); paths[node(b)].add(node(a))
    for net in set(labels.values()):
        expected={n for n,label in labels.items() if label==net}
        seen=set(); todo=[next(iter(expected))]
        while todo:
            n=todo.pop()
            if n not in seen:
                seen.add(n); todo.extend(paths[n])
        assert expected==seen,(net,expected-seen)
        assert expected=={node(PINS[p]) for p in PINS if nets.get(p,p)==net}, net
    return nets

def connections():
    nets=check()
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['type','ref','net','from','to','sheet'])
    for pin,hole in PINS.items():
        w.writerow(['pin',pin,nets.get(pin,''),hole,'',4 if pin.startswith('U2.') else 1])
    for i,(page,net,a,b,_,_) in enumerate(LINKS,1):
        w.writerow(['wire',i,net,a,b,page])
    return out.getvalue()

# Схема со стороны деталей. Продольные шины показаны условно, без привязки к контактам.
PITCH=22
def xy(col,row):
    return 76+(col-1)*PITCH, 88+row*PITCH

def grid_point(h):
    if h.startswith('U2.'):
        col,row=header_pos(h[3:])
        return 46+col,23+row
    row='jihgfedcba'.index(h[1])
    return int(h[2:]),row+(2 if row>=5 else 0)+(18 if h[0]=='Н' else 0)

def pos(h):
    return xy(*grid_point(h))

def addr(h):
    return h if h.startswith('U2.') else h[0]+'·'+h[1:]

INK='#183834'
BLUE='#09658b'
GREEN='#15775d'
AMBER='#a1540c'
COLOR={'+5V':'#c14229','+3V3':'#a44b06','GND':'#24394c','RF_GDO0':'#7b54a2','RF_CSN':'#ba3867',
       'RF_SCK':'#00796c','RF_MOSI':'#996b00','RF_MISO':'#1864a6','RF_GDO2':'#486626'}

def text(x,y,s,size=15,color=INK,anchor='middle',turn=0):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" dominant-baseline="central" transform="rotate({turn} {x} {y})" font-size="{size}" fill="{color}">{escape(str(s))}</text>'

def box(x,y,w,h,fill,stroke='none',r=6):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}"/>'

def dot(x,y,r,fill,stroke='none',sw=1):
    return f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>'

def line(coords,color,width=2):
    pts=' '.join(f'{x},{y}' for x,y in coords)
    return f'<polyline points="{pts}" stroke="{color}" stroke-width="{width}" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'

def badge(x,y,w,label,color):
    return box(x-w/2,y-14,w,28,color,r=8)+text(x,y,label,16,'white')

def pin(ref):
    return addr(PINS[ref])

def part(ref,title,role,leads):
    """Корпус, ножки и метка открывают одну подсказку на каждом листе."""
    name=ref+' · '+title
    return (f'<g class="part" data-part="{ref}" tabindex="0" role="img" '
            f'aria-label="{escape(name+". "+role+". "+leads)}" data-name="{escape(name)}" '
            f'data-note="{escape(role)}" data-leads="{escape(leads)}">')

def terminal(ref,mark,shapes):
    return f'<g data-pin="{ref} · {mark} · {pin(ref)}">{shapes}</g>'

def grid(page):
    # Один набор отверстий для каждого ряда. Каждый столбец разделён на две группы.
    pat=f'p{page}'
    a=[f'<defs><g id="{pat}">']
    for i in range(65):
        a.extend([box(22*i-5.5,-5.5,11,11,'#ccdad5',r=1),box(22*i-3,-3,6,6,'#697d7b',r=1)])
    a.append('</g></defs>')
    for bank,base,caption in [('В',0,'ВЕРХНЯЯ'),('Н',18,'НИЖНЯЯ')]:
        _,y=xy(1,base)
        a += [box(14,y-45,1532,331,'#f1f5f2','#a5bdb4',13),
              box(28,y+99,1504,44,'#dde8e3','#c5d5ce',8),
              text(48,y+121,bank,23),text(1512,y+121,bank,23)]
        for offset in (0,1,2,3,4,7,8,9,10,11):
            a.append(f'<use href="#{pat}" x="76" y="{y+offset*22}"/>')
        for idx,c in enumerate('jihgfedcba'):
            for x in (43,1517):
                a.append(text(x,y+(idx+(2 if idx>4 else 0))*22,c,17))
        for col in range(1,66):
            x,_=xy(col,0)
            for yy in (y-27,y+269):
                a.append(text(x,yy,col,14 if col%5==0 else 12,INK if col%5==0 else '#657e76'))
        a.append(text(92,y+121,caption+'   /   '+bank,16,'#57726a','start'))
    for i,(label,color) in enumerate([('−','#417c9a'),('+','#be6d57')]):
        y=xy(1,14+i)[1]
        a.extend([box(14,y-11,1532,22,'#edf1ee',r=1),text(41,y,label,19,color),text(1519,y,label,19,color),
                  line([(62,y+(-10 if i==0 else 10)),(1498,y+(-10 if i==0 else 10))],color,2)])
        for k in range(1,66):
            if k%6:a.append(dot(xy(k,0)[0],y,3.8,'#b3c1bf'))
    a.append(box(985,382,439,50,'#f8fbf9','#c9dad2',10)+text(1204,407,'ПРОСТАВКА   /   ШИНЫ СВОБОДНЫ',17,'#546d65'))
    return ''.join(a)

def esp():
    x,y=pos(PINS['U1.A1'])
    a=[part('U1','ESP32 DevKit V1 · 30 pin','Контроллер ворот и света. USB-C слева.',
            '  /  '.join(f"{pin('U1.'+row+'1')} – {pin('U1.'+row+'15')}" for row in 'AB')),
       box(x-64,y-12,436,244,'#163837','#122f2e',10),
       box(x-84,y+73,62,74,'#b7c8ca','#5d757b',5),
       box(x-84,y+80,8,60,'#667d84',r=1),text(x-48,y+110,'USB-C',14,INK,'middle',-90),
       text(x+135,y+89,'ESP32   /   DEVKIT V1',22,'white'), text(x+135,y+122,'30 PIN    ·    22 – 36',17,'#90d7c4'),
       text(x+135,y+149,'USB-C  ←',15,'#b9d1cb')]
    for j in range(5):
        a.append(line([(x+330,y+48+j*28),(x+356,y+48+j*28),(x+356,y+62+j*28),(x+330,y+62+j*28)],'#d7b86d',3))
        if j<4:a.append(line([(x+330,y+62+j*28),(x+330,y+76+j*28)],'#d7b86d',3))
    for row in 'AB':
        step=1 if row=='A' else -1
        for i,mark in enumerate(ROWS[row],1):
            u,v=pos(PINS[f'U1.{row}{i}'])
            color='#ffda8d' if mark in NET_BY_MARK and mark not in ('D32','D33') else '#a7bdb7'
            a.append(terminal(f'U1.{row}{i}',mark,box(u-10,min(v,v+step*52)-9,20,70,'transparent')+
                              dot(u,v,8.5,color)+text(u,v,i,11)+text(u,v+step*34,mark,13,color,'middle',-90)))
        a.append(text(x-27,v,row,15,'#fff'))
    return ''.join(a)+'</g>'

def radio():
    x,y=xy(46,23)
    a=[part('U2','Радиомодуль CC1101','Вид со стороны штырьков. Чип снизу, SMA справа.',
            'Провода 09–16. Проверьте GND и VCC по маркировке. Питание 3,3 В.'),
       box(x-22,y-15,240,126,'#d9e6d9','#4f7d71',8),
       box(x-14,y-11,224,116,'#194570','#102f4f',7),
       dot(x+170,y+8,11,'#152c44','#e1ba64',3),
       dot(x+170,y+85,11,'#152c44','#e1ba64',3),
       box(x+192,y+26,37,44,'#c79843','#926723',2),
       box(x+228,y+30,52,36,'#e1ba64','#926723',2),
       text(x+115,y+30,'CC1101',20,'white'),text(x+115,y+59,'3,3 В',16,'#c7e7ff')]
    for k in range(7):
        a.append(line([(x+235+6*k,y+30),(x+235+6*k,y+66)],'#9e732d'))
    for i,name in enumerate(RADIO,1):
        u,v=pos('U2.'+name)
        a.append(terminal('U2.'+name,f'контакт {i}',dot(u,v,9,'#ffdea2' if i==1 else '#e4eee6')+text(u,v,i,12)))
    a.append(box(x+45,y-86,294,59,'#e1efe8','#c0d8cb',8))
    a.extend([text(x+192,y-69,'U2   /   ШТЫРЬКИ ВВЕРХ',17),text(x+192,y-44,'Чип снизу · SMA справа →',15)])
    return ''.join(a)+'</g>'

def components():
    a=[esp(),radio()]
    for i,(signal,action) in enumerate([('UP','вверх'),('DOWN','вниз'),('LIGHT','свет')],1):
        r='R'+str(i)
        gpio=next(mark for mark,net in NET_BY_MARK.items() if net==signal+'_EN')
        a.append(part(r,'Резистор 330 Ом',f'Ограничивает ток базы Q{i} ({action}).',
                      f"{gpio} → {pin(r+'.1')}   /   {pin(r+'.2')} → база Q{i}"))
        p,q=[pos(PINS[r+'.'+k]) for k in '12']
        x,y=[(u+v)/2 for u,v in zip(p,q)]
        a.extend([line([p,q],INK,3),dot(*p,7,AMBER,'white',1.5),dot(*q,7,AMBER,'white',1.5)])
        angle={1:-18.435,2:18.435,3:0}[i]
        a+=[f'<g transform="translate({x} {y}) rotate({angle})">',
            box(-9,-25,18,50,'#fae2ad','#96662a',5)]
        for k,color in enumerate(['#ed8019','#ed8019','#794a2d','#ba9138']):
            a.append(box(-9,-18+k*10,18,4,color,r=0))
        # Подписи вынесены за пути от нижнего ряда ESP32 к радио.
        label=badge(*xy(27.85,23.5),36,r,AMBER) if i==1 else badge(x+(-51 if i==2 else 51),y,43,r,AMBER)
        a+=['</g>',label,'</g>']
        ref='Q'+str(i)
        a.append(part(ref,'Транзистор BC337-40',f'Замыкает {signal} ({action}) на общий минус.',
                      '   '.join(name+' '+pin(f'{ref}.{k}') for k,name in enumerate('CBE',1))))
        x,y=pos(PINS[ref+'.2'])
        a+=[f'<path d="M{x-30} {y+15} v-14 a30 23 0 0 1 60 0 v14Z" fill="#192d34"/>',
            line([(x-26,y+14),(x+26,y+14)],'#f7a94c',3)]
        for k,name in enumerate('CBE',1):
            u,v=pos(PINS[f'{ref}.{k}'])
            a.append(terminal(f'{ref}.{k}',{'C':'Коллектор','B':'База','E':'Эмиттер'}[name],
                              dot(u,v,9,'#f9d999')+text(u,v,name,13)))
        xx=x+(60 if i!=2 else -60)
        a.extend([badge(xx,y,43,ref,INK),'</g>'])
    x,y=pos(PINS['C1.1'])
    x2,_=pos(PINS['C1.2'])
    cx=(x+x2)/2
    cy=y+round(C1_OFFSET*PITCH/2.54)
    radius=round(C1_DIAMETER*PITCH/5.08)
    a.append(part('C1','Электролит 1000 мкФ · 25 В',
                  'Питание 5 В. Отведите синий корпус к пазу, полоса минуса справа. Оставьте f15 свободным.',
                  f"Плюс {pin('C1.1')}   /   минус {pin('C1.2')}"))
    a.extend([line([(x,y),(x,cy),(x2,cy),(x2,y)],INK,3),
              dot(cx,cy,radius,'#215497','#123973',2),
              box(cx+radius-19,cy-29,10,58,'#dae9fa',r=3),
              text(cx-5,cy-19,'C1',18,'white'), text(cx-5,cy+1,'1000 мкФ',13,'white'),
              text(cx-5,cy+20,'25 В',14,'#dcf2ff'),text(cx+radius-14,cy,'−',15),
              terminal('C1.1','Плюс',dot(x,y,9,COLOR['+5V'])+text(x,y,'+',15,'white')),
              terminal('C1.2','Минус',dot(x2,y,9,INK)+text(x2,y,'−',15,'white')),'</g>'])
    x,y=pos(PINS['C3.2'])
    x2,_=pos(PINS['C3.1'])
    cx=(x+x2)/2
    w=round(C3_DIAMETER*PITCH/2.54)
    a.append(part('C3','Конденсатор 100 нФ · 104','У питания CC1101, без полярности. Пропустите h41.',
                  f"{pin('C3.2')} (GND)   /   {pin('C3.1')} (3,3 В)"))
    a+=[box(cx-w/2,y-11,w,22,'#ffdea9','#9b6b32',8),text(cx,y,'104',12,'#713919'),
        terminal('C3.2','GND',dot(x,y,6,AMBER)),terminal('C3.1','3,3 В',dot(x2,y,6,AMBER)),
        badge(*xy(45.1,19.7),34,'C3',AMBER),'</g>']
    return ''.join(a)

def external():
    # Свободные концы пяти внешних проводов. Колодки прямо в пружины не вставляем.
    a=[]
    for ref,label,c,dx,note in [
            ('J1.1','+5 В',COLOR['+5V'],-74,'Вход питания от внешней платы.'),
            ('J1.2','GND',COLOR['GND'],56,'Общий минус питания и сигналов.'),
            ('J2.1','UP',GREEN,62,'Сигнал движения вверх.'),
            ('J2.2','DOWN',BLUE,-74,'Сигнал движения вниз.'),
            ('J2.3','LIGHT','#845198',82,'Свет на 60 секунд от начала движения.')]:
        x,y=pos(PINS[ref])
        a+=[part(ref,'Провод '+label,note,'Внешняя плата ↔ '+pin(ref)),
            line([(x,y),(x+dx,y)],'white',7),line([(x,y),(x+dx,y)],c,3),
            dot(x,y,8,c,'white',1.5),badge(x+dx,y,64 if label=='GND' else 76,label,c),'</g>']
    return ''.join(a)

def cable(points,color):
    """Скругляем только изгибы, концы остаются точно в центрах отверстий."""
    def toward(p,q):
        x,y=p
        dx,dy=q[0]-x,q[1]-y
        step=min(.5,8/max(abs(dx),abs(dy),1))
        return f'{x+step*dx:.2f} {y+step*dy:.2f}'
    d='M%s %s'%points[0]
    for p,q,r in zip(points,points[1:],points[2:]):
        d+=f' L{toward(q,p)} Q{q[0]} {q[1]} {toward(q,r)}'
    d+=' L%s %s'%points[-1]
    return (f'<path d="{d}" fill="none" stroke="white" stroke-width="9"/>'
            f'<path d="{d}" fill="none" stroke="{color}" stroke-width="5.5"/>')

def radio_key():
    # Вид сверху, в том же порядке, что и гребёнка на рисунке.
    x,y=975,98
    a=[box(x,y,458,214,'#ffffff','#97b8ae',12),
       text(x+229,y+26,'CC1101  ·  вид со стороны штырьков',20)]
    for idx,(_,net,_,end,_,_) in enumerate(LINKS,1):
        if not end.startswith('U2.'):continue
        n=RADIO.index(end[3:])
        col,row=header_pos(RADIO[n])
        u,v=x+46+col*215,y+65+row*40
        a.extend([f'<g class="mapping" data-id="{idx}">',box(u-24,v-17,202,34,'#f1f6f3'),
                  badge(u,v,48,f'{idx:02d}',COLOR[net]),
                  text(u+38,v,f'→  {n+1}   {RADIO[n]}',18,INK,'start'),'</g>'])
    return ''.join(a)

def routes(page):
    a=[]; contacts=[]
    for idx,(sheet,net,start,end,_,bends) in enumerate(LINKS,1):
        if page not in (1,sheet):continue
        color=COLOR[net]
        p,q=pos(start),pos(end)
        path=[p]+[xy(*point) for point in bends]+[q]
        a.append(f'<g class="route" data-id="{idx}">{cable(path,color)}</g>')
        # Номера на обоих концах одинаковы. Все точки поверх всех проводов.
        contacts.append(f'<g class="ends" data-id="{idx}">')
        for k in [p,q]:
            contacts.extend([dot(*k,10,color,'white',1.5),text(*k,f'{idx:02d}',11.5,'white')])
        contacts.append('</g>')
    if page in (1,4):a.append(radio_key())
    return ''.join(a+contacts)

def diagram(page):
    wiring=routes(page)
    if page==1:wiring='<g class="all">'+wiring+'</g>'
    x,y=xy(1,0)
    return (f'<svg viewBox="0 0 1560 790" role="group" tabindex="-1" aria-label="Две макетки. Лист {page}" '
            f'data-x="{x}" data-y="{y}" data-pitch="{PITCH}" '
            'xmlns="http://www.w3.org/2000/svg" font-family="Arial, sans-serif" font-weight="bold">'
            +grid(page)+components()+external()+wiring+
            '<g class="spring" visibility="hidden" pointer-events="none">'
            '<rect rx="9" width="21" height="110" fill="#ffdb57" fill-opacity=".29" stroke="#ba6306" stroke-width="2"/>'
            '<rect rx="7" width="222" height="31" y="5" x="669" fill="#143d37"/>'
            '<text x="780" y="26" font-size="17" text-anchor="middle" fill="white"></text></g></svg>')

def card(title,rows):
    return '<div class="card"><h3>'+title+'</h3>'+''.join(
        '<div class="pair"><b>'+label+'</b><span>'+value+'</span></div>' for label,value in rows)+'</div>'

def parts(ref,labels):
    return card(labels,[(name, ' · '.join(addr(v) for p,v in PINS.items() if p.startswith(name+'.'))) for name in ref])

def wirecard(items,title):
    def contact(b):
        if b.startswith('U2.'):
            return f'Радиомодуль CC1101 · контакт {RADIO.index(b[3:])+1}'
        return 'Перемычка между отверстиями'
    return '<div class="card"><h3>'+title+'</h3>'+''.join(
        f'<button type="button" class="wire" aria-pressed="false" data-id="{idx}" style="--wire:{COLOR[net]}" '
        f'data-name="Провод {idx:02d} · {name}" data-note="{contact(b)}" '
        f'data-leads="{addr(a)} → {addr(b)}">'
        f'<b>{idx:02d}</b><strong>{name}</strong><span>{addr(a)} → {addr(b)}</span></button>'
        for idx,(_,net,a,b,name,_) in items)+'</div>'

def note(title,body):
    return '<div class="card detail"><h3>'+title+'</h3><p>'+body+'</p></div>'

def page_html(page):
    wires=[(i,w) for i,w in enumerate(LINKS,1) if page in (1,w[0])]
    overview=''
    if page==1:
        title='Общая разводка'
        hint='Соедините одинаковые номера в цветных кружках. В·g14 — верхняя макетка, ряд g, столбец 14. Плоской стороной BC337-40 вниз по рисунку.'
        overview=('<div class="cards jumpers">'+wirecard(wires[:8],'01–08 · Макетки · папа–папа')+
                  wirecard(wires[8:],'09–16 · CC1101 · на штырьки нужна «мама»')+'</div>')
        cards=[card('U1 · ESP32 DevKit V1', [('A · 15 пинов',pin('U1.A1')+' – '+pin('U1.A15')),
                       ('B · 15 пинов',pin('U1.B1')+' – '+pin('U1.B15')),
                       ('C1 · 1000 мкФ · 25 В','+ '+pin('C1.1')+' / − '+pin('C1.2')),
                       ('C3 · 104 · 100 нФ',pin('C3.2')+' / '+pin('C3.1'))]),
               parts(['Q1','Q2','Q3'],'BC337-40 · порядок C, B, E'),
               parts(['R1','R2','R3'],'330 Ом · через паз')]
        foot='Сначала примерьте U1 без усилия. Между рядами принято 25,4 мм. Если посадка другая, не гните ножки. Шины между платами не подключайте.'
    elif page==2:
        title='Питание и общий минус'
        hint='Собирайте без питания. Обе пары ножек идут через одно отверстие. Оставьте В·f15 и Н·h41 свободными. Шаг между ножками 5,08 мм.'
        cards=[wirecard(wires[:3],'01–03 · Вход и ESP32'),wirecard(wires[3:],'04–05 · К радиомодулю'),
               note('J1 и конденсаторы',f"+5 В → {pin('J1.1')}, GND → {pin('J1.2')}. C1 1000 мкФ 25 В, плюс {pin('C1.1')}, полоса минуса {pin('C1.2')}. Отведите корпус к пазу. C3 (104) без полярности в {pin('C3.2')} и {pin('C3.1')}.")]
        foot='Проверьте полярность C1 и отсутствие замыканий. Убедитесь, что источник 5 В допускает 1000 мкФ на выходе. Первый пуск делайте без привода.'
    elif page==3:
        title='Три выхода на общий минус'
        hint='Базы B получают команды через R1–R3. Эмиттеры E соедините с GND. Коллекторы C идут к трём отдельным проводам J2.'
        cards=[wirecard(wires,'06–08 · Общий минус'),
               card('J2 · Провода к входам', [('1 · UP / D4',pin('J2.1')),('2 · DOWN / D2',pin('J2.2')),('3 · LIGHT / D12',pin('J2.3'))]),
               note('Проверка без привода','Отсоедините J2 от ворот. Для каждого выхода используйте отдельную цепочку +5 В → 1 кОм → светодиод → выход. При старте и сбросе все три должны оставаться погашены.')]
        foot='Группы a–e и f–j разделены пазом. Не ставьте обе ножки резистора в одну группу одного столбца. На J2 не подавайте +5 В напрямую.'
    else:
        title='Приёмник CC1101'
        hint='Штырьки к вам, чип снизу, разъём антенны справа. Цифры в кружках обозначают провода. До включения сверьте GND и VCC с маркировкой модуля.'
        cards=[wirecard(wires[:4],'09–12 · Питание и сигналы'),wirecard(wires[4:],'13–16 · Сигналы'),
               card('U2 · Со стороны штырьков',[(f'{i+1} {RADIO[i]}',f'{i+2} {RADIO[i+1]}') for i in RADIO_ROWS])]
        foot='Сверьте маркировку U2. Не вставляйте 2 × 4 в общие пружины. Измерьте 3,3 В до подключения радио. Питайте от одного источника. GPIO2 и GPIO12 проверьте при старте без привода.'
    toggle='<button type="button" class="overview" aria-pressed="true">Скрыть провода</button>' if page==1 else ''
    state=' class="combined active"' if page==1 else ''
    return f'''<section id="step{page}"{state}>
    <header><div><small>ВОРОТА   /   F3   /   БЕЗ ПАЙКИ</small><h2>{title}</h2></div>
    <div class="keys"><b>В</b> верхняя <b>Н</b> нижняя <strong>0{page}</strong></div></header>
    <div class="hint">{toggle}{hint}</div>
    <p class="guidance">Наведите на деталь или коснитесь её, чтобы узнать название и выводы. Нажмите на провод, чтобы выделить оба конца.</p>
    <div class="plot">{diagram(page)}</div>
    <div class="cards">{''.join(cards)}</div><footer>{foot}</footer>{overview}</section>'''

def render():
    return (HERE/'breadboard-template.html').read_text(encoding='utf-8').replace(
        '@SHEETS@','\n'.join(page_html(p) for p in range(1,5)))

def exports():
    return {'breadboard.csv':connections(), 'breadboard.html':render()}

if __name__=='__main__':
    for name,value in exports().items():
        (HERE/name).write_text(value,encoding='utf-8')
