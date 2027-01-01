"""Review concerns tied to a named observation. No numeric beauty scores."""
import argparse
import json
from pathlib import Path
from craft import read, ROLES

MENTORS=list(ROLES)
RULES={
 "missing":(1,"Обязательный элемент не найден.","Проверь состояние, селектор и доступность действия."),
 "fold":(1,"Важная для сравнения деталь выходит за границу окна.","Сравни версию с этой деталью у названия до прокрутки."),
 "covered":(1,"Середина элемента может быть закрыта.","Проверь закреплённую панель и перекрытия в кадре."),
 "axis":(2,"Обнаружен небольшой разброс левых краёв.","Сравни оптические оси, сохрани осмысленный вынос."),
 "orphan":(5,"Короткое слово осталось у конца строки.","Сверь смысл и скрепи слова, если это улучшает чтение."),
 "currency":(5,"Единица могла оторваться от суммы.","Соедини число с валютой неразрывным пробелом."),
 "generic":(0,"Заголовок легко переносится на другой бренд.","Подставь подтверждённое отличие и проверь длину."),
 "clip":(2,"Текстовый блок шире видимой области.","Проверь полную строку, увеличение шрифта и перенос."),
 "measure":(2,"Длинная строка может затруднить возврат глаза.","Сравни две ширины колонки на одном абзаце."),
 "rhythm":(0,"Три соседних раздела близки по строению и высоте.","Проверь паузу и смену масштаба. Сохрани ряды сравнения."),
 "repeat-round":(0,"Много скруглённых контейнеров.","Удали одну рамку в пробе. Сохрани группировку, если она нужна."),
 "repeat-gradient":(3,"Несколько фонов используют градиенты.","Проверь свет и текст на плоском фоне."),
 "repeat-spatial":(3,"Повторяется пространственная трансформация.","Оставь объём, если видна полезная сторона предмета."),
 "repeat-motion":(4,"Одинаковая анимация повторяется в блоках.","Сохрани движение у изменения смысла, проверь без него.")
}


def audit(obs):
    if obs.get("schema")!="smotri-observation-1" or not isinstance(obs.get("issues"),list):
        raise ValueError("Нужен снимок observe.js.")
    for key in ("width","height"):
        if type(obs.get(key))!=int or obs[key]<=0:raise ValueError("Проверь размеры окна.")
    findings={}
    for row in obs["issues"]:
        if not isinstance(row,dict) or row.get("code") not in RULES or not isinstance(row.get("at"),str):
            raise ValueError("Неизвестное наблюдение.")
        role,cost,fix=RULES[row["code"]]
        key=row["code"]+"/"+row["at"]
        findings[key]=dict(id=key,evidence=row,role=MENTORS[role],impact=cost,tryChange=fix,
                           test="Повтори тот же сценарий в том же окне и рассмотри разницу.")
    return findings


def compare(obs,old=None,notes=None):
    now=audit(obs)
    result=dict(schema="smotri-review-1",viewport=[obs["width"],obs["height"]],state=obs.get("state"),
                findings=list(now.values()),manual=ROLES,
                status="Сигналы измерения. Проверь глазами. Участие людей не предполагается.")
    if notes is not None:
        required="id role frame at source evidence impact tryChange test priority".split()
        if not isinstance(notes.get("items"),list) or any(notes.get(k)!=obs.get(k) for k in ("state","width","height")):
            raise ValueError("Привяжи замечания к текущему состоянию и размеру.")
        ids=set()
        for item in notes["items"]:
            if not isinstance(item,dict) or set(item)!=set(required) or not all(isinstance(v,str) and v.strip() for v in item.values()):
                raise ValueError("Проверь поля замечания "+", ".join(required))
            if item["role"] not in ROLES or item["source"] not in ("model","human") or item["priority"] not in ("P0","P1","P2"):
                raise ValueError("Проверь роль, источник или приоритет.")
            if item["id"] in ids or item["id"] in now:raise ValueError("Повтор ID замечания.")
            ids.add(item["id"])
        result["notes"]=sorted(notes["items"],key=lambda row:row["priority"])
        result["unchecked"]=[name for name in ROLES if not any(r["role"]==name for r in notes["items"])]
    if old is not None:
        before=audit(old)
        if any(obs.get(k)!=old.get(k) for k in ("state","width","height")):
            raise ValueError("Повтори на той же ширине, высоте и в том же состоянии.")
        if set(obs.get("measured",{}))!=set(old.get("measured",{})) or any(
            len(old["measured"][k])!=len(v) and len(v)<len(old["measured"][k]) for k,v in obs.get("measured",{}).items()):
            raise ValueError("Состав проверяемых ролей изменился.")
        result.update(cleared=sorted(before.keys()-now.keys()),remaining=sorted(now.keys()&before.keys()),
                      new=sorted(now.keys()-before.keys()))
    return result


def main():
    ap=argparse.ArgumentParser(description="Сверка перед правкой и после неё")
    ap.add_argument("snapshot",type=Path)
    ap.add_argument("--before",type=Path)
    ap.add_argument("--notes",type=Path)
    a=ap.parse_args()
    try:print(json.dumps(compare(read(a.snapshot),read(a.before) if a.before else None,read(a.notes) if a.notes else None),ensure_ascii=False,indent=2))
    except (ValueError,TypeError,KeyError,AttributeError,OSError,RecursionError) as exc:ap.error(str(exc))


if __name__=="__main__":main()
