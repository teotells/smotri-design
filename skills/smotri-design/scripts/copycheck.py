#!/usr/bin/env python3
"""Offline, read-only comparison of copy invariants. Editorial meaning still needs review."""
from collections import Counter
from pathlib import Path
import argparse
import json
import re
import sys

# Match identifiers before numbers to preserve opaque tokens as units.
PART = re.compile(
    r'https?://[^\s<>"»]+|\{\{[^{}]+\}\}|\{[^{}\n]+\}|%(?:\d+\$)?[sdif]|'
    r'`[^`\n]+`|(?:[−+-]?\d{1,3}(?:[ \xa0\u202f]\d{3})+|[−+-]?\d+)(?:[.,:/-]\d+)*|'
    r'[₽$€£¥₸₴₾₹%]|\b(?:USDT|USD|EUR|RUB|CNY|GBP|KZT|МБ|ГБ|КБ|мл|кг|км|мм|см|мс)\b'
)

ARROW = r"[\u2190-\u2199\u21aa\u2794\u279c\u279e\u27a1\u27f6\u2b08\u2b67\u203a\u2039\u276f\u276e]"
EDGE = re.compile(r"^(?:"+ARROW+r"|<-)|(?:"+ARROW+r"|->)[\ufe0e\ufe0f]?$")

def tokens(s):
    parts = Counter()
    for token in PART.findall(s):
        if token.startswith(("http://", "https://")):
            token = token.rstrip(".,!?)]")
        elif re.match(r"[−+-]?\d", token):
            token = "".join(token.split())
        parts[token] += 1
    return parts

# These are review signals, not a semantic proof. Compare labels only when stable.
QUALIFIERS = re.compile(r"\b(?:не|нет|нельзя|только|кроме|от|до|свыше|включительно|после|раньше|без|"
                        r"only|except|not|until|from|after|before|without)\b", re.I)
ROLE = re.compile(r"\b(?:администратор\w*|менеджер\w*|владел\w*|редактор\w*|гост[ьяию]|наблюдател\w*|"
                  r"покупател\w*|оператор\w*|admin|editor|viewer|owner|guest)\b",re.I)


def pairs(text):
    result={}
    for part in re.split(r"[,;.!?](?!\d)|\n|\s+(?:и|and)\s+", text.casefold()):
        digit=re.search(r"\d",part)
        if digit:
            label=" ".join(re.findall(r"[^\W\d_]+",QUALIFIERS.sub(" ",part[:digit.start()])))
            if label:
                result.setdefault(label, Counter()).update(tokens(part[digit.start():]))
    return result


def relations(a,b,strict=False):
    left,right=pairs(a),pairs(b)
    changes=["value:"+k for k in sorted(left.keys() & right.keys()) if left[k]!=right[k]]
    wa,wb=a.casefold(),b.casefold()
    if strict or Counter(re.findall(r"\w+",QUALIFIERS.sub("",wa)))==Counter(re.findall(r"\w+",QUALIFIERS.sub("",wb))):
        def bound(s):
            return Counter(re.findall(r"(?:\b(?:"+QUALIFIERS.pattern+r")\s+)(?:\w+|[−+-]?\d[\d.,]*)",s))
        if bound(wa)!=bound(wb):changes.append("condition")
    def rights(s):
        return Counter(" ".join(re.findall(r"\w+",p)) for p in re.split(r"[,;.!?\n]",s) if ROLE.search(p))
    if (strict or Counter(wa.split())==Counter(wb.split()) or
            len(ROLE.findall(wa))>1 and Counter(ROLE.findall(wa))==Counter(ROLE.findall(wb))) and rights(wa)!=rights(wb):
        changes.append("role")
    return changes


def check(blocks,strict=False):
    if not isinstance(blocks, list) or not blocks:
        raise ValueError("Ожидается непустой массив правок.")
    for i, obj in enumerate(blocks, 1):
        if not isinstance(obj, dict) or set(obj) - {"before","after","keep","control"} or not isinstance(obj.get("control",False),bool):
            raise ValueError(f"Блок {i}. Проверь поля.")
        a, b, keep = obj.get("before"), obj.get("after"), obj.get("keep", [])
        if (not all(isinstance(s,str) and s.strip() for s in (a,b))
            or not isinstance(keep,list) or not all(isinstance(x,str) and x.strip() and x in a for x in keep)):
            raise ValueError(f"Блок {i}. Нужны строки before, after и, при необходимости, список фрагментов исходника keep.")
        old, new = tokens(a), tokens(b)
        changed = [x for x in keep if a.count(x)!=b.count(x)]
        arrow = obj.get("control") and EDGE.search(b.strip())
        links=relations(a,b,strict)
        if old != new or changed or arrow or links:
            issue = dict(block=i, removed=list((old-new).elements()), added=list((new-old).elements()), changed=changed)
            if links:issue["review"]=links
            if arrow:
                issue["code"]="decorative-arrow"
            yield issue

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("file",nargs="?",default="-")
    p.add_argument("--strict",action="store_true",help="Подсветить и возможную смену условий или прав")
    args=p.parse_args()
    try:
        blocks=json.loads(sys.stdin.read() if args.file=="-" else Path(args.file).read_text(encoding="utf-8"))
        issues=list(check(blocks,args.strict))
    except (OSError, ValueError) as exc:
        p.error(str(exc))
    print(json.dumps({"blocks":len(blocks),"issues":issues},ensure_ascii=False,indent=2))
    return int(bool(issues))

if __name__=="__main__":
    sys.exit(main())
