"""Посадочные места. Координата привязки — первый вывод, ориентации даны сверху."""
from copy import deepcopy
from layout import BOARD, mm, placement
from export_schematic import HONGFA_PINS

PITCH = BOARD['pitch']
# Порядок в строке от катушки к дальнему контакту. Чертежи производителей даны снизу.
RELAYS = {
    'omron': ('Omron G5V-2-H1 DC5', [20.5, 10.1, 11.5], [0,3,5,7], 3, 3.5,
              ['1','4','6','8','16','13','11','9'], ['COIL+','COM_A','NC_A','NO_A','COIL−','COM_B','NC_B','NO_B']),
    'hongfa': ('Hongfa HFD3/5', [15, 7.5, 9], [0,2,3,4], 2, 6.35/PITCH,
               [n for n,_ in HONGFA_PINS], [role for _,role in HONGFA_PINS]),
    'afe': ('AFE BPM2-SS-205L', [29.3, 12.8, 20.4], [0,6,8,10], 3, 5,
            ['A1','NC_A','COM_A','NO_A','A2','NC_B','COM_B','NO_B'], ['COIL+','NC_A','COM_A','NO_A','COIL−','NC_B','COM_B','NO_B']),
}
LABELS = {'omron':['OMRON','G5V-2-H1','DC 5V'], 'hongfa':['HONGFA','HFD3/5','DC 5V'], 'afe':['AFE','BPM2-SS-205L','DC 5V']}

def rot(x, y, q):
    return ((x,y),(-y,x),(-x,-y),(y,-x))[q % 4]

def templates(variant, *, pinout=None):
    parts = placement(variant=='direct', pinout=pinout)
    for c in parts:
        anchor = c['pins'][0]['hole']
        orig = mm(anchor)
        center = [(v-o)/PITCH for v,o in zip(c['center'],orig)]
        for p in c['pins']:
            p['offset'] = [v-o for v,o in zip(p['hole'],anchor)]
        if c['kind'] == 'relay':
            name,size,columns,rows,cx,ids,roles = RELAYS[variant]
            by_role = {p['name']:p for p in c['pins']}
            c.update(value=name, size=size, marking=LABELS[variant], anchorPin=ids[0]); center=[cx,-rows/2]
            c['pins']=[dict(id=i, name=role, net=by_role[role]['net'], schematicPin=by_role[role]['id'],
                            offset=[columns[j%4], -rows*(j//4)]) for j,(i,role) in enumerate(zip(ids,roles))]
            if variant=='afe':
                # Ось корпуса посередине массива. Смещения от ближайшего узла 2,54 мм,
                # в мм, для рисунка сверления 15,2 + 5 + 5 мм × 7,6 мм.
                for j,p in enumerate(c['pins']):
                    p['drillOffset'] = [[.1,.06,-.02,-.1][j%4], -.01 if j<4 else .01]
                c['about'] += ' Имена контактов условные. Для этого исполнения нужен свой рисунок отверстий.'
            if variant=='hongfa': c['about'] += ' Катушка полярная. Вывод 1 получает +5 В, вывод 12 идёт к ключу.'
        c['origin'] = list(anchor); c['centerOffset'] = center
    return parts

def assemble(templates_, poses, board=BOARD):
    result=deepcopy(templates_)
    for c in result:
        x,y,q=poses.get(c['ref'], [*c['origin'],0]); c['turn']=q
        dx,dy=rot(*c.pop('centerOffset'),q); c['center']=mm([x+dx,y+dy],board); c.pop('origin')
        w,d,h=c['size']; c['bounds']=[d,w,h] if q%2 else [w,d,h]
        for p in c['pins']:
            i,j=rot(*p.pop('offset'),q); p['hole']=[x+i,y+j]
            if 'drillOffset' in p: p['drillOffset']=list(rot(*p['drillOffset'],q))
    return result
