#!/usr/bin/env python3
"""Compare Figma layouts or check a scope against a recorded decision. Offline and read-only."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
from statistics import median
import sys


def load(path):
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError("Повтор ключа " + k)
            obj[k] = v
        return obj
    value = json.loads(Path(path).read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(value, dict):
        raise ValueError("Ожидается объект JSON.")
    return value


def string(obj, name):
    value = obj.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError("Не заполнено поле " + name)
    return value


def validate_motion(tracks, nodes):
    if not isinstance(tracks, list):
        raise ValueError("Для motion нужен список переходов.")
    for item in tracks:
        if not isinstance(item, dict):
            raise ValueError("Переход должен быть объектом.")
        for name in ("from", "to"):
            if string(item, name) not in nodes:
                raise ValueError("Переход выходит за предъявленный набор фреймов.")
        for name in ("trigger", "anchor", "change", "interrupt", "reduced"):
            string(item, name)
        if ("driver" in item) == ("durationMs" in item):
            raise ValueError("Укажи длительность durationMs или источник движения driver.")
        if "driver" in item:
            string(item, "driver")
        elif type(item["durationMs"]) is not int or item["durationMs"] < 0:
            raise ValueError("Для durationMs нужны целые миллисекунды от нуля.")


def review(manifest):
    key = string(manifest, "fileKey")
    if not re.fullmatch(r"[A-Za-z0-9_-]+", key):
        raise ValueError("Нужен ключ файла или ветки Figma Design.")
    for name in ("version", "scope", "behavior"):
        string(manifest, name)
    frames = manifest.get("frames")
    if not isinstance(frames, list) or not frames:
        raise ValueError("Не указаны фреймы.")
    urls = []
    for f in frames:
        if not isinstance(f, dict):
            raise ValueError("Неверное описание фрейма.")
        node = string(f, "nodeId")
        if not re.fullmatch(r"[0-9]+:[0-9]+", node):
            raise ValueError("Нужен ID фрейма из Figma.")
        string(f, "state")
        if type(f.get("width")) is not int or f["width"] < 1:
            raise ValueError("Укажи фактическую ширину фрейма.")
        href = "https://www.figma.com/design/" + key + "/?node-id=" + node.replace(":", "-")
        if href in urls:
            raise ValueError("Повтор фрейма " + node)
        urls.append(href)
    if "motion" in manifest:
        validate_motion(manifest["motion"], {f["nodeId"] for f in frames})
    digest = sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")).encode("utf-8")).hexdigest()
    result = {"digest": digest, "version": manifest["version"], "scope": manifest["scope"],
              "frames": urls, "state": "awaiting_approval", "canImplement": False}
    if "motion" in manifest:
        result["motion"] = manifest["motion"]
    return result


def check(manifest, decision):
    result = review(manifest)
    # Matching metadata is necessary here. The actual human decision must be checked in its source.
    if decision.get("decision") != "approved":
        return result
    for name in ("by", "source", "digest"):
        string(decision, name)
    if decision["digest"] != result["digest"]:
        result["state"] = "changed"
    else:
        result.update(state="matches_recorded_approval", canImplement=True)
    return result


def valid_size(size):
    return isinstance(size,(float,int)) and not isinstance(size,bool) and 0.001 <= size <= 1000000


def composition(frame):
    if not isinstance(frame,dict):
        raise ValueError("Передай объект для каждого фрейма.")
    width, height = frame.get("width"), frame.get("height")
    if not valid_size(width) or not valid_size(height):
        raise ValueError("Укажи ширину и видимую высоту фрейма.")
    roles = frame.get("roles")
    if not isinstance(roles,dict) or len(roles) < 3:
        raise ValueError("Сравни минимум три смысловые области на каждом экране.")
    areas = {}
    for role, rect in roles.items():
        if not role.strip() or not isinstance(rect,list) or len(rect)!=4:
            raise ValueError("Для каждой роли укажи [x, y, ширина, высота].")
        x,y,w,h = rect
        if not (valid_size(w) and valid_size(h) and all(type(v) in (float,int) and 0<=v<=1000000 for v in (x,y))
                and x+w<=width and y+h<=height):
            raise ValueError("Проверь видимые границы области "+role)
        areas[role]=(x/width,y/height,w/width,h/height)
    return areas


def overlap(a,b):
    x,y,w,h=a
    u,v,p,q=b
    area=max(0,min(x+w,u+p)-max(x,u))*max(0,min(y+h,v+q)-max(y,v))
    return area/(w*h+p*q-area)


def alignments(first, areas, roles):
    """Try one common translation, not independent alignment of every role."""
    for mirror in (False,True):
        rects = {k:(1-x-w if mirror else x,y,w,h) for k,(x,y,w,h) in areas.items() if k in first}
        yield mirror, (0,0), {k:overlap(first[k],rects[k]) for k in roles}
        offsets=[(x-u+(w-p)/2,y-v+(h-q)/2)
                 for (x,y,w,h),(u,v,p,q) in ((first[k],rects[k]) for k in roles)]
        dx,dy=map(median,zip(*offsets))
        if max(abs(dx),abs(dy)) < .01:
            continue
        common=sum(abs(x-dx)<=.02 and abs(y-dy)<=.02 for x,y in offsets)
        if common*4>=len(roles)*3:
            yield mirror, (dx,dy), {k:overlap(first[k],(x+dx,y+dy,w,h)) for k,(x,y,w,h) in rects.items()}


def coincident(value):
    return value >= .60 - 1e-12


def compare(manifest):
    """Warn on near-identical arrangements at the same width. No aesthetic score or consent."""
    frames=manifest.get("frames")
    if not isinstance(frames,list) or len(frames)<2:
        raise ValueError("Укажи как минимум две сравнимые концепции.")
    baseline={}
    comparisons=[]
    for f in frames:
        areas=composition(f)
        node=string(f,"nodeId")
        if node in baseline:
            raise ValueError("Повтор фрейма "+node)
        for earlier,(width,first) in baseline.items():
            if width!=f["width"]:
                continue
            roles=sorted(first.keys() & areas.keys())
            if len(roles)<3:
                raise ValueError("Укажи хотя бы три одинаковые роли в паре "+earlier+" и "+node)
            def rank(candidate):
                values=candidate[2].values()
                return sum(map(coincident,values)),sum(values)
            mirror,shift,best=max(alignments(first,areas,roles),key=rank)
            hits=[k for k in roles if coincident(best[k])]
            comparisons.append(dict(nodes=[earlier,node],width=width,mirrored=mirror,
                                    shift=[round(v,4) for v in shift],
                                    coincident=hits,overlap={k:round(v,3) for k,v in best.items()},
                                    flag="same-layout" if len(hits)*4>=len(roles)*3 else None))
        baseline[node]=(f["width"],areas)
    if len({n for pair in comparisons for n in pair["nodes"]})!=len(frames):
        raise ValueError("Для каждой ширины нужны хотя бы два разных варианта.")
    return {"comparisons":comparisons,"canImplement":False}


def main():
    parser = argparse.ArgumentParser(description="Сравнение композиций и сверка приёмки Figma. Не создаёт согласие.")
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd, help_text in (("review","Зафиксировать состав макета"),
                           ("check","Сверить с записанным решением"),
                           ("compare","Сопоставить смысловые области вариантов на одной ширине")):
        p = sub.add_parser(cmd,help=help_text)
        p.add_argument("manifest")
        if cmd == "check":
            p.add_argument("decision")
    args = parser.parse_args()
    try:
        data = load(args.manifest)
        if args.command == "check":
            result = check(data, load(args.decision))
        elif args.command == "compare":
            result = compare(data)
        else:
            result = review(data)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(args.command == "check" and not result["canImplement"])


if __name__ == "__main__":
    sys.exit(main())
