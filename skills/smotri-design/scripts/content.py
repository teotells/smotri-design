#!/usr/bin/env python3
"""Review the page order and compare a visible snapshot with the planned copy."""
import argparse
import json
from pathlib import Path
import re
import sys

import brief
import copycheck
from editorial import key, norm, objects
from handoff import load


def snapshot(data):
    if not isinstance(data,dict):raise ValueError("Нужен объект с blocks.")
    brief.fields(data,["blocks"],"снимка")
    rows=objects(data,"blocks")
    if not rows:raise ValueError("Нет блоков для проверки.")
    out={}
    for row in rows:
        brief.fields(row,["id","title","body","visible","action"],"блока")
        i=key(row.get("id"))
        if i in out:raise ValueError("Повтор ID блока "+i)
        brief.string(row.get("title"),"title")
        brief.strings(row,"body")
        if "body" not in row:raise ValueError("Передай body, даже если список пуст.")
        if not isinstance(row.get("visible",True),bool):raise ValueError("visible должен быть логическим.")
        if "action" in row:
            c=row["action"]
            brief.fields(c,["label","target","visible"],"действия")
            for k in ("label","target"):brief.string(c.get(k),k)
            if not isinstance(c.get("visible",True),bool):raise ValueError("Проверь видимость действия.")
        out[i]=row
    return out


def check(planned,actual):
    expected=snapshot(planned)
    observed=snapshot(actual)
    issues=[]
    def issue(block,kind,**values):issues.append(dict(block=block,code=kind,**values))
    if list(expected)!=list(observed):issue("page","reading-order",expected=list(expected),found=list(observed))
    for i,a in expected.items():
        b=observed.get(i)
        if not b:
            issue(i,"missing")
            continue
        if not b.get("visible",True):issue(i,"hidden")
        for field in ("title","body"):
            old,new=a[field],b[field]
            if old==new:continue
            issue(i,"review-copy",field=field)
            x=old if isinstance(old,str) else "\n".join(old)
            y=new if isinstance(new,str) else "\n".join(new)
            if not x or not y:
                issue(i,"empty" if not y else "unsupported")
            else:
                details=list(copycheck.check([dict(before=x,after=y)],strict=True))
                if details:issue(i,"meaning",details=details)
        old,new=a.get("action"),b.get("action")
        if new and (not new.get("visible",True) or copycheck.EDGE.search(new["label"].strip())):
            issue(i,"action-presentation")
        if not old and new:issue(i,"unexpected-action")
        if old and not new:issue(i,"missing-action")
        if old and new and (old["label"],old["target"])!=(new["label"],new["target"]):
            issue(i,"action-changed")
    for i in sorted(observed.keys()-expected.keys()):issue(i,"unexpected")
    return issues


def get_page(file):
    data=load(file)
    page=data.get("page",data)
    if not isinstance(page,dict) or page.get("version")!="4.0" or not isinstance(page.get("copy"),dict):
        raise ValueError("Нужен JSON от design.py plan с полем page или --page-only.")
    snapshot(page["copy"])
    return page


def cases(query=""):
    rows=json.loads((Path(__file__).resolve().parents[1]/"references"/"situations.json").read_text(encoding="utf-8"))
    if not query:return rows
    words=set(re.findall(r"\w{3,}",norm(query)))
    def score(r):
        if query in (r["id"],r["kit"],r["family"]):return 100
        terms=set(re.findall(r"\w{3,}",norm(" ".join([r["name"],r["task"],r["error"]]))))
        return len(terms&words)
    return [r for r in sorted(rows,key=lambda r:-score(r)) if score(r)][:5]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="cmd",required=True)
    for cmd in ("check","copy","cases"):
        c=commands.add_parser(cmd)
        if cmd=="cases":c.add_argument("query",nargs="?",default="")
        else:c.add_argument("file",type=Path)
        if cmd=="check":c.add_argument("actual",type=Path)
    a=p.parse_args()
    try:
        if a.cmd=="cases":
            result=cases(a.query)
        else:
            page=get_page(a.file)
            if a.cmd=="copy":result=page["copy"]
            else:
                issues=check(page["copy"],load(a.actual))
                result=dict(matches=not issues,issues=issues,editorialReview=page.get("issues",[]),canPublish=False)
        print(json.dumps(result,ensure_ascii=False,indent=2))
        return int(a.cmd=="check" and bool(issues))
    except (OSError,ValueError,RecursionError) as exc:p.error(str(exc))


if __name__=="__main__":sys.exit(main())
