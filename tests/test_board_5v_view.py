"""Проверка 3D-макета по таблице цепей независимо от геометрии просмотрщика."""
import csv
import itertools
import json
import math
from collections import Counter
from html.parser import HTMLParser
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
HW = ROOT / 'hardware'
VIEW = HW / 'board'
sys.path.insert(0, str(VIEW))
from build_viewer import render
from layout import mm, model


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
    @classmethod
    def setUpClass(cls):
        cls.model = model()
        cls.parts = {c['ref']: c for c in cls.model['components']}
        cls.pads = {(c['ref'], p['id']): tuple(p['hole']) for c in cls.parts.values() for p in c['pins']}
        cls.nets = cls.model['nets']
        with (HW / 'wiring.csv').open(encoding='utf-8') as f:
            cls.wiring = {(r['ref'], r['pin']): (r['net'], r['function']) for r in csv.DictReader(f)}

    def test_schematic_and_population(self):
        actual = {(c['ref'], p['id']): (p['net'], p['name'])
                  for c in self.parts.values() for p in c['pins'] if p['net']}
        self.assertEqual(self.wiring, actual)
        self.assertEqual(len(actual), 81)
        self.assertEqual({ref for ref, pin in actual}, set(self.parts))
        self.assertEqual(len(self.parts), 24)
        self.assertEqual({c['ref'] for c in self.parts.values() if not c['populated']}, {'R7', 'R8'})
        stages = [ref for _, refs, _ in self.model['stages'] for ref in refs]
        self.assertEqual(Counter(stages), Counter(self.parts.keys()))
        self.assertEqual(len(self.parts['U1']['pins']), 38)
        self.assertEqual(len(self.parts['U2']['pins']), 8)

    def test_holes_and_bodies(self):
        board = self.model['board']
        self.assertEqual(len(self.pads), len(set(self.pads.values())))
        for pad in self.pads.values():
            col, row = pad
            self.assertTrue(1 <= col <= board['cols'] and 1 <= row <= board['rows'])
            self.assertGreater(min(math.dist(mm(pad), m) for m in board['mounts']), 2.78)
        for a, b in itertools.combinations(self.parts.values(), 2):
            gaps = [abs(u-v) - (a['size'][i] + b['size'][i])/2
                    for i, (u, v) in enumerate(zip(a['center'], b['center']))]
            self.assertGreaterEqual(max(gaps), 0, (a['ref'], b['ref']))
        for ref in ['K1', 'K2']:
            p1 = self.pads[ref, '1']
            for index, (high, low) in zip([0, 3, 5, 7], [('1','16'), ('4','13'), ('6','11'), ('8','9')]):
                self.assertEqual(self.pads[ref, high], (p1[0]+index, p1[1]))
                self.assertEqual(self.pads[ref, low], (p1[0]+index, p1[1]-3))
            self.assertNotIn((ref, '6'), self.wiring)
            self.assertNotIn((ref, '9'), self.wiring)

    def test_connected_routes_and_clearances(self):
        board = self.model['board']
        pads = {tuple(2*(i-1) for i in pos): end for end,pos in self.pads.items()}
        used = {}
        self.assertEqual(set(self.nets), {net for net, _ in self.wiring.values()})
        for name, net in self.nets.items():
            ends = {tuple(v) for v in net['ends']}
            self.assertEqual(ends, {e for e,(n,_) in self.wiring.items() if n == name})
            self.assertEqual(len(net['paths']), len(ends)-1)
            neighbors = {e:set() for e in ends}
            for path in net['paths']:
                a, b = map(tuple, path['ends'])
                neighbors[a].add(b)
                neighbors[b].add(a)
                points = path['points']
                self.assertEqual(pads[tuple(points[0][:2])], a)
                self.assertEqual(pads[tuple(points[-1][:2])], b)
                for start, finish in zip(points, points[1:]):
                    delta = [y-x for x,y in zip(start, finish)]
                    self.assertEqual(sum(d!=0 for d in delta), 1)
                    for step in range(1+max(map(abs, delta))):
                        x,y,z = (x + step*((d>0)-(d<0)) for x,d in zip(start, delta))
                        self.assertTrue(0<=x<=2*(board['cols']-1) and 0<=y<=2*(board['rows']-1) and 0<=z<3)
                        if (x,y) in pads: self.assertIn(pads[x,y], {a,b})
                        self.assertEqual(used.setdefault((x,y,z),name),name)
                        self.assertGreater(min(math.dist(mm((1+x/2,1+y/2)), m) for m in board['mounts']), 3.2)
            reached=set()
            stack=[next(iter(ends))]
            while stack:
                e=stack.pop()
                if e in reached: continue
                reached.add(e)
                stack.extend(neighbors[e]-reached)
            self.assertEqual(reached, ends)
        self.assertEqual(sum(len(n['paths']) for n in self.nets.values()),57)

    def test_published_view_is_current_and_offline(self):
        html=(VIEW/'index.html').read_text(encoding='utf-8')
        self.assertEqual(html, render())
        page=EmbeddedModel()
        page.feed(html)
        self.assertEqual(page.dependencies, [])
        self.assertEqual(json.loads(''.join(page.payload)), json.loads(json.dumps(self.model)))
        self.assertIn('href="hardware/board/index.html"', (ROOT/'index.html').read_text(encoding='utf-8'))
