"""One local intake for intent, visual planning and the editorial pass. Python 3.9+."""
import re
from pathlib import Path

from handoff import load

FIELDS = "query surface actor goal focus doubt action change detail fact".split()
LISTS = "given avoid requires checks".split()
SURFACES = {"storefront":"commerce", "site":"landing", "website":"landing", "dashboard":"data",
            "backoffice":"admin", "app":"mobile"}
# Intent hints depend on the activity and its object. Never key off example names or prices.
CONTEXT = [
    ("editor", r"(?=.*(?:редакт|заменить|изменить|исправить))(?=.*(?:экспорт|скачать|сохранить).{0,40}(?:png|svg|pdf|макет))"),
    ("admin", r"(?=.*(?:роль|права|подписк))(?=.*(?:участник|наблюдател|доступ сотрудник))"),
    ("admin", r"(?=.*(?:массов|пакетн|импорт|кладовщик|вставля\w* текст))(?=.*(?:правк|строк|код товар|таблиц|назначен|передач))"),
    ("admin", r"(?=.*(?:очеред|закрыт))(?=.*(?:обращен|тикет|заявк))"),
    ("service", r"(?=.*(?:кинозал|кресел|переговорн|вмещает))(?=.*(?:свобод|встреч|мест|заброниров|вместимост))"),
    ("mobile", r"(?=.*(?:показани|осмотр|обход))(?=.*(?:счетчик|с телефона|без сети|офлайн))"),
    ("data", r"(?=.*(?:продал|продаж|выручк|динамик))(?=.*(?:слаб\w* день|период|отклонен|точки|минимум))"),
    ("commerce", r"(?=.*(?:магазин|витрин|покупател))(?=.*(?:остаток|вариант товар|в корзин|штук))"),
    ("media", r"(?=.*(?:журнал|читател|эссе|лонгрид))(?=.*(?:абзац|глав[аеы]|примечани|сноск))"),
    ("education", r"(?=.*(?:ученик|урок|тренажер))(?=.*(?:повтор|упражнени|ошибк|задани))"),
    ("landing", r"(?=.*(?:типографи|тираж|мастерск))(?=.*(?:расчет|запросить образец|калькулятор|рассчитать))"),
]
NEG = re.compile(
    r"\b(?:без|убери(?:те)?|исключи(?:те|ть)?|не (?:надо|нуж\w*|показыва\w*|использу\w*|добавля\w*|дела\w*)|"
    r"no|without|avoid|remove|do not (?:use|add|show))\s+"
    r"(?:(?:онлайн|платн\w*|встроенн\w*|сам\w*|нов\w*|лишн\w*|отдельн\w*|блок\w*|анимации|перехода|"
    r"онлайн[- ]оплат\w*|new|online|a|the)\s+){0,2}"
    r"(?:график\w*|диаграмм\w*|оплат\w*|плат[её]ж\w*|корзин\w*|каталог\w*|логотип\w*|брендинг\w*|"
    r"икон\w*|чарт\w*|отзыв\w*|тариф\w*|форм\w*|charts?|graphs?|checkout|payment\w*|cart|logo|catalog\w*)\b", re.I)
ASSET = re.compile(
    r"\b(?:(?:логотип\w*|лого|айдентик\w*|брендбук\w*|фотографи\w*|фото|каталог\w*|logo|photos?)\s+"
    r"(?:(?:уже|already)\s+)?(?:есть|готов\w*|предоставлен\w*|сохраняем|имеется|exists?|ready)|"
    r"(?:уже (?:есть|готов\w*)|сохрани(?:те|ть)?|не меняй|existing|keep)\s+(?:фирменн\w* )?"
    r"(?:логотип\w*|знак|лого|айдентик\w*|брендбук\w*|фото|каталог\w*|logo))\b", re.I)
STATIC_PAIR = re.compile(r"\b(?:и|также|плюс|вместе с|and)\s+(?:отдельн\w* |его |её |ее |a )?"
                         r"(?:статич\w* верси\w*|(?:вариант|верси\w*) без (?:движени\w*|анимаци\w*)|static version)\b",re.I)


def string(value, field, size=2000):
    if not isinstance(value,str) or not value.strip() or len(value)>size or "\x00" in value:
        raise ValueError(f"Ожидается непустая строка {field} до {size} знаков.")
    return value.strip()


def strings(row, key):
    values=row.get(key, [])
    if not isinstance(values,list) or len(values)>100:
        raise ValueError("Нужен список строк в "+key+" (до 100).")
    return [string(v,key) for v in values]


def fields(row, allowed, name):
    if not isinstance(row,dict) or set(row)-set(allowed):
        raise ValueError("Проверь поля "+name+". Допустимы "+", ".join(allowed)+".")


def read(path):
    if not path:return {}
    if not Path(path).is_file() or Path(path).stat().st_size>2_000_000:
        raise ValueError("Нужен локальный бриф до 2 МБ.")
    row=load(path)
    fields(row,FIELDS+LISTS+["motion"],"брифа")
    for k in FIELDS:
        if k in row:row[k]=string(row[k],k,32000 if k=="query" else 2000)
    for k in LISTS:row[k]=strings(row,k)
    movement=row.get("motion",{})
    fields(movement,["anchor","mode"],"motion")
    if "anchor" in movement:string(movement["anchor"],"anchor")
    if movement.get("mode","auto") not in ("auto","both","static","prototype"):
        raise ValueError("Режим движения — auto, both, static или prototype.")
    return row


def sentences(text):
    return [s.strip() for s in re.split(r'(?<=[.!?])\s+|[\r\n]+',text) if s.strip()]


def projection(text):
    assets,limits=[],[]
    def remember(bucket):
        def remove(m):
            bucket.append(m[0])
            return " "
        return remove
    clean=ASSET.sub(remember(assets),text)
    clean=NEG.sub(remember(limits),clean)
    clean=re.sub(r"\b(?:авторск\w*|оригинальн\w*|печатн\w*) график[уаеи]\b|\bо графике\b",
                 "иллюстрация",clean,flags=re.I)
    return " ".join(clean.split()),assets,limits


def infer_surface(q):
    if re.search(r'\b(?:лендинг\w*|landing page|одностраничник\w*)\b',q[:85]) and not re.search(
            r'^(?:логотип|иконк\w*|кнопк\w*|микроанимац\w*) ',q):
        return "landing"
    if re.search(r'^(?:(?:сделай|создай|нарисуй|редизайн|нужен) )?(?:сайт[а]?|website)\b',q) and re.search(
            r'форм\w* заявк|типографи|мастерск|калькулятор|логотип|иллюстраци|карты для|продукт\w* для',q):
        return "landing"
    # A specific delivered surface outweighs an industry or sample dataset.
    if re.search(r'\b(?:сайт|промосайт|письмо|рассылк\w*|афиша|логотип|презентац\w*|упаковка|иконки|редактор|дашборд|портфолио|мобильное приложение|магазин|админка)\b',q[:50]):
        return None
    return next((k for k,rx in CONTEXT if re.search(rx,q)),None)


def prepare(a,kits,motion):
    data=read(a.brief)
    raw=" ".join(filter(None,[data.get("query"),a.query])).strip()
    if not raw and not data.get("goal") and not data.get("surface"):
        raise ValueError("Дай описание задачи или --brief с query, surface или goal.")
    if len(raw)>32000:raise ValueError("Сократи запрос до 32000 знаков. Материалы передавай отдельно.")
    goal=a.goal or data.get("goal")
    a.detail=a.detail or data.get("detail")
    a.fact=a.fact or data.get("fact")
    query=raw or goal or data["surface"]
    parts=sentences(query)
    # Extraction preserves wording, without promoting a source or a change of state to a directive.
    if not goal:
        goal=next((s for s in reversed(parts) if re.match(
            r'^(?:цель\b|главное\b|важнее всего\b|помоги\w* |человек\w* (?:нужно|должен)|задача\b|в первую очередь\b|основная цель\b|акцент\b|goal\b)',s,re.I)),None)
    focus=data.get("focus") or next((s for s in reversed(parts) if re.search(
        r'(?:сдела\w* акцент|главный акцент|акцент на|на первом экране|в первую очередь|сначала покажи|главное\b|в приоритете|primary focus)',s,re.I)),None)
    checks=[s for s in parts if re.match(r'^(?:проверь|проверить|предусмотри|протестируй|test |verify )',s,re.I)]
    tasks=[s for s in parts if s not in checks]
    # Keep interaction and safety tests when the test itself is the whole request.
    base=" ".join(tasks) or query
    if goal and goal not in base:base+=" "+goal
    if focus and focus not in base:base+=" "+focus
    clean,assets,limits=projection(base)
    avoid=data.get("avoid",[])
    for phrase in avoid:
        clean=re.sub(r"(?<!\w)"+re.escape(phrase)+r"(?!\w)"," ",clean,flags=re.I)
    limits.extend(avoid)
    mode=data.get("motion",{}).get("mode","auto")
    if STATIC_PAIR.search(clean) and re.search(r"переход|анимац|движени|motion|transition",clean,re.I):
        clean=STATIC_PAIR.sub("",clean)
        if mode=="auto":mode="both"
    if a.reduced or mode=="static":a.reduced=True;mode="static"
    clean=clean.strip(" ,.-") or data.get("surface") or ""
    q=motion.norm(clean)
    surface=data.get("surface")
    if surface:
        surface=SURFACES.get(surface,surface)
        if surface not in {k["id"] for k in kits}:raise ValueError("Неизвестный surface. Используй ID из design.py kits.")
    action=data.get("action")
    if action and action not in motion.data()["actions"]:raise ValueError("Неизвестное действие. Сверь motion.py actions.")
    if action and action in avoid:raise ValueError("Запрошенное действие одновременно исключено.")
    if a.view and action and a.views[a.view]["action"]!=action:raise ValueError("Действие и выбранный вид несовместимы.")
    if a.kit and surface and a.kit!=surface:raise ValueError("Уточни конфликт --kit и surface.")
    reason="явный выбор" if a.kit or a.route or surface else ""
    a.kit=a.kit or surface
    if not a.kit and not a.route:
        oper=motion.kit_for(clean,a.stack)
        context=infer_surface(q)
        if oper in ("checkout","finance") and motion.payment(q) and motion.OUTCOME.search(q):
            a.kit=oper
        else:a.kit=context or oper
        reason="носитель или операция" if a.kit else "совпадения с описаниями наборов"
    a.action=action
    a.query=clean
    a.goal=goal
    a.exclusions=" ".join(limits).casefold()
    a.intake=dict(query=raw,positive=clean,actor=data.get("actor"),focus=focus,goal=goal,
                  doubt=data.get("doubt"),given=data.get("given",[])+assets,avoid=limits,
                  requires=data.get("requires",[]),checks=data.get("checks",[])+checks,
                  change=data.get("change"),motion=dict(data.get("motion",{}),mode=mode),
                  action=action,origin=reason)
    return data


def summary(result):
    b=result["brief"]
    art=result["art"]
    m=result.get("motion") or {}
    small=dict(kit=result["kit"]["id"],goal=b["goal"] or art["goal"],focus=b["focus"],
               doubt=b["doubt"] or art["ideas"][0]["test"],action=m.get("action"),
               mode=m.get("mode"),directions=[dict(id=i["route"],title=i["title"]) for i in art["ideas"]],
               why=art["rationale"],references=[r["id"] for r in result["references"]],
               risk=art["ideas"][0]["risk"],avoid=b["avoid"],checks=b["checks"])
    if "explain" in result:small["explain"]=result["explain"]
    return small


def explain(a,result,kits,ranking):
    b=result["brief"]
    kit=result["kit"]["id"]
    ids=[i["route"] for i in result["art"]["ideas"]]
    options=[dict(kit=k["id"],matches=score) for score,k in ranking[:3]]
    close=len(options)>1 and options[0]["matches"]-options[1]["matches"]<=2
    return dict(surface=kit,reason=b["origin"],positive=b["positive"],excluded=b["avoid"],
                given=b["given"],candidates=options,checkIntent=bool(close and not a.route and not a.kit),
                selected=ids[0],why=result["art"]["rationale"],omitted=result["art"]["omitted"],
                alternatives=[dict(id=r["id"],condition=r["when"],reason="исключено" if r["id"] in result["excluded"]
                    else "условия для другого хода") for k in kits if k["id"]==kit for r in k["routes"] if r["id"] not in ids],
                changes=result["art"]["changes"])
