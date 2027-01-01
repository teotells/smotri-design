#!/bin/bash
# Optional. Creates only a NEW PRIVATE github.com repository.
set -euo pipefail
umask 077
unset CDPATH GIT_DIR GIT_WORK_TREE GIT_INDEX_FILE GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES GIT_COMMON_DIR GIT_NAMESPACE
export GH_HOST=github.com
fail() { printf '%s\n' "$*" >&2; exit 1; }
[ "$#" -le 1 ] || fail 'Вызови bash publish-github.sh или bash publish-github.sh --dry-run'
mode=${1:-publish}
case "$mode" in
  publish|--dry-run) ;;
  *) fail 'Вызови bash publish-github.sh или bash publish-github.sh --dry-run' ;;
esac
base=$(cd -P "$(dirname "$0")" && pwd -P)
cd "$base"
[ -f SHA256SUMS ] && [ ! -L SHA256SUMS ] || fail 'Нет списка контрольных сумм.'
stage=$(mktemp -d "${TMPDIR:-/tmp}/smotri-github.XXXXXXXX")
trap 'rm -rf "$stage"' EXIT
trap 'exit 130' HUP INT TERM
for dir in evaluation skills skills/smotri-design skills/smotri-design/agents skills/smotri-design/references skills/smotri-design/scripts; do
  [ -d "$dir" ] && [ ! -L "$dir" ] || fail "Не найдена папка $dir или обнаружена ссылка"
  mkdir -p "$stage/$dir"
done
skill=skills/smotri-design
for path in PLAN-7.0.md test-70.py test-eye.js evaluation/diagnose.py evaluation/fieldcheck.py evaluation/holdout.json evaluation/measure.py evaluation/migration.tsv evaluation/open-results.json evaluation/open_set.py PLAN-4.1-6.5.md compare-plans.py test-65.py test-practice.js README.md cover.svg .gitignore install.sh mac-test.sh test-smotri.py test-direction.py test-exhibit.js PLAN-2.5.md PLAN-3-4.md test-brief.py test-content.py smotri_bench.py publish-github.sh atlas.html SHA256SUMS \
  "$skill/SKILL.md" "$skill/agents/openai.yaml" \
  "$skill/scripts/atlas.py" "$skill/scripts/studio.py" \
  "$skill/references/atlas.json" "$skill/references/art-direction.md" "$skill/references/product-design.md" \
  "$skill/references/calibration.md" "$skill/references/index.md" "$skill/references/review.md" "$skill/scripts/design.py" "$skill/scripts/probe.js" "$skill/references/collection.json" "$skill/references/anchors.json" "$skill/references/styles.json" "$skill/references/kits.json" "$skill/references/studies.json" "$skill/references/screens.json" "$skill/references/catalog-notes.json" "$skill/references/gallery.html" "$skill/scripts/gallery.py" "$skill/references/web.md" "$skill/references/production.md" "$skill/references/evidence.md" "$skill/references/perception.md" "$skill/references/humanizer.md" "$skill/references/humanizer-LICENSE.txt" "$skill/scripts/copycheck.py" "$skill/references/books.json" "$skill/references/reading.md" "$skill/references/figma.md" "$skill/scripts/handoff.py" "$skill/scripts/crop.py" "$skill/references/compare.html" "$skill/references/changes.md" "$skill/scripts/motion.py" "$skill/scripts/motion-probe.js" "$skill/references/motion.json" "$skill/references/movement.html" "$skill/references/motion.md" "$skill/references/motion-react.md" "$skill/references/motion-react.tsx" "$skill/references/motion-react.css" "$skill/references/motion-pairs.md" "$skill/references/motion-direction.md" "$skill/scripts/direction.py" "$skill/references/compositions.tsv" "$skill/references/contrasts.json" "$skill/references/workshop.json" "$skill/references/direction.md" "$skill/references/exhibit.html" "$skill/scripts/brief.py" "$skill/scripts/frames.py" "$skill/scripts/research.py" "$skill/references/brief.md" "$skill/scripts/editorial.py" "$skill/scripts/content.py" "$skill/references/content.md" "$skill/references/content-tools.md" "$skill/references/content-examples.md" "$skill/references/sample-brief.json" "$skill/references/situations.json" "$skill/references/commands.md" "$skill/references/benchmarks.json" "$skill/references/blind.html" "$skill/references/craft.tsv" "$skill/references/eye.md" "$skill/references/pairs.html" "$skill/references/pairs.tsv" "$skill/references/sample-brand.json" "$skill/references/sequences.tsv" "$skill/references/sources.tsv" "$skill/references/tools-65.md" "$skill/references/transfer.json" "$skill/scripts/blind.py" "$skill/scripts/brand.py" "$skill/scripts/clip_setup.py" "$skill/scripts/craft.py" "$skill/scripts/curation.py" "$skill/scripts/focus.py" "$skill/scripts/lab.py" "$skill/scripts/memory.py" "$skill/scripts/observe.js" "$skill/scripts/review.py" "$skill/scripts/vision.py" "$skill/references/decisions.tsv" "$skill/references/fieldwork.json" "$skill/references/eye7.md" "$skill/references/exam7.md" "$skill/references/tools-70.md" "$skill/references/practice7.html" "$skill/references/judgement.html" "$skill/references/fieldbook.html" "$skill/references/topay7.json" "$skill/scripts/capture.js" "$skill/scripts/decide.py" "$skill/scripts/exam.py" "$skill/scripts/fieldwork.py" "$skill/scripts/sketch.py" "$skill/scripts/taste.py"; do
  [ -s "$path" ] && [ ! -L "$path" ] || fail "Не найден файл $path или обнаружена ссылка"
  cp "$path" "$stage/$path"
done
cd "$stage"
command -v shasum >/dev/null || fail 'Для проверки нужен shasum.'
shasum -a 256 -c SHA256SUMS || fail 'Поставка изменена. Возьми исходную копию.'
if [ "$mode" = --dry-run ]; then
  printf '%s\n' 'Состав проверен. Файлы выше и SHA256SUMS готовы. Сетевых запросов не было.'
  exit 0
fi
command -v git >/dev/null && git --version >/dev/null || fail 'Для публикации нужен Git.'
command -v gh >/dev/null || fail 'Для публикации установи GitHub CLI с https://cli.github.com/ и повтори команду.'
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  gh auth login --hostname github.com --git-protocol https --web
fi
owner=$(gh api user --jq .login)
case "$owner" in ''|*[!A-Za-z0-9-]*) fail 'Не удалось определить личный аккаунт GitHub.' ;; esac
repo="$owner/smotri-design"
if gh repo view "$repo" >/dev/null 2>&1; then
  fail "https://github.com/$repo уже существует. Файлы в нём не изменены."
fi
printf 'Будет создан приватный репозиторий https://github.com/%s\n' "$repo"
printf 'Проверь аккаунт. Для публикации напечатай его логин и нажми Enter. Для отмены нажми Enter.\n'
IFS= read -r confirmed
[ "$confirmed" = "$owner" ] || fail 'Публикация отменена.'
git init -q
git symbolic-ref HEAD refs/heads/main
git add -f -- .
git -c user.name='Smotri Design' -c user.email="$owner@users.noreply.github.com" -c commit.gpgSign=false commit -qm 'Smotri Design for Codex'
gh repo create "$repo" --private --source=. --remote=origin --push --description 'Смотри дизайн — арт-дирекция и проектирование интерфейсов в Codex'
[ "$(gh repo view "$repo" --json visibility --jq .visibility)" = PRIVATE ] || fail "Проверь права доступа на https://github.com/$repo"
[ "$(gh api "repos/$repo/commits/main" --jq .sha)" = "$(git rev-parse HEAD)" ] || fail "Проверь содержимое https://github.com/$repo"
printf 'Готово. Приватный репозиторий https://github.com/%s\n' "$repo"
printf '%s\n' 'Для доступа по ссылке добавь друга в Collaborators. Архив можно передать напрямую.'
