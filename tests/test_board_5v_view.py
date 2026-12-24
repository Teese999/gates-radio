"""Проверка 3D-макета по таблице цепей независимо от геометрии просмотрщика."""
import csv
import itertools
import json
import math
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / 'hardware'
VIEW = HW / 'board'
sys.path.insert(0, str(VIEW))
from build_viewer import bundle, render
from assembly import exports
from devkit_drawing import pinout_svg
from report import comparison, cutlist, drawings
from layout import mm, model, length_mm
import perfboard


class EmbeddedModel(HTMLParser):
    def __init__(self):
        super().__init__()
        self.capture = False
        self.payload = []
        self.dependencies = []

    def handle_starttag(self, tag, attrs):
        info = dict(attrs)
        if tag == 'script':
            self.capture = info.get('id') == 'model'
            if 'src' in info:
                self.dependencies.append(info['src'])
        if tag == 'link' and info.get('rel') == 'stylesheet':
            self.dependencies.append(info['href'])

    def handle_endtag(self, tag):
        if tag == 'script':
            self.capture = False

    def handle_data(self, data):
        if self.capture:
            self.payload.append(data)


class BoardView5V(unittest.TestCase):
    variant='omron'
    direct=False
    # По чертежам производителей. Для AFE номера в паспорте отсутствуют.
    geometry={
        'original':([0,3,5,7],3,'1 4 6 8 16 13 11 9'),
        'omron':([0,3,5,7],3,'1 4 6 8 16 13 11 9'),
        'hongfa':([0,2,3,4],2,'1 3 4 5 12 10 9 8'),
        'afe':([0,6,8,10],3,'A1 NC_A COM_A NO_A A2 NC_B COM_B NO_B'),
    }
    relays={
        'original':('1','16',[('4','6','8'),('13','11','9')]),
        'omron':('1','16',[('4','6','8'),('13','11','9')]),
        'hongfa':('1','12',[('4','3','5'),('9','10','8')]),
        'afe':('A1','A2',[('COM_A','NC_A','NO_A'),('COM_B','NC_B','NO_B')]),
    }
    @classmethod
    def setUpClass(cls):
        cls.model = model(cls.variant)
        cls.parts = {c['ref']: c for c in cls.model['components']}
        cls.pads = {(c['ref'], p['id']): tuple(p['hole']) for c in cls.parts.values() for p in c['pins']}
        cls.nets = cls.model['nets']
        with (HW / ('wiring-direct.csv' if cls.direct else 'wiring.csv')).open(encoding='utf-8') as f:
            rows=list(csv.DictReader(f))
        if cls.direct:
            cls.wiring = {(r['ref'],r['pin']):(r['net'],r['function']) for r in rows}
            return
        plus,minus,contacts=cls.relays[cls.variant];c,n,o=contacts[0];C,N,O=contacts[1]
        remap=dict(zip(('1','16','4','6','8','13','11','9'),(plus,minus,c,n,o,C,N,O)))
        cls.wiring = {(r['ref'],remap[r['pin']] if r['ref'] in ('K1','K2') else r['pin']): (r['net'],r['function']) for r in rows}

    def test_schematic_and_population(self):
        actual = {(c['ref'], p['id']): (p['net'], p['name'])
                  for c in self.parts.values() for p in c['pins'] if p['net']}
        self.assertEqual(self.wiring, actual)
        self.assertEqual(len(actual), 54 if self.direct else 80)
        self.assertEqual({ref for ref, pin in actual}, set(self.parts))
        self.assertEqual(len(self.parts), 15 if self.direct else 24)
        self.assertEqual({c['ref'] for c in self.parts.values() if not c['populated']}, {'R7', 'R8'})
        stages = [ref for _, refs, _ in self.model['stages'] for ref in refs]
        self.assertEqual(Counter(stages), Counter(self.parts.keys()))
        caps = {'C1','C3'} if self.direct else {'C1','C2','C3','C4'}
        self.assertEqual({ref for ref in self.parts if ref.startswith('C')}, caps)
        self.assertEqual(len(self.parts['U1']['pins']), 30)
        self.assertEqual(len(self.parts['U2']['pins']), 8)

    def test_devkit_30pin_headers_from_usb(self):
        c=self.parts['U1']; pins={p['id']:p for p in c['pins']}
        labels={'A':'VIN GND D13 D12 D14 D27 D26 D25 D33 D32 D35 D34 VN VP EN',
                'B':'3V3 GND D15 D2 D4 RX2 TX2 D5 D18 D19 D21 RX0 TX0 D22 D23'}
        nets={'A1':'+5V','B1':'+3V3','A2':'GND','B2':'GND',
              'A10':'FB_A','A9':'FB_B','B11':'RF_CSN','B10':'RF_GDO0','B15':'RF_GDO2',
              'B9':'RF_SCK','B8':'RF_MISO','B14':'RF_MOSI'}
        drive_pins=('B5','B4','A4') if self.direct else ('A8','A7','A6')
        nets.update(zip(drive_pins,('UP_EN','DOWN_EN','LIGHT_EN')))
        self.assertIn('USB-C',c['value']);self.assertIn('CP2102',c['value'])
        self.assertEqual(len(pins),30)
        for row,marks in labels.items():
            ordered=[pins[row+str(i)] for i in range(1,16)];self.assertEqual([p['mark'] for p in ordered],marks.split())
            x,y=ordered[0]['hole'];self.assertEqual([p['hole'] for p in ordered],[[x+i,y] for i in range(15)])
            for p in ordered:self.assertEqual(p['net'],nets.get(p['id']))
        self.assertEqual(pins['A1']['hole'][0],pins['B1']['hole'][0]);self.assertEqual(pins['B1']['hole'][1]-pins['A1']['hole'][1],10)
        self.assertAlmostEqual(math.dist(mm(pins['A1']['hole']),mm(pins['A15']['hole'])),35.56)
        self.assertEqual(c['size'][:2],[51.0,28.0])

    def test_output_packages_and_orientation(self):
        for i,channel in enumerate(('UP','DOWN','LIGHT'),1):
            c=self.parts[f'Q{i}']; p=c['pins']
            if i<3:
                self.assertEqual((c['kind'],c['value']),('npn','BC337'))
                names=['C','B','E']; nets=['COIL_'+channel,'B_'+channel,'GND']
                self.assertLess(c['size'][0],5.2)
            else:
                self.assertEqual((c['kind'],c['value']),('mos','AO3400A'))
                names=['G','S','D']; nets=['G_LIGHT','GND','LIGHT']
            self.assertEqual([(a['id'],a['name'],a['net']) for a in p],list(zip('123',names,nets)))
            # Физические выводы от 1 к 3 идут по прямой с шагом макетки, с учётом поворота корпуса.
            dx,dy=[(1,0),(0,1),(-1,0),(0,-1)][c.get('turn',0)]
            x,y=p[0]['hole'];self.assertEqual([a['hole'] for a in p],[[x+j*dx,y+j*dy] for j in range(3)])
        if self.variant=='hongfa':
            with (HW/'wiring-hongfa.csv').open() as f:
                self.assertEqual(self.wiring,{(r['ref'],r['pin']):(r['net'],r['function']) for r in csv.DictReader(f)})

    def test_holes_and_bodies(self):
        board = self.model['board']
        self.assertEqual(len(self.pads), len(set(self.pads.values())))
        for pad in self.pads.values():
            col, row = pad
            self.assertTrue(1 <= col <= board['cols'] and 1 <= row <= board['rows'])
            self.assertGreater(min(math.dist(mm(pad,board), m) for m in board['mounts']), 2.78)
        for a, b in itertools.combinations(self.parts.values(), 2):
            gaps = [abs(u-v) - (a.get('bounds',a['size'])[i] + b.get('bounds',b['size'])[i])/2
                    for i, (u, v) in enumerate(zip(a['center'], b['center']))]
            self.assertGreaterEqual(max(gaps), 0, (a['ref'], b['ref']))
        for c in self.parts.values():
            x,y=c['center'];w,h=c.get('bounds',c['size'])[:2]
            self.assertTrue(0<=x-w/2<=x+w/2<=board['width'] and 0<=y-h/2<=y+h/2<=board['depth'])
            if self.variant in ('direct','inset'):
                for mx,my in board['mounts']:
                    gap=math.hypot(max(0,abs(mx-x)-w/2),max(0,abs(my-y)-h/2))
                    self.assertGreater(gap,3.2,c['ref'])
        if self.direct:return
        for ref in ('K1','K2'):
            dxs, height, pins=self.geometry[self.variant]; pins=pins.split(); comp=self.parts[ref]; q=comp.get('turn',0)
            pad={p['id']:p for p in comp['pins']}
            def physical(p): return [v+o for v,o in zip(mm(p['hole']),p.get('drillOffset',[0,0]))]
            x0,y0=physical(pad[pins[0]])
            for i,num in enumerate(pins):
                x,y=physical(pad[num]);u,v=[(x-x0,y-y0),(y-y0,x0-x),(x0-x,y0-y),(y0-y,x-x0)][q]
                self.assertAlmostEqual(u,([0,15.2,20.2,25.2] if self.variant=='afe' else [n*2.54 for n in dxs])[i%4],places=4)
                self.assertAlmostEqual(v,-(7.6 if self.variant=='afe' else height*2.54)*(i//4),places=4)

    def test_independent_collectors_even_when_both_gpios_are_high(self):
        plus,minus,poles=self.relays[self.variant]
        for ref,dir in [('K1','UP'),('K2','DOWN')]:
            self.assertEqual(self.wiring[ref,plus],('+5V','COIL+'))
            self.assertEqual(self.wiring[ref,minus],('COIL_'+dir,'COIL−'))
        for up,down in itertools.product((False,True),repeat=2):
            edges=[]
            for ref,on in [('K1',up),('K2',down)]:
                for common,nc,no in poles:
                    edges.append([self.wiring.get((ref,p),(None,None))[0] for p in (common,no if on else nc)])
            live={'GND'}
            for _ in edges:
                for a,b in edges:
                    if a and b and (a in live or b in live): live.update([a,b])
            self.assertEqual([x in live for x in ('UP','DOWN','+5V')],[up and not down,down and not up,False])

    def test_connected_routes_and_clearances(self):
        board = self.model['board']
        pads = {tuple(2*(i-1) for i in pos): end for end,pos in self.pads.items()}
        used = {}
        occupied_wires=set()
        lengths=[]
        self.assertEqual(set(self.nets), {net for net, _ in self.wiring.values()})
        for name, net in self.nets.items():
            ends = {tuple(v) for v in net['ends']}
            self.assertEqual(ends, {e for e,(n,_) in self.wiring.items() if n == name})
            # У шины есть дополнительный узел разветвления на самой плате.
            self.assertEqual(len(net['paths']), len(ends)-1+int('solderPads' in net))
            for label,(col,row) in net.get('taps',{}).items():
                ends.add(('BUS',label))
                pos=(2*(col-1),2*(row-1))
                self.assertNotIn(pos,pads)
                pads[pos]=('BUS',label)
            neighbors = {e:set() for e in ends}
            for path in net['paths']:
                a, b = map(tuple, path['ends'])
                neighbors[a].add(b)
                neighbors[b].add(a)
                points = path['points']
                pts=set()
                def xyz(p):return (p[0]*1.27,p[1]*1.27,-1.-p[2]*1.35)
                real=[xyz(p) for p in points]; length=sum(math.dist(u,v) for u,v in zip(real,real[1:]))
                bare=path.get('bare',False)
                if path.get('sleeved'):
                    self.assertIn(name,('UP_EN','DOWN_EN'))
                    self.assertEqual({q[2] for q in points},{-.45})
                elif bare:
                    self.assertEqual(name,'GND')
                    self.assertEqual({q[2] for q in points},{-.5})
                else:
                    length+=sum(-q[2]-.08 for q in (real[0],real[-1]))+sum(math.hypot(*v) for v in path.get('offsets',[]))
                self.assertAlmostEqual(length,length_mm(path),places=6);lengths.append(length)
                self.assertEqual(pads[tuple(points[0][:2])], a)
                self.assertEqual(pads[tuple(points[-1][:2])], b)
                for start, finish in zip(points, points[1:]):
                    if path.get('sleeved'):
                        # У диагональной ножки проверяем зазор до всех чужих выводов.
                        x,y,_=start
                        dx,dy=finish[0]-x,finish[1]-y
                        for (u,v),pin in pads.items():
                            if pin in (a,b): continue
                            t=max(0,min(1,((u-x)*dx+(v-y)*dy)/(dx*dx+dy*dy)))
                            self.assertGreater(math.hypot(u-x-t*dx,v-y-t*dy)*1.27,1.5,(pin,name))
                        continue
                    delta = [y-x for x,y in zip(start, finish)]
                    self.assertEqual(sum(d!=0 for d in delta), 1)
                    for step in range(1+max(map(abs, delta))):
                        x,y,z = (x + step*((d>0)-(d<0)) for x,d in zip(start, delta))
                        self.assertTrue(0<=x<=2*(board['cols']-1) and 0<=y<=2*(board['rows']-1) and (z==-.5 if bare else 0<=z<3))
                        if bare and (x,y) in pads:
                            # Каждая площадка под лужёной жилой электрически соединена с шиной.
                            tap=pads[x,y]
                            self.assertIn(tap,ends)
                            neighbors[a].add(tap)
                            neighbors[tap].add(a)
                        elif (x,y) in pads: self.assertIn(pads[x,y], {a,b})
                        else:pts.add((x,y,z))
                        self.assertEqual(used.setdefault((x,y,z),name),name)
                        self.assertGreater(min(math.dist(mm((1+x/2,1+y/2),board), m) for m in board['mounts']), 3.2)
                self.assertFalse(pts & occupied_wires,(name,a,b));occupied_wires.update(pts)
            reached=set()
            stack=[next(iter(ends))]
            while stack:
                e=stack.pop()
                if e in reached: continue
                reached.add(e)
                stack.extend(neighbors[e]-reached)
            self.assertEqual(reached, ends)
        expected=27 if self.model['variant']=='perf80' else 34 if self.direct else 56
        self.assertEqual(sum(len(n['paths']) for n in self.nets.values()),expected)

        stats=self.model['metrics']
        self.assertAlmostEqual(sum(lengths),stats['total_mm'],places=3)
        self.assertAlmostEqual(max(lengths),stats['max_mm'],places=3)
        self.assertEqual(sum(v>50 for v in lengths),stats['over50'])


class DirectBoard(BoardView5V):
    variant='direct'
    direct=True

    def test_power_and_radio_without_extra_capacitors(self):
        previous = self.variant=='f2'
        for ref,kind,value,rail in [('C1','electro','100 µF / 10 V','+5V'), ('C3','ceramic','100 nF','+3V3')]:
            part=self.parts[ref]
            self.assertEqual((part['kind'],part['value']), (kind,value))
            self.assertEqual([p['net'] for p in part['pins']], [rail,'GND'])
        self.assertEqual([p['name'] for p in self.parts['C1']['pins']], ['+','−'])
        self.assertEqual(self.pads['C1','1'],(3,20) if previous else (2,17))
        self.assertEqual(self.pads['C1','2'],(4,20) if previous else (3,17))
        def connected(rail, first, second):
            self.assertTrue(any(set(map(tuple,w['ends']))=={first,second} and not w.get('optional')
                                for w in self.nets[rail]['paths']), (rail,first,second))
        for pin,rail,contact,header in [('1','+3V3','VCC','B1'), ('2','GND','GND','B2')]:
            radio=('U2',contact)
            connected(rail, ('U1',header), radio)
            connected(rail, ('C3',pin), radio)
            x,y=self.pads[radio]
            self.assertEqual(self.pads['C3',pin],(x,y-2) if previous else (x+2,y))
        for pin,rail in [('1','+5V'), ('2','GND')]:
            connected(rail, ('J1',pin), ('C1',pin))

    def test_output_packages_and_orientation(self):
        for i,net in enumerate(('UP','DOWN','LIGHT'),1):
            c=self.parts[f'Q{i}']
            self.assertEqual((c['kind'],c['value'],c['turn']),('npn','BC337-40',0))
            pins=c['pins']
            names=[(x['id'],x['name'],x['net']) for x in pins]
            base='B_'+net
            self.assertEqual(names,list(zip('123','CBE',(net,base,'GND'))))
            x,y=pins[0]['hole']
            self.assertEqual([p['hole'] for p in pins],[[x+j,y] for j in range(3)])
        self.assertFalse(any(c['kind'] in {'relay','mos','diode'} for c in self.parts.values()))

    def test_independent_collectors_even_when_both_gpios_are_high(self):
        # Вычисляем установившееся состояние из реальных цепей CSV, без подстановки целевой функции.
        nets={k:v[0] for k,v in self.wiring.items()}
        for i in (1,2,3):
            q=f'Q{i}';r=f'R{i}'
            self.assertEqual(nets[q,'2'],nets[r,'2'])
            self.assertEqual({end for end,n in nets.items() if n==nets[q,'2']},{(q,'2'),(r,'2')})
            self.assertNotIn(f'R{i+3}',self.parts)
            self.assertEqual(self.parts[r]['value'],'330 Ω')
        for up,down,light in itertools.product((False,True),repeat=3):
            high={nets['U1',pin] for pin,state in zip(('B5','B4','A4'),(up,down,light)) if state}
            driven={nets[r,'2'] for r in ('R1','R2','R3') if nets[r,'1'] in high}
            low={'GND'}
            for i in (1,2,3):
                q=f'Q{i}'
                if nets[q,'2'] in driven:low.add(nets[q,'1'])
            self.assertEqual([nets['J2',str(i)] in low for i in (1,2,3)],
                             [up, down, light])
            self.assertFalse({'+5V','+3V3'} & low)

    def test_assembly_without_reserve(self):
        files=exports(self.model,(HW/'direct-drivers.svg').read_text())
        if self.variant=='direct':
            for name,content in files.items():self.assertEqual((VIEW/name).read_text(),content)
        if self.variant=='inset':
            self.assertEqual((VIEW/'assembly.csv').read_text(),files['assembly.csv'])
        rows=list(csv.DictReader(files['assembly.csv'].splitlines()))
        self.assertEqual([int(r['wire']) for r in rows],list(range(1,35)))
        self.assertEqual([int(r['wire']) for r in rows if int(r['optional'])],list(range(28,35)))
        self.assertEqual([int(r['wire']) for r in rows if int(r['component_lead'])],[3,12,25,26,27])
        if self.variant!='f2':
            self.assertEqual([(r['from'],r['to']) for r in rows[4:7]],
                             [('C1.2','Q1.3'),('Q1.3','Q2.3'),('Q2.3','Q3.3')])
        reserve={'R7','R8','J3'}
        models=bundle()
        working=models['working'] if self.variant=='direct' else models['alternates'][self.variant]
        self.assertEqual({p['ref'] for p in working['components']},set(self.parts)-reserve)
        self.assertEqual({r for _,refs,_ in working['stages'] for r in refs},set(self.parts)-reserve)
        self.assertEqual(working['metrics']['count'],27)
        self.assertEqual(len(working['nets']),18)
        self.assertEqual({(name, *['.'.join(e) for e in w['ends']]) for name,n in working['nets'].items() for w in n['paths']},
                         {(r['net'],r['from'],r['to']) for r in rows if r['optional']=='0'})
        self.assertEqual({(c['ref'],p['id'],p['net']) for c in working['components'] for p in c['pins'] if p['net']},
                         {(ref,id,name) for name,n in working['nets'].items() for ref,id in n['ends']})
        fixed={e for e in self.wiring if e[0] not in reserve}
        edges={}
        for row in rows:
            a,b=[tuple(row[k].split('.')) for k in ('from','to')]
            for k,e in zip(('from','to'),(a,b)):
                self.assertEqual(self.pads[e],(int(row[k+'_col']),int(row[k+'_row'])))
                self.assertEqual(self.wiring[e][0],row['net'])
            self.assertEqual(row['optional']=='1',bool({a[0],b[0]} & reserve))
            if row['optional']=='0':
                edges.setdefault(a,set()).add(b);edges.setdefault(b,set()).add(a)
        for net in self.nets:
            ends={p for p in fixed if self.wiring[p][0]==net}
            live={next(iter(ends))}
            for _ in ends:
                live.update(*(edges.get(p,set()) for p in list(live)))
            self.assertEqual(live,ends)
        self.assertEqual(len(edges),len(fixed)-2)  # FB_A/B остаются только на U1.


class InsetBoard(DirectBoard): variant='inset'
class PreviousBoard(DirectBoard): variant='f2'
class HongfaBoard(BoardView5V): variant='hongfa'
class AfeBoard(BoardView5V): variant='afe'
class ReferenceBoard(BoardView5V): variant='original'


class Perfboard(unittest.TestCase):
    direct=True
    test_connected_routes_and_clearances=BoardView5V.test_connected_routes_and_clearances
    test_output_packages_and_orientation=DirectBoard.test_output_packages_and_orientation

    @classmethod
    def setUpClass(cls):
        cls.model=perfboard.model()
        cls.parts={c['ref']:c for c in cls.model['components']}
        cls.pads={(c['ref'],p['id']):tuple(p['hole']) for c in cls.parts.values() for p in c['pins']}
        cls.nets=cls.model['nets']
        with (HW/'wiring-perf80.csv').open() as f:
            cls.wiring={(r['ref'],r['pin']):(r['net'],r['function']) for r in csv.DictReader(f)}

    def test_perf80_firmware_matches_model(self):
        names=dict(UP_EN='Up',DOWN_EN='Down',LIGHT_EN='Light',RF_CSN='RadioCS',
                   RF_GDO0='RadioGDO0',RF_GDO2='RadioGDO2',RF_MOSI='RadioMOSI',
                   RF_MISO='RadioMISO',RF_SCK='RadioSCK')
        pins={p['net']:p['mark'][1:] for p in self.parts['U1']['pins'] if p['net'] in names}
        code=['#include "BoardPins.h"']
        for net,name in names.items():
            code.append(f'static_assert(BoardPins::{name} == {pins[net]}, "{net}");')
        subprocess.run(['c++','-std=c++11','-DGATE_PERF80','-Iinclude','-x','c++','-fsyntax-only','-'],
                       input='\n'.join(code),text=True,cwd=ROOT,check=True)
        for label in ('M13','P13','Q13','N13','I13'):
            self.assertIsNone(next(p['net'] for p in self.parts['U1']['pins'] if p['address']==label))

    def test_fixed_routes(self):
        rows=list(csv.DictReader((VIEW/'perfboard.csv').read_text().splitlines()))
        self.assertEqual([(r['hole'],r['via'],r['destination'],r['lead']) for r in rows if r['wire'] in ('13','15','18','19','20','21')],
            [('J3','J4 T4 T18','R18','0'),('H3','H1 V1 V20','R20','0'),('I3','I2 U2 U19','R19','0'),
             ('H15','','F13','1'),('K15','H14','G13','1'),('N15','','F3','0')])
        self.assertEqual([(r['hole'],r['destination']) for r in rows[2:4]],[('S15','R17'),('R17','C13')])

    def test_registration_and_fit(self):
        b=self.model['board']
        self.assertEqual((b['width'],b['depth'],b['letters'],b['rows']),(60,80,'ABCDEFGHIJKLMNOPQRSTUV',27))
        self.assertEqual(len(b['mounts']),4)
        self.assertEqual(len(self.parts),11)
        self.assertEqual([c['ref'] for c in self.parts.values() if c['kind']=='terminal'],['J5'])
        self.assertEqual({r for _,refs,_ in self.model['stages'] for r in refs},set(self.parts))
        self.assertEqual([(p['address'],p['net']) for p in self.parts['J5']['pins']],
            [('D26','+5V'),('F26','GND'),('H26','UP'),('J26','DOWN'),('L26','LIGHT')])
        self.assertEqual(len(set(self.pads.values())),len(self.pads))
        for col,row in self.pads.values():
            self.assertTrue(1<=col<=22 and 1<=row<=27)
        for a,bp in itertools.combinations(self.parts.values(),2):
            gaps=[abs(u-v)-(a['bounds'][i]+bp['bounds'][i])/2 for i,(u,v) in enumerate(zip(a['center'],bp['center']))]
            self.assertGreater(max(gaps),.5,(a['ref'],bp['ref']))
        for c in self.parts.values():
            x,y=c['center']
            w,h=c['bounds'][:2]
            for mx,my in b['mounts']:
                self.assertGreater(math.hypot(max(0,abs(mx-x)-w/2),max(0,abs(my-y)-h/2)),3.2)
            self.assertTrue(0<y-h/2<y+h/2<80 and x-w/2>=0)
            if c['ref']!='U2':
                self.assertLess(x+w/2,60)
            else:
                self.assertEqual(c['turn'],0)
                self.assertAlmostEqual(x+w/2-60,8.1,delta=.1)
                self.assertAlmostEqual(x+21.2-60,16.1,delta=.1)
        self.assertEqual(self.parts['C1']['value'],'1000 µF / 25 V')
        self.assertEqual(self.parts['C1']['size'],[12.5,12.5,20])
        for ref in ('C1','C3'):
            self.assertEqual(math.dist(self.pads[ref,'1'],self.pads[ref,'2']),2)
        self.assertEqual({p['id']:p['address'] for p in self.parts['U2']['pins']},
            dict(GND='Q17',VCC='R17',GDO0='Q18',CSN='R18',SCK='Q19',MOSI='R19',MISO='Q20',GDO2='R20'))
        self.assertEqual([(p['mark'],p['address']) for p in self.parts['U1']['pins'][::15]],[('VIN','C3'),('3V3','C13')])

    def test_soldered_transistors(self):
        for i,cols in enumerate(('GHI','JKL','MNO'),1):
            pins=self.parts[f'Q{i}']['pins']
            self.assertEqual([(p['name'],p['address']) for p in pins],
                             [(name,col+'19') for name,col in zip('CBE',cols)])
            self.assertEqual(self.parts[f'R{i}']['pins'][1]['address'],cols[1]+'18')

    def test_ground_bus(self):
        g=self.nets['GND']
        self.assertEqual([(p['id'],p['address'],p['net']) for p in self.parts['U1']['pins'] if p['mark']=='GND'],
                         [('A2','D3',None),('B2','D13','GND')])
        self.assertEqual([e for e in g['ends'] if e[0]=='U1'],[['U1','B2']])
        self.assertEqual(g['solderPads'],[[4,r] for r in range(13,22)]+[[c,21] for c in range(5,16)])
        self.assertEqual(g['paths'][0]['points'],[[6,24,-.5],[6,40,-.5],[28,40,-.5]])
        self.assertEqual([w['length_mm'] for w in g['paths'] if w.get('bare')],[48.26,2.54,12.7,5.08,5.08,5.08])
        self.assertEqual([w['ends'] for w in g['paths'] if not w.get('bare')],
            [[['U1','B2'],['U2','GND']],[['U2','GND'],['C3','2']]])
        occupied={hole for pin,hole in self.pads.items() if self.wiring.get(pin,('NC',))[0]!='GND'}
        for w in g['paths']:
            if not w.get('bare'):continue
            for a,b in zip(w['points'],w['points'][1:]):
                for col in range(min(a[0],b[0])//2+1,max(a[0],b[0])//2+2):
                    for row in range(min(a[1],b[1])//2+1,max(a[1],b[1])//2+2):
                        self.assertNotIn((col,row),occupied)

    def test_published_sheets(self):
        self.assertEqual(bundle()['default'],'perf80')
        self.assertEqual((VIEW/'esp32-perf80.svg').read_text(),pinout_svg(self.model))
        for file,data in perfboard.exports(self.model).items():
            self.assertEqual((VIEW/file).read_text(),data)
        rows=list(csv.DictReader((VIEW/'perfboard.csv').read_text().splitlines()))
        self.assertEqual(len(rows),27)
        self.assertEqual([(r['wire'],r['hole'],r['destination']) for r in rows if r['wire'] in ('1','7','22','23','24')],
            [('1','C19','D26'),('7','F26','F21'),('22','H26','G19'),('23','J26','J19'),('24','L26','M19')])
        self.assertEqual([(r['hole'],r['destination']) for r in rows if r['bare']=='1'],
            [('D13','O21'),('E19','D19'),('F26','F21'),('I19','I21'),('L19','L21'),('O19','O21')])
        self.assertEqual((rows[4]['from'],rows[4]['via']),('U1.B2','D19 D21 F21 I21 L21'))
        for row in rows:
            for side,key in [('from','hole'),('to','destination')]:
                pin=tuple(row[side].split('.'))
                if pin[0]=='BUS':
                    self.assertEqual(row['net'],'GND')
                    self.assertEqual(row[key],perfboard.address(self.nets['GND']['taps'][pin[1]]))
                    continue
                self.assertEqual(row[key],perfboard.address(self.pads[pin]))
                self.assertEqual(row['net'],self.wiring[pin][0])


class PublishedLayouts(unittest.TestCase):
    def test_compact_route_and_connector(self):
        layouts=bundle()
        layouts_3d=layouts['variants']
        compact=layouts_3d['direct']
        for key,depth,rows in [('direct',60,23), ('inset',70,27)]:
            plan=layouts_3d[key]
            self.assertEqual(plan['nets'],compact['nets'])
            self.assertEqual([p['hole'] for c in plan['components'] for p in c['pins']],
                             [p['hole'] for c in compact['components'] for p in c['pins']])
            b=plan['board']
            self.assertEqual((b['width'],b['depth'],b['cols'],b['rows']),(60,depth,23,rows))
            radio=next(p for p in plan['components'] if p['ref']=='U2')
            self.assertEqual(radio['turn'],1)
            self.assertEqual([p['hole'] for p in radio['pins'][:2]],[[17,14],[17,15]])
            self.assertAlmostEqual(radio['center'][1]+21.2-depth,7.2 if key=='direct' else -2.9,delta=.1)
        working=layouts['working']['metrics']
        self.assertEqual(working,layouts['alternates']['inset']['metrics'])
        self.assertLess(working['total_mm'],.67*layouts['alternates']['f2']['metrics']['total_mm'])
        self.assertLess(working['max_mm'],50)

    def test_published_view_is_current_and_offline(self):
        html=(VIEW/'index.html').read_text(encoding='utf-8')
        self.assertEqual(html, render())
        page=EmbeddedModel()
        page.feed(html)
        self.assertEqual(page.dependencies, [])
        models=bundle()
        self.assertEqual(json.loads(''.join(page.payload)),json.loads(json.dumps(models)))
        for k,m in models['variants'].items():
            if k!='original':self.assertLess(m['metrics']['total_mm'],models['variants']['original']['metrics']['total_mm'])
        for path,fn in [('jumpers.csv',cutlist),('comparison.md',comparison),('comparison.svg',drawings)]:
            self.assertEqual((VIEW/path).read_text(),fn(models))
        self.assertEqual((VIEW/'esp32-30pin.svg').read_text(),pinout_svg())
        rows=list(csv.DictReader(cutlist(models).splitlines()))
        for k,m in models['variants'].items():
            wires=[r for r in rows if r['layout']==k];self.assertEqual(len(wires),27 if k=='perf80' else 34 if k in ("direct","inset","f2") else 56)
            self.assertAlmostEqual(sum(float(r['length_mm']) for r in wires),m['metrics']['total_mm'],delta=.01)
            self.assertEqual(sum(int(r['adjacent_bridge']) for r in wires),m['metrics']['adjacent'])
        self.assertIn('href="hardware/board/index.html"', (ROOT/'index.html').read_text(encoding='utf-8'))
