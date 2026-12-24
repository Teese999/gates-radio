"""Автономный монтажный лист и список пайки для макетки с изолированными площадками."""
import csv
import io
import json
from pathlib import Path
from layout import routing_pads

HERE = Path(__file__).resolve().parent


def steps(model):
    # Номера перемычек одинаковы в PDF, интерактивном листе и CSV.
    wires = {name: n['paths'] for name, n in model['nets'].items()}
    def group(*names):
        return [(name,w) for name in names for w in wires[name] if not w.get('optional')]
    ground = group('GND')
    extra = [(n,w) for n,paths in wires.items() for w in paths if w.get('optional')]
    pages = [
        ('Питание модулей', 'Плюс C1 соединяет J1.1 и VIN. От 3V3 ведите провод к VCC радио. Туда же загните вывод 1 конденсатора C3. Шины 5 В и 3,3 В должны быть разделены.', group('+5V','+3V3')),
        ('Общий минус · 1 из 2', 'Полоса на C1 отмечает минус. Соединения 05–07 можно сделать одним проводом от минуса C1 через три эмиттера. Оголите только точки пайки.', ground[:5]),
        ('Общий минус · 2 из 2', 'От B2 на ESP32 проведите общий минус прямо к GND радио. Сюда же загните вывод 2 конденсатора C3. Проверьте, что он не касается VCC.', ground[5:]),
        ('Радиомодуль CC1101', 'Сверьте подписи своего модуля с листом 02. На виде снизу гребёнка зеркальна. Не меняйте местами MISO и MOSI.', group('RF_CSN','RF_GDO0','RF_GDO2','RF_SCK','RF_MISO','RF_MOSI')),
        ('Команды и клеммы', 'B5 — GPIO4 вверх, B4 — GPIO2 вниз, A4 — GPIO12 свет. К J2 подключайте только коллекторы. Не подавайте +5 В на J2.', group('UP_EN','DOWN_EN','LIGHT_EN','UP','DOWN','LIGHT')),
        ('Базы транзисторов', 'Загните вывод 2 каждого резистора к базе под ним. Проверьте три независимые пары. Подтяжки к минусу находятся внутри ESP32.', group('B_UP','B_DOWN','B_LIGHT')),
        ('Резерв датчика', 'Сейчас пропустите весь лист. R7 и R8 оставьте пустыми. Перед подключением датчика согласуйте уровни с входами ESP32 на 3,3 В.', extra),
    ]
    if model['nets']['GND'].get('taps'):
        pages[1]=('Шина GND и питание', '', ground[:3])
        pages[2]=('Отводы к транзисторам и радио', '', ground[3:])
    assert len({id(w) for _,_,ws in pages for _,w in ws}) == sum(len(v) for v in wires.values())
    pads = routing_pads(model)
    def end(e):
        return ['.'.join(e), *pads[tuple(e)]]
    result = []
    number = 0
    for name,note,ws in pages:
        rows = []
        for net,w in ws:
            number += 1
            # Короткий прямой участок у самой платы можно сделать выводом детали.
            pts = w['points']
            lead = (not w.get('optional') and len(pts)==2 and pts[0][2]==pts[1][2]==0
                    and w['length_mm']<=10 and any(e[0][0] in 'RC' for e in w['ends']))
            rows.append(dict(lead=lead,id=number, net=net, a=end(w['ends'][0]), b=end(w['ends'][1]),
                             points=w['points'], mm=w['length_mm'], optional=bool(w.get('optional'))))
            if w.get('bare'):
                rows[-1].update(bare=True,lead=w['ends'][0][0][0] in 'CQ')
            if w.get('sleeved'):
                rows[-1]['lead']=True
            if w.get('via'):
                rows[-1]['via']=w['via']
        result.append(dict(name=name,note=note,wires=rows))
    return result


def exports(model, circuit):
    groups=steps(model)
    data = dict(groups=groups,parts={c['ref']:c for c in model['components']},board=model['board'])
    page = (HERE/'assembly-template.html').read_text(encoding='utf-8')
    page = page.replace('@DATA@',json.dumps(data,ensure_ascii=False,separators=(',',':')).replace('<','\\u003c')).replace('@CIRCUIT@',circuit)
    out=io.StringIO()
    w=csv.writer(out,lineterminator='\n')
    w.writerow(['wire','sheet','net','from','from_col','from_row','to','to_col','to_row','length_mm','optional','component_lead'])
    for num,group in enumerate(groups,3):
        for row in group['wires']:
            w.writerow([row['id'],num,row['net'],*row['a'],*row['b'],row['mm'],int(row['optional']),int(row['lead'])])
    return {'assembly.html':page,'assembly.csv':out.getvalue()}
