#!/usr/bin/env python3
"""Check a visible subject against a rectangular cover crop and optional text area. No image access."""
import argparse
import json
import math
import re


def size(s):
    m = re.fullmatch(r"([1-9][0-9]{0,5})[xX×]([1-9][0-9]{0,5})", s)
    if not m:
        raise argparse.ArgumentTypeError("Укажи ширину и высоту в пикселях, например 1600x1000.")
    return tuple(map(int, m.groups()))


def rect(a):
    return all(math.isfinite(v) for v in a) and all(0 <= a[i] < a[i+2] <= 100 for i in (0,1))


def project(source, target, subject, position, padding, text=None):
    scale = max(target[i] / source[i] for i in (0,1))
    full = [d * scale for d in source]
    over = [max(0.0, full[i]-target[i]) for i in (0,1)]
    axis = int(over[1] > over[0])
    other = 1-axis
    box = [v * full[i%2]/100 for i,v in enumerate(subject)]
    mask = [v * target[i%2]/100 for i,v in enumerate(text)] if text else None
    eps = 1e-7

    def bounds(i):
        return (max(0.0, box[i+2] + padding - target[i]), min(over[i], box[i] - padding))

    def split(x, i):
        return mask is not None and (box[i+2]-x+padding <= mask[i]+eps or
                                     box[i]-x-padding >= mask[i+2]-eps)

    def inspect(pos):
        shift = [over[i] * pos[i]/100 for i in (0,1)]
        visible = [box[i] - shift[i%2] for i in range(4)]
        fits = all(visible[i]>=padding-eps and visible[i+2]<=target[i]-padding+eps for i in (0,1))
        collision = mask is not None and not any(split(shift[i],i) for i in (0,1))
        return dict(subject_px=[round(x,3) for x in visible], in_frame=fits, text_conflict=collision,
                    ok=fits and not collision)

    current = inspect(position)
    lo,hi = bounds(axis)
    a,b = bounds(other)
    intervals = [(lo,hi)] if a<=b+eps else []
    if intervals and mask is not None and not split(0,other):
        intervals=[(lo, min(hi,box[axis]-mask[axis+2]-padding)),
                   (max(lo,box[axis+2]+padding-mask[axis]),hi)]
    prefer = over[axis] * position[axis]/100
    valid = [(l,h) for l,h in intervals if l<=h+eps]
    recommended = None
    if current["ok"]:
        recommended = list(position)
    elif valid and over[axis] > eps:
        shift = min((max(l,min(prefer,h)) for l,h in valid), key=lambda x:abs(x-prefer))
        recommended = list(position)
        recommended[axis] = min(100,max(0,100*shift/over[axis]))
        if not inspect(recommended)["ok"]:
            recommended = None
    return dict(target=list(target), scale=round(scale,5), position=list(position), **current,
                suggested_position=recommended, art_direction=recommended is None)


def main():
    p = argparse.ArgumentParser(description="Проверка кадра с object-fit cover. Координаты задаются в процентах.")
    p.add_argument("source", type=size)
    p.add_argument("targets", type=size, nargs="+")
    p.add_argument("--subject", type=float, nargs=4, required=True, metavar=("X1","Y1","X2","Y2"),
                   help="Левая, верхняя, правая и нижняя границы объекта в исходнике")
    p.add_argument("--text", type=float, nargs=4, metavar=("X1","Y1","X2","Y2"),help="Границы текста в целевом блоке")
    p.add_argument("--position", type=float, nargs=2, default=(50,50), help="Текущее object-position")
    p.add_argument("--padding", type=float, default=0, help="Запас от краёв и текста в CSS-пикселях")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if not rect(a.subject) or (a.text and not rect(a.text)):
        p.error("Нужен прямоугольник в пределах 0–100 с растущими координатами.")
    if not all(0 <= v <= 100 for v in a.position) or not (math.isfinite(a.padding) and a.padding >= 0):
        p.error("Позиция должна быть в пределах 0–100, запас неотрицательным.")
    result = [project(a.source,t,a.subject,a.position,a.padding,a.text) for t in a.targets]
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        for item in result:
            w,h = item["target"]
            proposed = item["suggested_position"]
            status = []
            if not item["in_frame"]:
                status.append("объект за границей безопасной зоны")
            if item["text_conflict"]:
                status.append("пересечение с зоной текста")
            advice = ("измени композицию или область текста" if proposed is None else
                      "проверь object-position " + " ".join(f"{v:.10g}%" for v in proposed))
            print(f"{w}×{h}", "—", ", ".join(status) or "в пределах", "—", advice)
    # A conflict is a valid measurement. Callers can inspect ok and art_direction independently.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
