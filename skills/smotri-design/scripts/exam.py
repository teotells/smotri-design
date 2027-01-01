"""Pre-register an independent, local test and analyse pseudonymous responses."""
import argparse
from collections import Counter,defaultdict
import json
import math
import os
from pathlib import Path
import random
import re
import secrets
from blind import CATEGORIES
from decide import ROOT,normalize

TOKEN=re.compile(r'[a-zA-Z0-9_-]{1,48}')
METRICS=set(CATEGORIES)
CHOICES={'A','B','tie','neither'}
def need(condition,msg):
    if not condition:raise ValueError(msg)
def read(file):
    need(file.stat().st_size<=16000000,'Слишком большой файл.')
    return json.loads(file.read_text(encoding='utf8'))
def write(path,data):
    with path.open('x',encoding='utf8') as f:json.dump(data,f,ensure_ascii=False,indent=1)
def nonempty(row,keys):
    for k in keys.split():
        need(isinstance(row.get(k),str) and 0<len(row[k].strip())<=1500,'Проверь поле '+k)
def token():return secrets.token_hex(10)
def schedule(spec):
    need(spec['independent'] is True and spec['fresh'] is True,'Требуется независимая выборка, ранее не показанная генератору.')
    tasks=spec['tasks']
    need(len(tasks)==60 and sorted(Counter(t['theme'] for t in tasks).values())==[5]*12,'Нужно 12 тем по 5 заданий.')
    sources={r['domain'].lower().removeprefix('www.') for r in read(ROOT/'fieldwork.json')}
    used=defaultdict(set)
    for t in tasks:
        nonempty(t,'id theme question answer domain studio template asset')
        need(TOKEN.fullmatch(t['id']),'Неверный ID.')
        for k in ('id','domain','studio','template','asset','question'):
            v=normalize(t[k])
            if k=='domain':
                v=v.removeprefix('www.')
                need(re.fullmatch('[a-z0-9.-]+',v) and '.' in v and not any(v==a or v.endswith('.'+a) or a.endswith('.'+v) for a in sources),'Проверь пересечение доменов.')
            need(v not in used[k] and v not in map(normalize,spec['exclude'].get(k,[])),'Пересечение по '+k)
            used[k].add(v)
    rng=random.SystemRandom()
    slots={};public=[]
    tasks=list(tasks);rng.shuffle(tasks)
    for i,t in enumerate(tasks):
        for j in range(15):
            pair=j<5
            group='pair' if pair else 'solo'
            role='designer' if j<2 else 'audience'
            # Two designers always see opposite orders, three audience votes alternate by case.
            new='AB'[(i+j)%2] if pair else ('A' if j>=10 else 'B')
            device='both' if pair else ['phone','desktop'][(i+j)%2]
            code=token()
            slots[code]=dict(task=t['id'],group=group,role=role,device=device,new=new)
            public.append(dict(slot=code,group=group,role=role,device=device,question=t['question']))
    rng.shuffle(public)
    return dict(schema='smotri-key-7',slots=slots,tasks=tasks,recall=[t['id']for t in tasks[:12]]),public

def make(spec,out):
    key,public=schedule(spec)
    out.mkdir(mode=0o700)
    write(out/'private.json',key);write(out/'assignments.json',public)
    # This is a moderator's manifest. The opaque slot never discloses a version.
    print('Сохранено',len(public),'назначений. Ключ оставь у модератора.')

def ballot(key,slot,folders,out):
    """One anonymous pair, shared scale at both sizes. Strip PNG metadata before export."""
    import base64,io
    from PIL import Image
    r=key['slots'][slot]
    need(TOKEN.fullmatch(r['task']) and TOKEN.fullmatch(slot),'Проверь код показа.')
    need(r['group']=='pair','Для одиночного теста открой интерактивный стенд.')
    question=next(t['question'] for t in key['tasks'] if t['id']==r['task'])
    assets={}
    for w,h in ((390,844),(1440,900)):
        assets[w]=[]
        for side in 'AB':
            path=folders[int(side==r['new'])]/(r['task']+'-'+str(w)+'.png')
            need(not path.is_symlink() and path.stat().st_size<8000000,'Проверь исходник.')
            with Image.open(path) as image:
                need(image.format=='PNG' and image.size==(w,h),'Неверные размеры PNG.')
                data=io.BytesIO()
                pixels=image.convert('RGB');pixels.info.clear()
                pixels.save(data,format='PNG')
                assets[w].append('data:image/png;base64,'+base64.b64encode(data.getvalue()).decode())
    data=dict(slot=slot,question=question,images=assets,metrics=CATEGORIES)
    text=(ROOT/'judgement.html').read_text(encoding='utf8').replace('/*DATA*/{}',json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
    with out.open('x',encoding='utf8') as f:f.write(text)

def intervals(rows,rounds=2000):
    # Two-way resampling. Reuse a participant's multiplicity across every brief.
    # Compare old and new on the same resampled set of non-empty briefs.
    rng=random.Random(700)
    results={}
    for group in ('pair','solo'):
        cells=defaultdict(lambda:defaultdict(list))
        for t,p,arm,v in rows[group]:cells[t][arm].append((p,v))
        people=list(sorted({p for _,p,_,_ in rows[group]}))
        tasks=list(sorted(cells))
        def estimate(weights=None,visits=None):
            num=den=0
            for t,arms in cells.items():
                vals=[]
                for arm in (['vote'] if group=='pair' else ['new','old']):
                    cell=arms[arm]
                    total=sum((weights[p] if weights is not None else 1) for p,v in cell)
                    if not total:break
                    vals.append(sum(v*(weights[p] if weights is not None else 1)for p,v in cell)/total)
                else:
                    count=visits[t] if visits is not None else 1
                    num+=count*(vals[0]-sum(vals[1:]));den+=count
            return num/den if den else None
        sims=[]
        for _ in range(rounds):
            value=estimate(Counter(rng.choices(people,k=len(people))),Counter(rng.choices(tasks,k=len(tasks))))
            if value is not None:sims.append(value)
        sims.sort()
        need(len(sims)>=.95*rounds,'Слишком мало независимых групп.')
        results[group]=dict(mean=estimate(),low=sims[int(len(sims)*.025)],high=sims[int(len(sims)*.975)],people=len(people))
    return results

def score(key,answers,rounds=2000):
    need(key['schema']=='smotri-key-7' and len(key['slots'])==900,'Неверный ключ.')
    occupied=set();seen=set();load=Counter();skipped=0;weak=0
    bygroup=defaultdict(list);blockers=[];losses=[];byrole=defaultdict(list);bydevice=defaultdict(list)
    facets={k:Counter() for k in METRICS}
    for row in answers:
        code=row['slot'];s=key['slots'][code];p=row['participant'];t=s['task']
        need(row.get('consent') is True and TOKEN.fullmatch(p),'Нужны согласие и анонимный код.')
        need((p,t) not in seen and code not in occupied,'Повтор участника на вопросе или занятого места.')
        seen.add((p,t));load[p]+=1
        need(load[p]<=10,'Слишком много задач у участника.')
        if row.get('choice')=='skip':skipped+=1;continue
        need(row.get('role')==s['role'] and row.get('device')==s['device'],'Проверь роль и устройство.')
        need(type(row['confidence']) is int and row['confidence'] in (1,2,3,4,5),'Проверь уверенность.')
        need(type(row['critical']) is bool,'Проверь стоп-сигнал.')
        nonempty(row,'reason region')
        if row['critical']:blockers.append(code)
        if s['group']=='pair':
            vote=row['choice']
            need(vote in CHOICES and set(row['metrics'])==METRICS,'Проверь шесть критериев и предпочтение.')
            for k,v in row['metrics'].items():
                need(v in CHOICES,'Неизвестная оценка.')
                facets[k][('new' if v==s['new'] else 'old') if v in ('A','B') else v]+=1
            weak+=vote=='neither'
            val=1 if vote==s['new'] else .5 if vote=='tie' else 0
            arm='vote';byrole[s['role']].append(val)
            if not val:losses.append(dict(task=t,role=s['role'],region=row['region'],reason=row['reason']))
        else:
            nonempty(row,'recall first error recovery')
            need(type(row['seconds']) in (int,float) and 0<row['seconds']<86400 and type(row['success']) is bool,'Проверь попытку.')
            val=int(row['success']);arm='new' if s['new']=='A' else 'old'
            bydevice[s['device']+'-'+arm].append(val)
        occupied.add(code);bygroup[s['group']].append((t,p,arm,val))
    means=lambda d:{k:sum(v)/len(v) for k,v in d.items()}
    report=dict(complete=len(occupied)==900,skipped=skipped,missing=sorted(set(key['slots'])-occupied),
                blockers=blockers,metrics=facets,roles=means(byrole),devices=means(bydevice),losses=losses,
                neither=weak/max(1,len(bygroup['pair'])),humanGate=False)
    if report['complete']:
        ci=intervals(bygroup,rounds)
        report.update(intervals=ci,humanGate=not blockers and ci['pair']['mean']>=.6 and
                      ci['pair']['low']>.5 and ci['solo']['low']>-.05)
    return report

def main():
    p=argparse.ArgumentParser(description='Независимая проверка')
    sub=p.add_subparsers(dest='cmd',required=True)
    m=sub.add_parser('prepare');m.add_argument('spec',type=Path);m.add_argument('out',type=Path)
    b=sub.add_parser('ballot');b.add_argument('key',type=Path);b.add_argument('slot')
    for k in ('old','new','out'):b.add_argument(k,type=Path)
    s=sub.add_parser('score');s.add_argument('key',type=Path);s.add_argument('answers',type=Path)
    a=p.parse_args()
    try:
        if a.cmd=='prepare':make(read(a.spec),a.out)
        elif a.cmd=='ballot':ballot(read(a.key),a.slot,[a.old,a.new],a.out)
        else:print(json.dumps(score(read(a.key),read(a.answers)),ensure_ascii=False,indent=2))
    except (ValueError,TypeError,OSError,AttributeError,ImportError,KeyError) as e:p.error(str(e))
if __name__=='__main__':main()
