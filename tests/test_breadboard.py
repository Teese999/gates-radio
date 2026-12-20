"""Проверки двух беспаечных макеток, включая перемычки между ними."""
import csv
import io
import sys
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

BOARD=Path(__file__).resolve().parents[1]/'hardware'/'board'
sys.path.insert(0,str(BOARD))
import breadboard as bb
import breadboard_3d
from build_viewer import render_breadboard
from layout import placement


class Breadboard(unittest.TestCase):
    def test_legacy_geometry_and_actual_pinout(self):
        for row,bank in [('A','Вb'),('B','Нh')]:
            self.assertEqual([bb.PINS[f'U1.{row}{i}'] for i in range(1,16)],
                             [bank+str(i) for i in range(22,37)])
        self.assertEqual(bb.node('Вb22'),bb.node('Вe22'))
        self.assertNotEqual(bb.node('Вb22'),bb.node('Вh22'))
        self.assertNotEqual(bb.node('Вb22'),bb.node('Нb22'))
        self.assertEqual(bb.node('Нh22'),bb.node('Нf22'))
        self.assertEqual([i for i,(_,_,a,b,*_) in enumerate(bb.LINKS,1)
                          if a[0]=='В' and b[0]=='Н'],[3,7])
        radio=next(p for p in placement(direct=True) if p['ref']=='U2')
        self.assertEqual(tuple(p['id'] for p in radio['pins']),bb.RADIO)

    def test_radio_header_side_sma_right(self):
        # Вид на выступающие штырьки. При неподвижном SMA меняется порядок
        # рядов, но ни колонки, ни назначение перемычек не переставляются.
        rows = [(('MISO','Нg29'),('GDO2','Нg36')),
                (('SCK','Нg30'),('MOSI','Нg35')),
                (('GDO0','Нg31'),('CSN','Нg32')),
                (('GND','Нf40'),('VCC','Нf42'))]
        data = breadboard_3d.model()
        radio = next(c for c in data['parts'] if c['ref']=='U2')
        pins = {p['id']:p['hole'] for p in radio['pins']}
        paths = {b:a for _,_,a,b,*_ in bb.LINKS}
        for r,row in enumerate(rows):
            for col,(name,origin) in enumerate(row):
                self.assertEqual(pins[name],(46+col,23+r))
                self.assertEqual(paths['U2.'+name],origin)
                self.assertEqual(bb.header_pos(name),(col,r))
        board = data['board']
        self.assertAlmostEqual(radio['center'][1],board['depth']/2+10*board['pitch'])

    def test_real_connections(self):
        self.assertEqual(len(bb.check()),45)
        for i,control in enumerate(('B5','B4','A4'),1):
            pairs=[(f'U1.{control}',f'R{i}.1'),(f'R{i}.2',f'Q{i}.2'),(f'Q{i}.1',f'J2.{i}')]
            for a,b in pairs:
                self.assertEqual(bb.node(bb.PINS[a]),bb.node(bb.PINS[b]))
            self.assertNotEqual(bb.node(bb.PINS[f'R{i}.1']),bb.node(bb.PINS[f'R{i}.2']))
        self.assertEqual(len(bb.LINKS),16)
        self.assertEqual({w[3] for w in bb.LINKS[8:]},{'U2.'+n for n in bb.RADIO})

    def test_capacitors_and_clearance(self):
        parts={c['ref']:c for c in breadboard_3d.model()['parts']}
        c1,c3=parts['C1'],parts['C3']
        self.assertEqual(c1['value'],'1000 µF / 25 V')
        self.assertEqual(c3['value'],'100 nF')
        self.assertEqual([(p['address'],p['net']) for p in c1['pins']],
                         [('В·f14','+5V'),('В·f16','GND')])
        self.assertEqual([(p['address'],p['net']) for p in c3['pins']],
                         [('Н·h42','+3V3'),('Н·h40','GND')])
        for c in (c1,c3):
            a,b=[p['hole'] for p in c['pins']]
            self.assertEqual((abs(a[0]-b[0]),a[1]-b[1]),(2,0))
        occupied=set(bb.PINS.values())|{h for _,_,a,b,*_ in bb.LINKS for h in (a,b)}
        self.assertFalse({'Вf15','Нh41'} & occupied)
        # Питание и радио должны попасть в нужные пружины с обеих сторон C3.
        self.assertEqual([bb.LINKS[i-1][3] for i in (4,5)],['Нj42','Нj40'])
        self.assertEqual([bb.LINKS[i-1][2] for i in (9,10)],['Нf40','Нf42'])
        self.assertEqual(bb.PINS['J1.1'],'Вh14')
        self.assertEqual(bb.LINKS[0][2],'Вg14')
        # Ширина корпуса перемычки в 3D — 2,22 мм.
        self.assertGreater(c1['offset']+2.54,c1['size'][0]/2+1.11)
        self.assertGreater(2*2.54,c3['size'][1]/2+1.11)
        u1=parts['U1']
        self.assertGreater(c3['center'][0]-c3['size'][0]/2,u1['center'][0]+u1['size'][0]/2)
        self.assertGreater(u1['center'][0]-u1['size'][0]/2,c1['center'][0]+c1['size'][0]/2)
        self.assertEqual(next(p for p in placement(direct=True) if p['ref']=='C1')['value'],
                         '100 µF / 10 V')

    def test_catches_shared_clip_duplicate_hole_and_open_wire(self):
        for point in ['Нi42','Нf40']:
            with patch.dict(bb.PINS,{'C3.2':point}),self.assertRaises(AssertionError):
                bb.check()
        for i in range(len(bb.LINKS)):
            with patch.object(bb,'LINKS',bb.LINKS[:i]+bb.LINKS[i+1:]),self.assertRaises(AssertionError):
                bb.check()

    def test_wire_ends_and_part_details_on_each_sheet(self):
        for sheet in range(1,5):
            board=ET.fromstring(bb.diagram(sheet))
            groups={el.get('data-part'):el for el in board.iter() if el.get('data-part')}
            parts={p if p.startswith('J') else p.split('.')[0] for p in bb.PINS}
            self.assertEqual(groups.keys(),parts)
            for ref,group in groups.items():
                self.assertIn(ref,group.get('data-name'))
                self.assertTrue(group.get('data-note') and group.get('data-leads'))
                if not ref.startswith('U'):
                    for p,h in bb.PINS.items():
                        if p==ref or p.startswith(ref+'.'):
                            self.assertIn(bb.addr(h),group.get('data-leads'))
            ends={int(el.get('data-id')):el for el in board.iter() if el.get('class')=='ends'}
            expected={i:(a,b) for i,(page,_,a,b,*_) in enumerate(bb.LINKS,1) if sheet in (1,page)}
            self.assertEqual(ends.keys(),expected.keys())
            for i,(a,b) in expected.items():
                markers=ends[i].findall('{*}text')
                self.assertEqual([el.text for el in markers],[f'{i:02d}']*2)
                self.assertEqual([(int(el.get('x')),int(el.get('y'))) for el in markers],[bb.pos(a),bb.pos(b)])
                if b.startswith('U2.'):
                    legend=board.find(f'.//*[@class="mapping"][@data-id="{i}"]')
                    self.assertIn(f'{bb.RADIO.index(b[3:])+1}   {b[3:]}',''.join(legend.itertext()))

    def test_published_diagrams(self):
        files=bb.exports()
        for name,value in files.items():
            self.assertEqual((BOARD/name).read_text(encoding='utf-8'),value)
        page=files['breadboard.html']
        self.assertEqual(page.count('<section id="step'),4)
        self.assertNotIn('@SHEETS@',page)
        for data in csv.DictReader(io.StringIO(files['breadboard.csv'])):
            if data['type']=='wire' or data['ref'].startswith(('J','R','C','Q')):
                self.assertIn(bb.addr(data['from']),page)
            if data['type']=='wire':
                self.assertIn(bb.addr(data['to']),page)

    def test_3d_contacts_match_two_boards_and_csv(self):
        data=breadboard_3d.model()
        parts={c['ref']:c for c in data['parts']}
        self.assertEqual(set(parts),{'Q1','Q2','Q3','C1','C3','R1','R2','R3','U1','U2'})
        contacts={c['ref']+'.'+p['id']:p for c in parts.values() for p in c['pins']}
        jumpers=[c for c in data['wires'] if c['kind']=='jumper']
        contacts.update({w['ref']:w['pins'][0] for w in data['wires'] if w['kind']=='external'})
        self.assertEqual(contacts.keys(),bb.PINS.keys())
        self.assertEqual(len(jumpers),16)
        for key,p in contacts.items():
            h=bb.PINS[key]
            self.assertEqual(p['address'],bb.addr(h))
            self.assertEqual(bb.xy(*p['hole']),bb.pos(h))
        for c,(_,net,a,b,*_) in zip(jumpers,bb.LINKS):
            self.assertEqual(c['net'],net)
            self.assertEqual([p['address'] for p in c['pins']],[bb.addr(a),bb.addr(b)])
            self.assertEqual([bb.xy(*p['hole']) for p in c['pins']],[bb.pos(a),bb.pos(b)])
        self.assertEqual(contacts['U1.A1']['hole'],(22,10))
        self.assertEqual(contacts['U1.B1']['hole'],(22,20))
        self.assertEqual([p['hole'] for p in parts['R1']['pins']],[(26,22),(27,25)])
        self.assertEqual([p['hole'] for p in parts['R2']['pins']],[(25,22),(24,25)])
        self.assertEqual([p['hole'] for p in parts['R3']['pins']],[(25,7),(25,4)])
        for i in '123':
            self.assertEqual(parts['R'+i]['value'],'330 Ω')
            self.assertEqual(parts['R'+i]['caption'],parts['Q'+i]['caption'])
            self.assertEqual([p['name'] for p in parts['Q'+i]['pins']],list('CBE'))

    def test_3d_standalone(self):
        page=(BOARD/'breadboard-3d.html').read_text(encoding='utf-8')
        self.assertEqual(page,render_breadboard())
        self.assertNotIn('<script src=',page)
        self.assertNotIn('/* @COMPONENTS@ */',page)
        self.assertIn('href="breadboard-3d.html"',bb.render())
        self.assertIn('href="breadboard.html"',page)
