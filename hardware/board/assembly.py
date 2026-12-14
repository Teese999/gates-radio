"""Автономный монтажный лист и список пайки для макетки с изолированными площадками."""
import csv
import io
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def steps(model):
    # Номера перемычек одинаковы в PDF, интерактивном листе и CSV.
    wires = {name: n['paths'] for name, n in model['nets'].items()}
    def group(*names):
        return [(name,w) for name in names for w in wires[name] if not w.get('optional')]
    ground = group('GND')
    extra = [(n,w) for n,paths in wires.items() for w in paths if w.get('optional')]
    pages = [
        ('Питание модулей', 'Сначала прозвоните +5 В и 3,3 В. Шины разделены. На VCC радиомодуля подают только 3,3 В.', group('+5V','+3V3')),
        ('Общий минус · 1 из 2', 'Начните у входа J1. Все точки на этом листе входят в одну цепь GND.', ground[:8]),
        ('Общий минус · 2 из 2', 'Проверьте связь всех пяти эмиттеров, обоих GND платы ESP32 и GND радиомодуля с J1.2.', ground[8:]),
        ('Радиомодуль CC1101', 'Сверьте подписи своего модуля с листом 02. На виде снизу гребёнка зеркальна. Не меняйте местами MISO и MOSI.', group('RF_CSN','RF_GDO0','RF_GDO2','RF_SCK','RF_MISO','RF_MOSI')),
        ('Команды и клеммы', 'Только коллекторы Q1, Q2 и Q3 идут к J2. Между контактами J2 и питанием +5 В перемычек нет.', group('UP_EN','DOWN_EN','LIGHT_EN','UP','DOWN','LIGHT')),
        ('Вверх и блокировка Q1', 'При команде вниз Q4 отводит ток базы Q1 на минус. Не пропустите связь между коллектором Q4 и базой Q1.', group('B_UP','B_LOCK_UP')),
        ('Вниз и свет', 'При команде вверх Q5 блокирует Q2. Свет управляется отдельно через Q3 с GPIO27.', group('B_DOWN','B_LOCK_DOWN','B_LIGHT')),
        ('Резерв датчика', 'Сейчас пропустите весь лист. R7 и R8 оставьте пустыми. Перед подключением датчика согласуйте уровни с входами ESP32 на 3,3 В.', extra),
    ]
    assert len({id(w) for _,_,ws in pages for _,w in ws}) == sum(len(v) for v in wires.values())
    pads = {(c['ref'],p['id']):p['hole'] for c in model['components'] for p in c['pins']}
    def end(e):
        return ['.'.join(e), *pads[tuple(e)]]
    result = []
    number = 0
    for name,note,ws in pages:
        rows = []
        for net,w in ws:
            number += 1
            rows.append(dict(id=number, net=net, a=end(w['ends'][0]), b=end(w['ends'][1]),
                             points=w['points'], mm=w['length_mm'], optional=bool(w.get('optional'))))
        result.append(dict(name=name,note=note,wires=rows))
    return result


def exports(model, circuit):
    groups=steps(model)
    data = dict(groups=groups,parts={c['ref']:c for c in model['components']},board=model['board'])
    page = (HERE/'assembly-template.html').read_text(encoding='utf-8')
    page = page.replace('@DATA@',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')).replace('@CIRCUIT@',circuit)
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['wire','sheet','net','from','from_col','from_row','to','to_col','to_row','length_mm','optional'])
    for num,group in enumerate(groups,3):
        for row in group['wires']:
            w.writerow([row['id'],num,row['net'],*row['a'],*row['b'],row['mm'],int(row['optional'])])
    return {'assembly.html':page,'assembly.csv':out.getvalue()}
