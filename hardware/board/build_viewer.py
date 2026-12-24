"""Сборка автономного HTML без CDN и запросов file:// к данным."""
import json
from pathlib import Path
from layout import model, without_reserve
from footprints import RELAYS
import perfboard

HERE = Path(__file__).resolve().parent


def bundle():
    variants={'perf80':perfboard.model()}
    variants.update({key:model(key) for key in ('direct','inset','f2',*RELAYS,'original')})
    return dict(default='perf80',variants=variants,working=without_reserve(variants['direct']),
                alternates={k:without_reserve(variants[k]) for k in ('inset','f2')})


def standalone(name, models):
    text = (HERE / (name+'.html')).read_text(encoding='utf-8')
    three = (HERE.parent/'legacy-main/board/vendor/three.min.js').read_text(encoding='utf-8')
    license_text = (HERE/'three.LICENSE.txt').read_text(encoding='utf-8')
    script = (HERE/(name+'.js')).read_text(encoding='utf-8')
    components = (HERE/'components.js').read_text(encoding='utf-8')
    assert script.count('/* @COMPONENTS@ */') == 1
    content = {'/* @STYLE@ */': (HERE/'viewer.css').read_text(encoding='utf-8'),
               '@MODEL@': json.dumps(models, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'),
               '/* @THREE@ */': '/*\n' + license_text + '*/\n' + three,
               '/* @JS@ */': script.replace('/* @COMPONENTS@ */\n',components)}
    for key, value in content.items():
        assert text.count(key) == 1
        text = text.replace(key, value)
    return text


def render(models=None):
    return standalone('viewer', models or bundle())


def render_breadboard():
    from breadboard_3d import model as breadboard_model
    return standalone('breadboard-viewer', breadboard_model())


if __name__ == '__main__':
    from report import write_reports
    from breadboard import exports as breadboard_exports
    models=bundle()
    (HERE/'index.html').write_text(render(models), encoding='utf-8')
    (HERE/'breadboard-3d.html').write_text(render_breadboard(), encoding='utf-8')
    write_reports(models, HERE)
    for name,value in perfboard.exports(models['variants']['perf80']).items():
        (HERE/name).write_text(value,encoding="utf-8")
    for name,value in breadboard_exports().items():
        (HERE/name).write_text(value,encoding="utf-8")
