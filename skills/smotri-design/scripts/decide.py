"""From user intent to evidence. Suggestions stay separate from published facts."""
from functools import lru_cache
from pathlib import Path
import csv
import re

ROOT = Path(__file__).resolve().parents[1] / "references"
WEB = set("landing service media portfolio culture education health corporate finance commerce object data mobile map".split())
# The axes describe interventions. They are not six named visual styles.
FORMS = {
    "object": ("Материал", "целое и привязанный фрагмент", "рассмотреть", "Свяжи часть с целым одной линией опоры.", "Сначала контекст, затем крупный фрагмент на ширину текста.", "Слишком крупная деталь теряет масштаб."),
    "gesture": ("Действие", "рабочая область и след действия", "попробовать", "Начни с точки приложения усилия. Сохрани исходник и изменение в одном поле.", "Расположи жест и отклик в пределах одного окна. Добавь доступный способ без жеста.", "Пользователь не находит исходное состояние."),
    "compare": ("Сопоставление", "пара на одной оптической оси", "сопоставить", "Покажи два исхода с общей точкой отсчёта. Измени только решающий признак.", "Сохрани подписи обоих исходов рядом с признаком без горизонтальной прокрутки.", "Разница ракурсов подменяет разницу свойств."),
    "time": ("Развитие", "непрерывная полоса из трёх моментов", "проследить", "Найди момент, когда ответ меняется. Дай состояние до него, сам поворот и итог.", "Один этап на абзац. Оставь временной ориентир на переходах.", "Вступление отодвигает ответ."),
    "boundary": ("Исключение", "главное условие над зависимым результатом", "проверить границу", "Разверни ситуацию от ограничения к решению. Отметь условие, при котором выбор перестаёт подходить.", "Сохрани важное условие над результатом и перед действием.", "Редкое исключение становится главным обещанием."),
    "analogy": ("Смена дисциплины", "поле материала и указатель на полях", "расшифровать", "Возьми систему указателей из атласа. Пронумеруй места в материале, свяжи одно с вынесенной подписью.", "Верни выносную подпись к её месту в тексте и убери нумерацию, если она не нужна.", "Образ запоминают вместо сути.")
}

@lru_cache(None)
def decisions():
    with (ROOT/'decisions.tsv').open(encoding='utf8') as f:
        return tuple((re.compile(row['cues']), row) for row in csv.DictReader(f, delimiter='\t'))

def normalize(t):
    return ' '.join((t or '').casefold().replace('ё','е').split())

def identify(brief, detail=None):
    import brief as intake
    avoided = ' '.join(brief.get('avoid',[]) + brief.get('deferred',[]))
    ordered = [('focus',brief.get('focus')), ('goal',brief.get('goal')), ('detail',detail),
               ('doubt',brief.get('doubt')), ('positive',brief.get('positive'))]
    candidates = []
    for tier,(name,value) in enumerate(ordered):
        if not value or intake.PROTECTED.search(value):
            continue
        q = normalize(intake.projection(value)[0])[:3500]
        for n,(rx,d) in enumerate(decisions()):
            m = rx.search(q)
            if not m or (d['id']=='pricing' and re.search(r'цен|стоимост|тариф|price',normalize(avoided))):
                continue
            # A specific action is more informative than the bare "compare".
            priority = 2 if d['id'] in ('compare','catalog','demo') else 1 if d['id'] in ('pricing','metric','booking') else 0
            if d['id']=='cards' and re.search('бесконтакт|банкомат|apple pay|google pay',q) and not re.search('выб[ир]|сравн|дв[уе]',q):
                priority=2
            if d['id']=='cards' and re.search('(?:выб[иор]|сравн|подобра).{0,40}(?:карт|подпис|поезд)|дв[еух]+.{0,20}карт.{0,40}(?:выбор|подпис|путеш)',q):
                priority=-1
            candidates.append(((tier,priority,n), d, dict(field=name, cue=m[0][:120], phrase=value[:280])))
    if not candidates:
        return None,dict(field='brief',cue='',phrase=(brief.get('positive') or '')[:280],other=[])
    candidates.sort(key=lambda t:t[0])
    _, best, trace=candidates[0]
    trace['other']=list(dict.fromkeys(d['id'] for _,d,_ in candidates if d!=best))[:5]
    return best,trace

def explore(art,d,trace,detail,history,variant):
    from direction import nearest
    first=art['ideas'][0]
    if d:
        proof=d['proof']
        order=d['forms'].split()
    else:
        proof=detail or first['axes']['evidence']
        order=['object','gesture','compare']
    own=detail or (d or {}).get('title') or first['anchor']
    proposals=[]
    for form,(label,geometry,action,operation,mobile,limit) in FORMS.items():
        lead=bool(d and form==order[0])
        source=first if d else art['ideas'][len(proposals)%len(art['ideas'])]
        entry=d['scene'] if lead else operation+' Предмет проверки — '+proof+'.'
        if not d:
            entry=source['scene']+' '+operation
        title=d['title'] if lead else label+' · '+str(own)[:75]
        if d and form in order[1:]:
            pos=str(order.index(form))
            title=d['alt'+pos];entry=d['scene'+pos]
        risk=d['limit'] if lead else limit
        test=d['test'] if d else source['test']
        continuation=d['next'] if d else source['continuation']
        axes=dict(entry=title,object=own,structure=geometry,action=action,evidence=proof,mobile=mobile)
        near=nearest(axes,history)
        merit=(6-order.index(form)*2 if form in order else 0)
        if variant>1 and form in order and order[(variant-1)%3]==form:
            merit+=6
        if near and near['inspect'] and not art['series']:
            merit-=5
        proposals.append(dict(form=form,title=title,scene=entry,axes=axes,continuation=continuation,
                mobile=mobile,risk=risk,test=test,history=near,priority=merit))
    proposals.sort(key=lambda row:-row['priority'])
    for i,row in enumerate(proposals):
        row['selected']=i<3
        row['reason']=('Повтор в разрешённой истории.' if row['history'] and row['history']['inspect']
            else 'Проверяет главное условие.' if i==0 else 'Другой способ показать тот же факт.' if i<3
            else 'Меньше связан с первым вопросом. '+row['risk'])
    return proposals

def first_evidence(art):
    return art['ideas'][0]['axes']['evidence']

def compose(result,args,d,trace):
    import craft,direction
    art=result['art']
    b=result['brief']
    trials=explore(art,d,trace,args.detail,args.director.history,args.variant)
    move=result.get('motion') or {}
    locked=bool(args.route or args.view or args.action or args.series or args.director.case or
                move.get('action') not in (None,'compare') or art['kit'] not in WEB)
    from collections import Counter
    recent=Counter(r['structure'] for r in args.director.history[-20:])
    info=dict(history=recent.most_common(3),intent=d['id'] if d else None, trace=trace, trials=trials, locked=locked,
              choice='Сохранён заданный сценарий.' if locked else 'Сохранены исходные варианты. Недостаточно признаков.' if not d else d['test'])
    art['decision']=info
    info['guard']=dict(audience=b.get('actor'),goal=b.get('goal') or trace['phrase'],
        evidence=d['proof'] if d else first_evidence(art),error=d['limit'] if d else art['ideas'][0]['risk'],
        fallback='Проверь путь на собственном материале. Сохрани незакрытые вопросы до подтверждения.')

    if not d and not locked:
        info['choice']='Свободный бриф. Сверь эти три пробы с материалом и выбери доказательство до макета.'
        info['proof']=args.detail or art['ideas'][0]['anchor']
        for row,idea in zip(trials,art['ideas']):
            row.update(scene=idea['scene'],title=idea['title'],mobile=idea['mobile'],reason='Сохрани исходный материал. '+row['reason'])
        return
    if locked or not d:
        for row in trials:
            row.update(selected=False,reason=info['choice'])
        return
    proof=d['proof']
    if args.detail and args.detail!=proof:
        proof+=' · '+args.detail
    info.update(proof=proof,limit=d['limit'])
    for idx,(idea,option,t) in enumerate(zip(art['ideas'],result['directions'],trials)):
        geom=t['axes']['structure']
        first=t['scene']
        approved=(result.get('page') or {}).get('blocks',[{}])[0]
        if approved.get('body') and approved.get('claims'):
            first+=' Сохрани факты. '+' '.join(approved['body'])
            if approved.get('transition'):t['continuation']=approved['transition']+' '+t['continuation']
        tiny=t['mobile']
        if args.detail and args.detail not in first:
            first+=' Отдельно покажи деталь «'+args.detail+'».'
        t['scene']=first
        t['axes']['evidence']=proof
        for key in ('title','axes','history','mobile','risk','test','scene','continuation'):
            idea[key]=t[key]
        idea['anchor']=proof
        block=(result.get('page') or {}).get('blocks',[{}])[0]
        if idea.get('content'):
            idea['content'].update(question=d['test'],next=t['continuation'])
            if not block.get('body') and not block.get('claims'):
                idea['content']['first']=d['title']
        idea['study'].update(instruction=first,principle=proof,test=t['test'])
        idea['direction'].update(entry=first,proof=proof,geometry=geom,anchor=proof,next=t['continuation'],
            mobile=tiny,abandon=t['risk'],rhythm=[t['title'],t['continuation'],d['test']],
            motion=craft.movement({},args.reduced or move.get('mode')=='static',proof,t['continuation']))
        if b.get('change'):idea['direction']['motion']['test']=b['change']
        option['route'].update(name=t['title'],scene=first,narrow=tiny,when=proof,verify=t['test'])
        option.update(composition=first,mobile=tiny,avoid=t['risk'])
        if not args.reduced and move.get('mode')!='static':option['motion']=t['continuation']
    for c in art['comparisons']:
        x,y=[next(i['axes'] for i in art['ideas'] if i['route']==u) for u in c['routes']]
        same=direction.same(x,y)
        c.update(same=same,different=[k for k in direction.AXES if k not in same],inspect=len(same)>3)
    art['fit'].update(why=d['test'],proof=proof,intent=d['id'])
    art['lens']=d['title']
    art['rationale']=trace['phrase']+' · '+d['test']
    art['contrast']=dict(title=d['title'],id=d['id'],kits=[art['kit']],good=d['scene'],bad=d['limit'],test=d['test'],factor=proof)
    if move and not move.get('action'):
        move.update(anchor=proof,question=d['test'],title=art['ideas'][0]['title'],test=d['test'],reduced=art['ideas'][0]['mobile'])
        if move.get('mode')!='static':move['sequence']=d['next']
    storyboard(art,d,proof,args)

def storyboard(art,d,proof,args):
    original=art['seriesPlan']
    if d['id'] in ('cards','cash','tap') and any(s['name'] not in ('Целое','Подробность') for s in original['shots']):
        return
    photo=d['id'] in {'view','technique','tap','texture','restore','hinge','light','size','expert','cash','thermal','detail','owner'}
    enabled=photo and not re.search(r'без (?:новых |готовых )?(?:фото|иллюстрац|изображ)|no (?:photos|images)',args.exclusions)
    rows=[]
    camera=['Дай целое и узнаваемый ориентир.','Сохрани направление света и масштаб объекта.','Покажи исключение без подмены факта.']
    for n,(title,purpose) in enumerate([(d['title'],d['scene']),('Следующий шаг',d['next']),('Предел',d['limit'])]):
        framing='Проверь поле 4:5 и 16:9. Не срезай место действия.' if photo else 'Проверь 390 и 1440 px. Цифры, цитаты и условия набирай живым текстом.'
        rows.append(dict(name=title,order=n+1,subject=proof,purpose=purpose,framing=framing,
            camera=camera[n]+' '+purpose if photo else purpose,palette=original['shots'][0].get('palette',[]),
            prompt=(proof+'. '+camera[n]+' '+purpose+' '+framing+' Без текста и логотипов.') if enabled and n!=2 else None,
            verify=d['test'] if n!=2 else d['limit']))
    original.update(mode='оригинал, при необходимости GPT ImageGen' if enabled else 'исходные данные и типографика',shots=rows)
