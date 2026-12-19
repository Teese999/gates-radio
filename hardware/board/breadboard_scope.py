"""Съёмный измеритель UP. Один список контактов для 2D, PDF, CSV и 3D."""
import breadboard as bb
from breadboard import addr, pos, xy, box, dot, badge, line, text, part, card, wirecard, note

# Вид сверху. Переходник DBV → DIP-6, pin 1 снизу слева.
# Для резисторов указаны первые три цветные полосы, четвёртая коричневая (1%).
PARTS = {
    'U3': ('INA181A2', 'Усилитель тока', 'Переходник SOT-23-6 → DIP-6 с шагом рядов 7,62 мм. Точка у вывода 1. Проверьте нумерацию переходника.',
           'Вe42 Вe43 Вe44 Вf44 Вf43 Вf42', 'FB_B GND UP UP_C REF +3V3', 'OUT GND IN+ IN− REF VS'),
    'R9': ('1 Ом', 'Шунт', 'Включён последовательно между UP и коллектором Q1. К выводам подключены IN+ и IN−.',
           'Вe49 Вf49','UP UP_C','109'),
    'R10': ('22 кОм', 'Вход', 'От UP к делителю GPIO32. Не соединяйте UP с GPIO напрямую.',
            'Вc49 Вc53','UP FB_A','223'),
    'R11': ('15 кОм', 'Делитель', 'Нижнее плечо делителя напряжения, от GPIO32 к GND.',
            'Вe53 Вf53','FB_A GND','153'),
    'R12': ('100 кОм', 'Смещение', 'От 3V3 к GPIO32. Поднимает уровень при замкнутом UP.',
            'Вa53 Вa57','FB_A +3V3','104'),
    'R13': ('1 кОм', 'Опора', 'От 3V3 к REF усилителя U3.',
            'Вj42 Вj38','+3V3 REF','102'),
    'R14': ('100 Ом', 'Опора', 'От REF к GND. С R13 задаёт около 0,30 В при нулевом токе.',
            'Вf38 Вe38','REF GND','101'),
    'C5': ('100 нФ','Питание','Керамика 104 у вывода VS усилителя U3. Шаг 2,54 мм.',
           'Вg42 Вg41','+3V3 GND','104'),
    'C6': ('100 нФ','Опора','Керамика 104 между REF и GND. Разведите ножки на 5,08 мм.',
           'Вh43 Вh41','REF GND','104'),
    'C7': ('1 нФ','Вход','Керамика 102 на входе GPIO32. Шаг 2,54 мм.',
           'Вd53 Вd54','FB_A GND','102')
}
PINS = {**bb.PINS, 'J2.1':'Вa49'}
NETS = {'Q1.1':'UP_C', 'U1.A10':'FB_A', 'U1.A9':'FB_B'}
for ref,(_,_,_,holes,nets,_) in PARTS.items():
    for idx,(h,n) in enumerate(zip(holes.split(),nets.split()),1):
        PINS[f'{ref}.{idx}']=h
        NETS[f'{ref}.{idx}']=n

bb.COLOR.update(UP='#137356', UP_C='#975620', FB_A='#1966ac', FB_B='#9f3c7b', REF='#6044a4')
LINKS = [(1,*w[1:]) for w in bb.LINKS] + [
    (2,'UP','Вd44','Вd49','IN+ · UP',[]),
    (2,'UP_C','Вg44','Вg49','IN− · Q1',[]),
    (2,'UP_C','Вj49','Нa26','Шунт → Q1',[(46.6,0),(46.6,12.5),(37.9,12.5),(37.9,28.98)]),
    (2,'FB_B','Вb42','Вc30','Ток · D33',[(39,10),(39,9)]),
    (2,'FB_A','Вb53','Вe31','Линия · D32',[(52.5,10),(52.5,9.5),(46,9.5),(46,11.6),(36.7,11.6),(36.7,7)]),
    (3,'REF','Вi38','Вi43','REF · U3',[]),
    (3,'GND','Вd38','Вd43','GND · U3',[]),
    (3,'GND','Вi41','Вc43','Минус C5, C6',[(40,1.8),(40,9)]),
    (3,'GND','Вc38','Нj40','Общий минус',[(38.5,9),(38.5,18)]),
    (4,'GND','Вb54','Вg53','Минус C7',[(54.5,10),(54.5,3)]),
    (4,'GND','Вj53','Нh40','GND · R11',[(58,0),(58,17.4),(39.45,17.4),(39.45,20)]),
    (4,'+3V3','Вi42','Нh41','Питание U3',[(45.5,1.6),(45.5,18.3),(42.6,18.3),(42.6,20)]),
    (4,'+3V3','Вc57','Нj41','Смещение D32',[(57,16.6),(41,16.6)])
]
PALETTE = ['#1a1b22','#824622','#cf3530','#f58a26','#edc02b','#168452','#2863ba','#923aab','#858585','#fcfcf6']

def check():
    return bb.verify(PINS,LINKS,{**bb.check(),**NETS})

def details(ref):
    value,caption,role,holes,_,code=PARTS[ref]
    if ref=='U3':
        return value, code.split()
    if ref.startswith('C'):
        title='Конденсатор '
    else:
        title='Шунт ' if ref=='R9' else 'Резистор '
    return title+value,[NETS[ref+'.1'],NETS[ref+'.2']]

def bands(code):
    # 1 Ом = 10 × 0,1. Золото обозначает множитель 0,1.
    return [PALETTE[int(code[0])],PALETTE[int(code[1])],
            '#c3a24e' if code=='109' else PALETTE[int(code[2])],PALETTE[1]]

def drawing():
    a=[]
    for ref,(_,_,about,holes,_,code) in PARTS.items():
        name,labels=details(ref)
        leads='  /  '.join(f'{k} {addr(h)}' for k,h in zip(labels,holes.split()))
        a.append(part(ref,name,about,leads))
        if ref=='U3':
            x,y=xy(43,5.5)
            a.extend([box(x-34,y-44,68,88,'#20574b'),box(x-22,y-17,44,34,'#1c2530'),
                      text(x,y,'U3',18,'white'),dot(x-16,y+11,3,'#fadb8e')])
        else:
            p,q=map(pos,holes.split())
            x,y=[(u+v)/2 for u,v in zip(p,q)]
            if ref.startswith('R'):
                a.extend([line([p,q],bb.INK,3),f'<g transform="translate({x} {y}) rotate({90 if p[0]==q[0] else 0})">',
                          box(-25,-9,50,18,'#f3d9a8','#a77c4a')])
                for i,color in enumerate(bands(code)):
                    a.append(box(-18+i*10,-9,5,18,color,r=0))
                a.append('</g>')
            else:
                w=abs(p[0]-q[0])+16
                a.append(box(x-w/2,y-8,w,16,'#f5c77e','#975620'))
            dx,dy={'R9':(-31,0),'R10':(0,-22),'R11':(-29,0),'R12':(87,0),
                   'R13':(-81,0),'R14':(-29,0),'C5':(-64,0),'C6':(49,0),'C7':(54,0)}[ref]
            a.append(badge(x+dx,y+dy,36 if len(ref)==3 else 30,ref,bb.AMBER))
        for i,(h,label) in enumerate(zip(holes.split(),labels),1):
            x,y=pos(h)
            a.append(f'<g data-pin="{ref}.{i} · {label} · {addr(h)}">')
            a.append(dot(x,y,8 if ref=='U3' else 5,'#ffdea2' if ref=='U3' else bb.AMBER,'white'))
            if ref=='U3':a.append(text(x,y,i,12))
            a.append('</g>')
        a.append('</g>')
    return ''.join(a)

def sheet(page):
    wires=[(i,w) for i,w in enumerate(LINKS,1) if page in (1,w[0])]
    def parts(title,refs):
        return card(title,[(r+' · '+PARTS[r][0], ' → '.join(map(addr,PARTS[r][3].split()))) for r in refs])
    overview=toggle=''
    state=''
    if page==1:
        title='Осциллограф на линии UP'
        hint='При отключённом питании уберите UP из Н·a26. Новый вход UP — В·a49. В Н·a26 идёт только провод 19. Провода 01–16 остаются на месте.'
        cards=[parts('Вход и шунт',['R9','R10','R11','R12']),parts('Питание и опора',['R13','R14','C5','C6']),
               card('U3 · INA181A2 и C7',[('1, 2, 3','В·e42 / e43 / e44'),('4, 5, 6','В·f44 / f43 / f42'),('C7 · 1 нФ','В·d53 → В·d54')])]
        foot='Сначала проверьте всё на столе без ворот. Только изолированное питание 5 В. Не соединяйте линии напрямую с выводами ESP32. Установка U3 показана на листе 02.'
        toggle='<button type="button" class="overview" aria-pressed="true">Скрыть провода</button>'
        state=' class="combined active"'
        overview='<div class="cards jumpers">'+''.join(wirecard(wires[a:b],name) for a,b,name in
            [(16,21,'17–21 · Измерение'),(21,29,'22–29 · Опора и питание'),(0,8,'01–08 · База'),(8,16,'09–16 · Радио')])+'</div>'
    elif page==2:
        title='Шунт и входы ESP32'
        hint='U3 ставьте поперёк паза. Вывод 1 снизу слева. Убедитесь, что 1 Ом стоит между IN+ и IN−. Снимите прямое подключение UP к Q1.'
        cards=[wirecard(wires[:3],'17–19 · Ток через Q1'),wirecard(wires[3:],'20–21 · К ESP32'),
               card('U3 · SOT-23-6 → DIP-6',[(f'{i+1} {k} · {addr(h)}',f'{6-i} {s} · {addr(j)}')
                    for i,(k,h,s,j) in enumerate(zip(['OUT','GND','IN+'],['Вe42','Вe43','Вe44'],['VS','REF','IN−'],['Вf42','Вf43','Вf44']))])]
        foot='Чтобы проверить DOWN, обесточьте стенд. Верните UP в Н·a26, перенесите DOWN из Н·a23 в В·a49, а конец 19 из Н·a26 в Н·a23. Не объединяйте UP и DOWN.'
    elif page==3:
        title='Опорное напряжение и земля'
        hint='Проверьте маркировку U3. Нужен INA181A2 в корпусе DBV. У варианта SC70 другое расположение ножек. Провода 17–21 остаются на месте.'
        cards=[wirecard(wires[:2],'22–23 · Опорный делитель'),wirecard(wires[2:],'24–25 · Общий минус'),
               parts('Узел REF и фильтры',['R13','R14','C5','C6'])]
        foot='С5 и С6 — керамика 104 без полярности. У C6 между выводами два шага. После сборки проверьте напряжение REF относительно GND, ожидается около 0,30 В.'
    else:
        title='Делитель и питание 3,3 В'
        hint='Провода 28 и 29 идут на 3,3 В, не на 5 В. Перед проверкой отключите все три сигнальных провода привода. Новые соединения 17–29 — папа–папа.'
        cards=[wirecard(wires[:2],'26–27 · Общий минус'),wirecard(wires[2:],'28–29 · От ESP32'),
               parts('Делитель напряжения',['R10','R11','R12','C7'])]
        foot='Имитатор UP для стола — от +5 В через отдельный резистор 1 кОм к В·a49. Прямая перемычка с +5 В недопустима. При включении Q1 ожидается около 5 мА.'
    return f'''<section id="step{page}"{state}>
    <header><div><small>ВОРОТА   /   F3   /   ИЗМЕРЕНИЕ</small><h2>{title}</h2></div>
    <div class="keys"><b>В</b> верхняя <b>Н</b> нижняя <strong>0{page}</strong></div></header>
    <div class="hint">{toggle}{hint}</div>
    <p class="guidance">Нажмите на провод для подсветки. Наведите на деталь или коснитесь её, чтобы узнать номинал и контакты.</p>
    <div class="plot">{bb.diagram(page,PINS,LINKS,drawing())}</div>
    <div class="cards">{''.join(cards)}</div><footer>{foot}</footer>{overview}</section>'''

def render():
    check()
    html=(bb.HERE/'breadboard-template.html').read_text(encoding='utf-8')
    nav='''<span>Осциллограф · UP</span><button data-page="1">01 Схема</button><button data-page="2">02 Шунт</button>
    <button data-page="3">03 Опора</button><button data-page="4">04 Питание</button>
    <a href="breadboard-3d.html?scope"><b>Осциллограф в 3D ↗</b></a><a href="breadboard-scope.pdf">PDF ↗</a>
    <a href="breadboard.html">База · 01–16 ↗</a>'''
    html=html[:html.index('<span>Две макетки')]+nav+html[html.index('</nav>'):]
    return (html.replace('@SHEETS@','\n'.join(sheet(i) for i in range(1,5)))
                .replace('Две макетки · Контроллер ворот F3','Измерение на UP · F3')
                .replace('page===4 ? .57 : .36','page===3 ? .61 : page===4 ? .78 : .69')
                .replace('show(1);', 'show(1);window.addEventListener("resize",()=>show(pages.findIndex(p=>p.classList.contains("active"))+1));'))

def exports():
    return {'breadboard-scope.csv':bb.connections(PINS,LINKS,check()),'breadboard-scope.html':render()}
