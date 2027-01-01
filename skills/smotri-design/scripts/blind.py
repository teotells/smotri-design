"""Local, balanced A/B comparison. Separate the ballot from its key and expected answers."""
import argparse
import base64
import json
from pathlib import Path
import random
import secrets
from craft import read
from lab import ROOT

CATEGORIES={"beauty":"Красота","original":"Оригинальность","clear":"Ясность",
            "detail":"Проработка деталей","brand":"Узнаваемый характер","success":"Решение задачи"}
VOTE="smotri-ballot-1"


def tasks(suite="benchmarks"):
    if suite not in ("benchmarks","transfer"):raise ValueError("Неизвестный набор.")
    return json.loads((ROOT/(suite+".json")).read_text(encoding="utf8"))


def candidate(folder,key,mode):
    if mode=="plans":
        doc=read(folder/(key+".json"))
        row=doc["proposals"][0]
        fields=("title","scene","mobile","continuation","risk")
        if not all(isinstance(row[k],str) and row[k].strip() for k in fields):raise ValueError("Пустой план.")
        return [row[k] for k in fields]
    path=folder/(key+".png")
    if path.is_symlink() or not path.is_file() or path.stat().st_size>4000000:
        raise ValueError("Нужен обычный PNG до 4 МБ.")
    binary=path.read_bytes()
    if not binary.startswith(b"\x89PNG\r\n\x1a\n") or binary[12:16]!=b"IHDR":raise ValueError("Проверь PNG.")
    return dict(src="data:image/png;base64,"+base64.b64encode(binary).decode("ascii"),size=binary[16:24].hex())


def make(left,right,mode,suite="benchmarks"):
    rng=random.SystemRandom()
    cases=tasks(suite)
    rng.shuffle(cases)
    variants=[0,1]*(len(cases)//2)
    rng.shuffle(variants)
    public=dict(session=secrets.token_hex(10),mode=mode,categories=CATEGORIES,items=[])
    secret=dict(session=public["session"],mode=mode,suite=suite,order={},expected={},same=[])
    for (key,brief,question,answer),bit in zip(cases,variants):
        pair=[candidate(folder,key,mode) for folder in (left,right)]
        if mode=="screens" and pair[0]["size"]!=pair[1]["size"]:raise ValueError("Сравни одинаковые размеры "+key)
        if pair[0]==pair[1]:secret["same"].append(key)
        secret["order"][key]="AB"[bit]
        secret["expected"][key]=answer
        public["items"].append(dict(id=key,brief=brief if mode=="plans" else "",task=question,options=pair[::-1] if bit else pair))
    template=(ROOT/"blind.html").read_text(encoding="utf8")
    return template.replace("/*SET*/{}",json.dumps(public,ensure_ascii=False).replace("<","\\u003c")),secret


def score(key,ballots):
    people=set()
    table={k:dict(left=0,right=0,tie=0,neither=0,skipped=0) for k in CATEGORIES}
    keys={r[0] for r in tasks(key.get("suite","benchmarks"))}
    responses=[]
    if set(key["order"])!=keys or set(key["order"].values())!={"A","B"}:raise ValueError("Неполный ключ.")
    for vote in ballots:
        if vote["schema"]!=VOTE or vote["session"]!=key["session"]:raise ValueError("Ответы из другой пробы.")
        user=vote["anonymous"]
        if not isinstance(user,str) or not user or user in people:raise ValueError("Повтор или нет кода участника.")
        people.add(user)
        answers=vote["answers"]
        observations=vote.get("observations",{})
        if not isinstance(observations,dict) or not set(observations)<=keys:raise ValueError("Неизвестная задача в отзывах.")
        for k,v in observations.items():
            if not isinstance(v,dict) or not set(v)<={"answer","reason"} or not all(isinstance(t,str) and len(t)<=400 for t in v.values()):raise ValueError("Неверный формат пояснения.")
            if any(v.values()):responses.append(dict(case=k,**v))
        if not isinstance(answers,dict) or not set(answers)<=keys:raise ValueError("Неизвестная задача.")
        for case,old in key["order"].items():
            answers_here=answers.get(case,{})
            if not isinstance(answers_here,dict) or not set(answers_here)<=set(CATEGORIES):raise ValueError("Неизвестный критерий.")
            for metric,counts in table.items():
                val=answers_here.get(metric,"skipped")
                if val in ("A","B"):val="left" if val==old else "right"
                elif val not in ("tie","neither","skipped"):raise ValueError("Неверный выбор.")
                counts[val]+=1
    return dict(ballots=len(people),mode=key["mode"],identical=key["same"],counts=table,observations=responses,
        warning="Субъективный выбор. Для успешности дополнительно сравни самостоятельные ответы с ключом.")


def main():
    p=argparse.ArgumentParser(description="Слепая проверка планов или пар скриншотов")
    sub=p.add_subparsers(dest="mode",required=True)
    for mode in ("plans","screens"):
        b=sub.add_parser(mode)
        b.add_argument("--suite",choices=("benchmarks","transfer"),default="benchmarks")
        for k in ("left","right","out"):b.add_argument(k,type=Path)
    b=sub.add_parser("score")
    b.add_argument("key",type=Path)
    b.add_argument("votes",nargs="*",type=Path)
    a=p.parse_args()
    try:
        if a.mode=="score":
            print(json.dumps(score(read(a.key),[read(v) for v in a.votes]),ensure_ascii=False,indent=2))
        else:
            page,key=make(a.left,a.right,a.mode,a.suite)
            a.out.mkdir(mode=0o700)
            (a.out/"review.html").write_text(page,encoding="utf8")
            (a.out/"private-key.json").write_text(json.dumps(key,ensure_ascii=False,indent=2),encoding="utf8")
    except (IndexError,ValueError,TypeError,KeyError,RecursionError,OSError) as exc:p.error(str(exc))


if __name__=="__main__":main()
