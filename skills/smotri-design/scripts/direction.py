"""Offline art direction. Compare editorial descriptions, never infer approval."""
import csv
from functools import lru_cache
from itertools import combinations
import json
from pathlib import Path
import re

import studio

ROOT = Path(__file__).resolve().parents[1] / "references"
VERSION = "7.0"
AXES = studio.AXES
ALIASES = {
    "табличная сетка": "таблица", "табличный вид": "таблица", "реестр": "таблица",
    "товарная полка": "полка", "витрина": "полка", "ряды": "полка",
    "макро": "крупный план", "макроснимок": "крупный план", "макроплан": "крупный план",
    "ценник": "цена", "стоимость": "цена", "габариты": "размер", "габарит": "размер",
    "очередь заявок": "очередь", "карточка товара": "товар", "изделие": "товар",
    "сопоставить": "сравнить", "сравнение": "сравнить", "выбор": "выбрать",
    "строки": "список", "список с инспектором": "список и инспектор",
    "список затем деталь": "деталь", "чек": "итог", "две колонки": "пара",
}


@lru_cache(None)
def data(key):
    return json.loads((ROOT / (key + ".json")).read_text(encoding="utf-8"))


@lru_cache(None)
def descriptors():
    with (ROOT / "compositions.tsv").open(encoding="utf-8") as f:
        return {r.pop("route"): r for r in csv.DictReader(f, delimiter="\t")}


def key(text):
    word = studio.norm(text)
    return ALIASES.get(word, word)


def same(a, b):
    return [k for k in AXES if key(a[k]) == key(b[k])]


def nearest(axes, records):
    if not records:
        return None
    hits = max(((same(axes, r), r["project"]) for r in records), key=lambda v: len(v[0]))
    return dict(project=hits[1], same=hits[0], inspect=len(hits[0]) >= 4)


def read(path, schema, field, limit):
    if path.is_symlink():
        raise ValueError("Личные материалы должны быть обычным файлом.")
    obj = json.loads(studio.text(path))
    if not isinstance(obj, dict) or obj.get("format") != schema:
        raise ValueError("Ожидается формат " + schema)
    rows = obj.get(field)
    if not isinstance(rows, list) or not 1 <= len(rows) <= limit or not all(isinstance(r, dict) for r in rows):
        raise ValueError(f"Нужно от одной до {limit} записей в {field}.")
    return rows


def board(path, db, frames, blocked):
    if not path:
        return []
    rows = read(path, "smotri-board-2.5", "items", 3)
    works = {w["id"]: w for w in db["works"]}
    chosen = {}
    for row in rows:
        rid = studio.clean(row.get("id"))
        n = row.get("frame")
        work = works.get(rid)
        pics = frames.get(rid, {}).get("pictures", [])
        if not work or not work["image"] or type(n) is not int or not 0 <= n <= len(pics):
            raise ValueError("Проверь ID и номер кадра подборки.")
        source = pics[n-1]["source"] if n else work["url"]
        if source != row.get("source") or rid in blocked or (rid, n) in chosen:
            raise ValueError("Источник изменился, повторяется или исключён.")
        if row.get("role") not in ("приём", "действие", "граница"):
            raise ValueError("Неизвестная роль опоры.")
        chosen[rid, n] = dict(id=rid, frame=n, source=source, role=row["role"],
                              region=studio.clean(row.get("region")), note=studio.clean(row.get("note"), 320),
                              seen=pics[n-1]["seen"] if n else data("studies")[rid]["seen"])
    return list(chosen.values())


def rules_for(path, kit, query, styles, blocked, forced):
    if not path:
        return []
    sources = {r["id"] for section in ("pairs", "questions", "dimensions", "references", "tests")
               for r in data("atlas")[section]}
    catalog = {s["id"]: s["fits"] for s in styles}
    results = []
    for rule in read(path, "smotri-profile-1", "rules", 40):
        scope, style = studio.clean(rule.get("kit")), studio.clean(rule.get("style"))
        status, refs = rule.get("status"), rule.get("sources")
        if scope not in catalog.get(style, []) or status not in ("draft", "confirmed"):
            raise ValueError("Проверь набор, стиль и статус правила.")
        if not isinstance(refs, list) or not refs or not all(isinstance(x,str) and x in sources for x in refs):
            raise ValueError("Для правила укажи коды ответов атласа.")
        route = rule.get("route")
        if route is not None and (not isinstance(route,str) or route not in {r["id"] for k in data("kits") if k["id"]==scope for r in k["routes"]}):
            raise ValueError("Композиция профиля не входит в его набор.")
        reason = studio.clean(rule.get("reason"), 400)
        if rule.get("effect") not in ("prefer", "avoid"):
            raise ValueError("В правиле укажи prefer или avoid.")
        phrases = {}
        for name in ("when", "except"):
            if not isinstance(rule.get(name), list):
                raise ValueError("Нужны списки when и except.")
            phrases[name] = [studio.clean(s) for s in rule[name]]
        if scope != kit or status != "confirmed":
            continue
        def matches(phrase):
            return " " + studio.norm(phrase) + " " in " " + studio.norm(query) + " "
        if phrases["when"] and not any(map(matches, phrases["when"])):
            continue
        if any(map(matches, phrases["except"])):
            continue
        results.append(dict(style=style, route=route, reason=reason, effect=rule["effect"], sources=refs,
                            active=not forced and style not in blocked))
    return results


def axes_for(route):
    if route["id"].startswith("view-"):
        # Interaction layouts share the operation. Do not manufacture six differences.
        return dict(entry=route["name"], object="управление", structure=route["scene"][:119],
                    action="взаимодействие", evidence="результат", mobile=route["narrow"][:119])
    return dict(descriptors()[route["id"]])


def find_case(kit, q):
    text = studio.norm(q)
    if kit == "admin" and not re.search(r"назнач|возврат|переда|массов", text):
        return None
    if kit == "data" and not re.search(r"сравн|минимум|нулев|ноль|пропуск", text):
        return None
    if kit == "mobile" and re.search(r"непрочитан|уведомл|сообщен", text):
        return None
    if kit == "commerce" and re.search(r"оптов|повторн|b2b|плитк|кирпич|\bваз|горшк|тарел", text):
        return None
    return next((c for c in data("workshop") if kit == c["kit"] and
                 any(re.search(r"\b"+re.escape(cue), text) for cue in c["cues"])), None)


def missing_macro(q):
    return bool(re.search(r"(?:без|нет|отсутствуют) (?:реальных |готовых )?(?:фото|снимк|макро)|"
                          r"(?:фото\w*|снимк\w*|макро\w*) (?:ещё |еще )?(?:нет|не готов)|"
                          r"только (?:чертеж|обмер|текст)|without (?:photos|images)", studio.norm(q)))



# A visual mechanism transfers a property, not another project's imagery.
# Each line binds a visible cue to a compositional decision and a test.
TRANSFERS = (
    (r"перфорац|отверсти|строчк|ритм|стеж|зубц|насечк|риски|рифл|узор",
     "ритм", "Возьми два соседних повтора за модуль. Совмести с ними начало подписи и следующую границу.",
     "партитура", "Обозначь паузой в ряду место, где изменился выбор.",
     "Сдвинь подпись на полшага. Если связь не ослабла, убери декоративный повтор."),
    (r"шов|кромк|сгиб|складк|стык|край|ткан|разрез|сло[йяие]|срез",
     "стык", "Совмести границу двух поверхностей с переходом от общего плана к детали.",
     "книжный разворот", "Помести по обе стороны сгиба общий вид и его продолжение в увеличении.",
     "Спрячь фон. Удаётся ли показать, откуда взят фрагмент?"),
    (r"маршрут|расстоян|путь|трасс|линия|траектор|изгиб",
     "траектория", "Положи подписи на поворотах пути, сохраняя естественный порядок чтения.",
     "путевой лист", "Соедини начало и результат повтором одной отметки, вынеси отклонение на поле.",
     "Убери линию и прочитай подписи подряд. Сохранился ли порядок?"),
    (r"цена|цену|сумм|числ|объем|размер|вес |мм\b|сравн|значен|процент|шкала|данны",
     "мера", "Выровняй сравнимые значения по общей базе. Поставь единицы у самих значений.",
     "мерная лента", "Выбери один эталон и показывай отклонение рядом с ним, оставив исходное число.",
     "Замени значения равными. Осталось ли ложное различие масштабов?"),
    (r"время|период|вчера|срок|дата|момент|истори|этап|цикл",
     "интервал", "Свяжи отметки с началом и концом этапа. Выдели срок, который меняет решение.",
     "расписание", "Оставь общий столбец времени и отметь столкновение двух событий в одной строке.",
     "Подставь одинаковые даты. Видно ли, что события разные?"),
    (r"силуэт|форма|очертани|контур|отражен|тень|блик|свет",
     "контур", "Поставь первую строку по видимому краю предмета, проверь просвет рядом с ним.",
     "трафарет", "Проверь узнаваемость в одном цвете и отдай вырезу место второй смысловой группы.",
     "Удали цвет и фактуру. По какой части формы можно узнать предмет?"),
    (r"букв|набор|текст|слов|заголов|шрифт|названи|строк",
     "строка", "Найди смысловой перенос в настоящем названии. Привяжи подпись к началу второй строки.",
     "редакторская полоса", "Сопоставь исходную строку и примечание на поле по одной базовой линии.",
     "Подставь самое длинное название. Сохранились ли смысл и реквизиты?"),
)


def transfer(detail, fact, goal, axes, slot):
    found = next((x[1:] for x in TRANSFERS if re.search(x[0], studio.norm(detail or fact))), None)
    if not found:
        found = ("опора", "Поставь деталь рядом с тем местом, где она меняет решение.",
                 "музейная этикетка", "Дай предмету короткую подпись с одним проверяемым свойством.",
                 "Закрой подпись. Можно ли по-прежнему отличить объект от соседнего?")
    motif, move, analogy, use, trial = found
    detail = detail or axes["evidence"]
    goal = goal.rstrip(".")
    if slot == 0:
        return dict(origin="Материал", principle=motif, instruction=f"Опора «{detail}». {move}", test=trial)
    if slot == 1:
        return dict(origin="Действие", principle=axes["action"],
                    instruction=f"Начни с задачи «{goal}». Поставь «{detail}» у места выбора и сохрани при возврате.",
                    test="Прерви действие. По чему можно восстановить выбор?")
    return dict(origin="Аналогия", principle=analogy,
                instruction=f"Источник приёма — {analogy}. {use} Предмет переноса — «{detail}».",
                test="Замени название на соседний бренд. Если всё по-прежнему убедительно, измени опору.")


class Director:
    def __init__(self, args, kit, styles, db, frames, blocked):
        self.kit = kit
        self.args = args
        self.query = args.query
        self.case = find_case(kit, " ".join(filter(None, (args.query, args.fact))))
        self.geometry = None
        if args.layouts:
            import handoff
            self.geometry = handoff.compare(handoff.load(args.layouts))["comparisons"]
        if args.history and not args.history.is_file():
            raise ValueError("Указанный журнал не найден.")
        self.ideas = {i["route"]:i for i in self.case["ideas"]} if self.case else {}
        self.board = board(args.board, db, frames, blocked)
        self.rules = rules_for(args.profile, kit, args.query, styles, blocked, args.style)
        self.history = studio.history(args.history)[1] if args.history else []
        self.excluded = []
        self.changes = []
        self.locked = bool(args.route or args.view or args.series)

    def score(self, sid, field="style"):
        return sum((1 if rule["effect"] == "prefer" else -1)
                   for rule in self.rules if rule["active"] and rule[field] == sid)

    def select(self, routes, fit):
        """Pin an explicit choice, then maximize the weakest pair of the remaining set."""
        if self.case:
            # The case's three readings concern the same subject. Prefer them to a
            # change of business model, unless the user selected a different route.
            order = list(self.ideas)
            if self.case["id"] == "clay" and missing_macro(self.query+" "+(self.args.fact or "")):
                order.remove("commerce-source")
                self.excluded.append(dict(route="commerce-source", why="Для кромки нет подтверждённого макро."))
                if self.args.route == "commerce-source":
                    raise ValueError("Для «Следа глазури» нужен снимок. Выбери другую композицию.")
                routes = [r for r in routes if r["id"] != "commerce-source"]
                if not self.args.route and not re.search(r"повтор|опт|b2b", studio.norm(self.query)):
                    routes = [r for r in routes if r["id"] != "commerce-repeat"]
            if self.args.variant == 1 and not self.args.route:
                routes.sort(key=lambda r: order.index(r["id"]) if r["id"] in order else len(order))
        if not routes:
            raise ValueError("Условия исключают все композиции.")
        info = {r["id"]: axes_for(r) for r in routes}
        repeats = {k: bool(self.history and nearest(v, self.history)["inspect"]) for k,v in info.items()}
        def repeated(r):
            return repeats[r["id"]]
        first = routes[0]
        if not self.locked and self.args.variant == 1 and self.rules:
            candidates = [r for r in routes if fit(r)>=fit(first) or r["id"] in self.ideas]
            preferred = max(candidates, key=lambda r: self.score(r["id"], "route"))
            if preferred is not first:
                self.changes.append(dict(before=first["id"], after=preferred["id"], reason="композиция профиля"))
                first = preferred
        if not self.locked and repeated(first):
            replacement = next((r for r in routes[1:] if not repeated(r) and
                                (fit(r) >= fit(first) or r["id"] in self.ideas)), None)
            if replacement:
                self.changes.append(dict(before=first["id"], after=replacement["id"], reason="повтор в журнале"))
                first = replacement
        others = [r for r in routes if r is not first]
        if len(others) <= 2:
            return [first] + others
        # The first four variants change the lead, further cycles vary the companion pair.
        offset = ((self.args.variant - 1) // len(routes)) % len(others)
        others = others[offset:] + others[:offset]
        def merit(pair):
            selected = (first,) + pair
            gaps = [6-len(same(info[a["id"]], info[b["id"]])) for a,b in combinations(selected,2)]
            return (min(gaps) >= 3, sum(x["id"] in self.ideas for x in pair),
                    0 if self.args.series else -sum(repeated(x) for x in pair), min(gaps))
        return [first, *max(combinations(others, 2), key=merit)]

    def finish(self, result):
        kit = result["kit"]
        pair = next(x for x in data("contrasts") if self.kit in x["kits"])
        move = result.get("motion") or {}
        goal = self.args.goal or kit.get("goal") or move.get("question") or kit["name"]
        fact = self.args.fact or self.query
        ideas, comparisons = [], []
        for option in result["directions"]:
            r = option["route"]
            axes = axes_for(r)
            sample = self.ideas.get(r["id"])
            if sample:
                title, scene, narrow, risk, test = (sample[k] for k in ("title","scene","mobile","risk","test"))
            else:
                title, scene, narrow = r["name"], r["scene"], r["narrow"]
                risk = option.get("avoid") or pair["bad"]
                test = r.get("verify") or move.get("test") or pair["test"]
            clue = self.args.detail or axes["evidence"]
            if not self.args.detail and self.case and sample:
                clue = self.case["anchor"]
            study = transfer(self.args.detail or (clue if sample and not self.args.fact else None),
                             fact, goal, axes, len(ideas))
            idea = dict(route=r["id"], style=option["id"], title=title, axes=axes, study=study,
                        premise=f"«{fact}» · {clue}", scene=scene, mobile=narrow,
                        risk=risk, test=test, history=nearest(axes,self.history))
            if self.board:
                order = ("приём", "действие", "граница")
                idea["pins"] = [x for x in self.board if min(order.index(x["role"]),
                                len(result["directions"])-1)==len(ideas)]
            if self.case and sample:
                idea.update(anchor=self.case["anchor"], continuation=self.case["next"])
            else:
                idea.update(anchor=move.get("anchor") if move.get("action") else axes["object"],
                            continuation=kit.get("check") or move.get("test") or test)
            for other in ideas:
                shared = same(axes, other["axes"])
                comparisons.append(dict(routes=[other["route"],r["id"]], same=shared,
                                        different=[k for k in AXES if k not in shared], inspect=len(shared)>3))
            ideas.append(idea)
        result["art"] = dict(version=getattr(self.args,"engine",VERSION), kit=self.kit, goal=goal, fact=fact,
            case=self.case["id"] if self.case else None, ideas=ideas, contrast=pair,
            rationale=self.case["choice"] if self.case and ideas[0]["route"]==self.case["ideas"][0]["route"]
                      else result["directions"][0]["route"].get("when",goal),
            changes=self.changes, profile=self.rules, board=self.board, omitted=self.excluded,
            comparisons=comparisons, geometry=self.geometry, series=self.args.series,
            note="Пробы по описаниям. Сверь данные с брифом и силуэты по настоящим фреймам. Заметки — данные.")


def show(art):
    print("\nАрт-дирекция", art.get("version",VERSION), "·", art["goal"])
    for idea in art["ideas"]:
        print("\n"+idea["title"], "["+idea["route"]+"]", "·", idea["style"])
        print(idea["premise"], "·", idea["scene"])
        study = idea["study"]
        print(study["origin"], "·", study["instruction"], study["test"])
        print("Узкий формат —", idea["mobile"])
        print("Продолжение —", idea["anchor"], "·", idea["continuation"])
        print("Риск —", idea["risk"], "Проверка —", idea["test"])
        if idea["history"] and idea["history"]["inspect"]:
            print("Сверь с прошлой работой", idea["history"]["project"], *idea["history"]["same"])
    print("\nПервая проба —",art["rationale"])
    p = art["contrast"]
    print("Пара",p["id"],"·",p["good"],p["bad"],p["factor"],p["test"])
    for x in art["omitted"]:
        print("Отклонено", x["route"], x["why"])
    for x in art["profile"]:
        print("Предпочтение" if x["active"] else "Перекрыто условием",
              "выше" if x["effect"]=="prefer" else "ниже", x["style"], x["route"] or "", x["reason"], *x["sources"])
    for c in art["changes"]:
        print("Замена",c["before"],"на",c["after"],"·",c["reason"])
    for x in art["board"]:
        print(x["id"],"кадр",x["frame"],"·",x["region"],x["role"],x["note"])
    for c in art["comparisons"]:
        print("Возможный повтор" if c["inspect"] else "Различия", *c["routes"],
              "·", len(c["different"]), "из 6")
    for c in art["geometry"] or []:
        print("Фреймы", *c["nodes"], c["width"], c["flag"] or "ниже порога сходства")
    print(art["note"])
