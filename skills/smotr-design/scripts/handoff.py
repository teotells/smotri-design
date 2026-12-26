#!/usr/bin/env python3
"""Compare the exact Figma scope with a recorded decision. Offline, read-only. Cannot grant consent."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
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
    digest = sha256(json.dumps(manifest, sort_keys=True, ensure_ascii=False, allow_nan=False,
                               separators=(",", ":")).encode("utf-8")).hexdigest()
    return {"digest": digest, "version": manifest["version"], "scope": manifest["scope"],
            "frames": urls, "state": "awaiting_approval", "canImplement": False}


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


def main():
    parser = argparse.ArgumentParser(description="Сверка макетов Figma с зафиксированной приёмкой. Не создаёт согласие.")
    sub = parser.add_subparsers(dest="command", required=True)
    for cmd in ("review", "check"):
        p = sub.add_parser(cmd)
        p.add_argument("manifest")
        if cmd == "check":
            p.add_argument("decision")
    args = parser.parse_args()
    try:
        data = load(args.manifest)
        result = review(data) if args.command == "review" else check(data, load(args.decision))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return int(args.command == "check" and not result["canImplement"])


if __name__ == "__main__":
    sys.exit(main())
