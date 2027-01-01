"""Render open design trials, with and without divergence, using the same inputs."""
from pathlib import Path
from argparse import ArgumentParser
import json
import html
from diagnose import plan,pairs

def build(out):
    out.mkdir(mode=0o700)
    rows=[]
    for index,(tag,topic,a,b) in enumerate(pairs):
        task=topic+' '+(b if index%2==0 else a)
        entry=dict(name=tag,brief=task,variants=[])
        for mode in ('control','trial'):
            for n in range(1,4 if mode=='trial' and index<4 else 2):
                dest=out/f'{index+1:02}-{mode}-{n}.html'
                opts=['--sketch',str(dest),'--variant',str(n)]
                if mode=='control':opts+=['--no-diverge']
                result=plan(task,*opts)
                art=result['art']
                entry['variants'].append(dict(mode=mode,run=n,file=dest.name,refs=[r['id']for r in result['references']],
                     scenes=[v['scene']for v in art['ideas']],proof=art['decision'].get('proof')))
        assert entry['variants'][0]['refs']==entry['variants'][1]['refs']
        rows.append(entry)
    (out/'results.json').write_text(json.dumps(rows,ensure_ascii=False,indent=1),encoding='utf8')
    body="""<!doctype html><html lang=ru><meta charset=utf-8><meta name=viewport content="width=device-width, initial-scale=1"><title>Открытые задачи</title>
    <style>body{margin:5vw auto;max-width:840px;padding:0 20px;color:#1a3029;background:#f5f3ed;font:18px/1.5 system-ui}h1{font:44px/1.1 Georgia}article{border-top:1px solid;padding:20px 0}a{color:#085446;display:inline-block;margin:5px 20px 5px 0}</style>
    <h1>Как меняется первая сцена</h1><p>Одинаковый бриф и подбор материалов. Сравните исходную композицию и пробы 7.0. На первых четырёх задачах есть ещё две перестановки приоритетов. Все схемы перестраиваются по ширине окна.</p>"""
    for i,row in enumerate(rows,1):
        body+='<article>'+str(i).zfill(2)+' / '+html.escape(row['brief'])+'<div>'
        for v in row['variants']:
            label='Базовая композиция' if v['mode']=='control' else 'Проба '+str(v['run'])
            body+='<a href="'+v['file']+'">'+label+'</a>'
        body+='</div></article>'
    (out/'index.html').write_text(body+'</html>',encoding='utf8')
if __name__=='__main__':
    p=ArgumentParser();p.add_argument('folder',type=Path);build(p.parse_args().folder)
