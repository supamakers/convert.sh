#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
./scripts/build.sh
python3 tests/core.py
python3 tests/installer.py
python3 tests/verify.py
python3 tests/limits.py
python3 tests/streaming.py
version=$(dist/convert.sh --version | cut -d' ' -f2)
name=convert-sh-$version-$(uname -s | tr '[:upper:]' '[:lower:]')-$(uname -m)
target="dist/$name.zip"
if [ -e "$target" ]; then echo "Existing archive left untouched: $target" >&2; exit 1; fi
zip -q "$target" dist/convert.sh README.md ROADMAP.md LICENSE SECURITY.md CONTRIBUTING.md docs/* install.sh workspace.blood package.blood package.lock \
    vendor/README.md vendor/*/package.blood vendor/*/src/*.blood src/*.blood scripts/*.sh scripts/benchmark.py tests/*.py tests/requirements.txt notices/* skills/convert-sh/SKILL.md skills/convert-sh/agents/openai.yaml skills/convert-sh/references/formats.md
(cd dist && shasum -a 256 "$name.zip" >"$name.zip.sha256")
printf '%s\n' "$target"
