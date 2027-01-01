"""Offline acceptance and negative tests. All generated votes are ephemeral test fixtures."""
import json,random,sys,tempfile,unittest
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'evaluation'))
from diagnose import plan,pairs,tests
import decide,editorial,exam,fieldcheck,fieldwork,measure,review,taste

class Eye(unittest.TestCase):
    def test_split(self):
        actual=fieldcheck.check()
        self.assertEqual((actual['active'],actual['pilot'],actual['reserved']),(288,72,72))
        self.assertEqual(actual['preview'],263)
        self.assertEqual(len(decide.decisions()),36)
        for rx,d in decide.decisions():
            self.assertEqual(len(set(d['forms'].split())),3)
            self.assertTrue(set(d['forms'].split())<=decide.FORMS.keys())
            self.assertEqual(len(set(d[k]for k in ['scene','scene1','scene2'])),3)
    def test_focus(self):
        for k,q,x,y in pairs:
            one,t=decide.identify(dict(focus=x,positive=q+' '+x))
            two,t=decide.identify(dict(focus=y,positive=q+' '+y))
            self.assertNotEqual(one['id'],two['id'],k)
        for k,x,y in tests:self.assertEqual(decide.identify(dict(positive=x))[0]['id'],decide.identify(dict(positive=y))[0]['id'],k)
    def test_gap(self):
        self.assertFalse(fieldwork.same_frame('лампа',fieldwork.TESTS['light'],'световая полоса над сравнением тарифов'))
        self.assertFalse(fieldwork.same_frame('архитектура',fieldwork.TESTS['restore'],'было и стало'))
        self.assertTrue(fieldwork.same_frame('кино',fieldwork.TESTS['schedule'],'фильмы и даты сеансов'))
        self.assertEqual(fieldwork.search('','all',3)['results'],[])
        self.assertFalse(fieldwork.pool_match('wf01.01','archive'))
        self.assertTrue(fieldwork.pool_match('wf01.01','pilot'))
        self.assertFalse(fieldwork.search('Снять наличные через банкомат по виртуальной карте','all',3)['gap'] is None)
    def test_release(self):
        d=plan('Лендинг двух виртуальных карт для поездок и подписок.')
        self.assertEqual(d['art']['version'],'7.0')
        self.assertEqual(len(d['art']['decision']['trials']),6)
        self.assertEqual(len({i['axes']['action']for i in d['art']['ideas']}),3)
        self.assertTrue(all(i['evidence']['seen'] for i in d['references']))
        old=plan('Лендинг двух виртуальных карт для поездок и подписок.','--engine','6.5')
        self.assertEqual(old['art']['version'],'6.5')
        self.assertNotIn('decision',old['art'])
        self.assertNotIn('auditTrail',old['page'])
        quick=plan('Лендинг, сравнить подписки','--quick')
        self.assertFalse(quick['art']['decision']['trials'])
        self.assertNotIn('retrieval',quick['art'])
    def test_hours(self):
        d=plan('Лендинг коворкинга, график работы.')
        self.assertEqual(d['art']['decision']['intent'],'hours')
        self.assertIn('график работы',d['art']['decision']['trace']['phrase'])
        self.assertNotEqual((d.get('motion') or {}).get('action'),'chart')
        self.assertFalse(d['art']['decision']['locked'])
    def test_cards(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'sheet.html'
            d=plan('--brief',str(decide.ROOT/'topay7.json'),'--sketch',str(path))
            self.assertEqual(d['art']['decision']['intent'],'cards')
            self.assertIn('live',d['page']['blocks'][0]['claims'])
            self.assertEqual(d['page']['auditTrail']['current'],{'issue':'live'})
            self.assertIn('Visa Platinum',path.read_text())
            self.assertEqual(path.read_text().count('<article>'),3)
            self.assertTrue(all('уже можно выпустить' in i['scene']for i in d['art']['ideas']))
    def test_current(self):
        e=dict(subject='Тестовый банк',country='KZ',sources=[dict(kind='client',id='owner',where='Вводные',text='Выпустить карту можно. Выпуск карт недоступен.',country='KZ'),
          dict(kind='product',id='other',country='UZ',where='Условия',text='Выпуск карт недоступен.')],
          claims=[dict(id=i,key='launch',topic='availability',source=src,quote=q) for i,src,q in [
          ('before','owner','Выпуск карт недоступен.'),('after','owner','Выпустить карту можно.'),('foreign','other','Выпуск карт недоступен.')]],
          action=dict(claim='after',label='Выпустить карту',target='/demo'))
        b=plan('Лендинг банка. Можно ли выпустить карту?','--quick')['brief']
        self.assertTrue(editorial.render(b,e)['conflicts'])
        e['current']={'launch':'after'}
        page=editorial.render(b,e)
        self.assertFalse(page['conflicts'])
        self.assertIn('Выпустить карту',str(page['blocks']))
        self.assertNotIn('недоступен',str(page['blocks']))
        self.assertTrue(any(k.get('action') for k in page['blocks']))
        e['current']={'launch':'foreign'}
        with self.assertRaises(ValueError):editorial.render(b,e)
    def test_taste(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'taste.jsonl'
            seed=dict(pair='p0',task='one',kit='landing',facet='form',winner='compare',loser='gesture',because='Видны обе цены',unless=['скрыть цены'])
            with self.assertRaises(ValueError):taste.record(path,'test',seed,False)
            for n in range(3):taste.record(path,'test',dict(seed,pair='p'+str(n),task='t'+str(n)),True)
            self.assertTrue(taste.learn(path,'test','landing','')['consider'])
            self.assertFalse(taste.learn(path,'other','landing','')['consider'])
            self.assertFalse(taste.learn(path,'test','landing','скрыть цены')['consider'])
            taste.record(path,'test',dict(seed,pair='p4',winner='time'),True)
            self.assertFalse(taste.learn(path,'test','landing','')['consider'])
    def test_browser(self):
        item=dict(schema='smotri-observation-1',width=390,height=844,state='focus',motion='reduce',issues=[])
        before=dict(schema='smotri-run-7',items=[item])
        after=dict(before,items=[dict(item,issues=[dict(code='focus-cover',at='entry')])])
        report=review.batch(after,before)
        self.assertTrue(report['rollback'])
        self.assertEqual(len(report['missing']),47)
        with self.assertRaises(ValueError):review.batch(dict(before,items=[item,item]))
    def test_metrics(self):
        self.assertGreater(measure.dcg([3,1,1]),measure.dcg([1,1,3]))
        self.assertFalse(measure.report([dict(id=1,answer=True,versions={k:['x']for k in 'ABCD'})],
            *[dict(editor=str(i),items=[dict(id=1,candidates=[dict(id='x',grade=3)])])for i in range(2)])['searchGate'])
    def test_trials(self):
        tasks=[dict(id=str(i),question='Что делает '+str(i),theme='t'+str(i//5),answer='тест',domain='trial'+str(i)+'.example',
             template=str(i),asset=str(i),studio=str(i))for i in range(60)]
        spec=dict(tasks=tasks,exclude={},independent=True,fresh=True)
        key,public=exam.schedule(spec)
        self.assertEqual(len(public),900)
        self.assertFalse(any('new'in r or 'answer'in r for r in public))
        self.assertFalse(exam.score(key,[])['humanGate'])
        rows=[]
        for i,(code,slot) in enumerate(key['slots'].items()):
            rows.append(dict(slot=code,participant='p'+str(i),role=slot['role'],device=slot['device'],consent=True,confidence=3,
                choice='tie',metrics=dict.fromkeys(exam.METRICS,'tie'),critical=False,region='test',reason='test',first='test',
                recall='test',error='test',recovery='test',seconds=2,success=True))
        result=exam.score(key,rows,rounds=12)
        self.assertTrue(result['complete'])
        self.assertFalse(result['humanGate'])
        self.assertEqual(result['intervals']['solo']['mean'],0)
        with self.assertRaises(ValueError):exam.score(key,rows[:1]*2)
        tasks[0]['domain']=tasks[1]['domain']
        with self.assertRaises(ValueError):exam.schedule(spec)
if __name__=='__main__':unittest.main(verbosity=2)
