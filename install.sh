#!/bin/sh
# Install only the locally built or bundled executable. Never modify shell startup files.
set -eu
cd "$(dirname "$0")"
case "$#" in
  0) skill=no ;;
  1) if [ "$1" != --codex ]; then echo "Usage: ./install.sh [--codex]" >&2; exit 2; fi; skill=yes ;;
  *) echo "Usage: ./install.sh [--codex]" >&2; exit 2 ;;
esac
prefix=${PREFIX:-"$HOME/.local"}
skills=${CODEX_HOME:-"$HOME/.codex"}/skills
target=$prefix/bin/convert.sh
case "$prefix" in /*) ;; *) echo "Use an absolute PREFIX" >&2; exit 2 ;; esac
if [ ! -x dist/convert.sh ]; then echo "Missing executable. Build with ./scripts/build.sh first." >&2; exit 1; fi
if [ -e "$target" ] || [ -L "$target" ]; then
  echo "Existing path left untouched: $target" >&2; exit 1
fi
if [ "$skill" = yes ]; then
  case "$skills" in /*) ;; *) echo "Use an absolute CODEX_HOME" >&2; exit 2 ;; esac
  if [ -e "$skills/convert-sh" ] || [ -L "$skills/convert-sh" ]; then
    echo "Existing skill left untouched: $skills/convert-sh" >&2; exit 1
  fi
fi
dist/convert.sh doctor
mkdir -p "$prefix/bin"
stage=$(mktemp -d "$prefix/bin/.convert-sh.XXXXXXXX")
trap 'rm -f "$stage/convert.sh"; rmdir "$stage"' EXIT
install -m 755 dist/convert.sh "$stage/convert.sh"
ln "$stage/convert.sh" "$target"
printf 'Installed %s\n' "$target"
if [ "$skill" = yes ]; then
  mkdir -p "$skills"
  mkdir "$skills/convert-sh"
  cp -R skills/convert-sh/SKILL.md skills/convert-sh/agents "$skills/convert-sh/"
  mkdir "$skills/convert-sh/bin"
  ln -s "$target" "$skills/convert-sh/bin/convert.sh"
  printf 'Installed %s\n' "$skills/convert-sh"
fi
