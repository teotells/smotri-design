"""Original controlled comparisons and guided reference studies. All HTML is offline."""
import argparse
import csv
import json
import random
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/"references"
GROUPS={
    "type":"Смысловой перенос", "sum":"Выравнивание чисел", "unit":"Расстояние до единицы",
    "focus":"Масштаб предмета", "label":"Близость статуса", "rhythm":"Вертикальные интервалы",
    "scale":"Размер главного значения", "tone":"Сила цветового акцента",
    "crop":"Положение иллюстрации", "time":"Длительность движения"
}


def rows(name):
    with (ROOT/(name+".tsv")).open(encoding="utf-8") as f:
        return list(csv.DictReader(f,delimiter="\t"))


def cases():
    items=rows("pairs")
    return [dict(row,id="P%03d"%(i+1),factor=GROUPS[row["group"]],
                 prefer=0 if row["group"]=="time" and i%2 else 1) for i,row in enumerate(items)]


def studies():
    from design import load
    screens=load("screens")
    db={w["id"]:w for w in load("collection")["works"]}
    for row in rows("sequences"):
        w=db[row["id"]]
        group=screens[row["id"]]
        yield dict(row,pairedOn="2027-01-01",title=w["title"],source=w["source"],url=w["url"],year=w["year"] or None,
            observed=[dict(number=n,seen=p["seen"],role=p["role"],source=p["source"],url=p["url"])
                     for n,p in enumerate(group["pictures"],1)],
            scope="Два кадра публикации. Переход и мобильная версия — авторская проба, проверь на работающем продукте.")


def album(seed):
    rng=random.Random(seed)
    deck=cases()
    for item in deck:
        item["swap"]=rng.randrange(2)
    template=(ROOT/"pairs.html").read_text(encoding="utf-8")
    def safe(data):
        return json.dumps(data,ensure_ascii=False).replace("<",r"\u003c")
    return template.replace("/*DATA*/[]",safe(deck)).replace("/*GUIDE*/{}",safe(dict(studies=list(studies()),sources=rows("sources"))))


def main():
    parser=argparse.ArgumentParser(description="Визуальная мастерская")
    parser.add_argument("mode",choices=("pairs","cases","sources","album","practice7","fieldbook"))
    parser.add_argument("match",nargs="?",default="")
    parser.add_argument("--seed",type=int,default=65)
    a=parser.parse_args()
    try:
        if a.mode in ("practice7","fieldbook"):
            if not a.match:parser.error("Укажи путь к новому HTML.")
            text=(ROOT/(a.mode+".html")).read_text(encoding="utf8")
            if a.mode=="fieldbook":
                text=text.replace("/*DATA*/[]",(ROOT/"fieldwork.json").read_text(encoding="utf8").replace("<",r"\u003c"))
            with Path(a.match).open("x",encoding="utf8") as out:out.write(text)
            return
        if a.mode=="album":
            if not a.match:parser.error("Укажи путь к новому HTML.")
            with Path(a.match).open("x",encoding="utf8") as out:out.write(album(a.seed))
            return
        items=cases() if a.mode=="pairs" else studies() if a.mode=="cases" else rows("sources")
        print(json.dumps([i for i in items if a.match.lower() in " ".join(map(str,i.values())).lower()],
                         ensure_ascii=False,indent=2))
    except (ValueError,OSError) as exc:parser.error(str(exc))


if __name__=="__main__":main()
