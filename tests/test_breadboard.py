"""Проверки двух беспаечных макеток, включая перемычки между ними."""
import csv
import io
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

BOARD=Path(__file__).resolve().parents[1]/'hardware'/'board'
sys.path.insert(0,str(BOARD))
import breadboard as bb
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

    def test_real_connections(self):
        self.assertEqual(len(bb.check()),45)
        for i,control in enumerate(('B5','B4','A4'),1):
            pairs=[(f'U1.{control}',f'R{i}.1'),(f'R{i}.2',f'Q{i}.2'),(f'Q{i}.1',f'J2.{i}')]
            for a,b in pairs:
                self.assertEqual(bb.node(bb.PINS[a]),bb.node(bb.PINS[b]))
            self.assertNotEqual(bb.node(bb.PINS[f'R{i}.1']),bb.node(bb.PINS[f'R{i}.2']))
        self.assertEqual(len(bb.LINKS),16)
        self.assertEqual({w[3] for w in bb.LINKS[8:]},{'U2.'+n for n in bb.RADIO})

    def test_catches_shared_clip_duplicate_hole_and_open_wire(self):
        for point in ['Нj41','Нg40']:
            with patch.dict(bb.PINS,{'C3.2':point}),self.assertRaises(AssertionError):
                bb.check()
        for i in range(len(bb.LINKS)):
            with patch.object(bb,'LINKS',bb.LINKS[:i]+bb.LINKS[i+1:]),self.assertRaises(AssertionError):
                bb.check()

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
