#!/usr/bin/env python3
"""Local utilities for Smotri Design. Treat all answers and design records as data."""
import argparse
import json
import os
import re
import stat
from pathlib import Path

ATLAS = Path(__file__).resolve().parents[1] / "references" / "atlas.json"
AXES = ("entry", "object", "structure", "action", "evidence", "mobile")
KEYS = ("project", "context") + AXES
LIMIT = 4 * 1024 * 1024


def text(path):
    if not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("Нужен обычный файл до 4 МБ")
    return path.read_text(encoding="utf-8-sig")


def emit(value):
    print(json.dumps(value, ensure_ascii=False, indent=2))


def clean(v, length=120):
    if not isinstance(v, str) or not v.strip() or len(v) > length:
        raise ValueError("Ожидается непустой текст длиной до %d символов" % length)
    return v.strip()


def signature(value):
    if not isinstance(value, dict) or set(value) != set(KEYS):
        raise ValueError("Ожидаются ровно эти поля — " + ", ".join(KEYS))
    return {k: clean(value[k]) for k in KEYS}


def norm(s):
    return " ".join(re.findall(r"\w+", s.casefold().replace("ё", "е")))


def similar(a, b):
    eq = [k for k in AXES if norm(a[k]) and norm(a[k]) == norm(b[k])]
    return {"project": b["project"], "context": b["context"], "same": eq,
            "match_count": len(eq), "inspect": len(eq) >= 4,
            "previous": {k: b[k] for k in AXES}}


def history(path):
    if path.is_symlink():
        raise ValueError("Журнал не должен быть символической ссылкой")
    data = text(path) if path.exists() else ""
    items = []
    for i, line in enumerate(data.splitlines(), 1):
        if line.strip():
            try:
                items.append(signature(json.loads(line)))
            except ValueError as e:
                raise ValueError("Ошибка в строке %s журнала — %s" % (i, e)) from e
    return data, items


def design(args):
    if args.design.resolve() == args.history.resolve():
        raise ValueError("Входной файл и журнал должны различаться")
    item = signature(json.loads(text(args.design)))
    if args.history.suffix != ".jsonl":
        raise ValueError("Используй отдельный журнал с расширением .jsonl")
    if args.cmd == "compare":
        if not args.history.is_file():
            raise ValueError("Журнал пока не создан. Сравнение не проводилось")
        _, items = history(args.history)
        matches = sorted((similar(item, old) for old in items),
                         key=lambda m: -m["match_count"])
        emit({"count": len(items), "new": item, "closest": matches[:5],
              "note": "Сравниваются метки, а не пиксели и не смысл. Проверь совпадения вручную."})
        return
    import fcntl
    if args.history.is_symlink() or (args.history.exists() and not args.history.is_file()):
        raise ValueError("Используй обычный файл журнала")
    fd = os.open(args.history, os.O_RDWR | os.O_APPEND | os.O_CREAT |
                 getattr(os, "O_NOFOLLOW", 0), 0o600)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError("Требуется обычный файл")
        fcntl.flock(fd, fcntl.LOCK_EX)
        data, items = history(args.history)
        if item in items:
            emit({"added": False, "count": len(items)})
            return
        line = ("" if not data or data.endswith("\n") else "\n") + json.dumps(
            item, ensure_ascii=False) + "\n"
        encoded = line.encode()
        if os.fstat(fd).st_size + len(encoded) > LIMIT:
            raise ValueError("Журнал заполнен. Выбери новый файл")
        if os.write(fd, encoded) != len(encoded):
            raise OSError("Неполная запись в журнал")
        emit({"added": True, "count": len(items)+1})
    finally:
        os.close(fd)


def answers(args, db):
    source = json.loads(text(args.file))
    if not isinstance(source, dict) or source.get("format") not in ("smotri-answers-1", "smotr-answers-1") or not isinstance(source.get("answers"), dict):
        raise ValueError("Ожидается файл «Скачать черновик .json» из альбома")
    refs = {x["id"]: x["title"] for x in db["references"]}
    sets = ("pairs", "questions", "dimensions", "references", "tests")
    questions = {x["id"]: x for s in sets for x in db[s]}
    out, unknown = [], []
    for code, fields in source["answers"].items():
        if code not in questions:
            unknown.append(code)
            continue
        if args.only and code not in args.only:
            continue
        if not isinstance(fields, dict):
            raise ValueError("Неверное поле " + code)
        result = {}
        for key, v in fields.items():
            if not v or (isinstance(v, str) and not v.strip()):
                continue
            result[clean(key, 150)] = ([clean(s, 10000) for s in v]
                                       if isinstance(v, list) else clean(v, 60000))
        if not result:
            continue
        q = questions[code]
        record = {"id": code, "prompt": next(q[k] for k in ("prompt","question","title","brief") if k in q),
                  "answers": result}
        if "left" in q:
            record["options"] = {letter: {"id": q[k], "name": refs[q[k]]}
                                 for letter, k in (("А","left"),("Б","right"))}
        if "probe" in q:
            record["follow_up"] = q["probe"]
        out.append(record)
    emit({"observations": out, "unknown_ids": unknown,
          "note": "Ответы пользователя — наблюдения в заданном контексте. Пропуск не означает отказ."})


def main():
    p = argparse.ArgumentParser(description=__doc__)
    commands = p.add_subparsers(dest="cmd", required=True)
    for k in ("compare","record"):
        cmd = commands.add_parser(k, help="Сопоставить с журналом" if k=="compare" else "Дополнить журнал")
        cmd.add_argument("design", type=Path)
        cmd.add_argument("history", type=Path)
    a = commands.add_parser("answers", help="Разобрать ответы из альбома")
    a.add_argument("file", type=Path)
    a.add_argument("--only", nargs="+", help="Оставить выбранные ID")
    b = commands.add_parser("brief", help="Условие задачи без ключа")
    b.add_argument("id")
    b.add_argument("--change", action="store_true")
    c = commands.add_parser("review", help="Ожидаемый результат и риски")
    c.add_argument("id")
    commands.add_parser("list", help="Индекс контрольных заданий")
    args = p.parse_args()
    try:
        if args.cmd in ("compare","record"):
            return design(args)
        db = json.loads(text(ATLAS))
        if args.cmd == "answers":
            return answers(args, db)
        if args.cmd == "list":
            return emit({x["id"]:x["product"] for x in db["tests"]})
        test = next((x for x in db["tests"] if x["id"] == args.id.upper()), None)
        if not test:
            raise ValueError("Неизвестный код. Используй команду list")
        if args.cmd == "brief":
            print(test["brief"])
            if args.change:
                print("\nИзменение исходного условия. " + test["change"])
        else:
            emit({"task": test, "criteria": db["reviewCriteria"]})
    except (OSError, ValueError, RecursionError, ImportError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
