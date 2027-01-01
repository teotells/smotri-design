#!/bin/bash
# Smotri Design for Codex. Offline, per-user installer. Compatible with macOS Bash 3.2.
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
base=${SMOTRI_SKILLS_DIR:-${SMOTR_SKILLS_DIR:-"$home/.agents/skills"}}
base=${base%/}
target="$base/smotri-design"
legacy="$base/smotr-design"
support="$home/Library/Application Support/Smotri Design"
backups="$support/Backups"
lock="$support/.install-lock"
here=$(cd -P "$(dirname "$0")" && pwd -P)
src="$here/skills/smotri-design"
marker=.smotri-install-v1
legacy_marker=.smotr-install-v1
signature='smotri-design managed installation v1'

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
  [ -f "$1/SKILL.md" ] && awk -v name="${2:-smotri-design}" -v quote="'" '
    NR==1 { if ($0 != "---") exit 1; next }
    /^---[[:space:]]*$/ { closed=1; exit }
    /^name:[[:space:]]*/ {
      value=$0; sub(/^name:[[:space:]]*/, "", value); sub(/[[:space:]]+$/, "", value)
      if (value==name || value=="\"" name "\"" || value==quote name quote) found++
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
# Migrate only marked installations. Leave other directories untouched.
has_legacy() {
  [ -d "$legacy" ] && [ ! -L "$legacy" ] && [ -f "$legacy/$legacy_marker" ] && [ ! -L "$legacy/$legacy_marker" ] || return 1
  printf '%s\n' 'smotr-design managed installation v1' | cmp -s - "$legacy/$legacy_marker" || return 1
  ordinary_tree "$legacy"
  has_name "$legacy" smotr-design || fail "Имя прежнего скилла изменено. Папка сохранена. $legacy"
  case "$here/" in "$legacy/"*) fail 'Положи поставку отдельно от прежней установки.' ;; esac
  return 0
}
source_ok() {
  [ ! -L "$here/skills" ] || fail 'Папка skills является ссылкой.'
  ordinary_tree "$src"
  [ ! -e "$src/$marker" ] || fail 'В поставке обнаружена служебная метка прежней установки.'
  has_name "$src" || fail 'В поставке отсутствует SKILL.md с именем smotri-design.'
  local part
  for part in agents/openai.yaml references/atlas.json references/art-direction.md references/product-design.md references/index.md references/review.md references/calibration.md scripts/atlas.py scripts/studio.py scripts/design.py scripts/probe.js references/collection.json references/anchors.json references/styles.json references/kits.json references/studies.json references/screens.json references/catalog-notes.json references/gallery.html scripts/gallery.py references/web.md references/production.md references/evidence.md references/perception.md references/humanizer.md references/humanizer-LICENSE.txt scripts/copycheck.py references/books.json references/reading.md references/figma.md scripts/handoff.py scripts/crop.py references/compare.html references/changes.md scripts/motion.py scripts/motion-probe.js references/motion.json references/movement.html references/motion.md references/motion-react.md references/motion-react.tsx references/motion-react.css references/motion-pairs.md references/motion-direction.md scripts/direction.py references/compositions.tsv references/contrasts.json references/workshop.json references/direction.md references/exhibit.html scripts/brief.py scripts/frames.py scripts/research.py references/brief.md scripts/editorial.py scripts/content.py references/content.md references/content-tools.md references/content-examples.md references/sample-brief.json references/situations.json references/commands.md references/benchmarks.json references/blind.html references/craft.tsv references/eye.md references/pairs.html references/pairs.tsv references/sample-brand.json references/sequences.tsv references/sources.tsv references/tools-65.md references/transfer.json scripts/blind.py scripts/brand.py scripts/clip_setup.py scripts/craft.py scripts/curation.py scripts/focus.py scripts/lab.py scripts/memory.py scripts/observe.js scripts/review.py scripts/vision.py references/decisions.tsv references/fieldwork.json references/eye7.md references/exam7.md references/tools-70.md references/practice7.html references/judgement.html references/fieldbook.html references/topay7.json scripts/capture.js scripts/decide.py scripts/exam.py scripts/fieldwork.py scripts/sketch.py scripts/taste.py; do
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
  if has_legacy; then fail 'Обнаружена прежняя установка. Запусти bash install.sh для переноса в резервную папку.'; fi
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
old_backup=
in_flight=0
cleanup() {
  local status=$?
  trap - EXIT HUP INT TERM
  set +e
  if [ "$in_flight" = 1 ] && [ -d "$previous" ] && [ ! -e "$target" ] && [ ! -L "$target" ]; then
    mv "$previous" "$target" || printf 'Старая версия сохранена в %s\n' "$previous" >&2
  fi
  if [ "$in_flight" = 1 ] && [ -d "$old_backup" ] && [ ! -e "$legacy" ] && [ ! -L "$legacy" ]; then
    mv "$old_backup" "$legacy" || printf 'Прежняя установка сохранена в %s\n' "$old_backup" >&2
  fi
  if [ -n "$stage" ]; then rm -rf "$stage"; fi
  rmdir "$lock" 2>/dev/null
  exit "$status"
}
trap cleanup EXIT
trap 'exit 130' HUP INT TERM
safe_path "$target"
migrate=0
if [ "$mode" = install ] && has_legacy; then
  [ ! -e "$home/Library/Application Support/Smotr Design/.install-lock" ] || fail 'Занят установщик предыдущей версии.'
  migrate=1
fi
if [ -d "$target" ]; then
  managed
  if [ "$mode" = install ] && [ "$migrate" = 0 ] && same_release; then
    printf 'Эта версия уже установлена.\n%s\n' "$target"
    exit 0
  fi
fi
if [ "$mode" = install ]; then
  mkdir -p "$base"
  stage=$(mktemp -d "$support/.staging.XXXXXXXX")
  cp -R -P "$src" "$stage/smotri-design"
  ordinary_tree "$stage/smotri-design"
  diff -q -r "$src" "$stage/smotri-design" >/dev/null || fail 'Проверка копии не пройдена.'
  printf '%s\n' "$signature" > "$stage/smotri-design/$marker"
fi
if [ "$migrate" = 1 ]; then
  mkdir -p "$backups"
  old_backup=$(mktemp -d "$backups/$(date +%Y%m%d-%H%M%S).XXXXXXXX")/smotr-design
  in_flight=1
  mv "$legacy" "$old_backup"
  printf 'Прежний скилл со всеми правками сохранён в %s\n' "$old_backup"
fi
if [ -d "$target" ]; then
  mkdir -p "$backups"
  archive=$(mktemp -d "$backups/$(date +%Y%m%d-%H%M%S).XXXXXXXX")
  previous="$archive/smotri-design"
  if [ "$mode" = install ]; then in_flight=1; fi
  mv "$target" "$previous"
  printf 'Предыдущая папка со всеми правками сохранена в %s\n' "$previous"
fi
if [ "$mode" = --remove ]; then
  printf 'Скилл убран из каталога Codex.\n'
  exit 0
fi
[ ! -e "$target" ] && [ ! -L "$target" ] || fail "Каталог назначения занят. $target"
mv "$stage/smotri-design" "$target"
in_flight=0
printf 'Готово. Скилл «Смотри дизайн» установлен в %s\n' "$target"
printf '%s\n' 'В новом чате Codex вызови $smotri-design и опиши задачу.'
