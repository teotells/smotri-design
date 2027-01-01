"""A private composition study. Text is production guidance, never approved page copy."""
from html import escape
from pathlib import Path
from decide import FORMS

def e(x):return escape(str(x or ''),quote=True)

def write(result,path):
    if path.suffix.lower()!='.html':raise ValueError('Нужен новый .html.')
    a=result['art'];d=a['decision']
    trials=[v for v in d['trials'] if v['selected']]
    cards=[]
    block=(result.get('page') or {}).get('blocks',[{}])[0]
    content=block.get('body') or []
    headline=block.get('title') if content else d.get('proof') or a['ideas'][0]['anchor']

    for j,idea in enumerate(a['ideas']):
        t=trials[j] if j<len(trials) else {}
        form=t.get('form','manual')
        cells={
            'object':['Целое','Фрагмент'],
            'gesture':['Действие','Отклик','Вернуть'],
            'compare':['Вариант А','Вариант Б','Общий признак'],
            'time':['До','Поворот','Итог'],
            'boundary':['Условие','Итог'],
            'analogy':['Материал','Выноска'],
            'manual':['Заданный сценарий']
        }[form]
        if content:
            cells=[content[i] if i<len(content) else v for i,v in enumerate(cells)]
        pieces=''.join('<div><span>'+e(word)+'</span><b>'+str(i+1).zfill(2)+'</b></div>' for i,word in enumerate(cells))
        cards.append(f"""<article><small>0{j+1} / {e(FORMS[form][0] if form in FORMS else 'Сценарий')}</small>
        <h2>{e(idea['title'])}</h2><div class="plate {form}">{pieces}</div><p>{e(idea['scene'])}</p>
        <h3>Дальше</h3><p>{e(idea['continuation'])}</p><h3>На телефоне</h3><p>{e(idea['mobile'])}</p>
        <h3>Что может подвести</h3><p>{e(idea['risk'])}</p><strong>{e(idea['test'])}</strong></article>""")
    rejected=''.join('<li>'+e(t['title'])+' · '+e(t['reason'])+'</li>' for t in d['trials'] if not t['selected'])
    refs=''.join('<li>'+e(v.get('role'))+' · '+e(v['id'])+'<br>'+e(v.get('seen') or v.get('why'))+'</li>' for v in a['anchors'])
    html="""<!doctype html><html lang=ru><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
    <title>Смотри дизайн · Лист композиций</title><style>
    *{box-sizing:border-box}body{margin:0 auto;padding:4vw;background:#f5f3ed;color:#20241e;font:17px/1.5 system-ui;max-width:1740px;overflow-wrap:anywhere}
    header{display:flex;justify-content:space-between;border-bottom:1px solid;padding-bottom:14px;gap:12px}
    h1,h2{font:normal clamp(34px,4vw,70px)/1.02 Georgia;letter-spacing:-.04em;margin:.55em 0;max-width:26ch}h2{font-size:clamp(30px,2.55vw,45px);min-height:2.1em}
    main{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:3vw;margin:2.6em 0}article{border-top:2px solid;padding-top:16px}
    small,h3,header{font:600 .78rem/1.5 monospace;letter-spacing:.07em;text-transform:uppercase}p{margin-top:.3em}h3{margin:1.5em 0 0;color:#4b604f}
    .plate{display:grid;grid-template-columns:1fr 1fr;gap:3px;min-height:clamp(210px,16vw,315px);color:white}
    .plate div{background:#233f39;padding:10px;display:flex;flex-direction:column;justify-content:space-between;min-width:0;font-size:14px}
    .plate b{font:normal clamp(25px,4vw,65px)/1 Georgia;align-self:end}
    .plate div:nth-child(2){background:#cc522c;color:#120d00}.compare div:nth-child(2){background:#455f58;color:white}
    .plate div:nth-child(3){background:#d7e6cc;color:inherit;color:#173024}
    .object,.gesture{grid-template-columns:1.8fr 1fr}.gesture div:first-child{grid-row:span 2}.compare div:last-child{grid-column:span 2}
    .time{grid-template-columns:repeat(3,1fr)}.time div:nth-child(2){margin-top:26px}.time div:last-child{margin-top:52px}
    .boundary,.manual{grid-template-columns:1fr}.boundary{grid-template-rows:1fr 1.6fr}.analogy{grid-template-columns:2fr 1fr}.analogy div+div{align-self:end}
    li{max-width:76ch;margin-bottom:1em}details{border-top:1px solid;padding:1em 0}summary{cursor:pointer}
    @media(max-width:940px){main{grid-template-columns:1fr;gap:40px}h2{min-height:0}.object,.gesture{grid-template-columns:1fr}.gesture div:first-child{grid-row:auto}.gesture{grid-template-columns:1fr 1fr}.gesture div:last-child{grid-column:span 2}.time{grid-template-columns:1fr}.time>div{margin:0!important;flex-direction:row}.analogy{grid-template-columns:1fr}.plate b{font-size:33px}}
    </style><header><span>Смотри дизайн / 7.0</span><span>Рабочая схема · 3 пробы</span></header>"""
    html+='<h1>'+e(headline)+'</h1><p>'+e(d['choice'])+'</p><main>'+''.join(cards)+'</main>'
    if rejected:html+='<details><summary>Какие ходы отложили</summary><ul>'+rejected+'</ul></details>'
    html+='<details open><summary>Основания и ограничения</summary><p>'+e(a.get('retrieval',{}).get('reason'))+'</p><ul>'+refs+'</ul></details></html>'
    with path.open('x',encoding='utf8') as out:out.write(html)
