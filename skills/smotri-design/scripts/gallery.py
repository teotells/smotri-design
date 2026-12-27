#!/usr/bin/env python3
"""Build a self-contained Smotri Design reading album. Previews are opt-in. No network calls."""
from pathlib import Path
import argparse
import json
import sys

ROOT = Path(__file__).resolve().parents[1] / "references"


def render(online=False):
    def get(key):
        return json.loads((ROOT / (key + ".json")).read_text(encoding="utf-8"))

    content = get("collection")
    for key in ("studies", "screens", "kits", "styles", "anchors", "books"):
        content[key] = get(key)
    content["catalogNotes"] = get("catalog-notes")
    content["mode"] = "online" if online else "text"
    template = (ROOT / "gallery.html").read_text(encoding="utf-8")
    marker = '<script src="library.js"></script>'
    if template.count(marker) != 1:
        raise ValueError("Проверь версию шаблона.")
    payload = json.dumps(content, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    if online:
        template = template.replace("img-src 'self' file: data:", "img-src https: data:")
    return template.replace(marker, "<script>window.SMOTR=" + payload + ";</script>")


def main():
    parser = argparse.ArgumentParser(description="Собрать локальный HTML-альбом по данным установленного скилла")
    parser.add_argument("output", type=Path, help="Путь к новому файлу .html")
    parser.add_argument("--online", action="store_true", help="Браузер сможет загружать видимые иллюстрации по исходным HTTPS-ссылкам")
    args = parser.parse_args()
    if args.output.suffix.lower() != ".html":
        parser.error("Нужен путь с расширением .html.")
    try:
        page = render(args.online)
        with args.output.open("x", encoding="utf-8") as target:
            target.write(page)
    except FileExistsError:
        parser.error("Файл уже существует. Выбери другое имя.")
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(args.output.resolve())


if __name__ == "__main__":
    main()
