"""A small, explicit, local record of contextual decisions. No implicit training."""
import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
from craft import read

FIELDS="id scope context kit facet before after reason when except status".split()
RANK={"owner":0,"brand":1,"project":2}
TOKEN=re.compile(r"[\w.-]{1,64}")


def validate(row):
    if not isinstance(row,dict) or set(row)-{"saved","example"}!=set(FIELDS):
        raise ValueError("Нужны поля "+", ".join(FIELDS))
    for key in FIELDS:
        if key in ("when","except"):
            if not isinstance(row[key],list) or len(row[key])>12 or not all(isinstance(word,str) and 0<len(word.strip())<=64 for word in row[key]):
                raise ValueError("Для "+key+" передай короткий список фраз.")
        elif not isinstance(row[key],str) or not 0<len(row[key].strip())<=500:
            raise ValueError("Проверь поле "+key)
    if row["scope"] not in RANK or row["status"] not in ("confirmed","hypothesis"):
        raise ValueError("Проверь область и статус.")
    for key in ("id","context","facet"):
        if not TOKEN.fullmatch(row[key]):raise ValueError("Проверь идентификатор "+key)
    if row["kit"]!="*" and not TOKEN.fullmatch(row["kit"]):raise ValueError("Проверь тип работы.")
    if "example" in row:
        example=row["example"]
        if (not isinstance(example,dict) or set(example)!={"source","rejected","accepted","limit"}
            or not all(isinstance(v,str) and 0<len(v.strip())<=500 for v in example.values())):
            raise ValueError("Для разбора нужны source, rejected, accepted и limit.")
    if row["before"].strip()==row["after"].strip():raise ValueError("Опиши, что изменилось.")
    return row


def check(path):
    if path.is_symlink() or any(p.is_symlink() for p in path.absolute().parents):
        raise ValueError("Путь к журналу не должен содержать символических ссылок.")
    if path.exists() and (not path.is_file() or path.stat().st_nlink!=1 or path.stat().st_size>2000000):
        raise ValueError("Передай обычный журнал до 2 МБ без ссылок.")


def records(path):
    check(path)
    rows=[validate(json.loads(s)) for s in path.read_text(encoding="utf8").splitlines() if s.strip()]
    if len({r["id"] for r in rows})!=len(rows):raise ValueError("Повтор идентификатора в журнале.")
    return rows


def edit(path,consent,new=None,forget=None):
    if not consent:raise ValueError("Для записи или удаления нужно согласие владельца и --consent.")
    check(path)
    if path.suffix!=".jsonl" or any((p/".git").is_file() or (p/".git/HEAD").is_file() or (p/"SKILL.md").exists() for p in path.resolve().parents):
        raise ValueError("Храни личный .jsonl вне репозитория и скилла.")
    lock=path.with_suffix(".jsonl.lock")
    with lock.open("x"):
        tmp=None
        try:
            rows=records(path) if path.exists() else []
            if new is not None:
                row=validate(new)
                fields=set(FIELDS)-{"id"}
                for r in rows:
                    if r["id"]==row["id"] or all(r[k]==row[k] for k in fields):
                        raise ValueError("Повтор идентификатора или уже сохранённого выбора.")
                rows.append(dict(row,saved=datetime.now(timezone.utc).isoformat()))
            else:
                if not any(r["id"]==forget for r in rows):raise ValueError("Нет такой записи.")
                rows=[r for r in rows if r["id"]!=forget]
            with tempfile.NamedTemporaryFile(dir=path.parent,mode="w",encoding="utf8",delete=False) as f:
                tmp=Path(f.name)
                for row in rows:f.write(json.dumps(row,ensure_ascii=False)+"\n")
            check(tmp)
            os.replace(tmp,path)
        finally:
            if tmp and tmp.exists():tmp.unlink()
            lock.unlink()


def choose(rows,kit,contexts,query,avoid):
    text=query.casefold()
    picked={}
    omitted=[]
    for i,row in enumerate(rows):
        if row["context"]!=contexts.get(row["scope"]) or row["kit"] not in ("*",kit):continue
        if any(s.casefold() not in text for s in row["when"]) or any(s.casefold() in text for s in row["except"]):continue
        if row["status"]!="confirmed":
            omitted.append(dict(id=row["id"],why="гипотеза"))
            continue
        priority=(RANK[row["scope"]],row["kit"]==kit,len(row["when"]),i)
        slot=row["facet"]
        old=picked.get(slot)
        if old:
            omitted.append(dict(id=(row if old[0]>priority else old[1])["id"],why="уступает по области, уточнению или дате"))
            if old[0]>priority:continue
        picked[slot]=(priority,row)
    def roots(s):
        return {w[:4] for w in re.findall(r"[\w-]{4,}",s.casefold())}
    chosen=[]
    examples=[]
    for priority,row in picked.values():
        if roots(avoid)&roots(row["after"]+" "+row["facet"]):
            omitted.append(dict(id=row["id"],why="пересечение с запретом"))
        else:
            chosen.append({k:row[k] for k in ("id","facet","before","after","reason","scope","except")})
            if "example" in row:examples.append((priority,dict(row["example"],id=row["id"],reason=row["reason"])))
    return dict(use=chosen,skip=omitted,example=max(examples,key=lambda x:x[0])[1] if examples else None,rule="Сверь применимость по свежему брифу. При конфликте отложи прошлый выбор.")


def attach(result,args):
    if not args.memory:return
    contexts=dict(owner=args.owner_id,project=args.project_id,brand=args.brand_id)
    if not any(contexts.values()):raise ValueError("Укажи --owner-id, --project-id или --brand-id для чтения памяти.")
    art=result["art"]
    avoid=" ".join([args.exclusions,*art.get("brand",{}).get("avoid",[])])
    selected=choose(records(args.memory),art["kit"],contexts,args.query+" "+art["goal"],avoid)
    art["memory"]=selected
    for idea in art["ideas"]:
        idea["direction"]["preferences"]=[f'{r["after"]} Проверить по причине «{r["reason"]}».' for r in selected["use"]]


def main():
    p=argparse.ArgumentParser(description="Личные решения в явной области")
    p.add_argument("journal",type=Path)
    group=p.add_mutually_exclusive_group(required=True)
    group.add_argument("--remember",type=Path)
    group.add_argument("--forget")
    group.add_argument("--list",action="store_true")
    p.add_argument("--consent",action="store_true")
    a=p.parse_args()
    try:
        if a.list:print(json.dumps(records(a.journal),ensure_ascii=False,indent=2))
        else:edit(a.journal,a.consent,read(a.remember) if a.remember else None,a.forget)
    except (ValueError,OSError,RecursionError) as exc:p.error(str(exc))


if __name__=="__main__":main()
