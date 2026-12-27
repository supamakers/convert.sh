# Install convert.sh for the current agent

Use this guide when the user requests installation. Complete setup yourself in a local shell with the user's normal permissions. No account, API key, shell profile change or administrator access is needed. Respect host approvals. Never upload files, install other tools or change system protections.

1. Identify yourself as Codex or Claude Code. Install only for this agent. If the user explicitly wants both, run once per agent.
2. Use an Apple Silicon Mac or Ubuntu 24.04 on ARM64 or x86-64 v3. The Mac build is unsigned for distribution. Linux x86-64 v3 is experimental. For Windows, Intel Macs, unsupported CPUs or remote sessions without access to the user's machine, stop and offer https://convert.sh in a browser.
3. Run the block below as POSIX shell. Set `agent=codex` for Codex or `agent=claude` for Claude Code in the same shell before the block. For an offline review set `packages` to the absolute path of the trusted review bundle's packages directory. Otherwise leave it unset. Never guess a release or checksum.

The block downloads only the matching ZIP, verifies it before extraction and installs a user-local executable and skill. A second run verifies the existing installation. A different binary or conflicting skill is left untouched.

```sh
(
set -eu
umask 077
fail() { echo "$*" >&2; exit 1; }
case "${agent:-}" in
    codex) skill=${CODEX_HOME:-"$HOME/.agents"}/skills/convert-sh ;;
    claude) skill=${CLAUDE_CONFIG_DIR:-"$HOME/.claude"}/skills/convert-sh ;;
    *) fail "Set agent to codex or claude." ;;
esac
case "$skill" in /*) ;; *) fail "Skill path must be absolute." ;; esac
case "$(uname -s)-$(uname -m)" in
    Darwin-arm64) platform=darwin-arm64; sha=d57b04c259df6ff3d6da3c5680ca00c6a16d834e3c2583681c2bcf9b88de0c8d ;;
    Linux-arm64|Linux-aarch64) platform=linux-arm64; sha=d289e35663a0518eda19ab35775c441519c3e039d69528f381f07b211617abdb ;;
    Linux-x86_64) platform=linux-x86_64; sha=84dd43306dcb3846667c1fa879f67d1621030d16d7b5bd2cdfa400c770b5cd58 ;;
    *) fail "Unsupported platform. Try https://convert.sh instead." ;;
esac
version=0.1.0-alpha.19
file=convert-sh-$version-$platform.zip
tmp=$(mktemp -d /tmp/convert-sh.XXXXXXXX)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
if [ -n "${packages:-}" ]; then
    cp "$packages/$file" package.zip
else
    curl -q -fsSL --proto '=https' --proto-redir '=https' --max-time 180 \
        "https://github.com/supamakers/convert.sh/releases/download/v$version/$file" -o package.zip
fi
if command -v sha256sum >/dev/null; then hash=$(sha256sum package.zip)
else hash=$(shasum -a 256 package.zip); fi
[ "${hash%% *}" = "$sha" ] || fail "ZIP checksum mismatch. Stopping."
unzip -q package.zip
export PREFIX="$HOME/.local"
bin="$PREFIX/bin/convert.sh"
if [ -e "$bin" ] || [ -L "$bin" ]; then
    [ -f "$bin" ] && [ -x "$bin" ] && cmp -s dist/convert.sh "$bin" || fail "Different CLI at $bin. Stopping."
    if [ ! -e "$skill" ] && [ ! -L "$skill" ]; then
        if [ "$agent" = codex ] && [ -z "${CODEX_HOME:-}" ]; then
            old="$HOME/.codex/skills/convert-sh"
            if [ -e "$old" ] || [ -L "$old" ]; then fail "Check existing skill at $old."; fi
        fi
        mkdir -p "$(dirname "$skill")"
        mkdir "$skill"
        cp -R skills/convert-sh/. "$skill/"
        mkdir "$skill/bin"
        ln -s "$bin" "$skill/bin/convert.sh"
    fi
else
    sh ./install.sh "--$agent"
fi
for f in SKILL.md references/formats.md agents/openai.yaml; do
    cmp -s "skills/convert-sh/$f" "$skill/$f" || fail "Check existing skill at $skill."
done
tool="$skill/bin/convert.sh"
[ "$tool" -ef "$bin" ] || fail "Unexpected executable at $tool."
"$tool" doctor
printf 'id,name\n0004,Kyoto\n' > check.csv
"$tool" plan check.csv check.json
[ ! -e check.json ]
"$tool" check.csv check.json
[ "$(cat check.json)" = '[{"id":"0004","name":"Kyoto"}]' ] || fail "Conversion check failed."
printf 'Verified %s and %s\n' "$bin" "$skill"
)
```

Report success only after the test passes. Give the version, installed paths and test result. If blocked, explain the specific cause. Do not retry with elevated privileges or replace existing files.

## Use it immediately

Read the installed `SKILL.md` and call its `bin/convert.sh` by absolute path for requests in this session. If the user included a conversion, complete it now. In later sessions the agent can select the skill from an ordinary request like “Turn clip.mp4 into a GIF and keep the original.” If discovery needs a refresh, start a new session. No slash command is required.

Use trusted local files only. Plan first, read the reported limits, then convert and verify the actual output. Keep existing files intact. The CLI has no sandbox.
