"""Opt-in, project-scoped pair judgements. Store privately using the memory writer."""
import argparse
import json
from collections import defaultdict
from pathlib import Path
from decide import FORMS, normalize
import memory

def record(path,project,data,consent):
    if not project or not memory.TOKEN.fullmatch(project):raise ValueError('Укажи проект.')
    if set(data)!=set('pair task kit facet winner loser because unless'.split()):
        raise ValueError('Нужны pair task kit facet winner loser because unless.')
    if not memory.TOKEN.fullmatch(data['task']) or not memory.TOKEN.fullmatch(data['pair']):
        raise ValueError('Проверь task и pair.')
    if not data['unless'] or not isinstance(data['unless'],list):raise ValueError('Когда не применять выбор?')
    if data['facet']=='form' and any(data[k] not in FORMS for k in ('winner','loser')):
        raise ValueError('Для form укажи коды композиции.')
    if any(normalize(data[k]) in ('а','б','a','b','первый','второй','1','2','нравится') for k in ['winner','loser','because']):
        raise ValueError('Нужна причина и конкретное различие.')
    row=dict(scope='project',context=project,kit=data['kit'],facet=data['facet'],id=data['pair'],
             before=data['loser'],after=data['winner'],reason=data['because'],when=[data['task']],
             status='hypothesis',**{'except':data['unless']})
    memory.edit(path,consent,new=row)

def learn(path,project,kit,text):
    if not project:raise ValueError('--taste требует --project-id.')
    groups=defaultdict(list)
    for r in memory.records(path):
        if (r['scope']=='project' and r['status']=='hypothesis' and r['context']==project and
            r['kit']==kit and len(r['when'])==1 and r['except']):
            groups[r['facet']].append(r)
    accepted=[];pending=[]
    for facet,rows in groups.items():
        options={normalize(r['after']) for r in rows}
        reason=None
        if len(options)>1:reason='Есть противоречие.'
        elif len({r['id'] for r in rows})<3 or len({r['when'][0] for r in rows})<2:reason='Мало независимых сравнений.'
        elif any(normalize(x) in normalize(text) for r in rows for x in r['except']):reason='Сработало исключение.'
        if reason:pending.append(dict(facet=facet,reason=reason))
        else:accepted.append(dict(facet=facet,choice=rows[0]['after'],pairs=len(rows),
                 because=rows[-1]['reason'],unless=list(dict.fromkeys(x for r in rows for x in r['except']))))
    return dict(consider=accepted,withheld=pending)

def apply(art,args):
    data=learn(args.taste,args.project_id,art['kit'],args.query)
    art['taste']=data
    for item in data['consider']:
        if item['facet']=='form' and not art['decision']['locked']:
            for row,idea in zip(art['decision']['trials'],art['ideas']):
                if item['choice']==row['form']:
                    idea['tasteCheck']=item['because']
                    item['try']=idea['title']
        # Never replace the primary proof or turn a private preference into copy.

def main():
    p=argparse.ArgumentParser(description='Локальные предпочтения по парам')
    p.add_argument('file',type=Path)
    p.add_argument('--project-id',required=True)
    g=p.add_mutually_exclusive_group(required=True)
    g.add_argument('--add',type=Path);g.add_argument('--forget');g.add_argument('--view',metavar='KIT')
    p.add_argument('--consent',action='store_true')
    a=p.parse_args()
    try:
        if a.add:record(a.file,a.project_id,json.loads(a.add.read_text(encoding='utf8')),a.consent)
        elif a.forget:
            if not any(r['id']==a.forget and r['context']==a.project_id and r['scope']=='project' for r in memory.records(a.file)):
                raise ValueError('Нет такой пары в проекте.')
            memory.edit(a.file,a.consent,forget=a.forget)
        else:print(json.dumps(learn(a.file,a.project_id,a.view,''),ensure_ascii=False,indent=2))
    except (ValueError,TypeError,OSError,AttributeError,KeyError) as e:p.error(str(e))

if __name__=='__main__':main()
