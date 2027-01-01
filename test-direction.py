#!/usr/bin/env python3
"""Regression checks for 2.5. No network, private input or third-party packages."""
from itertools import combinations
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

SCRIPTS = Path(__file__).resolve().parent / 'skills/smotri-design/scripts'
sys.path.insert(0, str(SCRIPTS))
import direction as art
import studio


class ArtTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.dir = Path(temp.name)

    def cli(self, script, *args, fail=False):
        p = subprocess.run([sys.executable, '-B', str(SCRIPTS / (script+'.py')), *map(str,args)],
                           cwd=self.dir, encoding='utf-8', capture_output=True, timeout=30)
        self.assertNotIn('Traceback', p.stderr)
        self.assertEqual(p.returncode, 2 if fail else 0, p.stderr)
        if not fail:
            return json.loads(p.stdout)

    def file(self, name, obj):
        path = self.dir / name
        path.write_text(json.dumps(obj), encoding='utf-8')
        return path

    def plan(self, q, *args, fail=False):
        return self.cli('design','plan',q,'--art-only','--json',*args,fail=fail)

    def test_coverage(self):
        descriptors = art.descriptors()
        self.assertEqual(len(descriptors),126)
        self.assertEqual(len(art.data('contrasts')),12)
        kits = art.data('kits')
        self.assertCountEqual([v for x in art.data('contrasts') for v in x['kits']], [k['id'] for k in kits])
        for k in kits:
            for r in k['routes']:
                axes = descriptors[r['id']]
                self.assertEqual(set(axes),set(studio.AXES))
                self.assertTrue(all(axes.values()))
            for a,b in combinations(k['routes'],2):
                self.assertLessEqual(len(art.same(descriptors[a['id']],descriptors[b['id']])),3)
            p = self.plan('проект','--kit',k['id'])
            self.assertEqual(len(p['ideas']),3,k['id'])
            self.assertEqual(len(p['comparisons']),3)
            self.assertTrue(all(len(c['different'])>=3 for c in p['comparisons']),k['id'])
            self.assertIn(k['id'],p['contrast']['kits'])

    def test_cases(self):
        names = self.cli('studio','cases')
        self.assertEqual(len(names),6)
        for id,q in zip(names,['магазин керамики','сайт акустических панелей','админка массовое назначение',
                               'мобильное приложение показания счетчиков','дашборд сравнение продаж','афиша выставки']):
            case = self.cli('studio','cases',id)
            plan = self.plan(q,'--kit',case['kit'])
            self.assertEqual(plan['case'],id)
            self.assertEqual([v['title'] for v in plan['ideas']], [v['title'] for v in case['ideas']])
            self.assertEqual(plan['contrast']['id'],case['pair'])
        for key in self.cli('studio','contrasts'):
            pair = self.cli('studio','contrasts',key)
            self.assertNotEqual(pair['good'], pair['bad'])
        self.cli('studio','cases','x',fail=True)

    def test_material(self):
        q='сайт мастерской тканей'
        a=self.plan(q,'--detail','сгиб полотна','--fact','Шов продолжается на изнанке','--goal','Выбрать ткань')
        b=self.plan(q,'--detail','ритм рисунка')
        self.assertEqual(a['ideas'][0]['study']['principle'],'стык')
        self.assertEqual(b['ideas'][0]['study']['principle'],'ритм')
        self.assertEqual(len({x['study']['origin'] for x in a['ideas']}),3)
        self.assertIn('Выбрать ткань',a['ideas'][1]['study']['instruction'])
        restricted=self.plan('магазин чашек','--fact','Без фотографий')
        self.assertEqual(len(restricted['ideas']),2)
        self.assertTrue(restricted['omitted'])
        self.assertNotIn('commerce-source',[x['route'] for x in restricted['ideas']])
        self.plan('магазин чашек без фото','--route','commerce-source',fail=True)

    def test_profile(self):
        q='Магазин керамики'
        answers=self.file('answers.json',{'format':'smotri-answers-1','answers':{'Ср01':{'detail':'личная фраза'}}})
        args=['--kit','commerce','--style','native','--reason','Узнаю знакомый список',
              '--when','керамики','--except','подарок']
        self.cli('studio','profile',answers,'--only','D01',*args,fail=True)
        draft=self.cli('studio','profile',answers,'--only','Ср01',*args)
        self.assertNotIn('личная фраза',str(draft))
        path=self.file('profile.json',draft)
        self.assertEqual(self.plan(q),self.plan(q,'--profile',path))
        rule=draft['rules'][0]
        rule['status']='confirmed'
        self.file('profile.json',draft)
        result=self.plan(q,'--profile',path)
        self.assertEqual(result['ideas'][0]['style'],'native')
        self.assertTrue(result['changes'])
        self.assertEqual(self.plan(q,'--profile',path,'--style','gallery')['ideas'][0]['style'],'gallery')
        self.assertNotIn('native',[x['style'] for x in self.plan(q,'--profile',path,'--avoid','native')['ideas']])
        for other in ('Магазин керамики подарок','Магазин мебели','Оплата керамики'):
            self.assertEqual(self.plan(other,'--profile',path)['profile'],[])
        rule['route']='commerce-spec'
        routefile=self.file('route.json',draft)
        self.assertEqual(self.plan(q,'--profile',routefile)['ideas'][0]['route'],'commerce-spec')
        self.assertEqual(self.plan(q,'--profile',routefile,'--route','commerce-rail')['ideas'][0]['route'],'commerce-rail')
        rule.pop('route')
        rule['effect']='avoid'
        rule['style']='gallery'
        self.assertNotEqual(self.plan(q,'--profile',self.file('p.json',draft))['ideas'][0]['style'],'gallery')
        rule['sources']=['UNKNOWN']
        self.plan(q,'--profile',self.file('bad.json',draft),fail=True)

    def test_history(self):
        q='магазин керамики'
        first=self.plan(q)
        path=self.file('plan.json',first)
        record=self.cli('studio','candidate',path,'commerce-rail','--project','A','--context','витрина')
        record['structure']='товарная полка'
        journal=self.dir/'history.jsonl'
        self.cli('studio','record',self.file('candidate.json',record),journal)
        before=journal.read_bytes()
        alt=self.plan(q,'--history',journal)
        self.assertNotEqual(alt['ideas'][0]['route'],'commerce-rail')
        self.assertEqual(alt['changes'][0]['reason'],'повтор в журнале')
        for flags in (['--route','commerce-rail'],['--series']):
            fixed=self.plan(q,'--history',journal,*flags)['ideas'][0]
            self.assertEqual(fixed['route'],'commerce-rail')
            self.assertEqual(len(fixed['history']['same']),6)
        self.assertEqual(before,journal.read_bytes())
        self.plan(q,'--history','missing.jsonl',fail=True)
        self.assertFalse((self.dir/'missing.jsonl').exists())

    def test_real_geometry(self):
        frames=[]
        for w in (390,1440):
            roles={'name':[14,25,100,50],'product':[50,155,210,190],'action':[15,410,120,42]}
            for v in (0,1):
                frames.append(dict(nodeId=f'{w}:{v}',width=w,height=600,roles=roles))
                roles={k:[w-x-a,y,a,b] for k,(x,y,a,b) in roles.items()}
        out=self.plan('сайт','--layouts',self.file('frames.json',dict(frames=frames)))
        self.assertEqual(len(out['geometry']),2)
        self.assertTrue(all(p['mirrored'] and p['flag']=='same-layout' for p in out['geometry']))

    def test_board(self):
        row=dict(id='LE4103',frame=1,source=art.data('screens')['LE4103']['pictures'][0]['source'],
                 role='приём',region='слева',note='Сохранить цену')
        board={'format':'smotri-board-2.5','items':[row]}
        q='магазин'
        path=self.file('board.json',board)
        self.assertEqual(self.plan(q,'--board',path)['ideas'][0]['pins'][0]['id'],'LE4103')
        self.plan(q,'--board',path,'--avoid','LE4103',fail=True)
        for bad in (dict(frame=99),dict(frame=True),dict(source='other'),dict(role='other'),dict(note='')):
            self.plan(q,'--board',self.file('bad.json',dict(board,items=[dict(row,**bad)])),fail=True)
        self.plan(q,'--board',self.file('bad.json',dict(board,format='old')),fail=True)

    def test_pinning(self):
        for q,action in [('Интернет-магазин мебели, добавление в корзину','cart'),
                         ('Дашборд продаж со сравнением на графике','chart'),
                         ('Админка склада, загрузка файла','upload'),('Лендинг с анимацией логотипа','logo'),
                         ('Личный кабинет, выбор периода в React','date-range'),('Лендинг с аккордеоном','accordion'),
                         ('Портфолио с каруселью','carousel'),('Мобильное приложение. Загрузка файла','upload')]:
            a=self.cli('design','plan',q,'--json')
            b=self.cli('design','plan',q,'--json','--route',a['directions'][0]['route']['id'])
            self.assertEqual(a['motion']['action'],action)
            self.assertEqual(b['motion']['action'],action)
        q='Интернет-магазин авторской керамики, создай графику и проверь путь от выбора размера до корзины'
        self.assertEqual(self.cli('design','plan',q,'--json')['motion']['action'],'cart')

if __name__=='__main__':
    unittest.main(verbosity=2)
