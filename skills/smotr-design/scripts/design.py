#!/usr/bin/env python3
"""Read the private collection and compose a design brief locally. No network or packages."""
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
STOP = set("сделай нужно нужен проект сайт дизайн красивый интерфейс экран продукт для как про или при это the for and with design web website app ui ux".split())
SOURCE = {"лебедев":"LE", "студия":"LE", "artlebedev":"LE", "lebedev":"LE", "далее":"DA",
          "dalee":"DA", "awwards":"AW", "cpeople":"CP", "robot":"RR", "редмэдробот":"RR"}
# Phrases distinguish the task from the client's industry.
INTENT = {
    "brand": r"логотип|айдентик|фирменн\w* стил|\blogo\b|брендинг|wordmark",
    "map": r"карт[ауы] (?:города|местности|мира|пунктов)|маршрут|географ|\bmap\b",
    "finance": r"финтех|перевод\w* (?:средств|денег)|кошел|\bfintech\b|банковск\w+ карт",
    "checkout": r"\bcheckout|оплат|оформлени\w+ заказ|платежн\w+ форм|корзин",
    "commerce": r"каталог|маркетплейс|карточк\w+ товар|интернет магазин|e ?commerce|\bpdp\b",
    "admin": r"админ|очеред\w* (?:заяв|заказ|обращ|тикет)|\bcrm\b|back ?office",
    "data": r"дашборд|инфографик|визуализаци\w+ данн|dashboard|аналитическ\w+ панел",
    "mobile": r"\btma\b|mini ?app|мобильн\w+ прилож|telegram|телеграм",
    "signage": r"навигаци\w+ (?:в|по|для|аэропорт|музе)|вывеск|wayfinding|указател",
    "packaging": r"упаковк|этикетк|packag|label design",
    "print": r"полиграф|плакат|обложк\w+ книг|печатн|постер|poster",
    "system": r"дизайн систем|design system|ui ?kit|библиотек\w+ компонент",
    "service": r"личн\w+ кабинет|бронирован|самообслуживан",
    "landing": r"лендинг|посадочн\w+ страниц|\blanding\b|промосайт",
    "slides": r"презентац|питчдек|pitch deck|slides",
    "corporate": r"корпоративн\w+ сайт|corporate (?:website|site)",
    "email": r"рассылк|письм[аоу]|newsletter|\bemail\b",
    "icons": r"иконк|пиктограмм|icon set",
    "ai": r"чат бот|ии ассистент|\bllm\b|copilot",
    "immersive": r"\bwebgl\b|\b3d\b|иммерсив|\bvr\b",
    "motion": r"моуш|анимац|motion",
    "education": r"обучен|тренажер|онбординг|\blms\b",
    "game": r"игрово|\bhud\b|аркад|геймдизайн",
    "editor": r"редактор|конструктор|артборд",
    "portfolio": r"портфолио|portfolio",
    "health": r"клиник|прием к врачу|медицин|пациент",
    "culture": r"афиш|музе|фестивал|событи",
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
    for x in options:
        score = overlap(words,terms(x["tags"]+" "+x["name"]+" "+x["id"]))
        if intent and re.search(INTENT[x["id"]],q):
            score += 9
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
    w = db["works"]
    extras = load("screens")
    types = Counter(pic["role"] for entry in extras.values() for pic in entry["pictures"])
    return {"extra_projects":len(extras),"extra_frames":sum(types.values()),"extra_types":dict(types),
            "catalog_notes":len(load("catalog-notes")),"works":len(w),"frames":sum(bool(x["image"]) for x in w),"studies":len(studies),
            "sources":dict(Counter(x["source"] for x in w)), "kits":len(load("kits")),
            "styles":len(load("styles")), "elements":len(db["facets"]), "reading_rules":len(load("books"))}

def path_to_frame(row):
    path = ALBUM / "frames" / (row["id"]+".jpg")
    return str(path) if row["image"] and path.is_file() else ""

def card(row, studies):
    item = {k:row[k] for k in ("id","title","source","kind","url","year","medium","layout")}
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

def directions(args,kits,styles,db,studies):
    q = norm(args.query)
    tasks = shortlist(q,kits,True)
    if not tasks and not args.kit:
        raise ValueError("Тип задачи не определён. Выбери --kit из списка kits.")
    kit = args.kit or tasks[0][1]["id"]
    primary = next(x for x in kits if x["id"]==kit)
    related = [v["id"] for score,v in tasks if v["id"]!=kit and score>=8][:2]
    compatible = [s for s in styles if kit in s["fits"]]
    # Vary comparable candidates by the concrete brief, not by the current date.
    def tie(s):
        return blake2s((q+"/"+s["id"]).encode(),digest_size=8).digest()
    compatible.sort(key=tie)
    ranking = dict((s["id"],value) for value,s in shortlist(q,compatible))
    pool = sorted(compatible,key=lambda s:-ranking.get(s["id"],0))
    offset = (args.variant-1) % len(pool)
    pool = pool[offset:]+pool[:offset]
    first = next(s for s in styles if s["id"]==args.style) if args.style else pool[0]
    family = next((g.split() for g in FAMILIES if first["id"] in g.split()),[first["id"]])
    second = next((s for s in pool if s["id"] not in family),next(s for s in pool if s["id"]!=first["id"]))
    anchors = load("anchors")
    by_id = {w["id"]:w for w in db["works"]}
    candidates = rank(db,studies,q,kit=kit,visual=True,prefer_screens=kit in WEB_KITS)
    if not candidates:
        candidates=rank(db,studies,"",kit=kit,visual=True,prefer_screens=kit in WEB_KITS)
    refs=[]
    if candidates:
        if args.variant > 1:
            ix = (args.variant-1) % min(8,len(candidates))
            candidates = candidates[ix:]+candidates[:ix]
        refs.append(dict(card(candidates[0],studies),why="Проверь сходство задачи и обязательных данных."))
    for s in (first,second):
        opts=[v for v in anchors[s["id"]] if v["id"] not in [x["id"] for x in refs]]
        if opts:
            chosen=next((v for v in opts if by_id[v["id"]]["source"] not in [x["source"] for x in refs]),opts[0])
            refs.append(dict(card(by_id[chosen["id"]],studies),why=chosen["why"]))
    for v in refs:
        v["analysis"]=studies.get(v["id"])
        v["extra"]=more(v["id"])
    return dict(workflow=figma_plan(primary),reading=books(q,kit,brief=True),kit=primary,related=related,directions=[first,second],references=refs,
                check="Сравни два разных способа показать доказательство и выполнить задачу. Меняй структуру, масштаб, материал и поведение, сохраняя данные. Проверь срыв сценария и малый формат.")

LABELS = dict(name="Название",goal="Цель",structure="Структура",components="Состав",states="Состояния",
 signature="Деталь",small="Малый формат",check="Проверка",behavior="Гипотеза",composition="Композиция",
 type="Типографика",color="Цвет",material="Материал",motion="Движение",mobile="Адаптация",avoid="Граница",
 perception="Гипотеза",palette="Палитра",seen="Видно",mind="Гипотеза",test="Проверка",limit="Граница",
 transfer="Перенос",risk="Риск",status="Основание",reading="Плотность",layout="Расположение",medium="Материал")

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
    if r.get("why"): print(r["why"])
    if r["frame"]: print(r["frame"])
    print(r["url"])
    if r.get("analysis"):describe(r["analysis"])
    if "status" not in r:print_extra(r)

def main():
    p=argparse.ArgumentParser(description="Локальная коллекция, разбор по деталям и направления дизайна")
    kits,styles=load("kits"),load("styles")
    sub=p.add_subparsers(dest="cmd",required=True)
    for name in ("kits","styles","stats","plan","find","show","books"):
        c=sub.add_parser(name)
        c.add_argument("--json",action="store_true")
        if name in ("kits","styles"): c.add_argument("id",nargs="?")
        if name in ("plan","find","books"):
            c.add_argument("query",nargs="?" if name!="plan" else None,default="")
            c.add_argument("--kit",choices=[k["id"] for k in kits])
        if name=="books":
            c.add_argument("--group",choices=["studio","books","kovodstvo"])
            c.add_argument("--limit",type=int,default=4)
        if name=="plan":
            c.add_argument("--style",choices=[s["id"]for s in styles])
            c.add_argument("--variant",type=int,choices=range(1,10),default=1)
        if name=="find":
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
            hits=rank(db,studies,a.query,a.source,a.kit,a.visual,a.studied,a.detail,
                      a.extra,a.frame_type,a.pair)
            expanded=a.studied or a.extra or a.frame_type or a.pair
            result=[dict(card(x,studies),analysis=studies.get(x["id"]),extra=more(x["id"]))
                    if expanded else card(x,studies) for x in hits[:a.limit]]
        else:
            try:result=directions(a,kits,styles,db,studies)
            except ValueError as error:p.error(str(error))
    if a.json or a.cmd=="stats":print(json.dumps(result,ensure_ascii=False,indent=2))
    elif a.cmd in ("kits","styles"):
        if a.id:describe(result)
        else:
            for k,v in result.items():print(k,"—",v)
    elif a.cmd=="books":
        if not result:print("Совпадений нет.")
        for b in result:print_book(b)
    elif a.cmd=="plan":
        print(result["workflow"],"\n")
        describe(result["kit"])
        if result["related"]:print("Смежные наборы —",", ".join(result["related"]))
        for s in result["directions"]:
            print("\n["+s["id"]+"]")
            describe(s)
        for r in result["references"]:print_card(r)
        for b in result["reading"]:print_book(b,True)
        print("\n"+result["check"])
    else:
        if not result:print("Совпадений нет.")
        for x in result:
            print_card(x)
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
