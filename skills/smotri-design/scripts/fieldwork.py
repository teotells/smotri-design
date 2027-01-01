"""Offline retrieval at frame level. Separate visual observations, metadata and hypotheses."""
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import json
import math
import re

from decide import ROOT, identify, normalize
from frames import stems

# Evidence tests apply to one observation, never a task, title or hypothesised use.
TESTS = {
    'hinge':('шарнир|фиксатор|ось вращ','положени|поворот|угол'),
    'light':('освещ|света? (на|в |ламп)|ламп','температур|режим|тепл.{0,70}холодн|холодн.{0,70}тепл'),
    'retry':('перевод|транзакц|платеж|оплат','отклон|сбой|ошиб|не прош|статус'),
    'receive':('зачисл|получит |к получению|сумм.{0,15}получател','сумм|валют|комисс'),
    'cash':('банкомат|выдач.*налич','считыват|снят|купюр'),
    'cards':('виртуальн.{0,8}карт|банковск.{0,8}карт','выбор|выпуск|услови|сравн'),
    'tap':('телефон|кошелек|apple pay|google pay','касс|терминал|считыват|бесконтакт'),
    'schedule':('расписани|сеанс|групп|заняти','врем|час|дат|начал|календар'),
    'restore':('исходн|реставр|было|слева до','после|стало|сравн'),
    'access':('маршрут|вход|схем|этаж','лифт|пандус|коляск|доступн.{0,8}сред'),
    'route':('маршрут|путь|остановк','карт|точк|лини|поворот'),
    'view':('номер[аеу]? |отел|гостиниц','из ок|вид на|вид во'),
    'stages':('этап|шаг|стади[яию]','результат|порядок|последоват|шкала'),
    'hours':('режим|часы работ|расписан','адрес|место|вход'),
    'texture':('срез|текстур|фактур','поверхност|крупн|разрез|материал'),
    'reorder':('заказ','повтор|прошл|истори'),
    'thermal':('одежд|куртк|утепл','температур|мороз|минус'),
    'detail':('детал|фрагмент','увелич|крупн|пометк'),
    'api':('запрос|код|api','результат|ответ|вывод'),
    'pricing':('тариф|план оплат|подписк','цена|цены|ценой|сумм|оплат|итог|стоимост'),
    'report':('отчет|расход|пожертв','год|распредел|период|сумм'),
    'near':('адрес|карта город|карт[еуа] мест|геолокац','ближайш|расстоян|район'),
    'technique':('упражнен|техник|спортсмен','тренер|движен|поправк|положение'),
    'expert':('врач|доктор|специалист','стаж|опыт|диплом|квалификац|сертификат'),
    'size':('размер|длина|ширина|габарит','схема|сравн|шкал|размерн|линейк'),
    'metric':('график|диаграмм','год|врем|период|шкал'),
    'owner':('вклад|автор|команд','проект|участ|роль'),
    'reading':('текст|заголовок|строк','назван|букв|шрифт|набор'),
    'archive':('архив|коллекц','список|сетк|ячейк|названи'),
    'booking':('запис[иьа]|бронир','дат|врем|календар'),
    'stock':('товар|позици','остаток|количеств|наличи'),
    'plans':('билет|поездк','тариф|сумм|цена'),
    'compare':('сравн|два вариант','цен|признак|выбор|параметр|характерист'),
    'proof':('ссылк|документ','источник|цитат|дата'),
    'catalog':('товар|каталог','фильтр|выбор|категори'),
    'demo':('ввод|действи|курсор','ответ|результат|изменен')
}
CONTEXT = [
    ('армирован|архитектур|проектирован.*дома|завод','фасад|здани|архитектур|проектирован|стройк|постройк'),
    ('негатив|пометк.{0,10}автор','негатив|пометк|рукопис|снимк'),
    ('уборк|эколог|очистк.{0,10}рек','уборк|эколог|волонтер|очистк'),
    ('кофейн|карт[аеы] город|план[еа] район','кофейн|улиц|переул|городск|квартал|пешеход|станци|навигац'),
    ('apple pay|айфон','apple pay|айфон|iphone'),
    ('google pay','google pay|gpay'),
    ('команд|коллектив|сотрудник','команд|участник|мест[ао] |пользовател|сотрудник|человек'),
    ('карт.{0,35}подпис|карт.{0,35}поезд','подписк|путешеств|поездк'),
    ('кино|фильм|сеанс', 'кино|фильм|сеанс|режиссер'),
    ('плаван|гребк|бассейн','плаван|гребк|бассейн'),
    ('клиник|врач|стоматолог','клиник|врач|доктор|стоматолог'),
    ('ламп|светильник','ламп|светильник|абажур'),
    ('отел|гостиниц','отел|гостиниц|апартамент'),
    ('булочн|пекарн|хлеб','булочн|пекарн|хлеб|буханк'),
    ('коляск|пандус','пандус|коляск|лифт'),
    ('куртк|пуховик','куртк|пуховик|парка'),
    ('пожертвован','пожертвован|фонд|благотворит'),
    ('банкомат|купюр','банкомат|купюр'),
    ('разработч|разработк|\\bapi\\b','разработч|api|консоль|программир'),
    ('перевод.{0,12}(денег|денеж|за границ)','перевод|получател|отправител')
]

def same_frame(text,required,seen):
    if not required or not all(re.search(rx,seen) for rx in required):
        return False
    if required==TESTS['cards'] and re.search('выб|сравн|подобра',text) and not re.search('две карт|двух карт|карт[аы].{0,25}карт|сравнен',seen):
        return False
    if required==TESTS['route'] and not re.search('поворот|ориентир|пунктир|метк|лини[яию]|маркер|направлен|точк|остановк',seen):
        return False
    return all(not re.search(term,text) or re.search(subject,seen) for term,subject in CONTEXT)

STOP=set('нужен нужна надо сайте сайт лендинг магазин покажи показать пример работа дизайн задача пользователь сделать узнать увидеть чтобы перед странице главная главное лучше первый экране экран сайт главном как для при все the with from при'.split())

def words(text):
    return stems({w for w in re.findall(r'[a-zа-я0-9]+',normalize(text)) if len(w)>2 and w not in STOP})

@lru_cache(None)
def load(key):
    return json.loads((ROOT/(key+'.json')).read_text(encoding='utf8'))

def field_id(row):
    return 'wf'+row['id']

@lru_cache(None)
def cards():
    return {field_id(r):r for r in load('fieldwork') if r['cohort'] in ('Пилот','Разбор')}

def line(row):
    return dict(id=field_id(row), title=row['name'], source=row['source'], url=row['url'],kind=row['module'],
        frame='',status='field',year=row['dateYear'],study=bool(row['observation']),
        analysis=dict(test=row['question'],transfer=row['transfer'],limit=row['limit']),
        medium='web', layout=row['variable'],boundary=row['limit'],domain=row['domain'])

@lru_cache(None)
def index():
    entries=[]
    for k,group in load('screens').items():
        for n,p in enumerate(group['pictures'],1):
            entries.append((k, n,p['seen'],group.get('transfer',''), p['role']))
    for k,r in cards().items():
        if r['observation']:
            entries.append((k,1,r['observation'],r['transfer']+' '+r['variable']+' '+r['module'],r['region']['kind']))
    freq=Counter()
    records=[]
    for k,n,seen,extra,kind in entries:
        direct=words(seen)
        freq.update(direct)
        records.append((k,n,normalize(seen),direct,words(extra),kind))
    return records,{k:math.log(1+len(records)/n) for k,n in freq.items()}

def pool_match(key,pool):
    return not key.startswith('wf') or pool=='all' or pool=='pilot' and cards()[key]['cohort']=='Пилот'

def retrieve(text,decision=None,pool='all',excluded=(),limit=20,local=(),tones=None):
    """Fuse visible text, task-specific vocabulary, form and local visual neighbours by ranks."""
    if pool not in ('archive','pilot','all'):
        raise ValueError('Проверь --pool.')
    rows,idf=index()
    required=TESTS.get((decision or {}).get('id'))
    text=normalize(text)
    q=words(text)
    clues=words((decision or {}).get('clues',''))
    variation=words((decision or {}).get('proof',''))
    if not q and not clues:return []
    local_files={r['file']:len(local)-i for i,r in enumerate(local)}
    ranks=[[],[],[],[]]
    notes={}
    for key,n,seen,evidence,extra,kind in rows:
        if key in excluded or not pool_match(key,pool):continue
        exact=evidence&q
        clues_here=evidence&clues
        related=extra&(q|variation)
        direct=same_frame(text,required,seen)
        visual=0
        if local_files and not key.startswith('wf'):
            visual=local_files.get(load('screens')[key]['pictures'][n-1]['file'],0)
        if tones and key in cards() and (exact or clues_here or related):
            # Only break ties within topical matches. Tonality alone cannot prove an action.
            sample=cards()[key].get('tonalGrid')
            if sample:visual=max(0,1-sum(abs(x-y)for x,y in zip(tones,sample))/(9*70))
        if not (exact or clues_here or related or direct or visual):continue
        uid=(key,n)
        notes[uid]=(direct,sorted(exact|clues_here),kind,bool(visual))
        for rank,score in zip(ranks,(
            sum(idf[x] for x in exact), 25*int(direct)+sum(idf[x] for x in clues_here),
            len(related), visual)):
            if score:rank.append((score,uid))
    fused=defaultdict(float)
    for weight,src in zip((1.2,1,.4,.5),ranks):
        for i,(_,uid) in enumerate(sorted(src,reverse=True)[:100]):
            fused[uid]+=weight/(12+i)
    out=[]
    used=set()
    for key,n in sorted(fused,key=lambda u:(notes[u][0],fused[u]),reverse=True):
        if key in used:continue
        used.add(key)
        direct,terms,kind,visual=notes[key,n]
        if key in cards():
            r=cards()[key]
            e=dict(seen=r['observation'],source=r['region']['url'],file=None,checked=r['checked'],region=r['region'])
        else:
            p=load('screens')[key]['pictures'][n-1]
            e={a:p[a] for a in ('seen','source','file')}
        out.append(dict(id=key,number=n,type=kind,candidate=direct,matched=terms,local=visual,
                        rank=round(fused[key,n],6),**e))
        if len(out)>=limit:break
    return out

def attach(result,args,d,db,studies,make):
    art=result['art']
    query=' '.join(filter(None,(result['brief']['positive'],args.detail)))
    found=retrieve(query,d,args.pool,result['excluded'],local=art['research'].get('local',[]),tones=art['research'].get('tonalGrid'))
    # Never turn a thematic hit into a successful operation.
    direct=[r for r in found if r['candidate']]
    reason='Есть совпадение признаков в одном описании. Открой кадр и сверь действие.' if direct else 'Прямого совпадения нет. Оставь пробел и проверь собственный сценарий.'
    art['retrieval']=dict(pool=args.pool,question=art['decision']['trace']['phrase'],direct=direct[0] if direct else None,
                          reason=reason,candidates=[{k:r[k] for k in ('id','number','candidate','matched','local','rank')} for r in found[:6]])
    pinned=args.route or args.view or args.action or (result.get('motion') or {}).get('still')
    if pinned or not d or not found:return
    lookup={w['id']:w for w in db['works']}
    original=result['references']
    selected=[];sources=set();domains=set()
    for pos,role in enumerate(('задача','приём','граница')):
        choices=[r for r in found if r['id'] not in {v['id'] for v in selected}]
        def rank(r):
            source=cards()[r['id']]['source'] if r['id'] in cards() else lookup[r['id']]['source']
            domain=cards()[r['id']]['domain'] if r['id'] in cards() else normalize(lookup[r['id']]['title'])
            return (r['candidate'] if not pos else domain not in domains, source not in sources if pos else True,
                    pos==1 and r['id'] in cards(),bool(r['matched']),r['rank'])
        if not choices:
            remain=[v for v in original if v['id'] not in {s['id']for s in selected}]
            if not remain:break
            item=dict(remain[0],role=role,why='Запасная аналогия без прямого подтверждения.')
            selected.append(item);continue
        pick=max(choices,key=rank)
        k=pick['id']
        if k in cards():
            r=cards()[k];row=line(r)
            why=r['transfer']+'. '+r['question']
        else:
            row=make(lookup[k],studies)
            row['analysis']=studies.get(k)
            group=load('screens')[k]
            row['boundary']=group.get('test') or d['limit']
            why=group.get('transfer') or d['test']
        if pos==0:why=reason+' '+d['test']
        if pos==2:why='Проверь, где аналогия ломается. '+row['boundary']
        row.update(role=role,basis='описание кадра',evidence=pick,why=why,analogy=pos!=0 or not pick['candidate'])
        selected.append(row);sources.add(row['source']);domains.add(row.get('domain') or normalize(row['title']))
    result['references']=selected
    art['anchors']=[dict(id=r['id'],role=r['role'],why=r['why'],frame=r.get('evidence',{}).get('number'),
        boundary=r['boundary'],seen=r.get('evidence',{}).get('seen'),source=r.get('evidence',{}).get('source'),
        analogy=r.get('analogy',True)) for r in selected]
    result['directions'][0]['route'].update(sample=selected[0]['id'],look=reason)
    art['research']['firstCheck']=reason
    art['research']['sources'][:0]=[dict(name=r['title'],url=r['evidence']['source'],role=r['role']) for r in selected if r.get('evidence')]

def search(q,pool,limit):
    d,trace=identify({'positive':q})
    results=retrieve(q,d,pool,limit=limit)
    return dict(intent=(d or {}).get('id'),trace=trace,results=results,
        gap=None if any(r['candidate'] for r in results) else 'Прямого подтверждения действия нет.')
