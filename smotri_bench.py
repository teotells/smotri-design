#!/usr/bin/env python3
"""Offline diagnostic for smotri-design. Run with python3 smotri_bench.py /path/to/repo > run.json.
Runs the target's CLI in subprocesses. Use only with a trusted checkout.
With --strict, exit 1 if a scored case fails. Unscored comparisons are observations.
"""
import argparse
import ast
from collections import Counter
import json
from pathlib import Path
import subprocess
import sys

# Reviewer-defined kit allowlists, not labels in the project. Restrict to existing kits.
# Condensed requests written by the reviewer after inspecting the skill, not a holdout.
CASES = {
    'E01': ('commerce checkout', 'Интернет-магазин керамики. Выбор объёма, глазури и количества чашек с проверкой остатка'),
    'E02': ('admin service', 'Админка команды. Смена роли участника с расчётом стоимости подписки'),
    'E03': ('landing commerce service', 'Сайт типографии с калькулятором тиража, оптовой скидкой и доставкой'),
    'E04': ('admin', 'Очередь обращений. Массовая передача открытых возвратов сотруднику'),
    'E05': ('service', 'Бронирование переговорной на время по вместимости и доступности'),
    'E06': ('mobile', 'Мобильное приложение обходчика. Ввод и исправление показаний счётчиков офлайн'),
    'E07': ('media', 'Лонгрид со сноской и возвратом к месту чтения'),
    'E08': ('landing commerce corporate', 'Сайт мастерской светильников. Подбор диаметра и запрос образца отделки'),
    'E09': ('data', 'Дашборд продаж. Сравнение двух точек по дням с поиском минимума'),
    'E10': ('map', 'Карта города. Выбор кратчайшего маршрута без лестниц'),
    'E11': ('service checkout commerce', 'Бронирование соседних мест на сеанс в кинотеатре с проверкой доступности'),
    'E12': ('editor', 'Редактор афиш. Исправление даты, длинный текст и экспорт PNG'),
    'E13': ('admin data editor', 'Админка склада. Пакетный импорт строк с проверкой дублей и пустого кода'),
    'E14': ('education', 'Учебный тренажёр слов с повтором ошибок после урока'),
}
# A 'not' rule checks absence of one contradiction, not the quality of the whole plan.
PROBES = [
    ('Собери интернет-магазин авторской керамики. Сравни предметный каталог и мастерскую. Для выбранного варианта создай оригинальную графику и проверь путь от выбора размера до корзины на телефоне и компьютере.', 'action', '!=', 'chart'),
    ('Спроектируй переход от фотографии в каталоге к детали ткани на React. Покажи в Figma крупный кадр, обратный ход и версию без движения. Проверь два быстрых выбора, возврат к исходной фотографии и медленную сеть.', 'mode', '==', 'prototype'),
    ('Сайт о графике Пикассо', 'action', '!=', 'chart'),
    ('Сравнение значений на графике продаж', 'action', '==', 'chart'),
    ('Дашборд остатков без графиков, только таблица', 'action', '!=', 'chart'),
    ('Дашборд остатков с графиком продаж', 'action', '==', 'chart'),
    ('Сайт с формой заявки без оплаты', 'kit', '!=', 'checkout'),
    ('Форма оплаты заказа', 'kit', '==', 'checkout'),
    ('Не нужен логотип, сделай сайт мастерской', 'kit', '!=', 'brand'),
    ('Сделай сайт мастерской, логотип уже есть', 'kit', '!=', 'brand'),
    ('Сделай логотип для сайта мастерской', 'kit', '==', 'brand'),
    ('Лендинг без логотипа', 'action', '!=', 'logo'),
    ('Сайт без каталога', 'kit', '!=', 'commerce'),
    ('Выбор периода в React', 'action', '==', 'date-range'),
    ('Сравнение фото до и после на React без анимации', 'mode', '==', 'static'),
    ('Письмо после оплаты', 'kit', '==', 'email'),
]

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('repo', type=Path, nargs='?', default=Path.cwd())
    parser.add_argument('--strict', action='store_true')
    args = parser.parse_args()
    repo = args.repo.resolve()
    root = repo / 'skills/smotri-design'
    def data(name):
        return json.loads((root / 'references' / (name+'.json')).read_text(encoding='utf-8'))
    def cli(name, *params):
        return subprocess.check_output([sys.executable, '-B', str(root/'scripts'/(name+'.py')), *params],
                                       encoding='utf-8', timeout=60, cwd=repo).strip()
    def plan(q, *flags):
        obj = json.loads(cli('design', 'plan', q, *flags, '--json'))
        m = obj.get('motion') or {}
        return dict(query=q, flags=list(flags), kit=obj['kit']['id'], route=obj['directions'][0]['route']['id'],
                    action=m.get('action'), mode=m.get('mode'), topic=m.get('topic'),
                    routes=[x['route']['id'] for x in obj['directions']], styles=[x['id'] for x in obj['directions']],
                    refs=[r['id'] for r in obj['references']])
    works, screens = data('collection')['works'], data('screens')
    def screen(w):
        return any(p['role']=='Экран или макет интерфейса' for p in screens.get(w['id'],{}).get('pictures',[]))
    counts = {}
    for k in data('kits'):
        items = [w for w in works if k['id'] in w['kits']]
        counts[k['id']] = dict(publications=len(items), with_extra_ui=sum(map(screen,items)), routes=len(k['routes']))
    try:
        commit = subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
    except (OSError,subprocess.CalledProcessError):
        commit = None
    out = dict(commit=commit, python=sys.version.split()[0], sources=Counter(w['source'] for w in works),
               extra_ui_sources=Counter(w['source'] for w in works if screen(w)), coverage=counts)
    tree = ast.parse((repo/'test-smotri.py').read_text(encoding='utf-8'))
    briefs = next(ast.literal_eval(n.value) for n in tree.body if isinstance(n,ast.Assign)
                  and getattr(n.targets[0],'id',None)=='BRIEFS')
    controls = []
    for line in briefs.splitlines():
        expected, q = line.split('|',1)
        v = plan(q)
        controls.append(dict(**v, expected=expected, ok=expected in (v['kit'],v['route'])))
    out['controls'] = controls
    out['studio'] = studio = {}
    for code,(allow, short) in CASES.items():
        row = studio[code] = dict(allowed=allow.split())
        for key,q in [('raw',cli('studio','brief',code)), ('change',cli('studio','brief',code,'--change')), ('short',short)]:
            row[key] = v = plan(q)
            v['ok'] = v['kit'] in row['allowed']
    out['probes'] = probes = []
    for q,field,op,value in PROBES:
        v = plan(q)
        ok = (v[field]==value) if op=='==' else (v[field]!=value)
        probes.append(dict(**v, rule=[field,op,value], ok=ok))
    out['variants'] = [plan('Интернет-магазин мебели, добавление в корзину','--variant',str(i)) for i in range(1,10)]
    # Lock only the composition and check that the requested interaction survives.
    out['pin_pairs'] = pairs = []
    for q, action in [(out['variants'][0]['query'],'cart'), ('Дашборд продаж со сравнением на графике','chart'),
                      ('Админка склада, загрузка файла','upload'), ('Лендинг с анимацией логотипа','logo'),
                      ('Личный кабинет, выбор периода в React','date-range'), ('Лендинг с аккордеоном','accordion'),
                      ('Портфолио с каруселью','carousel'), ('Мобильное приложение. Загрузка файла','upload')]:
        before = plan(q)
        after = plan(q, '--route', before['route'])
        pairs.append(dict(before=before, after=after, expected=action, ok=before['action']==after['action']==action))
    out['search'] = {}
    for q in ('массовая правка','ошибка оплаты','выбор даты','корзина'):
        hits = json.loads(cli('design','find',q,'--screen','--limit','3','--json'))
        atlas = json.loads(cli('atlas','search',q,'--limit','3','--json'))
        out['search'][q] = dict(screens=[dict(id=h['id'], title=h['title'],
            seen=[pic['seen'] for pic in h['extra']['pictures'] if pic['role']=='Экран или макет интерфейса']) for h in hits],
            atlas=[dict(id=h['id'],title=h['title']) for h in atlas])
    out['copy_example'] = [dict(before='Доставка 500 ₽, сборка 800 ₽',after='Доставка 800 ₽, сборка 500 ₽')]
    p = subprocess.run([sys.executable,'-B',str(root/'scripts/copycheck.py')],
        input=json.dumps(out['copy_example']),
        encoding='utf-8', capture_output=True, timeout=30, cwd=repo)
    out['copycheck'] = json.loads(p.stdout)
    groups = dict(controls=controls, probes=probes, pin_pairs=pairs)
    groups.update({key:[v[key] for v in studio.values()] for key in ('raw','change','short')})
    out['summary'] = {k:dict(passed=sum(r['ok'] for r in g), total=len(g)) for k,g in groups.items()}
    out['changed_kit'] = [k for k,v in studio.items() if v['change']['kit']!=v['raw']['kit']]
    print(json.dumps(out,ensure_ascii=False,indent=2))
    return int(args.strict and any(not r['ok'] for g in groups.values() for r in g))

if __name__=='__main__':
    sys.exit(main())
