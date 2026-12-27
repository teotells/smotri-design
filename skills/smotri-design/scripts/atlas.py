#!/usr/bin/env python3
"""Read-only lookup in the bundled Smotri Design atlas. Python 3.9+, no packages or network."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys
import unicodedata

DATABASE = Path(__file__).resolve().parents[1] / "references" / "atlas.json"
# Curated search labels are a retrieval aid, not claims by the publishers.
# Prefixes are language-specific. Each label is counted once per reference.
TOPICS = """
админка|админ backoffice admin crm бэкофис|Л03 Л04 Л13 Л14 T01 T02 T03 T04 U01 U02 U03 U04 U05 И01 И02 И03 И04 И05 И06 И07 И08 И09 И10 И12 И13 И14 И15
дашборд|дашборд dashboard панел мониторинг monitor|Д06 U01 U02 U03 U04 U05 И06 И12 И13 М17
таблица|таблиц таблич table gridview spreadsheet ячей column столбц|И06 И07 И08 И09
заказы|заказ закуп поставк order purchas|Л03 Л07 Л13 Г02 T01
очередь|очеред queue triage заявк обращен|И01 И02 И03 Д07 U04 U06
поддержка|тикет helpdesk поддержк support ticket|И01 И03 Д07
массовая правка|массов группов bulk batch|И07 T08
исключения|исключен конфликт anomal error exception dispute спорн приоритет срочн alert просроч|И01 И03 И04 И15 T01 U02 U04 Д07
фильтры|фильтр filter facet|Л11 Л12 И04 И05 И08 И13 W17 W18
графики|график диаграм chart graph визуализац visualization visualisation|М06 И12 И13 И14 W09 W15 U03 U05
аналитика|аналитик analytics анализ метрик сводк report отчет статистик|U03 U05 И12 И13 И14 И15 Д06 М17 W09 W15
платежи|платеж payment оплат bank банк финтех fintech|П05 U04 И06
склад|склад inventory остатк запас warehouse|И07 U01
логистика|логистик перевозк рейс авиарейс транспорт диспетчер logistics flight dispatch|U02 U07 М20 Л03
календарь|календар calendar schedule расписан|T02 T04 U09
бронирование|бронь брони бронир booking hotel гостиниц отел|T04 Д04
лендинг|ленд landing промо promo hero продающ|Л01 Л02 Л09 А01 А03 А10 В01 В03 В04 В09 В10 В11 W03 W08 W12 Д01
фото|фото фотограф photography photo съемк|Л01 В03 Г09 А03 А05 C01 C12 W02 W04 Б08
темнота|темн dark черн|А01 А05 А11 А12 Л11 В01 В03 В06 Б03 Б04
минимализм|минимал minimalist minimalism|В01 А01 Л02 C12 Г03 Б04 Б09 Л08
поиск|поиск search ищет ищут|И06 W01 W05 W10 Л11
видео|видео video film trailer|Л01 А07 C05 C17 W03 W08 W13
портфолио|портфоли portfolio агентств agency studio студи|А07 А11 А12 Б01 Б02 Б03 Б04 Б05 Б06 Б07 Б08 Б09 C09 C10 C11 C12 C13 C17 W01 W02 W16
каталог|каталог catalog ассортимент|Л11 Л12 Л13 В05 В09 Г02 Д02 М10 T05 W17 W18
торговля|магазин витрин торговл товар ecommerce commerce shop store retail ecom покупк корзин|Л02 Л12 Л13 Г02 В01 В04 В09 А04 А10 Д02 Д05 W08 W18 М10
сервис|saas b2b софт кабинет|Л03 Л04 Л09 Л13 Л14 T01 T03 T04 T08 U01 U04 U05 W05 И06
мобильное|мобиль mobile iphone ios android телефон смартфон|Л12 М01 М02 М04 М06 М07 М08 М11 М13 М14 М16 М17 М20 T09 T10 T11 U07 U08 Д04 Д05 W08 W12
редактор|редактор editor canvas конструктор|М09 М12 М15 М19 И07 И16 T03 T07 T08
карта|карта карте карты картограф маршру map wayfind географ|Л06 Л10 Л11 Г04 Г07 Г08 И14 М11 U08 W10
навигация|навигац menu меню оглавлен navigation wayfind|Л06 Л10 Л11 А02 А04 А08 А11 А12 Г04 Г08 W02 W10 W11 W17 W18
история|истори story narrativ сюжет путешеств|Л01 Л02 Л17 А03 А06 А13 В07 C05 C07 W07 W11 W13
медиа|журнал издан редакцион editorial media press magazine longread лонгрид книг стать|Г03 М05 W04 W05 W09 W11 W13
афиша|афиш концер фестивал poster festival event плакат мероприяти|Г01 Г06 Г07 В08 T06
типографика|шрифт типограф кирилл набор typeface typography typographic font lettering|Л15 Л16 Г03 Г05 Г09 А04 А07 А11 А12 Б06 Б07 C04 C14
брендинг|бренд айдентик логотип identity brand|Л05 Л08 Л16 Л17 Г09 П03 П06 C02 C03 C13 W06
упаковка|упаков пачк packaging|А10 В04 В09 П03 П06
архив|архив коллекц archive collection|А05 В02 В05 Б08 W01 W02 W04
музей|музе выставк museum exhibition|Л05 Л17 Г01 А02
кофе|кофе cafe café coffee|Л01 Л11 Л12 Л13 В03
еда|еда продуктовый напитк фастфуд ресторан food beverage restaurant|А06 А10 В04 Г02 М16 П03 П06 T01 T11 W17
спорт|спорт гонк горн альпин экспедиц sport mountain expedition|А01 А03 Г05 Г08 Г09 М03 М17 C01 T02
звук|музык звук music sound audio аудио наушник|В01 В06 М02 М07 М18 W07
клиника|клиник медицин стоматолог health medical clinic dental|Л04 Л09 Л14 М17 U09 U10 U11 C14
обучение|обучен образован учеб тренажер learn education onboard|А06 М02 М07 T10 T11 U12 U13 U14 W14
доступность|доступност accessibility inclusive voiceover|М02 М08 М14 М19 U08 U10 W10 П05
оффлайн|офлайн оффлайн offline pwa|Д04 Д05
сравнение|сравн сравнени compare comparison верси|Д03 И16 М10 Л09
жест|жест перетаскив drag gesture touch|А11 А13 М12 М15 T02 T07 W10
объём|3d webgl объем трехмерн spatial|А01 А02 А06 А07 А10 Б03 C06 C07 C09 C10 C14 М03 М10 М12 М18
движение|движени анимац motion animat scroll прокрутк|А03 А07 А10 C01 C03 C04 C05 C07 C11 C13 C15 W07 W08
"""
STOP = set("и с а от по во в под как для на или перед из мне нужен нужна нужно сделай дизайн интерфейс сайт сайта сайты экран проект web the for and a with on design ui ux website page of site build".split())
FIELDS = {"title": 10, "focus": 9, "category": 7, "style": 6, "task": 6,
          "observation": 5, "layout": 4, "type": 4, "palette": 4,
          "interpretation": 3, "transfer": 1, "source": 2, "year": 3}


def norm(text):
    return unicodedata.normalize("NFKC", text).casefold().replace("ё", "е")


def words(text):
    return re.findall(r"[^\W_]+", norm(text))


def key(code):
    """Prefer the printed ID. Also accept lookalikes and common transliterations."""
    value = norm(code).strip().upper()
    return value.translate(str.maketrans("ABCDGILMPVСУТ", "АВCДГИЛМПВCUT"))


def topics():
    out = {}
    for line in TOPICS.strip().splitlines():
        label, stems, codes = line.split("|")
        out[label] = (tuple(dict.fromkeys(stems.split())), set(codes.split()))
    return out


def index_record(row):
    tokens = {}
    for field, weight in FIELDS.items():
        for token in words(row.get(field, "")):
            if token not in tokens or tokens[token][0] < weight:
                tokens[token] = (weight, field)
    return tokens


def search(rows, args):
    q = [t for t in dict.fromkeys(words(args.query)) if t not in STOP and len(t) > 1]
    tags = topics()
    groups = {}
    for term in q:
        matches = [name for name, (roots, _) in tags.items()
                   if any(term == stem or (len(stem) >= 4 and term.startswith(stem)) for stem in roots)]
        group = matches[0] if matches else term
        groups.setdefault(group, []).append(term)
    sources = {"лебедев": "лебедев", "artlebedev": "лебедев", "lebedev": "лебедев",
               "awwards": "awwwards", "cssda": "css design", "docs": "документация"}
    source = norm(args.source.strip())
    source = sources.get(source, source)
    candidates = []
    frequencies = Counter()
    for row in rows:
        if args.visual and not row.get("imageUrl"):
            continue
        if source not in norm(row["source"]):
            continue
        index = index_record(row)
        hits = {}
        for group, terms in groups.items():
            best = (0, "")
            if row["id"] in tags.get(group, ((), ()))[1]:
                best = (8, "тема " + group)
            for term in terms:
                if row["id"] == key(term):
                    best = (35, row["id"])
                    continue
                for token, (weight, field) in index.items():
                    if token == term:
                        best = max(best, (weight, token + "@" + field))
                    elif len(term) >= 5 and token.startswith(term):
                        best = max(best, (weight * .7, token + "@" + field))
            if best[0]:
                hits[group] = best
        if hits:
            candidates.append((row, hits))
            frequencies.update(hits.keys())
    results = []
    for row, hits in candidates:
        value = sum(weight * (1 + math.log((len(rows)+1)/(1+frequencies[g])) / 3)
                    for g, (weight, _) in hits.items())
        if len(q) > 1 and " ".join(q) == " ".join(words(row["title"])):
            value += 30
        results.append(dict(row, score=round(value, 2),
                            matched=[f"{'/'.join(groups[g])} → {reason}" for g, (_, reason) in hits.items()]))
    results.sort(key=lambda x: -x["score"])
    return results[:args.limit]


def render(row, short):
    first = f"[{row['id']}] {row['title']}"
    parts = [first, row["source"], row["category"], row["year"], row["status"]]
    print(" — ".join(part for part in parts if part != "—"))
    if short:
        print("  Совпадения — " + ", ".join(row["matched"]))
        print("  Пример — " + (row.get("observation") or row["style"]))
    fields = [("focus", "Фокус"), ("task", "Задача"), ("observation", "Наблюдение"),
              ("style", "Характер"), ("layout", "Композиция"), ("type", "Типографика"),
              ("palette", "Цвет"), ("interpretation", "Трактовка"), ("transfer", "Перенос"),
              ("limit", "Ограничение"), ("mobileTest", "Мобильная проверка"), ("test", "Проверка"),
              ("url", "Источник"), ("imageUrl", "Кадр"), ("detailUrl", "Деталь"), ("more", "Материал")]
    for key_, label in fields:
        if key_ in row and (not short or key_ in {"transfer", "limit", "url"}):
            print(f"  {label} — {row[key_]}")
    print()


def main():
    parser = argparse.ArgumentParser(description="Смотри дизайн — локальный указатель приёмов и источников")
    sub = parser.add_subparsers(dest="cmd", required=True)
    find = sub.add_parser("search", help="Поиск по терминам, названиям и темам")
    find.add_argument("query", help="Например, 'админка фильтр таблица'")
    find.add_argument("--source", default="", help="Подстрока названия источника")
    find.add_argument("--limit", type=int, default=5)
    find.add_argument("--visual", action="store_true", help="Только разборы с кадром")
    show = sub.add_parser("show", help="Полные записи по кодам, например Л04 W05")
    show.add_argument("ids", nargs="+")
    stats = sub.add_parser("stats", help="Число записей, кадров и доступные источники")
    dims = sub.add_parser("dimensions", help="Оси выбора и тесты для разных проектов")
    for cmd in [find, show, stats, dims]:
        cmd.add_argument("--json", action="store_true", help="Машиночитаемый вывод")
    args = parser.parse_args()
    try:
        data = json.loads(DATABASE.read_text(encoding="utf-8"))
        rows = data["references"]
        if args.cmd == "stats":
            result = {"references": len(rows), "visual": sum(bool(r.get("imageUrl")) for r in rows),
                      "sources": dict(Counter(r["source"] for r in rows)),
                      "dimensions": len(data["dimensions"]), "tests": len(data["tests"])}
            sys.dont_write_bytecode = True
            from design import load, counters
            result["collection"] = counters(load("collection"), load("studies"))
        elif args.cmd == "show":
            by_id = {r["id"]: r for r in rows}
            missing = [x for x in args.ids if key(x) not in by_id]
            if missing:
                parser.error("Неизвестный ID — " + ", ".join(missing))
            result = [by_id[key(code)] for code in args.ids]
        elif args.cmd == "dimensions":
            result = data["dimensions"]
        else:
            if args.limit <= 0:
                parser.error("--limit должен быть положительным")
            result = search(rows, args)
        if args.json or args.cmd == "stats":
            print(json.dumps(result, ensure_ascii=False, indent=2))
        elif args.cmd == "dimensions":
            for x in result:
                print(f"[{x['id']}] {x['dimension']} — {x['prompt']}")
                print("  " + " / ".join(x["options"]))
                print("  Проверка — " + x["check"])
        elif not result:
            print("Совпадений нет. Измени формулировку или фильтр.")
        else:
            for row in result:
                render(row, args.cmd == "search")
    except (OSError, ValueError, KeyError, TypeError) as e:
        parser.error(f"Не удалось прочитать атлас — {e}")


if __name__ == "__main__":
    try:
        main()
    except BrokenPipeError:
        sys.exit(0)
