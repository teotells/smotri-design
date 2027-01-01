#!/bin/bash
# Only exercise the package installer inside an isolated temporary HOME.
set -euo pipefail
unset CDPATH SMOTR_SKILLS_DIR SMOTRI_SKILLS_DIR
umask 077
here=$(cd -P "$(dirname "$0")" && pwd -P)
input=${1:-}
installer="$here/mac-install.sh"
if [ ! -f "$installer" ]; then installer="$here/install.sh"; fi
if [ -z "$input" ] && [ -d "$here/skills/smotri-design" ]; then input="$here/skills/smotri-design"; fi
tmp_root=${TMPDIR:-$PWD}
tmp_root=${tmp_root%/}
[ -d "$tmp_root" ] || tmp_root=$PWD
scratch=$(mktemp -d "$tmp_root/smotri-test.XXXXXXXX")
trap 'rm -rf "$scratch"' EXIT
export HOME="$scratch/Дом с пробелами"
release="$scratch/Новая поставка"
source_dir="$release/skills/smotri-design"
mkdir -p "$HOME" "$release/skills"
cp "$installer" "$release/install.sh"
if [ -n "$input" ]; then
  [ ! -L "$input" ] && [ -d "$input" ] || exit 2
  cp -R -P "$input" "$source_dir"
else
  mkdir -p "$source_dir"/{agents,references,scripts}
  printf '%s\n' '---' 'name: smotri-design' '---' 'Temporary installer fixture' > "$source_dir/SKILL.md"
  printf '%s\n' 'fixture' > "$source_dir/agents/openai.yaml"
  printf '%s\n' '{}' > "$source_dir/references/atlas.json"
  for part in references/art-direction.md references/product-design.md references/index.md references/review.md references/calibration.md scripts/atlas.py scripts/studio.py scripts/design.py scripts/probe.js references/collection.json references/anchors.json references/styles.json references/kits.json references/studies.json references/screens.json references/catalog-notes.json references/gallery.html scripts/gallery.py references/web.md references/production.md references/evidence.md references/perception.md references/humanizer.md references/humanizer-LICENSE.txt scripts/copycheck.py references/books.json references/reading.md references/figma.md scripts/handoff.py scripts/crop.py references/compare.html references/changes.md scripts/motion.py scripts/motion-probe.js references/motion.json references/movement.html references/motion.md references/motion-react.md references/motion-react.tsx references/motion-react.css references/motion-pairs.md references/motion-direction.md scripts/direction.py references/compositions.tsv references/contrasts.json references/workshop.json references/direction.md references/exhibit.html scripts/brief.py scripts/frames.py scripts/research.py references/brief.md scripts/editorial.py scripts/content.py references/content.md references/content-tools.md references/content-examples.md references/sample-brief.json references/situations.json references/commands.md references/benchmarks.json references/blind.html references/craft.tsv references/eye.md references/pairs.html references/pairs.tsv references/sample-brand.json references/sequences.tsv references/sources.tsv references/tools-65.md references/transfer.json scripts/blind.py scripts/brand.py scripts/clip_setup.py scripts/craft.py scripts/curation.py scripts/focus.py scripts/lab.py scripts/memory.py scripts/observe.js scripts/review.py scripts/vision.py references/decisions.tsv references/fieldwork.json references/eye7.md references/exam7.md references/tools-70.md references/practice7.html references/judgement.html references/fieldbook.html references/topay7.json scripts/capture.js scripts/decide.py scripts/exam.py scripts/fieldwork.py scripts/sketch.py scripts/taste.py; do
    printf '%s\n' '# fixture' > "$source_dir/$part"
  done
fi
target="$HOME/.agents/skills/smotri-design"
support="$HOME/Library/Application Support/Smotri Design"
backups="$support/Backups"
# Free completed test fixtures between independent scenarios in our temporary HOME.
clear_test_backups() {
  case "$backups" in
    "$scratch"/*) rm -rf "$backups" ;;
    *) exit 1 ;;
  esac
}
invoke() { /bin/bash "$release/install.sh" "$@" >"$scratch/last.log" 2>&1; }
must_fail() { if invoke "$@"; then printf 'Unexpected success %s\n' "$*" >&2; exit 1; fi; }
invoke --help
must_fail --unexpected
must_fail --check
[ ! -e "$HOME/.agents" ]
invoke --remove
invoke
invoke --check
invoke
[ ! -e "$backups" ]
cmp "$target/SKILL.md" "$source_dir/SKILL.md"
printf 'Личные изменения\n' >> "$target/SKILL.md"
printf 'private\n' > "$target/my_notes.txt"
must_fail --check
printf 'Release 2\n' >> "$source_dir/SKILL.md"
invoke
invoke --check
[ ! -f "$target/my_notes.txt" ]
grep -q 'Личные изменения' "$backups"/*/smotri-design/SKILL.md
grep -q 'private' "$backups"/*/smotri-design/my_notes.txt
invoke
[ "$(find "$backups" -name SKILL.md | wc -l | tr -d ' ')" = 1 ]
mv "$source_dir/references/atlas.json" "$scratch/missing"
must_fail
[ -s "$target/references/atlas.json" ]
mv "$scratch/missing" "$source_dir/references/atlas.json"
ln -s "$source_dir/SKILL.md" "$source_dir/symbolic"
must_fail
rm "$source_dir/symbolic"
ln -s "$scratch/no-such-file" "$target/dangling"
must_fail
must_fail --remove
[ -L "$target/dangling" ]
rm "$target/dangling"
mkdir "$support/.install-lock"
must_fail --remove
rmdir "$support/.install-lock"
invoke --check
invoke --remove
[ ! -e "$target" ]
[ "$(find "$backups" -name SKILL.md | wc -l | tr -d ' ')" = 2 ]
invoke --remove
clear_test_backups
mkdir "$target"
cp "$source_dir/SKILL.md" "$target"
must_fail
must_fail --remove
cmp "$target/SKILL.md" "$source_dir/SKILL.md"
mv "$target" "$scratch/foreign"
ln -s "$scratch/foreign" "$target"
must_fail
must_fail --remove
[ -L "$target" ]
rm "$target"
mv "$HOME/.agents" "$scratch/alternate"
ln -s "$scratch/alternate" "$HOME/.agents"
must_fail
[ ! -e "$scratch/alternate/skills/smotri-design" ]
rm "$HOME/.agents"
export SMOTR_SKILLS_DIR="$HOME/Мои скиллы"
invoke
invoke --check
[ -d "$SMOTR_SKILLS_DIR/smotri-design" ]
invoke --remove
[ ! -e "$SMOTR_SKILLS_DIR/smotri-design" ]
clear_test_backups
# Verify both names, preservation of local edits and unmanaged directories.
export SMOTRI_SKILLS_DIR="$HOME/Переход"
target="$SMOTRI_SKILLS_DIR/smotri-design"
old="$SMOTRI_SKILLS_DIR/smotr-design"
legacy_fixture() {
  mkdir -p "$old"
  printf '%s\n' '---' 'name: smotr-design' '---' 'Имя до переноса' > "$old/SKILL.md"
  printf '%s\n' 'smotr-design managed installation v1' > "$old/.smotr-install-v1"
  printf '%s\n' 'Личные заметки' > "$old/my_notes.txt"
}
legacy_fixture
ln -s "$scratch/foreign" "$old/unsafe"
must_fail
[ -e "$old/my_notes.txt" ] && [ ! -e "$target" ] || exit 1
rm "$old/unsafe"
mkdir "$target"
must_fail
[ -e "$old/my_notes.txt" ]
rmdir "$target"
invoke
invoke --check
[ ! -e "$old" ]
[ -s "$target/.smotri-install-v1" ]
grep -q 'Личные заметки' "$backups"/*/smotr-design/my_notes.txt
legacy_fixture
must_fail --check
invoke
invoke --check
[ ! -e "$old" ]
[ "$(find "$backups" -name smotr-design -type d | wc -l | tr -d ' ')" = 2 ]
invoke --remove
clear_test_backups
legacy_fixture
rm "$old/.smotr-install-v1"
invoke
invoke --check
invoke --remove
[ -f "$old/my_notes.txt" ]
unset SMOTRI_SKILLS_DIR
export SMOTR_SKILLS_DIR="$HOME/Другие/../Тест"
must_fail
printf '%s\n' 'Smotri installer regression passed.'
