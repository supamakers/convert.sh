#!/bin/sh
# Install from a trusted extracted distribution, without editing shell profiles.
set -eu
usage() {
    echo 'Usage: ./install.sh [--codex] [--claude] [--skill-dir /absolute/skills]' >&2
}
codex=
claude=
custom=
while [ "$#" -gt 0 ]; do
    case "$1" in
        --codex)
            codex=${CODEX_HOME:-"$HOME/.agents"}/skills/convert-sh
            ;;
        --claude)
            claude=${CLAUDE_CONFIG_DIR:-"$HOME/.claude"}/skills/convert-sh
            ;;
        --skill-dir)
            if [ "$#" -lt 2 ] || [ -z "$2" ]; then usage; exit 2; fi
            custom=$2/convert-sh
            shift
            ;;
        --help|-h) usage; exit 0 ;;
        *) usage; exit 2 ;;
    esac
    shift
done

prefix=${PREFIX:-"$HOME/.local"}
target=$prefix/bin/convert.sh
cd "$(dirname "$0")"
check_path() {
    case "$1" in /*) ;; *) echo "Use an absolute path for $1" >&2; exit 2 ;; esac
    if [ -e "$1" ] || [ -L "$1" ]; then
        echo "Existing path left untouched: $1" >&2
        exit 1
    fi
}
check_path "$target"
if [ -n "$codex" ] && [ -z "${CODEX_HOME:-}" ]; then
    check_path "$HOME/.codex/skills/convert-sh"
fi
for dir in "$codex" "$claude" "$custom"; do
    [ -z "$dir" ] || check_path "$dir"
done
if [ ! -x dist/convert.sh ]; then echo "Build with ./scripts/build.sh first." >&2; exit 1; fi
dist/convert.sh doctor
umask 022
mkdir -p "$prefix/bin"
stage=$(mktemp -d "$prefix/bin/.convert-sh.XXXXXXXX")
created1=
created2=
created3=
linked=no
complete=no
cleanup() {
    if [ "$complete" != yes ]; then
        # Only remove items created by this invocation.
        for dir in "$created1" "$created2" "$created3"; do
            [ -n "$dir" ] || continue
            rm -f "$dir/bin/convert.sh" "$dir/SKILL.md" "$dir/agents/openai.yaml" "$dir/references/formats.md"
            rmdir "$dir/references" || :
            rmdir "$dir/agents" "$dir/bin" "$dir" 2>/dev/null || :
        done
        if [ "$linked" = yes ] && [ "$target" -ef "$stage/convert.sh" ]; then
            rm -f "$target"
        fi
    fi
    rm -f "$stage/convert.sh"
    rmdir "$stage"
}
trap cleanup EXIT
trap 'exit 1' HUP INT TERM
install -m 755 dist/convert.sh "$stage/convert.sh"
ln "$stage/convert.sh" "$target"
linked=yes
for dir in "$codex" "$claude" "$custom"; do
    [ -n "$dir" ] || continue
    mkdir -p "$(dirname "$dir")"
    mkdir "$dir"
    if [ -z "$created1" ]; then created1=$dir
    elif [ -z "$created2" ]; then created2=$dir
    else created3=$dir; fi
    mkdir "$dir/bin" "$dir/agents" "$dir/references"
    install -m 644 skills/convert-sh/references/formats.md "$dir/references/formats.md"
    install -m 644 skills/convert-sh/SKILL.md "$dir/SKILL.md"
    install -m 644 skills/convert-sh/agents/openai.yaml "$dir/agents/openai.yaml"
    ln -s "$target" "$dir/bin/convert.sh"
done
complete=yes
printf 'Installed %s\n' "$target"
for dir in "$codex" "$claude" "$custom"; do
    if [ -n "$dir" ]; then printf 'Installed skill %s\n' "$dir"; fi
done
