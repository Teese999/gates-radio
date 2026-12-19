"""Стенд с измерителем UP. Проверяем схему независимо от отрисовки."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'hardware/board'))
import breadboard as bb
import breadboard_scope as probe
from breadboard_3d import model


class Oscilloscope(unittest.TestCase):
    def test_ring(self):
        with tempfile.TemporaryDirectory() as tmp:
            binary=Path(tmp)/'scope'
            subprocess.run(['c++','-std=c++11','-Wall','-Wextra','-Werror','-Iinclude',
                            'tests/cpp/test_scope.cpp','-o',str(binary)],cwd=ROOT,check=True)
            subprocess.run([binary],check=True)

    def test_probe_nets(self):
        nets=probe.check()
        for net,refs in {
            'FB_A':'U1.A10 R10.2 R11.1 R12.1 C7.1', 'FB_B':'U1.A9 U3.1',
            'UP':'J2.1 U3.3 R9.1 R10.1', 'UP_C':'R9.2 U3.4 Q1.1',
            'REF':'U3.5 R13.2 R14.1 C6.1', 'DOWN':'J2.2 Q2.1'
        }.items():
            self.assertEqual({k for k,v in nets.items() if v==net},set(refs.split()))
        self.assertEqual([nets['U3.'+str(i)] for i in range(1,7)],
                         ['FB_B','GND','UP','UP_C','REF','+3V3'])
        for n in ('C5.1','R13.1','R12.2'):self.assertEqual(nets[n],'+3V3')
        for n in ('C5.2','C6.2','C7.2','R11.2','R14.2'):self.assertEqual(nets[n],'GND')
        for i in range(16,len(probe.LINKS)):
            with patch.object(probe,'LINKS',probe.LINKS[:i]+probe.LINKS[i+1:]),self.assertRaises(AssertionError):
                probe.check()
        with patch.dict(probe.PINS,{'J2.1':'Нe26'}),self.assertRaises(AssertionError):
            probe.check()

    def test_3d_and_sheets(self):
        data=model(True)
        wires=data['wires']
        self.assertEqual(len(wires),34)
        for w,(_,net,a,b,*_) in zip(wires,probe.LINKS):
            self.assertEqual(w['net'],net)
            self.assertEqual([p['address'] for p in w['pins']],[bb.addr(a),bb.addr(b)])
        contacts={c['ref']+'.'+p['id']:p['address'] for c in data['parts'] for p in c['pins']}
        contacts.update({w['ref']:w['pins'][0]['address'] for w in wires if w['kind']=='external'})
        self.assertEqual(contacts,{k:bb.addr(v) for k,v in probe.PINS.items()})
        self.assertEqual(contacts['J2.1'],'В·a49')
        self.assertEqual(contacts['U1.A9'],'В·b30')
        self.assertEqual(contacts['U1.A10'],'В·b31')
        drawing=probe.render()
        for r in probe.PARTS:self.assertEqual(drawing.count('data-part="'+r+'"'),4)
        self.assertEqual(drawing.count('Внешняя плата ↔ В·a49'),8)
