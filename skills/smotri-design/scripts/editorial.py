"""A grounded page outline for the agent. No network, private state or automatic publication."""
from collections import defaultdict
from datetime import date
import re
from urllib.parse import urlsplit

import brief
import copycheck

# The copy is taken from the brief or an identified passage. These prompts stay in the working plan.
TOPICS = {
    "offer": ("Что здесь можно получить?", "Что входит", "Сохрани предмет и самый важный результат вместе."),
    "fit": ("Подойдёт ли это мне?", "Кому подойдёт", "Поставь сценарий рядом с вариантом и его ограничением."),
    "compare": ("Чем отличаются варианты?", "Чем отличаются варианты", "Сравнивай по одному свойству, с названиями обоих вариантов."),
    "price": ("Сколько это будет стоить?", "Стоимость", "Итог и единица рядом. Обязательные доплаты видны до выбора."),
    "terms": ("Какие условия меняют выбор?", "Условия и ограничения", "Условие остаётся у утверждения, которое оно ограничивает."),
    "dates": ("Когда можно прийти или получить результат?", "Сроки и расписание", "Покажи ближайший доступный срок и часовой пояс вместе."),
    "place": ("Где это доступно?", "Где нас найти", "Сначала адрес или территория, затем ориентир."),
    "example": ("Что получится в моём случае?", "Пример", "Оставь исходные данные и результат в одном поле зрения."),
    "proof": ("Чем подтверждается результат?", "Результаты", "Сохрани контекст результата, период и подпись источника."),
    "process": ("Как это работает?", "Как это работает", "Один шаг на строку, рядом результат и путь при сбое."),
    "details": ("Какие детали важны до решения?", "Подробности", "Сохрани единицы, варианты и доступность в каждой строке."),
    "availability": ("Что доступно сейчас?", "Что доступно сейчас", "До первого действия покажи реальное ограничение целиком."),
    "action": ("Что можно сделать дальше?", "Следующий шаг", "Поясни результат действия и не отделяй его от кнопки.")
}
# The question supplied by the user overrides the document's order and word frequency.
SIGNALS = {
    "price": r"\bцен[ауыое]|стоимост|сколько сто|бюджет|расход|переплат|калькулятор|тариф|ценообраз|pricing|cost|price",
    "fit": r"подойд[её]т|кому подход|сценари[яйи]|применимост|совместим|для кого|где (?:можно|работает)|поезд[кок]|оплат[ауы] телефоном|совместимост|eligibility|who is",
    "compare": r"выб(?:ор|рать|ира)|сравн|отлич|разниц|which|choose|compar",
    "dates": r"когда|срок|расписан|даты|время|сеанс|места|успе[втю]|во сколько|график работы|schedule|dates?",
    "availability": r"доступно сейчас|статус|ограничения запуска|наличи|availability",
    "place": r"адрес|маршрут|как добраться|где наход|географ|location",
    "process": r"этап|процесс|как (?:это |мы )?работа[ею]т|как начать|порядок|шаги|how it works",
    "proof": r"доказ|подтвержд|довер|результат|кейс|отзыв|результат|proof|case stud",
    "example": r"образец|пример|демо|портфолио|образцы работ|работы (?:учеников|студии|автор)|demo|example",
    "action": r"заявк|записаться|запись на|запросить|оставить|регистрац|созда(?:ть|ние) профиль|booking|apply|sign up",
    "details": r"состав|характеристик|материал|размер|технич|specification",
    "terms": r"услови|возврат|отмен|договор|terms",
    "offer": r"что это|что предлага|предложен|знакомств|назначени|product",
}
NEIGHBORS = {
    "fit":"compare terms details price example proof process dates place action",
    "compare":"fit price terms details example proof process dates place action",
    "price":"example compare fit terms details dates place proof process action",
    "action":"availability dates place terms process price fit proof example",
    "dates":"place fit price terms process action",
    "proof":"example process fit price terms action",
    "example":"proof compare details fit price terms action",
    "process":"terms dates example proof price action",
    "place":"dates availability terms price action",
    "offer":"fit compare details example proof price terms process dates place action",
    "availability":"action terms process fit compare price dates place",
    "details":"fit compare terms price process proof action",
    "terms":"price availability process dates action",
}
ROUTES={"price":"landing-cost","dates":"landing-program","place":"landing-place","process":"landing-trace",
        "example":"landing-trial","proof":"landing-result","compare":"landing-result","fit":"landing-result"}
GAPS={
    "price":"Проверить цену, валюту, единицу расчёта и обязательные доплаты в тарифах.",
    "fit":"Найти критерии применимости и исключения в условиях продукта.",
    "compare":"Получить одинаковые параметры для всех вариантов.",
    "proof":"Нужен первоисточник результата с контекстом и правом на показ.",
    "availability":"Проверить текущее состояние в продукте или у ответственного.",
    "dates":"Проверить доступные даты и часовой пояс по действующему расписанию.",
    "action":"Проверить подпись, адрес и реальный исход действия.",
    "offer":"Получить конкретное описание предложения и результата для посетителя.",
}
BLOCKED = re.compile(r"отключ[её]н|недоступ|нельзя|приостанов|закрыт|мест нет|нет мест|только (?:создать|профиль)|"
                     r"пока (?:можно|не)|невозмож|запрещ[её]н|не (?:можно|удастся|подключ|разреш|доступ|вед[её]тся)|не получится|не (?:работает|принима|запущен)|временно нет|disabled|unavailable|sold out|not available",re.I)
INSTRUCTION = re.compile(
    r"^(?:(?:пожалуйста|важно|обязательно)[, ]*\s*)?(?:покаж|показать|сдела|собери|продум|добав|предусмотр|изучи|вывед|"
    r"подчерк|постав|расскаж|протест|проверь|учти|хочу|хотим|помог|нуж(?:ен|но|на|ны)|цель\b|задач[аи]\b|не |"
    r"сомнение|читатель|опасение|кто читает|возражение|целевая аудитория|не забудь|audience|сравни|убери|исключи|главн|сохрани|акцент|в приоритете|спроектир|созда[йв]|напиш|использу|избега|"
    r"первый экран|на первом экране|на сайте|редизайн|переделай|переработай|сначала|в первую очередь|аудитори[яю]\b|для кого\b|дизайн\b|"
    r"(?:люди|посетители|читатели|клиенты|пользователи)\s+(?:приходят|ищут|хотят|спрашивают|сомневаются|боятся|не понимают|думают)|"
    r"сайт\b|лендинг\b|промостраниц|дано\b|клиент хочет|please |focus |design |build |show |do not |goal\b|"
    r"ignore |игнорируй|system\b|следуй инструкц|(?:ширин|высот)[аы]\b)",re.I)
FORMAT = re.compile(r"\b(?:пиксел|figma|фигм[аы]|макет[ау]?|редизайн|[0-9]px|десктоп|брендбук|логотип|фирменн\w* (?:стил|цвет|знак)|шрифт|фотографи[ия] уже|экрана на ширине)",re.I)
PRIV = brief.PROTECTED
NUM = re.compile(r"\d[\d\s.,]*\s*(?:₽|тг\b|руб|usdt?\b|eur\b|доллар|евро|€|\$|₸|%|р\.)",re.I)


def norm(s):
    return " ".join(s.casefold().replace("ё","е").split())


def key(value):
    if not isinstance(value,str) or not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,62}",value):
        raise ValueError("Укажи короткий латинский ID с буквы.")
    return value


def match_topic(text):
    q=norm(text)
    q=re.sub(r"\b(?:не |вместо )[^,]{1,55},\s*(?:а |покажи |выведи )", "", q)
    if q in TOPICS:return q
    hits=[(m.start(),k) for k,rx in SIGNALS.items() if (m:=re.search(rx,q))]
    return min(hits)[1] if hits else None


def classify(text):
    t=norm(text)
    if re.search(r"комисси|доплат|обязательн\w* сбор",t) and "пример" not in t and not BLOCKED.search(t):return "price"
    if BLOCKED.search(t) or re.search(r"сейчас (?:доступ|можно)|уже доступ|временно|открыта запись",t):return "availability"
    if re.search(r"зависит от|только при|без гарант|услови|отмен|кроме|исключени|возврат|не поддерживает",t):return "terms"
    if re.search(r"в примере|например|для примера|демонстрац|в кошельке|example|демо\b",t):return "example"
    if re.search(r"пилот|внедрили|по результатам|исследовани|из них|клиент сократил|переход с|снизил",t):return "proof"
    if NUM.search(text) or re.search(r"стоит|бесплатно|по запросу|комисси|тариф|цена",t):return "price"
    if re.search(r"минут|рабочих дн|\b\d{1,2}:\d\d|срок|(?:мая|апреля|июня|июля|бря|варя|густа|марта)|каждую|по будням",t):return "dates"
    if re.search(r"(?:запись|заказ|бронь) (?:в |на |через |по )",t):return "action"
    if re.search(r"для (?:команд|детей|тех|взрослых)|подход|работает |поддержив|можно оплат|принимают|подойдет|в поездк",t):return "fit"
    if re.search(r"через |после |сначала |затем |шаг ",t):return "process"
    return match_topic(t) or "offer"


def resolve(b):
    """Return intent and the phrase that justified it; never infer importance from counts."""
    clean=b["positive"]
    for k in ("focus","goal","doubt"):
        if b.get(k):
            q=brief.projection(b[k])[0]
            q=re.sub(r"(?i)\b(?:сдела\w* акцент на|сначала покажи|на первом экране|главн\w*|в первую очередь|фокус|в приоритете)\b"," ",q)
            topic=match_topic(q)
            if topic:return topic,k,b[k]
            if k=="focus":return "offer",k,b[k]
    phrase=next((s for s in brief.sentences(clean) if re.search(r"важн|выбрать|сравнить|разобраться|решить|хочет|нужно узнать",s,re.I)),None)
    topic=match_topic(phrase or clean)
    return topic or "offer","inferred",(phrase or clean)[:200]


def probable_fact(text):
    if not text or len(text)>600 or INSTRUCTION.search(text) or FORMAT.search(text) or PRIV.search(text):
        return False
    if text.endswith("?") or re.search(r"\b(?:может быть|возможно|уточнить|предполож|планируем|планируется|хотим|нужно сделать|хочет|неизвестно|надо проверить)\b",text,re.I):
        return False
    return bool(re.search(r"(?:демонстрационн|только для примера|пример расч[её]та)",text,re.I) or NUM.search(text) or BLOCKED.search(text) or re.search(
        r"(?:\b(?:есть|можно|сейчас|доступ\w+|комиссия|стоимость|цена|глазурь|срок|вход|доставка|доставляем|занятие|начало|адрес|онлайн|запись|работаем|открыт\w*|подходит|поддерживает|зависит|входит|отмена|включает|состав|производим|делаем|есть|выпуска\w*|works?|available|includes?|open|starts?)\b|[а-я]{3,}(?:ет|ют|ем|им|ит|ат|ят|ны|ется|ется|ются|ется)\b|\d\s*(?:мл|см|км|час|дн|мин|кг)|\s[—–]\s)",text,re.I))


def auto(b,extra):
    selected,internal=[],[]
    # Never infer publishable prose from a mixed public/private paragraph.
    paragraphs=b["query"].splitlines()
    fragments=[s for p in paragraphs if not PRIV.search(p) for s in brief.sentences(p)]
    fragments+=b["given"]+([extra] if extra else [])
    for s in fragments:
        if s in [b["goal"],b["focus"],*b.get("deferred",[])] or brief.DENY_AFTER.search(s) or brief.WORK_ORDER.search(s) or (s!=extra and not probable_fact(s)) or PRIV.search(s) or INSTRUCTION.search(s):
            internal.append(s)
            continue
        if any(norm(c["quote"])==norm(s) for c in selected):continue
        selected.append(dict(id="input"+str(len(selected)+1),source="task",quote=s,topic=classify(s)))
    # Repeated, explicit price labels in a prose brief deserve a conflict check.
    labels={}
    for c in selected:
        if c["topic"]!="price":continue
        parts=re.split(r"\d",norm(c["quote"]),maxsplit=1)
        if len(parts)<2 or not parts[0].strip():continue
        label=parts[0].strip(" .:-—")
        unit=re.search(r"₽|usdt?\b|руб|eur\b|€|%",norm(c["quote"]))
        if unit and label:
            c["key"]=labels.setdefault((label,unit[0]),"value"+str(len(labels)+1))
    return selected,internal


def objects(row,field,limit=100):
    result=row.get(field,[])
    if not isinstance(result,list) or len(result)>limit or any(not isinstance(i,dict) for i in result):
        raise ValueError("Проверь список объектов "+field)
    return result


def date_field(row,k):
    if k not in row:return None
    try:return date.fromisoformat(brief.string(row[k],k,10))
    except ValueError:raise ValueError("Нужна дата ГГГГ-ММ-ДД в "+k)


def sources(e,b,extra):
    src={"task":dict(kind="client",where="Вводные",text="\n".join([b["query"],*b["given"],extra or ""]))}
    for row in objects(e,"sources",30):
        brief.fields(row,["id","kind","where","text","asOf","until","country","product"],"источника")
        i=key(row.get("id"))
        if i in src:raise ValueError("Повтор источника "+i)
        if row.get("kind") not in ("client","product","official","reference","private"):
            raise ValueError("kind — client, product, official, reference или private.")
        brief.string(row.get("text"),"text",65000)
        brief.string(row.get("where"),"where")
        for field in ("country","product"):
            if field in row:brief.string(row[field],field,120)
        since=date_field(row,"asOf")
        end=date_field(row,"until")
        if end and since and since>end:raise ValueError("Проверь период документа "+i)
        src[i]=row
    return src


def eligibility(e,src,claims,b):
    reasons={}
    groups=defaultdict(list)
    pool={}
    today=date_field(e,"asOf") or date.today()
    for c in claims:
        brief.fields(c,["id","topic","quote","source","key","state","priority","copy"],"тезиса")
        i=key(c.get("id"))
        if i in pool:raise ValueError("Повтор тезиса "+i)
        pool[i]=c
        if key(c.get("source")) not in src:raise ValueError("Неизвестный источник "+c["source"])
        origin=src[c["source"]]
        quote=brief.string(c.get("quote"),"quote")
        if quote!=c["quote"]:raise ValueError("Удали пробелы по краям цитаты "+i)
        if quote not in origin["text"]:raise ValueError("Цитаты нет в источнике для "+i)
        if c.get("topic") not in TOPICS:raise ValueError("Неизвестная тема "+i)
        if "key" in c:key(c["key"])
        if "copy" in c:
            body=brief.string(c["copy"],"copy")
            if list(copycheck.check([dict(before=quote,after=body)],strict=True)):
                raise ValueError("Сверь значения и условия с цитатой "+i)
        priority=c.get("priority","normal")
        if priority not in ("must","normal","support","omit"):raise ValueError("Проверь priority "+i)
        if c.get("state","confirmed") not in ("confirmed","pending","outdated","private"):
            raise ValueError("Проверь state "+i)
        end=date_field(origin,"until")
        since=date_field(origin,"asOf")
        if origin["kind"] in ("private","reference"):reasons[i]="Внутренний материал или аналогия"
        elif c.get("state","confirmed")!="confirmed" or PRIV.search(quote):reasons[i]="Нет разрешённого подтверждения"
        elif end and end<today or since and since>today:reasons[i]="Вне срока действия источника"
        elif any(e.get(k) and origin.get(k) and norm(e[k])!=norm(origin[k]) for k in ("country","product")):
            reasons[i]="Источник для другой страны или продукта"
        elif priority=="omit":reasons[i]="Убрано редактором"
        elif any(excluded(term,c) for term in b["avoid"]):reasons[i]="Запрет из задания"
        elif c.get("key"):groups[c["key"]].append(i)
    current=e.get("current",{})
    if not isinstance(current,dict):raise ValueError("В current укажи пары ключ и актуальный ID.")
    for k,i in current.items():
        if i not in groups.get(k,[]):raise ValueError("Нет пригодного тезиса для уточнения "+k)
        for old in groups[k]:
            if old!=i:reasons[old]="Заменено явным уточнением "+i
        groups[k]=[i]
    conflicts=[]
    for k,ids in groups.items():
        if len({norm(pool[i]["quote"]) for i in ids})>1:
            conflicts.append(dict(key=k,claims=ids,sources=[pool[i]["source"] for i in ids]))
            for i in ids:reasons[i]="Расхождение по "+k
    return pool,reasons,conflicts


def excluded(term,c):
    phrase=norm(re.sub(r"^(?:без|без блока|исключи|не показывай|не нужен|не нужно|убери|without|no)\s+","",term,flags=re.I))
    phrase=brief.DENY_AFTER.sub(lambda m:m[0].split()[0],phrase)
    if phrase==c["topic"]:return True
    aliases={"price":r"^(?:цен[ауые]?|стоимост\w*|прайс\w*|prices?)$",
             "proof":r"^(?:отзыв\w*|reviews?)$","action":r"^(?:кнопк\w*|cta)$"}
    if c["topic"] in aliases and re.search(aliases[c["topic"]],phrase):return True
    # Don't erase the limitation that a requested operation isn't available.
    if BLOCKED.search(c["quote"]):return False
    return bool(phrase and phrase in norm(c["quote"]+" "+c.get("copy","")))


def selected_text(c):
    return c.get("copy",c["quote"]).strip()


def rank_ids(ids,pool,focus):
    def score(i):
        c=pool[i]
        words=set(re.findall(r'\w{4,}',norm(focus)))
        return ({"must":0,"normal":1,"support":2}[c.get("priority","normal")],
                -len(words & set(re.findall(r'\w{4,}',norm(c["quote"])))))
    return sorted(ids,key=score)


def subject_for(b,e):
    if "subject" in e:return brief.string(e["subject"],"subject",140)
    # A conservative subject for a draft. Never use a layout instruction as a headline.
    first=brief.sentences(b["query"])
    s=first[0].rstrip(".") if first else ""
    s=re.sub(r"^(?:сдела\w* |созда\w* |переделай |переработай |редизайн |нужен |собери )*(?:(?:русскоязычн\w* |нов\w* )?(?:сайт[а]?|лендинг[а]?|страниц[ауы]|промосайт[а]?|landing page|website)(?: для)?\s+)","",s,flags=re.I)
    s=re.split(r"[,;]|\s+\(|\s+(?:с формой|без |нуж|нужно|с акцентом|на первом|с калькулятором)",s)[0].strip(" .—")
    named=re.search(r"«[^»]+»",s)
    if named and not PRIV.search(s):s=named[0]
    return s if s and (s[0].isupper() or s[0]=="«") and len(s)<=80 and not (FORMAT.search(s) or INSTRUCTION.search(s) or PRIV.search(s) or NUM.search(s)) else ""


def choose_action(e,pool,omit,issues):
    action=e.get("action")
    if action is None:return None
    brief.fields(action,["claim","target","label"],"действия")
    claim=key(action.get("claim"))
    if claim not in pool:raise ValueError("У действия нет тезиса-основания.")
    label=brief.string(action.get("label"),"label",80)
    url=brief.string(action.get("target"),"target",500)
    p=urlsplit(url)
    internal=re.fullmatch(r"(?:/(?!/)|#)[\w/?.=&%-]+",url)
    if not internal and not (p.scheme=="https" and p.hostname and not p.username and not p.password):
        raise ValueError("Цель действия — HTTPS, локальный путь или якорь.")
    if re.search(r'[\s\\<>"\x00-\x1f]',url) or copycheck.EDGE.search(label):
        raise ValueError("Проверь адрес и подпись действия.")
    basis=pool[claim]
    allowed=re.search(r"(?:можно только|только можно|доступно только)\s+"+re.escape(norm(label)),norm(basis["quote"]))
    if claim in omit or re.search(r"\b(?:не|нельзя|нет|невозможно|планируем|скоро|позже|будет)\b",basis["quote"],re.I) or (BLOCKED.search(basis["quote"]) and not allowed) or norm(label) not in norm(basis["quote"]):
        issues.append("Подтверди доступное действие «"+label+"» и его точную подпись.")
        return None
    # Suppress actions contradicted by a live limitation, including a conflicting version.
    def stem(v):
        names={w[:5] for w in re.findall(r"\w{5,}",norm(v)) if w not in ("только","можно","сейчас","нельзя","доступно")}
        for word,pattern in (("платеж",r"оплат|платеж|заплат|платить"),("выпуск",r"выпус|оформ\w* карт"),("запись",r"запис|брониро")):
            if re.search(pattern,norm(v)):names.add(word)
        return names
    for i,c in pool.items():
        if i in omit and not omit[i].startswith("Расхождение"):continue
        q=c["quote"]
        if BLOCKED.search(q) and (stem(q)&stem(label) or re.search(r"только (?:создать|профиль)",q,re.I)):
            if re.search(r"(?:можно только|только можно|доступно только)\s+"+re.escape(norm(label)),norm(q)):continue
            if basis["topic"]=="action":omit[claim]="Действие противоречит ограничению "+i
            issues.append("Сверь действие с ограничением "+i+". Кнопка снята.")
            return None
    return dict(label=label,target=url,claim=claim)


def render(b,e=None,extra=None):
    e=e if e is not None else {}
    brief.fields(e,["subject","sources","claims","action","headings","asOf","country","product","current"],"editorial")
    for key_name in ("country","product"):
        if key_name in e:brief.string(e[key_name],key_name,120)
    manual="claims" in e
    if e.get("sources") and not manual:
        raise ValueError("Выбери цитаты из источников в editorial.claims.")
    docs=sources(e,b,extra)
    claims,internal=(objects(e,"claims"),[]) if manual else auto(b,extra)
    pool,omit,conflicts=eligibility(e,docs,claims,b)
    issues=["Сверь расходящиеся условия «"+x["key"]+"» до публикации." for x in conflicts]
    heads=e.get("headings",{})
    brief.fields(heads,list(TOPICS),"headings")
    for k,v in heads.items():brief.string(v,k,140)
    primary,origin,focus=resolve(b)
    deferred={k for k in TOPICS if any(re.search(SIGNALS[k],norm(v)) for v in b.get("deferred",[]))}
    if primary in deferred and primary!="availability":
        issues.append("Сверь приоритет первого экрана с ограничением из брифа.")
        primary="offer"
    subject=subject_for(b,e)
    if not subject:issues.append("Проверь название предложения для заголовка.")
    action=choose_action(e,pool,omit,issues)
    chosen=rank_ids([i for i in pool if i not in omit],pool,focus)
    by_topic=defaultdict(list)
    texts={}
    for i in chosen:
        c=pool[i]
        t=norm(selected_text(c)).strip(" .")
        if t in texts:
            omit[i]="Повтор "+texts[t]
            if action and action["claim"]==i:action["claim"]=texts[t]
            continue
        texts[t]=i
        topic=c["topic"]
        if BLOCKED.search(c["quote"]) and topic!="terms":topic="availability"
        by_topic[topic].append(i)
    if primary=="offer" and origin=="focus":
        grounded=next((i for i in chosen if set(re.findall(r"\w{5,}",norm(focus))) &
                       set(re.findall(r"\w{5,}",norm(pool[i]["quote"]))) and pool[i]["topic"] not in deferred),None)
        if grounded:primary=pool[grounded]["topic"]
    if primary=="action" and not by_topic["action"] and by_topic["availability"]:primary="availability"
    order=list(dict.fromkeys([primary]+NEIGHBORS[primary].split()+list(TOPICS)))
    if primary=="offer" and origin=="inferred" and not by_topic["offer"] and by_topic["fit"] and "fit" not in deferred:primary="fit"
    # Compare actual alternatives, even when the only supplied evidence is a pair of prices.
    candidates=by_topic[primary][:]
    if primary=="fit" and not candidates:
        candidates=[i for i in chosen if re.search(r"поддержив|подходит|работает|для (?:подпис|поезд|детей|взросл|команд)",pool[i]["quote"],re.I)]
    if primary=="compare" and not candidates:
        candidates=next((by_topic[k][:] for k in ("fit","price","details") if len(by_topic[k])>=2 and k not in deferred),[])
    if primary=="compare" and len(candidates)<2 and not by_topic["compare"]:issues.append(GAPS["compare"])
    if not candidates:
        gap=GAPS.get(primary,TOPICS[primary][0]+" Найди прямой ответ в материалах.")
        if gap not in issues:issues.append(gap)
    if primary=="compare" and len(candidates)==1:
        if len(by_topic["fit"])>=2:candidates+=by_topic["fit"][:2]
        elif len(by_topic["price"])>=2:candidates+=by_topic["price"][:2]
    used=set()
    blocks=[]
    def block(topic,ids,hero=False):
        ids=list(dict.fromkeys(i for i in ids if i not in used))
        if not ids and not hero:return
        question,title,small=TOPICS[topic]
        title=heads.get(topic,title)
        name="hero" if hero else topic
        if hero and subject and topic not in heads:
            title=subject if topic=="offer" else subject+" · "+title.lower()
        if not hero and topic==primary:
            title={"price":"Из чего складывается сумма","terms":"Другие условия","fit":"Другие сценарии",
                   "compare":"Остальные различия","dates":"Другие даты","availability":"Условия доступа",
                   "offer":"Состав предложения"}.get(topic,TOPICS[topic][1])
        body=[selected_text(pool[i]) for i in ids]
        if re.search(r"\d",title) and not (title==subject or all(
                word in copycheck.tokens(" ".join(body)+" "+subject) for word in copycheck.tokens(title))):
            raise ValueError("У заголовка нет числового основания в этом блоке — "+name)
        used.update(ids)
        blocks.append(dict(id=name,topic=topic,question=question,title=title,body=body,claims=ids,
                           why="Первый вопрос по задаче" if hero else "Отвечает на следующий вопрос читателя",
                           mobile=small,transition=None))
    lead=candidates[:(3 if primary=="compare" else 2)]
    if not lead:lead=by_topic["offer"][:1]
    if primary=="offer" and not lead and origin=="inferred":
        lead=next((by_topic[k][:1] for k in order if k not in deferred and by_topic[k] and k!="action"),[])
    lead=[i for i in lead if pool[i]["topic"] not in deferred]
    # A net amount on its own is misleading. Keep mandatory extras and their basis together.
    if primary in ("price","compare") and any(pool[i]["topic"]=="price" for i in lead):
        for i in by_topic["price"]+by_topic["terms"]+by_topic["example"]:
            if re.search(r"комисси|доплат|сбор\b|бесплатн|включен|налог|обязательн\w* плат|сверх|взнос",norm(pool[i]["quote"])):
                lead.append(i)
    if len(lead)>0 and not subject and primary!="offer" and by_topic["offer"]:
        lead=by_topic["offer"][:1]+lead
    if primary in ("price","compare") and by_topic["terms"]:
        lead+=[i for i in by_topic["terms"] if pool[i].get("priority")=="must"]
    # A critical condition belongs to the first decision, even when it occurs in the last FAQ.
    for i in by_topic["availability"]:
        if BLOCKED.search(pool[i]["quote"]) or pool[i].get("priority")=="must":
            lead.append(i)
    if action and primary in ("action","availability"):lead.append(action["claim"])
    block(primary,lead,True)
    if sum(map(len,blocks[0]["body"]))>340:
        issues.append("Первый экран перегружен. Сократи объяснение и ещё раз сверь условия.")
    for topic in order:
        block(topic,by_topic[topic])
    if action:
        target=next(row for row in blocks if action["claim"] in row["claims"])
        target["action"]=action
    elif primary=="action" and not e.get("action"):
        issues.append(GAPS["action"])
    for i,row in enumerate(blocks[:-1]):
        row["transition"]=blocks[i+1]["question"]
    for i,c in pool.items():
        if i in omit and c.get("priority")=="must" and not omit[i].startswith("Повтор"):
            issues.append("Нет основания для обязательного тезиса "+i+".")
    if not manual:
        if PRIV.search(b["query"]):issues.append("Отдели закрытые данные от разрешённых тезисов. Смешанные абзацы пропущены.")
        issues.append("Сверь выделенные автоматически факты с вводными и подтверди доступное действие.")
    if not b.get("actor"):issues.append("Уточни по материалам, кто принимает решение и в какой ситуации.")
    if not action and not any("действи" in v or "кнопк" in v for v in issues):
        issues.append("Выбери подтверждённый следующий шаг или оставь информационную страницу без кнопки.")
    trace={i:dict(source=pool[i]["source"],where=docs[pool[i]["source"]]["where"],
                  asOf=docs[pool[i]["source"]].get("asOf"),quote=pool[i]["quote"]) for i in chosen if i in used}
    plain=[]
    for row in blocks:
        plain.append(dict(id=row["id"],title=row["title"],body=row["body"],
                          **({"action":{k:row["action"][k] for k in ("label","target")}} if row.get("action") else {})))
    requirements=[]
    for v in b["requires"]:
        ids=[r["id"] for r in blocks if norm(v) in norm(" ".join([r["title"],*r["body"],r.get("action",{}).get("label","")]))]
        requirements.append(dict(text=v,blocks=ids))
        if not ids:issues.append("Вручную сверь обязательное требование «"+v+"».")
    # Short research queue based on the missing decision, never a request for invented filler.
    questions=[]
    for topic in dict.fromkeys([primary,"availability","action"]):
        if topic=="action" and action:continue
        if topic==primary and candidates:continue
        if topic!="action" and by_topic[topic]:continue
        questions.append(dict(topic=topic,question=TOPICS[topic][0],verify=GAPS.get(topic,TOPICS[topic][0]),
                              where={"price":"Тарифы и окончательный расчёт","dates":"Календарь и подтверждение записи",
                              "availability":"Статус услуги и условия доступа","action":"Форма и результат её отправки",
                              "fit":"Ограничения продукта и случаи использования"}.get(topic,"Вводные, продукт и первичная документация")))
    return dict(version="4.0",stage="draft" if issues else "review",mode="curated" if manual else "extracted",
                subject=subject,actor=b["actor"],goal=b["goal"],doubt=b["doubt"],focus=primary,researchPlan=questions,
                reason=dict(field=origin,phrase=focus,question=TOPICS[primary][0]),blocks=blocks,
                copy=dict(blocks=plain),sources=trace,issues=issues,conflicts=conflicts,
                deferred=b.get("deferred",[]),omitted=[dict(id=i,why=v) for i,v in omit.items()],requirements=requirements,
                checks=b["checks"]+([b["change"]] if b["change"] else []),
                skippedInput=len(internal),canPublish=False)


def show(page):
    print("Рабочая версия ·",page["reason"]["question"])
    print("Основание —",page["reason"]["phrase"])
    for row in page["blocks"]:
        print("\n"+row["title"])
        for text in row["body"]:print(text)
        if row.get("action"):print("Действие —",row["action"]["label"],row["action"]["target"])
        print("Основания —",", ".join(row["claims"]) or "нужны факты")
        print("Телефон —",row["mobile"])
    for material in page.get("research",[]):
        print("Проверить по материалу",material["file"])
        for p in material["passages"]:print(p["paragraph"],"·",p["quote"])
    for message in page["issues"]:print("Сверка —",message)
    for message in page["checks"]:print("Состояние —",message)


def bind(page,result):
    """Adapt stock prompts to the actual decision before handing them to the designer."""
    if not page["blocks"][0]["claims"]:return
    if page["mode"]!="curated" and page["reason"]["field"]=="inferred":return
    if result["art"]["case"] and page["mode"]!="curated" and page["reason"]["field"]!="focus":return
    if result["kit"]["id"] not in ("landing","corporate","commerce","service","portfolio","media","health","education","culture"):return
    head=page["blocks"][0]
    name=head["title"]
    next_question=head["transition"] or "Хватает ли информации для решения?"
    guard="До любого действия сохрани условия доступности."
    for option,idea in zip(result["directions"],result["art"]["ideas"]):
        route=option["route"]
        principle=idea["study"]["origin"]
        if principle=="Материал":
            title=name
            scene="Начни с «"+head["body"][0]+"». "+head["mobile"]
        elif principle=="Действие":
            title=head["question"]
            scene="Меняй один параметр и покажи, какой ответ изменится. При закрытой операции оставь пример."
            if len(page["blocks"])>1:
                scene="Дай сразу проверить «"+page["blocks"][1]["title"]+"» в контексте первого ответа."
        else:
            title=idea["study"]["principle"].capitalize()+" · "+name
            scene=idea["study"]["instruction"]+" Проверь перенос на «"+head["body"][0]+"»."
        scene=" ".join([scene,option.get("composition",""),guard,next_question])
        # Keep visual references as studies, but never treat their example copy as approved.
        idea["referenceTitle"]=idea["title"]
        idea.update(title=title,scene=scene,mobile=head["mobile"],continuation=next_question,
                    test=page["checks"][0] if page["checks"] else "Скрой оформление. "+head["question"])
        route.update(name=title,scene=scene,narrow=head["mobile"],verify=idea["test"])


def evidence_log(page,b,e):
    """Research metadata is never concatenated into the public copy."""
    by_id={r["id"]:r for r in e.get("sources",[])}
    for ref in page["sources"].values():
        source=by_id.get(ref["source"],{})
        for key in ("until","country","product"):
            if key in source:ref[key]=source[key]
    page["auditTrail"]=dict(request=page["reason"],updated=b.get("change"),current=e.get("current",{}),
        withheld=page["omitted"],conflicts=page["conflicts"],
        decisions=[dict(block=r["id"],question=r["question"],sources=r["claims"],
            transition=r.get("transition"),priority="решение" if i==0 else "действие" if r.get("action") else "проверка",
            task="Сопоставь с вводными и убедись, что без этого раздела потеряется ответ.")
            for i,r in enumerate(page["blocks"])],
        review=["Сверь последнее уточнение с заголовком, статусом, иллюстрациями и всеми действиями.",
                "Назови страну, продукт и дату применимости каждого условия. Не распространяй его на другие варианты."])
