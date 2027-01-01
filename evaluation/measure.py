"""Offline, blind A/B/C pooling, two-editor relevance scoring and predeclared gates."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import random
import secrets
import statistics
from diagnose import plan
import fieldwork
from exam import need,read,write

def pool(spec,out):
    entries=spec['queries']
    need(len(entries)==72 and sum(x['answer'] is True for x in entries)==60 and
         len({fieldwork.normalize(x['text']) for x in entries})==72,'Нужны 60 запросов с ответом и 12 без него.')
    secret=[];forms=[]
    for q in entries:
        text=q['text'];uid=secrets.token_hex(6)
        need(type(q['answer']) is bool and text.strip(),'Проверь запрос.')
        labels={};candidates=[];versions={}
        def add(row):
            seen=row.get('seen') or row.get('layout') or row.get('title')
            name=fieldwork.normalize(seen)
            if name not in labels:
                code=secrets.token_hex(6);labels[name]=code
                candidates.append(dict(id=code,description=seen,grade=None))
            return labels[name]
        baseline=plan(text,'--engine','6.5')['references']
        versions['A']=[add(w.get('evidence') or w) for w in baseline[:3]]
        for k,scope in [('B','archive'),('C','pilot'),('D','all')]:
            rows=fieldwork.search(text,scope,3)['results']
            versions[k]=[add(r)for r in rows]
            versions[k+'gap']=not any(r['candidate']for r in rows)
        random.SystemRandom().shuffle(candidates)
        forms.append(dict(id=uid,query=text,candidates=candidates))
        secret.append(dict(id=uid,answer=q['answer'],versions=versions))
    random.SystemRandom().shuffle(forms)
    out.mkdir(mode=0o700)
    write(out/'private.json',secret)
    write(out/'review.json',dict(editor='',items=forms))

def grades(doc):
    result={}
    for r in doc['items']:
        need(r['id'] not in result,'Повтор запроса.')
        row=result[r['id']]={}
        for item in r['candidates']:
            v=item['grade']
            need(type(v) is int and 0<=v<=3 and item['id'] not in row,'Нужна уникальная оценка 0–3.')
            row[item['id']]=v
    return result

def dcg(values):
    return sum((2**x-1)/math.log2(i+2) for i,x in enumerate(values[:3]))

def report(key,left,right):
    need(left['editor'].strip() and right['editor'].strip() and left['editor']!=right['editor'],'Нужны два независимых редактора.')
    a,b=grades(left),grades(right)
    need(a.keys()==b.keys()=={t['id']for t in key},'Наборы запросов не совпали.')
    scores={k:dict(top=[],ndcg=[],gaps=0) for k in 'ABCD'}
    conflicts=[]
    for task in key:
        i=task['id'];v=task['versions']
        ids={z for k in 'ABCD' for z in v[k]}
        need(a[i].keys()==b[i].keys()==ids,'Пул кандидатов изменился.')
        avg={u:(a[i][u]+b[i][u])/2 for u in ids}
        conflicts.extend((i,u)for u in ids if a[i][u]!=b[i][u])
        ideal=dcg(sorted(avg.values(),reverse=True))
        for k,row in scores.items():
            if not task['answer']:
                row['gaps']+=int(v.get(k+'gap',False))
                continue
            rank=list(dict.fromkeys(v[k]))
            row['top'].append(bool(rank and avg[rank[0]]==3))
            row['ndcg'].append(dcg([avg[u] for u in rank])/ideal if ideal else 0)
    result={k:dict(first=sum(r['top']),nDCG3=statistics.mean(r['ndcg']),gaps=r['gaps'] if k!='A' else None)for k,r in scores.items()}
    return dict(versions=result,disagreements=conflicts,searchGate=len(key)==72 and sum(t['answer'] for t in key)==60 and
                result['D']['first']>=48 and result['D']['gaps']>=11)

def gate(data):
    def count(k,n,fields):
        rows=data[k]
        need(len(rows)==len({r['id']for r in rows})==n,'Проверь набор '+k)
        need(all(type(row.get(f)) is bool for row in rows for f in fields),'Не все проверки завершены.')
        return sum(all(row[f] for f in fields) for row in rows)
    tests=[('change',24,['correct'],20),('keep',24,['correct'],21),('known',60,['side','region','effect'],51),
           ('same',12,['noFalseAlarm'],11),('creative',12,['distinct','changesProofOrAction'],10)]
    values={k:dict(count=count(k,n,fields),minimum=m) for k,n,fields,m in tests}
    passed=all(v['count']>=v['minimum'] for v in values.values())
    return dict(measures=values,ready=passed and data['search']['searchGate'] is True and
        data['people']['humanGate'] is True and data['independentReview'] is True and data['critical']==[])

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('mode',choices=['pool','report','gate'])
    ap.add_argument('files',nargs='+',type=Path)
    p=ap.parse_args()
    try:
        if p.mode=='pool':pool(read(p.files[0]),p.files[1])
        else:print(json.dumps((report if p.mode=='report' else gate)(*(read(f)for f in p.files)),ensure_ascii=False,indent=2))
    except (ValueError,TypeError,KeyError,IndexError,OSError) as e:ap.error(str(e))
