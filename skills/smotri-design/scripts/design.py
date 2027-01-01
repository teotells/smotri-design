#!/usr/bin/env python3
"""Read the bundled collection and compose a design brief locally. No network or packages."""
from collections import Counter
from pathlib import Path
import argparse
from functools import lru_cache
from hashlib import blake2s
import json
import re
import sys
import unicodedata

ROOT = Path(__file__).resolve().parents[1] / "references"
ALBUM = Path.home() / ".codex" / "skill-sources" / "research-smotr"
STOP = set("сделай сделайте создать нужна нужно нужен проект сайт сайта сайты дизайн красивый интерфейс экран продукт страницу страница для как про или при это the for and with design web website app ui ux from page make".split())
SOURCE = {"лебедев":"LE", "студия":"LE", "artlebedev":"LE", "lebedev":"LE", "далее":"DA",
          "dalee":"DA", "awwards":"AW", "cpeople":"CP", "robot":"RR", "редмэдробот":"RR"}
# Phrases distinguish the task from the client's industry.
INTENT = {
    "brand": r"\bлого\b|логотип|айдентик|фирменн\w* стил|\blogo\b|брендинг|wordmark",
    "map": r"карт[ауы] (?:города|местности|мира|пунктов|выдачи|доставки|филиалов)|пункт\w* выдачи|\bпвз\b|маршрут|географ|\bmaps?\b",
    "finance": r"финтех|перевод\w* (?:средств|денег)|кошел|\bfintech\b|банковск\w+ карт|истори\w* (?:операций|платежей|переводов)|выписк\w* по счет|обмен валют",
    "checkout": r"\bcheckout|оплат|оформлени\w+ заказ|платежн\w+ форм|корзин",
    "commerce": r"каталог|маркетплейс|карточк\w+ товар|\bмагазин\b|интернет магазин|e ?commerce|\bpdp\b",
    "admin": r"админ|кабинет оператора|канбан|очеред\w* (?:заяв|заказ|обращ|тикет)|\bcrm\b|back ?office",
    "data": r"дашборд|\bграфик(?:и|а|ов)?\b|\bдиаграмм|инфографик|визуализаци\w+ данн|dashboard|аналитическ\w+ панел",
    "mobile": r"\btma\b|mini ?app|мобильн\w+ прилож|telegram|телеграм",
    "signage": r"навигаци\w+ (?:в|по|для|аэропорт|музе)|вывеск|wayfinding|указател",
    "packaging": r"упаковк|этикетк|packag|label design",
    "print": r"полиграф|плакат|обложк\w+ книг|печатн|постер|poster",
    "system": r"дизайн систем|design system|ui ?kit|библиотек\w+ компонент",
    "service": r"личн\w+ кабинет|бронирован|самообслуживан|сайт (?:отеля|гостиницы)|hotel (?:website|booking)",
    "landing": r"\b(?:лендинг\w*|посадочн(?:ая|ую)|промо ?(?:сайт|страниц)\w*|одностраничник\w*|микросайт\w*|landing|microsite|one page|(?:launch|promo|promotional|marketing) page)\b",
    "slides": r"презентац|питчдек|pitch deck|slides",
    "corporate": r"корпоративн\w+ сайт|corporate (?:website|site)",
    "email": r"рассылк|письм[аоу]\b|дайджест|newsletter|\bemail\b",
    "icons": r"иконк|пиктограмм|icon set",
    "ai": r"чат ?бот|(?:ии|ai) (?:ассистент|помощник|агент|поиск)|ai assistant|ии ассистент|\bllm\b|copilot",
    "immersive": r"\bwebgl\b|\b3d\b|иммерсив|\bvr\b",
    "motion": r"моуш|анимац|анимир\w*|motion|\banimat\w*|\b(?:gsap|scrolltrigger|lottie|rive|microinteractions?|transitions?|видеоплеер\w*|микровзаимодейств\w*)\b",
    "education": r"\bурок|обучен|тренажер|онбординг|\blms\b",
    "game": r"\bигр(?:а|ы|у)\b|игрово|\bhud\b|аркад|геймдизайн",
    "editor": r"\beditor\b|редактор(?!ск)|конструктор|артборд",
    "portfolio": r"портфолио|portfolio",
    "health": r"клиник|результат\w* анализ|\bврач\w*|прием к врачу|медицин|пациент",
    "culture": r"афиш|музе|фестивал|выставк|событи",
    "media": r"лонгрид|журнал|longread|издани",
    "social": r"соцсет|социальн\w+ сет|сторис|пост для|баннер",
    "object": r"промышленн\w+ дизайн|корпус|предметн\w+ дизайн"
}
FAMILIES = [
    "swiss ledger native clinical diagrams wayfinding",
    "brutal kinetic grotesk monogram construct deco",
    "newsprint risograph paper folk botanical comic",
    "glass devices exploded playful generative pixel",
    "stilllife luxury gallery cinema architecture",
    "industrial console atlas"
]

@lru_cache(maxsize=9)
def load(name):
    return json.loads((ROOT / (name + ".json")).read_text(encoding="utf-8"))

def norm(text):
    s = unicodedata.normalize("NFKC", text).casefold().replace("ё","е")
    return " ".join(re.findall(r"[^\W_]+",s))

def terms(text):
    return set(w for w in norm(text).split() if len(w)>1 and w not in STOP)

def overlap(query, target):
    common = query & target
    similar = sum(any(len(t)>=5 and t[:5]==w[:5] for t in target) for w in query-common if len(w)>=5)
    return 3 * len(common) + similar

def shortlist(q, options, intent=False):
    words = terms(q)
    ranked = []
    # A site about a printed product is still a site. Keep specific requests like
    # a booking system, store, logo for a site, or a component ahead of this fallback.
    site = intent and re.search(r"\b(?:сайт|сайта|сайты|website|site|homepage|web page|веб страниц\w*)\b",q)
    for x in options:
        score = overlap(words,terms(x["tags"]+" "+x["name"]+" "+x["id"]))
        if intent:
            match = re.search(INTENT[x["id"]], q)
            if site and x["id"]=="landing" and not re.search(r"\b(?:для|на|в|из|for|on|of|in) $",q[:site.start()]):
                specific=any(r.get("needsCue") and overlap(words,terms(r["cues"])) for r in x["routes"])
                score += 10 if specific else 8
            if match:
                # The requested deliverable often precedes a domain or channel.
                score += 9
                if len(q[:match.start()].split()) <= 2 and not re.search(r"\b(?:для|после|в|for|on) $",q[:match.start()]):
                    score += 5 if match.start() else 8
                if x["id"] == "mobile" and re.search(r"\b(?:корзин|оплат|каталог|перевод|запис|банков|кошел|анализов|пациент|транзакц|бронирован)",q):
                    score -= 13
        if x["id"] in words:
            score += 4
        if score:
            ranked.append((score,x))
    if intent and not ranked and re.search(r"\b(сайт|сайта|website|site|веб|web)\b",q):
        fallback = "service" if re.search(r"отел|гостин|hotel|booking",q) else "landing"
        ranked.append((1,next(v for v in options if v["id"]==fallback)))
    return sorted(ranked,key=lambda x:-x[0])

# Fallbacks are editorial choices, used when the brief contains no stronger subject.
READING = {
    "landing":"book-artdir kov-57", "corporate":"kov-129 book-architecture",
    "commerce":"book-laws kov-60", "checkout":"book-forms kov-188",
    "finance":"kov-159 book-perception", "admin":"book-interfaces kov-136",
    "data":"book-tufte kov-107", "mobile":"book-mobile kov-168",
    "map":"kov-76 book-tufte2", "editor":"book-micro kov-188",
    "media":"book-bringhurst kov-83", "portfolio":"kov-35 book-artdir",
    "culture":"book-samara kov-174", "brand":"book-identity kov-124",
    "packaging":"package book-logo", "print":"grid kov-120",
    "signage":"kov-141 book-mismatch", "object":"book-dondesign kov-88",
    "slides":"kov-145 book-tufte", "motion":"book-animation kov-51",
    "immersive":"kov-47 book-artdir", "game":"book-animation kov-107",
    "social":"book-basics kov-39", "service":"book-krug kov-76",
    "education":"book-access kov-83", "health":"book-mismatch book-forms",
    "email":"kov-189 book-content", "ai":"kov-98 book-perception",
    "icons":"kov-78 book-dondesign", "system":"book-frost kov-117"
}

def books(query="",kit=None,group=None,brief=False):
    q,whole = terms(query),norm(query)
    defaults=READING.get(kit,"").split()
    hits=[]
    for b in load("books"):
        if (kit and kit not in b["kits"]) or (group and b["group"]!=group):
            continue
        src=b["sources"]
        title=" ".join(s["title"] for s in src)
        exact=whole in [norm(b["id"])]+[norm(s["id"]) for s in src]
        score=4*overlap(q,terms(b["topic"])) + 3*overlap(q,terms(title))
        score+=overlap(q,terms(b["basis"]+" "+b["apply"]+" "+b["test"]))
        if whole and (exact or whole in norm(title)):score+=90 if exact else 20
        if whole and not score and not brief:continue
        if b["id"] in defaults:
            score+=(10 if brief else 2)*(2-defaults.index(b["id"]))
        hits.append((score,b))
    ordered=[x for _,x in sorted(hits,key=lambda pair:-pair[0])]
    if not brief or not ordered:return ordered
    first=ordered[0]
    second=next((x for x in ordered[1:] if x["group"]!=first["group"]),None)
    return [first,second] if second else ordered[:2]

def print_book(b,compact=False):
    print("\n["+b["id"]+"]",b["sources"][0]["title"])
    if not compact:print("Основание —",b["basis"])
    print("В макете —",b["apply"])
    print("Проверка —",b["test"])
    for s in (b["sources"][:1] if compact else b["sources"]):
        print("["+s["id"]+"]",s["level"],"—",s["title"] if not compact else "",s["url"])
        if not compact:
            for link in s.get("more",[]):print(link)

FRAME_TYPES = {
    "screen":"Экран или макет интерфейса", "fragment":"Фрагмент интерфейса",
    "graphic":"Графика или фотография", "diagram":"Схема или разбор процесса",
    "presentation":"Презентация дизайна или носитель"
}
WEB_KITS = set("landing corporate portfolio immersive media commerce checkout service mobile finance admin data ai editor health education map system".split())

UI_ROLES = {FRAME_TYPES["screen"],FRAME_TYPES["fragment"]}
DIGITAL = {"Веб-дизайн","Промосайт","Магазин и каталог","Интерфейс","Рабочий интерфейс","Оплата",
           "Мобильный продукт","Портфолио. Отдельный кадр","Презентация веб-проекта","Веб-проект",
           "Цифровой проект","Цифровой продукт","Игра","Дизайн-концепт","Исследование и разработка"}

def more(key):
    group = load("screens").get(key)
    if not group:
        return None
    rows = []
    for pic in group["pictures"]:
        path = ALBUM / "screens" / pic["file"]
        rows.append(dict(pic, frame=str(path) if path.is_file() else ""))
    return dict(group, pictures=rows)

def includes(group, role):
    return bool(group and any(p["role"] == FRAME_TYPES[role] for p in group["pictures"]))

def observations(group):
    if not group:
        return ""
    return " ".join([p["seen"] for p in group["pictures"]] +
                    [group[k] for k in ("mind","transfer","test")])

def counters(db, studies):
    import lab
    w = db["works"]
    extras = load("screens")
    types = Counter(pic["role"] for entry in extras.values() for pic in entry["pictures"])
    return {"extra_projects":len(extras),"extra_frames":sum(types.values()),"extra_types":dict(types),
            "catalog_notes":len(load("catalog-notes")),"works":len(w),"frames":sum(bool(x["image"]) for x in w),"studies":len(studies),
            "motion":load("motion")["summary"],
            "art_direction":{"version":"7.0","fieldwork":len(load("fieldwork")),"pilot":sum(w["cohort"]=="Пилот" for w in load("fieldwork")),"cases":len(load("workshop")),
                             "sketches":sum(len(c["ideas"]) for c in load("workshop")),
                             "practice":len(lab.cases()),"practice7":120,"controls7":24,"observations":sum(bool(r["observation"]) for r in load("fieldwork")),"external":len(lab.rows("sources")),
                             "paired_studies":len(lab.rows("sequences")),"contrasts":len(load("contrasts"))},
            "sources":dict(Counter(x["source"] for x in w)), "kits":len(load("kits")),
            "routes":sum(len(x["routes"]) for x in load("kits")), "styles":len(load("styles")), "elements":len(db["facets"]), "reading_rules":len(load("books"))}

def path_to_frame(row):
    path = ALBUM / "frames" / (row["id"]+".jpg")
    return str(path) if row["image"] and path.is_file() else ""

def card(row, studies):
    item = {k:row[k] for k in ("id","title","source","kind","url","year","medium","layout")}
    if row.get("credit"): item["credit"] = row["credit"]
    item["frame"] = path_to_frame(row)
    item["study"] = row["id"] in studies
    item["extra_roles"] = [p["role"] for p in load("screens").get(row["id"],{}).get("pictures",[])]
    return item

def inspect(row,db,studies):
    result = dict(row,frame=path_to_frame(row))
    result["study"] = studies.get(row["id"])
    result["extra"] = more(row["id"])
    result["catalog_note"] = load("catalog-notes").get(row["id"])
    result["elements"] = [db["facets"][code] for code in row["details"]]
    result["status"] = ("Разбор по кадру и автоматические признаки" if result["study"] else
                        "Автоматические признаки превью" if row["image"] else "Только запись каталога")
    if row["image"]:
        result["reading"] = ("Больше локальных перепадов яркости " + row["focus"] +
            ". Проверь, совпадает ли эта область со смысловым центром. Это не измерение взгляда.")
    return result

def rank(db, studies, query, source="", kit=None, visual=False, authored=False, detail=None,
         extra=False, frame_type=None, pair=False, prefer_screens=False):
    q = terms(query)
    query_key = norm(query)
    picker = re.search(r"\b(?:выбор\w* дат[ыау]?|выбрать дат[уаы]?|диапазон\w* дат|выбор\w* период\w*|date ?picker|date ?range(?: ?picker)?)\b", query_key)
    if picker:
        q = {"календарь","calendar","datepicker"}
    extras = load("screens")
    src = norm(source).replace(" ","")
    rows=[]
    # A rare subject in a matching kit is more useful than a second generic word.
    pool = [w for w in db["works"] if not kit or kit in w["kits"]]
    common = Counter(word for w in pool for word in q.intersection(norm(w["title"]).split())) if q else {}
    for w in pool:
        if source and SOURCE.get(src,src.upper()) != w["id"][:2] and src not in norm(w["source"]).replace(" ",""):
            continue
        if (visual and not w["image"]) or (authored and w["id"] not in studies):
            continue
        if detail and detail not in w["details"]:
            continue
        group = extras.get(w["id"])
        if extra and not group or frame_type and not includes(group,frame_type):
            continue
        if pair and (not group or len(group["pictures"]) < 2):
            continue
        title = norm(w["title"])
        title_terms = set(title.split())
        matched = 3*overlap(q,title_terms)
        for word in q & title_terms:
            if common[word] <= max(2,len(pool)//20):
                matched += 9
        if query_key and query_key in {title, norm(w["id"])}:
            matched += 40
        if q:
            attrs = [w[k] for k in ("kind","layout","medium","award","year","source","id")]
            attrs.extend(db["facets"][k]["name"] for k in w["details"])
            matched += 2*overlap(q,terms(" ".join(attrs)))
            primary = studies.get(w["id"],{})
            visible = [primary.get("seen","")] + [pic["seen"] for pic in (group or {}).get("pictures",[])]
            matched += 2*overlap(q,terms(" ".join(visible)))
            if picker:
                # Calendar artwork and product names alone do not demonstrate a selection.
                for pic in (group or {}).get("pictures", []):
                    if pic["role"] not in UI_ROLES or not re.search(r"\bкалендар\w*", pic["seen"].lower()):continue
                    matched += 22
                    if re.search(r"пол[яе] дат|выбор\w* дат|поверх форм|диапазон дат|недел|ячейк|шкал\w* времени|столбц\w* дней", pic["seen"].lower()):
                        matched += 15
                    break
            matched += max(overlap(q,terms(" ".join(primary.values()))),
                           overlap(q,terms(observations(group))))
            if query_key and len(query_key) >= 4 and query_key in title:
                matched += 6
        if q and not matched:
            continue
        score = matched + (3 if w["id"] in studies else 0) + bool(w["image"])
        if prefer_screens and group:
            score += 4 if includes(group,"screen") else 2 if includes(group,"fragment") else 0
        if kit and w["kits"] and w["kits"][0] == kit:
            score += 2
        rows.append((score,w))
    return [w for _,w in sorted(rows,key=lambda v:-v[0])]

def figma_plan(kit):
    if kit["id"] in {"print","packaging","signage","object","brand","social","slides","motion","icons"}:
        return "Если результат входит в интерфейс, сначала собери и покажи его в Figma. До явной приёмки версии пользователем не меняй фронтенд."
    return ("Сначала собери в Figma редактируемые макеты под целевые ширины, проверь состояния и переходы. "
            "Покажи версию и ссылки на фреймы. Переноси во фронтенд только принятые пользователем части. "
            "Затем сравни Figma с браузером на тех же данных и ширинах.")

def rotate(pool, step):
    if not pool:
        return []
    split = step % len(pool)
    return pool[split:] + pool[:split]


def proposals(args, q, kit, styles, blocked):
    """Choose structures before styling. Distinct routes survive even if one style is required."""
    def tie(x):
        return blake2s((q+"/"+x["id"]).encode(),digest_size=8).digest()
    # Explicit exclusions are not topics. The caller can always pin a route by ID.
    # Allow two modifiers in «без блока сравнения тарифов» without consuming the next clause.
    omitted = r"(?:(?:платн\w*|бесплатн\w*|годов\w*|сравнени\w*|блока|списка|лишн\w*|paid|free|monthly|annual|yearly|live) ){0,2}\w+"
    positive = re.sub(r"\b(?:без|исключи|убери|не (?:надо|показывай|нуж\w*)|no|without|avoid|remove) "
                      + omitted + r"(?: (?:и|или|and|or) " + omitted + r")*", " ", q)
    positive = " ".join(positive.split())
    words = terms(positive)
    negative = (terms(q)-words) | terms(getattr(args,"exclusions",""))
    def cues(x):
        phrase = any(" "+p+" " in " "+positive+" " for p in x.get("phrases",()))
        return overlap(words,terms(x["cues"])) + 3*phrase
    def fit(x):
        return (10*cues(x) + 2*overlap(words,terms(x["name"]+" "+x["when"])) +
                overlap(words,terms(x["scene"])))
    # The subject belongs to the brief even when its usual composition is excluded.
    suggested=[r for r in kit["routes"] if r.get("alternatives") and cues(r)>0]
    subject=min(suggested,key=lambda r:(-fit(r),tie(r))) if suggested else None
    director = getattr(args, "director", None)
    authored = director.ideas if director else {}
    routes = []
    for row in kit["routes"]:
        excluded=getattr(args,"exclusions","")
        deny={"landing-type":r"тариф|подписк", "commerce-source":r"без (?:фото|макро)|without photos",
              "landing-cut":r"без макро|without macro"}
        if row["id"] in deny and re.search(deny[row["id"]],excluded):
            if row["id"]==args.route:raise ValueError("Выбранная композиция противоречит запрету.")
            if director:director.excluded.append(dict(route=row["id"],why="Прямое ограничение брифа."))
            continue
        if row["id"] in blocked:
            continue
        if row["id"] not in (args.route,getattr(args,"editorial_route",None)) and row["id"] not in authored and not cues(row) and (row.get("needsCue") or
                (kit["id"]=="landing" and overlap(negative,terms(row["cues"])))):
            continue
        r = dict(row,styles=[s for s in row["styles"] if s not in blocked])
        if r["sample"] in blocked:
            del r["sample"], r["look"]
        routes.append(r)
    if not routes or (len(routes)<3 and kit["id"]!="landing"):
        raise ValueError("Оставь хотя бы три композиции этого кита или придумай новую по брифу.")
    by_fit = sorted(routes,key=lambda r:(-fit(r),tie(r)))
    if args.route and args.route not in {r["id"] for r in routes}:
        raise ValueError("Проверь ID композиции, выбранный кит и исключения.")
    requested=getattr(args,"editorial_route",None)
    if requested and not args.route and args.variant==1 and not authored:
        relevant=next((r for r in routes if r["id"]==requested and r.get("alternatives")),None)
        if relevant:subject=relevant
    if kit["id"]=="landing" and authored:
        alternatives={}
        routes=rotate(by_fit,args.variant-1)
        if args.route:routes.sort(key=lambda r:r["id"]!=args.route)
    elif kit["id"]=="landing":
        first=next((r for r in routes if r["id"]==args.route),by_fit[0])
        if not subject or (args.route and first["id"] not in subject["alternatives"]):
            subject=first
        alternatives=subject["alternatives"]
        routes=[r for r in by_fit if r["id"] in alternatives or r["id"]==subject["id"]]
        if not routes:
            raise ValueError("Исключены все подходящие композиции лендинга.")
        lead=args.route or subject["id"]
        routes.sort(key=lambda r:r["id"]!=lead)
        routes[1:]=rotate(routes[1:],args.variant-1)
    else:
        alternatives={}
        routes=rotate(by_fit,args.variant-1)
        if args.route:routes.sort(key=lambda r:r["id"]!=args.route)
    for route in routes:
        route.pop("alternatives",None)
        if route["id"] in alternatives:
            route.update(alternatives[route["id"]],adapted=True)
    if director:
        routes = director.select(routes, fit)
        for route in routes:
            if route["id"] in authored:
                idea = authored[route["id"]]
                route.update(name=idea["title"], scene=idea["scene"], narrow=idea["mobile"],
                             verify=idea["test"], adapted=True)

    pool = [s for s in styles if (kit["id"] in s["fits"] or s["id"]==args.style) and s["id"] not in blocked]
    if not pool or args.style in blocked:
        raise ValueError("Выбранный стиль исключён или не осталось подходящих стилей.")
    ranks = {s["id"]:value for value,s in shortlist(q,pool)}
    family = {name:i for i,f in enumerate(FAMILIES) for name in f.split()}
    def affinity(r,s):
        return ranks.get(s["id"],0) + 4*(s["id"] in r["styles"])
    options = []
    used, families = set(),set()
    for i,r in enumerate(routes[:3]):
        def priority(s):
            sid=s["id"]
            return (sid in used, -(affinity(r,s) + 2*(family[sid] not in families)),tie(s))
        choices = sorted(pool,key=priority)
        if not i:
            if args.style:
                choices.sort(key=lambda x:x["id"]!=args.style)
            elif args.variant > 1:
                first = min(pool,key=lambda s:(-affinity(by_fit[0],s),tie(s)))
                choices.sort(key=lambda s:s is first)
        if director and director.rules and not args.style and kit["id"]!="motion":
            original = choices[0]
            choices.sort(key=lambda s: (s["id"] in used, -director.score(s["id"])))
            if original is not choices[0]:
                director.changes.append(dict(before=original["id"], after=choices[0]["id"], reason="профиль"))
        chosen=choices[0]
        options.append(dict(chosen,route=r))
        used.add(chosen["id"])
        families.add(family[chosen["id"]])
    return options


def directions(args,kits,styles,db,studies):
    q=norm(args.query)
    tasks=shortlist(q,kits,True)
    req = next((k["id"] for k in kits if any(x["id"]==args.route for x in k["routes"])),None)
    if args.route and not req:
        raise ValueError("Неизвестный ID композиции — "+args.route)
    if not tasks and not args.kit and not req:
        raise ValueError("Тип задачи не определён. Выбери --kit из списка kits.")
    kit = args.kit or req or tasks[0][1]["id"]
    primary=next(x for x in kits if x["id"]==kit)
    related=[v["id"] for score,v in tasks if v["id"]!=kit and score>=8][:2]
    by_id={w["id"]:w for w in db["works"]}
    valid={v["id"] for v in styles} | {r["id"] for k in kits for r in k["routes"]}
    images=getattr(args,"motion_ids",set())
    blocked={value.upper() if value.upper() in by_id or value.upper() in images else value.lower() for value in args.avoid}
    if any(k.startswith("wf") for k in blocked):
        import fieldwork
        valid.update(fieldwork.cards())
    unknown=blocked-valid-set(by_id)-images-set(getattr(args,"views",()))
    if unknown:
        raise ValueError("Неизвестные исключения — "+", ".join(sorted(unknown)))
    if getattr(args, "art", False):
        from direction import Director
        args.director = Director(args, kit, styles, db, load("screens"), blocked)
    options=proposals(args,q,primary,styles,blocked)
    web=kit in WEB_KITS
    frames=load("screens")
    selected=set()
    refs=[]
    def include(w,why):
        if len(refs)>=3 or w["id"] in blocked or w["id"] in selected:
            return
        selected.add(w["id"])
        refs.append(dict(card(w,studies),why=why,analysis=studies.get(w["id"]),extra=more(w["id"])))

    # Read a related piece of work as a design question, not a claim that a flow was implemented.
    route=options[0]["route"]
    if "sample" in route:
        include(by_id[route["sample"]],"Композиция «"+route["name"]+"». "+route["look"])

    # A transfer suggestion mentioning a checkout does not make a picture of a box a checkout.
    words_q=terms(q)-set("за кому какой какую когда уже это или если каждого для чего подойдёт подойдет каждой какой кто чтобы можно так также еще только между первой двух".split())
    samples={r["sample"] for r in primary["routes"]}
    subject=words_q-terms(primary["name"]+" "+primary["tags"])
    matches=[]
    for w in db["works"]:
        key=w["id"]
        if key not in studies or kit not in w["kits"] or key in blocked or key in selected:
            continue
        group=frames.get(key)
        screen=includes(group,"screen")
        if web and not screen and w["kind"] not in DIGITAL and key not in samples:
            continue
        seen=studies.get(key,{}).get("seen","")
        if group:
            seen+=" "+" ".join(p["seen"] for p in group["pictures"] if not web or p["role"] in UI_ROLES)
        words=terms(w["title"])
        close=overlap(subject,words)
        score=4*close+overlap(words_q,words)+overlap(subject,terms(seen))
        if not score and not (web and screen):
            continue
        score+=int(w["kits"][0]==kit)+6*(web and screen)
        matches.append((score,w,screen,close))
    if matches:
        matches.sort(key=lambda x:-x[0])
        best=matches[0][0]
        _,w,screen,close=rotate([x for x in matches if x[0]==best],args.variant-1)[0]
        common=sorted(subject & terms(w["title"]),key=lambda t:(-len(t),t))[:3]
        why=("В названии есть «"+"», «".join(common)+"». " if common else
             "Родственная тема в названии. " if close else "Ещё один пример из того же набора. ")
        why+=("Сверь расположение действия и содержания на дополнительном экране." if screen else
              "Сопоставь видимую деталь и границу её применения с задачей.")
        include(w,why)
    if web and not any(includes(r["extra"],"screen") for r in refs):
        screens=[w for _,w,screen,_ in matches if screen]
        if screens:
            include(rotate(screens[:4],args.variant-1)[0],"Пример интерфейса. Сравни иерархию первого экрана, отрасль может отличаться.")
    for s in options:
        opts=[v for v in load("anchors")[s["id"]] if v["id"] in studies and v["id"] not in blocked and v["id"] not in selected]
        if opts:
            chosen=min(rotate(opts,args.variant-1),key=lambda v:by_id[v["id"]]["source"] in [x["source"] for x in refs])
            include(by_id[chosen["id"]],"Приём для «"+s["route"]["name"]+"». "+chosen["why"])
    return dict(workflow=figma_plan(primary),actions="Кнопки и ссылки с текстом делай без декоративных стрелок. Запрещены самостоятельные действия в виде подчёркнутой гиперссылки и пары из кнопки и голой ссылки рядом. Встрой пример в композицию или навигацию. Сохрани адрес, роль и фокус. Внутри фразы оставь ссылку различимой.",reading=books(q,kit,brief=True),
                kit={k:v for k,v in primary.items() if k!="routes"},related=related,directions=options,references=refs,
                excluded=sorted(blocked),
                check="Сравни силуэты на одинаковых ширинах и продолжение за первым экраном. Разные картинки, шрифты и эффекты в одной сетке считай одной композицией. Для сравнения областей из Figma используй handoff.py compare. При повторе измени точку входа, доказательство и малый формат.")



# A small control needs its own composition. A film title is rarely useful here.
INTERACTION_STYLES = {
    "scroll":"newsprint atlas cinema diagrams", "hover":"swiss clinical devices native",
    "drag":"native devices swiss industrial", "menu":"swiss clinical newsprint native",
    "switch":"native ledger clinical devices", "dialog":"clinical swiss native paper",
    "page":"architecture gallery newsprint swiss", "gallery":"gallery newsprint cinema architecture",
    "layout":"swiss ledger native console", "reveal":"stilllife grotesk cinema construct",
    "type":"grotesk newsprint brutal construct", "vector":"monogram diagrams industrial deco",
    "loading":"native industrial clinical diagrams", "data":"ledger diagrams console swiss",
    "feedback":"clinical native devices swiss", "form":"clinical swiss native ledger",
    "physics":"devices diagrams exploded playful", "scene":"stilllife exploded cinema industrial",
    "media":"cinema console newsprint devices", "ambient":"architecture paper generative glass",
}


def interaction_layouts(result, move, args):
    """Adapt three alternatives to a single named interaction, respecting explicit style choices."""
    omit = set(result["excluded"])
    preferred = {"route":"atlas diagrams swiss native", "quotes":"newsprint swiss gallery paper",
                 "swatch":"stilllife gallery industrial clinical", "logo":"monogram grotesk construct deco",
                 "copy":"native console swiss clinical", "scrub":"devices console native swiss"}
    keys = preferred.get(move.get("action"),INTERACTION_STYLES[move["topic"]])
    pool = [k for k in keys.split() if k not in omit]
    styles = {s["id"]:s for s in load("styles")}
    for key in styles:
        if len(pool)>=3:break
        if key not in omit and key not in pool:pool.append(key)
    choices = rotate(pool, args.variant-1)
    if getattr(args,"director",None) and args.director.rules and not args.style:
        original = choices[0]
        choices.sort(key=lambda k:-args.director.score(k))
        if choices[0]!=original:
            args.director.changes.append(dict(before=original,after=choices[0],reason="профиль"))
    if args.style:
        choices = [args.style]+[k for k in choices if k!=args.style]
    layouts = move.pop("layouts")
    if len(layouts)<3:
        raise ValueError("Оставь минимум три компоновки выбранного взаимодействия.")
    refs, studies = [], load("studies")
    works = {w["id"]:w for w in load("collection")["works"]}
    if "still" in move:
        s=move["still"]
        rid=s["id"]
        refs.append(dict(card(works[rid],studies), why="Кадр "+str(s["frame"])+". "+s["look"],
                         analysis=studies[rid],extra=more(rid)))
        omit.add(rid)
    for option, key, layout in zip(result["directions"], choices, layouts):
        route = dict(layout, adapted=True, styles=[key])
        option.update(styles[key], route=route, composition=layout["scene"], mobile=layout["narrow"])
        option["fits"] = sorted(set(option["fits"]) | {"motion"})
        # Poster metrics and subject-specific instructions do not transfer to a small control.
        if move["topic"] in {"form","dialog","drag","hover","feedback","switch","menu","loading","data","media","layout"} or move.get("action") in {"icon","scroll-progress","cursor"}:
            option.update(option["control"])
        if key=="kinetic" and move["mode"]=="static":
            option.update(name="Выразительный набор", material="Возьми одну неподвижную фазу с отчётливым рисунком слова.")
        for ref in rotate(load("anchors")[key], args.variant-1):
            rid = ref["id"]
            if rid not in omit and len(refs)<3:
                omit.add(rid)
                refs.append(dict(card(works[rid],studies), why="Для стиля «"+option["name"]+"». "+ref["why"],
                                 analysis=studies[rid], extra=more(rid)))
                break
    result["references"] = refs


def apply_motion(result, args, motion):
    """Keep the proposed layout, action and reduced version in the same brief."""
    kit = result["kit"]
    options = result["directions"]
    first = options[0]["route"]
    move = motion.plan(args.query, kit["id"], args.view or first["id"], stack=args.stack,
                       variant=args.variant, reduced=args.reduced, pinned=bool(args.route),
                       exclude=result["excluded"],action=getattr(args,"action",None))
    if getattr(args,"action",None) and (not move or args.action!=move.get("action")):
        raise ValueError("Явное действие несовместимо с носителем или финансовым сценарием.")
    if move and getattr(args,"intake",{}).get("motion",{}).get("anchor"):
        move["anchor"]=args.intake["motion"]["anchor"]
    if move and first.get("adapted") and not (move.get("action") or motion.payment(norm(args.query))):
        move.update(title=first["name"],anchor=first["when"],question=first["verify"],test=first["verify"],
                    reduced=first["narrow"])
        if move["mode"]!="static":
            move.update(sequence=first["scene"],alternative=first["narrow"])
    result["motion"] = move
    if not move:
        for option in options:
            option["motion"] = "Статичная композиция."
        return
    still = move["mode"] == "static"
    focused = kit["id"] == "motion" and not args.route and bool(move.get("layouts"))
    # A generic feedback topic adds studies to an already matched composition.
    # Replace that composition only for a specific control or a requested view.
    if focused and not args.view and not move.get("action") and motion.data()["routes"].get(
            first["id"],{}).get("topic")==move["topic"]:
        focused=False
    if focused or (still and kit["id"] == "motion"):
        # The motion section below already includes the question, test and constraint.
        result["kit"] = dict(id=kit["id"], name=move["name"], structure=move["anchor"],
                             components="Исходное состояние, управление, результат и объяснение изменения.")
    if focused:
        interaction_layouts(result, move, args)
    for option in options:
        if still and not focused and kit["id"]!="landing":
            route = option["route"]
            scene = motion.data()["routes"][route["id"]]
            route.update(scene=scene["reduced"], verify="Проверь действие и результат без анимации.")
            for name in ("sample","look"):
                route.pop(name, None)
        if still or focused or motion.payment(norm(args.query)):
            option["motion"] = move.get("sequence", move["reduced"])


LABELS = dict(name="Название",goal="Цель",structure="Структура",components="Состав",states="Состояния",
 signature="Деталь",small="Малый формат",check="Проверка",behavior="Гипотеза",composition="Композиция",
 type="Типографика",color="Цвет",material="Материал",motion="Движение",mobile="Адаптация",avoid="Граница",
 perception="Гипотеза",palette="Палитра",seen="Видно",mind="Гипотеза",test="Проверка",limit="Граница",
 transfer="Перенос",risk="Риск",status="Основание",reading="Плотность",layout="Расположение",medium="Материал")

def print_route(r):
    print("\n["+r["id"]+"]",r["name"])
    for k,title in [("when","Подходит, когда"),("scene","Композиция"),("narrow","Малый формат"),("verify","Проба")]:
        if k in r:print(title,"—",r[k])
    if "sample" in r:
        print("Пример ["+r["sample"]+"]",r["look"])

def describe(x):
    for k,v in x.items():
        if k in LABELS and v:
            print(LABELS[k],"—",", ".join(v) if isinstance(v,list) else v)

def print_extra(r):
    if r.get("extra"):
        for i,pic in enumerate(r["extra"]["pictures"],1):
            moment = (" / около " + str(pic["at"]) + " с") if "at" in pic else ""
            print("Кадр",str(i)+moment,"—",pic["role"])
            print(pic["seen"])
            print(pic["frame"] or pic["url"])
            if pic["source"] != r["url"]:
                print(pic["source"])
        describe(r["extra"])
    if r.get("catalog_note"):
        n=r["catalog_note"]
        print("По источнику —",n["basis"])
        print("Ограничение —",n["boundary"])
        print(n["source"])
        describe(n)

def print_card(r):
    print("\n["+r["id"]+"]",r["title"],"—",r["source"],"/",r["kind"])
    if r.get("credit"): print(r["credit"])
    if r.get("why"): print(r["why"])
    if r["frame"]: print(r["frame"])
    print(r["url"])
    if r.get("analysis"):describe(r["analysis"])
    if "status" not in r:print_extra(r)

def main():
    p=argparse.ArgumentParser(description="Локальная коллекция, разбор по деталям и направления дизайна")
    kits,styles=load("kits"),load("styles")
    sys.dont_write_bytecode=True
    import motion
    sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("kits","styles","stats","plan","find","show","books"):
        c=sub.add_parser(name)
        c.add_argument("--json",action="store_true")
        if name in ("kits","styles"): c.add_argument("id",nargs="?")
        if name in ("plan","find","books"):
            c.add_argument("query",nargs="?",default="")
            c.add_argument("--kit",choices=[k["id"] for k in kits])
        if name=="books":
            c.add_argument("--group",choices=["studio","books","kovodstvo"])
            c.add_argument("--limit",type=int,default=4)
        if name=="plan":
            c.set_defaults(art=True)
            c.add_argument("--engine",choices=["6.5","7.0"],default="7.0",help="Сравнение с прежним планировщиком")
            c.add_argument("--quick",action="store_true",help="Короткая правка без нового поиска")
            c.add_argument("--no-diverge",action="store_true",help="Оставить генерацию 6.5")
            c.add_argument("--no-rerank",action="store_true",help="Оставить исходный подбор")
            c.add_argument("--taste",type=Path,help="Локальные сравнения одного проекта")
            c.add_argument("--sketch",type=Path,help="Записать лист композиций в новый HTML")
        if name in ("plan","find"):
            c.add_argument("--pool",choices=["archive","pilot","all"],default="all")
        if name=="plan":
            c.add_argument("--brief",type=Path,help="Локальный структурированный бриф JSON")
            c.add_argument("--page-only",action="store_true",help="Только содержание и карта блоков")
            c.add_argument("--material",type=Path,action="append",default=[],help="Локальный текст или HTML для поиска оснований")
            c.add_argument("--explain",action="store_true",help="Объяснить выбор и показать ограничения")
            c.add_argument("--compact",action="store_true",help="Задача, три идеи, опоры и риск")
            c.add_argument("--focus",help="Приоритет содержания первого экрана")
            c.add_argument("--actor",help="Кто принимает решение")
            c.add_argument("--doubt",help="Главное сомнение посетителя")
            c.add_argument("--fact", help="Проверенное свойство материала")
            c.add_argument("--detail", help="Видимая деталь, определяющая композицию")
            c.add_argument("--goal", help="Главное действие или впечатление")
            c.add_argument("--profile", type=Path, help="Явно переданный профиль вкуса")
            c.add_argument("--history", type=Path, help="Журнал принятых решений, только чтение")
            c.add_argument("--series", action="store_true", help="Сохранить сходство экранов одной серии")
            c.add_argument("--layouts", type=Path, help="Сравнить геометрию фреймов из layouts.json")
            c.add_argument("--idea",type=Path,help="Дополнительная авторская композиция JSON")
            c.add_argument("--brand",type=Path,help="Профиль визуальной системы бренда")
            c.add_argument("--channel",choices="site app avatar banner social email print".split())
            c.add_argument("--owner-id",help="Чей явно переданный профиль учитывать")
            c.add_argument("--project-id",help="Область проекта")
            c.add_argument("--brand-id",help="Область бренда")
            c.add_argument("--memory",type=Path,help="Разрешённый журнал решений, только чтение")
            c.add_argument("--vision",type=Path,help="Выдача vision.py search для просмотра локальных кадров")
            c.add_argument("--board", type=Path, help="Подборка кадров из gallery.py")
            c.add_argument("--art-only", action="store_true", help="Только арт-дирекция без полных карточек")
            c.add_argument("--stack",choices=motion.STACKS,help="Стек для примеров анимации")
            c.add_argument("--reduced",action="store_true",help="Режим без пространственного движения")
            c.add_argument("--style",choices=[s["id"]for s in styles])
            c.add_argument("--avoid",action="append",default=[],metavar="ID",help="Исключить стиль, композицию или работу по ID. Флаг можно повторить.")
            c.add_argument("--route",help="Первой показать конкретную композицию выбранного кита")
            c.add_argument("--variant",type=int,choices=range(1,10),default=1)
        if name=="find":
            c.add_argument("--decision",action="store_true",help="Подбор по признакам действия в одном кадре")
            c.add_argument("--evidence",action="store_true",help="Кадры, документация, аналогии и пробелы")
            c.add_argument("--source",default="")
            c.add_argument("--limit",type=int,default=5)
            c.add_argument("--visual",action="store_true")
            c.add_argument("--studied",action="store_true")
            c.add_argument("--detail")
            c.add_argument("--extra",action="store_true",help="Есть дополнительный разбор")
            c.add_argument("--pair",action="store_true",help="Есть два дополнительных кадра")
            ft=c.add_mutually_exclusive_group()
            ft.add_argument("--frame-type",choices=FRAME_TYPES)
            ft.add_argument("--screen",dest="frame_type",action="store_const",const="screen",help="В дополнительных кадрах есть макет интерфейса")
        if name=="show":c.add_argument("id",nargs="+")
    a=p.parse_args()
    if a.cmd=="find" and a.decision:
        if not a.query.strip() or not 1<=a.limit<=100:p.error("Нужны вопрос и предел от 1 до 100.")
        if a.evidence or a.frame_type or a.source or a.visual or a.studied or a.detail or a.extra or a.pair or a.kit:
            p.error("К --decision добавляй только --pool, --limit или --json.")
        import fieldwork
        response=fieldwork.search(a.query,a.pool,a.limit)
        if a.json:print(json.dumps(response,ensure_ascii=False,indent=2))
        else:
            if response["gap"]:print(response["gap"])
            for x in response["results"]:
                print(x["id"],x["number"],"кандидат" if x["candidate"] else "аналогия",x["seen"],x["source"])
        return
    if a.cmd=="show" and any(key.lower().startswith("wf") for key in a.id):
        import fieldwork
        if not all(k.lower() in fieldwork.cards() for k in a.id):p.error("Укажи ID из рабочего набора wf.")
        rows=[fieldwork.cards()[k.lower()] for k in a.id]
        if a.json:print(json.dumps(rows,ensure_ascii=False,indent=2))
        else:
            for r in rows:print(r["name"],r["url"],r["observation"] or r["entry"]["text"]+"\n"+r["editorialTest"],r["transfer"],r["limit"],sep="\n")
        return
    if a.cmd in ("kits","styles"):
        options=kits if a.cmd=="kits" else styles
        if a.id:
            result=next((v for v in options if v["id"]==a.id),None)
            if result is None:p.error("Неизвестный ID — "+a.id)
        else:result={x["id"]:x["name"] for x in options}
    elif a.cmd=="books":
        if not 1<=a.limit<=250:p.error("Выбери от 1 до 250 правил.")
        result=books(a.query,a.kit,a.group)[:a.limit]
    else:
        page_only=bool(a.cmd=="plan" and a.page_only)
        if not page_only:
            db=load("collection")
            studies=load("studies")
        if a.cmd=="stats":result=counters(db,studies)
        elif a.cmd=="show":
            index={w["id"]:w for w in db["works"]}
            missing=[k for k in a.id if k.upper() not in index]
            if missing:p.error("Неизвестный ID — "+", ".join(missing))
            result=[inspect(index[k.upper()],db,studies) for k in a.id]
        elif a.cmd=="find":
            if not 1<=a.limit<=100:p.error("Выбери от 1 до 100 работ.")
            if a.detail and a.detail not in db["facets"]:p.error("Допустимые детали — "+", ".join(db["facets"]))
            by_frame={}
            nearby=[]
            if a.evidence:
                if not a.query.strip():p.error("Для --evidence укажи задачу.")
                a.frame_type=a.frame_type or "screen"
            frame_search=a.frame_type and a.query.strip()
            hits=rank(db,studies,"" if frame_search else a.query,a.source,a.kit,a.visual,a.studied,a.detail,
                      a.extra,a.frame_type,a.pair)
            if frame_search:
                import frames
                items=frames.match(hits,load("screens"),a.query,FRAME_TYPES[a.frame_type],norm,terms,nearby)
                by_frame={w["id"]:f for w,f in items}
                hits=[w for w,f in items]
            expanded=a.studied or a.extra or a.frame_type or a.pair
            result=[dict(card(x,studies),analysis=studies.get(x["id"]),extra=more(x["id"]))
                    if expanded else card(x,studies) for x in hits[:a.limit]]
            for x in result:
                if x["id"] in by_frame:x["match"]=by_frame[x["id"]]
            if a.evidence:
                result=frames.evidence(a.query,load("atlas"),[dict(id=x["id"],**x["match"]) for x in result],a.limit,norm,nearby)
                if not a.json:
                    for k,n in (("visible","Видно в кадре"),("related","Близкий предмет без подтверждения операции"),("documentation","Документация"),("analogies","Аналогии")):
                        print(n)
                        for x in result[k]:print(x["id"],x.get("number",""),x.get("seen") or x["observation"])
                    print(result["gap"] or result["note"])
                    return
        else:
            try:
                a.views=motion.layouts() if a.route or not page_only else {}
                a.motion_ids=motion.catalog().keys() if not page_only else ()
                a.view=a.route if a.route in a.views else None
                if a.view:
                    if a.kit and a.kit!="motion":p.error("Компоновка взаимодействия относится к набору motion.")
                    a.kit,a.route="motion",None
                import brief
                if sum((a.compact,a.art_only,a.page_only))>1:p.error("Выбери один формат вывода.")
                if a.page_only and a.explain:p.error("Для --page-only смотри reason в JSON. --explain относится к композиции.")
                if a.art_only and (a.material or a.explain):p.error("Для источников и разбора убери --art-only.")
                if a.page_only and (a.sketch or a.taste):p.error("Для эскизов или разбора вкуса убери --page-only.")
                if a.engine=="6.5" and (a.taste or a.sketch):p.error("Для новых инструментов включи --engine 7.0.")
                data=brief.prepare(a,kits,motion)
                import editorial
                page=None
                predicted=a.kit or next((k["id"] for k in kits if any(r["id"]==a.route for r in k["routes"])),None)
                if not predicted:
                    ranked=shortlist(norm(a.query),kits,True)
                    if ranked:predicted=ranked[0][1]["id"]
                if "editorial" in data and not isinstance(data["editorial"],dict):p.error("Проверь объект editorial.")
                if a.page_only or a.material or "editorial" in data or predicted in ("landing","corporate","commerce","portfolio","media","service","education","health","culture"):
                    page=editorial.render(a.intake,data.get("editorial",{}),a.fact)
                    if a.engine=="7.0":
                        editorial.evidence_log(page,a.intake,data.get("editorial",{}))
                    if a.material:
                        import research
                        if len(a.material)>12:p.error("Передай не больше 12 файлов за раз.")
                        page["research"]=[research.scan(path,page["reason"]["phrase"]) for path in a.material]
                    if a.page_only:
                        if a.json:print(json.dumps(page,ensure_ascii=False,indent=2))
                        else:editorial.show(page)
                        return
                    if predicted=="landing" and (page["reason"]["field"]!="inferred" or "editorial" in data):
                        a.editorial_route=editorial.ROUTES.get(page["focus"]) if page["blocks"][0]["claims"] else None
                    if page["blocks"][0]["body"] and not a.fact:
                        a.fact=page["blocks"][0]["body"][0]
                    if not a.goal and page["reason"]["field"]=="focus":a.goal=page["reason"]["phrase"]
                result=directions(a,kits,styles,db,studies)
                apply_motion(result,a,motion)
                a.director.finish(result)
                if page:
                    result["page"]=page
                    editorial.bind(page,result)
                    for idea in result["art"]["ideas"]:
                        idea["content"]=dict(first=page["blocks"][0]["title"],basis=page["blocks"][0]["claims"],
                            next=page["blocks"][0]["transition"],question=page["reason"]["question"])
                    if page["blocks"][0]["body"] and page["reason"]["field"]!="inferred":
                        result["art"]["rationale"]=page["reason"]["phrase"]+" · "+page["reason"]["question"]
                result["brief"]=dict(a.intake,surface=result["kit"]["id"])
                import curation
                topic=curation.assign(result,a,db,studies,load("screens"),card,norm)
                curation.related_material(result,a,topic)
                import craft
                craft.attach(result,a,topic)
                if a.engine=="7.0":
                    import decide,fieldwork
                    art=result["art"]
                    art.update(release="7.0",version="7.0")
                    d,trace=decide.identify(result["brief"],a.detail)
                    if a.quick or a.no_diverge:
                        art["decision"]=dict(intent=d and d["id"],trace=trace,locked=True,trials=[],
                            choice="Точечная правка." if a.quick else "Отключена смена композиции.")
                    else:decide.compose(result,a,d,trace)
                    if not a.quick and not a.no_rerank:
                        fieldwork.attach(result,a,d,db,studies,card)
                    if a.taste:
                        import taste
                        taste.apply(art,a)
                if a.brand:
                    import brand
                    brand.attach(result,a)
                elif a.channel:p.error("Укажи --brand для выбора --channel.")
                if a.memory:
                    import memory
                    memory.attach(result,a)
                if a.sketch:
                    import sketch
                    sketch.write(result,a.sketch)
                if a.explain:
                    result["explain"]=brief.explain(a,result,kits,shortlist(norm(a.query),kits,True))
                if a.compact:
                    compact=brief.summary(result)
                    art=result["art"]
                    compact.update(version=art["version"],anchors=art["anchors"],fit=art["fit"],
                        research=art["research"],series=[r["name"] for r in art["seriesPlan"]["shots"]])
                    if "decision" in art:
                        compact["decision"]={k:v for k,v in art["decision"].items() if k!="trials"}
                        compact["gap"]=art.get("retrieval",{}).get("reason")
                    for key in ("brand","memory","independent","taste"):
                        if key in art:compact[key]=art[key]
                    if a.json:print(json.dumps(compact,ensure_ascii=False,indent=2))
                    else:
                        print(compact["kit"],"·",compact["goal"])
                        if "content" in compact:print("Первый экран —",compact["content"]["first"])
                        print("Проверить —",compact["doubt"])
                        for row in compact["directions"]:print(row["id"],"·",row["title"])
                        print("Основание —",compact["why"])
                        print("Опоры —",*compact["references"])
                        print("Риск —",compact["risk"])
                        craft.extras(art)
                        if a.explain:print(json.dumps(result["explain"],ensure_ascii=False,indent=2))
                    return
                if a.art_only:
                    if a.json:
                        print(json.dumps(result["art"],ensure_ascii=False,indent=2))
                    else:
                        from direction import show
                        show(result["art"])
                        craft.show(result["art"])
                    return
            except (ValueError, OSError, RecursionError) as error:p.error(str(error))
    if a.json or a.cmd=="stats":print(json.dumps(result,ensure_ascii=False,indent=2))
    elif a.cmd in ("kits","styles"):
        if a.id:
            describe(result)
            if result.get("control"):
                print("\nВ компактном элементе")
                describe(result["control"])
            for route in result.get("routes",[]):
                print_route(route)
        else:
            for k,v in result.items():print(k,"—",v)
    elif a.cmd=="books":
        if not result:print("Совпадений нет.")
        for b in result:print_book(b)
    elif a.cmd=="plan":
        from direction import show
        if "page" in result:editorial.show(result["page"])
        show(result["art"])
        craft.show(result["art"])
        if a.explain:print(json.dumps(result["explain"],ensure_ascii=False,indent=2))
        print(result["workflow"],"\n")
        print(result["actions"],"\n")
        describe(result["kit"])
        if result["related"]:print("Смежные наборы —",", ".join(result["related"]))
        for s in result["directions"]:
            print_route(s["route"])
            print("Визуальный язык —",s["name"],"["+s["id"]+"]")
            print("Набор —",s["type"])
            print("Материал —",s["material"])
            print("Ограничение —",s["avoid"])
        motion.print_plan(result["motion"])
        paired=(result["motion"] or {}).get("still",{}).get("id")
        for r in result["references"]:
            if r["id"]!=paired:print_card(r)
        for b in result["reading"]:print_book(b,True)
        print("\n"+result["check"])
    else:
        if not result:print("Совпадений нет.")
        for x in result:
            print_card(x)
            if x.get("match"):print("Кадр",x["match"]["number"],"·",x["match"]["seen"])
            if a.cmd=="show":
                describe(x)
                if x["study"]:describe(x["study"])
                print_extra(x)
                for d in x["elements"]:
                    print()
                    describe(d)

if __name__=="__main__":
    try:main()
    except BrokenPipeError:pass
    except (ValueError,KeyError,TypeError,OSError) as error:sys.exit("Ошибка чтения или выбора — "+str(error))
