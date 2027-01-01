#!/usr/bin/env python3
"""Extract traceable passages from explicitly supplied local material, never fetch URLs."""
from argparse import ArgumentParser
from html.parser import HTMLParser
import json
from pathlib import Path
import re

BLOCK=set("h1 h2 h3 h4 h5 h6 p dt dd li blockquote tr div section main article summary figcaption br".split())
SKIP=set("script style noscript template head svg canvas iframe nav".split())
VOID=set("area base br col embed hr img input link meta param source track wbr".split())


class Extractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.hidden=[]
        self.text=[]
        self.passages=[]
        self.heading=""

    def flush(self):
        text=" ".join("".join(self.text).split())
        self.text.clear()
        if text:self.passages.append((self.heading,text))

    def handle_starttag(self,tag,attrs):
        if tag in VOID:
            if tag=="br":self.flush()
            return
        attrs=dict(attrs)
        if self.hidden or tag in SKIP or "hidden" in attrs or attrs.get("aria-hidden")=="true":
            self.hidden.append(tag)
            return
        if tag in BLOCK:self.flush()
        if tag in ("td","th"):self.text.append(" ")

    def handle_endtag(self,tag):
        if self.hidden:
            if self.hidden[-1]==tag:self.hidden.pop()
            return
        if tag in BLOCK:
            self.flush()
            if re.fullmatch(r"h[1-6]",tag) and self.passages:self.heading=self.passages[-1][1]

    def handle_data(self,data):
        if not self.hidden:self.text.append(data)


def passages(path):
    if not path.is_file() or path.stat().st_size>2_000_000:
        raise ValueError("Нужен локальный файл UTF-8 до 2 МБ.")
    text=path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() in (".html",".htm") or re.match(r"\s*<(?:html|!doctype|main|article|h1|body|div|section|p)\b",text,re.I):
        p=Extractor()
        p.feed(text)
        p.close()
        p.flush()
        return p.passages
    result=[]
    h=""
    for line in text.splitlines():
        line=" ".join(line.split())
        if line.startswith("#"):h=line.lstrip("# ")
        if line:result.append((h,line))
    return result


def scan(path,query="",limit=12,checked=None,region=None):
    if checked:
        from datetime import date
        date.fromisoformat(checked)
    if region is not None and not 0<len(region.strip())<=160:raise ValueError("Проверь область.")

    words=set(re.findall(r"\w{3,}",query.casefold()))
    pool={}
    for i,(section,text) in enumerate(passages(path),1):
        if text in pool:continue
        terms=set(re.findall(r"\w{3,}",(text+" "+section).casefold()))
        shared=sorted(words & terms)
        risk=bool(re.search(r"\b(?:пока|нельзя|только|отключен\w*|зависит|кроме|ограничен\w*|недоступ\w*|не|unavailable|only|disabled)\b",text,re.I))
        pool[text]=dict(paragraph=i,section=section,quote=text,matches=shared,condition=risk)
    # Reserve space for limitations even if a promotional heading matches more words.
    rows=sorted(pool.values(),key=lambda r:(-len(r["matches"]),not r["condition"],r["paragraph"]))
    limits=sorted((r for r in rows if r["condition"]),
                  key=lambda r:not re.search(r"отключ|недоступ|закрыт|запрещ|unavailable|disabled",r["quote"],re.I))[:min(3,limit//2)]
    selected=limits+[r for r in rows if r not in limits][:limit-len(limits)]
    return dict(file=path.name,checked=checked,region=region,passages=sorted(selected,key=lambda v:v["paragraph"]),total=len(rows),
                omitted=len(rows)-len(selected),note="Фрагменты для чтения. Сверь актуальность, видимость, контекст и право на публикацию.")


def main():
    p=ArgumentParser(description=__doc__)
    p.add_argument("file",type=Path,nargs="+")
    p.add_argument("--query",default="")
    p.add_argument("--limit",type=int,default=12)
    p.add_argument("--checked",help="Дата сверки YYYY-MM-DD")
    p.add_argument("--region",help="Название экрана и области")
    a=p.parse_args()
    if not 1<=a.limit<=500:p.error("От 1 до 500 фрагментов на файл.")
    try:print(json.dumps([scan(f,a.query,a.limit,a.checked,a.region) for f in a.file],ensure_ascii=False,indent=2))
    except (ValueError,OSError) as e:p.error(str(e))


if __name__=="__main__":main()
