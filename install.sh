#!/bin/bash
# Smotr Design for Codex. Offline, per-user installer. Compatible with macOS Bash 3.2.
set -euo pipefail
unset CDPATH
umask 077
PATH=/usr/bin:/bin:/usr/sbin:/sbin
export PATH

fail() { printf 'Ошибка. %s\n' "$*" >&2; exit 1; }
help_text() {
  printf '%s\n' 'bash install.sh             Установить или обновить с резервной копией' \
                'bash install.sh --check     Сравнить установку с этой поставкой' \
                'bash install.sh --remove    Убрать скилл в резервную папку'
}
[ "$#" -le 1 ] || { help_text >&2; exit 2; }
mode=${1:-install}
case "$mode" in
  install|--check|--remove) ;;
  --help|-h) help_text; exit 0 ;;
  *) help_text >&2; exit 2 ;;
esac

[ -n "${HOME:-}" ] && [ -d "$HOME" ] || fail 'Не найдена домашняя папка.'
home=${HOME%/}
case "$home" in /*) ;; *) fail 'Нужен абсолютный путь к домашней папке.' ;; esac
base=${SMOTR_SKILLS_DIR:-"$home/.agents/skills"}
base=${base%/}
target="$base/smotr-design"
support="$home/Library/Application Support/Smotr Design"
backups="$support/Backups"
lock="$support/.install-lock"
here=$(cd -P "$(dirname "$0")" && pwd -P)
src="$here/skills/smotr-design"
marker=.smotr-install-v1
signature='smotr-design managed installation v1'

# Reject unsafe path components, including dangling symbolic links.
safe_path() {
  local item="$1"
  case "$item/" in *'/../'*|*'/./'*|*'//'*) fail "Неоднозначный путь $item" ;; esac
  case "$item" in /*) ;; *) fail "Нужен абсолютный путь $item" ;; esac
  while [ "$item" != "$home" ] && [ -n "$item" ]; do
    [ ! -L "$item" ] || fail "Обнаружена символическая ссылка $item"
    [ ! -e "$item" ] || [ -d "$item" ] || fail "На месте папки найден файл $item"
    item=${item%/*}
  done
}
ordinary_tree() {
  local unsafe
  [ -d "$1" ] && [ ! -L "$1" ] || fail "Не найдена обычная папка $1"
  unsafe=$(find "$1" ! -type d ! -type f -print) || fail "Не удалось проверить $1"
  [ -z "$unsafe" ] || fail "В папке есть ссылки или специальные файлы. Изменений нет. $1"
}
has_name() {
  [ -f "$1/SKILL.md" ] && awk -v quote="'" '
    NR==1 { if ($0 != "---") exit 1; next }
    /^---[[:space:]]*$/ { closed=1; exit }
    /^name:[[:space:]]*/ {
      value=$0; sub(/^name:[[:space:]]*/, "", value); sub(/[[:space:]]+$/, "", value)
      if (value=="smotr-design" || value=="\"smotr-design\"" || value==quote "smotr-design" quote) found++
      names++
    }
    END { if (!closed || found!=1 || names!=1) exit 1 }
  ' "$1/SKILL.md"
}
managed() {
  ordinary_tree "$target"
  [ -f "$target/$marker" ] && printf '%s\n' "$signature" | cmp -s - "$target/$marker" && has_name "$target" ||
    fail "Папка не принадлежит этому установщику или имя изменено. Она сохранена без изменений. $target"
}
source_ok() {
  [ ! -L "$here/skills" ] || fail 'Папка skills является ссылкой.'
  ordinary_tree "$src"
  [ ! -e "$src/$marker" ] || fail 'В поставке обнаружена служебная метка прежней установки.'
  has_name "$src" || fail 'В поставке отсутствует SKILL.md с именем smotr-design.'
  local part
  for part in agents/openai.yaml references/atlas.json references/art-direction.md references/product-design.md references/index.md references/review.md references/calibration.md scripts/atlas.py scripts/studio.py scripts/design.py scripts/probe.js references/collection.json references/anchors.json references/styles.json references/kits.json references/studies.json references/screens.json references/catalog-notes.json references/gallery.html scripts/gallery.py references/web.md references/production.md references/evidence.md references/perception.md references/humanizer.md references/humanizer-LICENSE.txt scripts/copycheck.py references/books.json references/reading.md references/figma.md scripts/handoff.py scripts/crop.py references/compare.html references/changes.md; do
    [ -s "$src/$part" ] || fail "В поставке отсутствует или пуст файл $part"
  done
}
same_release() {
  diff -q -r -x "$marker" -x .DS_Store "$src" "$target" >/dev/null
}

safe_path "$target"
[ -n "$base" ] || fail 'Нельзя установить скилл в корень файловой системы.'
case "$support/" in "$base/"*) fail 'Папка резервных копий попала в каталог скиллов.' ;; esac
case "$base/" in "$support/"*) fail 'Выбери каталог скиллов вне резервных копий.' ;; esac
case "$src/" in "$target/"*) fail 'Положи поставку отдельно от установленной версии.' ;; esac
case "$target/" in "$src/"*) fail 'Папка установки находится внутри поставки.' ;; esac

if [ "$mode" != --remove ]; then source_ok; fi
if [ "$mode" = --check ]; then
  [ -d "$target" ] || fail "Скилл пока не установлен в $target"
  managed
  same_release || fail 'Файлы отличаются от этой поставки. Возможны локальные правки или другая версия.'
  printf 'Проверка пройдена. Файлы совпадают с поставкой.\n%s\n' "$target"
  exit 0
fi
if [ "$mode" = --remove ] && [ ! -d "$target" ]; then
  printf 'Скилл уже отсутствует в %s\n' "$target"
  exit 0
fi

safe_path "$backups"
mkdir -p "$support"
mkdir "$lock" 2>/dev/null || fail "Установка уже выполняется или папка блокировки занята. $lock"
stage=
previous=
in_flight=0
cleanup() {
  local status=$?
  trap - EXIT HUP INT TERM
  set +e
  if [ "$in_flight" = 1 ] && [ -d "$previous" ] && [ ! -e "$target" ] && [ ! -L "$target" ]; then
    mv "$previous" "$target" || printf 'Старая версия сохранена в %s\n' "$previous" >&2
  fi
  if [ -n "$stage" ]; then rm -rf "$stage"; fi
  rmdir "$lock" 2>/dev/null
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
safe_path "$target"
if [ -d "$target" ]; then
  managed
  if [ "$mode" = install ] && same_release; then
    printf 'Эта версия уже установлена.\n%s\n' "$target"
    exit 0
  fi
fi
if [ "$mode" = install ]; then
  mkdir -p "$base"
  stage=$(mktemp -d "$support/.staging.XXXXXXXX")
  cp -R -P "$src" "$stage/smotr-design"
  ordinary_tree "$stage/smotr-design"
  diff -q -r "$src" "$stage/smotr-design" >/dev/null || fail 'Проверка копии не пройдена.'
  printf '%s\n' "$signature" > "$stage/smotr-design/$marker"
fi
if [ -d "$target" ]; then
  mkdir -p "$backups"
  archive=$(mktemp -d "$backups/$(date +%Y%m%d-%H%M%S).XXXXXXXX")
  previous="$archive/smotr-design"
  if [ "$mode" = install ]; then in_flight=1; fi
  mv "$target" "$previous"
  printf 'Предыдущая папка со всеми правками сохранена в %s\n' "$previous"
fi
if [ "$mode" = --remove ]; then
  printf 'Скилл убран из каталога Codex.\n'
  exit 0
fi
[ ! -e "$target" ] && [ ! -L "$target" ] || fail "Каталог назначения занят. $target"
mv "$stage/smotr-design" "$target"
in_flight=0
printf 'Готово. Скилл установлен в %s\n' "$target"
printf '%s\n' 'В новом чате Codex вызови $smotr-design и опиши задачу.'
